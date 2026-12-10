#!/usr/bin/env python3
# =====================================================================================================
#  KINSCH_VALIDATION — validation of H2/air kinetic mechanisms against laminar flame speeds
#                      and ignition delay times
#  Version  : 2.0 (Spellbook)
#  Author   : Dr. Ir. Alessio Pappa — University of Mons (UMONS), Thermal Engineering & Combustion Unit
#  Licence  : MIT (see LICENSE at the root of the Spellbook repository)
#  Requires : Python >= 3.9, Cantera 3.x, numpy, pandas, matplotlib; optional local style package
#
#  What it does
#   1. computes S_L (free 1D flame, multicomponent transport + Soret) for every mechanism at the
#      conditions of the measurements in data/exp_h2_flame_speed.csv (results are cached);
#   2. computes error metrics: NRMSE, MAPE, signed bias, max error, reduced chi2, globally,
#      per dataset (equally weighted) and per equivalence-ratio range;
#   3. compares the mechanisms at a target point (e.g. 800 K, 4 bar, lean), with NOx @15 % O2 dry;
#   4. computes ignition delay times (IDT, adiabatic constant-volume reactor = ideal shock tube) at the
#      conditions of data/exp_h2_idt.csv and compares them in log space (IDT spans decades):
#      mean error factor, signed bias, worst factor, globally and in the strong-ignition range only;
#   5. ranks the mechanisms on S_L, on IDT and on both (sum of ranks);
#   6. plots the figures following the Spellbook art direction (detached axes, direct labels, colour roles).
#
#  Usage
#     python kinsch_validation.py              # computes what is missing from the caches, then plots
#     python kinsch_validation.py --plot-only  # re-plots from the caches only (instant)
#     python kinsch_validation.py --sl-only    # flame speeds only   (--idt-only: ignition delays only)
#
#  If you use this tool, cite the Spellbook and, above all, the authors of the mechanisms and of the data.
# =====================================================================================================
import argparse
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import cantera as ct

import warnings
warnings.filterwarnings('ignore', category=UserWarning)

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]

# ----------------------------------------------------------------------------
# 1) SETTINGS
# ----------------------------------------------------------------------------
MECH_DIR = REPO / 'schemes'                 # Spellbook YAML mechanisms
ct.add_directory(str(MECH_DIR))

# display name -> YAML file (missing mechanisms are skipped)
MECHS = {
    'GRI-Mech 3.0': 'gri30.yaml',            # shipped with Cantera
    'UCSD':         'ucsd.yaml',
    'Burke':        'burke.yaml',
    'Gotama':       'gotama.yaml',
    'Otomo':        'otomo.yaml',
    'Capurso':      'H2_pNOX_15_94_TC.yaml',
    'Mei':          'mei2021.yaml',
    'CRECK H2':     'creck_h2.yaml',
    'CRECK NH3':    'chem_LMR-R.yaml',
}

EXP_FILE = HERE / 'data' / 'exp_h2_flame_speed.csv'
CACHE_FILE = HERE / 'data' / 'sl_results_cache.csv'   # avoids recomputing everything
OUT_DIR = HERE / 'results'

OXIDIZER = 'O2:1, N2:3.76'
FUEL = 'H2:1'

TRANSPORT = 'multicomponent'   # 'mixture-averaged' (faster) or 'multicomponent'
SORET = True                   # recommended for lean H2 (needs multicomponent)
WIDTH = 0.03                   # m, initial domain

# Target point for the inter-mechanism comparison and NOx
TARGET_T = 800.0               # K
TARGET_P_BAR = 4.0             # bar
TARGET_PHIS = [0.3, 0.35, 0.4, 0.45, 0.5]

# Ignition delay times (IDT)
IDT_EXP_FILE = HERE / 'data' / 'exp_h2_idt.csv'
IDT_CACHE_FILE = HERE / 'data' / 'idt_results_cache.csv'
IDT_CRITERION = 'OH_slope'     # 'OH_slope': max d[OH]/dt (close to the OH* / pressure onset of shock tubes)
                               # 'OH_max'  : time of the OH peak (original UMONS script; later at high T)
                               # 'dTdt'    : max dT/dt
IDT_T_END = 0.1                # s, longest time integrated (no ignition before -> nan)
IDT_STRONG_T = 1100.0          # K: above it, ignition behind reflected shocks is volumetric ('strong') and
                               # a homogeneous reactor is a fair model; below it, hot spots and facility
                               # effects shorten the measured IDT (Baranyshyn et al. 2024). Ranking on T >= this.
