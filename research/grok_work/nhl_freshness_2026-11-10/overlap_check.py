"""Pre-stated criterion: NHL finals derived from recorder ESPN-scoreboard receipts must
match the snapshot's NHL rows on every overlapping gid (teams, scores, PT date) before
an NHL refresh path is wired in. Read-only."""
import json, sqlite3, zlib, sys
from pathlib import Path
sys.path.insert(0, '.')
from models.history_freshness import _utc, pt_day
snap = json.load(open('research/gamelines_rebuild_2026_11_04/history_snapshot.json'))['nhl']
S = {str(r['gid']): r for r in snap}
c = sqlite3.connect('file:data/snapshots.db?mode=ro', uri=True)
fin = {}; types=set(); abbrs=set()
for rid, body, f in c.execute("select id,body,fetched_at from raw_blob where league='nhl' and source='ESPN scoreboard' order by fetched_at,id"):
    try: o = json.loads(zlib.decompress(body))
    except Exception: continue
    for e in o.get('events', []):
        types.add(e.get('season', {}).get('type'))
        cc = e['competitions'][0]
        st = cc.get('status', e.get('status', {})).get('type', {})
        if not st.get('completed'): continue
        g = str(e['id'])
        if g in fin: continue
        t = {x['homeAway']: x for x in cc['competitors']}
        abbrs |= {t['home']['team']['abbreviation'], t['away']['team']['abbreviation']}
        fin[g] = dict(home=t['home']['team']['abbreviation'], away=t['away']['team']['abbreviation'],
                      hs=float(t['home']['score']), as_=float(t['away']['score']), day=pt_day(e['date']),
                      known=f, detail=st.get('detail') or st.get('shortDetail'), stype=e.get('season',{}).get('type'))
snapab = {r['home'] for r in snap[-400:]} | {r['away'] for r in snap[-400:]}
print('season types', types, 'abbr not in snapshot', sorted(abbrs - snapab))
ov = [g for g in fin if g in S]; mism = []
for g in ov:
    r, f = S[g], fin[g]
    if (r['home'], r['away'], r['home_score'], r['away_score'], r['date']) != (f['home'], f['away'], f['hs'], f['as_'], f['day']):
        mism.append((g, (r['home'], r['away'], r['home_score'], r['away_score'], r['date']), (f['home'], f['away'], f['hs'], f['as_'], f['day'], f['detail'])))
new = sorted((f['day'], g) for g, f in fin.items() if g not in S and f['day'] > '2026-11-04')
missing_in_rec = [g for g in S if S[g]['date'] >= '2026-10-21' and g not in fin]
print('recorder finals', len(fin), 'overlap', len(ov), 'mismatch', len(mism), 'snapshot Oct21+ not in recorder', len(missing_in_rec))
for m in mism[:10]: print(' MISMATCH', m)
print('new finals after Nov 4:', len(new), 'by day', {d: sum(1 for x in new if x[0]==d) for d in sorted({x[0] for x in new})})
json.dump(dict(overlap=len(ov), mismatch=mism, new=new, missing_in_recorder=missing_in_rec), open('research/grok_work/nhl_freshness_2026-11-10/overlap.json','w'), indent=1)
