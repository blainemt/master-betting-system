#!/usr/bin/env python3
"""GB200-018-R2 NCAAB B_nearlocks refill pass 2.

Research only. Read-only on derived inputs. Writes only inside this work dir.
NCAAB only (sport == cbb / NCAAB / league == ncaab). No other sport pooled.

Refill pass 2: NEW variants and red-team slices only. No exact repeats of
GB200-021 (798 rules), GB200-021-R1 (830 rules) or GB200-018-R1 (516 rules).

Families (all NCAAB):
  A. Real Kalshi ticket legs (real_distinct_legs, sport==cbb): NEW price /
     interaction / structure variants and red-team slices of
     price>=0.95 & side=yes.
  B. Historical real-vig book legs (fs_parlay_legs, sport==NCAAB,
     price_source=book_game_contract, fair < ask): NEW context + side + season
     + fee-adjusted variants. No holdout rows exist in this file.
  C. Live game states (live_states_preholdout.jsonl + holdout capture
     2026-12-28/29): NEW pacing (RATE), margin-share (SHARE) and leader-side
     (LEADX) families not in any prior grid.

Multiple testing: BH q=0.10 and Bonferroni (0.10/m) per family and globally.
"""
import json, glob, os, math, re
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
PRIOR_018R1 = f'{ROOT}/research/freebuff_runs/gb200_018_r1_work/variant_ledger.jsonl'
PRIOR_021 = f'{ROOT}/research/freebuff_runs/GB200-021_ncaab_live_state_work/results/gb200_021_variant_ledger.jsonl'
PRIOR_021R1 = f'{ROOT}/research/freebuff_runs/gb200_021_r1_ncaab_live_state_work/results/state_refill_ledger.json'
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
    d = df[[ycol, xcol, group]].dropna()
    n = len(d)
    if n == 0:
        return None
    edge = float((d[ycol] - d[xcol]).mean())
    G = d[group].nunique()
    if G < 2:
        return 1.0 if edge <= 0 else 0.0
    dev = (d[ycol] - d[xcol]).values - edge
    sums = pd.Series(dev).groupby(d[group].values).sum().values
    se = math.sqrt((G / (G - 1.0)) * float(np.sum(sums ** 2))) / n
    if se <= 0:
        return 1.0 if edge <= 0 else 0.0
    return float(1.0 - norm.cdf(edge / se))


def binom_edge_p(hits, n, price):
    if n == 0:
        return None
    p0 = min(max(price, 1e-6), 1 - 1e-6)
    return float(binomtest(int(hits), int(n), p0, alternative='greater').pvalue)


# =========================================================================
# Collect prior rule strings for collision check
# =========================================================================
prior_rules = set()
for p in [PRIOR_018R1, PRIOR_021]:
    if os.path.exists(p):
        for l in open(p):
            try:
                x = json.loads(l)
            except Exception:
                continue
            if x.get('rule'):
                prior_rules.add(str(x['rule']))
if os.path.exists(PRIOR_021R1):
    for x in json.load(open(PRIOR_021R1)):
        if x.get('rule'):
            prior_rules.add(str(x['rule']))


# =========================================================================
# A. REAL KALSHI TICKET LEGS (NCAAB) -- NEW interaction/structure variants
# =========================================================================
real = pd.read_parquet(f'{INP}/real_distinct_legs.parquet')
c = real[real.sport == 'cbb'].copy()
c['live_b'] = c['live'].fillna(False).astype(bool)
c['placed_date'] = c['placed_date'].astype(str)
c['price'] = c['price'].astype(float)
c['hit_i'] = c['hit'].astype(int)

# chronological 3 discovery folds balanced by leg count (same split as R1)
disc_dates = sorted(c.loc[c.is_holdout == 0, 'placed_date'].unique())
tot = int((c.is_holdout == 0).sum())
fold_map = {}
acc = 0
for d in disc_dates:
    nd = int(((c.placed_date == d) & (c.is_holdout == 0)).sum())
    if acc < tot / 3:
        f = 'F1'
    elif acc < 2 * tot / 3:
        f = 'F2'
    else:
        f = 'F3'
    fold_map[d] = f
    acc += nd
c['fold'] = c['placed_date'].map(fold_map)


def eq_price(p):
    return np.isclose(c.price, p, atol=1e-9)


