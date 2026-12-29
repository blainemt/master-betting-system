#!/usr/bin/env python3
"""Round 052 scoring per PREREG.md. Paper only."""
import sys, numpy as np, pandas as pd, collections
from pathlib import Path
from scipy.stats import spearmanr
H=Path(__file__).resolve().parent; G=H.parent; OUT=H/'out'; O49=G/'round_049'/'out'
sys.path.insert(0,str(G/'round_028')); sys.path.insert(0,str(G/'round_027'))
import sig028 as S
P=S.P[S.P.date<='2026-12-14'].copy(); NG=P.groupby('date').gid.nunique().to_dict()
SG=S.GF.dropna(subset=['goals']).groupby('date').goals.mean().to_dict()
SPLIT='2026-11-18'; NB=2000; SEEDS=[50,5001,5002,5003,5004,5005]; L=[]
def pct(x,q): x=np.asarray(x,float); x=x[np.isfinite(x)]; return float(np.percentile(x,q)) if len(x) else float('nan')
def radj(s,col='imp'):
    g=s.groupby('date').agg(h=('hit','sum'),i=(col,'sum'))
    if len(g)==0 or g.i.sum()==0: return dict(R=np.nan,lo=np.nan,hi=np.nan,n=len(g),hits=0,hd=0)
    I=np.random.default_rng(5145).integers(0,len(g),(NB,len(g))); bb=g.h.values[I].sum(1)/g.i.values[I].sum(1)
    return dict(R=float(g.h.sum()/g.i.sum()),lo=pct(bb,2.5),hi=pct(bb,97.5),n=len(g),hits=int(g.h.sum()),hd=int((g.h>0).sum()))
BIG=sorted(d for d,n in NG.items() if n>=6)
# ---------- T1
L.append('## T1 rung/ask-bucket ask-shift (descriptive)')
P['ex']=(1-P.y)-(1-P.no_ask); P['half']=np.where(P.date<=SPLIT,'H1','H2')
P['rk']=P.series.str.replace('KXNHL','')+' '+P.k.astype(int).astype(str)
P['ab']=pd.cut(P.no_ask,[-1,.84,.90,.93,2],labels=['<=.84','.84-.90','.90-.93','>.93']).astype(str)
P['bk']=P.rk+' '+P.ab
tab=P.groupby(['half','bk']).agg(n=('ex','size'),ex=('ex','mean'),ask=('no_ask','mean'))
L.append('bucket excess by half (pts):')
for bk in sorted(P.bk.unique()):
    a=tab.loc[('H1',bk)] if ('H1',bk) in tab.index else None; b=tab.loc[('H2',bk)] if ('H2',bk) in tab.index else None
    L.append(f"  {bk:16s} H1 n {int(a.n) if a is not None else 0:4d} ex {a.ex*100 if a is not None else np.nan:+.1f} | H2 n {int(b.n) if b is not None else 0:4d} ex {b.ex*100 if b is not None else np.nan:+.1f}")
sk=P.groupby(['half','rk']).ex.mean(); EX={}
for (hf,bk),r in tab.iterrows():
    EX[(hf,bk)]=r.ex if r.n>=30 else sk[(hf,bk.rsplit(' ',1)[0])]
MKP={}
for m in ['ANCH10','ANCH10H']:
    dd=pd.read_csv(G/'round_033'/'fills_sides.csv'); dd['nlq']=-np.log(dd['prod']); dd['K']=np.maximum(0,dd.nlq-np.log(1000)); dd['lM']=np.log(dd.M)
    s10=dd[dd.maxgame>=10]; X10=np.column_stack([np.ones(len(s10))]+[s10[c_] for c_ in ['n','maxgame','nlq','K']]); b10=np.linalg.lstsq(X10,s10.lM.values,rcond=None)[0]
    e10=s10.lM.values-X10@b10; se10=np.sqrt((e10**2).sum()/(len(s10)-5))*np.sqrt(np.diag(np.linalg.pinv(X10.T@X10)))
    MKP[m]=(b10[1],b10[2]+(se10[2] if m=='ANCH10H' else 0.0))
