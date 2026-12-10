# =====================================================================================================
#  T100_4DX  —  hybrid 0D CRN / 1D flame model of the Turbec T100 micro gas turbine combustor
#  Version  : mkV (Spellbook release 1.0)
#  Author   : Dr. Ir. Alessio Pappa — University of Mons (UMONS), Thermal Engineering & Combustion Unit
#  Licence  : MIT (see LICENSE at the root of the Spellbook repository)
#  Requires : Python >= 3.9, Cantera >= 2.5 (tested with 3.2), numpy, matplotlib
#  Usage    : edit the INPUTS block below, then  `python t100_4dx_mkV.py`
#
#  If you use this tool, please cite:
#    A. Pappa, L. Bricteux, W. De Paepe, "Fast prediction of combustor stability limits in humidified
#       micro Gas Turbines using hybrid 0D/1D model", ASME Turbo Expo 2023, GT2023-103904.
#       doi:10.1115/GT2023-103904
#    A. Pappa, L. Bricteux, W. De Paepe, "A strategy based on hybrid 0D Chemical Reactor Networks and
#       1D Flame predictions for flashback prevention in an original H2 fueled micro Gas Turbine
#       combustor without any redesign", Int. J. Hydrogen Energy 111 (2025) 264-277.
#       doi:10.1016/j.ijhydene.2025.02.231
# =====================================================================================================
"""
Hybrid 0D/1D model of the T100 combustor with an emulated saturation tower

0D Chemical Reactor Network (CRN) + 1D freely-propagating premixed flame
computed from the premix-zone state produced by the CRN.

*mkI   - Freely-propagating premixed flat flame, multicomponent transport.
*mkII  - Refined 0D model with volume and residence time from LES + Pa number.
*mkIII - Heat transfer from reverse-flow & pilot preheating, Multi transport,
         Soret, pressure controller, Reactor 2 split into Reactor 2 + Exit.
         This version is effective for Cantera 2.4
*mkIV  - Wall heat transfer, scheme choice vs fuel, CRN figure, mixing
         without combustion in the premix room.

*mkV   - Physics & robustness rework (09/2026 Claude optimization)
  + AIR SPLIT FIXED: the valve network (mdot = K.dP) did NOT reproduce the
    requested splits: rox->rm->r1->r2 has 3 valves in series while rox->r2
    has only one, so the dilution path stole the air. Measured with mkIV:
    main air 103 g/s instead of 240 g/s -> phi_main ~0.95 instead of 0.41
    -> r1 ~2470 K, NOx ~3000 ppm, 1D flame ~2500 K, exhaust CO ~1100 ppm.
    Now: every air stream is a MassFlowController (imposed split) and every
    reactor outlet is a PressureController (p stays ~constant).
  + Oxidizer (air + steam) mixed analytically by enthalpy balance -> no more
    Ar-filled mixing reactor and its pressure transient.
  + Premix room: energy ON, chemistry OFF (pure adiabatic mixing, no risk of
    autoignition inside the premixer, whatever the H2 content).
  + Heat transfer liner->annulus air and pilot->swirler now done with
    ct.Wall inside the network: the heat given to the fresh mixture is
    removed from the hot gas (energy conserved; mkIV added heat for free).
  + Heat-transfer correlations fixed: the mkIV flat-plate correlation
    (0.037 Re^0.8 - 871) was used below its validity range and returned a
    NEGATIVE Nusselt. Now Gnielinski (annulus, Dh) + Dittus-Boelter (liner).
    U is updated from the converged reactor states (outer iterations).
  + Combustion reactors initialised with the HP-equilibrium of their inlet
    (guarantees the burning branch, no dependence on an arbitrary Ar fill).
  + Main zone = flame PSR + burnout PFR (N_BURNOUT CSTRs): removes the
    'frozen CO' artefact of a single PSR quenched by dilution air
    (exhaust CO ~385 -> ~4 ppmvd@15%O2 at nominal point).
  + Dilution zone = N_DIL CSTRs in series (N_DIL large -> PFR behaviour).
  + FreeFlame overwrites its input Solution: unburnt properties (Pa, Le)
    were silently evaluated on burnt gas -> separate frozen unburnt copy.
  + 1D flame: burnt state read from the flame solution (f.T[-1]), not from the
    Solution object whose final state is undefined after solve().
  + Emissions reported wet, dry and dry @15% O2 (usual GT convention),
    at the real exit reactor (mkIV printed r2 instead of the exit).
  + LHV and equivalence ratios computed from Cantera elemental balance.
  + Mass / energy balance checks, residence times, U/Nu diagnostics.
  + Compatible Cantera 2.5 -> 3.x (xml/yaml, u/velocity, master/primary...).

Dr. Ir. ALESSIO PAPPA 10/2026
"""

import warnings
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt
import cantera as ct

warnings.filterwarnings("ignore", category=DeprecationWarning)

# Neutral plotting palette (matplotlib defaults). A private style package can be plugged in locally.
AP = {'ink': 'black', 'indigo': 'tab:blue', 'orange': 'tab:orange', 'rose': 'tab:red', 'violet': 'tab:purple',
      'vert': 'tab:green', 'gris': 'grey', 'gris_clair': 'lightgrey', 'creme': '#f5f5f5'}
try:                       # optional local style package, not distributed
    import apstyle as _ap
    _ap.use("paper")
    AP.update({k: getattr(_ap, k) for k in AP if hasattr(_ap, k)})
except ImportError:
    plt.rcParams.update({'axes.prop_cycle': plt.cycler(color=[AP['indigo'], AP['orange'], AP['rose'],
                         AP['violet'], AP['vert']]), 'axes.spines.top': False, 'axes.spines.right': False,
                         'text.color': AP['ink'], 'axes.labelcolor': AP['ink'], 'axes.edgecolor': AP['ink'],
                         'xtick.color': AP['ink'], 'ytick.color': AP['ink']})

####################################################################################################################
### INPUTS ###
####################################################################################################################
p = 400000          # combustor pressure [Pa]
Tin_air = 865       # air temperature after recuperator [K]
Tin_steam = 450     # steam temperature [K]
Tin_fuel = 300      # 300 K for pure methane & 190 K when running 100% H2

mdot_oxidizer_tot = 0.8   # kg/s air from recuperator + steam
frac_main = 0.34
frac_pilot = 0.06 
frac_DH = 0.60           # dilution holes

Pth = 330                 # thermal power (LHV basis) [kW]
factor_fuel = 0.8575      # fraction of fuel sent to the main (premixed) injector

# FUEL COMPOSITION (volume basis)
FUEL = {'CH4': 0.0, 'C2H6': 0.0, 'C3H8': 0.0, 'CO2': 0.0, 'N2': 0.0, 'H2': 1.0}
# Natural gas example:
# FUEL = {'CH4': 0.827, 'C2H6': 0.0318, 'C3H8': 0.0054, 'CO2': 0.0114, 'N2': 0.1244, 'H2': 0.0}

# DILUTION
OMEGA = 0.1         # steam mass fraction of the oxidizer (e.g. 0.05/mdot_oxidizer_tot)
YCO2_air = 0.0       # CO2 mass fraction in the (dry) air

####################################################################################################################
### SIMULATION PARAMETERS ###
####################################################################################################################
#MECH = 'gri30.yaml'        # 'gri30.yaml' for CH4/NG ; H2 schemes (ucsd, burke...) only for 100% H2
# Mechanisms shipped with the Spellbook live in <repo>/schemes ; any Cantera data file name also works.
MECH = str(Path(__file__).resolve().parents[2] / 'schemes' / 'ucsd.yaml')

#print(ct.list_data_files()) to check the available kinetic schemes
# ucsd ; burke ; H2_pNOX_15_94_TC (Capurso) ; mei2021 ; glarborg ; otomo ; gotama ; stagni ; creck_H2 ; 
# chem_LMR-R (CRECK NH3) ;

