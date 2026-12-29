#!/usr/bin/env python3
"""Exp 105 (SL-3 steering, IDEA-2026-12-01-142): NCAAB moneyline favorites 93-99.5c -- the Brier / log-loss vs ask check E3a skipped, plus a
paired night-level comparison vs KXNBAPTS/KXNBAREB >=0.90 legs.  EXPLORATORY.  Read-only (exp95 side table /tmp/lpe_cbb_sides.parquet, exp43 via lpe2_load).
Per game: ONE row (highest-ask side; YES-fav and NO-dog are the same bet).  Game-clustered bootstrap (night-clustered for the paired delta)."""
import os, sys, json, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); import lpe2_load; from lpe_common import holdout_line
rng = np.random.default_rng(142); OUT = {}
C = pd.read_parquet('/tmp/lpe_cbb_sides.parquet'); C = C[(C.mkt == 'CBB_GAME') & (C.a >= 0.93) & (C.a <= 0.995) & (C.spread <= 0.06)]
def dedup(df):
    df = df.sort_values('a', ascending=False); return df.drop_duplicates(['game_id', 'horizon'])
def bs(a, y): return (a - y) ** 2
def ll(a, y): a = np.clip(a, 1e-4, 1 - 1e-4); return -(y * np.log(a) + (1 - y) * np.log(1 - a))
def cluster_ci(g, f, B=3000):
    """one row per game, so game-cluster == row resample; f(frame)->per-row array, stat = mean"""
    v = np.asarray(f(g), float); idx = rng.integers(0, len(v), (B, len(v))); return [round(float(x), 4) for x in np.percentile(v[idx].mean(1), [2.5, 97.5])]
res = {}
for hz in ('last', 't6'):
    X = dedup(C[C.horizon == hz]).copy(); X['cl'] = X.game_id
    dev = X[X.win == 'dev_cbb_2025_26']; hold = X[X.win == 'holdout_cbb_2026_27']; bar = X[X.win == 'barred_nov28']
    if hz == 'last' or True:
        # dev-fitted recalibration: p_alt = a + delta_dev (delta = dev mean(y-a), the single parameter an informed rival would use). Applied OUT of sample to holdout.
        delta = float((dev.y - dev.a).mean())
    for nm, S in (('dev_cbb_2025_26', dev), ('holdout_cbb_2026_27', hold), ('barred_nov28', bar)):
        if len(S) < 20: res[f'{hz}|{nm}'] = dict(n=len(S)); continue
        S = S.copy(); S['cl'] = S.game_id
        d_mean = lambda s: (s.y - s.a).values
        d_ret = lambda s: s.ret.values
        d_bs_alt = lambda s: (bs(s.a, s.y) - bs(np.clip(s.a + delta, 0.01, 0.995), s.y)).values   # >0 => ask is WORSE than dev-recalibrated
        d_ll_alt = lambda s: (ll(s.a, s.y) - ll(np.clip(s.a + delta, 0.01, 0.995), s.y)).values
        res[f'{hz}|{nm}'] = dict(n_games=int(len(S)), mean_ask=round(float(S.a.mean()), 4), hit=round(float(S.y.mean()), 4), mean_y_minus_ask=round(float(d_mean(S).mean()), 4), ci_y_minus_ask=cluster_ci(S, d_mean),
            mean_ret_after_fee_per_dollar_of_ask=round(float(d_ret(S).mean()), 4), ci_ret=cluster_ci(S, d_ret),
            brier_ask=round(float(bs(S.a, S.y).mean()), 5), logloss_ask=round(float(ll(S.a, S.y).mean()), 5),
            brier_ask_minus_recal=round(float(d_bs_alt(S).mean()), 6), ci_brier_delta=cluster_ci(S, d_bs_alt), logloss_ask_minus_recal=round(float(d_ll_alt(S).mean()), 6), ci_logloss_delta=cluster_ci(S, d_ll_alt),
            recal_delta_from_dev=round(delta, 4), losses=int((1 - S.y).sum()),
            note='delta>0 on brier/logloss means the ask is a WORSE probability than ask+delta_dev. In dev the recal is in-sample (optimistic for the rival); in holdout it is out-of-sample.',
            **{k: v for k, v in holdout_line(S.start, S.game_id, nm).items() if k not in ('label', 'n_games')}, n_games_holdout_line=len(set(S.game_id)))
