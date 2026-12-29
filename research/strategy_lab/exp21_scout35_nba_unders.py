#!/usr/bin/env python3
"""Strategy Lab Exp 21 (scout-2026-11-29-35, oddsloft prop-results): NBA prop lines sit high / unders win, esp. 3PM. PAPER ONLY.
Read-only inputs: paper-trial leg_grades (Kalshi ~11 AM PT build-snapshot asks, graded) and the book panel
research/book_evolution/data/props_panel.parquet (13 US books, 2023-24..2025-26). No network, no DB, no orders.

Bars written BEFORE running (Cycle 13):
 (K1, the scout's claim on Kalshi) NBA 3PT YES hit-ask < 0 with game-clustered 95% CI upper < 0 in BOTH chrono halves
     (early = Nov 6-20, late = Nov 21-28).  REB/AST: same test, reported, no correction claimed.
 (K2, actionable) NBA 3PT NO (under) hit-ask > 0 with game-CI lower > 0 in the LATE half and > 0 point estimate early.
     Kalshi taker fee (~0.07*p*(1-p) per contract, up to ~1.75 pts) is NOT subtracted; it only makes K2 harder.
 (B1, book replication) 3PM under hit - consensus de-vig p_under > 0, event-CI lower > 0 in holdout 2025-26 AND train.
 (B2, book actionable) 3PM under hit - consensus RAW implied under price (with vig) > 0, CI lower > 0 in holdout.
Anything else found is a post-hoc lead, not an edge."""
import json, gzip, glob, os, collections
import numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SL = os.path.join(ROOT, 'research/strategy_lab')
PT = os.path.join(ROOT, 'data/paper_trial_2026-11-06_to_2026-12-05/days')
B = 2000

def boot(v, cl, seed=21):
    G = collections.defaultdict(list)
    for x, c in zip(v, cl): G[c].append(x)
    S = np.array([np.sum(g) for g in G.values()]); N = np.array([len(g) for g in G.values()])
    if len(S) < 3: return None
    r = np.random.default_rng(seed); i = r.integers(0, len(S), (B, len(S)))
    o = np.sort(S[i].sum(1) / N[i].sum(1)); return [round(float(o[int(.025 * B)]) * 100, 2), round(float(o[int(.975 * B)]) * 100, 2)]

def cell(s, pcol='ask'):
    if len(s) < 10: return dict(n=int(len(s)))
    d = s.hit.values - s[pcol].values
    return dict(n=int(len(s)), games=int(s.gk.nunique()), nights=int(s.date.nunique()), hit=round(float(s.hit.mean()), 4),
                mean_p=round(float(s[pcol].mean()), 4), hit_minus_p_pts=round(float(d.mean()) * 100, 2),
                ci_game=boot(d, s.gk.values), ci_night=boot(d, s.date.values))

# ---------- (A) Kalshi paper-trial NBA props
rows, voids = [], collections.Counter()
for f in sorted(glob.glob(os.path.join(PT, '2026-*/leg_grades*.json.gz'))):
    day = os.path.basename(os.path.dirname(f))
    for l in json.load(gzip.open(f)):
        if l['league'] != 'nba' or not l['market'].startswith('PROP'): continue
        if l['grade'] not in ('win', 'loss'): voids[l['grade']] += 1; continue
        if not l.get('ask'): voids['no_ask'] += 1; continue
        t = l['ticker']; parts = t.split('-')
        rows.append(dict(date=day, ticker=t, gk=day + parts[1], stat=l['market'].split(':')[1].replace('player_', ''),
                         mtype=l['market_type'], side=l['side'], ask=float(l['ask']), model=l.get('model_p'),
                         hit=int(l['grade'] == 'win'), rung=int(parts[-1]), actual=l.get('actual')))
