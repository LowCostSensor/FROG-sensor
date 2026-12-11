# 2 · Raspberry Pi setup (from zero)

For a Raspberry Pi Zero 2 W with Raspberry Pi OS Lite (64-bit). You need a micro-SD card (8 GB or
more), a PC with an SD reader and a Wi‑Fi network. Build the hardware first:
[1-build.md](1-build.md).

## 1. Operating system

1. On the PC, install **Raspberry Pi Imager** (raspberrypi.com/software) and start it.
2. *Device:* Raspberry Pi Zero 2 W · *OS:* Raspberry Pi OS (other) → **Raspberry Pi OS Lite (64-bit)**
   · *Storage:* the SD card.
3. *Edit settings* (OS customisation):
   - hostname: `frog` (one name per instrument if you build several: `frog1`, `frog2`, …)
   - username **`fww`** and a password (the guides use `fww`)
   - Wi‑Fi name, password and country
   - time zone
   - *Services:* **enable SSH** (password authentication)
4. Write the card, put it in the Pi, power the Pi from the PWR port. The first boot takes a few
   minutes.
5. From the PC (same Wi‑Fi), open a terminal (PowerShell on Windows) and connect:

   ```bash
   ssh fww@frog.local
   ```

   If `frog.local` is not found, take the Pi's IP address from your router and use `ssh fww@<ip>`.

6. Update the system:

   ```bash
   sudo apt update && sudo apt full-upgrade -y
   sudo reboot
   ```

The Pi Zero has no real-time clock: the date is set from the network (NTP) when Wi‑Fi is
available. Every result records whether the clock was synchronised (`clock_synced`).

## 2. I²C buses

FROG uses two I²C buses, so that the ADC has a bus to itself during the lock-in acquisition:

| Bus | Pins | Device | Address |
|---|---|---|---|
| 1 (hardware) | GPIO 2 / 3 | ADS1115 | 0x48 |
| 3 (software) | GPIO 17 / 27 | LCD 1602 + PCF8574 | 0x27 |

Edit the boot configuration:

```bash
sudo nano /boot/firmware/config.txt
```

and make sure these three lines are present (add them at the end; `Ctrl+O` Enter to save,
`Ctrl+X` to exit):

```
dtparam=i2c_arm=on
dtparam=i2c_arm_baudrate=400000
dtoverlay=i2c-gpio,bus=3,i2c_gpio_sda=17,i2c_gpio_scl=27
```

- `i2c_arm=on` enables bus 1.
- `400000` runs bus 1 at 400 kHz (ADS1115 *fast mode*, see its datasheet). At the default
  100 kHz the I²C traffic takes a larger part of each conversion and fewer samples fit in each
  modulation period.
- `i2c-gpio` creates bus 3 on GPIO 17/27 for the LCD.

Reboot and check:

```bash
sudo reboot
# log in again, then
sudo apt install -y i2c-tools
i2cdetect -y 1     # 48 = ADS1115
i2cdetect -y 3     # 27 = LCD
```

- **Nothing at 48:** check VDD (pin 1, 3V3), GND, SDA (pin 3), SCL (pin 5) and ADDR to GND.
- **Nothing at 27:** check the LCD wires (pins 2, 11, 13, 14). Some backpacks use 0x3F: set
  `"lcd_addr": 63` in the settings (section 5).
- **`i2cdetect -y 1` very slow, or every address shown:** SDA or SCL is shorted or stuck low
  (often a solder bridge on the ADS1115 header).

## 3. Firmware

