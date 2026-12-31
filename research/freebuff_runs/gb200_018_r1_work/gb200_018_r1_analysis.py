#!/usr/bin/env python3
"""GB200-018-R1 NCAAB B_nearlocks refill pass 1.

Research only. Read-only on derived inputs. Writes only inside this work dir.
NCAAB only (sport == cbb / NCAAB / league == ncaab). No other sport pooled.

Three NCAAB near-lock universes:
  A. Real Kalshi ticket legs (real_distinct_legs.parquet, sport==cbb).
     Discovery = is_holdout==0 (placed < 2026-12-28); holdout = is_holdout==1.
  B. Live game states (inputs/live_states_preholdout.jsonl + holdout capture
     2026-12-28/29). NEW margin-band variants not in GB200-021's 728-rule grid.
  C. Historical real-vig book legs (fs_parlay_legs.parquet, sport==NCAAB,
     price_source=book_game_contract, fair != ask). Two seasons; no holdout.

Multiple-testing: BH q=0.10 and Bonferroni (0.10/m) per family and globally.
"""
import json, glob, os, math, collections
from datetime import datetime
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
from scipy.stats import binomtest, norm

ET = ZoneInfo('America/New_York')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = '/workspace/master-betting'
INP = f'{ROOT}/research/gb200_zero_miss/inputs'
LIVE_IN = f'{INP}/live_states_preholdout.jsonl'
CAP_DIR = f'{ROOT}/research/live_game/capture'
HOLDOUT_START = '2026-12-28'
OUT = HERE
os.makedirs(OUT, exist_ok=True)


def parse_ts(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00'))


def et_date(start_utc):
    return parse_ts(start_utc).astimezone(ET).strftime('%Y-%m-%d')


def wilson_lower(k, n, z=1.6448536):
    if n == 0:
        return 0.0
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, (c - h) / d)


def bh(pvals, alpha=0.10):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    if m == 0:
        return np.array([], dtype=bool), np.array([])
    order = np.argsort(p)
    q = np.empty(m)
    prev = 1.0
    for rank in range(m - 1, -1, -1):
        i = order[rank]
        val = p[i] * m / (rank + 1)
        prev = min(prev, val)
        q[i] = min(1.0, prev)
    return q <= alpha, q


def cluster_p(df, ycol='hit', xcol='price', group='game_key'):
    """One-sided cluster-robust p for mean(y - x) > 0 (cluster by game or date)."""
    d = df[[ycol, xcol, group]].dropna()
    n = len(d)
    if n == 0:
        return None, None
    edge = float((d[ycol] - d[xcol]).mean())
    G = d[group].nunique()
    if G < 2:
        return None, (0.0 if edge <= 0 else 0.0)
    dev = (d[ycol] - d[xcol]).values - edge
    sums = pd.Series(dev).groupby(d[group].values).sum().values
    se = math.sqrt((G / (G - 1.0)) * float(np.sum(sums ** 2))) / n
    if se <= 0:
        return se, (1.0 if edge <= 0 else 0.0)
    z = edge / se
    return se, float(1.0 - norm.cdf(z))


def binom_edge_p(hits, n, price):
    if n == 0:
        return None
    p0 = min(max(price, 1e-6), 1 - 1e-6)
    return float(binomtest(int(hits), int(n), p0, alternative='greater').pvalue)


# =========================================================================
# A. REAL KALSHI TICKET LEGS (NCAAB)
# =========================================================================
real = pd.read_parquet(f'{INP}/real_distinct_legs.parquet')
c = real[real.sport == 'cbb'].copy()
c['live_b'] = c['live'].fillna(False).astype(bool)
c['placed_date'] = c['placed_date'].astype(str)
# chronological 3 discovery folds balanced by leg count
disc_dates = sorted(c.loc[c.is_holdout == 0, 'placed_date'].unique())
tot = int((c.is_holdout == 0).sum())
fold_map = {}
acc = 0
for d in disc_dates:
    nd = int(((c.placed_date == d) & (c.is_holdout == 0)).sum())
    # assign to fold 1/2/3 so cumulative thirds
    if acc < tot / 3:
        f = 'F1'
    elif acc < 2 * tot / 3:
        f = 'F2'
    else:
        f = 'F3'
    fold_map[d] = f
    acc += nd
c['fold'] = c['placed_date'].map(fold_map)

