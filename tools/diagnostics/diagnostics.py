#!/usr/bin/env python3
"""diagnostics.py -- post-processing diagnostics for reacting-flow LES/DNS (numpy only).

Every function works on plain numpy arrays (point or cell data exported from ParaView,
a YALES2 dump read with h5py, a Cantera flame...), in SI units. Nothing is solver-specific.

Author : Alessio Pappa (UMONS) -- Spellbook. Licence: MIT.
Usage  : import diagnostics as dg            (library)
         python diagnostics.py --demo         (self-checks on synthetic data)

Contents (see the Spellbook, chapter "Diagnostics"):
  1. Balances ........ mass_balance, energy_balance, pattern_factor
  2. Composition ..... equivalence_ratio_from_flows, bilger_mixture_fraction, element_mixture_fraction
  3. Emissions ....... dry_basis, at_15pct_O2, ppm_to_mg_per_Nm3, emission_index
  4. Flame ........... progress_variable, flame_sensor, consumption_speed, flame_area_2d,
                       stretch_factor, turbulent_flame_speed, flame_length, penetration_length
  5. Turbulence ...... velocity_gradient_tensor, q_criterion, rms_velocity, dissipation_rate,
                       integral_length, karlovitz, damkohler, turbulent_reynolds,
                       pope_criterion, subgrid_damkohler, y_plus, swirl_number
  6. Stability ....... fluctuation_level, dominant_frequency
  7. Cost ............ reduced_computational_time, cpu_hours
"""
import argparse
import numpy as np

R_UNIV = 8.314462618            # J/mol/K
W = dict(H2=2.016e-3, O2=31.998e-3, N2=28.014e-3, H2O=18.015e-3, CO2=44.009e-3,
         CO=28.010e-3, CH4=16.043e-3, NO=30.006e-3, NO2=46.005e-3, NH3=17.031e-3)   # kg/mol
NM3 = 22.414e-3                 # m3/mol at 0 degC, 1 atm (normal conditions)


# ============================================================ 1. Balances
def mass_balance(m_in, m_out):
    """Relative mass imbalance (sum of inlet flows - sum of outlet flows) / inlet. Aim < 1e-3."""
    m_in, m_out = np.sum(m_in), np.sum(m_out)
    return (m_in - m_out) / m_in


def energy_balance(hrr, volume, m_fuel, lhv):
    """Integrated heat release vs fuel power.
    hrr: heat release rate [W/m3] per cell, volume: cell volumes [m3], m_fuel [kg/s], lhv [J/kg].
    Returns (Q [W], Q / (m_fuel*LHV)); the ratio is the combustion efficiency (close to 1)."""
    q = float(np.sum(np.asarray(hrr) * np.asarray(volume)))
    return q, q / (m_fuel * lhv)


def pattern_factor(T_out, T_in, weights=None):
    """Outlet temperature non-uniformity PF = (T_max - T_mean) / (T_mean - T_in), mass-weighted if weights given."""
    T_out = np.asarray(T_out)
    T_mean = np.average(T_out, weights=weights)
    return (T_out.max() - T_mean) / (T_mean - T_in)


# ============================================================ 2. Composition
def equivalence_ratio_from_flows(m_fuel, m_ox, s_fuel, Y_O2_ox=0.2321):
    """phi = m_F * s / (m_ox * Y_O2,ox), with s the stoichiometric O2-to-fuel mass ratio
    (CH4: 3.99, H2: 7.94). Returns (phi, excess air E = 1/phi - 1)."""
    phi = m_fuel * s_fuel / (m_ox * Y_O2_ox)
    return phi, 1.0 / phi - 1.0


def stoich_o2_mass_ratio(c=0, h=0, o=0, w_fuel=None):
    """Stoichiometric O2/fuel mass ratio for CcHhOo: (c + h/4 - o/2) moles of O2 per mole of fuel."""
    w_fuel = w_fuel if w_fuel is not None else c * 12.011e-3 + h * 1.008e-3 + o * 15.999e-3
    return (c + h / 4 - o / 2) * W["O2"] / w_fuel


