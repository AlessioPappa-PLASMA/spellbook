# SPELLBOOK — *On how to become a wizard in numerical combustion*

**Alessio Pappa** — University of Mons (UMONS)

A grimoire in two tools for the researchers who take over in numerical combustion:

- 📕 **The book**: distributed as a PDF only ([`site/docs/spellbook.pdf`](site/docs/spellbook.pdf)).
- 🌐 **The website** (`site/`): MkDocs Material, published automatically on GitHub Pages at every `push`.
- 🧰 **The toolbox app** (`app/`): an interactive Streamlit page that runs the tools (T100 model, 1D flames, diagnostics)
  and offers every resource for download. Double-click `Spellbook.command` (macOS/Linux) or `Spellbook.bat` (Windows), see [`app/README.md`](app/README.md).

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
| `cases/` | YALES2 test cases (generic 2D chamber with AMR) and template `.in` files |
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
> A. Pappa, *Spellbook: on how to become a wizard in numerical combustion*, UMONS, 2026.

Text CC BY 4.0, code MIT. See `LICENSE`.
