#!/usr/bin/env python3
"""Round 025: NHL quiet-game selection (open total, DFO goalie, pace) for all-NO HY stacks vs random NHL games at real 250x/500x/1000x; same-game markup check in real fills. See PREREG.md. Paper only, read-only inputs."""
import numpy as np, pandas as pd, math, json, sqlite3, collections, sys
from pathlib import Path
from multiprocessing import Pool
H=Path(__file__).resolve().parent; MB=Path('/workspace/master-betting')
B0,B1=0.143,0.0097
def logM(n): return B0+B1*n
def logM2(n,ng): return 0.161+0.0065*n+0.040-0.163+0.0246*n/ng
BANDS={250:(200,320),500:(400,640),1000:(800,1280)}
# ---------------- legs (NHL HY pool, no low rungs)
d0=pd.read_csv(H.parent/'round_017'/'rows_exposed.csv')
d0['k']=pd.to_numeric(d0.k,errors='coerce')
d0=d0[(d0.age_h<=3)&d0.series.isin(['KXNHLPTS','KXNHLAST'])].copy()
d0['player']=d0.ticker.str.rsplit('-',n=1).str[0]
d0['A']=(d0.series=='KXNHLPTS')&(d0.k>=2)
d0['S']=d0.series=='KXNHLAST'
d0['L']=(d0.series=='KXNHLPTS')&(d0.k==1)
d0['fam']=np.where(d0.S,np.where(d0.k==1,'AST k=1','AST k>=2'),np.where(d0.k==2,'PTS k=2','PTS k>=3'))
def pick(x,ctr):
    x=x.copy(); x['dist']=(x.no_ask-ctr).abs()
    return x.sort_values(['dist','k'],ascending=[True,False]).drop_duplicates(['date','series','player'])
base=d0[~d0.L&(d0.A|d0.S)]
t1=pick(base[(base.no_ask>=.80)&(base.no_ask<=.88)],.84); t1['tier']=1
rest=base[(base.no_ask>.88)&(base.no_ask<=.97)]
rest=rest.merge(t1[['date','series','player']].assign(_h=1),on=['date','series','player'],how='left')
t2=pick(rest[rest._h.isna()].drop(columns='_h'),.88); t2['tier']=2
PF=pd.concat([t1,t2]); PF['gid']=PF.gid.astype(str)
# ---------------- game features
c=sqlite3.connect(f'file:{MB}/data/game_lines.db?mode=ro',uri=True)
gl=pd.read_sql("select game_date,event_key,home,away,line,over_price,under_price,source_url from game_lines where sport='NHL' and market='total' and is_open=1",c)
gl['gid']=gl.source_url.str.extract(r'event=(\d+)')[0]; gl=gl.dropna(subset=['gid']).drop_duplicates('gid')
def am(p): return np.where(p<0,-p/(-p+100),100/(p+100))
po=am(gl.over_price.values.astype(float)); pu=am(gl.under_price.values.astype(float))
gl['p_over']=po/(po+pu); gl['E']=gl.line+(gl.p_over-0.5)
ev=pd.read_sql("select e.event_key,e.game_date,e.home,e.away,r.home_score hs,r.away_score as_ from game_events e join game_results r using(event_key) where e.sport='NHL'",c)
ev=ev.dropna(subset=['hs'])
hist=pd.concat([ev.assign(team=ev.home,gf=ev.hs,ga=ev.as_),ev.assign(team=ev.away,gf=ev.as_,ga=ev.hs)])[['event_key','game_date','team','gf','ga']]
c2=sqlite3.connect(f'file:{MB}/data/lineups.db?mode=ro',uri=True)
dfo=pd.read_sql("select snapshot_day,captured_at,teamAbbreviation team,name from dfo_lines where positionIdentifier='g1'",c2)
dfo['cap']=pd.to_datetime(dfo.captured_at,utc=True)
dfo=dfo.sort_values('cap').drop_duplicates(['snapshot_day','team'])
hist=hist.merge(dfo[['snapshot_day','team','name']].rename(columns={'snapshot_day':'game_date','name':'g1'}),on=['game_date','team'],how='left')
tips=d0.groupby(d0.gid.astype(str)).tip.first()
G=gl[gl.gid.isin(set(PF.gid))].copy()
G['tip']=pd.to_datetime(G.gid.map(tips),utc=True)
G=G.merge(ev[['event_key','hs','as_']],on='event_key',how='left'); G['goals']=G.hs+G.as_
rows=[]
for r in G.itertuples():
    pace=[];gaa=[];bk=[];gn=[]
    for tm in (r.home,r.away):
        h=hist[(hist.team==tm)&(hist.game_date<r.game_date)]
        pace.append((h.gf+h.ga).mean() if len(h)>=3 else np.nan)
        s=dfo[(dfo.team==tm)&(dfo.snapshot_day==r.game_date)]
        g1=s.name.iloc[0] if len(s) and s.cap.iloc[0]<r.tip else None
        gn.append(g1)
        if g1 is None: gaa.append(np.nan); bk.append(np.nan); continue
        hg=h[h.g1==g1]
        gaa.append(hg.ga.mean() if len(hg)>=3 else (h.ga.mean() if len(h)>=1 else np.nan))
        prior=dfo[(dfo.team==tm)&(dfo.snapshot_day<r.game_date)]
        bk.append(float(prior.name.mode().iloc[0]!=g1) if len(prior)>=3 else np.nan)
    rows.append(dict(gid=r.gid,P=np.mean(pace) if not any(np.isnan(pace)) else np.nan,G=np.mean(gaa) if not any(np.isnan(gaa)) else np.nan,
                     backups=np.nansum(bk) if not all(np.isnan(bk)) else np.nan,goalies=' / '.join(str(x) for x in gn)))