# Species with a value > 0 in the inputs (FUEL, YCO2_air) but absent from the mechanism:
#   'error' -> stop with a clear message (safe default)
#   'drop'  -> ignore them with a WARNING (composition renormalised by Cantera)
# Species set to 0 in the inputs are ALWAYS ignored, so the inputs never need editing
# for a mechanism that lacks CH4, C2H6, C3H8, CO2, ... as long as their value is 0.
MISSING_SPECIES = 'error'

TRANSPORT = 'Multi'          # 'Mix' or 'Multi' ; Mix better for CH4 and Multi for H2
SORET = True

# 1D flame
FLAME_WIDTH = 0.05         # m
LOGLEVEL = 1

# 0D time integration
DT_RECORD = 5e-4           # s, sampling of the transient
T_END = 0.15               # s, per outer iteration (>> residence times of a few ms)
N_OUTER = 3                # outer iterations to update wall U with converged states

# Pressure controllers: mdot_out = mdot_primary + K_PC*(P_up - P_down)
K_PC = 1e-4                # kg/s/Pa -> a few hundred Pa of pressure drop per stage

# Heat transfer switches
HT_LINER = True            # hot main zone (r1)  -> main air in the liner annulus
HT_PILOT = True            # hot pilot zone (rp) -> premixed mixture in the swirler

# Main zone = flame PSR + burnout PFR (N_BURNOUT CSTRs in series).
# A single PSR (N_BURNOUT = 0, as in mkIV) mixes fresh gas instantly with
# burnt gas: its CO stays far above equilibrium and is then frozen by the
# dilution air -> exhaust CO over-predicted by ~2 orders of magnitude.
MAIN_PSR_FRAC = 0.5        # fraction of cc_v_main given to the flame PSR
N_BURNOUT = 10             # 0 -> single PSR (mkIV behaviour)

# Dilution zone discretisation (2 = mkIV r2 + Exit ; 10-20 -> ~PFR)
N_DIL = 2

SHOW_PLOTS = True
SAVE_PLOTS = False
SAVE_PNG = False           # also write PNG copies of the saved figures

# Optional overrides without editing this file (used by the Spellbook app):
#   T100_OVERRIDES='{"FUEL": {"CH4": 1.0}, "OMEGA": 0.0, "MECH": "gri30.yaml"}' python t100_4dx_mkV.py
import os as _os, json as _json
if _os.environ.get('T100_OVERRIDES'):
    _ov = _json.loads(_os.environ['T100_OVERRIDES'])
    if 'FUEL' in _ov:
        _ov['FUEL'] = {**{k: 0.0 for k in FUEL}, **_ov['FUEL']}
    if 'MECH' in _ov and _ov['MECH'].endswith('.yaml') and '/' not in _ov['MECH'] \
            and (Path(__file__).resolve().parents[2] / 'schemes' / _ov['MECH']).exists():
        _ov['MECH'] = str(Path(__file__).resolve().parents[2] / 'schemes' / _ov['MECH'])
    globals().update(_ov)
    print('Overrides:', ', '.join(_ov))

# CSTR volumes [m3] (from LES)
cc_v_pilot = 0.000134003
cc_v_premix = 0.00034119
cc_v_main = 0.00250008
cc_v_DH_total = 0.000852068

# Geometry - liner / annulus (main zone)
k_wall = 20.0              # W/m/K stainless steel ~800 K
r_in_liner = 0.0675
r_out_liner = 0.07
R_annulus = 0.08
L_liner = 0.17
# Geometry - pilot tube / swirler annulus
r_in_pilot = 0.025
r_out_pilot = 0.0285
R_swirler = 0.035
L_pilot = 0.03
# Geometry - premix channel (stability criterion)
r_in_premix = 0.0287
e_premix = 0.03955-r_in_premix 


####################################################################################################################
### CANTERA COMPATIBILITY HELPERS ###
####################################################################################################################
_TRANSPORT_NAMES = {'Mix': 'mixture-averaged', 'Multi': 'multicomponent'}


def _resolve_mech(name):
    """Return a mechanism file name loadable by the installed Cantera."""
    base = name.rsplit('.', 1)[0]
    for cand in (name, base + '.yaml', base + '.xml', base + '.cti'):
        try:
            ct.Solution(cand)
            return cand
        except Exception:
            continue
    raise FileNotFoundError('Cannot load mechanism {}'.format(name))


MECH_FILE = _resolve_mech(MECH)

_sp_mech = ct.Solution(MECH_FILE).species_names
_unavail = [s for s in ('CO', 'NO', 'NO2') if s not in _sp_mech]
_ignored = [k for k, v in FUEL.items() if v == 0 and k not in _sp_mech]
print('Mechanism {}: {} species'.format(MECH_FILE, len(_sp_mech)))
if _ignored:
    print('  inputs set to 0 and absent from the mechanism (ignored): ' + ', '.join(_ignored))
if _unavail:
    print('  NOTE: {} absent from the mechanism -> related outputs reported as nan '
          '(not computed)'.format(', '.join(_unavail)))


def new_gas(transport=False):
    if transport:
        for tm in (_TRANSPORT_NAMES.get(TRANSPORT, TRANSPORT), TRANSPORT):
            try:
                return ct.Solution(MECH_FILE, transport_model=tm)
            except Exception:
                continue
    return ct.Solution(MECH_FILE)


def phase(r):
    return r.phase if hasattr(r, 'phase') else r.thermo


def snapshot(r_or_gas, transport=True):
    """Independent copy of a reactor / Solution state."""
    src = phase(r_or_gas) if isinstance(r_or_gas, ct.ReactorBase) else r_or_gas
    g = new_gas(transport)
    g.TPY = src.T, src.P, src.Y
    return g


def pressure_controller(up, down, primary, K):
    try:
        return ct.PressureController(up, down, primary=primary, K=K)
    except TypeError:
        return ct.PressureController(up, down, master=primary, K=K)


def set_flame_transport(f, model):
    for tm in (_TRANSPORT_NAMES.get(model, model), model):
        try:
            f.transport_model = tm
            return
        except Exception:
            continue


def flame_velocity(f):
    return f.velocity if hasattr(f, 'velocity') else f.u


def flame_grid(f):
    return f.grid if hasattr(f, 'grid') else f.flame.grid


def flame_omega_c_max(f, species=('CO2', 'H2O', 'CO')):
    """Max over the 1D flame of  sum_k |omega_k|  for k in `species` [kg/m3/s].

    omega_k = net molar production rate [kmol/m3/s] * molar mass [kg/kmol]
    (same quantity as abs(wH2O)+abs(wCO2)+abs(wCO) post-processed from a dump file).
    Species absent from the mechanism are skipped (returned in `used`).
    Returns (omega_c_max, used_species, z_at_max [m])."""
    g = f.gas
    used = [s for s in species if s in g.species_names]
    idx = [g.species_index(s) for s in used]
    MW = np.asarray(g.molecular_weights)[idx]
    try:
        wdot = np.asarray(f.net_production_rates)[idx, :]          # (n_species_used, n_points)
    except Exception:                                               # fallback: point by point
        cols = []
        for i in range(len(flame_grid(f))):
            f.set_gas_state(i)
            cols.append(np.asarray(g.net_production_rates)[idx])
        wdot = np.array(cols).T
    w_sum = np.abs(wdot * MW[:, None]).sum(axis=0)
    i_max = int(np.argmax(w_sum))
    return w_sum[i_max], used, flame_grid(f)[i_max]


