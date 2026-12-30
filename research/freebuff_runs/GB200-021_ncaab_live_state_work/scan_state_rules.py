#!/usr/bin/env python3
"""GB200-021 NCAAB E_live_state: discovery scan of live-state rules where the
leading side wins >=97%. Discovery only (ET dates 2026-12-09..2026-12-27);
holdout rows (>=2026-12-28) are never read for tuning here.
Writes compact results/ledger in this work dir.
"""
import json, os
import numpy as np
import pandas as pd
from scipy.stats import binomtest

HERE = os.path.dirname(os.path.abspath(__file__))
s = pd.read_parquet(f'{HERE}/panel/live_states_panel.parquet')
s = s[(s['y'] >= 0) & (s['period'] >= 1)].copy()
# rem_half = seconds left in current half/period: period1 has 1200s half; 2H sec_remaining is total game clock <=1200;
# OT sec_remaining is remaining in OT <=300
s['rem_period'] = np.where(s['period'] == 1, np.maximum(0.0, s['sec_remaining'] - 1200.0), s['sec_remaining'])
disc = s[s['is_holdout'] == 0].copy()
print('discovery state rows', len(disc), 'events', disc['event_id'].nunique(),
      'dates', disc['et_date'].nunique())

FOLDS = [
    ('F1', '2026-12-09', '2026-12-13'),
    ('F2', '2026-12-14', '2026-12-18'),
    ('F3', '2026-12-19', '2026-12-21'),
    ('F4', '2026-12-22', '2026-12-27'),
]
for fn, a, b in FOLDS:
    disc.loc[(disc.et_date >= a) & (disc.et_date <= b), 'fold'] = fn

# sort by event/time so first-entry per game = earliest qualifying state
disc = disc.sort_values(['event_id', 'fetched_at']).reset_index(drop=True)

PERIOD_GROUPS = {
    'P1': lambda p: p == 1,
    'P2': lambda p: p == 2,
    'P2_OT': lambda p: p >= 2,
    'ANY': lambda p: p >= 1,
}
MARGINS = [3, 5, 7, 8, 10, 12, 14, 15, 16, 18, 20, 22, 25, 30]
SECS = [30, 60, 90, 120, 180, 240, 300, 360, 420, 480, 600, 900, 1200]
P1_SECS = [30, 60, 90, 120, 180, 240, 300, 360, 420, 480, 600, 900, 1200]

rows = []


def add_variant(rule, key, sub):
    n = len(sub)
    if n == 0:
        return
    hits = int(sub['y'].sum())
    hit = hits / n
    first = sub.groupby('event_id', sort=False).head(1)
    gn = len(first); ghits = int(first['y'].sum()); ghit = ghits / gn
    gdates = first['et_date'].nunique()
    fold_pass = 0; fold_n = 0; fold_detail = {}
    for fn, a, b in FOLDS:
        f = first[(first.et_date >= a) & (first.et_date <= b)]
        fold_detail[fn] = [len(f), None if len(f) == 0 else round(float(f['y'].mean()), 4)]
        if len(f) >= 5:
            fold_n += 1
            if f['y'].mean() >= 0.95:
                fold_pass += 1
    p95 = float(binomtest(ghits, gn, 0.95, alternative='greater').pvalue)
    p97 = float(binomtest(ghits, gn, 0.97, alternative='greater').pvalue)
    rows.append(dict(
        rule=rule, **key,
        n=n, hits=hits, hit=round(hit, 6),
        games=gn, game_hits=ghits, game_hit=round(ghit, 6),
        dates=gdates, fold_pass=fold_pass, fold_n=fold_n, fold_detail=fold_detail,
        p_vs_095=p95, p_vs_097=p97,
    ))


