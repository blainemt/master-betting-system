import pandas as pd, numpy as np
U=pd.read_pickle('/tmp/cos065_U.pkl')
U['src']=np.select([U.venue=='Kalshi combo', U.venue.str.contains('Dabble')],['combo','dabble'],'picklog_other')
U['mt']=U.mtype.replace({'reception_yds':'rec_yds'})
mc={'receptions':'l_receptions','rec_yds':'l_receiving_yards','rush_yds':'l_rushing_yards','pass_yds':'l_passing_yards'}
U['lmean']=[getattr(r,mc[r.mt]) if r.mt in mc else np.nan for r in U.itertuples()]
U['cush_yes']=(U.lmean-U.line)/U.lmean.replace(0,np.nan)
U['cush_no']=(U.line-U.lmean)/U.lmean.replace(0,np.nan)
U.to_pickle('/tmp/cos065_U2.pkl')
def hr(x):
    return f'{int(x.y.sum())}/{len(x)}={x.y.mean():.1%}' if len(x) else '0/0'
def split(S,name,mask):
    mask=pd.Series(mask,index=S.index).fillna(False).astype(bool)
    print(f'  {name:62s} EXCL {hr(S[mask]):>16s} | KEPT {hr(S[~mask]):>16s}')
Y=U[(U.side=='YES')&U.mt.isin(['rec_yds','receptions','rush_yds','pass_yds'])].copy()
print('YES',hr(Y), 'lmean missing',Y.lmean.isna().sum())
for t in [0.3,0.4,0.5,0.6,0.7]:
    split(Y,f'YES cushion < {t}', Y.cush_yes<t)
split(Y,'YES rec: line > 0.5*lag mean', Y.mt.isin(['rec_yds'])&(Y.line>0.5*Y.lmean))
print(Y.groupby('y').cush_yes.describe().round(2))
print(Y[Y.y==0][['src','player','mt','line','ask','mp','lmean','cush_yes']].round(2).to_string())
# NO side
N=U[(U.side=='NO')].copy()
print('\nNO all',hr(N))
for s in ['combo','dabble','picklog_other']:
    print(' ',s,hr(N[N.src==s]))
NK=N[N.src!='dabble']
print('NO kalshi alt',hr(NK))
for mt in ['rec_yds','rush_yds','receptions','pass_yds','anytime_td']:
    S=NK[NK.mt==mt]
    print(f'-- NO {mt}',hr(S))
    if mt!='anytime_td':
        for t in [0.3,0.5,0.75,1.0]:
            split(S,f'cushion (line-lagmean)/lagmean < {t}', S.cush_no<t)
    if mt=='rec_yds':
        split(S,'lag aDOT>=12',S.l_adot>=12); split(S,'lag aDOT<8',S.l_adot<8)
        split(S,'lag max single catch >= line', S.l_maxrec_max>=S.line)
        split(S,'lag rec25 rate >= 0.25 (share games with 25+ catch)', S.l_rec25_rate>=0.25)
    if mt=='rush_yds':
        split(S,'lag max run >= 20', S.l_maxrush_max>=20)
        split(S,'lag carry share >= 0.45', S.l_carry_share>=0.45)
    if mt=='anytime_td':
        for t in [0.25,0.4,0.5]:
            split(S,f'lag TD/game >= {t}', S.l_tds>=t)
        split(S,'position RB', S.position=='RB')
    split(S,'team dog by 7+', S.team_spread<=-7)
    split(S,'ask < 0.85', S.ask<0.85)
    split(S,'ask >= 0.90', S.ask>=0.90)
ND=N[N.src=='dabble']
print('\n-- Dabble NO', hr(ND), 'bug window', hr(ND[ND.bug]), 'clean', hr(ND[~ND.bug]))
for mt in ['receptions','rec_yds','rush_yds','pass_yds']:
    S=ND[ND.mt==mt]; print(f' dabble NO {mt}',hr(S))
    split(S,'lag mean > line (player averages above the under line)', S.lmean>S.line)
    split(S,'model - market > 0.30', (S.mp-S.ask)>0.30)
