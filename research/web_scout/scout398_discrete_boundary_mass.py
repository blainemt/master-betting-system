#!/usr/bin/env python3
"""Scout #398: discrete-boundary P(X = N) pricing on Kalshi.
Part A: NFL KXNFLSPREAD implied key-number masses P(margin = k), k in 1,2,3,4,5,6,7,10,14,
        from adjacent rungs (and ML for k=1), vs nflverse REG 1999-2025 empirical masses
        conditioned on the closing home spread (within 1.0 of a fitted S*, and of the book line).
Part B: NHL KXNHLGAME / KXNHLSPREAD implied P(team wins by exactly 1) and P(exactly 2),
        and KXNHLTOTAL implied P(total = N), vs on-disk NHL results 2023-24..2025-26
        (data/projection_cache/nhl_situ/team_games.pkl; games_analysis.pkl for 2023-24 closes).
Reads the saved snapshot research/web_scout/scout398_kalshi_snapshot.json (public API GETs, read-only).
Exploratory, not preregistered."""
import json, csv, re, collections, math
import numpy as np
import pandas as pd

ROOT = '/workspace/master-betting/'
d = json.load(open(ROOT + 'research/web_scout/scout398_kalshi_snapshot.json'))
def mid(b, a): return (float(b) + float(a)) / 2
def fee(p): return 0.07 * p * (1 - p)

print('scout398 discrete-boundary P(X = N) pricing')
print('Kalshi snapshot fetched (UTC):', d['fetched_utc'])
for s in ['KXNFLSPREAD', 'KXNFLGAME', 'KXNHLSPREAD', 'KXNHLGAME', 'KXNHLTOTAL']:
    se = d[s]['series']
    print(' series', s, 'events', len(d[s]['events']), 'fee_type', se.get('fee_type') if isinstance(se, dict) else se)

# ---------------- Part A: NFL ----------------
print()
print('=== Part A: NFL KXNFLSPREAD key-number masses ===')
rows = list(csv.DictReader(open(ROOT + 'data/raw/nfl_games.csv')))
hist = np.array([(int(r['season']), float(r['spread_line']), int(float(r['result'])))
                 for r in rows if r['game_type'] == 'REG' and r['result'] != '' and r['spread_line'] != ''])
print('nflverse REG games with result and close spread:', len(hist), '(1999-2025 used as reference;',
      int((hist[:, 0] == 2026).sum()), 'from 2026 season excluded from reference)')
book = {}
for r in rows:
    if r['season'] == '2026' and r['gameday'] >= '2026-12-24' and r['spread_line']:
        book[(r['away_team'], r['home_team'])] = float(r['spread_line'])
alias = {'LA': 'LAR', 'JAX': 'JAC'}  # nflverse -> Kalshi codes

def ladders(ev):
    teams = collections.defaultdict(dict)
    for m in d['KXNFLSPREAD']['markets'][ev]:
        team = re.match(r'([A-Z]+)', m['ticker'].split('-')[-1]).group(1)
        teams[team][float(m['floor_strike'])] = (float(m['yes_bid_dollars']), float(m['yes_ask_dollars']))
    g = ev.replace('KXNFLSPREAD', 'KXNFLGAME')
    ml = {m['ticker'].split('-')[-1]: (float(m['yes_bid_dollars']), float(m['yes_ask_dollars']))
          for m in d['KXNFLGAME']['markets'].get(g, [])}
    return teams, ml

