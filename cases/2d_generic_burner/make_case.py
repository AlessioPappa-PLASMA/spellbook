#!/usr/bin/env python3
"""
make_case.py -- builds the 2D generic burner test case of the Spellbook (LES, dynamic TFLES, AMR).

Geometry (2D dump burner, the simplest picture of an mGT premixed injector opening into a liner):
    premixed duct    x in [-L_in, 0],  |y| < h/2   (inlet at x = -L_in)
    chamber          x in [0, L],      |y| < H/2   (outlet at x = L)
The flame anchors in the shear layers of the sudden expansion (corner recirculation zones),
like the main flames of the T100 combustor (Chapter "Combustors, hydrogen and LES").

What it does
    1. 1D flame (Cantera, mixture-averaged) at the burner conditions -> S_L, delta_L, omega_c,max, T_ad
       (the TFLES and flame-sensor inputs of the .in file)
    2. triangular mesh (AMR needs simplices) written in the Fluent/GAMBIT ASCII format with named boundaries
    3. the YALES2 input file 2D_BURNER.in from the template, and a data card case_card.json
Usage
    python3 make_case.py                      # CH4/air phi = 0.4, 865 K, 4 bar (T100 main-stage conditions), Pa ~ 3
    python3 make_case.py --fuel H2 --phi 0.4  # lean H2: boundary-layer and core flashback exercise
    python3 make_case.py --p 1e5 --dx 0.5e-3  # cheaper, thicker flame (laptop)
Design rule: the CH4 reference must be safe against flashback, Pa = (U/h)(D_th/S_L^2) > 1 (T100 nominal: Pa ~ 3.3);
the H2 case at the same velocity has Pa << 1.
Author: Alessio Pappa (UMONS). Cite: see README.md.
"""
import argparse, json, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SCHEMES = os.path.join(HERE, "..", "..", "schemes")
MECH = {"CH4": "DRM19", "H2": "burke"}


def flame_1d(fuel, phi, T, p, mech):
    """1D freely propagating flame: S_L, thermal thickness, omega_c,max (|w_CO2|+|w_H2O|+|w_CO| [kg/m3/s]), T_ad."""
    import cantera as ct
    g = ct.Solution(os.path.join(SCHEMES, mech + ".yaml"))
    g.set_equivalence_ratio(phi, fuel, "O2:1, N2:3.76"); g.TP = T, p
    Yu = {s: float(y) for s, y in zip(g.species_names, g.Y) if y > 1e-12}
    rho_u, nu, alpha = g.density, g.viscosity / g.density, g.thermal_conductivity / (g.density * g.cp)
    f = ct.FreeFlame(g, width=0.01); f.transport_model = "mixture-averaged"
    f.set_refine_criteria(ratio=3, slope=0.06, curve=0.1); f.solve(loglevel=0, auto=True)
    dl = (f.T[-1] - f.T[0]) / np.max(np.gradient(f.T, f.grid))
    W = f.gas.molecular_weights
    wc = sum(np.abs(f.net_production_rates[f.gas.species_index(s)] * W[f.gas.species_index(s)])
             for s in ("CO2", "H2O", "CO") if s in f.gas.species_names)
    Yb = {s: float(y) for s, y in zip(f.gas.species_names, f.Y[:, -1]) if y > 5e-4}
    tot = sum(Yb.values()); Yb = {s: y / tot for s, y in Yb.items()}
    return dict(Y_b=Yb, S_L=float(f.velocity[0]), delta_L=float(dl), omega_c_max=float(np.max(wc)), T_ad=float(f.T[-1]),
                rho_u=float(rho_u), rho_b=float(f.density[-1]), nu_u=float(nu), alpha_u=float(alpha), Y_u=Yu)


def mesh(Lin, h, L, H, d):
    """Structured-split triangles on the T-shaped domain. Returns nodes (n, 2), triangles (m, 3), boundary edges."""
    nxi, nyi, nxc, nyc = round(Lin / d), round(h / d), round(L / d), round(H / d)
    assert abs(nyi * d - h) < 1e-12 and (nyc - nyi) % 2 == 0, "h, H must be multiples of dx (and H-h of 2 dx)"
    j0 = (nyc - nyi) // 2                                   # chamber row index of y = -h/2
    idx = {}
    pts = []
    def node(i, j):                                         # i: x index from -Lin, j: y index from -H/2
        k = idx.get((i, j))
        if k is None:
            k = idx[(i, j)] = len(pts); pts.append((-Lin + i * d, -H / 2 + j * d))
        return k
    tris = []
    for i in range(nxi + nxc):
        rows = range(j0, j0 + nyi) if i < nxi else range(nyc)
        for j in rows:
            a, b, c, e = node(i, j), node(i + 1, j), node(i + 1, j + 1), node(i, j + 1)
            tris += [(a, b, c), (a, c, e)] if (i + j) % 2 == 0 else [(a, b, e), (b, c, e)]
    P, T = np.array(pts), np.array(tris)
    return P, T