real_rules = [
    # exact price cells (NEW)
    ('price==0.99', lambda d: np.isclose(d.price, 0.99)),
    ('price==0.98', lambda d: np.isclose(d.price, 0.98)),
    ('price==0.97', lambda d: np.isclose(d.price, 0.97)),
    ('price==0.96', lambda d: np.isclose(d.price, 0.96)),
    ('price==0.95', lambda d: np.isclose(d.price, 0.95)),
    # new thresholds
    ('price>=0.94', lambda d: d.price >= 0.94),
    ('price>=0.96', lambda d: d.price >= 0.96),
    ('price>=0.975', lambda d: d.price >= 0.975),
    # NEW side x market interaction (red-team side=yes candidate)
    ('price>=0.95 & side=yes & mtype2=alt_spread', lambda d: (d.price >= 0.95) & (d.side == 'yes') & (d.mtype2 == 'alt_spread')),
    ('price>=0.95 & side=yes & mtype2=total', lambda d: (d.price >= 0.95) & (d.side == 'yes') & (d.mtype2 == 'total')),
    ('price>=0.95 & side=yes & mtype2=moneyline', lambda d: (d.price >= 0.95) & (d.side == 'yes') & (d.mtype2 == 'moneyline')),
    ('price>=0.95 & side=yes & mtype2!=moneyline', lambda d: (d.price >= 0.95) & (d.side == 'yes') & (d.mtype2 != 'moneyline')),
    ('price>=0.95 & side=no & mtype2=alt_spread', lambda d: (d.price >= 0.95) & (d.side == 'no') & (d.mtype2 == 'alt_spread')),
    ('price>=0.95 & side=no & mtype2=moneyline', lambda d: (d.price >= 0.95) & (d.side == 'no') & (d.mtype2 == 'moneyline')),
    ('price>=0.95 & side=no & mtype2=total', lambda d: (d.price >= 0.95) & (d.side == 'no') & (d.mtype2 == 'total')),
    # NEW market-type alone at >=0.95
    ('price>=0.95 & mtype2=total', lambda d: (d.price >= 0.95) & (d.mtype2 == 'total')),
    ('price>=0.95 & mtype2=alt_spread', lambda d: (d.price >= 0.95) & (d.mtype2 == 'alt_spread')),
    # NEW period / series / structure
    ('price>=0.95 & period=full', lambda d: (d.price >= 0.95) & (d.period == 'full')),
    ('price>=0.95 & period=period', lambda d: (d.price >= 0.95) & (d.period == 'period')),
    ('price>=0.95 & n_tickets==1', lambda d: (d.price >= 0.95) & (d.n_tickets == 1)),
    ('price>=0.95 & n_tickets>=2', lambda d: (d.price >= 0.95) & (d.n_tickets >= 2)),
    ('price>=0.95 & series=KXNCAAMBTOTAL', lambda d: (d.price >= 0.95) & (d.series == 'KXNCAAMBTOTAL')),
    ('price>=0.95 & series=KXNCAAMBSPREAD', lambda d: (d.price >= 0.95) & (d.series == 'KXNCAAMBSPREAD')),
    ('price>=0.95 & series=KXNCAAMBGAME', lambda d: (d.price >= 0.95) & (d.series == 'KXNCAAMBGAME')),
    # NEW pregame-only (lead_h isna and not live)
    ('price>=0.95 & pregame(lead_h isna & ~live)', lambda d: (d.price >= 0.95) & d.lead_h.isna() & (~d.live_b)),
    # red-team splits of side=yes candidate
    ('price>=0.95 & side=yes & price<0.98', lambda d: (d.price >= 0.95) & (d.side == 'yes') & (d.price < 0.98)),
    ('price>=0.98 & side=yes', lambda d: (d.price >= 0.98) & (d.side == 'yes')),
    ('price>=0.95 & side=yes & live=False', lambda d: (d.price >= 0.95) & (d.side == 'yes') & (~d.live_b)),
    ('price>=0.95 & side=yes & live=True', lambda d: (d.price >= 0.95) & (d.side == 'yes') & (d.live_b)),
]

# collision assert
dups_a = [n for n, _ in real_rules if n in prior_rules]
assert not dups_a, f'A rule collisions: {dups_a}'

real_results = []
for name, fn in real_rules:
    m = fn(c)
    dsub = c[m & (c.is_holdout == 0)]
    hsub = c[m & (c.is_holdout == 1)]
    n = len(dsub)
    hits = int(dsub.hit_i.sum()) if n else 0
    hit = hits / n if n else None
    price = float(dsub.price.mean()) if n else None
    edge = (hit - price) if n else None
    fvalid = 0
    fpos = 0
    fdet = []
    for f in ['F1', 'F2', 'F3']:
        fs = dsub[dsub.fold == f]
        if len(fs) >= 5:
            fvalid += 1
            fh = float(fs.hit_i.mean())
            fp = float(fs.price.mean())
            if fh >= 0.93:
                fpos += 1
            fdet.append(f"{f}:n{len(fs)},h{fh:.3f},p{fp:.3f}")
    fold_stab = f"{fpos}/{fvalid} hit>=.93" if fvalid else '0/0'
    hn = len(hsub)
    hhits = int(hsub.hit_i.sum()) if hn else 0
    hhit = hhits / hn if hn else None
    hprice = float(hsub.price.mean()) if hn else None
    hedge = (hhit - hprice) if hn else None
    p_game = p_binom = None
    if n > 0:
        p_game = cluster_p(dsub.assign(hit=dsub.hit_i), 'hit', 'price', 'game_key')
        p_binom = binom_edge_p(hits, n, price)
    p_cons = max([x for x in [p_game, p_binom] if x is not None], default=None)
    disc_qual = (n >= 20 and hit is not None and hit >= 0.97 and wilson_lower(hits, n) >= 0.93 and fvalid >= 2)
    if hn >= 10:
        if disc_qual and hhit is not None and hhit >= 0.97 and hedge is not None and hedge >= -0.01:
            verdict = 'CONFIRMED'
        elif hhit is not None and hhit < 0.97:
            verdict = 'NOT CONFIRMED'
        else:
            verdict = 'INCONCLUSIVE'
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
        fold_stability=fold_stab, fold_detail=';'.join(fdet),
        hold_n=hn, hold_hits=hhits,
        hold_hit=(round(hhit, 6) if hhit is not None else None),
        hold_price=(round(hprice, 6) if hprice is not None else None),
        hold_edge_pp=(round(100 * hedge, 4) if hedge is not None else None),
        hold_games=int(hsub.game_key.nunique()) if hn else 0,
        hold_dates=int(hsub.placed_date.nunique()) if hn else 0,
        p_game=p_game, p_binom=p_binom, p_cons=p_cons,
        disc_qual=disc_qual, verdict=verdict,
    ))
