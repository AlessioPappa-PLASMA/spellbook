# Tools

!!! cite "Using the tools? Please cite"
    - **t100_4dx**: experimental validation [GT2023-103904](https://doi.org/10.1115/GT2023-103904); updates and use [Int. J. Hydrogen Energy 111 (2025) 264–277](https://doi.org/10.1016/j.ijhydene.2025.02.231) and [Appl. Energy Combust. Sci. 26 (2026) 100482](https://doi.org/10.1016/j.jaecs.2026.100482).
    - **flame_tool**: 2D_TDI_GT paper (Int. J. Hydrogen Energy, under revision; reference to come).
    - **Mechanism validation**: 2D_TDI_GT, OptiH2T100 and EGRH2T100 papers (not yet published; references to come).
<!-- cite-tools -->

| Tool | What it does | Cite | Status |
|---|---|---|---|
| [T100_4DX](https://github.com/AlessioPappa-PLASMA/spellbook/tree/main/tools/t100_4dx) | 0D reactor network + 1D flame of the T100 combustor, Pappa number | GT2023-103904; IJHE 2025; AECS 2026 | ready |
| [flame_tool](https://github.com/AlessioPappa-PLASMA/spellbook/tree/main/tools/flame_tool) | mesh-converged 1D flame, Ze, Le_eff, dispersion relation, DNS design and post-processing | 2D_TDI_GT paper (to come) + Howarth & Aspden 2022, Rieth et al. 2023 | ready |
| [Mechanism validation](https://github.com/AlessioPappa-PLASMA/spellbook/tree/main/tools/kinsch_validation) | H₂/air $S_L$ vs experiments, NRMSE / MAPE / χ² | 2D_TDI_GT, OptiH2T100, EGRH2T100 (to come) + mechanism authors | ready |
| [Diagnostics](https://github.com/AlessioPappa-PLASMA/spellbook/tree/main/tools/diagnostics) | balances, emissions (dry, 15 % O₂, EI), flame ($S_c$, $A/A_0$, $I_0$, $L_f$), turbulence ($Q$, $Ka$, Pope, $Da_{sgs}$, $y^+$, swirl), stability, cost | Spellbook | ready |
| 2D test case + AMR | generic YALES2 chamber | — | to be built |

## Mechanism validation: example
![S_L comparison](../assets/SL_comparison.png)
![Ranking](../assets/SL_ranking.png)

## flame_tool: dispersion relation
![Dispersion](../assets/dispersion.png)