def comp_dict(d, gas, label='composition'):
    """{species: value} restricted to species that exist in the mechanism.

    - entries equal to 0 are ignored (mechanism may not contain them)
    - an entry > 0 absent from the mechanism raises an error (MISSING_SPECIES='error')
      or is dropped with a warning (MISSING_SPECIES='drop')."""
    names = set(gas.species_names)
    out = {k: v for k, v in d.items() if v > 0 and k in names}
    missing = {k: v for k, v in d.items() if v > 0 and k not in names}
    if missing:
        msg = '{}: species {} (value > 0) not in mechanism {}'.format(
            label, ', '.join('{}={}'.format(k, v) for k, v in missing.items()), MECH_FILE)
        if MISSING_SPECIES != 'drop':
            raise ValueError(msg + "\n  -> set them to 0 in the inputs, choose another "
                                   "mechanism, or use MISSING_SPECIES = 'drop'")
        print('WARNING ' + msg + ' -> DROPPED, the rest is renormalised')
    if not out:
        raise ValueError('{}: no species of the input is present in mechanism {}'.format(
            label, MECH_FILE))
    return out


def comp_string(d, gas, label='fuel'):
    """'A:x, B:y' string keeping only the non-zero species present in the mechanism."""
    return ', '.join('{}:{}'.format(k, v) for k, v in comp_dict(d, gas, label).items())


####################################################################################################################
### THERMOCHEMISTRY HELPERS ###
####################################################################################################################
def o2_demand_per_kg(gas):
    """kmol O2 needed per kg of mixture for complete oxidation
    (negative = O2 available). Elemental balance: C + H/4 - O/2."""
    nC = nH = nO = 0.0
    for k, name in enumerate(gas.species_names):
        x = gas.X[k]
        if x == 0:
            continue
        nC += x * gas.n_atoms(name, 'C') if 'C' in gas.element_names else 0.0
        nH += x * gas.n_atoms(name, 'H')
        nO += x * gas.n_atoms(name, 'O')
    return (nC + nH / 4.0 - nO / 2.0) / gas.mean_molecular_weight


def equivalence_ratio(m_fuel, fuel_gas, m_ox, ox_gas):
    return (m_fuel * o2_demand_per_kg(fuel_gas)) / (-m_ox * o2_demand_per_kg(ox_gas))


def lower_heating_value(fuel_gas):
    """LHV [kJ/kg of fuel mixture] from Cantera (products H2O vapour, 298 K)."""
    g = new_gas()
    lhv = 0.0
    for k, name in enumerate(fuel_gas.species_names):
        Yk = fuel_gas.Y[k]
        if Yk <= 0 or name in ('CO2', 'N2', 'H2O', 'AR', 'Ar'):
            continue
        g.set_equivalence_ratio(1.0, '{}:1'.format(name), 'O2:1')
        h_r = g.enthalpy_mass
        Y_f = g[name].Y[0]
        nC = g.n_atoms(name, 'C') if 'C' in g.element_names else 0
        nH = g.n_atoms(name, 'H')
        prod = {}
        if nC:
            prod['CO2'] = nC
        if nH:
            prod['H2O'] = nH / 2.0
        # keep the same mass: products per mole of fuel
        g.TPX = 298.15, ct.one_atm, prod
        # mass-weighted enthalpy of products (same total mass as reactants)
        h_p = g.enthalpy_mass
        lhv += Yk * (h_r - h_p) / Y_f
    return lhv / 1e3


def mix_streams(streams, P):
    """Adiabatic mixing of [(mdot, gas), ...] -> new Solution."""
    mtot = sum(m for m, _ in streams)
    Y = sum(m * g.Y for m, g in streams) / mtot
    h = sum(m * g.enthalpy_mass for m, g in streams) / mtot
    out = new_gas(True)
    out.HPY = h, P, Y
    return out


def equilibrate_copy(gas):
    g = snapshot(gas)
    g.equilibrate('HP')
    return g


def emissions(gas, O2_ref=15.0):
    """Emission indicators wet, dry and dry corrected to O2_ref % O2."""
    names = gas.species_names
    X = lambda s: gas[s].X[0] if s in names else 0.0        # absent -> 0 (H2O, O2, CO2, UHC)
    Xn = lambda s: gas[s].X[0] if s in names else np.nan    # absent -> nan (not computed)
    xh2o = X('H2O')
    dry = 1.0 / (1.0 - xh2o)
    o2_dry = X('O2') * dry * 100
    corr = (20.95 - O2_ref) / max(20.95 - o2_dry, 1e-6)
    # CO / NO / NOx are reported as nan if the mechanism has no such species
    # (e.g. H2-only scheme without nitrogen chemistry): nan means "not computed", not "zero".
    xco = Xn('CO')
    xno = Xn('NO')
    nox_parts = [gas[s].X[0] for s in ('NO', 'NO2') if s in names]
    nox = sum(nox_parts) if nox_parts else np.nan
    uhc = X('CH4') + X('C2H6') + X('C3H8')
    out = dict(T=gas.T,
               H2O=xh2o * 100, O2=X('O2') * 100, O2_dry=o2_dry,
               CO2=X('CO2') * 100, CO2_dry=X('CO2') * dry * 100,
               CO=xco * 1e6, NOx=nox * 1e6, NO=xno * 1e6, UHC=uhc * 1e6,
               CO_dry=xco * dry * 1e6, NOx_dry=nox * dry * 1e6,
               CO_15=xco * dry * corr * 1e6, NOx_15=nox * dry * corr * 1e6,
               UHC_15=uhc * dry * corr * 1e6,
               YCO2=gas['CO2'].Y[0] * 100 if 'CO2' in gas.species_names else 0.0,
               YCO=gas['CO'].Y[0] * 1e6 if 'CO' in gas.species_names else 0.0)
    return out


####################################################################################################################
### HEAT TRANSFER CORRELATIONS ###
####################################################################################################################
def nu_dittus_boelter(Re, Pr, heating=False):
    return 0.023 * Re ** 0.8 * Pr ** (0.4 if heating else 0.3)


def nu_gnielinski(Re, Pr):
    """Turbulent pipe/annulus flow, 3e3 < Re < 5e6 (laminar floor 4.36)."""
    if Re < 2300:
        return 4.36
    f = (0.790 * np.log(Re) - 1.64) ** -2
    Nu = (f / 8) * (Re - 1000) * Pr / (1 + 12.7 * np.sqrt(f / 8) * (Pr ** (2 / 3) - 1))
    return max(Nu, 4.36)


def wall_U(hot, mdot_hot, r_in, cold, mdot_cold, r_out, R_ann, L, k=k_wall):
    """Overall U [W/m2/K] referred to the inner area 2.pi.r_in.L of a
    cylindrical wall: hot gas inside (tube, D = 2 r_in), cold gas in the
    annulus (Dh = 2 (R_ann - r_out))."""
    D = 2 * r_in
    Re_h = 4 * mdot_hot / (np.pi * D * hot.viscosity)
    Pr_h = hot.viscosity * hot.cp_mass / hot.thermal_conductivity
    h_hot = nu_dittus_boelter(Re_h, Pr_h, heating=False) * hot.thermal_conductivity / D

    Dh = 2 * (R_ann - r_out)
    A_ann = np.pi * (R_ann ** 2 - r_out ** 2)
    Re_c = mdot_cold * Dh / (A_ann * cold.viscosity)
    Pr_c = cold.viscosity * cold.cp_mass / cold.thermal_conductivity
    h_cold = nu_gnielinski(Re_c, Pr_c) * cold.thermal_conductivity / Dh

    A_in = 2 * np.pi * r_in * L
    A_out = 2 * np.pi * r_out * L
    R_tot = 1 / (h_hot * A_in) + np.log(r_out / r_in) / (2 * np.pi * k * L) + 1 / (h_cold * A_out)
    UA = 1 / R_tot
    return UA / A_in, A_in, dict(Re_hot=Re_h, h_hot=h_hot, Re_cold=Re_c, h_cold=h_cold, UA=UA)


