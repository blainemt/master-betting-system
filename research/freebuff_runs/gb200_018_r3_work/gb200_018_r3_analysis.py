#!/usr/bin/env python3
"""GB200-018-R3 NCAAB B_nearlocks refill pass 3.

Research only. Read-only on derived inputs. Writes only inside this work dir.
NCAAB only (sport == cbb / NCAAB / league == ncaab). Never pools sports.

REfill pass 3: NEW variants / red-team only. No repeats of prior rule strings
(collected from 78 prior NCAAB ledgers, including 018-R1/R2, 017-R1/R2,
019-R1/R2, 021/021-R1 ledgers).

Families:
  A. Real Kalshi NCAAB ticket legs (real_distinct_legs, sport==cbb):
     NEW near-lock (>=0.97) side/market/model splits and >=0.95
     calibration/lead-time/n_tickets/new-band variants.
  B. Historical real-vig book legs (fs_parlay_legs, NCAAB, real vig
     book_game_contract): NEW calendar/season-phase and season x price
     variants (no 2026-12-28+ holdout rows exist).
  C. Live game states (live_states_preholdout.jsonl + capture 2026-12-28/29):
     - HIST: NEW lead-history / comeback-risk features computed causally from
       the in-game snapshot sequence (wire-to-wire, lead changes, half-time
       leader, drawdown from peak lead, recent momentum).
     - LEADX new cells: home/away leader split on R1-confirmed bands not in
       R2's 4 LEADX cells.
     - NEW band/cap cells not in R1's 13 margin bands or R2 families.
     - TOT: NEW total-points context interaction.
  D. Live 80-95% band side red-team: fixed pre-specified slices (home vs away
     leader, lead-history context) to support the 80%+ right-side priority.

Multiple testing: BH q=0.10 and Bonferroni (0.10/m) per family and globally.
"""
import json, glob, os, math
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
# Prior rule strings for collision check
# =========================================================================
prior_rules = set()
for p in glob.glob(f'{ROOT}/research/freebuff_runs/**/*ledger*.jsonl', recursive=True) + \
         glob.glob(f'{ROOT}/research/freebuff_runs/**/*ledger*.csv', recursive=True):
    if not any(k in p for k in ['018', '017', '019', '021', '022', '024', 'ncaab']):
        continue
    try:
        if p.endswith('.jsonl'):
            for l in open(p):
                try:
                    x = json.loads(l)
                except Exception:
                    continue
                if isinstance(x, dict) and x.get('rule'):
                    prior_rules.add(str(x['rule']))
        else:
            d = pd.read_csv(p)
            if 'rule' in d.columns:
                prior_rules.update(d['rule'].dropna().astype(str))
    except Exception:
        pass

# =========================================================================
# A. REAL KALSHI TICKET LEGS (NCAAB) -- NEW near-lock / calibration variants
# =========================================================================
real = pd.read_parquet(f'{INP}/real_distinct_legs.parquet')
c = real[real.sport == 'cbb'].copy()
c['live_b'] = c['live'].fillna(False).astype(bool)
c['placed_date'] = c['placed_date'].astype(str)
c['price'] = c['price'].astype(float)
c['hit_i'] = c['hit'].astype(int)
c['lead_h'] = pd.to_numeric(c['lead_h'], errors='coerce')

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

