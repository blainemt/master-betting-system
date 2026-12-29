import pandas as pd, numpy as np
U=pd.read_pickle('/tmp/cos065_U4.pkl')
U['src']=np.select([U.venue=='Kalshi combo', U.venue.str.contains('Dabble')],['combo','dabble'],'picklog_other')
U['mt']=U.mtype.replace({'reception_yds':'rec_yds'})
def hr(x):
    return f'{int(x.y.sum())}/{len(x)} = {x.y.mean():.1%}' if len(x) else '0/0'
out=[]
def rule(rid,S,mask,desc):
    mask=pd.Series(mask,index=S.index).fillna(False).astype(bool)
    e=S[mask]; k=S[~mask]
    line=f'{rid}: {desc}\n    base {hr(S)} | EXCLUDED {hr(e)} (busts {int((e.y==0).sum())}) | KEPT {hr(k)} (busts {int((k.y==0).sum())})'
    print(line); out.append(line)
props=['rec_yds','receptions','rush_yds','pass_yds']
Y=U[(U.side=='YES')&U.mt.isin(props)].copy()
print('=== YES'); 
rule('Y1',Y,Y.team_spread>=10,'YES prop & team favored by >=10 (closing spread)')
rule('Y2',Y,Y.mt.isin(['rec_yds','receptions'])&(Y.l3_snap<0.70),'YES receiving & prior-3 snap share < 0.70')
rule('Y3',Y,(Y.mt=='rush_yds')&(Y.offense_pct.notna())&(Y.l3_snap<0.55),'YES rush yds & prior-3 snap share < 0.55')
rule('Y4',Y,(Y.ask<0.80),'YES & side market/ask < 0.80 (model alone >= 0.80)')
rule('Y5',Y,(Y.mp-Y.ask)>0.10,'YES & model - market > 10 pts')
rule('Y6',Y,Y.mt.isin(['rec_yds','receptions'])&(Y.l_zero_rec>=0.10),'YES receiving & lagged zero-catch game rate >= 10%')
# postgame diag
rule('Ydiag',Y,(Y.offense_pct<0.5*Y.l3_snap),'POSTGAME: snap < 50% of prior-3')
print(Y.assign(sdrop=Y.offense_pct<0.5*Y.l3_snap).groupby('y').sdrop.agg(['sum','size']))
N=U[U.side=='NO'].copy(); NK=N[N.src!='dabble']
print('=== NO kalshi-alt')
rule('N1',NK[NK.mt.isin(props)], NK[NK.mt.isin(props)].cush_no<0.5, 'NO alt yardage/reception & (line - lagged mean)/lagged mean < 0.50')
for mt in props:
    S=NK[NK.mt==mt]; rule('N1-'+mt,S,S.cush_no<0.5,'  '+mt)
rule('N2',NK[NK.mt.isin(props)], NK[NK.mt.isin(props)].ask<0.85, 'NO alt & side ask < 0.85')
S=NK[NK.mt=='rec_yds']; rule('N3',S,S.l_adot>=12,'NO rec yds alt & lagged aDOT >= 12')
S=NK[NK.mt=='anytime_td']; rule('N4',S,S.ask<0.85,'NO anytime TD & NO ask < 0.85')
rule('N5',NK,NK.tag=='Questionable','NO & Questionable on weekly report')
ND=N[N.src=='dabble']
print('=== NO dabble main')
rule('D1',ND,ND.mt=='rec_yds','Dabble NO reception_yds main line')
rule('D2',ND,ND.bug,'Dabble NO served in stale-snap window')
rule('D3',ND,ND.lmean>ND.line,'Dabble NO & lagged mean > line')
rule('D4',ND,(ND.mp-ND.ask)>0.30,'Dabble NO & model - market > 30 pts')
# bust dissection NO rec yds alts
B=NK[(NK.y==0)]
print('\nNO kalshi busts by type', B.mt.value_counts().to_dict())
r=B[B.mt=='rec_yds']; print('rec_yds NO busts',len(r),'with max catch>=25',int((r.max_rec>=25).sum()),'>=40',int((r.max_rec>=40).sum()), 'removed-longest flips', int(((r.receiving_yards-r.max_rec)<=r.line).sum()))
r=B[B.mt=='rush_yds']; print('rush NO busts',len(r),'max run>=20',int((r.max_rush>=20).sum()),'removed longest flips',int(((r.rushing_yards-r.max_rush)<=r.line).sum()))
print(B[B.mt=='rush_yds'][['player','line','rushing_yards','carries','max_rush','team_spread','margin']].round(1).to_string())
a=NK[NK.mt=='anytime_td']; print('ATD NO', hr(a)); print('ATD NO busts by pos', a[a.y==0].position.value_counts(dropna=False).to_dict())
# YES floor
YB=Y[Y.y==0]; print('\nYES busts',len(YB)); print(' rec yds/receptions YES busts', int(YB.mt.isin(['rec_yds','receptions']).sum()), 'of which <=1 catch', int(((YB.mt.isin(['rec_yds','receptions']))&(YB.receptions<=1)).sum()), '0 catches', int(((YB.mt.isin(['rec_yds','receptions']))&(YB.receptions==0)).sum()))
print(' rush YES busts', int((YB.mt=='rush_yds').sum()), ' pass', int(YB.mt.isin(['pass_yds']).sum()))
open('research/nfl_specialist/cos065_work/rules_out.txt','w').write('\n'.join(out))
U.to_pickle('/tmp/cos065_U5.pkl')
