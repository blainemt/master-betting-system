#!/usr/bin/env python3
"""GB200-029 R2 - NFL E_live_state refill pass 2 scan.

Runs (in order, per preregistration.json):
  1. new-variant discovery scan on pbp weeks 1-12 (tuning only)
  2. BH q=0.10 + Bonferroni (primary game-clustered p and conservative game+date p)
  3. freeze candidates (pre-registered gates)
  4. score frozen rules ONCE on pbp weeks 13-16 (confirmation fold)
  5. score frozen rules ONCE on the official holdout (2026-12-28 capture)
  6. cross-source check on the prior ESPN snapshot panel (Dec 10-27)
  7. reference replication of prior-pass candidates on the fresh pbp discovery fold
  8. red-team suite
Writes only inside this work dir (results/).
"""
import json, math, os, glob, collections
import numpy as np
import pandas as pd
from scipy.stats import binom, norm

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = '/workspace/master-betting'
OUT = os.path.join(HERE, 'results')
os.makedirs(OUT, exist_ok=True)

SCOPES = ['Q1', 'Q2', 'Q3', 'Q4', 'Q4_OT', 'H1', 'H2', 'ALL']
PBP_ONLY = {'leader_ball', 'opp_int180', 'opp_int300', 'wp', 'recent'}
ESPN_ONLY = {'espn_wp'}


# ------------------------------------------------------------------ helpers
def scope_mask(df, scope):
    q = df['qtr'] if 'qtr' in df.columns else df['period']
    if scope == 'ALL':
        return np.ones(len(df), bool)
    if scope == 'Q1':
        return (q == 1).to_numpy()
    if scope == 'Q2':
        return (q == 2).to_numpy()
    if scope == 'Q3':
        return (q == 3).to_numpy()
    if scope == 'Q4':
        return (q == 4).to_numpy()
    if scope == 'Q4_OT':
        return (q >= 4).to_numpy()
    if scope == 'H1':
        return (q <= 2).to_numpy()
    if scope == 'H2':
        return (q >= 3).to_numpy()
    raise ValueError(scope)


def cond_str(c):
    k = c[0]
    if k in ('margin>=', 'margin<=', 'margin==', 'pclock<=', 'pclock>=', 'reg<=', 'reg>=',
             'remhalf<=', 'lead_changes<=', 'lead_age>=', 'since_opp>=', 'run600>=',
             'wp>=', 'wp<=', 'espn_wp>=', 'total<=', 'total>=', 'fall<=', 'tie_age>='):
        return f'{k}{c[1]:g}' if isinstance(c[1], float) else f'{k}{c[1]}'
    if k == 'margin_in':
        return f'margin_band[{c[1]},{c[2]}]'
    if k == 'poss<=':
        return f'poss{c[1]}<={c[2]}'
    if k == 'poss>=':
        return f'poss{c[1]}>={c[2]}'
    if k == 'fall==0':
        return 'fall_eq0'
    if k == 'recent>=':
        return f'recent_delta_{c[1]}>={c[2]}'
    if k == 'recent<=':
        return f'recent_delta_{c[1]}<={c[2]}'
    return k


def spec_features(spec):
    feats = set()
    for c in spec['conds']:
        k = c[0]
        if k in ('leader_ball',):
            feats.add('leader_ball')
        elif k in ('opp_int180', 'opp_int300'):
            feats.add(k)
        elif k in ('wp>=', 'wp<='):
            feats.add('wp')
        elif k in ('recent>=', 'recent<='):
            feats.add('recent')
        elif k == 'espn_wp>=':
            feats.add('espn_wp')
    return feats


def available(spec, panel):
    feats = spec_features(spec)
    if panel == 'espn':
        return not (feats & PBP_ONLY)
    return not (feats & ESPN_ONLY)


def apply_spec(spec, df):
    m = scope_mask(df, spec['scope']).astype(bool)
    for c in spec['conds']:
        k = c[0]
        if k == 'margin>=':
            m &= (df['margin'] >= c[1]).to_numpy()
        elif k == 'margin<=':
            m &= (df['margin'] <= c[1]).to_numpy()
        elif k == 'margin==':
            m &= (df['margin'] == c[1]).to_numpy()
        elif k == 'margin_in':
            m &= ((df['margin'] >= c[1]) & (df['margin'] <= c[2])).to_numpy()
        elif k == 'pclock<=':
            m &= (df['period_clock'] <= c[1]).to_numpy()
        elif k == 'pclock>=':
            m &= (df['period_clock'] >= c[1]).to_numpy()
        elif k == 'reg<=':
            m &= (df['reg_clock'] <= c[1]).to_numpy()
        elif k == 'reg>=':
            m &= (df['reg_clock'] >= c[1]).to_numpy()
        elif k == 'remhalf<=':
            m &= (df['rem_half'] <= c[1]).to_numpy()
        elif k == 'leader_ball':
            m &= df['leader_has_ball'].fillna(False).astype(bool).to_numpy()
        elif k == 'never_trained':
            m &= df['never_trained'].astype(bool).to_numpy()
        elif k == 'lead_changes<=':
            m &= (df['lead_changes'] <= c[1]).to_numpy()
        elif k == 'lead_age>=':
            m &= (df['lead_age'] >= c[1]).to_numpy()
        elif k == 'since_opp>=':
            m &= (df['since_opp'] >= c[1]).to_numpy()
        elif k == 'run600>=':
            m &= (df['run600'] >= c[1]).to_numpy()
        elif k == 'opp_int180':
            m &= (df['opp_int180'] >= 1).to_numpy()
        elif k == 'opp_int300':
            m &= (df['opp_int300'] >= 1).to_numpy()
        elif k == 'poss<=':
            m &= (df[f'poss_rem{c[1]}'] <= c[2]).to_numpy()
        elif k == 'poss>=':
            m &= (df[f'poss_rem{c[1]}'] >= c[2]).to_numpy()
        elif k == 'wp>=':
            m &= (df['leader_wp'] >= c[1]).to_numpy()
        elif k == 'wp<=':
            m &= (df['leader_wp'] <= c[1]).to_numpy()
        elif k == 'espn_wp>=':
            m &= (df['espn_leader_wp'] >= c[1]).to_numpy()
        elif k == 'leader_home':
            m &= df['leader_is_home'].astype(bool).to_numpy()
        elif k == 'leader_away':
            m &= (~df['leader_is_home'].astype(bool)).to_numpy()
        elif k == 'total<=':
            m &= (df['total'] <= c[1]).to_numpy()
        elif k == 'total>=':
            m &= (df['total'] >= c[1]).to_numpy()
        elif k == 'fall==0':
            m &= (df['lead_fallen'] == 0).to_numpy()
        elif k == 'fall<=':
            m &= (df['lead_fallen'] <= c[1]).to_numpy()
        elif k == 'tie_age>=':
            m &= (df['secs_since_tie'] >= c[1]).to_numpy()
        elif k == 'recent>=':
            m &= (df[f'recent_delta_{c[1]}'] >= c[2]).to_numpy()
        elif k == 'recent<=':
            m &= (df[f'recent_delta_{c[1]}'] <= c[2]).to_numpy()
        else:
            raise ValueError(k)
    return m


