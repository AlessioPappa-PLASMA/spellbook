"""Spellbook toolbox -- interactive companion of the Spellbook (book + repository).

Run locally from the repository root:
    double-click Spellbook.command (macOS/Linux) or Spellbook.bat (Windows)
or
    pip install -r app/requirements.txt
    streamlit run app/spellbook_app.py

Author: Alessio Pappa (UMONS) -- Spellbook. Licence: MIT.
"""
import html
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402
import yaml  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
REPO_URL = "https://github.com/AlessioPappa-PLASMA/spellbook"
BOOK = ROOT / "site" / "docs" / "spellbook.pdf"
sys.path.insert(0, str(ROOT / "tools" / "diagnostics"))
sys.path.insert(0, str(ROOT / "tools" / "tdi_scope"))
sys.path.insert(0, str(ROOT / "tools" / "kinsch_validation"))
import diagnostics as dg  # noqa: E402
import importlib  # noqa: E402
# Streamlit reruns only this script: after a git pull on the hosted app, an already imported tool module would stay
# at its old version (e.g. missing a new function). Reload it at each run (it is light).
dg = importlib.reload(dg)

st.set_page_config(page_title="Spellbook toolbox", page_icon="📖", layout="wide",
                   initial_sidebar_state="auto")

# ------------------------------------------------------------------ look and feel
# Design lab: colours of the author's graphic charter (ink, slate, indigo, orange, rose, violet)
INK, MUTED, LINE, ACCENT, PINK = "#1C1B3A", "#5B6B7C", "#D4D2DE", "#3236A6", "#CC4C8A"
ORANGE, VIOLET = "#F08A3C", "#9A4CC0"
st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Source+Serif+4:opsz,wght@8..60,400;8..60,600;8..60,700&family=Source+Sans+3:wght@400;500;600;700&family=Source+Code+Pro:wght@400;500&display=swap');
:root {{ --ink: {INK}; --slate: {MUTED}; --hair: {LINE}; --indigo: {ACCENT}; --orange: {ORANGE}; --rose: {PINK};
  --paper: #FBFAFD; --mist: #F3F2F8; }}
html, body, [class*="css"], .stMarkdown, .stText, button, input, textarea, select, label {{
  font-family: "Source Sans 3", "Source Sans Pro", -apple-system, "Segoe UI", sans-serif !important;
  -webkit-font-smoothing: antialiased; }}
code, pre, [data-testid="stCode"] * {{ font-family: "Source Code Pro", ui-monospace, Menlo, monospace !important; }}
.stApp {{ background: var(--paper); }}
.block-container {{ max-width: 1080px; padding-top: 2.4rem; padding-bottom: 5rem; }}
h1, h2, h3 {{ font-family: "Source Serif 4", Georgia, serif !important; color: var(--ink); }}
h1 {{ font-weight: 600 !important; font-size: 2.55rem !important; letter-spacing: -0.01em; line-height: 1.12 !important; }}
h2 {{ font-weight: 600 !important; font-size: 1.7rem !important; }}
h3 {{ font-weight: 600 !important; font-size: 1.3rem !important; margin-top: 0.6rem; }}
p, li {{ color: var(--ink); line-height: 1.55; font-size: 1rem; }}
a {{ color: var(--indigo); }}
:focus-visible {{ outline: 2px solid var(--orange) !important; outline-offset: 2px; }}
[data-testid="stSidebar"] {{ background: var(--mist); border-right: 1px solid var(--hair); }}
[data-testid="stSidebarNav"] [data-testid="stNavSectionHeader"], [data-testid="stSidebarNav"] header {{
  font-family: "Source Serif 4", Georgia, serif !important; color: var(--slate) !important; font-size: 0.95rem !important; }}
[data-testid="stSidebarNav"] a[aria-current="page"] {{ background: #fff !important; box-shadow: inset 3px 0 0 var(--orange); }}
header[data-testid="stHeader"] {{ background: transparent; }}
[data-testid="stDecoration"] {{ display: none; }}
#MainMenu, footer {{ visibility: hidden; }}
[data-testid="stVerticalBlockBorderWrapper"] {{ border-radius: 8px !important; border-color: var(--hair) !important;
  background: #fff; box-shadow: none; }}
.stButton > button, .stDownloadButton > button, .stLinkButton > a {{ border-radius: 6px !important;
  padding: 0.38rem 1rem !important; font-weight: 600 !important; border-color: var(--hair) !important; }}
.stButton > button[kind="primary"] {{ background: var(--indigo) !important; border-color: var(--indigo) !important; }}
.stButton > button[kind="primary"]:hover {{ background: #262a86 !important; }}
.stButton > button[kind="primary"] p, .stButton > button[kind="primary"] span {{ color: #fff !important; }}
[data-testid="stMetric"] {{ background: transparent; border-top: 2px solid var(--ink); border-radius: 0;
  padding: 0.55rem 0.1rem 0.4rem; }}
[data-testid="stMetricLabel"] p {{ color: var(--slate) !important; font-size: 0.84rem !important; font-weight: 500; }}
[data-testid="stMetricValue"] {{ font-family: "Source Serif 4", Georgia, serif !important; font-weight: 600;
  font-size: 1.85rem !important; font-variant-numeric: tabular-nums lining-nums; color: var(--ink); }}
[data-baseweb="input"], [data-baseweb="select"] > div {{ border-radius: 6px !important; }}
[data-testid="stExpander"] details {{ border-radius: 8px; border-color: var(--hair); background: #fff; }}
[data-testid="stCode"] pre {{ border-radius: 6px; background: var(--mist) !important; }}
.stTabs [role="tablist"] {{ gap: 1.4rem; border-bottom: 1px solid var(--hair) !important; box-shadow: none !important; }}
.stTabs [role="tablist"]::after, .stTabs [role="tablist"]::before {{ display: none !important; }}
.stTabs [data-testid="stTab"] {{ background: transparent; padding: 0.4rem 0; height: auto; margin: 0 !important;
  border-bottom: 2px solid transparent; }}
.stTabs [data-testid="stTab"] p {{ color: var(--slate) !important; font-weight: 600; font-size: 0.95rem; }}
.stTabs [data-testid="stTab"][aria-selected="true"] {{ border-bottom-color: var(--orange); }}
.stTabs [data-testid="stTab"][aria-selected="true"] p {{ color: var(--ink) !important; }}
.stTabs .react-aria-SelectionIndicator {{ display: none !important; }}
.sb-eyebrow {{ color: var(--slate); font-size: 0.95rem; font-weight: 500; margin-bottom: -0.8rem; }}
.sb-lead {{ color: var(--slate); font-size: 1.15rem; line-height: 1.5; max-width: 46rem; margin: 0.1rem 0 1rem; }}
.sb-byline {{ color: var(--slate); font-size: 0.9rem; margin: -0.5rem 0 0.7rem; }}
.sb-byline b {{ color: var(--ink); font-weight: 600; }}
.sb-rule {{ height: 3px; width: 100%; max-width: 46rem; margin: 0 0 1.8rem;
  background: linear-gradient(90deg, var(--indigo) 0%, var(--indigo) 30%, var(--rose) 48%, var(--orange) 60%, var(--orange) 100%); }}
.sb-cite {{ background: #fff; border: 1px solid var(--hair); border-left: 3px solid var(--rose); border-radius: 6px;
  padding: 0.8rem 1.1rem 0.65rem; margin: 0.3rem 0 0.5rem; }}
.sb-cite-title {{ font-family: "Source Serif 4", Georgia, serif; color: var(--rose); font-weight: 600;
  font-size: 1.02rem; margin-bottom: 0.3rem; }}
.sb-cite-row {{ font-size: 0.93rem; color: var(--ink); padding: 0.18rem 0; display: flex; gap: 0.8rem;
  align-items: baseline; border-top: 1px solid #F0EFF5; }}
.sb-cite-row:first-of-type {{ border-top: none; }}
.sb-cite-role {{ color: var(--slate); font-size: 0.82rem; flex: 0 0 12rem; }}
.sb-cite-ref {{ flex: 1 1 auto; }}
.sb-cite-row a {{ color: var(--indigo); text-decoration: none; font-weight: 600; white-space: nowrap; }}
.sb-tag {{ background: #FBE9F2; color: var(--rose); border-radius: 4px; padding: 0.04rem 0.45rem; font-size: 0.78rem;
  font-weight: 600; white-space: nowrap; }}
.sb-card-title {{ font-family: "Source Serif 4", Georgia, serif; font-weight: 600; font-size: 1.12rem;
  margin-bottom: 0.2rem; color: var(--ink); }}
.sb-card-text {{ color: var(--slate); font-size: 0.95rem; line-height: 1.45; }}
.sb-about-t {{ font-family: "Source Serif 4", Georgia, serif; font-size: 1rem; font-weight: 600; color: var(--ink);
  margin-bottom: 0.2rem; }}
.sb-about {{ font-size: 0.95rem; color: var(--ink); line-height: 1.5; }}
/* home */
.sb-hero {{ margin: 0.4rem 0 2.2rem; }}
.sb-hero h1.sb-title {{ font-family: "Source Serif 4", Georgia, serif !important; font-size: 4.2rem !important;
  font-weight: 600 !important; letter-spacing: -0.02em; line-height: 1 !important; margin: 0 0 0.5rem; padding: 0;
  color: var(--ink); }}
.sb-hero .sb-sub {{ font-family: "Source Serif 4", Georgia, serif; font-style: italic; font-size: 1.45rem;
  color: var(--slate); margin-bottom: 1.1rem; }}
.sb-front {{ width: 100%; height: auto; display: block; margin: 0.6rem 0 0.2rem; }}
.sb-front-cap {{ position: relative; height: 1.4rem; color: var(--slate); font-size: 0.85rem; }}
.sb-front-cap span {{ position: absolute; top: 0; white-space: nowrap; }}
.sb-front-cap .c1 {{ left: 0; }} .sb-front-cap .c2 {{ left: 40.5%; transform: translateX(-50%); color: var(--rose); }}
.sb-front-cap .c3 {{ right: 0; }}
.sb-group {{ font-family: "Source Serif 4", Georgia, serif; font-size: 1.15rem; font-weight: 600; color: var(--slate);
  padding-top: 0.55rem; }}
.sb-hr {{ border-top: 1px solid var(--hair); margin: 0.2rem 0 0.4rem; }}
.sb-tool-text {{ color: var(--slate); font-size: 0.95rem; line-height: 1.45; margin: -0.35rem 0 0.7rem 0.15rem; }}
[data-testid="stPageLink"] a p {{ font-family: "Source Serif 4", Georgia, serif !important; font-weight: 600;
  font-size: 1.08rem; color: var(--ink); }}
@media (max-width: 640px) {{ .sb-hero h1.sb-title {{ font-size: 2.8rem !important; }} h1 {{ font-size: 2rem !important; }} }}
@media (prefers-reduced-motion: reduce) {{ * {{ transition: none !important; animation: none !important; }} }}
</style>
""", unsafe_allow_html=True)

plt.rcParams.update({"font.family": "sans-serif", "font.size": 9.5, "axes.edgecolor": LINE,
                     "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": MUTED, "axes.grid": True,
                     "grid.color": "#EFEEF4", "grid.linewidth": 0.8, "axes.spines.top": False,
                     "axes.spines.right": False, "legend.frameon": False, "figure.dpi": 140})
PALETTE = [ACCENT, ORANGE, PINK, VIOLET, MUTED, "#2E8B57"]


# ------------------------------------------------------------------ helpers
def header(title, lead=None, eyebrow=None):
    if eyebrow:
        st.markdown(f"<div class='sb-eyebrow'>{html.escape(eyebrow.replace(' · ', ': '))}</div>", unsafe_allow_html=True)
    st.title(title)
    if lead:
        st.markdown(f"<div class='sb-lead'>{lead}</div>", unsafe_allow_html=True)
    st.markdown("<div class='sb-byline'>By <b>Alessio Pappa</b></div><div class='sb-rule'></div>",
                unsafe_allow_html=True)


def card_title(t):
    st.markdown(f"<div class='sb-card-title'>{t}</div>", unsafe_allow_html=True)


def copy_box(text, lang=None):
    """Read-only block with Streamlit's copy-to-clipboard button (top right, on hover)."""
    st.code(text, language=lang, wrap_lines=True)


def slider_input(label, lo, hi, value, step, key, fmt=None, help=None):
    """Slider with a box to type the value by hand; both stay in sync (session_state[key])."""
    if key not in st.session_state:
        st.session_state[key] = value
    v = min(max(st.session_state[key], lo), hi)
    st.session_state[key + "_s"] = v
    st.session_state[key + "_n"] = v

    def _sync(src):
        st.session_state[key] = st.session_state[key + src]
    a, b = st.columns([3.2, 1], vertical_alignment="bottom")
    a.slider(label, lo, hi, step=step, key=key + "_s", on_change=_sync, args=("_s",), help=help)
    b.number_input(label + " (value)", lo, hi, step=step, key=key + "_n", on_change=_sync, args=("_n",),
                   format=fmt, label_visibility="collapsed")
    return st.session_state[key]


def download_file(path, label=None, key=None, mime="application/octet-stream"):
    path = Path(path)
    if path.exists():
        st.download_button(label or f"Download {path.name}", path.read_bytes(), file_name=path.name,
                           mime=mime, key=key or str(path), icon=":material/download:")
    else:
        st.caption(f"{path.name} not found in this copy of the repository.")


def zip_folder(folder):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(Path(folder).rglob("*")):
            if f.is_file() and "__pycache__" not in f.parts and not any(p.startswith("result") for p in f.parts):
                z.write(f, f.relative_to(Path(folder).parent))
    return buf.getvalue()


def download_tool(name):
    st.download_button(f"Download {name}", zip_folder(ROOT / "tools" / name), file_name=f"{name}.zip",
                       mime="application/zip", key=f"zip_{name}", icon=":material/download:")


CITATIONS = yaml.safe_load((ROOT / "data" / "citations.yaml").read_text(encoding="utf-8"))


def cite_box(keys, title="If you use this tool, please cite"):
    """Compact pink box with the papers to cite (data/citations.yaml), plus the full references to copy."""
    keys = [keys] if isinstance(keys, str) else keys
    seen, rows, full = set(), [], []
    for k in keys:
        for r in CITATIONS[k]:
            if r["full"] in seen:
                continue
            seen.add(r["full"])
            full.append(r["full"] + (f" https://doi.org/{r['doi']}" if r.get("doi") else "")
                        + (f" ({r['status']})" if r.get("status") else ""))
            link = (f"<a href='https://doi.org/{r['doi']}' target='_blank'>doi ↗</a>" if r.get("doi")
                    else "<span class='sb-tag'>to come</span>")
            rows.append(f"<div class='sb-cite-row'><span class='sb-cite-role'>{html.escape(r['role'])}</span>"
                        f"<span class='sb-cite-ref'>{html.escape(r['short'])}</span>{link}</div>")
    st.markdown(f"<div class='sb-cite'><div class='sb-cite-title'>{html.escape(title)}</div>{''.join(rows)}</div>",
                unsafe_allow_html=True)
    with st.expander("Full references to copy", icon=":material/content_copy:"):
        copy_box("\n\n".join(full))


TOOL_INFO = {
    "t100_4dx": dict(
        what="Represents the T100 combustor by a network of ideal reactors (pilot, premix, main flame, burnout, "
             "dilution) built on its real layout and volumes, with wall heat exchange, and computes a 1D premixed "
             "flame from the premix state.",
        why="Gives in about 40 s what a LES gives in weeks: zone temperatures, CO and NOx, flame speed and the "
            "Pappa number that flags flashback in the premixing channel. Ideal to screen fuels (H₂ blends), steam "
            "or CO₂ dilution and operating points before any CFD.",
        out="Temperatures of every zone, emissions (wet, dry, 15 % O₂), S_L, δ_L, Le, Pa, reactor-network "
            "schematic and data card."),
    "mtt_crn": dict(
        what="Represents the MTT EnerTwin combustor (3.2 kWe, swirl-stabilised, partially premixed) by parallel flame "
             "reactors that carry the spread of local equivalence ratio, a recirculation zone, a burnout plug flow and "
             "the two dilution rows, with a self-consistent EGR loop and a 1D flame at the swirler mixture.",
        why="In one to two minutes it gives the TIT, CO and NOx and shows how H₂ in natural gas (manufacturer limit "
            "23 %) or EGR moves them: screen fuels and operating points before a RANS or LES. Validated at full load "
            "(TIT 1258 K vs 1248 K CFD, NOx 40 vs 43 ppm@15 % O₂ measured) and at the LES point (1270 K vs 1268 K).",
        out="TIT, emissions (wet, dry, 15 % O₂), temperature of every flame pocket, S_L, δ_L, ω̇_c,max, Pa and "
            "Pa/Pa_ref, reactor-network schematic and data card."),
    "tdi_scope": dict(
        what="Computes mesh-converged 1D lean H₂/air flames and derives every quantity that controls "
             "thermo-diffusive instabilities: Zeldovich number (argon substitution), Péclet number, effective and "
             "critical Lewis numbers, and the linear dispersion relation.",
        why="Tells you before running a DNS whether a lean H₂ flame will develop cellular instabilities, how strong "
            "and at which wavelength, and sizes the 2D DNS (domain, cells, turbulence forcing). Validated against "
            "Howarth & Aspden (2022) and Rieth et al. (2023).",
        out="S_L, δ_L, σ, T_ad, Ze (with the table and fit of the Ar-substituted flames behind it), Pe, Le_eff, Le_c, "
            "the dispersion relation ω(k), DNS domain and forcing design."),
    "flame": dict(
        what="Solves a freely propagating 1D premixed flame with Cantera for any fuel blend (H₂, CH₄, NH₃, C₃H₈, CO) "
             "and any mechanism of the Spellbook.",
        why="The quickest way to get the reference scales of a simulation (flame speed, thickness, adiabatic "
            "temperature, expansion ratio), to check that a mechanism behaves for your conditions, and to compute "
            "the inputs of the TFLES model (S_L, δ_L, ω̇_c,max, thickening factor F for your LES mesh).",
        out="S_L, δ_L, T_ad, ω̇_c,max, the TFLES inputs, a full output sheet (transport, Le, Ze-free scales, "
            "burnt state, emissions) and the profiles (csv)."),
    "diagnostics": dict(
        what="Small calculators built on tools/diagnostics, the Python library of all post-processing diagnostics "
             "used in the T100 and TDI studies (balances, emissions, flame, turbulence, stability, cost).",
        why="Avoids the classic mistakes when comparing with experiments or regulations: wet vs dry emissions, "
            "correction to 15 % O₂, ppm vs mg/Nm³, equivalence ratio from flows, position in the regime diagram.",
        out="Corrected emissions, φ and excess air, Ka, Da, Re_t and the regime, flashback indicators (Pa, Pe, "
            "wall gradient vs critical gradient), S_c/S_L, A/A₀ and I₀, and the searchable library of the "
            "functions with their formulas."),
    "cases": dict(
        what="Two YALES2 test cases with input file, user program, Makefile, Slurm script and post-processing: "
             "a 2D DNS of a thermo-diffusively unstable lean H₂ flame (REF), and a 2D generic burner in LES with "
             "dynamic TFLES and AMR (CH₄, or H₂ for flashback).",
        why="Starting a new case from a working one saves weeks. The DNS is the classic TDI reference; the burner "
            "contains every ingredient of the T100 LES on a case that runs on a few nodes.",
        out="The case folders (zip), the reference results of the DNS, the 1D-flame inputs of TFLES for the "
            "burner, and the post-processing along the flame (S_T/S_L, A_T/A₀, I₀, Pa)."),
    "kinsch_validation": dict(
        what="Computes the H₂/air laminar flame speed and ignition delay time of every mechanism of the Spellbook "
             "and compares them with experiments (flame speeds: Dong, Verhelst, Dayma, Lamoureux; shock-tube "
             "IDT: Baranyshyn 2024), with error metrics and rankings.",
        why="The mechanism drives the predicted flame speed, flashback and emissions. This tool makes its choice "
            "objective and reproducible, and shows where each mechanism fails.",
        out="S_L and IDT comparison and ranking figures, error tables, an overall S_L + IDT ranking, and an "
            "IDT calculator for any mechanism."),
}


def about(key):
    i = TOOL_INFO[key]
    with st.container(border=True):
        c = st.columns(3, gap="large")
        for col, (t, txt) in zip(c, [("What it does", i["what"]), ("Why it is useful", i["why"]),
                                     ("What you get", i["out"])]):
            col.markdown(f"<div class='sb-about-t'>{t}</div><div class='sb-about'>{txt}</div>"
                         "<div style='height:.6rem'></div>",
                         unsafe_allow_html=True)


def cantera():
    try:
        import cantera as ct
        return ct
    except ImportError:
        st.error("Cantera is not installed: `pip install cantera` (or `conda install -c conda-forge cantera`).")
        return None


def mechanisms():
    return ["gri30.yaml"] + sorted(p.name for p in (ROOT / "schemes").glob("*.yaml"))


def mech_path(name):
    return name if name == "gri30.yaml" else str(ROOT / "schemes" / name)


@st.cache_data(show_spinner=False)
def mech_species(name):
    ct = cantera()
    return ct.Solution(mech_path(name)).species_names if ct else []


def check_species(mech, needed, what="this case"):
    """Show an error and return False if species of the inputs are absent from the mechanism."""
    names = set(mech_species(mech))
    missing = [s for s in needed if s not in names]
    if not missing:
        return True
    ok = [m for m in mechanisms() if set(needed) <= set(mech_species(m))]
    st.error(f"**{', '.join(missing)}** {'is' if len(missing) == 1 else 'are'} not in **{mech}**, but needed for "
             f"{what}. " + (f"Mechanisms that contain all of {', '.join(needed)}: {', '.join(ok)}." if ok
                            else "No mechanism of the Spellbook contains all of them."), icon=":material/error:")
    return False


def fig_out(fig):
    fig.tight_layout()
    st.pyplot(fig, width="content")


# ------------------------------------------------------------------ pages
def flame_front_svg():
    """Temperature (indigo to orange) and heat release (rose) across a premixed flame front: the hero of the home."""
    x = np.linspace(0, 1000, 161)
    T = 104 - 84 * (1 + np.tanh((x - 430) / 48)) / 2
    q = 104 - 62 * np.exp(-((x - 405) / 34) ** 2)
    pT = "M" + " L".join(f"{a:.1f},{b:.1f}" for a, b in zip(x, T))
    pq = "M0,104 L" + " L".join(f"{a:.1f},{b:.1f}" for a, b in zip(x, q)) + " L1000,104 Z"
    return (f"<svg class='sb-front' viewBox='0 0 1000 112' preserveAspectRatio='none' role='img' "
            f"aria-label='Temperature and heat release across a premixed flame front'>"
            f"<defs><linearGradient id='sbT' x1='0' x2='1' y1='0' y2='0'>"
            f"<stop offset='0' stop-color='{ACCENT}'/><stop offset='0.36' stop-color='{ACCENT}'/>"
            f"<stop offset='0.46' stop-color='{PINK}'/><stop offset='0.56' stop-color='{ORANGE}'/>"
            f"<stop offset='1' stop-color='{ORANGE}'/></linearGradient></defs>"
            f"<path d='{pq}' fill='{PINK}' fill-opacity='0.12' stroke='none'/>"
            f"<line x1='0' y1='104.5' x2='1000' y2='104.5' stroke='{LINE}' stroke-width='1'/>"
            f"<path d='{pT}' fill='none' stroke='url(#sbT)' stroke-width='3.2' stroke-linecap='round' "
            f"vector-effect='non-scaling-stroke'/></svg>"
            "<div class='sb-front-cap'><span class='c1'>Fresh gas</span><span class='c2'>Heat release</span>"
            "<span class='c3'>Burnt gas</span></div>")


HOME_GROUPS = [
    ("Combustors", [("T100 combustor", "Reactor network and 1D flame of the Turbec T100: temperatures, emissions "
                     "and flashback risk in 40 s.", "t100"),
                    ("MTT combustor", "Reactor network and 1D flame of the MTT EnerTwin (3 kWe): TIT, emissions, "
                     "H₂ addition and EGR in 1 to 2 min.", "mtt")]),
    ("Flames", [("1D flame", "Any fuel, any mechanism: flame speed, thickness, T_ad, ω̇_c,max and the TFLES inputs "
                 "for your mesh.", "flame"),
                ("TDI-Scope", "Will a lean H₂ flame become unstable? Ze, Pe, Le_eff, dispersion relation and the "
                 "design of its DNS.", "tdiscope"),
                ("Mechanism validation", "Which mechanism for H₂? Flame speeds and ignition delays against "
                 "experiments.", "kinsch")]),
    ("Simulations", [("Diagnostics", "Emissions, regime, flashback (Pa), I₀, and every post-processing function "
                      "with its formula.", "diag"),
                     ("Test cases", "YALES2 cases to start from: a 2D DNS of TDI and a 2D burner in LES with TFLES "
                      "and AMR.", "cases")]),
    ("Library", [("Quick reference", "Dimensionless numbers, relations, orders of magnitude and commands, "
                  "searchable.", "reference"),
                 ("Kinetic mechanisms", "23 mechanisms in Cantera format to download and inspect.", "schemes"),
                 ("References", "The bibliography of the Spellbook by topic, searchable, in BibTeX.", "refs")]),
]


def page_home():
    st.markdown("<div class='sb-hero'><h1 class='sb-title'>Spellbook</h1>"
                "<div class='sb-sub'>How to become a wizard in numerical combustion</div>"
                "<div class='sb-lead'>The interactive side of the book: run the research tools with your own "
                "inputs, look up a number, download a mechanism or a test case.</div>"
                "<div class='sb-byline'>By <b>Alessio Pappa</b></div>"
                + flame_front_svg() + "</div>", unsafe_allow_html=True)
    for g, items in HOME_GROUPS:
        left, right = st.columns([1, 3.4], gap="large")
        left.markdown(f"<div class='sb-group'>{g}</div>", unsafe_allow_html=True)
        with right:
            st.markdown("<div class='sb-hr'></div>", unsafe_allow_html=True)
            for t, txt, key in items:
                st.page_link(PAGES[key], label=t)
                st.markdown(f"<div class='sb-tool-text'>{txt}</div>", unsafe_allow_html=True)
    left, right = st.columns([1, 3.4], gap="large")
    left.markdown("<div class='sb-group'>Take it with you</div>", unsafe_allow_html=True)
    with right:
        st.markdown("<div class='sb-hr'></div>", unsafe_allow_html=True)
        c = st.columns(3)
        with c[0]:
            st.markdown("<div class='sb-card-title'>The book</div><div class='sb-card-text'>Quick reference, theory, "
                        "simulation, gas turbines and tools, in one PDF.</div>", unsafe_allow_html=True)
            download_file(BOOK, "Download the PDF", mime="application/pdf", key="home_book")
        with c[1]:
            st.markdown("<div class='sb-card-title'>The repository</div><div class='sb-card-text'>Tools, mechanisms, "
                        "data and templates for your machine.</div>", unsafe_allow_html=True)
            st.link_button("Open on GitHub", REPO_URL, icon=":material/open_in_new:")
        with c[2]:
            st.markdown("<div class='sb-card-title'>Simulation log</div><div class='sb-card-text'>One line per run: "
                        "set-up, CPU hours, cost in euros and CO₂.</div>", unsafe_allow_html=True)
            download_file(ROOT / "templates" / "simulation_log_template.xlsx", "Download the template",
                          key="home_xlsx")
    st.write("")
    cite_box(["t100_4dx", "mtt_crn", "tdi_scope", "kinsch_validation", "amr", "modified_cycles", "case_tdi_dns"],
             "Using the Spellbook tools or methods in a publication? Please cite")
    st.page_link(PAGES["about"], label="About the Spellbook: research context and funding",
                 icon=":material/info:")


def page_about():
    header("About", "The Spellbook gathers what was learned during about ten years of numerical combustion: the "
           "equations one ends up knowing by heart, the orders of magnitude one always checks twice, the solver "
           "settings that silently change behaviour, and the small commands that save an hour a day. It is written "
           "for the PhD students, master students and post-docs who will carry the torch.", eyebrow="Spellbook")
    with st.container(border=True):
        a, b = st.columns([4, 1], gap="large", vertical_alignment="center")
        with a:
            card_title("Online resources")
            st.markdown("Every script, kinetic mechanism, data sheet and test case quoted in the Spellbook is available "
                        "on the online Spellbook platform, together with how to cite it:")
            st.markdown(f"[{REPO_URL.replace('https://', '')}]({REPO_URL})")
            download_file(BOOK, "Download the book (PDF)", mime="application/pdf", key="about_book")
        qr = ROOT / "app" / "assets" / "qr_repo.png"
        if qr.exists():
            b.image(str(qr), width=130)
    with st.container(border=True):
        card_title("Research context and funding")
        st.markdown(
            "This work was carried out at the University of Mons (UMONS), Faculty of Engineering (FPMs), in the "
            "Thermal Engineering and Combustion Unit, within the UMONS Micro gAs turbine Research Centre (UMARC).\n\n"
            "Alessio Pappa acknowledges, as Postdoctoral Researcher, the support of the Fonds de la Recherche "
            "Scientifique de Belgique (F.R.S.-FNRS) [CR 40024661].\n\n"
            "The simulations behind the Spellbook benefited from computational resources made available on Lucia, "
            "the Tier-1 supercomputer of the Walloon Region, infrastructure funded by the Walloon Region under the "
            "grant agreement n° 1910247, and on the facilities of the Consortium des Équipements de Calcul Intensif "
            "(CECI), funded by the F.R.S.-FNRS under convention 2.5020.11.\n\n"
            "The author thanks the CORIA laboratory, and in particular Vincent Moureau and Ghislain Lartigue, for "
            "providing access to the YALES2 code.")
        st.write("")
        logos = ROOT / "app" / "assets" / "logos"
        cols = st.columns([1.2, 1.1, 1.0, 1.1, 0.7], gap="large", vertical_alignment="center")
        for col, name in zip(cols, ["umons", "fpms", "thermal_combustion", "umarc", "fnrs"]):
            f = logos / f"{name}.png"
            if f.exists():
                col.image(str(f), width="stretch")
        st.write("")
    st.write("")
    cite_box(["t100_4dx", "mtt_crn", "tdi_scope", "kinsch_validation", "amr", "modified_cycles", "case_tdi_dns"],
             "Using the Spellbook tools or methods in a publication? Please cite")
    st.caption("Text CC BY 4.0, code MIT.")


def _match(q, *fields):
    return not q or any(q.lower() in str(f).lower() for f in fields)


def page_reference():
    header("Quick reference", "Every formula and command has a copy button (top right of its box): formulas are "
           "copied as LaTeX, commands as plain text.", eyebrow="Spellbook")
    q = st.text_input("Search", placeholder="Search: Karlovitz, slurm, flame thickness…",
                      label_visibility="collapsed")
    tabs = st.tabs(["Dimensionless numbers", "Orders of magnitude", "Command line"])
    data = ROOT / "data"
    with tabs[0]:
        for n in yaml.safe_load((data / "dimensionless.yaml").read_text(encoding="utf-8")):
            if not _match(q, n.get("name"), n.get("symbol"), n.get("meaning"), n.get("typical")):
                continue
            with st.container(border=True):
                a, b = st.columns([2, 3], gap="large")
                a.markdown(f"<div class='sb-card-title'>{n['name'][0].upper() + n['name'][1:]}</div>"
                           f"<div style='color:{MUTED};font-size:.9rem'>{n.get('meaning', '')}</div>",
                           unsafe_allow_html=True)
                if n.get("typical"):
                    a.markdown(n["typical"])
                b.latex(n["definition"])
                with b:
                    copy_box(n["definition"], "latex")
        download_file(data / "dimensionless.yaml", key="dl_dimensionless")
    with tabs[1]:
        for d in yaml.safe_load((data / "orders_of_magnitude.yaml").read_text(encoding="utf-8")):
            items = [it for it in d["items"] if _match(q, d["domain"], *it)]
            if not items:
                continue
            with st.container(border=True):
                card_title(d["domain"])
                st.markdown("| Quantity | Value |\n|---|---|\n" + "\n".join(f"| {k} | {v} |" for k, v in items))
                with st.expander("Copy as text", icon=":material/content_copy:"):
                    copy_box("\n".join(f"{k}\t{v}" for k, v in items))
        download_file(data / "orders_of_magnitude.yaml", key="dl_magnitudes")
    with tabs[2]:
        for sec, rows in yaml.safe_load((data / "commands.yaml").read_text(encoding="utf-8")).items():
            rows = [r for r in rows if _match(q, sec, *r)]
            if not rows:
                continue
            with st.container(border=True):
                card_title(sec.replace("_", " ").capitalize())
                for cmd, desc in rows:
                    a, b = st.columns([3, 2], vertical_alignment="center")
                    with a:
                        copy_box(str(cmd), "bash")
                    b.markdown(f"<span style='color:{MUTED}'>{desc}</span>", unsafe_allow_html=True)
        download_file(data / "commands.yaml", key="dl_commands")


def page_schemes():
    header("Kinetic mechanisms", "The mechanisms of the Spellbook in Cantera YAML format, from H₂/O₂ to NH₃ and "
           "nitrogen chemistry. Always cite the original paper of a mechanism.", eyebrow="Spellbook")
    readme = (ROOT / "schemes" / "README.md").read_text(encoding="utf-8")
    data = []
    for line in readme.splitlines():
        if line.startswith("| `"):
            c = [x.strip() for x in line.strip("|").split("|")]
            data.append(dict(file=c[0].strip("`"), species=c[1], reactions=c[2], use=c[3], reference=c[4]))
    df = pd.DataFrame(data)
    use = st.multiselect("Filter by use", sorted(set(df.use)), placeholder="All uses")
    if use:
        df = df[df.use.isin(use)]
    st.dataframe(df, hide_index=True, width="stretch")
    st.caption("⚠ = reference still to be confirmed.")
    with st.container(border=True):
        a, b = st.columns([1, 2], gap="large")
        with a:
            f = st.selectbox("Mechanism", df.file.tolist())
            download_file(ROOT / "schemes" / f, f"Download {f}", key=f"mech_{f}")
            st.download_button("Download all (zip)", zip_folder(ROOT / "schemes"), file_name="schemes.zip",
                               key="allmech", icon=":material/folder_zip:")
        with b:
            sp = mech_species(f)
            if sp:
                card_title(f"{len(sp)} species")
                copy_box(" ".join(sp))


# ---- T100
FUEL_SPECIES = ["CH4", "C2H6", "C3H8", "H2", "NH3", "CO", "CO2", "N2"]
FUEL_PRESETS = {
    "100 % CH₄": {"CH4": 100.0},
    "Natural gas": {"CH4": 82.7, "C2H6": 3.18, "C3H8": 0.54, "CO2": 1.14, "N2": 12.44},
    "H₂ / CH₄ blend": None,
    "100 % H₂": {"H2": 100.0},
    "NH₃ / H₂ 70/30": {"NH3": 70.0, "H2": 30.0},
    "Custom": "custom",
}


def page_t100():
    header("T100 combustor", "Hybrid 0D/1D model of the Turbec T100 micro gas turbine combustor.",
           eyebrow="Tool · t100_4dx")
    about("t100_4dx")
    cite_box("t100_4dx")
    download_tool("t100_4dx")
    st.subheader("Inputs")
    with st.container(border=True):
        card_title("Fuel")
        preset = st.segmented_control("Fuel", list(FUEL_PRESETS), default="100 % CH₄",
                                      label_visibility="collapsed") or "100 % CH₄"
        if FUEL_PRESETS[preset] is None:
            xh2 = slider_input("H₂ in the fuel [% vol] (rest CH₄)", 0.0, 100.0, 30.0, 1.0, key="t100_xh2")
            fuel = {"H2": float(xh2), "CH4": 100.0 - xh2}
        elif FUEL_PRESETS[preset] == "custom":
            cols = st.columns(len(FUEL_SPECIES))
            fuel = {s: cols[i].number_input(f"{s} [%]", 0.0, 100.0, 100.0 if s == "CH4" else 0.0, 1.0,
                                            key=f"fu_{s}") for i, s in enumerate(FUEL_SPECIES)}
        else:
            fuel = dict(FUEL_PRESETS[preset])
        fuel = {k: v for k, v in fuel.items() if v > 0}
        tot = sum(fuel.values()) or 1.0
        st.caption("Composition [% vol, normalised]: " + ", ".join(f"{k} {100 * v / tot:.3g}" for k, v in fuel.items()))
    c1, c2 = st.columns(2, gap="medium")
    with c1, st.container(border=True):
        card_title("Operating point")
        a, b = st.columns(2)
        p = a.number_input("Pressure [bar]", 2.0, 8.0, 4.0, 0.1)
        Pth = b.number_input("Thermal power, LHV [kW]", 100.0, 400.0, 330.0, 5.0)
        Tair = a.number_input("Air after recuperator [K]", 500.0, 1000.0, 865.0, 5.0)
        tfuel = b.number_input("Fuel temperature [K]", 150.0, 400.0, 300.0, 5.0)
        mox = a.number_input("Oxidiser mass flow [kg/s]", 0.3, 1.0, 0.8, 0.01)
    with c2, st.container(border=True):
        card_title("Oxidiser dilution")
        omega = slider_input("Steam Ω, mass fraction in the oxidiser [-]", 0.0, 0.20, 0.0, 0.005, key="t100_om",
                             fmt="%.3f")
        yco2 = slider_input("CO₂ in the air (EGR), mass fraction [-]", 0.0, 0.10, 0.0, 0.005, key="t100_co2",
                            fmt="%.3f")
    with st.container(border=True):
        card_title("Chemistry")
        a, b, c = st.columns([2, 1.2, 1], vertical_alignment="bottom")
        ms = mechanisms()
        dm = "otomo.yaml" if "NH3" in fuel and "CH4" not in fuel else (
            "okafor.yaml" if "NH3" in fuel else "gri30.yaml" if "CH4" in fuel else "ucsd.yaml")
        mech = a.selectbox("Mechanism", ms, index=ms.index(dm), key=f"t100_mech_{dm}",
                           help="Default: GRI-Mech 3.0 for CH₄, UCSD for H₂, Otomo for NH₃/H₂, Okafor for NH₃/CH₄.")
        transport = b.segmented_control("Transport", ["Mix", "Multi"],
                                        default="Mix" if "CH4" in fuel else "Multi") or "Mix"
        soret = c.toggle("Soret effect", value=(transport == "Multi"), disabled=(transport != "Multi"),
                         help="Thermal diffusion; available with multicomponent transport only.")
        soret = bool(soret and transport == "Multi")
    needed = list(fuel) + ["O2", "N2"] + (["H2O"] if omega > 0 else []) + (["CO2"] if yco2 > 0 else [])
    ok = bool(fuel) and check_species(mech, needed, "this fuel and oxidiser")
    if not fuel:
        st.error("Give at least one fuel species.", icon=":material/error:")
    if ok:
        absent = [s for s in ("CO", "NO", "NO2") if s not in mech_species(mech)]
        if absent:
            st.info(f"{', '.join(absent)} not in {mech}: the corresponding emissions will be reported as nan.",
                    icon=":material/info:")
    if st.button("Run the model  ·  about 40 s", type="primary", disabled=not ok, icon=":material/play_arrow:"):
        ov = dict(p=p * 1e5, Tin_air=Tair, mdot_oxidizer_tot=mox, Pth=Pth, OMEGA=omega, YCO2_air=yco2, MECH=mech,
                  TRANSPORT=transport, SORET=soret, Tin_fuel=tfuel, FUEL={k: v / tot for k, v in fuel.items()},
                  LOGLEVEL=0, SAVE_PLOTS=True, SAVE_PNG=True, SHOW_PLOTS=False)
        work = Path(tempfile.mkdtemp(prefix="t100_"))
        env = dict(os.environ, T100_OVERRIDES=json.dumps(ov), MPLBACKEND="Agg")
        with st.spinner("Running the reactor network and the 1D flame…"):
            r = subprocess.run([sys.executable, str(ROOT / "tools" / "t100_4dx" / "t100_4dx_mkV.py")], cwd=work,
                               env=env, capture_output=True, text=True, timeout=1200)
        st.session_state["t100_result"] = dict(out=r.stdout + r.stderr, ok=r.returncode == 0, work=str(work),
                                                inputs=ov)
    res = st.session_state.get("t100_result")
    if not res:
        return
    out = res["out"]
    if not res["ok"]:
        err = [l for l in out.splitlines() if "Error" in l]
        st.error("The run failed. " + (err[-1] if err else "See the full output below."), icon=":material/error:")

    def grab(pat):
        m = re.search(pat, out)
        return float(m.group(1)) if m else np.nan
    sl = grab(r"S_L0\s+=\s+([\d.eE+-]+)")
    dl = grab(r"Thermal flame thickness\s+=\s+([\d.]+)")
    tad = grab(r"T burnt \(end of domain\)\s+=\s+([\d.]+)")
    wc = grab(r"omega_c,max = .*?= ([\d.eE+-]+) kg/m3/s")
    pa = grab(r"Pa = \(V/e\)\.\(D_th,u/S_L0\^2\) = ([\d.]+)")
    tx = grab(r"Exit T vs global HP-equilibrium T : ([\d.]+)")
    co = grab(r"CO @15%O2 dry\s+(?:\S+\s+){4}([\d.]+)")
    nox = grab(r"NOx @15%O2 dry\s+(?:\S+\s+){4}([\d.]+)")
    st.subheader("Results")
    k = st.columns(4)
    k[0].metric("S_L0 [m/s]", f"{sl:.3f}")
    k[1].metric("δ_L [µm]", f"{dl:.0f}")
    k[2].metric("T_ad, 1D flame [K]", f"{tad:.0f}")
    k[3].metric("ω̇_c,max [kg/m³/s]", f"{wc:.4g}", help="Peak of |ω̇_CO2|+|ω̇_H2O|+|ω̇_CO| in the 1D flame: the "
                "OMEGA_C_MAX input of TFLES.")
    k = st.columns(4)
    k[0].metric("Pa [-]", f"{pa:.2f}", help="Flashback number Pa = (V/e)(D_th/S_L²): velocity gradient of the premixing channel over the "
                "flame rate. The smaller, the closer to flashback: keep it at the level of the CH₄ reference "
                "(see the book, chapter Combustors, hydrogen and LES).")
    k[1].metric("Exit T ≈ TIT [K]", f"{tx:.0f}")
    k[2].metric("CO [ppmvd @15 % O₂]", f"{co:.1f}")
    k[3].metric("NOx [ppmvd @15 % O₂]", f"{nox:.2f}")
    summ = [l for l in out.splitlines() if re.search(r"ppm|S_L0|thickness|Pa = |Exit T|phi|T_", l)]
    with st.expander("Key results to copy", icon=":material/content_copy:"):
        copy_box(f"S_L0 = {sl:.4f} m/s\ndelta_L = {dl:.0f} um\nT_ad = {tad:.0f} K\nomega_c,max = {wc:.4e} kg/m3/s\n"
                 f"Pa = {pa:.2f}\nT_exit = {tx:.0f} K\nCO = {co:.2f} ppmvd@15%O2\nNOx = {nox:.2f} ppmvd@15%O2\n"
                 + "\n".join(summ[:40]))
    work = Path(res["work"])
    for png in sorted(work.glob("*.png")):
        with st.container(border=True):
            st.image(str(png), width="stretch")
    with st.expander("Full output", icon=":material/terminal:"):
        st.code(out[-15000:], language=None)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("output.txt", out)
        z.writestr("inputs.json", json.dumps(res.get("inputs", {}), indent=2))
        for f in work.glob("*.*"):
            z.write(f, f.name)
    st.download_button("Download the results (zip)", buf.getvalue(), file_name="t100_4dx_results.zip",
                       icon=":material/download:")

# ---- MTT
NG_BE = {"CH4": 90.4, "C2H6": 4.7, "C3H8": 1.3, "CO2": 1.7, "N2": 1.9}
MTT_POINTS = {
    "Full load · NG + EGR": dict(p=2.8, T=976.0, air=0.0558, egr=0.25, Pth=27.0, Tf=476.0, ch4=False),
    "Part load · NG, no EGR, 20 kW": dict(p=2.8, T=976.0, air=0.0558, egr=0.0, Pth=20.0, Tf=476.0, ch4=False),
    "LES point · CH₄ (old burner)": dict(p=3.0, T=979.0, air=0.0543, egr=0.0, Pth=20.3, Tf=457.0, ch4=True),
    "Custom": None,
}


def page_mtt():
    header("MTT combustor", "Hybrid 0D/1D model of the MTT EnerTwin micro gas turbine combustor (3 kWe, "
           "swirl-stabilised, partially premixed).", eyebrow="Tool · mtt_crn")
    about("mtt_crn")
    cite_box("mtt_crn")
    download_tool("mtt_crn")
    st.subheader("Inputs")
    with st.container(border=True):
        card_title("Operating point")
        pt = st.segmented_control("Point", list(MTT_POINTS), default="Full load · NG + EGR",
                                  label_visibility="collapsed", key="mtt_pt") or "Full load · NG + EGR"
        d = MTT_POINTS[pt] or MTT_POINTS["Full load · NG + EGR"]
        cus = MTT_POINTS[pt] is None
        a, b, c = st.columns(3)
        p = a.number_input("Pressure [bar]", 1.5, 5.0, d["p"], 0.1, disabled=not cus, key=f"mtt_p_{pt}")
        Tair = b.number_input("Air after recuperator [K]", 600.0, 1100.0, d["T"], 5.0, disabled=not cus,
                              key=f"mtt_T_{pt}")
        air = c.number_input("Fresh air [kg/s]", 0.02, 0.10, d["air"], 0.001, format="%.4f", disabled=not cus,
                             key=f"mtt_air_{pt}")
        Pth = a.number_input("Thermal power, LHV [kW]", 5.0, 40.0, d["Pth"], 0.5, disabled=not cus,
                             key=f"mtt_P_{pt}")
        tf = b.number_input("Fuel temperature [K]", 250.0, 600.0, d["Tf"], 5.0, disabled=not cus, key=f"mtt_tf_{pt}")
        egr = c.number_input("EGR, share of the flue gas [-]", 0.0, 0.5, d["egr"], 0.01, disabled=not cus,
                             key=f"mtt_egr_{pt}", help="About 0.25 at full load (98 % valve), 0 at part load.")
    with st.container(border=True):
        card_title("Fuel")
        base = {"CH4": 100.0} if d["ch4"] else NG_BE
        st.caption("Base fuel: " + ("CH₄" if d["ch4"] else "Belgian grid natural gas (CH₄ 90.4, C₂H₆ 4.7, "
                                                           "C₃H₈ 1.3, CO₂ 1.7, N₂ 1.9 % vol)"))
        xh2 = slider_input("H₂ added to the base fuel [% vol]", 0.0, 100.0, 0.0, 1.0, key="mtt_xh2",
                           help="Manufacturer limit: 23 % vol (protects the swirler from the flame).")
        if xh2 > 23:
            st.warning(f"{xh2:.0f} % H₂ is above the manufacturer limit of 23 %: outside the experience of the machine.",
                       icon=":material/warning:")
        fuel = {k: v * (1 - xh2 / 100) for k, v in base.items()}
        if xh2 > 0:
            fuel["H2"] = xh2
    with st.container(border=True):
        card_title("Model (advanced)")
        a, b, c = st.columns(3)
        fsw = a.number_input("Swirler air share [-]", 0.10, 0.50, 0.25, 0.01, key="mtt_fsw")
        fup = b.number_input("Fuel injected upstream of the vanes [-]", 0.0, 1.0, 0.5, 0.05, key="mtt_fup",
                             help="The current injector distributes the fuel slightly upstream and downstream of the "
                                  "swirler; upstream fuel premixes better (unmixedness 0.2 vs 0.6).")
        ent = c.number_input("DH1 jets entrained into the CRZ [-]", 0.0, 0.6, 0.15, 0.05, key="mtt_ent",
                             help="Tuned once on the full-load NOx (0.15).")
        a, b, c, d = st.columns([2, 1.3, 0.9, 1.2], vertical_alignment="bottom")
        ms = mechanisms()
        mech = a.selectbox("Mechanism", ms, index=ms.index("gri30.yaml"), key="mtt_mech",
                           help="GRI-Mech 3.0 (NOx chemistry) is the reference for natural gas and H₂ blends.")
        transport = b.segmented_control("Transport (1D flame)", ["Mix", "Multi"], default="Mix",
                                        key="mtt_tr") or "Mix"
        soret = c.toggle("Soret effect", value=False, disabled=(transport != "Multi"), key="mtt_soret",
                         help="Thermal diffusion; multicomponent transport only.")
        soret = bool(soret and transport == "Multi")
        flame = d.toggle("1D flame and Pa", value=True, key="mtt_fl")
        st.caption("About 1 min (2 min with H₂: the H₂-free reference flame is added for Pa/Pa_ref; multicomponent "
                   "transport takes a few times longer).")
    needed = list(fuel) + ["O2", "N2", "CO2", "H2O"]
    ok = check_species(mech, needed, "this fuel and the EGR products")
    if st.button("Run the model", type="primary", disabled=not ok, icon=":material/play_arrow:", key="mtt_go"):
        tot = sum(fuel.values())
        ov = dict(p=p * 1e5, Tin_air=Tair, mdot_air_fresh=air, EGR_RATE=egr, Pth=Pth, Tin_fuel=tf,
                  FUEL={k: v / tot for k, v in fuel.items()}, FRAC_SWIRL=fsw,
                  FRAC_DH1=0.40 * (1 - fsw) / 0.75, FRAC_DH2=0.35 * (1 - fsw) / 0.75, FUEL_UPSTREAM=fup,
                  ENTRAIN_DH1=ent, MECH=mech, TRANSPORT=transport, SORET=soret, FLAME_1D=bool(flame), SAVE_PLOTS=True, SAVE_PNG=True,
                  SHOW_PLOTS=False)
        work = Path(tempfile.mkdtemp(prefix="mtt_"))
        env = dict(os.environ, MTT_OVERRIDES=json.dumps(ov), MPLBACKEND="Agg")
        with st.spinner("Running the reactor network and the 1D flame…"):
            r = subprocess.run([sys.executable, str(ROOT / "tools" / "mtt_crn" / "mtt_crn.py")], cwd=work, env=env,
                               capture_output=True, text=True, timeout=1200)
        st.session_state["mtt_result"] = dict(out=r.stdout + r.stderr, ok=r.returncode == 0, work=str(work),
                                               inputs=ov)
    res = st.session_state.get("mtt_result")
    if not res:
        return
    out = res["out"]
    if not res["ok"]:
        err = [l for l in out.splitlines() if "Error" in l]
        st.error("The run failed. " + (err[-1] if err else "See the full output below."), icon=":material/error:")

    def grab(pat):
        m = re.search(pat, out)
        return float(m.group(1)) if m else np.nan
    tit = grab(r"TIT \(combustor exit\)\s+=\s+([\d.]+)")
    co = grab(r"Exit emissions: CO = ([\d.]+) ppmvd")
    nox = grab(r"NOx = ([\d.]+) ppmvd@15%O2, UHC")
    sl = grab(r"S_L0\s+=\s+([\d.eE+-]+)")
    pa = grab(r"Pa = \(V/e\)\.\(D_th,u/S_L0\^2\) = ([\d.]+)")
    par = grab(r"Pa / Pa_ref = ([\d.]+)")
    st.subheader("Results")
    k = st.columns(3)
    k[0].metric("TIT [K]", f"{tit:.0f}")
    k[1].metric("NOx [ppmvd @15 % O₂]", f"{nox:.1f}")
    k[2].metric("CO [ppmvd @15 % O₂]", f"{co:.1f}", help="Under-predicted by the network (about 6 vs 40 ppm "
                "measured at full load): read the trend, not the level.")
    k = st.columns(3)
    k[0].metric("S_L0, mean swirler mixture [m/s]", f"{sl:.3f}")
    k[1].metric("Pa [-]", f"{pa:.3f}", help="Partially premixed burner: compare with the H₂-free fuel (Pa/Pa_ref), "
                "not with the Pa > 1 rule of a premixed channel.")
    k[2].metric("Pa / Pa_ref [-]", "—" if np.isnan(par) else f"{par:.2f}",
                help="Ratio to the H₂-free fuel at the same point. The manufacturer limit (23 % H₂ in NG at full "
                     "load) gives about 0.79.")
    summ = [l for l in out.splitlines() if re.search(r"ppm|S_L0|thickness|Pa |TIT|PHI|flame PSR|CRZ|Oxidiser", l)]
    with st.expander("Key results to copy", icon=":material/content_copy:"):
        copy_box(f"TIT = {tit:.0f} K\nNOx = {nox:.2f} ppmvd@15%O2\nCO = {co:.2f} ppmvd@15%O2\n"
                 f"S_L0 = {sl:.4f} m/s\nPa = {pa:.4f}\n" + "\n".join(summ[:40]))
    work = Path(res["work"])
    for png in sorted(work.glob("*.png")):
        with st.container(border=True):
            st.image(str(png), width="stretch")
    with st.expander("Full output", icon=":material/terminal:"):
        st.code(out[-15000:], language=None)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("output.txt", out)
        z.writestr("inputs.json", json.dumps(res.get("inputs", {}), indent=2))
        for f in work.glob("*.*"):
            z.write(f, f.name)
    st.download_button("Download the results (zip)", buf.getvalue(), file_name="mtt_crn_results.zip",
                       icon=":material/download:")


# ---- tdi_scope
FT_PRESETS = {"REF · 298 K, 1 bar": (298.0, 1.0), "HT · 800 K, 1 bar": (800.0, 1.0),
              "HP · 298 K, 20 bar": (298.0, 20.0), "GT · 800 K, 20 bar": (800.0, 20.0), "Custom": None}


@st.cache_data(show_spinner=False, max_entries=32)
def run_tdi_scope(Tu, p_bar, phi, mech, transport, soret, accurate, xnh3=0.0):
    import importlib
    import tdi_scope as ft
    ft = importlib.reload(ft)
    ft.KIN_FILE = mech_path(mech)
    ft.FUEL = f"H2:{100 - xnh3}, NH3:{xnh3}" if xnh3 > 0 else "H2:1"
    ft.TRANSPORT = transport
    ft.SORET = soret
    if not accurate:
        ft.STAGES = ft.STAGES[:3]
        ft.CONV_TOL = 0.01
        ft.ZE_AR_FRACTIONS = [0.0, 0.1, 0.2]
    R = ft.set_le_state(ft.compute_case("APP", dict(Tu=Tu, p=p_bar * 1e5, phi=phi)))
    disp = ft.dispersion(R)
    k, om = ft.dispersion_curve(R, disp, k_bar_max=0.6)
    dns = ft.dns_setup(R)
    forc = ft.forcing_design(R, dns["Lx_m"])
    clean = {kk: v for kk, v in R.items() if not isinstance(v, (list, dict))}
    clean["ze_rows"] = [dict(r) for r in R.get("ze_rows", [])]
    return clean, disp, k.tolist(), om.tolist(), dns, forc


def page_tdiscope():
    header("TDI-Scope", "Thermo-diffusive instabilities of lean H₂/air flames, from 1D flames to the design of "
           "a 2D DNS.", eyebrow="Tool · tdi_scope")
    about("tdi_scope")
    cite_box("tdi_scope")
    download_tool("tdi_scope")
    st.subheader("Inputs")
    with st.container(border=True):
        card_title("Case (the four flames of the book, or your own)")
        preset = st.segmented_control("Case", list(FT_PRESETS), default="REF · 298 K, 1 bar",
                                      label_visibility="collapsed") or "REF · 298 K, 1 bar"
        custom = FT_PRESETS[preset] is None
        T0, p0 = FT_PRESETS[preset] or (298.0, 1.0)
        a, b, c = st.columns(3)
        Tu = a.number_input("Unburnt temperature [K]", 250.0, 1000.0, T0, 10.0, disabled=not custom,
                            key=f"ft_T_{preset}")
        p = b.number_input("Pressure [bar]", 0.5, 40.0, p0, 0.5, disabled=not custom, key=f"ft_p_{preset}")
        phi = c.number_input("Equivalence ratio φ [-]", 0.25, 1.0, 0.5, 0.05)
        xnh3 = slider_input("NH₃ in the fuel [% vol] (rest H₂)", 0.0, 90.0, 0.0, 5.0, key="ft_nh3",
                            help="H₂/NH₃ blends: the fuel Lewis number is the volume-weighted Σ xᵢ Leᵢ; Pe stays "
                                 "based on H₂.")
        a, b, c, d = st.columns([2, 1.6, 0.9, 1.3], vertical_alignment="bottom")
        ms = mechanisms()
        dm = "otomo.yaml" if xnh3 > 0 else "burke.yaml"
        mech = a.selectbox("Mechanism", ms, index=ms.index(dm), key=f"ft_mech_{dm}")
        tr = b.segmented_control("Transport", ["mixture-averaged", "multicomponent"], default="mixture-averaged",
                                 key="ft_tr") or "mixture-averaged"
        soret = c.toggle("Soret", value=False, disabled=(tr != "multicomponent"), key="ft_soret",
                         help="Thermal diffusion; multicomponent transport only.")
        acc = d.segmented_control("Accuracy", ["Fast", "Converged"], default="Fast", key="ft_acc",
                                  help="Fast: about 10 s, S_L within about 1 %. Converged: mesh convergence to "
                                       "0.2 %, a few minutes.") or "Fast"
    ok = check_species(mech, ["H2", "O2", "N2", "AR"] + (["NH3"] if xnh3 > 0 else []),
                       "tdi_scope (H₂ or H₂/NH₃ flame, Ze by argon substitution)")
    if st.button("Compute", type="primary", disabled=not ok, icon=":material/play_arrow:", key="ft_go"):
        with st.spinner("Converging the 1D flames (Ze needs a few extra flames)…"):
            try:
                st.session_state["ft_result"] = run_tdi_scope(
                    Tu, p, phi, mech, tr, bool(soret and tr == "multicomponent"), acc == "Converged", float(xnh3)) \
                    + ((Tu, p, phi, mech, tr + (" + Soret" if soret and tr == "multicomponent" else ""), acc,
                        float(xnh3)),)
            except Exception as e:  # noqa: BLE001
                st.error(f"The flame did not converge: {e}", icon=":material/error:")
                return
    if "ft_result" not in st.session_state:
        return
    R, disp, k, om, dns, forc, case = st.session_state["ft_result"]
    st.subheader("Results")
    fuel_txt = f"H₂/NH₃ {100 - case[6]:g}/{case[6]:g} % vol" if len(case) > 6 and case[6] > 0 else "H₂"
    st.caption(f"{fuel_txt}, T_u = {case[0]:.0f} K, p = {case[1]:g} bar, φ = {case[2]}, {case[3]}, {case[4]}, "
               f"{case[5].lower()}")
    m = st.columns(4)
    m[0].metric("S_L [cm/s]", f"{R['SL'] * 100:.2f}")
    m[1].metric("δ_L [µm]", f"{R['delta_L'] * 1e6:.1f}")
    m[2].metric("σ = ρu/ρb [-]", f"{R['sigma']:.2f}")
    m[3].metric("T_ad [K]", f"{R['Tad']:.0f}")
    m = st.columns(4)
    m[0].metric("Ze [-]", f"{R['Ze']:.2f}")
    m[1].metric("Pe [-]", f"{R['Pe']:.3f}")
    m[2].metric("Le_eff / Le_c [-]", f"{R['Le_eff']:.3f} / {disp['Le_c']:.3f}")
    m[3].metric("Ze/Pe [-]", f"{R['Ze_over_Pe']:.1f}", help="The larger, the more unstable (see the book, "
                "chapter Thermo-diffusive instabilities).")
    if R["Le_eff"] < disp["Le_c"]:
        st.info("Le_eff < Le_c: the second-order term is destabilising, thermo-diffusive instabilities are expected "
                "at all wavelengths covered by the model.", icon=":material/insights:")
    else:
        lm = disp.get("lambda_m_over_deltaL", np.nan)
        st.info(f"Le_eff ≥ Le_c: the model predicts a cut-off; most unstable wavelength λ_m ≈ {lm:.0f} δ_L"
                + ("." if disp.get("valid", True) else ", outside its validity (λ < 2π δ_L): a linear DNS is needed."),
                icon=":material/insights:")
    ze_rows = R.get("ze_rows") or []
    if ze_rows:
        with st.expander("Zeldovich number: the flames behind it", icon=":material/function:"):
            st.markdown(
                "Ze is not read from the mechanism: it comes from **a family of 1D flames**. Part of the N₂ of the "
                "oxidiser is replaced by Ar at fixed φ and T_u. Ar has a lower c_p than N₂, so T_ad rises while the "
                "chemistry stays the same. All flames are solved on the **same grid level**, then a straight line "
                "is fitted through ln(ρ_u S_L) against 1/T_ad (large activation energy asymptotics, "
                "ρ_u S_L ∝ exp(−E_a / 2RT_ad)):")
            st.latex(r"\frac{E_a}{R} = -2\,\frac{d \ln(\rho_u S_L)}{d(1/T_{ad})}, \qquad "
                     r"Ze = \frac{E_a}{R}\,\frac{T_{ad}-T_u}{T_{ad}^2}")
            copy_box(r"E_a/R = -2 \, d\ln(\rho_u S_L)/d(1/T_{ad}), \quad Ze = (E_a/R)(T_{ad}-T_u)/T_{ad}^2", "latex")
            df = pd.DataFrame([{"Ar replacing N₂ [%]": r["dilution_pct"], "T_ad [K]": round(r["Tad"], 1),
                                "S_L [cm/s]": round(r["SL_cm_s"], 3), "ln(ρ_u S_L) [-]": round(r["ln_rho_SL"], 5),
                                "1/T_ad [1/K]": f"{r['inv_Tad']:.6e}", "grid points": r["npts"]} for r in ze_rows])
            a, b = st.columns([3, 2], gap="large")
            with a:
                x = np.array([r["inv_Tad"] for r in ze_rows]) * 1e4
                y = np.array([r["ln_rho_SL"] for r in ze_rows])
                sl, ic = np.polyfit(x, y, 1)
                fig, ax = plt.subplots(figsize=(5.0, 3.0))
                xx = np.linspace(x.min(), x.max(), 20)
                ax.plot(xx, sl * xx + ic, color=INK, lw=1, ls="--", label="linear fit")
                ax.plot(x, y, "o", color=ACCENT, ms=6, label="1D flames")
                for xi, yi, r in zip(x, y, ze_rows):
                    ax.annotate(f"{r['dilution_pct']:.0f} % Ar", (xi, yi), textcoords="offset points",
                                xytext=(6, 4), fontsize=7, color=MUTED)
                ax.set_xlabel("10⁴ / T_ad [1/K]")
                ax.set_ylabel("ln(ρ_u S_L) [-]")
                ax.legend(frameon=False, fontsize=8)
                fig_out(fig)
            with b:
                st.metric("E_a/R [K]", f"{R['EoverR']:.0f}")
                st.metric("Ze [-]", f"{R['Ze']:.3f}")
                st.metric("max |residual| [-]", f"{R['Ze_resid']:.1e}",
                          help="Distance of the worst flame to the straight line. Above ~1e-2 the flames are not "
                               "converged on the same grid, or the dilution range is too wide.")
            st.dataframe(df, hide_index=True, width="stretch")
            st.caption(f"{len(ze_rows)} flames ({'Fast mode: 0, 10, 20 % Ar on a coarse grid' if len(ze_rows) < 5 else 'Converged mode: 0 to 20 % Ar every 5 %'}). "
                       "Ze is evaluated at the T_ad of the undiluted flame. Fast mode can be ~6 % off: on REF "
                       "(298 K, 1 bar, φ 0.5) the coarse grid gives Ze ≈ 10.7, the converged grid 10.12. "
                       "Alternative in the script: ZE_METHOD = 'N2' (N₂ content ±3 %).")
            copy_box(df.to_csv(index=False) + f"E_a/R = {R['EoverR']:.1f} K, Ze = {R['Ze']:.4f}, "
                     f"max residual = {R['Ze_resid']:.2e}\n", "text")
    a, b = st.columns([3, 2], gap="large")
    with a, st.container(border=True):
        fig, ax = plt.subplots(figsize=(5.6, 3.1))
        ax.plot(k, om, color=ACCENT, lw=2)
        ax.axhline(0, color="#c7c7cc", lw=0.8)
        ax.set_xlabel("k δ_L [-]")
        ax.set_ylabel("ω τ_L [-]")
        ax.set_title("Linear dispersion relation (valid for k δ_L ≪ 1)", fontsize=9, color=MUTED)
        fig_out(fig)
    with b, st.container(border=True):
        card_title("2D DNS design")
        st.markdown(f"<div class='sb-about'>Box 200 × 800 δ_L, 15 cells per δ_L<br>"
                    f"L_x = <b>{dns['Lx_m'] * 1e3:.3f} mm</b>, L_y = <b>{dns['Ly_m'] * 1e3:.3f} mm</b><br>"
                    f"Δx = <b>{dns['dx_m'] * 1e6:.2f} µm</b><br>{dns['nelem_x']} × {dns['nelem_y']} cells "
                    f"({dns['n_cells_total'] / 1e6:.1f} M)<br>τ_L = {dns['tau_L_s'] * 1e6:.2f} µs</div><div style='height:.5rem'></div>",
                    unsafe_allow_html=True)
    card_title("Turbulence forcing design")
    st.dataframe(pd.DataFrame([{"Ka [-]": d["Ka"], "Re_t [-]": d["Re_t"], "l_t [µm]": round(d["lt_m"] * 1e6, 2),
                                "l_t/δ_L [-]": round(d["lt_over_deltaL"], 3), "u' [m/s]": round(d["u_prime_m_s"], 3),
                                "u'/S_L [-]": round(d["TI"], 3), "L_x/l_t [-]": round(d["N_lt"], 2)} for d in forc]),
                 hide_index=True, width="stretch")
    with st.container(border=True):
        card_title("Turbulent combustion regime of this flame")
        st.caption("Uses S_L and the diffusive thickness δ = D_th,u/S_L of the flame above (Peters' definitions). "
                   "Give the turbulence of your burner or of the forcing.")
        a, b = st.columns(2, gap="large")
        with a:
            u_r = slider_input("u'/S_L [-]", 0.1, 200.0, 5.0, 0.1, key="ft_ur", fmt="%.2f")
        with b:
            l_r = slider_input("l_t/δ_L [-]", 0.1, 1000.0, 10.0, 0.1, key="ft_lr", fmt="%.2f")
        dth = R.get("Dth_u", np.nan)
        d_diff = dth / R["SL"]
        up, lt = u_r * R["SL"], l_r * R["delta_L"]
        Ka, Da = float(dg.karlovitz(up, lt, R["SL"], d_diff)), float(dg.damkohler(up, lt, R["SL"], d_diff))
        k = st.columns(4)
        k[0].metric("Ka [-]", f"{Ka:.3g}")
        k[1].metric("Da [-]", f"{Da:.3g}")
        k[2].metric("Re_t [-]", f"{up * lt / (R['SL'] * d_diff):.0f}")
        k[3].metric("δ = D_th/S_L [µm]", f"{d_diff * 1e6:.1f}")
        regime = ("wrinkled / corrugated flamelets" if Ka < 1 else "thin reaction zones" if Ka < 100
                  else "broken reaction zones")
        st.info(f"Regime: **{regime}** (u' = {up:.3g} m/s, l_t = {lt * 1e3:.3g} mm)", icon=":material/insights:")
        if st.button("Use this flame in Diagnostics", icon=":material/arrow_forward:", key="ft_to_dg"):
            st.session_state.update(dg_up=float(up), dg_lt=float(lt * 1e3), dg_sl=float(R["SL"]), dg_dth=float(dth),
                                    dg_src=f"tdi_scope: {fuel_txt}, {case[0]:.0f} K, {case[1]:g} bar, φ = {case[2]}")
            st.switch_page(PAGES["diag"])
    txt = (f"T_u = {case[0]:.0f} K, p = {case[1]:g} bar, phi = {case[2]}, {case[3]}, {case[4]}\n"
           f"S_L = {R['SL']:.5f} m/s, delta_L = {R['delta_L'] * 1e6:.2f} um, sigma = {R['sigma']:.3f}, "
           f"T_ad = {R['Tad']:.1f} K\nZe = {R['Ze']:.3f}, Pe = {R['Pe']:.4f}, Le_eff = {R['Le_eff']:.4f}, "
           f"Le_c = {disp['Le_c']:.4f}, Ze/Pe = {R['Ze_over_Pe']:.2f}\nomega_DL = {disp['omega_DL']:.4f}, "
           f"omega_2 = {disp['omega2']:.4f}\nDNS: Lx = {dns['Lx_m'] * 1e3:.4f} mm, Ly = {dns['Ly_m'] * 1e3:.4f} mm, "
           f"dx = {dns['dx_m'] * 1e6:.3f} um")
    with st.expander("Results to copy", icon=":material/content_copy:"):
        copy_box(txt)
    st.download_button("Download the results (json)",
                       json.dumps(dict(case=case, flame=R, dispersion=disp, dns=dns, forcing=forc), indent=2,
                                  default=float), file_name="tdi_scope_results.json", icon=":material/download:")


# ---- 1D flame
FLAME_FUELS = ["H2", "CH4", "NH3", "C3H8", "CO"]


def page_flame():
    header("1D laminar flame", "Freely propagating premixed flame with Cantera, and the parameters of the TFLES "
           "model (S_L, δ_L, ω̇_c,max, thickening factor F) for your LES mesh.", eyebrow="Tool · Cantera")
    about("flame")
    with st.container(border=True):
        card_title("Fuel [% vol]")
        cols = st.columns(len(FLAME_FUELS))
        fuel = {s: cols[i].number_input(s, 0.0, 100.0, 100.0 if s == "H2" else 0.0, 5.0, key=f"fl_{s}")
                for i, s in enumerate(FLAME_FUELS)}
        fuel = {k: v for k, v in fuel.items() if v > 0}
        a, b, c = st.columns(3)
        phi = a.number_input("Equivalence ratio φ [-]", 0.3, 2.0, 0.5, 0.05)
        T = b.number_input("Unburnt temperature [K]", 250.0, 1000.0, 298.0, 10.0)
        p = c.number_input("Pressure [bar]", 0.5, 30.0, 1.0, 0.5)
        a, b, c = st.columns([2, 1.6, 0.9], vertical_alignment="bottom")
        ms = mechanisms()
        mech = a.selectbox("Mechanism", ms, index=ms.index("burke.yaml"), key="fl_mech")
        tr = b.segmented_control("Transport", ["mixture-averaged", "multicomponent"], default="mixture-averaged",
                                 key="fl_tr") or "mixture-averaged"
        soret = c.toggle("Soret", value=False, disabled=(tr != "multicomponent"), key="fl_soret",
                         help="Thermal diffusion; multicomponent transport only.")
        a, b, _ = st.columns(3)
        dx_les = a.number_input("LES mesh size in the flame Δx [mm] (TFLES)", 0.01, 5.0, 0.25, 0.01, key="fl_dx",
                                help="Cell size where the flame sits; used to compute the thickening factor F.")
        npts = b.number_input("Points in the thickened flame n [-]", 3, 15, 5, 1, key="fl_n",
                              help="F = n Δx / δ_L (5 to 10 points is usual).")
    if not fuel:
        st.error("Give at least one fuel species.", icon=":material/error:")
        return
    ok = check_species(mech, list(fuel) + ["O2", "N2"], "this fuel blend")
    if not st.button("Compute", type="primary", disabled=not ok, icon=":material/play_arrow:", key="fl_go"):
        return
    ct = cantera()
    if not ct:
        return
    gas = ct.Solution(mech_path(mech))
    tot = sum(fuel.values())
    gas.set_equivalence_ratio(phi, {k: v / tot for k, v in fuel.items()}, "O2:1, N2:3.76")
    gas.TP = T, p * 1e5
    rho_u = gas.density
    f = ct.FreeFlame(gas, width=0.03)
    f.transport_model = tr
    f.soret_enabled = bool(soret and tr == "multicomponent")
    f.set_refine_criteria(ratio=3, slope=0.06, curve=0.12)
    with st.spinner("Solving the flame…"):
        try:
            f.solve(loglevel=0, auto=True)
        except Exception as e:  # noqa: BLE001
            st.error(f"The flame did not converge: {e}", icon=":material/error:")
            return
    z, Tf = f.grid, f.T
    dl = (Tf[-1] - Tf[0]) / np.max(np.gradient(Tf, z))
    SL = f.velocity[0]
    # unburnt properties (fresh copy: the flame object overwrites gas)
    gu = ct.Solution(mech_path(mech))
    gu.set_equivalence_ratio(phi, {k_: v / tot for k_, v in fuel.items()}, "O2:1, N2:3.76")
    gu.TP = T, p * 1e5
    try:
        gu.transport_model = "mixture-averaged"
        lam_u, cp_u, mu_u = gu.thermal_conductivity, gu.cp_mass, gu.viscosity
        Dth = lam_u / (rho_u * cp_u)
        Dk = gu.mix_diff_coeffs
        le = {s_: Dth / Dk[gu.species_index(s_)] for s_ in fuel}
    except Exception:  # noqa: BLE001
        lam_u = cp_u = mu_u = Dth = np.nan
        le = {}
    sp_c = [s_ for s_ in ("CO2", "H2O", "CO") if s_ in gas.species_names]
    idx = [gas.species_index(s_) for s_ in sp_c]
    W = np.asarray(gas.molecular_weights)[idx]
    wdot = np.abs(np.asarray(f.net_production_rates)[idx, :] * W[:, None]).sum(axis=0)
    i_wc = int(np.argmax(wdot))
    wc = wdot[i_wc]
    hrr = np.asarray(f.heat_release_rate)
    Yc_b = float(sum(f.Y[i, -1] for i in idx))
    F = npts * dx_les * 1e-3 / dl
    eq = ct.Solution(mech_path(mech))
    eq.TPY = T, p * 1e5, gu.Y
    eq.equilibrate("HP")
    sig = rho_u / f.density[-1]
    nu_u = mu_u / rho_u
    Xb = {s_: f.X[gas.species_index(s_), -1] for s_ in gas.species_names}
    xh2o = Xb.get("H2O", 0.0)
    o2d = Xb.get("O2", 0.0) / (1 - xh2o) * 100
    corr = (20.95 - 15.0) / max(20.95 - o2d, 1e-6)
    nox = (Xb.get("NO", 0.0) + Xb.get("NO2", 0.0)) / (1 - xh2o) * corr * 1e6
    co = Xb.get("CO", 0.0) / (1 - xh2o) * corr * 1e6
    st.subheader("Results")
    k = st.columns(4)
    k[0].metric("S_L [cm/s]", f"{SL * 100:.2f}")
    k[1].metric("δ_L [µm]", f"{dl * 1e6:.0f}")
    k[2].metric("T_ad [K]", f"{eq.T:.0f}", help=f"HP equilibrium of the fresh mixture. End of the 1D domain: "
                f"{Tf[-1]:.0f} K (the burnt gas is still relaxing).")
    k[3].metric("ω̇_c,max [kg/m³/s]", f"{wc:.4g}", help="Peak of " + "+".join(f"|ω̇_{s_}|" for s_ in sp_c) +
                " in the flame: OMEGA_C_MAX of TFLES.")
    with st.container(border=True):
        card_title("TFLES inputs")
        k = st.columns(4)
        k[0].metric("Thickening factor F [-]", f"{F:.2f}", help=f"F = n Δx / δ_L = {npts} × {dx_les:g} mm / "
                    f"{dl * 1e3:.3f} mm. F < 1: the flame is already resolved, no thickening needed.")
        k[1].metric("Thickened flame F δ_L [mm]", f"{max(F, 1) * dl * 1e3:.3f}")
        k[2].metric("Y_c burnt [-]", f"{Yc_b:.4f}", help="Y_c = " + "+".join(f"Y_{s_}" for s_ in sp_c) +
                    " in the burnt gas (normalisation of the progress variable).")
        k[3].metric("τ_L = δ_L/S_L [ms]", f"{dl / SL * 1e3:.3f}")
        copy_box(f"# TFLES inputs ({mech}, phi = {phi}, T_u = {T:.0f} K, p = {p:g} bar)\n"
                 f"SL = {SL:.6g}            # m/s\nDELTA_L = {dl:.6g}       # m (thermal)\n"
                 f"OMEGA_C_MAX = {wc:.6g}  # kg/m3/s, max(" + "+".join(f"|w_{s_}|" for s_ in sp_c) + ")\n"
                 f"F = {F:.4g}                # n = {npts} points, dx = {dx_les:g} mm", None)
    rows = [("Laminar flame speed S_L", f"{SL:.5f}", "m/s"),
            ("Thermal thickness δ_L = (T_b−T_u)/max|∇T|", f"{dl * 1e6:.1f}", "µm"),
            ("Diffusive thickness δ_d = D_th,u/S_L", f"{Dth / SL * 1e6:.1f}", "µm"),
            ("Flame time τ_L = δ_L/S_L", f"{dl / SL * 1e3:.4f}", "ms"),
            ("T burnt (end of domain)", f"{Tf[-1]:.1f}", "K"),
            ("T adiabatic (HP equilibrium)", f"{eq.T:.1f}", "K"),
            ("Expansion ratio σ = ρ_u/ρ_b", f"{sig:.3f}", "-"),
            ("Density unburnt / burnt", f"{rho_u:.4f} / {f.density[-1]:.4f}", "kg/m³"),
            ("ω̇_c,max (" + "+".join(sp_c) + ")", f"{wc:.4e}", "kg/m³/s"),
            ("Position of ω̇_c,max", f"{z[i_wc] * 1e3:.3f}", "mm"),
            ("Max heat release rate", f"{hrr.max():.4e}", "W/m³"),
            ("Y_c burnt", f"{Yc_b:.5f}", "-"),
            ("TFLES factor F (n Δx/δ_L)", f"{F:.3f}", "-"),
            ("Unburnt λ / c_p / μ", f"{lam_u:.4f} / {cp_u:.1f} / {mu_u:.3e}", "W/m/K, J/kg/K, Pa s"),
            ("Thermal diffusivity D_th,u", f"{Dth:.4e}", "m²/s"),
            ("Kinematic viscosity ν_u", f"{nu_u:.4e}", "m²/s"),
            ("Prandtl number Pr_u", f"{nu_u / Dth:.4f}", "-"),
            ("Flame Reynolds number S_L δ_L/ν_u", f"{SL * dl / nu_u:.3f}", "-")]
    rows += [(f"Lewis number Le_{s_} (mixture-averaged)", f"{v:.4f}", "-") for s_, v in le.items()]
    rows += [("O₂ dry, burnt", f"{o2d:.3f}", "%"),
             ("CO @15 % O₂ dry, end of domain", f"{co:.2f}", "ppm"),
             ("NOx @15 % O₂ dry, end of domain", f"{nox:.3f}" if any(s_ in gas.species_names for s_ in ("NO", "NO2"))
              else "n/a (no N chemistry)", "ppm"),
             ("Grid points", f"{len(z)}", "-")]
    rows += [(f"X_{s_} burnt", f"{v:.5f}", "-") for s_, v in sorted(Xb.items(), key=lambda t: -t[1])[:6]]
    with st.expander("Full output", icon=":material/terminal:"):
        st.caption("End-of-domain emissions depend on the domain length (post-flame time): they are not exhaust "
                   "emissions.")
        st.dataframe(pd.DataFrame(rows, columns=["Quantity", "Value", "Unit"]), hide_index=True, width="stretch")
        copy_box("\n".join(f"{q} = {v} {u}" for q, v, u in rows), None)
    with st.expander("Results to copy", icon=":material/content_copy:"):
        copy_box(f"{mech}, fuel {', '.join(f'{k_} {v:g}%' for k_, v in fuel.items())}, phi = {phi}, "
                 f"T_u = {T:.0f} K, p = {p:g} bar, {tr}{', Soret' if f.soret_enabled else ''}\n"
                 f"S_L = {SL:.4f} m/s\ndelta_L = {dl * 1e6:.0f} um\nT_ad = {eq.T:.0f} K (HP equilibrium)\n"
                 f"omega_c,max = {wc:.4e} kg/m3/s\nsigma = {sig:.3f}\nF = {F:.3f}")
    with st.container(border=True):
        fig, ax = plt.subplots(figsize=(7, 3))
        ax.plot(z * 1e3, Tf, color=INK, lw=1.8)
        ax.set_xlabel("x [mm]")
        ax.set_ylabel("T [K]")
        ax2 = ax.twinx()
        ax2.grid(False)
        for i, s in enumerate(("H2", "CH4", "NH3", "OH", "CO", "NO")):
            if s in gas.species_names and np.max(f.Y[gas.species_index(s)]) > 1e-5:
                ax2.plot(z * 1e3, f.Y[gas.species_index(s)], color=PALETTE[i % len(PALETTE)], lw=1.4, label=s)
        ax2.set_ylabel("Y [-]")
        ax2.spines["right"].set_visible(True)
        ax2.legend(fontsize=8, loc="center right")
        fig_out(fig)
    cols = {"x_m": z, "T_K": Tf, "u_m_s": f.velocity}
    for s in gas.species_names:
        cols[f"Y_{s}"] = f.Y[gas.species_index(s)]
    st.download_button("Download the profiles (csv)", pd.DataFrame(cols).to_csv(index=False),
                       file_name=f"flame_phi{phi}_T{T:.0f}_p{p:g}.csv", icon=":material/download:")


# ---- diagnostics
@st.cache_data(show_spinner=False)
def diagnostics_catalogue():
    """Functions of tools/diagnostics/diagnostics.py with their section, signature and docstring."""
    import ast
    src = (ROOT / "tools" / "diagnostics" / "diagnostics.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    sections, rows = [], []
    for line in src.splitlines():
        m = re.match(r"# =+ (\d+)\. (.+)", line)
        if m:
            sections.append((src.splitlines().index(line) + 1, f"{m.group(1)}. {m.group(2).strip()}"))
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and not node.name.startswith("_"):
            sec = [t for ln, t in sections if ln < node.lineno]
            args = ", ".join(a.arg for a in node.args.args)
            rows.append(dict(section=sec[-1] if sec else "", name=node.name, signature=f"{node.name}({args})",
                             doc=ast.get_docstring(node) or ""))
    return rows


def diagnostics_library():
    rows = diagnostics_catalogue()
    st.markdown(f"**{len(rows)} functions** of `tools/diagnostics/diagnostics.py`, the post-processing library of the "
                "Spellbook (numpy only; h5py optional for YALES2 dumps). The book lists them with their formulas "
                "(chapter Diagnostics). Run `python diagnostics.py --demo` for the self-checks.")
    a, b = st.columns([2, 1.3])
    q = a.text_input("Search (name, quantity, formula)", key="lib_q", placeholder="e.g. flame surface, Ka, PSD, NOx")
    secs = ["All sections"] + sorted({r["section"] for r in rows}, key=lambda t: int(t.split(".")[0]) if t else 0)
    sec = b.selectbox("Section", secs, key="lib_sec")
    sel = [r for r in rows if (sec == "All sections" or r["section"] == sec)
           and (not q or q.lower() in (r["name"] + r["doc"]).lower())]
    st.caption(f"{len(sel)} function(s)")
    for r in sel:
        with st.expander(f"{r['name']}  ·  {r['section']}"):
            copy_box(f"import diagnostics as dg\ndg.{r['signature']}", "python")
            st.markdown(r["doc"].replace("\n", "  \n"))
    download_file(ROOT / "tools" / "diagnostics" / "diagnostics.py", "Download diagnostics.py", key="lib_dl",
                  mime="text/x-python")


def page_diagnostics():
    header("Diagnostics", "Calculators for the everyday conversions of combustion post-processing, and the library "
           "of every post-processing function of the Spellbook.",
           eyebrow="Tool · diagnostics")
    about("diagnostics")
    download_tool("diagnostics")
    st.write("")
    t1, t2, t3, t4, t5, t6 = st.tabs(["Emissions", "Equivalence ratio", "Combustion regime", "Flashback",
                                      "Flame surface and I₀", "Library"])
    with t1, st.container(border=True):
        c = st.columns(4)
        x = c[0].number_input("Measured species [ppm, wet]", 0.0, 1e5, 25.0)
        xh2o = c[1].number_input("H₂O [% vol]", 0.0, 40.0, 7.0) / 100
        xo2 = c[2].number_input("O₂ [% vol, wet]", 0.0, 21.0, 15.5) / 100
        sp = c[3].selectbox("Species (for mg/Nm³)", ["NO2", "NO", "CO", "CO2", "NH3"])
        dry = float(dg.dry_basis(x, xh2o))
        x15 = float(dg.at_15pct_O2(dry, float(dg.dry_basis(xo2, xh2o))))
        mg = float(dg.ppm_to_mg_per_Nm3(x15, sp))
        k = st.columns(3)
        k[0].metric("Dry [ppmvd]", f"{dry:.2f}")
        k[1].metric("@15 % O₂ [ppmvd]", f"{x15:.2f}")
        k[2].metric("@15 % O₂ [mg/Nm³]", f"{mg:.2f}")
        copy_box(f"{sp}: {x:g} ppm wet -> {dry:.2f} ppmvd -> {x15:.2f} ppmvd@15%O2 -> {mg:.2f} mg/Nm3@15%O2")
    with t2, st.container(border=True):
        c = st.columns(4)
        mf = c[0].number_input("Fuel mass flow [g/s]", 0.0, 1e4, 6.6)
        mo = c[1].number_input("Oxidiser mass flow [g/s]", 0.0, 1e5, 800.0)
        yo2 = c[2].number_input("O₂ mass fraction of the oxidiser [-]", 0.0, 1.0, 0.2321, format="%.4f")
        fu = c[3].selectbox("Fuel", ["CH4", "H2", "C3H8", "NH3"])
        s = {"CH4": dg.stoich_o2_mass_ratio(c=1, h=4), "H2": dg.stoich_o2_mass_ratio(h=2),
             "C3H8": dg.stoich_o2_mass_ratio(c=3, h=8), "NH3": 0.75 * 31.998 / 17.031}[fu]
        phi, E = dg.equivalence_ratio_from_flows(mf, mo, s, yo2)
        k = st.columns(3)
        k[0].metric("s (O₂/fuel, mass) [-]", f"{s:.3f}")
        k[1].metric("φ [-]", f"{phi:.4f}")
        k[2].metric("Excess air E [-]", f"{E:.2f}")
        copy_box(f"{fu}: s = {s:.4f}, phi = {phi:.4f}, excess air = {E:.3f}")
    with t3, st.container(border=True):
        for k_, v_ in dict(dg_up=10.0, dg_lt=5.0, dg_sl=0.26, dg_dth=9e-5).items():
            st.session_state.setdefault(k_, v_)
        if st.session_state.get("dg_src"):
            st.info(f"Values from {st.session_state['dg_src']}. Edit them freely.", icon=":material/link:")
        else:
            st.caption("Type your values, or compute a flame in tdi_scope and press “Use this flame in Diagnostics”.")
        c = st.columns(4)
        up = c[0].number_input("u' [m/s]", 0.0001, 500.0, key="dg_up", format="%.4g")
        lt = c[1].number_input("l_t [mm]", 0.0001, 1000.0, key="dg_lt", format="%.4g") * 1e-3
        sl = c[2].number_input("S_L [m/s]", 0.001, 50.0, key="dg_sl", format="%.4g")
        dth = c[3].number_input("D_th of the fresh gas [m²/s]", 1e-7, 1e-2, key="dg_dth", format="%.3e")
        d = dth / sl
        Ka, Da = float(dg.karlovitz(up, lt, sl, d)), float(dg.damkohler(up, lt, sl, d))
        k = st.columns(3)
        k[0].metric("Ka [-]", f"{Ka:.2f}")
        k[1].metric("Da [-]", f"{Da:.2f}")
        k[2].metric("Re_t [-]", f"{up * lt / (sl * d):.0f}")
        regime = ("wrinkled / corrugated flamelets" if Ka < 1 else "thin reaction zones" if Ka < 100
                  else "broken reaction zones")
        st.info(f"Regime: **{regime}**", icon=":material/insights:")
        copy_box(f"u' = {up:g} m/s, l_t = {lt * 1e3:g} mm, S_L = {sl:g} m/s, delta = {d * 1e6:.0f} um\n"
                 f"Ka = {Ka:.3g}, Da = {Da:.3g}, Re_t = {up * lt / (sl * d):.0f} -> {regime}")
        l_ = np.logspace(-1, 4, 100)
        fig, ax = plt.subplots(figsize=(5, 3.5))
        ax.loglog(l_, l_ ** (1 / 3), color=INK, lw=1)
        ax.loglog(l_, 100 ** (2 / 3) * l_ ** (1 / 3), color=INK, lw=1)
        ax.loglog(l_, l_, color="#c7c7cc", lw=0.8)
        ax.loglog(l_, 1 / l_, color="#c7c7cc", lw=0.8)
        ax.axhline(1, color="#c7c7cc", lw=0.8)
        ax.plot(lt / d, up / sl, "o", color=ACCENT, ms=9)
        ax.text(2e3, 12, "Ka = 1", fontsize=8, color=MUTED)
        ax.text(2e3, 300, "Ka = 100", fontsize=8, color=MUTED)
        ax.set_xlim(0.1, 1e4)
        ax.set_ylim(0.1, 1e3)
        ax.set_xlabel("l_t / δ [-]")
        ax.set_ylabel("u' / S_L [-]")
        fig_out(fig)
    with t4, st.container(border=True):
        st.caption("Premixing channel or injector of gap (or diameter) e and bulk velocity V. Flame values: "
                   "tdi_scope, 1D flame or T100 pages.")
        c = st.columns(4)
        V = c[0].number_input("Bulk velocity V [m/s]", 0.1, 500.0, 15.0, key="fb_V")
        e = c[1].number_input("Gap e (or D) [mm]", 0.01, 500.0, 10.0, key="fb_e") * 1e-3
        slf = c[2].number_input("S_L [m/s] ", 0.001, 50.0, 1.21, key="fb_sl", format="%.4g")
        a_u = c[3].number_input("D_th of the fresh gas [m²/s] ", 1e-7, 1e-2, 3.41e-5, key="fb_dth", format="%.3e")
        c = st.columns(3)
        nu = c[0].number_input("ν of the fresh gas [m²/s]", 1e-7, 1e-2, 2.45e-5, key="fb_nu", format="%.3e")
        peq = c[1].number_input("Quenching Péclet Pe_q [-]", 1.0, 100.0, 8.0, key="fb_peq")
        ST = c[2].number_input("Turbulent flame speed S_T [m/s] (optional)", 0.0, 500.0, 0.0, key="fb_st")
        Pa = dg.pappa_number(V, e, a_u, slf)
        Re = V * e / nu
        gw = dg.wall_velocity_gradient_pipe(V, e, nu=nu)
        gc = dg.critical_velocity_gradient(slf, a_u, Pe_q=peq)
        k = st.columns(4)
        k[0].metric("Pa = (V/e)(D_th/S_L²) [-]", f"{Pa:.4g}", help="Flashback number of the T100 studies: the "
                    "smaller, the closer to flashback. Compare with a reference case that does not flash back.")
        k[1].metric("Pe = S_L e/D_th [-]", f"{dg.flashback_peclet(slf, e, a_u):.0f}")
        k[2].metric("Wall gradient / g_c [-]", f"{gw / gc:.3g}", help="Lewis & von Elbe: boundary-layer "
                    "flashback if < 1. Pipe formula (laminar 8U/D or Blasius).")
        k[3].metric("U/S_T [-]", f"{V / ST:.3g}" if ST > 0 else "–", help="Core-flow flashback possible if < 1.")
        verdict = "boundary-layer flashback likely" if gw < gc else "no boundary-layer flashback expected"
        st.info(f"Re = {Re:.0f}, wall gradient {gw:.3g} 1/s, critical gradient {gc:.3g} 1/s: **{verdict}** "
                f"(order of magnitude: Pe_q depends on the wall and the fuel).", icon=":material/insights:")
        copy_box(f"V = {V:g} m/s, e = {e * 1e3:g} mm, S_L = {slf:g} m/s, D_th = {a_u:.3e} m2/s\n"
                 f"Pa = {Pa:.4g}, Pe = {dg.flashback_peclet(slf, e, a_u):.0f}, Re = {Re:.0f}\n"
                 f"g_wall = {gw:.4g} 1/s, g_c = {gc:.4g} 1/s (Pe_q = {peq:g}) -> {verdict}")
    with t5, st.container(border=True):
        st.caption("Classic DNS/LES quantities: consumption speed, flame surface and stretch factor.")
        c = st.columns(4)
        Sc = c[0].number_input("S_c or S_T [m/s]", 0.0001, 500.0, 1.3755, key="i0_sc", format="%.4g")
        slx = c[1].number_input("S_L [m/s]  ", 0.0001, 50.0, 0.521, key="i0_sl", format="%.4g")
        A = c[2].number_input("Flame surface A (or length in 2D)", 1e-9, 1e9, 2.22, key="i0_a", format="%.4g")
        A0 = c[3].number_input("Reference surface A₀", 1e-9, 1e9, 1.0, key="i0_a0", format="%.4g")
        I0 = (Sc / slx) / (A / A0)
        k = st.columns(3)
        k[0].metric("S_c/S_L [-]", f"{Sc / slx:.3f}")
        k[1].metric("A/A₀ [-]", f"{A / A0:.3f}")
        k[2].metric("I₀ = (S_c/S_L)/(A/A₀) [-]", f"{I0:.3f}")
        st.latex(r"S_c = -\frac{1}{\rho_u Y_{F,u} A_0}\int_V \dot\omega_F\,\mathrm{d}V,\qquad "
                 r"I_0 = \frac{S_c/S_L}{A/A_0}")
        st.caption("I₀ > 1: the flame burns faster per unit surface than the flat flame (thermo-diffusive "
                   "enhancement); I₀ ≈ 1: the gain comes from the surface only. Default values: test case 1 (REF).")
    with t6:
        diagnostics_library()


IDT_FUELS = ["H2", "CH4", "NH3", "CO"]


@st.cache_data(show_spinner=False, max_entries=32)
def run_idt_sweep(mech, fuel, p_bar, phi, T_min, T_max, n, criterion):
    import importlib
    import kinsch_validation as kv
    kv = importlib.reload(kv)
    kv.FUEL = ", ".join(f"{k}:{v}" for k, v in fuel.items())
    T = np.linspace(T_min, T_max, n)
    return T, np.array([kv.ignition_delay(mech_path(mech), t, p_bar, phi, criterion=criterion) for t in T])


def _table(df, cols, fmt):
    d = df[list(cols)].rename(columns=cols)
    return d.style.format(fmt, na_rep="–")


def page_kinsch():
    header("Mechanism validation", "Flame speeds and ignition delay times of every mechanism against experiments.",
           eyebrow="Tool · kinsch_validation")
    about("kinsch_validation")
    cite_box("kinsch_validation")
    download_tool("kinsch_validation")
    st.write("")
    ex = ROOT / "tools" / "kinsch_validation" / "examples"
    view = st.segmented_control("View", ["Flame speed", "Ignition delay", "Overall ranking", "Compute IDT"],
                                default="Flame speed", key="ks_view", label_visibility="collapsed") or "Flame speed"
    if view == "Flame speed":
        c1, c2 = st.columns([3, 2], gap="medium")
        if (ex / "SL_comparison.png").exists():
            with c1, st.container(border=True):
                st.image(str(ex / "SL_comparison.png"), width="stretch")
        if (ex / "SL_ranking.png").exists():
            with c2, st.container(border=True):
                st.image(str(ex / "SL_ranking.png"), width="stretch")
        if (ex / "metrics_summary.csv").exists():
            st.dataframe(pd.read_csv(ex / "metrics_summary.csv"), hide_index=True, width="stretch")
            download_file(ex / "metrics_summary.csv", "Metrics (csv)")
        st.caption("Data: Dong 2010, Verhelst 2005, Dayma 2014, Lamoureux 2003 "
                   "(tools/kinsch_validation/data/exp_h2_flame_speed.csv).")
    elif view == "Ignition delay":
        st.markdown("Adiabatic constant-volume reactor (ideal shock tube) at the conditions of the shock-tube "
                    "measurements of **Baranyshyn et al., Fire 7 (2024) 43** (1 bar φ = 1, 3 bar φ = 0.5). "
                    "IDT = time of the maximum of dX<sub>OH</sub>/dt. Errors are measured in log space because "
                    "IDT spans decades. The ranking uses **T > 1100 K** only: below, shock-tube ignition is no "
                    "longer homogeneous (hot spots, facility effects) and no reactor model can match it.",
                    unsafe_allow_html=True)
        if (ex / "IDT_comparison.png").exists():
            with st.container(border=True):
                st.image(str(ex / "IDT_comparison.png"), width="stretch")
        c1, c2 = st.columns([2, 3], gap="medium", vertical_alignment="center")
        if (ex / "IDT_ranking.png").exists():
            with c1, st.container(border=True):
                st.image(str(ex / "IDT_ranking.png"), width="stretch")
        if (ex / "idt_metrics_strong.csv").exists():
            d = pd.read_csv(ex / "idt_metrics_strong.csv")
            d["mean_err"] = (d.factor_mean - 1) * 100
            with c2:
                st.dataframe(_table(d, {"schéma": "Mechanism", "mean_err": "Mean error [%]", "bias_%": "Bias [%]",
                                        "factor_max": "Worst factor [-]", "N": "Points"},
                                    {"Mean error [%]": "{:.0f}", "Bias [%]": "{:+.0f}", "Worst factor [-]": "{:.2f}"}),
                             hide_index=True, width="stretch")
                st.caption("Mean error = 10^mean|log10(τ_sim/τ_exp)| − 1. Bias > 0: the mechanism ignites too late.")
            download_file(ex / "idt_metrics_strong.csv", "IDT metrics, T > 1100 K (csv)", key="idt_strong")
        if (ex / "idt_metrics_all.csv").exists():
            download_file(ex / "idt_metrics_all.csv", "IDT metrics, all temperatures (csv)", key="idt_all")
    elif view == "Overall ranking":
        st.markdown("The best mechanism for S<sub>L</sub> is not the best for IDT. The sum of the two ranks gives "
                    "a balanced choice; for lean premixed H₂ LES, favour S<sub>L</sub> and check that the IDT "
                    "is not off when reheat, EGR or high inlet temperatures are involved.", unsafe_allow_html=True)
        if (ex / "ranking_SL_IDT.csv").exists():
            d = pd.read_csv(ex / "ranking_SL_IDT.csv")
            d["idt_err"] = (d.IDT_factor_strong - 1) * 100
            st.dataframe(_table(d, {"schéma": "Mechanism", "SL_MAPE_%": "S_L MAPE [%]", "rank_SL": "Rank S_L",
                                    "idt_err": "IDT error T>1100 K [%]", "rank_IDT": "Rank IDT", "rank_sum": "Sum"},
                                {"S_L MAPE [%]": "{:.1f}", "Rank S_L": "{:.0f}", "IDT error T>1100 K [%]": "{:.0f}",
                                 "Rank IDT": "{:.0f}", "Sum": "{:.0f}"}),
                         hide_index=True, width="stretch")
            download_file(ex / "ranking_SL_IDT.csv", "Overall ranking (csv)", key="rk_all")
    else:
        st.markdown("Ignition delay versus temperature for up to three mechanisms, with the measurements at the "
                    "same pressure and φ when they exist.")
        with st.container(border=True):
            card_title("Mixture and conditions")
            cols = st.columns(len(IDT_FUELS))
            fuel = {s: cols[i].number_input(f"{s} [% vol]", 0.0, 100.0, 100.0 if s == "H2" else 0.0, 5.0,
                                            key=f"idt_{s}") for i, s in enumerate(IDT_FUELS)}
            fuel = {k: v for k, v in fuel.items() if v > 0}
            a, b, c, d_ = st.columns(4)
            p = a.number_input("Pressure [bar]", 0.5, 50.0, 1.0, 0.5, key="idt_p")
            phi = b.number_input("Equivalence ratio φ [-]", 0.2, 3.0, 1.0, 0.05, key="idt_phi")
            T_min = c.number_input("T min [K]", 800.0, 2000.0, 1000.0, 25.0, key="idt_tmin")
            T_max = d_.number_input("T max [K]", 850.0, 2500.0, 1600.0, 25.0, key="idt_tmax")
            a, b, c = st.columns([2.2, 0.9, 2.1], vertical_alignment="bottom")
            ms = mechanisms()
            mechs = a.multiselect("Mechanisms (max 3)", ms, default=["burke.yaml"], max_selections=3, key="idt_m")
            n = b.number_input("Points", 4, 30, 10, 1, key="idt_n")
            crit = c.segmented_control("Criterion", ["OH_slope", "OH_max", "dTdt"], default="OH_slope", width="stretch",
                                       key="idt_crit", help="max dX_OH/dt (default), OH peak, or max dT/dt") \
                or "OH_slope"
        if not fuel or not mechs or T_max <= T_min:
            st.info("Choose at least one fuel, one mechanism and T max > T min.", icon=":material/info:")
            return
        ok = all(check_species(m, list(fuel) + ["O2", "N2", "OH"], "this mixture") for m in mechs)
        if not st.button("Compute", type="primary", disabled=not ok, icon=":material/play_arrow:", key="idt_go"):
            return
        if not cantera():
            return
        tot = sum(fuel.values())
        fuel = {k: v / tot for k, v in fuel.items()}
        res = {}
        with st.spinner("Integrating the reactors…"):
            for m in mechs:
                res[m] = run_idt_sweep(m, fuel, p, phi, T_min, T_max, int(n), crit)
        exp = pd.DataFrame()
        ef = ROOT / "tools" / "kinsch_validation" / "data" / "exp_h2_idt.csv"
        if list(fuel) == ["H2"] and ef.exists():
            e = pd.read_csv(ef, comment="#")
            exp = e[(abs(e.P_bar - p) < 0.15 * p) & (abs(e.phi - phi) < 0.02)]
        with st.container(border=True):
            fig, ax = plt.subplots(figsize=(7, 3.4))
            for i, (m, (T, tau)) in enumerate(res.items()):
                ax.semilogy(1000 / T, tau, color=PALETTE[i % len(PALETTE)], lw=1.8, marker="o", ms=3,
                            label=m.replace(".yaml", ""))
            if len(exp):
                ax.semilogy(1000 / exp.T_K, exp.IDT_us, ls="none", marker="s", mfc="white", mec=INK, ms=5,
                            label=", ".join(sorted(exp.dataset.unique())))
            ax.set_xlabel("1000/T [1/K]")
            ax.set_ylabel("IDT [µs]")
            ax.legend(fontsize=8, frameon=False)
            fig_out(fig)
        out = pd.DataFrame({"T_K": next(iter(res.values()))[0]})
        for m, (_, tau) in res.items():
            out[f"IDT_us_{m.replace('.yaml', '')}"] = tau
        st.dataframe(out.style.format("{:.4g}", na_rep="no ignition"), hide_index=True, width="stretch")
        with st.expander("Results to copy", icon=":material/content_copy:"):
            copy_box(f"{', '.join(f'{k} {v:.3g}' for k, v in fuel.items())} / air, phi = {phi}, p = {p:g} bar, "
                     f"criterion {crit}\n" + out.to_csv(index=False, float_format="%.4g"))
        st.download_button("Download (csv)", out.to_csv(index=False), file_name=f"idt_p{p:g}_phi{phi}.csv",
                           icon=":material/download:", key="idt_dl")


# ---- Claude note
CLAUDE_NOTE = ROOT / "AI" / "SPELLBOOK_for_Claude.md"
SKILL_HEAD = ("---\nname: spellbook-combustion\ndescription: Context, reference values, tools and rules of the "
              "Spellbook for numerical combustion (YALES2 LES, Cantera, T100 micro gas turbine, hydrogen, TDI). "
              "Use for any question on combustion simulations, flames, kinetic mechanisms or the Spellbook tools.\n"
              "---\n\n")


def page_claude():
    header("Claude note", "Give your Claude the context of the Spellbook: conventions, orders of magnitude, tools, "
           "rules and references to cite.", eyebrow="Spellbook · AI assistant")
    if not CLAUDE_NOTE.exists():
        st.error("AI/SPELLBOOK_for_Claude.md not found in this copy of the repository.", icon=":material/error:")
        return
    note = CLAUDE_NOTE.read_text(encoding="utf-8")
    st.markdown("Claude is not retrained by you: it reads this note as **context** at the start of every "
                "conversation. Choose where to put it, depending on how you use Claude.")
    how = st.segmented_control("Where", ["Claude Project", "Skill", "Claude Code", "One conversation"],
                               default="Claude Project", key="cl_how", label_visibility="collapsed") \
        or "Claude Project"
    with st.container(border=True):
        if how == "Claude Project":
            card_title("Recommended: a Claude Project shared by the team")
            st.markdown("1. On claude.ai, create a **Project** (for example *Numerical combustion*).\n"
                        "2. Paste the note below into the project **instructions**.\n"
                        "3. Add the **Spellbook PDF** (and your own papers) to the project **knowledge**.\n"
                        "4. Every conversation of the project then starts with this context. "
                        "Share the project with your colleagues so that everyone uses the same rules.")
            c1, c2 = st.columns(2)
            with c1:
                st.download_button("Download the note (.md)", note, file_name="SPELLBOOK_for_Claude.md",
                                   icon=":material/download:", key="cl_md")
            with c2:
                download_file(BOOK, "The book for the knowledge (PDF)", key="cl_book", mime="application/pdf")
        elif how == "Skill":
            card_title("A skill, available in all your conversations")
            st.markdown("1. Download the skill (zip with a `SKILL.md`).\n"
                        "2. On claude.ai: **Plugins › Add › Upload plugin** (older interface: **Customize › Skills › + › "
                        "Upload a skill**), then select the zip.\n"
                        "3. Claude loads it by itself when the question is about combustion or the Spellbook tools.")
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr("spellbook-combustion/SKILL.md", SKILL_HEAD + note)
            st.download_button("Download the skill (.zip)", buf.getvalue(), file_name="spellbook-combustion.zip",
                               mime="application/zip", icon=":material/download:", key="cl_skill")
        elif how == "Claude Code":
            card_title("Claude Code, in your simulation folder")
            st.markdown("Save the note as `CLAUDE.md` at the root of your case or scripts folder (or append it to "
                        "an existing one). Claude Code reads it at every session in that folder.")
            st.download_button("Download CLAUDE.md", note, file_name="CLAUDE.md", icon=":material/download:",
                               key="cl_cc")
            copy_box("curl -L -o CLAUDE.md https://raw.githubusercontent.com/AlessioPappa-PLASMA/spellbook/main/"
                     "AI/SPELLBOOK_for_Claude.md", "bash")
        else:
            card_title("A single conversation")
            st.markdown("Copy the note (button at the top right of the box below) and paste it as your first "
                        "message, followed by your question.")
    st.markdown("<div class='sb-card-title' style='margin-top:1rem'>The note</div>", unsafe_allow_html=True)
    st.caption("Use the copy button at the top right of the box. Adapt it to your own project: it is meant to grow.")
    copy_box(note, "markdown")
    st.caption("Never put passwords, cluster credentials or confidential solver sources in a note given to an AI "
               "assistant.")


# ---- test cases
def page_cases():
    header("Test cases", "Two YALES2 cases to start from: a 2D DNS of thermo-diffusive instabilities and a 2D "
           "generic burner in LES with TFLES and AMR.", eyebrow="YALES2 · cases")
    about("cases")
    t1, t2 = st.tabs(["1 · 2D DNS of TDI (REF)", "2 · 2D generic burner (LES)"])
    c1 = ROOT / "cases" / "2d_dns_tdi_ref"
    c2 = ROOT / "cases" / "2d_generic_burner"
    with t1:
        cite_box("case_tdi_dns", "If you use this case or its results, please cite")
        st.markdown("Flat lean H₂/air flame (φ = 0.5, 298 K, 1 atm, Burke, mixture-averaged transport) against a "
                    "uniform inflow in a periodic box of 211 δ_L, 3000 × 3000 cells (Δx ≈ δ_L/14). Thermo-diffusive "
                    "instabilities break the front into cells.")
        img = c1 / "examples" / "tdi_REF_example.png"
        if img.exists():
            st.image(str(img), width="stretch")
        csv_ = c1 / "examples" / "tdi_series_REF.csv"
        if csv_.exists():
            df = pd.read_csv(csv_)
            k = st.columns(3)
            for col, (c, lab) in zip(k, (("Sc_over_SL", "S_c/S_L [-]"), ("A_over_A0", "A/A₀ [-]"), ("I0", "I₀ [-]"))):
                col.metric(lab, f"{df[c].mean():.2f} ± {df[c].std():.2f}")
            st.caption("Mean ± std over 15 dumps, t/τ_L = 68–95; S_L = 0.521 m/s, δ_L = 428 µm (tdi_scope). "
                       "Unpublished results (paper under revision).")
        copy_box("make -j && sbatch run_slurm.sh\n"
                 "python post/tdi_post.py dump --SL 0.521 --dL 428e-6 --Tad 1644", "bash")
        st.download_button("Download the case (zip)", zip_folder(c1), file_name="2d_dns_tdi_ref.zip",
                           mime="application/zip", key="zip_c1", icon=":material/download:")
    with t2:
        cite_box("case_burner", "If you use this case, please cite")
        st.markdown("Premixed duct (h = 3 mm, U = 50 m/s) opening into a chamber (H = 15 mm, L = 60 mm) at T100 main-stage "
                    "conditions (865 K, 4 bar). LES with dynamic Smagorinsky, dynamic TFLES and dynamic AMR on the "
                    "flame sensor. **Not run yet**: check the keywords with your YALES2 version.")
        geo = c2 / "examples" / "burner_geometry.png"
        if geo.exists():
            with st.container(border=True):
                st.image(str(geo), width="stretch", caption="Geometry at true scale, boundary zones, expected flame and "
                         "AMR band, initial mesh at the step corner (draw_case.py).")
        cards = {}
        for f in ("CH4", "H2"):
            fp = c2 / "examples" / f"case_card_{f}.json"
            if fp.exists():
                cards[f] = json.loads(fp.read_text())
        if cards:
            rows = []
            for lab, key, fmt in (("S_L [m/s]", "S_L", "{:.3f}"), ("δ_L [mm]", "delta_L", "{:.4f}"),
                                  ("T_ad [K]", "T_ad", "{:.0f}"), ("ω_c,max [kg/m³/s]", "omega_c_max", "{:.0f}"),
                                  ("Thickening F [-]", "F_tfles", "{:.1f}"), ("Re_h [-]", "Re_h", "{:.0f}"),
                                  ("U/S_L [-]", "U_over_SL", "{:.2f}"), ("Pa [-]", "Pa", "{:.4f}"),
                                  ("Wall gradient [1/s]", "g_wall_laminar", "{:.0f}"),
                                  ("Critical gradient g_c [1/s]", "g_c_estimate", "{:.3g}")):
                rows.append({"Quantity": lab, **{f"{f} (φ = {c['phi']})": fmt.format(c[key]) for f, c in cards.items()}})
            st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
            st.caption("Design values from make_case.py (geometry + Cantera 1D flame, DRM19 for CH₄, Burke for H₂), "
                       "before any YALES2 run. The geometry is chosen so that the CH₄ reference is safe (Pa = 3 > 1, "
                       "T100 nominal ≈ 3.3); at the same velocity the H₂ case has Pa ≪ 1 and should flash back.")
        img = c2 / "examples" / "demo_burner_post.png"
        if img.exists():
            with st.expander("Post-processing along the flame (demo on a synthetic flame)", icon=":material/insights:"):
                st.image(str(img), width="stretch")
        copy_box("python make_case.py                       # CH4 phi 0.4, 865 K, 4 bar, Pa = 3\n"
                 "python make_case.py --fuel H2 --phi 0.4   # flashback exercise\n"
                 "make -j && sbatch run_slurm.sh\n"
                 "python post/burner_post.py dump           # S_T/S_L, A_T/A0, I0 per slab, Pa, regime", "bash")
        st.download_button("Download the case (zip)", zip_folder(c2), file_name="2d_generic_burner.zip",
                           mime="application/zip", key="zip_c2", icon=":material/download:")


# ---- references
@st.cache_data(show_spinner=False)
def bib_entries():
    """Parse bib/all.bib (simple parser for the generated file) and the topic of each key."""
    out = []
    for txt in re.split(r"\n(?=@)", (ROOT / "bib" / "all.bib").read_text(encoding="utf-8")):
        m = re.match(r"@(\w+)\{([^,]+),", txt.strip())
        if not m:
            continue
        def field(n):
            r = re.search(rf"\n\s*{n} = \{{(.*)\}},?\s*(?=\n)", txt)
            return re.sub(r"[{}]", "", r.group(1)) if r else ""
        out.append(dict(key=m.group(2), type=m.group(1), title=field("title"), author=field("author"),
                        year=field("year"), venue=field("journal") or field("booktitle") or field("school"),
                        doi=field("doi"), raw=txt.strip()))
    topics = {}
    for f in sorted((ROOT / "bib" / "topics").glob("*.bib")):
        for k in re.findall(r"@\w+\{([^,]+),", f.read_text(encoding="utf-8")):
            topics.setdefault(k, []).append(f.stem.replace("-", " ").capitalize())
    own = set(re.findall(r"@\w+\{([^,]+),", (ROOT / "bib" / "pappa_publications.bib").read_text(encoding="utf-8")))
    for e in out:
        e["topics"] = topics.get(e["key"], [])
        e["own"] = e["key"] in own
    return out


def page_references():
    header("References", "The bibliography behind the Spellbook, sorted by topic, in BibTeX.",
           eyebrow="Spellbook · bibliography")
    E = bib_entries()
    st.markdown(f"**{len(E)} references** from the Zotero library of the author, deduplicated and sorted by topic "
                "(automatic sorting on the titles: check an entry before citing it). References only, no PDFs.")
    a, b, c = st.columns([2, 1.4, 1], vertical_alignment="bottom")
    q = a.text_input("Search (title, author, year, key)", key="ref_q")
    tops = ["All topics"] + sorted({t for e in E for t in e["topics"]})
    top = b.selectbox("Topic", tops, key="ref_top")
    own = c.toggle("Only A. Pappa", key="ref_own", help="Publications of the author of the Spellbook")
    sel = [e for e in E if (top == "All topics" or top in e["topics"]) and (not own or e["own"])
           and (not q or q.lower() in " ".join((e["title"], e["author"], e["year"], e["key"])).lower())]
    sel.sort(key=lambda e: e["year"], reverse=True)
    st.caption(f"{len(sel)} reference(s)")
    def short(au):
        names = [n.strip() for n in au.split(" and ") if n.strip()]
        first = names[0].split(",")[0] if names else ""
        return first + (" et al." if len(names) > 2 else f" & {names[1].split(',')[0]}" if len(names) == 2 else "")
    df = pd.DataFrame([{"Year": e["year"], "Authors": short(e["author"]), "Title": e["title"], "Venue": e["venue"],
                        "DOI": f"https://doi.org/{e['doi']}" if e["doi"] else "", "Key": e["key"]} for e in sel])
    if len(df):
        st.dataframe(df, hide_index=True, width="stretch",
                     column_config={"DOI": st.column_config.LinkColumn("DOI", display_text="doi ↗")})
        with st.expander(f"BibTeX of the {len(sel)} selected reference(s)", icon=":material/content_copy:"):
            copy_box("\n\n".join(e["raw"] for e in sel[:300]), "latex")
    st.subheader("Download")
    k = st.columns(3)
    with k[0]:
        download_file(ROOT / "bib" / "all.bib", "All references (all.bib)", key="bib_all", mime="text/plain")
    with k[1]:
        download_file(ROOT / "bib" / "pappa_publications.bib", "Publications of A. Pappa", key="bib_own",
                      mime="text/plain")
    with k[2]:
        tsel = st.selectbox("Topic file", sorted(p.stem for p in (ROOT / "bib" / "topics").glob("*.bib")),
                            key="bib_tsel", label_visibility="collapsed")
        download_file(ROOT / "bib" / "topics" / f"{tsel}.bib", f"{tsel}.bib", key="bib_topic", mime="text/plain")


# ------------------------------------------------------------------ navigation
PAGES = {
    "home": st.Page(page_home, title="Home", icon=":material/home:", default=True),
    "reference": st.Page(page_reference, title="Quick reference", icon=":material/menu_book:", url_path="reference"),
    "schemes": st.Page(page_schemes, title="Kinetic mechanisms", icon=":material/science:", url_path="mechanisms"),
    "t100": st.Page(page_t100, title="T100 combustor", icon=":material/mode_fan:", url_path="t100"),
    "mtt": st.Page(page_mtt, title="MTT combustor", icon=":material/cyclone:", url_path="mtt"),
    "tdiscope": st.Page(page_tdiscope, title="TDI-Scope", icon=":material/local_fire_department:",
                         url_path="tdi-scope"),
    "flame": st.Page(page_flame, title="1D flame", icon=":material/show_chart:", url_path="flame"),
    "diag": st.Page(page_diagnostics, title="Diagnostics", icon=":material/calculate:", url_path="diagnostics"),
    "claude": st.Page(page_claude, title="Claude note", icon=":material/smart_toy:", url_path="claude"),
    "about": st.Page(page_about, title="About", icon=":material/info:", url_path="about"),
    "kinsch": st.Page(page_kinsch, title="Mechanism validation", icon=":material/fact_check:", url_path="validation"),
    "cases": st.Page(page_cases, title="Test cases", icon=":material/deployed_code:", url_path="cases"),
    "refs": st.Page(page_references, title="References", icon=":material/library_books:", url_path="references"),
}
nav = st.navigation({"Spellbook": [PAGES["home"], PAGES["reference"], PAGES["schemes"], PAGES["refs"], PAGES["claude"],
                                   PAGES["about"]],
                     "Tools": [PAGES["t100"], PAGES["mtt"], PAGES["tdiscope"], PAGES["flame"], PAGES["diag"], PAGES["kinsch"],
                               PAGES["cases"]]}, expanded=True)
with st.sidebar:
    download_file(BOOK, "The book (PDF)", key="side_book", mime="application/pdf")
    st.caption("Alessio Pappa, MIT licence")
nav.run()