####################################################################################################################
### OPERATING CONDITIONS ###
####################################################################################################################
mdot_air = (1 - OMEGA) * mdot_oxidizer_tot
mdot_steam = OMEGA * mdot_oxidizer_tot

assert abs(frac_main + frac_pilot + frac_DH - 1) < 1e-9, 'Air split must sum to 1'
mdot_air_main = frac_main * mdot_oxidizer_tot
mdot_air_pilot = frac_pilot * mdot_oxidizer_tot
mdot_air_DH = frac_DH * mdot_oxidizer_tot
mdot_air_flame = mdot_air_main + mdot_air_pilot

# Streams
air = new_gas(True)
air.TPY = Tin_air, p, comp_dict({'O2': 0.233 * (1 - YCO2_air), 'N2': 0.767 * (1 - YCO2_air),
                                 'CO2': YCO2_air}, air, 'air')
steam = new_gas(True)
steam.TPX = Tin_steam, p, 'H2O:1'
fuel = new_gas(True)
fuel.TPX = Tin_fuel, p, comp_string(FUEL, fuel)

streams_ox = [(mdot_air, air)] + ([(mdot_steam, steam)] if mdot_steam > 0 else [])
oxidizer = mix_streams(streams_ox, p)          # adiabatic air + steam mixture
Tox = oxidizer.T

XH2 = FUEL.get('H2', 0.0) / sum(FUEL.values())
XCH4 = FUEL.get('CH4', 0.0) / sum(FUEL.values())
XCO2_ox = oxidizer['CO2'].X[0] if 'CO2' in oxidizer.species_names else 0.0

LHV = lower_heating_value(fuel)                # kJ/kg
mdot_fuel_tot = Pth / LHV
mdot_fuel_main = factor_fuel * mdot_fuel_tot
mdot_fuel_pilot = (1 - factor_fuel) * mdot_fuel_tot

PHI_tot = equivalence_ratio(mdot_fuel_tot, fuel, mdot_oxidizer_tot, oxidizer)
PHI_main = equivalence_ratio(mdot_fuel_main, fuel, mdot_air_main, oxidizer)
PHI_pilot = equivalence_ratio(mdot_fuel_pilot, fuel, mdot_air_pilot, oxidizer)
PHI_flame = equivalence_ratio(mdot_fuel_tot, fuel, mdot_air_flame, oxidizer)

print('')
print('=' * 70)
print('OPERATING POINT  ({}, Cantera {})'.format(MECH_FILE, ct.__version__))
print('=' * 70)
print('LHV fuel              = {:8.1f} kJ/kg'.format(LHV))
print('mdot fuel tot / main / pilot = {:.3f} / {:.3f} / {:.3f} g/s'.format(
    mdot_fuel_tot * 1e3, mdot_fuel_main * 1e3, mdot_fuel_pilot * 1e3))
print('T oxidizer (air+steam) = {:.1f} K'.format(Tox))
print('PHI tot / flame / main / pilot = {:.3f} / {:.3f} / {:.3f} / {:.3f}'.format(
    PHI_tot, PHI_flame, PHI_main, PHI_pilot))
if XH2 > 0.4 and 'gri30' in MECH_FILE:
    print('WARNING: GRI-3.0 is not validated for high-H2 blends - consider a H2 scheme.')


####################################################################################################################
### CHEMICAL REACTOR NETWORK ###
####################################################################################################################
# Estimates of the steady states, used to initialise the reactors
# (consistent density at p -> no artificial pressure transient, and the
#  combustion reactors start on the burning branch).
g_ann0 = snapshot(oxidizer)
g_mix0 = mix_streams([(mdot_air_main, oxidizer), (mdot_fuel_main, fuel)], p)
g_pil0 = equilibrate_copy(mix_streams([(mdot_air_pilot, oxidizer), (mdot_fuel_pilot, fuel)], p))
g_r10 = equilibrate_copy(mix_streams([(mdot_air_flame, oxidizer), (mdot_fuel_tot, fuel)], p))
g_glob = mix_streams([(mdot_oxidizer_tot, oxidizer), (mdot_fuel_tot, fuel)], p)
g_eq_glob = equilibrate_copy(g_glob)
T_ad_main_eq = equilibrate_copy(g_mix0).T

# Reservoirs
ox_res = ct.Reservoir(snapshot(oxidizer, False))
fuel_res = ct.Reservoir(snapshot(fuel, False))
g_exh = snapshot(g_eq_glob, False)
exhaust = ct.Reservoir(g_exh)

# Reactors
V_ann = np.pi * (R_annulus ** 2 - r_out_liner ** 2) * L_liner
r_ann = ct.IdealGasReactor(snapshot(g_ann0), volume=V_ann, name='annulus')
r_ann.chemistry_enabled = False                 # air only, no chemistry

rm = ct.IdealGasReactor(snapshot(g_mix0), volume=cc_v_premix, name='premix')
rm.chemistry_enabled = False                    # mixing only, energy ON

rp = ct.IdealGasReactor(snapshot(g_pil0), volume=cc_v_pilot, name='pilot')
psr_frac = MAIN_PSR_FRAC if N_BURNOUT > 0 else 1.0
r1 = ct.IdealGasReactor(snapshot(g_r10), volume=cc_v_main * psr_frac, name='main')
rb = [ct.IdealGasReactor(snapshot(g_r10), volume=cc_v_main * (1 - psr_frac) / N_BURNOUT, name='burn{}'.format(i + 1))
      for i in range(N_BURNOUT)]
main_zone = [r1] + rb
dil = [ct.IdealGasReactor(snapshot(g_eq_glob), volume=cc_v_DH_total / N_DIL, name='dil{}'.format(i + 1))
       for i in range(N_DIL)]

# Flow devices: imposed flows = MFC, outlets = PressureControllers
mfc_main_air = ct.MassFlowController(ox_res, r_ann, mdot=mdot_air_main)
mfc_pilot_air = ct.MassFlowController(ox_res, rp, mdot=mdot_air_pilot)
mfc_DH_air = ct.MassFlowController(ox_res, dil[0], mdot=mdot_air_DH)
mfc_main_fuel = ct.MassFlowController(fuel_res, rm, mdot=mdot_fuel_main)
mfc_pilot_fuel = ct.MassFlowController(fuel_res, rp, mdot=mdot_fuel_pilot)

pc_ann = pressure_controller(r_ann, rm, mfc_main_air, K_PC)
pc_rm = pressure_controller(rm, r1, pc_ann, K_PC)
pc_rp = pressure_controller(rp, r1, mfc_pilot_air, K_PC)
pc_main = []
for i, r in enumerate(main_zone):
    down = main_zone[i + 1] if i + 1 < len(main_zone) else dil[0]
    prim = pc_rm if i == 0 else pc_main[-1]
    pc_main.append(pressure_controller(r, down, prim, K_PC))
pc_r1 = pc_main[0]
pc_dil = []
for i in range(N_DIL):
    down = dil[i + 1] if i + 1 < N_DIL else exhaust
    prim = mfc_DH_air if i == 0 else pc_dil[-1]
    pc_dil.append(pressure_controller(dil[i], down, prim, K_PC))

# Walls (energy-conserving heat exchange inside the network)
U_liner, A_liner, ht_liner = wall_U(g_r10, mdot_air_flame + mdot_fuel_tot, r_in_liner,
                                    g_ann0, mdot_air_main, r_out_liner, R_annulus, L_liner)
U_pilot, A_pilot, ht_pilot = wall_U(g_pil0, mdot_air_pilot + mdot_fuel_pilot, r_in_pilot,
                                    g_mix0, mdot_air_main + mdot_fuel_main, r_out_pilot, R_swirler, L_pilot)
