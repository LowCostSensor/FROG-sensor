# Changelog

## 2.1.0 – 2026-12-11

New enclosure, new firmware, first release on PyPI (`frog-sensor`).

### Hardware (enclosure v2.0.1, `hardware/frog2/`)
- New compact enclosure: 84.8 × 75.3 × 44 mm (63.1 mm with the cap), 62 cm³ of PLA instead of
  101.5 cm³ (−39 %).
- Removable printed optical block: 430 nm star LED in a clamped mount, 820 nm LED and S1223‑01
  photodiode as close to the cuvette as possible, RG‑630 filter in a slot with clearance
  (Ø 13.1 × 1.4 mm). Keys held by the lid, no screws in the optical path.
- Cuvette inserted from the top through a collar in the lid, closed by a slip-on cap.
- 16×2 LCD and button in the lid; status LEDs removed.
- Photodiode in photoconductive mode (reverse bias from the Pi 3.3 V) with a 1 MΩ load resistor,
  so the gain no longer depends on the ADS1115 input; ADS1115 range ±0.512 V.
- Parametric CadQuery script, STEP/STL/3MF exports, pilot plate for a fit test.

### Firmware (`firmware/`)
- Lock-in measurement: LED modulated at 13 Hz, ON−OFF amplitude cycle by cycle with a 3 ms guard
  after each edge, ±2.9 SD rejection of cycle amplitudes; synchronous demodulation as a check.
  ADS1115 single-shot at 860 SPS.
- Two channels with separate linear calibrations: chlorophyll-a (GPIO 18) and turbidity (GPIO 23).
- Field program with one button and the LCD: session blank, samples, results in CSV and JSON
  logs; start at power-on as a systemd user service.
- `frog-cal` (calibration over SSH), `frog-selftest`, `frog-locktest` (raw data and plot).
- ThingSpeak upload optional and off by default; the key lives only in the user's config file;
  offline queue.
- Every command runs with `--simulate` without hardware.
- Pin map and wiring changed: see `docs/1-build.md`.

### Documentation
- Build guide with drawings, Raspberry Pi setup from scratch, calibration, field use, measurement
  protocol, troubleshooting; PDF versions in `docs/pdf/`, one per guide and the whole manual.

### Removed
- v2.0.0 scripts moved to `legacy/v2.0.0/`, with the ThingSpeak key removed.

## v.2.0.0

Version described in Cirrone et al., *Environ. Sci.: Adv.* 2026, 5, 2587–2596.
