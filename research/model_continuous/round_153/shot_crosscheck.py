#!/usr/bin/env python3
"""Cross-check predetermined historical slim games against full ESPN shot metadata."""
import collections, csv, datetime as dt, gzip, hashlib, json, time
from pathlib import Path
import requests
root=Path('research/model_continuous/round_153')
with gzip.open('research/model_continuous/round_151/reconciliation_rows.csv.gz','rt',newline='') as f:
    gids=sorted({r['gid'] for r in csv.DictReader(f)})
assert len(gids)>=40
sample=[gids[i*(len(gids)-1)//39] for i in range(40)]
assert len(set(sample))==40
url='https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary'
records=[]; receipts=[]
def slim_key(e):
    ids=e.get('ath') or []
    return (e.get('p'),e.get('c'),e.get('x'),str(ids[0]) if ids else None)
def full_key(e):
    p=e.get('participants') or []
    return (e.get('period',{}).get('number'),e.get('clock',{}).get('displayValue'),e.get('text'),str(p[0].get('athlete',{}).get('id')) if p else None)
s=requests.Session()
for gid in sample:
    path=Path('data/nba_factors/summary_slim')/(gid+'.json')
    slim=json.loads(path.read_text())['plays']
    try:
        response=s.get(url,params={'event':gid},timeout=25); response.raise_for_status(); raw=response.content
        full=response.json()['plays']
        receipts.append({'gid':gid,'checked_at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'http_status':response.status_code,'response_sha256':hashlib.sha256(raw).hexdigest(),'full_plays':len(full)})
    except (requests.RequestException,ValueError,KeyError) as e:
        receipts.append({'gid':gid,'error':str(e)}); continue
    index=collections.defaultdict(list)
    for e in full: index[full_key(e)].append(e)
    prev={'h':0,'a':0}
    for e in slim:
        text=e.get('x') or ''; low=text.lower(); ids=e.get('ath') or []
        if ids and ' makes ' in text:
            val=1 if 'free throw' in low else 3 if ('three point' in low or 'three pointer' in low) else 2
            try: dh=e['h']-prev['h']; da=e['a']-prev['a']
            except (KeyError,TypeError): dh=da=None
            candidate=val==2 and (dh,da) in ((3,0),(0,3))
            matches=index[slim_key(e)]
            record={'gid':gid,'period':e.get('p'),'clock':e.get('c'),'text':text,'athlete':str(ids[0]),'parser_value':val,'score_delta_home':dh,'score_delta_away':da,'candidate':candidate,'match_count':len(matches)}
            if len(matches)==1:
                m=matches[0]
                record.update(event_id=m.get('id'),score_value=m.get('scoreValue'),points_attempted=m.get('pointsAttempted'),scoring_play=m.get('scoringPlay'),shooting_play=m.get('shootingPlay'),wallclock_present=bool(m.get('wallclock')),full_home=m.get('homeScore'),full_away=m.get('awayScore'),slim_home=e.get('h'),slim_away=e.get('a'))
            records.append(record)
        prev=e
    time.sleep(.15)
with gzip.open(root/'shot_crosscheck_rows.jsonl.gz','wt') as f:
    for row in records: f.write(json.dumps(row,sort_keys=True)+'\n')
unique=[r for r in records if r['match_count']==1]; candidates=[r for r in records if r['candidate']]; matched_candidates=[r for r in candidates if r['match_count']==1]
def values(rows):return dict(sorted(collections.Counter(str(r.get('score_value')) for r in rows).items()))
summary={'description':'Fixed evenly spaced 40-game sample of historical replay; current full ESPN structured fields versus saved slim ESPN parser. Same source, not independent source or a prospective price test.', 'universe_games':len(gids),'sample_games':len(sample),'sample_game_ids':sample,'fetch_success':sum('error' not in x for x in receipts),'receipts':receipts,'made_events':len(records),'unique_match':len(unique),'unmatched':sum(r['match_count']==0 for r in records),'nonunique':sum(r['match_count']>1 for r in records),'structured_score_values':values(unique),'candidates':len(candidates),'candidate_games':len({r['gid'] for r in candidates}),'candidates_unique_match':len(matched_candidates),'candidate_structured_values':values(matched_candidates),'parser_disagrees_structured':sum(r['parser_value']!=r.get('score_value') for r in unique),'parser_agrees_structured':sum(r['parser_value']==r.get('score_value') for r in unique),'unique_matched_with_wallclock':sum(r['wallclock_present'] for r in unique),'matched_scoreboard_disagreements':sum((r['slim_home'],r['slim_away'])!=(r['full_home'],r['full_away']) for r in unique)}
(root/'shot_crosscheck.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps({k:v for k,v in summary.items() if k not in ('receipts','sample_game_ids')},indent=2))
