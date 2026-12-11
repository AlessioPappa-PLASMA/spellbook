# =====================================================================================================
#  MTT_CRN  —  hybrid 0D CRN / 1D flame model of the MTT EnerTwin micro gas turbine combustor
#  Version  : 1.0 (Spellbook release 1.0, 12/2026)
#  Author   : Alessio Pappa — University of Mons (UMONS), Thermal Engineering & Combustion Unit
#  Licence  : MIT (see LICENSE at the root of the Spellbook repository)
#  Requires : Python >= 3.9, Cantera >= 2.6 (tested with 3.2), numpy, matplotlib
#  Usage    : edit the INPUTS block below, then  `python mtt_crn.py`
#             or, without editing:  MTT_OVERRIDES='{"EGR_RATE": 0.0}' python mtt_crn.py
#
#  If you use this tool, please cite:
#    F.Y. Farrokhi, A. Piscopo, A. Pappa, A. Parente, W. De Paepe, "Emissions and flame stability
#       assessment of hydrogen addition and air dilution in a micro gas turbine combustor using
#       zero-dimensional/one-dimensional modeling by chemical reactor network",
#       J. Eng. Gas Turbines Power 147(7) (2025) 071002. doi:10.1115/1.4066996
#    A. Pappa, F.F. Nicolosi, A. Verhaeghe, L. Bricteux, M. Renzi, W. De Paepe, "Performance and
#       emission assessment on a 3 kW micro gas turbine: comparison of RANS and LES predictions",
#       ASME Turbo Expo 2021, GT2021-59618. doi:10.1115/GT2021-59618
# =====================================================================================================
"""
MTT EnerTwin combustor (3.2 kWe recuperated micro gas turbine, swirl-stabilised flame,
fuel injected through ~10 holes at the swirler, two rows of dilution holes, EGR at full load).

Network (Spellbook design, see the book, chapter "In-house tools"):

  oxidiser = fresh air + EGR (recirculated flue gas, self-consistent outer loop)
        |
        +-- swirler air (FRAC_SWIRL) --+-- fuel (10-hole injector)
        |                              |
        |               PARTIAL PREMIXING: the swirler stream is split into N_PACKETS
        |               packets of equal oxidiser mass whose local phi follows a normal
        |               distribution (mean phi_sw, unmixedness S = sigma/mean).
        |               -> captures the near-stoichiometric pockets of a non-premixed
        |                  swirl flame (thermal NOx), which a single PSR cannot.
        |                              |
        |               FLAME PSRs (one per packet, in parallel), each fed with its packet
        |               + R_CRZ x its mass of hot gas from the central recirculation zone
        |                              |
        |               CRZ PSR (central recirculation zone, wall heat loss), fixed point
        |                              |
        |               BURNOUT PFR (rest of the primary zone)
        +-- dilution row 1 (FRAC_DH1) -> PFR
        +-- dilution row 2 (FRAC_DH2) -> PFR -> exit = TIT, emissions
                                       |
  1D FREE FLAME at the mean swirler mixture: S_L, delta_L, Le, omega_c,max (TFLES input),
  Pappa number Pa = (V/e)(D_th,u/S_L^2) of the swirler passage, and Pa/Pa_ref when the
  H2-free reference flame at the same operating point is requested.

Defaults = full-load point of Farrokhi et al. (JEGTP 2025, Table 2): fresh air 55.8 g/s,
total oxidiser 74.6 g/s with 25 % EGR, 2.8 bar, 976 K, natural gas 0.611 g/s at 476 K, 27 kW.
The LES of Pappa et al. (GT2021-59618) were done on an older injector; the current burner
distributes the fuel slightly upstream and downstream of the swirler (FUEL_UPSTREAM knob).
"""

import os
import json
import warnings
from pathlib import Path
from statistics import NormalDist
import numpy as np
import matplotlib.pyplot as plt
import cantera as ct

warnings.filterwarnings("ignore", category=DeprecationWarning)
ct.suppress_thermo_warnings()

AP = {'ink': 'black', 'indigo': 'tab:blue', 'orange': 'tab:orange', 'rose': 'tab:red', 'violet': 'tab:purple',
      'vert': 'tab:green', 'gris': 'grey', 'gris_clair': 'lightgrey'}
try:                       # optional local style package, not distributed
    import apstyle as _ap
    _ap.use("paper")
    AP.update({k: getattr(_ap, k) for k in AP if hasattr(_ap, k)})
except ImportError:
    plt.rcParams.update({'axes.spines.top': False, 'axes.spines.right': False})

####################################################################################################################
### INPUTS ###
####################################################################################################################
p = 2.8e5                 # combustor pressure [Pa]
Tin_air = 976.0           # oxidiser temperature at the combustor inlet (after the recuperator) [K]
Tin_fuel = 476.0          # fuel temperature [K] (manufacturer value)
mdot_air_fresh = 0.0558   # fresh air [kg/s]
EGR_RATE = 0.25           # fraction of the flue gas sent back to the compressor (0 = no EGR; full load ~0.25)
EGR_DRY = False           # True: water condensed out of the recirculated gas
Pth = 27.0                # thermal input, LHV basis [kW]

