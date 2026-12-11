# tdi_scope (TDI-Scope, formerly flame_tool) — 1D flame, thermo-diffusive instabilities and DNS design for lean H₂/air flames

**Author:** Dr. Ir. Alessio Pappa (UMONS) · **Version:** 3.0 · **Licence:** MIT
**Validated** against Howarth & Aspden (2022) and Rieth et al. (2023): run with `--benchmark`.

> [!IMPORTANT]
> **If you use this tool, please cite:**
> - A. Pappa et al., 2D_TDI_GT paper (thermo-diffusive instabilities of lean H2 flames at gas-turbine conditions), Int. J. Hydrogen Energy, under revision. ⚠ *Not yet published: full reference to come.*

For each case (REF, HT, HP, GT, or any new one):
1. **mesh-converged** laminar 1D flame (automatic refinement loop, criterion on $S_L$):
   $S_L$, $\delta_L$, $\tau_L$, $T_{ad}$, $\sigma$, $\nu$, $D_{th}$, Pr, Le;
2. Zeldovich number (N₂ or Ar dilution), effective Lewis number, Péclet number (Rieth et al. 2023, Eq. 2), Ze/Pe;
3. **linear dispersion relation** (Matalon–Cui–Bechtold, notation of Howarth & Aspden 2022):
   $\omega_{DL}$, $B_1$, $B_2$, $B_3$, $Le_c$, $\omega_2$, $\lambda_c$, $\lambda_m$, and $I_0$ from the H&A correlation;
4. **DNS design**: $L_x = 200\,\delta_L$, $L_y = 800\,\delta_L$, $\Delta x = \delta_L/15$, cell count, turbulent forcing
   from target $(Ka, Re_t)$;
5. **DNS post-processing**: reads `dns_runs.csv` → $S_c/S_L$, $A/A_0$, $I_0$, $t/\tau_L$, overshoot, $\theta_{max}$, Ka, $Re_t$.

![Dispersion relation](examples/dispersion.png)

## What it does and why it is useful
- **What it does.** Computes mesh-converged 1D lean H₂/air flames and derives every quantity that controls thermo-diffusive instabilities: Zeldovich number (argon substitution), Péclet number, effective and critical Lewis numbers, and the linear dispersion relation.
- **Why it is useful.** Tells you before running a DNS whether a lean H₂ flame will develop cellular instabilities, how strong and at which wavelength, and sizes the 2D DNS (domain, cells, turbulence forcing). Validated against Howarth & Aspden (2022) and Rieth et al. (2023).
- **What you get.** S_L, δ_L, σ, T_ad, Ze, Pe, Le_eff, Le_c, the dispersion relation ω(k), DNS domain and forcing design.

## Run
```bash
python tdi_scope.py                 # all cases in CASES_TO_RUN
python tdi_scope.py HT GT --force   # selected cases, ignore the cache
python tdi_scope.py --benchmark     # also reproduce the literature cases
```
Inputs are in section *1. ENTREES* of the script and in `dns_runs.csv` (template provided: fill it with your
own DNS results). 1D flames are cached in `resultats_tdi_scope/`: changing only `dns_runs.csv` is instantaneous.
A converged flame takes a few minutes (REF + HT ≈ 7 min on a laptop).

## Cite
First the paper(s) in the box at the top of this page, then:
Cite the Spellbook and the works whose definitions are used:
- T. L. Howarth, A. J. Aspden, Combust. Flame 237 (2022) 111805;
- M. Rieth, A. Gruber, J. H. Chen, Combust. Flame 250 (2023) 112514;
- M. Matalon, C. Cui, J. K. Bechtold, J. Fluid Mech. 487 (2003) 179–210.
