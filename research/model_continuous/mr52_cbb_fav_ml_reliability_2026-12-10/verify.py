# MR-52 verify.py: independent second pass (plain python loops, math.erf, own bisection de-vig, own bootstrap w/ different seed). Compares to results.json.
import json, math, random
from datetime import timezone
import pandas as pd
R=json.load(open('research/model_continuous/mr52_cbb_fav_ml_reliability_2026-12-10/results.json'))
o=pd.read_parquet('data/cbb/oos_predictions.parquet',columns=['game_id','season','start_utc','p_home_win','mean_margin','home_score','away_score'])
cl=pd.read_parquet('data/cbb/closing_lines.parquet')
# closes via python
ml={}; 
for r in cl.sort_values('priority',kind='stable').itertuples():
    if r.game_id is None: continue
    gid=int(r.game_id)
    if gid in ml: continue
    if r.home_ml==r.home_ml and r.away_ml==r.away_ml: ml[gid]=(r.home_ml,r.away_ml)
spd={}
for r in cl.sort_values('priority',kind='stable').itertuples():
    gid=int(r.game_id)
    if gid in spd: continue
    if r.home_spread==r.home_spread: spd[gid]=r.home_spread
def imp(x): return -x/(-x+100) if x<0 else 100/(x+100)
def powp(h,a):
    ph,pa=imp(h),imp(a); lo,hi=0.1,5.0
    for _ in range(200):
        k=(lo+hi)/2
        if ph**k+pa**k>1: lo=k
        else: hi=k
    return ph**((lo+hi)/2), ph+pa
def Phi(z): return 0.5*(1+math.erf(z/math.sqrt(2)))
def sdm(m): return 11.55 if m in (11,12) else (11.01 if m in (1,2) else 10.9)
def LL(y,p):
    p=min(max(p,1e-6),1-1e-6); return -(y*math.log(p)+(1-y)*math.log(1-p))
rows=[]
for r in o.itertuples():
    t=r.start_utc.tz_convert('America/Los_Angeles'); m=t.month
    ph='ND' if m in (11,12) else ('JM' if m in (1,2,3) else 'OT')
    hw=1.0 if r.home_score>r.away_score else 0.0
    ph_=r.p_home_win; fh=ph_>=0.5; pf=ph_ if fh else 1-ph_
    y=hw if fh else 1-hw
    gid=int(r.game_id); d={'season':r.season,'ph':ph,'date':t.strftime('%Y-%m-%d'),'pf':pf,'y':y,'fav':pf>=0.75,'hw':hw,'ph':ph}
    d['ph_']=ph
    sg=1 if fh else -1
    d['pa']=Phi(sg*r.mean_margin/sdm(m)); d['pa_h']=Phi(r.mean_margin/sdm(m)); d['pm_h']=ph_
    d['valid']=False
    if gid in ml and gid in spd:
        pb,ov=powp(*ml[gid])
        if 0.99<=ov<=1.25:
            d['valid']=True; d['pb']=pb if fh else 1-pb; d['pb_h']=pb
    rows.append(d)
def stat(sel,f): 
    v=[f(r) for r in rows if sel(r)]; return len(v), sum(v)/len(v)
out={}
D=lambda ph,s=None: (lambda r: r['fav'] and r['ph_']==ph and (s is None or r['season']==s))
n,h=stat(D('ND'),lambda r:r['y']); _,p=stat(D('ND'),lambda r:r['pf']); out['D_ND_n']=n; out['D_ND_hit']=h; out['D_ND_p']=p; out['D_ND_hmp']=h-p
n,h=stat(D('JM'),lambda r:r['y']); _,p=stat(D('JM'),lambda r:r['pf']); out['D_JM_n']=n; out['D_JM_hmp']=h-p
for s in (2025,2026):
    F=lambda r,s=s: r['fav'] and r['valid'] and r['season']==s
    n,_=stat(F,lambda r:0); out[f'F{s}_n']=n
    _,lm=stat(F,lambda r:LL(r['y'],r['pf'])); _,la=stat(F,lambda r:LL(r['y'],r['pa'])); _,lb=stat(F,lambda r:LL(r['y'],r['pb']))
    out[f'F{s}_dll_a']=lm-la; out[f'F{s}_dll_b']=lm-lb
    A=lambda r,s=s: r['valid'] and r['season']==s
    _,lm=stat(A,lambda r:LL(r['hw'],r['pm_h'])); _,la=stat(A,lambda r:LL(r['hw'],r['pa_h'])); out[f'A{s}_dll_a']=lm-la
# own bootstrap, ND pooled hmp CI (different seed, B=4000)
sub=[r for r in rows if D('ND')(r)]
bd={}
for r in sub: bd.setdefault(r['date'],[]).append(r['y']-r['pf'])
dates=list(bd); random.seed(7); bs=[]
for _ in range(4000):
    tot=0;c=0
    for _ in dates:
        l=bd[random.choice(dates)]; tot+=sum(l); c+=len(l)
    bs.append(tot/c)
bs.sort(); out['D_ND_ci']=(bs[100],bs[3899])
# compare
cmp=[('D_ND_n',R['D']['ND_pooled']['n']),('D_ND_hit',R['D']['ND_pooled']['hit'][0]),('D_ND_p',R['D']['ND_pooled']['p_m'][0]),('D_ND_hmp',R['D']['ND_pooled']['hmp_m'][0]),
 ('D_JM_hmp',R['D']['JM_pooled']['hmp_m'][0]),('F2025_n',R['F']['ALL_2025']['n']),('F2026_n',R['F']['ALL_2026']['n']),
 ('F2025_dll_a',R['F']['ALL_2025']['dll_a'][0]),('F2026_dll_a',R['F']['ALL_2026']['dll_a'][0]),('F2025_dll_b',R['F']['ALL_2025']['dll_b'][0]),('F2026_dll_b',R['F']['ALL_2026']['dll_b'][0]),
 ('A2025_dll_a',R['A']['ALL_2025']['dll_a'][0]),('A2026_dll_a',R['A']['ALL_2026']['dll_a'][0])]
bad=0
for k,v in cmp:
    d=abs(out[k]-v); ok=d<1e-6; bad+=not ok
    print(f'{k:14s} second_pass={out[k]:+.6f} results.json={v:+.6f} {"OK" if ok else "MISMATCH"}')
lo,hi=R['D']['ND_pooled']['hmp_m'][1:]
print('ND hmp CI second pass (B=4000,seed 7):',out['D_ND_ci'],' vs results.json:',(lo,hi))
real=out['D_ND_hmp']<=-0.03 and out['D_ND_ci'][1]<0
sw=all(out[f'F{s}_dll_a']>=0.002 for s in (2025,2026))
print('verdict second pass: overconfidence REAL =',real,'| SWITCH =',sw, '| mismatches =',bad)