# FUEL (volume fractions). Belgian grid natural gas (Farrokhi et al. 2025, Table 1):
FUEL = {'CH4': 0.904, 'C2H6': 0.047, 'C3H8': 0.013, 'CO2': 0.017, 'N2': 0.019, 'H2': 0.0}
H2_LIMIT = 0.23           # manufacturer limit on H2 in the fuel [vol] (swirler protection)

# Air split (fractions of the oxidiser). Swirler (+ front plate) / dilution row 1 / dilution row 2.
FRAC_SWIRL = 0.25
FRAC_DH1 = 0.40
FRAC_DH2 = 0.35

# Mixing model
N_PACKETS = 7             # parallel flame PSRs (equal-probability bins of a normal phi distribution)
FUEL_UPSTREAM = 0.5       # share of the fuel injected upstream of the swirler vanes (better premixed)
UNMIX_UP = 0.20           # unmixedness S = sigma_phi/phi_mean of the upstream-injected fuel
UNMIX_DOWN = 0.60         # unmixedness of the fuel injected downstream (diffusion-like)
R_CRZ = 0.5               # hot gas recirculated from the CRZ into the flame zone / swirler mass flow
ENTRAIN_DH1 = 0.15        # share of the dilution-row-1 jets drawn back upstream into the CRZ (swirl combustors:
                          # the first-row jets feed the recirculation zone; LES of the MTT: the flame tips reach DH1)

# Geometry (liner) and volume partition
D_LINER = 0.061           # liner diameter [m]
L_LINER = 0.140           # liner length [m]
X_DH1 = 0.50              # axial position of dilution row 1 / L_LINER
X_DH2 = 0.70              # axial position of dilution row 2 / L_LINER
VF_FLAME = 0.25           # primary zone volume shares: flame packets / CRZ / burnout PFR (sum 1)
VF_CRZ = 0.45
VF_BURNOUT = 0.30
Q_LOSS = 450.0            # wall heat loss of the liner [W] (half in the CRZ, half along the PFRs)

# Swirler passage (flashback indicator)
D_SW_OUT = 0.0326         # swirler outer diameter [m]
D_SW_IN = 0.008           # swirler hub diameter [m]
SW_OPEN = 0.45            # open-area ratio of the vanes (blockage + swirl -> effective axial velocity)

# Chemistry
MECH = 'gri30.yaml'       # any Cantera file, or a file of <repo>/schemes
TRANSPORT = 'Mix'         # 'Mix' or 'Multi'
SORET = False
FLAME_1D = True           # 1D flame at the mean swirler mixture
PA_REFERENCE = True       # with H2 in the fuel: also compute the H2-free flame at the same point -> Pa/Pa_ref
FLAME_WIDTH = 0.02        # 1D domain [m]
LOGLEVEL = 0

# Numerics
N_CRZ_ITER = 12           # fixed-point iterations flame PSRs <-> CRZ
N_EGR_ITER = 4            # outer iterations on the EGR composition
N_PFR_SUB = 20            # sub-steps per PFR segment

SHOW_PLOTS = True
SAVE_PLOTS = False
SAVE_PNG = False
TAG = ''                  # suffix of the output files

if os.environ.get('MTT_OVERRIDES'):
    _ov = json.loads(os.environ['MTT_OVERRIDES'])
    if 'FUEL' in _ov:
        _ov['FUEL'] = {**{k: 0.0 for k in FUEL}, **_ov['FUEL']}
    globals().update(_ov)
    print('Overrides:', ', '.join(_ov))


####################################################################################################################
### HELPERS ###
####################################################################################################################
def _resolve_mech(name):
    cands = [name, str(Path(__file__).resolve().parents[2] / 'schemes' / name)]
    for c in cands:
        try:
            ct.Solution(c)
            return c
        except Exception:
            continue
    raise FileNotFoundError('Cannot load mechanism {}'.format(name))


MECH_FILE = _resolve_mech(MECH)
_TR = {'Mix': 'mixture-averaged', 'Multi': 'multicomponent'}
GAS = ct.Solution(MECH_FILE)
SP = GAS.species_names


def new_gas(transport=False):
    if transport:
        return ct.Solution(MECH_FILE, transport_model=_TR.get(TRANSPORT, TRANSPORT))
    return ct.Solution(MECH_FILE)


def copy(g, transport=False):
    out = new_gas(transport)
    out.TPY = g.T, g.P, g.Y
    return out


def comp(d, label):
    out = {k: v for k, v in d.items() if v > 0}
    missing = [k for k in out if k not in SP]
    if missing:
        raise ValueError('{}: {} not in mechanism {}'.format(label, ', '.join(missing), MECH_FILE))
    return out