IDT_CURVE_POINTS = 24          # temperatures per (P, phi) group for the smooth model curves
ASSUMED_IDT_REL_ERR = 0.20     # assumed uncertainty when err_rel is empty

NRMSE_MODE = 'mean'            # 'mean': RMSE / mean of data; 'range': RMSE / (max - min)
ASSUMED_REL_ERR = 0.10         # assumed uncertainty when err_cm_s is empty (None: exclude from chi2)
PHI_BINS = [0.0, 0.4, 0.5, 0.7, 1.0, 10.0]
N_HIGHLIGHT = 3                # unused, kept for compatibility

# ----------------------------------------------------------------------------
# 2) FONCTIONS DE CALCUL
# ----------------------------------------------------------------------------
def load_mechs():
    """Charge les schémas disponibles, ignore ceux dont le fichier est introuvable."""
    available = {}
    for name, fname in MECHS.items():
        try:
            gas = ct.Solution(fname)
            available[name] = fname
            print(f'[OK]   {name:14s} {gas.n_species:4d} espèces, '
                  f'{gas.n_reactions:5d} réactions ({fname})')
        except Exception as exc:
            print(f'[SKIP] {name:14s} {fname} : {str(exc).splitlines()[0][:80]}')
    return available


def flame_speed(fname, T, P_bar, phi, want_composition=False):
    """S_L en cm/s (et composition de sortie si demandé). None si échec."""
    gas = ct.Solution(fname, transport_model=TRANSPORT)
    gas.set_equivalence_ratio(phi, FUEL, OXIDIZER)
    gas.TP = T, P_bar * 1e5
    f = ct.FreeFlame(gas, width=WIDTH)
    f.transport_model = TRANSPORT
    if SORET and TRANSPORT == 'multicomponent':
        f.soret_enabled = True
    f.set_refine_criteria(ratio=3, slope=0.05, curve=0.1, prune=0.01)
    try:
        f.solve(loglevel=0, auto=True)
    except Exception as exc:
        print(f'      échec {fname} T={T} P={P_bar} phi={phi}: '
              f'{str(exc).splitlines()[0][:70]}')
        return (None, None) if want_composition else None
    sl = float(f.velocity[0]) * 100.0
    if not want_composition:
        return sl
    X = {sp: f.X[gas.species_index(sp), -1] for sp in gas.species_names
         if sp in ('NO', 'NO2', 'N2O', 'H2O', 'O2')}
    return sl, X


def nox_15pct_o2_dry(X):
    """Convertit les fractions molaires de sortie en ppmvd corrigées à 15 % O2."""
    xh2o = X.get('H2O', 0.0)
    o2_dry = X.get('O2', 0.0) / (1.0 - xh2o) * 100.0     # % O2 sec
    corr = (20.9 - 15.0) / (20.9 - o2_dry)
    out = {}
    for sp in ('NO', 'NO2', 'N2O'):
        if sp in X:
            out[sp] = X[sp] / (1.0 - xh2o) * 1e6 * corr
    return out


def _phase(r):
    return getattr(r, 'phase', None) or r.thermo


def ignition_delay(fname, T, P_bar, phi, criterion=None, curves=False):
    """IDT in microseconds of an adiabatic constant-volume reactor (ideal shock tube). nan if no ignition.

    Adaptive time stepping (ReactorNet.step) instead of a fixed dt: accurate at high T (IDT of a few
    microseconds) and fast at low T (milliseconds). Integration stops shortly after ignition."""
    criterion = criterion or IDT_CRITERION
    gas = ct.Solution(fname)
    gas.TP = T, P_bar * 1e5
    gas.set_equivalence_ratio(phi, FUEL, OXIDIZER)
    try:
        r = ct.IdealGasReactor(gas, clone=False)
    except TypeError:                                   # Cantera < 3.2
        r = ct.IdealGasReactor(gas)
    net = ct.ReactorNet([r])
    iOH = gas.species_index('OH')
    t, X, Tr = [0.0], [_phase(r).X[iOH]], [r.T]
    t_ign = None
    while net.time < IDT_T_END:
        net.step()
        t.append(net.time); X.append(_phase(r).X[iOH]); Tr.append(r.T)
        if t_ign is None and r.T > T + 200.0:
            t_ign = net.time
        if t_ign is not None and net.time > 1.5 * t_ign:
            break
    if t_ign is None:
        return np.nan
    t, X, Tr = np.array(t), np.array(X), np.array(Tr)
    if criterion == 'OH_max':
        k = int(np.argmax(X))
    elif criterion == 'dTdt':
        k = int(np.argmax(np.gradient(Tr, t)))
    else:
        k = int(np.argmax(np.gradient(X, t)))
    return float(t[k] * 1e6)