for m in ['ANCH10','ANCH10H']:
    per=[]
    contrib=collections.defaultdict(lambda: collections.defaultdict(float))
    for sd in SEEDS:
        t=pd.read_csv(OUT/f'tickets_{m}_{sd}.csv'); lg=pd.read_csv(OUT/f'legs_{m}_{sd}.csv')
        lg['ab']=pd.cut(lg.ask,[-1,.84,.90,.93,2],labels=['<=.84','.84-.90','.90-.93','>.93']).astype(str); lg['bk']=lg.rk+' '+lg.ab
        lg['half']=np.where(lg.date<=SPLIT,'H1','H2')
        lg['e']=[EX.get((h,b),0.0) for h,b in zip(lg.half,lg.bk)]
        lg['la']=np.log(lg.ask); lg['ls']=np.log(np.clip(lg.ask-lg.e,.01,.995))
        ag=lg.groupby('tid').agg(la=('la','sum'),ls=('ls','sum'),n=('la','size'))
        # markup implied: imp = prod(ask)*M ; shifted = imp * prod(adj/ask)
        bn,bmv=MKP[m]; t=t.join(ag); lM=np.log(2.65)+bn*(t.legs-33.0)+bmv*(t.maxgame-3.0); t['imp_raw']=np.exp(t.la+lM); t['imp_sh']=t.imp_raw*np.exp(t.ls-t.la)
        if sd==50:
            L.append(f"{m} seed {sd} legs per ticket: legs file {len(lg)/len(t):.1f}, ticket mean {t.legs.mean():.1f}")
            chk=np.allclose(t.imp_raw,t.imp,rtol=1e-6); L.append(f"{m}: rebuilt implied matches ticket 1/pay on main seed: {chk}")
            for hf in ['H1','H2']:
                x=lg[(lg.half==hf)].copy(); x['dlog']=x.ls-x.la
                cc=x.groupby('bk').dlog.sum(); tot=cc.sum()
                for b,v in cc.items(): contrib[hf][b]+=v
                contrib[hf]['_tot']+=tot
        for lab,f in [('H1',lambda q:q[q.date<=SPLIT]),('H2',lambda q:q[q.date>SPLIT])]:
            s=f(t); r0=radj(s,'imp_raw'); r1=radj(s,'imp_sh'); per.append((sd,lab,r0,r1))
    for lab in ['H1','H2']:
        xs=[p for p in per if p[1]==lab]; main=[p for p in xs if p[0]==50][0]
        L.append(f"{m} {lab}: main raw {main[2]['R']:.2f} [{main[2]['lo']:.2f}, {main[2]['hi']:.2f}] -> shifted {main[3]['R']:.2f} [{main[3]['lo']:.2f}, {main[3]['hi']:.2f}]; seeds raw {min(p[2]['R'] for p in xs):.2f}-{max(p[2]['R'] for p in xs):.2f}, shifted {min(p[3]['R'] for p in xs):.2f}-{max(p[3]['R'] for p in xs):.2f}; {main[2]['hits']} hits")
    m1=[p for p in per if p[0]==50 and p[1]=='H1'][0]; m2=[p for p in per if p[0]==50 and p[1]=='H2'][0]
    L.append(f"{m} gap H2-H1: raw {m2[2]['R']-m1[2]['R']:.2f}, shifted {m2[3]['R']-m1[3]['R']:.2f}")
    for hf in ['H1','H2']:
        c=contrib[hf]; tot=c['_tot']
        items=sorted([(b,v) for b,v in c.items() if b!='_tot'],key=lambda x:-abs(x[1]))
        L.append(f"{m} {hf} main seed: total log-implied change {tot:+.1f} summed over legs; by bucket: "+'; '.join(f"{b} {v:+.1f} ({v/tot:.0%})" for b,v in items[:6]))
