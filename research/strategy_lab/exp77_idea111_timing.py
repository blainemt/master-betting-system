#!/usr/bin/env python3
"""Exp 77 = IDEA-111: were game-line legs bought too early? DESCRIPTIVE, no prereg. PAPER / READ-ONLY.
Network: public unauthenticated GETs only (Kalshi market objects + hourly candles, live or /historical; ESPN public scoreboards for kickoff times),
paced, backoff, finalized objects cached in exp77_cache/ (exp73_cache/ read first). Declared before computing:
 - Legs: exp73_idea107_legs.json (Exp 73: legs of the settled <5x and 5-50x tickets), priced + binary. Fill ask a_fill = Exp 73's ask (last valid
   1-min candle in the 30 min before the ticket's first fill: a proxy for the price we paid, not the fill print). Fill time = Exp 73 rule
   (earliest jsonl placed_at; historical: earliest buy fill).
 - Start S: ESPN scoreboard event in the leg's league on the ticker date (+/- 1 day) whose away/home abbreviations match the Kalshi game code
   (exact concat, else prefix/suffix match with a few known aliases); accepted only if S lies in [expected_expiration_time - 6h, expected_expiration_time].
   Legs with no accepted S are dropped and counted.
 - Close ask a_last = last valid hourly candle ending <= S (YES: yes_ask close; NO: 1 - yes_bid close) = the Exp 43/69 'last pregame' rule.
 - CLV (fee-adjusted, pts) = [(a_last + fee(a_last)) - (a_fill + fee(a_fill))]*100, fee(a) = 0.07a(1-a). CLV > 0 = we paid less than the close.
 - Lead = S - fill time: in-play (< 0), <1h, 1-6h, >6h.
 - r = (y - a_fill - fee(a_fill))*100 (beats-the-price); signal = hit - a_fill (pp) and hit - a_last (pp), reported separately.
 - Cuts: GAME-LINE (test) vs PLAYER-PROP (control); within each: by CLV sign (>0, = 0, <0) and lead bucket; primary = 5-50x tickets, pooled bands
   shown too. Added after the first run, before interpretation: 'pregame_only' cells excluding in-play fills (fill after S makes the
   'last pregame' price precede the fill, so CLV there is not a closing-line comparison). Game-clustered bootstrap B 2000 seed 111. Barred nights 2026-11-28/29 shown separately only. IDEA-56 window on every cell.
"""
import os, json, time, urllib.request, urllib.error, collections, datetime as dt, re
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..')); C = os.path.join(H, 'exp77_cache'); C73 = os.path.join(H, 'exp73_cache')
os.makedirs(C, exist_ok=True); BASE = 'https://api.elections.kalshi.com/trade-api/v2'; BAR = ('2026-11-28', '2026-11-29')
def fn(path): return path.strip('/').replace('/', '_').replace('?', '_').replace('&', '_').replace('=', '')[:200] + '.json'
def http(url, fp, final):
    for d0 in (C73, C):
        if os.path.exists(os.path.join(d0, fp)): return json.load(open(os.path.join(d0, fp)))
    for a in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'strategy-lab-readonly'}), timeout=25) as r:
                d = json.load(r); time.sleep(0.2)
                if final(d): json.dump(d, open(os.path.join(C, fp), 'w'))
                return d
        except urllib.error.HTTPError as e:
            if e.code == 404: return {}
            time.sleep(2 * (a + 1))
        except Exception: time.sleep(1 + a)
    return {}
fin = lambda d: (d.get('market') or {}).get('status') in ('finalized', 'settled')
def market(t): return http(BASE + '/markets/' + t, fn('/markets/' + t), fin).get('market') or http(BASE + '/historical/markets/' + t, fn('/historical/markets/' + t), fin).get('market') or {}
def last_hourly(t, side, S):
    q = f'?start_ts={S - 6 * 3600}&end_ts={S}&period_interval=60'
    c = (http(BASE + f"/series/{t.split('-')[0]}/markets/{t}/candlesticks" + q, fn(f"/series/{t.split('-')[0]}/markets/{t}/candlesticks" + q), lambda d: True).get('candlesticks')
         or http(BASE + f'/historical/markets/{t}/candlesticks' + q, fn(f'/historical/markets/{t}/candlesticks' + q), lambda d: True).get('candlesticks') or [])
    for cd in reversed(c):
        if int(cd.get('end_period_ts', 0)) > S: continue
        ya, yb = cd.get('yes_ask') or {}, cd.get('yes_bid') or {}; v = (ya if side == 'yes' else yb); v = v.get('close_dollars', v.get('close'))
        if v is None: continue
        v = float(v); v = v / 100 if v > 1 else v
        if 0 < v < 1: return v if side == 'yes' else 1 - v
    return None
