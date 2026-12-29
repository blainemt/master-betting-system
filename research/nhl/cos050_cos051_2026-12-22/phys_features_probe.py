import pandas as pd, numpy as np, json
t=pd.read_pickle('phys_team_game_2026.pkl'); sz=pd.read_pickle('phys_team_size_2026.pkl')
t=t.merge(sz[['gid','team','D_wt','D_ht','F_wt']],on=['gid','team'],how='left')
G={g['id']:g for g in json.load(open('games_2026.json'))}
t['start']=[G[i]['startTimeUTC'] for i in t.gid]
t=t.sort_values(['team','start']).reset_index(drop=True)
t['date_d']=pd.to_datetime(t.date)
t['prev']=t.groupby('team').date_d.shift(1)
t['b2b']=((t.date_d-t.prev).dt.days==1).astype(int)
t['g4']=t.groupby('team').date_d.transform(lambda s: s)
# 3 in 4: games in prior 3 days >=2
def three(s):
    out=[]
    v=list(s)
    for i,d in enumerate(v):
        out.append(int(sum(1 for j in range(i) if 0<(d-v[j]).days<=3)>=2))
    return pd.Series(out,index=s.index)
t['three_in_four']=t.groupby('team').date_d.transform(three)
# opponent columns
opp=t[['gid','team','b2b','three_in_four','D_wt','hits_O','hits','pen_drawn','box_sog']].rename(columns=lambda c: 'opp_'+c if c not in ('gid',) else c).rename(columns={'team':'opp_team'})
t=t.merge(opp,left_on=['gid','opp'],right_on=['gid','opp_team'],how='left')
feats=['hits_O','hits','hits_D','pen_drawn','pen_taken','tk_O','gv_D_by_D','box_blockedShots','D_wt','F_wt']
for w in [10,15]:
    for f in feats:
        t[f'{f}_r{w}']=t.groupby('team')[f].transform(lambda s: s.shift(1).rolling(w,min_periods=5).mean())
    t[f'sog_for_r{w}']=t.groupby('team')['box_sog'].transform(lambda s: s.shift(1).rolling(w,min_periods=5).mean())
    t[f'sog_against_r{w}']=t.groupby('team')['opp_box_sog'].transform(lambda s: s.shift(1).rolling(w,min_periods=5).mean())
for f in feats:
    t[f'{f}_std']=t.groupby('team')[f].transform(lambda s: s.shift(1).expanding(min_periods=5).mean())
# opponent rolling: merge opp's own rolling values
roll_cols=[c for c in t.columns if c.endswith(('_r10','_r15','_std'))]
o=t[['gid','team']+roll_cols].rename(columns={'team':'opp_team2',**{c:'o_'+c for c in roll_cols}}).rename(columns={'opp_team':'opp_team2'})
t=t.merge(o,left_on=['gid','opp'],right_on=['gid','opp_team2'],how='left')
t['margin']=t.gf-t.ga
res={}
res['n_team_games']=len(t); res['b2b_share']=round(t.b2b.mean(),4); res['three_in_four_share']=round(t.three_in_four.mean(),4)
# persistence: corr of rolling prior with same-game value (does the lagged feature measure a stable trait)
pers={}
for f in feats:
    pers[f]=dict(r10_vs_game=round(t[f+'_r10'].corr(t[f]),3), std_vs_game=round(t[f+'_std'].corr(t[f]),3))
res['persistence']=pers
# predictive probes (team-game level, simple correlations with outcomes), leakage-free
probe={}
x=t.dropna(subset=['hits_O_r10','o_hits_O_r10'])
probe['n']=len(x)
probe['corr_team_ozone_hits_r10__team_SOG']=round(x.hits_O_r10.corr(x.box_sog),4)
probe['corr_opp_ozone_hits_r10__team_SOG(opp forecheck suppresses?)']=round(x.o_hits_O_r10.corr(x.box_sog),4)
probe['corr_team_hits_r10__team_SOG']=round(x.hits_r10.corr(x.box_sog),4)
probe['corr_team_pen_drawn_r10__team_SOG']=round(x.pen_drawn_r10.corr(x.box_sog),4)
probe['corr_opp_pen_drawn_r10__team_SOG']=round(x.o_pen_drawn_r10.corr(x.box_sog),4)
probe['corr_oppDweight_std__team_SOG']=round(x.o_D_wt_std.corr(x.box_sog),4)
probe['corr_teamFweight_minus_oppDweight__team_SOG']=round((x.F_wt_std-x.o_D_wt_std).corr(x.box_sog),4)
probe['corr_forecheck_diff(team_OzHITS - opp_OzHITS)_r10__margin']=round((x.hits_O_r10-x.o_hits_O_r10).corr(x.margin),4)
# team SOG when opponent on b2b, by opponent... by team's own forecheck tercile
x=x.copy()
x['fc_diff']=x.hits_O_r10-x.o_hits_O_r10
x['terc']=pd.qcut(x.fc_diff,3,labels=['low','mid','high'])
for b in [0,1]:
    for k,g in x[x.opp_b2b==b].groupby('terc',observed=True):
        probe[f'opp_b2b={b}|forecheck_diff_{k}']=dict(n=len(g),team_sog=round(g.box_sog.mean(),2),opp_sog=round(g.opp_box_sog.mean(),2),team_win=round((g.margin>0).mean(),3),team_plus15=round((g.margin>=-1).mean(),3))
for b in [0,1]:
    g=x[x.b2b==b]; probe[f'team_b2b={b}']=dict(n=len(g),team_sog=round(g.box_sog.mean(),2),opp_sog=round(g.opp_box_sog.mean(),2),team_win=round((g.margin>0).mean(),3))
# smaller D corps vs heavy forecheck opponent
x['opp_fc_hi']=x.o_hits_O_r10>x.o_hits_O_r10.median()
x['smallD']=x.D_wt_std<x.D_wt_std.quantile(1/3)
for a in [False,True]:
  for b in [False,True]:
    g=x[(x.smallD==a)&(x.opp_fc_hi==b)]
    probe[f'smallD={a}|opp_forecheck_hi={b}']=dict(n=len(g),team_sog=round(g.box_sog.mean(),2),opp_sog=round(g.opp_box_sog.mean(),2),margin=round(g.margin.mean(),3),team_plus15=round((g.margin>=-1).mean(),3))
res['probes']=probe
t.to_pickle('phys_team_game_features_2026.pkl')
json.dump(res,open('phys_features_probe_2026.json','w'),indent=1)
print(json.dumps(res,indent=1))