def p_binom(n, h, p0):
    if n <= 0 or h <= 0:
        return 1.0
    return float(binom.sf(h - 1, n, p0))


def evaluate(spec, df, folds=None, keep_games=False):
    m = apply_spec(spec, df)
    idx = np.flatnonzero(m)
    n = int(len(idx))
    if n == 0:
        return None
    y = df['y'].to_numpy()[idx]
    if spec.get('subject') == 'trailer':
        y = 1 - y
    hits = int(y.sum())
    # game entry = first matching row per game in panel order
    gids = df['game_id'].to_numpy()[idx]
    first = {}
    for pos, g in enumerate(gids):
        if g not in first:
            first[g] = pos
    fpos = np.array(sorted(first.values()))
    gi = idx[fpos]
    gy = y[fpos]
    games = len(fpos)
    ghits = int(gy.sum())
    dates_arr = df['et_date'].to_numpy()[gi]
    udates = np.unique(dates_arr)
    dates = len(udates)
    d_allwon = 0
    date_rates = []
    for dd in udates:
        sel = dates_arr == dd
        r = float(gy[sel].mean())
        date_rates.append(r)
        if r == 1.0:
            d_allwon += 1
    mean_date_rate = float(np.mean(date_rates)) if dates else 0.0

    def p_date(p0):
        if dates < 2 or mean_date_rate <= p0:
            return 1.0
        se = math.sqrt(p0 * (1.0 - p0) / dates)
        return float(1.0 - norm.cdf((mean_date_rate - p0) / se))

    foldres = {}
    fcol = df['fold'].to_numpy() if 'fold' in df.columns else None
    if folds is not None and fcol is not None:
        for f in folds:
            fm = idx[fcol[idx] == f]
            fg = gi[fcol[gi] == f]
            yy = df['y'].to_numpy()
            if spec.get('subject') == 'trailer':
                yy = 1 - yy
            foldres[f'F{f}'] = dict(
                n=int(len(fm)), games=int(len(fg)),
                hit=(round(float(yy[fm].mean()), 6) if len(fm) else None),
                game_hit=(round(float(yy[fg].mean()), 6) if len(fg) else None))
    out = dict(n=n, hits=hits, hit=round(hits / n, 6), games=games, game_hits=ghits,
               game_hit=round(ghits / games, 6), dates=dates, date_allwon=d_allwon,
               date_hit=round(mean_date_rate, 6),
               folds=foldres)
    for p0, tag in ((0.97, '097'), (0.80, '080')):
        ps = p_binom(n, hits, p0)
        pg = p_binom(games, ghits, p0)
        pd_ = p_date(p0)
        out[f'p_state{tag}'] = ps
        out[f'p_game{tag}'] = pg
        out[f'p_date{tag}'] = pd_
        out[f'p{tag}_primary'] = max(ps, pg)
        out[f'p{tag}_cons'] = max(ps, pg, pd_)
    if keep_games:
        codes = pd.Categorical(df['game_id']).codes
        out['_game_codes'] = [int(codes[i]) for i in gi]
        out['_game_win'] = [int(v) for v in gy]
    return out


def bh(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    if m == 0:
        return np.array([])
    order = np.argsort(p)
    ranked = p[order] * m / np.arange(1, m + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(m)
    out[order] = np.clip(ranked, 0, 1)
    return out


def wilson(h, n, z=1.96):
    if n == 0:
        return (None, None)
    ph = h / n
    d = 1 + z * z / n
    c = ph + z * z / (2 * n)
    r = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n))
    return (round((c - r) / d, 4), round((c + r) / d, 4))


def cp_lb(h, n, alpha=0.05):
    if n == 0:
        return None
    if h == 0:
        return 0.0
    return float(binom.ppf(alpha, n, h / n) / n) if False else float(
        _cp_lower(h, n, alpha))


def _cp_lower(h, n, alpha=0.05):
    # Clopper-Pearson lower bound: smallest p such that P(X>=h | p) > alpha... invert beta
    from scipy.stats import beta
    return float(beta.ppf(alpha, h, n - h + 1)) if h > 0 else 0.0


# ------------------------------------------------------------------ variants
def make_name(scope, conds, subject):
    parts = [scope] + [cond_str(c) for c in conds]
    s = '|'.join(parts)
    return ('TRAIL|' + s) if subject == 'trailer' else s


def add(V, family, scope, conds, subject='leader'):
    V.append(dict(family=family, scope=scope, conds=tuple(conds), subject=subject,
                  rule=make_name(scope, conds, subject)))


