import json,re,unicodedata,collections
from pathlib import Path
import pandas as pd,numpy as np
R=Path('/workspace/master-betting');F=R/'research/agent37_fleet';J=F/'jobs';W=J/'afl18_work'
MAX='2026-12-26'
AL=json.load(open(J/'afl15_inputs/team_aliases.json'))['alias']
AL['MLB'].update({'cleveland indians':'CLE','oakland a s':'ATH','oakland as':'ATH','los angeles angels of anaheim':'LAA','oak':'ATH'})
AL['NHL'].update({'utah hockey club':'UTA','utah mammoth':'UTA'})

def norm(x):
 x=unicodedata.normalize('NFKD',str(x)).encode('ascii','ignore').decode().lower()
 x=x.replace('&',' and ').replace("'",'')
 return re.sub(r'[^a-z0-9]+',' ',x).strip()
def canon(sp,x):return AL.get(sp,{}).get(norm(x))
def iso(t):return pd.Timestamp(t,unit='s',tz='UTC').strftime('%Y-%m-%dT%H:%M:%SZ')

def main():
 S=pd.read_parquet(W/'public_scores.parquet')
 S['home_name']=S.home;S['away_name']=S.away
 S['home']=[canon(s,x) for s,x in zip(S.sport,S.home)]
 S['away']=[canon(s,x) for s,x in zip(S.sport,S.away)]
 S=S[S.home.notna()&S.away.notna()].copy()
 target=((S.sport.isin(['NBA','NHL']))&S.season.isin([2021,2022,2023]))|((S.sport=='MLB')&S.season.between(2022,2026))
 S=S[target].copy()
 S['start']=pd.to_datetime(S.start_utc,utc=True,format='mixed').map(lambda x:x.timestamp())
 # Cross-check against local final scores.
 L=pd.read_parquet(W/'scores.parquet')
 L['home']=[canon(s,x) for s,x in zip(L.sport,L.home)];L['away']=[canon(s,x) for s,x in zip(L.sport,L.away)]
 B=pd.read_parquet(R/'research/freebuff_runs/gh003_work/gh003_sbr_odds_store.parquet',columns=['sport','game_date','away_team','home_team','away_score','home_score'],filters=[('game_date','<=',20261226)])
 B=B[B.sport.isin(['nba','nhl'])].copy()
 nick={}
 for sp in ['NBA','NHL']:
  for name,c in AL[sp].items():
   if ' ' in name:nick[(sp,name.split()[-1])]=c
  nick[(sp,'trail blazers')]='POR'
 def nk(sp,x):
  n=norm(x);return canon(sp,x) or nick.get((sp,n)) or nick.get((sp,n.split()[-1] if n else ''))
 B2=pd.DataFrame(dict(sport=B.sport.str.upper(),game_date=pd.to_datetime(B.game_date.astype(str),format='%Y%m%d').dt.strftime('%Y-%m-%d'),
   home=[nk(s.upper(),x) for s,x in zip(B.sport,B.home_team)],away=[nk(s.upper(),x) for s,x in zip(B.sport,B.away_team)],hs=B.home_score,away_score=B.away_score))
 L=pd.concat([L[['sport','game_date','home','away','hs','away_score']],B2],ignore_index=True)
 keys=['sport','game_date','home','away']
 Lu=L[~L.duplicated(keys,keep=False)]
 Su=S[~S.duplicated(keys,keep=False)]
 m=Su.merge(Lu,on=keys,suffixes=('','_local'))
 mismatch=(m.hs!=m.hs_local)|(m.away_score!=m.away_score_local)
 print('local crosscheck',len(m),'mismatches',int(mismatch.sum()))
 if mismatch.any():print(m[mismatch].head(10).to_string())

 E=pd.read_parquet(W/'previous_events.parquet')
 seen=set()
 for r in E.itertuples():
  if r.sport in ['NBA','NHL','MLB']:
   seen.add((r.sport,str(r.game_date)[:10]))
 # Exclude probe dates as previously observed.
 seen.update({('MLB','2026-09-20'),('MLB','2026-10-28')})
 S=S[[ (s,d) not in seen for s,d in zip(S.sport,S.game_date)]].copy()

 counts={('NBA',2021):110,('NBA',2022):110,('NBA',2023):110,
         ('NHL',2021):110,('NHL',2022):110,('NHL',2023):110,
         ('MLB',2022):88,('MLB',2023):88,('MLB',2024):88,('MLB',2025):88,('MLB',2026):88}
 plan=[];requests=[];inventory=[]
 for (sp,se),g in S.groupby(['sport','season']):
  days=[]
  for date,z in g.groupby('game_date'):
   if len(z)<3:continue
   starts=np.sort(z.start.to_numpy(float))
   # Anchor on the first game of the largest contiguous group is unnecessary.
   # Use the earliest start that leaves at least 80% of the slate unstarted,
   # choosing among actual start times to maximize games covered by all snapshots.
   best=None
   for anchor in np.unique(starts):
    close=anchor-10*60
    early=anchor-7*3600
    covered=int((starts>close+300).sum())
    # Prefer earliest anchor among those covering >=80%; later anchors lose games.
    if covered>=math_ceil(.8*len(starts)):
     best=anchor
   if best is None:best=starts[0]
   early=float(np.floor((best-7*3600)/300)*300)
   delayed=early+3600
   close=float(np.floor((best-10*60)/300)*300)
   if not(early<delayed<close):continue
   if iso(close)[:10]>MAX:continue
   days.append(dict(sport=sp,season=int(se),game_date=date,games=int(len(z)),early=early,delayed=delayed,close=close,
                    covered=int((starts>close).sum())))
  n=min(counts[(sp,int(se))],len(days))
  idx=np.unique(np.linspace(0,len(days)-1,n).round().astype(int)) if n else []
  chosen=[days[i] for i in idx]
  plan.extend(chosen)
  inventory.append(dict(sport=sp,season=int(se),graded_games=int(len(g)),graded_days=int(g.game_date.nunique()),eligible_unseen_days=len(days),selected_days=len(chosen)))
  for d in chosen:
   for ph in ['early','delayed','close']:
    requests.append(dict(sport=sp,season=int(se),game_date=d['game_date'],phase=ph,date=iso(d[ph])))

 selected={(d['sport'],d['game_date']) for d in plan}
 G=S[[ (s,d) in selected for s,d in zip(S.sport,S.game_date)]].copy()
 assert (G.game_date>='2026-12-27').sum()==0
 G=G.sort_values(['sport','game_date','start','gid']).reset_index(drop=True)
 G.to_parquet(W/'planned_scores.parquet',index=False,compression='zstd')
 json.dump(dict(slates=plan,requests=requests),open(W/'fetch_plan.json','w'),indent=1)
 inv=dict(existing_odds_api=dict(NBA='2024-10-22 through 2026-12-26',NHL='2024-10-04 through 2026-12-26',MLB='No historical game-snapshot archive; isolated probes on 2026-09-20 and 2026-10-28 excluded. Local MLB panel contains some soft-book totals for 2023-2025, previously used for other analyses.'),
   local_scores='NBA/NHL 2021 SBR; NBA/NHL 2023 onward local game files; MLB 2023-2025 local panel. Missing NBA/NHL 2022 and MLB 2022/2026 filled from free public ESPN and MLB StatsAPI.',
   crosscheck=dict(matched_games=int(len(m)),mismatches=int(mismatch.sum())),
   seasons=inventory,selected_slates=len(plan),selected_games=len(G),requests=len(requests),expected_credits=len(requests)*20)
 json.dump(inv,open(W/'inventory.json','w'),indent=2)
 print(json.dumps(inv,indent=2))
 P=pd.DataFrame(plan);print('coverage',P.covered.sum(),P.games.sum())

def math_ceil(x):return int(np.ceil(x))
if __name__=='__main__':main()