# ---------- T2
L.append('## T2 second-half 2-game 50x on 6+ game slates without Nov 23 and Dec 12')
for m in ['ANCH10','ANCH10H']:
    rows=[]
    for sd in SEEDS:
        t=pd.read_csv(OUT/f'tickets_{m}_{sd}.csv'); s=t[(t.date>SPLIT)&(~t.date.isin(['2026-11-23','2026-12-12']))]
        r=radj(s); g=s.groupby('date').hit.sum(); sh=(g/g.sum()).sort_values(ascending=False) if g.sum()>0 else g
        top2=list(sh.index[:2]); w2=radj(s[~s.date.isin(top2)])['R']
        rows.append((sd,r,sh,top2,w2))
    sd,r,sh,top2,w2=rows[0]
    L.append(f"{m} main: {r['R']:.2f} [{r['lo']:.2f}, {r['hi']:.2f}], {r['hits']} hits on {r['hd']} of {r['n']} dates; top date {sh.index[0]} {sh.iloc[0]:.0%}; w/o remaining top 2 ({', '.join(top2)}) {w2:.2f}")
    L.append(f"{m} seeds: "+', '.join(f"{x[0]}: {x[1]['R']:.2f} [{x[1]['lo']:.2f}, {x[1]['hi']:.2f}]" for x in rows)+f"; w/o remaining top 2 by seed {min(x[4] for x in rows):.2f}-{max(x[4] for x in rows):.2f}")
    s=pd.read_csv(OUT/f'tickets_{m}_50.csv'); s=s[(s.date>SPLIT)&(~s.date.isin(['2026-11-23','2026-12-12']))]
    g=s.groupby('date').agg(h=('hit','sum'),i=('imp','sum'),n=('hit','size')); g['R']=g.h/g.i; g['goals']=[SG.get(d,np.nan) for d in g.index]
    L.append(f"{m} per date: "+'; '.join(f"{d} {int(x.h)}h/{int(x.n)} R {x.R:.2f} ({x.goals:.2f}g)" for d,x in g.iterrows()))
# ---------- T3
L.append('## T3 4-game 1000x hit dates vs slate goals (outcome check)')
gl=pd.Series({d:SG.get(d,np.nan) for d in BIG}).dropna().sort_values()
rank={d:i+1 for i,d in enumerate(gl.index)}
L.append('6+ game slate dates by mean goals: '+'; '.join(f"{d} {v:.2f}" for d,v in gl.items()))
med=gl.median()
for m in ['ANCH10','ANCH10H']:
    t=pd.read_csv(O49/f'tickets_{m}_49.csv'); s=t[(t.build=='G4')&(t.band==1000)]
    g=s.groupby('date').agg(h=('hit','sum'),i=('imp','sum'),n=('hit','size'))
    hd=g[g.h>0]
    L.append(f"{m}: {int(g.h.sum())} hits; hit dates: "+'; '.join(f"{d}: {int(x.h)} hits of {int(x.n)}, slate goals {SG.get(d,np.nan):.2f} (rank {rank.get(d)} of {len(gl)} lowest-first), per-date R {x.h/x.i:.2f}" for d,x in hd.iterrows())+f"; median goals of 6+ dates {med:.2f}")
    L.append(f"{m} dates with built 1000x tickets and 0 hits ({int((g.h==0).sum())}): mean goals {np.nanmean([SG.get(d,np.nan) for d in g[g.h==0].index]):.2f}; hit dates mean goals {np.nanmean([SG.get(d,np.nan) for d in hd.index]):.2f}")
