#!/usr/bin/env python3
"""GB200-029 R3 - discovery scan (weeks 1-12 only), BH/Bonferroni, freeze.

Reads panel_pbp_r3.parquet. Every new variant is logged. Frozen rules are written
BEFORE any confirmation/holdout scoring (separate script).
"""
import json, math, os
import numpy as np
import pandas as pd
from scipy.stats import binom, norm

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = '/workspace/master-betting'
OUT = os.path.join(HERE, 'results')
os.makedirs(OUT, exist_ok=True)
SCOPES = ['Q1', 'Q2', 'Q3', 'Q4', 'Q4_OT', 'H1', 'H2', 'ALL']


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
    if k == 'margin_in':
        return f'margin_band[{c[1]},{c[2]}]'
    if k in ('margin>=', 'margin<=', 'margin==', 'pclock<=', 'pclock>=', 'reg<=', 'lead_age>=',
             'since_opp>=', 'tie_age>=', 'lead_changes<=', 'since_leader>=', 'spread>=',
             'totline<=', 'totline>='):
        return f'{k}{c[1]:g}' if isinstance(c[1], float) else f'{k}{c[1]}'
    if k in ('mlprob>=', 'epa8>=', 'epa12>='):
        return f'{k}{c[1]:g}'
    return k


def make_name(scope, conds, subject):
    s = '|'.join([scope] + [cond_str(c) for c in conds])
    return ('TRAIL|' + s) if subject == 'trailer' else s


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
        elif k == 'remhalf<=':
            m &= (df['rem_half'] <= c[1]).to_numpy()
        elif k == 'lead_age>=':
            m &= (df['lead_age'] >= c[1]).to_numpy()
        elif k == 'since_opp>=':
            col = 'since_opp_strict' if 'since_opp_strict' in df.columns else 'since_opp'
            m &= (df[col] >= c[1]).to_numpy()
        elif k == 'tie_age>=':
            m &= (df['secs_since_tie'] >= c[1]).to_numpy()
        elif k == 'lead_changes<=':
            m &= (df['lead_changes'] <= c[1]).to_numpy()
        elif k == 'never_trained':
            m &= df['never_trained'].astype(bool).to_numpy()
        elif k == 'leader_ball':
            m &= df['leader_has_ball'].fillna(False).astype(bool).to_numpy()
        elif k == 'leader_home':
            m &= df['leader_is_home'].astype(bool).to_numpy()
        elif k == 'leader_away':
            m &= (~df['leader_is_home'].astype(bool)).to_numpy()
        elif k == 'fav':
            m &= df['leader_is_fav'].fillna(0).astype(bool).to_numpy()
        elif k == 'dog':
            m &= df['leader_is_dog'].fillna(0).astype(bool).to_numpy()
        elif k == 'covers_fav':
            m &= df['covers_fav'].fillna(False).astype(bool).to_numpy()
        elif k == 'mlprob>=':
            m &= (df['leader_ml_prob'].fillna(-1) >= c[1]).to_numpy()
        elif k == 'spread>=':
            m &= (df['spread_abs'].fillna(-1) >= c[1]).to_numpy()
        elif k == 'div':
            m &= (df['div_game'] == 1).to_numpy()
        elif k == 'rest_adv':
            m &= df['rest_adv'].fillna(False).astype(bool).to_numpy()
        elif k == 'rest_ge3':
            m &= df['rest_ge3'].fillna(False).astype(bool).to_numpy()
        elif k == 'dome':
            m &= df['dome'].fillna(False).astype(bool).to_numpy()
        elif k == 'totline<=':
            m &= (df['total_line'].fillna(999) <= c[1]).to_numpy()
        elif k == 'totline>=':
            m &= (df['total_line'].fillna(-1) >= c[1]).to_numpy()
        elif k == 'over_total':
            m &= df['over_total'].fillna(False).astype(bool).to_numpy()
        elif k in ('leader_opp_terr', 'leader_redzone', 'leader_first', 'leader_3rd_long',
                   'opp_fourth', 'opp_long', 'opp_backed', 'opp_redzone', 'opp_first',
                   'last_score_td', 'last_score_fg', 'last_score_by_leader', 'q4_opp_scoreless',
                   'led_at_half', 'cushion_ok', 'cushion_strict'):
            m &= df[k].fillna(False).astype(bool).to_numpy()
        elif k == 'since_leader>=':
            m &= (df['since_leader'] >= c[1]).to_numpy()
        elif k == 'epa8>=':
            m &= (df['leader_epa8'].fillna(-99) >= c[1]).to_numpy()
        elif k == 'epa12>=':
            m &= (df['leader_epa12'].fillna(-99) >= c[1]).to_numpy()
        else:
            raise ValueError(k)
    return m


