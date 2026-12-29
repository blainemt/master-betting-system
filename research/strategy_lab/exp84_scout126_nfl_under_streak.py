#!/usr/bin/env python3
"""Exp 84: Scout #126 (scout-2026-12-01-126) NFL league-wide under-streak momentum. PAPER / READ-ONLY. Strategy Lab, 2026-12-01 PT.

SPEC + KILL RULE FROZEN HERE BEFORE ANY OOS LOOK (sha256 of this file printed into results).
Hypothesis: after weeks where unders hit >=60% league-wide, unders keep profiting next week (SSRN 4454140 abstract).
Data: nflverse nfldata games.csv (public GitHub, fetched 2026-12-01 14:09 PT into exp84_cache/games.csv, sha recorded).
  total_line / under_odds / over_odds are nflverse's consensus closing-ish lines (not Kalshi). game_type == 'REG' only,
  seasons 2021..2026, games with a final score and a total_line and both odds.
Outcome per game: under = total < total_line; push = equal (push excluded from hit rate, 0 return in ROI).
Signal: U1(w) = under share of non-push games in week w-1 of the SAME season (week 1 has no signal).
  Primary: U1 >= 0.60 -> flat $1 under on every game in week w. Secondary (descriptive): U2 / U3 = pooled under share over the
  prior 2 / 3 weeks (same season, needs full window) >= 0.60; and slope of game (final - close) on prior-week U1.
Split (chronological): TRAIN seasons 2021-2024, OOS seasons 2025-2026 (2026 through latest scored week).
Market comparison per game: imp_u = 1/decimal(under_odds) (vig-inclusive break-even), devig p_u = imp_u/(imp_u+imp_o).
  Metrics in signal weeks: hit rate, hit - mean p_u (beats devigged market?), hit - mean imp_u, ROI per $1 at under_odds.
CIs: week-clustered bootstrap, 2000 reps, rng seed 126, resample signal weeks (season-week) with replacement; percentile 95%.
KILL RULE (frozen): PASS only if ALL of: (a) TRAIN primary hit rate > 0.524; (b) OOS primary hit-rate CI lower > OOS mean imp_u;
  (c) OOS primary ROI CI lower > 0. Else KILL. Secondary cuts cannot rescue a KILL (leads only). Line drift (open->close)
  cannot be tested: nflverse has no open lines -> reported as NOT TESTED.
"""
import hashlib, json, os, sys
import numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); CSV = os.path.join(H, 'exp84_cache', 'games.csv')
SHA_SELF = hashlib.sha256(open(__file__, 'rb').read()).hexdigest(); SHA_CSV = hashlib.sha256(open(CSV, 'rb').read()).hexdigest()
d = pd.read_csv(CSV)
d = d[(d.game_type == 'REG') & (d.season >= 2021)].dropna(subset=['total', 'total_line', 'under_odds', 'over_odds']).copy()
dec = lambda a: np.where(a > 0, 1 + a / 100.0, 1 + 100.0 / np.abs(a))
d['du'] = dec(d.under_odds); d['imp_u'] = 1 / d.du; d['imp_o'] = 1 / dec(d.over_odds); d['p_u'] = d.imp_u / (d.imp_u + d.imp_o)
d['push'] = d.total == d.total_line; d['under'] = (d.total < d.total_line).astype(float); d['resid'] = d.total - d.total_line
d['ret'] = np.where(d.push, 0.0, np.where(d.under == 1, d.du - 1, -1.0))
wk = d[~d.push].groupby(['season', 'week']).agg(u=('under', 'sum'), n=('under', 'size')).reset_index()
def roll(k):
    out = {}
    for s, g in wk.groupby('season'):
        g = g.set_index('week')
        for w in g.index:
            prev = [w - i for i in range(1, k + 1)]
            if all(p in g.index for p in prev): out[(s, w)] = g.loc[prev, 'u'].sum() / g.loc[prev, 'n'].sum()
    return out
for k in (1, 2, 3):
    m = roll(k); d[f'U{k}'] = [m.get((s, w), np.nan) for s, w in zip(d.season, d.week)]
