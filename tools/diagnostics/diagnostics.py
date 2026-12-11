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
                       stretch_factor, turbulent_flame_speed, flame_length, flame_length_cumulative,
                       flame_surface_gradient, along_flame_profiles, surface_time_series, penetration_length
  5. Turbulence ...... velocity_gradient_tensor, q_criterion, rms_velocity, dissipation_rate,
                       integral_length, karlovitz, damkohler, turbulent_reynolds,
                       pope_criterion, subgrid_damkohler, y_plus, swirl_number
  6. Stability ....... fluctuation_level, dominant_frequency
  7. Cost ............ reduced_computational_time, cpu_hours
  8. Flame front (DNS)  heat_release_rate, front_contour, consumption_speed_2d, front_speed_from_budget,
                       front_height, front_spectrum, curvature_2d, tangential_strain_2d, flame_stretch_2d,
                       conditional_mean, vorticity_budget_2d, integral_length_periodic, band_turbulence,
                       inverse_peclet_local
  9. LES burners ..... regime_from_fields, takeno_index, resolved_tke_fraction, wrinkling_tfles,
                       turbulent_flame_speed_slabs, flame_surface_slabs, welch_psd
                       (along_flame_profiles, flame_surface_gradient, flame_length_cumulative and
                       surface_time_series are in section 4)
 10. Flashback ....... flashback_peclet, critical_velocity_gradient, wall_velocity_gradient_pipe, pappa_number,
                       flashback_margin
 11. YALES2 dumps .... yales2_structured_grid, to_grid, yales2_read (optional, need h5py)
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


def flame_length_cumulative(z, q_z, frac=0.9):
    """Flame length as the axial position where the cumulated heat release reaches frac (90 %) of the total."""
    z, q = np.asarray(z), np.asarray(q_z)
    cum = np.concatenate([[0], np.cumsum(0.5 * (q[1:] + q[:-1]) * np.diff(z))])
    return float(np.interp(frac * cum[-1], cum, z))


def flame_surface_gradient(grad_c_mag, volume, E=None, mask=None):
    """Total flame surface A_T = sum |grad c| E dV (surface density integral, any mesh, 2D per unit depth or 3D).
    E = TFLES efficiency (subgrid wrinkling, 1 if None); mask = flame zone (e.g. 0.05 < c < 0.95)."""
    g = np.asarray(grad_c_mag) * np.asarray(volume) * (1.0 if E is None else np.asarray(E))
    return float(np.sum(g if mask is None else g[np.asarray(mask)]))


def along_flame_profiles(z, omega_fuel, grad_c_mag, volume, rho_u, Y_fuel_u, S_L, A0_slab, edges, D=1.0, E=None):
    """AECS 2026 analysis along the flame axis z. In each slab [edges_i, edges_i+1):
    S_T/S_L = -sum(omega_F dV)/(rho_u Y_F,u A0 S_L),  A_T/A0 = sum(|grad c| E dV)/A0,  I0 = (S_T/S_L)/(A_T/A0).
    A0_slab = mean flame surface of the slab (iso c of the time-averaged field), D = injector size for Z/D.
    Returns a dict of arrays (Z/D at slab centres, ST_SL, AT_A0, I0) and their flame-averaged values, weighted by the
    fuel consumption of each slab (the mean over the flame length used for the case comparisons)."""
    z = np.ravel(z); idx = np.digitize(z, edges) - 1; n = len(edges) - 1
    w = -np.ravel(omega_fuel) * np.ravel(volume)
    a = np.ravel(grad_c_mag) * np.ravel(volume) * (1.0 if E is None else np.ravel(E))
    burn = np.array([w[idx == i].sum() for i in range(n)]); surf = np.array([a[idx == i].sum() for i in range(n)])
    A0 = np.asarray(A0_slab, float) * np.ones(n)
    with np.errstate(invalid="ignore", divide="ignore"):
        st = burn / (rho_u * Y_fuel_u * A0 * S_L); at = surf / A0; i0 = st / at
    wt = np.clip(burn, 0, None); wt = wt / wt.sum() if wt.sum() > 0 else np.ones(n) / n
    mean = lambda v: float(np.nansum(v * wt) / np.sum(wt[np.isfinite(v)]))
    return dict(Z_over_D=0.5 * (np.asarray(edges[1:]) + np.asarray(edges[:-1])) / D, ST_SL=st, AT_A0=at, I0=i0,
                ST_SL_mean=mean(st), AT_A0_mean=mean(at), I0_mean=mean(i0))


