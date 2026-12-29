#!/usr/bin/env python3
"""Sweep 18 / H21 OOS forward scorer (Dec 9-22, 2026 PT).
Prereg: research/market_scout/prereg_2026-12-09_sweep18_H21_ncaab_book_gap.md.
Read-only inputs + public Kalshi GET /trade-api/v2/markets. No orders."""
import sys, json, math, random, os, time, collections, urllib.request, urllib.error
import datetime as dt
from zoneinfo import ZoneInfo

ROOT = '/workspace/master-betting'
OUT = ROOT + '/research/market_scout'
sys.path[:0] = [ROOT + '/research/cbb', ROOT]

import pandas as pd
import numpy as np
from scipy.optimize import brentq
from model import gt_probability
import score_kalshi as SK

D0, D1 = (sys.argv[1], sys.argv[2]) if len(sys.argv) > 2 else ('2026-12-09', '2026-12-22')
HALF_SPLIT = '2026-12-15'  # Dec 9-15 = A (7 days), Dec 16-22 = B (7 days)
PT = ZoneInfo('America/Los_Angeles')

# --- 1. Sigmas from 2025+2026 seasons, DK close vs finals (no Kalshi involved)
cab = pd.read_parquet(ROOT + '/data/cbb/closing_all_books.parquet')
dk = cab[cab.book == 'DraftKings'].drop_duplicates('game_id', keep='last')
g = pd.read_parquet(ROOT + '/data/cbb/games.parquet')
h = g[g.season.isin([2025, 2026]) & g.final].merge(dk, on='game_id', suffixes=('', '_b'))
sig_t = float(((h.home_score + h.away_score) - h.total).dropna().std())
sig_m = float(((h.home_score - h.away_score) + h.home_spread).dropna().std())
nsig = len(h)

# --- 2. Last pre-tip snapshot per (ticker, side) for NCAAB spread/total, tips D0..D1 PT
def P(s):
    return dt.datetime.fromisoformat(s.replace('Z', '+00:00'))

last = {}
with open(ROOT + '/research/forward_tracker/log.jsonl', errors='replace') as f:
    for l in f:
        if '"ncaab"' not in l:
            continue
        try:
            r = json.loads(l)
        except Exception:
            continue
        if (r.get('sport') or '').lower() != 'ncaab' or r.get('market') not in ('spread', 'total'):
            continue
        try:
            tip = P(r['tip'])
            la = P(r['logged_at'])
            a = float(r['ask'])
        except Exception:
            continue
        sd = tip.astimezone(PT).strftime('%Y-%m-%d')
        if not (D0 <= sd <= D1) or la >= tip or not (0 < a < 1):
            continue
        k = (r['ticker'], (r.get('side') or '').lower())
        if k not in last or la > last[k][0]:
            last[k] = (la, a, r['market'], sd)

# --- 3. Load cached settlements & fetch market metadata from public Kalshi API
res = {}
for fn in (ROOT + '/research/forward_tracker/results.jsonl', OUT + '/sweep17_settlements.jsonl'):
    if os.path.exists(fn):
        with open(fn, errors='replace') as f:
            for l in f:
                try:
                    x = json.loads(l)
                    if x.get('result') in ('yes', 'no', 'scalar'):
                        res[x['ticker']] = x['result']
                except Exception:
                    pass

meta_cache_path = OUT + f'/sweep18_H21_meta_{D0}_{D1}.json'
meta = {}
if os.path.exists(meta_cache_path):
    try:
        meta = json.load(open(meta_cache_path))
    except Exception:
        meta = {}

tick = sorted({t for t, _ in last})
need_meta = [t for t in tick if t not in meta]
KEEP_KEYS = ('ticker', 'event_ticker', 'title', 'subtitle', 'yes_sub_title', 'no_sub_title',
             'floor_strike', 'cap_strike', 'strike_type', 'rules_primary', 'result', 'status')
