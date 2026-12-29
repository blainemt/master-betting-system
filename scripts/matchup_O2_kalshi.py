"""Read-only direct posted-strike coverage; never call authenticated APIs."""
import os,sys,json,sqlite3
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
from pathlib import Path
from datetime import datetime
from collections import Counter
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'scripts')]
from matchup_o_kalshi_inventory import norm
from matchup_O2_replay import OUT,metrics,bootstrap
from engine.matchup.nhl_O2_features import NAMES
import pandas as pd

def stamp(v):return datetime.fromisoformat(v.replace('Z','+00:00'))
def main():
    df=pd.read_json(OUT/'O2_PREDICTIONS.json',convert_dates=False);first={};counts=Counter()
    c=sqlite3.connect('file:'+str(ROOT/'data/snapshots.db')+'?mode=ro',uri=True);c.row_factory=sqlite3.Row
    try:
        for rr in c.execute("select event_id,start_utc,ticker,market,player,line,fetched_at from kalshi_ladder_snapshot where league='nhl'"):
            r=dict(rr);counts['observations']+=1
            if not r['start_utc'] or not r['fetched_at']:counts['missing_start_or_receipt']+=1;continue
            if stamp(r['fetched_at'])>=stamp(r['start_utc']):counts['after_start']+=1;continue
            key=(str(r['event_id']),norm(r['player']),r['market'].removeprefix('PROP:'),r['line'])
            at=stamp(r['fetched_at'])
            if key not in first or at<first[key]:first[key]=at
    finally:c.close()
    masks={'any_pregame_overlap':[],'available_by_model_capture':[]}
    for r in df.to_dict('records'):
        key=(str(int(r['saved_event_id'])),norm(r['player']),'player_'+r['stat'],float(r['line']))
        at=first.get(key);masks['any_pregame_overlap'].append(at is not None);masks['available_by_model_capture'].append(at is not None and at<=stamp(r['capture']))
    results={};coverage={}
    for label,mask in masks.items():
        z=df[mask];coverage[label]=dict(rows=len(z),games=int(z.gid.nunique()),dates=int(z.date.nunique()),stats=z.stat.value_counts().to_dict())
        results[label]={}
        for name in NAMES:
            a=z[abs(z[name]-z.incumbent)>1e-10];results[label][name]={side:dict(before=metrics(cohort,'incumbent'),after=metrics(cohort,name),gain=bootstrap(cohort,name)) for side,cohort in [('pooled',a),('over',a[a.side=='over']),('under',a[a.side=='under'])]}
    (OUT/'O2_KALSHI_RESULTS.json').write_text(json.dumps(dict(coverage=coverage,counts=dict(counts),candidates=results,label='Exact posted-strike overlap; only available_by_model_capture establishes direct quote visibility by original decision. No new games; other served-route certification absent.'),indent=2,default=int))
    print('O2 Kalshi coverage',coverage,flush=True)
if __name__=='__main__':main()
