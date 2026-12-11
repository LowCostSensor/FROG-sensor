# FROG v2.0.0 scripts

The measurement and calibration scripts of the version described in the paper (Cirrone et al.,
*Environ. Sci.: Adv.* 2026), kept for reference. They are replaced by the v2.1.0 firmware in
[`firmware/`](../../firmware/); the exact files of the paper are frozen in the
[v.2.0.0 release](https://github.com/LowCostSensor/FROG-sensor/releases/tag/v.2.0.0).

| File | What it does |
|---|---|
| `Chl_measure.py` | one reading (`python3 Chl_measure.py <GPIO>`): ADS1115 for 3 s, Savitzky–Golay smoothing, ±2.9 SD outliers, concentration, CSV, ThingSpeak |
| `Chl_calibration.py` | calibration with standards |

The ThingSpeak key has been removed from `Chl_measure.py`: put your own Write API key in
`THINGSPEAK_API_KEY` if you run it, and never commit it.