def p_binom(n, h, p0):
    if n <= 0 or h <= 0:
        return 1.0
    return float(binom.sf(h - 1, n, p0))


def evaluate(spec, df, folds=None):
    m = apply_spec(spec, df)
    idx = np.flatnonzero(m)
    n = int(len(idx))
    if n == 0:
        return None
    y = df['y'].to_numpy()[idx]
    if spec.get('subject') == 'trailer':
        y = 1 - y
    hits = int(y.sum())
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
               date_hit=round(mean_date_rate, 6), folds=foldres)
    for p0, tag in ((0.97, '097'), (0.80, '080')):
        ps = p_binom(n, hits, p0)
        pg = p_binom(games, ghits, p0)
        pd_ = p_date(p0)
        out[f'p_state{tag}'] = ps
        out[f'p_game{tag}'] = pg
        out[f'p_date{tag}'] = pd_
        out[f'p{tag}_primary'] = max(ps, pg)
        out[f'p{tag}_cons'] = max(ps, pg, pd_)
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


# ---------------------------------------------------------------- variants
def add(V, seen, family, scope, conds, subject='leader'):
    rule = make_name(scope, conds, subject)
    if rule in seen:
        return
    seen.add(rule)
    V.append(dict(family=family, scope=scope, conds=tuple(conds), subject=subject, rule=rule))


