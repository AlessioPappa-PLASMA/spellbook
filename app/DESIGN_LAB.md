# Design lab (branch `design-lab`)

Copy of the toolbox app for aesthetic experiments. The deployed app (branch `main`) is not touched.

- Colours: the author's graphic charter (ink, slate, indigo, orange, rose, violet).
- Run it locally: `git checkout design-lab && streamlit run app/spellbook_app.py`.
- Online: Streamlit Community Cloud > Create app > same repository, branch `design-lab`, file `app/spellbook_app.py`.
- When a change is approved, port it to `main` by hand (functional changes always go to `main` first).

> Do not make this branch public: it contains the private colours of the charter.

## Pass 1 (13 Dec 2026, frontend-design skill)
- Type: Source Serif 4 (titles, metric values, section names) + Source Sans 3 (text) + Source Code Pro (code), the families of the book.
- Colour: paper #FBFAFD, ink, slate for secondary text, indigo for actions, rose for the cite boxes, orange only for the flame and the active page.
- One bold element: the home hero, the temperature profile of a premixed flame front (indigo fresh gas to orange burnt gas, heat release in rose). The same gradient is the thin rule under each page title.
- Home: tools grouped by what they are for (combustors, flames, simulations, library) as lists with hairlines, no card grid.
- Metrics: serif numbers under an ink rule; tabs underlined in orange; 6 to 8 px radii, no shadows; sentence case everywhere (no uppercase eyebrows).
- Sidebar collapses on phones.