def mix(streams, P):
    """Adiabatic mixing of [(mdot, gas), ...] at pressure P -> new Solution."""
    m = sum(s[0] for s in streams)
    Y = sum(s[0] * s[1].Y for s in streams) / m
    h = sum(s[0] * s[1].enthalpy_mass for s in streams) / m
    g = new_gas()
    g.HPY = h, P, Y
    return g


def o2_need(g):
    """kg O2 needed per kg of mixture for complete oxidation (negative = O2 available)."""
    n = {e: 0.0 for e in ('C', 'H', 'O')}
    for k, s in enumerate(g.species_names):
        if g.X[k] > 0:
            for e in n:
                if e in g.element_names:
                    n[e] += g.X[k] * g.n_atoms(s, e)
    return (n['C'] + n['H'] / 4 - n['O'] / 2) * 31.998 / g.mean_molecular_weight


def lhv(fuel):
    """LHV [J/kg] of a fuel mixture: h(reactants, 298 K) - h(complete products, 298 K, H2O vapour)."""
    g = new_gas()
    names = fuel.species_names
    Yf = fuel.Y
    m_o2 = max(o2_need(fuel), 0.0)
    g.TPY = 298.15, ct.one_atm, fuel.Y
    h_f = g.enthalpy_mass
    o2 = new_gas()
    o2.TPX = 298.15, ct.one_atm, 'O2:1'
    h_r = h_f + m_o2 * o2.enthalpy_mass
    nC = sum(fuel.X[k] * fuel.n_atoms(s, 'C') for k, s in enumerate(names)) if 'C' in fuel.element_names else 0
    nH = sum(fuel.X[k] * fuel.n_atoms(s, 'H') for k, s in enumerate(names))
    nN = sum(fuel.X[k] * fuel.n_atoms(s, 'N') for k, s in enumerate(names)) if 'N' in fuel.element_names else 0
    prod = {s: v for s, v in (('CO2', nC), ('H2O', nH / 2), ('N2', nN / 2)) if v > 0}
    g.TPX = 298.15, ct.one_atm, prod
    m_p = (1.0 + m_o2)                                  # products mass per kg of fuel
    return h_r - m_p * g.enthalpy_mass


def emissions(g, O2_ref=15.0):
    X = lambda s: g[s].X[0] if s in SP else 0.0
    xh2o = X('H2O')
    dry = 1.0 / (1.0 - xh2o)
    o2d = X('O2') * dry * 100
    corr = (20.95 - O2_ref) / max(20.95 - o2d, 1e-6)
    nox = X('NO') + X('NO2')
    uhc = X('CH4') + X('C2H6') + X('C3H8')
    return dict(T=g.T, O2_dry=o2d, H2O=xh2o * 100, CO2_dry=X('CO2') * dry * 100,
                CO=X('CO') * 1e6, NOx=nox * 1e6, CO_15=X('CO') * dry * corr * 1e6,
                NOx_15=nox * dry * corr * 1e6, UHC_15=uhc * dry * corr * 1e6)


def psr(inlet, mdot, V, q_loss=0.0, init=None):
    """Steady perfectly-stirred reactor of volume V fed with `inlet` at mdot (constant pressure).
    q_loss [W] is extracted through a wall. Initialised with `init` or the HP equilibrium of the inlet
    (burning branch). Returns (outlet Solution, residence time [s])."""
    up = ct.Reservoir(copy(inlet))
    g0 = copy(inlet)
    if init is not None:
        g0.TPY = init.T, inlet.P, init.Y
    else:
        g0.equilibrate('HP')
    r = ct.IdealGasReactor(g0, energy='on')
    r.volume = V
    down = ct.Reservoir(copy(inlet))
    mfc = ct.MassFlowController(up, r, mdot=mdot)
    try:
        ct.PressureController(r, down, primary=mfc, K=1e-5)
    except TypeError:
        ct.PressureController(r, down, master=mfc, K=1e-5)
    if q_loss > 0:
        env = ct.Reservoir(copy(inlet))
        w = ct.Wall(r, env, A=1.0)
        w.heat_flux = q_loss
    net = ct.ReactorNet([r])
    net.rtol, net.atol = 1e-8, 1e-14
    try:
        net.advance_to_steady_state()
    except ct.CanteraError:
        net.advance(net.time + 0.5)
    out = new_gas()
    out.TPY = r.thermo.T, inlet.P, r.thermo.Y
    return out, r.mass / mdot