KS = [1, 2, 3, 4, 5, 6, 7, 10, 14]  # k=1 uses the ML mid as P(margin > 0), ignoring ties
recs = []
print('event | book home spread | fitted S* | ref n | rmse of fit')
for ev in sorted(d['KXNFLSPREAD']['markets']):
    teams, ml = ladders(ev)
    tag = ev.split('-')[1][7:]
    cands = [k for k in book if ''.join(alias.get(t, t) for t in k) == tag or ''.join(k) == tag]
    if not cands:
        print('nomatch', ev); continue
    away, home = cands[0]
    A, H = alias.get(away, away), alias.get(home, home)
    S, BA = {}, {}
    for t, (lo, hi) in teams[H].items():
        S[t] = mid(lo, hi); BA[t] = (float(lo), float(hi))
    for t, (lo, hi) in teams[A].items():
        S[-t] = 1 - mid(lo, hi); BA[-t] = (1 - float(hi), 1 - float(lo))
    S[0.0] = mid(*ml[H]); BA[0.0] = (float(ml[H][0]), float(ml[H][1]))
    xs = sorted(x for x in S if 0.05 <= S[x] <= 0.95)
    best = None
    for s in np.arange(-16, 16.01, 0.25):
        sub = hist[(hist[:, 0] <= 2025) & (np.abs(hist[:, 1] - s) <= 1.0)]
        if len(sub) < 60: continue
        sse = sum((S[x] - np.mean(sub[:, 2] > x)) ** 2 for x in xs)
        if best is None or sse < best[0]: best = (sse, s, len(sub))
    sse, sstar, n = best
    bs = book[(away, home)]
    print(f"{ev} | {bs:+.1f} | {sstar:+.2f} | {n} | {(sse/len(xs))**0.5:.3f}")
    refs = {
        'S*': hist[(hist[:, 0] <= 2025) & (np.abs(hist[:, 1] - sstar) <= 1.0)],
        'book': hist[(hist[:, 0] <= 2025) & (np.abs(hist[:, 1] - bs) <= 1.0)],
        'S*2016-25': hist[(hist[:, 0] >= 2016) & (hist[:, 0] <= 2025) & (np.abs(hist[:, 1] - sstar) <= 1.0)],
    }
    for side, sgn in (('home', 1), ('away', -1)):
        for k in KS:
            lo, hi = sorted([sgn * (k - 0.5), sgn * (k + 0.5)])
            if k == 1:
                lo, hi = sorted([0.0, sgn * 1.5])
            if lo in S and hi in S:
                pk = S[lo] - S[hi]
                band = (0.35 <= S[lo] <= 0.65) or (0.35 <= S[hi] <= 0.65)
                # executable cost of buying the exact-margin outcome: buy >lo at ask, sell >hi at bid
                buy_cost = BA[lo][1] - BA[hi][0]
                buy_cost_fee = buy_cost + fee(BA[lo][1]) + fee(BA[hi][0])
                rec = {'ev': ev, 'today': 'DEC24' in ev, 'side': side, 'k': k, 'pk': pk, 'band': band,
                       'buy_cost': buy_cost, 'buy_cost_fee': buy_cost_fee, 'lo': S[lo], 'hi': S[hi]}
                for rn, sub in refs.items():
                    rec[rn] = float(np.mean(sub[:, 2] == sgn * k))
                recs.append(rec)

def summarize(sel, label):
    print('--', label, '--')
    for k in KS:
        v = [r for r in sel if r['k'] == k]
        if not v: continue
        out = f"k={k:2d} n={len(v):2d} games={len(set(r['ev'] for r in v)):2d} kalshi={np.mean([r['pk'] for r in v]):.4f}"
        for rn in ['S*', 'book', 'S*2016-25']:
            dif = np.array([r['pk'] - r[rn] for r in v])
            # game-clustered se
            by = collections.defaultdict(list)
            for r, x in zip(v, dif): by[r['ev']].append(x)
            gm = np.array([np.mean(x) for x in by.values()])
            se = gm.std(ddof=1) / len(gm) ** 0.5 if len(gm) > 1 else float('nan')
            out += f" | emp({rn})={np.mean([r[rn] for r in v]):.4f} diff={dif.mean():+.4f} cse={se:.4f}"
        print(out)

fut = [r for r in recs if not r['today']]
summarize(fut, 'NFL Dec 25-28 events, all exact-margin cells')
summarize([r for r in fut if r['band']], 'NFL Dec 25-28 events, cells with a bordering rung mid in 35-65c')
summarize([r for r in recs if r['today']], 'NFL Dec 24 HOU@PHI (same day, listed separately), all cells')

print('-- executable buy cost of exact-margin outcomes, Dec 25-28, band cells --')
for k in [3, 6, 7, 10]:
    v = [r for r in fut if r['k'] == k and r['band']]
    if not v: continue
    print(f"k={k} n={len(v)} mean mid mass={np.mean([r['pk'] for r in v]):.4f} mean buy cost at quotes={np.mean([r['buy_cost'] for r in v]):.4f} "
          f"with taker fees={np.mean([r['buy_cost_fee'] for r in v]):.4f} emp(S*)={np.mean([r['S*'] for r in v]):.4f} "
          f"emp - buycost - fees={np.mean([r['S*'] - r['buy_cost_fee'] for r in v]):+.4f}")

