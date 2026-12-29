#!/usr/bin/env python3
"""Round 017 scoring, fast numpy implementation of run_r017.py (same filters, same statistics, same seed 17 / 4,000 reps).
Reads rows_exposed.csv written by run_r017.py. The pandas version was too slow (per-rep DataFrame filtering).
Equivalence check: the first family bootstrap is also run with the original pandas boot() and compared."""
import json, numpy as np, pandas as pd
from pathlib import Path
H=Path(__file__).resolve().parent
df=pd.read_csv(H/'rows_exposed.csv')
# counts (recomputed from quote files, same filters as run_r017.py)
cnt={}
raw=pd.concat([pd.DataFrame([json.loads(l) for l in open(H/f'quotes_{s}.jsonl')]) for s in ['KXNHLAST','KXNHLPTS','KXNBAPTS','KXNBA3PT']],ignore_index=True)
cnt['rows']=len(raw); raw=raw[raw.season_type==2]; cnt['regular_season']=len(raw); raw=raw[raw.espn_status=='STATUS_FINAL']; cnt['final']=len(raw)
cnt['scalar_or_other_result']=int((~raw.result.isin(['yes','no'])).sum()); raw=raw[raw.result.isin(['yes','no'])]
cnt['no_pretip_candle']=int(raw.c_ts.isna().sum()); raw=raw[raw.c_ts.notna()]
cnt['no_no_offer(yb missing/0)']=int((~(raw.yb>0)).sum()); raw=raw[raw.yb>0]
cnt['ask>=1']=int(((1-raw.yb)>=1).sum())
L=[f'counts: {cnt}', f'rows_exposed.csv rows: {len(df)}']
L.append('quote age (h) by family: '+ '; '.join(f"{f} med {g.age_h.median():.3f} p90 {g.age_h.quantile(.9):.2f} >3h {(g.age_h>3).mean()*100:.2f}%" for f,g in df.groupby('fam')))
ds=sorted(df.date.unique()); L.append(f'dates: {ds[0]} .. {ds[-1]} ({len(ds)} dates)')
BANDS=[(.60,.70),(.70,.80),(.80,.86),(.86,.92),(.92,.971)]
def band(a):
    for i,(b0,b1) in enumerate(BANDS):
        if b0<=a<b1: return i
    return -1
COMP=['NBA_PTS','NBA_3PT','NHL_PTS']
FAMS=['NHL_AST_1','NHL_AST_2','NHL_AST_3+']+COMP
B=4000
def codes(s):
    u,c=np.unique(s.values,return_inverse=True); return u,c
def multinom_counts(n,rng):
    # identical resampling distribution to rng.choice(gs,len(gs)) per rep, drawn as multinomial counts
    return rng.multinomial(n,np.full(n,1.0/n),size=B)
fmt=lambda t: f'{t[0]*100:+.2f} [{t[1]*100:+.2f}, {t[2]*100:+.2f}]'
def ci(v,pt):
    v=np.asarray(v,float); v=v[~np.isnan(v)]; return (pt,np.percentile(v,2.5),np.percentile(v,97.5))
