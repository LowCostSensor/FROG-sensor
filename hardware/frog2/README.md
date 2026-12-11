# FROG 2 – hardware (enclosure v2.0.1)

Build guide with drawings: [docs/1-build.md](../../docs/1-build.md).

<p align="center"><img src="renders/01_open_iso.png" width="420" alt="FROG v2.0.1, open">
<img src="renders/04_section_optical_plane.png" width="420" alt="Section through the optical plane"></p>

84.8 × 75.3 × 44 mm (63 mm with the cap), 62 cm³ of PLA, 8 printed parts. The cuvette goes in from
the top through a collar in the lid; the slip-on cap closes it. The 430 nm star LED and the 820 nm
LED face the cuvette from opposite sides, the photodiode looks at it at 90° through the RG‑630
filter. All keys and clips are held by the lid: no screws in the optical path.

## Bill of materials

| Qty | Part | Notes |
|---|---|---|
| 1 | Raspberry Pi Zero 2 W | with a 2 × 20 male header |
| 1 | microSD card ≥ 8 GB | Raspberry Pi OS Lite 64-bit |
| 1 | 5 V USB power bank + micro-USB cable | the paper used 5000 mAh |
| 1 | ADS1115 16-bit ADC breakout | I²C 0x48; header soldered **pins up** |
| 1 | Hamamatsu S1223‑01 Si PIN photodiode | TO‑5 |
| 1 | Long-pass filter SCHOTT RG‑630, Ø 12.5 × 1 mm | Edmund Optics |
| 1 | 430 nm LED on a 20 mm star board (SMD) | chlorophyll-a excitation |
| 1 | 820 nm LED, 5 mm | turbidity |
| 2 | 220 Ω resistor | one in series with each LED |
| 1 | load resistor R_L, **1 MΩ, 1 %, metal film**, 1/4 W | from the photodiode anode (A0) to GND |
| 1 | LCD 1602 with I²C backpack (PCF8574, 0x27) | e.g. Freenove I²C LCD 1602 |
| 1 | 6 × 6 mm tactile switch | |
| 1 | Cuvette, 10 mm path, **four clear windows** (12.5 × 12.5 × 46 mm outer) | PMMA, quartz or glass |
| 7 | M3 heat-set insert (Ø 4 × 6 mm) | 2 front posts of the base, 3 block bottom, 2 block star side |
| 3 | M3 × 8 countersunk screw | optical block → base, from below |
| 2 | M3 × 6 cylinder-head screw | star clamp → block |
| 2 | M3 × 6 countersunk screw | lid → front posts |
| 4 | M2 × 10 countersunk screw | lid → LCD corners → base posts |
| 4 | M2 × 5 screw | Pi Zero 2 W → standoffs (self-tapping into 1.7 mm holes) |
| 2 | M2.5 × 6 screw | ADS1115 → standoffs (self-tapping into 2.2 mm holes) |
| 2 | M2 × 4 screw | button carrier → lid |
| 18 | Female–female Dupont wires, 20 cm | ADS1115 6 (incl. A0 → anode), LCD 4, LEDs 4, button 2, photodiode cathode 1, R_L to GND 1 |
| – | heat-shrink tube | over the resistors and solder joints |
| – | black matte PLA | 62 cm³ of parts (77 g if printed solid); the inside of the box is part of the optics: black and matte only |

Costs of the main parts (paper, Table 1): Pi Zero 2 W $19.80, ADS1115 $14.95, S1223‑01 $15.24,
RG‑630 filter $39.42; the whole v2.0.0 instrument cost $99.05.

## Printing

- Plate: `cad/frog2_plate.3mf` (all 8 parts, oriented). `cad/frog2_pilot_plate.3mf`
  prints only the optical block, star clamp, keys and cap, to check the fit of the cuvette, filter, LEDs and
  photodiode before printing the rest.
- Black matte PLA, 0.4 mm nozzle, 0.20 mm layers, 4 walls, 15 % gyroid infill (settings of PRATICO 3),
  **tree supports** enabled in the slicer.
- **Cuvette well:** the cuvette must slide in without force and without play (0.25 mm clearance per
  side, `CUV_CLR`). Don't sand the well: sanding makes it shiny.
- **Filter slot:** Ø 13.1 × 1.4 mm for a Ø 12.5 × 1 mm filter (`FILT_SLOT_D`, `FILT_SLOT_T`), so
  filters at the tolerance limit still fit.

## Wiring

One wire per Raspberry Pi pin; pin numbers are physical header pins (pin 1 = 3V3, at the SD-card
end).

<p align="center"><img src="../../docs/images/build/build_08_wiring.png" width="760" alt="Wiring"></p>