The firmware is on PyPI as [`frog-sensor`](https://pypi.org/project/frog-sensor/). `pipx` installs it
with its Python packages in a separate environment:

```bash
sudo apt install -y pipx python3-dev
pipx install frog-sensor
pipx ensurepath                 # adds ~/.local/bin to PATH: log out and in again
```

Put a cuvette of clean water in the well, cap on, then:

```bash
frog-selftest                   # both channels: signal, noise, lock-in check
frog-service install            # start the field program at every power-on
```

| Command | What it does |
|---|---|
| `frog-selftest` | hardware self test of both channels |
| `frog-locktest` | one detailed lock-in acquisition, saved as a spreadsheet + plot ([5-measurement-protocol.md](5-measurement-protocol.md)) |
| `frog-cal` | calibration with standards, over SSH ([3-calibration.md](3-calibration.md)) |
| `frog-field` | field program, normally started by the service ([4-field-use.md](4-field-use.md)) |
| `frog-service install` / `uninstall` / `status` | the boot service |

`frog-selftest`, `frog-locktest`, `frog-cal` and `frog-field` accept `--simulate` to run without
hardware, e.g. on a PC (`frog-field --simulate` needs Linux or macOS). `frog-selftest`, `frog-cal`
and `frog-locktest` stop the boot service while they use the hardware and restart it at the end.

For the spreadsheet output of `frog-locktest` install the optional packages too (without them it
writes CSV files):

```bash
pipx install "frog-sensor[diag]"      # or, if already installed: pipx inject frog-sensor pandas openpyxl matplotlib
```

Upgrade with `pipx upgrade frog-sensor`, then `frog-service install` again to restart the field
program on the new version. Calibration and results in `~/FROG/` are kept.

The user needs to be in the `gpio` and `i2c` groups. The user created by the Imager already is.

<details><summary>Without pipx (from a git checkout)</summary>

```bash
sudo apt install -y git python3-pip python3-dev
git clone https://github.com/LowCostSensor/FROG-sensor
cp -r FROG-sensor/firmware ~/FROG/firmware
pip3 install --break-system-packages -r ~/FROG/firmware/requirements.txt
python3 ~/FROG/firmware/frog_core.py        # = frog-selftest
bash ~/FROG/firmware/install.sh             # = frog-service install
```

The other commands are `python3 frog_cal.py`, `python3 frog_field.py` and
`python3 frog_locktest.py` in the same folder. Don't use both installs at once: the boot service
runs whichever was installed last.
</details>

## 4. Start at power-on

`frog-service install` installs `frog.service` as a systemd **user** service, which needs no sudo.
To start it at boot without anyone logging in, *linger* must be enabled once:

```bash
sudo loginctl enable-linger fww
```

Useful commands:

```bash
systemctl --user status frog          # running?
systemctl --user stop frog            # free the hardware (frog-selftest, -cal, -locktest do it by themselves)
systemctl --user start frog
systemctl --user disable frog         # do not start at boot
journalctl --user-unit=frog -f        # live log: every reading with signal, noise and lock-in check
```

**Upgrading a v2.0.0 unit:** v2.1.0 replaces `Chl_measure.py` and `Chl_calibration.py`. If the
old scripts are started by cron or another service, remove that entry first (`crontab -e`), so the
two programs do not drive the LEDs at the same time. Check the wiring against the pin table in
[1-build.md](1-build.md#8--wiring) and calibrate again: the lock-in signal is not on the same scale
as the v2.0.0 signal.

## 5. Settings

The defaults are built into the firmware (and listed in `firmware/frog_config.json`). To change a
setting, create `~/FROG/frog_config.json` with only the keys you change, for example
`{"lcd_addr": 63}`. `frog-selftest` prints which config file is used. Restart the service after a
change: `systemctl --user restart frog`.

| Key | Default | Meaning |
|---|---|---|
| `led_gpio` | `{"chl": 18, "turb": 23}` | 430 nm star LED, 820 nm LED (BCM numbers) |
| `button_gpio`, `long_press_s` | 24, 3.0 | button to GND (internal pull-up); hold time for a new blank |
| `i2c_bus`, `ads_addr`, `ads_channel` | 1, 72 (0x48), 0 | ADS1115 bus, address, input A0 |
| `ads_pga` | 4 | ADS1115 range: 0 ±6.144, 1 ±4.096, 2 ±2.048, 3 ±1.024, **4 ±0.512**, 5 ±0.256 V (4 goes with R_L = 1 MΩ, see the [hardware README](../hardware/frog2/README.md#wiring)) |
| `ads_dr` | 7 | ADS1115 data rate: 7 = 860 SPS |
| `f_mod`, `duty` | 13.0 Hz, 0.5 | LED modulation |
| `t_dark`, `t_warmup`, `t_mod` | 2.0, 2.0, 5.0 s | dark, discarded warm-up, analysed modulation |
| `guard_s` | 0.003 s | conversions this close to an LED edge are not used |
| `z_reject` | 2.9 | cycle amplitudes beyond ±2.9 SD are dropped |
| `repeats` | 3 | readings averaged per solution in `frog-cal` |
| `lcd_bus`, `lcd_addr` | 3, 39 (0x27) | LCD |
| `thingspeak` | disabled | upload, see below |
| `cal_file`, `res_file`, `log_dir`, `queue_file` | `~/FROG/...` | file locations |

`ads_pga`, `f_mod` and the timings are stored with every calibration. If you change them,
calibrate again.

### ThingSpeak (optional)

Results can be sent to a [ThingSpeak](https://thingspeak.mathworks.com) channel. Create a channel
with two fields (chlorophyll-a, turbidity), copy its **Write API key**, and put it **only** in
`~/FROG/frog_config.json` on the Pi:

```json
{"thingspeak": {"enabled": true, "api_key": "YOUR_WRITE_API_KEY"}}
```

Never commit this file or paste the key into the repository. Results taken offline are queued in
`~/FROG/results/upload_queue.jsonl` and sent, with their original time, when the network is back (one update every
15 s, the limit of a free ThingSpeak account). Field numbers can be changed with `field_chl` and
`field_turb`. A channel without a calibration sends its signal in volts.