rd = pd.DataFrame(real_results)
ap = np.array([x if x is not None else 1.0 for x in rd.p_cons], dtype=float)
arej, aq = bh(ap, 0.10)
rd['bh_q'] = aq
rd['bh_pass'] = arej
rd['bonf_pass'] = ap <= (0.10 / max(1, len(rd)))

per_slate_real = (c.groupby(['placed_date', 'is_holdout'])
                  .agg(n=('hit_i', 'size'),
                       n_ge95=('price', lambda s: int((s >= 0.95).sum())),
                       n_ge97=('price', lambda s: int((s >= 0.97).sum())),
                       n_ge98=('price', lambda s: int((s >= 0.98).sum())),
                       hits_ge97=('hit_i', lambda s: int(s[c.loc[s.index, 'price'] >= 0.97].sum())),
                       price_ge97=('price', lambda s: float(s[c.loc[s.index, 'price'] >= 0.97].mean()) if (s >= 0.97).any() else None))
                  .reset_index().sort_values('placed_date'))
per_slate_real.to_csv(f'{OUT}/per_slate_real_legs.csv', index=False)

# =========================================================================
# B. HISTORICAL REAL-VIG BOOK LEGS (fs_parlay_legs, NCAAB) -- NEW contexts
# =========================================================================
fs_cols = ['sport', 'date', 'gid', 'season', 'market', 'side', 'ask', 'fair', 'hit',
           'price_source', 'f_tempo', 'f_pred_tempo', 'f_total', 'f_abs_spread',
           'f_rest_days', 'f_b2b', 'f_three_in_four', 'f_neutral', 'f_is_conf', 'f_early']
fs_all = pd.read_parquet(f'{INP}/fs_parlay_legs.parquet', columns=fs_cols)
fs = fs_all[fs_all.sport == 'NCAAB'].copy()
fs['date'] = fs['date'].astype(str)
fs['hit_i'] = fs['hit'].astype(int)
fs['ask'] = fs['ask'].astype(float)
fs['fair'] = fs['fair'].astype(float)
# fee-adjusted effective cost: Kalshi taker fee = 0.07 * p * (1-p)
fs['ask_fee'] = fs['ask'] + 0.07 * fs['ask'] * (1.0 - fs['ask'])
# 4 chronological date folds
fs_dates = sorted(fs.date.unique())
fsf = {}
for i, d in enumerate(fs_dates):
    fsf[d] = f"F{min(4, int(i * 4 / len(fs_dates)) + 1)}"
fs['fold'] = fs['date'].map(fsf)
# medians on NCAAB
med_tempo = float(fs.f_tempo.median())
med_ptempo = float(fs.f_pred_tempo.median())
med_total = float(fs.f_total.median())
med_spread = float(fs.f_abs_spread.median())
med_rest = float(fs.f_rest_days.median())

