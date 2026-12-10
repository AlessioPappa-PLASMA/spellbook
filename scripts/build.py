#!/usr/bin/env python3
"""Generates the LaTeX tables (book/generated) and the Markdown pages (site/docs)
from data/*.yaml: a value is corrected in one place only.

Author: Alessio Pappa (UMONS) — Spellbook. Licence: MIT.
Usage : python scripts/build.py
"""
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[1]
DATA, TEX, MD = ROOT / "data", ROOT / "book" / "generated", ROOT / "site" / "docs" / "cheatsheets"

def tt(s: str) -> str:
    return r"\texttt{" + "".join({"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "#": r"\#", "_": r"\_",
            "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}", "^": r"\^{}", "$": r"\$", "<": r"\textless{}",
            ">": r"\textgreater{}", "/": r"/\allowbreak{}", "=": r"=\allowbreak{}", ".": r".\allowbreak{}"}.get(c, c) for c in str(s)) + "}"

def dimensionless():
    rows = yaml.safe_load((DATA / "dimensionless.yaml").read_text())
    tex = [r"{\renewcommand{\arraystretch}{1.3}",
           r"\begin{longtable}{@{}>{\raggedright\arraybackslash}p{0.15\textwidth}>{\raggedright\arraybackslash}p{0.33\textwidth}>{\raggedright\arraybackslash}p{0.46\textwidth}@{}}",
           r"\toprule \textbf{Number} & \textbf{Definition} & \textbf{Meaning and useful values}\\ \midrule \endhead",
           r"\bottomrule \endfoot"]
    md = ["# Dimensionless numbers", "", "| Number | Definition | Meaning | Useful values |", "|---|---|---|---|"]
    for r in rows:
        vals = (rf"\newline{{\small\color{{apgris}}{r['typical']}}}" if r['typical'] else "")
        tex.append(rf"\textbf{{{r['name']}}} & $\displaystyle {r['definition']}$ & {r['meaning'][0].upper() + r['meaning'][1:]}.{vals}\\")
        tex.append(r"\addlinespace[6pt]")
        md.append(f"| **{r['name']}** | ${r['definition']}$ | {r['meaning']} | {r['typical']} |")
    tex += [r"\end{longtable}}"]
    (TEX / "dimensionless.tex").write_text("\n".join(tex))
    (MD / "dimensionless.md").write_text("\n".join(md) + "\n")

def magnitudes():
    blocks = yaml.safe_load((DATA / "orders_of_magnitude.yaml").read_text())
    tex, md = [], ["# Orders of magnitude", ""]
    for b in blocks:
        tex += [rf"\subsection*{{{b['domain']}}}", r"\begin{tabularx}{\textwidth}{@{}>{\raggedright\arraybackslash}p{0.5\textwidth}>{\raggedright\arraybackslash}X@{}}"]
        md += [f"## {b['domain']}", "", "| Quantity | Value |", "|---|---|"]
        for k, v in b["items"]:
            tex.append(rf"{k} & {v}\\[2pt]"); md.append(f"| {k} | {v} |")
        tex.append(r"\end{tabularx}"); md.append("")
    (TEX / "magnitudes.tex").write_text("\n".join(tex))
    (MD / "magnitudes.md").write_text("\n".join(md))

TITLES = {"bash": "Bash", "vim": "Vim", "slurm": "SLURM (clusters)", "transfer": "File transfer",
          "ssh_ceci": "CECI SSH keys", "cantera": "Cantera", "git": "Git", "paraview": "ParaView", "latex": "LaTeX"}

def commands():
    d = yaml.safe_load((DATA / "commands.yaml").read_text())
    tex, md = [], ["# Cheat sheets", "", "!!! note \"Generic paths\"", "    Replace `<user>`, `<project>`, `<cluster>` with your own values.", ""]
    for key, rows in d.items():
        tex += [rf"\subsection*{{{TITLES.get(key, key)}}}", r"\begin{tabularx}{\textwidth}{@{}>{\raggedright\arraybackslash}p{0.58\textwidth}>{\raggedright\arraybackslash}X@{}}"]
        md += [f"## {TITLES.get(key, key)}", "", "| Command | Effect |", "|---|---|"]
        for c, e in rows:
            tex.append(rf"{tt(c)} & {e}\\"); md.append(f"| `{c}` | {e} |")
        tex.append(r"\end{tabularx}"); md.append("")
    (TEX / "commands.tex").write_text("\n".join(tex))
    (MD / "commands.md").write_text("\n".join(md))

def schemes():
    """LaTeX catalogue of the mechanisms from the table of schemes/README.md."""
    rows = [l for l in (ROOT / "schemes" / "README.md").read_text().splitlines() if l.startswith("| `")]
    sub = {"₂": "$_2$", "₃": "$_3$", "₄": "$_4$", "₁": "$_1$", "–": "--", "⚠": r"\textcolor{aprose}{(to be checked)}", "&": r"\&"}
    tex = [r"\begin{longtable}{@{}p{0.27\textwidth}rrp{0.2\textwidth}p{0.3\textwidth}@{}}",
           r"\toprule File & Sp. & Reac. & Use & Reference\\ \midrule \endhead"]
    for l in rows:
        c = [x.strip() for x in l.strip("|").split("|")]
        c[0] = tt(c[0].strip("`"))
        for k, v in sub.items():
            c = [x.replace(k, v) for x in c]
        tex.append(" & ".join(c) + r"\\")
    tex.append(r"\bottomrule\end{longtable}")
    (TEX / "schemes.tex").write_text("\n".join(tex))

if __name__ == "__main__":
    TEX.mkdir(parents=True, exist_ok=True); MD.mkdir(parents=True, exist_ok=True)
    dimensionless(); magnitudes(); commands(); schemes()
    print("ok: book/generated/ and site/docs/cheatsheets/ regenerated")