def generate_variants():
    V = []
    BANDS = [(1, 6), (7, 9), (10, 13), (14, 16), (17, 20), (21, 99)]
    CLOCKS = [None, 60, 120, 180, 300, 600, 900]
    # 1 margin bands x scope x clock
    for lo, hi in BANDS:
        for sc in ['Q2', 'Q3', 'Q4', 'Q4_OT', 'H2', 'ALL']:
            for T in CLOCKS:
                conds = [('margin_in', lo, hi)] + ([('pclock<=', T)] if T else [])
                add(V, 'margin_band', sc, conds)
    # 2 opponent possessions remaining
    for T in (120, 150):
        for sc in ['Q4', 'Q4_OT', 'H2', 'ALL']:
            for M in (7, 8, 10, 14, 17, 21):
                for K in (1, 2, 3):
                    add(V, 'poss_time', sc, [('margin>=', M), ('poss<=', T, K)])
            for M in (7, 8, 10):
                for K in (1, 2, 3):
                    add(V, 'poss_danger', sc, [('margin>=', M), ('poss>=', T, K)])
    # 3 leader has the ball
    for sc in ['Q4', 'Q4_OT', 'H2', 'ALL']:
        for M in (7, 8, 10, 14, 21):
            for T in (None, 120, 300, 600, 900):
                conds = [('margin>=', M), ('leader_ball',)] + ([('pclock<=', T)] if T else [])
                add(V, 'leader_ball', sc, conds)
    # 4 wire-to-wire / lead history
    for sc in ['ALL', 'H2', 'Q4']:
        for M in (1, 7, 8, 10, 14):
            for T in (None, 600, 300):
                base = [('margin>=', M)] + ([('pclock<=', T)] if T else [])
                add(V, 'wire', sc, base + [('never_trained',)])
                add(V, 'wire', sc, base + [('lead_changes<=', 1)])
    for sc in ['H2', 'Q4']:
        for M in (7, 10, 14):
            for T in (None, 600):
                for A in (60, 120, 300, 600):
                    conds = [('margin>=', M), ('lead_age>=', A)] + ([('pclock<=', T)] if T else [])
                    add(V, 'lead_age', sc, conds)
                add(V, 'at_peak', sc, [('margin>=', M), ('fall==0',)] +
                    ([('pclock<=', T)] if T else []))
                for SA in (120, 300, 600):
                    add(V, 'since_tie', sc, [('margin>=', M), ('tie_age>=', SA)] +
                        ([('pclock<=', T)] if T else []))
    # 5 time since opponent last scored
    for sc in ['Q3', 'Q4', 'Q4_OT', 'H2']:
        for M in (7, 8, 10, 14):
            for S in (120, 300, 600):
                add(V, 'since_opp_score', sc, [('margin>=', M), ('since_opp>=', S)])
    # 6 scoring run in last 600s
    for sc in ['Q4', 'Q4_OT', 'H2', 'ALL']:
        for R in (10, 14, 17):
            for M in (7, 8, 10):
                add(V, 'scoring_run', sc, [('margin>=', M), ('run600>=', R)])
    # 7 opponent interception recently
    for sc in ['Q4', 'Q4_OT', 'H2']:
        for M in (7, 8, 10, 14):
            add(V, 'turnover', sc, [('margin>=', M), ('opp_int180',)])
            add(V, 'turnover', sc, [('margin>=', M), ('opp_int300',)])
    # 8 model win probability (nflfastR wp)
    for thr in (0.90, 0.93, 0.95, 0.97, 0.98, 0.99, 0.995):
        for sc in ['ALL', 'H2', 'Q4', 'Q4_OT']:
            add(V, 'model_wp', sc, [('wp>=', thr)])
    for thr in (0.90, 0.95, 0.98):
        for sc in ['ALL', 'H2', 'Q4']:
            add(V, 'model_wp_x', sc, [('wp>=', thr), ('leader_ball',)])
            add(V, 'model_wp_x', sc, [('wp>=', thr), ('never_trained',)])
    # 9 end of half
    for M in (7, 8, 10, 14):
        for T in (60, 120, 180):
            add(V, 'half_end', 'Q2', [('margin>=', M), ('pclock<=', T)])
    # 10 leader side context
    for sc in ['Q4', 'H2']:
        for M in (7, 10, 14):
            for T in (300, 600):
                for side in ('leader_home', 'leader_away'):
                    add(V, 'leader_side', sc, [('margin>=', M), (side,), ('pclock<=', T)])
    # 11 band x possession (80-95% priority)
    for sc in ['Q4', 'Q4_OT', 'H2']:
        for lo, hi in ((7, 9), (10, 13), (14, 16)):
            for K in (2, 3):
                add(V, 'band_poss', sc, [('margin_in', lo, hi), ('poss<=', 120, K)])
    # 12 hand-built intersections (bulletproof gates)
    inter = [
        ('Q4', [('margin>=', 8), ('pclock<=', 600), ('leader_ball',)]),
        ('Q4', [('margin>=', 8), ('pclock<=', 600), ('never_trained',)]),
        ('Q4', [('margin>=', 8), ('pclock<=', 600), ('leader_ball',), ('never_trained',)]),
        ('Q4', [('margin>=', 10), ('pclock<=', 300), ('leader_ball',)]),
        ('Q4', [('margin>=', 7), ('pclock<=', 120), ('never_trained',)]),
        ('Q4', [('margin>=', 7), ('pclock<=', 120), ('leader_ball',)]),
        ('H2', [('margin>=', 8), ('reg<=', 600), ('never_trained',)]),
        ('H2', [('margin>=', 8), ('reg<=', 600), ('leader_ball',)]),
        ('H2', [('margin>=', 10), ('reg<=', 1200), ('never_trained',)]),
        ('H2', [('margin>=', 10), ('reg<=', 1200), ('leader_ball',)]),
        ('Q4', [('margin>=', 7), ('pclock<=', 300), ('never_trained',), ('lead_changes<=', 1)]),
        ('Q4', [('margin>=', 8), ('pclock<=', 300), ('since_opp>=', 300)]),
        ('Q4', [('margin_in', 7, 9), ('pclock<=', 180), ('never_trained',)]),
        ('Q4', [('margin_in', 7, 9), ('pclock<=', 180), ('leader_ball',)]),
        ('Q4', [('margin_in', 14, 16), ('pclock<=', 600), ('never_trained',)]),
        ('H2', [('margin_in', 7, 9), ('reg<=', 300), ('leader_ball',)]),
        ('H2', [('margin_in', 10, 13), ('reg<=', 600), ('never_trained',)]),
        ('Q4', [('margin>=', 14), ('pclock<=', 900), ('never_trained',)]),
        ('Q4', [('margin>=', 14), ('pclock<=', 900), ('leader_ball',)]),
        ('ALL', [('margin>=', 21), ('never_trained',)]),
        ('Q4', [('margin>=', 8), ('pclock<=', 600), ('run600>=', 10)]),
        ('Q4', [('margin>=', 8), ('pclock<=', 600), ('opp_int180',)]),
        ('H2', [('margin>=', 8), ('reg<=', 600), ('since_opp>=', 300)]),
        ('Q4', [('wp>=', 0.99), ('leader_ball',)]),
    ]
    for sc, conds in inter:
        add(V, 'intersection', sc, conds)
    # 13 negative controls
    neg = [
        ('Q1', [('margin>=', 14), ('pclock>=', 600)], 'leader'),
        ('Q2', [('margin>=', 7), ('pclock>=', 600)], 'leader'),
        ('Q2', [('margin>=', 10), ('pclock>=', 300)], 'leader'),
        ('Q1', [('margin>=', 7), ('pclock>=', 300)], 'leader'),
        ('Q3', [('margin>=', 3), ('pclock>=', 600)], 'leader'),
        ('ALL', [('margin>=', 1)], 'leader'),
        ('Q4', [('margin<=', -8), ('pclock<=', 300)], 'trailer'),
        ('H2', [('margin<=', -10), ('reg<=', 600)], 'trailer'),
        ('Q4', [('margin<=', -7), ('pclock<=', 120)], 'trailer'),
        ('Q4', [('margin<=', -14), ('pclock<=', 900)], 'trailer'),
        ('H2', [('margin<=', -14), ('reg<=', 1200)], 'trailer'),
        ('Q4', [('wp<=', 0.05)], 'trailer'),
    ]
    for sc, conds, subj in neg:
        add(V, 'negctrl', sc, conds, subj)
    return V