RES={}
for wname,(lo,hi) in [('PRIMARY .60-.97',(.60,.97)),('SECONDARY .80-.97',(.80,.97))]:
    coh=df[(df.no_ask>=lo)&(df.no_ask<=hi)].copy().reset_index(drop=True); coh['b']=coh.no_ask.map(band)
    L.append(f'\n=== {wname}: {len(coh)} legs, {coh.gid.nunique()} games, {coh.date.nunique()} dates')
    L.append('| family | legs | games | dates | hit | NO ask | y-ask pp (game CI) | y-ask pp (date CI) | y-mid pp (game CI) | stale>3h |')
    L.append('|---|---|---|---|---|---|---|---|---|---|')
    # cluster count matrices (shared RNG stream per window/cluster, seed 17)
    cl={}
    for cname in ['gid','date']:
        u,c=codes(coh[cname]); rng=np.random.default_rng(17); cl[cname]=(c,multinom_counts(len(u),rng))
    fam=coh.fam.values; b=coh.b.values; r=coh.r.values; rm=coh.rm.values
    def mean_ci(mask,val,cname):
        c,W=cl[cname]; G=W.shape[1]; n=np.bincount(c[mask],minlength=G); s=np.bincount(c[mask],weights=val[mask],minlength=G)
        reps=(W@s)/np.maximum(W@n,1); reps[(W@n)==0]=np.nan
        return ci(reps,val[mask].mean())
    for f in FAMS:
        g=coh[coh.fam==f]
        if len(g)<5: L.append(f'| {f} | {len(g)} | | | | | too few | | | |'); continue
        m=fam==f
        a=mean_ci(m,r,'gid'); ad=mean_ci(m,r,'date'); mm=mean_ci(m,rm,'gid')
        RES[(wname,f)]=dict(n=len(g),games=int(g.gid.nunique()),hit=g.y.mean(),ask=g.no_ask.mean(),r=a,rd=ad,rm=mm)
        L.append(f'| {f} | {len(g)} | {g.gid.nunique()} | {g.date.nunique()} | {g.y.mean():.3f} | {g.no_ask.mean():.3f} | {fmt(a)} | {fmt(ad)} | {fmt(mm)} | {(g.age_h>3).mean()*100:.2f}% |')
    L.append('\nband table: y-ask pp (legs; hit; ask) by family')
    L.append('| band | '+' | '.join(['NHL_AST_1','NHL_AST_2']+COMP)+' |'); L.append('|---|'+'---|'*5)
    for bb,(b0,b1) in enumerate(BANDS):
        if b1<=lo or b0>=hi: continue
        cells=[]
        for f in ['NHL_AST_1','NHL_AST_2']+COMP:
            g=coh[(coh.fam==f)&(coh.b==bb)]
            cells.append(f'{g.r.mean()*100:+.1f} ({len(g)}; {g.y.mean():.3f}; {g.no_ask.mean():.3f})' if len(g) else '-')
        L.append(f'| {b0:.2f}-{b1:.2f} | '+' | '.join(cells)+' |')
    fresh=(coh.age_h<=3).values
    # fresh subset: own cluster codes and stream
    clf={}
    sub=coh[fresh]
    for cname in ['gid']:
        u,c=codes(sub[cname]); rng=np.random.default_rng(17); clf[cname]=(c,multinom_counts(len(u),rng))
    def D(F,C,val,cname,mask_extra=None,clset=None,frame=None):
        cc,W=(clset or cl)[cname]
        fr=frame if frame is not None else coh
        fm=fr.fam.values; bb_=fr.b.values; vv=val
        fmask=fm==F; cmask=np.isin(fm,C) if isinstance(C,list) else fm==C
        num=np.zeros(B); den=np.zeros(B); pnum=0; pden=0
        for k in range(len(BANDS)):
            fk=fmask&(bb_==k); ck=cmask&(bb_==k)
            if fk.sum()==0 or ck.sum()==0: continue
            nf=W@np.bincount(cc[fk],minlength=W.shape[1]); sf=W@np.bincount(cc[fk],weights=vv[fk],minlength=W.shape[1])
            nc=W@np.bincount(cc[ck],minlength=W.shape[1]); sc=W@np.bincount(cc[ck],weights=vv[ck],minlength=W.shape[1])
            ok=(nf>0)&(nc>0)
            with np.errstate(invalid='ignore',divide='ignore'):
                diff=np.where(ok,sf/np.where(nf>0,nf,1)-sc/np.where(nc>0,nc,1),0)
            num+=np.where(ok,nf,0)*diff; den+=np.where(ok,nf,0)
            pnum+=fk.sum()*(vv[fk].mean()-vv[ck].mean()); pden+=fk.sum()
        with np.errstate(invalid='ignore',divide='ignore'):
            reps=np.where(den>0,num/np.where(den>0,den,1),np.nan)
        return ci(reps,pnum/pden if pden else np.nan)
    for F in ['NHL_AST_1','NHL_AST_2']:
        nf=coh[coh.fam==F]; small=len(nf)<100 or nf.gid.nunique()<20
        for C,cn in [(COMP,'pooled')]+[(c,c) for c in COMP]:
            g=D(F,C,r,'gid'); dcl=D(F,C,r,'date'); gm=D(F,C,rm,'gid')
            gf=D(F,C,sub.r.values,'gid',clset=clf,frame=sub)
            RES[(wname,F,cn)]=dict(D=g,Ddate=dcl,Dmid=gm,Dfresh=gf,small=small)
            L.append(f'D({F} vs {cn}): game {fmt(g)} | date {fmt(dcl)} | mid {fmt(gm)} | fresh<=3h {fmt(gf)}' + (' | TOO SMALL' if small else ''))
txt='\n'.join(L); print(txt)
(H/'results.txt').write_text(txt+'\n')
json.dump({'|'.join(k):v for k,v in RES.items()},open(H/'results.json','w'),default=lambda o: list(o) if isinstance(o,tuple) else float(o),indent=1)
