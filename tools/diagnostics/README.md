# diagnostics

Post-processing diagnostics for reacting-flow LES/DNS, as plain numpy functions (SI units).
Each function is documented in the source and in the Spellbook (chapter *Diagnostics*).

```bash
python tools/diagnostics/diagnostics.py --demo   # self-checks on synthetic data
```

```python
import diagnostics as dg
q, eta_c = dg.energy_balance(hrr, vol, m_fuel=4.9e-3, lhv=50.0e6)
X15 = dg.at_15pct_O2(dg.dry_basis(X_NO, X_H2O), dg.dry_basis(X_O2, X_H2O))
Ka = dg.karlovitz(u_prime, l_t, S_L, delta)
```

| Family | Functions |
|---|---|
| Balances | `mass_balance`, `energy_balance`, `pattern_factor` |
| Composition | `equivalence_ratio_from_flows`, `stoich_o2_mass_ratio`, `bilger_mixture_fraction`, `element_mixture_fraction` |
| Emissions | `dry_basis`, `at_15pct_O2`, `ppm_to_mg_per_Nm3`, `emission_index` |
| Flame | `progress_variable`, `flame_sensor`, `consumption_speed`, `flame_area_2d`, `stretch_factor`, `turbulent_flame_speed`, `flame_length`, `penetration_length` |
| Turbulence | `velocity_gradient_tensor`, `q_criterion`, `rms_velocity`, `dissipation_rate`, `integral_length`, `karlovitz`, `damkohler`, `turbulent_reynolds`, `pope_criterion`, `subgrid_damkohler`, `y_plus`, `swirl_number` |
| Stability | `fluctuation_level`, `dominant_frequency` |
| Cost | `reduced_computational_time`, `cpu_hours` |

Requires numpy (and matplotlib for `flame_area_2d`). Author: Alessio Pappa (UMONS). Licence: MIT.

## What it does and why it is useful
- **What it does.** Small calculators built on tools/diagnostics, the Python library of all post-processing diagnostics used in the T100 and TDI studies (balances, emissions, flame, turbulence, stability, cost).
- **Why it is useful.** Avoids the classic mistakes when comparing with experiments or regulations: wet vs dry emissions, correction to 15 % O₂, ppm vs mg/Nm³, equivalence ratio from flows, position in the regime diagram.
- **What you get.** Corrected emissions, φ and excess air, Ka, Da, Re_t and the combustion regime.

