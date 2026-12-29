#!/usr/bin/env python3
"""Evaluate the pre-registered Hunt A forward test (PREREG_HUNT_A_2026-11-14.md) from data/edge_watch/news_watch.db.
Read-only on the watch DB; public Kalshi API reads for settlement. Paper only."""
import json, math, random, re, sqlite3, statistics as st, sys, time, urllib.request, collections
sys.path.insert(0, '/workspace/master-betting')
from models.harness import norm_name
from datetime import datetime, timedelta
DB = '/workspace/master-betting/data/edge_watch/news_watch.db'
API = 'https://api.elections.kalshi.com/trade-api/v2'
NEWS_RX = re.compile(r"\b(ruled out|will not play|won't play|will miss|is out|out for)\b", re.I)
fee = lambda p: math.ceil(7 * p * (1 - p)) / 100 if p and 0 < p < 1 else 0
T = lambda s: datetime.fromisoformat(s.replace('Z', '+00:00'))
def get(u):
    for i in range(4):
        try:
            with urllib.request.urlopen(u, timeout=30) as r: return json.load(r)
        except Exception as e: err = e; time.sleep(1.5 * (i + 1))
    raise err
c = sqlite3.connect(f'file:{DB}?mode=ro', uri=True)
news = c.execute("select id,sport,team,player,status,espn_date,short_comment,prev_status,first_seen,prev_poll from news where prev_status is not null or first_seen>(select min(at) from poll where kind='news')").fetchall()
quotes = collections.defaultdict(list); meta = {}
for t, ev, ser, sub, yb, ya, nb, na, fa, ct in c.execute("select ticker,event_ticker,series,subtitle,yes_bid,yes_ask,no_bid,no_ask,fetched_at,close_time from quote order by fetched_at"):
    quotes[t].append((fa, yb, ya, nb, na)); meta[t] = (ev, ser, sub or '', ct)
def state_at(t, when):
    s = [q for q in quotes[t] if q[0] <= when]; return s[-1] if s else None
by_player = collections.defaultdict(list)
for t, (ev, ser, sub, ct) in meta.items():
    m = re.match(r'(.+?):\s*\d', sub)
    if m: by_player[norm_name(m[1])].append(t)
qual = []
for nid, sp, team, pl, status, ed, sc, prev, fs, pp in news:
    newsy = (status in ('Out', 'Doubtful', 'Questionable') and prev != status) or bool(NEWS_RX.search(sc or ''))
    if not newsy or not pp: continue
    own = [t for t in by_player.get(norm_name(pl), []) if state_at(t, pp)]
    if not own: continue  # no open ladder before the news -> not a surprise for Kalshi
    evt = meta[own[0]][0]; code = evt.split('-')[1]; part = own[0].split('-')[2]
    qual.append(dict(id=nid, player=pl, status=status, espn_date=ed, first_seen=fs, prev_poll=pp, own=own, code=code, part=part))
S = {}
def settle(t):
    ev = '-'.join(t.split('-')[:2])
    if t not in S:
        for m in get(f'{API}/markets?event_ticker={ev}&limit=1000').get('markets', []):
            S[m['ticker']] = (m.get('result'), m.get('settlement_value_dollars'))
    return S.get(t, (None, None))
trades = []; lags = []
for q in qual:
    game = [t for t in meta if t.split('-')[1:2] == [q['code']]]
    teams = sorted({re.sub(r'[A-Z]+\d+$', '', x.split('-')[2]) for x in q['own']})
    pteam = next((q['part'][:k] for k in (4, 3, 2) if q['part'][:k] in q['code']), q['part'][:3])
    for t in game:
        ser = meta[t][1]; part = t.split('-')[2] if t.count('-') >= 2 else ''
        if t in q['own']: d = -1; kind = 'own'
        elif 'SPREAD' in ser: d = -1 if part.startswith(pteam) else +1; kind = 'spread'
        elif 'TOTAL' in ser: continue
        elif part.startswith(pteam): d = +1; kind = 'teammate'
        else: continue
        s0 = state_at(t, q['prev_poll']); s1 = state_at(t, (T(q['first_seen']) + timedelta(seconds=90)).isoformat())
        if not s0 or not s1 or None in s0[1:3] or None in s1[1:3]: continue
        m0, m1 = (s0[1] + s0[2]) / 2, (s1[1] + s1[2]) / 2
        if kind == 'teammate' and not (.10 <= m1 <= .90): continue
        stale = abs(m1 - m0) < .02
        ask = s1[4] if d < 0 else s1[2]
        if not ask or not (0 < ask < 1): continue
        res, sv = settle(t)
        if res == 'yes': pay = 1.0
        elif res == 'no': pay = 0.0
        elif res == 'scalar' and sv is not None: pay = float(sv)
        else: continue
        val = (1 - pay) if d < 0 else pay
        trades.append(dict(news=q['id'], kind=kind, ticker=t, stale=stale, pnl=val - ask - fee(ask)))
        later = [x for x in quotes[t] if x[0] > s1[0] and None not in x[1:3]]
        hit = next((x for x in later if d * ((x[1] + x[2]) / 2 - m0) >= .03), None)
        if hit and q['espn_date']: lags.append((T(hit[0]) - T(q['espn_date'])).total_seconds())
def boot(rows, B=4000, seed=14):
    g = collections.defaultdict(list)
    for r in rows: g[r['news']].append(r['pnl'])
    G = list(g.values())
    if not G: return None
    rnd = random.Random(seed); bs = sorted(st.mean([x for gg in (rnd.choice(G) for _ in G) for x in gg]) for _ in range(B))
    return dict(mean=round(st.mean([x for gg in G for x in gg]), 4), lo=round(bs[100], 4), hi=round(bs[3899], 4), legs=sum(map(len, G)), events=len(G))
stale = [t for t in trades if t['stale']]
res = dict(qualifying_news=len(qual), trades=len(trades), stale_trades=len(stale), primary=boot(stale),
           by_kind={k: boot([t for t in stale if t['kind'] == k]) for k in ('own', 'teammate', 'spread')},
           median_lag_s=st.median(lags) if lags else None, n_lag=len(lags))
p = res['primary']
res['verdict'] = ('PENDING (<20 events)' if len(qual) < 20 else
                  'PASS' if p and p['lo'] > 0 and res['median_lag_s'] and res['median_lag_s'] >= 120 else 'FAIL')
print(json.dumps(res, indent=1))