print('-- key-number contrast: P(=3) - mean(P(=2),P(=4)); P(=7) - mean(P(=6),P(=10))? use neighbours --')
for key, nb in [(3, (2, 4)), (7, (6,)), (6, (5,))]:
    ck, ce = [], []
    for ev in sorted(set(r['ev'] for r in fut)):
        for side in ('home', 'away'):
            a = [r for r in fut if r['ev'] == ev and r['side'] == side and r['k'] == key]
            b = [r for r in fut if r['ev'] == ev and r['side'] == side and r['k'] in nb]
            if a and len(b) == len(nb):
                ck.append(a[0]['pk'] - np.mean([x['pk'] for x in b]))
                ce.append(a[0]['S*'] - np.mean([x['S*'] for x in b]))
    print(f"P(={key}) - mean neighbours {nb}: n={len(ck)} kalshi={np.mean(ck):.4f} emp(S*)={np.mean(ce):.4f} diff={np.mean(np.array(ck)-np.array(ce)):+.4f}")

# ---------------- Part B: NHL ----------------
print()
print('=== Part B: NHL exact-margin and exact-total masses ===')
tg = pd.read_pickle(ROOT + 'data/projection_cache/nhl_situ/team_games.pkl')
tg = tg.copy(); tg['m'] = tg.gf - tg.ga; tg['tot'] = tg.gf + tg.ga
print('team_games rows', len(tg), 'games', tg.gid.nunique(), 'by season games', tg.groupby('season').gid.nunique().to_dict(),
      'date range', tg.date.min(), tg.date.max())
ref = tg[tg.season <= 2025]
print('reference team-rows (2023-24..2025-26):', len(ref))
for s, x in tg.groupby('season'):
    print(f" season {s}: P(team wins by exactly 1)={(x.m == 1).mean():.4f} P(exactly 2)={(x.m == 2).mean():.4f} P(exactly 3)={(x.m == 3).mean():.4f}")
hg = tg[tg.home == True]
for s, x in hg.groupby('season'):
    print(f" season {s}: total dist " + ' '.join(f"P(T={k})={(x.tot == k).mean():.4f}" for k in range(3, 10)))
print(f" OT/SO games share {(hg.ot).mean():.4f}; P(T=6 | OT/SO)={(hg[hg.ot].tot == 6).mean():.4f}; P(T=6 | no OT)={(hg[~hg.ot].tot == 6).mean():.4f}")

g = pd.read_pickle(ROOT + 'data/projection_cache/nhl_situ/games_analysis.pkl').dropna(subset=['close_p_ml'])
print('games_analysis 2023-24 games with closing home ML:', len(g))
bands = [(0, 0.35), (0.35, 0.45), (0.45, 0.55), (0.55, 0.65), (0.65, 1.01)]
hist_band = {}
for lo, hi in bands:
    x = g[(g.close_p_ml >= lo) & (g.close_p_ml < hi)]
    m = x.margin
    hist_band[(lo, hi)] = x
    print(f" home close ML {lo:.2f}-{hi:.2f}: n={len(x)} " + ' '.join(f"P(home m={k})={(m == k).mean():.4f}" for k in [1, 2]) +
          ' ' + ' '.join(f"P(home m={k})={(m == k).mean():.4f}" for k in [-1, -2]))

# map each Kalshi team to a band by its own ML mid; history per team-side
def hist_team_rates(lo, hi):
    # team-side rows: home rows in band; away rows where away ML = 1 - home ML in band
    hs = g[(g.close_p_ml >= lo) & (g.close_p_ml < hi)]
    as_ = g[((1 - g.close_p_ml) >= lo) & ((1 - g.close_p_ml) < hi)]
    q1 = list((hs.margin == 1)) + list((as_.margin == -1))
    q2 = list((hs.margin == 2)) + list((as_.margin == -2))
    return len(q1), float(np.mean(q1)), float(np.mean(q2))

