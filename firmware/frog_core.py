"""
FROG - shared core: hardware layer, lock-in measurement, calibration and result files
=====================================================================================

Used by frog_field.py (field program, button + LCD), frog_cal.py (calibration over SSH) and
frog_locktest.py (diagnostic run with all raw data). Every acquisition parameter lives in
frog_config.json.

Measurement (one channel = one LED; the S1223-01 photodiode on ADS1115 AIN0 sees both):
    LED off  t_dark s      -> dark level and noise (also the 50 Hz pick-up)
    LED square wave at f_mod (13 Hz, not a multiple of 50 Hz), duty 0.5:
             t_warmup s    -> acquired, not analysed (LED warm-up), a whole number of periods
             t_mod s       -> analysed
    ADS1115 single-shot: every conversion is started after the LED state is set and read only
    when the OS bit says it is finished, so each conversion sees one LED state. Conversions that
    start less than guard_s after an LED edge are not used for the ON/OFF means.
    Signal = mean over the cycles of (mean ON - mean OFF), cycles beyond +-z_reject standard
    deviations removed (z-score rule of the published method). The synchronous (lock-in)
    demodulation at f_mod is computed on a whole number of periods as a cross-check:
    R * pi/2 must equal the ON-OFF amplitude for a clean square wave.

Channels: "chl" = 430 nm star LED (chlorophyll-a fluorescence through the RG-630 filter),
          "turb" = 820 nm LED (90 deg scattering = turbidity).

`--simulate` (SimHardware) runs everything on a PC without hardware.
"""
import json
import math
import os
import shutil
import subprocess
import sys
import threading
import time

import numpy as np

VERSION = "2.1.0"

HOME = os.path.expanduser("~")
BASE = os.environ.get("FROG_HOME", os.path.join(HOME, "FROG"))

ADS_FSR = {0: 6.144, 1: 4.096, 2: 2.048, 3: 1.024, 4: 0.512, 5: 0.256}    # V, ADS1115 datasheet
ADS_SPS = {0: 8, 1: 16, 2: 32, 3: 64, 4: 128, 5: 250, 6: 475, 7: 860}
ADS_MAX_CODE = 32767

DEFAULT_CONFIG = {
    # --- pins (BCM numbers) ---
    "led_gpio": {"chl": 18, "turb": 23},     # 430 nm star, 820 nm 5 mm LED (each via 220 ohm)
    "button_gpio": 24,                       # push button to GND, internal pull-up
    "long_press_s": 3.0,
    # --- ADS1115 ---
    "i2c_bus": 1,
    "ads_addr": 72,                          # 0x48 (ADDR to GND)
    "ads_pga": 4,                            # 0:+-6.144 1:+-4.096 2:+-2.048 3:+-1.024 4:+-0.512 5:+-0.256 V
                                             # 4: matches R_L = 1 MOhm; at +-0.512 V the ADS1115 input
                                             # impedance is 100 MOhm typ. (datasheet), so R_L sets the gain
    "ads_dr": 7,                             # 7 = 860 SPS
    "ads_channel": 0,                        # AIN0 against GND
    # --- lock-in timing (reference script fluorimeter_test.py v2) ---
    "f_mod": 13.0,                           # Hz, not a multiple of 50 Hz
    "duty": 0.5,
    "t_dark": 2.0,                           # s, LED off
    "t_warmup": 2.0,                         # s, modulation acquired but discarded
    "t_mod": 5.0,                            # s, modulation analysed
    "guard_s": 0.003,                        # s, conversions this close to an edge not used
    "z_reject": 2.9,                         # cycle amplitudes beyond +-2.9 SD dropped (paper)
    "repeats": 3,                            # readings averaged per standard in calibration
    # --- LCD 1602 with PCF8574 backpack: software I2C bus 3 on GPIO17/27 (as PRATICO 3), so the
    #     ADS1115 has hardware I2C-1 to itself during the lock-in acquisition ---
    "lcd_bus": 3,
    "lcd_addr": 39,                          # 0x27
    # --- ThingSpeak (optional) ---
    "thingspeak": {"enabled": False, "api_key": "", "url": "https://api.thingspeak.com/update",
                   "field_chl": 1, "field_turb": 2},
    # --- files ---
    "cal_file": os.path.join(BASE, "calibration", "frog_cal.json"),
    "res_file": os.path.join(BASE, "results", "results.csv"),
    "log_dir": os.path.join(BASE, "logs"),
    "queue_file": os.path.join(BASE, "results", "upload_queue.jsonl"),
}

