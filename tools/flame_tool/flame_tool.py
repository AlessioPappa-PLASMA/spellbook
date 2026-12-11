#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# =====================================================================================================
#  FLAME_TOOL  —  flamme 1D convergée + instabilités thermo-diffusives + préparation et post-traitement DNS
#  Version  : 3.0 (Spellbook) — validé sur Howarth & Aspden (2022) et Rieth et al. (2023), option --benchmark
#  Auteur   : Dr. Ir. Alessio Pappa — Université de Mons (UMONS), Service de Thermique et Combustion
#  Licence  : MIT (voir LICENSE à la racine du dépôt Spellbook)
#  Requiert : Python >= 3.9, Cantera 3.x, numpy (matplotlib pour la figure)
#
#  Si vous utilisez cet outil, citez le Spellbook ainsi que les travaux dont il reprend les définitions :
#    Howarth & Aspden, Combust. Flame 237 (2022) 111805 ; Rieth, Gruber & Chen, Combust. Flame 250 (2023) 112514 ;
#    Matalon, Cui & Bechtold, J. Fluid Mech. 487 (2003) 179-210.
# =====================================================================================================
"""
flame_tool.py (v3) - flamme 1D (Cantera) + preparation DNS + post-traitement DNS, flammes H2/air pauvres.

CE QUE FAIT L'OUTIL, pour chaque cas (REF, HT, HP, GT, ou un nouveau cas) :
  1. flamme 1D laminaire CONVERGEE EN MAILLAGE (boucle automatique, critere sur S_L) :
     S_L, delta_L, tau_L, T_ad, sigma, nu, D_th, Pr, Le ;
  2. Ze (dilution N2), Le_eff (branche pauvre / riche selon phi), Pe (definition de Rieth et al. 2023, Eq. 2), Ze/Pe ;
  3. relation de dispersion lineaire (Matalon-Cui-Bechtold, notations de Howarth & Aspden 2022) :
     omega_DL, B1, B2, B3, Le_c, omega_2, lambda_c, lambda_m, + I0 prevu par la correlation de H&A ;
  4. PREPARATION DNS : Lx = 200 delta_L, Ly = 800 delta_L, dx = delta_L/15, nombre de mailles (SORTIE) ;
  5. POST-TRAITEMENT DNS : lit dns_runs.csv -> Sc/S_L, A/A0, I0, t/tau_L, surchauffe, theta_max, Ka, Re_t...

COMMENT S'EN SERVIR
  Tout ce qui se modifie est dans "1. ENTREES" et dans dns_runs.csv.
  - Spyder : modifier les entrees, puis "Run file" (F5). Pour forcer le recalcul : FORCE_RECALC = True.
  - Terminal :  python flame_tool.py [HT GT]  [--force]  [--benchmark]
  Le calcul 1D est mis en cache (dossier resultats/) : si tu ne changes que dns_runs.csv, c'est instantane.

STRUCTURE : 1. ENTREES | 2. OUTILS CANTERA | 3. CALCULS 1D | 4. DISPERSION | 5. DNS | 6. PROGRAMME
"""

import argparse
import csv
import json
import os
import sys

import numpy as np
import cantera as ct

try:
    HERE = os.path.dirname(os.path.abspath(__file__))
except NameError:                                  # exec / console interactive
    HERE = os.getcwd()

# ==============================================================================================
# 1. ENTREES
# ==============================================================================================

# --- Mecanisme et melange ---------------------------------------------------------------------
KIN_FILE = os.path.join(HERE, '..', '..', 'schemes', 'burke.yaml')   # schémas du Spellbook (ou tout fichier Cantera)
PHI = 0.5                                   # richesse par defaut (peut etre redefinie par cas : 'phi')
FUEL = 'H2:1'                               # H2 alone, or an H2 blend, e.g. 'H2:0.3, NH3:0.7' (mole fractions)
                                            # blends: the fuel Lewis number is the volume-weighted sum_i x_i Le_i
                                            # (Law); Pe and S_c remain based on H2, so H2 must be in the blend
OXIDISER = {'O2': 0.21, 'N2': 0.79}         # air (fractions molaires)

# --- Transport (a regler comme dans la DNS) -------------------------------------------------------
#   'mixture-averaged' ("Mix") | 'multicomponent' ("Multi") | 'unity-Lewis-number' (Le = 1)
TRANSPORT = 'mixture-averaged'
SORET = False                               # Soret : seulement avec 'multicomponent' (Cantera)

# --- Maillage du calcul 1D et CONVERGENCE AUTOMATIQUE -------------------------------------------------
#   Le domaine 1D est UNE SEULE largeur pour tous les cas (il ne depend pas de la boite DNS).
#   Le raffinement passe par des criteres de plus en plus serres ; on s'arrete quand une grille plus
#   fine (avec davantage de points) ne change plus S_L de plus de CONV_TOL.
WIDTH = 0.03                                # [m]
MAX_GRID_POINTS = 20000
CONV_TOL = 0.002                            # 0.2 % sur S_L entre deux grilles successives
STAGES = [(3, 0.06, 0.12), (2, 0.03, 0.06), (2, 0.02, 0.04), (2, 0.01, 0.02), (2, 0.005, 0.01),
          (2, 0.0025, 0.005), (2, 0.00125, 0.0025), (2, 0.0006, 0.0012)]
ZE_CONV_TOL = 0.002                         # tolerance de convergence pour les flammes du calcul de Ze