# ------------------------------------------------------------------ references
def load_prior_specs():
    """Rebuild prior-pass candidate specs from their ledgers (for replication only)."""
    specs = []
    p1 = f'{ROOT}/research/freebuff_runs/gb200_029_nfl_e_live_state_work/results/gb200_029_variant_ledger.jsonl'
    seen = set()
    with open(p1) as f:
        for line in f:
            r = json.loads(line)
            if not (r.get('elig97') or r.get('elig_band')):
                continue
            rule = r['rule']
            if rule in seen:
                continue
            parts = rule.split('|')
            scope = parts[0]
            if scope == 'GAME':
                scope = 'ALL'
            conds = []
            ok = True
            for p in parts[1:]:
                if p.startswith('margin>='):
                    conds.append(('margin>=', int(p.split('>=')[1])))
                elif p.startswith('period_clock<='):
                    conds.append(('pclock<=', int(p.split('<=')[1])))
                elif p.startswith('reg_clock<='):
                    conds.append(('reg<=', int(p.split('<=')[1])))
                elif p.startswith('rem_half<='):
                    conds.append(('remhalf<=', int(p.split('<=')[1])))
                else:
                    ok = False
            if not ok or scope not in SCOPES:
                continue
            seen.add(rule)
            specs.append(dict(family='ref_pass1', scope=scope, conds=tuple(conds),
                              subject='leader', rule=rule, src='GB200-029'))
    r1 = f'{ROOT}/research/freebuff_runs/gb200_029_refill1_nfl_e_live_state_work/results/refill1_variant_ledger.jsonl'
    with open(r1) as f:
        for line in f:
            r = json.loads(line)
            if not r.get('elig97'):
                continue
            spec = r.get('spec') or {}
            rule = spec.get('rule') or r.get('rule')
            if not rule or rule in seen:
                continue
            scope = spec.get('scope')
            if scope not in SCOPES:
                continue
            kind = spec.get('kind')
            conds, ok = [], True
            if kind == 'margin_band':
                conds = [('margin_in', spec['lo'], spec['hi']), ('pclock<=', spec['T'])]
            elif kind == 'early_clock':
                conds = [('margin>=', spec['M']), ('pclock>=', spec['T'])]
            elif kind == 'exact_margin':
                conds = [('margin==', spec['M']), ('pclock<=', spec['T'])]
            elif kind == 'lead_dynamics':
                conds = [('margin>=', spec['M']), ('pclock<=', spec['T'])]
                gc, go, gv = spec.get('gate_col'), spec.get('gate_op'), spec.get('gate_val')
                if gc == 'lead_age_s':
                    conds.append(('lead_age>=', gv) if go == 'ge' else ('lead_age>=', gv))
                elif gc == 'lead_fallen':
                    conds.append(('fall==0',) if (go == 'eq' and gv == 0) else
                                 (('fall<=', gv) if go == 'le' else ('fall==0',)))
                elif gc in ('recent_delta_180', 'recent_delta_300'):
                    hz = 180 if gc.endswith('180') else 300
                    if go == 'le' and gv <= 0:
                        conds.append(('recent<=', hz, gv))
                    else:
                        ok = False
                else:
                    ok = False
            elif kind == 'context':
                conds = [('margin>=', spec['M']), ('pclock<=', spec['T'])]
                g = spec.get('gate')
                if g == 'leader_home':
                    conds.append(('leader_home',))
                elif g == 'leader_away':
                    conds.append(('leader_away',))
                elif g and g.startswith('total<='):
                    conds.append(('total<=', int(g.split('<=')[1])))
                elif g and g.startswith('total>='):
                    conds.append(('total>=', int(g.split('>=')[1])))
                else:
                    ok = False
            elif kind == 'espn_wp':
                conds = [('espn_wp>=', spec['thr'])]
            elif kind == 'negctrl':
                conds = [('margin>=', spec['M']), ('pclock>=', spec['T'])]
            else:
                ok = False
            if not ok:
                continue
            seen.add(rule)
            specs.append(dict(family='ref_refill1', scope=scope, conds=tuple(conds),
                              subject='trailer' if kind == 'negctrl' and spec.get('subject') == 'trailer'
                              else 'leader',
                              rule=rule, src='GB200-029_refill1'))
    return specs


def apply_spec2(spec, df):
    # support ('recent<=', hz, val) used by references
    m = scope_mask(df, spec['scope']).astype(bool)
    for c in spec['conds']:
        if c[0] == 'recent<=':
            m &= (df[f'recent_delta_{c[1]}'] <= c[2]).to_numpy()
            continue
        # delegate to apply_spec per condition
        sub = dict(family=spec['family'], scope=spec['scope'], conds=(c,), subject='leader')
        m &= apply_spec(sub, df)
    return m