def compute_idt_metrics(sim, exp, rel_err):
    """Metrics in log space (IDT spans several decades).

    factor_mean : 10^mean|log10(sim/exp)|  -> 1.25 means 'within 25 % on average'
    bias_%      : 10^mean(log10(sim/exp)) - 1 ; > 0 the mechanism ignites too late
    factor_max  : worst factor between simulation and measurement
    MAPE_%      : mean relative error (as for S_L, for comparison only)
    chi2_red    : mean of (log(sim/exp)/log(1+err))^2 ; ~1 = within the error bars"""
    sim, exp, rel_err = (np.asarray(v, float) for v in (sim, exp, rel_err))
    ok = np.isfinite(sim) & (sim > 0)
    n_noign = int((~ok).sum())
    sim, exp, rel_err = sim[ok], exp[ok], rel_err[ok]
    if not len(sim):
        return {'N': 0, 'no_ignition': n_noign, 'factor_mean': np.nan, 'bias_%': np.nan, 'factor_max': np.nan,
                'MAPE_%': np.nan, 'chi2_red': np.nan}
    lr = np.log10(sim / exp)
    return {
        'N': len(sim),
        'no_ignition': n_noign,
        'factor_mean': 10 ** np.mean(np.abs(lr)),
        'bias_%': 100 * (10 ** np.mean(lr) - 1),
        'factor_max': 10 ** np.max(np.abs(lr)),
        'MAPE_%': 100 * np.mean(np.abs(sim - exp) / exp),
        'chi2_red': np.mean((lr / np.log10(1 + rel_err)) ** 2),
    }


def nrmse(sim, exp, mode='mean'):
    """RMSE normalisée. mode='mean' : / moyenne des mesures ; 'range' : / (max-min)."""
    sim, exp = np.asarray(sim, float), np.asarray(exp, float)
    rmse = np.sqrt(np.mean((sim - exp) ** 2))
    norm = exp.mean() if mode == 'mean' else (exp.max() - exp.min())
    return rmse / norm if norm > 0 else np.nan


def compute_metrics(sim, exp, sigma):
    """Métriques d'erreur entre simulation et expérience.

    NRMSE_%   : RMSE normalisée (voir NRMSE_MODE)
    MAPE_%    : erreur relative moyenne en valeur absolue (précision)
    biais_%   : erreur relative moyenne signée (>0 : le schéma surestime S_L)
    err_max_% : plus grande erreur relative (repère les conditions où le schéma décroche)
    chi2_red  : chi2 réduit, moyenne de ((sim-exp)/sigma)^2 ; ~1 = accord dans la barre d'erreur
    """
    sim, exp, sigma = (np.asarray(v, float) for v in (sim, exp, sigma))
    rel = (sim - exp) / exp
    ok = np.isfinite(sigma) & (sigma > 0)
    return {
        'N': len(sim),
        'NRMSE_%': 100 * nrmse(sim, exp, NRMSE_MODE),
        'MAPE_%': 100 * np.mean(np.abs(rel)),
        'biais_%': 100 * np.mean(rel),
        'err_max_%': 100 * np.max(np.abs(rel)),
        'chi2_red': np.mean(((sim - exp)[ok] / sigma[ok]) ** 2) if ok.any() else np.nan,
    }



# ----------------------------------------------------------------------------
# 3) FIGURES
# ----------------------------------------------------------------------------
try:
    import apstyle as ap
except ImportError:                                   # optional local style package, not distributed
    ap = None

INK, INDIGO, ORANGE, ROSE, GRIS, GRIS_CLAIR = 'black', 'tab:blue', 'tab:orange', 'tab:red', 'grey', 'lightgrey'
if ap is not None:   # optional local style package: use its palette
    INK, INDIGO, ORANGE, ROSE, GRIS, GRIS_CLAIR = ap.ink, ap.indigo, ap.orange, ap.rose, ap.gris, ap.gris_clair
MARKERS = ['o', 's', '^', 'D', 'v', 'P']


def _style():
    if ap:
        ap.use('paper')
    else:
        plt.rcParams.update({'axes.spines.top': False, 'axes.spines.right': False, 'axes.grid': False,
                             'legend.frameon': False, 'mathtext.fontset': 'cm', 'font.family': 'serif'})