fs_rules = [
    # side split on near-locks (NEW)
    ('ask>=0.97 & side=YES', lambda d: (d.ask >= 0.97) & (d.side == 'YES')),
    ('ask>=0.97 & side=NO', lambda d: (d.ask >= 0.97) & (d.side == 'NO')),
    # season split (NEW)
    ('ask>=0.97 & season=2024-25', lambda d: (d.ask >= 0.97) & (d.season == '2024-25')),
    ('ask>=0.97 & season=2025-26', lambda d: (d.ask >= 0.97) & (d.season == '2025-26')),
    # new price bands
    ('ask>=0.94 & ask<0.97', lambda d: (d.ask >= 0.94) & (d.ask < 0.97)),
    ('ask>=0.90 & ask<0.95', lambda d: (d.ask >= 0.90) & (d.ask < 0.95)),
    ('ask>=0.95', lambda d: d.ask >= 0.95),
    # spread / total context (NEW)
    ('ask>=0.97 & f_abs_spread>=median', lambda d: (d.ask >= 0.97) & (d.f_abs_spread >= med_spread)),
    ('ask>=0.97 & f_abs_spread<median', lambda d: (d.ask >= 0.97) & (d.f_abs_spread < med_spread)),
    ('ask>=0.97 & f_total>=median', lambda d: (d.ask >= 0.97) & (d.f_total >= med_total)),
    ('ask>=0.97 & f_total<median', lambda d: (d.ask >= 0.97) & (d.f_total < med_total)),
    # rest / b2b / schedule (NEW)
    ('ask>=0.97 & f_b2b=1', lambda d: (d.ask >= 0.97) & (d.f_b2b == 1)),
    ('ask>=0.97 & f_b2b=0', lambda d: (d.ask >= 0.97) & (d.f_b2b == 0)),
    ('ask>=0.97 & f_rest_days>=median', lambda d: (d.ask >= 0.97) & (d.f_rest_days >= med_rest)),
    ('ask>=0.97 & f_rest_days<median', lambda d: (d.ask >= 0.97) & (d.f_rest_days < med_rest)),
    ('ask>=0.97 & f_three_in_four=1', lambda d: (d.ask >= 0.97) & (d.f_three_in_four == 1)),
    # venue / travel (NEW)
    ('ask>=0.97 & f_neutral=1', lambda d: (d.ask >= 0.97) & (d.f_neutral == 1)),
    ('ask>=0.97 & f_is_conf=0', lambda d: (d.ask >= 0.97) & (d.f_is_conf == 0)),
    # new market x price
    ('ask>=0.95 & market=moneyline', lambda d: (d.ask >= 0.95) & (d.market == 'moneyline')),
    ('ask>=0.95 & market=spread', lambda d: (d.ask >= 0.95) & (d.market == 'spread')),
    ('ask>=0.95 & market=total', lambda d: (d.ask >= 0.95) & (d.market == 'total')),
    # combined contexts
    ('ask>=0.97 & f_is_conf=1 & f_early=1', lambda d: (d.ask >= 0.97) & (d.f_is_conf == 1) & (d.f_early == 1)),
    ('ask>=0.975 & season=2024-25', lambda d: (d.ask >= 0.975) & (d.season == '2024-25')),
    # NEW fee-adjusted metric rules (edge vs ask + 0.07*p*(1-p))
    ('ask>=0.97 (fee-adj)', lambda d: d.ask >= 0.97),
    ('ask>=0.985 (fee-adj)', lambda d: d.ask >= 0.985),
    ('ask>=0.99 (fee-adj)', lambda d: d.ask >= 0.99),
]
dups_b = [n for n, _ in fs_rules if n in prior_rules]
assert not dups_b, f'B rule collisions: {dups_b}'

fs_results = []
for name, fn in fs_rules:
    sub = fs[fn(fs)]
    n = len(sub)
    hits = int(sub.hit_i.sum()) if n else 0
    hit = hits / n if n else None
    ask = float(sub.ask.mean()) if n else None
    fair = float(sub.fair.mean()) if n else None
    feeadj = name.endswith('(fee-adj)')
    cost = float(sub.ask_fee.mean()) if (n and feeadj) else ask
    edge = (hit - cost) if n else None
    fvalid = fpos = 0
    fdet = []
    for f in ['F1', 'F2', 'F3', 'F4']:
        fsb = sub[sub.fold == f]
        if len(fsb) >= 5:
            fvalid += 1
            fh = float(fsb.hit_i.mean())
            fp = float(fsb.ask_fee.mean()) if feeadj else float(fsb.ask.mean())
            if fh > fp:
                fpos += 1
            fdet.append(f"{f}:n{len(fsb)},h{fh:.3f},c{fp:.3f}")
    fold_stab = f"{fpos}/{fvalid} edge>0" if fvalid else '0/0'
    p_binom = binom_edge_p(hits, n, cost) if n else None
    p_date = None
    if n:
        sub2 = sub.copy()
        sub2['edge'] = sub2.hit_i - (sub2.ask_fee if feeadj else sub2.ask)
        G = sub2['date'].nunique()
        if G >= 2:
            dev = sub2['edge'].values - sub2['edge'].mean()
            sums = pd.Series(dev).groupby(sub2['date'].values).sum().values
            se = math.sqrt((G / (G - 1.0)) * float(np.sum(sums ** 2))) / n
            p_date = (float(1.0 - norm.cdf(sub2['edge'].mean() / se)) if se > 0
                      else (1.0 if sub2['edge'].mean() <= 0 else 0.0))
    p_cons = max([x for x in [p_date, p_binom] if x is not None], default=None)
    fs_results.append(dict(
        family='B_fs_book_new', rule=name, sport='NCAAB',
        source='fs_parlay_legs_book_game_contract',
        metric=('fee_adj_ask' if feeadj else 'ask'),
        disc_n=n, disc_hits=hits,
        disc_hit=(round(hit, 6) if hit is not None else None),
        disc_price=(round(ask, 6) if ask is not None else None),
        disc_cost=(round(cost, 6) if cost is not None else None),
        disc_fair=(round(fair, 6) if fair is not None else None),
        disc_edge_pp=(round(100 * edge, 4) if edge is not None else None),
        disc_games=int(sub.gid.nunique()) if n else 0,
        disc_dates=int(sub.date.nunique()) if n else 0,
        fold_stability=fold_stab, fold_detail=';'.join(fdet),
        hold_n=None, hold_hit=None, hold_price=None, hold_edge_pp=None,
        p_date=p_date, p_binom=p_binom, p_cons=p_cons,
        verdict=('INCONCLUSIVE (no 2026-12-28+ holdout coverage; 2-season historical)'),
    ))
