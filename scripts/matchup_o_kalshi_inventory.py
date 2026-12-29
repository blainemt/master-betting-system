"""Read-only direct Kalshi capture coverage; never substitute market price for Model."""
import json,sqlite3,re,unicodedata
from pathlib import Path
from datetime import datetime
from collections import Counter
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'research/loop_runs/matchup_2026-10-30'
def norm(s):return re.sub('[^a-z0-9]','',unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower())
def main():
    rows=json.load(open(OUT/'O_PREDICTIONS.json'));keys={}
    for r in rows:keys[(str(r['saved_event_id']),norm(r['player']),'player_'+r['stat'],float(r['line']))]=r
    c=sqlite3.connect('file:'+str(ROOT/'data/snapshots.db')+'?mode=ro',uri=True);c.row_factory=sqlite3.Row
    counts=Counter();seen=set();matched=set();stat=Counter();dates=Counter();examples=[]
    query="select event_id,start_utc,ticker,market,player,line,fetched_at from kalshi_ladder_snapshot where league='nhl' order by fetched_at,id"
    for rr in c.execute(query):
        r=dict(rr);counts['observations']+=1
        if not r['start_utc'] or not r['fetched_at']:counts['missing_start_or_receipt']+=1;continue
        if datetime.fromisoformat(r['fetched_at'].replace('Z','+00:00'))>=datetime.fromisoformat(r['start_utc'].replace('Z','+00:00')):counts['after_start']+=1;continue
        if r['ticker'] in seen:continue
        seen.add(r['ticker']);counts['unique_pregame_tickers']+=1;stat[r['market']]+=1;dates[r['start_utc'][:10]]+=1
        key=(str(r['event_id']),norm(r['player']),r['market'].removeprefix('PROP:'),r['line'])
        if key in keys:
            matched.add(key);counts['matched_unique_posted_contracts']+=1
            if len(examples)<20:examples.append(dict(ticker=r['ticker'],event_id=r['event_id'],player=r['player'],market=r['market'],line=r['line'],first_capture=r['fetched_at']))
        else:counts['no_exact_certified_incumbent_contract_in_primary']+=1
    c.close()
    matchrows=[r for r in rows if (str(r['saved_event_id']),norm(r['player']),'player_'+r['stat'],float(r['line'])) in matched]
    result=dict(counts=counts,markets=stat,utc_start_dates=dates,matched_primary_rows=len(matchrows),matched_games=len(set(r['gid'] for r in matchrows)),matched_pt_dates=sorted(set(r['date'] for r in matchrows)),examples=examples,limitation='Captured quote is not an issued model probability. Exact matches validate posted-strike coverage only; unmatched captures cannot be given a fake historical incumbent. No extra independent games are created by overlap.')
    import sys
    sys.path.insert(0,str(ROOT/'scripts'))
    from matchup_o_replay import metrics,gain
    import pandas as pd
    panels={}
    for file,names in [('O_PREDICTIONS.json',['position_shots','archetype_shots','position_points','rate_exposure','last_change','finisher_points']),('O_PBP_PREDICTIONS.json',['attempt_suppression','slot_archetype','pp_context'])]:
        z=pd.read_json(OUT/file,convert_dates=False)
        mask=[(str(int(r.saved_event_id)),norm(r.player),'player_'+r.stat,float(r.line)) in matched for _,r in z.iterrows()]
        z=z[mask]
        for name in names:
            a=z[abs(z[name]-z.incumbent)>1e-10];panels[name]={}
            for side,cohort in [('pooled',a),('over',a[a.side=='over']),('under',a[a.side=='under'])]:
                panels[name][side]=dict(before=metrics(cohort,'incumbent'),after=metrics(cohort,name),gain=gain(cohort,name))
    (OUT/'O_KALSHI_RESULTS.json').write_text(json.dumps(dict(candidates=panels,note='Direct Kalshi matched-strike subgroup, descriptive overlap, no extra games and no promotion'),indent=2,default=lambda x:int(x)))
    (OUT/'O_KALSHI_COVERAGE.json').write_text(json.dumps(result,indent=2))
    print(json.dumps({k:result[k] for k in ['counts','matched_primary_rows','matched_games','matched_pt_dates']}))
if __name__=='__main__':main()
