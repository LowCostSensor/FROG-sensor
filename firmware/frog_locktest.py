#!/usr/bin/env python3
"""FROG - lock-in diagnostic run: one channel, every conversion saved.

Same acquisition as a normal reading (frog_core.measure_channel), but all raw data go to a file:
    Summary       settings and every figure of the reading
    Raw_dark      LED off
    Raw_warmup    modulation acquired but not analysed
    Raw_mod       modulation analysed
    Cycle_amps    ON-OFF amplitude of every cycle
    Folded        mean waveform folded on one period (N_BINS bins)

    frog-locktest                      430 nm channel (GPIO18), file name asked
    frog-locktest --led turb -o run1   820 nm channel, run1.xlsx
    frog-locktest --freq 10            other modulation frequency
    frog-locktest --simulate           no hardware

.xlsx needs pandas + openpyxl and the plot needs matplotlib (pipx install "frog-sensor[diag]");
without them the sheets are written as CSV files.
"""
import argparse
import math
import os
import time

import numpy as np

import frog_core as core

N_BINS = 52


def fold(mod, f):
    t, v = mod["t"], mod["v"]
    ph = (t * f) % 1.0
    b = np.minimum((ph * N_BINS).astype(int), N_BINS - 1)
    mean = [float(v[b == i].mean()) if (b == i).any() else float("nan") for i in range(N_BINS)]
    sd = [float(v[b == i].std(ddof=1)) if (b == i).sum() > 1 else float("nan") for i in range(N_BINS)]
    return {"phase": list((np.arange(N_BINS) + 0.5) / N_BINS), "V_mean": mean, "V_sd": sd}


def raw_table(d, LSB):
    return {"t_s": d["t"], "led": d["led"].astype(int), "t_from_edge_s": d["tse"],
            "adc_raw": d["raw"], "volt": d["raw"] * LSB}


def save(out, cfg, channel, r, raw):
    LSB, f = core.lsb(cfg), cfg["f_mod"]
    params = {"firmware": core.VERSION, "channel": channel, "led_gpio": cfg["led_gpio"][channel],
              "f_mod_Hz": f, "duty": cfg["duty"], "ads_fsr_V": core.ADS_FSR[cfg["ads_pga"]],
              "ads_sps": core.ADS_SPS[cfg["ads_dr"]], "lsb_V": LSB, "guard_s": cfg["guard_s"],
              "t_dark_s": cfg["t_dark"], "t_warmup_s": cfg["t_warmup"], "t_mod_s": cfg["t_mod"],
              "z_reject": cfg["z_reject"], "datetime": time.strftime("%Y-%m-%d %H:%M:%S")}
    summary = {"parameter": list(params) + [k for k in r if not k.startswith("_")],
               "value": list(params.values()) + [r[k] for k in r if not k.startswith("_")]}
    mod = dict(raw["mod"], v=raw["mod"]["raw"] * LSB)
    sheets = {"Summary": summary, "Raw_dark": raw_table(raw["dark"], LSB),
              "Raw_warmup": raw_table(raw["warm"], LSB), "Raw_mod": raw_table(raw["mod"], LSB),
              "Cycle_amps": {"cycle": np.arange(len(raw["cycle_amps"])), "amplitude_V": raw["cycle_amps"]},
              "Folded": fold(mod, f)}
    base = out[:-5] if out.endswith(".xlsx") else out
    os.makedirs(os.path.dirname(base) or ".", exist_ok=True)
    try:
        import pandas as pd
        with pd.ExcelWriter(base + ".xlsx", engine="openpyxl") as xw:
            for name, tab in sheets.items():
                pd.DataFrame(tab).to_excel(xw, sheet_name=name, index=False)
        print(f"saved {base}.xlsx")
    except ImportError:
        for name, tab in sheets.items():
            keys = list(tab)
            rows = zip(*[list(tab[k]) for k in keys])
            with open(f"{base}_{name}.csv", "w") as fh:
                fh.write(",".join(keys) + "\n")
                fh.writelines(",".join(str(x) for x in row) + "\n" for row in rows)
        print(f"saved {base}_*.csv  (pandas/openpyxl not installed: no .xlsx)")
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fl = sheets["Folded"]
        fig, ax = plt.subplots(1, 2, figsize=(12, 4))
        m = mod["t"] < 3.0 / f
        ax[0].plot(mod["t"][m] * 1e3, mod["v"][m], ".-", ms=3, label="ADC")
        ax[0].step(mod["t"][m] * 1e3, mod["led"][m] * mod["v"].max(), "r", alpha=.4,
                   label="LED state (arb. scale)")
        ax[0].set(xlabel="t (ms)", ylabel="V", title=f"Raw trace, 3 periods ({channel})")
        ax[0].legend()
        ax[1].errorbar(fl["phase"], fl["V_mean"], fl["V_sd"], fmt="o-", ms=3)
        ax[1].set(xlabel="phase (periods)", ylabel="V", title="Folded waveform")
        fig.tight_layout()
        fig.savefig(base + ".png", dpi=150)
        print(f"saved {base}.png")
    except ImportError:
        print("matplotlib not installed: no plot")


def main(argv=None):
    ap = argparse.ArgumentParser(description="FROG lock-in diagnostic run (all raw data saved)")
    ap.add_argument("--led", choices=core.CHANNELS, default="chl", help="chl = 430 nm, turb = 820 nm")
    ap.add_argument("--freq", type=float, help="modulation frequency (Hz), default from config")
    ap.add_argument("-o", "--out", help="output file name (asked if missing)")
    ap.add_argument("--simulate", action="store_true", help="no hardware (PC test)")
    a = ap.parse_args(argv)
    cfg = core.load_config()
    if a.freq:
        cfg["f_mod"] = a.freq
    out = a.out or input("File name --> ").strip() or time.strftime("locktest_%Y%m%d_%H%M%S")
    stopped = core.pause_service(a.simulate)
    hw = core.make_hw(cfg, simulate=a.simulate, lcd=False)
    try:
        n_warm = int(math.ceil(cfg["t_warmup"] * cfg["f_mod"]))
        print(f"{a.led}: dark {cfg['t_dark']} s, warm-up {n_warm / cfg['f_mod']:.2f} s (discarded), "
              f"modulation {cfg['f_mod']} Hz for {cfg['t_mod']} s ...")
        r = core.measure_channel(hw, cfg, a.led, keep_raw=True)
    finally:
        hw.close()
        core.resume_service(stopped)
    raw = r.pop("_raw")
    print("\n=========== RESULTS ===========")
    for k, v in r.items():
        print(f"{k:22s} {v:.5g}" if isinstance(v, float) else f"{k:22s} {v}")
    save(out, cfg, a.led, r, raw)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
