"""
FROG 2 - parametric enclosure (CadQuery 2.x)                     v2.0.1
==========================================================================

Chlorophyll-a fluorescence + turbidity sensor (Cirrone et al., Environ. Sci.: Adv. 2026, 5, 2587).
Structure taken from PRATICO 3 (base + lid + removable optical block + light-tight cap),
optics follow the fDOM v3.1 principle: emitter and detector as close to the cuvette as possible,
no slits that cut the light reaching the sample.

All dimensions in mm. World frame: X = width (left -> right, seen from the user), Y = depth
(front -> back), Z = up. Origin = outer front-left-bottom corner of the base.

Top view (user at the bottom):

    +-----------------------------------------------------+  back wall (micro-USB PWR)
    |          [ LCD 1602 window ]  (RPi Zero 2 W below)  |
    |-----------------------------------------------------|
    |  [star 430]=>| cuvette |<=[IR 820]    [ADS1115]      |  optical zone
    |              |  PD +   |               (button, 3 status LEDs on the lid)
    |              | RG-630  |                              |
    +-----------------------------------------------------+  front wall

Optics (both LEDs at 90 deg to the photodiode, as in the paper):
  * 430 nm LED on a 20 mm star (-X). The star drops into a slot from the top and its face rests on a
    10 mm "nose" ring around the LED (the solder pads stay free in the chamber around the nose).
    No slit: the nose bore is the only aperture.
  * 820 nm 5 mm LED (+X) in a bore, dome 0.3 mm behind the well face, flange held by a drop-in clip.
  * S1223-01 photodiode (-Y) behind the RG-630 filter (12.5 x 1 mm) in a drop-in slot (0.3 radial, 0.4 axial play),
    the filter floats between the 0.8 mm well wall and the PD window. Flange held by a drop-in clip.
  * All clips / keys are retained by the lid: no screws in the optical path.
  * The cuvette goes in from the top through a collar in the lid; a slip-on cap closes it.
    Nothing is screwed on the cuvette compartment.

Parameter status tags (see PARAM_STATUS): STEP = measured on the vendor STEP model,
USER = given by the user, PRATICO3 = value used on the printed PRATICO 3, FDOM = value used on fDOM,
DESIGN = free design choice, TO_CONFIRM = placeholder that must be checked before printing.

Run:  python frog2_enclosure.py --out out
"""
import argparse
import json
import math
import os

import cadquery as cq

HERE = os.path.dirname(os.path.abspath(__file__))
# Vendor STEP models (not in this repository): S1223-01, ADS1115, Raspberry Pi Zero 2 W, 20 mm star LED.
# The LCD model is read from the PRATICO 3 assembly STEP (github.com/LowCostSensor/PRATICO-sensor).
COMP_DIR = os.environ.get("FROG_COMP_DIR", os.path.join(HERE, "components"))
PRATICO_ASM = os.environ.get("FROG_PRATICO_ASM", os.path.join(COMP_DIR, "pratico3_assembly.step"))

# ============================================================================
# PARAMETERS
# ============================================================================
P = dict(
    # --- shell (PRATICO 3) ------------------------------------------------------
    WALL=1.6, FLOOR=1.6, LID_T=1.6, CORNER_R=3.0,
    IN_X=81.6,            # LCD PCB 80 + 0.8 per side
    IN_Y_BACK=36.5,       # LCD / Pi zone depth (LCD PCB is 36)
    H_TOTAL=44.0,         # base + lid; set by Pi header + Dupont + LCD stack (PRATICO 3)

    # --- cuvette ---------------------------------------------------------------
    CUV=12.5, CUV_H=46.0, CUV_CLR=0.25,
    PROTRUDE=16.0,        # cuvette above the lid top (10 mm grippable above the collar)
    BEAM_ABOVE_SEAT=15.0, # optical axis above the cuvette outer bottom
    COLLAR_H=6.0, WELL_WALL=1.2,
    WELL_X=18.6, WELL_Y=22.75,   # well centre, world coordinates (clamp back 2.1 from the wall)

    # --- optical block mounting -----------------------------------------------
    PAD_H=1.2, PAD_D=8.0, BLOCK_LID_CLR=0.4, TOP_GAP=0.3,

    # --- 430 nm LED on 20 mm star (-X side) -------------------------------------
    STAR_T=1.64,          # STEP
    STAR_DOME=2.21,       # STEP: star face -> dome top
    # LED mount + clamp replicated from fDOM v2.2.1 (led_mount_exc / led_clamp_exc), integrated in the block
    EXC_WALL=0.8,         # FDOM v2.2 LEDB_FRONT_22: front wall between solder chamber and well
    SOLDER_D=3.5,         # FDOM: free chamber in front of the star for the solder joints + wires laid flat
    LED_POCKET_D=21.5,    # FDOM (USER): star pocket that fitted the real star, open at the rear
    CLAMP_T=2.5,          # FDOM clamp plate
    CLAMP_BOSS=1.5,       # FDOM CLAMP_BOSS_IN: clamp boss inside the pocket, its face = star back face
    STAR_PRELOAD=0.1,     # boss face 0.1 mm past the star back: the clamp presses the star on the nose
    LEDB_W=27.0,          # FDOM 23.0, +4: clamp screw heads (6.2) stay inside the plate, upper screw under the lid
    CLAMP_SCR=((-10.0, -9.4), (10.0, 9.4)),   # (dy, dz) from the axis; FDOM (-8,-11.5)/(8,+14.5) hits the lid here
    CLAMP_INS_D=6.5,      # FDOM M3_INS_D (insert 5.7 long + 0.8)
    CLAMP_CB=(6.2, 1.8),  # FDOM counterbore for the M3 head in the clamp
    WIRE_CH_W=10.0,       # FDOM: wire channel up from the chamber (open at the top here: the box is dark)
    NOSE_OD=10.0,         # front stop for the star face, inside the pads (STEP: nearest pad corner r = 5.35)
    NOSE_ID=7.6,          # the only aperture on the excitation side (no slit)
    HOUSING_WALL=1.2,

    # --- 820 nm 5 mm LED (+X side) -------------------------------------------
    IR_BORE=5.15, IR_FLANGE_D=6.2, IR_FLANGE_T=1.0,
    IR_LEN=8.7,           # USER datasheet drawing: flange 1.0 + 7.7 to the tip, body 5.0, flange 5.8
    IR_TIP_GAP=0.3,       # dome tip behind the well face
    IR_LEAD_PITCH=2.54,

    # --- detector: S1223-01 + RG-630 (-Y side) ----------------------------------
    PD_CAN_D=8.1, PD_CAN_H=3.55, PD_FL_D=9.1, PD_FL_T=0.55, PD_LEAD_PITCH=5.08,   # STEP
    PD_BORE=9.5,          # centres the PD on its flange
    PD_TAB_D=11.0,        # FDOM: pocket for the TO-5 tab on the flange
    PD_WALL=0.8,          # well wall in front of the filter
    AP_DET=9.0,           # aperture in that wall (filter clear 12.5, PD window 5.9)
    FILT_D=12.5, FILT_T=1.0,     # paper: RG-630, 12.5 mm, 1 mm
    FILT_SLOT_D=13.1,     # = FILT_D + 2 x 0.30 (fDOM FILT_CLR: radial clearance of the filter pocket)
    FILT_SLOT_T=1.4,      # = FILT_T + 0.4: axial play, the filter floats between wall and PD window

    # --- drop-in clips --------------------------------------------------------
    CLIP_T=1.6, CLIP_SLOT_T=1.75, CLIP_BEHIND=1.2, LEAD_NOTCH=1.6,

    # --- LCD 1602 + PCF8574 backpack (PRATICO 3, from the STEP) ---------------
    LCD_PCB=(80.0, 36.0, 1.7), LCD_HOLE=(37.8, 15.8),
    LCD_BEZEL_X=(-35.65, 35.65), LCD_BEZEL_Z=(-12.0, 14.8),
    LCD_STANDOFF=3.0, LCD_POST_D=6.0,

    # --- Raspberry Pi Zero 2 W (PRATICO 3 placement, 20.5 mm into the back zone) --
    RPI_HOLES=(29.0, 11.5), RPI_CX_IN=40.5, RPI_INTO_BACK=20.5,
    RPI_STANDOFF=2.5, RPI_PCB_T=1.6, PWR_CUT=(12.0, 8.0),

    # --- ADS1115 (Adafruit #1085, STEP; header soldered pins UP) ---------------
    ADS_X0=44.0,          # board left edge (world)
    ADS_Y_HDR=31.0,       # header row (world y), toward the back: frees the front strip under the button/LEDs
    ADS_STANDOFF=4.0, ADS_HOLE_PILOT=2.2,

    # --- lid controls -------------------------------------------------------------
    BTN_H=5.0, BTN_BODY=6.2, BTN_HOLE=6.6, BTN_POS=(44.0, 9.5), CARRIER_T=1.6,
    STATUS_LED_D=5.0, STATUS_LED_LEN=8.7, STATUS_LED_OUT=1.5,   # same 5 mm drawing as the IR LED
    STATUS_LED_POS=(),    # v0.3: status LEDs removed (user); e.g. ((58.0, 9.5), (65.0, 9.5), (72.0, 9.5)) to restore

    # --- fasteners ------------------------------------------------------------
    INSERT_D=4.0, INSERT_L=6.0, M3_CLR=3.4, M3_HEAD=6.3,
    M2_CLR=2.4, M2_HEAD=4.0, M2_PILOT=1.7,
    FRONT_POSTS=((3.5, 3.5), (78.1, 3.5)), FRONT_POST_D=7.0,

    # --- Dupont keep-outs -------------------------------------------------------
    DUPONT_L=14.5, WIRE_BEND=6.0, LEAD_KO=5.0,

    # --- cap ------------------------------------------------------------------
    CAP_CLR=0.3, CAP_WALL=1.6, CAP_ROOF=1.6, CAP_HEADROOM=1.5,
)

