#!/usr/bin/env python3
"""burner_post.py -- post-processing of the 2D generic burner test case (YALES2 HDF5 dumps, triangles + AMR).

Along the flame, in slabs of the chamber axis x (as in the AECS 2026 paper for the T100 combustor):
    S_T/S_L  turbulent consumption speed  S_T = -sum(omega_F dV) / (rho_u Y_F,u A0)
    A_T/A0   resolved front length x TFLES efficiency E (subgrid wrinkling) / A0
    I0       = (S_T/S_L) / (A_T/A0)   stretch factor
with A0 the mean front surface in the slab (iso c = 0.5 of the mean fuel field if it is in the dump,
otherwise 2 branches x slab width, the projected surface of the two shear-layer flames).
Global checks: consumed vs injected fuel, leading point of the flame (flashback if it enters the duct),
flashback number Pa = (U/h)(D_th/S_L^2) (compare H2 with the CH4 case), flame Peclet number on the duct height, laminar/turbulent wall velocity gradient vs critical gradient,
core-flow margin U/S_T, and the combustion regime of the flame points (Ka from U_SGS and the local mesh size).

Usage:  python burner_post.py ../dump [--case ../case_card.json] [--every 1] [--last] [--mean YFUEL_MEAN]
        python burner_post.py --demo            # synthetic wrinkled flame on the case mesh, checks the pipeline
Needs:  numpy, matplotlib, h5py (not for --demo), tools/diagnostics/diagnostics.py of the Spellbook.
Author: Alessio Pappa (UMONS), Spellbook. Licence MIT.
"""
import argparse, csv, glob, json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "tools", "diagnostics"))
import diagnostics as dg  # noqa: E402
import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.tri as mtri  # noqa: E402


def triangulation(x, y, C):
    """Delaunay triangulation of the nodes, masked outside the T-shaped domain; node volumes (area/3 per triangle)."""
    tri = mtri.Triangulation(x, y)
    xc, yc = x[tri.triangles].mean(axis=1), y[tri.triangles].mean(axis=1)
    inside = ((xc < 0) & (np.abs(yc) < C["h"] / 2)) | ((xc > 0) & (np.abs(yc) < C["H"] / 2))
    tri.set_mask(~inside)
    t = tri.triangles[inside]
    a = 0.5 * np.abs((x[t[:, 1]] - x[t[:, 0]]) * (y[t[:, 2]] - y[t[:, 0]]) - (x[t[:, 2]] - x[t[:, 0]]) * (y[t[:, 1]] - y[t[:, 0]]))
    vol = np.zeros(len(x)); np.add.at(vol, t.ravel(), np.repeat(a / 3, 3))
    return tri, vol


def iso_segments(tri, c, level=0.5):
    """Segments of the iso-line c = level: midpoints (n, 2) and lengths (n,)."""
    cs = plt.figure().add_subplot().tricontour(tri, c, levels=[level]); plt.close("all")
    mids, lens = [], []
    for p in cs.allsegs[0]:
        if len(p) > 1:
            d = np.diff(p, axis=0); mids.append(0.5 * (p[1:] + p[:-1])); lens.append(np.hypot(d[:, 0], d[:, 1]))
    if not mids:
        return np.zeros((0, 2)), np.zeros(0), []
    return np.vstack(mids), np.concatenate(lens), cs.allsegs[0]