def _frame(ax, x, y):
    if ap:
        ap.frame(ax, x=x, y=y)
    else:
        ax.set_xlabel(x); ax.set_ylabel(y)


def _save(fig, name):
    OUT_DIR.mkdir(exist_ok=True)
    if ap:
        ap.save(fig, str(OUT_DIR / name))
    else:
        fig.savefig(OUT_DIR / f'{name}.pdf', bbox_inches='tight', pad_inches=0.05)
        fig.savefig(OUT_DIR / f'{name}.png', dpi=300, bbox_inches='tight', pad_inches=0.05)


def plot_sl_comparison(exp, mechs, ranking, reference='GRI-Mech 3.0'):
    """One panel per (T, P). Message: the best mechanism (orange) against the historical reference
    (ink); the other mechanisms in light grey give the envelope. Data as hollow symbols, one shape per source."""
    _style()
    best = ranking[0]
    hl = {best: ORANGE}
    if reference in mechs and reference != best:
        hl[reference] = INK
    others = [m for m in mechs if m not in hl]
    groups = list(exp.groupby([exp.T_K.round(0), exp.P_bar.round(2)]))
    n = len(groups)
    width = (ap.WIDTH['paper_2col'] if ap else 7.2)
    fig, axes = plt.subplots(1, n, figsize=(width, 2.9), sharey=True, squeeze=False)
    fig.subplots_adjust(wspace=0.25)
    axes = axes.ravel()
    datasets = sorted(exp.dataset.unique())
    mk = dict(zip(datasets, MARKERS))
    fs = plt.rcParams['font.size']
    for k, (ax, ((T, P), g)) in enumerate(zip(axes, groups)):
        for mech in others:
            gm = g.dropna(subset=[mech]).sort_values('phi')
            ax.plot(gm.phi, gm[mech], color=GRIS_CLAIR, lw=1.0, zorder=1, label='_ctx')
        for mech, c in hl.items():
            gm = g.dropna(subset=[mech]).sort_values('phi')
            ax.plot(gm.phi, gm[mech], color=c, zorder=3, label=mech)
        for ds, gd in g.groupby('dataset'):
            ax.plot(gd.phi, gd.SL_cm_s, ls='none', marker=mk[ds], ms=4.5, mfc='white', mec=INK,
                    mew=1.0, zorder=4, clip_on=False, label='_' + ds)
        ax.text(0.5, 1.08, rf'$T_u={T:.0f}$ K, $p={P:g}$ bar', transform=ax.transAxes, ha='center',
                color=INK, fontsize=fs)
        if ap:
            ap.ticks(ax, x=[0.3, 0.5, 0.7, 1.0], y=[0, 100, 200], xlabels=['0.3', '0.5', '0.7', '1'])
        _frame(ax, r'$\phi$ [-]', r'$S_L$ [cm/s]' if k == 0 else None)
        if k > 0:
            ax.spines['left'].set_visible(False); ax.tick_params(left=False, labelleft=False)
        if k == n - 1 and ap:
            ap.label_lines(ax, lines=[l for l in ax.get_lines() if l.get_label() in hl])
            ax.annotate(f'{len(others)} other mechanisms', xy=(0.86, 0.42), xycoords='axes fraction',
                        color=GRIS, fontsize=fs * 0.8, ha='left')
        y0 = 0.93
        for ds in sorted(g.dataset.unique()):
            ax.plot([0.04], [y0], transform=ax.transAxes, marker=mk[ds], ms=4.5, mfc='white', mec=INK,
                    ls='none', clip_on=False, label='_leg')
            ax.text(0.08, y0, ds, transform=ax.transAxes, va='center', color=GRIS, fontsize=fs * 0.8)
            y0 -= 0.085
    _save(fig, 'SL_comparison')
    return fig


def plot_ranking(table):
    """Mechanism ranking: equally weighted MAPE (one value per mechanism, the best in orange)."""
    _style()
    t = table.sort_values('MAPE_équipond_%', ascending=False)
    fig, ax = plt.subplots(figsize=((ap.WIDTH['paper_1col'] if ap else 3.5), 0.22 * len(t) + 0.6))
    y = np.arange(len(t))
    best = t.index[-1]
    for yi, (name, v) in zip(y, t['MAPE_équipond_%'].items()):
        c = ORANGE if name == best else INDIGO
        ax.plot([0, v], [yi, yi], color=GRIS_CLAIR, lw=1.0, zorder=1)
        ax.plot([v], [yi], 'o', color=c, ms=5, zorder=2)
        ax.text(v + 0.03 * t['MAPE_équipond_%'].max() + 0.5, yi, f'{v:.1f} %', va='center', color=c, fontsize=plt.rcParams['font.size'] * 0.85)
    ax.set_yticks(y, list(t.index))
    ax.set_ylim(-0.9, len(t) - 0.4)
    ax.tick_params(axis='y', length=0)
    ax.spines['left'].set_visible(False)
    xmax = float(np.ceil(t['MAPE_équipond_%'].max() / 10) * 10)
    if ap:
        ap.ticks(ax, x=[0, xmax / 2, xmax])
        ap.labels(ax, x='MAPE [%]')
    else:
        ax.set_xlabel('MAPE [%]')
    _save(fig, 'SL_ranking')
    return fig