PARAM_STATUS = {
    "CUV_H": ("USER", "46 mm confirmed"),
    "BEAM_ABOVE_SEAT": ("USER", "15 mm confirmed; needs >= ~2 mL in a 10 mm cuvette"),
    "LED_POCKET_D": ("USER", "fDOM v2.2: 21.5 fitted the real star (20.8 did not)"),
    "SOLDER_D": ("FDOM", "3.5 mm as fDOM v2.2.1 led_mount_exc (user: replicate the fDOM mount)"),
    "CLAMP_SCR": ("DESIGN", "fDOM positions moved: the fDOM upper screw (dz +14.5) would be above the lid"),
    "LEDB_W": ("DESIGN", "fDOM 23.0 + 4.0 for the moved clamp screws (heads inside the plate, insert 0.97 from the pocket)"),
    "NOSE_OD": ("DESIGN", "not in fDOM: axial front stop for the star (the fDOM pocket has none)"),
    "IR_LEN": ("USER", "datasheet drawing sent by the user: 5.0 body, 5.8 x 1.0 flange, 7.7 flange top -> tip, leads 0.5 sq at 2.54"),
    "AP_DET": ("DESIGN", "aperture in front of the filter"),
    "FILT_SLOT_D": ("DESIGN", "FILT_D + 0.6: same radial clearance as fDOM (FILT_CLR 0.30); filter tolerance not in the datasheet"),
    "FILT_SLOT_T": ("DESIGN", "FILT_T + 0.4: thin FDM slots print narrow; check on the pilot print"),
    "ADS_X0": ("DESIGN", ""),
    "BTN_H": ("TO_CONFIRM", "6x6 tact switch height (Gikfun); plunger sticks out BTN_H - 3.5"),
    "STATUS_LED_POS": ("USER", "status LEDs not needed any more (v0.3): no holes in the lid"),
    "ADS_Y_HDR": ("USER", "header soldered pins up (confirmed); board moved to the back of the optical zone"),
}


class G:
    """Derived geometry (world coordinates)."""

    def __init__(s, p):
        s.p = p
        W = s.W = p["WALL"]
        s.F = p["FLOOR"]
        s.Z_TOP = p["H_TOTAL"]
        s.Z_LIDB = s.Z_TOP - p["LID_T"]
        s.Z_BLK = s.F + p["PAD_H"]
        s.BLK_TOP = s.Z_LIDB - p["TOP_GAP"]
        s.SEAT_Z = s.Z_TOP + p["PROTRUDE"] - p["CUV_H"]
        s.BEAM = s.SEAT_Z + p["BEAM_ABOVE_SEAT"]
        s.xc, s.yc = p["WELL_X"], p["WELL_Y"]
        s.WH = p["CUV"] / 2 + p["CUV_CLR"]                # well half width (6.5)
        s.TW = s.WH + p["WELL_WALL"]                       # tower half width (7.7)
        s.Z_COLLAR = s.Z_TOP + p["COLLAR_H"]
        # --- excitation side (-X) ---
        s.x_wall = s.xc - s.WH - p["EXC_WALL"]             # outer face of the 0.8 wall
        s.x_star = s.x_wall - p["SOLDER_D"]                # star face (= nose end)
        s.x_starb = s.x_star - p["STAR_T"]                 # star back
        s.x_mrear = s.x_starb - p["CLAMP_BOSS"]            # LED mount rear face (fDOM chain)
        s.x_hous = s.x_mrear - p["CLAMP_T"]                # clamp back face = most -X point of the block
        s.chamber_floor = s.BEAM - p["LED_POCKET_D"] / 2
        s.hous_hw = p["LEDB_W"] / 2
        s.emit_x = s.x_star + 0.77                         # STEP: package top of the base
        # --- IR side (+X) ---
        s.ir_tip = s.xc + s.WH + p["IR_TIP_GAP"]
        s.ir_fl_back = s.ir_tip + p["IR_LEN"]
        s.ir_fl_front = s.ir_fl_back - p["IR_FLANGE_T"]
        s.ir_clip0 = s.ir_fl_back
        s.ir_clip1 = s.ir_clip0 + p["CLIP_SLOT_T"]
        s.x_irface = s.ir_clip1 + p["CLIP_BEHIND"]
        s.ir_hw = p["IR_FLANGE_D"] / 2 + 1.0 + p["HOUSING_WALL"]     # housing half width
        # --- detector side (-Y) ---
        s.y_pdwall = s.yc - s.WH - p["PD_WALL"]            # filter front face
        s.y_filt1 = s.y_pdwall - p["FILT_SLOT_T"]          # filter slot back
        s.y_pdwin = s.y_filt1                              # PD window at the slot back (filter has axial play)
        s.y_pdfl = s.y_pdwin - p["PD_CAN_H"] - p["PD_FL_T"]  # flange back
        s.y_clip0 = s.y_pdfl
        s.y_clip1 = s.y_clip0 - p["CLIP_SLOT_T"]
        s.y_pdface = s.y_clip1 - p["CLIP_BEHIND"]
        s.pd_hw = p["FILT_SLOT_D"] / 2 + p["HOUSING_WALL"]
        # --- zones ---
        s.y_front_end = s.yc + s.hous_hw + 1.0             # back of the optical zone (world)
        s.IN_Y_FRONT = round(s.y_front_end - W, 1)
        s.IN_Y = s.IN_Y_FRONT + p["IN_Y_BACK"]
        s.OUT_X = p["IN_X"] + 2 * W
        s.OUT_Y = s.IN_Y + 2 * W
        # block screws (M3 from below into inserts)
        s.block_screws = [(s.x_mrear + 3.6, s.yc + 8.5),         # boss (d 7) stays inside the mount
                          (s.x_mrear + 3.6, s.yc - 8.5),
                          ((s.xc + s.WH + s.x_irface) / 2 + 1.0, s.yc)]
        # LCD (same height chain as PRATICO 3)
        s.lcd_cx = W + p["IN_X"] / 2
        s.lcd_cy = W + s.IN_Y_FRONT + p["IN_Y_BACK"] / 2
        s.lcd_front = s.Z_LIDB - p["LCD_STANDOFF"]
        s.lcd_back = s.lcd_front - p["LCD_PCB"][2]
        # Pi
        s.rpi_cx = W + p["RPI_CX_IN"]
        s.rpi_cy = W + s.IN_Y_FRONT + p["RPI_INTO_BACK"]
        s.rpi_pcb_bot = s.F + p["RPI_STANDOFF"]
        # ADS1115 (STEP frame rotated 180 deg about Z: header row at the back)
        s.ads_tx = p["ADS_X0"] + 25.4
        s.ads_ty = p["ADS_Y_HDR"]
        s.ads_pcb_bot = s.F + p["ADS_STANDOFF"]
        s.ads_holes = [(s.ads_tx - 0.0, s.ads_ty - 12.45), (s.ads_tx - 22.86, s.ads_ty - 12.45)]
        # buttons: body top flush with the lid top (PRATICO 3)
        s.carrier_top = s.Z_TOP - 3.5
        s.carrier_bot = s.carrier_top - p["CARRIER_T"]
        s.plunger_out = p["BTN_H"] - 3.5
        # status LEDs: tip STATUS_LED_OUT above the lid, flange against the holder tube bottom
        s.sled_tube_bot = s.Z_TOP + p["STATUS_LED_OUT"] - p["STATUS_LED_LEN"]

    def lcd_holes_w(s):
        hx, hz = s.p["LCD_HOLE"]
        return [(s.lcd_cx + sx * hx, s.lcd_cy - sz * hz) for sx in (-1, 1) for sz in (-1, 1)]

    def i2o(s, xi, yi):
        return xi + s.W, yi + s.W


