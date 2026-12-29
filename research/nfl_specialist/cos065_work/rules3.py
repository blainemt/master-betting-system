import pandas as pd, numpy as np
U=pd.read_pickle('/tmp/cos065_U.pkl')
U['src']=np.select([U.venue=='Kalshi combo', U.venue.str.contains('Dabble')],['combo','dabble'],'picklog_other')
U['mt']=U.mtype.replace({'reception_yds':'rec_yds'})
U['kalshi_alt']=U.src!='dabble'
def hr(x):
    return f'{int(x.y.sum())}/{len(x)}={x.y.mean():.1%}' if len(x) else '0/0'
def split(S,name,mask):
    mask=mask.fillna(False).astype(bool)
    print(f'  {name:60s} EXCL {hr(S[mask]):>16s} | KEPT {hr(S[~mask]):>16s}')
Y=U[(U.side=='YES')&U.mt.isin(['rec_yds','receptions','rush_yds','pass_yds','pass_tds'])]
print('YES legs',hr(Y))
YK=Y[Y.kalshi_alt]; print('YES kalshi-alt',hr(YK))
split(Y,'all YES: low alt line rec_yds<=30 / rush<=25 / rec<=3.5', ((Y.mt=='rec_yds')&(Y.line<=30))|((Y.mt=='rush_yds')&(Y.line<=25))|((Y.mt=='receptions')&(Y.line<=3.5)))
split(Y,'YES rec: lag zero-rec rate >= 0.15', (Y.mt.isin(['rec_yds','receptions']))&(Y.l_zero_rec>=0.15))
split(Y,'YES rec: lag targets/g < 4.5', (Y.mt.isin(['rec_yds','receptions']))&(Y.l_targets<4.5))
split(Y,'YES rec: l3 snap min < 0.60', (Y.mt.isin(['rec_yds','receptions']))&(Y.l3_snap_min<0.60))
split(Y,'YES rec: l3 target min <= 2', (Y.mt.isin(['rec_yds','receptions']))&(Y.l3_tgt_min<=2))
split(Y,'YES rec: lag rec-yds <10 rate >= 0.20', (Y.mt=='rec_yds')&(Y.l_recyds_lt10>=0.20))
split(Y,'YES rush: lag carries/g < 10', (Y.mt=='rush_yds')&(Y.l_carries<10))
split(Y,'YES rush: l3 carry min <= 5', (Y.mt=='rush_yds')&(Y.l3_car_min<=5))
split(Y,'YES rush: lag rush<line rate... l_rush_lt25 >=0.3', (Y.mt=='rush_yds')&(Y.l_rush_lt25>=0.3))
pass
split(Y,'YES: game snap < 50% prior3 (POSTGAME diag)', Y.offense_pct<0.5*Y.l3_snap)
split(Y,'YES: team favored by 10+', Y.team_spread>=10)
split(Y,'YES: outdoor wind>=15', (~Y.roof.isin(['dome','closed']))&(Y.wind>=15))
print(' YES bust detail:')
print(Y[Y.y==0][['src','player','position','mt','line','ask','mp','l_targets','l_zero_rec','l3_snap','l3_snap_min','l_carries','l3_car_min','offense_pct','team_spread']].round(2).to_string())
split(Y,'YES: game snap < 50% prior3 (POSTGAME diag)', Y.offense_pct<0.5*Y.l3_snap)
split(Y,'YES: team favored by 10+', Y.team_spread>=10)
split(Y,'YES: outdoor wind>=15', (~Y.roof.isin(['dome','closed']))&(Y.wind>=15))
Y2=Y.copy(); Y2['cushion']=(Y2.lmean-Y2.line)/Y2.lmean.replace(0,np.nan)
for t in [0.3,0.5,0.6,0.7]:
    split(Y2,f'YES: cushion (lag mean - line)/lag mean < {t}', Y2.cushion<t)
for t in [0.7,0.8,0.9]:
    split(Y,f'YES: side ask/market < {t}', Y.ask<t)
split(Y,'YES: model - market > 0.10', (Y.mp-Y.ask)>0.10)
print(' YES bust detail:')
Y2['cush']=Y2.cushion
print(Y2[Y2.y==0][['src','player','position','mt','line','ask','mp','lmean','cush','l_targets','l_zero_rec','l3_snap','l3_snap_min','l_carries','offense_pct','team_spread']].round(2).to_string())
print(' YES hit cushion describe'); print(Y2.groupby('y').cush.describe().round(2))