OUT['NCAAB_fav_93_995_dedup_per_game'] = res
# ---- pooled dev+holdout, and by-ask sub-band
X = dedup(C[(C.horizon == 'last') & C.win.isin(['dev_cbb_2025_26', 'holdout_cbb_2026_27'])]).copy(); X['cl'] = X.game_id
sub = {}
for lo, hi in ((0.93, 0.96), (0.96, 0.98), (0.98, 0.995)):
    S = X[(X.a >= lo) & (X.a < hi)]
    if len(S) >= 30: sub[f'{lo}-{hi}'] = dict(n=int(len(S)), mean_ask=round(float(S.a.mean()), 4), hit=round(float(S.y.mean()), 4), losses=int((1 - S.y).sum()), ci_y_minus_ask=cluster_ci(S, lambda s: (s.y - s.a).values, B=1500))
OUT['by_ask_subband_dev_plus_holdout_last'] = sub
# ---- paired night-level comparison vs KXNBAPTS/REB >=0.90 legs (same nights, holdout window Nov 6-27; the only nights PTS/REB exist)
E = lpe2_load.load(); E = E[(E.a >= 0.90) & (E.a <= 0.99) & E.binary & E.series.isin(['KXNBAPTS', 'KXNBAREB'])]
E = E.assign(ret=lambda d: d.y - d.a - 0.07 * d.a * (1 - d.a))
hold = dedup(C[(C.horizon == 'last') & (C.win == 'holdout_cbb_2026_27') & (C.start >= '2026-11-06') & (C.start <= '2026-11-27')]).copy()
hold = hold[hold.a >= 0.93]
nights = sorted(set(hold.start) & set(E.day))
cb = hold[hold.start.isin(nights)]; pr = E[E.day.isin(nights)]
nt = pd.DataFrame({'cbb_gap': cb.groupby('start').apply(lambda s: (s.y - s.a).mean()), 'cbb_n': cb.groupby('start').size(), 'prop_gap': pr.groupby('day').apply(lambda s: (s.y - s.a).mean()), 'prop_n': pr.groupby('day').size()}).dropna()
nt['delta'] = nt.cbb_gap - nt.prop_gap
w = lambda c: c  # equal-night weights
B = 4000; idx = rng.integers(0, len(nt), (B, len(nt))); bd = nt.delta.values[idx].mean(1)
OUT['paired_vs_PTS_REB_ge90_same_nights'] = dict(n_nights=int(len(nt)), nights=list(nt.index), cbb_mean_gap=round(float(nt.cbb_gap.mean()), 4), prop_mean_gap=round(float(nt.prop_gap.mean()), 4),
    paired_delta_cbb_minus_prop=round(float(nt.delta.mean()), 4), ci95_night_bootstrap=[round(float(x), 4) for x in np.percentile(bd, [2.5, 97.5])],
    cbb_games=int(len(cb)), prop_legs=int(len(pr)), note='gap = realized hit - ask per leg, equal weight per night. PTS/REB legs are one-per-(player,series) side with ask .90-.99; CBB games Nov 6-27 only (no barred days).',
    **{k: v for k, v in holdout_line(nt.index, None, 'paired').items() if k != 'label'})
OUT['PTS_REB_ge90_own'] = dict(n=int(len(pr)), mean_ask=round(float(pr.a.mean()), 4), hit=round(float(pr.y.mean()), 4), gap=round(float((pr.y - pr.a).mean()), 4))
OUT['E3a_numbers_verified_vs_exp95'] = {k: v for k, v in json.load(open(os.path.join(H, 'exp95_cbb_favorites_results.json'))).items() if k.startswith('last|') and 'CBB_GAME|ask0.93-0.995' in k}
pl = {}
for w in ('dev_cbb_2025_26', 'holdout_cbb_2026_27'):
    S = dedup(C[(C.horizon == 'last') & (C.win == w)]); p = 1 - S.a.values; L = (np.random.default_rng(1).random((200000, len(p))) < p).sum(1); obs = int((1 - S.y).sum())
    pl[w] = dict(n_games=int(len(S)), observed_losses=obs, expected_losses_at_ask=round(float(p.sum()), 2), P_losses_le_observed=round(float((L <= obs).mean()), 4))
OUT['loss_count_vs_ask_expectation'] = pl
json.dump(OUT, open(os.path.join(H, 'exp105_idea142_results.json'), 'w'), indent=1, default=str)
for k, v in OUT.items(): print(k, json.dumps(v, default=str)[:1800])
