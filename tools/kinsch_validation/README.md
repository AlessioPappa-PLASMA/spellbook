# Kinetic mechanism validation — H₂/air laminar flame speed

**Author:** Dr. Ir. Alessio Pappa (UMONS) · **Version:** 1.0 · **Licence:** MIT

Compares the mechanisms in `schemes/` with the laminar flame speed measurements in
`data/exp_h2_flame_speed.csv` (free 1D Cantera flames, multicomponent transport + Soret), computes
error metrics and plots the figures.

![Comparison](examples/SL_comparison.png)
![Ranking](examples/SL_ranking.png)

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
Cite the Spellbook, the mechanism authors (see `schemes/README.md`) and the experimental sources
(Dong 2010, Verhelst 2005, Dayma, Lamoureux 2003).
