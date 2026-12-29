# MR-54 verify.py: independent plain-python re-computation (math.erf, golden-section fit, own bootstrap seed 7, B=4000, stdlib random). Run from repo root.
import math, json, random, datetime as dt
import pandas as pd
from zoneinfo import ZoneInfo
R=json.load(open('research/model_continuous/mr54_cbb_phase_margin_shrink_2026-12-10/results.json'))
PT=ZoneInfo('America/Los_Angeles'); Phi=lambda z:0.5*(1+math.erf(z/math.sqrt(2)))
def ll1(y,p):
    p=min(max(p,1e-6),1-1e-6); return -math.log(p) if y else -math.log(1-p)
df=pd.read_parquet('data/cbb/oos_predictions.parquet',columns=['season','start_utc','p_home_win','mean_margin','sd_margin','home_score','away_score','home_spread'])
G=[]
for r in df.itertuples():
    d=r.start_utc.to_pydatetime().astimezone(PT); mo=d.month
    ph='ND' if mo in(11,12) else ('JM' if mo in(1,2,3) else 'OT')
    sp=None if r.home_spread!=r.home_spread else -r.home_spread
    G.append(dict(s=r.season,ph=ph,date=d.strftime('%Y-%m-%d'),p0=r.p_home_win,m=r.mean_margin,sd=r.sd_margin,y=1 if r.home_score>r.away_score else 0,mk=sp))
def trainLL(rows,w):
    t=0.0
    for g in rows: t+=ll1(g['y'],Phi((g['m']+w*(g['mk']-g['m']))/g['sd']))
    return t/len(rows)
def golden(rows):
    a,b=0.0,1.0; gr=(math.sqrt(5)-1)/2
    c=b-gr*(b-a); d=a+gr*(b-a); fc=trainLL(rows,c); fd=trainLL(rows,d)
    for _ in range(40):
        if fc<fd: b,d,fd=d,c,fc; c=b-gr*(b-a); fc=trainLL(rows,c)
        else: a,c,fc=c,d,fd; d=a+gr*(b-a); fd=trainLL(rows,d)
    w=(a+b)/2
    return min(max(w,0.0),1.0)
fits={}
for s in (2025,2026):
    tr=[g for g in G if g['s']!=s and g['mk'] is not None]
    fits[s]={'g':golden(tr),'ND':golden([g for g in tr if g['ph']=='ND']),'JM':golden([g for g in tr if g['ph']=='JM'])}
    # compare edges: endpoints
    print('fit',s,fits[s])
def parm(g,kind):
    if g['mk'] is None: return g['p0']
    f=fits[g['s']]; w=f['g'] if kind=='g' else (f[g['ph']] if g['ph'] in('ND','JM') else f['g'])
    return Phi((g['m']+w*(g['mk']-g['m']))/g['sd'])
for g in G:
    g['pg']=parm(g,'g'); g['pp']=parm(g,'p')
    g['d_Sp']=ll1(g['y'],g['p0'])-ll1(g['y'],g['pp']); g['d_SgSp']=ll1(g['y'],g['pg'])-ll1(g['y'],g['pp'])
    pf=g['p0'] if g['p0']>=0.5 else 1-g['p0']; g['fav']=pf>=0.75
    if g['fav']:
        side=g['p0']>=0.5; yf=g['y'] if side else 1-g['y']
        g['gap0']=yf-pf; ppf=g['pp'] if side else 1-g['pp']; g['gapP']=yf-ppf
rng=random.Random(7); B=4000
def bootmean(rows,key):
    by={}
    for g in rows: by.setdefault(g['date'],[]).append(g[key])
    ds=list(by.values()); S=[sum(x) for x in ds]; N=[len(x) for x in ds]; nd=len(ds); out=[]
    for _ in range(B):
        sm=0;nn=0
        for _ in range(nd):
            i=rng.randrange(nd); sm+=S[i]; nn+=N[i]
        out.append(sm/nn)
    out.sort(); return sum(sum(x) for x in ds)/sum(N), out[int(0.025*B)], out[int(0.975*B)]
def sel(ph,s,fav=False):
    return [g for g in G if (ph=='ALL' or g['ph']==ph) and (s=='pooled' or g['s']==s) and (not fav or g['fav'])]
