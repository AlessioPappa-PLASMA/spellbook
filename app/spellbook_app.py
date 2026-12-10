"""Spellbook toolbox -- interactive companion of the Spellbook (book + repository).

Run locally from the repository root:
    pip install -r app/requirements.txt
    streamlit run app/spellbook_app.py

Author: Alessio Pappa (UMONS) -- Spellbook. Licence: MIT.
"""
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st
import yaml

ROOT = Path(__file__).resolve().parents[1]
REPO_URL = "https://github.com/AlessioPappa-PLASMA/spellbook"
BOOK = ROOT / "site" / "docs" / "spellbook.pdf"
sys.path.insert(0, str(ROOT / "tools" / "diagnostics"))
import diagnostics as dg  # noqa: E402

st.set_page_config(page_title="Spellbook toolbox", page_icon="📖", layout="wide")


# ------------------------------------------------------------------ helpers
def download_file(path, label=None, key=None, mime="application/octet-stream"):
    path = Path(path)
    if path.exists():
        st.download_button(label or f"Download {path.name}", path.read_bytes(), file_name=path.name,
                           mime=mime, key=key or str(path))
    else:
        st.caption(f"{path.name} not found in this copy of the repository.")


def zip_folder(folder):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(Path(folder).rglob("*")):
            if f.is_file() and "__pycache__" not in f.parts and "results" not in f.parts:
                z.write(f, f.relative_to(Path(folder).parent))
    return buf.getvalue()


def download_tool(name):
    folder = ROOT / "tools" / name
    st.download_button(f"⬇ Download the {name} tool (zip)", zip_folder(folder), file_name=f"{name}.zip",
                       mime="application/zip", key=f"zip_{name}")


CITATIONS = yaml.safe_load((ROOT / "data" / "citations.yaml").read_text(encoding="utf-8"))


def cite_box(key, title="If you use this tool, please cite"):
    """Pink, highly visible box with the papers to cite (from data/citations.yaml) + a copy box."""
    groups = CITATIONS[key] if isinstance(key, str) else key
    html = []
    refs = []
    for g, items in groups.items():
        if len(groups) > 1:
            html.append(f"<div style='margin-top:0.3rem'><i>{g}</i></div>")
        for r in items:
            refs.append(r)
            txt, doi = (r.rsplit(" https://doi.org/", 1) + [None])[:2]
            link = f" <a href='https://doi.org/{doi}' target='_blank'>doi:{doi}</a>" if doi else ""
            warn = " <b>(not yet published: reference to come)</b>" if "to come" in r else ""
            html.append(f"<li>{txt.replace(' Full reference to come.', '')}{link}{warn}</li>")
    st.markdown(
        "<div style='background:#fde7f0;border:2px solid #e91e63;border-radius:8px;padding:0.8rem 1rem;margin:0.4rem 0 0.8rem'>"
        f"<div style='color:#c2185b;font-weight:700;margin-bottom:0.3rem'>📌 {title}</div><ul style='margin:0'>"
        + "".join(h if h.startswith("<li>") else "</ul>" + h + "<ul style='margin:0'>" for h in html)
        + "</ul></div>", unsafe_allow_html=True)
    with st.expander("Copy the references"):
        copy_box("\n".join(refs))


def cantera():
    try:
        import cantera as ct
        return ct
    except ImportError:
        st.error("Cantera is not installed: `pip install cantera` (or `conda install -c cantera cantera`).")
        return None


def mechanisms():
    names = sorted(p.name for p in (ROOT / "schemes").glob("*.yaml"))
    return ["gri30.yaml"] + names