real_rules = [
    ('price>=0.97', lambda d: d.price >= 0.97),
    ('price>=0.98', lambda d: d.price >= 0.98),
    ('price>=0.95', lambda d: d.price >= 0.95),
    ('price_band[0.95,0.97)', lambda d: (d.price >= 0.95) & (d.price < 0.97)),
    ('price_band[0.97,0.98)', lambda d: (d.price >= 0.97) & (d.price < 0.98)),
    ('price_band[0.98,1)', lambda d: d.price >= 0.98),
    ('price>=0.97 & mtype2=moneyline', lambda d: (d.price >= 0.97) & (d.mtype2 == 'moneyline')),
    ('price>=0.97 & mtype2=alt_spread', lambda d: (d.price >= 0.97) & (d.mtype2 == 'alt_spread')),
    ('price>=0.95 & mtype2=moneyline', lambda d: (d.price >= 0.95) & (d.mtype2 == 'moneyline')),
    ('price>=0.95 & mtype2=spread/alt_spread', lambda d: (d.price >= 0.95) & (d.mtype2.isin(['spread', 'alt_spread']))),
    ('price>=0.97 & live=False', lambda d: (d.price >= 0.97) & (~d.live_b)),
    ('price>=0.97 & live=True', lambda d: (d.price >= 0.97) & (d.live_b)),
    ('price>=0.95 & live=True', lambda d: (d.price >= 0.95) & (d.live_b)),
    ('price>=0.95 & live=False', lambda d: (d.price >= 0.95) & (~d.live_b)),
    ('price>=0.95 & prot=False', lambda d: (d.price >= 0.95) & (~d.prot)),
    ('price>=0.95 & side=yes', lambda d: (d.price >= 0.95) & (d.side == 'yes')),
    ('price>=0.95 & side=no', lambda d: (d.price >= 0.95) & (d.side == 'no')),
    ('price>=0.95 & lead_h_notna', lambda d: (d.price >= 0.95) & d.lead_h.notna()),
    ('price>=0.95 & lead_h>=1h', lambda d: (d.price >= 0.95) & (d.lead_h >= 1)),
    ('price>=0.95 & lead_h<1h', lambda d: (d.price >= 0.95) & (d.lead_h < 1)),
    ('model_p>=0.97', lambda d: d.model_p >= 0.97),
    ('cal_p>=0.97', lambda d: d.cal_p >= 0.97),
    ('model_p>=0.95', lambda d: d.model_p >= 0.95),
    ('cal_p>=0.95', lambda d: d.cal_p >= 0.95),
    ('price>=0.95 & cal_p-price>=0.03', lambda d: (d.price >= 0.95) & (d.cal_p - d.price >= 0.03)),
]

real_results = []
for name, fn in real_rules:
    m = fn(c)
    dsub = c[m & (c.is_holdout == 0)]
    hsub = c[m & (c.is_holdout == 1)]
    n = len(dsub)
    hits = int(dsub.hit.sum()) if n else 0
    hit = hits / n if n else None
    price = float(dsub.price.mean()) if n else None
    edge = (hit - price) if n else None
    # folds
    fold_pos = 0; fold_valid = 0; fold_min = None; fold_str = []
    for f in ['F1', 'F2', 'F3']:
        fs = dsub[dsub.fold == f]
        if len(fs) >= 5:
            fold_valid += 1
            fh = fs.hit.mean(); fp = fs.price.mean()
            if fh >= 0.93:
                fold_pos += 1  # hit>=0.93 fold
            if fh > fp:
                fold_pos = fold_pos  # (we report edge-positive separately below)
            fold_str.append(f"{f}:n{len(fs)},h{fh:.3f},p{fp:.3f}")
            fold_min = fh if fold_min is None else min(fold_min, fh)
    if fold_valid == 0:
        fold_stab = '0/0'
    else:
        fold_stab = f"{sum(1 for f in ['F1','F2','F3'] if len(dsub[dsub.fold==f])>=5 and dsub[dsub.fold==f].hit.mean()>=0.93)}/{fold_valid} hit>=.93"
    # holdout
    hn = len(hsub); hhits = int(hsub.hit.sum()) if hn else 0
    hhit = hhits / hn if hn else None
    hprice = float(hsub.price.mean()) if hn else None
    hedge = (hhit - hprice) if hn else None
    # p-values (discovery edge over price, cluster by game and binomial)
    p_game = None; p_binom = None
    if n > 0 and edge is not None:
        _, p_game = cluster_p(dsub, 'hit', 'price', 'game_key')
        p_binom = binom_edge_p(hits, n, price)
    p_cons = max([x for x in [p_game, p_binom] if x is not None], default=None)
    # verdict
    disc_qual = (n >= 20 and hit is not None and hit >= 0.97 and wilson_lower(hits, n) >= 0.93 and fold_valid >= 2)
    if hn >= 10:
        if disc_qual and hhit is not None and hhit >= 0.97 and hedge is not None and hedge >= -0.01:
            verdict = 'CONFIRMED'
        elif hhit is not None and hhit < 0.97:
            verdict = 'NOT CONFIRMED'
        elif not disc_qual:
            verdict = 'INCONCLUSIVE'
        else:
            verdict = 'NOT CONFIRMED'
    elif 5 <= hn < 10:
        if hhit is not None and (hhit < 0.90 or (hedge is not None and hedge < -0.02)):
            verdict = 'NOT CONFIRMED'
        else:
            verdict = 'INCONCLUSIVE'
    else:
        verdict = 'INCONCLUSIVE'
    real_results.append(dict(
        family='A_real_legs', rule=name, sport='NCAAB', source='real_distinct_legs',
        disc_n=n, disc_hits=hits, disc_hit=(round(hit, 6) if hit is not None else None),
        disc_price=(round(price, 6) if price is not None else None),
        disc_edge_pp=(round(100 * edge, 4) if edge is not None else None),
        disc_wilson_lb=(round(wilson_lower(hits, n), 4) if n else None),
        disc_games=int(dsub.game_key.nunique()) if n else 0,
        disc_dates=int(dsub.placed_date.nunique()) if n else 0,
        fold_stability=fold_stab,
        fold_detail=';'.join(fold_str),
        hold_n=hn, hold_hits=hhits,
        hold_hit=(round(hhit, 6) if hhit is not None else None),
        hold_price=(round(hprice, 6) if hprice is not None else None),
        hold_edge_pp=(round(100 * hedge, 4) if hedge is not None else None),
        hold_games=int(hsub.game_key.nunique()) if hn else 0,
        hold_dates=int(hsub.placed_date.nunique()) if hn else 0,
        p_game=p_game, p_binom=p_binom, p_cons=p_cons,
        disc_qual=bool(disc_qual), verdict=verdict,
    ))

