# Spellbook toolbox (interactive app)

A Streamlit app that gathers the Spellbook in one interactive page:

- **Home**: download the book (PDF), the whole repository and the simulation log template.
- **Quick reference**: dimensionless numbers, orders of magnitude and command-line cheat sheets, with search.
- **Kinetic mechanisms**: catalogue, download one or all mechanisms, inspect them with Cantera.
- **T100 combustor**: runs `tools/t100_4dx` with your inputs (pressure, temperatures, flows, power, H₂ content, steam,
  mechanism) and shows the reactor network and the data card; results downloadable as a zip.
- **1D flame**: Cantera freely propagating flame (S_L, δ_L, T_ad, σ) with downloadable profiles.
- **Diagnostics**: emission corrections, equivalence ratio, regime diagram (built on `tools/diagnostics`).
- **Mechanism validation**: results of `tools/kinsch_validation`.

Every tool page has a download button for the tool itself.

## Run it on your computer
```bash
conda activate cantera-env            # or any Python >= 3.10 with Cantera 3
pip install -r app/requirements.txt
streamlit run app/spellbook_app.py    # opens http://localhost:8501
```

## Put it online (once the repository is public)
On [Streamlit Community Cloud](https://streamlit.io/cloud): *New app* → repository `AlessioPappa-PLASMA/spellbook`,
branch `main`, file `app/spellbook_app.py`. Free, rebuilt at every push.