ESPN = {'KXNBA': 'basketball/nba', 'KXNFL': 'football/nfl', 'KXNHL': 'hockey/nhl', 'KXMLB': 'baseball/mlb', 'KXNCAAF': 'football/college-football',
        'KXNCAAMB': 'basketball/mens-college-basketball', 'KXWC': 'soccer/fifa.world', 'KXWNBA': 'basketball/wnba'}
EXTRA = {'football/college-football': '&groups=80&limit=400', 'basketball/mens-college-basketball': '&groups=50&limit=400'}
def board(lg, d):
    u = f'https://site.api.espn.com/apis/site/v2/sports/{lg}/scoreboard?dates={d}' + EXTRA.get(lg, '')
    out = []
    for e in http(u, fn(f'espn/{lg}/{d}'), lambda x: 'events' in x).get('events', []):
        cs = {c['homeAway']: c['team'].get('abbreviation', '') for c in e['competitions'][0]['competitors']}
        out.append((e['date'], cs.get('away', ''), cs.get('home', '')))
    return out
AL = {'NY': 'NYK', 'GS': 'GSW', 'SA': 'SAS', 'NO': 'NOP', 'UTAH': 'UTA', 'WSH': 'WAS', 'NJ': 'NJD', 'TB': 'TBL', 'LA': 'LAK', 'SJ': 'SJS', 'CHW': 'CWS'}
MON = dict(JAN=1, FEB=2, MAR=3, APR=4, MAY=5, JUN=6, JUL=7, AUG=8, SEP=9, OCT=10, NOV=11, DEC=12)
def start_of(lt, m):
    lg = next((k for k in sorted(ESPN, key=len, reverse=True) if lt.startswith(k)), None)
    if not lg or lt.count('-') < 1: return None
    g = lt.split('-')[1]; mm = re.match(r'(\d\d)([A-Z]{3})(\d\d)(?:\d{4})?([A-Z0-9]+)$', g)
    if not mm or mm.group(2) not in MON: return None
    day = dt.date(2000 + int(mm.group(1)), MON[mm.group(2)], int(mm.group(3))); code = mm.group(4)
    ee = m.get('expected_expiration_time') or m.get('occurrence_datetime')
    if not ee: return None
    EE = dt.datetime.fromisoformat(ee.replace('Z', '+00:00')); cands = []
    for dd in (day - dt.timedelta(days=1), day, day + dt.timedelta(days=1)):
        for s, a, h in board(ESPN[lg], dd.strftime('%Y%m%d')):
            A, Hh = AL.get(a, a), AL.get(h, h)
            ok = code in (a + h, A + Hh, a + Hh, A + h) or ((code.startswith(a) or code.startswith(A)) and (code.endswith(h) or code.endswith(Hh)))
            if not ok: continue
            S = dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
            if EE - dt.timedelta(hours=6) <= S <= EE: cands.append(S)
    return int(min(cands).timestamp()) if len(set(cands)) == 1 or cands and max(cands) - min(cands) < dt.timedelta(hours=1) else None
# fill times (Exp 73 rule)
first = {}
for c in (json.loads(l) for l in open(os.path.join(R, 'data/real_kalshi_combos.jsonl')) if l.strip()):
    if 'event' in c: continue
    t = c.get('market_ticker') or c.get('ticker') or c.get('market'); pa = c.get('placed_at') or c.get('placed_pt')
    if t and pa:
        p = dt.datetime.fromisoformat(str(pa).replace('Z', '+00:00'))
        if t not in first or p < first[t]: first[t] = p
for f in json.load(open(os.path.join(R, 'research/risk/raw_historical/hist_fills.json'))):
    if f['action'] != 'buy': continue
    p = dt.datetime.fromisoformat(f['created_time'].replace('Z', '+00:00')); t = f['market_ticker']
    if t not in first or p < first[t]: first[t] = p