def pfr(inlet, mdot, V, q_loss=0.0, n=N_PFR_SUB):
    """Lagrangian plug-flow reactor (constant pressure) over volume V, heat loss q_loss [W] spread
    uniformly. Returns (outlet, residence time, list of (t, T, CO ppm, NOx ppm))."""
    g = copy(inlet)
    r = ct.IdealGasConstPressureReactor(g)
    net = ct.ReactorNet([r])
    t_tot, hist = 0.0, []
    for _ in range(n):
        dt = r.thermo.density * (V / n) / mdot
        net.advance(net.time + dt)
        t_tot += dt
        if q_loss > 0:                                   # enthalpy sink of this segment
            h = r.thermo.enthalpy_mass - q_loss / n / mdot
            gg = new_gas()
            gg.HPY = h, r.thermo.P, r.thermo.Y
            r.syncState() if hasattr(r, 'syncState') else None
            r.thermo.HPY = gg.enthalpy_mass, gg.P, gg.Y
            r.syncState()
            net.reinitialize()
        e = emissions(r.thermo)
        hist.append((t_tot, r.thermo.T, e['CO'], e['NOx']))
    out = new_gas()
    out.TPY = r.thermo.T, r.thermo.P, r.thermo.Y
    return out, t_tot, hist


####################################################################################################################
### OPERATING POINT ###
####################################################################################################################
fuel = new_gas()
fuel.TPX = Tin_fuel, p, comp(FUEL, 'FUEL')
xH2 = fuel['H2'].X[0] if 'H2' in SP else 0.0
LHV = lhv(fuel)
mdot_fuel = Pth * 1e3 / LHV
s_f = o2_need(fuel)                                     # kg O2 / kg fuel

air = new_gas()
air.TPX = Tin_air, p, 'O2:0.21, N2:0.79'
Vtot = np.pi / 4 * D_LINER ** 2 * L_LINER
V_prim = Vtot * X_DH1
V_fl, V_crz, V_bo = V_prim * VF_FLAME, V_prim * VF_CRZ, V_prim * VF_BURNOUT
V_dh1 = Vtot * (X_DH2 - X_DH1)
V_dh2 = Vtot * (1 - X_DH2)
S_mix = FUEL_UPSTREAM * UNMIX_UP + (1 - FUEL_UPSTREAM) * UNMIX_DOWN
qs = [NormalDist().inv_cdf((i + 0.5) / N_PACKETS) for i in range(N_PACKETS)]

print('')
print('=' * 72)
print('MTT ENERTWIN COMBUSTOR  ({}, Cantera {})'.format(Path(MECH_FILE).name, ct.__version__))
print('=' * 72)
print('Fuel: ' + ', '.join('{} {:.3g}'.format(k, v) for k, v in comp(FUEL, 'FUEL').items()) +
      '  (vol)  | H2 = {:.1f} % vol'.format(100 * xH2))
if xH2 > H2_LIMIT + 1e-9:
    print('WARNING: H2 = {:.0f} % vol > manufacturer limit {:.0f} % (swirler protection)'.format(
        100 * xH2, 100 * H2_LIMIT))
print('LHV fuel = {:.1f} MJ/kg ; Pth = {:.2f} kW ; mdot fuel = {:.4f} g/s'.format(LHV / 1e6, Pth, mdot_fuel * 1e3))
print('Liner volume = {:.3e} m3 (flame {:.2e}, CRZ {:.2e}, burnout {:.2e}, DH1 {:.2e}, DH2 {:.2e})'.format(
    Vtot, V_fl, V_crz, V_bo, V_dh1, V_dh2))
print('Unmixedness S = sigma_phi/phi_mean = {:.2f} (fuel upstream share {:.0%})'.format(S_mix, FUEL_UPSTREAM))