# liner area shared between the main-zone reactors in proportion to their volume
w_liner = [ct.Wall(r, r_ann, A=A_liner * r.volume / cc_v_main, U=U_liner if HT_LINER else 0.0)
           for r in main_zone]
w_pilot = ct.Wall(rp, rm, A=A_pilot, U=U_pilot if HT_PILOT else 0.0)

reactors = [r_ann, rm, rp] + main_zone + dil
sim = ct.ReactorNet(reactors)
sim.rtol, sim.atol = 1e-9, 1e-15

labels = (['Annulus', 'Premix', 'Pilot', 'Main'] + ['Burn{}'.format(i + 1) for i in range(N_BURNOUT)]
          + ['Dil{}'.format(i + 1) for i in range(N_DIL)])
history = {lab: ct.SolutionArray(new_gas(), extra=['t']) for lab in labels}


def advance(t_span):
    t0 = sim.time
    n = int(round(t_span / DT_RECORD))
    for i in range(1, n + 1):
        sim.advance(t0 + i * DT_RECORD)
        for lab, r in zip(labels, reactors):
            history[lab].append(phase(r).state, t=sim.time * 1e3)


print('')
print('CRN integration ...')
for it in range(N_OUTER):
    advance(T_END)
    # update wall U from the converged states
    U_liner, _, ht_liner = wall_U(snapshot(r1), pc_r1.mass_flow_rate, r_in_liner,
                                  snapshot(r_ann), mdot_air_main, r_out_liner, R_annulus, L_liner)
    U_pilot, _, ht_pilot = wall_U(snapshot(rp), pc_rp.mass_flow_rate, r_in_pilot,
                                  snapshot(rm), pc_rm.mass_flow_rate, r_out_pilot, R_swirler, L_pilot)
    dU = 0.0
    if HT_LINER:
        dU = max(dU, abs(U_liner - w_liner[0].heat_transfer_coeff) / U_liner)
        for w in w_liner:
            w.heat_transfer_coeff = U_liner
    if HT_PILOT:
        dU = max(dU, abs(U_pilot - w_pilot.heat_transfer_coeff) / U_pilot)
        w_pilot.heat_transfer_coeff = U_pilot
    sim.reinitialize()
    print('  outer it {}: T_main = {:.1f} K, T_exit = {:.1f} K, max dU/U = {:.2e}'.format(
        it + 1, r1.T, dil[-1].T, dU))
    if dU < 1e-3 and it > 0:
        break

# Steady-state check on the last recorded points
n_chk = max(2, int(0.01 / DT_RECORD))
for lab in labels:
    T_hist = history[lab].T
    drift = abs(T_hist[-1] - T_hist[-n_chk]) / T_hist[-1]
    if drift > 1e-4:
        print('WARNING: {} not converged (dT/T over last 10 ms = {:.1e})'.format(lab, drift))

# Frozen copies of the converged states
S = {lab: snapshot(r) for lab, r in zip(labels, reactors)}
gas_ann, gas_mix, gas_pil, gas_main, gas_exit = S['Annulus'], S['Premix'], S['Pilot'], S['Main'], S[labels[-1]]
gas_main_out = snapshot(main_zone[-1])          # end of primary zone (before dilution)


def wall_q(w):
    return w.heat_rate if hasattr(w, 'heat_rate') else w.qdot(sim.time)


Q_liner = sum(wall_q(w) for w in w_liner)
Q_pilot = wall_q(w_pilot)


####################################################################################################################
### CRN DIAGNOSTICS ###
####################################################################################################################
out_devices = {'Annulus': pc_ann, 'Premix': pc_rm, 'Pilot': pc_rp, 'Main': pc_r1}
out_devices.update({'Burn{}'.format(i + 1): pc for i, pc in enumerate(pc_main[1:])})
out_devices.update({'Dil{}'.format(i + 1): pc for i, pc in enumerate(pc_dil)})

print('')
print('=' * 70)
print('CRN - STEADY STATE')
print('=' * 70)
print('{:<9}{:>9}{:>10}{:>10}{:>10}{:>10}{:>11}'.format(
    'Reactor', 'T [K]', 'p [bar]', 'mdot g/s', 'tau [ms]', 'CO ppm', 'NOx ppm'))
for lab, r in zip(labels, reactors):
    mo = out_devices[lab].mass_flow_rate
    tau = r.mass / mo * 1e3
    e = emissions(S[lab])
    print('{:<9}{:9.1f}{:10.4f}{:10.2f}{:10.3f}{:10.1f}{:11.2f}'.format(
        lab, r.T, phase(r).P / 1e5, mo * 1e3, tau, e['CO'], e['NOx']))

# Mass & energy balances (overall system is adiabatic: walls are internal)
m_in = mdot_oxidizer_tot + mdot_fuel_tot
m_out = pc_dil[-1].mass_flow_rate
H_in = mdot_oxidizer_tot * oxidizer.enthalpy_mass + mdot_fuel_tot * fuel.enthalpy_mass
H_out = m_out * gas_exit.enthalpy_mass
print('')
print('Mass balance  : in {:.4f} kg/s, out {:.4f} kg/s  (err {:.1e})'.format(m_in, m_out, (m_out - m_in) / m_in))
print('Energy balance: (H_out - H_in)/Pth = {:.2e}'.format((H_out - H_in) / (Pth * 1e3)))
print('Wall heat flux: liner -> annulus air = {:.2f} kW (U = {:.1f} W/m2K) | '
      'pilot -> swirler = {:.3f} kW (U = {:.1f} W/m2K)'.format(
          Q_liner / 1e3, w_liner[0].heat_transfer_coeff, Q_pilot / 1e3, w_pilot.heat_transfer_coeff))
print('Exit T vs global HP-equilibrium T : {:.1f} K vs {:.1f} K'.format(gas_exit.T, g_eq_glob.T))
print('Adiabatic equilibrium T, main premix (no preheat): {:.1f} K'.format(T_ad_main_eq))


####################################################################################################################
### MIXING / PREHEAT DIAGNOSTICS ###
####################################################################################################################
Tmix_nopreheat = g_mix0.T
T_ox_postDH = gas_ann.T
T_mix_swirler = gas_mix.T
print('')
print('HEAT EXCHANGE DIAGNOSTICS')
print('T_ox (air in)                   = {:.2f} K'.format(Tox))
print('T_ox after liner annulus        = {:.2f} K'.format(T_ox_postDH))
print('T mix air+fuel without preheat  = {:.2f} K'.format(Tmix_nopreheat))
print('T premix fed to 1D flame        = {:.2f} K'.format(T_mix_swirler))
print('Liner: Re_hot={:.0f} h_hot={:.0f} | Re_cold={:.0f} h_cold={:.0f} W/m2K'.format(
    ht_liner['Re_hot'], ht_liner['h_hot'], ht_liner['Re_cold'], ht_liner['h_cold']))
print('Pilot: Re_hot={:.0f} h_hot={:.0f} | Re_cold={:.0f} h_cold={:.0f} W/m2K'.format(
    ht_pilot['Re_hot'], ht_pilot['h_hot'], ht_pilot['Re_cold'], ht_pilot['h_cold']))

# Actual equivalence ratio in the premix reactor (from its composition)
phi_premix_actual = equivalence_ratio(mdot_fuel_main, fuel, mdot_air_main, oxidizer)


####################################################################################################################
### 1D FLAME - MAIN (premixed) ###
####################################################################################################################
# NB: FreeFlame overwrites the state of the Solution it is given (after
# solve() it holds a burnt state) -> keep a separate frozen unburnt copy.
unburnt = snapshot(gas_mix)                     # state of the premix reactor
T_ad_eq = equilibrate_copy(unburnt).T
f = ct.FreeFlame(snapshot(unburnt), width=FLAME_WIDTH)
f.set_refine_criteria(ratio=3, slope=0.06, curve=0.12)
set_flame_transport(f, TRANSPORT)
f.soret_enabled = SORET
f.solve(loglevel=LOGLEVEL, auto=True)