real_rules = [
    # NEW near-lock side / market splits
    ('price>=0.97 & side=yes', lambda d: (d.price >= 0.97) & (d.side == 'yes')),
    ('price>=0.97 & side=no', lambda d: (d.price >= 0.97) & (d.side == 'no')),
    ('price>=0.97 & mtype2!=moneyline', lambda d: (d.price >= 0.97) & (d.mtype2 != 'moneyline')),
    # NEW near-lock model/cal agreement
    ('price>=0.97 & cal_p>=0.95', lambda d: (d.price >= 0.97) & (d.cal_p >= 0.95)),
    ('price>=0.97 & model_p>=0.95', lambda d: (d.price >= 0.97) & (d.model_p >= 0.95)),
    ('price>=0.95 & cal_p>=0.95', lambda d: (d.price >= 0.95) & (d.cal_p >= 0.95)),
    ('price>=0.95 & model_p>=0.95', lambda d: (d.price >= 0.95) & (d.model_p >= 0.95)),
    # NEW model/cal gap vs price at >=0.95
    ('price>=0.95 & cal_p>=price+0.02', lambda d: (d.price >= 0.95) & (d.cal_p >= d.price + 0.02)),
    ('price>=0.95 & cal_p>=price', lambda d: (d.price >= 0.95) & (d.cal_p >= d.price)),
    ('price>=0.95 & model_p>=price', lambda d: (d.price >= 0.95) & (d.model_p >= d.price)),
    ('price>=0.95 & abs(cal_p-model_p)<=0.02', lambda d: (d.price >= 0.95) & ((d.cal_p - d.model_p).abs() <= 0.02)),
    # NEW lead time / n_tickets thresholds
    ('price>=0.95 & lead_h<=2h', lambda d: (d.price >= 0.95) & (d.lead_h <= 2.0)),
    ('price>=0.95 & n_tickets==2', lambda d: (d.price >= 0.95) & (d.n_tickets == 2)),
    ('price>=0.95 & n_tickets>=3', lambda d: (d.price >= 0.95) & (d.n_tickets >= 3)),
    # NEW 0.95-0.97 band split (red-team R1 NOT CONFIRMED band)
    ('price_band[0.95,0.97) & side=yes', lambda d: (d.price >= 0.95) & (d.price < 0.97) & (d.side == 'yes')),
    ('price_band[0.95,0.97) & side=no', lambda d: (d.price >= 0.95) & (d.price < 0.97) & (d.side == 'no')),
    ('price_band[0.95,0.97) & mtype2=moneyline', lambda d: (d.price >= 0.95) & (d.price < 0.97) & (d.mtype2 == 'moneyline')),
    # NEW combo red-team of R1 nominal best (side=yes)
    ('price>=0.95 & side=yes & n_tickets>=2', lambda d: (d.price >= 0.95) & (d.side == 'yes') & (d.n_tickets >= 2)),
]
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
    fvalid = fpos = 0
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
                       hits_ge97=('hit_i', lambda s: int(s[(c.loc[s.index, 'price'] >= 0.97).values].sum())),
                       price_ge97=('price', lambda s: float(s[(s >= 0.97).values].mean()) if (s >= 0.97).any() else None))
                  .reset_index().sort_values('placed_date'))
per_slate_real.to_csv(f'{OUT}/per_slate_real_legs.csv', index=False)

# =========================================================================
# B. HISTORICAL REAL-VIG BOOK LEGS (fs_parlay_legs NCAAB) -- NEW calendar
# =========================================================================
fs_cols = ['sport', 'date', 'gid', 'season', 'market', 'side', 'ask', 'fair', 'hit',
           'price_source', 'f_tempo', 'f_pred_tempo', 'f_neutral', 'f_is_conf', 'f_early']
fs_all = pd.read_parquet(f'{INP}/fs_parlay_legs.parquet', columns=fs_cols)
fs = fs_all[fs_all.sport == 'NCAAB'].copy()
fs['date'] = fs['date'].astype(str)
fs['hit_i'] = fs['hit'].astype(int)
fs['ask'] = fs['ask'].astype(float)
fs['fair'] = fs['fair'].astype(float)
fs['ask_fee'] = fs['ask'] + 0.07 * fs['ask'] * (1.0 - fs['ask'])
mon = fs['date'].str.slice(5, 7).astype(int)
fs['month_group'] = np.select([mon.isin([11, 12]), mon.isin([1, 2]), mon.isin([3, 4])],
                              ['NovDec', 'JanFeb', 'MarApr'], default='other')
fs_dates = sorted(fs.date.unique())
fsf = {}
for i, d in enumerate(fs_dates):
    fsf[d] = f"F{min(4, int(i * 4 / len(fs_dates)) + 1)}"
fs['fold'] = fs['date'].map(fsf)

