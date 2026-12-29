"""Hunt A step 1: extract Kalshi ladder trajectories around recorded NBA/NHL news events (read-only)."""
import sqlite3, json, sys, collections
sys.path.insert(0, '/workspace/master-betting')
from models.harness import norm_name
DB = 'file:/workspace/master-betting/data/snapshots.db?mode=ro'
c = sqlite3.connect(DB, uri=True)
ev = c.execute("""select id,sport,event_id,team,player,kind,old_status,new_status,source,first_seen_at,prev_seen_at
 from news_event where sport in ('nba','nhl') and event_id!='' order by first_seen_at""").fetchall()
best = {}
for r in ev:
    i, sp, eid, team, pl, kind, old, new, src, fs, ps = r
    if kind == 'goalie_confirmed':
        pl, new = new.split(':')[0], 'goalie_confirmed'
    if kind == 'lineup_confirmed':
        continue  # confirmed starter = no new info for this test
    k = (eid, norm_name(pl), new)
    if k not in best or fs < best[k]['first_seen']:
        best[k] = dict(id=i, sport=sp, event_id=eid, team=team, player=pl, pn=norm_name(pl), kind=kind,
                       old=old, new=new, source=src, first_seen=fs, prev_seen=ps)
news = list(best.values())
print('news events (deduped, excl lineup_confirmed):', len(news), collections.Counter((n['sport'], n['old'], n['new']) for n in news).most_common(12))
out = []
eids = sorted({n['event_id'] for n in news})
for k, eid in enumerate(eids):
    rows = c.execute("""select ticker,market,player_norm,line,yes_bid,yes_ask,no_bid,no_ask,fetched_at,start_utc,series
      from kalshi_ladder_snapshot where event_id=? order by fetched_at""", (eid,)).fetchall()
    if not rows: continue
    start = max(r[9] for r in rows if r[9])
    players = collections.defaultdict(lambda: collections.defaultdict(list))
    snaps = sorted({r[8] for r in rows})
    for r in rows:
        players[r[2]][r[0]].append((r[8], r[4], r[5], r[6], r[7], r[1], r[3]))
    for n in news:
        if n['event_id'] != eid: continue
        own = players.get(n['pn'], {})
        out.append(dict(n, start=start, event_snaps=[s for s in snaps if s < start],
                        own={t: v for t, v in own.items()},
                        game={t: v for t, v in players.get('', {}).items()} if n['new'] == 'out' else {}))
    if k % 50 == 0: print(k, len(eids), flush=True)
json.dump(out, open('/tmp/hunt_a_raw.json', 'w'))
print('events with kalshi ladder:', len(out), 'with own ladder:', sum(1 for o in out if o['own']))
