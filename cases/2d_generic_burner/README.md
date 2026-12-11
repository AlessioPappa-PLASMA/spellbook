# Test case 2 — 2D generic burner: LES with dynamic TFLES and AMR (CH₄, or H₂ for flashback)

**Author:** Alessio Pappa (UMONS) · **Licence:** MIT · **Status:** built from the T100 LES set-up of the author; this 2D case has **not been run yet**. Check the keywords against the documentation of your YALES2 version.

> [!IMPORTANT]
> **If you use this case, please cite:**
> - A. Pappa, L. Bricteux, W. De Paepe, Flashback prevention in a hydrogen-fueled original micro gas turbine without any combustor redesign: Large-Eddy Simulation verification of a strategy based on 0D/1D predictions, Applications in Energy and Combustion Science 26 (2026) 100482. DOI 10.1016/j.jaecs.2026.100482
> - A. Pappa, A. Verhaeghe, P. Bénard, W. De Paepe, L. Bricteux, Adaptive mesh refinement towards optimized mesh generation for large eddy simulation of turbulent combustion in a typical micro gas turbine combustor, Energy 301 (2024) 131550. DOI 10.1016/j.energy.2024.131550

## What it does and why it is useful
- **What it does.** A premixed jet (duct h = 10 mm, U = 15 m/s) opens into a chamber (H = 40 mm) at T100 main-stage conditions (865 K, 4 bar). The flame anchors in the shear layers of the sudden expansion. LES with dynamic Smagorinsky, dynamic TFLES (Charlette efficiency, Colin u'_sgs) and dynamic AMR on the flame sensor.
- **Why it is useful.** It is the smallest case that contains every ingredient of the T100 LES: TFLES inputs from a 1D flame, AMR blocks, probes, time series and the post-processing along the flame of the AECS 2026 paper. It runs on a few nodes instead of thousands of cores.
- **What you get.** S_T/S_L, A_T/A₀ and I₀ along the flame, the fuel balance, the leading point of the flame, the flashback indicators (flashback number Pa = (U/h)(D_th/S_L²), flame Péclet number, wall velocity gradient vs critical gradient, U/S_T) and the combustion regime of the flame points.

## Build the case
```bash
python make_case.py                       # CH4/air phi 0.6, 865 K, 4 bar (default)
python make_case.py --fuel H2 --phi 0.4   # lean H2: the flame is expected to flash back into the duct
python make_case.py --p 1e5 --dx 1e-3     # cheaper: thicker flame, coarser mesh
```
`make_case.py` computes the 1D flame (Cantera, same mechanism as the LES: DRM19 for CH₄, Burke for H₂), writes the triangular mesh `mesh/burner2d.msh` (GAMBIT/Fluent ASCII, boundaries `inlet`, `outlet`, `wall_duct`, `wall_step`, `wall_chamber`), and fills `2D_BURNER.in` and `2D_BURNER.f90` from the templates. The values are in `case_card.json`.

| | CH₄ φ = 0.6 | H₂ φ = 0.4 |
|---|---|---|
| S_L [m/s] | 1.21 | 6.45 |
| δ_L [mm] | 0.111 | 0.100 |
| T_ad [K] | 2115 | 1909 |
| F (TFLES, 5 points, Δx = 0.25 mm) | 11 | 13 |
| Re_h | 6100 | 5400 |
| U/S_L | 12.4 | 2.3 |
| wall gradient (laminar) vs g_c [1/s] | 9000 vs ≈ 5400 | 9000 vs ≈ 1.0×10⁵ |
| Pa = (U/h)(D_th/S_L²) | 0.035 | 0.0018 (19 × lower) |

The H₂ case is meant to flash back: U/S_L ≈ 2, a wall gradient ten times below the critical one, and a flashback number Pa 19 times below the CH₄ case (the T100 strategy keeps Pa at the CH₄ level, IJHE 2025).

## Run and post-process
```bash
cp <your mechanisms>/DRM19.xml chemdata/      # the mechanism in YALES2 format
make -j && sbatch run_slurm.sh
python post/burner_post.py dump               # S_T/S_L, A_T/A0, I0 per slab of h/2, flashback, regime
python post/burner_post.py --demo             # checks the pipeline on a synthetic flame (no dump needed)
```
The post-processing needs the fields `YFUEL`, `OMEGA_FUEL`, `EFF` and `U_SGS` in the dumps (written by the `.f90` and the `.in`). If a mean fuel field is in the dump (`--mean YFUEL_MEAN`), A₀ is the mean flame surface in each slab, otherwise 2 × slab width.

![Demo of the post-processing](examples/demo_burner_post.png)

## Things to check before trusting a run
- The fuel balance: −∫ω_F dV / (ρ_u Y_F,u U h) → 1 in steady state (printed by the `.f90` and by `burner_post.py`).
- F between 5 and 20, Pope criterion > 0.8 in the shear layers, AMR cost < 30 % of the run.
- 2D LES is a teaching tool: turbulence is not 2D. Use it to learn the set-up and the post-processing, not for physics.
- For boundary-layer flashback, resolve the duct wall (y⁺ ≈ 1) with a no-slip wall instead of the log law.