CHANNELS = ("chl", "turb")
LABEL = {"chl": "Chl-a", "turb": "Turbidity"}
UNIT = {"chl": "ug/L", "turb": "NTU"}


# ============================================================================ config
def config_path():
    here = os.path.dirname(os.path.abspath(__file__))
    for p in (os.environ.get("FROG_CONFIG", ""), os.path.join(BASE, "frog_config.json"),
              os.path.join(here, "frog_config.json")):
        if p and os.path.exists(p):
            return p
    return os.path.join(here, "frog_config.json")


def load_config(path=None):
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    path = path or config_path()
    if os.path.exists(path):
        with open(path) as f:
            user = json.load(f)
        for k, v in user.items():
            if k.startswith("_"):
                continue
            if isinstance(v, dict) and isinstance(cfg.get(k), dict):
                cfg[k].update(v)
            else:
                cfg[k] = v
    for k in ("cal_file", "res_file", "log_dir", "queue_file"):
        cfg[k] = os.path.expanduser(cfg[k])
    return cfg


def lsb(cfg):
    return ADS_FSR[cfg["ads_pga"]] / 32768.0


# ============================================================================ hardware
class Hardware:
    """ADS1115 single-shot on I2C-1 (smbus2), LEDs and button on GPIO (RPi.GPIO), LCD on I2C-3."""

    def __init__(self, cfg, lcd=True):
        import RPi.GPIO as GPIO
        from smbus2 import SMBus, i2c_msg
        self.GPIO, self.cfg = GPIO, cfg
        GPIO.setmode(GPIO.BCM)
        GPIO.setwarnings(False)
        for pin in cfg["led_gpio"].values():
            GPIO.setup(pin, GPIO.OUT, initial=GPIO.LOW)
        GPIO.setup(cfg["button_gpio"], GPIO.IN, pull_up_down=GPIO.PUD_UP)
        self.pin = cfg["led_gpio"]["chl"]
        a = cfg["ads_addr"]
        self.bus = SMBus(cfg["i2c_bus"])
        # OS=1 (start), MUX = AINx vs GND, PGA, MODE=1 (single-shot), DR, comparator off
        mux = 0b100 + cfg["ads_channel"]
        c = (1 << 15) | (mux << 12) | (cfg["ads_pga"] << 9) | (1 << 8) | (cfg["ads_dr"] << 5) | 0b11
        self.w_start = i2c_msg.write(a, [0x01, c >> 8, c & 0xFF])
        self.w_cfg, self.r_cfg = i2c_msg.write(a, [0x01]), i2c_msg.read(a, 2)
        self.w_conv, self.r_conv = i2c_msg.write(a, [0x00]), i2c_msg.read(a, 2)
        self.t_conv = 1.0 / ADS_SPS[cfg["ads_dr"]]
        self.lcd = None
        if lcd:
            try:
                from RPLCD.i2c import CharLCD
                self.lcd = CharLCD("PCF8574", cfg["lcd_addr"], port=cfg["lcd_bus"], cols=16, rows=2,
                                   dotsize=8)
                self.lcd.clear()
            except Exception as e:  # LCD is optional (calibration over SSH works without it)
                print(f"[WARN] LCD not available: {e}")

    def select(self, channel):
        self.set_led(False)
        self.pin = self.cfg["led_gpio"][channel]

    def set_led(self, on):
        self.GPIO.output(self.pin, self.GPIO.HIGH if on else self.GPIO.LOW)

    def read_sample(self):
        """(raw code, t_start, t_end) of one conversion, perf_counter seconds."""
        self.bus.i2c_rdwr(self.w_start)
        t0 = time.perf_counter()
        t_wait = t0 + 0.85 * self.t_conv
        while time.perf_counter() < t_wait:      # busy wait: no I2C traffic during the conversion
            pass
        while True:                              # then poll the OS bit (1 = conversion done)
            self.bus.i2c_rdwr(self.w_cfg, self.r_cfg)
            if list(self.r_cfg)[0] & 0x80:
                break
        t1 = time.perf_counter()
        self.bus.i2c_rdwr(self.w_conv, self.r_conv)
        b = list(self.r_conv)
        v = (b[0] << 8) | b[1]
        return (v - 65536 if v >= 32768 else v), t0, t1

    def show(self, l1, l2=""):
        if self.lcd is not None:
            try:
                self.lcd.home()
                self.lcd.write_string(f"{l1[:16]:<16}")
                self.lcd.cursor_pos = (1, 0)
                self.lcd.write_string(f"{l2[:16]:<16}")
            except Exception as e:
                print(f"[WARN] LCD write failed: {e}")
        print(f"[LCD] {l1[:16]:<16} | {l2[:16]}", flush=True)

    def pressed(self):
        return self.GPIO.input(self.cfg["button_gpio"]) == self.GPIO.LOW

    def sleep(self, s):
        time.sleep(s)

    def now(self):
        return time.monotonic()

    def close(self):
        try:
            for pin in self.cfg["led_gpio"].values():
                self.GPIO.output(pin, self.GPIO.LOW)
            if self.lcd is not None:
                self.lcd.clear()
                self.lcd.backlight_enabled = False
                self.lcd.close()
            self.bus.close()
        except Exception:
            pass
        finally:
            self.GPIO.cleanup()


