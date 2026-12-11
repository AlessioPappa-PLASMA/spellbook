# Test case 1 — 2D DNS of a lean H₂/air flame with thermo-diffusive instabilities (REF)

**Author:** Alessio Pappa (UMONS) · **Licence:** MIT · **Status:** input files cleaned from the production runs; the cleaned `.f90` has not been recompiled.

> [!IMPORTANT]
> **If you use this case or its results, please cite:**
> - A. Pappa et al., 2D_TDI_GT paper (thermo-diffusive instabilities of lean H2 flames at gas-turbine conditions), Int. J. Hydrogen Energy, under revision. ⚠ *Not yet published: full reference to come.*

## What it does and why it is useful
- **What it does.** A flat lean H₂/air flame (φ = 0.5, 298 K, 1 atm, Burke mechanism, mixture-averaged transport) propagates against a uniform inflow in a periodic 2D box of about 200 δ_L. Thermo-diffusive instabilities wrinkle it into cells.
- **Why it is useful.** It is the classic reference case for TDI. You get the full YALES2 set-up (`.in`, `.f90`, Makefile, Slurm script) and a post-processing script that gives the classic quantities.
- **What you get.** The front (iso c = 0.5, with c = 1 − Y_H₂/Y_H₂,u), the stretched flame surface A/A₀, the consumption speed S_c/S_L and the stretch factor I₀ = (S_c/S_L)/(A/A₀), plus a mass-budget check of S_c.

## Files
| File | Content |
|---|---|
| `TD_2D_DNS.in` | YALES2 input: VDS, CFL 0.4, Fo 0.15, TFV4A/4TH, no turbulence model, 3000 × 3000 CART mesh (Δx = 30 µm ≈ δ_L/14) |
| `TD_2D_DNS.f90` | user program: initial flat flame, species copies, heat release OMEGA_T and its integral |
| `Makefile`, `run_slurm.sh` | build and a generic Slurm job (replace `<project>`) |
| `post/tdi_post.py` | post-processing of the HDF5 dumps (needs h5py and `tools/diagnostics`) |
| `examples/` | REF series (15 dumps, t/τ_L = 68–95) and a figure |

## Run
```bash
make -j && sbatch run_slurm.sh                 # chain runs with the commented HDF restart lines of the .in
python post/tdi_post.py dump --SL 0.521 --dL 428e-6 --Tad 1644
```

## Reference results (REF, last 15 dumps)
| Quantity | Mean ± std |
|---|---|
| S_c/S_L | 2.64 ± 0.19 |
| A/A₀ | 2.22 ± 0.16 |
| I₀ | 1.19 ± 0.01 |

S_L = 0.521 m/s and δ_L = 428 µm come from `flame_tool` (mesh-converged flame). With S_L = 0.484 m/s (a coarser 1D flame), I₀ becomes 1.27: always normalise with the S_L of a converged flame computed with the same mechanism.

![REF example](examples/tdi_REF_example.png)

## Checks before trusting a run
- Δx ≤ δ_L/10 (here δ_L/14), and the front stays more than 20 δ_L from the inlet and the outlet.
- The S_c from the integral of ω_H₂ and the S_c from the mass budget agree within a few percent.
- Average over at least 20 τ_L after the linear phase (here t/τ_L > 65).
