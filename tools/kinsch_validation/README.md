# Kinetic mechanism validation — H₂/air flame speed and ignition delay time

**Author:** Dr. Ir. Alessio Pappa (UMONS) · **Version:** 2.0 · **Licence:** MIT

> [!IMPORTANT]
> **If you use this tool, please cite:**
> - A. Pappa et al., 2D_TDI_GT paper (thermo-diffusive instabilities of lean H2 flames at gas-turbine conditions), Int. J. Hydrogen Energy, under revision. ⚠ *Not yet published: full reference to come.*
> - A. Pappa et al., OptiH2T100 paper, not yet published. ⚠ *Not yet published: full reference to come.*
> - A. Pappa et al., EGRH2T100 paper, not yet published. ⚠ *Not yet published: full reference to come.*

Compares the mechanisms in `schemes/` with
- the laminar flame speed measurements in `data/exp_h2_flame_speed.csv` (free 1D Cantera flames, multicomponent transport + Soret);
- the shock-tube ignition delay times in `data/exp_h2_idt.csv` (adiabatic constant-volume reactor = ideal shock tube),

computes error metrics, ranks the mechanisms on each criterion and on both, and plots the figures.

![S_L comparison](examples/SL_comparison.png)
![S_L ranking](examples/SL_ranking.png)
![IDT comparison](examples/IDT_comparison.png)
![IDT ranking](examples/IDT_ranking.png)

## What it does and why it is useful
- **What it does.** Computes the H₂/air laminar flame speed and ignition delay time of every mechanism of the Spellbook and compares them with experiments (flame speeds: Dong, Verhelst, Dayma, Lamoureux; shock-tube IDT: Baranyshyn 2024), with error metrics and rankings.
- **Why it is useful.** The mechanism drives the predicted flame speed, flashback and emissions. This tool makes its choice objective and reproducible, and shows where each mechanism fails.
- **What you get.** S_L and IDT comparison and ranking figures, error tables (NRMSE / MAPE / χ² for S_L, log-space error factors for IDT) and an overall S_L + IDT ranking.

## Run
```bash
python kinsch_validation.py              # computes what is missing (cache in data/), then plots
python kinsch_validation.py --plot-only  # re-plots from the caches, no computation
python kinsch_validation.py --sl-only    # flame speeds only
python kinsch_validation.py --idt-only   # ignition delays only (about a minute)
```
Results (CSV + PDF/PNG 300 dpi) are written to `results/`, including `ranking_SL_IDT.csv` (sum of the two ranks).

## Ignition delay time: method
- Adiabatic constant-volume `IdealGasReactor`, adaptive time stepping (`ReactorNet.step`): a few µs at high T and
  several ms at low T are both resolved. Integration stops at 1.5 × the ignition time (or `IDT_T_END` = 0.1 s).
- Criterion `IDT_CRITERION`: `OH_slope` (default, max dX_OH/dt, closest to the OH* / pressure onset used in shock
  tubes), `OH_max` (time of the OH peak, the first UMONS script; later by up to a factor 3 at high T) or `dTdt`.
- Metrics in log space, because IDT spans decades:

| Metric | Meaning |
|---|---|
| mean error factor | 10^mean\|log10(τ_sim/τ_exp)\| (1.25 = within 25 % on average) |
| bias | 10^mean(log10(τ_sim/τ_exp)) − 1 (> 0: the mechanism ignites too late) |
| worst factor | largest factor between simulation and measurement |
| no ignition | points where the reactor does not ignite within `IDT_T_END` |

- **Ranking on T > 1100 K only** (`IDT_STRONG_T`). Below, ignition behind reflected shocks is no longer volumetric
  (hot spots, boundary layers, facility effects) and the measured IDT is much shorter than any homogeneous reactor
  predicts. The errors over all temperatures are written too (`idt_metrics_all.csv`), for information.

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
- Flame speeds, one line per point in `data/exp_h2_flame_speed.csv`: `dataset,T_K,P_bar,phi,SL_cm_s,err_cm_s`.
- Ignition delays, one line per point in `data/exp_h2_idt.csv`: `dataset,T_K,P_bar,phi,IDT_us,err_rel`.

Uncertainties are optional. Published data only, with the source in `dataset`. New points are computed at the next run
(caches `data/sl_results_cache.csv` and `data/idt_results_cache.csv`).

## Reading the figure
Orange: the best mechanism (lowest equally weighted MAPE for S_L, lowest mean error factor above 1100 K for IDT). Black: GRI-Mech 3.0, the historical reference.
Light grey: the other mechanisms, giving the envelope. Hollow symbols: measurements, one shape per source.

## Cite
First the paper(s) in the box at the top of this page, then:
Cite the Spellbook, the mechanism authors (see `schemes/README.md`) and the experimental sources
(Dong 2010, Verhelst 2005, Dayma 2014, Lamoureux 2003; Baranyshyn et al., Fire 7 (2024) 43, for the ignition delays).