def plot_target(tgt):
    """Target point: median S_L(phi) over the mechanisms, with the inter-mechanism envelope as a band."""
    _style()
    piv = tgt.pivot(index='phi', columns='schéma', values='SL_cm_s')
    fig, ax = plt.subplots(figsize=((ap.WIDTH['paper_1col'] if ap else 3.5), 2.4))
    ax.fill_between(piv.index, piv.min(axis=1), piv.max(axis=1), color=GRIS_CLAIR, alpha=0.7, lw=0)
    ax.plot(piv.index, piv.median(axis=1), color=INDIGO, label='median of mechanisms')
    _frame(ax, r'$\phi$ [-]', r'$S_L$ [cm/s]')
    ax.set_title(rf'H$_2$/air, {TARGET_T:.0f} K, {TARGET_P_BAR:g} bar', loc='left',
                 fontsize=plt.rcParams['font.size'], color=INK)
    if ap:
        ap.label_lines(ax)
    _save(fig, 'SL_target_condition')
    return fig


def plot_idt_comparison(idt_exp, curves, mechs, ranking, reference='GRI-Mech 3.0'):
    """One panel per (P, phi): log IDT vs 1000/T. Best mechanism (on the strong-ignition range) in orange,
    GRI-Mech 3.0 in ink, the others in light grey; measurements as hollow squares; the strong-ignition
    range is shaded."""
    _style()
    best = ranking[0]
    hl = {best: ORANGE}
    if reference in mechs and reference != best:
        hl[reference] = INK
    others = [m for m in mechs if m not in hl]
    groups = list(idt_exp.groupby([idt_exp.P_bar.round(2), idt_exp.phi.round(3)]))
    n = len(groups)
    width = (ap.WIDTH['paper_2col'] if ap else 7.2)
    fig, axes = plt.subplots(1, n, figsize=(width, 2.9), sharey=True, squeeze=False)
    fig.subplots_adjust(wspace=0.4)
    axes = axes.ravel()
    fs = plt.rcParams['font.size']
    from matplotlib.ticker import LogFormatterMathtext, LogLocator, NullLocator
    for k, (ax, ((P, phi), g)) in enumerate(zip(axes, groups)):
        c = curves[(curves.P_bar.round(2) == P) & (curves.phi.round(3) == phi)]
        ax.axvspan(0.6, 1000.0 / IDT_STRONG_T, color=GRIS_CLAIR, alpha=0.25, lw=0, zorder=0)
        for mech in others:
            cm = c[c.mech == mech].sort_values('T_K')
            ax.plot(1000 / cm.T_K, cm.IDT_us, color=GRIS_CLAIR, lw=1.0, zorder=1)
        for mech, col in hl.items():
            cm = c[c.mech == mech].sort_values('T_K')
            ax.plot(1000 / cm.T_K, cm.IDT_us, color=col, zorder=3, label=mech)
        ax.plot(1000 / g.T_K, g.IDT_us, ls='none', marker='s', ms=4.5, mfc='white', mec=INK, mew=1.0,
                zorder=4, clip_on=False)
        ax.set_yscale('log')
        ax.set_ylim(1, 2e4)
        ax.set_xlim(0.6, 1.35)
        ax.yaxis.set_major_locator(LogLocator(base=10, numticks=6))
        ax.yaxis.set_major_formatter(LogFormatterMathtext())
        ax.yaxis.set_minor_locator(NullLocator())
        ax.text(0.5, 1.08, rf'$p={P:g}$ bar, $\phi={phi:g}$', transform=ax.transAxes, ha='center',
                color=INK, fontsize=fs)
        _frame(ax, r'$1000/T$ [K$^{-1}$]' if k == n - 1 else None, r'IDT [$\mu$s]' if k == 0 else None)
        if ap:
            ax._ap_kind = 'log'
        if k > 0:
            ax.spines['left'].set_visible(False)
            ax.tick_params(which='both', left=False, labelleft=False)
        ax.text(0.02, 0.95, f'strong ignition\n$T>{IDT_STRONG_T:.0f}$ K', transform=ax.transAxes, va='top',
                color=GRIS, fontsize=fs * 0.75)
        if k == 0:
            y0 = 0.30
            for mech, col in hl.items():
                tag = ' (best, $T>%.0f$ K)' % IDT_STRONG_T if mech == best else ''
                ax.text(0.98, y0, mech + tag, transform=ax.transAxes, ha='right', color=col, fontsize=fs * 0.85)
                y0 -= 0.085
            ax.text(0.98, y0, f'{len(others)} other mechanisms', transform=ax.transAxes, ha='right',
                    color=GRIS, fontsize=fs * 0.8)
            ax.text(0.98, y0 - 0.085, '□  Baranyshyn et al. (2024)', transform=ax.transAxes, ha='right',
                    color=INK, fontsize=fs * 0.8)
    _save(fig, 'IDT_comparison')
    return fig