fd = pd.DataFrame(fs_results)
bp = np.array([x if x is not None else 1.0 for x in fd.p_cons], dtype=float)
brej, bq = bh(bp, 0.10)
fd['bh_q'] = bq
fd['bh_pass'] = brej
fd['bonf_pass'] = bp <= (0.10 / max(1, len(fd)))
fd.to_csv(f'{OUT}/fs_book_new_variants.csv', index=False)

# =========================================================================
# C. LIVE STATES (NCAAB) -- NEW RATE / SHARE / LEADX families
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
    mh = int(r['home_score']) - int(r['away_score'])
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
        abs_margin=abs(mh),
        lead_side=('home' if mh > 0 else ('away' if mh < 0 else 'tie')),
        total_pts=int(r['home_score']) + int(r['away_score']),
        y=(-1 if y is None else int(y)),
        is_holdout=is_hold,
    ))
sdf = pd.DataFrame(srows)
s = sdf[(sdf.y >= 0) & (sdf.period >= 1)].copy()
s['fetched_dt'] = pd.to_datetime(s['fetched_at'], utc=True)
s = s.sort_values(['event_id', 'fetched_dt']).reset_index(drop=True)
s['rem_period'] = np.where(s['period'] == 1,
                          np.maximum(0.0, s['sec_remaining'] - 1200.0), s['sec_remaining'])
# feature: margin rate (points per remaining second in current period)
s['margin_rate'] = s['abs_margin'] / np.maximum(1.0, np.where(s['period'] == 1, s['rem_period'], s['sec_remaining']))
s['margin_share'] = s['abs_margin'] / np.maximum(1.0, s['total_pts'])
disc = s[s.is_holdout == 0].copy()
hold = s[s.is_holdout == 1].copy()

FOLDS = [('F1', '2026-12-09', '2026-12-13'), ('F2', '2026-12-14', '2026-12-18'),
         ('F3', '2026-12-19', '2026-12-21'), ('F4', '2026-12-22', '2026-12-27')]
for fn, a, b in FOLDS:
    disc.loc[(disc.et_date >= a) & (disc.et_date <= b), 'fold'] = fn

# --- red-team reference: R1 CONFIRMED live cells and GB200-021 reference rules
ref_rules = [
    ('P2|margin>=5|sec<=300', 'P2', 5, None, 300, None),
    ('P2|margin>=10|sec<=600', 'P2', 10, None, 600, None),
    ('P2|10<=margin<=19|sec<=420', 'P2', 10, 19, 420, None),
    ('P2|20<=margin<=29|sec<=1200', 'P2', 20, 29, 1200, None),
    ('P1|20<=margin<=29|remhalf<=1200', 'P1', 20, 29, 1200, None),
]


def live_mask(df, pgrp, lo, hi, cap):
    if pgrp == 'P1':
        base = (df.period == 1) & (df.rem_period <= cap)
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
for rule, pgrp, lo, hi, cap, _ in ref_rules:
    for label, df in [('disc', disc), ('hold', hold)]:
        sub = df[live_mask(df, pgrp, lo, hi, cap)].copy()
        first = sub.sort_values(['event_id', 'fetched_dt']).groupby('event_id', sort=False).head(1)
        for d, grp in first.groupby('et_date'):
            key = (d, 1 if label == 'hold' else 0)
            rec = per_slate_live.setdefault(key, {'date': d, 'is_holdout': key[1]})
            rec[rule + '_games'] = int(len(grp))
            rec[rule + '_game_hits'] = int(grp.y.sum())
            rec[rule + '_states'] = int(len(sub[sub.et_date == d]))
per_slate_live_df = pd.DataFrame(list(per_slate_live.values())).sort_values('date')

# --- build NEW live variants
live_variants = []


def add_live_variant(rule, family, key, sub):
    n = len(sub)
    if n == 0:
        return
    hits = int(sub.y.sum())
    hit = hits / n
    first = sub.sort_values(['event_id', 'fetched_dt']).groupby('event_id', sort=False).head(1)
    gn = len(first)
    gh = int(first.y.sum())
    ghit = gh / gn if gn else None
    fold_pass = fold_n = 0
    fold_detail = {}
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
        family=family, sport='NCAAB', rule=rule, **key,
        disc_n=n, disc_hits=hits, disc_hit=round(hit, 6),
        disc_games=gn, disc_game_hits=gh,
        disc_game_hit=(round(ghit, 6) if ghit is not None else None),
        disc_dates=int(first.et_date.nunique()),
        fold_pass=fold_pass, fold_n=fold_n, fold_detail=fold_detail,
        p_vs_095=p95, p_vs_097=p97,
    ))