# ------------------------------------------------------------------ main
def main():
    pbp = pd.read_parquet(f'{HERE}/panel_pbp.parquet')
    espn_d = pd.read_parquet(f'{HERE}/panel_espn_disc.parquet')
    espn_h = pd.read_parquet(f'{HERE}/panel_espn_holdout.parquet')
    pbp['game_id'] = pbp['game_id'].astype(str)
    pbp['game_id'] = pd.Categorical(pbp['game_id'])
    disc = pbp[pbp['fold'].isin([1, 2])].copy().reset_index(drop=True)
    conf = pbp[pbp['fold'] == 3].copy().reset_index(drop=True)
    print('discovery games', disc.game_id.nunique(), 'states', len(disc),
          'dates', disc.et_date.nunique())
    print('confirmation games', conf.game_id.nunique(), 'states', len(conf),
          'dates', conf.et_date.nunique())
    print('holdout states', len(espn_h), 'games', espn_h.event_id.nunique())

    # ---- prior name sets for collision skip
    prior_names = set()
    for p in (f'{ROOT}/research/freebuff_runs/gb200_029_nfl_e_live_state_work/results/gb200_029_variant_ledger.jsonl',
              f'{ROOT}/research/freebuff_runs/gb200_029_refill1_nfl_e_live_state_work/results/refill1_variant_ledger.jsonl'):
        with open(p) as f:
            for line in f:
                r = json.loads(line)
                if 'rule' in r:
                    prior_names.add(r['rule'])
                if r.get('spec', {}).get('rule'):
                    prior_names.add(r['spec']['rule'])

    variants = generate_variants()
    n_defined = len(variants)
    uniq, skipped = [], 0
    seen = set()
    for v in variants:
        if v['rule'] in seen or v['rule'] in prior_names:
            skipped += 1
            continue
        seen.add(v['rule'])
        uniq.append(v)
    print('variants defined', n_defined, 'name collisions skipped', skipped,
          'unique new', len(uniq))

    # ---- discovery evaluation
    results = []
    game_maps = {}
    for i, v in enumerate(uniq):
        ev = evaluate(v, disc, folds=[1, 2], keep_games=True)
        if ev is None:
            results.append(dict(rule=v['rule'], family=v['family'], scope=v['scope'],
                                subject=v['subject'], conds=[list(c) for c in v['conds']],
                                empty=True))
            continue
        game_maps[v['rule']] = (ev.pop('_game_codes'), ev.pop('_game_win'))
        ev.update(rule=v['rule'], family=v['family'], scope=v['scope'], subject=v['subject'],
                  conds=[list(c) for c in v['conds']], empty=False)
        results.append(ev)
    nonempty = [r for r in results if not r['empty']]
    empty = [r for r in results if r['empty']]
    print('non-empty', len(nonempty), 'empty', len(empty))

    m = len(nonempty)
    for tag in ('097', '080'):
        for kind in ('primary', 'cons'):
            key = f'p{tag}_{kind}'
            q = bh([r[key] for r in nonempty])
            for r, qq in zip(nonempty, q):
                r[f'q{tag}_{kind}'] = round(float(qq), 8)
                r[f'bh{tag}_{kind}'] = bool(qq <= 0.10)
                r[f'bonf{tag}_{kind}'] = bool(r[key] <= 0.10 / m)

    def folds_ok(r, kind):
        for f in ('F1', 'F2'):
            fd = r['folds'].get(f)
            if not fd or fd['n'] is None:
                return False
            if kind == 'near97':
                if fd['n'] < 10 or fd['hit'] is None or fd['hit'] < 0.95:
                    return False
                if fd['games'] < 5 or fd['game_hit'] is None or fd['game_hit'] < 0.90:
                    return False
            else:
                if fd['n'] < 10 or fd['hit'] is None or fd['hit'] < 0.80:
                    return False
                if fd['games'] < 5 or fd['game_hit'] is None or fd['game_hit'] < 0.70:
                    return False
        return True

    for r in nonempty:
        r['elig97'] = bool(r['hit'] >= 0.97 and r['game_hit'] >= 0.97 and r['n'] >= 50 and
                           r['games'] >= 10 and r['dates'] >= 5 and r['bh097_primary'] and
                           folds_ok(r, 'near97'))
        r['elig_band'] = bool(0.80 <= r['hit'] < 0.95 and r['n'] >= 50 and r['games'] >= 10 and
                              r['dates'] >= 5 and r['bh080_primary'] and folds_ok(r, 'band80'))
        r['elig97_cons'] = bool(r['hit'] >= 0.97 and r['game_hit'] >= 0.97 and r['n'] >= 50 and
                                r['games'] >= 10 and r['dates'] >= 5 and r['bh097_cons'] and
                                folds_ok(r, 'near97'))
        r['elig_band_cons'] = bool(0.80 <= r['hit'] < 0.95 and r['n'] >= 50 and r['games'] >= 10 and
                                   r['dates'] >= 5 and r['bh080_cons'] and folds_ok(r, 'band80'))

    bh97p = sum(r['bh097_primary'] for r in nonempty)
    bh80p = sum(r['bh080_primary'] for r in nonempty)
    bh97c = sum(r['bh097_cons'] for r in nonempty)
    bh80c = sum(r['bh080_cons'] for r in nonempty)
    print('BH primary: H97', bh97p, 'H80', bh80p, '| conservative: H97', bh97c, 'H80', bh80c)
    print('elig97', sum(r['elig97'] for r in nonempty),
          'elig_band', sum(r['elig_band'] for r in nonempty),
          '| cons elig97', sum(r['elig97_cons'] for r in nonempty),
          'cons elig_band', sum(r['elig_band_cons'] for r in nonempty))

    # ---- freeze (pre-registered caps, family-diverse)
    def freeze(pool, cap, per_family):
        pool = sorted(pool, key=lambda r: (-r['games'], -r['n'], r['p097_primary']))
        out, cnt = [], collections.Counter()
        for r in pool:
            if cnt[r['family']] >= per_family:
                continue
            out.append(r)
            cnt[r['family']] += 1
            if len(out) >= cap:
                break
        return out

    near = freeze([r for r in nonempty if r['elig97']], 25, 5)
    band = freeze([r for r in nonempty if r['elig_band']], 25, 5)
    negs = [r for r in nonempty if r['family'] == 'negctrl']
    frozen = near + band
    frozen_rules = set(r['rule'] for r in frozen)
    print('frozen near', len(near), 'band', len(band), 'negctrl', len(negs))

    # ---- confirmation fold (scored once)
    def score_set(rules, panel, panel_name):
        out = []
        for r in rules:
            spec = dict(family=r['family'], scope=r['scope'],
                        conds=tuple(tuple(c) for c in r['conds']), subject=r['subject'],
                        rule=r['rule'])
            if not available(spec, panel_name):
                out.append(dict(rule=r['rule'], na='feature not observable in this panel'))
                continue
            ev = apply_spec2(spec, panel) if any(c[0] == 'recent<=' for c in spec['conds']) \
                else apply_spec(spec, panel)
            idx = np.flatnonzero(ev)
            if len(idx) == 0:
                out.append(dict(rule=r['rule'], n=0))
                continue
            y = panel['y'].to_numpy()[idx]
            if spec['subject'] == 'trailer':
                y = 1 - y
            gids = panel['game_id'].astype(str).to_numpy()[idx]
            first = {}
            for pos, g in enumerate(gids):
                first.setdefault(g, pos)
            fpos = np.array(sorted(first.values()))
            gy = y[fpos]
            lo, hi = wilson(int(y.sum()), len(y))
            out.append(dict(rule=r['rule'], n=int(len(y)), hits=int(y.sum()),
                            hit=round(float(y.mean()), 6),
                            games=len(fpos), game_hits=int(gy.sum()),
                            game_hit=round(float(gy.mean()), 6),
                            wilson=[lo, hi],
                            cp_lb=round(_cp_lower(int(gy.sum()), len(fpos)), 4),
                            dates=int(len(np.unique(panel['et_date'].to_numpy()[idx])))))
        return out

    conf_scores = score_set(frozen, conf, 'pbp')
    hold_scores = score_set(frozen, espn_h, 'espn')
    cross_scores = score_set(frozen, espn_d, 'espn')
    neg_conf = score_set(negs, conf, 'pbp')
    neg_hold = score_set(negs, espn_h, 'espn')
    print('confirmation scored', sum(1 for x in conf_scores if x.get('n')),
          'holdout scored', sum(1 for x in hold_scores if x.get('n')),
          'cross-source scored', sum(1 for x in cross_scores if x.get('n')))

    # ---- verdicts
    def verdict(r, cs, hs):
        c = next((x for x in cs if x['rule'] == r['rule']), None)
        h = next((x for x in hs if x['rule'] == r['rule']), None)
        kind = 'near97' if r['rule'] in set(x['rule'] for x in near) else 'band80'
        if c is None or c.get('n', 0) == 0:
            return 'INCONCLUSIVE', 'no matching confirmation states'
        if kind == 'near97':
            cbar, cgb, hbar = 0.97, 0.95, 0.90
        else:
            cbar, cgb, hbar = 0.80, 0.75, 0.70
        if h is not None and h.get('n', 0) > 0 and h['hit'] < hbar:
            return 'NOT CONFIRMED', f'official holdout hit {h["hit"]:.3f} < {hbar}'
        if c['games'] < 15:
            return 'INCONCLUSIVE', f'confirmation games {c["games"]} < 15'
        if c['hit'] >= cbar and c['game_hit'] >= cgb:
            bhok = r['bh097_primary'] if kind == 'near97' else r['bh080_primary']
            if bhok:
                return 'CONFIRMED', ('BH pass + confirmation fold replicates; '
                                     'official holdout is a single game (reported separately)')
            return 'NOT CONFIRMED', 'discovery BH q=0.10 not passed'
        return 'NOT CONFIRMED', (f'confirmation hit {c["hit"]:.3f} / game_hit '
                                 f'{c["game_hit"]:.3f} below bar')

    frozen_rows = []
    for r in frozen:
        cs = next(x for x in conf_scores if x['rule'] == r['rule'])
        hs = next(x for x in hold_scores if x['rule'] == r['rule'])
        xs = next(x for x in cross_scores if x['rule'] == r['rule'])
        v, why = verdict(r, conf_scores, hold_scores)
        frozen_rows.append(dict(rule=r['rule'], family=r['family'], kind=(
            'near97' if r['rule'] in set(x['rule'] for x in near) else 'band80'),
            discovery={k: r[k] for k in ('n', 'hits', 'hit', 'games', 'game_hits', 'game_hit',
                                         'dates', 'p097_primary', 'q097_primary', 'bh097_primary',
                                         'p080_primary', 'q080_primary', 'bh080_primary',
                                         'p097_cons', 'q097_cons', 'bh097_cons', 'folds')},
            confirmation=cs, holdout=hs, cross_source=xs, verdict=v, verdict_reason=why))
        r['verdict'] = v
    print('verdicts', collections.Counter(x['verdict'] for x in frozen_rows))

    # ---- reference replication of prior-pass candidates
    refs = load_prior_specs()
    print('reference specs loaded', len(refs))
    ref_out = []
    for spec in refs:
        if not available(spec, 'pbp'):
            ref_out.append(dict(rule=spec['rule'], src=spec['src'], na='feature n/a on pbp panel'))
            continue
        ev = evaluate(spec, disc, folds=[1, 2])
        if ev is None:
            ref_out.append(dict(rule=spec['rule'], src=spec['src'], n=0))
            continue
        ev.update(rule=spec['rule'], src=spec['src'], family=spec['family'])
        ref_out.append(ev)
    ref_ne = [r for r in ref_out if r.get('n')]
    rq = bh([r['p097_primary'] for r in ref_ne]) if ref_ne else []
    for r, q in zip(ref_ne, rq):
        r['q097_primary'] = round(float(q), 8)
        r['bh097_primary'] = bool(q <= 0.10)
    # confirmation for references that survive discovery gates
    ref_conf = []
    for r in ref_ne:
        if r['hit'] >= 0.97 and r['game_hit'] >= 0.95 and r['games'] >= 20:
            spec = dict(family=r['family'], scope=r.get('scope', 'ALL'),
                        conds=tuple(tuple(c) for c in r['conds']) if 'conds' in r else (),
                        subject=r.get('subject', 'leader'), rule=r['rule'])
            ref_conf.append(r)
    print('references with n>0', len(ref_ne),
          'BH pass H97', sum(r.get('bh097_primary', False) for r in ref_ne))

    # ---- red-team 1: prior ledger p-bug verification
    p1rows = []
    with open(f'{ROOT}/research/freebuff_runs/gb200_029_nfl_e_live_state_work/results/gb200_029_variant_ledger.jsonl') as f:
        for line in f:
            p1rows.append(json.loads(line))
    allwin = [r for r in p1rows if r.get('hit') == 1.0 and r.get('games', 0) >= 1]
    prior_zero = sum(1 for r in allwin if r.get('p097', 1) == 0.0)
    # corrected recomputation from stored fields (state + game components; date only raises p)
    corr = []
    for r in p1rows:
        n, h, g, gh = r['n'], r['hits'], r['games'], r['game_hit'] * r['games']
        gh = int(round(gh))
        corr.append(max(p_binom(n, h, 0.97), p_binom(g, gh, 0.97)))
    qc = bh(corr)
    redteam_p1 = dict(
        rows=len(p1rows), allwin_variants=len(allwin),
        prior_p097_zero_among_allwin=prior_zero,
        corrected_bh_pass97=int((qc <= 0.10).sum()),
        corrected_min_p097=round(float(np.min(corr)), 6),
        corrected_bonf_pass97=int((np.array(corr) <= 0.10 / len(corr)).sum()))

    # ---- red-team 2: all-win null expectation (game-clustered Bernoulli)
    def null_allwin(results_rows, p0):
        exp = 0.0
        for r in results_rows:
            if r.get('empty') or r.get('games', 0) < 8 or r.get('n', 0) < 50:
                continue
            exp += p0 ** r['games']
        return exp

    res_by_rule = {r['rule']: r for r in nonempty}
    obs_allwin = sum(1 for r in nonempty if r['hit'] == 1.0 and r['n'] >= 50 and r['games'] >= 8)
    p1_obs = sum(1 for r in p1rows if r.get('hit') == 1.0 and r.get('n', 0) >= 50 and r.get('games', 0) >= 8)
    p1_exp97 = sum((0.97 ** r['games']) for r in p1rows
                   if r.get('n', 0) >= 50 and r.get('games', 0) >= 8)
    p1_exp99 = sum((0.99 ** r['games']) for r in p1rows
                   if r.get('n', 0) >= 50 and r.get('games', 0) >= 8)
    r2_exp97 = null_allwin(nonempty, 0.97)
    r2_exp99 = null_allwin(nonempty, 0.99)
    # Monte Carlo on the R2 grid using actual game membership (game-level outcome is
    # constant within a game, so a variant hits 1.0 iff every game it fires in is won)
    rng = np.random.default_rng(20261230)
    ng = int(pbp['game_id'].cat.categories.size)
    memberships = []
    for rr, (codes, wins) in game_maps.items():
        r = res_by_rule.get(rr)
        if r is None or r['n'] < 50 or r['games'] < 8:
            continue
        memberships.append(np.unique(np.array(codes, dtype=int)))
    mc_counts97, mc_counts99 = [], []
    for _ in range(400):
        draw97 = rng.random(ng) < 0.97
        draw99 = rng.random(ng) < 0.99
        c97 = sum(1 for codes in memberships if draw97[codes].all())
        c99 = sum(1 for codes in memberships if draw99[codes].all())
        mc_counts97.append(c97)
        mc_counts99.append(c99)
    redteam_null = dict(
        r2_nonempty=len(nonempty), r2_eligible_grid_n50_g8=len(memberships),
        r2_observed_allwin_n50_g8=obs_allwin,
        r2_expected_allwin_p97=round(r2_exp97, 1),
        r2_mc_mean_p97=round(float(np.mean(mc_counts97)), 1),
        r2_mc_p95_p97=round(float(np.percentile(mc_counts97, 95)), 1),
        r2_expected_allwin_p99=round(r2_exp99, 1),
        r2_mc_mean_p99=round(float(np.mean(mc_counts99)), 1),
        prior_grid_observed_allwin_n50_g8=p1_obs,
        prior_grid_expected_p97=round(p1_exp97, 1),
        prior_grid_expected_p99=round(p1_exp99, 1))

    # ---- red-team 3: LOO / LO-date stability for frozen rules
    stab = []
    for r in frozen:
        v = dict(family=r['family'], scope=r['scope'],
                 conds=tuple(tuple(c) for c in r['conds']), subject=r['subject'], rule=r['rule'])
        m = apply_spec(v, disc)
        idx = np.flatnonzero(m)
        y = disc['y'].to_numpy()[idx].copy()
        if v['subject'] == 'trailer':
            y = 1 - y
        gids = disc['game_id'].astype(str).to_numpy()[idx]
        dts = disc['et_date'].to_numpy()[idx]
        loo_min = 1.0
        for g in np.unique(gids):
            sel = gids != g
            if sel.sum():
                loo_min = min(loo_min, float(y[sel].mean()))
        lod_min = 1.0
        for d in np.unique(dts):
            sel = dts != d
            if sel.sum():
                lod_min = min(lod_min, float(y[sel].mean()))
        # leave-one-game-out game-entry hit
        first = {}
        for pos, g in enumerate(gids):
            first.setdefault(g, pos)
        fpos = np.array(sorted(first.values()))
        gy = y[fpos]
        gg = gids[fpos]
        loo_game_min = 1.0
        for g in np.unique(gg):
            sel = gg != g
            if sel.sum():
                loo_game_min = min(loo_game_min, float(gy[sel].mean()))
        stab.append(dict(rule=r['rule'], loo_state_min=round(loo_min, 4),
                         loo_game_min=round(loo_game_min, 4),
                         lod_state_min=round(lod_min, 4)))

    # ---- red-team 4: nflfastR wp calibration + vs empirical margin/clock table
    def brier(p, y):
        return float(np.mean((p - y) ** 2))

    wp_cal = []
    for thr in (0.80, 0.85, 0.90, 0.93, 0.95, 0.97, 0.98, 0.99):
        m = (conf['leader_wp'] >= thr).to_numpy()
        if m.sum():
            wp_cal.append(dict(thr=thr, n=int(m.sum()),
                               hit=round(float(conf['y'].to_numpy()[m].mean()), 4)))
    # decile calibration on confirmation
    dec = []
    wpv = conf['leader_wp'].to_numpy()
    fin = np.isfinite(wpv)
    if fin.sum() > 50:
        qs = np.quantile(wpv[fin], np.linspace(0, 1, 11))
        for i in range(10):
            lo, hi = qs[i], qs[i + 1]
            sel = fin & (wpv >= lo) & ((wpv < hi) if i < 9 else (wpv <= hi))
            if sel.sum() >= 5:
                dec.append(dict(lo=round(float(lo), 4), hi=round(float(hi), 4),
                                n=int(sel.sum()),
                                mean_wp=round(float(wpv[sel].mean()), 4),
                                hit=round(float(conf['y'].to_numpy()[sel].mean()), 4)))
    # empirical table fitted on discovery
    def cell_key(df):
        mb = np.digitize(df['margin'].to_numpy(), [4, 8, 14, 21])
        cb = np.digitize(df['period_clock'].to_numpy(), [120, 300, 600, 1800])
        hb = (df['qtr'].to_numpy() <= 2).astype(int)
        return mb * 20 + cb * 4 + hb
    disc_k = cell_key(disc)
    disc_y = disc['y'].to_numpy()
    tab = {}
    for k in np.unique(disc_k):
        s = disc_k == k
        tab[int(k)] = (int(disc_y[s].sum()) + 1, int(s.sum()) + 2)
    conf_k = cell_key(conf)
    pred = np.array([tab.get(int(k), (1, 2))[0] / tab.get(int(k), (1, 2))[1] for k in conf_k])
    conf_y = conf['y'].to_numpy()
    wp_fin = np.isfinite(wpv)
    calib = dict(
        n_confirmation_states=int(len(conf)),
        brier_nflfastR_wp=round(brier(wpv[wp_fin], conf_y[wp_fin]), 5) if wp_fin.sum() else None,
        n_wp_states=int(wp_fin.sum()),
        brier_empirical_table=round(brier(pred, conf_y), 5),
        wp_thresholds=wp_cal, wp_deciles=dec)

    # ---- red-team 5: power math
    n97 = math.ceil(math.log(0.05) / math.log(0.97))
    power = dict(games_needed_zero_losses_for_lb97=n97,
                 lb_at_99_of_99=round(0.05 ** (1 / 99), 4),
                 lb_at_179_of_179=round(0.05 ** (1 / 179), 4),
                 lb_at_230_of_230=round(0.05 ** (1 / 230), 4),
                 discovery_games=int(disc.game_id.nunique()),
                 confirmation_games=int(conf.game_id.nunique()))

    # ---- red-team 6: refill1 ledger p recomputation
    r1rows = []
    with open(f'{ROOT}/research/freebuff_runs/gb200_029_refill1_nfl_e_live_state_work/results/refill1_variant_ledger.jsonl') as f:
        for line in f:
            r1rows.append(json.loads(line))
    r1_corr = [max(p_binom(r['n'], r['hits'], 0.97), p_binom(r['games'], r['game_hits'], 0.97))
               for r in r1rows]
    r1q = bh(r1_corr)
    redteam_refill1 = dict(rows=len(r1rows),
                           bh_pass97_state_game_only=int((r1q <= 0.10).sum()),
                           min_p097_state_game_only=round(float(np.min(r1_corr)), 6),
                           claimed_bh_pass97=0,
                           consistent_with_claim=bool((r1q <= 0.10).sum() == 0))

    # ---- red-team 7: live price coverage (aggregate, read-only)
    price = price_coverage()

    # ---- write outputs
    with open(f'{OUT}/r2_variant_ledger.jsonl', 'w') as f:
        for r in results:
            f.write(json.dumps(r, default=str) + '\n')
    fam_summary = collections.defaultdict(lambda: dict(defined=0, nonempty=0, elig97=0,
                                                       elig_band=0, bh97=0, bh80=0))
    for v in variants:
        fam_summary[v['family']]['defined'] += 1
    for r in nonempty:
        fs = fam_summary[r['family']]
        fs['nonempty'] += 1
        fs['elig97'] += int(r['elig97'])
        fs['elig_band'] += int(r['elig_band'])
        fs['bh97'] += int(r['bh097_primary'])
        fs['bh80'] += int(r['bh080_primary'])
    summary = dict(
        variants_defined=n_defined, name_collisions_skipped=skipped,
        variants_nonempty=m, variants_empty=len(empty),
        family_summary={k: dict(v) for k, v in fam_summary.items()},
        bh_primary=dict(h97=bh97p, h80=bh80p, bonf97=sum(r['bonf097_primary'] for r in nonempty),
                        bonf80=sum(r['bonf080_primary'] for r in nonempty)),
        bh_conservative=dict(h97=bh97c, h80=bh80c,
                             bonf97=sum(r['bonf097_cons'] for r in nonempty),
                             bonf80=sum(r['bonf080_cons'] for r in nonempty)),
        elig=dict(near97=sum(r['elig97'] for r in nonempty),
                  band=sum(r['elig_band'] for r in nonempty),
                  near97_cons=sum(r['elig97_cons'] for r in nonempty),
                  band_cons=sum(r['elig_band_cons'] for r in nonempty)),
        frozen=dict(near97=[r['rule'] for r in near], band80=[r['rule'] for r in band],
                    negctrl=[r['rule'] for r in negs]),
        discovery=dict(games=int(disc.game_id.nunique()), states=int(len(disc)),
                       dates=int(disc.et_date.nunique()),
                       weeks=sorted(int(w) for w in disc['week'].unique())),
        confirmation=dict(games=int(conf.game_id.nunique()), states=int(len(conf)),
                          dates=int(conf.et_date.nunique()),
                          weeks=sorted(int(w) for w in conf['week'].unique())),
        holdout=dict(games=int(espn_h.event_id.nunique()), states=int(len(espn_h)),
                     dates=sorted(espn_h.et_date.unique().tolist())),
        verdicts=dict(collections.Counter(x['verdict'] for x in frozen_rows)),
    )
    with open(f'{OUT}/r2_scan_summary.json', 'w') as f:
        json.dump(summary, f, indent=1, default=str)
    with open(f'{OUT}/r2_frozen_rules.json', 'w') as f:
        json.dump(frozen_rows, f, indent=1, default=str)
    with open(f'{OUT}/r2_negctrl.json', 'w') as f:
        json.dump(dict(discovery=[r for r in negs], confirmation=neg_conf,
                       holdout=neg_hold), f, indent=1, default=str)
    with open(f'{OUT}/r2_reference_replication.json', 'w') as f:
        json.dump(ref_out, f, indent=1, default=str)
    with open(f'{OUT}/r2_redteam.json', 'w') as f:
        json.dump(dict(prior_ledger_pbug=redteam_p1, allwin_null=redteam_null,
                       stability=stab, wp_calibration=calib, power=power,
                       refill1_p_recheck=redteam_refill1, price_coverage=price),
                  f, indent=1, default=str)
    print('wrote results to', OUT)


