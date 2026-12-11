"""IKEA-style drawings for the FROG build guide, rendered from the real CAD.

Geometry: hardware/frog2/cad/frog2_enclosure.py (mm; X = left->right seen from the user,
Y = front->back, Z = up). Printed parts are drawn white with black outlines, the parts already
mounted in light grey, electronic parts in mid grey. Arrows and labels are drawn on top.

Needs CadQuery, trimesh, VTK, matplotlib and the vendor STEP models (see the CAD README):
    FROG_COMP_DIR=<folder with the vendor STEP files> python make_figures.py
writes build_*.png next to this file. The wiring diagram (build_08_wiring.png) needs only matplotlib.
"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CAD = os.path.normpath(os.path.join(HERE, "..", "..", "..", "hardware", "frog2", "cad"))
sys.path.insert(0, CAD)

import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Circle  # noqa: E402

W_PX, H_PX = 1500, 1000
INK = "#1d1d1d"
NEW, OLD, ELEC, DARK = (1.0, 1.0, 1.0), (0.86, 0.86, 0.86), (0.62, 0.62, 0.62), (0.35, 0.35, 0.35)


# ============================================================================ CAD + rendering
def load():
    import frog2_enclosure as F
    g = F.G(dict(F.P))
    parts = {"base": F.make_base(g), "block": F.make_block(g), "lid": F.make_lid(g), "cap": F.make_cap(g),
             "carrier": F.make_carrier(g), "clamp": F.make_star_clamp(g), "ir_key": F.make_ir_key(g),
             "pd_key": F.make_pd_key(g)}
    comps = {"star": F.comp_star(g), "pd": F.comp_pd(g), "filter": F.comp_filter(g), "ir": F.comp_ir_led(g),
             "cuvette": F.comp_cuvette(g), "ads": F.comp_ads(g), "pi": F.comp_rpi(g),
             "pi_hdr": F.comp_rpi_header(g), "lcd": F.comp_lcd(g), "button": F.comp_button(g)}
    return F, g, parts, comps


def polydata(F, wp, tol=0.05):
    import vtk
    from vtk.util import numpy_support as ns
    app = vtk.vtkAppendPolyData()
    for m in F.meshes(wp, tol):
        pts = vtk.vtkPoints()
        pts.SetData(ns.numpy_to_vtk(np.ascontiguousarray(m.vertices, dtype=np.float64), deep=True))
        cells = np.hstack([np.full((len(m.faces), 1), 3), m.faces]).astype(np.int64).ravel()
        ca = vtk.vtkCellArray()
        ca.SetCells(len(m.faces), ns.numpy_to_vtkIdTypeArray(cells, deep=True))
        pd = vtk.vtkPolyData()
        pd.SetPoints(pts)
        pd.SetPolys(ca)
        app.AddInputData(pd)
    app.Update()
    cl = vtk.vtkCleanPolyData()
    cl.SetInputData(app.GetOutput())
    cl.Update()
    return cl.GetOutput()


def render(F, items, cam_dir, focal=None, scale=None, up=(0, 0, 1), size=(W_PX, H_PX)):
    """items: (workplane, rgb, offset). Returns (image HxWx3 uint8, project(world)->(px, py))."""
    import vtk
    from vtk.util import numpy_support as ns
    ren = vtk.vtkRenderer()
    ren.SetBackground(1, 1, 1)
    sils = []
    for wp, rgb, off in items:
        if off is not None and any(off):
            wp = wp.translate(tuple(off))
        pd = polydata(F, wp)
        m = vtk.vtkPolyDataMapper()
        m.SetInputData(pd)
        m.SetResolveCoincidentTopologyToPolygonOffset()
        a = vtk.vtkActor()
        a.SetMapper(m)
        pr = a.GetProperty()
        pr.SetColor(*rgb)
        pr.SetAmbient(0.62)
        pr.SetDiffuse(0.42)
        pr.SetSpecular(0.0)
        pr.SetInterpolationToFlat()
        ren.AddActor(a)
        fe = vtk.vtkFeatureEdges()
        fe.SetInputData(pd)
        fe.BoundaryEdgesOn()
        fe.FeatureEdgesOn()
        fe.SetFeatureAngle(40)
        fe.ManifoldEdgesOff()
        fe.NonManifoldEdgesOff()
        em = vtk.vtkPolyDataMapper()
        em.SetInputConnection(fe.GetOutputPort())
        em.ScalarVisibilityOff()
        ea = vtk.vtkActor()
        ea.SetMapper(em)
        ea.GetProperty().SetColor(0.08, 0.08, 0.08)
        ea.GetProperty().SetLineWidth(1.6)
        ren.AddActor(ea)
        sils.append(pd)
    cam = ren.GetActiveCamera()
    cam.ParallelProjectionOn()
    ren.ResetCamera()
    fp = np.array(focal if focal is not None else cam.GetFocalPoint())
    d = np.array(cam_dir, float)
    d /= np.linalg.norm(d)
    cam.SetFocalPoint(*fp)
    cam.SetPosition(*(fp + 600 * d))
    cam.SetViewUp(*up)
    ren.ResetCameraClippingRange()
    if scale:
        cam.SetParallelScale(scale)
    for pd in sils:
        s = vtk.vtkPolyDataSilhouette()
        s.SetInputData(pd)
        s.SetCamera(cam)
        s.SetEnableFeatureAngle(0)
        sm = vtk.vtkPolyDataMapper()
        sm.SetInputConnection(s.GetOutputPort())
        sa = vtk.vtkActor()
        sa.SetMapper(sm)
        sa.GetProperty().SetColor(0, 0, 0)
        sa.GetProperty().SetLineWidth(2.6)
        ren.AddActor(sa)
    ren.UseFXAAOn()
    w = vtk.vtkRenderWindow()
    w.SetOffScreenRendering(1)
    w.SetSize(*size)
    w.AddRenderer(ren)
    w.Render()
    f = vtk.vtkWindowToImageFilter()
    f.SetInput(w)
    f.Update()
    im = f.GetOutput()
    arr = ns.vtk_to_numpy(im.GetPointData().GetScalars()).reshape(size[1], size[0], -1)[::-1, :, :3]

    vm = cam.GetCompositeProjectionTransformMatrix(size[0] / size[1], -1, 1)
    M = np.array([[vm.GetElement(i, j) for j in range(4)] for i in range(4)])

    def project(p):
        q = M @ np.array([p[0], p[1], p[2], 1.0])
        x, y = q[0] / q[3], q[1] / q[3]
        return (x + 1) / 2 * size[0], (1 - (y + 1) / 2) * size[1]
    return arr.copy(), project


# ============================================================================ overlay
def canvas(img, title, step):
    fig = plt.figure(figsize=(W_PX / 100, (H_PX + 90) / 100), dpi=100)
    ax = fig.add_axes([0, 0, 1, H_PX / (H_PX + 90)])
    ax.imshow(img)
    ax.set_xlim(0, W_PX)
    ax.set_ylim(H_PX, 0)
    ax.axis("off")
    top = fig.add_axes([0, H_PX / (H_PX + 90), 1, 90 / (H_PX + 90)])
    top.axis("off")
    top.set_xlim(0, W_PX)
    top.set_ylim(0, 90)
    if step is not None:
        top.add_patch(Circle((55, 45), 34, fc=INK, ec=INK))
        top.text(55, 44, str(step), color="white", fontsize=30, weight="bold", ha="center", va="center")
    top.text(110, 45, title, fontsize=24, weight="bold", color=INK, va="center")
    return fig, ax


def arrow(ax, p0, p1, lw=3.0):
    ax.annotate("", xy=p1, xytext=p0,
                arrowprops=dict(arrowstyle="-|>,head_length=1.1,head_width=0.55", lw=lw, color=INK,
                                shrinkA=0, shrinkB=0))


def label(ax, p, txt, dx=60, dy=-60, size=17):
    ax.annotate(txt, xy=p, xytext=(p[0] + dx, p[1] + dy), fontsize=size, color=INK, ha="center", va="center",
                arrowprops=dict(arrowstyle="-", lw=1.2, color=INK),
                bbox=dict(boxstyle="round,pad=0.35", fc="white", ec=INK, lw=1.2))


def badge(ax, x, y, lines, size=19):
    """Quantity box, e.g. ['3x  M3x8'] in a corner of the drawing."""
    txt = "\n".join(lines)
    ax.text(x, y, txt, fontsize=size, color=INK, ha="left", va="top", family="DejaVu Sans Mono",
            bbox=dict(boxstyle="round,pad=0.6", fc="#f4f4f4", ec=INK, lw=1.6))


def note(ax, x, y, txt, size=16, warn=False):
    ax.text(x, y, ("⚠ " if warn else "") + txt, fontsize=size, color=INK, ha="left", va="top",
            bbox=dict(boxstyle="round,pad=0.5", fc="#fff3c4" if warn else "white", ec=INK, lw=1.2))


def save(fig, name):
    p = os.path.join(HERE, name)
    fig.savefig(p, dpi=100, facecolor="white")
    plt.close(fig)
    print("wrote", name)


# ============================================================================ figures
ISO = (-1.0, -1.25, 0.95)          # from front-left-top
ISO_R = (1.0, -1.25, 0.95)         # from front-right-top
LEFT = (-1.3, -0.55, 0.6)          # from the left (star side)


def fig_parts(F, g, P, C):
    fy = -45                                         # row of small parts in front of the base
    items = [(P["base"], NEW, (0, 0, 0)),
             (P["lid"], NEW, (0, g.OUT_Y + 20, -g.Z_LIDB)),
             (P["block"], NEW, (g.OUT_X + 20 - g.x_hous, 10, -g.Z_BLK)),
             (P["cap"], NEW, (g.OUT_X + 75 - g.xc, g.OUT_Y + 35 - g.yc, -g.SEAT_Z)),
             (P["clamp"], NEW, (0 - g.x_hous, fy - g.yc, -g.Z_BLK)),
             (P["pd_key"], NEW, (28 - g.xc, fy - g.y_clip0, -g.Z_BLK)),
             (P["ir_key"], NEW, (50 - g.ir_clip0, fy - g.yc, -g.Z_BLK)),
             (P["carrier"], NEW, (75 - g.p["BTN_POS"][0], fy - g.p["BTN_POS"][1], -g.carrier_bot))]
    img, pj = render(F, items, ISO)
    fig, ax = canvas(img, "Printed parts: black matte PLA, tree supports", 0)
    note(ax, 30, 30, "Print  hardware/frog2/cad/frog2_plate.3mf\n0.4 mm nozzle, 0.2 mm layers, 4 walls, 15 % gyroid,\ntree supports enabled in the slicer")
    lab = [("base", (g.OUT_X * 0.15, g.OUT_Y * 0.1, g.Z_LIDB), (-90, 80)),
           ("lid", (g.OUT_X * 0.2, g.OUT_Y + 20 + g.OUT_Y * 0.9, g.p["LID_T"]), (-80, -60)),
           ("optical block", (g.OUT_X + 20 + (g.xc - g.x_hous), 10 + g.yc, g.Z_COLLAR - g.Z_BLK), (90, -70)),
           ("cap", (g.OUT_X + 75, g.OUT_Y + 35, g.p["CUV_H"] + 3), (70, -50)),
           ("star clamp", (2, fy - 12, g.BEAM - g.Z_BLK - 10), (-110, 60)),
           ("pd_key", (28, fy, g.BLK_TOP - g.Z_BLK), (-40, 120)),
           ("ir_key", (50, fy, g.BLK_TOP - g.Z_BLK), (30, 130)),
           ("button carrier", (75, fy, 1.6), (90, 110))]
    for k, p, (dx, dy) in lab:
        label(ax, pj(p), k, dx, dy)
    save(fig, "build_00_parts.png")


def fig_inserts(F, g, P, C):
    half = (W_PX // 2, H_PX)
    im1, pj1 = render(F, [(P["base"], NEW, (0, 0, 0))], ISO, size=half, scale=82)
    im2, pj2 = render(F, [(P["block"], NEW, (0, 0, 0))], (-1.0, -1.1, -0.85), size=half, scale=36)
    img = np.hstack([im1, im2])
    fig, ax = canvas(img, "Heat-set inserts  (soldering iron about 200 \u00b0C)", 1)
    for xi, yi in g.p["FRONT_POSTS"]:
        x, y = g.i2o(xi, yi)
        p = pj1((x, y, g.Z_LIDB))
        arrow(ax, (p[0], p[1] - 110), (p[0], p[1] - 8))
    ox = W_PX // 2
    for x, y in g.block_screws:
        p = pj2((x, y, g.Z_BLK))
        arrow(ax, (p[0] + ox, p[1] + 120), (p[0] + ox, p[1] + 8))
    for dy, dz in g.p["CLAMP_SCR"]:
        p = pj2((g.x_mrear, g.yc + dy, g.BEAM + dz))
        arrow(ax, (p[0] + ox - 130, p[1] + 30), (p[0] + ox - 6, p[1]))
    ax.plot([ox, ox], [120, H_PX - 40], color="#bbbbbb", lw=1.2)
    ax.text(ox + 20, H_PX - 60, "optical block seen from below", fontsize=14, color="#555")
    badge(ax, 30, 30, ["7x  M3 heat-set insert", "    (4.0 mm hole, 6 mm long)", "",
                       "base front posts   2", "block bottom       3", "block star side    2"])
    note(ax, 30, H_PX - 120, "Press the inserts flush with the surface.\nLet the plastic cool before the next step.")
    save(fig, "build_01_inserts.png")


def fig_photodiode(F, g, P, C):
    up = 32
    items = [(P["block"], OLD, (0, 0, 0)),
             (C["filter"], (1.0, 0.72, 0.72), (0, 0, up)),
             (C["pd"], ELEC, (0, -28, 0)),
             (P["pd_key"], NEW, (0, -6, up + 24))]
    img, pj = render(F, items, ISO, scale=56, focal=(g.xc, g.yc - 8, g.BEAM + 12))
    fig, ax = canvas(img, "Filter, photodiode and photodiode key", 2)
    pf = pj((g.xc, g.y_pdwall, g.BEAM + g.p["FILT_D"] / 2))
    arrow(ax, (pf[0], pf[1] - 150), (pf[0], pf[1] - 25))
    label(ax, pj((g.xc + 6, g.y_pdwall, g.BEAM + up)), "A  RG-630 filter (12.5 x 1 mm)", 250, -40)
    ppd = pj((g.xc, g.y_pdwin, g.BEAM))
    pp0 = pj((g.xc, g.y_pdwin - 28, g.BEAM))
    arrow(ax, pp0, ppd)
    label(ax, pj((g.xc, g.y_pdwin - 30, g.BEAM - 5)), "B  S1223-01, window to the cuvette", -200, 120)
    pk = pj((g.xc - 4, g.y_clip0 - 1, g.BLK_TOP))
    arrow(ax, (pk[0], pk[1] - 120), (pk[0], pk[1] - 10))
    label(ax, pj((g.xc - 6, g.y_clip0 - 6, g.BLK_TOP + up + 24)), "C  pd_key", 260, 10)
    note(ax, 30, 100, "A  Drop the filter into the slot. Do not touch the glass faces.\n"
                     "B  Push the photodiode in from the front until it stops.\n"
                     "C  Drop the key over the photodiode flange: leads in the notch.")
    save(fig, "build_02_photodiode.png")


def fig_ir(F, g, P, C):
    up = 30
    items = [(P["block"], OLD, (0, 0, 0)), (C["pd"], ELEC, (0, 0, 0)), (C["filter"], (1.0, 0.72, 0.72), (0, 0, 0)),
             (P["pd_key"], OLD, (0, 0, 0)),
             (C["ir"], ELEC, (26, 0, 0)), (P["ir_key"], NEW, (6, 0, up))]
    img, pj = render(F, items, ISO_R, scale=46)
    fig, ax = canvas(img, "820 nm LED and IR key", 3)
    p1 = pj((g.ir_fl_back, g.yc, g.BEAM))
    arrow(ax, pj((g.ir_fl_back + 26, g.yc, g.BEAM)), p1)
    label(ax, pj((g.x_irface + 26, g.yc, g.BEAM)), "820 nm LED\nlong lead = +", 170, -40)
    pk = pj((g.ir_clip0 + 1, g.yc, g.BLK_TOP))
    arrow(ax, (pk[0], pk[1] - 150), (pk[0], pk[1] - 25))
    label(ax, pj((g.ir_clip0 + 6, g.yc, g.BLK_TOP + up)), "ir_key", 150, -40)
    note(ax, 30, 30, "Push the LED in until the flange stops.\n"
                     "The tip must NOT come out into the well.\n"
                     "Drop the key behind the flange: leads in the notch.")
    save(fig, "build_03_ir_led.png")


def fig_star(F, g, P, C):
    out = 34
    items = [(P["block"], OLD, (0, 0, 0)), (C["star"], ELEC, (-out * 0.55, 0, 0)),
             (P["clamp"], NEW, (-out * 1.3, 0, 0))]
    img, pj = render(F, items, LEFT, scale=48)
    fig, ax = canvas(img, "430 nm star LED and clamp", 4)
    p_in = pj((g.x_starb, g.yc, g.BEAM))
    arrow(ax, pj((g.x_starb - out * 1.1, g.yc, g.BEAM + 13)), pj((g.x_starb - 1, g.yc, g.BEAM + 13)))
    for dy, dz in g.p["CLAMP_SCR"]:
        p = pj((g.x_hous - out * 1.3, g.yc + dy, g.BEAM + dz))
        arrow(ax, (p[0] - 120, p[1] + 25), (p[0] - 8, p[1] + 2))
    label(ax, pj((g.x_starb - out * 0.55, g.yc - 9, g.BEAM - 9)), "star LED, LED to the cuvette", -60, 150)
    badge(ax, 30, 30, ["2x  M3x6 cylinder head"])
    note(ax, 30, 120, "Solder the two wires to the star BEFORE mounting\n(+ and - are printed on the star).\n"
                      "Wires leave the chamber through the slot on top.", warn=True)
    note(ax, 30, H_PX - 110, "Tighten until the clamp plate touches the block: the star is held without play.")
    save(fig, "build_04_star_led.png")


def fig_block_in_base(F, g, P, C):
    up = 40
    opt = [P["block"], C["star"], P["clamp"], C["pd"], C["filter"], P["pd_key"], C["ir"], P["ir_key"]]
    items = [(P["base"], OLD, (0, 0, 0))] + [(w, NEW if i == 0 else ELEC if i in (1, 3, 6) else NEW, (0, 0, up))
                                             for i, w in enumerate(opt)]
    img, pj = render(F, items, ISO)
    fig, ax = canvas(img, "Optical block into the base", 5)
    p = pj((g.xc, g.yc, g.Z_BLK + up))
    arrow(ax, (p[0] + 160, p[1] - 40), (p[0] + 160, p[1] + 120))
    for x, y in g.block_screws:
        q = pj((x, y, 0))
        arrow(ax, (q[0], q[1] + 120), (q[0], q[1] + 10))
    badge(ax, 30, 30, ["3x  M3x8 countersunk", "    from below"])
    save(fig, "build_05_block_in_base.png")


def fig_pi_ads(F, g, P, C):
    up = 30
    opt = [P["block"], C["star"], P["clamp"], C["pd"], C["filter"], P["pd_key"], C["ir"], P["ir_key"]]
    items = [(P["base"], OLD, (0, 0, 0))] + [(w, OLD, (0, 0, 0)) for w in opt]
    items += [(C["pi"], ELEC, (0, 0, up)), (C["pi_hdr"], DARK, (0, 0, up)), (C["ads"], ELEC, (0, 0, up))]
    img, pj = render(F, items, ISO)
    fig, ax = canvas(img, "Raspberry Pi Zero 2 W and ADS1115", 6)
    for x, y in g.ads_holes:
        q = pj((x, y, g.ads_pcb_bot + up + 4))
        arrow(ax, (q[0], q[1] - 110), (q[0], q[1] - 8))
    label(ax, pj((g.ads_tx - 12, g.ads_ty - 6, g.ads_pcb_bot + up)), "ADS1115, header pins UP", 170, -120)
    label(ax, pj((g.OUT_X - 25, g.OUT_Y - 15, g.F + 6 + up)), "Pi: GPIO header to the optical block,\n"
          "power port at the back opening", 60, -170)
    badge(ax, 30, 30, ["4x  M2x5   (Pi)", "2x  M2.5x6 (ADS1115)"])
    save(fig, "build_06_pi_ads.png")


def fig_button(F, g, P, C):
    dn = 18
    items = [(P["lid"], OLD, (0, 0, 0)), (C["button"], ELEC, (0, 0, -dn)), (P["carrier"], NEW, (0, 0, -2 * dn))]
    bb = F.solid_of(P["carrier"]).BoundingBox()
    c = (bb.center.x, bb.center.y, bb.zmin)
    img, pj = render(F, items, (-1.0, -1.2, -1.0), scale=34, focal=(c[0], c[1], c[2] - dn))
    fig, ax = canvas(img, "Button under the lid  (lid seen from below)", 7)
    p = pj((c[0], c[1], c[2] - 2 * dn))
    arrow(ax, (p[0], p[1] + 170), (p[0], p[1] + 15))
    bbb = F.solid_of(C["button"]).BoundingBox()
    label(ax, pj((bbb.xmax, bbb.center.y, bbb.center.z - dn)), "6 x 6 mm switch", 260, 30)
    label(ax, pj((bb.xmax, bb.center.y, bb.zmin - 2 * dn)), "button carrier", 260, 90)
    badge(ax, 30, 30, ["2x  M2x4"])
    note(ax, 30, 110, "Solder one wire to two DIAGONAL pins of the switch.\n"
                      "The switch top comes out flush with the lid.")
    save(fig, "build_07_button.png")


def fig_close(F, g, P, C):
    up = 40
    opt = [P["block"], C["star"], P["clamp"], C["pd"], C["filter"], P["pd_key"], C["ir"], P["ir_key"]]
    items = [(P["base"], OLD, (0, 0, 0))] + [(w, OLD, (0, 0, 0)) for w in opt]
    items += [(C["pi"], OLD, (0, 0, 0)), (C["ads"], OLD, (0, 0, 0)),
              (C["lcd"], ELEC, (0, 0, up * 0.5)), (P["lid"], NEW, (0, 0, up * 1.5)),
              (P["carrier"], NEW, (0, 0, up * 1.5)), (C["button"], ELEC, (0, 0, up * 1.5))]
    img, pj = render(F, items, ISO)
    fig, ax = canvas(img, "LCD and lid", 9)
    for x, y in g.lcd_holes_w():
        q = pj((x, y, g.Z_TOP + up * 1.5))
        arrow(ax, (q[0], q[1] - 100), (q[0], q[1] - 6))
    for xi, yi in g.p["FRONT_POSTS"]:
        x, y = g.i2o(xi, yi)
        q = pj((x, y, g.Z_TOP + up * 1.5))
        arrow(ax, (q[0], q[1] - 100), (q[0], q[1] - 6))
    badge(ax, 30, 30, ["4x  M2x10  through the LCD corners", "2x  M3x6   front corners"])
    note(ax, 30, H_PX - 110, "Keep the wires away from the optical block. The collar of the well comes "
                             "through the round hole of the lid.")
    save(fig, "build_09_close.png")


def fig_finish(F, g, P, C):
    up = 50
    opt = [P["block"], C["star"], P["clamp"], C["pd"], C["filter"], P["pd_key"], C["ir"], P["ir_key"]]
    items = [(P["base"], OLD, (0, 0, 0))] + [(w, OLD, (0, 0, 0)) for w in opt]
    items += [(C["lcd"], OLD, (0, 0, 0)), (P["lid"], OLD, (0, 0, 0)), (C["button"], ELEC, (0, 0, 0)),
              (C["cuvette"], (0.85, 0.92, 1.0), (0, 0, up)), (P["cap"], NEW, (0, 0, up * 2.0))]
    img, pj = render(F, items, ISO)
    fig, ax = canvas(img, "Ready: cuvette in, cap on, 5 V USB power", 10)
    p = pj((g.xc, g.yc, g.SEAT_Z + g.p["CUV_H"] + up))
    arrow(ax, (p[0] + 120, p[1] - 80), (p[0] + 120, p[1] + 100))
    label(ax, pj((g.OUT_X * 0.25, g.OUT_Y, 6)), "5 V USB power bank\ninto the Pi PWR port (back)", -60, 140)
    note(ax, 30, 30, "Fill the cuvette (10 mm, four clear windows) to the line,\n"
                     "dry the outside, cap on for EVERY reading.")
    save(fig, "build_10_ready.png")


# ============================================================================ wiring (2D)
# One Dupont wire per Pi pin (no splices): every ground has its own GND pin.
WIRING = [  # (device, colour, [(pi pin, pi name, device pin, note)])
    ("ADS1115 (header pins up)", "#1f77b4", [(1, "3V3", "VDD", ""), (3, "GPIO2 SDA", "SDA", ""),
                                             (5, "GPIO3 SCL", "SCL", ""), (6, "GND", "GND", ""),
                                             (9, "GND", "ADDR", "address 0x48")]),
    ("LCD 1602 + PCF8574 backpack", "#9467bd", [(2, "5V", "VCC", ""), (11, "GPIO17", "SDA", "software I2C bus 3"),
                                                (13, "GPIO27", "SCL", "software I2C bus 3"),
                                                (14, "GND", "GND", "")]),
    ("430 nm star LED", "#2ca02c", [(12, "GPIO18", "+", "220 Ω in series"), (20, "GND", "-", "")]),
    ("820 nm LED", "#d62728", [(16, "GPIO23", "+ (long lead)", "220 Ω in series"),
                               (25, "GND", "- (short lead)", "")]),
    ("Push button", "#e377c2", [(18, "GPIO24", "pin", "internal pull-up"), (30, "GND", "diagonal pin", "")]),
    ("S1223-01 photodiode + R_L", "#8c564b", [(17, "3V3", "cathode", "reverse bias"),
                                               (None, "ADS1115 A0", "anode", "to the ADS, not the Pi"),
                                               (34, "GND", "R_L (other end)", "R_L = 1 MΩ, 1 %")]),
]
PIN_NAME = {1: "3V3", 2: "5V", 3: "SDA", 4: "5V", 5: "SCL", 6: "GND", 9: "GND", 14: "GND", 17: "3V3",
            20: "GND", 25: "GND", 30: "GND", 34: "GND", 39: "GND"}


def fig_wiring():
    fig = plt.figure(figsize=(15, 14.4), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1500)
    ax.set_ylim(1440, 0)
    ax.axis("off")
    ax.add_patch(Circle((55, 45), 34, fc=INK, ec=INK))
    ax.text(55, 44, "8", color="white", fontsize=30, weight="bold", ha="center", va="center")
    ax.text(110, 45, "Wiring  (female-female Dupont wires, one per pin)", fontsize=24, weight="bold",
            color=INK, va="center")
    col = {}
    for name, c, rows in WIRING:
        for pin, *_ in rows:
            if pin:
                col[pin] = c
    # --- Pi header, seen from above, pin 1 at the top left (corner nearest the SD card) ---
    x0, y0, dp = 150, 200, 43
    ax.add_patch(FancyBboxPatch((x0 - 45, y0 - 40), 170, 19 * dp + 80, boxstyle="round,pad=4",
                                fc="#e9f2e9", ec=INK, lw=1.6))
    ax.text(x0 + 40, y0 - 62, "Raspberry Pi\nGPIO header", ha="center", va="bottom", fontsize=14, color=INK)
    for n in range(1, 41):
        r, c = (n - 1) // 2, (n - 1) % 2
        x, y = x0 + c * 80, y0 + r * dp
        cc = col.get(n)
        ax.add_patch(Circle((x, y), 13, fc=cc or "white", ec=INK, lw=1.4))
        ax.text(x + (-24 if c == 0 else 24), y, str(n), ha="right" if c == 0 else "left", va="center",
                fontsize=11, color=INK, weight="bold" if cc else "normal")
    ax.annotate("pin 1", xy=(x0 - 14, y0), xytext=(x0 - 95, y0 + 40), fontsize=12, weight="bold",
                arrowprops=dict(arrowstyle="-|>", color=INK))
    ax.text(x0 + 40, y0 + 19 * dp + 60, "pin 1 = corner\nnearest the SD card", ha="center", va="top",
            fontsize=11)
    # --- table grouped by part ---
    tx, ty = 420, 110
    for name, c, rows in WIRING:
        ax.add_patch(FancyBboxPatch((tx, ty), 1040, 34 + 34 * len(rows), boxstyle="round,pad=3",
                                    fc="#f7f7f7", ec=c, lw=2.2))
        ax.text(tx + 15, ty + 18, name, fontsize=15, weight="bold", color=INK, va="center")
        for k, (pin, pname, dpin, nt) in enumerate(rows):
            y = ty + 52 + 34 * k
            if pin:
                ax.add_patch(Circle((tx + 30, y), 10, fc=c, ec=INK, lw=1.2))
                ax.text(tx + 50, y, f"Pi pin {pin:>2}   {pname}", fontsize=13.5, va="center",
                        family="DejaVu Sans Mono")
            else:
                ax.add_patch(Circle((tx + 30, y), 10, fc="white", ec=c, lw=2))
                ax.text(tx + 50, y, f"{pname}", fontsize=13.5, va="center", family="DejaVu Sans Mono")
            ax.plot([tx + 360, tx + 560], [y, y], color=c, lw=4, solid_capstyle="round")
            if "Ω" in nt:
                ax.add_patch(FancyBboxPatch((tx + 430, y - 9), 60, 18, boxstyle="round,pad=1", fc="#e8d7b0",
                                            ec=INK, lw=1.2))
            ax.text(tx + 580, y, dpin, fontsize=13.5, va="center", weight="bold")
            if nt:
                ax.text(tx + 760, y, nt, fontsize=12.5, va="center", color="#444")
        ty += 34 + 34 * len(rows) + 22
    # --- photodiode detail: photoconductive mode (reverse bias from the Pi 3.3 V) ---
    px, py = 470, ty + 30
    ax.text(px - 50, py - 12, "Photodiode, photoconductive mode (reverse-biased from the Pi 3.3 V):",
            fontsize=13.5, weight="bold", va="center")
    xs = px + 140
    yT, yA, yG = py + 30, py + 140, py + 250            # 3V3 rail, anode / A0 node, GND
    ax.plot([xs, xs], [yT, yG], color=INK, lw=2)
    # diode, cathode up (bar at the top), anode down: reverse-biased
    yb, yt = yT + 30, yA - 30
    ax.add_patch(plt.Polygon([[xs - 22, yt], [xs + 22, yt], [xs, yb]], fc="white", ec=INK, lw=2, zorder=3))
    ax.plot([xs - 24, xs + 24], [yb, yb], color=INK, lw=2.4, zorder=4)
    ax.text(xs - 34, (yb + yt) / 2, "S1223-01", ha="right", va="center", fontsize=12)
    # R_L between the A0 node and GND
    ax.add_patch(FancyBboxPatch((xs - 10, yA + 25), 20, yG - yA - 50, boxstyle="square,pad=0", fc="#e8d7b0",
                                ec=INK, lw=1.6, zorder=3))
    ax.text(xs - 22, (yA + yG) / 2, "R_L\n1 MΩ", ha="right", va="center", fontsize=12, weight="bold")
    # node, rail and ground marks
    ax.add_patch(Circle((xs, yA), 6, fc=INK, ec=INK, zorder=4))
    ax.plot([xs, xs + 120], [yA, yA], color="#8c564b", lw=3)
    ax.plot([xs - 30, xs + 30], [yT, yT], color=INK, lw=2.4)
    for k, w in enumerate((30, 19, 8)):
        ax.plot([xs - w, xs + w], [yG + 7 * k, yG + 7 * k], color=INK, lw=2)
    ax.text(xs + 140, yT, "cathode  →  Pi pin 17 (3V3)", va="center", fontsize=13)
    ax.text(xs + 140, yA, "anode  →  ADS1115 A0   (and one end of R_L)", va="center", fontsize=13)
    ax.text(xs + 140, yG, "R_L other end  →  Pi pin 34 (GND)", va="center", fontsize=13)
    ax.text(xs + 140, (yT + yA) / 2, "photocurrent flows cathode → anode,\nA0 = I_ph × R_L, positive in the light",
            va="center", fontsize=11, color="#444")
    ax.text(xs + 140, (yA + yG) / 2, "solder R_L on the anode lead with the A0 wire,\nheat-shrink over the joint",
            va="center", fontsize=11, color="#444")
    note(ax, 40, ty + 330, "LED resistor: in the + lead, covered with heat-shrink tube.   "
                       "LCD backpack pulls SDA/SCL to 5 V: works on the Pi in practice, a level shifter removes the risk.",
         size=12)
    save(fig, "build_08_wiring.png")


# ============================================================================ exploded view (README)
def _center(wp, off):
    import cadquery as cq
    bb = cq.Compound.makeCompound([v for v in wp.vals() if isinstance(v, cq.Shape)]).BoundingBox()
    return (bb.center.x + off[0], bb.center.y + off[1], bb.center.z + off[2]), bb


def fig_exploded(F, g, P, C):
    """Colour exploded view of the whole instrument, for the README and the release page."""
    PRINT, PRINT2 = (0.60, 0.80, 0.55), (0.80, 0.90, 0.74)          # printed parts (PLA)
    PCB, ADS, LCDC = (0.18, 0.50, 0.28), (0.22, 0.36, 0.72), (0.30, 0.45, 0.75)
    METAL, FILT, GLASS = (0.80, 0.80, 0.82), (0.85, 0.12, 0.10), (0.70, 0.86, 1.0)
    zb, zk, zd, zl = 75, 100, 105, 125             # block group, keys, LCD, lid group
    parts = [  # (workplane, colour, offset, label, side)
        (P["base"], PRINT, (0, 0, 0), "base", "L"),
        (C["pi"], PCB, (0, 0, 0), "Raspberry Pi Zero 2 W", "R"),
        (C["pi_hdr"], DARK, (0, 0, 0), None, None),
        (C["ads"], ADS, (0, 0, 0), "ADS1115 16-bit ADC", "R"),
        (P["block"], PRINT2, (0, 0, zb), "removable optical block", "R"),
        (C["star"], METAL, (-34, 0, zb), "430 nm star LED\n(chl-a excitation)", "L"),
        (P["clamp"], PRINT, (-56, 0, zb), "star clamp", "L"),
        (C["ir"], (0.95, 0.95, 0.95), (28, 0, zb), "820 nm LED\n(turbidity)", "R"),
        (P["ir_key"], PRINT, (28, 0, zk), "IR key", "R"),
        (C["filter"], FILT, (0, -14, zb), "RG-630 long-pass filter", "L"),
        (C["pd"], METAL, (0, -30, zb), "S1223-01 photodiode", "L"),
        (P["pd_key"], PRINT, (0, -30, zk), "photodiode key", "L"),
        (C["lcd"], LCDC, (0, 0, zd), "16x2 LCD", "R"),
        (P["lid"], PRINT2, (0, 0, zl), "lid", "L"),
        (P["carrier"], PRINT, (0, 0, zl), None, None),
        (C["button"], DARK, (0, 0, zl), "push button", "R"),
        (C["cuvette"], GLASS, (0, 0, 170), "10 mm cuvette", "L"),
        (P["cap"], PRINT, (0, 0, 215), "light-tight cap", "R"),
    ]
    W, H = 1600, 2000
    items = [(wp, rgb, off) for wp, rgb, off, _, _ in parts]
    img, pj = render(F, items, (-1.0, -1.25, 1.9), size=(W, H))
    ys, xs = np.where(img.min(axis=2) < 250)                      # crop to the drawing
    y0, y1 = max(ys.min() - 30, 0), min(ys.max() + 30, H)
    img = img[y0:y1]
    H2, top = y1 - y0, 170
    fig = plt.figure(figsize=(W / 100, (H2 + top) / 100), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.imshow(img, extent=(0, W, H2 + top, top))
    ax.set_xlim(0, W)
    ax.set_ylim(H2 + top, 0)
    ax.axis("off")
    ax.text(40, 60, "FROG v2.1", fontsize=40, weight="bold", color=INK, va="center")
    ax.text(40, 120, "low-cost fluorometer for chlorophyll-a and turbidity", fontsize=20, color="#444",
            va="center")
    labs = {"L": [], "R": []}
    anchor = {"base": (60, 0, 25), "16x2 LCD": (6, 45, 43.5 + zd)}     # visible spots
    for wp, _, off, txt, side in parts:
        if txt:
            c = anchor.get(txt) or _center(wp, off)[0]
            px, py = pj(c)
            labs["L" if px < W / 2 else "R"].append([py - y0 + top, (px, py - y0 + top), txt])
    for side, L in labs.items():                                   # keep labels apart vertically
        L.sort()
        for i in range(1, len(L)):
            L[i][0] = max(L[i][0], L[i - 1][0] + 62)
        for ty, p, txt in L:
            tx = 170 if side == "L" else W - 170
            ax.annotate(txt, xy=p, xytext=(tx, ty), fontsize=16, color=INK, ha="center", va="center",
                        arrowprops=dict(arrowstyle="-", lw=1.0, color=INK, shrinkB=0),
                        bbox=dict(boxstyle="round,pad=0.35", fc="white", ec=INK, lw=1.0))
    p = os.path.join(os.path.dirname(HERE), "frog2_exploded.png")
    fig.savefig(p, dpi=100, facecolor="white")
    plt.close(fig)
    print("wrote", p)


def main():
    which = set(sys.argv[1:])
    if not which or "wiring" in which:
        fig_wiring()
    if which == {"wiring"}:
        return
    F, g, P, C = load()
    for f in (fig_parts, fig_inserts, fig_photodiode, fig_ir, fig_star, fig_block_in_base, fig_pi_ads,
              fig_button, fig_close, fig_finish, fig_exploded):
        if not which or f.__name__ in which:
            f(F, g, P, C)


if __name__ == "__main__":
    main()
