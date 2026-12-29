"""Join NFL 80%+ (and all) Dabble legs to free nflverse 2026 weekly stats / snap counts / injury reports
(downloaded to /tmp/nflv from github.com/nflverse/nflverse-data releases) using PRIOR weeks only, and test
whether simple pre-game role signals separate hits from misses. Rules are fixed a priori (no fitted params)."""
import pandas as pd, numpy as np, re, unicodedata
D=pd.read_pickle('/tmp/nfl_audit_D.pkl')
S=pd.read_csv('/tmp/nflv/stats_week_2026.csv',low_memory=False)
N=pd.read_csv('/tmp/nflv/snap_2026.csv'); I=pd.read_csv('/tmp/nflv/injuries_2026.csv')
def norm(s):
    s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower()
    s=re.sub(r'[^a-z ]','',s); s=re.sub(r'\b(jr|sr|ii|iii|iv|v)\b','',s); return ' '.join(s.split())
S['k']=S.player_display_name.map(norm); N['k']=N.player.map(norm); I['k']=I.full_name.map(norm); D['k']=D.player.map(norm)
sun=pd.to_datetime(D.week); D['nflweek']=((sun-pd.Timestamp('2026-09-13')).dt.days//7+1).astype(int)
col={'receptions':'receptions','reception_yds':'receiving_yards','rush_yds':'rushing_yards','pass_yds':'passing_yards','PROP:targets6':'targets','pass_tds':'passing_tds','pass_attempts':'attempts'}
D['scol']=D.mtype.map(col)
# verify week mapping: actual should equal nflverse stat in the same week
chk=[]
for r in D.itertuples():
    x=S[(S.k==r.k)&(S.week==r.nflweek)]
    if len(x) and isinstance(r.scol,str): chk.append(float(x[r.scol].iloc[0])==float(r.actual))
print('week-mapping check: matched rows',len(chk),'exact actual match share',round(np.mean(chk),3))
def feats(r):
    p=S[(S.k==r.k)&(S.week<r.nflweek)].sort_values('week')
    sn=N[(N.k==r.k)&(N.week<r.nflweek)].sort_values('week')
    inj=I[(I.k==r.k)&(I.week==r.nflweek)]
    o={'gp':len(p)}
    if isinstance(r.scol,str) and len(p):
        o['szn_avg']=p[r.scol].mean(); o['l3_avg']=p[r.scol].tail(3).mean(); o['last']=p[r.scol].iloc[-1]
        o['l3_tshare']=p.target_share.tail(3).mean(); o['szn_tshare']=p.target_share.mean()
    if len(sn): o['l3_snap']=sn.offense_pct.tail(3).mean(); o['last_snap']=sn.offense_pct.iloc[-1]; o['szn_snap']=sn.offense_pct.mean()
    o['inj_status']=inj.report_status.iloc[0] if len(inj) and pd.notna(inj.report_status.iloc[0]) else 'none'
    o['fri_practice']=inj.practice_status.iloc[0] if len(inj) else 'none'
    return pd.Series(o)
F=pd.concat([D,D.apply(feats,axis=1)],axis=1)
side=np.where(F.selection=='over',1,-1)
F['szn_vs_line']=side*(F.szn_avg-F.line)   # >0 season average supports the side
F['l3_vs_line']=side*(F.l3_avg-F.line)
F['proj_vs_szn']=F.projected_stat/F.szn_avg
F.to_pickle('/tmp/nfl_audit_F.pkl')
H=F[F.model_prob>=.8].copy()
print('80%+ legs matched to nflverse history:',int((H.gp>0).sum()),'of',len(H))
def tab(x,by): return x.groupby(by).agg(n=('y','size'),hit=('y','mean'),model=('model_prob','mean'),mkt=('mkt_p','mean')).round(3)
H['szn_supports']=np.select([H.szn_avg.isna(),H.szn_vs_line>0],['no history','season avg supports side'],'season avg AGAINST side')
H['l3_supports']=np.select([H.l3_avg.isna(),H.l3_vs_line>0],['no history','last-3 supports side'],'last-3 AGAINST side')
H['proj_band']=pd.cut(H.proj_vs_szn,[0,.5,.75,1.0,10]).astype(str)
H['snap_trend']=np.select([H.l3_snap.isna(),H.last_snap<H.szn_snap-0.10,H.last_snap>H.szn_snap+0.10],['no snaps','last snap% down >10pts','last snap% up >10pts'],'stable')
out={}
for c in ['szn_supports','l3_supports','proj_band','snap_trend','inj_status']:
    t=tab(H,c); print('\n80%+ by',c); print(t); out[c]=t
U=F[F.selection=='under'].copy()
U['szn_supports']=np.select([U.szn_avg.isna(),U.szn_vs_line>0],['no history','season avg supports under'],'season avg AGAINST under')
print('\nALL under legs by season-avg support'); t=tab(U,'szn_supports'); print(t); out['all_under_szn']=t
# early/late stability for the a-priori rule "veto 80%+ under when season avg >= line"
H['late']=np.where(H.week>='2026-11-22','Nov22+','before Nov22')
t=H.groupby(['late','szn_supports']).agg(n=('y','size'),hit=('y','mean')).round(3); print(t); out['szn_by_period']=t
for thr in [.7,.8]:
    X=F[F.model_prob>=thr].copy(); X['l3']=np.select([X.l3_avg.isna(),X.l3_vs_line>0],['no history','last-3 supports side'],'last-3 AGAINST side')
    X['period']=np.where(X.week>='2026-11-22','Nov22+','before Nov22')
    t=X.groupby(['period','l3']).agg(n=('y','size'),hit=('y','mean'),model=('model_prob','mean'),mkt=('mkt_p','mean')).round(3); print('\nmodel>=',thr,'last-3 support by period'); print(t); out[f'l3_by_period_model{thr}']=t
    t=X.groupby(['selection','l3']).agg(n=('y','size'),hit=('y','mean')).round(3); print(t); out[f'l3_by_side_model{thr}']=t
with open('research/nfl_specialist/audit_out/role_signals.md','w') as f:
    for k,v in out.items(): f.write(f'\n### {k}\n\n'+v.to_string()+'\n')
H[['pt','player','mtype','selection','line','model_prob','mkt_p','projected_stat','gp','szn_avg','l3_avg','l3_tshare','l3_snap','last_snap','inj_status','actual','result']].sort_values(['result','model_prob'],ascending=[True,False]).round(3).to_csv('research/nfl_specialist/audit_out/dabble_80plus_legs_with_role.csv',index=False)