rd = pd.DataFrame(real_results)
pvals = np.array([x if x is not None else 1.0 for x in rd.p_cons], dtype=float)
rej, q = bh(pvals, 0.10)
rd['bh_q'] = q
rd['bh_pass'] = rej
rd['bonf_pass'] = pvals <= (0.10 / max(1, len(rd)))

# Per-slate real Kalshi leg counts
per_slate_real = c.groupby(['placed_date', 'is_holdout']).agg(
    legs=('hit', 'size'),
    games=('game_key', 'nunique'),
    n_price_ge95=('price', lambda x: int((x >= 0.95).sum())),
    n_price_ge97=('price', lambda x: int((x >= 0.97).sum())),
    n_price_ge98=('price', lambda x: int((x >= 0.98).sum())),
    hits_ge97=('hit', lambda x: int(x[c.loc[x.index, 'price'] >= 0.97].sum())),
).reset_index()

# =========================================================================
# B. LIVE GAME STATES (NCAAB) - situation near-locks
# =========================================================================
finals = {}
states_raw = []


def add_rows(rows):
    for d in rows:
        if d.get('league') != 'ncaab':
            continue
        if d.get('is_final'):
            hs, aw = d.get('home_score'), d.get('away_score')
            if hs is not None and aw is not None and hs != aw:
                finals[str(d['event_id'])] = (int(hs), int(aw))
            continue
        if d.get('status') != 'in' or d.get('period') is None:
            continue
        if d.get('home_score') is None or d.get('away_score') is None:
            continue
        if d.get('sec_remaining') is None:
            continue
        states_raw.append(d)


with open(LIVE_IN) as fh:
    for line in fh:
        if '"league": "ncaab"' in line or '"league":"ncaab"' in line:
            add_rows([json.loads(line)])
for fn in sorted(glob.glob(f'{CAP_DIR}/2026-12-2[89].jsonl')):
    with open(fn) as fh:
        add_rows(json.loads(l) for l in fh if l.strip())

seen = set()
ded = []
for r in states_raw:
    ed = et_date(r['start_utc'])
    key = (str(r['event_id']), r['period'], float(r['sec_remaining']), r['home_score'], r['away_score'])
    if key in seen:
        continue
    seen.add(key)
    r = dict(r)
    r['event_id'] = str(r['event_id'])
    r['et_date'] = ed
    ded.append(r)

srows = []
missing_final = set()
for r in ded:
    e = r['event_id']
    ed = r['et_date']
    is_hold = 1 if ed >= HOLDOUT_START else 0
    mh = r['home_score'] - r['away_score']
    if e not in finals:
        missing_final.add(e)
        y = None
    else:
        fh_, fa_ = finals[e]
        winner = 'home' if fh_ > fa_ else 'away'
        lead = 'home' if mh > 0 else ('away' if mh < 0 else None)
        y = None if lead is None else (1 if winner == lead else 0)
    srows.append(dict(
        event_id=e, et_date=ed, fetched_at=r['fetched_at'],
        period=int(r['period']), sec_remaining=float(r['sec_remaining']),
        home_score=int(r['home_score']), away_score=int(r['away_score']),
        abs_margin=abs(int(mh)),
        y=(-1 if y is None else int(y)),
        is_holdout=is_hold,
    ))
