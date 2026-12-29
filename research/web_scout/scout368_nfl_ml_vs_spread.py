
# scout-2026-12-16-368: first NFL test of SCH-P07 (ML vs spread, Fodor et al. 2012). Read-only on data/raw/nfl_games.csv.
import csv, math, statistics as st
import numpy as np
R=[]
for x in csv.DictReader(open('data/raw/nfl_games.csv')):
    try:
        hm=float(x['home_moneyline']); am=float(x['away_moneyline']); s=float(x['spread_line'])
        ho=float(x['home_spread_odds']); ao=float(x['away_spread_odds'])
        res=float(x['result'])
    except: continue
    if x['game_type']!='REG': continue
    def p(o): return 100/(o+100) if o>0 else -o/(-o+100)
    ph,pa=p(hm),p(am); pml=ph/(ph+pa)
    sh,sa=p(ho),p(ao); pj=sh/(sh+sa)
    R.append((int(x['season']),s,pml,pj,res,x['week']))
print('n',len(R), 'seasons',min(r[0] for r in R),max(r[0] for r in R), 'n2026',sum(r[0]==2026 for r in R))
def X(rows):
    s=np.array([r[1] for r in rows]); pj=np.array([r[3] for r in rows])
    return np.column_stack([np.ones(len(rows)),s,s**2/10,s**3/100,np.log(pj/(1-pj))])
def run(tr_lo,tr_hi,ho):
    tr=[r for r in R if tr_lo<=r[0]<=tr_hi and abs(r[1])<=17 and 0.01<r[2]<0.99]
    te=[r for r in R if r[0]==ho and abs(r[1])<=17 and 0.01<r[2]<0.99]
    y=lambda rows: np.log(np.array([r[2] for r in rows])/(1-np.array([r[2] for r in rows])))
    b,*_=np.linalg.lstsq(X(tr),y(tr),rcond=None)
    for name,rows in (('train',tr),('hold',te)):
        e=y(rows)-X(rows)@b
        cm=np.array([r[4]-r[1] for r in rows])  # home cover margin
        nz=cm!=0
        A=np.column_stack([np.ones(nz.sum()),e[nz]])
        bb,*_=np.linalg.lstsq(A,cm[nz],rcond=None)
        resid=cm[nz]-A@bb; se=math.sqrt(resid.var()/(((e[nz]-e[nz].mean())**2).sum()))
        # side the ML favors relative to spread: e>0 -> home
        q=np.quantile(np.abs(e),0.8)
        top=np.abs(e)>=q
        side_cov=np.where(e>0,cm>0,cm<0)
        sel=top&nz
        print(name,tr_lo,tr_hi,ho,'n',len(rows),'sd_e',round(e.std(),3),'slope pts/logit',round(bb[1],2),'se',round(se,2),'top20 n',sel.sum(),'cover',round(side_cov[sel].mean(),3),'all',round(side_cov[nz].mean(),3))

allE=[];allC=[]
for h in range(2021,2027):
    tr=[r for r in R if r[0]<h and abs(r[1])<=17 and 0.01<r[2]<0.99]
    te=[r for r in R if r[0]==h and abs(r[1])<=17 and 0.01<r[2]<0.99]
    y=lambda rows: np.log(np.array([r[2] for r in rows])/(1-np.array([r[2] for r in rows])))
    b,*_=np.linalg.lstsq(X(tr),y(tr),rcond=None)
    allE+=list(y(te)-X(te)@b); allC+=[r[4]-r[1] for r in te]
e=np.array(allE); cm=np.array(allC); nz=cm!=0
def slope(e,cm):
    A=np.column_stack([np.ones(len(e)),e]); bb,*_=np.linalg.lstsq(A,cm,rcond=None); r=cm-A@bb
    return round(bb[1],2), round(math.sqrt(r.var()/(((e-e.mean())**2).sum())),2)
print('pooled hold 2021-26 n',nz.sum(),'slope,se',slope(e[nz],cm[nz]))
ew=np.clip(e,-0.15,0.15); print('winsor .15',slope(ew[nz],cm[nz]))
cov=np.where(e>0,cm>0,cm<0)
for lo,hi in ((0,.03),(.03,.06),(.06,.1),(.1,9)):
    m=nz&(np.abs(e)>=lo)&(np.abs(e)<hi); print('|e|',lo,hi,'n',m.sum(),'ML-side cover',round(cov[m].mean(),3))
# train pooled 2006-2020 bins
tr=[r for r in R if r[0]<=2020 and abs(r[1])<=17 and 0.01<r[2]<0.99]
yt=np.log(np.array([r[2] for r in tr])/(1-np.array([r[2] for r in tr])))
b,*_=np.linalg.lstsq(X(tr),yt,rcond=None); et=yt-X(tr)@b; ct=np.array([r[4]-r[1] for r in tr]); nzt=ct!=0
covt=np.where(et>0,ct>0,ct<0)
print('train 06-20 winsor',slope(np.clip(et,-.15,.15)[nzt],ct[nzt]))
for lo,hi in ((0,.03),(.03,.06),(.06,.1),(.1,9)):
    m=nzt&(np.abs(et)>=lo)&(np.abs(et)<hi); print('train |e|',lo,hi,'n',m.sum(),'ML-side cover',round(covt[m].mean(),3))