def surface_time_series(t, A, tau, A_ref=1.0, t_start=None):
    """Time evolution of the flame surface (Sfl vs t/tau): normalised time, A/A_ref, and mean and rms after the
    transient (t >= t_start, default: second half of the record)."""
    t, A = np.asarray(t, float), np.asarray(A, float) / A_ref
    ts = t / tau; m = ts >= (t_start if t_start is not None else ts[0] + 0.5 * (ts[-1] - ts[0]))
    return dict(t_over_tau=ts, A_norm=A, mean=float(A[m].mean()), rms=float(A[m].std()))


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



# ============================================================ 8. Flame front on 2D grids (DNS)
def heat_release_rate(source_terms, h_formation_molar, W_species):
    """omega_T [W/m3] = - sum_k omega_k [kg/m3/s] * h_f,k [J/mol] / W_k [kg/mol] (source_terms: (..., nspecies))."""
    st = np.asarray(source_terms)
    return -np.sum(st * (np.asarray(h_formation_molar) / np.asarray(W_species)), axis=-1)


def front_contour(x, y, c, level=0.5):
    """Iso-line c = level on a structured 2D field c[ny, nx]. Returns (length, mean height, y_min, y_max, segments).
    The mean height is length-weighted (the 'position of the front')."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    cs = plt.contour(x, y, c, [level]); segs = [np.asarray(s) for s in cs.allsegs[0] if len(s) > 1]; plt.close()
    L = sum(np.hypot(np.diff(s[:, 0]), np.diff(s[:, 1])).sum() for s in segs)
    ym = sum((np.hypot(np.diff(s[:, 0]), np.diff(s[:, 1])) * 0.5 * (s[1:, 1] + s[:-1, 1])).sum() for s in segs)
    ys = np.concatenate([s[:, 1] for s in segs]) if segs else np.array([np.nan])
    return L, (ym / L if L else np.nan), ys.min(), ys.max(), segs


def consumption_speed_2d(omega_fuel, dx, dy, rho_u, Y_fuel_u, width):
    """S_c of a 2D flame on a uniform grid: -int int omega_F dx dy / (rho_u Y_F,u L_x)."""
    I = np.trapezoid(np.trapezoid(np.asarray(omega_fuel), dx=dx, axis=1), dx=dy, axis=0)
    return -I / (rho_u * Y_fuel_u * width)


def front_speed_from_budget(rho_in, v_in, rho_out, v_out, rho_u, rho_b):
    """Speed of the front relative to the domain from the mass budget: (flux_out - flux_in)/(rho_u - rho_b).
    S_c ~ u_in + v_front gives a check of the integral of omega that is independent of the chemistry."""
    f_in, f_out = np.mean(np.asarray(rho_in) * v_in), np.mean(np.asarray(rho_out) * v_out)
    return (f_out - f_in) / (rho_u - rho_b)


def front_height(c, y, dy):
    """Height of the front in each column h(x) = L_y - sum_y c dy (c = 0 fresh at the inlet y[0], 1 burnt)."""
    return (y[-1] - y[0]) - np.asarray(c).sum(axis=0) * dy


def front_spectrum(h, n_modes=80):
    """Amplitudes of the Fourier modes of h(x) (periodic direction): growth of the TDI cells, dominant wavelength."""
    H = np.fft.rfft(np.asarray(h) - np.mean(h)) / len(h) * 2
    return np.abs(H[1:n_modes + 1])


def curvature_2d(c, dx):
    """Curvature of the iso-lines of c: kappa = -div(n), n = grad c/|grad c| (pointing to the burnt gas).
    kappa > 0: front convex towards the fresh gas (the bulges that burn faster in lean H2)."""
    cy, cx = np.gradient(c, dx); g = np.hypot(cx, cy) + 1e-30; nx, ny = cx / g, cy / g
    return -(np.gradient(nx, dx, axis=1) + np.gradient(ny, dx, axis=0))


def tangential_strain_2d(u, v, c, dx):
    """Tangential strain rate a_t = div_t(u) = div(u) - n.grad(u).n on the iso-lines of c [1/s]."""
    cy, cx = np.gradient(c, dx); g = np.hypot(cx, cy) + 1e-30; nx, ny = cx / g, cy / g
    uy, ux = np.gradient(u, dx); vy, vx = np.gradient(v, dx)
    return (ux + vy) - (nx * nx * ux + nx * ny * (uy + vx) + ny * ny * vy)


def flame_stretch_2d(u, v, c, dx, S_L):
    """Stretch K = a_t + S_d kappa with the displacement speed approximated by S_L [1/s] (Ka_flame = K delta/S_L)."""
    return tangential_strain_2d(u, v, c, dx) + S_L * curvature_2d(c, dx)


def conditional_mean(x, cond, edges, n_min=20):
    """Mean of x in bins of cond (e.g. omega or flux conditioned on curvature or on c). Returns centres, means, counts."""
    x, cond = np.ravel(x), np.ravel(cond); idx = np.digitize(cond, edges) - 1
    m = [x[idx == i].mean() if (idx == i).sum() >= n_min else np.nan for i in range(len(edges) - 1)]
    return 0.5 * (edges[1:] + edges[:-1]), np.array(m), np.bincount(idx[(idx >= 0) & (idx < len(edges) - 1)],
                                                                    minlength=len(edges) - 1)


def vorticity_budget_2d(u, v, rho, p, mu, dx, dy):
    """Terms of the 2D vorticity equation [1/s2]: dilatation -w div(u), baroclinic (grad rho x grad p)/rho^2,
    viscous curl(div(tau)/rho). Shows where the flame creates or destroys vorticity."""
    ux = np.gradient(u, dx, axis=1); uy = np.gradient(u, dy, axis=0); vx = np.gradient(v, dx, axis=1); vy = np.gradient(v, dy, axis=0)
    w = vx - uy; div = ux + vy
    rx, ry = np.gradient(rho, dx, axis=1), np.gradient(rho, dy, axis=0); px, py = np.gradient(p, dx, axis=1), np.gradient(p, dy, axis=0)
    txx = mu * (2 * ux - 2 / 3 * div); tyy = mu * (2 * vy - 2 / 3 * div); txy = mu * (uy + vx)
    fx = (np.gradient(txx, dx, axis=1) + np.gradient(txy, dy, axis=0)) / rho
    fy = (np.gradient(txy, dx, axis=1) + np.gradient(tyy, dy, axis=0)) / rho
    return dict(vorticity=w, dilatation=-w * div, baroclinic=(rx * py - ry * px) / rho ** 2,
                viscous=np.gradient(fy, dx, axis=1) - np.gradient(fx, dy, axis=0))


def integral_length_periodic(rows, dx):
    """Integral length along a periodic direction: int R(r)/R(0) dr up to the first zero; rows = fluctuations (n, nx)."""
    P = (np.abs(np.fft.rfft(rows, axis=1)) ** 2).mean(axis=0); R = np.fft.irfft(P, n=rows.shape[1]); R = R / R[0]
    half = R[:rows.shape[1] // 2]; z = np.where(half <= 0)[0]; n = z[0] if len(z) else len(half)
    return float(np.trapezoid(half[:n], dx=dx)) if n > 1 else 0.0


def band_turbulence(Ux, Uy, i0, i1, dx):
    """u'_eff = sqrt((u'^2 + v'^2)/2) and integral length in the band of rows [i0, i1) (fluctuations about the row mean)."""
    ux = Ux[i0:i1] - Ux[i0:i1].mean(axis=1, keepdims=True); uy = Uy[i0:i1] - Uy[i0:i1].mean(axis=1, keepdims=True)
    return float(np.sqrt(0.5 * ((ux ** 2).mean() + (uy ** 2).mean()))), 0.5 * (integral_length_periodic(ux, dx)
                                                                               + integral_length_periodic(uy, dx))