# --- Cas ----------------------------------------------------------------------------------------
#   Tu [K], p [Pa], phi (optionnel, sinon PHI)
#   Lx_DNS    : largeur REELLE de la boite DNS deja simulee [m] (sert au post-traitement : Sc, A0 = Lx).
#               None -> Lx = 200 delta_L converge (cas d'une nouvelle DNS ; voir "PREPARATION DNS").
#   n_cells_x : mailles sur Lx dans la DNS.   SL_inj : S_L utilise pour u' = TI * S_L (Tableau 1).
#   Valeurs ci-dessous = DNS deja faites (Tableau 1 de l'article).
CASES = {
    'REF': dict(Tu=298.0, p=101300.0,  Lx_DNS=0.0904,  n_cells_x=3000, SL_inj=0.484),
    'HT':  dict(Tu=800.0, p=101300.0,  Lx_DNS=0.1164,  n_cells_x=3000, SL_inj=8.472),
    'HP':  dict(Tu=298.0, p=2001300.0, Lx_DNS=0.0252,  n_cells_x=3000, SL_inj=0.0438),
    'GT':  dict(Tu=800.0, p=2001300.0, Lx_DNS=0.00326, n_cells_x=3000, SL_inj=2.60),
}
CASES_TO_RUN = ['REF', 'HT', 'HP', 'GT']

# --- Reglages de la future DNS (PREPARATION DNS) --------------------------------------------------
DNS_LX_OVER_DELTA = 200.0
DNS_LY_OVER_DELTA = 800.0
DNS_CELLS_PER_DELTA = 15.0

# --- Nombre de Zeldovich ----------------------------------------------------------------------------
#   'N2'  : N2 de l'air multiplie par (1 + d), d dans ZE_N2_DELTAS, Tu et phi fixes (methode de l'article)
#   'Ar'  : N2 remplace par Ar (fraction ZE_AR_FRACTIONS de l'azote), comme Howarth & Aspden
#   E/R = -2 * pente de ln(rho_u S_L) vs 1/T_ad ;   Ze = (E/R)(T_ad - Tu)/T_ad^2
ZE_METHOD = 'Ar'
ZE_N2_DELTAS = [-0.03, -0.02, -0.01, 0.0, 0.01, 0.02, 0.03]
ZE_AR_FRACTIONS = [0.0, 0.05, 0.10, 0.15, 0.20]
ZE_OVERRIDE = {}                            # ex. {'HT': 2.58} : impose Ze

# --- Conception du forcage (sortie) : cibles (Ka, Re_t) -> l_t, u', TI, N_lt = Lx/l_t -------------------
#   avec delta = nu_u/S_L :  l_t/delta = Re_t^(3/4) / Ka^(1/2),   u' = Re_t nu_u / l_t
FORCING_TARGETS = [(10, 50), (5, 150), (0.5, 50)]

# --- Definitions ----------------------------------------------------------------------------------
LE_STATE = 'unburnt'                        # Le_eff dans les gaz 'unburnt' (frais ; convention de Howarth & Aspden, validee) ou 'burnt'
KA_DELTA = 'D_th'                             # delta pour Ka : 'nu' (nu_u/S_L) ou 'Dth' (D_th,u/S_L)

# --- Fichiers et execution -----------------------------------------------------------------------------
DNS_FILE = os.path.join(HERE, 'dns_runs.csv')
OUT_DIR = os.path.join(HERE, 'resultats_flame_tool')
USE_CACHE = True        # True : relit resultats/cache_<cas>.json si les reglages n'ont pas change
FORCE_RECALC = False   # True : ignore le cache et recalcule (equivalent de --force ; pratique dans Spyder)
BENCHMARK = False      # True : calcule aussi les cas de la litterature (equivalent de --benchmark)
PLOT = True

# --- Cas de la litterature pour valider l'outil (valeurs publiees) --------------------------------------
#   H&A = Howarth & Aspden, Combust. Flame 237 (2022) 111805, Table 1 (sL cm/s, lL = delta_L thermique um)
#   Rieth = Rieth, Gruber, Chen, Combust. Flame 250 (2023) 112514, Table 2 (sl m/s, delta_l m)
#   Les mecanismes/transport de ces papiers peuvent differer du tien : ecarts de quelques % normaux.
BENCH_CASES = {
    'HA_phi0.40_1atm_300K': dict(Tu=300.0, p=101325.0,     phi=0.40, ref=dict(SL=0.207, delta_L=665e-6, Le_eff=0.428, Le_c=0.637, omega2=5.45)),
    'HA_phi0.40_5atm_300K': dict(Tu=300.0, p=5 * 101325.0, phi=0.40, ref=dict(SL=0.0510, delta_L=379e-6, Le_eff=0.403, Le_c=0.808, omega2=17.76)),
    'HA_phi0.38_1atm_300K': dict(Tu=300.0, p=101325.0,     phi=0.38, ref=dict(SL=0.161, delta_L=772e-6, Le_eff=0.417, Le_c=0.666, omega2=6.52)),
    'Rieth_P1':            dict(Tu=750.0, p=1e5,           phi=0.30, ref=dict(SL=3.50, delta_L=5.0e-4, Le_eff=0.43, Ze=5.3, Pe=1.35, omega2=0.20)),
    'Rieth_P10':           dict(Tu=750.0, p=10e5,          phi=0.30, ref=dict(SL=0.54, delta_L=6.8e-5, Le_eff=0.39, Ze=12.1, Pe=0.30, omega2=3.91)),
}


# ==============================================================================================
# 2. OUTILS CANTERA
# ==============================================================================================
_OLD_NAMES = {'mixture-averaged': 'Mix', 'multicomponent': 'Multi', 'unity-Lewis-number': 'UnityLewis'}


def phi_of(name):
    return CASES[name].get('phi', PHI) if name in CASES else PHI


def set_transport(obj, name):
    try:
        obj.transport_model = name
    except Exception:
        obj.transport_model = _OLD_NAMES.get(name, name)


def props_transport():
    """Modele utilise pour LIRE Le, D_H2, conductivite sur la flamme calculee."""
    return 'unity-Lewis-number' if TRANSPORT == 'unity-Lewis-number' else 'mixture-averaged'