sdf = pd.DataFrame(srows)
# drop games without final and tied states (no leader)
s = sdf[(sdf.y >= 0) & (sdf.period >= 1)].copy()
# sort by event and fetched time
s['fetched_dt'] = pd.to_datetime(s['fetched_at'], utc=True)
s = s.sort_values(['event_id', 'fetched_dt']).reset_index(drop=True)
s['rem_period'] = np.where(s['period'] == 1, np.maximum(0.0, s['sec_remaining'] - 1200.0), s['sec_remaining'])
disc = s[s.is_holdout == 0].copy()
hold = s[s.is_holdout == 1].copy()

FOLDS = [('F1', '2026-12-09', '2026-12-13'), ('F2', '2026-12-14', '2026-12-18'),
         ('F3', '2026-12-19', '2026-12-21'), ('F4', '2026-12-22', '2026-12-27')]
for fn, a, b in FOLDS:
    disc.loc[(disc.et_date >= a) & (disc.et_date <= b), 'fold'] = fn

# --- B1. per-slate counts for GB200-021 confirmed reference rules ---
ref_rules = [
    ('P2|margin>=3|sec<=120', 'P2', 3, None, 120),
    ('P2|margin>=5|sec<=300', 'P2', 5, None, 300),
    ('P2|margin>=10|sec<=600', 'P2', 10, None, 600),
    ('P2|margin>=20|sec<=1200', 'P2', 20, None, 1200),
    ('P1|margin>=15|remhalf<=1200', 'P1', 15, None, 1200),
    ('P2|3<=margin<=9|sec<=300', 'P2', 3, 9, 300),
]


def live_mask(df, pgrp, lo, hi, cap):
    if pgrp == 'P1':
        base = (df.period == 1) & (df.rem_period <= cap)
        t = df.rem_period
    elif pgrp == 'P2':
        base = (df.period == 2) & (df.sec_remaining <= cap)
    elif pgrp == 'P2_OT':
        base = (df.period >= 2) & (df.sec_remaining <= cap)
    else:
        base = (df.period >= 1) & (df.sec_remaining <= cap)
    m = base & (df.abs_margin >= lo)
    if hi is not None:
        m &= (df.abs_margin <= hi)
    return m


per_slate_live = {}
for rule, pgrp, lo, hi, cap in ref_rules:
    for label, df in [('disc', disc), ('hold', hold)]:
        sub = df[live_mask(df, pgrp, lo, hi, cap)].copy()
        # unique games first entry per game
        first = sub.sort_values(['event_id', 'fetched_dt']).groupby('event_id', sort=False).head(1)
        for d, grp in first.groupby('et_date'):
            key = (d, 1 if label == 'hold' else 0)
            rec = per_slate_live.setdefault(key, {'date': d, 'is_holdout': key[1]})
            rec[rule + '_games'] = int(len(grp))
            rec[rule + '_game_hits'] = int(grp.y.sum())
            rec[rule + '_states'] = int(len(sub[sub.et_date == d]))
per_slate_live_df = pd.DataFrame(list(per_slate_live.values())).sort_values('date')

# --- B2. NEW live-state variants (margin-band rules, not in GB200-021 grid) ---
BANDS = [(3, 4), (3, 5), (3, 6), (3, 8), (4, 6), (5, 8), (5, 10),
         (6, 9), (7, 12), (8, 15), (10, 19), (15, 19), (20, 29)]
CAPS = [60, 120, 180, 240, 300, 420, 600, 900, 1200]
PGROUPS = ['P1', 'P2', 'P2_OT', 'ANY']

live_variants = []


def add_live_variant(rule, key, sub, target):
    n = len(sub)
    if n == 0:
        return
    hits = int(sub.y.sum())
    hit = hits / n
    first = sub.groupby('event_id', sort=False).head(1)
    gn = len(first); gh = int(first.y.sum()); ghit = gh / gn if gn else None
    fold_pass = 0; fold_n = 0; fold_detail = {}
    for fn, a, b in FOLDS:
        f = first[(first.et_date >= a) & (first.et_date <= b)]
        fold_detail[fn] = [len(f), None if len(f) == 0 else round(float(f.y.mean()), 4)]
        if len(f) >= 5:
            fold_n += 1
            if f.y.mean() >= 0.95:
                fold_pass += 1
    p95 = float(binomtest(gh, gn, 0.95, alternative='greater').pvalue) if gn else None
    p97 = float(binomtest(gh, gn, 0.97, alternative='greater').pvalue) if gn else None
    live_variants.append(dict(
        family='B_live_new', sport='NCAAB', rule=rule, **key,
        disc_n=n, disc_hits=hits, disc_hit=round(hit, 6),
        disc_games=gn, disc_game_hits=gh, disc_game_hit=(round(ghit, 6) if ghit is not None else None),
        disc_dates=int(first.et_date.nunique()),
        fold_pass=fold_pass, fold_n=fold_n, fold_detail=fold_detail,
        p_vs_095=p95, p_vs_097=p97,
    ))