def inverse_peclet_local(conv, diff):
    """Ratio of the conditioned maxima |diffusion| / |convection| of the fuel transport across the front: the local 1/Pe
    of the flame (>~ 1: diffusion controls the front, the TDI regime)."""
    return np.nanmax(np.abs(diff)) / np.nanmax(np.abs(conv))


# ============================================================ 9. LES of burners and combustors
def regime_from_fields(lt_over_delta, u_over_SL, ka_limit=100.0):
    """Per-point Ka = (l_t/delta)^-1/2 (u'/S_L)^3/2 and the share of the flame in the broken-reaction zone (Ka > 100)."""
    Ka = np.asarray(lt_over_delta) ** -0.5 * np.asarray(u_over_SL) ** 1.5
    return Ka, 100.0 * np.mean(Ka > ka_limit)


def takeno_index(grad_Y_fuel, grad_Y_ox):
    """Flame index (Takeno) G = grad Y_F . grad Y_O / |..||..|: +1 premixed, -1 diffusion (arrays (..., 3))."""
    a, b = np.asarray(grad_Y_fuel), np.asarray(grad_Y_ox)
    return np.sum(a * b, axis=-1) / (np.linalg.norm(a, axis=-1) * np.linalg.norm(b, axis=-1) + 1e-30)