# ============================================================================
# helpers
# ============================================================================
def box(x0, y0, z0, dx, dy, dz):
    return cq.Workplane("XY").box(dx, dy, dz, centered=False).translate((x0, y0, z0))


def bx(x0, x1, y0, y1, z0, z1):
    return box(min(x0, x1), min(y0, y1), min(z0, z1), abs(x1 - x0), abs(y1 - y0), abs(z1 - z0))


def rbox(x0, y0, z0, dx, dy, dz, r):
    b = cq.Workplane("XY").box(dx, dy, dz, centered=False)
    if r > 0:
        b = b.edges("|Z").fillet(r)
    return b.translate((x0, y0, z0))


def cyl_z(x, y, z0, h, d):
    return cq.Workplane("XY").circle(d / 2).extrude(h).translate((x, y, z0))


def cyl_x(x0, x1, y, z, d):
    return cq.Workplane("YZ").circle(d / 2).extrude(x1 - x0).translate((x0, y, z))


def cyl_y(y0, y1, x, z, d):
    # XZ workplane normal is -Y: extrude negative to go +Y
    return cq.Workplane("XZ").circle(d / 2).extrude(-(y1 - y0)).translate((x, y0, z))


def tear_x(x0, x1, y, z, d):
    """Horizontal hole along X with a 45 deg roof (prints without support)."""
    r = d / 2
    k = r / math.sqrt(2)
    c = cq.Workplane("YZ").circle(r).extrude(x1 - x0)
    t = cq.Workplane("YZ").polyline([(-k, k), (k, k), (0, r * math.sqrt(2))]).close().extrude(x1 - x0)
    return c.union(t).translate((x0, y, z))


def tear_y(y0, y1, x, z, d):
    r = d / 2
    k = r / math.sqrt(2)
    c = cq.Workplane("XZ").circle(r).extrude(-(y1 - y0))
    t = cq.Workplane("XZ").polyline([(-k, k), (k, k), (0, r * math.sqrt(2))]).close().extrude(-(y1 - y0))
    return c.union(t).translate((x, y0, z))


def cone_x(x0, x1, y, z, d0, d1):
    s = cq.Solid.makeCone(d0 / 2, d1 / 2, x1 - x0, cq.Vector(x0, y, z), cq.Vector(1, 0, 0))
    return cq.Workplane().add(s)


def countersink(x, y, z_top, d_clear, d_head, depth_total):
    h_cone = (d_head - d_clear) / 2
    cone = cq.Solid.makeCone(d_clear / 2, d_head / 2, h_cone, cq.Vector(x, y, z_top - h_cone),
                             cq.Vector(0, 0, 1))
    thru = cyl_z(x, y, z_top - depth_total - 0.1, depth_total + 0.2, d_clear)
    return thru.union(cq.Workplane().add(cone))


def countersink_bottom(x, y, d_clear, d_head, depth_total):
    h_cone = (d_head - d_clear) / 2
    ext = 0.5
    cone = cq.Solid.makeCone(d_head / 2 + ext, d_clear / 2, h_cone + ext, cq.Vector(x, y, -ext),
                             cq.Vector(0, 0, 1))
    thru = cyl_z(x, y, -0.1, depth_total + 0.2, d_clear)
    return thru.union(cq.Workplane().add(cone))


