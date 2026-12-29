#!/usr/bin/env python3
"""Structural angles + out-of-period replication. Read-only.
 S1 Kalshi ladder consistency: adjacent rungs of one player/stat (or spread/total) ladder in the same snapshot priced
    non-monotonically (P(X>higher line) mid > P(X>lower line) mid), and true arbs: YES(lower) + NO(higher) + fees < 1.
 S2 Game line vs scoring props, NHL: sum of players' anytime-goal (0.5 rung) mids vs the game-total ladder mean.
    Does the ratio predict how the goal/point props or the total settle? (two-sided, one obs per game, bootstrap CI)
 S3 Sportsbook over/under calibration, older seasons (odds_hist.db, last pre-kick snapshot, de-vigged consensus at modal line):
    NFL 2023-2025 (receptions, rec yds, rush yds; nflverse weekly stats) and NBA 2023-26 (points, rebounds, assists, threes;
    nba_factors player_features). Tests whether the 'overs overpriced' lead holds outside Kalshi/2026.
"""
import json, collections, sqlite3, csv, math, random, unicodedata, re, datetime as dt, os
import pandas as pd
from common import *
ROOT = '/workspace/master-betting'
lines = []; P = lambda s: (print(s, flush=True), lines.append(s))
def nm(s): s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower(); s = re.sub(r'\b(jr|sr|ii|iii|iv)\b', '', s); return re.sub(r'[^a-z]', '', s)

P('# S1 Kalshi ladder consistency (same-snapshot adjacent rungs)')
for lg in ('nfl', 'nba', 'nhl'):
    by = collections.defaultdict(dict)
    for x in json.load(open(LEGS % lg)):
        if x['mins_before'] <= 360: by[x['ticker']][x['side']] = x
    lad = collections.defaultdict(list)
    for tk, s in by.items():
        if 'YES' not in s or 'NO' not in s: continue
        y = s['YES']
        grp = tk.rsplit('-', 1)[0] if y['market'].startswith('PROP') else y['event'] + ('|' + re.sub(r'\d+$', '', tk.split('-')[-1]) if y['market'] == 'SPREAD' else '|T')
        line = y['line'] if y['market'] != 'SPREAD' else -y['line']
        lad[(grp, y['mins_before'])].append(dict(line=line, ya=y['ask'], na=s['NO']['ask'], hit=y['hit'], game=game_of(y['event'])))
    pairs = nonmono = arbs = 0; arb_pnl = []; nm_r = []
    for k, rs in lad.items():
        rs.sort(key=lambda r: r['line'])
        for a, b in zip(rs, rs[1:]):
            pairs += 1
            ma, mb = (a['ya'] + 1 - a['na']) / 2, (b['ya'] + 1 - b['na']) / 2
            if mb > ma + 0.005:
                nonmono += 1; nm_r.append((b['hit'] - mb) - (a['hit'] - ma))
            cost = a['ya'] + FEE(a['ya']) + b['na'] + FEE(b['na'])
            if cost < 1: arbs += 1; arb_pnl.append(a['hit'] + (1 - b['hit']) - cost)
    P(f"- {lg}: adjacent rung pairs {pairs}; non-monotone mids {nonmono} ({100*nonmono/max(pairs,1):.2f}%); fee-inclusive arbs {arbs}"
      + (f", mean locked profit {100*sum(arb_pnl)/len(arb_pnl):.1f}c/pair (min {100*min(arb_pnl):.1f}c)" if arb_pnl else '')
      + (f"; non-monotone pairs: higher-rung residual minus lower-rung residual {100*sum(nm_r)/len(nm_r):+.1f} pts (n={len(nm_r)})" if nm_r else ''))
P('  (pairs counted only when both rungs come from the same snapshot; displayed size not checked)')

P('\n# S2 NHL: game-total ladder vs sum of anytime-goal prices (one row per game)')
by = collections.defaultdict(dict)
for x in json.load(open(LEGS % 'nhl')):
    if x['mins_before'] <= 360: by[x['ticker']][x['side']] = x