def plot_idt_ranking(table):
    """Ranking on the strong-ignition range: mean error factor (1 = perfect)."""
    _style()
    t = table.sort_values('factor_mean', ascending=False)
    fig, ax = plt.subplots(figsize=((ap.WIDTH['paper_1col'] if ap else 3.5), 0.22 * len(t) + 0.6))
    y = np.arange(len(t))
    best = t.index[-1]
    vals = (t['factor_mean'] - 1) * 100
    for yi, (name, v) in zip(y, vals.items()):
        c = ORANGE if name == best else INDIGO
        ax.plot([0, v], [yi, yi], color=GRIS_CLAIR, lw=1.0, zorder=1)
        ax.plot([v], [yi], 'o', color=c, ms=5, zorder=2)
        ax.text(v + 0.03 * vals.max() + 0.5, yi, f'{v:.0f} %', va='center', color=c,
                fontsize=plt.rcParams['font.size'] * 0.85)
    ax.set_yticks(y, list(t.index))
    ax.set_ylim(-0.9, len(t) - 0.4)
    ax.tick_params(axis='y', length=0)
    ax.spines['left'].set_visible(False)
    xmax = float(np.ceil(vals.max() / 10) * 10)
    lab = rf'mean IDT error, $T>{IDT_STRONG_T:.0f}$ K [%]'
    if ap:
        ap.ticks(ax, x=[0, xmax / 2, xmax])
        ap.labels(ax, x=lab)
    else:
        ax.set_xlabel(lab)
    _save(fig, 'IDT_ranking')
    return fig


# ----------------------------------------------------------------------------
# 4) MAIN PROGRAM
# ----------------------------------------------------------------------------
def load_exp():
    exp = pd.read_csv(EXP_FILE, comment='#')
    if 'err_cm_s' not in exp.columns:
        exp['err_cm_s'] = np.nan
    exp['err_cm_s'] = pd.to_numeric(exp['err_cm_s'], errors='coerce')
    exp['sigma_cm_s'] = exp['err_cm_s'].where(exp['err_cm_s'] > 0)
    exp['sigma_used'] = exp['sigma_cm_s']
    if ASSUMED_REL_ERR is not None and len(exp):
        exp['sigma_used'] = exp['sigma_cm_s'].fillna(ASSUMED_REL_ERR * exp['SL_cm_s'])
    return exp