for pname, pfn in PERIOD_GROUPS.items():
    pmask = pfn(disc['period'].values)
    if pname == 'P1':
        # first-half rules use remaining time in the half
        tvals = disc['rem_period'].values
        secs = P1_SECS
    else:
        tvals = disc['sec_remaining'].values
        secs = SECS
    for M in MARGINS:
        mmask = pmask & (disc['abs_margin'].values >= M)
        for T in secs:
            mask = mmask & (tvals <= T)
            add_variant(f'{pname}|margin>={M}|{"remhalf" if pname == "P1" else "sec"}<={T}',
                        dict(period_group=pname, margin_min=M, sec_max=T),
                        disc[mask])

res = pd.DataFrame(rows)
print('variants with n>0:', len(res))


def bh(pvals, alpha=0.10):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    order = np.argsort(p)
    q = np.empty(m)
    prev = 1.0
    for rank in range(m - 1, -1, -1):
        i = order[rank]
        val = p[i] * m / (rank + 1)
        prev = min(prev, val)
        q[i] = min(1.0, prev)
    return q <= alpha, q


rej, q = bh(res['p_vs_095'].values, 0.10)
res['bh_q'] = q
res['bh_pass'] = rej
# Bonferroni alpha = 0.10 / m on discovery game-level p
res['bonf_pass'] = res['p_vs_095'].values <= (0.10 / len(res))

fold_req = np.maximum(1, res['fold_n'].values - 1)
elig = (res.hit >= 0.97) & (res.game_hit >= 0.97) & (res.bh_q <= 0.10) & (res.fold_pass.values >= fold_req)
cand = res[elig].copy().sort_values(['games', 'hit'], ascending=[False, False])
print('candidates >=97%, BH pass, fold stability:', len(cand))
print(cand[['rule', 'n', 'hit', 'games', 'game_hit', 'dates', 'fold_pass', 'fold_n', 'bh_q']].head(30).to_string(index=False))

# Representative frozen candidate set: for each margin bucket pick the broadest time window
# (largest sec_max) that meets: hit>=0.97, game_hit>=0.97, games>=100, all folds pass, BH pass.
frozen = []
for pname in ['P2', 'P1', 'P2_OT']:
    for M in [3, 5, 7, 10, 15, 20]:
        sub = res[(res.period_group == pname) & (res.margin_min == M)]
        ok = sub[(sub.hit >= 0.97) & (sub.game_hit >= 0.97) & (sub.games >= 100) &
                 (sub.bh_q <= 0.10) & (sub.fold_pass >= sub.fold_n) & (sub.fold_n >= 1)]
        if len(ok):
            best = ok.sort_values('sec_max', ascending=False).iloc[0]
            frozen.append(dict(rule=best['rule'], period_group=pname, margin_min=int(M),
                               sec_max=int(best['sec_max']),
                               n=int(best['n']), hit=float(best['hit']),
                               games=int(best['games']), game_hit=float(best['game_hit']),
                               fold_pass=int(best['fold_pass']), fold_n=int(best['fold_n']),
                               bh_q=float(best['bh_q']), p_vs_095=float(best['p_vs_095']),
                               fold_detail=best['fold_detail']))
print('\nRepresentative frozen candidates:')
for f in frozen:
    print(f"{f['rule']:35s} n={f['n']:6d} hit={f['hit']:.4f} games={f['games']:4d} ghit={f['game_hit']:.4f} folds={f['fold_pass']}/{f['fold_n']} q={f['bh_q']:.2g}")

os.makedirs(f'{HERE}/results', exist_ok=True)
res.to_json(f'{HERE}/results/state_rule_scan_discovery.json', orient='records')
cand.to_json(f'{HERE}/results/state_rule_candidates_discovery.json', orient='records')
with open(f'{HERE}/results/frozen_state_rules.json', 'w') as fh:
    json.dump({'created_for': 'GB200-021 NCAAB E_live_state',
               'frozen_before_holdout_scoring': True,
               'discovery_dates': '2026-12-09..2026-12-27',
               'holdout_dates': '2026-12-28+',
               'criterion': 'discovery hit>=0.97, game-first-entry hit>=0.97, BH q<=0.10, all folds with n>=5 hit>=0.95',
               'rules': frozen}, fh, indent=1)
print('\nsaved', len(res), 'variants and', len(frozen), 'frozen candidates')
