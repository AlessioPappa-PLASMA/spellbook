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

## Use it online (nothing to install)
Open the link of the hosted app (Streamlit Community Cloud). If the app was idle for a while, click
*"Yes, get this app back up"* and wait about a minute.

## Run it on your computer (double-click)
1. Download the repository (green **Code** button on GitHub → *Download ZIP*) and unzip it.
2. Double-click **`Spellbook.command`** (macOS / Linux) or **`Spellbook.bat`** (Windows).
   - macOS, first time: right-click → *Open* → *Open* (the file is not signed by Apple).
   - The first run installs everything in a local `.venv` folder (a few minutes, only once). Python ≥ 3.10 is needed
     ([python.org](https://www.python.org/downloads/)).
3. The toolbox opens in your browser (http://localhost:8501). Close the terminal window to stop it.

## Run it from a terminal
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r app/requirements.txt
streamlit run app/spellbook_app.py    # opens http://localhost:8501
```

## Host it online (maintainer)
On [Streamlit Community Cloud](https://share.streamlit.io) (free, sign in with GitHub): *Create app* → repository
`AlessioPappa-PLASMA/spellbook`, branch `main`, file `app/spellbook_app.py`. It is rebuilt at every push.
A public repository gives a public app; from a private repository the app is private and shared by e-mail invitation.
