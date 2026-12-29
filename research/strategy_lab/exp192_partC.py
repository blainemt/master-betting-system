"""Exp 192 Part C (Data Guardian flag on chalk_capture 0.90+). Spec exp192_SPEC_exploratory.md. Read-only on chalk_capture/data; nothing there is written or committed."""
import os, json, gzip, collections, numpy as np, pandas as pd
SD = '/workspace/master-betting/research/strategy_lab'; CD = f'{SD}/chalk_capture/data'; B = 2000; SEED = 252
OUT = dict(spec_sha256=open(f'{SD}/exp192_SHA256_spec.txt').read().split()[0])
def readgz(p):
    with gzip.open(p, 'rt') as f: return [json.loads(l) for l in f if l.strip()]
snaps = []
for f in sorted(os.listdir(CD)):
    if f.startswith('snap_') and f.endswith('.jsonl.gz'): snaps += readgz(f'{CD}/{f}')
S = {}
for l in open(f'{CD}/settled.jsonl'):
    if l.strip(): r = json.loads(l); S[r['ticker']] = r
SN = pd.DataFrame(snaps)
OUT['snap_rows'] = int(len(SN)); OUT['snap_pairs'] = int(SN.drop_duplicates(['ticker', 'side']).shape[0]); OUT['settled_tickers'] = len(S)
dup = SN.groupby(['ticker', 'side']).size(); OUT['dup_snapshots_per_pair'] = {'mean': round(float(dup.mean()), 2), 'max': int(dup.max()), 'pairs_with_gt1': int((dup > 1).sum())}
# independent rebuild of the report's leg set
best = {}
for r in snaps:
    k = (r['ticker'], r['side'])
    if r['ticker'] not in S: continue
    if k not in best or abs(r['hours_to_occ'] - 5.0) < abs(best[k]['hours_to_occ'] - 5.0): best[k] = r
rows = []
for (t, side), r in best.items():
    s = S[t]; v = 1.0 if s['result'] == 'yes' else 0.0 if s['result'] == 'no' else float(s.get('settlement_value_dollars') or 0); y = v if side == 'yes' else 1 - v
    ev = r['event']; gm = ev.split('-')[1] if '-' in ev else ev; seg = t.split('-')
    rows.append(dict(ticker=t, side=side, sport=r['sport'], mtype=r['mtype'], series=seg[0], event=ev, game=r['sport'] + ':' + gm, day=r['occ'][:10], a=r['ask'], bid=r['bid'], y=y, binary=s['result'] in ('yes', 'no'), spread=r['spread'], h=r['hours_to_occ'], size=r['ask_size'], fam=r['sport'] + ':' + ev + ':' + seg[0] + (':' + seg[2].rstrip('0123456789') if r['mtype'] == 'PROP' and len(seg) > 2 else ''), strike=r.get('strike')))
D = pd.DataFrame(rows); D['gap'] = (D.y - D.a)
H = D[D.a >= .90].copy()
def gap(x, seed=SEED):
    if len(x) == 0: return dict(n_legs=0)
    g = x.groupby('game').gap; S_ = g.sum().values; N_ = g.size().values; n = len(S_); m = S_.sum() / N_.sum()
    o = None
    if n >= 2:
        rng = np.random.default_rng(seed); idx = rng.integers(n, size=(B, n)); o = S_[idx].sum(1) / N_[idx].sum(1)
    return dict(n_legs=int(len(x)), n_games=int(n), n_days=int(x.day.nunique()), date_min=x.day.min(), date_max=x.day.max(), mean_ask=round(float(x.a.mean()), 4), hit=round(float(x.y.mean()), 4), hit_minus_ask_pp=round(float(m) * 100, 2),
                CI95=None if o is None else [round(float(np.percentile(o, 2.5)) * 100, 2), round(float(np.percentile(o, 97.5)) * 100, 2)], flag='TOO SHORT (n_days<14)' if x.day.nunique() < 14 else 'ok')
OUT['reproduce'] = {sp: gap(H[H.sport == sp]) for sp in ('NBA', 'NHL', 'CBB', 'NFL') if (H.sport == sp).any()}
def bands(x):
    return {'<=.02': x[x.spread <= .02], '.02-.05': x[(x.spread > .02) & (x.spread <= .05)], '>.05': x[x.spread > .05]}