def analyse(F, x, y, C, slab):
    """F: dict of node fields YFUEL, OMEGA_FUEL, [EFF, U_SGS, YFUEL_MEAN]. Returns per-slab rows and a summary."""
    tri, vol = triangulation(x, y, C)
    Yu, rho_u, SL = C["Y_u"][C["fuel"]], C["rho_u"], C["S_L"]
    c = 1 - F["YFUEL"] / Yu
    mids, lens, segs = iso_segments(tri, c)
    E = F.get("EFF")
    w = lens * (mtri.LinearTriInterpolator(tri, E)(mids[:, 0], mids[:, 1]).filled(1.0) if E is not None else 1.0)
    edges = np.arange(0.0, C["L"] + 1e-12, slab)
    chamber = x >= 0
    ST = dg.turbulent_flame_speed_slabs(x[chamber], F["OMEGA_FUEL"][chamber], vol[chamber], rho_u, Yu, 1.0, edges)
    AT = dg.flame_surface_slabs(mids, w, edges, axis=0)
    if "YFUEL_MEAN" in F:
        m_mids, m_lens, _ = iso_segments(tri, 1 - F["YFUEL_MEAN"] / Yu)
        A0 = dg.flame_surface_slabs(m_mids, m_lens, edges, axis=0); a0_src = "mean field"
    else:
        A0 = np.full(len(edges) - 1, 2 * slab); a0_src = "2 branches x slab"
    with np.errstate(invalid="ignore", divide="ignore"):
        A0 = np.where(A0 > 0, A0, np.nan)
        rows = [dict(x0=edges[i], x1=edges[i + 1], x_over_h=0.5 * (edges[i] + edges[i + 1]) / C["h"],
                     ST_over_SL=ST[i] / A0[i] / SL, AT_over_A0=AT[i] / A0[i], I0=(ST[i] / A0[i] / SL) / (AT[i] / A0[i]))
                for i in range(len(edges) - 1)]
    burnt = -np.sum(F["OMEGA_FUEL"] * vol)                          # kg/s per unit depth
    injected = rho_u * Yu * C["U_bulk"] * C["h"]
    lead = mids[:, 0].min() if len(mids) else np.nan
    # regime of the flame points: Ka from U_SGS (u') and the local mesh size (l_t ~ filter size)
    reg = {}
    if "U_SGS" in F and len(mids):
        tri_f = mtri.LinearTriInterpolator(tri, F["U_SGS"])(mids[:, 0], mids[:, 1]).filled(0.0)
        delta = np.sqrt(2 * mtri.LinearTriInterpolator(tri, vol)(mids[:, 0], mids[:, 1]).filled(np.nan))
        Ka, share = dg.regime_from_fields(delta / C["delta_L"], np.maximum(tri_f, 1e-12) / SL)
        reg = dict(Ka_median=float(np.nanmedian(Ka)), share_Ka_gt_100=float(share))
    ST_glob = burnt / (rho_u * Yu * np.nansum(A0)) if np.nansum(A0) > 0 else np.nan
    S = dict(fuel_burnt_over_injected=burnt / injected, leading_point_x_over_h=lead / C["h"],
             flashback=bool(lead < -0.05 * C["L_in"]), A0_from=a0_src,
             Pe_h=dg.flashback_peclet(SL, C["h"], C["alpha_u"]),
             Pa=dg.pappa_number(C["U_bulk"], C["h"], C["alpha_u"], SL),
             g_wall=dg.wall_velocity_gradient_pipe(C["U_bulk"], 2 * C["h"], nu=C["nu_u"]),  # channel: D_h = 2h
             g_c=C["S_L"] ** 2 / (8 * C["alpha_u"]), core_margin_U_over_ST=dg.flashback_margin(C["U_bulk"], ST_glob),
             **reg)
    S["BL_flashback_risk"] = bool(S["g_wall"] < S["g_c"])
    return rows, S, (tri, c, segs)


def plot(tri, c, segs, rows, C, fn):
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(7, 5), gridspec_kw=dict(height_ratios=[1.1, 1]))
    h = C["h"]
    a1.tricontourf(tri.x / h, tri.y / h, tri.triangles[~tri.mask], np.clip(c, 0, 1), levels=21, cmap="magma")
    for s in segs:
        a1.plot(s[:, 0] / h, s[:, 1] / h, color="white", lw=0.6)
    a1.set_aspect("equal"); a1.set_xlabel("$x/h$ [-]"); a1.set_ylabel("$y/h$ [-]")
    xs = [r["x_over_h"] for r in rows]
    for key, lab in (("ST_over_SL", "$S_T/S_L$"), ("AT_over_A0", "$A_T/A_0$"), ("I0", "$I_0$")):
        a2.plot(xs, [r[key] for r in rows], marker="o", ms=3, label=lab)
    a2.set_xlabel("$x/h$ [-]"); a2.set_ylabel("[-]"); a2.legend(frameon=False)
    fig.tight_layout(); fig.savefig(fn, dpi=200); plt.close(fig)


def read_dump(sol, names):
    import h5py
    mesh = sol.replace(".sol.h5", ".mesh.h5")
    if not os.path.exists(mesh):                                    # static mesh: first mesh file of the folder
        mesh = sorted(glob.glob(os.path.join(os.path.dirname(sol), "*mesh.h5")))[0]
    with h5py.File(mesh, "r") as f:
        xyz = np.array(f["Coordinates/XYZ"]).reshape(-1, 3)
    with h5py.File(sol, "r") as f:
        D = f["Data"]; F = {n: np.array(D[n]) for n in names if n in D}
        t = float(np.array(D["TOTAL_TIME"]).ravel()[0]) if "TOTAL_TIME" in D else np.nan
    return xyz[:, 0], xyz[:, 1], F, t


