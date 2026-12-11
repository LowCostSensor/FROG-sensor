# FROG – low-cost fluorometer for chlorophyll-a and turbidity

FROG is an open-source, portable optical sensor for phytoplankton biomass in fresh water. It
measures chlorophyll-a fluorescence (430 nm excitation, RG‑630 long-pass filter) and turbidity
(820 nm, 90° scattering) in a 10 mm cuvette, with a Hamamatsu S1223‑01 photodiode, a 16-bit
ADS1115 ADC and a Raspberry Pi Zero 2 W in a 3D-printed enclosure. Results are shown on the LCD,
saved on the SD card and, optionally, uploaded to ThingSpeak. It is designed for community
(citizen-science) freshwater monitoring.

<p align="center">
  <img src="docs/images/frog2_exploded.png" width="560" alt="FROG v2.1.0, exploded view">
  <img src="hardware/frog2/renders/02_closed_iso.png" width="300" alt="FROG v2.1.0 enclosure, closed">
</p>
<p align="center"><em>FROG v2.1.0: 84.8 × 75.3 × 44 mm, powered from a USB power bank.
Build guide: <a href="docs/1-build.md">docs/1-build.md</a> · <a href="docs/pdf/FROG_v2.1.0_manual.pdf">full manual (PDF)</a>.</em></p>

**Build your own FROG.** We can support the assembly of FROG sensors for research or educational
purposes. Users only need to cover component and shipping costs. Contact below.

## Versions

| | v2.0.0 | **v2.1.0** (current) |
|---|---|---|
| Status | Published (paper below), release [v.2.0.0](https://github.com/LowCostSensor/FROG-sensor/releases/tag/v.2.0.0) | New enclosure and firmware |
| Enclosure | 106.5 × 97.5 × 58 mm, 101.5 cm³ of PLA | 84.8 × 75.3 × 44 mm, 62 cm³ of PLA (−39 %); removable optical block, cuvette from the top under a cap |
| Optics | LEDs and photodiode on prototyping boards, 5 mm slits | star LED, 820 nm LED and photodiode as close to the cuvette as possible, no slits |
| Signal | dark baseline, LED on, Savitzky–Golay smoothing, ±2.9 SD outliers | 13 Hz LED modulation, ON−OFF per cycle (lock-in), ±2.9 SD outliers |
| Interface | button, display, 3 status LEDs | button + 16×2 LCD |
| Software | `legacy/v2.0.0/` | `firmware/`, `pipx install frog-sensor` |

The v2.0.0 scripts are kept in [`legacy/v2.0.0/`](legacy/v2.0.0/); the exact files of the paper are
frozen in the v.2.0.0 release.

## Getting started

| Step | Guide | PDF |
|---|---|---|
| 1. **Build it:** print the enclosure, mount the optics, wire the Pi | [docs/1-build.md](docs/1-build.md) | [PDF](docs/pdf/FROG_1_build_guide.pdf) |
| 2. **Set up the Raspberry Pi:** OS, I²C, firmware (`pipx install frog-sensor`), start at power-on | [docs/2-raspberry-setup.md](docs/2-raspberry-setup.md) | [PDF](docs/pdf/FROG_2_raspberry_setup.pdf) |
| 3. **Calibrate:** standards, fit, checks | [docs/3-calibration.md](docs/3-calibration.md) | [PDF](docs/pdf/FROG_3_calibration.pdf) |
| 4. **Measure in the field:** button, LCD messages, results file | [docs/4-field-use.md](docs/4-field-use.md) | [PDF](docs/pdf/FROG_4_field_use.pdf) |
| How a reading is made | [docs/5-measurement-protocol.md](docs/5-measurement-protocol.md) | [PDF](docs/pdf/FROG_5_measurement_protocol.pdf) |
| Problems | [docs/troubleshooting.md](docs/troubleshooting.md) | [PDF](docs/pdf/FROG_6_troubleshooting.pdf) |

**All guides in one file, to print or read offline:**
[FROG v2.1.0 manual (PDF)](docs/pdf/FROG_v2.1.0_manual.pdf).

## Repository map

| Folder | Content |
|---|---|
| [`firmware/`](firmware/) | v2.1.0 software: lock-in core, field program, calibration, lock-in test, boot service |
| [`hardware/frog2/`](hardware/frog2/) | enclosure v2.0.1 CAD (STEP, STL, 3MF, parametric CadQuery script), bill of materials, wiring |
| [`Component_datasheets/`](Component_datasheets/) | component datasheets |
| [`docs/`](docs/) | build, setup, calibration, field and protocol guides; drawings; PDF versions in [`docs/pdf/`](docs/pdf/) (`docs/make_pdfs.py`) |
| [`legacy/v2.0.0/`](legacy/v2.0.0/) | v2.0.0 measurement and calibration scripts |
| `Open_data.xlsx` | data of the paper |

## Performance

Published for v2.0.0 (Cirrone et al. 2026): linear chlorophyll-a response over 1–100 µg/L
(R² 0.987–0.999), LOD 0.12 µg/L and LOQ 0.28 µg/L, mean relative bias below 15 % within
6–100 µg/L; turbidity with mean relative bias below 12 % within 10–150 NTU, LOQ 7.28 NTU;
calibration slope variability below 9 % RSD over three months; in vivo agreement with a benchtop
spectrofluorometer R² = 0.95.

v2.1.0 has new optics and a new signal processing. Every instrument is calibrated with its own
standards ([docs/3-calibration.md](docs/3-calibration.md)); to validate a new instrument, follow
the procedure described in the paper.

## Citation

If you use FROG, please cite:

> Cirrone, R. G., Vesprini, F., González, Ó., Boldrini, A., Polvani, A., Liu, X., Witter, A.,
> Galgani, L., & Loiselle, S. A. (2026). Toward scalable freshwater monitoring: an open-source
> sensor for chlorophyll-a fluorescence and turbidity. *Environmental Science: Advances*, 5,
> 2587–2596. https://doi.org/10.1039/d6va00290k

GitHub shows the citation from [`CITATION.cff`](CITATION.cff) under "Cite this repository".

## About

Monitoring and maintaining functioning freshwater habitats is increasingly challenging, despite
the widespread implementation of European and international freshwater quality monitoring
frameworks. With the complexities of climate change, there is a need for data with higher spatial
and temporal resolution. In this context, citizen science initiatives have emerged as a valuable
complement to official monitoring programs. These initiatives are particularly important in small
river basins and remote rural areas, where data from environmental agencies is often sparse or
unavailable. However, concerns regarding the reliability and consistency of citizen-generated data
persist, highlighting the need for novel technological solutions capable of improving the quality
of in situ measurements collected by volunteers.

FROG is a low-cost fluorometer for field measurements of phytoplankton biomass, through the
measurement of chlorophyll-a, with turbidity measured on the same sample and automated online
data upload. This open-source device aims to advance monitoring by integrating optical sensing
with IoT connectivity and citizen science. We welcome collaborations and contributions from
researchers, developers, and citizen science groups.

## License

GNU General Public License v3.0. See [LICENSE](LICENSE).

## Contact

Riccardo Gaetano Cirrone – riccardogaetano.cirrone@unipa.it