def bilger_mixture_fraction(ZC, ZH, ZO, ZC_f, ZH_f, ZO_f, ZC_o, ZH_o, ZO_o):
    """Bilger mixture fraction from element mass fractions Z_C, Z_H, Z_O (fuel stream _f, oxidiser stream _o)."""
    beta = lambda zc, zh, zo: 2 * zc / 12.011 + zh / (2 * 1.008) - zo / 15.999
    b, bf, bo = beta(ZC, ZH, ZO), beta(ZC_f, ZH_f, ZO_f), beta(ZC_o, ZH_o, ZO_o)
    return (b - bo) / (bf - bo)


def element_mixture_fraction(Z, Z_u, Z_f):
    """Element-based mixture fraction xi = (Z - Z_u)/(Z_f - Z_u) (e.g. with Z_H): quantifies differential
    diffusion when compared with the unburnt value."""
    return (np.asarray(Z) - Z_u) / (Z_f - Z_u)


# ============================================================ 3. Emissions
def dry_basis(X, X_H2O):
    """Mole fraction on a dry basis (water removed): X_dry = X / (1 - X_H2O)."""
    return np.asarray(X) / (1.0 - np.asarray(X_H2O))


def at_15pct_O2(X_dry, X_O2_dry, ref=15.0):
    """Correct a dry mole fraction to ref % O2: X_ref = X_dry * (20.95 - ref) / (20.95 - 100 X_O2,dry)."""
    return np.asarray(X_dry) * (20.95 - ref) / (20.95 - 100.0 * np.asarray(X_O2_dry))


def ppm_to_mg_per_Nm3(ppm, species):
    """ppm (vol, dry) -> mg/Nm3. NOx are conventionally expressed as NO2."""
    return np.asarray(ppm) * W[species] / NM3 * 1e3 * 1e-6 * 1e3


def emission_index(X, species, m_exhaust, W_exhaust, P_el=None, m_fuel=None):
    """Mass flow of a pollutant from its (wet) mole fraction in the exhaust.
    Returns g/kWh if P_el [W] is given, g/kg_fuel if m_fuel [kg/s] is given, otherwise kg/s."""
    m = np.asarray(X) * W[species] / W_exhaust * m_exhaust
    if P_el is not None:
        return m * 1e3 * 3600 / (P_el / 1e3)
    if m_fuel is not None:
        return m * 1e3 / m_fuel
    return m


# ============================================================ 4. Flame
def progress_variable(Y, Y_u=None, Y_b=None, fuel="CH4"):
    """Progress variable. Hydrocarbons: Y dict with CO2, CO, H2O -> c = Yc / Yc_b (Y_b = burnt Yc).
    Hydrogen: c = 1 - Y_H2 / Y_H2,u (pass Y = Y_H2 array and Y_u)."""
    if fuel.upper() == "H2":
        return 1.0 - np.asarray(Y) / Y_u
    yc = np.asarray(Y["CO2"]) + np.asarray(Y["CO"]) + np.asarray(Y["H2O"])
    return yc / Y_b


def flame_sensor(omega_c, omega_c_max_1d, threshold=0.1):
    """Flame sensor of the dynamic TFLES: 1 where omega_c > threshold * max(omega_c) of the 1D flame."""
    return (np.asarray(omega_c) > threshold * omega_c_max_1d).astype(float)


def consumption_speed(omega_fuel, volume, rho_u, Y_fuel_u, area):
    """S_c = -1/(rho_u Y_F,u A) * integral(omega_F dV); omega_F [kg/m3/s] < 0, A = cross-section [m2]
    (in 2D: give cell areas as volume and the domain width as area)."""
    return -np.sum(np.asarray(omega_fuel) * np.asarray(volume)) / (rho_u * Y_fuel_u * area)


