import os,sys,json,hashlib
from pathlib import Path
import numpy as np,pandas as pd
IN=Path(os.environ.get('AGENT37_INPUT_DIR','.'));OUT=Path(os.environ.get('AGENT37_OUTPUT_DIR','.'))
OUT.mkdir(parents=True,exist_ok=True)
def find(n):
 h=sorted(IN.rglob(n))
 if not h:raise FileNotFoundError(n)
 return h[0]
sys.path.insert(0,str(find('afl18_convert.py').parent))
from afl18_convert import build_bets

D,audit=build_bets(find)
P=pd.read_parquet(find('previous18.parquet'))
assert len(D)>0
# Retain the frozen clean selections and exploratory independent-book selections.
D=D[D.selection.str.match(r'^all_pregame\|(overall|non_draftkings|draftkings|book_.+)\|clean$')].copy()
audit['unseen_contemporaneous_by_sport_market']={
 str(k):int(v) for k,v in D[(D.selection=='all_pregame|overall|clean')&(D.execution=='contemporaneous')].groupby(['sport','market']).size().items()}
# Ensure unseen games do not overlap previous games by sport and game id or season.
prev=set(zip(P.sport.astype(str),P.gid.astype(str)))
overlap=sum((str(s),str(g)) in prev for s,g in zip(D.sport,D.gid))
assert overlap==0,overlap
A=pd.concat([P,D],ignore_index=True)
for c in ['sport','gid','game_key','game_date','market','book','selection','execution','signal_id','cohort']:
 A[c]=A[c].astype(str)
assert (A.game_date>='2026-12-27').sum()==0
assert set(A.sport)<=set(['NBA','NFL','NHL','NCAAB','NCAAF','MLB'])
assert (A.t<A.canonical_start).all()
assert (np.isfinite(A.u)&(A.u<=A.t)&((A.t-A.u)<=600)).all()
assert not A.duplicated(['cohort','sport','gid','market','selection','execution']).any()
c=A.execution=='contemporaneous'
assert (A.loc[c,'line_lag']>=1-1e-8).all()
assert (A.loc[c,'edge']>=.03-1e-12).all()
assert (~A.loc[c,'anomaly'].astype(bool)).all()
assert (A.loc[~c,'t']>A.loc[~c,'signal_t']).all()

# Record signal-time probability for Kelly sizing, without using later information.
sig=A[c][['cohort','signal_id','sharp_p']].drop_duplicates(['cohort','signal_id']).rename(columns={'sharp_p':'signal_sharp_p'})
A=A.merge(sig,on=['cohort','signal_id'],how='left',validate='many_to_one')
A.to_parquet(OUT/'bets18.parquet',index=False,compression='zstd')
audit.update(new_rows=len(D),previous_rows=len(P),combined_rows=len(A),overlap_rows=overlap,
 max_game_date=str(A.game_date.max()),rows_ge_2026_12_27=int((A.game_date>='2026-12-27').sum()),
 unseen_max_game_date=str(D.game_date.max()))
(OUT/'stage18_audit.json').write_text(json.dumps(audit,indent=2,default=str))
print(json.dumps(audit,default=str))