def _solve_once(Tu, p, phi, oxidiser, tol, n_stages):
    """Resout avec des criteres de plus en plus serres, s'arrete des que la convergence est atteinte.
    Retourne aussi l'historique [(criteres, npts, S_L, variation relative)] et le drapeau 'converged'."""
    gas = ct.Solution(KIN_FILE)
    gas.TP = Tu, p
    gas.set_equivalence_ratio(phi, FUEL, oxidiser)
    rho_u, Y_u, X_u = gas.density, np.array(gas.Y), np.array(gas.X)
    eq = ct.Solution(KIN_FILE)
    eq.TPX = gas.TPX
    eq.equilibrate('HP')

    f = ct.FreeFlame(gas, width=WIDTH)
    set_transport(f, TRANSPORT)
    f.soret_enabled = bool(SORET)
    for setter in (lambda: f.set_max_grid_points(f.flame, MAX_GRID_POINTS),
                   lambda: setattr(f.flame, 'max_grid_points', MAX_GRID_POINTS)):
        try:
            setter()
            break
        except Exception:
            pass
    hist, converged = [], False
    prev_SL, prev_n, prev_change = None, None, None
    for i, st in enumerate(STAGES[:n_stages]):
        f.set_refine_criteria(ratio=st[0], slope=st[1], curve=st[2])
        if i == 0:
            f.solve(loglevel=0, auto=True)
        else:
            f.solve(loglevel=0, refine_grid=True, auto=False)
        SL, n = float(f.velocity[0]), len(f.grid)
        change = float('nan') if prev_SL is None else (SL - prev_SL) / prev_SL
        grid_grew = prev_n is not None and n > prev_n
        settled = prev_change is not None and abs(prev_change) < 5 * tol   # evite un faux positif sur grille grossiere
        hist.append(dict(criteres=list(st), npts=n, SL=SL, change=change, grid_grew=bool(grid_grew)))
        if grid_grew and abs(change) < tol and settled:       # une grille plus fine ne change plus S_L
            converged = True
            break
        prev_SL, prev_n, prev_change = SL, n, change
    return dict(f=f, rho_u=rho_u, Y_u=Y_u, X_u=X_u, SL=float(f.velocity[0]), Tad=float(eq.T),
                T_end=float(f.T[-1]), npts=len(f.grid), hist=hist, converged=converged)


def solve_flame(Tu, p, phi, oxidiser=None, tol=None, max_stages=None):
    """Flamme libre 1D convergee. Si un raffinement echoue, on retombe sur l'etape precedente."""
    oxidiser = oxidiser or OXIDISER
    tol = CONV_TOL if tol is None else tol
    for k in range(max_stages or len(STAGES), 0, -1):
        try:
            return _solve_once(Tu, p, phi, oxidiser, tol, k)
        except ct.CanteraError:
            if k == 1:
                raise
            print(f'    (raffinement {STAGES[k-1]} echoue ; repli sur {k-1} etapes)')


def gas_props(g2, T, p, Y):
    g2.TPY = T, p, Y
    rho, mu = g2.density, g2.viscosity
    k, cp = g2.thermal_conductivity, g2.cp_mass
    D = g2.mix_diff_coeffs_mass
    iO2 = g2.species_index('O2')
    Dth = k / (rho * cp)
    fx = fuel_fractions()
    Le_F = sum(x * Dth / D[g2.species_index(sp)] for sp, x in fx.items())   # = Le_H2 for pure H2
    return dict(rho=rho, nu=mu / rho, Dth=Dth, Pr=mu / rho / Dth, lam=k,
                Le_H2=Le_F, Le_F=Le_F, Le_O2=Dth / D[iO2])


def fuel_fractions():
    """Mole fractions of the fuel components from FUEL ('H2:0.3, NH3:0.7'), normalised."""
    d = {}
    for part in FUEL.replace(';', ',').split(','):
        if part.strip():
            sp, v = part.split(':')
            d[sp.strip()] = float(v)
    tot = sum(d.values())
    return {k: v / tot for k, v in d.items()}


def thickness_from_T(x, T):
    """delta_L = (Tb - Tu) / max(dT/dx)."""
    return (np.max(T) - np.min(T)) / np.max(np.gradient(T, x))


# ==============================================================================================
# 3. CALCULS 1D
# ==============================================================================================
def peclet_and_conductivity(f, g2):
    """
    Pe de Rieth et al. (2023), Eq. 2 :
        Pe = max|u dY_H2/dx| / max| (1/rho) d/dx( rho (W_H2/W_m) D_H2 dX_H2/dx ) |      (deux termes en 1/s)
    u = vitesse locale de l'ecoulement dans la flamme libre.
    Variante 'mass-flux' (Eqs. 6-7 de ton manuscrit : rho_u S_L et pas de 1/rho) retournee a part.
    Retourne aussi lambda(x) pour la relation de dispersion.
    """
    iH2 = g2.species_index('H2')
    W_H2 = g2.molecular_weights[iH2]
    x, P = f.grid, f.P
    Y, X, Wm, rho, u = f.Y[iH2], f.X[iH2], f.mean_molecular_weight, f.density, f.velocity
    D = np.empty(len(x))
    lam = np.empty(len(x))
    for i in range(len(x)):
        g2.TPY = f.T[i], P, f.Y[:, i]
        D[i] = g2.mix_diff_coeffs[iH2]
        lam[i] = g2.thermal_conductivity
    flux = rho * (W_H2 / Wm) * D * np.gradient(X, x)
    conv = u * np.gradient(Y, x)
    diff = np.gradient(flux, x) / rho
    pe = float(np.max(np.abs(conv)) / np.max(np.abs(diff)))
    conv_m = rho[0] * u[0] * np.gradient(Y, x)
    diff_m = np.gradient(flux, x)
    pe_m = float(np.max(np.abs(conv_m)) / np.max(np.abs(diff_m)))
    th = lambda i: float((f.T[i] - f.T[0]) / (f.T[-1] - f.T[0]))
    return pe, pe_m, th(int(np.argmax(np.abs(conv)))), th(int(np.argmax(np.abs(diff)))), lam


def le_eff(ze, Le_O, Le_F, phi):
    """Le_eff = (Le_E + A Le_D)/(1 + A) ; A = 1 + Ze (1/phi - 1) (pauvre : deficitaire O2, exces H2)
       ou A = 1 + Ze (phi - 1) (riche : deficitaire H2, exces O2)."""
    if phi <= 1.0:
        A = 1.0 + ze * (1.0 / phi - 1.0)
        return (Le_O + A * Le_F) / (1.0 + A)
    A = 1.0 + ze * (phi - 1.0)
    return (Le_F + A * Le_O) / (1.0 + A)