class SimHardware:
    """Software stand-in for PC tests (values are made up, only to exercise the code):
    14 mV offset, 4 mV noise, 2 mV of 50 Hz, first-order photodiode response (0.5 ms),
    1 % LED warm-up drift. Amplitude per channel: `amp` (V). Button presses come from the
    keyboard (Enter = short press, 'l' + Enter = long press) when running interactively."""

    def __init__(self, cfg, amp=None, seed=1):
        self.cfg = cfg
        self.amp = amp or {"chl": 0.35, "turb": 0.12}
        self.ch, self.on, self.t_on = "chl", False, None
        self.rng = np.random.default_rng(seed)
        self.y, self.tl = 0.014, time.perf_counter()
        self.lsb = lsb(cfg)
        self._press = 0.0

    def select(self, channel):
        self.set_led(False)
        self.ch, self.t_on = channel, None

    def set_led(self, on):
        if on and self.t_on is None:
            self.t_on = time.perf_counter()
        self.on = on

    def read_sample(self):
        t0 = time.perf_counter()
        time.sleep(0.0013)
        t1 = time.perf_counter()
        dt, self.tl = t1 - self.tl, t1
        g = 1 - 0.01 * math.exp(-(t1 - self.t_on) / 1.0) if self.t_on else 1.0
        target = 0.014 + (self.amp[self.ch] * g if self.on else 0.0)
        self.y += (target - self.y) * (1 - math.exp(-dt / 0.0005))
        v = self.y + self.rng.normal(0, 0.004) + 0.002 * math.sin(2 * math.pi * 50 * t1)
        return int(max(-32768, min(ADS_MAX_CODE, round(v / self.lsb)))), t0, t1

    def show(self, l1, l2=""):
        print(f"[LCD] {l1[:16]:<16} | {l2[:16]}", flush=True)

    def pressed(self):
        return False

    def sleep(self, s):
        time.sleep(s)

    def now(self):
        return time.monotonic()

    def close(self):
        pass


