# Tools

!!! cite "Using the tools? Please cite"
    - **t100_4dx**: experimental validation [GT2023-103904](https://doi.org/10.1115/GT2023-103904); updates and use [Int. J. Hydrogen Energy 111 (2025) 264–277](https://doi.org/10.1016/j.ijhydene.2025.02.231) and [Appl. Energy Combust. Sci. 26 (2026) 100482](https://doi.org/10.1016/j.jaecs.2026.100482).
    - **mtt_crn**: [J. Eng. Gas Turbines Power 147 (2025) 071002](https://doi.org/10.1115/1.4066996) (Farrokhi et al.) and [GT2021-59618](https://doi.org/10.1115/GT2021-59618) (Pappa et al.).
    - **tdi_scope**: 2D_TDI_GT paper (Int. J. Hydrogen Energy, under revision; reference to come).
    - **Mechanism validation**: 2D_TDI_GT, OptiH2T100 and EGRH2T100 papers (not yet published; references to come).
<!-- cite-tools -->

| Tool | What it does | Cite | Status |
|---|---|---|---|
| [T100_4DX](https://github.com/AlessioPappa-PLASMA/spellbook/tree/main/tools/t100_4dx) | 0D reactor network + 1D flame of the T100 combustor, Pappa number | GT2023-103904; IJHE 2025; AECS 2026 | ready |
| [MTT_CRN](https://github.com/AlessioPappa-PLASMA/spellbook/tree/main/tools/mtt_crn) | 0D reactor network (partial premixing, CRZ, EGR) + 1D flame of the MTT EnerTwin combustor, TIT, emissions, Pa/Pa_ref | JEGTP 2025 (Farrokhi et al.); GT2021-59618 | ready |
| [tdi_scope](https://github.com/AlessioPappa-PLASMA/spellbook/tree/main/tools/tdi_scope) | mesh-converged 1D flame, Ze, Le_eff, dispersion relation, DNS design and post-processing | 2D_TDI_GT paper (to come) + Howarth & Aspden 2022, Rieth et al. 2023 | ready |
| [Mechanism validation](https://github.com/AlessioPappa-PLASMA/spellbook/tree/main/tools/kinsch_validation) | H₂/air $S_L$ and ignition delay vs experiments, error metrics, rankings | 2D_TDI_GT, OptiH2T100, EGRH2T100 (to come) + mechanism authors | ready |
| [Diagnostics](https://github.com/AlessioPappa-PLASMA/spellbook/tree/main/tools/diagnostics) | balances, emissions (dry, 15 % O₂, EI), flame ($S_c$, $A/A_0$, $I_0$, $L_f$), turbulence ($Q$, $Ka$, Pope, $Da_{sgs}$, $y^+$, swirl), stability, cost | Spellbook | ready |
| 2D test case + AMR | generic YALES2 chamber | — | to be built |

## What each tool is for

### T100_4DX
**What it does.** Represents the T100 combustor by a network of ideal reactors (pilot, premix, main flame, burnout, dilution) built on its real layout and volumes, with wall heat exchange, and computes a 1D premixed flame from the premix state.

**Why it is useful.** Gives in about 40 s what a LES gives in weeks: zone temperatures, CO and NOx, flame speed and the Pappa number that flags flashback in the premixing channel. Ideal to screen fuels (H₂ blends), steam or CO₂ dilution and operating points before any CFD.

**What you get.** Temperatures of every zone, emissions (wet, dry, 15 % O₂), S_L, δ_L, Le, Pa, reactor-network schematic and data card.

### MTT_CRN
**What it does.** Represents the MTT EnerTwin combustor (3.2 kWe, swirl-stabilised, partially premixed) by parallel flame reactors that carry the spread of local equivalence ratio, a recirculation zone, a burnout PFR and the two dilution rows, with a self-consistent EGR loop and a 1D flame at the swirler mixture.

**Why it is useful.** In one to two minutes it gives the TIT, CO and NOx and shows how H₂ in natural gas (manufacturer limit 23 %) or EGR moves them, so you can screen fuels and operating points before a RANS or LES. Validated on the full-load point (TIT 1258 K vs 1248 K CFD, NOx 40 vs 43 ppm@15 % O₂ measured) and on the LES point (TIT 1270 K vs 1268 K).

**What you get.** TIT, emissions (wet, dry, 15 % O₂), temperature of every flame pocket, S_L, δ_L, ω̇_c,max, Pa and Pa/Pa_ref (the 23 % H₂ limit corresponds to Pa/Pa_ref ≈ 0.79), reactor-network schematic and data card.

### tdi_scope
**What it does.** Computes mesh-converged 1D lean H₂/air flames and derives every quantity that controls thermo-diffusive instabilities: Zeldovich number (argon substitution), Péclet number, effective and critical Lewis numbers, and the linear dispersion relation.

**Why it is useful.** Tells you before running a DNS whether a lean H₂ flame will develop cellular instabilities, how strong and at which wavelength, and sizes the 2D DNS (domain, cells, turbulence forcing). Validated against Howarth & Aspden (2022) and Rieth et al. (2023).

**What you get.** S_L, δ_L, σ, T_ad, Ze (with the table and fit of the Ar-substituted flames behind it), Pe, Le_eff, Le_c, the dispersion relation ω(k), DNS domain and forcing design.

**How Ze is computed.** 0–20 % of the N₂ is replaced by Ar at fixed φ and T_u (T_ad rises, chemistry unchanged), all flames are solved on the same grid, and $E_a/R = -2\,\mathrm{d}\ln(\rho_u S_L)/\mathrm{d}(1/T_{ad})$, $Ze = (E_a/R)(T_{ad}-T_u)/T_{ad}^2$. REF: Ze = 10.12, residual 3.6e-4. Details in the [tool README](https://github.com/AlessioPappa-PLASMA/spellbook/tree/main/tools/tdi_scope#how-the-zeldovich-number-is-computed).

### 1D flame (toolbox app)
**What it does.** Solves a freely propagating 1D premixed flame with Cantera for any fuel blend (H₂, CH₄, NH₃, C₃H₈, CO) and any mechanism of the Spellbook.

**Why it is useful.** The quickest way to get the reference scales of a simulation (flame speed, thickness, adiabatic temperature, expansion ratio), to check that a mechanism behaves for your conditions, and to compute the inputs of the TFLES model (S_L, δ_L, ω̇_c,max, thickening factor F for your LES mesh).

**What you get.** S_L, δ_L, T_ad, ω̇_c,max, the TFLES inputs, a full output sheet (transport properties, Lewis numbers, burnt state, emissions) and the profiles (csv).

### Diagnostics
**What it does.** Small calculators built on tools/diagnostics, the Python library of all post-processing diagnostics used in the T100 and TDI studies (balances, emissions, flame, turbulence, stability, cost).

**Why it is useful.** Avoids the classic mistakes when comparing with experiments or regulations: wet vs dry emissions, correction to 15 % O₂, ppm vs mg/Nm³, equivalence ratio from flows, position in the regime diagram.

**What you get.** Corrected emissions, φ and excess air, Ka, Da, Re_t and the combustion regime.

### Mechanism validation
**What it does.** Computes the H₂/air laminar flame speed and ignition delay time of every mechanism of the Spellbook and compares them with experiments (flame speeds: Dong, Verhelst, Dayma, Lamoureux; shock-tube IDT: Baranyshyn 2024), with error metrics and rankings.

**Why it is useful.** The mechanism drives the predicted flame speed, flashback and emissions. This tool makes its choice objective and reproducible, and shows where each mechanism fails.

**What you get.** S_L and IDT comparison and ranking figures, error tables (NRMSE / MAPE / χ² for S_L, log-space error factors for IDT) and an overall S_L + IDT ranking.

## Mechanism validation: example
![S_L comparison](../assets/SL_comparison.png)
![Ranking](../assets/SL_ranking.png)
![IDT comparison](../assets/IDT_comparison.png)
![IDT ranking](../assets/IDT_ranking.png)

## tdi_scope: dispersion relation
![Dispersion](../assets/dispersion.png)

## Test cases
| Case | Content | Cite |
|---|---|---|
| [2D DNS of TDI (REF)](https://github.com/AlessioPappa-PLASMA/spellbook/tree/main/cases/2d_dns_tdi_ref) | lean H₂/air flame, φ = 0.5, 3000 × 3000 cells; `.in`, `.f90`, Makefile, Slurm, post-processing ($S_c/S_L$, $A/A_0$, $I_0$) | 2D_TDI_GT paper (to come) |
| [2D generic burner](https://github.com/AlessioPappa-PLASMA/spellbook/tree/main/cases/2d_generic_burner) | LES, dynamic TFLES + AMR, CH₄ or H₂ (flashback), T100 conditions; post-processing along the flame ($S_T/S_L$, $A_T/A_0$, $I_0$, $Pa$) | AECS 2026, Energy 2024 |

![2D generic burner](../assets/burner_geometry.png)