fs_rules = [
    ('ask>=0.97 & month_group=NovDec', lambda d: (d.ask >= 0.97) & (d.month_group == 'NovDec')),
    ('ask>=0.97 & month_group=JanFeb', lambda d: (d.ask >= 0.97) & (d.month_group == 'JanFeb')),
    ('ask>=0.97 & month_group=MarApr', lambda d: (d.ask >= 0.97) & (d.month_group == 'MarApr')),
    ('ask>=0.985 & month_group=NovDec', lambda d: (d.ask >= 0.985) & (d.month_group == 'NovDec')),
    ('ask>=0.985 & month_group=JanFeb', lambda d: (d.ask >= 0.985) & (d.month_group == 'JanFeb')),
    ('ask>=0.985 & month_group=MarApr', lambda d: (d.ask >= 0.985) & (d.month_group == 'MarApr')),
    ('ask_band[0.95,0.97) & month_group=NovDec', lambda d: (d.ask >= 0.95) & (d.ask < 0.97) & (d.month_group == 'NovDec')),
    ('ask_band[0.95,0.97) & month_group=JanFeb', lambda d: (d.ask >= 0.95) & (d.ask < 0.97) & (d.month_group == 'JanFeb')),
    ('ask_band[0.95,0.97) & month_group=MarApr', lambda d: (d.ask >= 0.95) & (d.ask < 0.97) & (d.month_group == 'MarApr')),
    ('ask>=0.99 & season=2024-25', lambda d: (d.ask >= 0.99) & (d.season == '2024-25')),
    ('ask>=0.99 & season=2025-26', lambda d: (d.ask >= 0.99) & (d.season == '2025-26')),
    ('ask>=0.97 & f_neutral=1 & f_early=0', lambda d: (d.ask >= 0.97) & (d.f_neutral == 1) & (d.f_early == 0)),
    ('ask>=0.97 & season=2024-25 (fee-adj)', lambda d: (d.ask >= 0.97) & (d.season == '2024-25')),
    ('ask>=0.97 & season=2025-26 (fee-adj)', lambda d: (d.ask >= 0.97) & (d.season == '2025-26')),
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
# C/D. LIVE STATES (NCAAB) -- rebuild panel (same as R1/R2) + history feats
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
s['margin_rate'] = s['abs_margin'] / np.maximum(1.0, np.where(s['period'] == 1, s['rem_period'], s['sec_remaining']))
s['margin_share'] = s['abs_margin'] / np.maximum(1.0, s['total_pts'])

# --- causal lead-history features from the in-game snapshot sequence -----
cols_feat = ['lead_changes', 'ever_trailed', 'wire', 'peak_signed', 'margin_drop',
             'half_led', 'mom120', 'snap_n']
for cname in cols_feat:
    s[cname] = np.nan

for ev, idx in s.groupby('event_id', sort=False).groups.items():
    sub = s.loc[idx].sort_values('fetched_dt')
    signs, margins, times = [], [], []
    last_nz_sign = 0
    lead_changes = 0
    min_m = 0
    max_m = 0
    half_sign = None
    seen_p1 = False
    for i, row in sub.iterrows():
        m = row['home_score'] - row['away_score']
        sg = 1 if m > 0 else (-1 if m < 0 else 0)
        if sg != 0:
            if last_nz_sign != 0 and sg != last_nz_sign:
                lead_changes += 1
            last_nz_sign = sg
        min_m = min(min_m, m)
        max_m = max(max_m, m)
        if row['period'] == 1 and sg != 0:
            half_sign = sg
            seen_p1 = True
        s.at[i, 'lead_changes'] = lead_changes
        if sg == 0:
            s.at[i, 'ever_trailed'] = 0
            s.at[i, 'wire'] = 1
            s.at[i, 'peak_signed'] = abs(m)
            s.at[i, 'margin_drop'] = 0.0
        else:
            if sg == 1:
                ever_tr = 1 if min_m < 0 else 0
                peak = max_m
            else:
                ever_tr = 1 if max_m > 0 else 0
                peak = -min_m
            s.at[i, 'ever_trailed'] = ever_tr
            s.at[i, 'wire'] = 0 if ever_tr else 1
            s.at[i, 'peak_signed'] = peak
            s.at[i, 'margin_drop'] = float(peak - abs(m))
        # half-time leader flag for period>=2
        if row['period'] >= 2 and seen_p1 and half_sign is not None:
            s.at[i, 'half_led'] = 1 if (sg != 0 and sg == half_sign) else 0
        # momentum over ~120s (closest prior snapshot >=60s earlier)
        tcur = row['fetched_dt']
        prior_signed = None
        for j in range(len(times) - 1, -1, -1):
            if (tcur - times[j]).total_seconds() >= 60:
                prior_signed = signs[j] * margins[j]
                break
        if prior_signed is not None and sg != 0:
            s.at[i, 'mom120'] = float(sg * m - prior_signed)
        s.at[i, 'snap_n'] = len(times)
        signs.append(sg)
        margins.append(m)
        times.append(tcur)

# ---- check panel counts against R2 (expected disc 42,311 / 587 games; hold 9,235 / 112 games)
disc = s[s.is_holdout == 0].copy()
hold = s[s.is_holdout == 1].copy()
print('PANEL CHECK disc states/games/dates:', len(disc), disc.event_id.nunique(), disc.et_date.nunique(),
      '| hold:', len(hold), hold.event_id.nunique(), sorted(hold.et_date.unique().tolist()),
      '| missing_final', len(missing_final))

FOLDS = [('F1', '2026-12-09', '2026-12-13'), ('F2', '2026-12-14', '2026-12-18'),
         ('F3', '2026-12-19', '2026-12-21'), ('F4', '2026-12-22', '2026-12-27')]
for fn, a, b in FOLDS:
    disc.loc[(disc.et_date >= a) & (disc.et_date <= b), 'fold'] = fn

# previous-frame feature coverage
print('HIST feature non-null in disc:')
print(disc[['lead_changes', 'ever_trailed', 'wire', 'margin_drop', 'half_led', 'mom120', 'snap_n']].notna().sum().to_dict())
print('wire=1 share', float(disc.wire.mean()), 'lead_changes<=1 share', float((disc.lead_changes <= 1).mean()),
      'half_led=1 share (P2)', float(disc.loc[disc.period == 2, 'half_led'].mean()))

# ---- mask factories ------------------------------------------------------
def base_period_mask(df, pgrp, cap):
    if pgrp == 'P1':
        return (df.period == 1) & (df.rem_period <= cap)
    if pgrp == 'P2':
        return (df.period == 2) & (df.sec_remaining <= cap)
    if pgrp == 'P2_OT':
        return (df.period >= 2) & (df.sec_remaining <= cap)
    return (df.period >= 1) & (df.sec_remaining <= cap)


def margin_mask(df, lo, hi=None):
    m = df.abs_margin >= lo
    if hi is not None:
        m &= df.abs_margin <= hi
    return m


def hist_cond_mask(df, cond):
    if cond == 'wire=1':
        return df.wire == 1
    if cond == 'wire=0':
        return df.wire == 0
    if cond == 'lead_changes<=1':
        return df.lead_changes <= 1
    if cond == 'half_led=1':
        return df.half_led == 1
    if cond == 'half_led=0':
        return df.half_led == 0
    if cond == 'drop<=2':
        return df.margin_drop <= 2
    if cond == 'drop>=6':
        return df.margin_drop >= 6
    if cond == 'mom120>=0':
        return df.mom120 >= 0
    if cond == 'mom120<0':
        return df.mom120 < 0
    raise ValueError(cond)


def m_hist(df, pgrp, lo, hi, cap, cond):
    return base_period_mask(df, pgrp, cap) & margin_mask(df, lo, hi) & hist_cond_mask(df, cond)


def m_side(df, pgrp, lo, hi, cap, side, cond=None):
    m = base_period_mask(df, pgrp, cap) & margin_mask(df, lo, hi) & (df.lead_side == side)
    if cond is not None:
        m &= hist_cond_mask(df, cond)
    return m


def m_band(df, pgrp, lo, hi, cap):
    return base_period_mask(df, pgrp, cap) & margin_mask(df, lo, hi)


def m_tot(df, lo, cap, thr, op):
    base = (df.period == 2) & (df.sec_remaining <= cap) & (df.abs_margin >= lo)
    if op == '>=':
        return base & (df.total_pts >= thr)
    return base & (df.total_pts < thr)


def make_mask(fn, *args):
    return lambda df: fn(df, *args)


# ---- build C/D variants --------------------------------------------------
live_defs = []  # (family, rule, key, mask_fn, mode)
# C-HIST: lead-history context on near-lock cells
HIST_CELLS = [(5, None, 300), (8, None, 300), (10, None, 600), (8, None, 600), (10, 19, 420)]
HIST_CONDS = ['wire=1', 'wire=0', 'lead_changes<=1', 'half_led=1', 'half_led=0',
              'drop<=2', 'drop>=6', 'mom120>=0', 'mom120<0']
for lo, hi, cap in HIST_CELLS:
    hi_s = f'<={hi}' if hi is not None else ''
    for cond in HIST_CONDS:
        rule = f'HIST|P2|margin>={lo}{hi_s}|sec<={cap}|{cond}'
        live_defs.append(('C_live_hist', rule,
                          dict(period_group='P2', margin_lo=lo, margin_hi=hi, sec_max=cap, condition=cond),
                          make_mask(m_hist, 'P2', lo, hi, cap, cond),
                          'candidate'))
# C-LEADX new cells (R1-confirmed bands not in R2 LEADX cells)
LEADX_CELLS = [(7, 12, 180), (8, 15, 180), (10, 19, 60), (10, 19, 240), (10, 19, 300),
               (15, 19, 1200), (5, 8, 60), (7, 12, 300), (8, 15, 300)]
for lo, hi, cap in LEADX_CELLS:
    for side in ['home', 'away']:
        rule = f'LEADX|P2|{lo}<=margin<={hi}|sec<={cap}|{side}'
        live_defs.append(('C_live_leadx_new', rule,
                          dict(period_group='P2', margin_lo=lo, margin_hi=hi, sec_max=cap, leader=side),
                          make_mask(m_side, 'P2', lo, hi, cap, side),
                          'candidate'))
# C-NEWBANDS: new margin bands not in R1 grid (P2 caps, P1 remhalf caps)
NEW_BANDS = [(3, 10), (10, 15), (8, 12), (15, 29), (25, 29), (30, None), (20, 39), (30, 39), (40, None)]
P2_CAPS = [60, 120, 300, 600, 1200]
P1_CAPS = [300, 600, 1200]
for lo, hi in NEW_BANDS:
    hi_s = f'<={hi}' if hi is not None else ''
    for cap in P2_CAPS:
        rule = f'P2|{lo}<=margin{hi_s}|sec<={cap}'
        live_defs.append(('C_live_newbands', rule,
                          dict(period_group='P2', margin_lo=lo, margin_hi=hi, sec_max=cap),
                          make_mask(m_band, 'P2', lo, hi, cap),
                          'candidate'))
for lo, hi in [(3, 10), (10, 15), (15, 29), (25, 29), (30, None), (40, None)]:
    hi_s = f'<={hi}' if hi is not None else ''
    for cap in P1_CAPS:
        rule = f'P1|{lo}<=margin{hi_s}|remhalf<={cap}'
        live_defs.append(('C_live_newbands', rule,
                          dict(period_group='P1', margin_lo=lo, margin_hi=hi, sec_max=cap),
                          make_mask(m_band, 'P1', lo, hi, cap),
                          'candidate'))
# C-TOT: total-points context
for lo, cap in [(5, 300), (8, 300), (10, 600), (8, 600)]:
    for thr in [120, 140]:
        for op in ['>=', '<']:
            rule = f'TOT|P2|margin>={lo}|sec<={cap}|total{op}{thr}'
            live_defs.append(('C_live_tot', rule,
                              dict(period_group='P2', margin_lo=lo, margin_hi=None, sec_max=cap, total_thr=thr, total_op=op),
                              make_mask(m_tot, lo, cap, thr, op),
                              'candidate'))
# D-SIDE 80-95 band red-team slices (pre-specified fixed list)
SIDE_SLICES = [
    ('SIDE|P2|margin>=3|sec<=300|home', 'P2', 3, None, 300, 'home', None),
    ('SIDE|P2|margin>=3|sec<=300|away', 'P2', 3, None, 300, 'away', None),
    ('SIDE|P2|margin>=5|sec<=600|home', 'P2', 5, None, 600, 'home', None),
    ('SIDE|P2|margin>=5|sec<=600|away', 'P2', 5, None, 600, 'away', None),
    ('SIDE|P2|5<=margin<=8|sec<=300|home', 'P2', 5, 8, 300, 'home', None),
    ('SIDE|P2|5<=margin<=8|sec<=300|away', 'P2', 5, 8, 300, 'away', None),
    ('SIDE|P2|8<=margin<=12|sec<=600|home', 'P2', 8, 12, 600, 'home', None),
    ('SIDE|P2|8<=margin<=12|sec<=600|away', 'P2', 8, 12, 600, 'away', None),
    ('SIDE|P2|10<=margin<=15|sec<=420|home', 'P2', 10, 15, 420, 'home', None),
    ('SIDE|P2|10<=margin<=15|sec<=420|away', 'P2', 10, 15, 420, 'away', None),
    ('SIDE|P1|margin>=10|remhalf<=600|home', 'P1', 10, None, 600, 'home', None),
    ('SIDE|P1|margin>=10|remhalf<=600|away', 'P1', 10, None, 600, 'away', None),
    ('SIDE|P1|margin>=5|remhalf<=600|home', 'P1', 5, None, 600, 'home', None),
    ('SIDE|P1|margin>=5|remhalf<=600|away', 'P1', 5, None, 600, 'away', None),
    ('SIDE|P2|margin>=3|sec<=300|away|wire=0', 'P2', 3, None, 300, 'away', 'wire=0'),
    ('SIDE|P2|margin>=3|sec<=300|away|wire=1', 'P2', 3, None, 300, 'away', 'wire=1'),
    ('SIDE|P2|margin>=5|sec<=600|away|half_led=0', 'P2', 5, None, 600, 'away', 'half_led=0'),
    ('SIDE|P2|margin>=5|sec<=600|away|half_led=1', 'P2', 5, None, 600, 'away', 'half_led=1'),
    ('SIDE|P2|margin>=5|sec<=600|away|mom120<0', 'P2', 5, None, 600, 'away', 'mom120<0'),
    ('SIDE|P2|margin>=5|sec<=600|away|mom120>=0', 'P2', 5, None, 600, 'away', 'mom120>=0'),
]
for rule, pg, lo, hi, cap, side, cond in SIDE_SLICES:
    live_defs.append(('D_live_side_80_95', rule,
                      dict(period_group=pg, margin_lo=lo, margin_hi=hi, sec_max=cap, leader=side, condition=cond),
                      make_mask(m_side, pg, lo, hi, cap, side, cond),
                      'side_redteam'))

all_prior_hit = [r for _, r, _, _, _ in live_defs if r in prior_rules]
assert not all_prior_hit, f'C/D rule collisions: {all_prior_hit[:5]}'


def add_live_variant(family, rule, key, sub, mode):
    n = len(sub)
    if n == 0:
        return None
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
    return dict(
        family=family, sport='NCAAB', rule=rule, mode=mode, **key,
        disc_n=n, disc_hits=hits, disc_hit=round(hit, 6),
        disc_games=gn, disc_game_hits=gh,
        disc_game_hit=(round(ghit, 6) if ghit is not None else None),
        disc_dates=int(first.et_date.nunique()),
        fold_pass=fold_pass, fold_n=fold_n, fold_detail=fold_detail,
        p_vs_095=p95, p_vs_097=p97,
    )


live_rows = []
live_masks = []
live_modes = []
for family, rule, key, mask_fn, mode in live_defs:
    sub = disc[mask_fn(disc)]
    rec = add_live_variant(family, rule, key, sub, mode)
    if rec is None:
        continue
    live_rows.append(rec)
    live_masks.append(mask_fn)
    live_modes.append(mode)

lv = pd.DataFrame(live_rows)
# BH on p_vs_095 across all live variants (C and D combined) and separately by candidate C
for label, subset_mask in [('all', np.ones(len(lv), dtype=bool)),
                           ('cand', (lv['mode'] == 'candidate').values)]:
    pv = lv.loc[subset_mask, 'p_vs_095'].fillna(1.0).values
    rej, q = bh(pv, 0.10)
    lv.loc[subset_mask, 'bh_q_095'] = q
    lv.loc[subset_mask, 'bh_pass_095'] = rej
    lv.loc[subset_mask, 'bonf_pass_095'] = pv <= (0.10 / max(1, len(pv)))
# p97 BH as secondary
p97v = lv['p_vs_097'].fillna(1.0).values
rej97, q97 = bh(p97v, 0.10)
lv['bh_q_097'] = q97
lv['bh_pass_097'] = rej97
lv['bonf_pass_097'] = p97v <= (0.10 / len(lv))

fold_req = np.maximum(1, lv['fold_n'].values - 1)
elig = ((lv['disc_n'] >= 20) & (lv['disc_games'] >= 10) & (lv['disc_hit'] >= 0.97) &
        (lv['disc_game_hit'] >= 0.97) & (lv['bh_q_095'] <= 0.10) &
        (lv['fold_pass'].values >= fold_req))
lv['disc_qual'] = elig & (lv['mode'].values == 'candidate')
lv['verdict'] = 'NOT EVALUATED (discovery only)'
lv['hold_n'] = np.nan
lv['hold_hits'] = np.nan
lv['hold_hit'] = np.nan
lv['hold_games'] = np.nan
lv['hold_game_hits'] = np.nan
lv['hold_game_hit'] = np.nan
lv['hold_dates'] = np.nan

# score holdout: all candidate rows that are discovery-qualified; D SIDE rows pre-specified
for idx, row in lv.iterrows():
    is_side = (row['mode'] == 'side_redteam')
    if not (row['disc_qual'] or is_side):
        continue
    mask_fn = live_masks[idx]
    sub = hold[mask_fn(hold)]
    hn = len(sub)
    hhits = int(sub.y.sum()) if hn else 0
    hhit = hhits / hn if hn else None
    hfirst = sub.sort_values(['event_id', 'fetched_dt']).groupby('event_id', sort=False).head(1)
    hgn = len(hfirst)
    hgh = int(hfirst.y.sum()) if hgn else 0
    hghit = hgh / hgn if hgn else None
    hdates = int(hfirst.et_date.nunique()) if hgn else 0
    if is_side:
        # descriptive 80-95 band side accuracy verdict
        if hgn >= 10:
            if row['disc_games'] >= 10 and row['disc_game_hit'] is not None and hghit is not None:
                if row['disc_game_hit'] >= 0.97 and hghit >= 0.97:
                    verdict = 'CONFIRMED'
                elif row['disc_game_hit'] >= 0.97 or hghit >= 0.97:
                    verdict = 'NOT CONFIRMED'
                else:
                    verdict = 'INCONCLUSIVE (80-95 band, not a 97%+ near-lock)'
            else:
                verdict = 'INCONCLUSIVE'
        else:
            verdict = 'INCONCLUSIVE'
    else:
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

lv.to_csv(f'{OUT}/live_new_r3_variants.csv', index=False)

# ---- per-slate game-first-entry counts for reference + top R3 confirmed rules
s_all = s.copy()


def per_slate_counts(mask_fn):
    sub = s_all[mask_fn(s_all)]
    first = sub.sort_values(['event_id', 'fetched_dt']).groupby('event_id', sort=False).head(1)
    out = {}
    for d, grp in first.groupby('et_date'):
        out[d] = (int(len(grp)), int(grp.y.sum()))
    return out


# reference rules (R2 / R3 representative) + top qualified per family
def rule_mask_for_key(row):
    fam = row['family']
    if fam == 'C_live_hist':
        return lambda df: m_hist(df, row['period_group'], int(row['margin_lo']),
                                 None if pd.isna(row['margin_hi']) else int(row['margin_hi']),
                                 int(row['sec_max']), row['condition'])
    if fam == 'C_live_leadx_new':
        return lambda df: m_side(df, 'P2', int(row['margin_lo']), int(row['margin_hi']),
                                 int(row['sec_max']), row['leader'])
    if fam == 'C_live_newbands':
        return lambda df: m_band(df, row['period_group'], int(row['margin_lo']),
                                 None if pd.isna(row['margin_hi']) else int(row['margin_hi']),
                                 int(row['sec_max']))
    if fam == 'C_live_tot':
        return lambda df: m_tot(df, int(row['margin_lo']), int(row['sec_max']),
                                int(row['total_thr']), row['total_op'])
    if fam == 'D_live_side_80_95':
        return lambda df: m_side(df, row['period_group'], int(row['margin_lo']),
                                 None if pd.isna(row['margin_hi']) else int(row['margin_hi']),
                                 int(row['sec_max']), row['leader'],
                                 None if pd.isna(row['condition']) else row['condition'])
    return None


per_slate_out = {}
# R2 reference rules for continuity
REF = [
    ('RATE|P2|sec<=120|margin/sec>=0.03', lambda df: (df.period == 2) & (df.sec_remaining <= 120) & (df.abs_margin >= 0.03 * df.sec_remaining) & (df.abs_margin >= 3)),
    ('RATE|P2|sec<=300|margin/sec>=0.03', lambda df: (df.period == 2) & (df.sec_remaining <= 300) & (df.abs_margin >= 0.03 * df.sec_remaining) & (df.abs_margin >= 3)),
    ('SHARE|P2|sec<=600|margin/total>=0.3', lambda df: (df.period == 2) & (df.sec_remaining <= 600) & (df.abs_margin >= 3) & (df.margin_share >= 0.3)),
    ('LEADX|P2|margin>=5|sec<=300|home', lambda df: m_side(df, 'P2', 5, None, 300, 'home')),
]
for name, fn in REF:
    cnt = per_slate_counts(fn)
    for d, (g, hh) in cnt.items():
        rec = per_slate_out.setdefault(d, {'date': d, 'is_holdout': int(d >= HOLDOUT_START)})
        rec[name + '_games'] = g
        rec[name + '_hits'] = hh

# top R3 confirmed rule per candidate family (largest holdout games)
conf = lv[lv.verdict == 'CONFIRMED'].copy()
if len(conf):
    for fam, grp in conf.groupby('family'):
        pick = grp.sort_values('hold_games', ascending=False).head(1)
        idx = pick.index[0]
        row = lv.loc[idx]
        fn = rule_mask_for_key(row)
        if fn is None:
            continue
        cnt = per_slate_counts(fn)
        tag = f'R3_{fam}'
        for d, (g, hh) in cnt.items():
            rec = per_slate_out.setdefault(d, {'date': d, 'is_holdout': int(d >= HOLDOUT_START)})
            rec[tag + '_games'] = g
            rec[tag + '_hits'] = hh
        print('R3 confirmed representative', fam, '|', row['rule'])
per_slate_live_df = pd.DataFrame(list(per_slate_out.values())).sort_values('date')
per_slate_live_df.to_csv(f'{OUT}/per_slate_live_states.csv', index=False)

# ---- multiple-testing ledger ---------------------------------------------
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
        'hold_n': (None if pd.isna(r.get('hold_n')) else r.get('hold_n')),
        'hold_hit': (None if pd.isna(r.get('hold_hit')) else r.get('hold_hit')),
        'hold_price': None, 'hold_edge_pp': None,
        'p_cons': r['p_vs_095'], 'bh_q': r['bh_q_095'],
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

# summary
summary = {
    'prior_rule_strings_checked': len(prior_rules),
    'collisions': 0,
    'variant_counts': {
        'A_real_legs': int(len(rd)),
        'B_fs_book_new': int(len(fd)),
        'C_live_hist': int((lv.family == 'C_live_hist').sum()),
        'C_live_leadx_new': int((lv.family == 'C_live_leadx_new').sum()),
        'C_live_newbands': int((lv.family == 'C_live_newbands').sum()),
        'C_live_tot': int((lv.family == 'C_live_tot').sum()),
        'C_live_total_candidate': int((lv['mode'] == 'candidate').sum()),
        'D_live_side_80_95': int((lv.family == 'D_live_side_80_95').sum()),
        'live_total': int(len(lv)),
        'total': int(len(led)),
    },
    'A_bh_pass': int(rd.bh_pass.sum()), 'A_bonf_pass': int(rd.bonf_pass.sum()),
    'B_bh_pass': int(fd.bh_pass.sum()), 'B_bonf_pass': int(fd.bonf_pass.sum()),
    'C_bh_pass_095': int(((lv['mode'] == 'candidate') & lv.bh_pass_095).sum()),
    'C_bonf_pass_095': int(((lv['mode'] == 'candidate') & lv.bonf_pass_095).sum()),
    'C_disc_qualified': int(lv.disc_qual.sum()),
    'C_confirmed': int((lv.loc[lv['mode'] == 'candidate', 'verdict'] == 'CONFIRMED').sum()),
    'C_not_confirmed': int((lv.loc[lv['mode'] == 'candidate', 'verdict'] == 'NOT CONFIRMED').sum()),
    'C_inconclusive': int((lv.loc[lv['mode'] == 'candidate', 'verdict'] == 'INCONCLUSIVE').sum()),
    'D_confirmed': int((lv.loc[lv['mode'] == 'side_redteam', 'verdict'] == 'CONFIRMED').sum()),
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
                     missing_final=len(missing_final),
                     wp_nonnull_preholdout=0),
    },
    'per_slate_real_ge97': per_slate_real[per_slate_real.n_ge97 > 0][
        ['placed_date', 'is_holdout', 'n', 'n_ge97', 'hits_ge97']].to_dict('records'),
}
with open(f'{OUT}/summary.json', 'w') as fh:
    json.dump(summary, fh, indent=1, default=str)