# ---- EGR outer loop
egr = None
mdot_egr = 0.0
for it in range(N_EGR_ITER if EGR_RATE > 0 else 1):
    if EGR_RATE > 0 and egr is not None:
        mdot_egr = EGR_RATE * (mdot_air_fresh + mdot_fuel) / (1 - EGR_RATE)
        g_egr = copy(egr)
        if EGR_DRY and 'H2O' in SP:
            Y = g_egr.Y.copy()
            Y[g_egr.species_index('H2O')] = 0.0
            g_egr.TPY = g_egr.T, p, Y / Y.sum()
        g_egr.TP = Tin_air, p
        ox = mix([(mdot_air_fresh, air), (mdot_egr, g_egr)], p)
        ox.TP = Tin_air, p
    else:
        ox = copy(air)
        if EGR_RATE > 0:            # first guess: global equilibrium products
            mdot_egr = EGR_RATE * (mdot_air_fresh + mdot_fuel) / (1 - EGR_RATE)
    mdot_ox = mdot_air_fresh + (mdot_egr if egr is not None else 0.0)
    YO2_ox = ox['O2'].Y[0]
    m_sw, m_d1, m_d2 = FRAC_SWIRL * mdot_ox, FRAC_DH1 * mdot_ox, FRAC_DH2 * mdot_ox
    phi_tot = mdot_fuel * s_f / (mdot_ox * YO2_ox)
    phi_sw = mdot_fuel * s_f / (m_sw * YO2_ox)

    # packets: equal oxidiser mass, phi_i = phi_sw (1 + S q_i), renormalised to keep the fuel
    phis = np.clip(phi_sw * (1 + S_mix * np.array(qs)), 0.02 * phi_sw, None)
    phis *= phi_sw / phis.mean()
    m_ox_i = m_sw / N_PACKETS
    m_f_i = phis * m_ox_i * YO2_ox / s_f
    packets = [mix([(m_ox_i, ox), (mf, fuel)], p) for mf in m_f_i]
    sw_mean = mix([(m_sw, ox), (mdot_fuel, fuel)], p)

    # flame PSRs <-> CRZ fixed point
    crz = copy(sw_mean)
    crz.equilibrate('HP')
    fl_out = [None] * N_PACKETS
    for k in range(N_CRZ_ITER):
        T_old = crz.T
        outs = []
        for i in range(N_PACKETS):
            m_i = m_ox_i + m_f_i[i]
            inl = mix([(m_i, packets[i]), (R_CRZ * m_i, crz)], p)
            V_i = V_fl * m_i / (m_sw + mdot_fuel)
            fl_out[i], _ = psr(inl, m_i * (1 + R_CRZ), V_i, init=fl_out[i])
            outs.append((m_i * (1 + R_CRZ), fl_out[i]))
        m_ent = ENTRAIN_DH1 * m_d1
        crz_in = mix(outs + [(m_ent, ox)], p)
        m_prim = (m_sw + mdot_fuel) * (1 + R_CRZ) + m_ent
        crz, tau_crz = psr(crz_in, m_prim, V_crz, q_loss=0.5 * Q_LOSS, init=crz)
        if abs(crz.T - T_old) < 0.05 and k > 2:
            break
    tau_fl = [V_fl * (m_ox_i + m_f_i[i]) / (m_sw + mdot_fuel) * fl_out[i].density / ((m_ox_i + m_f_i[i]) * (1 + R_CRZ))
              for i in range(N_PACKETS)]
    m_p = m_sw + mdot_fuel + m_ent
    q_pfr = 0.5 * Q_LOSS
    vol_pfr = V_bo + V_dh1 + V_dh2
    bo, tau_bo, h_bo = pfr(crz, m_p, V_bo, q_pfr * V_bo / vol_pfr)
    d1_in = mix([(m_p, bo), (m_d1 - m_ent, ox)], p)
    d1, tau_d1, h_d1 = pfr(d1_in, m_p + m_d1 - m_ent, V_dh1, q_pfr * V_dh1 / vol_pfr)
    d2_in = mix([(m_p + m_d1 - m_ent, d1), (m_d2, ox)], p)
    ex, tau_d2, h_d2 = pfr(d2_in, m_p + m_d1 + m_d2, V_dh2, q_pfr * V_dh2 / vol_pfr)
    if EGR_RATE > 0:
        T_prev = egr.T if egr is not None else 0
        egr = copy(ex)
        print('  EGR iteration {}: mdot_egr = {:.4f} kg/s, X_O2,ox = {:.4f}, TIT = {:.1f} K'.format(
            it + 1, mdot_egr if it else 0.0, ox['O2'].X[0], ex.T))
        if it > 0 and abs(ex.T - T_prev) < 0.2:
            break

m_exit = mdot_ox + mdot_fuel
glob = mix([(mdot_ox, ox), (mdot_fuel, fuel)], p)
glob.equilibrate('HP')
cp_ex = ex.cp_mass
T_glob_loss = glob.T - Q_LOSS / (m_exit * cp_ex)

print('')
print('Oxidiser: fresh air {:.4f} + EGR {:.4f} = {:.4f} kg/s ; X_O2 = {:.4f} ; X_CO2 = {:.4f} ; X_H2O = {:.4f}'.format(
    mdot_air_fresh, mdot_egr, mdot_ox, ox['O2'].X[0], ox['CO2'].X[0] if 'CO2' in SP else 0,
    ox['H2O'].X[0] if 'H2O' in SP else 0))
print('Air split swirler / DH1 / DH2 = {:.2f} / {:.2f} / {:.2f} ; DH1 share entrained into the CRZ = {:.2f}'.format(
    FRAC_SWIRL, FRAC_DH1, FRAC_DH2, ENTRAIN_DH1))
print('PHI global = {:.3f} ; PHI swirler (mean) = {:.3f} ; packets = '.format(phi_tot, phi_sw) +
      ' '.join('{:.2f}'.format(x) for x in phis))
print('T swirler mixture (fuel + swirler air) = {:.1f} K'.format(sw_mean.T))

print('')
print('=' * 72)
print('CRN - STEADY STATE')
print('=' * 72)
print('{:<16}{:>9}{:>10}{:>11}{:>11}{:>10}'.format('reactor', 'T [K]', 'tau [ms]', 'CO [ppm]', 'NOx [ppm]', 'phi'))
for i in range(N_PACKETS):
    e = emissions(fl_out[i])
    print('{:<16}{:9.1f}{:10.3f}{:11.0f}{:11.1f}{:10.2f}'.format('flame PSR {}'.format(i + 1), e['T'],
                                                                   tau_fl[i] * 1e3, e['CO'], e['NOx'], phis[i]))