# ------------------------------------------------------------------ pages
def page_home():
    st.title("📖 Spellbook toolbox")
    st.markdown("**How to become a wizard in numerical combustion** — the interactive side of the Spellbook: "
                "quick reference, kinetic mechanisms, and tools you can run here or download.")
    c1, c2, c3 = st.columns(3)
    with c1:
        st.subheader("The book")
        st.write("Quick reference, theory, numerical simulation, gas turbines and toolbox, in one PDF.")
        download_file(BOOK, "⬇ Download the Spellbook (PDF)", mime="application/pdf")
    with c2:
        st.subheader("Everything")
        st.write("Tools, mechanisms, data and templates of the repository.")
        st.link_button("Repository on GitHub", REPO_URL)
        st.link_button("Download the whole repository (zip)", REPO_URL + "/archive/refs/heads/main.zip")
    with c3:
        st.subheader("Templates")
        st.write("Simulation log: one line per run, CPU cost in hours, euros and CO₂.")
        download_file(ROOT / "templates" / "simulation_log_template.xlsx", "⬇ Simulation log (xlsx)")
    st.divider()
    st.markdown("Use the menu on the left. Every result computed here can be downloaded. "
                "If you use a tool in a publication, cite the paper given on its page.")
    labels = {"t100_4dx": "t100_4dx (T100 model)", "flame_tool": "flame_tool", "kinsch_validation": "Mechanism validation",
              "amr": "AMR strategy (book, chapter AMR)", "modified_cycles": "Modified cycles: humidification, EGR (book)"}
    allrefs = {labels.get(k, k): sum(v.values(), []) for k, v in CITATIONS.items()}
    cite_box(allrefs, "Using the Spellbook tools or methods in a publication? Please cite")


def copy_box(text, lang=None):
    """Read-only block with Streamlit's copy-to-clipboard button (top right, on hover)."""
    st.code(text, language=lang, wrap_lines=True)


def _match(q, *fields):
    return not q or any(q.lower() in str(f).lower() for f in fields)


def page_reference():
    st.title("Quick reference")
    st.caption("Every formula and command has a copy button (top right of its box, on hover): "
               "formulas are copied as LaTeX, commands as plain text.")
    q = st.text_input("Search", placeholder="e.g. Karlovitz, slurm, flame thickness")
    tabs = st.tabs(["Dimensionless numbers", "Orders of magnitude", "Command line"])
    data = ROOT / "data"
    with tabs[0]:
        nums = yaml.safe_load((data / "dimensionless.yaml").read_text(encoding="utf-8"))
        for n in nums:
            if not _match(q, n.get("name"), n.get("symbol"), n.get("meaning"), n.get("typical")):
                continue
            with st.container(border=True):
                a, b = st.columns([2, 3])
                a.markdown(f"**{n['name'][0].upper() + n['name'][1:]}** — {n.get('meaning', '')}")
                if n.get("typical"):
                    a.markdown(n["typical"])
                b.latex(n["definition"])
                with b:
                    copy_box(n["definition"], "latex")
        download_file(data / "dimensionless.yaml", key="dl_dimensionless")
    with tabs[1]:
        doms = yaml.safe_load((data / "orders_of_magnitude.yaml").read_text(encoding="utf-8"))
        for d in doms:
            items = [it for it in d["items"] if _match(q, d["domain"], *it)]
            if not items:
                continue
            st.subheader(d["domain"])
            st.markdown("| Quantity | Value |\n|---|---|\n" + "\n".join(f"| {k} | {v} |" for k, v in items))
            with st.expander("Copy this table as text"):
                copy_box("\n".join(f"{k}\t{v}" for k, v in items))
        download_file(data / "orders_of_magnitude.yaml", key="dl_magnitudes")
    with tabs[2]:
        cmds = yaml.safe_load((data / "commands.yaml").read_text(encoding="utf-8"))
        for sec, rows in cmds.items():
            rows = [r for r in rows if _match(q, sec, *r)]
            if not rows:
                continue
            st.subheader(sec.replace("_", " ").replace("ceci", "(CECI)").strip().capitalize())
            for cmd, desc in rows:
                a, b = st.columns([3, 2])
                with a:
                    copy_box(str(cmd), "bash")
                b.markdown(f"<div style='padding-top:0.55rem'>{desc}</div>", unsafe_allow_html=True)
        download_file(data / "commands.yaml", key="dl_commands")