# ============================================================================
# OPTICAL BLOCK
# ============================================================================
def make_block(g):
    p = g.p
    xc, yc, Z0, T = g.xc, g.yc, g.Z_BLK, g.BLK_TOP
    WH, TW = g.WH, g.TW
    # ---------------- solid envelope ----------------
    tower = bx(g.x_wall, xc + TW, yc - TW, yc + TW, Z0, g.Z_COLLAR)
    star_h = bx(g.x_mrear, g.x_wall + 1.0, yc - g.hous_hw, yc + g.hous_hw, Z0, T)
    pd_h = bx(xc - g.pd_hw, xc + g.pd_hw, g.y_pdface, yc - TW + 0.01, Z0, T)
    ir_h = bx(xc + TW - 0.01, g.x_irface, yc - g.ir_hw, yc + g.ir_hw, Z0, T)
    blk = tower.union(star_h).union(pd_h).union(ir_h)

    # ---------------- cuvette well + lead-in chamfer ----------------
    blk = blk.cut(bx(xc - WH, xc + WH, yc - WH, yc + WH, g.SEAT_Z, g.Z_COLLAR + 1))
    blk = blk.cut(cq.Workplane().add(cq.Solid.makeLoft([
        cq.Wire.makePolygon([cq.Vector(xc + a * (WH + 0.8), yc + b * (WH + 0.8), g.Z_COLLAR + 0.01)
                             for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], close=True),
        cq.Wire.makePolygon([cq.Vector(xc + a * WH, yc + b * WH, g.Z_COLLAR - 0.8)
                             for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], close=True)], True)))

    # ---------------- excitation: fDOM LED mount (pocket open at the rear, solder chamber) + nose ----------------
    blk = blk.cut(cyl_x(g.x_mrear - 0.1, g.x_wall, yc, g.BEAM, p["LED_POCKET_D"]))
    hw = p["WIRE_CH_W"] / 2
    blk = blk.cut(bx(g.x_star, g.x_wall, yc - hw, yc + hw, g.BEAM, T + 1))          # wires leave the chamber upward
    for dy, dz in p["CLAMP_SCR"]:                                                   # clamp inserts (from the rear)
        blk = blk.cut(cyl_x(g.x_mrear - 0.1, g.x_mrear + p["CLAMP_INS_D"], yc + dy, g.BEAM + dz, p["INSERT_D"]))
    nose = cyl_x(g.x_star, g.x_wall + 0.01, yc, g.BEAM, p["NOSE_OD"]).cut(
        cyl_x(g.x_star - 0.1, g.x_wall + 0.1, yc, g.BEAM, p["NOSE_ID"]))
    blk = blk.union(nose)
    # window through the 0.8 wall, flared toward the cuvette (no slit)
    blk = blk.cut(cyl_x(g.x_wall - 0.1, g.x_wall + 0.2, yc, g.BEAM, p["NOSE_ID"]))
    blk = blk.cut(cone_x(g.x_wall + 0.1, xc - WH + 0.01, yc, g.BEAM, p["NOSE_ID"],
                         p["NOSE_ID"] + 2 * p["EXC_WALL"]))

    # ---------------- IR LED bore + flange + clip slot ----------------
    blk = blk.cut(tear_x(xc + WH - 0.1, g.ir_fl_front + 0.01, yc, g.BEAM, p["IR_BORE"]))
    blk = blk.cut(tear_x(g.ir_fl_front, g.x_irface + 0.1, yc, g.BEAM, p["IR_FLANGE_D"]))
    blk = blk.cut(bx(g.ir_clip0, g.ir_clip1, yc - g.ir_hw + p["HOUSING_WALL"],
                     yc + g.ir_hw - p["HOUSING_WALL"], g.BEAM - p["IR_FLANGE_D"] / 2 - 0.6, T + 1))

    # ---------------- detector: aperture, filter slot, PD bore, clip slot ----------------
    blk = blk.cut(cyl_y(g.y_pdwall - 0.1, yc - WH + 0.1, xc, g.BEAM, p["AP_DET"]))
    fs = cyl_y(g.y_filt1, g.y_pdwall, xc, g.BEAM, p["FILT_SLOT_D"]).union(
        bx(xc - p["FILT_SLOT_D"] / 2, xc + p["FILT_SLOT_D"] / 2, g.y_filt1, g.y_pdwall, g.BEAM, T + 1))
    blk = blk.cut(fs)
    blk = blk.cut(tear_y(g.y_pdface - 0.1, g.y_filt1 + 0.01, xc, g.BEAM, p["PD_BORE"]))
    # ring pocket for the TO-5 locating tab on the flange (STEP: r ~ 5.1, any rotation)
    blk = blk.cut(cyl_y(g.y_pdfl - 0.05, g.y_pdfl + p["PD_FL_T"] + 0.2, xc, g.BEAM, p["PD_TAB_D"]))
    cw = g.pd_hw - p["HOUSING_WALL"]
    blk = blk.cut(bx(xc - cw, xc + cw, g.y_clip1, g.y_clip0, g.BEAM - p["PD_FL_D"] / 2 - 0.8, T + 1))
    # recess on top for the bridge of the pd_key (filter tongue + clip in one part)
    blk = blk.cut(bx(xc - cw, xc + cw, g.y_clip1, g.y_pdwall, T - 1.0, T + 1))

    # ---------------- hollow underside (insert bosses are left standing) ----------------
    ir_roof = g.BEAM - p["IR_FLANGE_D"] / 2 - 0.6 - 1.2
    cores = (bx(xc - WH, xc + WH, yc - WH, yc + WH, Z0 - 0.1, g.SEAT_Z - 1.6)
             .union(bx(g.x_mrear + p["HOUSING_WALL"], g.x_wall, yc - p["LED_POCKET_D"] / 2,
                       yc + p["LED_POCKET_D"] / 2, Z0 - 0.1, g.chamber_floor - 1.2))
             .union(bx(xc - cw, xc + cw, g.y_pdface + p["HOUSING_WALL"], yc - TW - 0.8, Z0 - 0.1,
                       g.BEAM - p["PD_FL_D"] / 2 - 0.8 - 1.2))
             .union(bx(xc + TW + 0.8, g.x_irface - p["HOUSING_WALL"], yc - g.ir_hw + p["HOUSING_WALL"],
                       yc + g.ir_hw - p["HOUSING_WALL"], Z0 - 0.1, ir_roof)))
    # M3 insert bosses. The IR-side boss stands in the hollow under the IR housing, so it runs up
    # to that roof: up to v0.4 it was a loose cylinder that touched nothing.
    # Bosses are subtracted from the cores (not fused afterwards): the later fuse broke the solid in OCC.
    for i, (x, y) in enumerate(g.block_screws):
        top = Z0 + p["INSERT_L"] + 1.6
        if i == 2:
            top = max(top, ir_roof + 0.5)
        cores = cores.cut(cyl_z(x, y, Z0 - 0.2, top - Z0 + 0.2, p["INSERT_D"] + 3.0))
    blk = blk.cut(cores)
    for x, y in g.block_screws:                                     # heat-set pockets, open at the bottom
        blk = blk.cut(cyl_z(x, y, Z0 - 0.1, p["INSERT_L"] + 0.1, p["INSERT_D"]))
    return blk


def make_star_clamp(g):
    """fDOM led_clamp_exc: plate behind the mount + boss that presses the star back face; 2 x M3 into inserts."""
    p = g.p
    yc, B = g.yc, g.BEAM
    c = bx(g.x_hous, g.x_mrear, yc - g.hous_hw, yc + g.hous_hw, B - 14.5, g.BLK_TOP - 0.05)
    c = c.union(cyl_x(g.x_mrear - 0.01, g.x_starb + p["STAR_PRELOAD"], yc, B, p["LED_POCKET_D"] - 0.6))
    d, t = p["CLAMP_CB"]
    for dy, dz in p["CLAMP_SCR"]:
        c = c.cut(cyl_x(g.x_hous - 0.1, g.x_mrear + 0.1, yc + dy, B + dz, p["M3_CLR"]))
        c = c.cut(cyl_x(g.x_hous - 0.1, g.x_hous + t, yc + dy, B + dz, d))
    return c


def make_ir_key(g):
    p = g.p
    hw = g.ir_hw - p["HOUSING_WALL"] - 0.1
    z0 = g.BEAM - p["IR_FLANGE_D"] / 2 - 0.5
    k = bx(g.ir_clip0 + 0.05, g.ir_clip0 + 0.05 + p["CLIP_T"], g.yc - hw, g.yc + hw, z0, g.BLK_TOP - 0.05)
    n = p["LEAD_NOTCH"] / 2
    return k.cut(bx(g.ir_clip0 - 1, g.ir_clip1 + 1, g.yc - n, g.yc + n, z0 - 1,
                    g.BEAM + p["IR_LEAD_PITCH"] / 2 + 0.8))


def make_pd_key(g):
    """Clip behind the PD flange + tongue that closes the filter slot, joined by a bridge on top."""
    p = g.p
    xc = g.xc
    cw = g.pd_hw - p["HOUSING_WALL"] - 0.1
    T = g.BLK_TOP - 0.05
    z0 = g.BEAM - p["PD_FL_D"] / 2 - 0.7
    clip = bx(xc - cw, xc + cw, g.y_clip0 - 0.05 - p["CLIP_T"], g.y_clip0 - 0.05, z0, T)
    n = p["LEAD_NOTCH"] / 2
    clip = clip.cut(bx(xc - n, xc + n, g.y_clip1 - 1, g.y_clip0 + 1, z0 - 1,
                       g.BEAM + p["PD_LEAD_PITCH"] / 2 + 0.8))
    fw = p["FILT_SLOT_D"] / 2 - 0.15
    tongue = bx(xc - fw, xc + fw, g.y_filt1 + 0.05, g.y_pdwall - 0.1,
                g.BEAM + p["FILT_D"] / 2 + 0.1, T)
    bridge = bx(xc - cw, xc + cw, g.y_clip0 - 0.05 - p["CLIP_T"], g.y_pdwall - 0.1, T - 0.95, T)
    return clip.union(tongue).union(bridge)


