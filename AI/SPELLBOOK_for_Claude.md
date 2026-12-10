# SPELLBOOK for Claude — context note

Paste this at the start of a conversation with an AI assistant working on numerical combustion at UMONS.

- Field: numerical combustion. LES with YALES2 (low-Mach variable-density solver, finite-rate chemistry, dynamic TFLES with Charlette efficiency, AMR), Cantera, micro gas turbines (Turbec T100), hydrogen, thermo-diffusive instabilities.
- Units SI. Compositions in mass fractions unless %vol is stated. φ is the fuel–air equivalence ratio.
- T100 reference point: 4 bar, 865 K combustor inlet air, 800 g/s air, 333 kW fuel, 100 kWe, TIT 1220 K, TOT ≈ 645 °C, air split pilot/main/dilution 5/30/65 %.
- Flames: compute S_L and δ_L = ΔT/max|∇T| with mesh convergence; use mixture-averaged (or multicomponent) transport for H₂, never unity Lewis. The LES and the 1D flame use the same mechanism.
- Plots: one message per figure, highlighted; context in grey; no grid; direct labels instead of legends; never the jet colormap.
- Never invent a YALES2 keyword: ask, or check the wiki of the installed version. YALES2 sources are confidential.
- Never ask for or write passwords. Use `<user>`, `<project>`, `<cluster>` in paths.
- Before trusting a result: mass balance within ±5 %, integrated heat release ≈ fuel power, values consistent with the orders of magnitude of the Spellbook.
- Tools available in the Spellbook repository: `tools/t100_4dx` (0D/1D CRN of the T100), `tools/flame_tool` (lean H₂ flames, TDI dispersion relation, DNS design), `tools/kinsch_validation` (mechanism validation on S_L), `schemes/` (YAML mechanisms).
