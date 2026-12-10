# Tools

| Tool | What it does | Cite | Status |
|---|---|---|---|
| [T100_4DX](https://github.com/AlessioPappa-PLASMA/spellbook/tree/main/tools/t100_4dx) | 0D reactor network + 1D flame of the T100 combustor, Pappa number | GT2023-103904; IJHE 2025 | ready |
| [flame_tool](https://github.com/AlessioPappa-PLASMA/spellbook/tree/main/tools/flame_tool) | mesh-converged 1D flame, Ze, Le_eff, dispersion relation, DNS design and post-processing | Spellbook + Howarth & Aspden 2022, Rieth et al. 2023 | ready |
| [Mechanism validation](https://github.com/AlessioPappa-PLASMA/spellbook/tree/main/tools/kinsch_validation) | H₂/air $S_L$ vs experiments, NRMSE / MAPE / χ² | Spellbook + mechanism authors | ready |
| [Diagnostics](https://github.com/AlessioPappa-PLASMA/spellbook/tree/main/tools/diagnostics) | balances, emissions (dry, 15 % O₂, EI), flame ($S_c$, $A/A_0$, $I_0$, $L_f$), turbulence ($Q$, $Ka$, Pope, $Da_{sgs}$, $y^+$, swirl), stability, cost | Spellbook | ready |
| 2D test case + AMR | generic YALES2 chamber | — | to be built |

## Mechanism validation: example
![S_L comparison](../assets/SL_comparison.png)
![Ranking](../assets/SL_ranking.png)

## flame_tool: dispersion relation
![Dispersion](../assets/dispersion.png)
