# 5 · Measurement protocol (lock-in)

How one reading is made, what the firmware computes and how to check it with `frog-locktest`.
Code: `acquire`, `analyze` and `measure_channel` in [`firmware/frog_core.py`](../firmware/frog_core.py).

## From v2.0.0 to v2.1.0

v2.0.0 (paper, section 2.3) read the photodiode for a few seconds, smoothed the samples with a
Savitzky–Golay filter, dropped outliers beyond ±2.9 SD and averaged.

v2.1.0 switches the LED on and off as a **13 Hz square wave** and measures the **ON − OFF
difference in every cycle**. Whatever does not follow the LED cancels in the difference: room
light that gets past the cap, the dark offset of the photodiode and of the ADC, slow drift. 13 Hz
is not a sub-multiple of the 50 Hz (or 60 Hz) mains, so mains flicker does not add up from cycle
to cycle. The ±2.9 SD rule of the paper is kept, applied to the cycle amplitudes.

## One reading of one channel

| Phase | Duration | LED | Used for |
|---|---|---|---|
| dark | `t_dark` = 2 s | off | dark level, noise, 50 Hz pick-up |
| warm-up | `t_warmup` = 2 s, rounded up to whole periods (26 periods at 13 Hz) | 13 Hz | discarded: LED and photodiode settle |
| modulation | `t_mod` = 5 s (65 periods) | 13 Hz, duty 0.5 | the signal |

The field program reads `chl` (430 nm LED, GPIO 18) and then `turb` (820 nm LED, GPIO 23):
about 20 s for both.

**ADC.** ADS1115 in single-shot mode, input A0 against GND, 860 SPS, range ±0.512 V
(1 LSB = 15.6 µV; with R_L = 1 MΩ, see the [hardware README](../hardware/frog2/README.md#wiring)). Each conversion is started, its ready bit polled, and the result read, so every
sample has its own start and end time. The LED is switched only **between** conversions, so each
conversion sees one LED state. Bus 1 runs at 400 kHz so that the I²C traffic takes little of each
conversion; `loop_sps` reports the conversion rate actually reached.

**Guard.** Conversions that start less than `guard_s` = 3 ms after an LED edge are not used: the
photodiode output is still moving.

## The signal

For each complete cycle of the modulation phase:

```
amplitude_k = mean(V of the ON conversions) − mean(V of the OFF conversions)
```

(a cycle needs more than 3 usable conversions in each half). Amplitudes farther than
`z_reject` = 2.9 SD from their mean are dropped. Then

| Result | Definition |
|---|---|
| `signal_V` | mean of the kept amplitudes: **the value used for calibration and results** |
| `cycles`, `cycles_rejected` | amplitudes kept / dropped |
| `cycle_sd_V`, `sem_V` | SD of the amplitudes, SD/√cycles |
| `snr` | `signal_V / sem_V` |
| `led_on_V`, `led_off_V` | mean level with the LED on / off |
| `dark_mean_V`, `dark_sd_V`, `dark_sd_LSB` | dark phase |
| `dark_50Hz_V` | 50 Hz amplitude in the dark phase (mains pick-up) |
| `loop_sps`, `saturated` | conversions per second; conversions at full scale |

## The check: lock-in

The same data are also demodulated at the modulation frequency, over a whole number of periods
(synchronous detection, `lockin()`): amplitude `lockin_R_V` and phase `lockin_phase_deg`. For a
square wave of height A the first harmonic has amplitude 2A/π and the third harmonic one third of
the first, so for a photodiode that follows the LED:

| Check | Expected | Meaning when it is off |
|---|---|---|
| `lockin_over_onoff` = R₁·π/2 / `signal_V` | ≈ 1 | the waveform is not square: slow response, saturation, or a disturbance at 13 Hz |
| `R3_over_R1` | ≈ 0.33 | lower: the edges are rounded (response too slow for 13 Hz) |

`frog-selftest`, `frog-cal` and the service log print `lock-in/ON-OFF` for every reading.

## frog-locktest

One reading with all raw data, for checking a new build, choosing the load resistor or changing
the timing:

```bash
frog-locktest --led chl -o test1          # or --led turb; --freq 17 for another frequency
```

It stops the field program while it runs. Output (`test1.xlsx` with the `[diag]` extra, otherwise
`test1_<sheet>.csv`):

| Sheet | Content |
|---|---|
| `Summary` | settings and every result above |
| `Raw_dark`, `Raw_warmup`, `Raw_mod` | every conversion: time, LED state, time from the last edge, ADC code, volts |
| `Cycle_amps` | ON − OFF amplitude of every cycle |
| `Folded` | modulation data folded on one period (52 phase bins): the average waveform |

and `test1.png`: the raw trace of three periods and the folded waveform. The folded waveform should
be a clean square; rounded edges longer than the guard time mean the photodiode responds too
slowly. In photoconductive mode the time constant is R_L × junction capacitance: with
R_L = 1 MΩ it is well below 1 ms. A larger R_L gives more signal but a slower response.

## Settings

All timing values are in the settings (`f_mod`, `duty`, `t_dark`, `t_warmup`, `t_mod`,
`guard_s`, `z_reject`; see [2-raspberry-setup.md](2-raspberry-setup.md#5-settings)) and are
stored with each calibration. Changing them requires a new calibration.
