#!/usr/bin/env python3
"""tdi_post.py -- post-processing of the 2D TDI DNS test case (YALES2 HDF5 dumps of a CART mesh).

For every solution dump: front (iso c = 0.5 of c = 1 - Y_H2/Y_H2,u), A/A0, consumption speed S_c and S_c/S_L,
stretch factor I0 = (S_c/S_L)/(A/A0), mass-budget check of S_c, mean front height, upstream u'_eff.
Writes results/tdi_series.csv and, for the last dump, the normalised temperature field with the front
(results/theta_last.png and theta_last.npz).

Usage:  python tdi_post.py ../dump --SL 0.521 --dL 428e-6 --Tad 1644 [--every 1] [--last]
Needs:  numpy, matplotlib, h5py, and tools/diagnostics/diagnostics.py of the Spellbook (found automatically).
Author: Alessio Pappa (UMONS), Spellbook. Licence MIT.
"""
import argparse, csv, glob, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "tools", "diagnostics"))
import diagnostics as dg  # noqa: E402


def h2_index(f, yh2):
    """Column of H2 in YK_SOURCE_TERM: the column of YK closest to the YH2 field (sub-sample of nodes)."""
    sub = np.array(f["Data/YK"][::997, :])
    return int(np.argmin(np.abs(sub - yh2[::997, None]).max(axis=0)))


def analyse(fn, M, SL, dL, kh2=None):
    import h5py
    with h5py.File(fn, "r") as f:
        D = f["Data"]
        yh2 = np.array(D["YH2"]); kh2 = h2_index(f, yh2) if kh2 is None else kh2
        T = dg.to_grid(np.array(D["T"]), M); R = dg.to_grid(np.array(D["RHO"]), M)
        U = np.array(D["U"]); Ux = dg.to_grid(U[:, 0], M); V = dg.to_grid(U[:, 1], M); W = dg.to_grid(np.array(D["YK_SOURCE_TERM"][:, kh2]), M)
        t = float(np.array(D["TOTAL_TIME"]).ravel()[0])
    Y = dg.to_grid(yh2, M); xg, yg, dx, dy = M["xg"], M["yg"], M["dx"], M["dy"]; Lx = xg[-1] - xg[0]
    Yu, rho_u, rho_b = Y[0].mean(), R[0].mean(), R[-1].mean(); c = 1 - Y / Yu
    L, ymean, ymin, ymax, segs = dg.front_contour(xg, yg, c, 0.5)
    Sc = dg.consumption_speed_2d(W, dx, dy, rho_u, Yu, Lx); A = L / Lx
    vf = dg.front_speed_from_budget(R[0], V[0], R[-1], V[-1], rho_u, rho_b)
    h = dg.front_height(c, yg, dy)
    hi = ymin - 3 * dL; lo = max(yg[0] + 5 * dL, hi - 40 * dL); i0, i1 = np.searchsorted(yg, [lo, hi])
    up = dg.band_turbulence(Ux, V, i0, i1, dx)[0] if i1 - i0 > 3 else np.nan
    row = dict(file=os.path.basename(fn), t=t, A_over_A0=A, Sc=Sc, Sc_over_SL=Sc / SL, I0=Sc / SL / A,
               Sc_budget=V[0].mean() + vf, hbar_dL=h.mean() / dL, u_eff_up_over_SL=up / SL, Tmax=T.max())
    return row, kh2, (T, segs)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dump"); ap.add_argument("--SL", type=float, required=True); ap.add_argument("--dL", type=float, required=True)
    ap.add_argument("--Tu", type=float, default=298.0); ap.add_argument("--Tad", type=float, required=True)
    ap.add_argument("--every", type=int, default=1); ap.add_argument("--last", action="store_true")
    ap.add_argument("--out", default="results")
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    M = dg.yales2_structured_grid(sorted(glob.glob(os.path.join(a.dump, "*mesh.h5")))[0])
    sols = sorted(glob.glob(os.path.join(a.dump, "*sol*_1.sol.h5")))[::a.every]
    sols = sols[-1:] if a.last else sols
    rows, kh2, last = [], None, None
    for fn in sols:
        r, kh2, last = analyse(fn, M, a.SL, a.dL, kh2)
        rows.append(r); print(" ".join(f"{k}={v:.4g}" if isinstance(v, float) else str(v) for k, v in r.items()), flush=True)
    with open(os.path.join(a.out, "tdi_series.csv"), "w", newline="") as g:
        w = csv.DictWriter(g, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    T, segs = last; th = (T - a.Tu) / (a.Tad - a.Tu)
    np.savez_compressed(os.path.join(a.out, "theta_last.npz"), theta=th[::3, ::3].astype(np.float32),
                        x=M["xg"][::3], y=M["yg"][::3])
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    e = np.array([M["xg"][0], M["xg"][-1], M["yg"][0], M["yg"][-1]]) / a.dL
    fig, ax = plt.subplots(figsize=(5, 5)); im = ax.imshow(th[::3, ::3], origin="lower", extent=e, cmap="magma", vmin=0, vmax=1.05)
    for s in segs:
        ax.plot(s[:, 0] / a.dL, s[:, 1] / a.dL, color="white", lw=0.5)
    ax.set_xlabel(r"$x/\delta_L$ [-]"); ax.set_ylabel(r"$y/\delta_L$ [-]"); fig.colorbar(im, label=r"$\theta$ [-]", shrink=0.8)
    fig.savefig(os.path.join(a.out, "theta_last.png"), dpi=200, bbox_inches="tight")
    print("results in", a.out)


if __name__ == "__main__":
    main()
