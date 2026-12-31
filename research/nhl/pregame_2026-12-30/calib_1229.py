import json,collections,numpy as np,pandas as pd
j=json.load(open('data/predictions/nhl_2026-12-29.json'));ps=j['players']
n=pd.read_pickle('research/nhl/goalie_features_cache/nhl_games.pkl');n=n[n.date.astype(str).str[:10]=='2026-12-29']
print('actual rows',len(n),'games',n.gameId.nunique())
act={int(r.playerId):r for r in n.itertuples()}
MK={'player_shots_on_goal':('sog',[1.5,2.5,3.5]),'player_points':('pts',[0.5,1.5]),'player_assists':('a',[0.5]),'player_goals':('g',[0.5])}
out={}
fa=collections.Counter()
for mk,(col,lines) in MK.items():
  pm=[];ac=[];
  for k,p in ps.items():
    m=p.get('markets',{}).get(mk);
    if not m:continue
    fa[m.get('features_asof')]+=1
    try:aid=int(p.get('athlete_id'))
    except:continue
    r=act.get(aid)
    if r is None or not (r.toi>0):continue
    pm.append(np.array(m['pmf']));ac.append(getattr(r,col))
  if not pm:continue
  ac=np.array(ac,float);mean=np.array([(np.arange(len(x))*x).sum() for x in pm])
  res=dict(n=len(ac),pred_mean=round(mean.mean(),3),act_mean=round(ac.mean(),3))
  for L in lines:
    po=np.array([x[int(np.ceil(L)):].sum() for x in pm]);y=(ac>L).astype(float)
    res[f'o{L}']=dict(pred=round(po.mean(),3),act=round(y.mean(),3),brier=round(((po-y)**2).mean(),4))
  out[mk]=res
print(json.dumps(out,indent=1));print('features_asof',fa.most_common(3))
json.dump(out,open('research/nhl/pregame_2026-12-30/calib_1229.json','w'),indent=1)
t=json.load(open('data/predictions/nhl_2026-12-30.json'));c=collections.Counter()
for p in t['players'].values():
  for m in p.get('markets',{}).values():c[(m.get('features_asof'),m.get('split_toi_fallback_used'))]+=1
print('today',t['generated'],c.most_common(4))