# RATE family: margin >= r * remaining_seconds (new pacing parameterization)
RATES = [0.002, 0.005, 0.01, 0.015, 0.02, 0.03, 0.05]
RCAPS = [120, 180, 300, 420, 600, 900, 1200]
for r in RATES:
    for cap in RCAPS:
        for pg in ['P2', 'ANY']:
            if pg == 'P2':
                base = (disc.period == 2) & (disc.sec_remaining <= cap)
                rem = disc.sec_remaining
            else:
                base = (disc.period >= 1) & (disc.sec_remaining <= cap)
                rem = disc.sec_remaining
            m = base & (disc.abs_margin >= r * rem) & (disc.abs_margin >= 3)
            rule = f'RATE|{pg}|sec<={cap}|margin/sec>={r}'
            key = dict(period_group=pg, sec_max=cap, rate=r)
            add_live_variant(rule, 'C_live_rate', key, disc[m])

# SHARE family: margin / total points >= q within P2 time caps
SHARES = [0.30, 0.40, 0.50, 0.60, 0.70]
SCAPS = [120, 300, 600, 900, 1200]
for q in SHARES:
    for cap in SCAPS:
        base = (disc.period == 2) & (disc.sec_remaining <= cap) & (disc.abs_margin >= 3)
        m = base & (disc.margin_share >= q)
        rule = f'SHARE|P2|sec<={cap}|margin/total>={q}'
        key = dict(period_group='P2', sec_max=cap, share=q)
        add_live_variant(rule, 'C_live_share', key, disc[m])

# LEADX family: leader side x R1-confirmed cells (red-team slice)
LEAD_CELLS = [(10, 19, 420), (20, 29, 1200), (5, None, 300), (10, None, 600)]
for lo, hi, cap in LEAD_CELLS:
    for side in ['home', 'away']:
        base = (disc.period == 2) & (disc.sec_remaining <= cap) & (disc.abs_margin >= lo)
        if hi is not None:
            base &= (disc.abs_margin <= hi)
        m = base & (disc.lead_side == side)
        hi_s = f'<={hi}' if hi is not None else ''
        rule = f'LEADX|P2|{lo}<=margin{hi_s}|sec<={cap}|{side}'
        key = dict(period_group='P2', margin_lo=lo, margin_hi=hi, sec_max=cap, leader=side)
        add_live_variant(rule, 'C_live_leadx', key, disc[m])

lv = pd.DataFrame(live_variants)
dups_c = [r for r in lv.rule if r in prior_rules]
assert not dups_c, f'C rule collisions: {dups_c[:5]}'

# BH within live families combined and globally
p95 = lv['p_vs_095'].fillna(1.0).values
rej95, q95 = bh(p95, 0.10)
lv['bh_q_095'] = q95
lv['bh_pass_095'] = rej95
lv['bonf_pass_095'] = p95 <= (0.10 / len(lv))
p97 = lv['p_vs_097'].fillna(1.0).values
rej97, q97 = bh(p97, 0.10)
lv['bh_q_097'] = q97
lv['bh_pass_097'] = rej97
lv['bonf_pass_097'] = p97 <= (0.10 / len(lv))
fold_req = np.maximum(1, lv['fold_n'].values - 1)
elig = ((lv.disc_n >= 20) & (lv.disc_games >= 10) & (lv.disc_hit >= 0.97) &
        (lv.disc_game_hit >= 0.97) & (lv.bh_q_095 <= 0.10) &
        (lv.fold_pass.values >= fold_req))
lv['disc_qual'] = elig
lv['verdict'] = 'NOT EVALUATED (discovery only)'

# score discovery-qualified frozen rules once on holdout
hold_rows = []
for idx, row in lv.iterrows():
    if not row.disc_qual:
        continue
    rule = row.rule
    fam = row.family
    # rebuild mask on holdout from stored key
    if fam == 'C_live_rate':
        pg = row.period_group
        cap = row.sec_max
        r = row.rate
        if pg == 'P2':
            base = (hold.period == 2) & (hold.sec_remaining <= cap)
        else:
            base = (hold.period >= 1) & (hold.sec_remaining <= cap)
        hm = base & (hold.abs_margin >= r * hold.sec_remaining) & (hold.abs_margin >= 3)
    elif fam == 'C_live_share':
        cap = row.sec_max
        q = row.share
        hm = ((hold.period == 2) & (hold.sec_remaining <= cap) &
              (hold.abs_margin >= 3) & (hold.margin_share >= q))
    else:  # LEADX
        lo = row.margin_lo
        hi = row.margin_hi
        cap = row.sec_max
        side = row.leader
        base = (hold.period == 2) & (hold.sec_remaining <= cap) & (hold.abs_margin >= lo)
        if pd.notna(hi):
            base &= (hold.abs_margin <= int(hi))
        hm = base & (hold.lead_side == side)
    sub = hold[hm]
    hn = len(sub)
    hhits = int(sub.y.sum()) if hn else 0
    hhit = hhits / hn if hn else None
    hfirst = sub.sort_values(['event_id', 'fetched_dt']).groupby('event_id', sort=False).head(1)
    hgn = len(hfirst)
    hgh = int(hfirst.y.sum()) if hgn else 0
    hghit = hgh / hgn if hgn else None
    hdates = int(hfirst.et_date.nunique()) if hgn else 0
    if hgn >= 10:
        if hhit is not None and hghit is not None and hhit >= 0.97 and hghit >= 0.97:
            verdict = 'CONFIRMED'
        else:
            verdict = 'NOT CONFIRMED'
    else:
        verdict = 'INCONCLUSIVE'
    lv.at[idx, 'hold_n'] = hn
    lv.at[idx, 'hold_hits'] = hhits
    lv.at[idx, 'hold_hit'] = round(hhit, 6) if hhit is not None else None
    lv.at[idx, 'hold_games'] = hgn
    lv.at[idx, 'hold_game_hits'] = hgh
    lv.at[idx, 'hold_game_hit'] = round(hghit, 6) if hghit is not None else None
    lv.at[idx, 'hold_dates'] = hdates
    lv.at[idx, 'verdict'] = verdict
    hold_rows.append(idx)