rows = [('CRZ PSR', crz, tau_crz), ('burnout PFR', bo, tau_bo), ('after DH1', d1, tau_d1), ('exit (DH2)', ex, tau_d2)]
for lab, g, tau in rows:
    e = emissions(g)
    print('{:<16}{:9.1f}{:10.3f}{:11.1f}{:11.2f}'.format(lab, e['T'], tau * 1e3, e['CO'], e['NOx']))
tau_res = sum(tau_fl) / N_PACKETS + tau_crz + tau_bo + tau_d1 + tau_d2
print('Total residence time ~ {:.2f} ms'.format(tau_res * 1e3))
H_in = mdot_ox * ox.enthalpy_mass + mdot_fuel * fuel.enthalpy_mass
H_out = m_exit * ex.enthalpy_mass
print('Energy balance: (H_in - H_out - Q_loss)/Pth = {:.2e}'.format((H_in - H_out - Q_LOSS) / (Pth * 1e3)))
print('TIT (combustor exit)            = {:.1f} K'.format(ex.T))
print('Exit T vs global HP-equilibrium T (with heat loss) : {:.1f} K vs {:.1f} K'.format(ex.T, T_glob_loss))
e_ex = emissions(ex)
print('Exit emissions: CO = {:.2f} ppmvd@15%O2, NOx = {:.2f} ppmvd@15%O2, UHC = {:.2f} ppmvd@15%O2, O2 dry = {:.2f} %'.format(
    e_ex['CO_15'], e_ex['NOx_15'], e_ex['UHC_15'], e_ex['O2_dry']))
print('Exit emissions (dry, as measured): CO = {:.1f} ppm, NOx = {:.2f} ppm, CO2 = {:.2f} %'.format(
    e_ex['CO'] / (1 - e_ex['H2O'] / 100), e_ex['NOx'] / (1 - e_ex['H2O'] / 100), e_ex['CO2_dry']))
T_peak = max(g.T for g in fl_out)
print('Hottest flame packet: {:.0f} K (phi {:.2f}) ; mean flame-zone T = {:.0f} K'.format(
    T_peak, phis[int(np.argmax([g.T for g in fl_out]))],
    sum((m_ox_i + m_f_i[i]) * fl_out[i].T for i in range(N_PACKETS)) / (m_sw + mdot_fuel)))


####################################################################################################################
### 1D FLAME AT THE MEAN SWIRLER MIXTURE ###
####################################################################################################################
def free_flame(unburnt):
    g = new_gas(True)
    g.TPY = unburnt.T, unburnt.P, unburnt.Y
    u = copy(g, True)
    f = ct.FreeFlame(g, width=FLAME_WIDTH)
    f.set_refine_criteria(ratio=3, slope=0.07, curve=0.14)
    f.transport_model = _TR.get(TRANSPORT, TRANSPORT)
    if TRANSPORT == 'Multi' and SORET:
        f.soret_enabled = True
    f.solve(loglevel=LOGLEVEL, auto=True)
    Sl = f.velocity[0]
    T = f.T
    dTdx = np.max(np.gradient(T, f.grid))
    dl = (T[-1] - T[0]) / dTdx
    g2 = f.gas
    idx = [g2.species_index(s) for s in ('CO2', 'H2O', 'CO') if s in SP]
    MW = np.asarray(g2.molecular_weights)[idx]
    w = np.abs(np.asarray(f.net_production_rates)[idx, :] * MW[:, None]).sum(axis=0)
    Dth = u.thermal_conductivity / (u.density * u.cp_mass)
    return dict(Sl=Sl, dl=dl, Tb=T[-1], wc=w.max(), Dth=Dth, rho_u=u.density, u=u)


