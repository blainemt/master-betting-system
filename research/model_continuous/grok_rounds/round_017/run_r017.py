#!/usr/bin/env python3
"""Round 017 scoring: NHL assists NO (1+, 2+) hit rate minus ask vs NBA points / NBA threes / NHL points NO at the same price. See PREREG.md."""
import json, numpy as np, pandas as pd
from pathlib import Path
H=Path(__file__).resolve().parent
FAM={'KXNHLAST':'NHL_AST','KXNHLPTS':'NHL_PTS','KXNBAPTS':'NBA_PTS','KXNBA3PT':'NBA_3PT'}
dfs=[]
for ser,f in FAM.items():
    d=pd.DataFrame([json.loads(l) for l in open(H/f'quotes_{ser}.jsonl')]); d['series']=ser; d['fam0']=f; dfs.append(d)
df=pd.concat(dfs,ignore_index=True)
cnt={}
cnt['rows']=len(df)
df=df[df.season_type==2]; cnt['regular_season']=len(df)
df=df[df.espn_status=='STATUS_FINAL']; cnt['final']=len(df)
cnt['scalar_or_other_result']=int((~df.result.isin(['yes','no'])).sum())
df=df[df.result.isin(['yes','no'])]
cnt['no_pretip_candle']=int(df.c_ts.isna().sum())
df=df[df.c_ts.notna()]
cnt['no_no_offer(yb missing/0)']=int((~(df.yb>0)).sum())
df=df[df.yb>0]
df['no_ask']=1-df.yb; df['no_bid']=1-df.ya
df['no_mid']=(df.no_ask+df.no_bid)/2
cnt['ask>=1']=int((df.no_ask>=1).sum())
df=df[df.no_ask<1]
df['y']=(df.result=='no').astype(int)
df['tipd']=pd.to_datetime(df.tip,utc=True)
df['age_h']=(df.tipd.map(lambda t:t.timestamp())-300-df.c_ts)/3600
df['date']=df.tipd.dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
def fam(r):
    if r.fam0!='NHL_AST': return r.fam0
    k=int(r.k); return 'NHL_AST_1' if k==1 else ('NHL_AST_2' if k==2 else 'NHL_AST_3+')
df['fam']=df.apply(fam,axis=1)
df['r']=df.y-df.no_ask; df['rm']=df.y-df.no_mid
df.to_csv(H/'rows_exposed.csv',index=False)
L=[f'counts: {cnt}']
L.append('quote age (h) by family: '+ '; '.join(f"{f} med {g.age_h.median():.3f} p90 {g.age_h.quantile(.9):.2f} >3h {(g.age_h>3).mean()*100:.2f}%" for f,g in df.groupby('fam')))
L.append('dates: '+', '.join(sorted(df.date.unique())[:3])+' .. '+', '.join(sorted(df.date.unique())[-2:])+f' ({df.date.nunique()} dates)')
BANDS=[(.60,.70),(.70,.80),(.80,.86),(.86,.92),(.92,.971)]
def band(a):
    for i,(b0,b1) in enumerate(BANDS):
        if b0<=a<b1: return i
    return -1
COMP=['NBA_PTS','NBA_3PT','NHL_PTS']
def boot(d,stat,cluster,B=4000,seed=17):
    rng=np.random.default_rng(seed)
    gs=d[cluster].unique(); idx={g:np.where(d[cluster].values==g)[0] for g in gs}; v=[]
    for _ in range(B):
        s=rng.choice(gs,len(gs)); ii=np.concatenate([idx[g] for g in s]); v.append(stat(d.iloc[ii]))
    v=np.array(v,dtype=float); v=v[~np.isnan(v)]
    return stat(d),np.percentile(v,2.5),np.percentile(v,97.5)
def D_stat(F,C):
    def st(d):
        f=d[d.fam==F]; c=d[d.fam.isin(C)] if isinstance(C,list) else d[d.fam==C]
        num=0;w=0
        for b in range(len(BANDS)):
            fb=f[f.b==b]; cb=c[c.b==b]
            if len(fb) and len(cb): num+=len(fb)*(fb.r.mean()-cb.r.mean()); w+=len(fb)
        return num/w if w else np.nan
    return st