def page_schemes():
    st.title("Kinetic mechanisms")
    readme = (ROOT / "schemes" / "README.md").read_text(encoding="utf-8")
    rows = [l for l in readme.splitlines() if l.startswith("| `")]
    data = []
    for l in rows:
        c = [x.strip() for x in l.strip("|").split("|")]
        data.append(dict(file=c[0].strip("`"), species=c[1], reactions=c[2], use=c[3], reference=c[4]))
    df = pd.DataFrame(data)
    use = st.multiselect("Filter by use", sorted({u for u in df.use}))
    if use:
        df = df[df.use.isin(use)]
    st.dataframe(df, hide_index=True, width="stretch")
    st.caption("Always cite the original paper of a mechanism. ⚠ = reference still to be confirmed.")
    c1, c2 = st.columns(2)
    with c1:
        f = st.selectbox("Mechanism", df.file.tolist())
        download_file(ROOT / "schemes" / f, f"⬇ Download {f}", key=f"mech_{f}")
        st.download_button("⬇ Download all mechanisms (zip)", zip_folder(ROOT / "schemes"), file_name="schemes.zip",
                           key="allmech")
    with c2:
        if st.button("Inspect with Cantera") and (ct := cantera()):
            gas = ct.Solution(str(ROOT / "schemes" / f))
            st.write(f"**{gas.n_species} species, {gas.n_reactions} reactions**")
            copy_box(" ".join(gas.species_names))


def page_t100():
    st.title("t100_4dx — hybrid 0D/1D model of the T100 combustor")
    st.markdown("Chemical reactor network of the Turbec T100 combustor + 1D premixed flame from the premix zone: "
                "zone temperatures, emissions (wet, dry, 15 % O₂), $S_L$, $\\delta_L$, flashback number $Pa$. "
                "")
    cite_box("t100_4dx")
    download_tool("t100_4dx")
    with st.form("t100"):
        c1, c2, c3 = st.columns(3)
        with c1:
            p = st.number_input("Combustor pressure [bar]", 2.0, 8.0, 4.0, 0.1)
            Tair = st.number_input("Air temperature after recuperator [K]", 500.0, 1000.0, 865.0, 5.0)
            mox = st.number_input("Oxidiser mass flow [kg/s]", 0.3, 1.0, 0.8, 0.01)
        with c2:
            Pth = st.number_input("Thermal power, LHV [kW]", 100.0, 400.0, 330.0, 5.0)
            xh2 = st.slider("H₂ in the fuel [%vol] (rest CH₄)", 0, 100, 0, 5)
            omega = st.slider("Steam dilution Ω [-]", 0.0, 0.20, 0.0, 0.005)
        with c3:
            mech_default = "gri30.yaml" if xh2 < 100 else "ucsd.yaml"
            ms = mechanisms()
            mech = st.selectbox("Mechanism", ms, index=ms.index(mech_default))
            transport = st.selectbox("Transport", ["Mix", "Multi"], index=0 if xh2 < 100 else 1)
            tfuel = st.number_input("Fuel temperature [K]", 150.0, 400.0, 300.0, 5.0)
        go = st.form_submit_button("▶ Run (≈ 40 s)")
    if go:
        ov = dict(p=p * 1e5, Tin_air=Tair, mdot_oxidizer_tot=mox, Pth=Pth, OMEGA=omega, MECH=mech,
                  TRANSPORT=transport, SORET=(transport == "Multi"), Tin_fuel=tfuel,
                  FUEL={"CH4": 1 - xh2 / 100, "H2": xh2 / 100}, LOGLEVEL=0,
                  SAVE_PLOTS=True, SAVE_PNG=True, SHOW_PLOTS=False)
        work = Path(tempfile.mkdtemp(prefix="t100_"))
        env = dict(os.environ, T100_OVERRIDES=json.dumps(ov), MPLBACKEND="Agg")
        with st.spinner("Running the reactor network and the 1D flame..."):
            r = subprocess.run([sys.executable, str(ROOT / "tools" / "t100_4dx" / "t100_4dx_mkV.py")], cwd=work,
                               env=env, capture_output=True, text=True, timeout=900)
        st.session_state["t100_result"] = dict(out=r.stdout + r.stderr, ok=r.returncode == 0, work=str(work))
    res = st.session_state.get("t100_result")
    if res:
        if not res["ok"]:
            st.error("The run failed; see the log below.")
        out = res["out"]
        def grab(pat):
            m = re.search(pat, out)
            return float(m.group(1)) if m else np.nan
        sl = grab(r"S_L0\s+=\s+([\d.eE+-]+)")
        dl = grab(r"Thermal flame thickness\s+=\s+([\d.]+)")
        pa = grab(r"Pa = \(V/e\)\.\(D_th,u/S_L0\^2\) = ([\d.]+)")
        tx = grab(r"Exit T vs global HP-equilibrium T : ([\d.]+)")
        k = st.columns(4)
        k[0].metric("S_L0 [m/s]", f"{sl:.3f}")
        k[1].metric("δ_L [µm]", f"{dl:.0f}")
        k[2].metric("Pa [-]", f"{pa:.2f}")
        k[3].metric("Exit T [K]", f"{tx:.0f}")
        summ = [l for l in out.splitlines() if re.search(r"ppm|S_L0|thickness|Pa = |Exit T|phi|T_", l)]
        st.markdown("**Key results (copy)**")
        copy_box(f"S_L0 = {sl:.4f} m/s\ndelta_L = {dl:.0f} um\nPa = {pa:.2f}\nT_exit = {tx:.0f} K\n"
                 + "\n".join(summ[:40]))
        work = Path(res["work"])
        for png in sorted(work.glob("*.png")):
            st.image(str(png), width="stretch")
        with st.expander("Full output"):
            st.code(out[-12000:])
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("output.txt", out)
            for f in work.glob("*.*"):
                z.write(f, f.name)
        st.download_button("⬇ Download the results (output + figures, zip)", buf.getvalue(), file_name="t100_4dx_results.zip")


