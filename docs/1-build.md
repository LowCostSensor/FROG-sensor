# 1 · Build FROG

Parts list, print settings and the full wiring table:
[hardware/frog2/README.md](../hardware/frog2/README.md). Time: about 2 h, plus printing.

**Tools:** soldering iron (also for the heat-set inserts), solder, heat-shrink tube, Phillips/hex
drivers for M2 and M3, small side cutters, tweezers.

## 0 · Printed parts

<p align="center"><img src="images/build/build_00_parts.png" width="760" alt="Printed parts"></p>

- Print `hardware/frog2/cad/frog2_plate.3mf` in **black matte PLA**, with **tree supports** enabled in the slicer. The inside of
  the box is part of the optics: use black, matte filament only.
- Slide the cuvette into the optical block: it must go in and out without force and without play.
  **Do not sand the well:** sanding makes it shiny.

## 1 · Heat-set inserts

<p align="center"><img src="images/build/build_01_inserts.png" width="760" alt="7 M3 heat-set inserts"></p>

- **7 × M3 inserts:** 2 in the front posts of the base, 3 in the bottom of the optical block,
  2 in the star side of the block (they hold the star clamp).
- Iron at about 200 °C. Press each insert in straight and flush with the surface, then let it cool.

## 2 · Filter, photodiode, photodiode key

<p align="center"><img src="images/build/build_02_photodiode.png" width="760" alt="Filter, photodiode and key"></p>

- **A** · Drop the RG‑630 filter (12.5 × 1 mm) into its slot from the top. Hold it by the edge.
- **B** · Push the S1223‑01 photodiode in from the front, window first, until it stops. The filter
  slot has a little play on purpose.
- **C** · Drop the `pd_key` over the photodiode flange. The two leads pass through its notch.

## 3 · 820 nm LED

<p align="center"><img src="images/build/build_03_ir_led.png" width="760" alt="820 nm LED and IR key"></p>

- Push the 5 mm LED into its bore from the right side until the flange stops. The tip must
  **not** come out into the well: the cuvette slides in front of it.
- Drop the `ir_key` behind the flange. The leads pass through its notch. **Long lead = +.**

## 4 · 430 nm star LED

<p align="center"><img src="images/build/build_04_star_led.png" width="760" alt="Star LED and clamp"></p>

- ⚠ **First solder two wires** to the + and − pads of the star (about 15 cm). They leave the
  chamber through the slot on top of the block.
- Star into the round pocket from the left, LED toward the cuvette. It rests on the small ring in
  front of it (the nose ring stops the star face; the solder pads stay free around it).
- Star clamp on top, **2 × M3×6** into the inserts. Tighten until the plate touches the block: the
  star is held without play.

## 5 · Optical block into the base

<p align="center"><img src="images/build/build_05_block_in_base.png" width="760" alt="Optical block into the base"></p>

- Set the block on its three round pads in the base (the countersunk holes go through them).
- Fix it **from below: 3 × M3×8 countersunk**.

## 6 · Raspberry Pi and ADS1115

<p align="center"><img src="images/build/build_06_pi_ads.png" width="760" alt="Pi Zero 2 W and ADS1115"></p>

- **ADS1115:** solder its header with the **pins up** (pointing away from the board, on the
  component side). Two standoffs in the base: **2 × M2.5×6** (self-tapping into the 2.2 mm holes).
- **Pi Zero 2 W:** GPIO header toward the optical block, power port (PWR) at the opening in the
  back wall. **4 × M2×5.**

## 7 · Button

<p align="center"><img src="images/build/build_07_button.png" width="760" alt="Button in the carrier under the lid"></p>

- Solder one wire to two **diagonal** pins of the 6 × 6 mm switch (diagonal pins are always
  switched; side-by-side pins can be shorted together inside).
- Switch into the carrier, carrier under the lid: **2 × M2×4**. The switch top comes out flush with
  the lid.

## 8 · Wiring

<p align="center"><img src="images/build/build_08_wiring.png" width="760" alt="Wiring to the Raspberry Pi GPIO header"></p>

- **One wire per Pi pin.** Female–female Dupont wires for the ADS1115 and the LCD; for the LEDs,
  the button and the photodiode cut a female–female wire in half and solder the bare end.
  Pin 1 is the end of the header nearest the SD card.