K = pd.DataFrame(rows)
K['half'] = np.where(K.date <= '2026-11-20', 'early', 'late')
# consistency check: YES win <=> actual >= rung
ky = K[K.side == 'yes'].copy(); ky['act'] = pd.to_numeric(ky.actual, errors='coerce')
chk = int(((ky.act >= ky.rung).astype(int) == ky.hit).sum()); nchk = int(ky.act.notna().sum())
A = dict(n_rows=int(len(K)), voids_excluded=dict(voids), yes_hit_equals_actual_ge_rung=f'{chk}/{nchk}', cells={})
STATS = ['threes', 'rebounds', 'assists', 'points', 'points_rebounds_assists']
for st in STATS:
    for side in ('yes', 'no'):
        for per in ('all', 'early', 'late'):
            s = K[(K.stat == st) & (K.side == side)]
            if per != 'all': s = s[s.half == per]
            A['cells'][f'{st}|{side}|{per}'] = cell(s)
            A['cells'][f'{st}|{side}|{per}|main'] = cell(s[s.mtype == 'main'])
# rung table for threes (and ask bands) full window + late
for side in ('yes', 'no'):
    for rg in sorted(K[K.stat == 'threes'].rung.unique()):
        for per in ('all', 'late'):
            s = K[(K.stat == 'threes') & (K.side == side) & (K.rung == rg)]
            if per == 'late': s = s[s.half == 'late']
            A['cells'][f'threes_rung{rg}|{side}|{per}'] = cell(s)
    for lo, hi in ((0, .2), (.2, .4), (.4, .6), (.6, .8), (.8, 1.01)):
        s = K[(K.stat == 'threes') & (K.side == side) & (K.ask >= lo) & (K.ask < hi)]
        A['cells'][f'threes_ask{lo:.1f}-{hi:.1f}|{side}|all'] = cell(s)
# de-vig: tickers with both sides
P2 = K.pivot_table(index=['ticker', 'stat', 'date', 'gk', 'half', 'mtype'], columns='side', values=['ask', 'hit'], aggfunc='first').dropna()
P2.columns = [f'{a}_{b}' for a, b in P2.columns]; P2 = P2.reset_index()
P2['p_dv_yes'] = P2.ask_yes / (P2.ask_yes + P2.ask_no); P2['hit'] = P2.hit_yes; P2['overround'] = P2.ask_yes + P2.ask_no
A['devig'] = {}
for st in STATS:
    for per in ('all', 'early', 'late'):
        s = P2[P2.stat == st]
        if per != 'all': s = s[s.half == per]
        A['devig'][f'{st}|yes_vs_devig|{per}'] = cell(s, 'p_dv_yes')
    A['devig'][f'{st}|median_overround'] = round(float(P2[P2.stat == st].overround.median()), 4)
# model calibration by stat on YES side (Model Researcher relevance)
A['model_yes'] = {}
for st in STATS:
    s = K[(K.stat == st) & (K.side == 'yes')].dropna(subset=['model'])
    for per in ('early', 'late'):
        q = s[s.half == per]
        A['model_yes'][f'{st}|{per}'] = cell(q, 'model') | dict(brier_model=round(float(((q.model - q.hit) ** 2).mean()), 5),
                                                              brier_ask=round(float(((q.ask - q.hit) ** 2).mean()), 5))

# ---------- (B) book panel
P = pd.read_parquet(os.path.join(ROOT, 'research/book_evolution/data/props_panel.parquet'))
P = P[(P.dnp == 0) & P.over_price.notna() & P.under_price.notna() & P.stat.notna()]
P = P[P.snapshot_ts <= P.commence_time]
P = P.sort_values('snapshot_ts').groupby(['event_id', 'book', 'market', 'player', 'line'], as_index=False).last()
dec = lambda a: np.where(a > 0, 1 + a / 100, 1 + 100 / np.abs(a))
io, iu = 1 / dec(P.over_price.values), 1 / dec(P.under_price.values)
P['p_under_dv'] = iu / (io + iu); P['p_under_raw'] = iu
C = P.groupby(['event_id', 'market', 'player', 'line', 'season_lbl', 'date'], as_index=False).agg(
    p_under_dv=('p_under_dv', 'mean'), p_under_raw=('p_under_raw', 'mean'), p_under_best=('p_under_raw', 'min'),
    stat=('stat', 'first'), nbooks=('book', 'nunique'))