for pgrp in PGROUPS:
    for lo, hi in BANDS:
        for cap in CAPS:
            rule = f'{pgrp}|{lo}<=margin<={hi}|{"remhalf" if pgrp=="P1" else "sec"}<={cap}'
            key = dict(period_group=pgrp, margin_lo=lo, margin_hi=hi, sec_max=cap)
            sub = disc[live_mask(disc, pgrp, lo, hi, cap)]
            add_live_variant(rule, key, sub, 'disc')

lv = pd.DataFrame(live_variants)
# BH on discovery game-level p vs 0.95 (same as GB200-021), plus BH vs 0.97
if len(lv):
    p95 = lv['p_vs_095'].fillna(1.0).values
    rej95, q95 = bh(p95, 0.10)
    lv['bh_q_095'] = q95; lv['bh_pass_095'] = rej95
    lv['bonf_pass_095'] = p95 <= (0.10 / len(lv))
    p97 = lv['p_vs_097'].fillna(1.0).values
    rej97, q97 = bh(p97, 0.10)
    lv['bh_q_097'] = q97; lv['bh_pass_097'] = rej97
    lv['bonf_pass_097'] = p97 <= (0.10 / len(lv))

    fold_req = np.maximum(1, lv['fold_n'].values - 1)
    # discovery candidate criterion (pre-holdout): n>=20, games>=10, hit>=.97, game_hit>=.97,
    # BH pass vs .95, fold stability
    elig = ((lv.disc_n >= 20) & (lv.disc_games >= 10) & (lv.disc_hit >= 0.97) &
            (lv.disc_game_hit >= 0.97) & (lv.bh_q_095 <= 0.10) &
            (lv.fold_pass.values >= fold_req))
    lv['disc_qual'] = elig
    lv['verdict'] = 'NOT EVALUATED (discovery only)'
    frozen_idx = lv.index[elig].tolist()
    # score frozen candidates ONCE on holdout
    for i in frozen_idx:
        row = lv.loc[i]
        rule = row['rule']
        pgrp, lo, hi, cap = row['period_group'], int(row['margin_lo']), int(row['margin_hi']), int(row['sec_max'])
        sub = hold[live_mask(hold, pgrp, lo, hi, cap)]
        hn = len(sub); hh = int(sub.y.sum())
        hfirst = sub.sort_values(['event_id', 'fetched_dt']).groupby('event_id', sort=False).head(1)
        hg = len(hfirst); hgh = int(hfirst.y.sum())
        hhit = hh / hn if hn else None
        hghit = hgh / hg if hg else None
        if hg >= 10:
            verdict = 'CONFIRMED' if (hhit is not None and hhit >= 0.97 and hghit >= 0.97) else 'NOT CONFIRMED'
        else:
            verdict = 'INCONCLUSIVE'
        lv.at[i, 'hold_n'] = hn
        lv.at[i, 'hold_hits'] = hh
        lv.at[i, 'hold_hit'] = round(hhit, 6) if hhit is not None else None
        lv.at[i, 'hold_games'] = hg
        lv.at[i, 'hold_game_hits'] = hgh
        lv.at[i, 'hold_game_hit'] = round(hghit, 6) if hghit is not None else None
        lv.at[i, 'hold_dates'] = int(hfirst.et_date.nunique()) if hg else 0
        lv.at[i, 'hold_wilson_lb_game'] = round(wilson_lower(hgh, hg), 4) if hg else None
        lv.at[i, 'verdict'] = verdict

# =========================================================================
# C. HISTORICAL REAL-VIG BOOK LEGS (fs_parlay_legs NCAAB)
# =========================================================================
import pyarrow.parquet as pq
fs = pq.read_table(f'{INP}/fs_parlay_legs.parquet', filters=[('sport', '==', 'NCAAB')]).to_pandas()
fs['date'] = fs['date'].astype(str)
# chronological 4 folds balanced by date count
alldates = sorted(fs.date.unique())
ld = len(alldates)
fmap = {}
for i, d in enumerate(alldates):
    fmap[d] = f'F{min(4, 1 + int(4 * i / ld))}'
fs['fold'] = fs.date.map(fmap)
fs['tmp_med'] = np.nan
hi = fs[fs.ask >= 0.97].copy()
tempo_med = float(hi.f_tempo.median())
ptempo_med = float(hi.f_pred_tempo.median())
fs['tempo_hi'] = fs.f_tempo >= tempo_med
fs['ptempo_hi'] = fs.f_pred_tempo >= ptempo_med

