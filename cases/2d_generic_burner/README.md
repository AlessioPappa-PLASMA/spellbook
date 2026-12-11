# Test case 2 — 2D generic burner: LES with dynamic TFLES and AMR (CH₄, or H₂ for flashback)

**Author:** Alessio Pappa (UMONS) · **Licence:** MIT · **Status:** built from the T100 LES set-up of the author; this 2D case has **not been run yet**. Check the keywords against the documentation of your YALES2 version.

> [!IMPORTANT]
> **If you use this case, please cite:**
> - A. Pappa, L. Bricteux, W. De Paepe, Flashback prevention in a hydrogen-fueled original micro gas turbine without any combustor redesign: Large-Eddy Simulation verification of a strategy based on 0D/1D predictions, Applications in Energy and Combustion Science 26 (2026) 100482. DOI 10.1016/j.jaecs.2026.100482
> - A. Pappa, A. Verhaeghe, P. Bénard, W. De Paepe, L. Bricteux, Adaptive mesh refinement towards optimized mesh generation for large eddy simulation of turbulent combustion in a typical micro gas turbine combustor, Energy 301 (2024) 131550. DOI 10.1016/j.energy.2024.131550

![2D generic burner: geometry, boundary zones, expected flame and AMR band, initial mesh](examples/burner_geometry.png)

*Geometry at true scale (design values). Redraw it for your own case card with `python draw_case.py case_card.json`.*

## What it does and why it is useful
- **What it does.** A premixed jet (duct h = 3 mm, U = 50 m/s) opens into a chamber (H = 15 mm, L = 60 mm) at T100 main-stage conditions (865 K, 4 bar). The flame anchors in the shear layers of the sudden expansion. LES with dynamic Smagorinsky, dynamic TFLES (Charlette efficiency, Colin u'_sgs) and dynamic AMR on the flame sensor.
- **Why it is useful.** It is the smallest case that contains every ingredient of the T100 LES: TFLES inputs from a 1D flame, AMR blocks, probes, time series and the post-processing along the flame of the AECS 2026 paper. It runs on a few nodes instead of thousands of cores.
- **What you get.** S_T/S_L, A_T/A₀ and I₀ along the flame, the fuel balance, the leading point of the flame, the flashback indicators (flashback number Pa = (U/h)(D_th/S_L²), flame Péclet number, wall velocity gradient vs critical gradient, U/S_T) and the combustion regime of the flame points.

## Build the case
```bash
python make_case.py                       # CH4/air phi 0.4, 865 K, 4 bar (default), Pa = 3
python make_case.py --fuel H2 --phi 0.4   # lean H2: the flame is expected to flash back into the duct
python make_case.py --p 1e5 --dx 0.5e-3   # cheaper: thicker flame, coarser mesh
```
`make_case.py` computes the 1D flame (Cantera, same mechanism as the LES: DRM19 for CH₄, Burke for H₂), writes the triangular mesh `mesh/burner2d.msh` (GAMBIT/Fluent ASCII, boundaries `inlet`, `outlet`, `wall_duct`, `wall_step`, `wall_chamber`), and fills `2D_BURNER.in` and `2D_BURNER.f90` from the templates. The values are in `case_card.json`.

| | CH₄ φ = 0.4 | H₂ φ = 0.4 |
|---|---|---|
| S_L [m/s] | 0.433 | 6.45 |
| δ_L [mm] | 0.226 | 0.100 |
| T_ad [K] | 1758 | 1909 |
| ω_c,max [kg/m³/s] | 818 | 13 500 |
| F (TFLES, 5 points, Δx = 0.125 mm) | 2.8 | 6.3 |
| Re_h | 6100 | 5400 |
| U/S_L | 115 | 7.8 |
| **Pa = (U/h)(D_th/S_L²)** | **3.0** (T100 nominal ≈ 3.3) | **0.020** |
| wall gradient (laminar) vs g_c [1/s] | 1.0×10⁵ vs ≈ 690 | 1.0×10⁵ vs ≈ 1.0×10⁵ |

Design rule: the CH₄ reference is safe (Pa > 1, as the T100 at its nominal point), and the H₂ case at the same velocity is not (Pa ≪ 1, wall gradient at the critical one): it is expected to flash back. These numbers are **design values** computed by `make_case.py` before any YALES2 run (geometry + Cantera 1D flame), not simulation results.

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