def make_hw(cfg, simulate=False, lcd=True):
    return SimHardware(cfg) if simulate else Hardware(cfg, lcd=lcd)


class MeasureError(Exception):
    pass


# ============================================================================ acquisition
def acquire(hw, duration, f=None, duty=0.5):
    """Acquire for `duration` s. f=None -> LED off. The LED changes only between conversions, so
    each conversion sees one LED state. t = middle of the conversion; tse = start of the
    conversion minus the time of the last LED edge."""
    t_l, led_l, tse_l, raw_l = [], [], [], []
    state, t_edge = False, 0.0
    hw.set_led(False)
    t0 = time.perf_counter()
    while True:
        t = time.perf_counter() - t0
        if t >= duration:
            break
        if f is not None:
            new = (t * f) % 1.0 < duty
            if new != state:
                hw.set_led(new)
                state, t_edge = new, t
        raw, ta, tb = hw.read_sample()
        ts, te = ta - t0, tb - t0
        t_l.append(0.5 * (ts + te))
        led_l.append(state)
        tse_l.append(ts - t_edge)
        raw_l.append(raw)
    hw.set_led(False)
    return {"t": np.array(t_l), "led": np.array(led_l, dtype=bool),
            "tse": np.array(tse_l), "raw": np.array(raw_l, dtype=int)}


def split_warmup(d, t_cut):
    """Warm-up (t < t_cut) and analysed part; t_cut is a whole number of periods, so the phase
    of the reference stays aligned."""
    m = d["t"] >= t_cut
    warm = {k: v[~m] for k, v in d.items()}
    use = {k: v[m] for k, v in d.items()}
    use["t"] = use["t"] - t_cut
    return warm, use


# ============================================================================ analysis
def lockin(t, v, f):
    """Synchronous demodulation at f. Returns X, Y, R, phase (deg)."""
    x = v - v.mean()
    w = 2 * np.pi * f * t
    X = 2 * np.mean(x * np.cos(w))
    Y = 2 * np.mean(x * np.sin(w))
    return X, Y, math.hypot(X, Y), math.degrees(math.atan2(Y, X))


def cycle_amplitudes(t, v, led, ok, f):
    """ON-OFF difference cycle by cycle (the last, incomplete cycle is dropped)."""
    cyc = np.floor(t * f).astype(int)
    amps = []
    for c in range(int(cyc.max()) if len(cyc) else 0):
        m = cyc == c
        on, off = v[m & ok & led], v[m & ok & ~led]
        amps.append(on.mean() - off.mean() if len(on) > 3 and len(off) > 3 else np.nan)
    a = np.array(amps)
    return a[~np.isnan(a)]


def z_filter(a, z):
    if len(a) < 3:
        return a, 0
    s = a.std(ddof=1)
    if s == 0:
        return a, 0
    keep = np.abs((a - a.mean()) / s) <= z
    return a[keep], int((~keep).sum())


