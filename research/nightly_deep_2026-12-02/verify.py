"""Verify provenance, timestamps, production mapping, and fitted artifacts."""
import json,hashlib,sys,gzip
from pathlib import Path
import pandas as pd
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent;sys.path.insert(0,str(R))
from engine.alt_ladder import cal_prob
P=json.loads((R/'data/engine/alt_ladder_v1.json').read_text());g=pd.read_parquet(O/'joined.parquet');d=g[(g.date=='2026-12-01')&(g.horizon==60)&g.y.isin([0,1])].copy();f=pd.to_datetime(d.fetched_at,utc=True,format='ISO8601');s=pd.to_datetime(d.start_utc,utc=True,format='ISO8601');assert (f<=s-pd.Timedelta(minutes=60)).all();assert not d[['sport','gid','ticker','side']].duplicated().any()
assert all(abs(cal_prob(r.p,r.ask,r.sport,'GAME:'+r.market,P)-r.ask)<1e-12 for r in d.itertuples())
pairs=d.pivot_table(index=['sport','gid','ticker'],columns='side',values='y',aggfunc='first').dropna();assert ((pairs['yes']+pairs['no'])==1).all()
t=json.loads((O/'ticket_results.json').read_text());assert t['unique_sides']==len(t['graded'])==49;assert len({r['ticker'] for r in t['graded']})==49
z=json.loads((O/'frozen_refits.json').read_text());a=json.loads((O/'analysis_results.json').read_text())
for k in ['nba|SPREAD','nba|TOTAL','nhl|SPREAD','nhl|TOTAL','nba|high_prop','nfl|high_prop']:assert z['fits'][k]==a['fits'][k]
with gzip.open(O/'cbb_prereg_receipts.json.gz','rt') as q:c=json.load(q)
freeze=pd.Timestamp('2026-12-01T01:09:00-08:00');cr=pd.DataFrame(c['graded']);assert len(cr)==1739 and not cr.ticker.duplicated().any();assert (pd.to_datetime(cr.observed_at,utc=True)<pd.to_datetime(cr.start_utc,utc=True)).all();assert (pd.to_datetime(cr.observed_at,utc=True)>freeze).all();assert (pd.to_datetime(cr.settlement_ts,utc=True)>freeze).all()
e=json.loads((O/'experiment_results.json').read_text());v=pd.read_csv(O/'experiment_predictions.csv');assert e['status']=='complete_exposed' and e['chronological']['games']==len(v);assert len(set(v.game_id))==len(v);assert len(e['chronological']['coefficients'])==e['chronological']['dates']
rec={'recorder_sides':len(d),'opposite_side_pairs':len(pairs),'ticket_sides':len(t['graded']),'cbb_shadow_sides':len(cr),'cbb_shadow_games':int(cr.game.nunique()),'experiment_scored_games':len(v),'checks':'pass','joined_sha256':hashlib.sha256((O/'joined.parquet').read_bytes()).hexdigest(),'limits':'Timestamp and complement checks cannot prove historical forecast custody or contract semantics.'};(O/'verification.json').write_text(json.dumps(rec,indent=2)+'\n');print(json.dumps(rec,indent=2))
