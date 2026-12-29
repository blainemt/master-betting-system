# scout356: CFB bowl games 2023-25 (ESPN BET / Caesars / DraftKings open+close via ESPN core API, pulled by scout356_pull.py). Read-only, exploratory.
import json, numpy as np
R=json.load(open('research/web_scout/scout356_bowl_rows.json'))
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
for r in R:
    r['m']=r['hs']-r['as_']; r['ats']=r['m']+r['sc']   # >0 home covered close
    r['ats_o']=r['m']+r['so']; r['mv']=r['sc']-r['so']   # mv<0: line moved toward home
    if r.get('to') is not None and r.get('tc') is not None: r['tr']=r['hs']+r['as_']-r['tc']; r['tmv']=r['tc']-r['to']
P('bowl games with open+close spread',len(R),'seasons',sorted(set(r['season'] for r in R)))
def ols(x,y):
    x=np.array(x,float); y=np.array(y,float); X=np.c_[np.ones_like(x),x]; b=np.linalg.lstsq(X,y,rcond=None)[0]; e=y-X@b
    se=np.sqrt(np.diag(np.linalg.inv(X.T@X))*e.var(ddof=2)); return b,se
mv=[r['mv'] for r in R]; P('spread move |close-open| mean %.2f median %.2f, share >=3 pts %.2f'%(np.mean(np.abs(mv)),np.median(np.abs(mv)),np.mean(np.abs(mv)>=3)))
b,se=ols([-r['mv'] for r in R],[r['ats'] for r in R]); P('ATS residual vs close (home) on move toward home: slope %+.3f (se %.3f) icpt %+.2f'%(b[1],se[1],b[0]))
b,se=ols([-r['mv'] for r in R],[r['ats_o'] for r in R]); P('ATS residual vs OPEN on move toward home: slope %+.3f (se %.3f)  [1.0 = move fully informative]'%(b[1],se[1]))
P('MAE margin vs -open %.2f vs -close %.2f'%(np.mean([abs(r['m']+r['so']) for r in R]),np.mean([abs(r['m']+r['sc']) for r in R])))
for lo,hi in ((0,1),(1,3),(3,99)):
    q=[r for r in R if lo<=abs(r['mv'])<hi]
    if not q: continue
    # side the line moved toward covering the close
    cov=[ (r['ats']*np.sign(-r['mv'])>0) for r in q if r['mv']!=0 and r['ats']!=0]
    P('  |move| %d-%s n %d  mover-side cover vs close %s  mean signed resid (mover side) %+.2f'%(lo,hi,len(q),('%.3f (n %d)'%(np.mean(cov),len(cov))) if cov else 'na',np.mean([r['ats']*np.sign(-r['mv']) for r in q if r['mv']!=0]) if any(r['mv']!=0 for r in q) else float('nan')))
for s in sorted(set(r['season'] for r in R)):
    q=[r for r in R if r['season']==s and r['mv']!=0]; b,se=ols([-r['mv'] for r in q],[r['ats'] for r in q]); P('  season %d n %d slope vs close %+.3f (se %.3f)'%(s,len(q),b[1],se[1]))
T=[r for r in R if 'tr' in r]
P('totals with open+close',len(T),'mean |move| %.2f, close-open mean %+.2f, share moved down %.2f'%(np.mean([abs(r['tmv']) for r in T]),np.mean([r['tmv'] for r in T]),np.mean([r['tmv']<0 for r in T])))
P('total residual (pts - close) mean %+.2f (se %.2f), under rate vs close %.3f'%(np.mean([r['tr'] for r in T]),np.std([r['tr'] for r in T])/np.sqrt(len(T)),np.mean([r['tr']<0 for r in T if r['tr']!=0])))
b,se=ols([r['tmv'] for r in T],[r['tr'] for r in T]); P('total residual on total move: slope %+.3f (se %.3f)'%(b[1],se[1]))
for lab,q in (('moved down >=2',[r for r in T if r['tmv']<=-2]),('moved -1.5..+1.5',[r for r in T if abs(r['tmv'])<2]),('moved up >=2',[r for r in T if r['tmv']>=2])):
    if q: P('  total %s n %d resid vs close %+.2f under rate %.3f'%(lab,len(q),np.mean([r['tr'] for r in q]),np.mean([r['tr']<0 for r in q if r['tr']!=0])))
for s in sorted(set(r['season'] for r in T)):
    q=[r for r in T if r['season']==s]; P('  season %d totals n %d resid vs close %+.2f under %.3f'%(s,len(q),np.mean([r['tr'] for r in q]),np.mean([r['tr']<0 for r in q if r['tr']!=0])))
open('research/web_scout/scout356_bowl_moves.out.txt','w').write('\n'.join(out)+'\n')
q=[r for r in T if r['tmv']<=-2]; P('se check: total moved down >=2 resid se %.2f'%(np.std([r['tr'] for r in q],ddof=1)/np.sqrt(len(q))))
q=[r for r in R if abs(r['mv'])>=1]; c=[(r['ats']*np.sign(-r['mv'])>0) for r in q if r['ats']!=0]; P('se check: |move|>=1 mover-side cover %.3f n %d binom se %.3f'%(np.mean(c),len(c),np.sqrt(np.mean(c)*(1-np.mean(c))/len(c))))
open('research/web_scout/scout356_bowl_moves.out.txt','w').write('\n'.join(out)+'\n')