def price_coverage():
    import sqlite3
    con = sqlite3.connect(f'file:{ROOT}/data/snapshots.db?mode=ro', uri=True)
    cur = con.cursor()
    out = {}
    rows = cur.execute(
        "select substr(ticker,1,instr(ticker,'-')-1) s, count(*) from kalshi_ladder_snapshot "
        "where ticker like 'KXNFL%' group by s").fetchall()
    out['kx_nfl_series'] = {r[0]: r[1] for r in rows}
    out['kx_nflgame_rows'] = cur.execute(
        "select count(*) from kalshi_ladder_snapshot where ticker like 'KXNFLGAME%'").fetchone()[0]
    out['kx_nfl_moneyline_like_rows'] = cur.execute(
        "select count(*) from kalshi_ladder_snapshot where ticker like 'KXNFL%' and "
        "(ticker like '%GAME%' or ticker like '%ML%' or ticker like '%MONEY%')").fetchone()[0]
    out['kx_nfl_spread_total_rows'] = cur.execute(
        "select count(*) from kalshi_ladder_snapshot where ticker like 'KXNFLSPREAD%' or "
        "ticker like 'KXNFLTOTAL%'").fetchone()[0]
    # ESPN book live ML rows during games (line_snapshot, aggregate only)
    es = cur.execute("select event_id, start_utc from event_snapshot where league='nfl'").fetchall()
    starts = {r[0]: r[1] for r in es}
    n_ml = cur.execute(
        "select count(*), min(fetched_at), max(fetched_at) from line_snapshot where "
        "lower(league)='nfl' and market='ML'").fetchone()
    out['espn_nfl_ml_rows'] = int(n_ml[0])
    post = 0
    post_slots = collections.Counter()
    for (eid, ts) in cur.execute(
            "select event_id, fetched_at from line_snapshot where lower(league)='nfl' and "
            "market='ML'"):
        st = starts.get(eid)
        if not st or not ts:
            continue
        from datetime import datetime
        a = datetime.fromisoformat(ts.replace('Z', '+00:00'))
        b = datetime.fromisoformat(st.replace('Z', '+00:00'))
        if a > b:
            post += 1
    out['espn_nfl_ml_poststart_rows'] = int(post)
    out['kalshi_series_prefix_note'] = ('KXNFL* series captured are player props, KXNFLSPREAD '
                                        'and KXNFLTOTAL only; no game moneyline series exists')
    con.close()
    return out


if __name__ == '__main__':
    main()