A_sw = np.pi / 4 * (D_SW_OUT ** 2 - D_SW_IN ** 2) * SW_OPEN
e_sw = 0.5 * (D_SW_OUT - D_SW_IN)
fl = None
if FLAME_1D:
    print('')
    print('=' * 72)
    print('1D FREE FLAME (unburnt = mean swirler mixture, fully premixed limit)')
    print('=' * 72)
    try:
        fl = free_flame(sw_mean)
        V_sw = (m_sw + mdot_fuel) / (fl['rho_u'] * A_sw)
        Pa = (V_sw / e_sw) * fl['Dth'] / fl['Sl'] ** 2
        fuel_ref = max(comp(FUEL, 'FUEL'), key=lambda s: FUEL[s] if s not in ('CO2', 'N2') else -1)
        u = fl['u']
        try:
            k = u.species_index(fuel_ref)
            Le_f = fl['Dth'] / u.mix_diff_coeffs[k]
        except Exception:
            Le_f = np.nan
        print('T_u = {:.1f} K, phi = {:.3f}'.format(sw_mean.T, phi_sw))
        print('Laminar flame speed S_L0     = {:.5f} m/s'.format(fl['Sl']))
        print('Thermal flame thickness      = {:.1f} micron'.format(fl['dl'] * 1e6))
        print('T burnt (end of domain)      = {:.1f} K'.format(fl['Tb']))
        print('omega_c,max = max(|w_CO2|+|w_H2O|+|w_CO|) = {:.4e} kg/m3/s (TFLES input)'.format(fl['wc']))
        print('Le_{} = {:.4f} ; D_th,u = {:.3e} m2/s'.format(fuel_ref, Le_f, fl['Dth']))
        print('Swirler passage: A_eff = {:.3e} m2, e = {:.2f} mm, bulk velocity V = {:.2f} m/s'.format(
            A_sw, e_sw * 1e3, V_sw))
        print('Pappa number Pa = (V/e).(D_th,u/S_L0^2) = {:.4f}'.format(Pa))
        Da = np.mean(tau_fl) / (fl['dl'] / fl['Sl'])
        print('Flame-zone Damkohler tau_PSR / (delta_L/S_L) = {:.1f}'.format(Da))
        if PA_REFERENCE and xH2 > 0 and 'CH4' in SP:
            base = {k: v for k, v in comp(FUEL, 'FUEL').items() if k != 'H2'}
            if not any(k in base for k in ('CH4', 'C2H6', 'C3H8')):
                base = {'CH4': 1.0}
            fch4 = new_gas()
            fch4.TPX = Tin_fuel, p, base
            mf_ref = Pth * 1e3 / lhv(fch4)
            ref = mix([(m_sw, ox), (mf_ref, fch4)], p)
            flr = free_flame(ref)
            Pa_ref = (m_sw + mf_ref) / (flr['rho_u'] * A_sw) / e_sw * flr['Dth'] / flr['Sl'] ** 2
            print('H2-free reference fuel ({}), same p, T, air, Pth: S_L0 = {:.4f} m/s, Pa_ref = {:.4f}'.format(
                ', '.join('{} {:.3g}'.format(k, v) for k, v in base.items()), flr['Sl'], Pa_ref))
            print('Pa / Pa_ref = {:.3f}   (manufacturer limit 23 % H2 in NG at full load: Pa/Pa_ref ~ 0.79)'.format(
                Pa / Pa_ref))
        print('NB: the MTT burner is partially premixed and the 1D flame is its fully premixed limit at the mean')
        print('    swirler phi: compare Pa with the H2-free value of the same machine (Pa/Pa_ref), not with the')
        print('    Pa > 1 rule of a fully premixed channel (T100).')
    except Exception as exc:     # noqa: BLE001
        print('1D flame failed: {}'.format(exc))
        fl = None


####################################################################################################################
### FIGURES ###
####################################################################################################################
def save(fig, name):
    if SAVE_PLOTS:
        fig.savefig(name + TAG + '.pdf', bbox_inches='tight')
        if SAVE_PNG:
            fig.savefig(name + TAG + '.png', bbox_inches='tight', dpi=130)