def page_flame():
    st.title("1D laminar flame (Cantera)")
    st.markdown("Freely propagating premixed flame: $S_L$, thermal thickness, adiabatic temperature, profiles. "
                "For lean H₂ instability studies ($Ze$, $Pe$, $Le_{eff}$, dispersion relation, DNS design) "
                "download **flame_tool**.")
    cite_box("flame_tool", "If you use flame_tool, please cite")
    c0 = st.columns(2)
    with c0[0]:
        download_tool("flame_tool")
    with st.form("flame"):
        a, b, c = st.columns(3)
        h2 = a.slider("H₂ in the fuel [%vol] (rest CH₄)", 0, 100, 100, 5)
        phi = a.number_input("Equivalence ratio φ [-]", 0.3, 2.0, 0.5, 0.05)
        T = b.number_input("Unburnt temperature [K]", 250.0, 1000.0, 298.0, 10.0)
        p = b.number_input("Pressure [bar]", 0.5, 30.0, 1.0, 0.5)
        ms = mechanisms()
        mech = c.selectbox("Mechanism", ms, index=ms.index("burke.yaml") if "burke.yaml" in ms else 0)
        tr = c.selectbox("Transport", ["mixture-averaged", "multicomponent"])
        go = st.form_submit_button("▶ Compute")
    if go and (ct := cantera()):
        path = mech if mech == "gri30.yaml" else str(ROOT / "schemes" / mech)
        gas = ct.Solution(path)
        fuel = {k: v for k, v in {"H2": h2 / 100, "CH4": 1 - h2 / 100}.items() if v > 0}
        if any(s not in gas.species_names for s in fuel):
            st.error(f"{mech} does not contain {', '.join(fuel)}."); return
        gas.set_equivalence_ratio(phi, fuel, "O2:1, N2:3.76")
        gas.TP = T, p * 1e5
        rho_u = gas.density
        f = ct.FreeFlame(gas, width=0.03)
        f.transport_model = "mixture-averaged" if tr == "mixture-averaged" else "multicomponent"
        f.set_refine_criteria(ratio=3, slope=0.06, curve=0.12)
        with st.spinner("Solving the flame..."):
            f.solve(loglevel=0, auto=True)
        z, Tf = f.grid, f.T
        dl = (Tf[-1] - Tf[0]) / np.max(np.gradient(Tf, z))
        k = st.columns(4)
        k[0].metric("S_L [cm/s]", f"{f.velocity[0] * 100:.2f}")
        k[1].metric("δ_L [µm]", f"{dl * 1e6:.0f}")
        k[2].metric("T_ad [K]", f"{Tf[-1]:.0f}")
        k[3].metric("σ = ρu/ρb [-]", f"{rho_u / f.density[-1]:.2f}")
        copy_box(f"{mech}, {h2}% H2 / {100 - h2}% CH4, phi = {phi}, T_u = {T:.0f} K, p = {p:g} bar, {tr}\n"
                 f"S_L = {f.velocity[0]:.4f} m/s\ndelta_L = {dl * 1e6:.0f} um\nT_ad = {Tf[-1]:.0f} K\n"
                 f"sigma = {rho_u / f.density[-1]:.3f}")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(7, 3))
        ax.plot(z * 1e3, Tf, color="black")
        ax.set_xlabel("x [mm]"); ax.set_ylabel("T [K]")
        ax2 = ax.twinx()
        for s in ("H2", "OH", "CH4", "CO"):
            if s in gas.species_names and np.max(f.Y[gas.species_index(s)]) > 1e-5:
                ax2.plot(z * 1e3, f.Y[gas.species_index(s)], label=s)
        ax2.set_ylabel("Y [-]"); ax2.legend(frameon=False, fontsize=8)
        for a_ in (ax, ax2):
            a_.spines["top"].set_visible(False)
        st.pyplot(fig, width="content")
        cols = {"x_m": z, "T_K": Tf, "u_m_s": f.velocity}
        for s in gas.species_names:
            cols[f"Y_{s}"] = f.Y[gas.species_index(s)]
        st.download_button("⬇ Download the profiles (csv)", pd.DataFrame(cols).to_csv(index=False),
                           file_name=f"flame_phi{phi}_T{T:.0f}_p{p:g}.csv")