def resolved_tke_fraction(k_res, k_sgs):
    """Pope criterion M = k_res/(k_res+k_sgs): > 0.8 for a well-resolved LES (alias of pope_criterion)."""
    return pope_criterion(k_res, k_sgs)


def wrinkling_tfles(E):
    """Subgrid wrinkling of the dynamic TFLES: the efficiency E (Charlette) is the unresolved A_T/A of the filtered front."""
    return np.asarray(E)


def turbulent_flame_speed_slabs(z, omega_fuel, volume, rho_u, Y_fuel_u, A0_slab, edges):
    """S_T(z) along the flame: in each slab [edges_i, edges_i+1) of the flame axis,
    S_T = -sum(omega_F dV)/(rho_u Y_F,u A0_slab). A0_slab = area of the mean flame surface in the slab.
    Gives S_T/S_L^0 along the flame as in the AECS 2026 paper."""
    z = np.ravel(z); q = np.ravel(omega_fuel) * np.ravel(volume); idx = np.digitize(z, edges) - 1
    out = np.array([-q[idx == i].sum() for i in range(len(edges) - 1)])
    return out / (rho_u * Y_fuel_u * np.asarray(A0_slab))


def flame_surface_slabs(seg_points, seg_weights, edges, axis=0):
    """Flame surface in slabs from iso-line segments (2D, per unit depth): seg_points (n, 2) mid-points,
    seg_weights = segment length x TFLES efficiency (subgrid wrinkling). Sum per slab -> A_T(z); A_T/A0 with A0 the
    mean front surface in the same slab; I0 = (S_T/S_L)/(A_T/A0)."""
    z = np.asarray(seg_points)[:, axis]; idx = np.digitize(z, edges) - 1; w = np.asarray(seg_weights)
    return np.array([w[idx == i].sum() for i in range(len(edges) - 1)])