def draw_schematic():
    fig, ax = plt.subplots(figsize=(10.5, 3.9))
    ax.set_xlim(0, 10.5)
    ax.set_ylim(0, 3.9)
    ax.axis('off')

    def box(x, y, w, h, txt, c):
        ax.add_patch(plt.Rectangle((x, y), w, h, fc='white', ec=c, lw=1.6))
        ax.text(x + w / 2, y + h / 2, txt, ha='center', va='center', fontsize=8, color=AP['ink'])

    def arrow(x0, y0, x1, y1, c=AP['gris']):
        ax.annotate('', xy=(x1, y1), xytext=(x0, y0), arrowprops=dict(arrowstyle='->', color=c, lw=1.2))

    box(0.1, 2.5, 1.3, 0.8, 'Oxidiser\n{:.1f} g/s, {:.0f} K{}'.format(
        mdot_ox * 1e3, Tin_air, '\nEGR {:.0f} %'.format(100 * EGR_RATE) if EGR_RATE > 0 else ''), AP['indigo'])
    box(0.1, 0.3, 1.3, 0.8, 'Fuel\n{:.3f} g/s, {:.0f} K'.format(mdot_fuel * 1e3, Tin_fuel), AP['orange'])
    box(1.9, 1.2, 1.3, 1.2, 'Swirler\n{:.0f} % air\n$\\phi$ = {:.2f}\nS = {:.2f}'.format(
        100 * FRAC_SWIRL, phi_sw, S_mix), AP['orange'])
    for i in range(N_PACKETS):
        y = 0.25 + i * (3.1 / N_PACKETS)
        ax.add_patch(plt.Rectangle((3.6, y), 1.0, 3.1 / N_PACKETS * 0.8, fc='white',
                                   ec=plt.cm.inferno(0.2 + 0.7 * (fl_out[i].T - 1000) / max(T_peak - 1000, 1)),
                                   lw=1.4))
        ax.text(4.1, y + 3.1 / N_PACKETS * 0.4, '{:.2f} | {:.0f} K'.format(phis[i], fl_out[i].T),
                ha='center', va='center', fontsize=6.5)
    ax.text(4.1, 3.45, 'flame PSRs ($\\phi$ | T)', ha='center', fontsize=8)
    box(5.0, 1.2, 1.1, 1.2, 'CRZ PSR\n{:.0f} K\n{:.2f} ms'.format(crz.T, tau_crz * 1e3), AP['rose'])
    box(6.5, 1.2, 1.1, 1.2, 'Burnout\nPFR\n{:.0f} K'.format(bo.T), AP['violet'])
    box(8.0, 1.2, 1.0, 1.2, 'DH1 PFR\n{:.0f} K'.format(d1.T), AP['indigo'])
    box(9.3, 1.2, 1.1, 1.2, 'DH2 PFR\nTIT {:.0f} K'.format(ex.T), AP['indigo'])
    arrow(1.4, 2.9, 1.9, 2.1, AP['indigo'])
    arrow(1.4, 0.7, 1.9, 1.5, AP['orange'])
    arrow(3.2, 1.8, 3.6, 1.8)
    arrow(4.6, 1.8, 5.0, 1.8)
    arrow(6.1, 1.8, 6.5, 1.8)
    arrow(7.6, 1.8, 8.0, 1.8)
    arrow(9.0, 1.8, 9.3, 1.8)
    ax.annotate('', xy=(4.1, 3.3), xytext=(5.55, 2.4),
                arrowprops=dict(arrowstyle='->', color=AP['rose'], lw=1.2, connectionstyle='arc3,rad=0.35'))
    ax.text(5.3, 3.05, 'recirculation R = {:.1f}'.format(R_CRZ), fontsize=7.5, color=AP['rose'])
    ax.plot([0.75, 0.75, 9.85], [3.3, 3.75, 3.75], color=AP['indigo'], lw=0.8, ls=':')
    arrow(8.5, 3.75, 8.5, 2.4, AP['indigo'])
    arrow(9.85, 3.75, 9.85, 2.4, AP['indigo'])
    ax.text(8.55, 2.95, 'DH1 {:.0f} %\n({:.0f} % of it\nto the CRZ)'.format(100 * FRAC_DH1, 100 * ENTRAIN_DH1),
            fontsize=7, color=AP['indigo'])
    ax.text(9.9, 2.95, 'DH2\n{:.0f} %'.format(100 * FRAC_DH2), fontsize=7, color=AP['indigo'])
    ax.set_title('MTT EnerTwin combustor - reactor network (TIT {:.0f} K)'.format(ex.T), fontsize=10, pad=12)
    return fig


def draw_card():
    fig, axs = plt.subplots(1, 3, figsize=(12, 3.6))
    ax = axs[0]
    ax.bar(range(1, N_PACKETS + 1), [g.T for g in fl_out], color=AP['orange'], alpha=0.85)
    ax.set_xlabel('flame packet [-]')
    ax.set_ylabel('T [K]')
    ax2 = ax.twinx()
    ax2.plot(range(1, N_PACKETS + 1), phis, 'o-', color=AP['indigo'])
    ax2.set_ylabel('$\\phi$ [-]', color=AP['indigo'])
    ax2.spines['right'].set_visible(True)
    ax.set_title('Flame zone (partial premixing)', fontsize=9)
    ax.set_ylim(min(g.T for g in fl_out) - 200, T_peak + 100)
    # along the PFRs
    t0 = 0.0
    tt, TT, CO, NO = [], [], [], []
    for h, tau in ((h_bo, tau_bo), (h_d1, tau_d1), (h_d2, tau_d2)):
        for (t, T, c, n) in h:
            tt.append((t0 + t) * 1e3)
            TT.append(T)
            CO.append(c)
            NO.append(n)
        t0 += tau
    ax = axs[1]
    ax.plot(tt, TT, color=AP['rose'])
    ax.axvline(tau_bo * 1e3, color=AP['gris'], ls=':')
    ax.axvline((tau_bo + tau_d1) * 1e3, color=AP['gris'], ls=':')
    ax.set_xlabel('time after the CRZ [ms]')
    ax.set_ylabel('T [K]')
    ax.set_title('Burnout and dilution (DH1, DH2)', fontsize=9)
    ax = axs[2]
    ax.semilogy(tt, np.maximum(CO, 1e-3), color=AP['ink'], label='CO')
    ax.semilogy(tt, np.maximum(NO, 1e-3), color=AP['orange'], label='NOx')
    ax.set_xlabel('time after the CRZ [ms]')
    ax.set_ylabel('wet mole fraction [ppm]')
    ax.legend(frameon=False)
    ax.set_title('Exit: TIT {:.0f} K, CO {:.1f}, NOx {:.1f} ppmvd@15%O$_2$'.format(
        ex.T, e_ex['CO_15'], e_ex['NOx_15']), fontsize=9)
    fig.tight_layout()
    return fig


f1 = draw_schematic()
save(f1, 'MTT_CRN_schematic')
f2 = draw_card()
save(f2, 'MTT_datacard')
if SHOW_PLOTS:
    plt.show()
plt.close('all')