def compute_ze(Tu, p, phi, Tad0, n_stages):
    """Ze par dilution (N2 ou Ar). Retourne E/R, Ze, residu max, details."""
    rows = []
    iN2 = ct.Solution(KIN_FILE).species_index('N2')
    if ZE_METHOD == 'Ar':
        variants = [(f, {'O2': OXIDISER['O2'], 'N2': OXIDISER['N2'] * (1 - f), 'AR': OXIDISER['N2'] * f})
                    for f in ZE_AR_FRACTIONS]
    else:
        variants = [(d, {'O2': OXIDISER['O2'], 'N2': OXIDISER['N2'] * (1.0 + d)}) for d in ZE_N2_DELTAS]
    for d, ox in variants:
        r = solve_flame(Tu, p, phi, ox, tol=-1.0, max_stages=n_stages)   # meme niveau de grille pour tous (pas d'arret anticipe)
        rows.append(dict(
            dilution_pct=100.0 * d, X_N2_melange=float(r['X_u'][iN2]),
            Tad=r['Tad'], SL_cm_s=100.0 * r['SL'], npts=r['npts'],
            ln_rho_SL=float(np.log(r['rho_u'] * r['SL'])), inv_Tad=1.0 / r['Tad']))
    inv_T = np.array([r['inv_Tad'] for r in rows])
    ln_rs = np.array([r['ln_rho_SL'] for r in rows])
    slope, icpt = np.polyfit(inv_T, ln_rs, 1)
    resid = ln_rs - (slope * inv_T + icpt)
    EaR = -2.0 * slope
    return EaR, EaR * (Tad0 - Tu) / Tad0 ** 2, float(np.max(np.abs(resid))), rows


def compute_case(name, spec=None, both_ze=False):
    """Calcul 1D complet d'un cas. 'spec' = dict(Tu, p, phi) pour un cas hors CASES (benchmark)."""
    global ZE_METHOD
    c = spec or CASES[name]
    Tu, p, phi = c['Tu'], c['p'], c.get('phi', PHI)
    res = solve_flame(Tu, p, phi)
    f = res['f']
    g2 = ct.Solution(KIN_FILE)
    set_transport(g2, props_transport())
    iH2 = g2.species_index('H2')

    R = dict(case=name, Tu=Tu, p=p, phi=phi, npts=res['npts'], SL=res['SL'], Tad=res['Tad'],
             T_end=res['T_end'], rho_u=res['rho_u'], Y_H2_u=float(res['Y_u'][iH2]),
             converged=res['converged'], conv_hist=res['hist'])
    R['delta_L'] = float(thickness_from_T(f.grid, f.T))
    R['tau_L'] = R['delta_L'] / R['SL']
    R['sigma'] = float(res['rho_u'] / f.density[-1])
    unb = gas_props(g2, Tu, p, res['Y_u'])
    bur = gas_props(g2, f.T[-1], f.P, f.Y[:, -1])
    R.update(nu_u=unb['nu'], Dth_u=unb['Dth'], Pr_u=unb['Pr'], lam_u=unb['lam'],
             Le_H2_u=unb['Le_H2'], Le_O2_u=unb['Le_O2'], Le_H2_b=bur['Le_H2'], Le_O2_b=bur['Le_O2'])
    pe, pe_m, th_c, th_d, lam = peclet_and_conductivity(f, g2)
    R.update(Pe=pe, Pe_massflux=pe_m, Pe_theta_conv=th_c, Pe_theta_diff=th_d)

    xs = res['rho_u'] / f.density
    xs, idx = np.unique(np.maximum.accumulate(xs), return_index=True)
    R['disp_x'] = [float(v) for v in xs]
    R['disp_lam'] = [float(v) for v in (lam / unb['lam'])[idx]]

    if name in ZE_OVERRIDE:
        R.update(Ze=float(ZE_OVERRIDE[name]), EoverR=float('nan'), Ze_resid=float('nan'), ze_rows=[],
                 Ze_source='impose (ZE_OVERRIDE)')
    else:
        EaR, ze, resid, rows = compute_ze(Tu, p, phi, R['Tad'], len(res['hist']))
        R.update(Ze=ze, EoverR=EaR, Ze_resid=resid, ze_rows=rows, Ze_source=f'dilution {ZE_METHOD}')
    if both_ze:                      # benchmark : Ze par dilution N2 ET par substitution Ar
        keep, R['Ze_by_method'] = ZE_METHOD, {}
        for m in ('N2', 'Ar'):
            ZE_METHOD = m
            R['Ze_by_method'][m] = compute_ze(Tu, p, phi, R['Tad'], len(res['hist']))[1]
        ZE_METHOD = keep
    R['Le_eff_b'] = le_eff(R['Ze'], R['Le_O2_b'], R['Le_H2_b'], phi)
    R['Le_eff_u'] = le_eff(R['Ze'], R['Le_O2_u'], R['Le_H2_u'], phi)
    R['Le_eff'] = R['Le_eff_b'] if LE_STATE == 'burnt' else R['Le_eff_u']
    R['Ze_LeEff_m1'] = R['Ze'] * (R['Le_eff'] - 1.0)
    R['Ze_over_Pe'] = R['Ze'] / R['Pe']
    return R


