#!/usr/bin/env python3
"""Illustration of the 2D generic burner test case (Spellbook, MIT licence, Alessio Pappa).

Draws the duct + dump-plane chamber at the true dimensions of case_card.json, the boundary zones of the
mesh, the inlet profile, the expected flame and recirculation zones, the probes, the region refined by
AMR, and a zoom on the initial triangular mesh at the step corner.

    python draw_case.py [case_card.json] [-o examples/burner_geometry.png]

`draw(card, colors)` is reused by the book with its own palette.
"""
import argparse
import importlib.util
import json
import os

import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Rectangle, FancyArrowPatch

HERE = os.path.dirname(os.path.abspath(__file__))
NEUTRAL = dict(ink="black", inlet="tab:blue", outlet="tab:blue", wall="dimgrey", flame="tab:orange",
               rec="tab:purple", amr="tab:orange", probe="tab:red", mesh="grey", fill="#f4f4f4")


def _mesh(card):
    spec = importlib.util.spec_from_file_location("mc", os.path.join(HERE, "make_case.py"))
    mc = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mc)
    return mc.mesh(card["L_in"], card["h"], card["L"], card["H"], card["dx0"])


def draw(card, c=NEUTRAL, mesh=True):
    Lin, h, L, H = (card[k] * 1e3 for k in ("L_in", "h", "L", "H"))
    fig = plt.figure(figsize=(9.5, 3.6))
    ax = fig.add_axes([0.01, 0.05, 0.66, 0.9])
    poly = [(-Lin, -h / 2), (0, -h / 2), (0, -H / 2), (L, -H / 2), (L, H / 2), (0, H / 2), (0, h / 2), (-Lin, h / 2)]
    ax.add_patch(Polygon(poly, closed=True, fc=c["fill"], ec="none"))
    # walls, inlet, outlet (mesh boundary zones)
    walls = {"wall_duct": [[(-Lin, h / 2), (0, h / 2)], [(-Lin, -h / 2), (0, -h / 2)]],
             "wall_step": [[(0, h / 2), (0, H / 2)], [(0, -h / 2), (0, -H / 2)]],
             "wall_chamber": [[(0, H / 2), (L, H / 2)], [(0, -H / 2), (L, -H / 2)]]}
    for segs in walls.values():
        for (x0, y0), (x1, y1) in segs:
            ax.plot([x0, x1], [y0, y1], color=c["wall"], lw=2.2, solid_capstyle="butt")
    ax.plot([-Lin, -Lin], [-h / 2, h / 2], color=c["inlet"], lw=3)
    ax.plot([L, L], [-H / 2, H / 2], color=c["outlet"], lw=3, ls=(0, (2, 1)))
    # inlet profile (1/7 power law)
    y = np.linspace(-h / 2, h / 2, 41)
    u = (1 - np.abs(2 * y / h)) ** (1 / 7)
    xs = -Lin + 0.25 * Lin * u
    ax.plot(xs, y, color=c["inlet"], lw=1)
    for yy in np.linspace(-0.35 * h, 0.35 * h, 4):
        uu = (1 - abs(2 * yy / h)) ** (1 / 7)
        ax.annotate("", xy=(-Lin + 0.25 * Lin * uu, yy), xytext=(-Lin, yy),
                    arrowprops=dict(arrowstyle="->", color=c["inlet"], lw=0.8))
    # AMR region around the expected flame, expected flame and recirculations
    xf = np.linspace(0, 0.75 * L, 200)
    yf = h / 2 + (H / 2 - h / 2) * (xf / (0.75 * L)) ** 0.7
    for sg in (1, -1):
        ax.fill_between(xf, sg * (yf - 1.2), sg * (yf + 1.2), color=c["amr"], alpha=0.12, lw=0)
        ax.plot(xf, sg * yf, color=c["flame"], lw=2)
        xc, yc = 0.13 * L, sg * (H / 2 - 2.0)
        ax.add_patch(FancyArrowPatch((xc + 1.6, yc), (xc - 1.6, yc), connectionstyle="arc3,rad=%s" % (-1.0 * sg),
                                     arrowstyle="->", color=c["rec"], lw=1, mutation_scale=8))
    ax.add_patch(FancyArrowPatch((0.55 * L + 2.2, 0.4), (0.55 * L - 2.2, 0.4), connectionstyle="arc3,rad=0.9",
                                 arrowstyle="->", color=c["rec"], lw=1, mutation_scale=8))
    # probes
    for (px, py, lab) in ((h * 1e-3, 0.5 * h * 1e-3, "P1"), (3 * h * 1e-3, 0.7 * h * 1e-3, "P2")):
        ax.plot(px * 1e3, py * 1e3, "o", ms=4, color=c["probe"])
        ax.text(px * 1e3 + 0.6, py * 1e3 + 0.4, lab, fontsize=7, color=c["probe"])
    # labels
    fs = 7.5
    ax.text(-Lin, h / 2 + 0.7, "wall_duct", fontsize=fs, color=c["wall"])
    ax.text(0.5, H / 2 - 1.6, "wall_step", fontsize=fs, color=c["wall"])
    ax.text(0.45 * L, H / 2 + 0.7, "wall_chamber (no-slip, adiabatic)", fontsize=fs, color=c["wall"], ha="center")
    ax.text(-Lin - 0.8, 0, "inlet", fontsize=fs, color=c["inlet"], ha="right", va="center", rotation=90)
    ax.text(L + 0.8, 0, "outlet", fontsize=fs, color=c["outlet"], ha="left", va="center", rotation=90)
    ax.text(0.88 * L, 0, "expected flame\n(TFLES, F = %.1f)" % card.get("F_tfles", np.nan),
            fontsize=fs, color=c["flame"], ha="center", va="center")
    ax.text(0.18 * L, -H / 2 + 0.6, "corner recirculation", fontsize=fs, color=c["rec"], ha="center")
    ax.text(0.55 * L, -0.4, "inner\nrecirculation", fontsize=fs - 0.5, color=c["rec"], ha="center", va="top")
    ax.text(0.35 * L, -H / 2 - 5.2, "orange band: refined by AMR (dx0/2 on the flame sensor)", fontsize=fs - 0.5,
            color=c["amr"], ha="center")
    ax.text(-Lin / 2, -h / 2 - 1.0,
            "%s/air, $\\phi$ = %.2g\n%.0f K, %.0f bar\nU = %.0f m/s" % (card["fuel"], card["phi"], card["T_u"],
                                                                     card["p"] / 1e5, card["U_bulk"]),
            fontsize=fs - 0.5, ha="center", va="top", color=c["ink"])
    # dimensions
    def dim(x0, y0, x1, y1, lab, off=(0, 0), rot=0):
        ax.annotate("", xy=(x0, y0), xytext=(x1, y1), arrowprops=dict(arrowstyle="<->", color=c["ink"], lw=0.6))
        ax.text(0.5 * (x0 + x1) + off[0], 0.5 * (y0 + y1) + off[1], lab, fontsize=fs - 0.5, ha="center",
                va="center", rotation=rot)
    dim(-Lin, -H / 2 - 2.2, 0, -H / 2 - 2.2, "$L_{in}$ = %g mm" % Lin, (0, -0.9))
    dim(0, -H / 2 - 2.2, L, -H / 2 - 2.2, "$L$ = %g mm" % L, (0, -0.9))
    dim(L + 3.2, -H / 2, L + 3.2, H / 2, "$H$ = %g mm" % H, (1.0, 0), 90)
    dim(-Lin - 3.4, -h / 2, -Lin - 3.4, h / 2, "$h$ = %g mm" % h, (-1.0, 0), 90)
    ax.set_xlim(-Lin - 6.5, L + 6)
    ax.set_ylim(-H / 2 - 6.2, H / 2 + 2)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title("2D generic burner: duct + dump-plane chamber (true scale, design values)", fontsize=9)
    if mesh:
        P, T = _mesh(card)
        d = card["dx0"] * 1e3
        a2 = fig.add_axes([0.72, 0.2, 0.26, 0.62])
        a2.triplot(P[:, 0] * 1e3, P[:, 1] * 1e3, T, color=c["mesh"], lw=0.3)
        a2.plot([-6 * d, 0, 0], [h / 2, h / 2, h / 2 + 10 * d], color=c["wall"], lw=2)
        a2.set_xlim(-6 * d, 10 * d)
        a2.set_ylim(h / 2 - 6 * d, h / 2 + 10 * d)
        a2.set_aspect("equal")
        a2.set_xlabel("$x$ [mm]", fontsize=8)
        a2.set_ylabel("$y$ [mm]", fontsize=8)
        a2.tick_params(labelsize=7)
        a2.set_title("initial mesh at the step corner\n$\\Delta x_0$ = %g mm, %d nodes" % (d, len(P)), fontsize=8)
    return fig


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("card", nargs="?", default=os.path.join(HERE, "case_card.json"))
    ap.add_argument("-o", "--out", default=os.path.join(HERE, "examples", "burner_geometry.png"))
    a = ap.parse_args()
    fig = draw(json.load(open(a.card)))
    fig.savefig(a.out, dpi=160, bbox_inches="tight")
    print("written:", a.out)
