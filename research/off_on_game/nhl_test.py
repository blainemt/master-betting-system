# NHL this season: what predicts a 0-point game (More 0.5 bust) and a 2+ point game (Less 1.5 bust) beyond the player's own season rate?
import pandas as pd,numpy as np
D=pd.read_pickle('cache/logs.pkl'); H=D[(D.lg=='nhl')&(D.grp!='goalies')&(~D.dnp)&(D.date<'2026-12-10')].copy().sort_values(['pid','date'])
H=H[H.toi>0]; g=H.groupby('pid')
H['n_prior']=g.cumcount()
for c in ['p','toi','pptoi','sog']:
    sh=g[c].shift(1)
    H[c+'_szn']=sh.groupby(H.pid).expanding().mean().reset_index(level=0,drop=True)
    H[c+'_l5']=sh.groupby(H.pid).rolling(5,min_periods=3).mean().reset_index(level=0,drop=True)
H['r1_szn']=(g['p'].shift(1)>=1).astype(float).where(g['p'].shift(1).notna()).groupby(H.pid).expanding().mean().reset_index(level=0,drop=True)
H['r2_szn']=(g['p'].shift(1)>=2).astype(float).where(g['p'].shift(1).notna()).groupby(H.pid).expanding().mean().reset_index(level=0,drop=True)
H['r1_l5']=(g['p'].shift(1)>=1).astype(float).where(g['p'].shift(1).notna()).groupby(H.pid).rolling(5,min_periods=3).mean().reset_index(level=0,drop=True)
H['prev_p']=g['p'].shift(1); H['gap_days']=g['date'].diff().dt.days
# opponent goalie quality proxy: opp team GA per game to date
GT=D[(D.lg=='nhl')&(D.grp=='goalies')&(D.gtoi>0)].groupby(['gid','team']).agg(ga=('ga','sum'),date=('date','first')).reset_index().sort_values('date')
GT['ga_szn']=GT.groupby('team').ga.transform(lambda s:s.shift(1).expanding().mean())
H=H.merge(GT[['gid','team','ga_szn']].rename(columns={'team':'opp','ga_szn':'opp_ga'}),on=['gid','opp'],how='left')
H=H[H.n_prior>=8]
H['implied_team']=H.total/2 - H.team_spread.fillna(0)*0.0  # puckline ±1.5 carries little info; use total
H['tr']=H.date<'2026-11-18'
def show(name,df,mask,target,base):
    for lab,sub in [('TRAIN Oct-Nov17',df[df.tr]),('TEST Nov18-Dec9',df[~df.tr])]:
        m=mask(sub).fillna(False)
        a,b=sub[m],sub[~m]
        print(f'{name:42s} {lab}: flagged n={len(a):5d} bust {a[target].mean():.3f} vs expected {a[base].mean():.3f} (lift {a[target].mean()-a[base].mean():+.3f}) | rest n={len(b)} bust {b[target].mean():.3f} exp {b[base].mean():.3f}')
H['zero']=(H.p==0).astype(int); H['two']=(H.p>=2).astype(int); H['exp_zero']=1-H.r1_szn; H['exp_two']=H.r2_szn
Y=H[(H.r1_szn>=.55)&(H.r1_szn<=.85)]  # typical More 0.5 points candidates
print('MORE 0.5 points (bust = 0 points), candidates with season point-rate 55-85%:')
show('PPTOI L5 <= season-1.0 min',Y,lambda z:z.pptoi_l5<=z.pptoi_szn-1.0,'zero','exp_zero')
show('TOI L5 <= season-1.5 min',Y,lambda z:z.toi_l5<=z.toi_szn-1.5,'zero','exp_zero')
show('game total <= 5.5',Y,lambda z:z.total<=5.5,'zero','exp_zero')
show('game total >= 6.5',Y,lambda z:z.total>=6.5,'zero','exp_zero')
show('away',Y,lambda z:z.home==0,'zero','exp_zero')
show('b2b (1 day gap)',Y,lambda z:z.gap_days==1,'zero','exp_zero')
show('pointless last game',Y,lambda z:z.prev_p==0,'zero','exp_zero')
show('L5 point rate <= 0.4',Y,lambda z:z.r1_l5<=.4,'zero','exp_zero')
show('L5 point rate = 1.0 (hot)',Y,lambda z:z.r1_l5>=1,'zero','exp_zero')
show('opp GA/game to date <= 2.7 (stingy)',Y,lambda z:z.opp_ga<=2.7,'zero','exp_zero')
show('SOG L5 <= season-1',Y,lambda z:z.sog_l5<=z.sog_szn-1,'zero','exp_zero')
show('defenseman',Y,lambda z:z.grp=='defenses','zero','exp_zero')
N=H[(H.r2_szn>=.15)&(H.r2_szn<=.45)]
print('LESS 1.5 points (bust = 2+ points), candidates with season 2+ rate 15-45%:')
show('PPTOI L5 >= season+1.0',N,lambda z:z.pptoi_l5>=z.pptoi_szn+1.0,'two','exp_two')
show('game total >= 6.5',N,lambda z:z.total>=6.5,'two','exp_two')
show('home',N,lambda z:z.home==1,'two','exp_two')
show('opp GA/game >= 3.3 (leaky)',N,lambda z:z.opp_ga>=3.3,'two','exp_two')
show('last game 2+',N,lambda z:z.prev_p>=2,'two','exp_two')
show('L5 point rate = 1.0',N,lambda z:z.r1_l5>=1,'two','exp_two')
show('favorite (team ML fav via spread -1.5)',N,lambda z:z.team_spread<0,'two','exp_two')
# calibration of own season rate itself
print('Own season rate calibration (all skaters n_prior>=8):')
H['b']=pd.cut(H.r1_szn,[0,.3,.45,.55,.65,.75,.85,1]); print(H.groupby('b').agg(n=('zero','size'),hit1=('zero',lambda s:1-s.mean()),szn=('r1_szn','mean')))