for sp in ('NBA', 'NHL'):
    X = H[H.sport == sp]; R = {}
    R['all'] = gap(X)
    R['by_spread'] = {k: gap(v) for k, v in bands(X).items()}
    R['by_mtype'] = {k: gap(v) for k, v in X.groupby('mtype')}
    R['by_side'] = {k: gap(v) for k, v in X.groupby('side')}
    R['by_mtype_x_spread'] = {f'{m}|{b}': gap(v) for m, g in X.groupby('mtype') for b, v in bands(g).items() if len(v)}
    R['by_horizon'] = {'<=7h': gap(X[X.h <= 7]), '>7h': gap(X[X.h > 7])}
    R['horizon_dist_h'] = {q: round(float(X.h.quantile(q)), 2) for q in (.1, .5, .9)}
    R['by_size'] = {k: gap(v) for k, v in {'<=100': X[X['size'] <= 100], '100-1000': X[(X['size'] > 100) & (X['size'] <= 1000)], '>1000': X[X['size'] > 1000]}.items() if len(v)}
    R['scalar_rows'] = int((~X.binary).sum()); R['binary_only'] = gap(X[X.binary])
    R['bid_le_0.5_share'] = round(float((X.bid <= 0.5).mean()), 3)
    gl = X.groupby('game').size(); R['legs_per_game'] = {'min': int(gl.min()), 'median': float(gl.median()), 'max': int(gl.max()), 'n_games': int(len(gl))}
    fl = X.groupby('fam').size(); R['ladder_families'] = {'n_families': int(len(fl)), 'median_legs': float(fl.median()), 'max_legs': int(fl.max())}
    # leave-one-game-out range of pooled gap
    loo = {g: float((X[X.game != g].gap.mean()) * 100) for g in X.game.unique()}; R['loo_game_gap_pp'] = {'min': round(min(loo.values()), 2), 'max': round(max(loo.values()), 2), 'worst_game_removed': min(loo, key=loo.get)}
    gg = X.groupby('game').agg(n=('gap', 'size'), gap=('gap', 'mean')); R['per_game_gap_pp'] = {k: dict(n=int(v.n), gap=round(float(v.gap) * 100, 1)) for k, v in gg.iterrows()}
    # attribution candidates: remove slice, check remainder within +/-3pp
    cand = {'wide_spread(>.02)': X[X.spread <= .02], 'bid<=.5': X[X.bid > .5], 'only_PROP': X[X.mtype == 'PROP'], 'drop_SPREAD_TOTAL': X[~X.mtype.isin(['SPREAD', 'TOTAL'])], 'only_yes': X[X.side == 'yes'], 'only_no': X[X.side == 'no'], 'horizon<=7h': X[X.h <= 7], 'binary_only': X[X.binary], 'dedupe_one_leg_per_family(max ask)': X.sort_values('a', ascending=False).drop_duplicates('fam')}
    R['attribution_remainders'] = {k: gap(v) for k, v in cand.items()}
    OUT[sp] = R
# grading check vs U1 (same tickers), unsettled and duplicates
U = pd.read_pickle('/workspace/exp189_work/u1_D.pkl')[['ticker', 'side', 'y', 'a', 'binary']].rename(columns={'y': 'y_u1', 'a': 'a_u1', 'binary': 'binary_u1'})
J = D.merge(U.drop_duplicates(['ticker', 'side']), on=['ticker', 'side'], how='inner')
OUT['grading_check_vs_U1'] = dict(overlap_legs=int(len(J)), overlap_ge90=int((J.a >= .9).sum()), y_disagree=int((J.y != J.y_u1).sum()), y_disagree_ge90=int(((J.y != J.y_u1) & (J.a >= .9)).sum()),
                                  by_sport=J.groupby('sport').apply(lambda z: dict(n=len(z), disagree=int((z.y != z.y_u1).sum()))).to_dict(), binary_disagree=int((J.binary != J.binary_u1).sum()))
dis = J[(J.y != J.y_u1)].head(10); OUT['grading_check_examples'] = dis[['ticker', 'side', 'a', 'y', 'y_u1', 'binary']].to_dict('records')
pairs = SN[SN.ask >= .90].drop_duplicates(['ticker', 'side']); un = pairs[~pairs.ticker.isin(list(S))]
OUT['unsettled_pairs_ge90'] = dict(total_pairs_ge90=int(len(pairs)), not_in_settled=int(len(un)), by_sport=un.sport.value_counts().to_dict(), enter_hit_rate=0, note='report/rebuild require ticker in settled.jsonl; unsettled pairs are excluded, not counted as misses')
OUT['pairs_snapshots_ge90_only_leg_picked_nearest_5h'] = 'asks filtered AFTER choosing the snapshot nearest 5h; legs enter only if that snapshot has ask >= .90'
# selection effect: ask at nearest-5h snapshot vs ask at the LAST snapshot of the pair (price drift)
last = SN.sort_values('hours_to_occ').drop_duplicates(['ticker', 'side'], keep='first')[['ticker', 'side', 'ask', 'hours_to_occ']].rename(columns={'ask': 'ask_last', 'hours_to_occ': 'h_last'})
Z = H.merge(last, on=['ticker', 'side'], how='left'); Z['drift'] = Z.ask_last - Z.a
OUT['price_drift_nearest5h_to_last_snapshot'] = {sp: dict(n=int(len(g)), mean_h_last=round(float(g.h_last.mean()), 2), mean_drift=round(float(g.drift.mean()), 4), share_last_below_90=round(float((g.ask_last < .90).mean()), 3), share_last_missing=round(float(g.ask_last.isna().mean()), 3)) for sp, g in Z.groupby('sport') if sp in ('NBA', 'NHL')}
json.dump(OUT, open(f'{SD}/exp192_partC_results.json', 'w'), indent=1, default=str)
def sh(k, v): print(k, json.dumps(v, default=str)[:900])
sh('REPRO', OUT['reproduce'])
for sp in ('NBA', 'NHL'):
    R = OUT[sp]; print('=====', sp)
    for k in ('by_spread', 'by_mtype', 'by_side', 'by_horizon', 'by_size'): sh(k, R[k])
    for k in ('by_mtype_x_spread', 'attribution_remainders'): sh(k, R[k])
    for k in ('scalar_rows', 'binary_only', 'bid_le_0.5_share', 'legs_per_game', 'ladder_families', 'loo_game_gap_pp', 'horizon_dist_h'): sh(k, R[k])
    sh('per_game', R['per_game_gap_pp'])
sh('GRADING', OUT['grading_check_vs_U1']); sh('GRADING_EX', OUT['grading_check_examples']); sh('UNSETTLED', OUT['unsettled_pairs_ge90']); sh('DUP', OUT['dup_snapshots_per_pair']); sh('DRIFT', OUT['price_drift_nearest5h_to_last_snapshot'])