G=G.merge(pd.DataFrame(rows),on='gid')
G['T']=G.E
for s in ['T','P','G']: G['z'+s]=(G[s]-G[s].mean())/G[s].std()
G['Q']=G[['zT','zP','zG']].mean(axis=1,skipna=True)
G['match']=G.away+' @ '+G.home
date_of=PF.groupby('gid').date.first(); G['date']=G.gid.map(date_of)
G=G.dropna(subset=['T'])
PF=PF[PF.gid.isin(set(G.gid))]
POOL={(dt,g):(gg.no_ask.values.astype(float),gg.y.values.astype(int),gg.tier.values.astype(int),gg.fam.values,(gg.title.astype(str)+' ['+gg.no_ask.round(2).astype(str)+']').values) for (dt,g),gg in PF.groupby(['date','gid'])}
GD={dt:g for dt,g in G.groupby('date')}
dates_sel=sorted(dt for dt,g in GD.items() if len(g)>=2)
def simulate(args):
    seed,builds=args; rng=np.random.default_rng(seed); out=[]; feas=[]
    def build_once(ask,tier,lo,hi):
        llo=math.log(lo); lhi=math.log(hi); lp=0.0; n=0
        order=np.concatenate([rng.permutation(np.flatnonzero(tier==1)),rng.permutation(np.flatnonzero(tier==2))])
        for i,j in enumerate(order):
            n+=1; lp-=math.log(ask[j]); u=lp-logM(n)
            if u>=llo: return None if u>lhi else order[:i+1]
        return None
    for date in dates_sel:
        g=GD[date]
        for di in range(200):
            ng=int(rng.integers(1,3)); rnd=list(rng.choice(g.gid.values,ng,replace=False))
            for b in builds:
                if b=='NR': sel=rnd
                else:
                    col={'QS':'Q','LS':'Q','QT':'T','QP':'P','QG':'G'}[b]; gg=g.dropna(subset=[col])
                    if len(gg)<max(ng,2): sel=None
                    else: sel=list(gg.sort_values(col,ascending=(b!='LS')).gid.values[:ng])
                parts=[POOL[(date,x)] for x in sel if (date,x) in POOL] if sel else []
                for band in BANDS:
                    o=None
                    if parts:
                        ask=np.concatenate([p[0] for p in parts]); y=np.concatenate([p[1] for p in parts]); tier=np.concatenate([p[2] for p in parts])
                        lo,hi=BANDS[band]
                        if -np.log(ask).sum()-logM(len(ask))>=math.log(lo):
                            for _ in range(30):
                                o=build_once(ask,tier,lo,hi)
                                if o is not None: break
                    feas.append((seed,date,di,ng,b,band,o is not None))
                    if o is None: continue
                    fam=np.concatenate([p[3] for p in parts]); ttl=np.concatenate([p[4] for p in parts]); yy=y[o]
                    bust=[i for i in o if y[i]==0]
                    out.append((seed,date,di,ng,b,band,'|'.join(sel),int(yy.all()),float(-np.log(ask[o]).sum()),len(o),
                                ';'.join(fam[bust]),';'.join(ttl[bust]),len(bust)))
    t=pd.DataFrame(out,columns=['seed','date','draw','ngames','build','band','gids','hit','lask','legs','bustfam','bustlegs','nbust'])
    t['pay']=np.minimum(np.exp(t.lask-logM(t.legs)),1000.0); t['imp']=1/t.pay; t['pnl']=t.hit*t.pay-1
    t['pay2']=np.minimum(np.exp(t.lask-logM2(t.legs,t.ngames)),1000.0); t['imp2']=1/t.pay2
    return t,pd.DataFrame(feas,columns=['seed','date','draw','ngames','build','band','built'])