def classify(P, edge, Lin, h, L, H):
    (x0, y0), (x1, y1) = P[edge[0]], P[edge[1]]
    xm, ym, eps = 0.5 * (x0 + x1), 0.5 * (y0 + y1), 1e-9
    if abs(xm + Lin) < eps: return "inlet"
    if abs(xm - L) < eps: return "outlet"
    if xm < 0 and abs(abs(ym) - h / 2) < eps: return "wall_duct"
    if abs(xm) < eps and abs(ym) > h / 2 - eps: return "wall_step"
    return "wall_chamber"


def write_fluent(fname, P, T, Lin, h, L, H):
    """Fluent/GAMBIT 2D ASCII mesh (hex indices, 1-based). Face (n0, n1): c0 = cell on the right of n0->n1."""
    edges = {}
    for c, tri in enumerate(T):
        for a, b in ((tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0])):
            edges.setdefault((min(a, b), max(a, b)), []).append((c, a, b))
    def right_cell(a, b, c):                                # is cell c on the right of a->b ?
        cx, cy = P[T[c]].mean(axis=0); (ax, ay), (bx, by) = P[a], P[b]
        return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax) < 0
    interior, bnd = [], {}
    for (a, b), cl in edges.items():
        if len(cl) == 2:
            c0, c1 = cl[0][0], cl[1][0]
            if not right_cell(a, b, c0): c0, c1 = c1, c0
            interior.append((a, b, c0, c1))
        else:
            c = cl[0][0]
            if not right_cell(a, b, c): a, b = b, a
            bnd.setdefault(classify(P, (a, b), Lin, h, L, H), []).append((a, b, c, -1))
    BC = {"inlet": ("a", "velocity-inlet"), "outlet": ("5", "pressure-outlet"),
          "wall_duct": ("3", "wall"), "wall_step": ("3", "wall"), "wall_chamber": ("3", "wall")}
    zones = [("interior", "2", "interior", interior)] + [(k, BC[k][0], BC[k][1], bnd[k]) for k in BC if k in bnd]
    nf = sum(len(z[3]) for z in zones)
    with open(fname, "w") as f:
        f.write('(0 "Spellbook 2D generic burner, make_case.py")\n(2 2)\n')
        f.write(f"(10 (0 1 {len(P):x} 0 2))\n(10 (1 1 {len(P):x} 1 2)(\n")
        f.writelines(f"{x:.10e} {y:.10e}\n" for x, y in P)
        f.write("))\n")
        f.write(f"(12 (0 1 {len(T):x} 0))\n(12 (2 1 {len(T):x} 1 1))\n(13 (0 1 {nf:x} 0))\n")
        first, zid, names = 1, 3, []
        for name, code, kind, faces in zones:
            f.write(f"(13 ({zid:x} {first:x} {first + len(faces) - 1:x} {code} 2)(\n")
            f.writelines(f"{a + 1:x} {b + 1:x} {c0 + 1:x} {c1 + 1:x}\n" for a, b, c0, c1 in faces)
            f.write("))\n"); names.append((zid, kind, name)); first += len(faces); zid += 1
        f.write("(45 (2 fluid fluid)())\n")
        f.writelines(f"(45 ({z:x} {k} {n})())\n" for z, k, n in names)
    return {n: len(fz) for n, _, _, fz in zones}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fuel", default="CH4", choices=["CH4", "H2"])
    ap.add_argument("--phi", type=float, default=None, help="default 0.4 (CH4, S_L close to the T100 main stage) / 0.4 (H2)")
    ap.add_argument("--T", type=float, default=865.0, help="fresh-gas temperature [K] (T100 combustor inlet)")
    ap.add_argument("--p", type=float, default=4e5, help="pressure [Pa]")
    ap.add_argument("--U", type=float, default=50.0, help="bulk velocity in the duct [m/s]")
    ap.add_argument("--h", type=float, default=3e-3); ap.add_argument("--Lin", type=float, default=15e-3)
    ap.add_argument("--H", type=float, default=15e-3); ap.add_argument("--L", type=float, default=60e-3)
    ap.add_argument("--dx", type=float, default=0.25e-3, help="initial (background) mesh size [m]")
    ap.add_argument("--npts", type=int, default=5, help="points in the thickened flame (TFLES)")
    ap.add_argument("--profile", type=int, default=None, help="inlet profile: 1 turbulent 1/7 law, 2 laminar "
                    "Poiseuille (default 1 for CH4, 2 for H2)")
    ap.add_argument("--no-flame", action="store_true", help="skip Cantera (mesh only)")
    a = ap.parse_args()
    phi = a.phi or 0.4
    mech = MECH[a.fuel]
    card = dict(fuel=a.fuel, phi=phi, T_u=a.T, p=a.p, U_bulk=a.U, h=a.h, L_in=a.Lin, H=a.H, L=a.L, dx0=a.dx,
                mechanism=mech, profile=a.profile or (1 if a.fuel == "CH4" else 2))
    if not a.no_flame:
        fl = flame_1d(a.fuel, phi, a.T, a.p, mech); card.update(fl)
        dx_f = min(a.dx, 0.5 * a.dx)                        # AMR target in the flame
        card["dx_flame"] = dx_f
        card["F_tfles"] = max(1.0, a.npts * dx_f / fl["delta_L"])
        card["Re_h"] = a.U * a.h / fl["nu_u"]
        card["U_over_SL"] = a.U / fl["S_L"]
        card["Pa"] = a.U / a.h * fl["alpha_u"] / fl["S_L"] ** 2                # flashback number (V/e)(D_th/S_L^2)
        card["Pe_h"] = fl["S_L"] * a.h / fl["alpha_u"]                     # flame Peclet on the duct height
        card["g_wall_laminar"] = 6 * a.U / a.h                              # plane Poiseuille, 1/s
        card["g_c_estimate"] = fl["S_L"] ** 2 / (8 * fl["alpha_u"])          # S_L/d_q, quenching Peclet ~ 8 (order of magnitude)
    os.makedirs(os.path.join(HERE, "mesh"), exist_ok=True)
    P, T = mesh(a.Lin, a.h, a.L, a.H, a.dx)
    nb = write_fluent(os.path.join(HERE, "mesh", "burner2d.msh"), P, T, a.Lin, a.h, a.L, a.H)
    card.update(nodes=len(P), triangles=len(T), boundary_faces=nb)
    if not a.no_flame:
        fill_template(card)
    json.dump(card, open(os.path.join(HERE, "case_card.json"), "w"), indent=1)
    for k, v in card.items():
        if k not in ("Y_u", "Y_b"): print(f"  {k:16s} {v}")