fs_rules = [
    ('ask>=0.97', lambda d: d.ask >= 0.97),
    ('ask>=0.975', lambda d: d.ask >= 0.975),
    ('ask>=0.98', lambda d: d.ask >= 0.98),
    ('ask>=0.985', lambda d: d.ask >= 0.985),
    ('ask>=0.99', lambda d: d.ask >= 0.99),
    ('ask_band[0.95,0.97)', lambda d: (d.ask >= 0.95) & (d.ask < 0.97)),
    ('ask_band[0.97,0.98)', lambda d: (d.ask >= 0.97) & (d.ask < 0.98)),
    ('ask_band[0.98,0.99)', lambda d: (d.ask >= 0.98) & (d.ask < 0.99)),
    ('ask>=0.97 & in_conf', lambda d: (d.ask >= 0.97) & (d.f_is_conf == 1)),
    ('ask>=0.97 & non_conf', lambda d: (d.ask >= 0.97) & (d.f_is_conf == 0)),
    ('ask>=0.97 & neutral=1', lambda d: (d.ask >= 0.97) & (d.f_neutral == 1)),
    ('ask>=0.97 & neutral=0', lambda d: (d.ask >= 0.97) & (d.f_neutral == 0)),
    ('ask>=0.97 & early=1', lambda d: (d.ask >= 0.97) & (d.f_early == 1)),
    ('ask>=0.97 & early=0', lambda d: (d.ask >= 0.97) & (d.f_early == 0)),
    ('ask>=0.97 & tempo>=median', lambda d: (d.ask >= 0.97) & d.tempo_hi),
    ('ask>=0.97 & tempo<median', lambda d: (d.ask >= 0.97) & (~d.tempo_hi)),
    ('ask>=0.97 & pred_tempo>=median', lambda d: (d.ask >= 0.97) & d.ptempo_hi),
    ('ask>=0.97 & pred_tempo<median', lambda d: (d.ask >= 0.97) & (~d.ptempo_hi)),
    ('ask>=0.97 & in_conf & early=0', lambda d: (d.ask >= 0.97) & (d.f_is_conf == 1) & (d.f_early == 0)),
    ('ask>=0.985 & in_conf', lambda d: (d.ask >= 0.985) & (d.f_is_conf == 1)),
    ('ask>=0.985 & early=0', lambda d: (d.ask >= 0.985) & (d.f_early == 0)),
    ('ask>=0.985 & tempo<median', lambda d: (d.ask >= 0.985) & (~d.tempo_hi)),
    ('ask>=0.99 & in_conf', lambda d: (d.ask >= 0.99) & (d.f_is_conf == 1)),
]
# NB: available feature filters evaluated on all fs rows where feature nonnull
fs_results = []
for name, fn in fs_rules:
    base = fs[fs.f_tempo.notna()] if ('& tempo' in name) else fs
    sub = base[fn(base)]
    n = len(sub); hits = int(sub.hit.sum()) if n else 0
    hit = hits / n if n else None
    ask = float(sub.ask.mean()) if n else None
    fair = float(sub.fair.mean()) if n else None
    edge = (hit - ask) if n else None
    # folds: 4 chronological folds; stable = >=3 folds n>=5 with hit>=0.93 and edge>0?
    fpos = 0; fvalid = 0; fdetail = []
    for f in ['F1', 'F2', 'F3', 'F4']:
        fsb = sub[sub.fold == f]
        if len(fsb) >= 5:
            fvalid += 1
            fh = fsb.hit.mean(); fa = fsb.ask.mean()
            if fh > fa:
                fpos += 1
            fdetail.append(f"{f}:n{len(fsb)},h{fh:.3f},a{fa:.3f}")
    # p-values edge over ask: cluster by gid (each row gid unique mostly), binomial vs mean ask
    p_binom = binom_edge_p(hits, n, ask) if n and ask is not None else None
    # cluster by date (multiple near-lock legs per date) for conservative p
    dsub = sub.copy(); dsub['edge'] = dsub.hit - dsub.ask
    p_date = None
    if n:
        G = dsub['date'].nunique()
        if G >= 2:
            dev = dsub['edge'].values - dsub['edge'].mean()
            sums = pd.Series(dev).groupby(dsub['date'].values).sum().values
            se = math.sqrt((G / (G - 1.0)) * float(np.sum(sums ** 2))) / n
            if se > 0:
                p_date = float(1.0 - norm.cdf(dsub['edge'].mean() / se))
            else:
                p_date = 1.0 if dsub['edge'].mean() <= 0 else 0.0
        else:
            p_date = None
    p_cons = max([x for x in [p_date, p_binom] if x is not None], default=None)
    fs_results.append(dict(
        family='C_fs_book', sport='NCAAB', rule=name, source='fs_parlay_legs_book_game_contract',
        disc_n=n, disc_hits=hits, disc_hit=(round(hit, 6) if hit is not None else None),
        disc_price=(round(ask, 6) if ask is not None else None),
        disc_fair=(round(fair, 6) if fair is not None else None),
        disc_edge_pp=(round(100 * edge, 4) if edge is not None else None),
        disc_games=int(sub.gid.nunique()) if n else 0,
        disc_dates=int(sub.date.nunique()) if n else 0,
        fold_stability=f"{fpos}/{fvalid} edge>0",
        fold_detail=';'.join(fdetail),
        hold_n=None, hold_hit=None, hold_price=None, hold_edge_pp=None,
        p_game=None, p_date=p_date, p_binom=p_binom, p_cons=p_cons,
        verdict=('INCONCLUSIVE (no 2026-12-28+ holdout coverage; 2-season historical only)'),
    ))

