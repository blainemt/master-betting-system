#!/usr/bin/env python3
"""Independently verify the sample, slim-event construction and five full responses."""
import collections,csv,gzip,json
from pathlib import Path
import requests
root=Path('research/model_continuous/round_153')
s=json.loads((root/'shot_crosscheck.json').read_text())
with gzip.open(root/'shot_crosscheck_rows.jsonl.gz','rt') as f: rows=[json.loads(x) for x in f]
with gzip.open('research/model_continuous/round_151/reconciliation_rows.csv.gz','rt') as f: gids=sorted({x['gid'] for x in csv.DictReader(f)})
sample=[gids[i*(len(gids)-1)//39] for i in range(40)]
assert sample==s['sample_game_ids'] and len(gids)==s['universe_games'] and s['fetch_success']==40
bygame=collections.defaultdict(list)
for r in rows: bygame[r['gid']].append(r)
assert set(bygame)==set(sample)
for gid in sample:
    plays=json.loads((Path('data/nba_factors/summary_slim')/(gid+'.json')).read_text())['plays']
    expected=[]
    for old,e in zip([{'h':0,'a':0}]+plays[:-1],plays):
        text=e.get('x') or ''; low=text.lower(); ath=e.get('ath') or []
        if not ath or ' makes ' not in text: continue
        p=1 if 'free throw' in low else 3 if ('three point' in low or 'three pointer' in low) else 2
        try: d=(e['h']-old['h'],e['a']-old['a'])
        except (TypeError,KeyError): d=(None,None)
        expected.append((e.get('p'),e.get('c'),text,str(ath[0]),p,d[0],d[1],p==2 and d in ((0,3),(3,0))))
    got=[(r['period'],r['clock'],r['text'],r['athlete'],r['parser_value'],r['score_delta_home'],r['score_delta_away'],r['candidate']) for r in bygame[gid]]
    assert expected==got
unique=[r for r in rows if r['match_count']==1]; cand=[r for r in rows if r['candidate']]; cm=[r for r in cand if r['match_count']==1]
checks={'made_events':len(rows),'unique_match':len(unique),'unmatched':sum(r['match_count']==0 for r in rows),'nonunique':sum(r['match_count']>1 for r in rows),'structured_score_values':dict(sorted(collections.Counter(str(r.get('score_value')) for r in unique).items())),'candidates':len(cand),'candidate_games':len({r['gid'] for r in cand}),'candidates_unique_match':len(cm),'candidate_structured_values':dict(sorted(collections.Counter(str(r.get('score_value')) for r in cm).items())),'parser_disagrees_structured':sum(r['parser_value']!=r.get('score_value') for r in unique),'parser_agrees_structured':sum(r['parser_value']==r.get('score_value') for r in unique),'unique_matched_with_wallclock':sum(bool(r['wallclock_present']) for r in unique),'matched_scoreboard_disagreements':sum((r['slim_home'],r['slim_away'])!=(r['full_home'],r['full_away']) for r in unique)}
for k,v in checks.items(): assert s[k]==v,(k,s[k],v)
verify_games=[sample[i] for i in (0,9,19,29,39)]; n=0
for gid in verify_games:
    response=requests.get('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary',params={'event':gid},timeout=25); response.raise_for_status()
    p=response.json()['plays']; index=collections.defaultdict(list)
    for e in p: index[str(e.get('id'))].append(e)
    for r in bygame[gid]:
        assert r['match_count']==1 and len(index[r['event_id']])==1
        e=index[r['event_id']][0]; ath=e.get('participants') or []
        assert (e.get('period',{}).get('number'),e.get('clock',{}).get('displayValue'),e.get('text'),str(ath[0]['athlete']['id']))==(r['period'],r['clock'],r['text'],r['athlete'])
        assert e.get('scoreValue')==r['score_value'] and e.get('homeScore')==r['full_home'] and e.get('awayScore')==r['full_away'] and bool(e.get('wallclock'))==r['wallclock_present']
        n+=1
result={'sample_reconstructed':True,'slim_made_rows_reconstructed':len(rows),'source_rechecked_games':verify_games,'source_rechecked_made_rows':n,'summary_fields_verified':checks}
(root/'shot_verification.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
