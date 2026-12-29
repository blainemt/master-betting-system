"""Same fixed selector/proper-score reports stratified by retained venue receipts."""
import os
for k in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS']:os.environ[k]='1'
import sys,json,sqlite3
from pathlib import Path
from collections import Counter
import pandas as pd
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from models.harness import norm_name
from scripts.matchup_E_eval import OUT,metrics,gain,selectors
TARGETS=['Kalshi','Dabble','DK Predictions','PrizePicks']
def canonical(s):
    t=(s or '').lower().replace(' ','')
    for token,label in [('kalshi','Kalshi'),('dabble','Dabble'),('prizepick','PrizePicks'),('draftking','DK Predictions')]:
        if token in t:return label
    if t.startswith('dk'):return 'DK Predictions'
    return 'unknown' if not t else 'other:'+str(s)
def key(r):return (r['league'],r['date'],r['player'],r['market'],r['line'],r['side'],r['capture'])
def main():
    sources=json.loads((OUT/'E_POSTED_INPUTS_WITH_OCT30.json').read_text())['rows'];lookup={key(r):r for r in sources};ids=sorted({int(r['id']) for r in sources if r.get('id') is not None});c=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True);venues={};c.execute('BEGIN')
    for at in range(0,len(ids),400):
        part=ids[at:at+400]
        venues.update({str(r[0]):r[1] for r in c.execute('select id,venue from pick_log where id in ('+','.join('?' for _ in part)+')',part)})
    c.close();(OUT/'E_VENUE_RECEIPTS.json').write_text(json.dumps(venues,indent=1));results={};counts={};joins={}
    for sport in ['nba','nhl','nfl','cfb']:
        df=pd.read_pickle(OUT/f'E_{sport.upper()}_SCORED.pkl.gz');df=df[df.cohort=='posted_saved_model'].copy();matched=[];excluded=Counter()
        for r in df.to_dict('records'):
            market={'shots':'player_shots_on_goal','pra':'player_points_rebounds_assists'}.get(r['stat'],'player_'+r['stat']);k=(sport,r['date'],norm_name(r['name']),market,r['line'],r['side'],r['capture']);s=lookup.get(k)
            if s is None or abs(s['p']-r['p'])>1e-9:excluded['source_identity_or_probability_not_exact']+=1;continue
            raw=venues.get(str(s['id']));r['source_id']=s['id'];r['venue_raw']=raw;r['venue']=canonical(raw);matched.append(r)
        frame=pd.DataFrame(matched);counts[sport]={v:0 for v in TARGETS};joins[sport]=dict(scored_model_rows=len(df),matched=len(frame),excluded=dict(excluded));results[sport]={}
        if frame.empty:continue
        for venue,z in frame.groupby('venue'):
            counts[sport][venue]=len(z);results[sport][venue]=dict(n=len(z),games=int(z.game.nunique()),dates=int(z.date.nunique()),gain=gain(z,'empirical_blend'),sides={s:dict(before=metrics(p,'p'),after=metrics(p,'empirical_blend')) for s,p in z.groupby('side')},selectors_rank_only=selectors(z,'p'),selectors_current85_pool=selectors(z[z.p>=.85].copy(),'p'),decision='NOT PROMOTED; retained same-venue pool is incomplete; official entry/void/payout rules and current-incumbent provenance not certified')
        frame.to_pickle(OUT/f'E_{sport.upper()}_PLATFORM_SCORED.pkl.gz')
    (OUT/'E_PLATFORM_RESULTS.json').write_text(json.dumps(dict(counts=counts,joins=joins,results=results,notes=['Same fixed probabilities/weight/leg counts; stratification is reporting only, no new fitted family.','Unknown/other sources not assigned a target platform.','CFB real references explicitly unissued; source-quote venue not certified, so no target-platform Model cohort.','Original contract dedup picked earliest receipt across venues, so even same-venue boards are incomplete.','Slates are statistical same-count all-hit tests; venue legality, payout, settlement/void/protection and executed-entry constraints are not replayed.']),indent=2,allow_nan=False));print('same-venue model counts',json.dumps(counts),flush=True)
if __name__=='__main__':main()
