# Kinetic mechanisms (YAML format, Cantera 3)

These are the versions used at UMONS, converted with `ctml2yaml` or `ck2yaml`.
**Always cite the original paper of a mechanism**: mechanisms remain the property of their authors.
The Reference column must be confirmed by A. Pappa before publication (⚠ = to be checked).

| File | Species | Reactions | Use | Reference |
|---|---:|---:|---|---|
| `burke.yaml` | 13 | 27 | H₂/O₂ | Burke et al., Int. J. Chem. Kinet. 2012 |
| `H2_SanDiego20161214.yaml` | 9 | 21 | H₂/O₂ | San Diego Mechanism, version 2016-12-14 |
| `H2_konnov.yaml` | 10 | 31 | H₂/O₂ | Konnov ⚠ |
| `H2_gri30.yaml` | 10 | 28 | H₂/O₂, subset of GRI 3.0 | Smith et al. (GRI-Mech 3.0) |
| `creck_h2.yaml` | 11 | 23 | H₂/O₂ | CRECK Modeling Lab (Politecnico di Milano) ⚠ |
| `H2_pNOX_15_94_TC.yaml` | 15 | 47 | H₂ + NOx | Capurso et al. ⚠ |
| `ucsd.yaml` | 68 | 311 | C₁–C₃ + H₂ | San Diego Mechanism ⚠ version |
| `gri12.yaml` | 32 | 177 | CH₄ | GRI-Mech 1.2 |
| `gri211.yaml` | 49 | 279 | CH₄ + NOx | GRI-Mech 2.11 |
| `gri30_highT.yaml` | 53 | 325 | CH₄ + NOx, high T | GRI-Mech 3.0 (high-temperature fits) |
| `DRM19.yaml` | 21 | 84 | reduced CH₄ | Kazakov & Frenklach |
| `DRM22.yaml` | 24 | 104 | reduced CH₄ | Kazakov & Frenklach |
| `Lu17.yaml` | 17 | 73 | reduced CH₄ | Lu & Law ⚠ |
| `Lu30.yaml` | 30 | 184 | reduced CH₄ | Lu & Law ⚠ |
| `glarborg.yaml` | 151 | 1397 | nitrogen chemistry | Glarborg et al., Prog. Energy Combust. Sci. 2018 ⚠ |
| `okafor.yaml` | 59 | 356 | NH₃/CH₄ | Okafor et al., Combust. Flame 2018 ⚠ |
| `otomo.yaml` | 32 | 213 | NH₃/H₂ | Otomo et al., Int. J. Hydrogen Energy 2018 ⚠ |
| `stagni.yaml` | 31 | 203 | NH₃ | Stagni et al. 2020 ⚠ |
| `mei2021.yaml` | 39 | 257 | NH₃/H₂ | Mei et al. 2021 ⚠ |
| `gotama.yaml` | 32 | 165 | NH₃/H₂ | Gotama et al. 2022 ⚠ |
| `nakamura.yaml` | 38 | 232 | NH₃ | Nakamura et al. ⚠ |
| `zhang.yaml` | 44 | 249 | NH₃/H₂ ⚠ | Zhang et al. ⚠ |
| `chem_LMR-R.yaml` | 34 | 256 | NH₃/H₂ (LMR-R) | CRECK ⚠ |

`gri30.yaml` is shipped with Cantera.

## Check that a mechanism loads
```python
import cantera as ct
gas = ct.Solution('schemes/burke.yaml')
print(gas.n_species, gas.n_reactions)
```
To compare mechanisms with experiments: `tools/kinsch_validation`.
