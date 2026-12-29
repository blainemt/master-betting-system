"""Exp 184 shared typed-rho Gaussian copula (IDEA-237 paper set). Read-only on engine.sim.nearest_psd. Spec exp184_SPEC_exploratory.md."""
import math
import numpy as np
from scipy.stats import norm, multivariate_normal
import sys
sys.path.insert(0, '/workspace/master-betting')
from engine.sim import nearest_psd

SP = {frozenset(('pts', 'tpm')): 0.65, frozenset(('pts', 'reb')): 0.30, frozenset(('ast', 'pts')): 0.23,
      frozenset(('ast', 'reb')): 0.20, frozenset(('ast', 'tpm')): 0.14, frozenset(('reb', 'tpm')): 0.10}
SP_FALLBACK = 0.286
TM_S, TM_D, OP_S, OP_D = 0.00, 0.045, 0.025, 0.00
OLD = 0.1196
NBA = {'KXNBAPTS': 'pts', 'KXNBAREB': 'reb', 'KXNBAAST': 'ast', 'KXNBA3PT': 'tpm'}

def parse_leg(ticker, side=None):
    p = str(ticker).split('-'); ser, game = p[0], (p[1] if len(p) > 1 else None)
    subj = p[2] if len(p) > 2 else None; stat = NBA.get(ser)
    teams = (game[:3], game[3:6]) if game and len(game) == 6 else (None, None)
    team = None
    if subj and teams[0] and subj.startswith(teams[0]): team = teams[0]
    elif subj and teams[1] and subj.startswith(teams[1]): team = teams[1]
    opp = (teams[1] if team == teams[0] else teams[0]) if team and teams[0] and teams[1] else None
    return dict(ticker=ticker, side=side, ser=ser, game=game, subj=subj, stat=stat, team=team, opp=opp, nba=stat is not None)

def pair_rho(a, b, flat=False):
    if a['game'] is None or b['game'] is None or a['game'] != b['game']: return 0.0, 'XG'
    if flat: return OLD, 'FLAT'
    if not (a['nba'] and b['nba']): return OLD, 'OLD'
    same_stat = a['stat'] is not None and a['stat'] == b['stat']
    if a['subj'] and b['subj'] and a['subj'] == b['subj']:
        if same_stat: return 1.0, 'LAD'
        return SP.get(frozenset((a['stat'], b['stat'])), SP_FALLBACK), 'SP'
    if a['team'] and b['team'] and a['team'] == b['team']:
        return (TM_S if same_stat else TM_D), ('TM-S' if same_stat else 'TM-D')
    return (OP_S if same_stat else OP_D), ('OP-S' if same_stat else 'OP-D')

def corr(legs, flat=False):
    n = len(legs); R = np.eye(n); typ = {}
    for i in range(n):
        for j in range(i):
            r, t = pair_rho(legs[i], legs[j], flat=flat); R[i, j] = R[j, i] = r; typ[t] = typ.get(t, 0) + 1
    Rp = nearest_psd(R); repair = bool(np.max(np.abs(Rp - R)) > 1e-10)
    meta = dict(n=n, n_nba=sum(int(l['nba']) for l in legs), n_non_nba=sum(int(not l['nba']) for l in legs),
                pair_types=typ, n_old_pairs=int(typ.get('OLD', 0)), repaired=repair)
    return Rp, meta

def pall(ps, R, seed=237, nsim=200000, force_mc=False):
    ps = np.clip(np.asarray(ps, float), 1e-9, 1 - 1e-9); z = norm.ppf(ps); k = len(ps)
    if k == 0: return 1.0
    if k == 1: return float(ps[0])
    if (k <= 12) and not force_mc:
        try:
            p = float(multivariate_normal(mean=np.zeros(k), cov=R, allow_singular=True).cdf(z, allow_singular=True))
            if np.isfinite(p): return float(min(max(p, 0.0), 1.0))
        except Exception:
            pass
    rng = np.random.default_rng(seed)
    try: L = np.linalg.cholesky(R + 1e-12 * np.eye(k))
    except np.linalg.LinAlgError: L = np.linalg.cholesky(nearest_psd(R) + 1e-10 * np.eye(k))
    x = rng.standard_normal((nsim, k)) @ L.T
    return float(np.mean(np.all(x <= z[None, :], 1)))

def pall_game_groups(items, p_of, flat=False, seed=237):
    """items: list of (legdict, key); p_of(key)->p. Product over games."""
    by = {}
    for L, key in items:
        by.setdefault(L['game'], []).append((L, key))
    logp = 0.0; metas = []; old = 0; non = 0
    for g, rows in by.items():
        legs = [r[0] for r in rows]; ps = [p_of(r[1]) for r in rows]; R, m = corr(legs, flat=flat)
        logp += math.log(max(pall(ps, R, seed=seed + (zlib_crc(g) if False else hash_game(g))), 1e-300))
        metas.append(m); old += m['n_old_pairs']; non += m['n_non_nba']
    return math.exp(logp), dict(n_games=len(by), n_old_pairs=old, n_non_nba=non, any_repaired=any(m['repaired'] for m in metas), pair_types=sum_types(metas))

def hash_game(g):
    s = str(g).encode(); h = 2166136261
    for b in s: h ^= b; h = (h * 16777619) & 0xFFFFFFFF
    return h

def sum_types(ms):
    t = {}
    for m in ms:
        for k, v in m['pair_types'].items(): t[k] = t.get(k, 0) + v
    return t