out={}
cmp=[]
def chk(name,v,ref,tol=1e-6): cmp.append((name,v,ref,abs(v-ref)<tol)); 
for s in (2025,2026):
    for ph in ('ND','JM','ALL'):
        r=bootmean(sel(ph,s),'d_Sp'); chk(f'dll_Sp {ph}_{s}',r[0],R['ALLgames'][f'{ph}_{s}']['dll_Sp'][0])
        print(f'dll_Sp {ph}_{s} {r[0]:+.5f} [{r[1]:+.5f},{r[2]:+.5f}]  ref {R["ALLgames"][f"{ph}_{s}"]["dll_Sp"]}')
    r=bootmean(sel('JM',s),'d_SgSp'); chk(f'SgSp JM_{s}',r[0],R['ALLgames'][f'JM_{s}']['dll_SgSp'][0])
    print(f'SgSp JM_{s} {r[0]:+.5f} [{r[1]:+.5f},{r[2]:+.5f}]')
    for ph in ('ND','JM'):
        x=sel(ph,s,True); a=bootmean(x,'gap0'); b=bootmean(x,'gapP')
        chk(f'gap0 {ph}_{s}',a[0],R['Fav'][f'{ph}_{s}']['gap_M0'][0]); chk(f'gapSp {ph}_{s}',b[0],R['Fav'][f'{ph}_{s}']['gap_Sp'][0])
        print(f'fav {ph}_{s} n={len(x)} gapM0 {a[0]:+.4f} [{a[1]:+.4f},{a[2]:+.4f}] gapSp {b[0]:+.4f} [{b[1]:+.4f},{b[2]:+.4f}]')
r=bootmean(sel('ALL','pooled'),'d_Sp'); chk('dll_Sp pooled',r[0],R['ALLgames']['ALL_pooled']['dll_Sp'][0]); print('pooled dll_Sp',r)
for s in (2025,2026):
    chk(f'w_g {s}',fits[s]['g'],R['fits'][str(s)]['g'],2e-3); chk(f'w_ND {s}',fits[s]['ND'],R['fits'][str(s)]['w_ND'],2e-3); chk(f'w_JM {s}',fits[s]['JM'],R['fits'][str(s)]['w_JM'],2e-3)
# 2027
fz={k:(fits[2025][k]+fits[2026][k])/2 for k in ('g','ND','JM')}; print('frozen',fz,R['frozen'])
f=pd.read_json('research/cbb_track_2026-11-30/shadow/forecasts.jsonl',lines=True); f=f[(f.record_type=='forecast')&(f.dry_run==False)]
f['obs']=pd.to_datetime(f.observed_at,utc=True); f['st']=pd.to_datetime(f.start_utc,utc=True)
f=f[(f.pacific_date>='2026-12-01')&(f.pacific_date<='2026-12-09')&(f.obs<f.st)]
last={}
for r in f.sort_values('obs').itertuples(): last[int(r.game_id)]=r
gm=pd.read_parquet('data/cbb/games.parquet'); gm=gm[(gm.season==2027)&(gm.final==True)]
fin={int(r.game_id):(r.home_score,r.away_score) for r in gm.itertuples()}
cl=pd.read_parquet('data/cbb/closing_lines.parquet'); cl=cl[(cl.season==2027)&cl.home_spread.notna()].sort_values('priority')
spd={}
for r in cl.itertuples(): spd.setdefault(int(r.game_id),r.home_spread)
H=[]
for gid,r in last.items():
    if gid not in fin: continue
    y=1 if fin[gid][0]>fin[gid][1] else 0
    p0=r.p_home_win; mk=-spd[gid] if gid in spd else None
    def arm(w): return p0 if mk is None else Phi((r.mean_margin+w*(mk-r.mean_margin))/r.sd_margin)
    pp=arm(fz['ND']); pf=p0 if p0>=0.5 else 1-p0
    h=dict(date=str(r.pacific_date),d=ll1(y,p0)-ll1(y,pp))
    if pf>=0.75:
        side=p0>=0.5; yf=y if side else 1-y; h['fav']=1; h['g0']=yf-pf; h['gP']=yf-(pp if side else 1-pp)
    H.append(h)
print('2027 n',len(H),bootmean(H,'d'),R['S27']['all']['dll_Sp'])
Hf=[h for h in H if 'fav' in h]; print('2027 fav n',len(Hf),bootmean(Hf,'g0'),bootmean(Hf,'gP'))
chk('2027 dll_Sp',bootmean(H,'d')[0],R['S27']['all']['dll_Sp'][0]); chk('2027 gapM0',bootmean(Hf,'g0')[0],R['S27']['fav']['gap_M0'][0]); chk('2027 gapSp',bootmean(Hf,'gP')[0],R['S27']['fav']['gap_Sp'][0],2e-3)
print('\nCHECKS (name, verify, run, ok):'); 
for c in cmp: print(c)
print('ALL OK' if all(c[3] for c in cmp) else 'MISMATCH')
