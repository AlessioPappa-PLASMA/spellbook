# SPELLBOOK — *How to become a wizard in numerical combustion*

**Alessio Pappa** — University of Mons (UMONS)

A grimoire in two tools for the researchers who take over in numerical combustion:

- 📕 **The book**: distributed as a PDF only ([`site/docs/spellbook.pdf`](site/docs/spellbook.pdf)).
- 🌐 **The website** (`site/`): MkDocs Material, published automatically on GitHub Pages at every `push`.
- 🧰 **The toolbox app** (`app/`, online at **https://spellbook-plasma.streamlit.app**): an interactive Streamlit page that runs the tools (T100 model, 1D flames, diagnostics)
  and offers every resource for download. Double-click `Spellbook.command` (macOS/Linux) or `Spellbook.bat` (Windows), see [`app/README.md`](app/README.md).

> [!IMPORTANT]
> **Using the tools or methods of the Spellbook? Please cite the corresponding papers: see [Cite](#cite).**

### The tools in one line
| Tool | What it is for |
|---|---|
| [`t100_4dx`](tools/t100_4dx) | Screen fuels, dilution and operating points of the T100 combustor in 40 s (temperatures, emissions, flashback) before any CFD. |
| [`mtt_crn`](tools/mtt_crn) | Same for the MTT EnerTwin (3 kWe) combustor: TIT, emissions, H₂ addition and EGR in one to two minutes. |
| [`flame_tool`](tools/flame_tool) | Know whether a lean H₂ flame will become unstable (Ze, Pe, Le_eff, dispersion relation) and size its DNS. |
| [`kinsch_validation`](tools/kinsch_validation) | Choose a H₂ mechanism objectively: flame speeds and ignition delays of all mechanisms against experiments. |
| [`diagnostics`](tools/diagnostics) | One tested library for all post-processing diagnostics (emissions, flame, turbulence, stability, cost). |
| [`app`](app) | All of the above without code, in the browser, with downloads and copy buttons. |

## Layout
| Folder | Content |
|---|---|
| `data/` | **single source** of the fact sheets (dimensionless numbers, orders of magnitude, commands…) |
| `scripts/build.py` | generates the website pages (and the private book tables) from `data/` |
| `site/` | the website (pages, theme) |
| `tools/` | in-house scripts, cleaned and signed |
| `app/` | interactive toolbox (Streamlit) |
| `templates/` | simulation log (xlsx) |
| `schemes/` | kinetic mechanisms (Cantera 3 YAML) |
| `cases/` | YALES2 test cases: [2D DNS of TDI (REF)](cases/2d_dns_tdi_ref) and [2D generic burner, LES with TFLES + AMR](cases/2d_generic_burner) |
| `bib/` | the bibliography by topic in BibTeX ([REFERENCES.md](bib/REFERENCES.md), `all.bib`, `topics/`, `pappa_publications.bib`) |
| `notes/` | PDF notes |
| `AI/` | knowledge note for an AI assistant |

## Work locally
```bash
pip install mkdocs-material pyyaml
python scripts/build.py          # regenerates tables and cheat sheets
cd site && mkdocs serve          # http://127.0.0.1:8000
```

## Repository rules (public)
- Nothing from the YALES2 sources: only what belongs to the public wiki and to user experience.
- No password, login or personal cluster path (`<user>`, `<project>`, `<cluster>`).

## Cite
> [!IMPORTANT]
> **Using the tools or methods? Please cite the corresponding papers.**
> - `t100_4dx`: GT2023-103904 ([doi](https://doi.org/10.1115/GT2023-103904)) for the experimental validation;
>   Int. J. Hydrogen Energy 111 (2025) 264–277 ([doi](https://doi.org/10.1016/j.ijhydene.2025.02.231)) and
>   Appl. Energy Combust. Sci. 26 (2026) 100482 ([doi](https://doi.org/10.1016/j.jaecs.2026.100482)) for its updates and use.
> - `mtt_crn`: J. Eng. Gas Turbines Power 147 (2025) 071002 ([doi](https://doi.org/10.1115/1.4066996)), Farrokhi et al., and
>   ASME Turbo Expo 2021, GT2021-59618 ([doi](https://doi.org/10.1115/GT2021-59618)), Pappa et al.
> - `flame_tool`: the 2D_TDI_GT paper (Int. J. Hydrogen Energy, under revision; reference to come).
> - `kinsch_validation`: the 2D_TDI_GT, OptiH2T100 and EGRH2T100 papers (not yet published; references to come).
> - Test case 1 (2D DNS of TDI): the 2D_TDI_GT paper (reference to come). Test case 2 (2D burner): AECS 2026 and Energy 2024 below.
> - AMR strategy: Energy 301 (2024) 131550 ([doi](https://doi.org/10.1016/j.energy.2024.131550)).
> - Impact of the modified cycles (humidification, EGR) on combustion: Energy 248 (2022) 123446 ([doi](https://doi.org/10.1016/j.energy.2022.123446)).
>
> Full references in each tool's README and in [`data/citations.yaml`](data/citations.yaml).

And the Spellbook itself:
> A. Pappa, *Spellbook: on how to become a wizard in numerical combustion*, UMONS, 2026.

Text CC BY 4.0, code MIT. See `LICENSE`.