def metrics_tables(exp, mechs):
    exp['zone_phi'] = pd.cut(exp['phi'], PHI_BINS)
    rows, by_ds, by_zone = [], [], []
    for mech in mechs:
        ok = exp.dropna(subset=[mech])
        if not len(ok):
            continue
        g = compute_metrics(ok[mech], ok.SL_cm_s, ok.sigma_used)
        per_ds = {}
        for ds, d in ok.groupby('dataset'):
            per_ds[ds] = compute_metrics(d[mech], d.SL_cm_s, d.sigma_used)
            by_ds.append({'schéma': mech, 'dataset': ds, **per_ds[ds]})
        g['MAPE_équipond_%'] = np.mean([p['MAPE_%'] for p in per_ds.values()])
        chis = [p['chi2_red'] for p in per_ds.values() if np.isfinite(p['chi2_red'])]
        g['chi2_équipond'] = np.mean(chis) if chis else np.nan
        rows.append({'schéma': mech, **g})
        for zone, d in ok.groupby('zone_phi', observed=True):
            by_zone.append({'schéma': mech, 'zone_phi': str(zone),
                            **compute_metrics(d[mech], d.SL_cm_s, d.sigma_used)})
    table = pd.DataFrame(rows).set_index('schéma').sort_values('MAPE_équipond_%')
    return table, pd.DataFrame(by_ds), pd.DataFrame(by_zone)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plot-only', action='store_true', help='re-plot from the caches, no computation')
    parser.add_argument('--sl-only', action='store_true', help='laminar flame speeds only')
    parser.add_argument('--idt-only', action='store_true', help='ignition delay times only')
    args = parser.parse_args()
    OUT_DIR.mkdir(exist_ok=True)
    sl_table = idt_table = None
    if not args.idt_only:
        sl_table = run_sl(args)
    if not args.sl_only:
        idt_table = run_idt(args)
    if sl_table is not None and idt_table is not None:
        both = pd.DataFrame({'SL_MAPE_%': sl_table['MAPE_équipond_%'],
                             'IDT_factor_strong': idt_table['factor_mean']}).dropna()
        both['rank_SL'] = both['SL_MAPE_%'].rank()
        both['rank_IDT'] = both['IDT_factor_strong'].rank()
        both['rank_sum'] = both.rank_SL + both.rank_IDT
        both = both.sort_values(['rank_sum', 'SL_MAPE_%'])
        both.to_csv(OUT_DIR / 'ranking_SL_IDT.csv')
        print('\n=== Overall ranking (sum of the S_L and IDT ranks) ===')
        print(both.round(3).to_string())
    print(f'\nResults and figures in {OUT_DIR}')


def run_idt(args):
    """Ignition delay times: cache, metrics, figures. Returns the metrics table (strong-ignition range)."""
    if not IDT_EXP_FILE.exists():
        print(f'No {IDT_EXP_FILE.name}: IDT skipped.')
        return None
    exp = pd.read_csv(IDT_EXP_FILE, comment='#')
    exp['err_rel'] = pd.to_numeric(exp.get('err_rel'), errors='coerce').fillna(ASSUMED_IDT_REL_ERR)
    cache = (pd.read_csv(IDT_CACHE_FILE) if IDT_CACHE_FILE.exists()
             else pd.DataFrame(columns=['mech', 'T_K', 'P_bar', 'phi', 'criterion', 'IDT_us']))
    mechs = list(MECHS) if args.plot_only else list(load_mechs())
    if args.plot_only:
        mechs = [m for m in mechs if m in set(cache.mech)]

    def get_idt(mech, T, P, phi):
        m = cache[(cache.mech == mech) & np.isclose(cache.T_K, T) & np.isclose(cache.P_bar, P)
                  & np.isclose(cache.phi, phi) & (cache.criterion == IDT_CRITERION)]
        if len(m):
            return float(m.IDT_us.iloc[0])
        if args.plot_only:
            return np.nan
        try:
            v = ignition_delay(MECHS[mech], T, P, phi)
        except Exception as exc:
            print(f'      IDT failed {mech} T={T}: {str(exc).splitlines()[0][:70]}')
            v = np.nan
        cache.loc[len(cache)] = [mech, T, P, phi, IDT_CRITERION, v]
        return v

    t0 = time.time()
    rows = []
    for mech in mechs:
        exp[mech] = [get_idt(mech, r.T_K, r.P_bar, r.phi) for r in exp.itertuples()]
        for (P, phi), g in exp.groupby(['P_bar', 'phi']):
            for T in np.linspace(g.T_K.min() * 0.97, g.T_K.max() * 1.03, IDT_CURVE_POINTS):
                rows.append(dict(mech=mech, P_bar=P, phi=phi, T_K=T, IDT_us=get_idt(mech, round(T, 1), P, phi)))
        if not args.plot_only:
            cache.to_csv(IDT_CACHE_FILE, index=False)
        print(f'  IDT {mech:14s} ok ({time.time() - t0:.0f} s)')
    curves = pd.DataFrame(rows)

    def table_for(sub):
        out = []
        for mech in mechs:
            per_ds = [compute_idt_metrics(d[mech], d.IDT_us, d.err_rel) for _, d in sub.groupby(['dataset', 'P_bar', 'phi'])]
            g = compute_idt_metrics(sub[mech], sub.IDT_us, sub.err_rel)
            g['factor_mean_equal'] = 10 ** np.nanmean([np.log10(p['factor_mean']) for p in per_ds])
            out.append({'schéma': mech, **g})
        return pd.DataFrame(out).set_index('schéma')

    strong = exp[exp.T_K >= IDT_STRONG_T]
    t_strong = table_for(strong).sort_values('factor_mean')
    t_all = table_for(exp).loc[t_strong.index]
    print(f'\n=== IDT metrics, strong-ignition range T >= {IDT_STRONG_T:.0f} K (criterion {IDT_CRITERION}) ===')
    print(t_strong.round(3).to_string())
    print('\n=== IDT metrics, all temperatures ===')
    print(t_all.round(3).to_string())
    t_strong.to_csv(OUT_DIR / 'idt_metrics_strong.csv')
    t_all.to_csv(OUT_DIR / 'idt_metrics_all.csv')
    exp.to_csv(OUT_DIR / 'idt_exp_vs_sim.csv', index=False)
    curves.to_csv(OUT_DIR / 'idt_curves.csv', index=False)
    plot_idt_comparison(exp, curves, mechs, list(t_strong.index))
    plot_idt_ranking(t_strong)
    return t_strong