# ==============================================================================================
# 4. RELATION DE DISPERSION LINEAIRE (Matalon-Cui-Bechtold 2003, notations de Howarth & Aspden 2022)
# ==============================================================================================
def dispersion_coeffs(sigma, lam_x, lam_val, n=200000):
    """omega_DL, B1, B2, B3. x = rho_u/rho de 1 a sigma ; lam(x) = lambda/lambda_u."""
    w0 = (np.sqrt(sigma ** 3 + sigma ** 2 - sigma) - sigma) / (sigma + 1.0)
    dx = (sigma - 1.0) / n
    xs = 1.0 + (sigma - 1.0) * (np.arange(n) + 0.5) / n
    lam = np.interp(xs, lam_x, lam_val)
    I1 = np.sum(lam / xs) * dx
    I2 = np.sum(lam) * dx
    I3 = np.sum(np.log((sigma - 1.0) / (xs - 1.0)) * lam / xs) * dx
    lam_s = float(np.interp(sigma, lam_x, lam_val))
    D = sigma + (sigma + 1.0) * w0
    B1 = sigma / (2 * D) * (sigma * (2 * w0 + sigma + 1.0) / (sigma - 1.0) * I1 + I2)
    B2 = sigma / (2 * D) * ((1.0 + w0) * (sigma + w0) / (sigma - 1.0) * I3)
    B3 = sigma / D * ((sigma - 1.0) * lam_s - I2)
    return w0, B1, B2, B3


def dispersion(R):
    """
    Adimensionne avec l_D = D_th,u / S_L et 1/(S_L/l_D) :
        omega~ = omega_DL k~ - [B1 + Ze (Le_eff - 1) B2 + Pr B3] k~^2 = omega_DL k~ + omega_2 k~^2
    omega_2 = -[...]  (parametre d'instabilite de Howarth & Aspden ; ce n'est PAS un taux de croissance :
    c'est le coefficient du terme en k^2). omega_2 > 0 <=> Le_eff < Le_c : le terme d'ordre 2 est
    destabilisant. Le_c = 1 - (B1 + Pr B3)/(Ze B2),  omega_2 = Ze B2 (Le_c - Le_eff).
    Cas omega_2 < 0 : coupure k_c = omega_DL / |omega_2| (pas de coupure si omega_2 >= 0).
    Conversion vers delta_L : k_bar = k delta_L = k~ (delta_L / l_D).
    """
    w0, B1, B2, B3 = dispersion_coeffs(R['sigma'], np.array(R['disp_x']), np.array(R['disp_lam']))
    Ze, Pr = R['Ze'], R['Pr_u']
    C = B1 + Ze * (R['Le_eff'] - 1.0) * B2 + Pr * B3
    om2 = -C
    lD = R['Dth_u'] / R['SL']
    r = R['delta_L'] / lD                                    # delta_L / l_D
    out = dict(omega_DL=w0, B1=B1, B2=B2, B3=B3, omega2=om2,
               Le_c=1.0 - (B1 + Pr * B3) / (Ze * B2), deltaL_over_lD=r)
    nan = float('nan')
    # I0 prevu par les correlations de H&A (Eq. 22) pour les deux regimes (le choix depend de Pi/Pi_c)
    out['I0_HA_exp'] = float(np.exp(0.057 * om2)) if om2 > 0 else 1.0
    out['I0_HA_lin'] = float(1.0 + 0.22 * om2) if om2 > 0 else 1.0
    if om2 < 0:
        kc = w0 * r / (-om2)                                  # k_c * delta_L  (k delta_L = k~ * delta_L/l_D)
        out.update(has_cutoff=True, kc_bar=kc, lambda_c_over_deltaL=2 * np.pi / kc,
                   lambda_m_over_deltaL=4 * np.pi / kc,
                   omega_max_bar=(w0 ** 2 / (4 * (-om2))) * r,   # omega_max * tau_L
                   lambda_x_over_deltaL=nan)
        out['valid'] = bool(out['lambda_m_over_deltaL'] > 2 * np.pi)
    else:
        out.update(has_cutoff=False, kc_bar=nan, lambda_c_over_deltaL=nan, lambda_m_over_deltaL=nan,
                   omega_max_bar=nan,
                   lambda_x_over_deltaL=2 * np.pi * om2 / (w0 * r) if om2 > 0 else nan)
        out['valid'] = bool(out['lambda_x_over_deltaL'] > 2 * np.pi) if om2 > 0 else True
    return out


def dispersion_curve(R, disp, k_bar_max=1.0, n=400):
    """omega * tau_L en fonction de k * delta_L (formule d'ordre 2, valable seulement pour k delta_L << 1)."""
    k = np.linspace(0.0, k_bar_max, n)
    r = disp['deltaL_over_lD']
    return k, disp['omega_DL'] * k + disp['omega2'] * k ** 2 / r


# ==============================================================================================
# 5. PREPARATION DNS (SORTIES) ET POST-TRAITEMENT DNS
# ==============================================================================================
def dns_setup(R):
    dL = R['delta_L']
    Lx, Ly, dx = DNS_LX_OVER_DELTA * dL, DNS_LY_OVER_DELTA * dL, dL / DNS_CELLS_PER_DELTA
    return dict(Lx_m=Lx, Ly_m=Ly, dx_m=dx, nelem_x=int(round(Lx / dx)), nelem_y=int(round(Ly / dx)),
                n_cells_total=int(round(Lx / dx)) * int(round(Ly / dx)), tau_L_s=R['tau_L'])


def forcing_design(R, Lx):
    out = []
    for Ka, Re in FORCING_TARGETS:
        delta = R['nu_u'] / R['SL']
        lt = delta * Re ** 0.75 / Ka ** 0.5
        up = Re * R['nu_u'] / lt
        out.append(dict(Ka=Ka, Re_t=Re, lt_m=lt, lt_over_deltaL=lt / R['delta_L'], u_prime_m_s=up,
                        TI=up / R['SL'], N_lt=Lx / lt))
    return out


def read_dns_runs(path):
    if not os.path.exists(path):
        raise SystemExit(f'Fichier {path} introuvable : cree-le (une ligne par run DNS).')
    with open(path, newline='') as fh:
        lines = [ln for ln in fh if ln.strip() and not ln.lstrip().startswith('#')]
    return [{k.strip(): (v.strip() if v is not None else '') for k, v in r.items()}
            for r in csv.DictReader(lines)]


def _num(s):
    return float(s) if s not in ('', None) else float('nan')


def ka_number(lt, up, SL, delta):
    return (lt / delta) ** -0.5 * (up / SL) ** 1.5