# ============================================================================
# BASE / LID / CARRIER / CAP
# ============================================================================
def make_base(g):
    p = g.p
    W, F = g.W, g.F
    base = rbox(0, 0, 0, g.OUT_X, g.OUT_Y, g.Z_LIDB, p["CORNER_R"])
    base = base.cut(rbox(W, W, F, p["IN_X"], g.IN_Y, g.Z_LIDB, max(p["CORNER_R"] - W, 0.4)))
    try:
        base = base.faces("<Z").edges().chamfer(0.5)
    except Exception:
        pass
    # pads + countersunk holes for the optical block
    for x, y in g.block_screws:
        base = base.union(cyl_z(x, y, F - 0.01, p["PAD_H"] + 0.01, p["PAD_D"]))
        base = base.cut(countersink_bottom(x, y, p["M3_CLR"], p["M3_HEAD"], g.Z_BLK))
    # front corner posts with M3 inserts (lid)
    for xi, yi in p["FRONT_POSTS"]:
        x, y = g.i2o(xi, yi)
        d = p["FRONT_POST_D"]
        post = cyl_z(x, y, F - 0.01, g.Z_LIDB - F + 0.01, d)
        if x < g.OUT_X / 2:
            web = box(W - 0.4, W - 0.4, F, x - W + 0.4, y - W + 0.4, g.Z_LIDB - F)
        else:
            web = box(x, W - 0.4, F, g.OUT_X - W + 0.4 - x, y - W + 0.4, g.Z_LIDB - F)
        base = base.union(post.union(web))
        base = base.cut(cyl_z(x, y, g.Z_LIDB - p["INSERT_L"], p["INSERT_L"] + 0.1, p["INSERT_D"]))
        base = base.cut(cyl_z(x, y, g.Z_LIDB - p["INSERT_L"] - 3, 3.1, 3.0))
    # LCD posts (M2 pilots clamp lid + LCD)
    for x, y in g.lcd_holes_w():
        d = p["LCD_POST_D"]
        post = cyl_z(x, y, F - 0.01, g.lcd_back - F + 0.01, d)
        if x < g.OUT_X / 2:
            web = box(W - 0.4, y - d / 2, F, x - W + 0.4, d, g.lcd_back - F)
        else:
            web = box(x, y - d / 2, F, g.OUT_X - W + 0.4 - x, d, g.lcd_back - F)
        base = base.union(post.union(web))
        base = base.cut(cyl_z(x, y, g.lcd_back - 9, 9.1, p["M2_PILOT"]))
    # Pi standoffs
    hx, hy = p["RPI_HOLES"]
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = g.rpi_cx + sx * hx, g.rpi_cy + sy * hy
            base = base.union(cyl_z(x, y, F - 0.01, p["RPI_STANDOFF"] + 0.01, 5.0))
            base = base.cut(cyl_z(x, y, F - 1.0, p["RPI_STANDOFF"] + 1.1, p["M2_PILOT"]))
    # ADS1115 standoffs + support rib just inside the header row
    for x, y in g.ads_holes:
        base = base.union(cyl_z(x, y, F - 0.01, p["ADS_STANDOFF"] + 0.01, 5.0))
        base = base.cut(cyl_z(x, y, F - 1.0, p["ADS_STANDOFF"] + 1.1, p["ADS_HOLE_PILOT"]))
    rib_y = g.ads_ty - 2.6
    base = base.union(bx(g.ads_tx - 24.0, g.ads_tx - 1.0, rib_y - 0.6, rib_y + 0.6, F - 0.01, g.ads_pcb_bot))
    # micro-USB PWR cut-out in the back wall (PRATICO 3)
    pw, ph = p["PWR_CUT"]
    pwr_x = g.rpi_cx - 21.5
    pwr_z = g.rpi_pcb_bot + 0.8 + 1.35 + 0.8
    base = base.cut(box(pwr_x - pw / 2, g.OUT_Y - W - 0.2, max(pwr_z - ph / 2, F), pw, W + 0.4, ph))
    return base


def make_lid(g):
    p = g.p
    lid = rbox(0, 0, g.Z_LIDB, g.OUT_X, g.OUT_Y, p["LID_T"], p["CORNER_R"])
    try:
        lid = lid.faces(">Z").edges().chamfer(0.6)
    except Exception:
        pass
    ch = g.TW + p["BLOCK_LID_CLR"]
    lid = lid.cut(bx(g.xc - ch, g.xc + ch, g.yc - ch, g.yc + ch, g.Z_LIDB - 1, g.Z_TOP + 1))
    # LCD window + standoffs + backpack trimmer relief (PRATICO 3)
    bx0, bx1 = p["LCD_BEZEL_X"]
    bz0, bz1 = p["LCD_BEZEL_Z"]
    c = 0.3
    for x, y in g.lcd_holes_w():
        lid = lid.union(cyl_z(x, y, g.lcd_front, p["LCD_STANDOFF"] + 0.01, 4.8))
    lid = lid.cut(bx(g.lcd_cx + bx0 - c, g.lcd_cx + bx1 + c, g.lcd_cy - bz1 - c, g.lcd_cy - bz0 + c,
                     g.Z_LIDB - 5, g.Z_TOP + 5))
    lid = lid.cut(bx(g.lcd_cx + 35.4, g.lcd_cx + 38.6, g.lcd_cy - 9.8, g.lcd_cy + 7.0,
                     g.Z_LIDB - 0.01, g.Z_LIDB + 0.6))
    for x, y in g.lcd_holes_w():
        lid = lid.cut(countersink(x, y, g.Z_TOP, p["M2_CLR"], p["M2_HEAD"], p["LID_T"] + p["LCD_STANDOFF"]))
    for xi, yi in p["FRONT_POSTS"]:
        x, y = g.i2o(xi, yi)
        lid = lid.cut(countersink(x, y, g.Z_TOP, p["M3_CLR"], p["M3_HEAD"], p["LID_T"]))
    # button: square hole, body flush with the top; carrier bosses
    bxp, byp = p["BTN_POS"]
    hb = p["BTN_HOLE"]
    lid = lid.cut(box(bxp - hb / 2, byp - hb / 2, g.Z_LIDB - 1, hb, hb, 5))
    L = g.Z_LIDB - g.carrier_top
    for dx in (-6.5, 6.5):
        lid = lid.union(cyl_z(bxp + dx, byp, g.carrier_top, L + 0.01, 5.0))
        lid = lid.cut(cyl_z(bxp + dx, byp, g.carrier_top - 0.1, L + p["LID_T"] - 0.5, p["M2_PILOT"]))
    # status LED holders: tube under the lid, LED pushed from below until the flange stops
    for x, y in p["STATUS_LED_POS"]:
        lid = lid.union(cyl_z(x, y, g.sled_tube_bot, g.Z_LIDB - g.sled_tube_bot + 0.01,
                              p["STATUS_LED_D"] + 2.4))
        lid = lid.cut(cyl_z(x, y, g.sled_tube_bot - 0.1, g.Z_TOP - g.sled_tube_bot + 0.2,
                            p["STATUS_LED_D"] + 0.15))
    # light-path marks
    for sgn in (-1, 1):
        x = g.xc + sgn * (ch + 2.5)
        tri = (cq.Workplane("XY").polyline([(x - sgn * 1.6, g.yc), (x + sgn * 1.0, g.yc + 1.6),
                                            (x + sgn * 1.0, g.yc - 1.6)]).close()
               .extrude(0.4).translate((0, 0, g.Z_TOP - 0.4)))
        lid = lid.cut(tri)
    return lid