pushes = int((C.stat == C.line).sum()); C = C[C.stat != C.line]
C['hit'] = (C.stat < C.line).astype(int); C['gk'] = C.event_id
Bres = dict(n_props=int(len(C)), pushes_dropped=pushes, markets=sorted(C.market.unique().tolist()), cells={})
for mk in sorted(C.market.unique()):
    for lab, sel in (('train_2023-24_2024-25', C.season_lbl.isin(['2023-24', '2024-25'])), ('holdout_2025-26', C.season_lbl == '2025-26')):
        s = C[(C.market == mk) & sel]
        Bres['cells'][f'{mk}|{lab}|under_vs_devig'] = cell(s, 'p_under_dv')
        Bres['cells'][f'{mk}|{lab}|under_vs_raw_consensus'] = cell(s, 'p_under_raw')
        Bres['cells'][f'{mk}|{lab}|under_vs_best_book'] = cell(s, 'p_under_best')
th = C[C.market.str.contains('threes')]
for ln in sorted(th.line.unique()):
    s = th[(th.line == ln) & (th.season_lbl == '2025-26')]
    Bres['cells'][f'threes_line{ln}|holdout|under_vs_devig'] = cell(s, 'p_under_dv')
    Bres['cells'][f'threes_line{ln}|holdout|under_vs_raw_consensus'] = cell(s, 'p_under_raw')

# post-hoc lead (chosen AFTER seeing the rung table): 3PT rung >= 5, both sides -> forward prereg PREREG_EXP21_NBA3PT_HIGHRUNG_FORWARD.md
for side in ('yes', 'no'):
    for per in ('all', 'early', 'late'):
        s = K[(K.stat == 'threes') & (K.side == side) & (K.rung >= 5)]
        if per != 'all': s = s[s.half == per]
        A['cells'][f'POSTHOC_threes_rung>=5|{side}|{per}'] = cell(s)
        q = s.assign(ask_fee=s.ask + 0.07 * s.ask * (1 - s.ask))
        A['cells'][f'POSTHOC_threes_rung>=5|{side}|{per}|fee_adj'] = cell(q, 'ask_fee')

# ---------- (C) the two new Nov 29 live-game combos: markup ratio yes_price / prod(live_ask)
C2 = {}
for l in open(os.path.join(ROOT, 'data/real_kalshi_combos.jsonl')):
    d = json.loads(l)
    if d.get('id') not in ('kalshi_nov29_live500x_13leg_FHQDTPEJR', 'kalshi_nov29_live40plus_45leg_YNQOL6IAY'): continue
    pa = float(np.prod([g['live_ask'] for g in d['legs']]))
    C2[d['id']] = dict(legs=len(d['legs']), games=len(d['games']), prod_live_ask=pa, one_over_prod=round(1 / pa, 2), posted_mult=d['posted_mult'],
                       yes_price=d['yes_price'], yp_over_aj=round(d['yes_price'] / pa, 4), allin=round(d['max_payout'] / d['stake'], 2), status=d['status'])

out = dict(paper_only=True, exp='Exp 21', hypothesis='scout-2026-11-29-35', A_kalshi_nba_props=A, B_book_panel=Bres, C_new_live_combos=C2,
           units='points = 100*(hit - price); CIs 95% cluster bootstrap, 2000 draws, seed 21',
           notes=['Kalshi asks are the ~11 AM PT build snapshot, not the close; fee not subtracted.',
                  'NO side on Kalshi = under (direction Less). Rows with grade void/push excluded and counted.',
                  'Kalshi window Nov 6-28 2026 (no NBA in the Nov 26 file).'])
json.dump(out, open(os.path.join(SL, 'exp21_scout35_results.json'), 'w'), indent=1, default=float)
print('A', A['n_rows'], A['voids_excluded'], A['yes_hit_equals_actual_ge_rung'])
for k, v in A['cells'].items():
    if '|main' not in k: print(' ', k, v)
for k, v in A['devig'].items(): print(' dv', k, v)
for k, v in A['model_yes'].items(): print(' model', k, v)
print('C', C2)
print('B', {k: v for k, v in Bres.items() if k != 'cells'})
for k, v in Bres['cells'].items(): print(' ', k, v)
