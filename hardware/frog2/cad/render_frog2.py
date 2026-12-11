"""Renders for FROG 2 draft (matplotlib, no GPU needed).  python render_frog2.py --out renders"""
import argparse
import os

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

import frog2_enclosure as F

COL = {"base": (0.20, 0.20, 0.22), "optical_block": (0.42, 0.42, 0.46), "lid": (0.28, 0.28, 0.30),
       "cap": (0.36, 0.36, 0.40), "button_carrier": (0.5, 0.5, 0.5), "star_clamp": (0.85, 0.55, 0.15),
       "ir_key": (0.85, 0.55, 0.15), "pd_key": (0.85, 0.55, 0.15),
       "star_LED": (0.93, 0.90, 0.80), "PD_S1223": (0.80, 0.80, 0.82), "RG630_filter": (0.85, 0.1, 0.1),
       "IR_LED": (0.95, 0.95, 0.95), "cuvette": (0.70, 0.85, 1.0), "ADS1115": (0.25, 0.25, 0.75),
       "RPi_Zero_2W": (0.10, 0.55, 0.25), "RPi_header": (0.1, 0.1, 0.1), "LCD1602": (0.15, 0.45, 0.2),
       "button": (0.1, 0.1, 0.1), "status_LEDs": (0.2, 0.8, 0.3)}


def _polydata(wp, tol):
    import vtk
    from vtk.util import numpy_support as ns
    app = vtk.vtkAppendPolyData()
    n = 0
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
        n += 1
    if not n:
        return None
    app.Update()
    nm = vtk.vtkPolyDataNormals()
    nm.SetInputData(app.GetOutput())
    nm.SetFeatureAngle(35)
    nm.Update()
    return nm.GetOutput()


def vtk_render(items, path, cam_pos, focal, up=(0, 0, 1), size=(1400, 1100), alpha=None, title=None,
               parallel=False, scale=None):
    import vtk
    ren = vtk.vtkRenderer()
    ren.SetBackground(1, 1, 1)
    for name, wp, tol in items:
        pd = _polydata(wp, tol)
        if pd is None:
            continue
        m = vtk.vtkPolyDataMapper()
        m.SetInputData(pd)
        a = vtk.vtkActor()
        a.SetMapper(m)
        pr = a.GetProperty()
        pr.SetColor(*COL.get(name, (0.6, 0.6, 0.6)))
        pr.SetOpacity((alpha or {}).get(name, 1.0))
        pr.SetSpecular(0.15)
        pr.SetAmbient(0.25)
        pr.SetDiffuse(0.8)
        ren.AddActor(a)
        fe = vtk.vtkFeatureEdges()
        fe.SetInputData(pd)
        fe.BoundaryEdgesOn(); fe.FeatureEdgesOn(); fe.SetFeatureAngle(35)
        fe.ManifoldEdgesOff(); fe.NonManifoldEdgesOff()
        em = vtk.vtkPolyDataMapper()
        em.SetInputConnection(fe.GetOutputPort())
        em.ScalarVisibilityOff()
        ea = vtk.vtkActor()
        ea.SetMapper(em)
        ea.GetProperty().SetColor(0.05, 0.05, 0.05)
        ea.GetProperty().SetOpacity(0.5 * (alpha or {}).get(name, 1.0))
        ren.AddActor(ea)
    if title:
        t = vtk.vtkTextActor()
        t.SetInput(title)
        t.GetTextProperty().SetFontSize(22)
        t.GetTextProperty().SetColor(0, 0, 0)
        t.SetPosition(15, size[1] - 40)
        ren.AddActor2D(t)
    cam = ren.GetActiveCamera()
    cam.SetPosition(*cam_pos)
    cam.SetFocalPoint(*focal)
    cam.SetViewUp(*up)
    if parallel:
        cam.ParallelProjectionOn()
        if scale:
            cam.SetParallelScale(scale)
    ren.ResetCamera() if not scale else None
    if not scale:
        cam.Zoom(1.15)
    ren.UseFXAAOn()
    w = vtk.vtkRenderWindow()
    w.SetOffScreenRendering(1)
    w.SetSize(*size)
    w.AddRenderer(ren)
    w.Render()
    f = vtk.vtkWindowToImageFilter()
    f.SetInput(w)
    f.Update()
    wr = vtk.vtkPNGWriter()
    wr.SetFileName(path)
    wr.SetInputConnection(f.GetOutputPort())
    wr.Write()