def make_carrier(g):
    p = g.p
    bxp, byp = p["BTN_POS"]
    car = rbox(bxp - 9.0, byp - 4.5, g.carrier_bot, 18.0, 9.0, p["CARRIER_T"], 1.5)
    for sx in (-1, 1):
        car = car.cut(box(bxp + sx * 3.0 - 0.8, byp - 3.2, g.carrier_bot - 1, 1.6, 6.4, 5))
    for sy in (-1, 1):
        y_in = byp + sy * (p["BTN_BODY"] / 2 + 0.15)
        yy = y_in if sy > 0 else y_in - 0.8
        car = car.union(box(bxp - 2.5, yy, g.carrier_top - 0.01, 5.0, 0.8, 1.5))
    for dx in (-6.5, 6.5):
        car = car.cut(cyl_z(bxp + dx, byp, g.carrier_bot - 1, 5, p["M2_CLR"]))
    return car


def make_cap(g):
    p = g.p
    inner = 2 * g.TW + 2 * p["CAP_CLR"]
    outer = inner + 2 * p["CAP_WALL"]
    h_in = (g.SEAT_Z + p["CUV_H"]) - g.Z_TOP + p["CAP_HEADROOM"]
    h = h_in + p["CAP_ROOF"]
    cap = rbox(g.xc - outer / 2, g.yc - outer / 2, g.Z_TOP, outer, outer, h, 2.0)
    cap = cap.cut(box(g.xc - inner / 2, g.yc - inner / 2, g.Z_TOP - 1, inner, inner, h_in + 1))
    try:
        cap = cap.faces(">Z").edges().fillet(1.0)
    except Exception:
        pass
    for k in range(3):                       # grip rings (PRATICO 3)
        z = g.Z_TOP + h - 5 - 2.2 * k
        ring = rbox(g.xc - outer / 2 - 1, g.yc - outer / 2 - 1, z, outer + 2, outer + 2, 0.8, 0)
        ring = ring.cut(box(g.xc - outer / 2 + 0.5, g.yc - outer / 2 + 0.5, z - 1, outer - 1.0, outer - 1.0, 3))
        cap = cap.cut(ring)
    return cap


# ============================================================================
# COMPONENTS (STEP where available) and WIRING KEEP-OUTS
# ============================================================================
def _step(path):
    return cq.importers.importStep(path)


def comp_star(g):
    s = _step(COMP_DIR + "/20mm_Star_LED_PCB/20mm Star XTE.step")
    # STEP: emits +Z, back face z = 0, flats along X (+-9.79), vertices along Y (+-10.18)
    # world: emits +X; STEP X -> world Y, STEP Y -> world Z, STEP Z -> world X
    s = s.rotate((0, 0, 0), (1, 1, 1), 120)           # X->Y, Y->Z, Z->X
    bb = s.val().BoundingBox()
    return s.translate((g.x_starb - bb.xmin, g.yc, g.BEAM))


def comp_pd(g):
    s = _step(COMP_DIR + "/Hamamatsu_S1223_01/S1223-01/3D/S1223-01.stp")
    # STEP: window at y = 0 looking +Y, body/leads toward -Y.  World: window looks +Y (to the cuvette)
    # rotate 90 deg about Y so the 2 leads (STEP x +-2.54) end up vertical (world z)
    s = s.rotate((0, 0, 0), (0, 1, 0), 90).translate((g.xc, g.y_pdwin, g.BEAM))
    # leads are bent / cut right behind the block: crop the 24 mm STEP leads to the keep-out
    return s.intersect(bx(g.xc - 10, g.xc + 10, g.y_pdface - g.p["LEAD_KO"] + 0.5, g.y_pdwin + 1,
                          g.BEAM - 10, g.BEAM + 10))


def comp_filter(g):
    # filter resting on the bottom of the slot, against the well wall
    zc = g.BEAM - (g.p["FILT_SLOT_D"] - g.p["FILT_D"]) / 2
    return cyl_y(g.y_pdwall - g.p["FILT_T"], g.y_pdwall, g.xc, zc, g.p["FILT_D"])


def comp_ir_led(g):
    p = g.p
    fl = cyl_x(g.ir_fl_front, g.ir_fl_back, g.yc, g.BEAM, 5.8)
    body = cyl_x(g.ir_tip + 2.5, g.ir_fl_front + 0.01, g.yc, g.BEAM, 5.0)
    dome = cq.Workplane().add(cq.Solid.makeSphere(2.5, cq.Vector(g.ir_tip + 2.5, g.yc, g.BEAM)))
    dome = dome.intersect(bx(g.ir_tip, g.ir_tip + 2.5, g.yc - 3, g.yc + 3, g.BEAM - 3, g.BEAM + 3))
    led = fl.union(body).union(dome)
    for dz in (-p["IR_LEAD_PITCH"] / 2, p["IR_LEAD_PITCH"] / 2):
        led = led.union(bx(g.ir_fl_back - 0.01, g.x_irface + 1.5, g.yc - 0.25, g.yc + 0.25,
                           g.BEAM + dz - 0.25, g.BEAM + dz + 0.25))
    return led


def comp_cuvette(g):
    p = g.p
    c = bx(g.xc - p["CUV"] / 2, g.xc + p["CUV"] / 2, g.yc - p["CUV"] / 2, g.yc + p["CUV"] / 2,
           g.SEAT_Z, g.SEAT_Z + p["CUV_H"])
    t = (p["CUV"] - 10.0) / 2
    return c.cut(bx(g.xc - 5, g.xc + 5, g.yc - 5, g.yc + 5, g.SEAT_Z + t, g.SEAT_Z + 70))


def comp_ads(g):
    s = _step(COMP_DIR + "/ADS1115/ADS1115/3D/ADS1115.stp")
    board = s.solids().vals()[0]                        # PCB + SMD parts (pins dropped: header is pins-up)
    b = cq.Workplane().add(board).rotate((0, 0, 0), (0, 0, 1), 180)
    b = b.translate((g.ads_tx, g.ads_ty, g.ads_pcb_bot - 0.1))
    top = g.ads_pcb_bot + 1.6
    hdr = bx(g.ads_tx - 22.86 - 1.27, g.ads_tx + 1.27, g.ads_ty - 1.27, g.ads_ty + 1.27, top, top + 2.5)
    return b.union(hdr)


def comp_rpi(g):
    s = _step(COMP_DIR + "/RaspberryPi/Raspberry_Pi_Zero_W__v1.3_/Raspberry Pi Zero 2 W.STEP")
    s = s.rotate((0, 0, 0), (1, 0, 0), 90).rotate((0, 0, 0), (0, 0, 1), 180)
    return s.translate((g.rpi_cx, g.rpi_cy, g.rpi_pcb_bot + 0.8))


def comp_rpi_header(g):
    z0 = g.rpi_pcb_bot + g.p["RPI_PCB_T"]
    y = g.rpi_cy - 11.5
    return box(g.rpi_cx - 25.6, y - 2.6, z0, 51.2, 5.2, 2.5)


