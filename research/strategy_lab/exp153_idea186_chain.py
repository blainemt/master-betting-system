#!/usr/bin/env python3
"""Exp 153 part D = IDEA-186 same-night rolled chain feasibility + IDEA-207 settlement lag. PAPER / OFFLINE (caches only).
 * Slates: ESPN scoreboards in exp37_cache (NBA/NHL/NFL), PT date of start; last 14 slates available = Nov 17-30 (Dec 1-2 not cached;
   CBB not included -> undercounts windows on CBB-heavy nights).
 * Stages (greedy): stage 1 = games starting within 30 min of the first start; next stage = games starting within 30 min of the first start
   >= (latest start of previous stage + G). G = 2.5 / 3.0 / 3.5 h (game length + settlement). Count slates with >=2 and >=3 stages
   (any stage size, and stages with >=2 games).
 * Lag: legs in exp147 book (NBA/NHL/NFL) matched to ESPN start: leg settlement_ts - start (h) by sport; winning combos: combo
   settlement_ts - max(leg settlement_ts) (min)."""
import os, json, glob, math, collections, datetime as dt
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); C37 = os.path.join(H, 'exp37_cache')
C = '/workspace/exp130_win_autopsy/cache'; S2 = '/workspace/scratch/market_scout_2026-12-01/sweep2_cache'
def J(p): return json.load(open(p))
def mk(t):
    for fp in (os.path.join(S2, 'combo_' + t + '.json'), os.path.join(S2, 'leg_' + t + '.json'), os.path.join(C, 'mkt_' + t + '.json')):
        if os.path.exists(fp):
            d = J(fp)
            if d and 'market' in d: return d['market']
    return None
def iso(s): return dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
games = collections.defaultdict(list); allg = []
for f in glob.glob(os.path.join(C37, 'espn_*_*.json')):
    lg = os.path.basename(f).split('_')[1]
    for g in J(f):
        S = iso(g['date']); pt = (S - dt.timedelta(hours=8)); allg.append((lg, g, S))
        games[pt.date().isoformat()].append((S, lg, g['away'] + g['home']))
slates = sorted(d for d in games if '2026-11-17' <= d <= '2026-11-30')
def stages(gs, G, mingames=1):
    gs = sorted(set(gs)); out = []; t0 = None; i = 0
    starts = [s for s, _, _ in gs]
    cur = starts[0]
    while True:
        grp = [s for s in starts if cur <= s <= cur + dt.timedelta(minutes=30)]
        if len(grp) >= mingames: out.append((cur, len(grp)))
        nxt = [s for s in starts if s >= max(grp) + dt.timedelta(hours=G)]
        if not nxt: break
        cur = nxt[0]
    return out
res = {}
for G in (2.5, 3.0, 3.5):
    for mg in (1, 2):
        cnt = [len(stages(games[d], G, mg)) for d in slates]
        res[f'G{G}_min{mg}games'] = dict(slates=len(slates), ge2=sum(c >= 2 for c in cnt), ge3=sum(c >= 3 for c in cnt), per_slate=dict(zip(slates, cnt)))
OUT = dict(slates=slates, stages=res, n_games_per_slate={d: len(games[d]) for d in slates})
# lag
D = json.load(open(os.path.join(H, 'exp147_ticket_legs.json')))
MAP = {'GS': 'GSW', 'NO': 'NOP', 'SA': 'SAS', 'NY': 'NYK', 'UTAH': 'UTA', 'WSH': 'WAS', 'LA': 'LAK', 'NJ': 'NJD', 'SJ': 'SJS', 'TB': 'TBL'}
idx = collections.defaultdict(list)
for lg, g, S in allg:
    for a in {g['away'], MAP.get(g['away'], g['away'])}:
        for h in {g['home'], MAP.get(g['home'], g['home'])}: idx[(lg, a + h)].append(S)
MON = dict(JAN=1, FEB=2, MAR=3, APR=4, MAY=5, JUN=6, JUL=7, AUG=8, SEP=9, OCT=10, NOV=11, DEC=12)
lags = collections.defaultdict(list); seen = set(); combo_lag = []
for t in D:
    lst = []
    for L in t['legs']:
        s = L['leg'].split('-'); ser = s[0]; lg = 'NBA' if ser.startswith('KXNBA') else 'NHL' if ser.startswith('KXNHL') else 'NFL' if ser.startswith('KXNFL') else None
        m = mk(L['leg']) or {}; st = m.get('settlement_ts')
        if st: lst.append(iso(st))
        if not lg or len(s) < 2 or L['leg'] in seen or not st: continue
        seen.add(L['leg']); seg = s[1]
        try: d0 = dt.date(2000 + int(seg[:2]), MON[seg[2:5]], int(seg[5:7]))
        except Exception: continue
        cands = [S for S in idx.get((lg, seg[7:]), []) if abs(((S - dt.timedelta(hours=8)).date() - d0).days) <= 1]
        if not cands: continue
        lags[lg].append((iso(st) - min(cands, key=lambda S: abs(((S - dt.timedelta(hours=8)).date() - d0).days))).total_seconds() / 3600)
    cm = mk(t['ticker']) or {}
    if t['won'] and cm.get('settlement_ts') and lst and len(lst) == len(t['legs']):
        combo_lag.append(round((iso(cm['settlement_ts']) - max(lst)).total_seconds() / 60, 1))
OUT['leg_settle_minus_start_h'] = {lg: dict(n=len(v), median=round(float(np.median(v)), 2), p10=round(float(np.percentile(v, 10)), 2), p90=round(float(np.percentile(v, 90)), 2))
                                   for lg, v in lags.items() if len(v) >= 10}
OUT['winning_combo_settle_after_last_leg_min'] = combo_lag
json.dump(OUT, open(os.path.join(H, 'exp153_idea186_results.json'), 'w'), indent=1, default=str)
print(json.dumps({k: v for k, v in OUT.items() if k != 'stages'}, indent=0, default=str)[:2500])
for k, v in res.items(): print(k, v['ge2'], v['ge3'], v['per_slate'])