# fill holdout cols for non-qualified
for col in ['hold_n', 'hold_hits', 'hold_hit', 'hold_games', 'hold_game_hits', 'hold_game_hit', 'hold_dates']:
    if col not in lv.columns:
        lv[col] = None
lv.to_csv(f'{OUT}/live_new_r2_variants.csv', index=False)
per_slate_live_df.to_csv(f'{OUT}/per_slate_live_states.csv', index=False)

# also per-slate game-first-entry counts for NEW confirmed rules (top rule per family)
new_conf = lv[lv.verdict == 'CONFIRMED'].copy()
per_slate_new_rule = {}
if len(new_conf):
    # for each confirmed rule, count games per slate (discovery+holdout)
    allstates = s.copy()
    for idx, row in new_conf.iterrows():
        fam = row.family
        if fam == 'C_live_rate':
            pg = row.period_group; cap = row.sec_max; r = row.rate
            base = ((allstates.period == 2) if pg == 'P2' else (allstates.period >= 1)) & (allstates.sec_remaining <= cap)
            hm = base & (allstates.abs_margin >= r * allstates.sec_remaining) & (allstates.abs_margin >= 3)
        elif fam == 'C_live_share':
            hm = ((allstates.period == 2) & (allstates.sec_remaining <= row.sec_max) &
                  (allstates.abs_margin >= 3) & (allstates.margin_share >= row.share))
        else:
            base = (allstates.period == 2) & (allstates.sec_remaining <= row.sec_max) & (allstates.abs_margin >= row.margin_lo)
            if pd.notna(row.margin_hi):
                base &= (allstates.abs_margin <= int(row.margin_hi))
            hm = base & (allstates.lead_side == row.leader)
        sub = allstates[hm]
        first = sub.sort_values(['event_id', 'fetched_dt']).groupby('event_id', sort=False).head(1)
        for d, grp in first.groupby('et_date'):
            rec = per_slate_new_rule.setdefault(d, {'date': d})
            # only store aggregate count for first confirmed rule per family to keep compact
            rec[fam + '_games'] = rec.get(fam + '_games', 0) + int(len(grp))
            rec[fam + '_hits'] = rec.get(fam + '_hits', 0) + int(grp.y.sum())
pd.DataFrame(list(per_slate_new_rule.values())).sort_values('date').to_csv(
    f'{OUT}/per_slate_new_confirmed_games.csv', index=False)

# =========================================================================
# GLOBAL MULTIPLE-TESTING LEDGER (all R2 new variants)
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
        'family': r['family'], 'rule': r['rule'], 'sport': 'NCAAB',
        'disc_n': r['disc_n'], 'disc_hit': r['disc_hit'], 'disc_price': None,
        'disc_edge_pp': None, 'fold_stability': f"{r['fold_pass']}/{r['fold_n']}",
        'hold_n': r.get('hold_n'), 'hold_hit': r.get('hold_hit'), 'hold_price': None,
        'hold_edge_pp': None, 'p_cons': r['p_vs_095'], 'bh_q': r['bh_q_095'],
        'bh_pass': bool(r['bh_pass_095']), 'bonf_pass': bool(r['bonf_pass_095']),
        'verdict': r['verdict'],
    })
for _, r in fd.iterrows():
    ledger_rows.append({
        'family': 'B_fs_book_new', 'rule': r['rule'], 'sport': 'NCAAB',
        'disc_n': r['disc_n'], 'disc_hit': r['disc_hit'], 'disc_price': r['disc_price'],
        'disc_edge_pp': r['disc_edge_pp'], 'fold_stability': r['fold_stability'],
        'hold_n': None, 'hold_hit': None, 'hold_price': None, 'hold_edge_pp': None,
        'p_cons': r['p_cons'], 'bh_q': r['bh_q'], 'bh_pass': bool(r['bh_pass']),
        'bonf_pass': bool(r['bonf_pass']), 'verdict': r['verdict'],
    })
led = pd.DataFrame(ledger_rows)
led.insert(0, 'variant_id', range(1, len(led) + 1))
gp = led['p_cons'].fillna(1.0).values.astype(float)
grej, gq = bh(gp, 0.10)
led['global_bh_q'] = gq
led['global_bh_pass'] = grej
led['global_bonf_pass'] = gp <= (0.10 / len(led))
led.to_json(f'{OUT}/variant_ledger.jsonl', orient='records', lines=True)
led.to_csv(f'{OUT}/variant_ledger.csv', index=False)

