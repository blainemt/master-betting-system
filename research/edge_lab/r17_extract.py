"""R17 step 1 (read-only, zero network): Kalshi game-line ladders + Kalshi ML + book ML/SPREAD/TOTAL, pregame only."""
import sqlite3, json
from datetime import datetime, timezone
def ts(s):
    s = s.replace('Z', '+00:00')
    d = datetime.fromisoformat(s)
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
m = sqlite3.connect('file:/workspace/master-betting/data/master.db?mode=ro', uri=True)
ev = {}
for eid, lg, st, h, a, hs, as_, ha, aa in m.execute(
        "select event_id,league,start_utc,home,away,home_score,away_score,home_abbr,away_abbr from events "
        "where league in ('nba','nhl') and completed=1 and start_utc>='2026-10-21' and start_utc<'2026-11-15T13:00'"):
    ev[eid] = dict(league=lg, start=st, home=h, away=a, hs=hs, as_=as_, ha=ha, aa=aa)
c = sqlite3.connect('file:/workspace/master-betting/data/snapshots.db?mode=ro', uri=True)
out = {}
for k, (eid, e) in enumerate(ev.items()):
    start = ts(e['start'])
    lad = {}
    for t, mk, line, yb, ya, nb, na, fa, kst in c.execute(
            "select ticker,market,line,yes_bid,yes_ask,no_bid,no_ask,fetched_at,start_utc from kalshi_ladder_snapshot "
            "where event_id=? and market in ('SPREAD','TOTAL')", (eid,)):
        if ts(fa) >= start or (kst and ts(fa) >= ts(kst)): continue
        if t not in lad or fa > lad[t][6]: lad[t] = [mk, line, yb, ya, nb, na, fa]
    lines = {}
    for src, mk, sel, line, pr, fa in c.execute(
            "select source,market,selection,line,price,fetched_at from line_snapshot where league=? and event_id=? "
            "and market in ('ML','SPREAD','TOTAL') and source in ('Kalshi','Pinnacle','FanDuel','Bovada')", (e['league'], eid)):
        if pr is None or ts(fa) >= start: continue
        lines.setdefault(src, {}).setdefault(fa, []).append([mk, sel, line, pr])
    out[eid] = dict(e, ladder=lad, lines=lines)
    if k % 50 == 0: print(k, len(ev), len(lad), flush=True)
json.dump(out, open('/tmp/r17_data.json', 'w'))
print('events', len(out), 'with ladder', sum(1 for v in out.values() if v['ladder']))
