"""Derived grading copies of the Dec 8 non-superseded slips (A/B/C/D 1530). Frozen slips are untouched;
copies add the explicit period (all were full-game props per their builders), PROP:player_<stat> market key and
ESPN event IDs (C/D lacked them) from the Dec 8 ESPN scoreboards saved by builders/2026-12-08_dabble."""
import json,copy
S='/workspace/master-betting/research/dabble_tracking/slips/'; B8='../2026-12-08_dabble/'
ev={}
for lg in ('nba','nhl'):
    for e in json.load(open(B8+f'sb_{lg}.json'))['events']:
        names=[c['team']['displayName'].replace('LA Clippers','Los Angeles Clippers') for c in e['competitions'][0]['competitors']]
        ev[(lg,frozenset(names))]=e['id']
for s in 'ABCD':
    d=json.load(open(S+f'2026-12-08_dabble{s}_1530.json')); m=copy.deepcopy(d)
    for l in m['legs']:
        l.setdefault('period','full_game'); l['market']='PROP:player_'+l['stat']
        if not l.get('event_id'):
            k=(l['league'],frozenset(t.replace('LA Clippers','Los Angeles Clippers') for t in l['game'].split(' @ ')))
            l['event_id']=ev[k]
    m['grading_copy_note']='derived grading copy; frozen manifest unchanged (period/market/event_id added)'
    json.dump(m,open(f'grade_manifests/2026-12-08_dabble{s}_1530.json','w'),indent=1); print(s,len(m['legs']))
