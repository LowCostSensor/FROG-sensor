#!/usr/bin/env python3
"""FROG - field program: one button + 16x2 LCD. Normally started at power-on by frog.service.

    1. Power on -> "FROG 2.1.0".
    2. Blank: cuvette with deionised water, cap on, short press. Both channels are read and kept
       as the blank of this session (stored with every result, to check the instrument).
    3. Sample: cuvette with the sample, cap on, short press. About 20 s later the LCD shows
           Chl  12.3 ug/L
           Turb 25.1 NTU
       (signals in mV if that channel is not calibrated). Every result goes to
       ~/FROG/results/results.csv, and to ThingSpeak when enabled (queued while offline).
    4. Hold the button 3 s for a new blank.

    frog-field --simulate    on a PC: Enter = short press, l + Enter = long press, Ctrl+C = stop
"""
import argparse
import signal
import sys
import threading
import time

import frog_core as core


class Stop(Exception):
    pass


def _sigterm(*_):
    raise Stop()


def read_both(hw, cfg, kind):
    out = {}
    for ch in core.CHANNELS:
        hw.show(f"Measuring {core.LABEL[ch]}"[:16], "do not open")
        r = core.measure_channel(hw, cfg, ch)
        core.log_reading(cfg, kind, r)
        print(f"{kind} {ch}: {core.describe(r)}", flush=True)
        out[ch] = r
    return out


def fmt(ch, value, unit, flag):
    name = "Chl" if ch == "chl" else "Turb"
    if value is None:
        return f"{name} {flag}"[:16]
    s = f"{name} {value:.3g} {unit}"
    if flag:
        s = f"{name}{flag} {value:.3g}"
    return s[:16]


def run(simulate=False):
    cfg = core.load_config()
    try:
        cal = core.load_calibration(cfg["cal_file"])
    except (OSError, ValueError):
        cal = {}
    hw = core.make_hw(cfg, simulate=simulate)
    kb = simulate
    blank = None
    up = {"thread": None}
    try:
        hw.show(f"FROG {core.VERSION}", "cal: " + (",".join(cal) or "none"))
        hw.sleep(2.0)
        while True:
            if blank is None:
                hw.show("Blank: DI water", "press = measure")
                b = core.wait_button(hw, cfg["long_press_s"], keyboard=kb)
                try:
                    rs = read_both(hw, cfg, "blank")
                except core.MeasureError as e:
                    hw.show("Blank FAILED", str(e))
                    hw.sleep(3)
                    continue
                blank = {ch: rs[ch]["signal_V"] for ch in core.CHANNELS}
                hw.show(f"Blank chl {blank['chl'] * 1e3:.1f}mV"[:16], f"turb {blank['turb'] * 1e3:.1f} mV"[:16])
                hw.sleep(3.0)
                continue

            hw.show("Sample: press", "hold 3s = blank")
            b = core.wait_button(hw, cfg["long_press_s"], keyboard=kb)
            if b == "long":
                blank = None
                continue
            try:
                rs = read_both(hw, cfg, "sample")
            except core.MeasureError as e:
                hw.show("Reading FAILED", str(e))
                hw.sleep(3)
                continue
            row = {"datetime": time.strftime("%Y-%m-%d %H:%M:%S"), "clock_synced": core.clock_synced(),
                   "blank_chl_V": blank["chl"], "blank_turb_V": blank["turb"], "f_mod": cfg["f_mod"],
                   "dark_V": rs["chl"]["dark_mean_V"], "fw": core.VERSION,
                   "cal_date": ";".join(f"{ch}:{cal[ch]['date']}" for ch in cal)}
            lines = []
            for ch in core.CHANNELS:
                s = rs[ch]["signal_V"]
                c, flag = core.concentration(s, cal.get(ch))
                unit = cal.get(ch, {}).get("unit", core.UNIT[ch]) if c is not None else ""
                row.update({ch: c, f"{ch}_unit": unit, f"{ch}_flag": flag, f"{ch}_signal_V": s,
                            f"{ch}_sem_V": rs[ch]["sem_V"]})
                if rs[ch]["saturated"]:
                    row[f"{ch}_flag"] = (flag + " SAT").strip()
                lines.append(fmt(ch, c, unit, row[f"{ch}_flag"]) if c is not None
                             else f"{'Chl' if ch == 'chl' else 'Turb'} {s * 1e3:.2f} mV"[:16])
            seq = core.append_result(cfg["res_file"], row)
            hw.show(lines[0], lines[1])
            print(f"result #{seq}: {lines[0]} | {lines[1]}", flush=True)
            rec = {"created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                   "chl": row["chl"] if row["chl"] is not None else row["chl_signal_V"],
                   "turb": row["turb"] if row["turb"] is not None else row["turb_signal_V"]}
            core.enqueue(cfg, rec)
            if up["thread"] is None or not up["thread"].is_alive():
                up["thread"] = threading.Thread(target=core.upload, args=(cfg,), daemon=True)
                up["thread"].start()
            core.wait_button(hw, cfg["long_press_s"], keyboard=kb)     # result stays until a press
    except (Stop, KeyboardInterrupt):
        pass
    finally:
        hw.show("FROG", "stopped")
        hw.close()
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="FROG field program (button + LCD)")
    ap.add_argument("--simulate", action="store_true", help="no hardware: Enter = press, l = long press")
    a = ap.parse_args(argv)
    signal.signal(signal.SIGTERM, _sigterm)
    if a.simulate and sys.platform.startswith("win"):
        sys.exit("--simulate of the field program needs a POSIX terminal (Pi, Linux, macOS, WSL)")
    return run(simulate=a.simulate)


if __name__ == "__main__":
    raise SystemExit(main())