def generate_variants():
    V, seen = [], set()
    bases10 = [
        ('Q4', [('margin>=', 7)]),
        ('Q4_OT', [('margin>=', 7)]),
        ('H2', [('margin>=', 8)]),
        ('Q4', [('margin>=', 10)]),
        ('Q4', [('margin>=', 1), ('pclock<=', 300)]),
        ('Q4', [('margin>=', 1), ('pclock<=', 600)]),
        ('H2', [('margin>=', 7), ('reg<=', 600)]),
        ('Q4', [('margin_in', 7, 9), ('pclock<=', 300)]),
        ('Q4', [('margin_in', 7, 9), ('pclock<=', 600)]),
        ('ALL', [('margin>=', 14)]),
    ]
    # A pregame context
    bases_pg = bases10[:7] + [
        ('Q4', [('margin_in', 7, 9), ('pclock<=', 300)]),
        ('Q4', [('margin_in', 10, 13), ('pclock<=', 600)]),
        ('Q4_OT', [('margin_in', 7, 9)]),
    ]
    pg_filters = [('fav',), ('dog',), ('covers_fav',), ('mlprob>=', 0.55), ('mlprob>=', 0.65),
                  ('div',), ('rest_adv',), ('dome',), ('totline<=', 45), ('totline>=', 48),
                  ('over_total',), ('spread>=', 7)]
    for sc, base in bases_pg:
        for f in pg_filters:
            add(V, seen, 'pregame_context', sc, base + [f])
    # B play position
    pos_filters = [('leader_opp_terr',), ('leader_redzone',), ('leader_first',),
                   ('leader_3rd_long',), ('opp_fourth',), ('opp_long',), ('opp_backed',),
                   ('opp_redzone',), ('opp_first',)]
    for sc, base in bases10:
        for f in pos_filters:
            add(V, seen, 'play_position', sc, base + [f])
    # C score history
    hist_filters = [('last_score_td',), ('last_score_fg',), ('last_score_by_leader',),
                    ('since_leader>=', 120), ('since_leader>=', 300), ('since_leader>=', 600),
                    ('led_at_half',), ('q4_opp_scoreless',)]
    for sc, base in bases10:
        for f in hist_filters:
            add(V, seen, 'score_history', sc, base + [f])
    # D pace cushion
    pace_bases = [
        ('Q4', [('margin>=', 7)]), ('Q4_OT', [('margin>=', 7)]), ('H2', [('margin>=', 8)]),
        ('Q4', [('margin>=', 1), ('pclock<=', 300)]),
        ('Q4', [('margin>=', 1), ('pclock<=', 600)]),
        ('Q4', [('margin_in', 7, 9)]), ('Q4', [('margin_in', 10, 13)]),
    ]
    for sc, base in pace_bases:
        for f in [('cushion_ok',), ('cushion_strict',)]:
            add(V, seen, 'pace_cushion', sc, base + [f])
    # E recent EPA
    for sc, base in bases10:
        for f in [('epa8>=', 0.0), ('epa8>=', 0.2), ('epa12>=', 0.2)]:
            add(V, seen, 'recent_epa', sc, base + [f])
    # F band-specific v3
    for lo, hi in ((7, 9), (10, 13), (14, 16)):
        for sc in ('Q4', 'Q4_OT', 'H2'):
            for T in (None, 300, 600):
                base = [('margin_in', lo, hi)] + ([('pclock<=', T)] if T else [])
                for f in [('since_opp>=', 120), ('lead_age>=', 300), ('never_trained',),
                          ('leader_ball',), ('fav',), ('last_score_td',)]:
                    add(V, seen, 'band_specific', sc, base + [f])
    # G hand-built intersections
    inter = [
        ('Q4', [('margin>=', 7), ('since_opp>=', 120), ('lead_age>=', 300)]),
        ('Q4', [('margin>=', 7), ('since_opp>=', 120), ('leader_ball',)]),
        ('Q4', [('margin>=', 7), ('lead_age>=', 300), ('never_trained',)]),
        ('Q4', [('margin>=', 7), ('lead_age>=', 600), ('never_trained',)]),
        ('Q4', [('margin>=', 7), ('tie_age>=', 300), ('lead_changes<=', 1)]),
        ('Q4', [('margin>=', 7), ('lead_age>=', 300), ('lead_changes<=', 1)]),
        ('H2', [('margin>=', 8), ('leader_ball',), ('lead_age>=', 120)]),
        ('H2', [('margin>=', 10), ('lead_age>=', 300), ('never_trained',)]),
        ('Q4', [('margin_in', 7, 9), ('since_opp>=', 120)]),
        ('Q4', [('margin_in', 7, 9), ('lead_age>=', 300)]),
        ('Q4', [('margin_in', 7, 9), ('never_trained',)]),
        ('H2', [('margin_in', 10, 13), ('tie_age>=', 300)]),
        ('Q4', [('margin_in', 10, 13), ('since_opp>=', 120)]),
        ('Q4', [('margin>=', 1), ('pclock<=', 300), ('lead_changes<=', 1), ('since_opp>=', 120)]),
        ('Q4', [('margin>=', 1), ('pclock<=', 300), ('lead_changes<=', 1), ('lead_age>=', 300)]),
        ('Q4', [('margin>=', 7), ('pclock<=', 600), ('since_opp>=', 120), ('lead_age>=', 300)]),
        ('Q4', [('margin>=', 7), ('leader_ball',), ('since_opp>=', 120)]),
        ('H2', [('margin>=', 10), ('pclock<=', 600), ('leader_ball',), ('tie_age>=', 300)]),
        ('Q4', [('margin>=', 14), ('led_at_half',)]),
        ('Q4', [('margin>=', 7), ('fav',), ('since_opp>=', 120)]),
        ('Q4', [('margin>=', 7), ('fav',), ('lead_age>=', 300)]),
        ('Q4', [('margin>=', 7), ('opp_long',)]),
        ('Q4', [('margin>=', 7), ('opp_fourth',)]),
        ('Q4', [('margin>=', 7), ('cushion_ok',)]),
        ('H2', [('margin>=', 10), ('cushion_ok',)]),
        ('Q4', [('margin>=', 7), ('last_score_td',)]),
        ('Q4', [('margin>=', 7), ('leader_opp_terr',)]),
        ('Q4', [('margin>=', 7), ('leader_redzone',)]),
        ('Q4', [('margin>=', 7), ('opp_backed',)]),
        ('Q4', [('margin>=', 7), ('q4_opp_scoreless',)]),
        ('Q4', [('margin_in', 7, 9), ('fav',)]),
        ('Q4', [('margin_in', 7, 9), ('leader_ball',)]),
        ('Q4', [('margin_in', 7, 9), ('last_score_td',)]),
        ('Q4', [('margin_in', 14, 16), ('never_trained',)]),
        ('H2', [('margin_in', 7, 9), ('reg<=', 300), ('leader_ball',)]),
        ('H2', [('margin_in', 10, 13), ('reg<=', 600), ('never_trained',)]),
        ('Q4', [('margin>=', 7), ('pclock<=', 300), ('fav',), ('never_trained',)]),
        ('Q4', [('margin>=', 7), ('pclock<=', 300), ('opp_long',)]),
        ('H2', [('margin>=', 8), ('pclock<=', 600), ('opp_fourth',)]),
        ('Q4', [('margin>=', 1), ('pclock<=', 300), ('opp_fourth',)]),
    ]
    for sc, conds in inter:
        add(V, seen, 'intersections', sc, conds)
    # H negative controls v3
    neg = [
        ('Q1', [('margin>=', 7), ('pclock>=', 300), ('fav',)], 'leader'),
        ('Q1', [('margin>=', 7), ('pclock>=', 300), ('leader_opp_terr',)], 'leader'),
        ('Q2', [('margin>=', 10), ('pclock>=', 300), ('fav',)], 'leader'),
        ('Q2', [('margin>=', 7), ('pclock>=', 600), ('last_score_td',)], 'leader'),
        ('Q3', [('margin>=', 3), ('pclock>=', 600), ('fav',)], 'leader'),
        ('Q1', [('margin>=', 7), ('pclock>=', 300), ('dome',)], 'leader'),
        ('ALL', [('margin>=', 1), ('fav',)], 'leader'),
        ('Q4', [('margin<=', -7), ('pclock<=', 300), ('opp_fourth',)], 'trailer'),
        ('H2', [('margin<=', -10), ('reg<=', 600), ('opp_long',)], 'trailer'),
        ('Q4', [('margin<=', -7), ('pclock<=', 300), ('fav',)], 'trailer'),
        ('Q1', [('margin>=', 14), ('pclock>=', 600), ('dog',)], 'leader'),
        ('H2', [('margin>=', 1), ('reg<=', 1200), ('last_score_td',)], 'leader'),
    ]
    for sc, conds, subj in neg:
        add(V, seen, 'negctrl', sc, conds, subj)
    return V