print('-- Kalshi NHL Dec 26 implied exact-margin masses (mid) --')
krows = []
for ev in sorted(d['KXNHLSPREAD']['markets']):
    tag = ev.split('-')[1]
    sp = {m['ticker'].split('-')[-1]: (float(m['yes_bid_dollars']), float(m['yes_ask_dollars'])) for m in d['KXNHLSPREAD']['markets'][ev]}
    ml = {m['ticker'].split('-')[-1]: (float(m['yes_bid_dollars']), float(m['yes_ask_dollars'])) for m in d['KXNHLGAME']['markets']['KXNHLGAME-' + tag]}
    parts = []
    for t, (b, a) in sorted(ml.items()):
        p = mid(b, a)
        w15 = mid(*sp[t + '2']); w25 = mid(*sp[t + '3'])
        q1 = p - w15; q2 = w15 - w25
        # executable: buy ML at ask, sell >1.5 at its bid
        c1 = float(a) - sp[t + '2'][0]
        c1f = c1 + fee(float(a)) + fee(sp[t + '2'][0])
        c2 = sp[t + '2'][1] - sp[t + '3'][0]
        c2f = c2 + fee(sp[t + '2'][1]) + fee(sp[t + '3'][0])
        band = next((bd for bd in bands if bd[0] <= p < bd[1]), bands[-1])
        n_, h1, h2 = hist_team_rates(*band)
        krows.append({'tag': tag, 'team': t, 'p': p, 'q1': q1, 'q2': q2, 'c1': c1, 'c1f': c1f, 'c2': c2, 'c2f': c2f,
                      'band': band, 'h1': h1, 'h2': h2, 'in3565': 0.35 <= p <= 0.65})
        parts.append(f"{t} ml {p:.3f} q1 {q1:.3f} q2 {q2:.3f} hist23-24 q1 {h1:.3f} q2 {h2:.3f}")
    print(tag, ' | '.join(parts))

def ksum(sel, label):
    print('--', label, f'n={len(sel)} team-sides, games={len(set(r["tag"] for r in sel))} --')
    for q, h, c, cf in [('q1', 'h1', 'c1', 'c1f'), ('q2', 'h2', 'c2', 'c2f')]:
        kv = np.array([r[q] for r in sel]); hv = np.array([r[h] for r in sel])
        by = collections.defaultdict(list)
        for r in sel: by[r['tag']].append(r[q] - r[h])
        gm = np.array([np.mean(x) for x in by.values()])
        se = gm.std(ddof=1) / len(gm) ** 0.5
        print(f" {q}: kalshi mid {kv.mean():.4f} | hist 2023-24 same ML band {hv.mean():.4f} | diff {np.mean(kv-hv):+.4f} cse {se:.4f} | "
              f"buy at quotes {np.mean([r[c] for r in sel]):.4f} with taker fees {np.mean([r[cf] for r in sel]):.4f}")
ksum(krows, 'NHL all team-sides')
ksum([r for r in krows if r['in3565']], 'NHL team ML mid 35-65c')
pooled1 = float((ref.m == 1).mean()); pooled2 = float((ref.m == 2).mean())
print(f" pooled reference 2023-24..2025-26 per team-side: P(exactly 1)={pooled1:.4f} P(exactly 2)={pooled2:.4f}; "
      f"Kalshi all-sides mean q1={np.mean([r['q1'] for r in krows]):.4f} q2={np.mean([r['q2'] for r in krows]):.4f}")
for s, x in tg.groupby('season'):
    print(f"  season {s} per team-side P(exactly 1)={(x.m == 1).mean():.4f} P(exactly 2)={(x.m == 2).mean():.4f}")

print('-- Kalshi KXNHLTOTAL Dec 26 implied P(total = N) (mid) vs history --')
trows = collections.defaultdict(list)
for ev in sorted(d['KXNHLTOTAL']['markets']):
    o = {}; spread = {}
    for m in d['KXNHLTOTAL']['markets'][ev]:
        N = int(round(float(m['floor_strike']) + 0.5))  # over (N-0.5) -> resolves on total >= N
        o[N] = mid(float(m['yes_bid_dollars']), float(m['yes_ask_dollars']))
        spread[N] = float(m['yes_ask_dollars']) - float(m['yes_bid_dollars'])
    line = []
    for N in range(3, 10):
        if N in o and N + 1 in o:
            pN = o[N] - o[N + 1]
            trows[N].append(pN)
            line.append(f"P(T={N})={pN:.3f}")
    print(ev.split('-')[1], ' '.join(line))
href = hg[hg.season <= 2025]
for N in range(3, 10):
    if trows[N]:
        seas = [float((hg[hg.season == s].tot == N).mean()) for s in [2023, 2024, 2025]]
        print(f" T={N}: kalshi mean {np.mean(trows[N]):.4f} (n={len(trows[N])}) | hist 2023-24..2025-26 {float((href.tot == N).mean()):.4f} | "
              f"by season {'/'.join(f'{v:.4f}' for v in seas)} | diff {np.mean(trows[N]) - float((href.tot == N).mean()):+.4f}")
print('done')