def page_diagnostics():
    st.title("Diagnostics calculators")
    st.markdown("Small calculators built on `tools/diagnostics/diagnostics.py` (all diagnostics of the book, chapter *Diagnostics*). "
                "Each result has a copy box.")
    download_tool("diagnostics")
    t1, t2, t3 = st.tabs(["Emissions", "Equivalence ratio", "Turbulent combustion regime"])
    with t1:
        c = st.columns(3)
        x = c[0].number_input("Measured species [ppm, wet]", 0.0, 1e5, 25.0)
        xh2o = c[1].number_input("H₂O [% vol]", 0.0, 40.0, 7.0) / 100
        xo2 = c[2].number_input("O₂ [% vol, wet]", 0.0, 21.0, 15.5) / 100
        sp = st.selectbox("Species (for mg/Nm³)", ["NO2", "NO", "CO", "CO2", "NH3"])
        dry = float(dg.dry_basis(x, xh2o)); o2d = float(dg.dry_basis(xo2, xh2o))
        x15 = float(dg.at_15pct_O2(dry, o2d))
        k = st.columns(3)
        k[0].metric("Dry [ppmvd]", f"{dry:.2f}")
        k[1].metric("@15 % O₂ [ppmvd]", f"{x15:.2f}")
        k[2].metric("@15 % O₂ [mg/Nm³]", f"{float(dg.ppm_to_mg_per_Nm3(x15, sp)):.2f}")
        copy_box(f"{sp}: {x:g} ppm wet -> {dry:.2f} ppmvd -> {x15:.2f} ppmvd@15%O2 "
                 f"-> {float(dg.ppm_to_mg_per_Nm3(x15, sp)):.2f} mg/Nm3@15%O2")
    with t2:
        c = st.columns(3)
        mf = c[0].number_input("Fuel mass flow [g/s]", 0.0, 1e4, 6.6)
        mo = c[1].number_input("Oxidiser mass flow [g/s]", 0.0, 1e5, 800.0)
        yo2 = c[2].number_input("O₂ mass fraction of the oxidiser [-]", 0.0, 1.0, 0.2321, format="%.4f")
        fu = st.selectbox("Fuel", ["CH4", "H2", "C3H8", "NH3"])
        s = {"CH4": dg.stoich_o2_mass_ratio(c=1, h=4), "H2": dg.stoich_o2_mass_ratio(h=2),
             "C3H8": dg.stoich_o2_mass_ratio(c=3, h=8), "NH3": 0.75 * 31.998 / 17.031}[fu]
        phi, E = dg.equivalence_ratio_from_flows(mf, mo, s, yo2)
        k = st.columns(3)
        k[0].metric("s (O₂/fuel, mass) [-]", f"{s:.3f}"); k[1].metric("φ [-]", f"{phi:.4f}"); k[2].metric("Excess air E [-]", f"{E:.2f}")
        copy_box(f"{fu}: s = {s:.4f}, phi = {phi:.4f}, excess air = {E:.3f}")
    with t3:
        c = st.columns(4)
        up = c[0].number_input("u' [m/s]", 0.01, 500.0, 10.0)
        lt = c[1].number_input("l_t [mm]", 0.001, 1000.0, 5.0) * 1e-3
        sl = c[2].number_input("S_L [m/s]", 0.001, 20.0, 0.26)
        dth = c[3].number_input("D_th of the fresh gas [m²/s]", 1e-7, 1e-2, 9e-5, format="%.2e")
        d = dth / sl
        Ka, Da = float(dg.karlovitz(up, lt, sl, d)), float(dg.damkohler(up, lt, sl, d))
        k = st.columns(3)
        k[0].metric("Ka [-]", f"{Ka:.2f}"); k[1].metric("Da [-]", f"{Da:.2f}"); k[2].metric("Re_t = u'l_t/(S_L δ) [-]", f"{up * lt / (sl * d):.0f}")
        regime = ("wrinkled/corrugated flamelets" if Ka < 1 else "thin reaction zones" if Ka < 100 else "broken reaction zones")
        st.info(f"Regime: **{regime}**")
        copy_box(f"u' = {up:g} m/s, l_t = {lt * 1e3:g} mm, S_L = {sl:g} m/s, delta = {d * 1e6:.0f} um\n"
                 f"Ka = {Ka:.3g}, Da = {Da:.3g}, Re_t = {up * lt / (sl * d):.0f} -> {regime}")
        import matplotlib.pyplot as plt
        l = np.logspace(-1, 4, 100)
        fig, ax = plt.subplots(figsize=(5, 3.6))
        ax.loglog(l, l ** (1 / 3), "k", lw=1); ax.loglog(l, 100 ** (2 / 3) * l ** (1 / 3), "k", lw=1)
        ax.loglog(l, l, color="grey", lw=0.8); ax.loglog(l, 1 / l, color="grey", lw=0.8); ax.axhline(1, color="grey", lw=0.8)
        ax.plot(lt / d, up / sl, "o", color="tab:red", ms=8)
        ax.text(2e3, 12, "Ka = 1", fontsize=8); ax.text(2e3, 300, "Ka = 100", fontsize=8)
        ax.set_xlim(0.1, 1e4); ax.set_ylim(0.1, 1e3)
        ax.set_xlabel("l_t / δ [-]"); ax.set_ylabel("u' / S_L [-]")
        for s_ in ("top", "right"):
            ax.spines[s_].set_visible(False)
        st.pyplot(fig, width="content")


