# MTT_CRN — hybrid 0D/1D model of the MTT EnerTwin combustor

**Author:** Alessio Pappa (UMONS) · **Version:** 1.0 · **Licence:** MIT

> [!IMPORTANT]
> **If you use this tool, please cite:**
> *CRN modelling of the MTT combustor (operating data, H₂ addition, EGR):*
> - F.Y. Farrokhi, A. Piscopo, A. Pappa, A. Parente, W. De Paepe, Emissions and flame stability assessment of hydrogen addition and air dilution in a microgas turbine combustor using zero-dimensional/one-dimensional modeling by chemical reactor network, J. Eng. Gas Turbines Power 147(7) (2025) 071002. [doi:10.1115/1.4066996](https://doi.org/10.1115/1.4066996)
>
> *RANS and LES of the MTT combustor (geometry, flow field, outlet data used to build the network):*
> - A. Pappa, F.F. Nicolosi, A. Verhaeghe, L. Bricteux, M. Renzi, W. De Paepe, Performance and emission assessment on a 3 kW micro gas turbine: comparison of RANS and LES predictions, ASME Turbo Expo 2021, GT2021-59618. [doi:10.1115/GT2021-59618](https://doi.org/10.1115/GT2021-59618)

A 0D chemical reactor network (CRN) of the combustor of the **MTT EnerTwin** (3.2 kWe recuperated
micro gas turbine, about 20–27 kW thermal input, swirl-stabilised flame), coupled with a 1D premixed flame at the
mean swirler mixture. Same family as [`t100_4dx`](../t100_4dx), rebuilt for a partially premixed burner.

## What it does and why it is useful
- **What it does.** The swirler stream is split into parallel flame reactors whose local equivalence ratio follows a
  normal distribution (unmixedness), so the near-stoichiometric pockets of a non-premixed swirl flame are kept.
  The flame reactors exchange hot gas with the central recirculation zone, then a burnout PFR and the two dilution
  rows lead to the turbine inlet. EGR is solved self-consistently, and a 1D flame gives S_L, δ_L, Le, ω̇_c,max and the
  Pappa number of the swirler passage.
- **Why it is useful.** In about one to two minutes you get the TIT, CO and NOx at the exit, the temperature of each flame pocket,
  and how H₂ in natural gas (manufacturer limit 23 % vol) or EGR moves them. That is enough to screen a fuel or an
  operating point before a RANS or LES.
- **What you get.** TIT, emissions (wet, dry, @15 % O₂), temperature and residence time of every reactor,
  S_L, δ_L, ω̇_c,max (TFLES input), Pa and Pa/Pa_ref, a CRN schematic and a data card.

## Run
```bash
conda activate cantera-env        # Cantera >= 2.6 (tested with 3.2)
python mtt_crn.py                 # full load, natural gas, 25 % EGR: ~1 min (2 min with H2: reference flame)
MTT_OVERRIDES='{"EGR_RATE": 0.0, "Pth": 20.3, "mdot_air_fresh": 0.0543}' python mtt_crn.py
```

## Network
| Block | Model | Main inputs (defaults) |
|---|---|---|
| Oxidiser | fresh air + recirculated flue gas, outer loop | `mdot_air_fresh` 55.8 g/s, `EGR_RATE` 0.25, `Tin_air` 976 K, `p` 2.8 bar |
| Swirler | split into `N_PACKETS` (7) packets, φᵢ = φ̄(1 + S qᵢ) | `FRAC_SWIRL` 0.25, `FUEL_UPSTREAM` 0.5, `UNMIX_UP` 0.2, `UNMIX_DOWN` 0.6 |
| Flame zone | one PSR per packet, fed with `R_CRZ` × its mass of CRZ gas | `R_CRZ` 0.5, `VF_FLAME` 0.25 of the primary zone |
| CRZ | PSR, entrains part of the first dilution jets, wall heat loss | `ENTRAIN_DH1` 0.15, `VF_CRZ` 0.45, `Q_LOSS`/2 |
| Burnout | Lagrangian PFR | `VF_BURNOUT` 0.30 |
| Dilution | two PFRs after rows 1 and 2 | `FRAC_DH1` 0.40, `FRAC_DH2` 0.35, `X_DH1` 0.5 L, `X_DH2` 0.7 L |
| 1D flame | FreeFlame at the mean swirler mixture | `MECH` gri30, `TRANSPORT` Mix |

`FUEL_UPSTREAM` mirrors the current injector, which distributes the fuel slightly upstream and downstream of the swirler.
The LES of GT2021-59618 were made on the older injector.

## Validation (defaults, GRI-Mech 3.0)
| Point | Quantity | MTT_CRN | Reference |
|---|---|---|---|
| Full load, NG, EGR 25 %, 27 kW | TIT | 1258 K | 1248 K (CFD), 1205 K (CRN), Farrokhi et al. 2025 |
| | NOx @15 % O₂ | 40 ppm | ≈ 43 ppm measured (Fig. 5 of the same paper) |
| | CO @15 % O₂ | 6 ppm | ≈ 40 ppm measured: **CO is under-predicted**, as in most CRNs |
| LES point, CH₄, no EGR, 20.3 kW, 3 bar | TIT | 1270 K | 1268 K LES, 1273 K RANS (GT2021-59618), ≈ 1250 K measured |
| | NOx @15 % O₂ | 50 ppm | ≈ 56 ppm measured at 90 % load without EGR |
| 23 % H₂ in NG, full load | trend | NOx +2 %, CO −10 %, S_L +15 % | NOx up, CO down (Farrokhi et al. 2025) |

`ENTRAIN_DH1` was set once on the full-load NOx and then kept for every other point.

## Pappa number in a partially premixed burner
Pa = (V/e)(D_th,u/S_L²) uses the swirler passage (V from `SW_OPEN`, e = half the annulus height) and the flame at
the mean swirler φ ≈ 0.5. That φ is richer than in a lean premixed burner, so the absolute value is small (≈ 0.17 with NG)
and must **not** be read with the Pa > 1 rule of the T100. Use the ratio to the H₂-free fuel at the same point,
Pa/Pa_ref, which the tool prints when the fuel holds H₂. The manufacturer limit (23 % H₂ in NG at full load) gives
**Pa/Pa_ref ≈ 0.79**: lower values are outside the experience of the machine.

## Limits
- CO is under-predicted (quenching near the liner and in the dilution jets is not modelled).
- One set of parameters is tuned on one full-load point; the air split moves with the load (see Farrokhi et al. 2025).
- No radiation, no liner cooling films, constant pressure.

## Cite
See the box at the top of this page.
