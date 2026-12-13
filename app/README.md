# Spellbook toolbox (interactive app)

A Streamlit app that gathers the Spellbook in one interactive page:

- **Home**: download the book (PDF), the whole repository and the simulation log template.
- **Quick reference**: dimensionless numbers, orders of magnitude and command-line cheat sheets, with search.
- **Kinetic mechanisms**: catalogue, download one or all mechanisms, inspect them with Cantera.
- **T100 combustor**: runs `tools/t100_4dx` with your inputs (fuel blend, pressure, temperatures, flows, power, steam and CO₂
  dilution, mechanism, transport, Soret) and shows the reactor network and the data card; results downloadable as a zip.
- **MTT combustor**: runs `tools/mtt_crn` (MTT EnerTwin, 3 kWe): operating-point presets (full load with EGR, part load, LES point), H₂ added to natural gas with the 23 % manufacturer limit, swirler air share, upstream fuel share; returns TIT, NOx, CO, S_L, Pa and Pa/Pa_ref, the network schematic and the data card.
- **tdi_scope**: lean H₂ flames, Ze, Pe, Le_eff, Le_c, dispersion relation and 2D DNS design (fast or converged).
- **1D flame**: Cantera freely propagating flame of any fuel blend (S_L, δ_L, T_ad, ω̇_c,max) and the TFLES inputs (thickening factor F for your mesh), with a full output sheet and downloadable profiles.
- **T100 combustor results**: two rows, flame (S_L, δ_L, T_ad, ω̇_c,max) then combustor (Pa, exit temperature, CO, NOx).
- **Diagnostics**: emission corrections, equivalence ratio, regime diagram (built on `tools/diagnostics`).
- **Mechanism validation**: results of `tools/kinsch_validation`.

Every tool page explains what the tool does and why it is useful, shows the papers to cite, and has a download
button for the tool itself. Inputs are checked against the selected mechanism (missing species are reported).

## Use it online (nothing to install)
Open **https://spellbook-plasma.streamlit.app** (hosted on Streamlit Community Cloud). If the app was idle for a while, click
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