| Part | Pin | Raspberry Pi | Note |
|---|---|---|---|
| ADS1115 | VDD | pin 1 (3V3) | not 5 V |
| | GND | pin 6 | |
| | SDA | pin 3 (GPIO 2) | I²C bus 1, 400 kHz |
| | SCL | pin 5 (GPIO 3) | |
| | ADDR | pin 9 (GND) | address 0x48 |
| | A0 | – | to the photodiode anode |
| S1223‑01 photodiode | cathode | pin 17 (3V3) | reverse bias (photoconductive mode) |
| | anode | – (ADS1115 A0) | |
| R_L | anode end | – (photodiode anode / A0) | soldered on the anode lead |
| | other end | pin 34 (GND) | |
| LCD 1602 + PCF8574 | VCC | pin 2 (5V) | |
| | GND | pin 14 | |
| | SDA | pin 11 (GPIO 17) | software I²C bus 3 |
| | SCL | pin 13 (GPIO 27) | |
| 430 nm star LED | + | pin 12 (GPIO 18) | 220 Ω in series |
| | − | pin 20 (GND) | |
| 820 nm LED | + (long lead) | pin 16 (GPIO 23) | 220 Ω in series |
| | − (short lead) | pin 25 (GND) | |
| Button | one pin | pin 18 (GPIO 24) | internal pull-up |
| | diagonal pin | pin 30 (GND) | |

- **Photodiode, photoconductive mode:** the cathode sits at 3.3 V, so the diode is reverse-biased;
  the photocurrent flows through R_L to GND and A0 reads I_ph × R_L (positive in the light).
- **Why R_L = 1 MΩ with the ADS1115 at ±0.512 V (`ads_pga` 4):** without R_L the only path from A0
  to GND is the ADS1115 input, whose impedance is a typical value that changes with the range
  (10 MΩ at ±6.144 V, 6 MΩ at ±4.096 V, 100 MΩ at ±0.512 V; ADS1115 datasheet) and with
  temperature. At ±0.512 V that input is about 100 times R_L, so the 1 % resistor sets the gain.
  A0 never exceeds 0.512 V without the `SATURATED` flag, so the photodiode always keeps at least
  2.8 V of reverse bias and a linear response. The time constant R_L × junction capacitance is
  well below 1 ms (S1223‑01: 20 pF at 20 V, more at 3.3 V), against a 3 ms guard after each LED edge.
- **If `SATURATED` appears** on the brightest standard with the cap on, use R_L = 470 kΩ and
  calibrate again.
- **LCD pull-ups:** the PCF8574 backpack pulls SDA/SCL up to 5 V while GPIO 17/27 are 3.3 V pins.
  It works in practice (as in PRATICO 3); a bidirectional level shifter removes the risk.
- **Why two I²C buses:** the ADS1115 has bus 1 to itself during the lock-in acquisition, and no Pi
  pin carries two wires.

## CAD files (`cad/`)

| File | Content |
|---|---|
| `frog2_plate.3mf` | all printable parts on one plate, oriented (print with tree supports) |
| `frog2_pilot_plate.3mf` | optical block, star clamp, pd_key, ir_key, cap (fit test) |
| `step/frog2_*.step` | the 8 parts: base, lid, optical_block, cap, star_clamp, pd_key, ir_key, button_carrier |
| `stl/frog2_*.stl` | the same parts as STL |
| `frog2_summary.json` | dimensions, volumes, optical distances, interference check of the last build |
| `frog2_enclosure.py` | parametric CadQuery script that generates all of the above (parameters at the top) |
| `render_frog2.py` | renders in `renders/` |

The full assembly with the electronics (`frog2_assembly.step`, 35 MB) is attached to the GitHub
release instead of the repository.

### Rebuilding

The STEP, STL and 3MF files above are ready to use; rebuilding is only needed to change the design.

```bash
pip install cadquery trimesh manifold3d networkx rtree scipy vtk
FROG_COMP_DIR=/path/to/step_models FROG_PRATICO_ASM=/path/to/pratico3_assembly.step python frog2_enclosure.py
```

The script places the vendor STEP models of the star LED board, photodiode, ADS1115 and Pi Zero
2 W to build the assembly and check every part against them. These models are not redistributed
here: download them from the manufacturers into the folder `FROG_COMP_DIR` (the paths expected are
in the `comp_*` functions). The LCD model is taken from the PRATICO 3 assembly
(`FROG_PRATICO_ASM`, in the [PRATICO-sensor](https://github.com/LowCostSensor/PRATICO-sensor)
repository). The 820 nm LED, filter, cuvette and button are modelled in the script. Output goes to
`out/` (`--out` to change it).
