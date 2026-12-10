# T100_4DX — hybrid 0D/1D model of the Turbec T100 combustor

**Author:** Dr. Ir. Alessio Pappa (UMONS) · **Version:** mkV · **Licence:** MIT

> [!IMPORTANT]
> **If you use this tool, please cite:**
> *Experimental validation:*
> - A. Pappa, L. Bricteux, W. De Paepe, Fast prediction of combustor stability limits in humidified micro Gas Turbines using hybrid 0D/1D model, ASME Turbo Expo 2023, GT2023-103904. [doi:10.1115/GT2023-103904](https://doi.org/10.1115/GT2023-103904)
> *Updates, improvements and use of the tool:*
> - A. Pappa, L. Bricteux, W. De Paepe, A strategy based on hybrid 0D Chemical Reactor Networks and 1D Flame predictions for flashback prevention in an original H2 fueled micro Gas Turbine combustor without any redesign, Int. J. Hydrogen Energy 111 (2025) 264-277. [doi:10.1016/j.ijhydene.2025.02.231](https://doi.org/10.1016/j.ijhydene.2025.02.231)
> - A. Pappa, L. Bricteux, W. De Paepe, Flashback prevention in a hydrogen-fueled original micro gas turbine without any combustor redesign: Large-Eddy Simulation verification of a strategy based on 0D/1D predictions, Applications in Energy and Combustion Science 26 (2026) 100482. [doi:10.1016/j.jaecs.2026.100482](https://doi.org/10.1016/j.jaecs.2026.100482)

A 0D chemical reactor network (CRN) of the T100 combustor coupled with a 1D premixed flame computed
from the state of the premixing zone. In a few tens of seconds it predicts zone temperatures, emissions
(wet, dry and @15 % O₂), laminar flame speed and thickness, Lewis number and the **Pappa number**
(flashback criterion in the premixing channel).

## What it does and why it is useful
- **What it does.** Represents the T100 combustor by a network of ideal reactors (pilot, premix, main flame, burnout, dilution) built on its real layout and volumes, with wall heat exchange, and computes a 1D premixed flame from the premix state.
- **Why it is useful.** Gives in about 40 s what a LES gives in weeks: zone temperatures, CO and NOx, flame speed and the Pappa number that flags flashback in the premixing channel. Ideal to screen fuels (H₂ blends), steam or CO₂ dilution and operating points before any CFD.
- **What you get.** Temperatures of every zone, emissions (wet, dry, 15 % O₂), S_L, δ_L, Le, Pa, reactor-network schematic and data card.

## Run
```bash
conda activate cantera-env        # Cantera ≥ 2.5 (tested with 3.2)
python t100_4dx_mkV.py            # ~35 s on a laptop, 100 % H2 with ucsd by default
```
Everything is set in the `INPUTS` block at the top of the file: pressure, temperatures, oxidiser mass flow,
air split (pilot / main / dilution), thermal power, fuel composition, steam dilution `OMEGA`, CO₂ in the air,
mechanism `MECH`, transport (`Mix`/`Multi`), Soret.

| Fuel | Suggested mechanism |
|---|---|
| CH₄ / natural gas | `gri30.yaml` (shipped with Cantera) |
| pure H₂ | `ucsd`, `burke`, `H2_pNOX_15_94_TC` (with NOx) |
| NH₃ / H₂ | `chem_LMR-R` (CRECK) |

## Outputs
Mass and energy balances, wall heat-transfer diagnostics, emission table per zone, CRN sketch,
T/p transients and 1D flame profiles. Set `SAVE_PLOTS = True` to save the figures.

## History
mkI → mkV: see the script header (air-split fix, conservative wall heat transfer, PSR + burnout PFR in the
main zone, Cantera 3 compatibility).

## Cite
See the box at the top of this page. Full list:
- A. Pappa, L. Bricteux, W. De Paepe, *Fast prediction of combustor stability limits in humidified micro Gas Turbines using hybrid 0D/1D model*, ASME Turbo Expo 2023, GT2023-103904. [doi:10.1115/GT2023-103904](https://doi.org/10.1115/GT2023-103904)
- A. Pappa, L. Bricteux, W. De Paepe, *A strategy based on hybrid 0D Chemical Reactor Networks and 1D Flame predictions for flashback prevention in an original H2 fueled micro Gas Turbine combustor without any redesign*, Int. J. Hydrogen Energy 111 (2025) 264–277. [doi:10.1016/j.ijhydene.2025.02.231](https://doi.org/10.1016/j.ijhydene.2025.02.231)
- A. Pappa, L. Bricteux, W. De Paepe, Flashback prevention in a hydrogen-fueled original micro gas turbine without any combustor redesign: Large-Eddy Simulation verification of a strategy based on 0D/1D predictions, Applications in Energy and Combustion Science 26 (2026) 100482. [doi:10.1016/j.jaecs.2026.100482](https://doi.org/10.1016/j.jaecs.2026.100482)
