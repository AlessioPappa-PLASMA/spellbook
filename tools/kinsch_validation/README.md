# Kinetic mechanism validation — H₂/air laminar flame speed

**Author:** Dr. Ir. Alessio Pappa (UMONS) · **Version:** 1.0 · **Licence:** MIT

> [!IMPORTANT]
> **If you use this tool, please cite:**
> - A. Pappa et al., 2D_TDI_GT paper (thermo-diffusive instabilities of lean H2 flames at gas-turbine conditions), Int. J. Hydrogen Energy, under revision. ⚠ *Not yet published: full reference to come.*
> - A. Pappa et al., OptiH2T100 paper, not yet published. ⚠ *Not yet published: full reference to come.*
> - A. Pappa et al., EGRH2T100 paper, not yet published. ⚠ *Not yet published: full reference to come.*

Compares the mechanisms in `schemes/` with the laminar flame speed measurements in
`data/exp_h2_flame_speed.csv` (free 1D Cantera flames, multicomponent transport + Soret), computes
error metrics and plots the figures.

![Comparison](examples/SL_comparison.png)
![Ranking](examples/SL_ranking.png)

## What it does and why it is useful
- **What it does.** Computes the H₂/air laminar flame speed of every mechanism of the Spellbook and compares it with experiments (Dong, Verhelst, Dayma, Lamoureux), with error metrics and a ranking.
- **Why it is useful.** The mechanism drives the predicted flame speed, flashback and emissions. This tool makes its choice objective and reproducible, and shows where each mechanism fails.
- **What you get.** S_L comparison and ranking figures, NRMSE / MAPE / χ² table.

## Run
```bash
python kinsch_validation.py              # computes what is missing (cache in data/), then plots
python kinsch_validation.py --plot-only  # re-plots from the cache, no computation
```
Results (CSV + PDF/PNG 300 dpi) are written to `results/`.

## Metrics
| Metric | Meaning |
|---|---|
| NRMSE | RMSE normalised by the mean (or the range) of the data |
| MAPE | mean absolute relative error |
| equally weighted MAPE | mean of the per-dataset MAPEs: every source weighs the same (ranking criterion) |
| bias | signed relative error (> 0: the mechanism over-predicts $S_L$) |
| reduced χ² | ≈ 1: agreement within the error bar; 10 % uncertainty assumed when none is given |

Tables are given globally, per source and per equivalence-ratio range (the lean range is the most discriminating).

## Adding data
One line per point in `data/exp_h2_flame_speed.csv`:
`dataset,T_K,P_bar,phi,SL_cm_s,err_cm_s` (uncertainty optional). Published data only, with the source in `dataset`.

## Reading the figure
Orange: the best mechanism (lowest equally weighted MAPE). Black: GRI-Mech 3.0, the historical reference.
Light grey: the other mechanisms, giving the envelope. Hollow symbols: measurements, one shape per source.

## Cite
First the paper(s) in the box at the top of this page, then:
Cite the Spellbook, the mechanism authors (see `schemes/README.md`) and the experimental sources
(Dong 2010, Verhelst 2005, Dayma, Lamoureux 2003).