# ---------- T4
L.append('## T4 pregame features vs per-date R_adj (second-half 2-game 50x, 6+ game slates)')
gm=pd.read_csv(G/'round_025'/'games.csv'); gm['gid']=gm.gid.astype(str)
GF=S.GF.copy(); GF['gid']=GF.gid.astype(str)
pg=P[['date','gid']].drop_duplicates(); pg['gid']=pg.gid.astype(str)
pg=pg.merge(gm[['gid','line']],on='gid',how='left').merge(GF[['gid','hb','ab','BK']],on='gid',how='left')
pg['b2b']=((pg.hb=='B2B')|(pg.ab=='B2B')).astype(float)
leg=P.groupby(['date']).agg(ask=('no_ask','mean'),age=('age_h','mean'))
F=pg.groupby('date').agg(total=('line','mean'),b2b=('b2b','mean'),bk=('BK','mean'),ng=('gid','size')).join(leg)
F=F.loc[[d for d in BIG if d in F.index]]
rng=np.random.default_rng(52)
def perm_p(x,y,rho):
    c=0; N=5000
    for _ in range(N):
        if abs(spearmanr(x,rng.permutation(y)).statistic)>=abs(rho)-1e-12: c+=1
    return (c+1)/(N+1)
L.append('features by date: '+'; '.join(f"{d} tot {r.total:.2f} b2b {r.b2b:.2f} bk {r.bk:.2f} ask {r.ask:.3f} age {r.age:.1f}h" for d,r in F.iterrows()))
for m in ['ANCH10','ANCH10H']:
    t=pd.read_csv(OUT/f'tickets_{m}_50.csv')
    for lab,ds in [('second half',[d for d in BIG if d>SPLIT]),('first half',[d for d in BIG if d<=SPLIT]),('all',BIG)]:
        g=t[t.date.isin(ds)].groupby('date').agg(h=('hit','sum'),i=('imp','sum')); g['R']=g.h/g.i
        X=F.loc[g.index]
        parts=[]
        for f in ['total','b2b','bk','ask','age']:
            x=X[f].values.astype(float); ok=np.isfinite(x)
            if g.R.nunique()<2 or np.nanstd(x[ok])==0: parts.append(f"{f}: n/a"); continue
            rho=spearmanr(x[ok],g.R.values[ok]).statistic; p=perm_p(x[ok],g.R.values[ok],rho)
            hh=g.h.values[ok]>0
            mh=np.mean(x[ok][hh]) if hh.any() else np.nan; mm=np.mean(x[ok][~hh]) if (~hh).any() else np.nan
            parts.append(f"{f}: rho {rho:+.2f} (perm p {p:.3f}), mean on hit dates {mh:.3f} vs no-hit {mm:.3f}")
        L.append(f"{m} {lab} ({len(g)} dates, {int((g.h>0).sum())} hit dates): "+' | '.join(parts))
# ---------- Who missed
L.append('## Who missed (second half 2-game 50x without Nov 23 and Dec 12, main seed, both markups)')
GF2=S.GF[['gid','goals']].drop_duplicates('gid'); P['pk']=P.gid.astype(str)+':'+P.pn
info=P.merge(GF2,on='gid',how='left').groupby(['date','pk']).agg(title=('title',lambda x:' / '.join(sorted(set(x)))[:50]),team=('team','first'),opp=('opp','first'),ask=('no_ask','max'),role=('role','first'),goals=('goals','first'))
for m in ['ANCH10','ANCH10H']:
    t=pd.read_csv(G/'round_050'/'out'/f'tickets_{m}_50.csv'); s=t[(t.date>SPLIT)&(~t.date.isin(['2026-11-23','2026-12-12']))&(t.hit==0)]
    k=collections.Counter()
    for d_,bs in zip(s.date,s.bust.fillna('')):
        for pk in bs.split(';'):
            if pk: k[(d_,pk)]+=1
    L.append(f"{m}:")
    for (d_,pk),c in k.most_common(6):
        if (d_,pk) in info.index:
            i=info.loc[(d_,pk)]; L.append(f"  {d_} {i.title} ({i.team} vs {i.opp}, {i.role}, ask {i.ask:.2f}, game goals {i.goals}): killed {c}")
        else: L.append(f"  {d_} {pk}: killed {c}")
txt='\n'.join(L); print(txt); (H/'results.txt').write_text(txt+'\n')
