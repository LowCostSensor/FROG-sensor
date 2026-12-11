# 3 · Calibration

Each channel has its own linear calibration, as in the paper:

```
signal_V = slope × C + intercept
```

`signal_V` is the lock-in signal of the channel (the mean ON−OFF amplitude of the LED square
wave, see [5-measurement-protocol.md](5-measurement-protocol.md)). The field program inverts it to
give the concentration.

| Channel | LED | Standards used in the paper | Unit |
|---|---|---|---|
| `chl` chlorophyll-a | 430 nm star, fluorescence through the RG‑630 filter | 15 standards, 1–100 µg/L, from an ethanol (95 %) extract following EN 17899:2024 | µg/L |
| `turb` turbidity | 820 nm, 90° scattering | 7 formazin standards, 10–150 NTU, from a 4000 NTU stock | NTU |

## When to calibrate

- After building the instrument, and after any change to the optics (LED, photodiode, R_L,
  filter, block).
- After changing `ads_pga`, `f_mod` or the timings in the settings: they are stored with the
  calibration.
- When a check standard no longer reads its value. In the paper the calibration slope varied by
  less than 9 % RSD over three months.
- A v2.0.0 calibration cannot be reused: v2.1.0 measures a different signal.

## What you need

- A blank: the solvent of the standards (95 % ethanol for extract standards, deionised water for
  formazin).
- At least **3 standards** per channel (more is better), covering the range you expect in the
  field. Readings above the highest standard are flagged `>range`.
- Four-window 10 mm cuvettes, clean and dry on the outside.
- A PC on the same Wi‑Fi as the Pi.

## Procedure

Connect to the Pi and start the calibration:

```bash
ssh fww@frog.local
frog-cal                    # or: frog-cal --channel chl
```

`frog-cal` stops the field program while it runs and restarts it at the end. It asks:

1. **Channel:** `chl` or `turb`.
2. **Unit:** Enter keeps `ug/L` (chl) or `NTU` (turb).
3. **Number of standards** (blank not counted, at least 3).
4. **Blank:** fill the cuvette, cap on, Enter. Each solution is read `repeats` times (default 3)
   and averaged; every reading is printed with its noise and lock-in check.
5. **Each standard:** type its concentration, put it in the well, cap on, Enter.

Then it prints the fit and the back-calculated value of every solution:

```
signal_V = <slope> * C + <intercept>    R2 = <R²>
           C (ug/L)  signal mV  back-calc
```

and asks `Save this calibration? [y/n]`. Check before saving:

- **R²** and the **back-calculated** values: a standard far from its nominal value was probably
  badly prepared or had bubbles. Run `frog-cal` again rather than keep a bad point.
- The **lock-in/ON-OFF** value of each reading close to 1.
- No `ADC saturated` message.

The calibration is saved in `~/FROG/calibration/frog_cal.json`, with the standards, date, `f_mod`,
`ads_pga` and firmware version. Calibrating one channel keeps the other. The LCD shows `Cal chl
saved` and the R².

Run `frog-cal` a second time for the other channel.

## Tips

- Measure from the lowest to the highest concentration and rinse the cuvette with the next
  solution.
- Always put the cuvette in the same way round, dry the outside, no bubbles, cap on.
- Chlorophyll extracts fade in light: keep them in the dark and cold, and measure them soon after
  preparation.
- Shake formazin standards gently before filling: the particles settle.

## Field samples (in vivo)

An extract calibration gives the in vitro relation. For living phytoplankton the paper fitted a
linear regression between the FROG signal and a reference fluorometer on 59 river samples, which
reduced the mean relative bias from 26.5 % to 2.99 %. Every result row keeps the raw
`chl_signal_V`, so such a site-specific regression can be applied afterwards to the data in
`results.csv`.

## Without hardware

`frog-cal --simulate` runs the whole dialogue on a PC with a simulated instrument, to learn the
procedure. The simulated signal does not depend on the solution, so the fit is meaningless. Set
`FROG_HOME` to a scratch folder so the result is not mixed with real data.
