import pandas as pd, numpy as np
P=pd.read_pickle('/tmp/cos065_panel2.pkl')
def pct(a,b): return f'{int(a)}/{int(b)} = {a/b:.1%}' if b else 'n/a'
# team Q4 lead states
TT=pd.concat([pd.read_pickle(f'/tmp/cos065_pbp_team_{y}.pkl') for y in [2023,2024,2025,2026]]).drop(columns='season').rename(columns={'posteam':'team'})
# max_lead_q4: max posteam score_differential on any Q4 snap
# injury exit proxy: played, prior 3-game snap >=0.60, this game snap < 0.5*prior3
S=P[(P.prior_gp>=3)&P.position.isin(['QB','RB','WR','TE'])].copy()
S['starter']=S.l3_snap>=0.60
S['snap_drop']=S.played & (S.offense_pct<0.5*S.l3_snap)
S['dnp']=~S.played
print('Mid-game snap drop (played & snap < 50% of prior-3 avg), prior-3 snap>=60%:')
for pos,gg in S[S.starter].groupby('position'):
    print(pos,'n',len(gg),'snap_drop',pct(gg.snap_drop.sum(),len(gg)),'| no offensive snaps (DNP/inactive after being starter)',pct(gg.dnp.sum(),len(gg)),
          '| drop & team won by 17+', pct((gg.snap_drop&(gg.margin>=17)).sum(),gg.snap_drop.sum()), '| drop & max Q4 lead>=17', pct((gg.snap_drop&(gg.max_lead_q4>=17)).sum(),gg.snap_drop.sum()))
# blowout benching
print('\nBlowout: prior-3 snap>=60% players, by team max Q4 lead:')
S['lead_bin']=pd.cut(S.max_lead_q4,[-99,0,9,16,20,99],labels=['never led in Q4','Q4 lead 1-9','10-16','17-20','21+'])
for pos in ['QB','RB','WR','TE']:
    for b,gg in S[S.starter&(S.position==pos)&S.played].groupby('lead_bin',observed=True):
        extra=''
        if pos=='QB': extra=f" | pass att vs prior avg {gg.attempts.mean():.1f} vs {gg.l_attempts.mean():.1f} | att<=70% of prior avg {(gg.attempts<=0.7*gg.l_attempts).mean():.1%}"
        if pos in ['WR','TE']: extra=f" | targets vs prior avg {gg.targets.mean():.1f} vs {gg.l_targets.mean():.1f} | 0 rec {(gg.receptions==0).mean():.1%} | recyds < prior avg {(gg.receiving_yards<gg.l_receiving_yards).mean():.1%}"
        if pos=='RB': extra=f" | carries vs prior avg {gg.carries.mean():.1f} vs {gg.l_carries.mean():.1f}"
        print(pos,b,'n',len(gg),'snap drop',f'{gg.snap_drop.mean():.1%}','mean snap',f'{gg.offense_pct.mean():.2f} vs prior {gg.l3_snap.mean():.2f}',extra)
# pregame spread view
print('\nBy pregame team spread (favored positive):')
S['sp']=pd.cut(S.team_spread,[-99,-7,-0.1,6.5,9.5,99],labels=['dog 7+','dog <7','fav <7','fav 7-9.5','fav 10+'])
for pos in ['QB','WR']:
    for b,gg in S[S.starter&(S.position==pos)&S.played].groupby('sp',observed=True):
        col='attempts' if pos=='QB' else 'targets'; lc='l_attempts' if pos=='QB' else 'l_targets'
        print(pos,b,'n',len(gg),'snap drop',f'{gg.snap_drop.mean():.1%}',f'{col} {gg[col].mean():.1f} vs prior {gg[lc].mean():.1f}', f'below prior avg {(gg[col]<gg[lc]).mean():.1%}')
# dogs trailing: WR targets
S['dg']=pd.cut(S.team_spread,[-99,-9.5,-6.5,-0.1,99])
for b,gg in S[S.starter&(S.position=='WR')&S.played].groupby('dg',observed=True):
    print('WR dog bin',b,'n',len(gg),'targets',f'{gg.targets.mean():.2f} vs prior {gg.l_targets.mean():.2f}','rec yds>prior avg',f'{(gg.receiving_yards>gg.l_receiving_yards).mean():.1%}')
