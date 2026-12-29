import pandas as pd, numpy as np, re, unicodedata
def norm(s):
    s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower()
    s=re.sub(r"[^a-z ]","",s); s=re.sub(r"\b(jr|sr|ii|iii|iv|v)\b","",s); return " ".join(s.split())
U=pd.read_pickle('/tmp/cos065_Ud.pkl')
U['src']=np.select([U.venue=='Kalshi combo', U.venue.str.contains('Dabble')],['combo','dabble'],'picklog_other')
U['mt']=U.mtype.replace({'reception_yds':'rec_yds'})
mc={'receptions':'l_receptions','rec_yds':'l_receiving_yards','rush_yds':'l_rushing_yards','pass_yds':'l_passing_yards'}
U['lmean']=[getattr(r,mc[r.mt]) if r.mt in mc else np.nan for r in U.itertuples()]
U['cush_yes']=(U.lmean-U.line)/U.lmean.replace(0,np.nan)
U['cush_no']=(U.line-U.lmean)/U.lmean.replace(0,np.nan)
I=pd.read_csv('/workspace/nfl_cos050_051/raw/injuries_2026.csv'); I['k']=I.full_name.map(norm); I=I.drop_duplicates(['k','week'],keep='last')
U['k']=U.player.map(norm)
U=U.merge(I[['k','week','report_status','practice_status']],on=['k','week'],how='left')
U['tag']=U.report_status.fillna('none')
U.to_pickle('/tmp/cos065_Uf.pkl')
def hr(x):
    return f'{int(x.y.sum())}/{len(x)} = {x.y.mean():.1%}' if len(x) else '0/0'
out=[]
def rule(rid,S,mask,desc):
    mask=pd.Series(mask,index=S.index).fillna(False).astype(bool)
    e=S[mask]; k=S[~mask]
    line=f'{rid}: {desc}\n    base {hr(S)} | EXCLUDED {hr(e)} (busts {int((e.y==0).sum())}) | KEPT {hr(k)} (busts {int((k.y==0).sum())})'
    print(line); out.append(line)
props=['rec_yds','receptions','rush_yds','pass_yds']
print(U.groupby(['src','side']).agg(n=('y','size'),hit=('y','mean')).round(3))
Y=U[(U.side=='YES')&U.mt.isin(props)].copy()
print('=== YES', hr(Y), 'distinct player-games', Y.groupby(['game_id','k']).ngroups)
rule('Y1',Y,Y.team_spread>=10,'YES prop & team favored by >=10 (closing spread)')
rule('Y2',Y,Y.mt.isin(['rec_yds','receptions'])&(Y.l3_snap<0.70),'YES receiving & prior-3 snap share < 0.70')
rule('Y3',Y,(Y.mt=='rush_yds')&(Y.l3_snap<0.55),'YES rush yds & prior-3 snap share < 0.55')
rule('Y4',Y,(Y.ask<0.80),'YES & side market/ask < 0.80 (only model >= 0.80)')
rule('Y5',Y,(Y.mp-Y.ask)>0.10,'YES & model - market > 10 pts')
rule('Y6',Y,Y.mt.isin(['rec_yds','receptions'])&(Y.l_zero_rec>=0.10),'YES receiving & lagged zero-catch game rate >= 10%')
rule('Y7',Y,Y.cush_yes<0.5,'YES & cushion (lag mean - line)/lag mean < 0.50')
rule('Y8',Y,Y.mt.isin(['rec_yds','receptions'])&(Y.l_targets<4.5),'YES receiving & lagged targets/game < 4.5')
rule('Ydiag',Y,(Y.offense_pct<0.5*Y.l3_snap),'POSTGAME: snap < 50% of prior-3')
N=U[U.side=='NO'].copy(); NK=N[N.src!='dabble']
print('=== NO kalshi-alt', hr(NK))
NP=NK[NK.mt.isin(props)]
rule('N1',NP, NP.cush_no<0.5, 'NO alt yardage/reception & (line - lagged mean)/lagged mean < 0.50')
for mt in props:
    S=NK[NK.mt==mt]; rule('N1-'+mt,S,S.cush_no<0.5,'  '+mt)
rule('N2',NP, NP.ask<0.85, 'NO alt yardage/reception & side ask < 0.85')
rule('N2b',NP, NP.ask<0.80, 'NO alt yardage/reception & side ask < 0.80')
S=NK[NK.mt=='rec_yds']; rule('N3',S,S.l_adot>=12,'NO rec yds alt & lagged aDOT >= 12')
S=NK[NK.mt=='anytime_td']; print('ATD NO',hr(S)); rule('N4',S,S.ask<0.85,'NO anytime TD & NO ask < 0.85')
rule('N5',NK,NK.tag=='Questionable','NO kalshi & Questionable on weekly report')
rule('N6',NP,NP.team_spread<=-7,'NO alt & team dog by 7+')
ND=N[N.src=='dabble']
print('=== NO dabble main', hr(ND))
rule('D1',ND,ND.mt=='rec_yds','Dabble NO reception_yds main line')
rule('D2',ND,ND.bug,'Dabble NO served in stale-snap window')
rule('D3',ND,ND.mt.isin(['rec_yds','rush_yds']),'Dabble NO rec_yds or rush_yds')
rule('D4',ND,(ND.mp-ND.ask)>0.30,'Dabble NO & model - market > 30 pts')
rule('D5',ND,ND.tag=='Questionable','Dabble NO & Questionable')
B=NK[(NK.y==0)]
print('\nNO kalshi busts by type', B.mt.value_counts().to_dict())
r=B[B.mt=='rec_yds']; print('rec_yds NO busts',len(r),'max catch>=25',int((r.max_rec>=25).sum()),'>=40',int((r.max_rec>=40).sum()), 'removed-longest flips', int(((r.receiving_yards-r.max_rec)<=r.line).sum()))
r=B[B.mt=='rush_yds']; print('rush NO busts',len(r),'max run>=20',int((r.max_rush>=20).sum()),'removed longest flips',int(((r.rushing_yards-r.max_rush)<=r.line).sum()))
YB=Y[Y.y==0]; rr=YB[YB.mt.isin(['rec_yds','receptions'])]
print('YES busts',len(YB),'rec',len(rr),'<=1 catch',int((rr.receptions<=1).sum()),'0 catches',int((rr.receptions==0).sum()),'rush',int((YB.mt=='rush_yds').sum()),'pass',int((YB.mt=='pass_yds').sum()))
print('YES rush busts l3 snap', YB[YB.mt=='rush_yds'].l3_snap.round(2).tolist())
print('YES busts team fav>=10', int((YB.team_spread>=10).sum()))
open('research/nfl_specialist/cos065_work/rules_out.txt','w').write('\n'.join(out))