fetch_errs = 0
for i in range(0, len(need_meta), 100):
    batch = need_meta[i:i+100]
    u = 'https://api.elections.kalshi.com/trade-api/v2/markets?limit=1000&tickers=' + ','.join(batch)
    req = urllib.request.Request(u, headers={'User-Agent': 'mb-scout-h21-oos'})
    js = None
    for att in range(6):
        try:
            if i > 0 or att > 0:
                time.sleep(0.25 * (2 ** min(att, 4)))
            js = json.load(urllib.request.urlopen(req, timeout=30))
            break
        except urllib.error.HTTPError as e:
            if e.code == 429 and att < 5:
                time.sleep(1.5 * (2 ** att))
                continue
            fetch_errs += 1
            print(f'HTTP {e.code} on batch {i}', file=sys.stderr)
            break
        except Exception as e:
            fetch_errs += 1
            print(f'Err {e} on batch {i}', file=sys.stderr)
            break
    if not js:
        continue
    for m in js.get('markets', []):
        meta[m['ticker']] = {k: m.get(k) for k in KEEP_KEYS if k in m}
        if res.get(m['ticker']) not in ('yes', 'no') and m.get('result') in ('yes', 'no', 'scalar'):
            res[m['ticker']] = m.get('result')

if need_meta:
    json.dump(meta, open(meta_cache_path, 'w'))

for t, m in meta.items():
    if res.get(t) not in ('yes', 'no') and m.get('result') in ('yes', 'no', 'scalar'):
        res[t] = m.get('result')

# --- 4. Per-event game rows with devigged DK closing lines
g27 = g[g.season == 2027].merge(
    dk[['game_id', 'home_spread', 'home_spread_odds', 'away_spread_odds', 'total', 'over_odds', 'under_odds']],
    on='game_id', how='left'
)

def imp(o):
    return 100.0 / (o + 100.0) if o > 0 else -o / (-o + 100.0)

byev = collections.defaultdict(list)
for t in tick:
    if t in meta:
        byev[meta[t]['event_ticker']].append(meta[t])

gamerow = {}
drop = collections.Counter()
for ev, ms in byev.items():
    try:
        gm = SK.resolve_game(ev, ms, g27)
    except Exception:
        drop['unmapped_event'] += 1
        continue
    if (pd.isna(gm.total) or pd.isna(gm.home_spread) or pd.isna(gm.over_odds)
            or pd.isna(gm.under_odds) or pd.isna(gm.home_spread_odds) or pd.isna(gm.away_spread_odds)):
        drop['no_dk_line'] += 1
        continue
    po = imp(gm.over_odds) / (imp(gm.over_odds) + imp(gm.under_odds))
    ph = imp(gm.home_spread_odds) / (imp(gm.home_spread_odds) + imp(gm.away_spread_odds))
    mt = brentq(lambda m: gt_probability(m, sig_t, gm.total) - po, 0, 400)
    mm = brentq(lambda m: gt_probability(m, sig_m, -gm.home_spread, True) - ph, -150, 150)
    gm = gm.copy()
    gm['mean_total'] = mt
    gm['sd_total'] = sig_t
    gm['mean_margin'] = mm
    gm['sd_margin'] = sig_m
    gamerow[ev] = gm

fee = lambda p: math.ceil(0.07 * p * (1 - p) * 10000 - 1e-9) / 10000

rows = []
for (t, s), (la, a, mk, sd) in last.items():
    m = meta.get(t)
    if not m:
        drop['no_meta'] += 1
        continue
    gm = gamerow.get(m['event_ticker'])
    if gm is None:
        drop['leg_no_game'] += 1
        continue
    r_val = res.get(t)
    if r_val not in ('yes', 'no'):
        drop['unsettled_' + str(r_val)] += 1
        continue
    try:
        py, _ = SK.contract_probability(m, gm)
    except Exception:
        drop['unparsed'] += 1
        continue
    pb = py if s == 'yes' else 1.0 - py
    win = 1.0 if r_val == s else 0.0
    rows.append(dict(
        g=m['event_ticker'].split('-')[1],
        sd=sd,
        mk=mk,
        side=s,
        ask=a,
        pb=float(pb),
        gap=float(pb) - a - fee(a),
        win=win,
        pnl=win - a - fee(a),
        cost=a + fee(a),
        half='A' if sd <= HALF_SPLIT else 'B'
    ))

