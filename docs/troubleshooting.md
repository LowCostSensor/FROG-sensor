# Troubleshooting

Most checks start from `frog-selftest` (cuvette with clean water, cap on) and the live log
`journalctl --user-unit=frog -f`.

| Symptom | Likely cause | Check / fix |
|---|---|---|
| LCD blank at power-on | field program not running, LCD wiring, contrast | `systemctl --user status frog`; `i2cdetect -y 3` should show 27; turn the contrast trimmer on the backpack |
| LCD lit, but only blocks | contrast, or wrong address | contrast trimmer; `i2cdetect -y 3` shows 3f → `"lcd_addr": 63` |
| `i2cdetect -y 1` very slow, nothing found | SDA/SCL shorted or stuck low | check the ADS1115 header for solder bridges; with power off, measure SDA/SCL to GND |
| `i2cdetect -y 1` fast but no 48 | ADS1115 not powered, SDA/SCL swapped, ADDR not at GND | VDD to pin 1 (3V3), GND, SDA pin 3, SCL pin 5, ADDR pin 9 |
| `frog-selftest`: `signal` ≈ 0 on both, `dark` high (near 3 V) | photodiode leads swapped (diode forward-biased) | cathode → pin 17 (3V3), anode → A0, R_L (1 MΩ) from A0 to pin 34 (GND) ([1-build.md](1-build.md#8--wiring)) |
| `signal` close to 0 on one channel | LED not switching | LED polarity (long lead = +), 220 Ω resistor, GPIO pin (18 chl, 23 turb); LED tip pushed fully in |
| `signal` close to 0 on both, `dark` near 0 | photodiode or A0 not connected, no 3V3 on the cathode | wire from A0 to the anode; cathode to pin 17; R_L from A0 to GND |
| `only N usable cycles` error | too few conversions per cycle | `loop` in the self test; I²C at 400 kHz ([setup](2-raspberry-setup.md), section 2); nothing else using bus 1 |
| `lock-in/ON-OFF` far from 1 | waveform not square | run `frog-locktest` and look at the folded waveform ([5-measurement-protocol.md](5-measurement-protocol.md)) |
| large `dark_50Hz_V`, noisy dark | mains pick-up | power from a power bank, not a mains charger; keep the photodiode wire short and away from the Pi |
| `SAT` flag / `SATURATED` | input above the ±0.512 V range | stray light (cap off, lid open); with the cap on and the brightest standard, R_L = 470 kΩ and calibrate again; `ads_pga` must be 4 |
| blank much higher than usual | dirty or scratched cuvette, wet outside, light leak | clean/replace the cuvette, cap on, lid screws tight |
| readings drift during a session | cuvette condensation, particles settling, temperature | dry the cuvette, read promptly, keep the instrument out of the sun |
| `Chl>range` | above the highest standard | dilute with DI water, or calibrate to a higher standard |
| `cal: none` at start-up | no calibration file | `frog-cal` ([3-calibration.md](3-calibration.md)) |
| nothing on ThingSpeak | upload off, no key, offline | `thingspeak.enabled` and `api_key` in `~/FROG/frog_config.json`; the queue in `~/FROG/results/upload_queue.jsonl` empties when online |
| wrong date in results | no network since power-on (`clock_synced = 0`) | connect to Wi‑Fi once per session, or note the time by hand |
| service does not start at boot | linger off | `sudo loginctl enable-linger fww` |
| `frog-*: command not found` | PATH not updated after `pipx ensurepath` | log out and in again |