def fortran_real(v):
    """Fortran real literal: 15 -> 15.0, 0.01 -> 0.01, 4e5 -> 400000.0."""
    t = repr(float(v))
    return t if ("." in t or "e" in t) else t + ".0"


def fill_template(c):
    yk = " ".join(f"{s}:{y:.6f}" for s, y in c["Y_u"].items())
    fuel_comp = "CH4:1.0" if c["fuel"] == "CH4" else "H2:1.0"
    rep = {"@FUEL@": c["fuel"], "@PHI@": f"{c['phi']:g}", "@TU@": f"{c['T_u']:g}", "@P@": f"{c['p']:g}",
           "@YK@": yk, "@ZFUEL@": fuel_comp, "@MECH@": c["mechanism"], "@SL@": f"{c['S_L']:.6e}",
           "@DL@": f"{c['delta_L']:.6e}", "@WCMAX@": f"{c['omega_c_max']:.6e}", "@DXF@": f"{c['dx_flame']:.3e}",
           "@DX0@": f"{c['dx0']:.3e}", "@U@": f"{c['U_bulk']:g}", "@NPTS@": "5",
           "@H@": fortran_real(c["h"]), "@PF@": fortran_real(c["p"]), "@UF@": fortran_real(c["U_bulk"]),
           "@TUF@": fortran_real(c["T_u"]), "@PROFILE@": str(c["profile"]), "@TB@": fortran_real(round(c["T_ad"], 1)),
           "@PX1@": f"{c['h']:.6g} {0.5 * c['h']:.6g}", "@PX2@": f"{3 * c['h']:.6g} {0.7 * c['h']:.6g}",
           "@YKB@": " ".join(f"{s}:{y:.4f}" for s, y in c["Y_b"].items()), "@YKU@": yk}
    for name in ("2D_BURNER.in", "2D_BURNER.f90"):
        s = open(os.path.join(HERE, name + ".template")).read()
        for k, v in rep.items():
            s = s.replace(k, v)
        assert "@" not in s.replace("@users", ""), f"unfilled placeholder in {name}"
        open(os.path.join(HERE, name), "w").write(s)


if __name__ == "__main__":
    main()
