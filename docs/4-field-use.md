# 4 · Field use

No PC needed. Switch the instrument on (USB power bank into the PWR port). The field program starts
by itself when the Pi has booted (`frog-service install`, [2-raspberry-setup.md](2-raspberry-setup.md)).

## Take with you

Charged power bank, the cap, two or more clean four-window 10 mm cuvettes, deionised (DI) water,
lint-free tissue, a bottle for rinsing.

## One button

| LCD | Do |
|---|---|
| `FROG 2.1.0` / `cal: chl,turb` | start-up: version and calibrated channels (`none` = signals in mV only) |
| `Blank: DI water` / `press = measure` | cuvette with **DI water**, cap on, **short press** |
| `Measuring Chl-a` → `Measuring Turbid` / `do not open` | wait, do not open the cap (about 20 s) |
| `Blank chl …mV` / `turb … mV` | the blank of this session, shown for 3 s |
| `Sample: press` / `hold 3s = blank` | cuvette with the **sample**, cap on, **short press** |
| `Chl 12.3 ug/L` / `Turb 25.1 NTU` | result; it stays until the next press |
| `Chl>range …` | above the highest calibration standard: dilute with DI water and read again |
| **hold 3 s** (`Release button`) | new blank |

A reading takes about 20 s: for each channel 2 s dark, 2 s warm-up and 5 s of modulation at
13 Hz.

The blank is read at the start of every session, as in the paper, to check that the instrument
works before the samples. It is stored with every result (`blank_chl_V`, `blank_turb_V`); the
concentrations come from the calibration. A blank that differs much from earlier sessions points
to a dirty or scratched cuvette, light leaks or a fault ([troubleshooting.md](troubleshooting.md)).

## Good readings

- Fill the cuvette to the same height every time, no bubbles; dry and wipe the outside.
- Always the same cuvette the same way round, and the **cap on**: the room light reaches the
  photodiode otherwise.
- Measure soon after sampling and out of direct sun.
- Read each sample twice: two results far apart mean bubbles, particles settling, or a wet
  cuvette.

## Results

Every result is a row of `~/FROG/results/results.csv`:

| Column | Meaning |
|---|---|
| `seq`, `datetime`, `clock_synced` | number, Pi time, 1 if the clock was set from the network since power-on |
| `chl`, `chl_unit`, `chl_flag` | concentration; flag `>range`, `no cal` or `SAT` |
| `chl_signal_V`, `chl_sem_V` | lock-in signal and its standard error (V) |
| `turb`, `turb_unit`, `turb_flag`, `turb_signal_V`, `turb_sem_V` | same for turbidity |
| `blank_chl_V`, `blank_turb_V` | blank of the session |
| `dark_V` | photodiode level with the LEDs off |
| `f_mod`, `cal_date`, `fw` | modulation frequency, calibration dates, firmware version |

Every single reading (blank and sample, all lock-in figures) is also logged in `~/FROG/logs/` as
JSON lines.

Copy the results to the PC (from a PowerShell or terminal on the PC):

```bash
scp fww@frog.local:FROG/results/results.csv .
```

or take the SD card out and read it on a PC.

`clock_synced = 0` means the Pi had no network since power-on, so `datetime` may be wrong. The Pi
Zero has no clock battery: write the time of sampling in your field notes when you are offline.

With ThingSpeak enabled ([setup](2-raspberry-setup.md#thingspeak-optional)), results are uploaded
when Wi‑Fi is available and queued while offline.

## Switching off

Wait until a result or `Sample: press` is shown (not `Measuring`), then unplug the power bank.
To be safe for the SD card, shut down first over SSH: `sudo poweroff`.
