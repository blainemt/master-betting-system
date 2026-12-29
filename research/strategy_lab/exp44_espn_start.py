"""Exp 44: kickoff times from ESPN public scoreboard (read-only) for every KXNFLGAME event in the universe.
Deviation from prereg (decided before any Brier was computed): S = ESPN kickoff, because expected_expiration − 3h was off by
>= 3h for 20/145 2026 events checked (16 at +180 min, which would put 'S−1h' in-game). Events without an ESPN match are dropped."""
import json, os, sys, re, time, datetime as dt, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import exp37_fetch as F, exp44_scout93_nfl_horizon as X
C = os.path.join(H, 'exp44_cache')
MON = dict(JAN=1,FEB=2,MAR=3,APR=4,MAY=5,JUN=6,JUL=7,AUG=8,SEP=9,OCT=10,NOV=11,DEC=12)
AL = {'JAC': 'JAX', 'WAS': 'WSH', 'LA': 'LAR'}
def espn(d):
    f = os.path.join(C, f'espn_NFL_{d:%Y%m%d}.json')
    if os.path.exists(f): return json.load(open(f))
    j = F.get(f'https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?dates={d:%Y%m%d}&limit=200'); out = []
    for e in j.get('events', []):
        cs = e['competitions'][0]['competitors']
        out.append(dict(id=e['id'], date=e['date'], teams=sorted(c['team']['abbreviation'] for c in cs)))
    json.dump(out, open(f, 'w')); time.sleep(0.05); return out
U, _ = X.universe(); live = json.load(open(os.path.join(H, 'exp37_cache/mk_KXNFLGAME.json'))); hist = json.load(open(os.path.join(C, 'hist_mk_KXNFLGAME.json')))
codes = collections.defaultdict(set)
for m in live + hist: codes[m['event_ticker']].add(m['ticker'].split('-')[-1])
S = {}; miss = []
for u in U:
    mm = re.match(r'(\d\d)([A-Z]{3})(\d\d)', u['event'].split('-')[1]); d = dt.date(2000 + int(mm.group(1)), MON[mm.group(2)], int(mm.group(3)))
    want = sorted(AL.get(c, c) for c in codes[u['event']]); hit = []
    for dd in (d, d + dt.timedelta(days=1)):
        hit += [g for g in espn(dd) if g['teams'] == want and abs((dt.datetime.fromisoformat(g['date'].replace('Z', '+00:00')).astimezone(dt.timezone(dt.timedelta(hours=-5))).date() - d).days) == 0]
    hit = {g['id']: g for g in hit}
    if len(hit) == 1: S[u['event']] = int(dt.datetime.fromisoformat(list(hit.values())[0]['date'].replace('Z', '+00:00')).timestamp())
    else: miss.append((u['event'], want, len(hit)))
json.dump(dict(S=S, miss=miss), open(os.path.join(C, 'espn_starts.json'), 'w'), indent=0)
print(len(S), len(miss), miss[:10])
print(collections.Counter(round((u['S'] - S[u['event']]) / 60) for u in U if u['event'] in S).most_common(10))