L = [l for l in json.load(open(os.path.join(H, 'exp73_idea107_legs.json'))) if l.get('a') is not None and l.get('y') is not None and l['type'] in ('GAME-LINE', 'PLAYER-PROP')]
drop = collections.Counter(); rec = []
for l in L:
    m = market(l['leg']); S = start_of(l['leg'], m)
    if S is None: drop['no kickoff match'] += 1; continue
    ft = int(first[l['ticket']].timestamp()); al = last_hourly(l['leg'], l['side'], S)
    if al is None: drop['no last pregame hourly ask'] += 1; continue
    fee = lambda a: 0.07 * a * (1 - a); lead = (S - ft) / 3600
    clv = ((al + fee(al)) - (l['a'] + fee(l['a']))) * 100
    rec.append(dict(l, S=S, lead_h=round(lead, 2), a_last=al, clv=round(clv, 3), r=(l['y'] - l['a'] - fee(l['a'])) * 100,
                    leadb='in-play' if lead < 0 else ('<1h' if lead < 1 else ('1-6h' if lead < 6 else '>6h')),
                    clvs='CLV>0' if clv > 0.05 else ('CLV<0' if clv < -0.05 else 'CLV=0')))
def cell(x, seed=111):
    if not x: return dict(n=0)
    g = collections.defaultdict(list)
    for r in x: g[r['game']].append(r)
    G = list(g.values()); rng = np.random.default_rng(seed); k = rng.integers(0, len(G), (2000, len(G)))
    def b(col):
        s = np.array([sum(r[col] for r in v) for v in G]); n = np.array([len(v) for v in G]); v = s[k].sum(1) / n[k].sum(1)
        return [round(float(q), 2) for q in np.percentile(v, [2.5, 97.5])]
    days = sorted({r['night'] for r in x})
    return dict(n=len(x), n_games=len(G), date_min=days[0], date_max=days[-1], n_days=len(days), TOO_SHORT_IDEA56=len(days) < 14,
                hit=round(float(np.mean([r['y'] for r in x])), 4), a_fill=round(float(np.mean([r['a'] for r in x])), 4), a_last=round(float(np.mean([r['a_last'] for r in x])), 4),
                signal_hit_minus_fill_pp=round(float(np.mean([r['y'] - r['a'] for r in x]) * 100), 2), signal_hit_minus_last_pp=round(float(np.mean([r['y'] - r['a_last'] for r in x]) * 100), 2),
                clv_pts=round(float(np.mean([r['clv'] for r in x])), 2), clv_ci=b('clv'), r_after_fee=round(float(np.mean([r['r'] for r in x])), 2), r_ci=b('r'),
                median_lead_h=round(float(np.median([r['lead_h'] for r in x])), 2))
def block(x):
    return dict(all=cell(x), by_clv={s: cell([r for r in x if r['clvs'] == s]) for s in ('CLV>0', 'CLV=0', 'CLV<0')},
                by_lead={s: cell([r for r in x if r['leadb'] == s]) for s in ('in-play', '<1h', '1-6h', '>6h')})
NB = [r for r in rec if not r['barred']]
OUT = dict(coverage=dict(legs_in=len(L), legs_scored=len(rec), dropped=dict(drop), by_type_band=dict(collections.Counter(f"{r['type']}|{r['band']}" for r in rec))),
           band_5_50x={t: block([r for r in NB if r['band'] == '5-50x' and r['type'] == t]) for t in ('GAME-LINE', 'PLAYER-PROP')},
           pooled_bands={t: block([r for r in NB if r['type'] == t]) for t in ('GAME-LINE', 'PLAYER-PROP')},
           pregame_only_5_50x={t: cell([r for r in NB if r['band'] == '5-50x' and r['type'] == t and r['leadb'] != 'in-play']) for t in ('GAME-LINE', 'PLAYER-PROP')},
           pregame_only_pooled={t: cell([r for r in NB if r['type'] == t and r['leadb'] != 'in-play']) for t in ('GAME-LINE', 'PLAYER-PROP')},
           barred_shown_only={t: cell([r for r in rec if r['barred'] and r['type'] == t]) for t in ('GAME-LINE', 'PLAYER-PROP')})
json.dump(OUT, open(os.path.join(H, 'exp77_idea111_results.json'), 'w'), indent=1, default=str)
json.dump(rec, open(os.path.join(H, 'exp77_idea111_legs.json'), 'w'), indent=0, default=str)
print(json.dumps(OUT['coverage'], indent=1))
