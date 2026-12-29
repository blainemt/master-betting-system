# NBA 2026-27 season (ESPN boxes, Oct 21-Dec 9): conditions vs own-season baseline for alt-line tails. Relative comparison flagged vs rest.
import pandas as pd,numpy as np
D=pd.read_pickle('cache/logs.pkl'); B=D[(D.lg=='nba')&(D.date<'2026-12-10')].copy().sort_values(['pid','date'])
# key teammates out per team-game: players averaging >=24 min who are DNP in that game
avg=B[~B.dnp].groupby('pid')['min'].mean()
B['key']=B.pid.map(avg)>=24
ko=B[B.dnp&B.key].groupby(['gid','team']).size().rename('kout')
B=B[~B.dnp].merge(ko,on=['gid','team'],how='left'); B['kout']=B.kout.fillna(0)
g=B.groupby('pid'); B['n_prior']=g.cumcount()
B['min_szn']=g['min'].transform(lambda s:s.shift(1).expanding().mean()); B['min_l3']=g['min'].transform(lambda s:s.shift(1).rolling(3,min_periods=3).mean())
rows=[]
for st,ks in {'pts':[10,15,20,25,30],'reb':[2,3,4,6,8,10],'ast':[2,3,4,6,8],'tpm':[1,2,3,4,5]}.items():
    for k in ks:
        r=(B[st]>=k).astype(float)
        rate=r.groupby(B.pid).transform(lambda s:s.shift(1).expanding().mean())
        n=B.n_prior
        shr=(rate*n+ r.mean()*5)/(n+5)
        rows.append(pd.DataFrame({'st':st,'k':k,'y':r,'base':shr,'date':B.date,'spread':B.team_spread,'total':B.total,'kout':B.kout,'mt':B.min_l3-B.min_szn,'starter':B.starter,'home':B.home,'n':n}))
T=pd.concat(rows); T=T[T.n>=8]
T['half']=np.where(T.date<'2026-11-16','A Oct21-Nov15','B Nov16-Dec9')
Y=T[(T.base>=.8)&(T.base<=.97)]; Nn=T[(T.base>=.03)&(T.base<=.2)]
def show(nm,Z,m,yes):
    for h,s in Z.groupby('half'):
        f=m(s).fillna(False); a,b=s[f],s[~f]
        ba=(1-a.y.mean()) if yes else a.y.mean(); bb=(1-b.y.mean()) if yes else b.y.mean()
        ea=(1-a.base.mean()) if yes else a.base.mean(); eb=(1-b.base.mean()) if yes else b.base.mean()
        print(f'{nm:40s} {h}: flagged n={len(a):5d} bust {ba:.3f} (exp {ea:.3f}) | rest n={len(b):5d} bust {bb:.3f} (exp {eb:.3f}) | excess diff {(ba-ea)-(bb-eb):+.3f}')
print('LOW-LINE YES (bust = under k):')
show('blowout risk |spread|>=10, starter',Y,lambda z:(z.spread.abs()>=10)&(z.starter==True),True)
show('big favorite spread<=-10',Y,lambda z:z.spread<=-10,True)
show('bench player',Y,lambda z:z.starter==False,True)
show('key teammate out',Y,lambda z:z.kout>=1,True)
show('min L3 >= season+4',Y,lambda z:z.mt>=4,True)
show('min L3 <= season-4',Y,lambda z:z.mt<=-4,True)
show('game total <= 220',Y,lambda z:z.total<=220,True)
print('HIGH-LINE NO (bust = reached k):')
show('game total >= 232',Nn,lambda z:z.total>=232,False)
show('key teammate out',Nn,lambda z:z.kout>=1,False)
show('min L3 >= season+4 (role up)',Nn,lambda z:z.mt>=4,False)
show('blowout risk |spread|>=10',Nn,lambda z:z.spread.abs()>=10,False)
show('underdog spread>=5',Nn,lambda z:z.spread>=5,False)
show('home',Nn,lambda z:z.home==1,False)