def page_kinsch():
    st.title("Kinetic mechanism validation")
    st.markdown("H₂/air laminar flame speeds of all mechanisms against experiments, with error metrics and ranking. "
                "Add your own data in `data/exp_h2_flame_speed.csv`.")
    cite_box("kinsch_validation")
    download_tool("kinsch_validation")
    ex = ROOT / "tools" / "kinsch_validation" / "examples"
    c1, c2 = st.columns([3, 2])
    if (ex / "SL_comparison.png").exists():
        c1.image(str(ex / "SL_comparison.png"), width="stretch")
    if (ex / "SL_ranking.png").exists():
        c2.image(str(ex / "SL_ranking.png"), width="stretch")
    if (ex / "metrics_summary.csv").exists():
        st.dataframe(pd.read_csv(ex / "metrics_summary.csv"), hide_index=True, width="stretch")
        download_file(ex / "metrics_summary.csv", "⬇ Metrics (csv)")


PAGES = {"Home": page_home, "Quick reference": page_reference, "Kinetic mechanisms": page_schemes,
         "T100 combustor (t100_4dx)": page_t100, "1D flame": page_flame, "Diagnostics": page_diagnostics,
         "Mechanism validation": page_kinsch}
with st.sidebar:
    st.markdown("## 📖 Spellbook")
    choice = st.radio("Go to", list(PAGES))
    st.divider()
    download_file(BOOK, "⬇ The book (PDF)", key="side_book", mime="application/pdf")
    st.caption("Alessio Pappa (UMONS) — MIT licence")
PAGES[choice]()