def flame_area_2d(x, y, c, iso=0.9):
    """Length of the iso-line c = iso on a 2D structured field (x, y 1D coordinates, c[ny, nx]).
    Uses matplotlib's contour generator. Divide by the domain width to get A/A0."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    cs = plt.contour(x, y, c, levels=[iso])
    length = 0.0
    for seg in cs.allsegs[0]:
        length += np.sum(np.hypot(np.diff(seg[:, 0]), np.diff(seg[:, 1])))
    plt.close()
    return length


def stretch_factor(S_c, S_L, A_over_A0):
    """I0 from S_c / S_L = (A/A0) * I0."""
    return S_c / (S_L * A_over_A0)


def turbulent_flame_speed(omega_fuel, volume, rho_u, Y_fuel_u, area_mean_flame):
    """Global turbulent flame speed S_T, same as consumption_speed but with the area of the mean flame surface."""
    return consumption_speed(omega_fuel, volume, rho_u, Y_fuel_u, area_mean_flame)


def flame_length(z, q_z):
    """Heat-release-weighted flame length L_f = int z q dz / int q dz, with q_z the HRR integrated over (x, y)."""
    z, q_z = np.asarray(z), np.asarray(q_z)
    return np.trapezoid(z * q_z, z) / np.trapezoid(q_z, z)


def penetration_length(z, X_fuel_max_z, threshold=1e-3):
    """Furthest axial position where the fuel mole fraction still exceeds threshold (X_H2 = 0.1 %)."""
    z = np.asarray(z); m = np.asarray(X_fuel_max_z) > threshold
    return z[m].max() if m.any() else np.nan


# ============================================================ 5. Turbulence
def velocity_gradient_tensor(u, v, w, dx, dy, dz):
    """Gradient tensor G[i, j] = d u_i / d x_j on a structured 3D grid (arrays [nx, ny, nz])."""
    G = np.empty((3, 3) + np.shape(u))
    for i, f in enumerate((u, v, w)):
        G[i] = np.array(np.gradient(f, dx, dy, dz))
    return G


def _S_Omega(G):
    S = 0.5 * (G + np.swapaxes(G, 0, 1))
    O = 0.5 * (G - np.swapaxes(G, 0, 1))
    return S, O


def q_criterion(G):
    """Q = 1/2 (Omega_ij Omega_ij - S_ij S_ij) [1/s2]. Vortex cores: Q > 0 (T100 chamber: iso Q = 5e7 s^-2)."""
    S, O = _S_Omega(G)
    return 0.5 * (np.sum(O * O, axis=(0, 1)) - np.sum(S * S, axis=(0, 1)))


def rms_velocity(u_rms, v_rms, w_rms):
    """u' = sqrt((u'^2 + v'^2 + w'^2) / 3) from the RMS of the three components."""
    return np.sqrt((np.asarray(u_rms) ** 2 + np.asarray(v_rms) ** 2 + np.asarray(w_rms) ** 2) / 3.0)


def dissipation_rate(G_fluct, nu):
    """epsilon = 2 nu s_ij s_ij with the fluctuating strain rate (gradient of u - <u>)."""
    S, _ = _S_Omega(G_fluct)
    return 2.0 * nu * np.sum(S * S, axis=(0, 1))


def integral_length(u_prime, eps):
    """l_t = u'^3 / epsilon."""
    return np.asarray(u_prime) ** 3 / np.asarray(eps)


def karlovitz(u_prime, l_t, S_L, delta):
    """Ka = (l_t/delta)^(-1/2) (u'/S_L)^(3/2), delta = D_th / S_L (diffusive thickness)."""
    return (np.asarray(l_t) / delta) ** -0.5 * (np.asarray(u_prime) / S_L) ** 1.5


def damkohler(u_prime, l_t, S_L, delta):
    """Da = (l_t / u') / (delta / S_L)."""
    return (np.asarray(l_t) / np.asarray(u_prime)) / (delta / S_L)


def turbulent_reynolds(u_prime, l_t, nu):
    """Re_t = u' l_t / nu."""
    return np.asarray(u_prime) * np.asarray(l_t) / nu


def pope_criterion(k_res, k_sgs):
    """Fraction of resolved turbulent kinetic energy M = k_res / (k_res + k_sgs); LES if M > 0.8."""
    return np.asarray(k_res) / (np.asarray(k_res) + np.asarray(k_sgs))


def subgrid_damkohler(nu_sgs, delta_grid, rhoY, omega, C_s=0.18):
    """Da_sgs = tau_sgs / tau_c with tau_sgs = C_s^2 Delta^2 / nu_sgs and tau_c = min_k(rho Y_k / |omega_k|).
    rhoY, omega: lists of arrays for the species considered (e.g. fuel and O2). Da_sgs < 1: chemistry resolved."""
    tau_sgs = C_s ** 2 * np.asarray(delta_grid) ** 2 / np.maximum(np.asarray(nu_sgs), 1e-30)
    tau_c = np.min([np.asarray(r) / np.maximum(np.abs(o), 1e-30) for r, o in zip(rhoY, omega)], axis=0)
    return tau_sgs / tau_c