G = collections.defaultdict(lambda: dict(tot=[], goal=[], pts=[]))
for tk, s in by.items():
    if 'YES' not in s or 'NO' not in s: continue
    y = s['YES']; mid = (y['ask'] + 1 - s['NO']['ask']) / 2; g = game_of(y['event'])
    if y['market'] == 'TOTAL': G[g]['tot'].append((y['line'], mid, y['hit']))
    elif y['market'] == 'PROP:player_goals' and y['line'] == 0.5: G[g]['goal'].append((mid, y['hit']))
    elif y['market'] == 'PROP:player_points' and y['line'] == 0.5: G[g]['pts'].append((mid, y['hit']))
rows = []
for g, d in G.items():
    if len(d['tot']) < 4 or len(d['goal']) < 10: continue
    tot = sorted(d['tot'])
    cov = {round(l - 0.5) for l, _, _ in tot}
    if not {1, 2, 3, 4, 5} <= cov: continue
    et = sum(m for _, m, _ in tot) + (0 if 0 in cov else 1.0)   # E[T] = sum_k P(T > k - 0.5); P(T > 0.5) taken as 1 when unlisted
    T = max([l for l, _, h in tot if h] + [0]) + 0.5      # realized total (bucketed at top listed rung)
    rows.append(dict(et=et, sg=sum(m for m, _ in d['goal']), ratio=sum(m for m, _ in d['goal']) / et, ngoal=len(d['goal']),
                     gres=sum(h - m for m, h in d['goal']), tres=T - et, pres=sum(h - m for m, h in d['pts'])))
if rows:
    def slope(rs, yk):
        xs = [r['ratio'] for r in rs]; ys = [r[yk] for r in rs]; mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
        return sum((a - mx) * (b - my) for a, b in zip(xs, ys)) / sum((a - mx) ** 2 for a in xs)
    rnd = random.Random(7)
    P(f"- games {len(rows)}; mean implied total {sum(r['et'] for r in rows)/len(rows):.2f}; mean sum of listed anytime-goal prices {sum(r['sg'] for r in rows)/len(rows):.2f} ({sum(r['ngoal'] for r in rows)/len(rows):.1f} players listed); ratio {sum(r['ratio'] for r in rows)/len(rows):.3f}")
    for yk, lab in (('gres', 'sum(goal-prop hit - mid)'), ('tres', 'realized total - implied mean'), ('pres', 'sum(1+point hit - mid)')):
        est = slope(rows, yk); bs = sorted(slope([rnd.choice(rows) for _ in rows], yk) for _ in range(2000))
        o = sorted(rows, key=lambda r: r['ratio']); k = len(o) // 3
        P(f"  {lab}: slope per +1.0 ratio {est:+.2f} [95% CI {bs[50]:+.2f}, {bs[1949]:+.2f}]; top-third-ratio games {sum(r[yk] for r in o[-k:])/k:+.3f} vs bottom-third {sum(r[yk] for r in o[:k])/k:+.3f}")
    P(f"  overall goal-prop residual per game {sum(r['gres'] for r in rows)/len(rows):+.3f} (positive = anytime-goal YES underpriced)")

P('\n# S3 Sportsbook props, older seasons (odds_hist.db): r = over hit - de-vigged consensus over prob (pts); ROI at best price across books')
oh = sqlite3.connect(f'file:{ROOT}/data/odds_hist.db?mode=ro', uri=True)
def dec(a): return None if a is None else 1 + (a / 100 if a > 0 else 100 / -a)
def consensus(sport, markets):
    q = collections.defaultdict(list)
    for ev, ct, snap, book, mk, pl, line, op, up in oh.execute(
            f"select event_id,commence_time,snapshot_ts,book,market,player,line,over_price,under_price from prop_lines where sport=? and market in ({','.join('?'*len(markets))}) and snapshot_ts < commence_time",
            (sport, *markets)):
        if op and up: q[(ev, mk, pl)].append((snap, ct, line, op, up))
    out = []
    for (ev, mk, pl), v in q.items():
        last = max(x[0] for x in v); v = [x for x in v if x[0] == last]
        line = collections.Counter(x[2] for x in v).most_common(1)[0][0]; v = [x for x in v if x[2] == line]
        fo = [(1 / dec(o)) / (1 / dec(o) + 1 / dec(u)) for _, _, _, o, u in v]
        out.append(dict(ev=ev, game=ev, ct=v[0][1], mk=mk, pl=pl, line=line, fair=sum(fo) / len(fo), bo=max(dec(x[3]) for x in v), bu=max(dec(x[4]) for x in v)))
    return out
