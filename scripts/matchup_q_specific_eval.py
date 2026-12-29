"""Supplemental preregistered public PBP CFB matchup diagnostics."""
import os
for name in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS']:os.environ[name]='1'
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import json,gc
import pandas as pd
import numpy as np
from scipy.special import expit,logit
from engine.matchup.cfb_specific import aggregate,build,GROUPS
from scripts.matchup_q_eval import fit_correction,score,OUT,write_real_receipt
from engine.matchup.cfb_replay import snapshot

def main():
    cache=ROOT/'data/raw/matchup_q'
    own=[];defense=[];players=[];coverage={}
    for season in [2023,2024,2025,2026]:
        a,b,c=aggregate(cache/f'play_by_play_{season}.parquet');own.append(a);defense.append(b);players.append(c)
        coverage[str(season)]={'team_games':len(a),'games':a.game_id.nunique(),'player_game_roles':len(c)};print('aggregate',season,coverage[str(season)],flush=True)
    a=pd.concat(own,ignore_index=True);b=pd.concat(defense,ignore_index=True);c=pd.concat(players,ignore_index=True);del own,defense,players;gc.collect()
    raw=ROOT/'data/raw/cfb';games=[json.loads(s) for s in (raw/'games.jsonl').open()];players=[json.loads(s) for s in (raw/'players.jsonl').open()]
    features=build(games,players,a,b,c);real_features=snapshot(games,players,build,a,b,c);real_features.to_pickle(cache/"specific_real_features.pkl.gz");del games,players,a,b,c;gc.collect()
    features.to_pickle(cache/'specific_features.pkl.gz');print('features',len(features),flush=True)
    assert (features.specific_asof.dropna()<features.loc[features.specific_asof.notna(),'date']).all()
    chosen=json.loads((ROOT/'models/v2/cfb/results.json').read_text())['markets'];rows=[]
    for s in (ROOT/'research/loop_runs/nflcfb_2026-10-30/C_PREDICTIONS.jsonl').open():
        r=json.loads(s)
        if r['market'] in ['player_rush_yds','player_pass_yds','player_reception_yds'] and r['family']==chosen[r['market']]['chosen'] and r['line_type']=='pseudo':rows.append(r)
    frame=pd.DataFrame(rows).merge(features,on=['event','player_id','market','date'],validate='one_to_one');del rows
    dates=pd.to_datetime(frame.date);frame['fold']=(dates-pd.to_timedelta(dates.dt.dayofweek,unit='D')).dt.strftime('%Y-%m-%d')
    real=pd.read_json(ROOT/'research/loop_runs/gap_register_2026-10-30/I_CFB_POSTED_ROWS.jsonl',lines=True,dtype={'game_id':str,'player_id':str},convert_dates=False).rename(columns={'game_id':'event'}).merge(real_features,on=['event','player_id','market','date'],validate='many_to_one')
    results={};fits=[]
    with (OUT/'Q_SPECIFIC_PREDICTIONS.jsonl').open('w') as sink:
        for market,mf in frame.groupby('market'):
            for group,cols in GROUPS.items():
                panels=[]
                for fold,test in mf[mf.season.isin([2025,2026])].groupby('fold',sort=True):
                    train=mf[mf.date<fold]
                    if len(train)<200:continue
                    delta=fit_correction(train,test,cols,fold)
                    rec=test[['event','date','season','player_id','market','y_binary','specific_asof']].copy();rec['p_baseline']=test.p.to_numpy();rec['p']=expit(logit(np.clip(test.p.to_numpy(),.001,.999))+delta);rec['train_max_date']=train.date.max();rec['group']=group;panels.append(rec)
                panel=pd.concat(panels,ignore_index=True)
                for season,part in panel.groupby('season'):
                    key=f'{market}/{group}/{season}/pseudo';results[key]=score(part)
                    print(key,results[key]['brier_gain'],flush=True)
                    for r in part.to_dict('records'):sink.write(json.dumps(r)+'\n')
                if market=='player_rush_yds':
                    train=mf[mf.date<'2026-09-14'];delta=fit_correction(train,real,cols,'2026-09-14')
                    rr=real[['event','date','truth']].rename(columns={'truth':'y_binary'}).copy();rr['p_baseline']=real.market_p.to_numpy();rr['p']=expit(logit(rr.p_baseline.to_numpy())+.1*delta)
                    write_real_receipt(real,rr,group,train.date.max())
                    results[f'{market}/{group}/2026/real_market']=score(rr)
                    fits.append(dict(group=group,train_max=train.date.max(),test_min=real.date.min(),n=len(rr)))
                    rr['p_baseline']=real.candidate.to_numpy();results[f'{market}/{group}/2026/real_GLM']=score(rr)
    (OUT/'Q_SPECIFIC_RESULTS.json').write_text(json.dumps(results,indent=2))
    (OUT/'Q_SPECIFIC_COVERAGE.json').write_text(json.dumps(dict(source=coverage,features=len(features),pseudo=len(frame),real=len(real),fits=fits,flags='All supplemental MATCHUP_Q_<group> flags default OFF; offline only',limitations=['Retrospective releases; source revisions not archived as originally published','Parsed air yards not independently charted','No EPA/WPA used; neutral-state raw-field success only']),indent=2))
    print('Q specific complete; no promotion',flush=True)
if __name__=='__main__':main()