def boot(rs, fn):
    G = collections.defaultdict(list)
    for r in rs:
        G[r['g']].append(r)
    ks = sorted(G.keys())
    rnd = random.Random(20261209)
    bs = []
    for _ in range(2000):
        smp = [r for k in (rnd.choice(ks) for _ in ks) for r in G[k]]
        bs.append(fn(smp))
    bs.sort()
    return [round(bs[49], 4), round(bs[1949], 4)], len(G)

roi = lambda rs: sum(r['pnl'] for r in rs) / sum(r['cost'] for r in rs)

def stat(rs):
    if len(rs) < 5:
        return {'n': len(rs), 'games': len({r['g'] for r in rs})}
    ci, ng = boot(rs, roi)
    o = dict(
        n=len(rs),
        games=ng,
        hit=round(float(np.mean([r['win'] for r in rs])), 4),
        ask=round(float(np.mean([r['ask'] for r in rs])), 4),
        pbook=round(float(np.mean([r['pb'] for r in rs])), 4),
        roi=round(roi(rs), 4),
        ci=ci,
    )
    for hh in 'AB':
        x = [r for r in rs if r['half'] == hh]
        if x:
            o['n_half_' + hh] = len(x)
            o['games_half_' + hh] = len({r['g'] for r in x})
            o['roi_half_' + hh] = round(roi(x), 4)
    return o

bri = lambda rs: float(np.mean([(r['pb'] - r['win']) ** 2 - (r['ask'] - r['win']) ** 2 for r in rs]))

B = [(0.5, 0.75), (0.75, 0.9), (0.9, 0.95), (0.95, 0.995)]
out = dict(
    window=[D0, D1],
    half_split=HALF_SPLIT,
    sigma_total=round(sig_t, 3),
    sigma_margin=round(sig_m, 3),
    sigma_games=nsig,
    legs=len(last),
    scored=len(rows),
    scored_games=len({r['g'] for r in rows}),
    fetch_errs=fetch_errs,
    dropped=dict(drop),
    pooled=stat(rows),
    H21a_gap_ge_003=stat([r for r in rows if r['gap'] >= 0.03]),
    desc_gap_mid=stat([r for r in rows if -0.03 < r['gap'] < 0.03]),
    desc_gap_le_m003=stat([r for r in rows if r['gap'] <= -0.03]),
    desc_gap_le_m003_by_mk_side={
        f'{mk}|{s}': stat([r for r in rows if r['gap'] <= -0.03 and r['mk'] == mk and r['side'] == s])
        for mk in ('spread', 'total') for s in ('yes', 'no')
    },
    desc_gap_gt_m003=stat([r for r in rows if r['gap'] > -0.03]),
    H21b_brier_book_minus_ask={
        'mean': round(bri(rows), 5),
        'ci': [round(x, 5) for x in boot(rows, bri)[0]],
        'brier_book': round(float(np.mean([(r['pb'] - r['win']) ** 2 for r in rows])), 5),
        'brier_ask': round(float(np.mean([(r['ask'] - r['win']) ** 2 for r in rows])), 5),
    },
    H21c={},
    by_day={
        d: len([r for r in rows if r['sd'] == d])
        for d in sorted({r['sd'] for r in rows})
    },
)

for mk in ('spread', 'total'):
    for s in ('yes', 'no'):
        for lo, hi in B:
            x = [r for r in rows if r['mk'] == mk and r['side'] == s and lo <= r['ask'] < hi]
            if len(x) >= 20:
                out['H21c'][f'{mk}|{s}|{lo}-{hi}'] = dict(
                    n=len(x),
                    games=len({r['g'] for r in x}),
                    ask_minus_pbook=round(float(np.mean([r['ask'] - r['pb'] for r in x])), 4),
                    hit=round(float(np.mean([r['win'] for r in x])), 4),
                    ask=round(float(np.mean([r['ask'] for r in x])), 4),
                    pbook=round(float(np.mean([r['pb'] for r in x])), 4),
                    roi=round(roi(x), 4),
                )

out_path = OUT + f'/sweep18_H21_results_{D0}_{D1}.json'
json.dump(out, open(out_path, 'w'), indent=1)
print(json.dumps(out, indent=1))
