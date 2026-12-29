"""Supplemental real CFB strikes; retrospective model/market references ONLY."""
import sys,json,math
from pathlib import Path
from collections import Counter
from datetime import datetime,date,timedelta
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from engine.matchup.early_clinch import Profile,GROUPS,rank_score
from scripts.matchup_E_eval import OUT,RAW,metrics,gain,selectors

def main():
    src=ROOT/'research/loop_runs/gap_register_2026-10-30/I_CFB_POSTED_ROWS.jsonl';games={str(g['event']):g for g in map(json.loads,(ROOT/'data/raw/cfb/games.jsonl').open())}
    panel=pd.read_pickle(RAW/'cfb_panel.pkl.gz');allrows=panel.to_dict('records');actual={(r['game'],r['player'],r['stat']):r for r in allrows};rows=[];excluded=Counter()
    for raw in map(json.loads,src.open()):
        k=(str(raw['game_id']),str(raw['player_id']),raw['market'].removeprefix('player_'));box=actual.get(k);g=games.get(k[0])
        if not box or not g:excluded['PBP_or_game_missing']+=1;continue
        capture=datetime.fromisoformat(raw['source_quote_at'].replace('Z','+00:00'));start=datetime.fromisoformat(g['kickoff'].replace('Z','+00:00'))
        if capture>=start:excluded['not_pregame']+=1;continue
        cut=min(raw['date'],capture.astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat());line=raw['strike'];y=int(box['full']>line)
        if box['full']==line or y!=raw['truth']:excluded['PBP_grade_disagreement_or_push']+=1;continue
        if raw['train_max_date']>=cut or raw['features_asof']>=cut:excluded['reconstructed_reference_not_earlier']+=1;continue
        own=[r for r in allrows if r['player']==k[1] and r['stat']==k[2] and r['date']<cut];prior=[r for r in allrows if r['stat']==k[2] and 0<(date.fromisoformat(cut)-date.fromisoformat(r['date'])).days<=365];prior=[prior[i] for i in np.linspace(0,len(prior)-1,min(256,len(prior)),dtype=int)] if prior else []
        pf=Profile(own,prior,cut,3,15);d=pf.predict(line,'over')
        if d is None:excluded['insufficient_own_history']+=1;continue
        for cohort,p in [('posted_reconstructed_model',raw['incumbent']),('posted_market_reference',raw['market_p'])]:
            r=dict(sport='cfb',date=raw['date'],cut=cut,game=k[0],player=k[1],name=box['name'],stat=k[2],side='over',line=line,p=p,y=y,cohort=cohort,early=d['checkpoint'][1],half=box['cp'][1],safe_half=d['half_safe'],late_bust=d['late_bust'] if d['late_bust'] is not None else 1.,actual=box['full'],features_asof=d['features_asof'],empirical=d['empirical'],cp_pred=d['checkpoint'],q1=box['cp'][0],q3=box['cp'][2],capture=raw['source_quote_at'],issued_pregame=False,admitted_to_picks=False)
            r['empirical_blend']=.75*p+.25*d['empirical'];r['combined']=p;rows.append(r)
    df=pd.DataFrame(rows);df.to_pickle(OUT/'E_CFB_POSTED_SCORED.pkl.gz');results={}
    for cohort,z in df.groupby('cohort'):
        results[cohort+'/empirical_blend']=dict(n=len(z),affected_n=len(z),gain=gain(z,'empirical_blend'),sides={'over':dict(before=metrics(z,'p'),after=metrics(z,'empirical_blend'),gain=gain(z,'empirical_blend'))},decision='NOT PROMOTED; exploratory real strikes, reconstructed unissued incumbent / market reference; no Less quotes fabricated')
        results[cohort+'/selectors_rank_only']=selectors(z,'p')
    (OUT/'E_CFB_POSTED_RESULTS.json').write_text(json.dumps(results,indent=2,allow_nan=False));(OUT/'E_CFB_POSTED_JOIN.json').write_text(json.dumps(dict(source=str(src.relative_to(ROOT)),source_rows=sum(1 for _ in src.open()),scored_rows=len(df),exclusions=dict(excluded),provenance='real posted More strikes; original references explicitly not issued pregame and not admitted; retrospective diagnostics only'),indent=2));print('CFB real-strike supplement',len(df),dict(excluded),flush=True)
if __name__=='__main__':main()
