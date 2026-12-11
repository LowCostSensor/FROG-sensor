# FROG firmware (v2.1.0)

Python 3 for the Raspberry Pi Zero 2 W. Installed with `pipx install frog-sensor`
([setup](../docs/2-raspberry-setup.md)), or run from this folder.

| File | Command | What it does |
|---|---|---|
| `frog_core.py` | `frog-selftest` | hardware (ADS1115, LEDs, button, LCD), lock-in acquisition and analysis, calibration file, results, ThingSpeak queue, self test |
| `frog_field.py` | `frog-field` | field program: blank, samples, LCD; started by the service |
| `frog_cal.py` | `frog-cal` | calibration with standards over SSH |
| `frog_locktest.py` | `frog-locktest` | one acquisition with all raw data (xlsx/CSV + png) |
| `frog_service.py` | `frog-service` | install / uninstall / status of `frog.service` (systemd user service) |
| `frog_config.json` | | the default settings (reference copy) |
| `install.sh` | | `frog-service install` for a git checkout |
| `requirements.txt` | | packages for a git checkout |

The measurement is described in [5-measurement-protocol.md](../docs/5-measurement-protocol.md).

## Without hardware

```bash
pip install numpy
python frog_core.py --simulate          # = frog-selftest --simulate
python frog_locktest.py --simulate -o test
python frog_cal.py --simulate
python frog_field.py --simulate         # Linux/macOS: Enter = short press, l + Enter = long press
```

Set `FROG_HOME` to a scratch folder so simulated calibrations and results do not mix with real
ones (default `~/FROG`).

## Files written

| Path | Content |
|---|---|
| `~/FROG/frog_config.json` | your settings (only the keys you change) |
| `~/FROG/calibration/frog_cal.json` | calibration of both channels |
| `~/FROG/results/results.csv` | one row per sample |
| `~/FROG/results/upload_queue.jsonl` | results waiting for ThingSpeak |
| `~/FROG/logs/YYYYMMDD.jsonl` | every reading with all lock-in figures |

## Previous version

The v2.0.0 scripts (`Chl_measure.py`, `Chl_calibration.py`; Savitzky–Golay smoothing, as in the
paper) are in [`legacy/v2.0.0/`](../legacy/v2.0.0/).