def dns_postprocess(run, R, disp):
    c = CASES[run['case']]
    Lx = c.get('Lx_DNS') or dns_setup(R)['Lx_m']
    SL, tau = R['SL'], R['tau_L']
    t, I_w, A = _num(run['t_phys_s']), _num(run['int_omega_H2']), _num(run['A_m'])
    Tmax = _num(run['T_max_K'])
    TI, N = _num(run.get('TI', '')), _num(run.get('N_lt', ''))
    out = dict(case=run['case'], run=run['run'], Lx_used_m=Lx)
    out['t_over_tauL'] = t / tau
    Sc = I_w / (R['rho_u'] * R['Y_H2_u'] * Lx)               # Sc = int(omega_dot_H2) / (rho_u Y_H2,u Lx)
    out['Sc_m_s'] = Sc
    out['Sc_over_SL'] = Sc / SL
    out['A_over_A0'] = A / Lx                                # A0 = Lx
    out['I0'] = out['Sc_over_SL'] / out['A_over_A0']
    out['T_max_K'] = Tmax
    out['overshoot_pct'] = 100.0 * (Tmax - R['Tad']) / R['Tad']
    out['theta_max'] = (Tmax - R['Tu']) / (R['Tad'] - R['Tu'])
    out['Ze_over_Pe'] = R['Ze_over_Pe']
    if not np.isnan(TI) and not np.isnan(N):
        SLi = c.get('SL_inj', SL)
        up, lt = TI * SLi, Lx / N
        out.update(TI_nominal=TI, N_lt=N, u_prime_m_s=up, lt_m=lt, TI_effective=up / SL,
                   lt_over_deltaL=lt / R['delta_L'],
                   lt_over_dx=c['n_cells_x'] / N, Re_t=up * lt / R['nu_u'],
                   Ka_nu=ka_number(lt, up, SL, R['nu_u'] / SL),
                   Ka_Dth=ka_number(lt, up, SL, R['Dth_u'] / SL),
                   Ka_nu_nominal=ka_number(lt, up, SLi, R['nu_u'] / SLi))
        out['Ka'] = out['Ka_nu'] if KA_DELTA == 'nu' else out['Ka_Dth']
        if disp['has_cutoff']:
            out['lt_over_lambda_m'] = lt / (disp['lambda_m_over_deltaL'] * R['delta_L'])
    return out


# ==============================================================================================
# 6. PROGRAMME PRINCIPAL
# ==============================================================================================
def _settings_key(name, spec, both_ze=False):
    return json.dumps(dict(v=4, kin=KIN_FILE, fuel=FUEL, ox=OXIDISER, transport=TRANSPORT, soret=SORET, both=both_ze,
                           width=WIDTH, tol=CONV_TOL, ztol=ZE_CONV_TOL, stages=STAGES, Tu=spec['Tu'],
                           p=spec['p'], phi=spec.get('phi', PHI), zem=ZE_METHOD, zed=ZE_N2_DELTAS,
                           zea=ZE_AR_FRACTIONS, ovr=ZE_OVERRIDE.get(name)), sort_keys=True)


def set_le_state(R):
    """Choisit Le_eff (gaz brules ou frais) sans recalculer la flamme : LE_STATE peut changer sans toucher au cache."""
    R['Le_eff'] = R['Le_eff_b'] if LE_STATE == 'burnt' else R['Le_eff_u']
    R['Ze_LeEff_m1'] = R['Ze'] * (R['Le_eff'] - 1.0)
    return R


def get_case(name, spec=None, force=False, both_ze=False):
    spec = spec or CASES[name]
    path = os.path.join(OUT_DIR, f'cache_{name}.json')
    key = _settings_key(name, spec, both_ze)
    if USE_CACHE and not force and os.path.exists(path):
        with open(path) as fh:
            cached = json.load(fh)
        if cached.get('key') == key:
            print(f'  (flamme 1D de {name} lue dans le cache : FORCE_RECALC = True pour recalculer)')
            return set_le_state(cached['R'])
    print(f'  calcul de la flamme 1D de {name} (convergence automatique ; plusieurs minutes) ...')
    R = compute_case(name, spec, both_ze)
    with open(path, 'w') as fh:
        json.dump(dict(key=key, R=R), fh)
    return set_le_state(R)