def section(ax, items, z, g):
    import trimesh
    for name, wp, tol in items:
        for m in F.meshes(wp, tol):
            s = m.section(plane_origin=(0, 0, z), plane_normal=(0, 0, 1))
            if s is None:
                continue
            c = COL.get(name, (0.5, 0.5, 0.5))
            for e in s.discrete:
                ax.fill(e[:, 0], e[:, 1], color=c, alpha=0.55, lw=0)
                ax.plot(e[:, 0], e[:, 1], color="k", lw=0.5)
    ax.set_aspect("equal")
    ax.grid(alpha=0.3)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(F.HERE, "renders"))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    g, parts, comps, kos, summ = F.build(outdir=os.path.join(F.HERE, "_tmp"), export=False, check=False)
    fine, coarse = 0.05, 0.25
    inside = [(k, parts[k], fine) for k in ("base", "optical_block", "star_clamp", "ir_key", "pd_key")]
    inside += [(k, comps[k], coarse) for k in comps if k not in ("button", "status_LEDs", "LCD1602")]
    lo, hi = (0, 0, 0), (g.OUT_X, g.OUT_Y, 64)

    c = (g.OUT_X / 2, g.OUT_Y / 2, 20)
    vtk_render(inside, os.path.join(a.out, "01_open_iso.png"), (c[0] - 150, c[1] - 190, 190), c,
               title="FROG v2.0.1 - open (lid, LCD and cap hidden)")
    closed = [(k, parts[k], fine) for k in ("base", "lid", "cap", "button_carrier")]
    closed += [(k, comps[k], coarse) for k in ("LCD1602", "button", "status_LEDs") if k in comps]
    vtk_render(closed, os.path.join(a.out, "02_closed_iso.png"), (c[0] - 150, c[1] - 190, 170), c,
               title="FROG v2.0.1 - closed  %.1f x %.1f x %.0f mm (%.1f mm with cap)"
               % (g.OUT_X, g.OUT_Y, g.Z_TOP, summ["height_with_cap_mm"]))
    opt = [(k, parts[k], 0.03) for k in ("optical_block", "star_clamp", "ir_key", "pd_key")]
    opt += [(k, comps[k], 0.05) for k in ("star_LED", "PD_S1223", "RG630_filter", "IR_LED", "cuvette")]
    oc = (g.xc, g.yc - 2, 26)
    vtk_render(opt, os.path.join(a.out, "03_optical_block.png"), (oc[0] - 70, oc[1] - 95, 85), oc,
               alpha={"cuvette": 0.35}, title="Optical block: star 430 nm in fDOM mount + clamp (-X), IR 820 nm (+X), S1223 + RG-630 (-Y); clamp/keys orange")
    optx = [(k, parts[k], 0.03) for k in ("optical_block",)]
    optx += [(k, comps[k], 0.05) for k in ("star_LED", "PD_S1223", "RG630_filter", "IR_LED")]
    vtk_render(optx, os.path.join(a.out, "03b_optical_block_parts_out.png"), (oc[0] - 60, oc[1] - 110, 70), oc,
               title="Optical block without keys and cuvette")
    vtk_render(inside, os.path.join(a.out, "06_top_open.png"), (c[0], c[1], 300), c, up=(0, 1, 0),
               parallel=True, scale=40, title="Top view, lid off")

    sec = [(k, parts[k], 0.03) for k in ("base", "optical_block", "ir_key", "pd_key")]
    sec += [(k, comps[k], 0.05) for k in ("star_LED", "PD_S1223", "RG630_filter", "IR_LED", "cuvette", "ADS1115")]
    fig, axs = plt.subplots(1, 2, figsize=(18, 8))
    section(axs[0], sec, g.BEAM, g)
    axs[0].set_title("Section at the optical axis z = %.1f (whole box)" % g.BEAM)
    section(axs[1], sec, g.BEAM, g)
    axs[1].set_xlim(g.x_hous - 2, g.x_irface + 6)
    axs[1].set_ylim(g.y_pdface - 6, g.yc + g.hous_hw + 2)
    axs[1].set_title("Optical plane close-up (mm)")
    fig.savefig(os.path.join(a.out, "04_section_optical_plane.png"), dpi=110, bbox_inches="tight")
    plt.close(fig)

    # vertical section through the well along X (star - cuvette - IR)
    fig, ax = plt.subplots(figsize=(14, 9))
    for name, wp, tol in sec:
        for m in F.meshes(wp, tol):
            s = m.section(plane_origin=(0, g.yc, 0), plane_normal=(0, 1, 0))
            if s is None:
                continue
            for e in s.discrete:
                ax.fill(e[:, 0], e[:, 2], color=COL.get(name, (0.5, 0.5, 0.5)), alpha=0.55, lw=0)
                ax.plot(e[:, 0], e[:, 2], color="k", lw=0.5)
    ax.set_aspect("equal"); ax.grid(alpha=0.3)
    ax.set_xlim(g.x_hous - 3, g.x_irface + 6); ax.set_ylim(0, g.Z_COLLAR + 3)
    ax.axhline(g.Z_LIDB, color="gray", ls="--", lw=0.8); ax.axhline(g.Z_TOP, color="gray", ls="--", lw=0.8)
    ax.set_title("Vertical section y = %.2f (star | cuvette | IR LED); dashed = lid" % g.yc)
    fig.savefig(os.path.join(a.out, "05_section_vertical_x.png"), dpi=110, bbox_inches="tight")
    plt.close(fig)
    print("renders in", a.out)


if __name__ == "__main__":
    main()