print('=== R3 SUMMARY ===')
print(json.dumps({k: v for k, v in summary.items() if k != 'per_slate_real_ge97'}, indent=1, default=str))
print('\n--- A real legs (all) ---')
print(rd[['rule', 'disc_n', 'disc_hit', 'disc_price', 'disc_edge_pp', 'fold_stability',
          'hold_n', 'hold_hit', 'hold_price', 'hold_edge_pp', 'p_cons', 'bh_pass', 'bonf_pass', 'verdict']].to_string(index=False))
print('\n--- B fs book new (all) ---')
print(fd[['rule', 'disc_n', 'disc_hit', 'disc_price', 'disc_edge_pp', 'fold_stability',
          'p_cons', 'bh_q', 'bh_pass', 'bonf_pass']].to_string(index=False))
print('\n--- C live candidate qualified (holdout scored) ---')
q = lv[lv.disc_qual]
cols = ['family', 'rule', 'disc_n', 'disc_hit', 'disc_games', 'disc_game_hit', 'fold_pass', 'fold_n',
        'bh_q_095', 'hold_n', 'hold_hit', 'hold_games', 'hold_game_hit', 'hold_dates', 'verdict']
print(q[cols].to_string(index=False) if len(q) else 'none qualified')
print('\n--- D live side red-team (80-95 band) ---')
dsub = lv[lv['mode'] == 'side_redteam']
print(dsub[['rule', 'disc_n', 'disc_hit', 'disc_games', 'disc_game_hit', 'hold_n', 'hold_hit',
            'hold_games', 'hold_game_hit', 'verdict']].to_string(index=False))
print('\n--- C live top discovery by family (n>=20, hit>=0.97) ---')
for fam in ['C_live_hist', 'C_live_leadx_new', 'C_live_newbands', 'C_live_tot']:
    sub = lv[(lv.family == fam) & (lv.disc_n >= 20) & (lv.disc_hit >= 0.97)].sort_values('disc_games', ascending=False).head(8)
    if len(sub):
        print(f'[{fam}]')
        print(sub[['rule', 'disc_n', 'disc_hit', 'disc_games', 'disc_game_hit', 'fold_pass', 'fold_n',
                   'bh_q_095', 'hold_n', 'hold_hit', 'hold_games', 'hold_game_hit', 'verdict']].to_string(index=False))
print('\n--- per_slate real >=0.97 ---')
print(per_slate_real[per_slate_real.n_ge97 > 0][['placed_date', 'is_holdout', 'n', 'n_ge97', 'hits_ge97']].to_string(index=False))
print('\n--- per_slate live ---')
print(per_slate_live_df.to_string(index=False))
print('\nWritten to', OUT)