def print_case(name, R, disp, spec=None):
    c = spec or CASES[name]
    print('=' * 96)
    print(f'CAS {name} : Tu = {R["Tu"]:.0f} K, p = {R["p"]/1e5:.2f} bar, phi = {R["phi"]}, '
          f'transport = {TRANSPORT}, Soret = {SORET}')
    print(f'  S_L = {R["SL"]*100:.3f} cm/s   delta_L = {R["delta_L"]*1e6:.2f} um   tau_L = {R["tau_L"]*1e6:.3f} us   '
          f'sigma = {R["sigma"]:.3f}')
    print(f'  T_ad (equilibre) = {R["Tad"]:.1f} K   (T fin de domaine = {R["T_end"]:.1f} K)')
    print(f'  nu_u = {R["nu_u"]:.4g} m2/s   D_th,u = {R["Dth_u"]:.4g} m2/s   Pr = {R["Pr_u"]:.3f}   '
          f'Le_H2 = {R["Le_H2_u"]:.3f} (frais), {R["Le_H2_b"]:.3f} (brule)')
    print('  Convergence en maillage (critere : variation de S_L < {:.2%} quand la grille grossit) :'.format(CONV_TOL))
    for h in R['conv_hist']:
        ch = '     -   ' if np.isnan(h['change']) else f'{100*h["change"]:+8.3f} %'
        print(f'     criteres {tuple(h["criteres"])}  {h["npts"]:6d} pts   S_L = {h["SL"]*100:10.4f} cm/s   {ch}')
    print('     ->', 'CONVERGE' if R['converged'] else 'NON CONVERGE (grille maximale atteinte : resultats a prendre avec prudence)')
    print(f'  Ze = {R["Ze"]:.3f}  ({R["Ze_source"]}' +
          ('' if np.isnan(R['EoverR']) else f', E/R = {R["EoverR"]:.0f} K, residu max {R["Ze_resid"]:.1e}') + ')')
    print(f'  Le_eff = {R["Le_eff"]:.4f} ({LE_STATE})  [brule {R["Le_eff_b"]:.4f} / frais {R["Le_eff_u"]:.4f}]   '
          f'Ze(Le_eff-1) = {R["Ze_LeEff_m1"]:.3f}')
    print(f'  Pe (Rieth, Eq. 2) = {R["Pe"]:.4f}   [variante flux massique de l\'article : {R["Pe_massflux"]:.4f}]   '
          f'Ze/Pe = {R["Ze_over_Pe"]:.2f}')
    if R['ze_rows']:
        print('  Detail Ze :   dilution[%]  X_N2 melange   T_ad[K]   S_L[cm/s]   points (meme grille fine pour tous)')
        for r in R['ze_rows']:
            print(f'              {r["dilution_pct"]:+8.1f}   {r["X_N2_melange"]:11.5f}   {r["Tad"]:8.2f}   '
                  f'{r["SL_cm_s"]:9.3f}   {r["npts"]:6d}')
    print(f'  Dispersion : omega_DL = {disp["omega_DL"]:.4f}  B1 = {disp["B1"]:.3f}  B2 = {disp["B2"]:.3f}  '
          f'B3 = {disp["B3"]:.3f}')
    print(f'    Le_c = {disp["Le_c"]:.3f}   omega_2 = {disp["omega2"]:.3f}   '
          f'I0 (H&A) = {disp["I0_HA_exp"]:.2f} (regime exp.) / {disp["I0_HA_lin"]:.2f} (regime lineaire)')
    if disp['has_cutoff']:
        msg = (f'    omega_2 < 0 : coupure lambda_c = {disp["lambda_c_over_deltaL"]:.1f} delta_L, lambda_m = '
               f'{disp["lambda_m_over_deltaL"]:.1f} delta_L')
        if not disp['valid']:
            msg += '  -> HORS VALIDITE (lambda < 2 pi delta_L) : le modele ne dit rien d\'utile ici ; DNS lineaire necessaire.'
        print(msg)
    else:
        print('    omega_2 >= 0 : pas de coupure dans le modele d\'ordre 2 (valable seulement aux grandes longueurs d\'onde) ;'
              ' lambda_c, lambda_m -> DNS lineaire.')
    if name in CASES:
        s = dns_setup(R)
        print(f'  PREPARATION DNS (200/800/15) : Lx = {s["Lx_m"]*1e3:.4f} mm   Ly = {s["Ly_m"]*1e3:.4f} mm   '
              f'dx = {s["dx_m"]*1e6:.3f} um   {s["nelem_x"]} x {s["nelem_y"]} mailles ({s["n_cells_total"]/1e6:.1f} M)')
        print('  CONCEPTION DU FORCAGE (Lx de la DNS prevue = 200 delta_L) :  Ka  Re_t  l_t[um]  l_t/delta_L  u\'[m/s]  TI=u\'/S_L  N_lt=Lx/l_t')
        for d in forcing_design(R, s['Lx_m']):
            print(f'       {d["Ka"]:6.1f} {d["Re_t"]:5.0f} {d["lt_m"]*1e6:9.2f} {d["lt_over_deltaL"]:9.3f} {d["u_prime_m_s"]:9.3f} '
                  f'{d["TI"]:8.3f} {d["N_lt"]:9.2f}')
        lx = c.get('Lx_DNS')
        if lx:
            dx = lx / c['n_cells_x']
            print(f'  DNS deja faite : Lx = {lx*1e3:.4f} mm -> {lx/R["delta_L"]:.0f} delta_L converge, '
                  f'{R["delta_L"]/dx:.1f} mailles dans delta_L')


def print_benchmark(name, R, disp):
    ref = BENCH_CASES[name]['ref']
    print(f'  {name} (phi={R["phi"]}, p={R["p"]/1e5:.2f} bar, Tu={R["Tu"]:.0f} K)')
    for k in ('SL', 'delta_L'):
        v, m = ref[k], R[k]
        print(f'      {k:8s} publie = {v:10.4g}   outil = {m:10.4g}   ecart = {100*(m-v)/v:+7.1f} %')
    print(f'      Pr = {R["Pr_u"]:.3f}  sigma = {R["sigma"]:.3f}  B1 = {disp["B1"]:.3f}  B2 = {disp["B2"]:.3f}  B3 = {disp["B3"]:.3f}')
    pr, B1, B2, B3 = R['Pr_u'], disp['B1'], disp['B2'], disp['B3']
    S_ours = B1 + pr * B3
    print('      Combinaisons Ze / Le_eff (publie : ' + ', '.join(f'{k} = {v}' for k, v in ref.items() if k in ('Ze', 'Le_eff', 'Le_c', 'omega2', 'Pe')) + ')')
    print('        methode Ze  etat Le      Ze    Le_eff    Le_c   omega_2')
    for m, ze in R.get('Ze_by_method', {m0: R['Ze'] for m0 in [ZE_METHOD]}).items():
        for st, LO, LF in (('brule', R['Le_O2_b'], R['Le_H2_b']), ('frais', R['Le_O2_u'], R['Le_H2_u'])):
            le = le_eff(ze, LO, LF, R['phi'])
            lec = 1.0 - S_ours / (ze * B2)
            om2 = -(B1 + ze * (le - 1.0) * B2 + pr * B3)
            print(f'        {m:9s}  {st:6s}  {ze:7.2f}  {le:7.4f}  {lec:7.4f}  {om2:8.3f}')
    if 'Pe' in ref:
        print(f'      Pe       publie = {ref["Pe"]:10.4g}   outil (Rieth Eq. 2) = {R["Pe"]:10.4g}   variante flux massique = {R["Pe_massflux"]:10.4g}')
    if all(k in ref for k in ('Le_c', 'Le_eff', 'omega2')):
        # Q = Ze*B2 et S = B1 + Pr*B3 deduits UNIQUEMENT des trois valeurs publiees (omega_2 = Q (Le_c - Le_eff), Le_c = 1 - S/Q)
        Q = ref['omega2'] / (ref['Le_c'] - ref['Le_eff'])
        S = Q * (1.0 - ref['Le_c'])
        print(f'      Deduit des valeurs publiees : Ze*B2 = {Q:.2f}, B1+Pr*B3 = {S:.2f}   |   outil (Ze N2) : '
              f'Ze*B2 = {R["Ze"]*B2:.2f}, B1+Pr*B3 = {S_ours:.2f}')