def welch_psd(signal, fs, nperseg=None):
    """Power spectral density (Welch, Hann windows, 50 % overlap), numpy only. Returns f [Hz], PSD [unit^2/Hz]."""
    x = np.asarray(signal, float) - np.mean(signal); n = nperseg or min(len(x), 1024); step = n // 2
    win = np.hanning(n); scale = fs * (win ** 2).sum(); segs = [x[i:i + n] for i in range(0, len(x) - n + 1, step)]
    P = np.mean([np.abs(np.fft.rfft(s * win)) ** 2 for s in segs], axis=0) / scale; P[1:-1] *= 2
    return np.fft.rfftfreq(n, 1 / fs), P


# ============================================================ 10. Flashback
def flashback_peclet(S_L, d, alpha_u):
    """Flame Peclet number Pe = S_L d / alpha_u with d the burner (or injector) size: quenching distance ~ Pe = O(40)
    for a wall; low Pe flames sit close to walls and are prone to boundary-layer flashback."""
    return S_L * d / alpha_u


def critical_velocity_gradient(S_L, alpha_u, Pe_q=None, d_q=None):
    """Lewis & von Elbe critical gradient g_c [1/s] for boundary-layer flashback. With a quenching distance d_q
    (or a quenching Peclet Pe_q = S_L d_q/alpha): g_c = S_L/d_q. Default: g_c ~ S_L^2/alpha (d_q ~ alpha/S_L).
    Flashback if the wall velocity gradient du/dy|_w < g_c."""
    if d_q is None:
        d_q = (Pe_q or 1.0) * alpha_u / S_L
    return S_L / d_q


def wall_velocity_gradient_pipe(U_bulk, D, Re=None, nu=None):
    """Wall velocity gradient of a pipe flow: laminar 8 U/D; turbulent tau_w/mu with Blasius f = 0.316 Re^-1/4
    (pass Re or nu). Compare with critical_velocity_gradient."""
    Re = Re if Re is not None else (U_bulk * D / nu if nu else None)
    if Re is None or Re < 2300:
        return 8 * U_bulk / D
    f = 0.316 * Re ** -0.25
    return f / 8 * U_bulk ** 2 / (nu if nu else U_bulk * D / Re)


def pappa_number(V, e, D_th, S_L):
    """Flashback number Pa = (V/e) (D_th / S_L^2) of the T100 studies (Pappa et al., IJHE 2025): velocity gradient of the
    premixing channel (bulk velocity V, gap e) over the flame rate S_L^2/D_th. The smaller Pa, the closer to flashback:
    keep Pa at the level of a reference case that is known not to flash back (the CH4 case of the same burner)."""
    return V / e * D_th / S_L ** 2


def flashback_margin(U_injector, S_T):
    """Core-flow flashback margin U/S_T: < 1 means the flame can propagate upstream in the injector core."""
    return U_injector / S_T


# ============================================================ 11. Reading YALES2 HDF5 dumps (optional, needs h5py)
def yales2_structured_grid(mesh_file):
    """Index mapping of a CART (structured) YALES2 mesh: returns dict(ix, iy, xg, yg, dx, dy).
    Usage: G = to_grid(values, M). Needs h5py. Dataset names are those of the dump (Coordinates/XYZ)."""
    import h5py
    with h5py.File(mesh_file, "r") as f:
        xyz = np.array(f["Coordinates/XYZ"]).reshape(-1, 3)
    x, y = xyz[:, 0], xyz[:, 1]; nx, ny = len(np.unique(np.round(x, 12))), len(np.unique(np.round(y, 12)))
    dx, dy = (x.max() - x.min()) / (nx - 1), (y.max() - y.min()) / (ny - 1)
    return dict(ix=np.rint((x - x.min()) / dx).astype(int), iy=np.rint((y - y.min()) / dy).astype(int),
                xg=x.min() + dx * np.arange(nx), yg=y.min() + dy * np.arange(ny), dx=dx, dy=dy)