def main():
    panel = pd.read_parquet(f'{HERE}/panel_pbp_r3.parquet')
    panel['game_id'] = panel['game_id'].astype(str)
    disc = panel[panel['fold'].isin([1, 2])].copy().reset_index(drop=True)
    print('discovery games', disc.game_id.nunique(), 'states', len(disc),
          'dates', disc.et_date.nunique())
    # prior name sets
    prior = set()
    for path, getter in [
        (f'{ROOT}/research/freebuff_runs/gb200_029_nfl_e_live_state_work/results/gb200_029_variant_ledger.jsonl',
         lambda r: r.get('rule')),
        (f'{ROOT}/research/freebuff_runs/gb200_029_refill1_nfl_e_live_state_work/results/refill1_variant_ledger.jsonl',
         lambda r: (r.get('spec') or {}).get('rule') or r.get('rule')),
        (f'{ROOT}/research/freebuff_runs/00_FBQ-GB200-029-R2_work/results/r2_variant_ledger.jsonl',
         lambda r: r.get('rule')),
        (f'{ROOT}/research/freebuff_runs/gb200_029_refill2_nfl_e_live_state_work/results/refill2_variant_ledger.jsonl',
         lambda r: (r.get('spec') or {}).get('rule') or r.get('rule')),
    ]:
        with open(path) as f:
            for line in f:
                try:
                    rr = json.loads(line)
                except Exception:
                    continue
                nm = getter(rr)
                if nm:
                    prior.add(nm)
    print('prior names', len(prior))
    V = generate_variants()
    n_defined = len(V)
    skipped = [v for v in V if v['rule'] in prior]
    V = [v for v in V if v['rule'] not in prior]
    print('variants defined', n_defined, 'prior collisions skipped', len(skipped),
          'new tested', len(V))
    results = []
    for v in V:
        ev = evaluate(v, disc, folds=[1, 2])
        if ev is None:
            results.append(dict(rule=v['rule'], family=v['family'], scope=v['scope'],
                                subject=v['subject'], conds=[list(c) for c in v['conds']],
                                empty=True))
            continue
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
            if not fd or fd.get('n') is None:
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

    def summarize(r):
        return {k: r[k] for k in ('n', 'hits', 'hit', 'games', 'game_hits', 'game_hit', 'dates',
                                  'p097_primary', 'q097_primary', 'bh097_primary', 'bonf097_primary',
                                  'p097_cons', 'q097_cons', 'bh097_cons', 'p080_primary',
                                  'q080_primary', 'bh080_primary', 'bonf080_primary',
                                  'p080_cons', 'q080_cons', 'bh080_cons', 'folds', 'elig97',
                                  'elig_band')}

    def freeze(pool, cap, per_family):
        # pool already sorted; pick family-diverse representatives
        out, fam_count = [], {}
        for r in pool:
            if len(out) >= cap:
                break
            if fam_count.get(r['family'], 0) >= per_family:
                continue
            fam_count[r['family']] = fam_count.get(r['family'], 0) + 1
            out.append(r)
        return out

    near_pool = sorted([r for r in nonempty if r['elig97']],
                       key=lambda r: (-r['game_hit'], -r['hit'], -r['n']))
    band_pool = sorted([r for r in nonempty if r['elig_band']],
                       key=lambda r: (-r['game_hit'], -r['hit'], -r['n']))
    frozen_near = freeze(near_pool, 15, 4)
    frozen_band = freeze(band_pool, 20, 4)
    negs = [r for r in nonempty if r['family'] == 'negctrl']
    frozen = []
    for kind, pool in (('near97', frozen_near), ('band80', frozen_band), ('negctrl', negs)):
        for r in pool:
            spec = dict(family=r['family'], kind=kind, scope=r['scope'], conds=r['conds'],
                        subject=r['subject'], rule=r['rule'])
            frozen.append(dict(spec=spec, discovery=summarize(r)))
    print('BH primary H97', sum(r['bh097_primary'] for r in nonempty),
          'H80', sum(r['bh080_primary'] for r in nonempty),
          '| cons H97', sum(r['bh097_cons'] for r in nonempty),
          'H80', sum(r['bh080_cons'] for r in nonempty))
    print('elig97', len(near_pool), 'elig_band', len(band_pool),
          'frozen near', len(frozen_near), 'frozen band', len(frozen_band),
          'negctrl', len(negs))
    fam_summary = {}
    for r in nonempty:
        fs = fam_summary.setdefault(r['family'], dict(defined=0, nonempty=0, elig97=0,
                                                      elig_band=0, bh97=0, bh80=0))
        fs['nonempty'] += 1
        fs['elig97'] += int(r['elig97'])
        fs['elig_band'] += int(r['elig_band'])
        fs['bh97'] += int(r['bh097_primary'])
        fs['bh80'] += int(r['bh080_primary'])
    for v in V:
        fam_summary[v['family']]['defined'] = fam_summary[v['family']].get('defined', 0) + 1

    summary = dict(
        variants_defined=n_defined, prior_collisions_skipped=len(skipped),
        variants_nonempty=len(nonempty), variants_empty=len(empty),
        family_summary=fam_summary,
        bh_primary=dict(h97=sum(r['bh097_primary'] for r in nonempty),
                        h80=sum(r['bh080_primary'] for r in nonempty),
                        bonf97=sum(r['bonf097_primary'] for r in nonempty),
                        bonf80=sum(r['bonf080_primary'] for r in nonempty)),
        bh_conservative=dict(h97=sum(r['bh097_cons'] for r in nonempty),
                             h80=sum(r['bh080_cons'] for r in nonempty),
                             bonf97=sum(r['bonf097_cons'] for r in nonempty),
                             bonf80=sum(r['bonf080_cons'] for r in nonempty)),
        elig=dict(near97=len(near_pool), band=len(band_pool),
                  near97_cons=sum(r['elig97_cons'] for r in nonempty),
                  band_cons=sum(r['elig_band_cons'] for r in nonempty)),
        frozen=dict(near97=[r['rule'] for r in frozen_near],
                    band80=[r['rule'] for r in frozen_band],
                    negctrl=[r['rule'] for r in negs]),
        discovery=dict(games=int(disc.game_id.nunique()), states=int(len(disc)),
                       dates=int(disc.et_date.nunique())),
    )
    with open(f'{OUT}/r3_scan_summary.json', 'w') as f:
        json.dump(summary, f, indent=1, default=str)
    with open(f'{OUT}/r3_frozen_rules.json', 'w') as f:
        json.dump(frozen, f, indent=1, default=str)
    with open(f'{OUT}/r3_variant_ledger.jsonl', 'w') as f:
        for r in results:
            f.write(json.dumps(r, default=str) + '\n')
    print('wrote', OUT)


if __name__ == '__main__':
    main()