def analyze(dark, mod, cfg, n_warm=0):
    """All figures of one channel reading (volts). The signal used everywhere is 'signal_V'."""
    LSB, f = lsb(cfg), cfg["f_mod"]
    r = {}
    vd = dark["raw"] * LSB
    r["dark_mean_V"] = float(vd.mean())
    r["dark_sd_V"] = float(vd.std(ddof=1))
    r["dark_50Hz_V"] = float(lockin(dark["t"], vd, 50.0)[2])
    r["dark_sd_LSB"] = r["dark_sd_V"] / LSB

    t, v, led = mod["t"], mod["raw"] * LSB, mod["led"]
    ok = mod["tse"] > cfg["guard_s"]
    r["loop_sps"] = len(t) / cfg["t_mod"]
    r["warmup_samples"] = int(n_warm)
    r["saturated"] = int((np.abs(mod["raw"]) >= ADS_MAX_CODE).sum() + (np.abs(dark["raw"]) >= ADS_MAX_CODE).sum())

    amps = cycle_amplitudes(t, v, led, ok, f)
    if len(amps) < 3:
        raise MeasureError(f"only {len(amps)} usable cycles (loop {r['loop_sps']:.0f} SPS)")
    amps_f, n_rej = z_filter(amps, cfg["z_reject"])
    A, sA = float(amps_f.mean()), float(amps_f.std(ddof=1))
    r["led_on_V"] = float(v[ok & led].mean())
    r["led_off_V"] = float(v[ok & ~led].mean())
    r["signal_V"] = A
    r["cycles"] = int(len(amps_f))
    r["cycles_rejected"] = n_rej
    r["cycle_sd_V"] = sA
    r["sem_V"] = sA / math.sqrt(len(amps_f))
    r["snr"] = A / r["sem_V"] if r["sem_V"] > 0 else float("inf")

    n_int = int(cfg["t_mod"] * f)
    m = t < n_int / f
    X, Y, R1, ph = lockin(t[m], v[m], f)
    R3 = lockin(t[m], v[m], 3 * f)[2]
    r["lockin_R_V"] = R1
    r["lockin_phase_deg"] = ph
    r["lockin_square_V"] = R1 * math.pi / 2
    r["lockin_over_onoff"] = r["lockin_square_V"] / A if A else float("nan")
    r["R3_over_R1"] = R3 / R1 if R1 else float("nan")
    return r, amps


def measure_channel(hw, cfg, channel, keep_raw=False):
    """One reading of one channel: dark, warm-up, modulation, analysis."""
    f = cfg["f_mod"]
    n_warm = int(math.ceil(cfg["t_warmup"] * f))
    t_cut = n_warm / f
    hw.select(channel)
    try:
        dark = acquire(hw, cfg["t_dark"], None)
        both = acquire(hw, t_cut + cfg["t_mod"], f, cfg["duty"])
    finally:
        hw.set_led(False)
    warm, mod = split_warmup(both, t_cut)
    r, amps = analyze(dark, mod, cfg, len(warm["t"]))
    r["channel"] = channel
    if keep_raw:
        r["_raw"] = {"dark": dark, "warm": warm, "mod": mod, "cycle_amps": amps}
    return r


def measure_repeated(hw, cfg, channel, k):
    """k readings; returns the mean signal, its SD and the single readings."""
    rs = [measure_channel(hw, cfg, channel) for _ in range(k)]
    s = np.array([r["signal_V"] for r in rs])
    return float(s.mean()), (float(s.std(ddof=1)) if k > 1 else 0.0), rs


def describe(r):
    return (f"signal {r['signal_V'] * 1e3:8.3f} mV  SEM {r['sem_V'] * 1e3:.3f} mV  SNR {r['snr']:.0f}  "
            f"cycles {r['cycles']} (-{r['cycles_rejected']})  lock-in/ON-OFF {r['lockin_over_onoff']:.3f}  "
            f"dark {r['dark_mean_V'] * 1e3:.2f} +- {r['dark_sd_V'] * 1e3:.2f} mV  "
            f"loop {r['loop_sps']:.0f} SPS" + ("  SATURATED" if r["saturated"] else ""))


# ============================================================================ keys
def _stdin_line_ready():
    if sys.platform.startswith("win") or not sys.stdin or not sys.stdin.isatty():
        return False
    import select
    return bool(select.select([sys.stdin], [], [], 0)[0])


def wait_button(hw, long_press_s=3.0, keyboard=False):
    """Wait for the button (or Enter when keyboard=True). Returns 'short', 'long' or typed text."""
    while True:
        if keyboard and _stdin_line_ready():
            s = sys.stdin.readline().strip()
            return "long" if s.lower() == "l" else (s or "short")
        if hw.pressed():
            t0 = hw.now()
            while hw.pressed():
                hw.sleep(0.02)
                if hw.now() - t0 >= long_press_s:
                    hw.show("Release button", "")
                    while hw.pressed():
                        hw.sleep(0.02)
                    return "long"
            hw.sleep(0.05)
            return "short"
        hw.sleep(0.02)