z = flame_grid(f)
u = flame_velocity(f)
Sl0 = u[0]
Tf = f.T
grad = np.diff(Tf) / np.diff(z)
thickness = (Tf.max() - Tf.min()) / grad.max()
i_front = np.argmax(grad)
_trapz = getattr(np, 'trapezoid', None) or np.trapz
t_postflame = _trapz(1.0 / u[i_front:], z[i_front:])   # s, residence time downstream of the front

burnt = new_gas(True)
burnt.TPX = Tf[-1], f.P, f.X[:, -1]
e_sl = emissions(burnt)
T_ad_1D = Tf[-1]

print('')
print('=' * 70)
print('1D FREE FLAME (unburnt = premix reactor)')
print('=' * 70)
print('T_u = {:.1f} K, phi = {:.3f}'.format(unburnt.T, phi_premix_actual))
print('Laminar flame speed S_L0     = {:.5f} m/s'.format(Sl0))
print('Thermal flame thickness      = {:.1f} micron'.format(thickness * 1e6))
print('T burnt (end of domain)      = {:.1f} K  (HP equilibrium: {:.1f} K)'.format(T_ad_1D, T_ad_eq))
print('Post-flame residence time    = {:.2f} ms in the {:.0f} mm domain'.format(t_postflame * 1e3, FLAME_WIDTH * 1e3))
print('CO  = {:.1f} ppm, NOx = {:.2f} ppm (wet, end of domain)'.format(e_sl['CO'], e_sl['NOx']))
omega_c_max, _sp_wc, _z_wc = flame_omega_c_max(f)
print('omega_c,max = max(' + '+'.join('|w_{}|'.format(s) for s in _sp_wc) + ') = {:.4e} kg/m3/s '
      '(at z = {:.3f} mm)'.format(omega_c_max, _z_wc * 1e3))
print('NB: NOx/CO of the 1D flame depend on the domain length (post-flame time);')
print('    they are NOT exhaust emissions - use the CRN exit for that.')

# Unburnt transport properties
rho_umix = unburnt.density
cp_umix = unburnt.cp_mass
mu_umix = unburnt.viscosity
k_umix = unburnt.thermal_conductivity
Dth_umix = k_umix / (rho_umix * cp_umix)
Pr_u = mu_umix * cp_umix / k_umix
fuel_ref = 'H2' if XH2 >= 0.5 else 'CH4'
if fuel_ref not in unburnt.species_names:      # fall back on the dominant fuel species of the mechanism
    fuel_ref = max((k for k in FUEL if k in unburnt.species_names and FUEL[k] > 0),
                   key=lambda k: FUEL[k])
D_ref = unburnt.mix_diff_coeffs_mass[unburnt.species_index(fuel_ref)]
Le_fuel = Dth_umix / D_ref
print('Pr (fresh gases) = {:.4f}, Le_{} = {:.4f}'.format(Pr_u, fuel_ref, Le_fuel))

# Burnt-side properties from the main CRN zone (as in mkIV)
rho_b = gas_main.density
Dth_b = gas_main.thermal_conductivity / (rho_b * gas_main.cp_mass)


####################################################################################################################
### STABILITY CRITERION (Pappa number) ###
####################################################################################################################
A_premix = np.pi * ((r_in_premix + e_premix) ** 2 - r_in_premix ** 2)
V_main = (mdot_air_main + mdot_fuel_main) / (A_premix * rho_umix)   # unburnt flow in the premix channel
Pa_u = (V_main / e_premix) * (Dth_umix / Sl0 ** 2)
Pa_b = (V_main / e_premix) * (Dth_b / Sl0 ** 2)
print('')
print('Premix channel bulk velocity V = {:.2f} m/s'.format(V_main))
print('Pappa number Pa = (V/e).(D_th,u/S_L0^2) = {:.4f}  (unburnt D_th)'.format(Pa_u))
print('Pappa number Pa = (V/e).(D_th,b/S_L0^2) = {:.4f}  (burnt D_th, CRN main zone)'.format(Pa_b))


####################################################################################################################
### EMISSIONS REPORT ###
####################################################################################################################
e_p, e_m, e_mo, e_ex = emissions(gas_pil), emissions(gas_main), emissions(gas_main_out), emissions(gas_exit)
print('')
print('=' * 70)
print('EMISSIONS')
print('=' * 70)
fmt = '{:<22}' + '{:>12}' * 5
print(fmt.format('', 'Pilot', 'Main PSR', 'Main out', '1D flame', 'Exit'))
for key, name in [('T', 'T [K]'), ('O2', 'O2 wet [%]'), ('O2_dry', 'O2 dry [%]'), ('H2O', 'H2O [%]'),
                  ('CO2', 'CO2 wet [%]'), ('CO', 'CO wet [ppm]'), ('NOx', 'NOx wet [ppm]'),
                  ('UHC', 'UHC wet [ppm]'), ('CO_15', 'CO @15%O2 dry'), ('NOx_15', 'NOx @15%O2 dry')]:
    print('{:<22}'.format(name) + ''.join('{:12.2f}'.format(d[key]) for d in (e_p, e_m, e_mo, e_sl, e_ex)))

T_pilot, T_main, TIT = gas_pil.T, gas_main.T, gas_exit.T


####################################################################################################################
### FIGURES ###
####################################################################################################################
def save(fig, name):
    if SAVE_PLOTS:
        fig.savefig(name, bbox_inches='tight')
        if SAVE_PNG:
            fig.savefig(str(Path(name).with_suffix('.png')), bbox_inches='tight', dpi=130)