def comp_lcd(g):
    """LCD 1602 + backpack taken from the PRATICO 3 assembly (same x/z chain, shifted in y)."""
    from OCP.STEPCAFControl import STEPCAFControl_Reader
    from OCP.XCAFDoc import XCAFDoc_DocumentTool
    from OCP.TDocStd import TDocStd_Document
    from OCP.TCollection import TCollection_ExtendedString
    from OCP.TDF import TDF_LabelSequence
    from OCP.TDataStd import TDataStd_Name
    doc = TDocStd_Document(TCollection_ExtendedString("doc"))
    r = STEPCAFControl_Reader()
    r.SetNameMode(True)
    r.ReadFile(PRATICO_ASM)
    r.Transfer(doc)
    st = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    labs = TDF_LabelSequence()
    st.GetFreeShapes(labs)
    root = labs.Value(1)
    ch = TDF_LabelSequence()
    st.GetComponents_s(root, ch)
    for i in range(1, ch.Length() + 1):
        n = TDataStd_Name()
        if ch.Value(i).FindAttribute(TDataStd_Name.GetID_s(), n) and n.Get().ToExtString() == "LCD1602":
            shp = cq.Shape.cast(st.GetShape_s(ch.Value(i)))
            dy = g.lcd_cy - 39.85                     # PRATICO 3 lcd_cy
            dz = g.lcd_back - 37.7                     # PRATICO 3 lcd_back
            return cq.Workplane().add(shp).translate((0, dy, dz))
    raise RuntimeError("LCD1602 not found in the PRATICO 3 assembly")


def comp_button(g):
    p = g.p
    x, y = p["BTN_POS"]
    b = p["BTN_BODY"]
    body = box(x - b / 2, y - b / 2, g.carrier_top, b, b, 3.5)
    return body.union(cyl_z(x, y, g.carrier_top + 3.5, p["BTN_H"] - 3.5, 3.5))


def comp_status_leds(g):
    p = g.p
    out = None
    for x, y in p["STATUS_LED_POS"]:
        zf = g.sled_tube_bot
        led = cyl_z(x, y, zf - 1.0, 1.0, 5.8).union(cyl_z(x, y, zf, p["STATUS_LED_LEN"] - 1.0 - 2.5, 5.0))
        led = led.union(cq.Workplane().add(cq.Solid.makeSphere(2.5, cq.Vector(x, y, zf + p["STATUS_LED_LEN"] - 1.0 - 2.5))))
        out = led if out is None else out.union(led)
    return out


def wiring_keepouts(g):
    p = g.p
    L, B, K = p["DUPONT_L"], p["WIRE_BEND"], p["LEAD_KO"]
    ko = {}
    z0 = g.rpi_pcb_bot + p["RPI_PCB_T"] + 2.5
    y = g.rpi_cy - 11.5
    ko["KO_rpi_dupont"] = box(g.rpi_cx - 25.6, y - 2.8, z0, 51.2, 5.6, L + B)
    xh = g.lcd_cx - 32.2
    ya, yb = g.lcd_cy + 2.5, g.lcd_cy + 12.7
    zt = g.lcd_back - 6.1
    ko["KO_lcd_dupont"] = box(xh - 1.6, ya - 0.3, zt - L - B, 3.2, yb - ya + 0.6, L + B)
    # ADS header (pins up): housings + wire turn
    top = g.ads_pcb_bot + 1.6 + 2.5
    ko["KO_ads_dupont"] = bx(g.ads_tx - 22.86 - 1.6, g.ads_tx + 1.6, g.ads_ty - 1.6, g.ads_ty + 1.6,
                             top, top + L + B)
    # star: wires soldered flat on the pads, leaving the chamber upward
    ko["KO_star_wires"] = bx(g.x_star + 0.2, g.x_wall - 0.2, g.yc - 4, g.yc + 4, g.BLK_TOP, g.Z_LIDB - 0.05)
    # PD leads: bent / soldered right behind the block (-Y)
    ko["KO_pd_leads"] = bx(g.xc - 4, g.xc + 4, g.y_pdface - K, g.y_pdface, g.Z_BLK, g.BEAM + 4)
    # IR LED leads: bent up right behind the block (+X)
    ko["KO_ir_leads"] = bx(g.x_irface, g.x_irface + K, g.yc - 4, g.yc + 4, g.BEAM - 3, g.Z_LIDB - 0.05)
    # button legs + wires under the carrier
    bxp, byp = p["BTN_POS"]
    # legs soldered to Dupont wires, or a female housing pushed on a leg: full housing + wire turn below the carrier
    ko["KO_button_wires"] = bx(bxp - 4.6, bxp + 4.6, byp - 3.6, byp + 3.6, g.carrier_bot - L - B, g.carrier_bot)
    # status LED leads: Dupont housings straight under each LED
    for i, (x, y) in enumerate(p["STATUS_LED_POS"]):
        zb = g.sled_tube_bot - 1.0
        ko["KO_sled_%d" % i] = bx(x - 1.6, x + 1.6, y - 2.0, y + 2.0, zb - 4 - L, zb)
    return ko


# ============================================================================
# CHECKS / EXPORT
# ============================================================================
def solid_of(wp):
    vals = wp.vals() if hasattr(wp, "vals") else [wp]
    sol = [v for v in vals if isinstance(v, (cq.Solid, cq.Compound))]
    return cq.Compound.makeCompound(sol) if len(sol) > 1 else sol[0]


_MESH = {}


def meshes(wp, tol=0.05):
    import numpy as np
    import trimesh
    key = (id(wp), tol)
    if key not in _MESH or _MESH[key][0] is not wp:      # id() is reused once an object is freed
        out = []
        for so in solid_of(wp).Solids():
            v, t = so.tessellate(tol, 0.2)
            if t:
                out.append(trimesh.Trimesh(np.array([x.toTuple() for x in v]), np.array(t)))
        _MESH[key] = (wp, out)                            # keep wp alive so its id stays unique
    return _MESH[key][1]


def interference(a, b):
    """Overlap volume (mm^3) with manifold booleans; non-watertight vendor meshes: vertices inside."""
    import trimesh
    tot = 0.0
    for ma in meshes(a):
        for mb in meshes(b):
            (a0, a1), (b0, b1) = ma.bounds, mb.bounds
            if (a1 < b0).any() or (b1 < a0).any():
                continue
            if ma.is_watertight and mb.is_watertight:
                try:
                    r = trimesh.boolean.intersection([ma, mb], engine="manifold")
                    tot += float(abs(r.volume)) if len(r.faces) else 0.0
                except Exception:
                    tot += float("nan")
            else:
                closed, other = (ma, mb) if ma.is_watertight else (mb, ma)
                if closed.is_watertight:
                    tot += float(closed.contains(other.vertices).sum())
    return tot


# pairs that are supposed to touch / overlap
ALLOWED = [{"RPi_header", "RPi_Zero_2W"}, {"LCD1602", "KO_lcd_dupont"},
           {"ADS1115", "KO_ads_dupont"}, {"IR_LED", "KO_ir_leads"},
           {"star_LED", "KO_star_wires"}, {"PD_S1223", "KO_pd_leads"},
           {"status_LEDs", "KO_sled_0"}, {"status_LEDs", "KO_sled_1"}, {"status_LEDs", "KO_sled_2"},
           # leads pass through the lead notch / bore of their clip
           {"pd_key", "PD_S1223"}, {"ir_key", "IR_LED"},
           # the clamp boss presses the star back face by STAR_PRELOAD on purpose
           {"star_clamp", "star_LED"}]


PRINT_FLIP = {"lid": True, "cap": True, "pd_key": True}       # printed upside down (flat face on the bed)
PRINT_LAYFLAT = ("ir_key",)                                  # thin plates: largest face on the bed
PRINT_ROTY = {"star_clamp": -math.pi / 2}                    # clamp: plate back on the bed, boss up


