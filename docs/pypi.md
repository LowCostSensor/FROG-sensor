# frog-sensor

Firmware for **FROG**, a low-cost fluorometer for chlorophyll-a fluorescence and turbidity in
fresh water. It runs on a Raspberry Pi Zero 2 W with an ADS1115 ADC, a Hamamatsu S1223‑01
photodiode behind an RG‑630 long-pass filter, a 430 nm LED (chlorophyll-a), an 820 nm LED
(turbidity, 90° scattering), a 16×2 LCD and one button.

Each reading modulates the LED at 13 Hz and measures the ON−OFF difference cycle by cycle
(lock-in detection), so room light, dark offsets and slow drift cancel.

Hardware, build guide and documentation: **https://github.com/LowCostSensor/FROG-sensor**

## Install (on the Raspberry Pi)

```bash
sudo apt install -y pipx python3-dev
pipx install frog-sensor
pipx ensurepath          # then log out and in again
```

Set up the I²C buses first, as in the
[setup guide](https://github.com/LowCostSensor/FROG-sensor/blob/main/docs/2-raspberry-setup.md).

## Commands

| Command | What it does |
|---|---|
| `frog-selftest` | hardware self test of both channels: signal, noise, lock-in check |
| `frog-locktest` | one lock-in acquisition with all raw data, saved as a spreadsheet + plot ([protocol](https://github.com/LowCostSensor/FROG-sensor/blob/main/docs/5-measurement-protocol.md)) |
| `frog-cal` | calibration with standards, over SSH ([guide](https://github.com/LowCostSensor/FROG-sensor/blob/main/docs/3-calibration.md)) |
| `frog-field` | field program: button + LCD ([guide](https://github.com/LowCostSensor/FROG-sensor/blob/main/docs/4-field-use.md)) |
| `frog-service install` | start the field program at every power-on (systemd user service) |

`frog-selftest`, `frog-locktest`, `frog-cal` and `frog-field` accept `--simulate` to run without
hardware, for example on a PC. Calibration, results and logs are kept in `~/FROG/`. Settings can be
overridden in `~/FROG/frog_config.json`. `pipx install "frog-sensor[diag]"` adds pandas, openpyxl
and matplotlib for the `frog-locktest` spreadsheet and plot.

## Upgrade

```bash
pipx upgrade frog-sensor
frog-service install       # restart the field program on the new version
```

## Citation

Cirrone R. G., Vesprini F., González Ó., Boldrini A., Polvani A., Liu X., Witter A., Galgani L.,
Loiselle S. A. Toward scalable freshwater monitoring: an open-source sensor for chlorophyll-a
fluorescence and turbidity. *Environ. Sci.: Adv.* **2026**, 5, 2587–2596.
[doi:10.1039/d6va00290k](https://doi.org/10.1039/d6va00290k)

License: GPL-3.0.