rd.to_csv(f'{OUT}/real_legs_new_variants.csv', index=False)

summary = {
    'prior_rule_strings_checked': len(prior_rules),
    'collisions': 0,
    'variant_counts': {
        'A_real_legs': int(len(rd)),
        'B_fs_book_new': int(len(fd)),
        'C_live_rate': int((lv.family == 'C_live_rate').sum()),
        'C_live_share': int((lv.family == 'C_live_share').sum()),
        'C_live_leadx': int((lv.family == 'C_live_leadx').sum()),
        'C_live_total': int(len(lv)),
        'total': int(len(led)),
    },
    'A_bh_pass': int(rd.bh_pass.sum()), 'A_bonf_pass': int(rd.bonf_pass.sum()),
    'B_bh_pass': int(fd.bh_pass.sum()), 'B_bonf_pass': int(fd.bonf_pass.sum()),
    'C_bh_pass_095': int(lv.bh_pass_095.sum()), 'C_bonf_pass_095': int(lv.bonf_pass_095.sum()),
    'C_disc_qualified': int(lv.disc_qual.sum()),
    'C_confirmed': int((lv.verdict == 'CONFIRMED').sum()),
    'C_not_confirmed': int((lv.verdict == 'NOT CONFIRMED').sum()),
    'C_inconclusive': int((lv.verdict == 'INCONCLUSIVE').sum()),
    'global_bh_pass': int(led.global_bh_pass.sum()),
    'global_bonf_pass': int(led.global_bonf_pass.sum()),
    'universe': {
        'real_cbb': dict(total=int(len(c)), holdout=int((c.is_holdout == 1).sum()),
                         disc_price_ge97=int(((c.is_holdout == 0) & (c.price >= 0.97)).sum()),
                         hold_price_ge97=int(((c.is_holdout == 1) & (c.price >= 0.97)).sum())),
        'fs_ncaab': dict(total=int(len(fs)), ask_ge97=int((fs.ask >= 0.97).sum())),
        'live': dict(disc_rows=int(len(disc)), disc_games=int(disc.event_id.nunique()),
                     hold_rows=int(len(hold)), hold_games=int(hold.event_id.nunique()),
                     hold_dates=sorted(hold.et_date.unique().tolist()),
                     missing_final=len(missing_final)),
    },
    'per_slate_real_ge97': per_slate_real[['placed_date', 'is_holdout', 'n', 'n_ge97', 'hits_ge97']].to_dict('records'),
}
with open(f'{OUT}/summary.json', 'w') as fh:
    json.dump(summary, fh, indent=1, default=str)

print('=== R2 SUMMARY ===')
print(json.dumps({k: v for k, v in summary.items() if k != 'per_slate_real_ge97'}, indent=1, default=str))
print('\n--- A real legs (all) ---')
print(rd[['rule', 'disc_n', 'disc_hit', 'disc_price', 'disc_edge_pp', 'fold_stability',
          'hold_n', 'hold_hit', 'hold_price', 'hold_edge_pp', 'p_cons', 'bh_pass', 'bonf_pass', 'verdict']].to_string(index=False))
print('\n--- B fs book new (all) ---')
print(fd[['rule', 'disc_n', 'disc_hit', 'disc_price', 'disc_edge_pp', 'fold_stability',
          'p_cons', 'bh_q', 'bh_pass', 'bonf_pass']].to_string(index=False))
print('\n--- C live new qualified (holdout scored) ---')
q = lv[lv.disc_qual]
cols = ['family', 'rule', 'disc_n', 'disc_hit', 'disc_games', 'disc_game_hit', 'fold_pass', 'fold_n',
        'bh_q_095', 'hold_n', 'hold_hit', 'hold_games', 'hold_game_hit', 'hold_dates', 'verdict']
print(q[cols].to_string(index=False) if len(q) else 'none qualified')
print('\n--- C live new: top discovery by family (n>=20, hit>=0.97) ---')
for fam in ['C_live_rate', 'C_live_share', 'C_live_leadx']:
    sub = lv[(lv.family == fam) & (lv.disc_n >= 20) & (lv.disc_hit >= 0.97)].sort_values('disc_games', ascending=False).head(5)
    if len(sub):
        print(f'[{fam}]')
        print(sub[['rule', 'disc_n', 'disc_hit', 'disc_games', 'disc_game_hit', 'fold_pass', 'fold_n',
                   'bh_q_095', 'hold_n', 'hold_hit', 'hold_games', 'hold_game_hit', 'verdict']].to_string(index=False))
print('\n--- per_slate real >=0.97 ---')
print(per_slate_real[per_slate_real.n_ge97 > 0][['placed_date', 'is_holdout', 'n', 'n_ge97', 'hits_ge97']].to_string(index=False))
print('\n--- live per-slate reference games ---')
print(per_slate_live_df.to_string(index=False))