def demo(C, out):
    """Synthetic flame: two fronts anchored at the dump-plane corners (c from a tanh), wrinkled by a
    sine of amplitude a and wavelength lam: A_T/A0 is known analytically, S_T = S_L A_T/A0 by construction."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("mc", os.path.join(HERE, "..", "make_case.py"))
    mc = importlib.util.module_from_spec(spec); spec.loader.exec_module(mc)
    P, _ = mc.mesh(C["L_in"], C["h"], C["L"], C["H"], C["dx0"])
    x, y = P[:, 0], P[:, 1]
    h, dl, SL, Yu, rho_u = C["h"], 4 * C["dx0"], C["S_L"], C["Y_u"][C["fuel"]], C["rho_u"]
    a, lam = 0.4e-3, 8e-3
    yf = h / 2 + a * np.sin(2 * np.pi * x / lam)                    # front of the upper branch, mirrored below
    d = np.abs(y) - yf                                              # >0 outside the jet: burnt gas
    c = np.where(x < 0, 0.0, 0.5 * (1 + np.tanh(2 * d / dl)))
    F = dict(YFUEL=Yu * (1 - c))
    # reaction rate: a normalised profile across the front that integrates to rho_u Y_u S_L per unit front length
    g = (2 / dl) * 0.5 / np.cosh(2 * d / dl) ** 2                   # d c / d n, integral 1 across the front
    slope = 1 / np.sqrt(1 + (2 * np.pi * a / lam * np.cos(2 * np.pi * x / lam)) ** 2)
    F["OMEGA_FUEL"] = np.where(x < 0, 0.0, -rho_u * Yu * SL * g / slope)
    F["EFF"] = np.ones_like(x); F["U_SGS"] = np.full_like(x, 2 * SL)
    rows, S, (tri, cc, segs) = analyse(F, x, y, C, slab=h)
    k = 2 * np.pi * a / lam; xx = np.linspace(0, lam, 4001)
    ratio = np.trapezoid(np.sqrt(1 + (k * np.cos(2 * np.pi * xx / lam)) ** 2), xx) / lam
    inner = [r for r in rows if 1.5 < r["x_over_h"] < C["L"] / h - 1.5]
    print("burner_post --demo (synthetic sine-wrinkled fronts; the fuel balance is not meaningful here)")
    print(f"  A_T/A0  mean {np.mean([r['AT_over_A0'] for r in inner]):.4f}  exact {ratio:.4f}")
    print(f"  S_T/S_L mean {np.mean([r['ST_over_SL'] for r in inner]):.4f}  exact {ratio:.4f}")
    print(f"  I0      mean {np.mean([r['I0'] for r in inner]):.4f}  exact 1")
    for k_, v in S.items():
        print(f"  {k_:26s} {v}")
    os.makedirs(out, exist_ok=True); plot(tri, cc, segs, rows, C, os.path.join(out, "demo_burner_post.png"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dump", nargs="?"); ap.add_argument("--case", default=os.path.join(HERE, "..", "case_card.json"))
    ap.add_argument("--every", type=int, default=1); ap.add_argument("--last", action="store_true")
    ap.add_argument("--slab", type=float, default=None, help="slab width [m] (default h/2)")
    ap.add_argument("--mean", default="YFUEL_MEAN", help="name of the mean fuel field in the dump (A0)")
    ap.add_argument("--out", default="results"); ap.add_argument("--demo", action="store_true")
    a = ap.parse_args(); C = json.load(open(a.case))
    if a.demo:
        return demo(C, a.out)
    os.makedirs(a.out, exist_ok=True)
    sols = sorted(glob.glob(os.path.join(a.dump, "*_1.sol.h5")))[::a.every]
    sols = sols[-1:] if a.last else sols
    names = ["YFUEL", "OMEGA_FUEL", "EFF", "U_SGS", a.mean]
    allrows, summ = [], []
    for fn in sols:
        x, y, F, t = read_dump(fn, names)
        if a.mean in F:
            F["YFUEL_MEAN"] = F.pop(a.mean)
        rows, S, (tri, c, segs) = analyse(F, x, y, C, a.slab or C["h"] / 2)
        for r in rows:
            r.update(file=os.path.basename(fn), t=t)
        allrows += rows; summ.append(dict(file=os.path.basename(fn), t=t, **S))
        print(os.path.basename(fn), " ".join(f"{k}={v:.4g}" if isinstance(v, float) else f"{k}={v}" for k, v in S.items()))
    with open(os.path.join(a.out, "burner_slabs.csv"), "w", newline="") as g:
        w = csv.DictWriter(g, fieldnames=list(allrows[0])); w.writeheader(); w.writerows(allrows)
    json.dump(summ, open(os.path.join(a.out, "burner_summary.json"), "w"), indent=1)
    plot(tri, c, segs, rows, C, os.path.join(a.out, "burner_last.png"))
    print("results in", a.out)


if __name__ == "__main__":
    main()