def write_csv(path, rows):
    if not rows:
        return
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with open(path, 'w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=keys, restval='')
        w.writeheader()
        for r in rows:
            w.writerow({k: (f'{v:.6g}' if isinstance(v, float) else v) for k, v in r.items()})
    print(f'  ecrit : {path}')


def show_table(title, rows, cols):
    print('\n' + title)
    print(' '.join(f'{c:>13}' for c in cols))
    for r in rows:
        print(' '.join((f'{r[c]:>13.4g}' if isinstance(r.get(c), float) else f'{str(r.get(c, "")):>13}')
                        for c in cols))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('cases', nargs='*', default=None)
    ap.add_argument('--force', action='store_true')
    ap.add_argument('--benchmark', action='store_true')
    args, _ = ap.parse_known_args(argv if argv is not None else sys.argv[1:])    # tolere Spyder
    names = [n for n in (args.cases or CASES_TO_RUN) if n in CASES]
    force = args.force or FORCE_RECALC
    bench = args.benchmark or BENCHMARK
    os.makedirs(OUT_DIR, exist_ok=True)
    if SORET and TRANSPORT != 'multicomponent':
        print('ATTENTION : Soret active sans transport multicomponent ; Cantera peut refuser.')

    flames, disps = {}, {}
    for name in names:
        R = get_case(name, force=force)
        flames[name], disps[name] = R, dispersion(R)
        print_case(name, R, disps[name])

    if bench:
        print('=' * 96 + '\nBENCHMARK LITTERATURE (valeurs publiees vs outil)')
        for name, spec in BENCH_CASES.items():
            R = get_case(name, spec=spec, force=force, both_ze=True)
            d = dispersion(R)
            print_benchmark(name, R, d)
            row = {k: v for k, v in R.items() if not isinstance(v, (list, dict))}
            row.update({f'disp_{k}': v for k, v in d.items()})
            write_csv(os.path.join(OUT_DIR, f'bench_{name}.csv'), [row])

    flat = []
    for name, R in flames.items():
        row = {k: v for k, v in R.items() if k not in ('disp_x', 'disp_lam', 'ze_rows', 'conv_hist')}
        row.update({f'disp_{k}': v for k, v in disps[name].items()})
        row.update({f'dns_{k}': v for k, v in dns_setup(R).items()})
        flat.append(row)
    print()
    write_csv(os.path.join(OUT_DIR, 'flammes_1D.csv'), flat)
    write_csv(os.path.join(OUT_DIR, 'ze_detail.csv'),
              [dict(case=n, **r) for n, R in flames.items() for r in R['ze_rows']])
    for name, R in flames.items():
        k, w = dispersion_curve(R, disps[name])
        write_csv(os.path.join(OUT_DIR, f'dispersion_{name}.csv'),
                  [dict(k_bar=a, lambda_over_deltaL=(2 * np.pi / a if a > 0 else float('inf')), omega_bar=b)
                   for a, b in zip(k, w)])

    if os.path.exists(DNS_FILE):
        runs = [r for r in read_dns_runs(DNS_FILE) if r['case'] in flames]
        post = [dns_postprocess(r, flames[r['case']], disps[r['case']]) for r in runs]
        show_table('DNS : GRANDEURS NORMALISEES (flamme 1D convergee, T_ref = T_ad)', post,
                   ['case', 'run', 't_over_tauL', 'Sc_over_SL', 'A_over_A0', 'I0', 'overshoot_pct', 'theta_max'])
        show_table('FORCAGE', [r for r in post if 'Ka' in r],
                   ['case', 'run', 'TI_nominal', 'TI_effective', 'Ka_nu_nominal', 'Ka', 'Re_t', 'lt_over_dx',
                    'lt_over_deltaL'])
        print()
        write_csv(os.path.join(OUT_DIR, 'dns_postprocess.csv'), post)

    if PLOT:
        plot_dispersion(flames, disps)


def plot_dispersion(flames, disps):
    """Relation de dispersion omega(k) de chaque cas, style neutre :
    une couleur par cas (la même dans tous les supports), étiquette directe, zéro en gris."""
    import matplotlib.pyplot as plt
    try:
        import apstyle as ap
        ap.use('paper')
    except ImportError:
        ap = None
    colors = {'REF': 'black', 'HT': 'tab:orange', 'HP': 'tab:red', 'GT': 'tab:blue'}
    fig, ax = plt.subplots(figsize=(3.5, 2.4))
    ax.axhline(0, color='lightgrey', lw=0.8, zorder=0)
    for i, (name, R) in enumerate(flames.items()):
        k, w = dispersion_curve(R, disps[name])
        ax.plot(k, w, color=colors.get(name, ['tab:purple', 'tab:green'][i % 2]), label=name)
    ymin, ymax = ax.get_ylim()                         # close the y axis on a tick above the data
    t = np.asarray(ax.yaxis.get_major_locator().tick_values(ymin, ymax))
    ax.set_ylim(min(0.0, ymin), t[t >= ymax - 1e-12][0] if (t >= ymax - 1e-12).any() else ymax)
    if ap:
        ap.frame(ax, x=r'$k\,\delta_L$ [-]', y=r'$\omega\,\tau_L$ [-]')
        ap.label_lines(ax)
        ap.save(fig, os.path.join(OUT_DIR, 'dispersion'))
    else:
        ax.set_xlabel(r'$k\,\delta_L$ [-]'); ax.set_ylabel(r'$\omega\,\tau_L$ [-]'); ax.legend(frameon=False)
        fig.savefig(os.path.join(OUT_DIR, 'dispersion.pdf'))
    plt.show()

if __name__ == '__main__':
    main()