def export_plate(parts, path, bed=(256.0, 256.0), gap=6.0):
    """All printable parts on one plate, oriented for printing without supports (3MF + layout json)."""
    import numpy as np
    import trimesh
    placed, layout = [], {}
    x = y = row_h = 0.0
    order = sorted(parts, key=lambda k: -solid_of(parts[k]).BoundingBox().xlen * solid_of(parts[k]).BoundingBox().ylen)
    for k in order:
        m = trimesh.util.concatenate(meshes(parts[k], 0.02))
        if PRINT_FLIP.get(k):
            m.apply_transform(trimesh.transformations.rotation_matrix(math.pi, [1, 0, 0]))
        if k in PRINT_ROTY:
            m.apply_transform(trimesh.transformations.rotation_matrix(PRINT_ROTY[k], [0, 1, 0]))
        if k in PRINT_LAYFLAT:
            ext = m.extents
            ax = int(np.argmin(ext))
            if ax == 0:
                m.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 2, [0, 1, 0]))
            elif ax == 1:
                m.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 2, [1, 0, 0]))
        m.apply_translation(-m.bounds[0])
        w, d = m.extents[0], m.extents[1]
        if x + w > bed[0]:
            x, y, row_h = 0.0, y + row_h + gap, 0.0
        m.apply_translation((x, y, 0))
        layout[k] = dict(x=round(x, 1), y=round(y, 1), size=[round(v, 1) for v in m.extents])
        x += w + gap
        row_h = max(row_h, d)
        m.metadata["name"] = k
        placed.append((k, m))
    fits = (y + row_h) <= bed[1]
    scene = trimesh.Scene()
    for k, m in placed:
        scene.add_geometry(m, node_name=k, geom_name=k)
    scene.export(path)
    return dict(layout=layout, fits_bed=fits, bed=bed)


def build(params=None, outdir="out", export=True, check=True):
    p = dict(P)
    if params:
        p.update(params)
    g = G(p)
    os.makedirs(outdir, exist_ok=True)
    parts = {
        "base": make_base(g), "optical_block": make_block(g), "lid": make_lid(g), "cap": make_cap(g),
        "button_carrier": make_carrier(g), "star_clamp": make_star_clamp(g), "ir_key": make_ir_key(g),
        "pd_key": make_pd_key(g),
    }
    comps = {"star_LED": comp_star(g), "PD_S1223": comp_pd(g), "RG630_filter": comp_filter(g),
             "IR_LED": comp_ir_led(g), "cuvette": comp_cuvette(g), "ADS1115": comp_ads(g),
             "RPi_Zero_2W": comp_rpi(g), "RPi_header": comp_rpi_header(g), "LCD1602": comp_lcd(g),
             "button": comp_button(g)}
    if p["STATUS_LED_POS"]:
        comps["status_LEDs"] = comp_status_leds(g)
    kos = wiring_keepouts(g)

    report = []
    if check:
        def chk(na, a, nb, b):
            if {na, nb} in ALLOWED:
                return
            v = interference(a, b)
            if v != v or v > 0.05:
                report.append((na, nb, round(v, 3)))
        pn, cn, kn = list(parts), list(comps), list(kos)
        for i in range(len(pn)):
            for j in range(i + 1, len(pn)):
                chk(pn[i], parts[pn[i]], pn[j], parts[pn[j]])
            for c in cn:
                chk(pn[i], parts[pn[i]], c, comps[c])
            for k in kn:
                chk(pn[i], parts[pn[i]], k, kos[k])
        for i in range(len(cn)):
            for j in range(i + 1, len(cn)):
                chk(cn[i], comps[cn[i]], cn[j], comps[cn[j]])
            for k in kn:
                chk(cn[i], comps[cn[i]], k, kos[k])

    expected = {}
    if check:
        # the only wanted contact: clamp boss 0.1 mm into the star back (upper bound = boss disc x preload)
        expected["star_vs_clamp_mm3"] = round(interference(comps["star_LED"], parts["star_clamp"]), 2)
        expected["star_vs_clamp_mm3_max"] = round(math.pi * ((p["LED_POCKET_D"] - 0.6) / 2) ** 2 * p["STAR_PRELOAD"], 2)

    vols = {k: solid_of(v).Volume() / 1000.0 for k, v in parts.items()}
    valid = {k: bool(solid_of(v).isValid()) for k, v in parts.items()}
    n_solids = {k: len(v.solids().vals()) for k, v in parts.items()}   # every printed part must be ONE solid
    cuv_out = g.xc - p["CUV"] / 2
    summary = dict(
        outer_mm=[round(g.OUT_X, 1), round(g.OUT_Y, 1), p["H_TOTAL"]],
        height_with_cap_mm=round(g.SEAT_Z + p["CUV_H"] + p["CAP_HEADROOM"] + p["CAP_ROOF"], 1),
        box_volume_cm3=round(g.OUT_X * g.OUT_Y * p["H_TOTAL"] / 1000, 1),
        part_volume_cm3={k: round(v, 2) for k, v in vols.items()},
        total_part_volume_cm3=round(sum(vols.values()), 2),
        mass_upper_bound_g=round(sum(vols.values()) * 1.24, 1),
        valid=valid,
        n_solids=n_solids,
        loose_pieces=[k for k, n in n_solids.items() if n != 1],
        in_y_front=g.IN_Y_FRONT, seat_z=round(g.SEAT_Z, 2), beam_z=round(g.BEAM, 2),
        star_face_to_cuvette_mm=round(cuv_out - g.x_star, 2),
        led_die_to_cuvette_outer_mm=round(cuv_out - g.emit_x, 2),
        ir_tip_to_cuvette_mm=round(g.ir_tip - (g.xc + p["CUV"] / 2), 2),
        pd_window_to_cuvette_mm=round((g.yc - p["CUV"] / 2) - g.y_pdwin, 2),
        plunger_above_lid_mm=round(g.plunger_out, 2),
        interference=report,
        expected_contacts=expected,
        param_status=PARAM_STATUS,
        params=p,
    )
    if export:
        for k, v in parts.items():
            cq.exporters.export(v, os.path.join(outdir, f"frog2_{k}.step"))
            cq.exporters.export(v, os.path.join(outdir, f"frog2_{k}.stl"), tolerance=0.02, angularTolerance=0.15)
        asm = cq.Assembly(name="FROG2")
        pc = {"base": (0.12, 0.12, 0.13), "optical_block": (0.28, 0.28, 0.3), "lid": (0.18, 0.18, 0.2),
              "cap": (0.32, 0.32, 0.35)}
        for k, v in parts.items():
            asm.add(v, name=k, color=cq.Color(*pc.get(k, (0.4, 0.4, 0.42))))
        cc = {"star_LED": (0.9, 0.9, 0.85), "PD_S1223": (0.75, 0.75, 0.75), "RG630_filter": (0.8, 0.1, 0.1),
              "IR_LED": (0.95, 0.95, 0.95), "cuvette": (0.8, 0.9, 1.0), "ADS1115": (0.2, 0.2, 0.6),
              "RPi_Zero_2W": (0.1, 0.5, 0.2), "LCD1602": (0.1, 0.4, 0.1)}
        for k, v in comps.items():
            asm.add(v, name=k, color=cq.Color(*cc.get(k, (0.6, 0.6, 0.6))))
        for k, v in kos.items():
            asm.add(v, name=k, color=cq.Color(1.0, 0.6, 0.1, 0.35))
        asm.save(os.path.join(outdir, "frog2_assembly.step"))
        summary["plate"] = export_plate(parts, os.path.join(outdir, "frog2_plate.3mf"))
        with open(os.path.join(outdir, "frog2_summary.json"), "w") as f:
            json.dump(summary, f, indent=2, default=str)
    return g, parts, comps, kos, summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(HERE, "out"))
    ap.add_argument("--no-check", action="store_true")
    a = ap.parse_args()
    g, parts, comps, kos, summ = build(outdir=a.out, check=not a.no_check)
    print(json.dumps({k: v for k, v in summ.items() if k not in ("params", "param_status")}, indent=2, default=str))