fd = pd.DataFrame(fs_results)
fp = np.array([x if x is not None else 1.0 for x in fd.p_cons], dtype=float)
frej, fq = bh(fp, 0.10)
fd['bh_q'] = fq; fd['bh_pass'] = frej
fd['bonf_pass'] = fp <= (0.10 / max(1, len(fd)))

# historical per-slate near-lock counts (ask>=0.97) summary
hist_hi = fs[fs.ask >= 0.97]
hist_per_date = hist_hi.groupby('date').agg(n=('hit', 'size'), hits=('hit', 'sum'),
                                             hit=('hit', 'mean'), ask=('ask', 'mean')).reset_index()
hist_per_date['season'] = hist_per_date.date.map(dict(zip(fs.date, fs.season)))
hist_per_date.to_csv(f'{OUT}/hist_nearlock_per_slate.csv', index=False)

# =========================================================================
# GLOBAL MULTIPLE-TESTING LEDGER (all new variants in this run)
# =========================================================================
ledger_rows = []
for _, r in rd.iterrows():
    ledger_rows.append({
        'family': 'A_real_legs', 'rule': r['rule'], 'sport': 'NCAAB',
        'disc_n': r['disc_n'], 'disc_hit': r['disc_hit'], 'disc_price': r['disc_price'],
        'disc_edge_pp': r['disc_edge_pp'], 'fold_stability': r['fold_stability'],
        'hold_n': r['hold_n'], 'hold_hit': r['hold_hit'], 'hold_price': r['hold_price'],
        'hold_edge_pp': r['hold_edge_pp'], 'p_cons': r['p_cons'], 'bh_q': r['bh_q'],
        'bh_pass': bool(r['bh_pass']), 'bonf_pass': bool(r['bonf_pass']), 'verdict': r['verdict'],
    })
for _, r in lv.iterrows():
    ledger_rows.append({
        'family': 'B_live_new', 'rule': r['rule'], 'sport': 'NCAAB',
        'disc_n': r['disc_n'], 'disc_hit': r['disc_hit'], 'disc_price': None,
        'disc_edge_pp': None, 'fold_stability': f"{r['fold_pass']}/{r['fold_n']}",
        'hold_n': r.get('hold_n', None), 'hold_hit': r.get('hold_hit', None),
        'hold_price': None, 'hold_edge_pp': None,
        'p_cons': r['p_vs_095'], 'bh_q': r['bh_q_095'], 'bh_pass': bool(r['bh_pass_095']),
        'bonf_pass': bool(r['bonf_pass_095']), 'verdict': r['verdict'],
    })
for _, r in fd.iterrows():
    ledger_rows.append({
        'family': 'C_fs_book', 'rule': r['rule'], 'sport': 'NCAAB',
        'disc_n': r['disc_n'], 'disc_hit': r['disc_hit'], 'disc_price': r['disc_price'],
        'disc_edge_pp': r['disc_edge_pp'], 'fold_stability': r['fold_stability'],
        'hold_n': None, 'hold_hit': None, 'hold_price': None, 'hold_edge_pp': None,
        'p_cons': r['p_cons'], 'bh_q': r['bh_q'], 'bh_pass': bool(r['bh_pass']),
        'bonf_pass': bool(r['bonf_pass']), 'verdict': r['verdict'],
    })
led = pd.DataFrame(ledger_rows)
led.insert(0, 'variant_id', range(1, len(led) + 1))
led.to_json(f'{OUT}/variant_ledger.jsonl', orient='records', lines=True)
led.to_csv(f'{OUT}/variant_ledger.csv', index=False)

# global BH/Bonferroni over all variants with a p-value
gp = led['p_cons'].fillna(1.0).values.astype(float)
grej, gq = bh(gp, 0.10)
led['global_bh_q'] = gq
led['global_bh_pass'] = grej
led['global_bonf_pass'] = gp <= (0.10 / len(led))

# save tables
rd.to_csv(f'{OUT}/real_legs_candidates.csv', index=False)
lv.to_csv(f'{OUT}/live_new_variants.csv', index=False)
fd.to_csv(f'{OUT}/fs_book_variants.csv', index=False)
per_slate_real.to_csv(f'{OUT}/per_slate_real_legs.csv', index=False)
per_slate_live_df.to_csv(f'{OUT}/per_slate_live_states.csv', index=False)