- **LEDs:** a **220 Ω resistor in the + lead** of each LED, covered with heat-shrink tube. The
  430 nm star goes to GPIO 18 (pin 12), the 820 nm LED to GPIO 23 (pin 16).
- **Photodiode (photoconductive mode, reverse-biased from the Pi 3.3 V):** **cathode → 3V3**
  (Pi pin 17), **anode → ADS1115 A0**, and the load resistor **R_L = 1 MΩ from the anode to GND**
  (Pi pin 34). Solder R_L on the anode lead together with the A0 wire, cover the joint with
  heat-shrink tube. The photocurrent flows through R_L, so A0 reads I_ph × R_L and goes
  positive in the light. With the leads swapped the diode conducts forward: A0 sits high
  (about 3.3 V minus a diode drop) whatever the light, and the signal is about 0.
- **ADS1115:** VDD to **3V3** (pin 1), not 5 V. ADDR to GND: address 0x48.
- **LCD:** on GPIO 17/27 (software I²C bus 3, set up in [2-raspberry-setup.md](2-raspberry-setup.md)), so the
  ADS1115 has bus 1 to itself and no Pi pin carries two wires. The backpack pulls SDA/SCL up to
  5 V while GPIO 17/27 are 3.3 V pins: it works in practice (same as PRATICO 3); a bidirectional
  level shifter removes the risk.
- Keep all wires away from the light path; the star wires go up and over the block.

| Part | Pin | Raspberry Pi |
|---|---|---|
| ADS1115 | VDD · GND · SDA · SCL · ADDR | pin 1 (3V3) · pin 6 · pin 3 (GPIO 2) · pin 5 (GPIO 3) · pin 9 (GND) |
| ADS1115 | A0 | photodiode anode (and R_L) |
| LCD 1602 + PCF8574 | VCC · GND · SDA · SCL | pin 2 (5V) · pin 14 · pin 11 (GPIO 17) · pin 13 (GPIO 27) |
| 430 nm star LED | + (via 220 Ω) · − | pin 12 (GPIO 18) · pin 20 |
| 820 nm LED | + long lead (via 220 Ω) · − | pin 16 (GPIO 23) · pin 25 |
| Button | pin · diagonal pin | pin 18 (GPIO 24) · pin 30 |
| S1223‑01 photodiode | cathode · R_L (other end) | pin 17 (3V3) · pin 34 (GND) |

## 9 · LCD and lid

<p align="center"><img src="images/build/build_09_close.png" width="760" alt="LCD on the posts, lid on top"></p>

- LCD on the four posts, display up. Lid on top; the collar of the well comes through the round
  hole.
- **4 × M2×10** through the lid and the LCD corners into the posts, **2 × M3×6** at the front.

## 10 · Ready

<p align="center"><img src="images/build/build_10_ready.png" width="760" alt="Cuvette in the well, cap on, USB power"></p>

- Cuvette in the well, **cap on for every reading.** 5 V USB power bank into the PWR port at the
  back. When the Pi has booted, the LCD shows `FROG 2.1.0` and the calibrated channels.

## First power-on check

After the software setup ([2-raspberry-setup.md](2-raspberry-setup.md)), with a cuvette of clean
water and the cap on:

```bash
i2cdetect -y 1          # 48 = ADS1115
i2cdetect -y 3          # 27 = LCD
frog-selftest           # both channels: signal, noise, lock-in check
```

What to look for in `frog-selftest`:

| Line | Good build | If not |
|---|---|---|
| `signal` of both channels | positive and stable from run to run | near 0 on both with a high `dark` level: photodiode leads swapped (step 8); near 0 on one: LED wire, resistor or GPIO pin |
| `lock-in/ON-OFF` | close to 1.000 | far from 1: the photodiode does not follow the LED square wave (see [5-measurement-protocol.md](5-measurement-protocol.md)) |
| `loop` | conversions per second actually reached (the ADS1115 maximum is 860) | far below: check that I²C bus 1 runs at 400 kHz ([setup](2-raspberry-setup.md)) |
| `SATURATED` | never shown | light above the ±0.512 V range: cap on, lid closed; if it persists, R_L = 470 kΩ ([hardware README](../hardware/frog2/README.md#wiring)) |

<sub>Drawings rendered from the CAD by [`images/build/make_figures.py`](images/build/make_figures.py).</sub>