def report(rows, sport, conf_from):
    for mk in sorted({r['mk'] for r in rows}) + ['ALL']:
        for b in ('ALL', '15-40', '40-60', '60-85'):
            xs = [r for r in rows if (mk == 'ALL' or r['mk'] == mk) and (b == 'ALL' or band(r['fair']) == b)]
            if len(xs) < 150: continue
            S = [cluster_stats(z, lambda r: r['hit'] - r['fair']) for z in (xs, [r for r in xs if r['season'] < conf_from], [r for r in xs if r['season'] >= conf_from])]
            ro = sum((r['bo'] - 1) if r['hit'] else -1 for r in xs) / len(xs); ru = sum((r['bu'] - 1) if not r['hit'] else -1 for r in xs) / len(xs)
            f = lambda s: '—' if not s else f"n={s['n']} {100*s['mean']:+.2f} [{100*s['lo']:+.2f},{100*s['hi']:+.2f}]"
            P(f"  {sport} {mk} fair-over {b}: ALL {f(S[0])} g={S[0]['games']} | DISC {f(S[1])} | CONF(season>={conf_from}) {f(S[2])} | ROI best-price OVER {100*ro:+.1f}% UNDER {100*ru:+.1f}%")
st = {}
for yr in (2023, 2024, 2025):
    p = f'{ROOT}/data/raw/nfl_week_{yr}.csv'
    if os.path.exists(p):
        for r in csv.DictReader(open(p)): st[(nm(r['player_display_name']), yr, int(r['week']), r['season_type'])] = r
ANCH = {2023: dt.date(2023, 9, 5), 2024: dt.date(2024, 9, 3), 2025: dt.date(2025, 9, 2)}   # Tuesday before week 1
MAPK = {'player_receptions': 'receptions', 'player_reception_yds': 'receiving_yards', 'player_rush_yds': 'rushing_yards'}
nflrows = []
for r in consensus('americanfootball_nfl', list(MAPK)):
    t = dt.datetime.fromisoformat(r['ct'].replace('Z', '+00:00')) - dt.timedelta(hours=8)
    yr = t.year if t.month >= 3 else t.year - 1
    if yr not in ANCH: continue
    wk = (t.date() - ANCH[yr]).days // 7 + 1
    s = st.get((nm(r['pl']), yr, wk, 'REG'))
    if not s or wk > 18: continue
    try: v = float(s[MAPK[r['mk']]] or 0)
    except ValueError: continue
    if v != r['line']: nflrows.append(dict(r, hit=int(v > r['line']), season=yr))
P(f"- NFL graded player-props {len(nflrows)}")
report(nflrows, 'NFL', 2025)
pf = pd.read_pickle(f'{ROOT}/data/nba_factors/player_features.pkl')[['pid', 'date', 'pts', 'reb', 'ast', 'tpm', 'dnp']]
names = {}
for fn in os.listdir(f'{ROOT}/data/nba_factors/athletes'):
    try: a = json.load(open(f'{ROOT}/data/nba_factors/athletes/{fn}')); names[str(a['id'])] = nm(a['displayName'])
    except Exception: pass
box = {}
for r in pf.itertuples():
    n = names.get(str(r.pid))
    if n and not r.dnp: box[(n, str(r.date)[:10])] = r
MAPB = {'player_points': 'pts', 'player_rebounds': 'reb', 'player_assists': 'ast', 'player_threes': 'tpm'}
nbarows = []
for r in consensus('basketball_nba', list(MAPB)):
    t = dt.datetime.fromisoformat(r['ct'].replace('Z', '+00:00')) - dt.timedelta(hours=5)
    b = box.get((nm(r['pl']), t.date().isoformat()))
    if b is None: continue
    v = float(getattr(b, MAPB[r['mk']]))
    if v != r['line']: nbarows.append(dict(r, hit=int(v > r['line']), season=t.year if t.month >= 9 else t.year - 1))
P(f"- NBA graded player-props {len(nbarows)} (season = start year)")
report(nbarows, 'NBA', 2025)
open(os.path.join(HERE, 'structural_hist_scan.md'), 'w').write('\n'.join(lines) + '\n')