summary = {
    'universe_real_legs': dict(
        total=len(c), games=int(c.game_key.nunique()), dates=int(c.placed_date.nunique()),
        discovery=int((c.is_holdout == 0).sum()), discovery_games=int(c[c.is_holdout == 0].game_key.nunique()),
        discovery_dates=int(c[c.is_holdout == 0].placed_date.nunique()),
        holdout=int((c.is_holdout == 1).sum()), holdout_games=int(c[c.is_holdout == 1].game_key.nunique()),
        holdout_dates=int(c[c.is_holdout == 1].placed_date.nunique()),
        disc_price_ge97=int(((c.is_holdout == 0) & (c.price >= 0.97)).sum()),
        hold_price_ge97=int(((c.is_holdout == 1) & (c.price >= 0.97)).sum()),
        disc_price_ge97_hit=round(float(c[(c.is_holdout == 0) & (c.price >= 0.97)].hit.mean()), 6) if ((c.is_holdout == 0) & (c.price >= 0.97)).any() else None,
        hold_price_ge97_hit=round(float(c[(c.is_holdout == 1) & (c.price >= 0.97)].hit.mean()), 6) if ((c.is_holdout == 1) & (c.price >= 0.97)).any() else None,
    ),
    'universe_live_states': dict(
        discovery_rows=len(disc), discovery_games=int(disc.event_id.nunique()), discovery_dates=int(disc.et_date.nunique()),
        holdout_rows=len(hold), holdout_games=int(hold.event_id.nunique()), holdout_dates=int(hold.et_date.nunique()),
        holdout_dates_list=sorted(hold.et_date.unique().tolist()),
        missing_final_events=len(missing_final),
    ),
    'universe_fs_book': dict(
        rows=len(fs), games=int(fs.gid.nunique()), dates=int(fs.date.nunique()),
        seasons=fs.season.value_counts().to_dict(),
        ask_ge97=int((fs.ask >= 0.97).sum()), ask_ge97_hit=round(float(fs[fs.ask >= 0.97].hit.mean()), 6),
        ask_ge97_price=round(float(fs[fs.ask >= 0.97].ask.mean()), 6),
        ask_ge97_fair=round(float(fs[fs.ask >= 0.97].fair.mean()), 6),
        price_source=fs.price_source.value_counts().to_dict(),
    ),
    'variant_counts': {
        'A_real_legs': len(rd), 'B_live_new': len(lv), 'C_fs_book': len(fd), 'total': len(led),
        'A_bh_pass': int(rd.bh_pass.sum()), 'A_bonf_pass': int(rd.bonf_pass.sum()),
        'B_bh_pass_095': int(lv.bh_pass_095.sum()) if len(lv) else 0,
        'B_bonf_pass_095': int(lv.bonf_pass_095.sum()) if len(lv) else 0,
        'B_disc_qualified': int(lv.disc_qual.sum()) if len(lv) else 0,
        'B_confirmed': int((lv.verdict == 'CONFIRMED').sum()) if len(lv) else 0,
        'B_not_confirmed': int((lv.verdict == 'NOT CONFIRMED').sum()) if len(lv) else 0,
        'B_inconclusive': int((lv.verdict == 'INCONCLUSIVE').sum()) if len(lv) else 0,
        'C_bh_pass': int(fd.bh_pass.sum()), 'C_bonf_pass': int(fd.bonf_pass.sum()),
        'global_bh_pass': int(led.global_bh_pass.sum()),
        'global_bonf_pass': int(led.global_bonf_pass.sum()),
    },
    'live_confirmed_reference_rules': ref_rules,
}
with open(f'{OUT}/summary.json', 'w') as fh:
    json.dump(summary, fh, indent=1, default=str)

print('=== SUMMARY ===')
print(json.dumps(summary, indent=1, default=str))
print('\n--- A real legs candidates ---')
print(rd[['rule', 'disc_n', 'disc_hit', 'disc_price', 'disc_edge_pp', 'hold_n', 'hold_hit', 'hold_price', 'hold_edge_pp', 'verdict', 'bh_pass', 'bonf_pass']].to_string(index=False))
print('\n--- A per-slate real legs ---')
print(per_slate_real.to_string(index=False))
print('\n--- B live new: qualified and holdout scored ---')
cols = ['rule', 'disc_n', 'disc_hit', 'disc_games', 'disc_game_hit', 'fold_pass', 'fold_n', 'bh_q_095', 'hold_n', 'hold_hit', 'hold_games', 'hold_game_hit', 'hold_dates', 'verdict']
print(lv[lv.disc_qual][cols].sort_values(['hold_games'], ascending=False).to_string(index=False))
print('\n--- B per-slate live states ---')
print(per_slate_live_df.to_string(index=False))
print('\n--- C fs book variants ---')
print(fd[['rule', 'disc_n', 'disc_hit', 'disc_price', 'disc_edge_pp', 'fold_stability', 'p_cons', 'bh_q', 'bh_pass', 'bonf_pass']].to_string(index=False))
print('\n--- historic per-slate near-lock count stats ---')
print(hist_per_date.n.dropna().describe().to_string())