def y_plus(y, tau_w, rho, nu):
    """y+ = y u_tau / nu with u_tau = sqrt(tau_w / rho)."""
    return np.asarray(y) * np.sqrt(np.abs(tau_w) / rho) / nu


def swirl_number(r, u_ax, u_th, rho=None):
    """Geometric swirl number S = int rho u_ax u_th r^2 dr / (R int rho u_ax^2 r dr). S > 0.6: vortex breakdown (IRZ)."""
    r = np.asarray(r); rho = np.ones_like(r) if rho is None else np.asarray(rho)
    num = np.trapezoid(rho * u_ax * u_th * r ** 2, r)
    den = r.max() * np.trapezoid(rho * u_ax ** 2 * r, r)
    return num / den


# ============================================================ 6. Stability
def fluctuation_level(signal):
    """RMS / mean of a time signal (e.g. integrated heat release). A few % for a stable flame."""
    s = np.asarray(signal)
    return np.std(s) / np.mean(s)


def dominant_frequency(t, signal):
    """Dominant frequency [Hz] of a uniformly sampled signal (mean removed, Hann window)."""
    t, s = np.asarray(t), np.asarray(signal) - np.mean(signal)
    dt = t[1] - t[0]
    spec = np.abs(np.fft.rfft(s * np.hanning(s.size)))
    f = np.fft.rfftfreq(s.size, dt)
    return f[1:][np.argmax(spec[1:])]


# ============================================================ 7. Cost
def reduced_computational_time(wall_time, n_cores, n_iterations, n_nodes):
    """RCT [s] = wall time * cores / (iterations * nodes): CPU time per node and iteration (YALES2 prints it)."""
    return wall_time * n_cores / (n_iterations * n_nodes)


def cpu_hours(rct, n_nodes, n_iterations):
    """CPU hours of a run from the RCT."""
    return rct * n_nodes * n_iterations / 3600.0


# ============================================================ demo
def _demo():
    ok = lambda name, val, ref, tol: print(f"  {'OK ' if abs(val - ref) <= tol * abs(ref) else 'BAD'} {name:<34s} {val:.5g} (expected {ref:.5g})")
    print("diagnostics.py self-checks")
    s = stoich_o2_mass_ratio(c=1, h=4); ok("O2/CH4 stoichiometric ratio", s, 3.989, 1e-3)
    phi, E = equivalence_ratio_from_flows(0.0049, 0.4, s); ok("phi from flows (generic chamber)", phi, 0.2105, 1e-2)
    ok("15 % O2 correction", float(at_15pct_O2(25e-6, 0.15)), 25e-6 * 5.95 / 5.95, 1e-9)
    ok("NO2 ppm -> mg/Nm3 (1 ppm)", float(ppm_to_mg_per_Nm3(1.0, "NO2")), 2.053, 1e-2)
    # 1D flame: tanh profile of Y_H2, omega from a steady balance -> S_c equals the imposed speed
    x = np.linspace(-5e-3, 5e-3, 4001); SL, rho_u, Yu = 0.5, 1.0, 0.02
    Y = Yu * 0.5 * (1 - np.tanh(x / 4e-4)); om = rho_u * SL * np.gradient(Y, x)   # rho_u S_L dY/dx = omega
    ok("consumption speed (1D)", consumption_speed(om, np.gradient(x), rho_u, Yu, 1.0), SL, 1e-3)
    t = np.linspace(0, 0.1, 4001); sig = 1 + 0.03 * np.sin(2 * np.pi * 250 * t)
    ok("dominant frequency", dominant_frequency(t, sig), 250.0, 0.02)
    ok("fluctuation level", fluctuation_level(sig), 0.03 / np.sqrt(2), 1e-2)
    ok("Ka (u'=10 SL, lt=10 delta)", float(karlovitz(10, 10, 1, 1)), 10.0, 1e-9)
    r = np.linspace(0, 1, 201); ok("swirl number, solid body", swirl_number(r, np.ones_like(r), r), 0.5, 1e-3)
    ok("flame length (uniform q on [0,1])", flame_length(r, np.ones_like(r)), 0.5, 1e-6)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--demo", action="store_true", help="run the self-checks")
    a = ap.parse_args()
    _demo() if a.demo else ap.print_help()