def Dm_stat(F,C):
    base=D_stat(F,C)
    def st(d):
        d=d.assign(r=d.rm); return base(d)
    return st
fmt=lambda t: f'{t[0]*100:+.2f} [{t[1]*100:+.2f}, {t[2]*100:+.2f}]'
RES={}
for wname,(lo,hi) in [('PRIMARY .60-.97',(.60,.97)),('SECONDARY .80-.97',(.80,.97))]:
    coh=df[(df.no_ask>=lo)&(df.no_ask<=hi)].copy(); coh['b']=coh.no_ask.map(band)
    L.append(f'\n=== {wname}: {len(coh)} legs, {coh.gid.nunique()} games, {coh.date.nunique()} dates')
    L.append('| family | legs | games | dates | hit | NO ask | y-ask pp (game CI) | y-ask pp (date CI) | y-mid pp (game CI) | stale>3h |')
    L.append('|---|---|---|---|---|---|---|---|---|---|')
    for f in ['NHL_AST_1','NHL_AST_2','NHL_AST_3+']+COMP:
        g=coh[coh.fam==f]
        if len(g)<5: L.append(f'| {f} | {len(g)} | | | | | too few | | | |'); continue
        a=boot(g,lambda d:d.r.mean(),'gid'); ad=boot(g,lambda d:d.r.mean(),'date'); m=boot(g,lambda d:d.rm.mean(),'gid')
        RES[(wname,f)]=dict(n=len(g),games=int(g.gid.nunique()),hit=g.y.mean(),ask=g.no_ask.mean(),r=a,rd=ad,rm=m)
        L.append(f'| {f} | {len(g)} | {g.gid.nunique()} | {g.date.nunique()} | {g.y.mean():.3f} | {g.no_ask.mean():.3f} | {fmt(a)} | {fmt(ad)} | {fmt(m)} | {(g.age_h>3).mean()*100:.2f}% |')
    # band table
    L.append('\nband table: y-ask pp (legs) by family')
    L.append('| band | '+' | '.join(['NHL_AST_1','NHL_AST_2']+COMP)+' |'); L.append('|---|'+'---|'*5)
    for b,(b0,b1) in enumerate(BANDS):
        if b1<=lo or b0>=hi: continue
        cells=[]
        for f in ['NHL_AST_1','NHL_AST_2']+COMP:
            g=coh[(coh.fam==f)&(coh.b==b)]
            cells.append(f'{g.r.mean()*100:+.1f} ({len(g)}; hit {g.y.mean():.3f} ask {g.no_ask.mean():.3f})' if len(g) else '-')
        L.append(f'| {b0:.2f}-{b1:.2f} | '+' | '.join(cells)+' |')
    for F in ['NHL_AST_1','NHL_AST_2']:
        nf=coh[coh.fam==F]; 
        small = len(nf)<100 or nf.gid.nunique()<20
        for C,cname in [(COMP,'pooled')]+[(c,c) for c in COMP]:
            st=D_stat(F,C)
            g=boot(coh,st,'gid'); dcl=boot(coh,st,'date')
            gm=boot(coh,Dm_stat(F,C),'gid')
            fresh=coh[coh.age_h<=3]; gf=boot(fresh,st,'gid')
            RES[(wname,F,cname)]=dict(D=g,Ddate=dcl,Dmid=gm,Dfresh=gf,small=small)
            L.append(f'D({F} vs {cname}): game {fmt(g)} | date {fmt(dcl)} | mid {fmt(gm)} | fresh<=3h {fmt(gf)}' + (' | TOO SMALL' if small else ''))
txt='\n'.join(L); print(txt)
(H/'results.txt').write_text(txt+'\n')
json.dump({'|'.join(k):v for k,v in RES.items()},open(H/'results.json','w'),default=lambda o: list(o) if isinstance(o,tuple) else float(o),indent=1)