# ============================================================================ calibration file
def load_calibration(path):
    """{'chl': {...}, 'turb': {...}}; entries have slope, intercept (signal_V = slope*C + intercept)."""
    with open(path) as f:
        cal = json.load(f)
    for ch in CHANNELS:
        if ch in cal and not {"slope", "intercept"} <= set(cal[ch]):
            raise ValueError(f"calibration entry {ch} incomplete")
    return cal


def save_calibration(path, cal):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.exists(path):
        shutil.copy2(path, path.replace(".json", time.strftime("_%Y%m%d-%H%M%S.json")))
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(cal, f, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def linear_fit(c, s):
    """Least squares s = slope*c + intercept; returns slope, intercept, r2."""
    c, s = np.asarray(c, float), np.asarray(s, float)
    slope, intercept = np.polyfit(c, s, 1)
    pred = slope * c + intercept
    ss_res = float(((s - pred) ** 2).sum())
    ss_tot = float(((s - s.mean()) ** 2).sum())
    return float(slope), float(intercept), (1 - ss_res / ss_tot) if ss_tot > 0 else float("nan")


def concentration(signal, entry):
    """Concentration and a flag: '' ok, 'no cal', '>range' (above the highest standard)."""
    if signal is None or not entry or entry.get("slope", 0) == 0:
        return None, "no cal"
    c = (signal - entry["intercept"]) / entry["slope"]
    flag = ">range" if entry.get("c_max") is not None and c > entry["c_max"] else ""
    return c, flag


# ============================================================================ results / logs
RES_FIELDS = ["seq", "datetime", "clock_synced", "chl", "chl_unit", "chl_flag", "chl_signal_V",
              "chl_sem_V", "turb", "turb_unit", "turb_flag", "turb_signal_V", "turb_sem_V",
              "blank_chl_V", "blank_turb_V", "dark_V", "f_mod", "cal_date", "fw"]


def clock_synced():
    try:
        out = subprocess.run(["timedatectl", "show", "-p", "NTPSynchronized", "--value"],
                             capture_output=True, text=True, timeout=3).stdout.strip()
        return out == "yes"
    except Exception:
        return False


def append_result(path, row):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    new = not os.path.exists(path)
    seq = 1
    if not new:
        with open(path) as f:
            seq = max(1, sum(1 for _ in f))      # header + n rows -> next = n + 1
    row = dict(row, seq=seq)
    with open(path, "a") as f:
        if new:
            f.write(",".join(RES_FIELDS) + "\n")
        f.write(",".join("" if row.get(k) is None else str(row.get(k)) for k in RES_FIELDS) + "\n")
        f.flush()
        os.fsync(f.fileno())
    return seq


def log_reading(cfg, kind, r, extra=None):
    """Every reading (all figures, no raw samples), one JSON line per reading."""
    try:
        os.makedirs(cfg["log_dir"], exist_ok=True)
        rec = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "kind": kind,
               **{k: v for k, v in r.items() if not k.startswith("_")}}
        if extra:
            rec.update(extra)
        with open(os.path.join(cfg["log_dir"], time.strftime("%Y%m%d") + ".jsonl"), "a") as f:
            f.write(json.dumps(rec) + "\n")
    except OSError:
        pass


# ============================================================================ ThingSpeak
def _ts_send(cfg, rec):
    import urllib.parse
    import urllib.request
    ts = cfg["thingspeak"]
    q = {"api_key": ts["api_key"], "created_at": rec["created_at"]}
    for ch in CHANNELS:
        if rec.get(ch) is not None:
            q[f"field{ts[f'field_{ch}']}"] = rec[ch]
    url = ts["url"] + "?" + urllib.parse.urlencode(q)
    with urllib.request.urlopen(url, timeout=10) as resp:
        return resp.status == 200 and resp.read().decode().strip() not in ("", "0")