def run_sl(args):
    """Laminar flame speeds: cache, metrics, figures, target point. Returns the metrics table."""

    exp = load_exp()
    cache = (pd.read_csv(CACHE_FILE) if CACHE_FILE.exists()
             else pd.DataFrame(columns=['mech', 'T_K', 'P_bar', 'phi', 'SL_cm_s']))
    mechs = list(MECHS) if args.plot_only else list(load_mechs())
    if args.plot_only:
        mechs = [m for m in mechs if m in set(cache.mech)]
    if not mechs:
        raise SystemExit('No mechanism: check schemes/ or the cache.')

    def get_sl(mech, T, P, phi):
        m = cache[(cache.mech == mech) & np.isclose(cache.T_K, T)
                  & np.isclose(cache.P_bar, P) & np.isclose(cache.phi, phi)]
        if len(m):
            return float(m.SL_cm_s.iloc[0])
        if args.plot_only:
            return None
        sl = flame_speed(MECHS[mech], T, P, phi)
        if sl is not None:
            cache.loc[len(cache)] = [mech, T, P, phi, sl]
            cache.to_csv(CACHE_FILE, index=False)
        return sl

    points = exp[['T_K', 'P_bar', 'phi']].drop_duplicates().reset_index(drop=True)
    print(f'{len(points)} conditions x {len(mechs)} mechanisms')
    t0 = time.time()
    for mech in mechs:
        exp[mech] = np.nan
        for _, p in points.iterrows():
            sl = get_sl(mech, p.T_K, p.P_bar, p.phi)
            msk = np.isclose(exp.T_K, p.T_K) & np.isclose(exp.P_bar, p.P_bar) & np.isclose(exp.phi, p.phi)
            exp.loc[msk, mech] = sl if sl is not None else np.nan
        print(f'  {mech:14s} ok ({time.time() - t0:.0f} s)')

    table, df_ds, df_zone = metrics_tables(exp, mechs)
    pd.set_option('display.width', 220); pd.set_option('display.max_columns', 30)
    print('\n=== Global metrics (sorted by MAPE equally weighted per dataset) ===')
    print(table.round(2).to_string())
    print('\n=== MAPE (%) per equivalence-ratio range ===')
    print(df_zone.pivot(index='schéma', columns='zone_phi', values='MAPE_%').round(1).to_string())

    OUT_DIR.mkdir(exist_ok=True)
    table.to_csv(OUT_DIR / 'metrics_summary.csv')
    df_ds.to_csv(OUT_DIR / 'metrics_by_dataset.csv', index=False)
    df_zone.to_csv(OUT_DIR / 'metrics_by_phi_zone.csv', index=False)
    exp.to_csv(OUT_DIR / 'exp_vs_sim.csv', index=False)

    plot_sl_comparison(exp, mechs, list(table.index))
    plot_ranking(table)

    if not args.plot_only:
        res = []
        for mech in mechs:
            for phi in TARGET_PHIS:
                sl, X = flame_speed(MECHS[mech], TARGET_T, TARGET_P_BAR, phi, want_composition=True)
                r = {'schéma': mech, 'phi': phi, 'SL_cm_s': sl}
                if X is not None:
                    r.update({f'{sp}_ppmvd@15%O2': v for sp, v in nox_15pct_o2_dry(X).items()})
                res.append(r)
        tgt = pd.DataFrame(res)
        tgt.to_csv(OUT_DIR / 'target_condition.csv', index=False)
        plot_target(tgt)
    return table


if __name__ == '__main__':
    main()
