#!/usr/bin/env python3
"""FROG - calibration over SSH (keyboard).

    frog-cal                 asks which channel: chl (430 nm, chlorophyll-a) or turb (820 nm, turbidity)
    frog-cal --channel turb
    frog-cal --simulate      no hardware (the simulated signal does not change with the standard)

For every solution (blank first, then at least 3 standards) the reading is repeated `repeats`
times (config, default 3) and averaged. A straight line signal_V = slope * C + intercept is
fitted and stored in ~/FROG/calibration/frog_cal.json (the previous file is kept with a date
stamp). The field program stops while you calibrate and is restarted at the end.
"""
import argparse
import time

import frog_core as core

MIN_STANDARDS = 3


def ask(prompt, cast=str, ok=lambda v: True):
    while True:
        s = input(prompt).strip()
        try:
            v = cast(s)
        except ValueError:
            print("  not valid, try again")
            continue
        if ok(v):
            return v
        print("  not valid, try again")


def read_solution(hw, cfg, ch, name):
    input(f"\nCuvette with {name} in the well, cap on. Press Enter to measure ...")
    hw.show(f"Cal {ch} {name}"[:16], "measuring...")
    mean, sd, rs = core.measure_repeated(hw, cfg, ch, cfg["repeats"])
    for i, r in enumerate(rs, 1):
        print(f"  {i}: {core.describe(r)}")
        core.log_reading(cfg, f"cal_{ch}", r, {"solution": name})
    print(f"  -> {name}: {mean * 1e3:.3f} mV  (SD {sd * 1e3:.3f} mV, n {len(rs)})")
    if any(r["saturated"] for r in rs):
        print("  !! ADC saturated: check the cap, dilute the standard, or use a smaller R_L (hardware README)")
    hw.show(f"{name}"[:16], f"{mean * 1e3:.2f} mV")
    return mean, sd


def calibrate(hw, cfg, ch):
    unit = core.UNIT[ch]
    print(f"\n=== Calibration: {core.LABEL[ch]} ({'430' if ch == 'chl' else '820'} nm LED, GPIO"
          f"{cfg['led_gpio'][ch]}) ===")
    u = input(f"Concentration unit [{unit}]: ").strip()
    unit = u or unit
    n = ask(f"Number of standards (at least {MIN_STANDARDS}, blank not counted): ", int,
            lambda v: v >= MIN_STANDARDS)
    conc, sig, sds = [0.0], [], []
    m, s = read_solution(hw, cfg, ch, "blank")
    sig.append(m)
    sds.append(s)
    for i in range(1, n + 1):
        c = ask(f"\nStandard {i} of {n}: concentration ({unit}): ", float, lambda v: v > 0)
        m, s = read_solution(hw, cfg, ch, f"std {c:g}")
        conc.append(c)
        sig.append(m)
        sds.append(s)
    slope, intercept, r2 = core.linear_fit(conc, sig)
    print(f"\nsignal_V = {slope:.6g} * C + {intercept:.6g}    R2 = {r2:.5f}")
    print(f"{'C (' + unit + ')':>12s} {'signal mV':>10s} {'back-calc':>10s}")
    for c, s in zip(conc, sig):
        print(f"{c:12.4g} {s * 1e3:10.3f} {(s - intercept) / slope:10.4g}")
    return {"slope": slope, "intercept": intercept, "r2": r2, "unit": unit, "c_max": max(conc),
            "standards": [{"c": c, "signal_V": s, "sd_V": d} for c, s, d in zip(conc, sig, sds)],
            "date": time.strftime("%Y-%m-%d %H:%M:%S"), "f_mod": cfg["f_mod"],
            "ads_pga": cfg["ads_pga"], "fw": core.VERSION}


def main(argv=None):
    ap = argparse.ArgumentParser(description="FROG calibration (keyboard, over SSH)")
    ap.add_argument("--channel", choices=core.CHANNELS)
    ap.add_argument("--simulate", action="store_true", help="no hardware (PC test)")
    a = ap.parse_args(argv)
    cfg = core.load_config()
    ch = a.channel or ask("Channel: chl (chlorophyll-a) or turb (turbidity)? ", str.lower,
                          lambda v: v in core.CHANNELS)
    restart = core.pause_service(a.simulate)
    hw = core.make_hw(cfg, simulate=a.simulate)
    try:
        entry = calibrate(hw, cfg, ch)
        if ask("\nSave this calibration? [y/n]: ", str.lower, lambda v: v in ("y", "n")) == "y":
            try:
                cal = core.load_calibration(cfg["cal_file"])
            except (OSError, ValueError):
                cal = {}
            cal[ch] = entry
            core.save_calibration(cfg["cal_file"], cal)
            print(f"saved {cfg['cal_file']}")
            hw.show(f"Cal {ch} saved", f"R2 {entry['r2']:.4f}")
        else:
            print("not saved")
    except core.MeasureError as e:
        print(f"[FAIL] {e}")
        return 1
    except (KeyboardInterrupt, EOFError):
        print("\ninterrupted, nothing saved")
        return 1
    finally:
        hw.close()
        core.resume_service(restart)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