_QLOCK = threading.Lock()


def enqueue(cfg, rec):
    """Add one record to the upload queue (only when ThingSpeak is enabled)."""
    ts = cfg["thingspeak"]
    if not ts.get("enabled") or not ts.get("api_key"):
        return
    q = cfg["queue_file"]
    os.makedirs(os.path.dirname(q), exist_ok=True)
    with _QLOCK, open(q, "a") as f:
        f.write(json.dumps(rec) + "\n")


def upload(cfg):
    """Send everything queued, oldest first; records added meanwhile stay queued.
    Returns (sent, still_queued). Nothing leaves the Pi unless thingspeak.enabled is true and an
    api_key is set."""
    ts = cfg["thingspeak"]
    q = cfg["queue_file"]
    if not ts.get("enabled") or not ts.get("api_key") or not os.path.exists(q):
        return 0, 0
    with _QLOCK, open(q) as f:
        pending = [json.loads(line) for line in f if line.strip()]
    sent = 0
    for i, r in enumerate(pending):
        try:
            if not _ts_send(cfg, r):
                break
        except Exception:
            break
        sent += 1
        if i < len(pending) - 1:
            time.sleep(15.5)         # ThingSpeak free accounts accept one update every 15 s
    with _QLOCK:
        with open(q) as f:
            now = [line for line in f if line.strip()]
        with open(q, "w") as f:
            f.writelines(now[sent:])
    return sent, len(now) - sent


# ============================================================================ boot service
def _service(*args):
    try:
        return subprocess.run(["systemctl", "--user", *args, "frog.service"], capture_output=True,
                              text=True, timeout=15).returncode == 0
    except Exception:
        return False


def pause_service(simulate=False):
    """Stop frog.service if it runs: it uses the same LEDs and ADC. True if it was stopped."""
    if simulate or not sys.platform.startswith("linux") or not _service("is-active", "--quiet"):
        return False
    print("Stopping the field program (frog.service) ...")
    ok = _service("stop")
    time.sleep(1)
    return ok


def resume_service(stopped):
    if stopped:
        _service("start")
        print("field program restarted")


# ============================================================================ self test
def selftest(simulate=False):
    """Non-interactive check of both channels. Put a cuvette with clean water in the well."""
    cfg = load_config()
    stopped = pause_service(simulate)
    hw = make_hw(cfg, simulate=simulate)
    try:
        cp = config_path()
        print(f"FROG firmware {VERSION}  config {cp if os.path.exists(cp) else 'built-in defaults'}")
        print(f"ADS1115 0x{cfg['ads_addr']:02x} bus {cfg['i2c_bus']}  +-{ADS_FSR[cfg['ads_pga']]} V  "
              f"{ADS_SPS[cfg['ads_dr']]} SPS   f_mod {cfg['f_mod']} Hz")
        hw.show("FROG", "self test")
        rc = 0
        for ch in CHANNELS:
            r = measure_channel(hw, cfg, ch)
            print(f"{ch:4s} GPIO{cfg['led_gpio'][ch]:<3d} {describe(r)}")
            if r["saturated"]:
                rc = 1
        hw.show("Self test", "done" if rc == 0 else "SATURATED")
        return rc
    except MeasureError as e:
        print(f"[FAIL] {e}")
        hw.show("Self test FAIL", str(e))
        return 1
    finally:
        hw.sleep(0.5)
        hw.close()
        resume_service(stopped)


def main(argv=None):
    """frog-selftest: hardware self test (or --simulate without hardware)."""
    import argparse
    ap = argparse.ArgumentParser(description="FROG hardware self test")
    ap.add_argument("--simulate", action="store_true", help="no hardware (PC test)")
    ap.add_argument("--version", action="version", version=f"FROG firmware {VERSION}")
    return selftest(simulate=ap.parse_args(argv).simulate)


if __name__ == "__main__":
    raise SystemExit(main())