d['cl'] = d.season.astype(str) + '-' + d.week.astype(str)
d['split'] = np.where(d.season <= 2024, 'TRAIN', 'OOS')
rng = np.random.default_rng(126)
def stats(x, boot=True):
    np_ = x[~x.push]
    r = dict(n_games=int(len(x)), n_nonpush=int(len(np_)), n_weeks=int(x.cl.nunique()), hit=float(np_.under.mean()) if len(np_) else None,
             mean_p_u=float(np_.p_u.mean()) if len(np_) else None, mean_imp_u=float(np_.imp_u.mean()) if len(np_) else None,
             roi=float(x.ret.mean()) if len(x) else None, mean_resid=float(x.resid.mean()) if len(x) else None)
    if len(np_):
        r['hit_minus_p_u'] = r['hit'] - r['mean_p_u']; r['hit_minus_imp_u'] = r['hit'] - r['mean_imp_u']
    if boot and x.cl.nunique() >= 2:
        groups = {c: g for c, g in x.groupby('cl')}; keys = list(groups); B = {k: [] for k in ('hit', 'hit_minus_p_u', 'hit_minus_imp_u', 'roi')}
        for _ in range(2000):
            s = pd.concat([groups[k] for k in rng.choice(keys, len(keys))]); q = s[~s.push]
            if not len(q): continue
            h = q.under.mean(); B['hit'].append(h); B['hit_minus_p_u'].append(h - q.p_u.mean()); B['hit_minus_imp_u'].append(h - q.imp_u.mean()); B['roi'].append(s.ret.mean())
        for k, v in B.items(): r[k + '_ci'] = [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))]
    return r
R = dict(exp=84, hypothesis='scout-2026-12-01-126', sha256_script=SHA_SELF, sha256_csv=SHA_CSV,
         seasons={sp: sorted(map(int, d[d.split == sp].season.unique())) for sp in ('TRAIN', 'OOS')},
         oos_last_gameday=str(d[d.split == 'OOS'].gameday.max()), push_rate=float(d.push.mean()))
for sp in ('TRAIN', 'OOS'):
    x = d[d.split == sp]; R[sp] = dict(all_games=stats(x, boot=False))
    for k in (1, 2, 3):
        sig = x[x[f'U{k}'] >= 0.60]; non = x[x[f'U{k}'] < 0.60]
        R[sp][f'U{k}>=0.60'] = stats(sig); R[sp][f'U{k}<0.60'] = stats(non, boot=False)
    # slope of residual on prior-week U1, week-clustered bootstrap
    y = x.dropna(subset=['U1']); groups = {c: g for c, g in y.groupby('cl')}; keys = list(groups)
    sl = lambda s: float(np.polyfit(s.U1, s.resid, 1)[0])
    bs = [sl(pd.concat([groups[k] for k in rng.choice(keys, len(keys))])) for _ in range(2000)]
    R[sp]['slope_resid_on_U1'] = dict(est=sl(y), ci=[float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))], n=int(len(y)), weeks=len(keys),
                                      note='points of (final - close) per +1.0 of prior-week under share')
P_tr = R['TRAIN']['U1>=0.60']; P_oos = R['OOS']['U1>=0.60']
a = P_tr['hit'] is not None and P_tr['hit'] > 0.524
b = P_oos.get('hit_ci') is not None and P_oos['hit_ci'][0] > P_oos['mean_imp_u']
c = P_oos.get('roi_ci') is not None and P_oos['roi_ci'][0] > 0
R['kill_rule'] = dict(a_train_hit_gt_0524=bool(a), b_oos_hit_ci_lo_gt_breakeven=bool(b), c_oos_roi_ci_lo_gt_0=bool(c))
R['verdict'] = 'PASS' if (a and b and c) else 'KILL'; R['line_drift'] = 'NOT TESTED (no open lines in nflverse)'
json.dump(R, open(os.path.join(H, 'exp84_scout126_results.json'), 'w'), indent=1)
print(json.dumps(R, indent=1))