# --- CRN schematic -------------------------------------------------------------------------------------------------
def draw_crn_schematic(save_path='CRN_schematic.pdf'):
    boxes = {
        'ox_res': (0.0, 3.5, 'Oxidiser (air+steam)\n{:.0f} g/s\n{:.0f} K'.format(mdot_oxidizer_tot * 1e3, Tox), 'reservoir'),
        'fuel_res': (0.0, 0.2, 'Fuel\n{:.2f} g/s\n{:.0f} K'.format(mdot_fuel_tot * 1e3, Tin_fuel), 'reservoir'),
        'ann': (2.6, 3.5, 'Annulus\n(air main)\nT={:.0f} K'.format(gas_ann.T), 'mixer'),
        'rm': (5.2, 1.9, 'rm (premix)\nT={:.0f} K\nphi={:.2f}\n[-> 1D flame]'.format(gas_mix.T, PHI_main), 'reactor_flame'),
        'rp': (5.2, 0.2, 'rp (pilot)\nT={:.0f} K\nphi={:.2f}'.format(gas_pil.T, PHI_pilot), 'reactor'),
        'r1': (7.8, 1.0, 'r1 main PSR\nT={:.0f} K\n+ {} PFR cells\nT_out={:.0f} K'.format(
            gas_main.T, N_BURNOUT, gas_main_out.T), 'reactor'),
        'dil': (10.4, 1.0, 'Dilution\n{} CSTR\nT_out={:.0f} K'.format(N_DIL, gas_exit.T), 'reactor'),
        'exh': (13.0, 1.0, 'Exhaust\np={:.2f} bar'.format(p / 1e5), 'reservoir'),
    }
    arrows = [('ox_res', 'ann', '{:.0f} g/s'.format(mdot_air_main * 1e3)),
              ('ann', 'rm', ''),
              ('ox_res', 'rp', '{:.0f} g/s'.format(mdot_air_pilot * 1e3)),
              ('fuel_res', 'rm', '{:.2f} g/s'.format(mdot_fuel_main * 1e3)),
              ('fuel_res', 'rp', '{:.2f} g/s'.format(mdot_fuel_pilot * 1e3)),
              ('rm', 'r1', ''), ('rp', 'r1', ''), ('r1', 'dil', ''), ('dil', 'exh', '')]
    style = {'reservoir': (AP['gris_clair'], AP['ink'], '--'), 'reactor_flame': (AP['creme'], AP['orange'], '-'),
             'mixer': ('white', AP['vert'], ':'), 'reactor': ('white', AP['indigo'], '-')}
    fig, ax = plt.subplots(figsize=(16, 6.5))
    bw, bh = 1.9, 1.2
    C = {}
    for key, (x, y, lab, kind) in boxes.items():
        fc, ec, ls = style[kind]
        ax.add_patch(plt.Rectangle((x, y), bw, bh, fc=fc, ec=ec, lw=2.2, ls=ls, zorder=2))
        ax.text(x + bw / 2, y + bh / 2, lab, ha='center', va='center', fontsize=9, zorder=3)
        C[key] = (x, y)
    for s, d, lab in arrows:
        (xs, ys), (xd, yd) = C[s], C[d]
        start = (xs + bw, ys + bh / 2) if xd > xs else (xs + bw / 2, ys + (bh if yd > ys else 0))
        end = (xd, yd + bh / 2) if xd > xs else (xd + bw / 2, yd + (0 if yd > ys else bh))
        ax.annotate('', xy=end, xytext=start, zorder=1,
                    arrowprops=dict(arrowstyle='-|>', color=AP['ink'], lw=1.6, shrinkA=0, shrinkB=0))
        if lab:
            ax.text((start[0] + end[0]) / 2, (start[1] + end[1]) / 2 + 0.1, lab, ha='center', fontsize=8)
    # dilution air routed above the network
    ax.plot([0.95, 0.95, 11.35], [4.7, 4.9, 4.9], color=AP['ink'], lw=1.6, zorder=1)
    ax.annotate('', xy=(11.35, 2.2), xytext=(11.35, 4.9), zorder=1,
                arrowprops=dict(arrowstyle='-|>', color=AP['ink'], lw=1.6, shrinkA=0, shrinkB=0))
    ax.text(10.0, 4.97, '{:.0f} g/s (DH)'.format(mdot_air_DH * 1e3), fontsize=8)
    # walls (heat exchange)
    ax.plot([8.75, 8.75, 5.0], [2.2, 4.1, 4.1], color=AP['rose'], lw=1.3, ls='--', zorder=1)
    ax.annotate('', xy=(4.5, 4.1), xytext=(5.0, 4.1), zorder=1,
                arrowprops=dict(arrowstyle='-|>', color=AP['rose'], lw=1.3))
    ax.text(6.0, 4.2, 'Q liner = {:.2f} kW'.format(Q_liner / 1e3), color=AP['rose'], fontsize=8.5)
    ax.annotate('', xy=(6.15, 1.9), xytext=(6.15, 1.4), zorder=1,
                arrowprops=dict(arrowstyle='-|>', color=AP['rose'], lw=1.3, ls='--'))
    ax.text(6.25, 1.55, 'Q pilot = {:.2f} kW'.format(Q_pilot / 1e3), color=AP['rose'], fontsize=8.5)
    ax.text(0, 5.55, 'CRN T100 - {:.0f} g/s, {:.0f} kW, {:.0f}% H2'.format(mdot_oxidizer_tot * 1e3, Pth, XH2 * 100),
            fontsize=13, fontweight='bold')
    ax.text(0, 5.3, 'Orange box = state (composition + T) passed to the 1D flame; '
                    'pink arrows = wall heat transfer (ct.Wall)', fontsize=9, color=AP['orange'])
    ax.set_xlim(-0.3, 15.2)
    ax.set_ylim(-0.2, 5.8)
    ax.axis('off')
    save(fig, save_path)


draw_crn_schematic()

# --- Transients ----------------------------------------------------------------------------------------------------
fig, axs = plt.subplots(1, 2, figsize=(13, 4.5))
plot_labels = ['Annulus', 'Premix', 'Pilot', 'Main'] + labels[4:-N_DIL][-1:] + labels[-N_DIL:][-1:]
for lab in plot_labels:
    axs[0].plot(history[lab].t, history[lab].T, label=lab)
    axs[1].plot(history[lab].t, history[lab].P / 1e5, label=lab)
axs[0].set_ylabel('T [K]')
axs[1].set_ylabel('p [bar]')
for a in axs:
    a.set_xlabel('t [ms]')
    a.legend(loc='best', fontsize=8)
    pass  # no grid (DA rule: maximise signal/noise)
fig.tight_layout()
#save(fig, 'CRN_transients.pdf')

# --- 1D flame profiles ---------------------------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(8, 4.5))
ax.plot(z * 1e3, Tf, color=AP['ink'], label='T')
ax.set_xlabel('z [mm]')
ax.set_ylabel('T [K]')
ax2 = ax.twinx()
for _sp, _col in (('CO', AP['orange']), ('NO', AP['indigo'])):      # only species present in the mechanism
    if _sp in f.gas.species_names:
        ax2.semilogy(z * 1e3, np.maximum(f.X[f.gas.species_index(_sp)] * 1e6, 1e-3), _col,
                     label='{} [ppm]'.format(_sp))
ax2.set_ylim(1e-2, None)
ax2.set_ylabel('ppm (wet, log)')
fig.legend(loc='center right', fontsize=8)
ax.set_title('1D flame: S_L = {:.3f} m/s, T_u = {:.0f} K, phi = {:.2f}'.format(Sl0, unburnt.T, phi_premix_actual))
fig.tight_layout()
#save(fig, '1D_flame_profiles.pdf')

# --- Results figure (layout mkIV) ----------------------------------------------------------------------------------
mc_b = AP['indigo']
mc_r = AP['orange']
mc_g = AP['gris']
lw_shape, lw_arrow, lw_broad, lw_box, fs = 5, 2, 0.25, 2, 16


def box(x0, x1, y0, y1, color, lw=lw_box):
    plt.plot([x0, x1, x1, x0, x0], [y0, y0, y1, y1, y0], '-', lw=lw, color=color)


def lines(x, y0, dy, texts, color, size=fs):
    for i, t in enumerate(texts):
        plt.text(x, y0 - i * dy, t, color=color, fontsize=size)


fig = plt.figure(figsize=(25, 12.5))
plt.text(-0.1, 0.11, r'CRN T100:  {:.0f} g/s   {:.0f} kW   {:.0f}% H$_2$   $\Omega$={:.2f}   '
                     r'$X_{{CO_2,ox}}$={:.3f}'.format(mdot_oxidizer_tot * 1e3, Pth, XH2 * 100, OMEGA, XCO2_ox),
         fontsize=20)
plt.text(-0.1, 0.1, r'$T_{{air}}$={}K   $T_{{steam}}$={}K   $T_{{ox}}$={:.1f}K   $T_{{fuel}}$={}K   '
                    r'$T_{{premix}}$={:.1f}K'.format(Tin_air, Tin_steam, Tox, Tin_fuel, T_mix_swirler), fontsize=20)

# combustor frame
fx = [0.0, 0.0, 0.07, 0.07, 0.33, 0.36, 0.36]
fy = [0.0, 0.03, 0.03, 0.06, 0.06, 0.045, 0.0]
plt.plot(fx, fy, '-', lw=lw_shape, color='k')
plt.plot(fx, [-v for v in fy], '-', lw=lw_shape, color='k')
plt.plot([-0.01, 0.36], [0.08, 0.08], '-', lw=lw_shape, color='k')
plt.plot([-0.01, 0.36], [-0.08, -0.08], '-', lw=lw_shape, color='k')
plt.plot([-0.01, -0.01], [0.08, -0.08], '-', lw=lw_shape, color='k')