dates=np.array(dates_sel); brng=np.random.default_rng(2525); NB=2000
IDX=brng.integers(0,len(dates),(NB,len(dates)))
def agg(s,cols): return s.groupby('date')[cols].sum().reindex(dates).fillna(0).values
def ci(x):
    x=x[np.isfinite(x)]; return [float('nan')]*2 if len(x)==0 else [float(np.percentile(x,2.5)),float(np.percentile(x,97.5))]
def ratio(s,num,den):
    a=agg(s,[num,den]); S=a[IDX].sum(1)
    with np.errstate(all='ignore'): r=S[:,0]/S[:,1]
    return float(a[:,0].sum()/a[:,1].sum()), ci(r)
def rr(s1,s2,num,den):
    a=agg(s1,[num,den]); b=agg(s2,[num,den]); A=a[IDX].sum(1); Bm=b[IDX].sum(1)
    with np.errstate(all='ignore'): r=(A[:,0]/A[:,1])/(Bm[:,0]/Bm[:,1])
    return float((a[:,0].sum()/a[:,1].sum())/(b[:,0].sum()/b[:,1].sum())), ci(r)
def call(lo,hi,one=1.0): return 'SUPPORTED' if lo>one else ('REFUTED' if hi<one else 'INCONCLUSIVE')
if __name__=='__main__':
    L=[]; J={'h1':{},'tickets':{},'paired':{},'seeds':{},'h3':{},'autopsy':{}}
    L.append(f'NHL games with open total and HY pool legs: {len(G)} on {G.date.nunique()} dates ({G.date.min()} to {G.date.max()}); dates with >=2 such games: {len(dates_sel)}; P present {G.P.notna().sum()}, G present {G.G.notna().sum()}, backups flag present {G.backups.notna().sum()}; pool legs {len(PF)} (A-NHL {int(PF.A.sum())}, AST {int(PF.S.sum())})')
    L.append(f'Total line counts: {G.line.value_counts().to_dict()}; legs/game median {PF.groupby(["date","gid"]).size().median():.0f} (min {PF.groupby(["date","gid"]).size().min()}, max {PF.groupby(["date","gid"]).size().max()})')
    # ---------- H1 game level
    L.append('## H1 — game level: quiet tercile vs loud tercile (date-clustered CI)')
    gl_rows=[]
    for gid,gg in PF.groupby('gid'):
        gs=gg.sort_values('no_ask'); r=dict(gid=gid,date=gg.date.iloc[0],ny=int(gg.y.sum()),sa=float(gg.no_ask.sum()),n=len(gg),bustN=int((gg.y==0).sum()))
        for K in (10,20):
            if len(gs)>=K: r[f'h{K}']=int(gs.y.values[:K].all()); r[f'p{K}']=float(np.prod(gs.no_ask.values[:K]))
            else: r[f'h{K}']=0; r[f'p{K}']=0.0
        gl_rows.append(r)
    GL=pd.DataFrame(gl_rows).merge(G[['gid','T','P','G','Q','goals','line','backups','match','goalies','E']],on='gid')
    for s in ['T','P','G','Q']:
        x=GL.dropna(subset=[s]); q1,q2=x[s].quantile([1/3,2/3]); qu=x[x[s]<=q1]; lo_=x[x[s]>=q2]
        res={}
        for nm,num,den in [('legR','ny','sa'),('K10','h10','p10'),('K20','h20','p20')]:
            Rq,cq=ratio(qu,num,den); Rl,cl=ratio(lo_,num,den); p,rc=rr(qu,lo_,num,den)
            res[nm]=dict(Rq=Rq,cq=cq,Rl=Rl,cl=cl,ratio=p,ratio_ci=rc,hits_q=int(qu[num].sum()) if nm!='legR' else None,hits_l=int(lo_[num].sum()) if nm!='legR' else None)
            L.append(f'{s} {nm}: quiet n {len(qu)} R {Rq:.3f} [{cq[0]:.3f}, {cq[1]:.3f}]'+(f' hits {int(qu[num].sum())}' if nm!='legR' else '')+f' | loud n {len(lo_)} R {Rl:.3f} [{cl[0]:.3f}, {cl[1]:.3f}]'+(f' hits {int(lo_[num].sum())}' if nm!='legR' else '')+f' | ratio {p:.2f} [{rc[0]:.2f}, {rc[1]:.2f}] {call(rc[0],rc[1])}')
        y=x.dropna(subset=['goals']); rs=y[[s,'goals']].corr('spearman').iloc[0,1]
        bs=[]; dd=y.date.unique(); grp={d:y[y.date==d] for d in dd}; rg=np.random.default_rng(7)
        for _ in range(500):
            yy=pd.concat([grp[d] for d in rg.choice(dd,len(dd))]); bs.append(yy[[s,'goals']].corr('spearman').iloc[0,1])
        L.append(f'{s} Spearman with actual total goals: {rs:+.3f} [{np.percentile(bs,2.5):+.3f}, {np.percentile(bs,97.5):+.3f}] (n {len(y)}); mean goals quiet {qu.goals.mean():.2f} vs loud {lo_.goals.mean():.2f}')
        res['spearman']=dict(r=rs,ci=[float(np.percentile(bs,2.5)),float(np.percentile(bs,97.5))]); J['h1'][s]=res
    # leg-ask level: does the market already price quiet games? mean NO ask of quiet vs loud by Q
    x=GL.dropna(subset=['Q']); q1,q2=x.Q.quantile([1/3,2/3])
    L.append(f'Mean NO ask per leg, quiet vs loud Q tercile: {(x[x.Q<=q1].sa.sum()/x[x.Q<=q1].n.sum()):.4f} vs {(x[x.Q>=q2].sa.sum()/x[x.Q>=q2].n.sum()):.4f}; NO win {(x[x.Q<=q1].ny.sum()/x[x.Q<=q1].n.sum()):.4f} vs {(x[x.Q>=q2].ny.sum()/x[x.Q>=q2].n.sum()):.4f}')
    GL.to_csv(H/'games.csv',index=False)
    # ---------- H2 tickets main seed
    BL=['QS','NR','QT','QP','QG','LS']
    t,F=simulate((25,BL)); t.to_csv(H/'tickets.csv',index=False)
    L.append('## H2 — tickets, main seed 25, real post-markup (round 021 fit); sens = round 024 concentration fit (same tickets, re-priced)')
    L.append('| build | band | built (1g/2g) | tickets | legs | hits (slates) | R_adj [CI] | $1 P&L [CI] | R_adj sens [CI] |'); L.append('|---|---|---|---|---|---|---|---|---|')
    for b in BL:
        for band in BANDS:
            f=F[(F.build==b)&(F.band==band)]; s=t[(t.build==b)&(t.band==band)]
            bs=float(f.built.mean()); b1=float(f[f.ngames==1].built.mean()); b2=float(f[f.ngames==2].built.mean())
            if len(s)==0: L.append(f'| {b} | {band}x | {bs:.2f} ({b1:.2f}/{b2:.2f}) | 0 |'); J['tickets'][f'{b}_{band}']=dict(n=0,built=bs); continue
            Rv,rc=ratio(s,'hit','imp'); R2,rc2=ratio(s,'hit','imp2'); a=agg(s,['pnl']); cnt=s.groupby('date').size().reindex(dates).fillna(0).values
            S=a[IDX].sum(1)[:,0]/np.maximum(cnt[IDX].sum(1),1); pc=ci(S); sh=int(s.groupby('date').hit.max().sum())
            J['tickets'][f'{b}_{band}']=dict(n=len(s),built=bs,built1=b1,built2=b2,legs=float(s.legs.mean()),hits=int(s.hit.sum()),slates=sh,R=Rv,R_ci=rc,pnl=float(s.pnl.mean()),pnl_ci=pc,R_sens=R2,R_sens_ci=rc2)
            L.append(f'| {b} | {band}x | {bs:.2f} ({b1:.2f}/{b2:.2f}) | {len(s)} | {s.legs.mean():.1f} | {int(s.hit.sum())} ({sh}) | {Rv:.2f} [{rc[0]:.2f}, {rc[1]:.2f}] | {s.pnl.mean():+.2f} [{pc[0]:+.2f}, {pc[1]:+.2f}] | {R2:.2f} [{rc2[0]:.2f}, {rc2[1]:.2f}] |')
    L.append('## H2 — paired vs NR (same draw, both built): $1 P&L diff; built-share diff')
    for b in ['QS','QT','QP','QG','LS']:
        for band in BANDS:
            a_=t[(t.build==b)&(t.band==band)].set_index(['date','draw']); n_=t[(t.build=='NR')&(t.band==band)].set_index(['date','draw'])
            w=a_[['hit','pnl','legs']].join(n_[['hit','pnl','legs']],lsuffix='_q',rsuffix='_n',how='inner').reset_index()
            fb=F[(F.band==band)&F.build.isin([b,'NR'])].pivot_table(index=['date','draw'],columns='build',values='built').reset_index()
            fb['d']=fb[b].astype(float)-fb['NR'].astype(float); fb['one']=1.0; bd,bdc=ratio(fb,'d','one')
            if len(w)==0: L.append(f'{b}-NR {band}x: no pairs; built diff {bd:+.2f}'); continue
            w['dp']=w.pnl_q-w.pnl_n; w['one']=1.0; Dv,dc=ratio(w,'dp','one'); v=call(dc[0],dc[1],0.0)
            J['paired'][f'{b}_{band}']=dict(pairs=len(w),hits_q=int(w.hit_q.sum()),hits_n=int(w.hit_n.sum()),dp=Dv,ci=dc,verdict=v,built_diff=bd,built_diff_ci=bdc)
            L.append(f'{b}-NR {band}x: pairs {len(w)} legs {w.legs_q.mean():.1f} vs {w.legs_n.mean():.1f} hits {int(w.hit_q.sum())} vs {int(w.hit_n.sum())} | $1 P&L diff {Dv:+.3f} [{dc[0]:+.3f}, {dc[1]:+.3f}] {v} | built diff {bd:+.3f} [{bdc[0]:+.3f}, {bdc[1]:+.3f}]')
    # ---------- autopsy (QS main seed)
    L.append('## Autopsy — QS top-1 quiet game per date (1-game tickets): every built band')
    q=t[(t.build=='QS')&(t.ngames==1)]
    gg_=q.groupby(['date','gids']).agg(n=('hit','size'),hits=('hit','sum'),legs=('legs','mean')).reset_index()
    gg_=gg_.merge(GL.rename(columns={'gid':'gids'})[['gids','match','line','E','P','G','goals','goalies','legR' if False else 'ny','n','sa']].rename(columns={'n':'pool_n'}),on='gids',how='left')
    gg_['legR']=gg_.ny/gg_.sa
    for r in gg_.sort_values('date').itertuples():
        L.append(f'{r.date} {r.match:10s} total {r.line} E {r.E:.2f} pace {r.P:.2f} gGA {r.G if pd.notna(r.G) else float("nan"):.2f} goals {r.goals:.0f} | tickets {r.n} hit {r.hits} | pool legR {r.legR:.3f}')
    fc=collections.Counter(); lc=collections.Counter()
    for r in q[q.hit==0].itertuples():
        for f_ in (r.bustfam.split(';') if r.bustfam else []): fc[f_]+=1
    for r in t[(t.build=='QS')&(t.hit==0)].drop_duplicates(['date','gids','band']).itertuples():
        for l_ in (r.bustlegs.split(';') if r.bustlegs else []): lc[l_]+=1
    L.append(f'Busting legs by family (QS 1-game misses, ticket-weighted): {dict(fc.most_common())}')
    L.append(f'Most frequent busting legs (QS misses, one count per date/game-set/band): {lc.most_common(25)}')
    cash=gg_[gg_.hits>0]; bust=gg_[gg_.hits==0]
    L.append(f'QS 1-game game-sets that cashed at least once: {len(cash)}, mean goals {cash.goals.mean():.2f}, mean E {cash.E.mean():.2f}, pace {cash.P.mean():.2f}, gGA {cash.G.mean():.2f} | never cashed: {len(bust)}, goals {bust.goals.mean():.2f}, E {bust.E.mean():.2f}, pace {bust.P.mean():.2f}, gGA {bust.G.mean():.2f}')
    J['autopsy']=dict(games=gg_.to_dict('records'),bustfam=dict(fc),toplegs=lc.most_common(40))
    # ---------- seeds
    seeds=list(range(2501,2506))
    with Pool(5) as pp: res=pp.map(simulate,[(sd,['QS','NR']) for sd in seeds])
    T=pd.concat([r[0] for r in res]); T.to_csv(H/'seed_tickets.csv',index=False)
    L.append('## Seeds 2501-2505: QS vs NR R_adj and paired $1 P&L diff')
    for band in BANDS:
        diffs=[];rq=[];rn=[]
        for sd in seeds:
            s=T[(T.seed==sd)&(T.band==band)]; a_=s[s.build=='QS'].set_index(['date','draw']); n_=s[s.build=='NR'].set_index(['date','draw'])
            w=a_[['pnl']].join(n_[['pnl']],lsuffix='_q',rsuffix='_n',how='inner')
            diffs.append(float((w.pnl_q-w.pnl_n).mean()) if len(w) else float('nan'))
            rq.append(ratio(s[s.build=='QS'],'hit','imp')[0] if (s.build=='QS').any() else float('nan')); rn.append(ratio(s[s.build=='NR'],'hit','imp')[0] if (s.build=='NR').any() else float('nan'))
        s=T[T.band==band]; PQ,pq=ratio(s[s.build=='QS'],'hit','imp'); PN,pn=ratio(s[s.build=='NR'],'hit','imp')
        npos=int(np.sum(np.array(diffs)>0)); cl='SIGN-STABLE' if npos>=4 and (PQ>PN) else ('SIGN-STABLE-NEG' if npos<=1 and PQ<PN else 'UNSTABLE')
        J['seeds'][str(band)]=dict(diffs=diffs,RQ=rq,RN=rn,pooledQ=PQ,pooledQ_ci=pq,pooledN=PN,pooledN_ci=pn,call=cl)
        L.append(f'{band}x: QS R '+' '.join(f'{v:.2f}' for v in rq)+' | NR R '+' '.join(f'{v:.2f}' for v in rn)+' | diff '+' '.join(f'{v:+.2f}' for v in diffs)+f' | pooled QS {PQ:.2f} [{pq[0]:.2f}, {pq[1]:.2f}] NR {PN:.2f} [{pn[0]:.2f}, {pn[1]:.2f}] -> {cl}')
    # ---------- H3 real fills
    L.append('## H3 — real fills: same-game NHL concentration')
    sys.path.insert(0,str(H.parent/'round_021'))
    rowsj=[json.loads(l) for l in open(MB/'data/real_kalshi_combos.jsonl') if l.strip()]
    cm=pd.read_csv(H.parent/'round_021'/'combos_markup.csv'); keep=set(cm.k)
    def num(x):
        try: x=float(x); return x if math.isfinite(x) else None
        except Exception: return None
    conc={}
    for r in rowsj:
        k=r.get('ticker') or r.get('market_ticker') or r.get('mve')
        if k not in keep or k in conc: continue
        Lg=r.get('legs')
        if not isinstance(Lg,list) or not Lg: continue
        ids=[]
        for l in Lg:
            if not isinstance(l,dict): ids=None; break
            tt=l.get('market_ticker') or l.get('ticker') or (l.get('leg') or '').rsplit(':',1)[0]
            if not tt: ids=None; break
            ids.append(tt)
        if not ids: continue
        cnt=collections.Counter((tt.split('-')[0][:5],tt.split('-')[1] if '-' in tt else tt) for tt in ids)
        nhl=collections.Counter(g for (sp,g),v in cnt.items() for _ in range(v) if sp=='KXNHL')
        conc[k]=dict(maxgame=max(cnt.values()),nhl_maxgame=max(nhl.values()) if nhl else 0,topshare=max(cnt.values())/len(ids),nhl_legs=sum(nhl.values()))
    C=cm.merge(pd.DataFrame.from_dict(conc,orient='index').reset_index().rename(columns={'index':'k'}),on='k',how='left')
    L.append(f'fills priced (round 021 set): {len(cm)}; with leg tickers resolved: {C.maxgame.notna().sum()}; legs range {cm.n.min()}-{cm.n.max()}')
    for th in (5,10,15,20,25):
        L.append(f'  fills with >= {th} legs in ONE NHL game: {int((C.nhl_maxgame>=th).sum())}; >= {th} legs in one game (any sport): {int((C.maxgame>=th).sum())}')
    L.append(f'  max legs in one NHL game in any fill: {int(C.nhl_maxgame.max())}; max legs in one game any sport: {int(C.maxgame.max())}; fills with <=2 games: {int((C.ngames<=2).sum())} (max legs {int(C[C.ngames<=2].n.max()) if (C.ngames<=2).any() else 0})')
    top=C.sort_values('nhl_maxgame',ascending=False).head(8)
    for r in top.itertuples(): L.append(f'  {r.date} legs {r.n} games {r.ngames} nhl_maxgame {r.nhl_maxgame} mult {r.mult:.0f}x M {r.M:.2f}')
    s=C.dropna(subset=['maxgame']); J['h3']=dict(n=len(s),n_nhl5=int((s.nhl_maxgame>=5).sum()),max_nhl_game=int(s.nhl_maxgame.max()),max_game=int(s.maxgame.max()))
    if (s.nhl_maxgame>=5).sum()>=10:
        X=np.c_[np.ones(len(s)),s.n,s.maxgame,(s.nhl_legs>0).astype(float)]; yv=np.log(s.M.values)
        cf=np.linalg.lstsq(X,yv,rcond=None)[0]; res_=yv-X@cf; sig=np.sqrt(res_@res_/(len(s)-4)); cov=sig**2*np.linalg.inv(X.T@X); se=np.sqrt(np.diag(cov))
        L.append(f'  fit log M = {cf[0]:.3f} + {cf[1]:.4f} legs + {cf[2]:.4f} maxgame (se {se[2]:.4f}) + {cf[3]:.3f} hasNHL; M at 60 legs/maxgame 60 = {math.exp(cf[0]+cf[1]*60+cf[2]*60+cf[3]):.2f}, at 60 legs/maxgame 30 = {math.exp(cf[0]+cf[1]*60+cf[2]*30+cf[3]):.2f} (EXTRAPOLATED past maxgame {int(s.maxgame.max())})')
        J['h3']['fit']=dict(coef=list(map(float,cf)),se=list(map(float,se)))
    else: L.append('  too few same-game NHL fills to fit concentration (prereg needs >= 10 with >= 5 legs in one NHL game)')
    txt='\n'.join(L); print(txt); (H/'results.txt').write_text(txt+'\n'); (H/'results.json').write_text(json.dumps(J,indent=1,default=float))
