#!/usr/bin/env python3
"""Audit equal-clock events after existing replay snapshot prefixes; no grades."""
import collections, csv, datetime, gzip, json
from pathlib import Path
root=Path('research/model_continuous')
players=collections.defaultdict(set)
with gzip.open(root/'round_125/live_clock_rows.csv.gz','rt',newline='') as f:
    for row in csv.DictReader(f):
        players[row['gid']].add(row['pid'])
def seconds(c):
    if ':' in c:
        a,b=c.split(':'); return int(a)*60+float(b)
    return float(c)
def stat_event(e):
    if not e.get('ath'): return False
    text=e.get('x') or ''
    return ' makes ' in text or (e.get('t') in ('Defensive Rebound','Offensive Rebound') and ' rebound' in text.lower())
counts={name:collections.Counter() for name in ('Q1','Q2','Q3','Q4_last6')}
check={name:collections.Counter() for name in counts}
for gid, ids in players.items():
    plays=json.loads((Path('data/nba_factors/summary_slim')/f'{gid}.json').read_text())['plays']
    snap={}
    for i,e in enumerate(plays):
        per=e['p']; key=None
        if per in (1,2,3) and e.get('t')=='End Period': key=f'Q{per}'
        elif per==4 and 0<seconds(e['c'])<=360 and 'Q4_last6' not in snap: key='Q4_last6'
        if key and key not in snap: snap[key]=i
    assert set(snap)==set(counts)
    for name,i in snap.items():
        e=plays[i]
        tied=[x for x in plays[i+1:] if x['p']==e['p'] and seconds(x['c'])==seconds(e['c'])]
        c=counts[name]; c['games']+=1
        c['later_tied_event']+=bool(tied)
        c['later_tied_stat_event']+=any(stat_event(x) for x in tied)
        c['later_tied_replayed_player']+=any(str(a) in ids for x in tied for a in (x.get('ath') or []))
        c['later_tied_stat_replayed_player']+=any(stat_event(x) and any(str(a) in ids for a in x.get('ath',[])) for x in tied)
        # Independent index scan and boolean flags; use full sequence, no suffix list.
        flags=[False]*4
        for j,x in enumerate(plays):
            if j<=i or x['p']!=e['p'] or seconds(x['c'])!=seconds(e['c']): continue
            flags[0]=True
            txt=x.get('x') or ''; athletes=x.get('ath') or []
            is_stat=bool(athletes) and (' makes ' in txt or (x.get('t') in ('Defensive Rebound','Offensive Rebound') and ' rebound' in txt.lower()))
            mentions=bool({str(a) for a in athletes}&ids)
            flags[1]|=is_stat; flags[2]|=mentions; flags[3]|=is_stat and mentions
        z=check[name]; z['games']+=1
        for key,value in zip(('later_tied_event','later_tied_stat_event','later_tied_replayed_player','later_tied_stat_replayed_player'),flags): z[key]+=value
assert counts==check
out={'checked_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'games':len(players),'by_snapshot':{k:dict(v) for k,v in counts.items()},'verification':'A second full-index scan agreed with the suffix-set calculation for every count.','method':'Round 125 snapshot prefix event; later same-period events with identical numerical game clock. A replayed player is any distinct player ID from the saved replay for the game. Made event/rebound definitions follow the replay parser.','limitations':'Events remain ordered in the archive; a tied clock alone is not proof of an erroneous prefix or of simultaneity. This does not establish receipt time or a synchronized live ask, and does not assess whether the replay outcome was affected.'}
(root/'round_148/clock_ties.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