# fuel box
plt.arrow(-0.02, 0.005, 0.045, 0, length_includes_head=True, head_width=0.005, head_length=0.01, lw=lw_broad, color=mc_r)
plt.arrow(-0.02, 0.04, 0.17, 0, length_includes_head=True, head_width=0.005, head_length=0.01, lw=lw_broad, color=mc_r)
box(-0.12, -0.02, -0.05, 0.05, mc_r, lw_arrow)
lines(-0.115, 0.04, 0.009, [
    r'$P_{{th}}$ = {:.0f} kW'.format(Pth),
    r'$X_{{CH_4}}$ = {:.0f} %'.format(XCH4 * 100),
    r'$X_{{H_2}}$ = {:.0f} %'.format(XH2 * 100),
    r'$\dot m_{{f,tot}}$ = {:.2f} g/s'.format(mdot_fuel_tot * 1e3),
    r'main: {:.2f} % $\dot m_f$'.format(factor_fuel * 100),
    r'$\dot m_{{f,main}}$ = {:.2f} g/s'.format(mdot_fuel_main * 1e3),
    r'$\phi_{{main}}$ = {:.3f}'.format(PHI_main),
    r'pilot: {:.2f} % $\dot m_f$'.format((1 - factor_fuel) * 100),
    r'$\dot m_{{f,pilot}}$ = {:.2f} g/s'.format(mdot_fuel_pilot * 1e3),
    r'$\phi_{{pilot}}$ = {:.3f}'.format(PHI_pilot)], mc_r)

# air box
box(0.37, 0.475, 0.05, 0.12, mc_g, lw_arrow)
plt.arrow(0.3, 0.07, 0, -0.02, length_includes_head=True, head_width=0.005, head_length=0.005, lw=lw_broad, color=mc_g)
plt.arrow(0.05, 0.038, 0.1, 0, length_includes_head=True, head_width=0.005, head_length=0.01, lw=lw_broad, color=mc_g)
plt.plot([0.37, -0.005, -0.005], [0.07, 0.07, 0.02], '-', lw=lw_arrow, color=mc_g)
plt.plot([0.05, 0.05], [0.07, 0.038], '-', lw=lw_arrow, color=mc_g)
plt.arrow(-0.005, 0.02, 0.03, 0, length_includes_head=True, head_width=0.005, head_length=0.01, lw=lw_broad, color=mc_g)
lines(0.375, 0.11, 0.01, [
    r'$\dot m_{{ox,tot}}$ = {:.0f} g/s'.format(mdot_oxidizer_tot * 1e3),
    r'p = {:.1f} bar'.format(p / 1e5),
    r'$T_{{ox,in}}$ = {:.0f} K'.format(Tox),
    r'$\phi_{{tot}}$ = {:.4f}'.format(PHI_tot),
    r'$\Omega$ = {:.2f}'.format(OMEGA),
    r'$X_{{CO_2,ox}}$ = {:.2f} %'.format(XCO2_ox * 100)], mc_g)
plt.text(0.265, 0.072, r'{:.1f} % $\dot m_{{ox}}$'.format(frac_DH * 100), color=mc_g, fontsize=fs)
plt.text(0.265, 0.065, '{:.0f} g/s'.format(mdot_air_DH * 1e3), color=mc_g, fontsize=14)
plt.text(0.052, 0.072, r'{:.1f} % $\dot m_{{ox}}$'.format(frac_main * 100), color=mc_g, fontsize=fs)
plt.text(0.052, 0.065, '{:.0f} g/s'.format(mdot_air_main * 1e3), color=mc_g, fontsize=14)
plt.text(0.0, 0.06, r'{:.1f} % $\dot m_{{ox}}$'.format(frac_pilot * 100), color=mc_g, fontsize=fs)
plt.text(0.0, 0.0525, '{:.0f} g/s'.format(mdot_air_pilot * 1e3), color=mc_g, fontsize=14)

# pilot box
box(0.025, 0.12, -0.025, 0.025, mc_b)
lines(0.0275, 0.0165, 0.0095, [
    r'$T_{{pilot}}$ = {:.1f} K'.format(T_pilot),
    r'$X_{{CO}}$ = {:.0f} ppmv'.format(e_p['CO']),
    r'$X_{{CO_2}}$ = {:.2f} %'.format(e_p['CO2']),
    r'$X_{{NOx}}$ = {:.1f} ppmv'.format(e_p['NOx']),
    r'$X_{{UHC}}$ = {:.0f} ppmv'.format(e_p['UHC'])], mc_b, 15)

# main box (flame PSR / end of burnout zone)
box(0.15, 0.25, -0.05, 0.05, mc_b)
lines(0.155, 0.04, 0.01, [
    r'$T_{{PSR}}$ = {:.1f} K'.format(T_main),
    r'$T_{{out}}$ = {:.1f} K'.format(gas_main_out.T),
    r'$X_{{H_2O}}$ = {:.2f} %'.format(e_mo['H2O']),
    r'$X_{{O_2}}$ = {:.2f} %'.format(e_mo['O2']),
    r'$X_{{CO_2}}$ = {:.2f} %'.format(e_mo['CO2']),
    r'$X_{{CO,PSR}}$ = {:.0f} ppmv'.format(e_m['CO']),
    r'$X_{{CO,out}}$ = {:.0f} ppmv'.format(e_mo['CO']),
    r'$X_{{UHC,out}}$ = {:.1f} ppmv'.format(e_mo['UHC']),
    r'$X_{{NOx,out}}$ = {:.2f} ppmv'.format(e_mo['NOx'])], mc_b)

# 1D flame box
box(0.25, 0.35, -0.05, 0.03, mc_b)
plt.text(0.255, 0.035, '1D FLAME', color=mc_b, fontsize=fs)
lines(0.255, 0.02, 0.01, [
    r'$S_L^0$ = {:.4f} m/s'.format(Sl0),
    r'$T_{{b}}$ = {:.1f} K'.format(T_ad_1D),
    r'$T_{{u}}$ = {:.1f} K'.format(unburnt.T),
    r'$\delta_L$ = {:.0f} $\mu$m'.format(thickness * 1e6),
    r'$X_{{CO_2}}$ = {:.2f} %'.format(e_sl['CO2']),
    r'Pa = {:.3f}'.format(Pa_u),
    r'$X_{{NOx}}$ = {:.2f} ppmv'.format(e_sl['NOx'])], mc_b)

# exhaust box
box(0.37, 0.475, -0.07, 0.04, mc_b)
lines(0.375, 0.03, 0.01, [
    r'$T_{{out}}$ = {:.1f} K'.format(TIT),
    r'$X_{{UHC}}$ = {:.2f} ppmv'.format(e_ex['UHC']),
    r'$X_{{H_2O}}$ = {:.2f} %'.format(e_ex['H2O']),
    r'$X_{{O_2}}$ = {:.2f} %'.format(e_ex['O2']),
    r'$X_{{CO_2}}$ = {:.2f} %'.format(e_ex['CO2']),
    r'$X_{{CO}}$ = {:.1f} ppmv'.format(e_ex['CO']),
    r'$X_{{NOx}}$ = {:.2f} ppmv'.format(e_ex['NOx']),
    r'CO @15%O$_2$ = {:.1f} ppmvd'.format(e_ex['CO_15']),
    r'NOx @15%O$_2$ = {:.2f} ppmvd'.format(e_ex['NOx_15']),
    r'UHC @15%O$_2$ = {:.1f} ppmvd'.format(e_ex['UHC_15'])], mc_b)

plt.xticks([])
plt.yticks([])
save(fig, 'CRN_T100_{:.0f}gps_{}kW_{:.0f}XH2_Omega{:.0f}_{:.0f}XCO2.pdf'.format(
    mdot_oxidizer_tot * 1e3, Pth, XH2 * 100, OMEGA * 100, XCO2_ox * 100))

if SHOW_PLOTS:
    plt.show()