def to_grid(values, M):
    """Scatter node values on the structured grid of yales2_structured_grid."""
    g = np.empty((len(M["yg"]), len(M["xg"]))); g[M["iy"], M["ix"]] = values
    return g


def yales2_read(sol_file, names):
    """Read datasets of a YALES2 solution dump (group Data): yales2_read(f, ["T", "YH2", "RHO", "U"])."""
    import h5py
    with h5py.File(sol_file, "r") as f:
        return {n: np.array(f["Data"][n]) for n in names}


# ============================================================ demo
def _demo():
    ok = lambda name, val, ref, tol: print(f"  {'OK ' if abs(val - ref) <= tol * abs(ref) else 'BAD'} {name:<34s} {val:.5g} (expected {ref:.5g})")
    print("diagnostics.py self-checks")
    s = stoich_o2_mass_ratio(c=1, h=4); ok("O2/CH4 stoichiometric ratio", s, 3.989, 1e-3)
    ok("Pappa number (V/e)(D_th/S_L^2)", pappa_number(15.0, 0.01, 3.4e-5, 1.2), 0.035417, 1e-4)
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
    # 2D: sinusoidal front y = A sin(2 pi x / L): length known, curvature of a circle = 1/R
    L, A, n = 1e-2, 1e-3, 801; xg = np.linspace(0, L, n); yg = np.linspace(-5e-3, 5e-3, n); X, Y = np.meshgrid(xg, yg)
    c = 0.5 * (1 + np.tanh((Y - A * np.sin(2 * np.pi * X / L)) / 2e-4))
    Lf = front_contour(xg, yg, c)[0]; th = np.linspace(0, L, 20001)
    ref = np.trapezoid(np.sqrt(1 + (2 * np.pi * A / L * np.cos(2 * np.pi * th / L)) ** 2), th)
    ok("front length A/A0 (sine front)", Lf / L, ref / L, 2e-3)
    R0 = 2e-3; rr = np.hypot(X - L / 2, Y); cc = 0.5 * (1 + np.tanh((rr - R0) / 2e-4)); k = curvature_2d(cc, xg[1] - xg[0])
    band = np.abs(rr - R0) < (xg[1] - xg[0]); ok("curvature of a circle (1/R)", float(np.abs(k[band]).mean()), 1 / R0, 2e-2)
    f, P = welch_psd(np.sin(2 * np.pi * 400 * t), 1 / (t[1] - t[0]), 1024); ok("Welch PSD peak", f[np.argmax(P)], 400, 0.03)
    zz = np.linspace(0, 1, 2001); ok("flame length, 90 % cumulated HRR", flame_length_cumulative(zz, np.ones_like(zz)), 0.9, 1e-3)
    # planar front c = x/delta in a 1 x 1 box: |grad c| = 1/delta over a band of width delta -> A_T = 1 (per unit depth)
    xs = (np.arange(1000) + 0.5) / 1000; vol = np.full(1000, 1e-3); gc = np.where(xs < 0.1, 10.0, 0.0)
    ok("flame surface from |grad c|", flame_surface_gradient(gc, vol), 1.0, 1e-6)
    prof = along_flame_profiles(xs, -np.where(xs < 0.1, 10.0, 0.0), gc, vol, 1.0, 1.0, 1.0, 0.5, [0, 0.05, 0.1])
    ok("along-flame S_T/S_L (planar)", prof["ST_SL_mean"], 1.0, 1e-6); ok("along-flame I0 (planar)", prof["I0_mean"], 1.0, 1e-6)
    Ka, share = regime_from_fields(np.array([1.0, 1.0]), np.array([10.0, 30.0])); ok("Ka from fields", Ka[1], 30 ** 1.5, 1e-9)
    ok("takeno index premixed", float(takeno_index(np.array([1., 0, 0]), np.array([2., 0, 0]))), 1.0, 1e-9)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--demo", action="store_true", help="run the self-checks")
    a = ap.parse_args()
    _demo() if a.demo else ap.print_help()
