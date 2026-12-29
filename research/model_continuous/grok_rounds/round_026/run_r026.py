#!/usr/bin/env python3
"""Round 026: drop TOP (F1/PP1 forwards) legs, refill F_LOW/D_NOPP, 2-game NHL all-NO HY stacks vs random 2-game NHL at real 250x/500x/1000x. See PREREG.md. Paper only, read-only inputs."""
import numpy as np, pandas as pd, math, json, sqlite3, collections, unicodedata, re
from pathlib import Path
from multiprocessing import Pool
H=Path(__file__).resolve().parent; MB=Path('/workspace/master-betting')
B0,B1=0.143,0.0097
def logM(n): return B0+B1*n
def logMc(n,mg): return 0.099+0.0063*n+0.0156*mg+0.098
BANDS={250:(200,320),500:(400,640),1000:(800,1280)}
def nm(s):
    s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower(); return re.sub(r'[^a-z]','',s)
d0=pd.read_csv(H.parent/'round_017'/'rows_exposed.csv')
d0['k']=pd.to_numeric(d0.k,errors='coerce')
d0=d0[(d0.age_h<=3)&d0.series.isin(['KXNHLPTS','KXNHLAST'])].copy()
d0['player']=d0.ticker.str.rsplit('-',n=1).str[0]
d0['A']=(d0.series=='KXNHLPTS')&(d0.k>=2); d0['S']=d0.series=='KXNHLAST'; d0['L']=(d0.series=='KXNHLPTS')&(d0.k==1)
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
PF['pn']=PF.title.str.split(':').str[0].map(nm); PF['tipT']=pd.to_datetime(PF.tip,utc=True)
# ---- roles from latest pregame DFO capture (<=3 days before tip)
c2=sqlite3.connect(f'file:{MB}/data/lineups.db?mode=ro',uri=True)
f=pd.read_sql("select captured_at,teamAbbreviation team,name,groupIdentifier grp from dfo_lines",c2)
f['cap']=pd.to_datetime(f.captured_at,utc=True); f['pn']=f.name.map(nm)
def role_of(gs):
    gs=set(gs); isD=any(g in gs for g in ('d1','d2','d3','d4')); fl=[g for g in ('f1','f2','f3','f4') if g in gs]
    pp1='pp1' in gs; pp2='pp2' in gs
    if isD: return 'D_PP' if (pp1 or pp2) else 'D_NOPP'
    if fl or pp1 or pp2:
        if 'f1' in gs or pp1: return 'TOP'
        if pp2: return 'F_PP2'
        return 'F_LOW'
    return 'UNK'
pr=f.groupby(['pn','cap']).agg(grps=('grp',lambda s:tuple(sorted(set(s)))),team=('team','first')).reset_index()
pr['role']=pr.grps.map(role_of); pr=pr.sort_values('cap')
lk=PF[['pn','tipT']].drop_duplicates().sort_values('tipT')
m=pd.merge_asof(lk,pr[['pn','cap','role','grps']].rename(columns={'cap':'capT'}),left_on='tipT',right_on='capT',by='pn',direction='backward',tolerance=pd.Timedelta('3D'))
PF=PF.merge(m,on=['pn','tipT'],how='left'); PF['role']=PF.role.fillna('UNK')
# team-level eligibility: both teams captured pregame within 3 days
tc=f.groupby(['team','cap']).size().reset_index()[['team','cap']].sort_values('cap')
c=sqlite3.connect(f'file:{MB}/data/game_lines.db?mode=ro',uri=True)
gl=pd.read_sql("select distinct event_key,home,away,source_url from game_lines where sport='NHL'",c)
gl['gid']=gl.source_url.str.extract(r'event=(\d+)')[0]; gl=gl.dropna(subset=['gid']).drop_duplicates('gid')
ev=pd.read_sql("select e.event_key,r.home_score hs,r.away_score as_ from game_events e join game_results r using(event_key) where e.sport='NHL'",c)
gl=gl.merge(ev,on='event_key',how='left'); gl['goals']=gl.hs+gl.as_
GI=PF.groupby('gid').agg(date=('date','first'),tipT=('tipT','first')).reset_index().merge(gl[['gid','home','away','goals']],on='gid',how='left')
def team_ok(tm,tip):
    s=tc[(tc.team==tm)&(tc.cap<tip)&(tc.cap>=tip-pd.Timedelta('3D'))]; return len(s)>0
# fallback eligibility via player roles if team abbreviations differ: >=80% of game legs role-matched
cov=PF.groupby('gid').apply(lambda g:(g.role!='UNK').mean() if len(g) else 0).rename('cov')
GI=GI.merge(cov,left_on='gid',right_index=True)
GI['elig']=[ (team_ok(r.home,r.tipT) and team_ok(r.away,r.tipT)) if isinstance(r.home,str) and r.home in set(tc.team) and r.away in set(tc.team) else (r.cov>=0.8) for r in GI.itertuples()]
GI['match']=GI.away.fillna('?')+' @ '+GI.home.fillna('?')
EG=set(GI[GI.elig].gid)
PFE=PF[PF.gid.isin(EG)].copy()
POOL={}
for (dt,g),gg in PFE.groupby(['date','gid']):
    POOL[(dt,g)]=dict(ask=gg.no_ask.values.astype(float),y=gg.y.values.astype(int),tier=gg.tier.values.astype(int),fam=gg.fam.values,role=gg.role.values,
                      ttl=(gg.title.astype(str)+' ['+gg.no_ask.round(2).astype(str)+'] '+gg.role).values)
GD={dt:sorted(set(gg.gid)) for dt,gg in PFE.groupby('date')}
dates_sel=sorted(dt for dt,g in GD.items() if len(g)>=2)
REF={'F_LOW','D_NOPP'}
def simulate(args):
    seed,builds=args; rng=np.random.default_rng(seed); out=[]; feas=[]
    def build_once(ask,groups,lo,hi):
        llo=math.log(lo); lhi=math.log(hi); lp=0.0; n=0
        order=np.concatenate([rng.permutation(gidx) for gidx in groups if len(gidx)])
        for i,j in enumerate(order):
            n+=1; lp-=math.log(ask[j]); u=lp-logM(n)
            if u>=llo: return None if u>lhi else order[:i+1]
        return None
    for date in dates_sel:
        gids=GD[date]
        for di in range(200):
            sel=list(rng.choice(gids,2,replace=False)); parts=[POOL[(date,x)] for x in sel]
            P={k:np.concatenate([p[k] for p in parts]) for k in parts[0]}
            gix=np.concatenate([np.full(len(p['ask']),i) for i,p in enumerate(parts)])
            ask,tier,role=P['ask'],P['tier'],P['role']
            isT=role=='TOP'; isR=np.isin(role,list(REF))
            for b in builds:
                if b=='NR': groups=[np.flatnonzero(tier==1),np.flatnonzero(tier==2)]
                elif b=='DP': groups=[np.flatnonzero(isR&(tier==1)),np.flatnonzero(isR&(tier==2)),np.flatnonzero(~isR&~isT&(tier==1)),np.flatnonzero(~isR&~isT&(tier==2))]
                elif b=='DS': groups=[np.flatnonzero(isR&(tier==1)),np.flatnonzero(isR&(tier==2))]
                elif b=='TF': groups=[np.flatnonzero(isT&(tier==1)),np.flatnonzero(isT&(tier==2)),np.flatnonzero(~isT&(tier==1)),np.flatnonzero(~isT&(tier==2))]
                avail=np.concatenate(groups)
                for band,(lo,hi) in BANDS.items():
                    o=None
                    if len(avail) and -np.log(ask[avail]).sum()-logM(len(avail))>=math.log(lo):
                        for _ in range(30):
                            o=build_once(ask,groups,lo,hi)
                            if o is not None: break
                    feas.append((seed,date,di,b,band,o is not None))
                    if o is None: continue
                    y=P['y'][o]; bust=[i for i in o if P['y'][i]==0]
                    mg=int(np.bincount(gix[o]).max())
                    out.append((seed,date,di,b,band,'|'.join(sel),int(y.all()),float(-np.log(ask[o]).sum()),len(o),mg,
                                int(isT[o].sum()),int(isR[o].sum()),';'.join(P['role'][bust]),';'.join(P['fam'][bust]),';'.join(P['ttl'][bust]),len(bust)))
    t=pd.DataFrame(out,columns=['seed','date','draw','build','band','gids','hit','lask','legs','maxgame','nTOP','nREF','bustrole','bustfam','bustlegs','nbust'])
    t['pay']=np.minimum(np.exp(t.lask-logM(t.legs)),1000.0); t['imp']=1/t.pay; t['pnl']=t.hit*t.pay-1
    t['pay2']=np.minimum(np.exp(t.lask-logMc(t.legs,t.maxgame)),1000.0); t['imp2']=1/t.pay2; t['pnl2']=t.hit*t.pay2-1
    return t,pd.DataFrame(feas,columns=['seed','date','draw','build','band','built'])
dates=np.array(dates_sel); brng=np.random.default_rng(2626); NB=2000
IDX=brng.integers(0,len(dates),(NB,len(dates)))
def agg(s,cols,dd=None):
    dd=dates if dd is None else dd; return s.groupby('date')[cols].sum().reindex(dd).fillna(0).values
def ci(x):
    x=x[np.isfinite(x)]; return [float('nan')]*2 if len(x)==0 else [float(np.percentile(x,2.5)),float(np.percentile(x,97.5))]
def ratio(s,num,den):
    a=agg(s,[num,den]); S=a[IDX].sum(1)
    with np.errstate(all='ignore'): r=S[:,0]/S[:,1]
    return float(a[:,0].sum()/a[:,1].sum()), ci(r)
def call(lo,hi,one=1.0): return 'SUPPORTED' if lo>one else ('REFUTED' if hi<one else 'INCONCLUSIVE')
if __name__=='__main__':
    L=[]; J={'cov':{},'h1':{},'tickets':{},'paired':{},'seeds':{},'autopsy':{}}
    L.append(f'HY NHL legs {len(PF)}; role-matched {(PF.role!="UNK").mean():.3f}; eligible games {len(EG)} of {PF.gid.nunique()}; dates with >=2 eligible games {len(dates_sel)} ({dates_sel[0]} to {dates_sel[-1]})')
    L.append(f'Role counts (eligible legs): {PFE.role.value_counts().to_dict()}; legs/game median {PFE.groupby("gid").size().median():.0f}; non-TOP legs/game median {PFE[PFE.role!="TOP"].groupby("gid").size().median():.0f}; REFILL legs/game median {PFE[PFE.role.isin(REF)].groupby("gid").size().reindex(list(EG)).fillna(0).median():.0f}')
    # ---- H1 leg level by role (eligible-game legs, dates restricted to eligible game dates; own date set)
    L.append('## H1 — leg-level R = NO wins / sum NO ask, by role (date-clustered CI)')
    ldates=np.array(sorted(PFE.date.unique())); LI=np.random.default_rng(2627).integers(0,len(ldates),(NB,len(ldates)))
    PFE['one']=1; PFE['bust']=1-PFE.y
    def lr(s):
        a=agg(s,['y','no_ask'],ldates); S=a[LI].sum(1)
        with np.errstate(all='ignore'): r=S[:,0]/S[:,1]
        return float(a[:,0].sum()/a[:,1].sum()), ci(r), a
    RA={}
    for ro in ['TOP','F_PP2','F_LOW','D_PP','D_NOPP','UNK','REFILL','nonTOP']:
        s=PFE[PFE.role.isin(REF)] if ro=='REFILL' else (PFE[PFE.role!='TOP'] if ro=='nonTOP' else PFE[PFE.role==ro])
        if len(s)==0: continue
        v,cc,a=lr(s); RA[ro]=a
        J['h1'][ro]=dict(n=len(s),R=v,ci=cc,win=float(s.y.mean()),ask=float(s.no_ask.mean()))
        L.append(f'{ro:7s} n {len(s):5d} NO win {s.y.mean():.3f} mean ask {s.no_ask.mean():.3f} R {v:.3f} [{cc[0]:.3f}, {cc[1]:.3f}]')
    def rratio(a,b):
        A=a[LI].sum(1); Bm=b[LI].sum(1)
        with np.errstate(all='ignore'): r=(A[:,0]/A[:,1])/(Bm[:,0]/Bm[:,1])
        return float((a[:,0].sum()/a[:,1].sum())/(b[:,0].sum()/b[:,1].sum())), ci(r)
    for x_,y_ in [('TOP','REFILL'),('TOP','nonTOP'),('F_LOW','TOP'),('D_NOPP','TOP'),('D_PP','D_NOPP')]:
        v,cc=rratio(RA[x_],RA[y_]); cl=call(cc[0],cc[1]) if x_!='TOP' else ('SUPPORTED' if cc[1]<1 else ('REFUTED' if cc[0]>1 else 'INCONCLUSIVE'))
        J['h1'][f'{x_}/{y_}']=dict(r=v,ci=cc,call=cl); L.append(f'ratio {x_}/{y_}: {v:.3f} [{cc[0]:.3f}, {cc[1]:.3f}]'+(f' -> H1 {cl}' if (x_,y_)==('TOP','REFILL') else ''))
    L.append('By role x family (R, n):')
    for ro in ['TOP','F_PP2','F_LOW','D_PP','D_NOPP']:
        row=[]
        for fm in ['PTS k=2','PTS k>=3','AST k=1','AST k>=2']:
            s=PFE[(PFE.role==ro)&(PFE.fam==fm)]
            if len(s)>=20: v,cc,_=lr(s); row.append(f'{fm} {v:.3f} [{cc[0]:.2f},{cc[1]:.2f}] n{len(s)}')
            else: row.append(f'{fm} n{len(s)}')
        L.append(f'  {ro}: '+' | '.join(row))
    # ask-band within role
    for ro in ['TOP','REFILL']:
        s=PFE[PFE.role.isin(REF)] if ro=='REFILL' else PFE[PFE.role==ro]
        L.append(f'  {ro} by tier: '+' | '.join(f'tier{t_} R {lr(s[s.tier==t_])[0]:.3f} n{(s.tier==t_).sum()}' for t_ in (1,2)))
    # ---- H2 tickets main seed
    BL=['NR','DP','DS','TF']
    t,F=simulate((26,BL)); t.to_csv(H/'tickets.csv',index=False)
    L.append('## H2 — tickets, main seed 26; R_adj = hits / sum(1/payout), round 021 markup; sens = round 025 concentration markup')
    L.append('| build | band | built | tickets | legs | TOP/REF legs | hits (slates) | R_adj [CI] | $1 P&L [CI] | R_adj conc [CI] |'); L.append('|---|---|---|---|---|---|---|---|---|---|')
    for b in BL:
        for band in BANDS:
            fq=F[(F.build==b)&(F.band==band)]; s=t[(t.build==b)&(t.band==band)]; bs=float(fq.built.mean())
            if len(s)==0: L.append(f'| {b} | {band}x | {bs:.2f} | 0 |'); J['tickets'][f'{b}_{band}']=dict(n=0,built=bs); continue
            Rv,rc=ratio(s,'hit','imp'); R2,rc2=ratio(s,'hit','imp2'); a=agg(s,['pnl']); cnt=s.groupby('date').size().reindex(dates).fillna(0).values
            S=a[IDX].sum(1)[:,0]/np.maximum(cnt[IDX].sum(1),1); pc=ci(S); sh=int(s.groupby('date').hit.max().sum())
            J['tickets'][f'{b}_{band}']=dict(n=len(s),built=bs,legs=float(s.legs.mean()),hits=int(s.hit.sum()),slates=sh,R=Rv,R_ci=rc,pnl=float(s.pnl.mean()),pnl_ci=pc,R_conc=R2,R_conc_ci=rc2,maxgame=float(s.maxgame.mean()))
            L.append(f'| {b} | {band}x | {bs:.2f} | {len(s)} | {s.legs.mean():.1f} (maxgame {s.maxgame.mean():.1f}) | {s.nTOP.mean():.1f}/{s.nREF.mean():.1f} | {int(s.hit.sum())} ({sh}) | {Rv:.2f} [{rc[0]:.2f}, {rc[1]:.2f}] | {s.pnl.mean():+.2f} [{pc[0]:+.2f}, {pc[1]:+.2f}] | {R2:.2f} [{rc2[0]:.2f}, {rc2[1]:.2f}] |')
    L.append('## H2 — paired vs NR (same 2-game pair, both built): $1 P&L diff; built-share diff')
    for b in ['DP','DS','TF']:
        for band in BANDS:
            a_=t[(t.build==b)&(t.band==band)].set_index(['date','draw']); n_=t[(t.build=='NR')&(t.band==band)].set_index(['date','draw'])
            w=a_[['hit','pnl','pnl2','legs']].join(n_[['hit','pnl','pnl2','legs']],lsuffix='_q',rsuffix='_n',how='inner').reset_index()
            fb=F[(F.band==band)&F.build.isin([b,'NR'])].pivot_table(index=['date','draw'],columns='build',values='built').reset_index()
            fb['d']=fb[b].astype(float)-fb['NR'].astype(float); fb['one']=1.0; bd,bdc=ratio(fb,'d','one')
            if len(w)==0: L.append(f'{b}-NR {band}x: no pairs; built diff {bd:+.2f} [{bdc[0]:+.2f}, {bdc[1]:+.2f}]'); J['paired'][f'{b}_{band}']=dict(pairs=0,built_diff=bd); continue
            w['dp']=w.pnl_q-w.pnl_n; w['dp2']=w.pnl2_q-w.pnl2_n; w['one']=1.0; Dv,dc=ratio(w,'dp','one'); D2,dc2=ratio(w,'dp2','one'); v=call(dc[0],dc[1],0.0)
            J['paired'][f'{b}_{band}']=dict(pairs=len(w),hits_q=int(w.hit_q.sum()),hits_n=int(w.hit_n.sum()),dp=Dv,ci=dc,verdict=v,dp_conc=D2,ci_conc=dc2,built_diff=bd,built_diff_ci=bdc)
            L.append(f'{b}-NR {band}x: pairs {len(w)} legs {w.legs_q.mean():.1f} vs {w.legs_n.mean():.1f} hits {int(w.hit_q.sum())} vs {int(w.hit_n.sum())} | $1 P&L diff {Dv:+.3f} [{dc[0]:+.3f}, {dc[1]:+.3f}] {v} | conc {D2:+.3f} [{dc2[0]:+.3f}, {dc2[1]:+.3f}] | built diff {bd:+.2f} [{bdc[0]:+.2f}, {bdc[1]:+.2f}]')
    # ---- autopsy
    L.append('## Autopsy — DP misses (main seed)')
    q=t[(t.build=='DP')&(t.hit==0)]
    rc_=collections.Counter(); fc=collections.Counter(); lc=collections.Counter()
    for r in q.itertuples():
        for x in (r.bustrole.split(';') if r.bustrole else []): rc_[x]+=1
        for x in (r.bustfam.split(';') if r.bustfam else []): fc[x]+=1
    for r in q.drop_duplicates(['date','gids','band']).itertuples():
        for x in (r.bustlegs.split(';') if r.bustlegs else []): lc[x]+=1
    L.append(f'DP misses {len(q)}; median busted legs {q.nbust.median():.0f}; exactly 1 bust {(q.nbust==1).mean():.3f}; <=2 {(q.nbust<=2).mean():.3f}')
    L.append(f'Busting legs by role (ticket-weighted): {dict(rc_.most_common())}')
    L.append(f'Busting legs by family: {dict(fc.most_common())}')
    L.append(f'Top busting legs (one per date/pair/band): {lc.most_common(25)}')
    gg=GI.set_index('gid')
    for band in BANDS:
        a_=t[(t.build=='DP')&(t.band==band)].set_index(['date','draw']); n_=t[(t.build=='NR')&(t.band==band)].set_index(['date','draw'])
        w=a_[['hit','gids','bustlegs']].join(n_[['hit','bustlegs']],lsuffix='_d',rsuffix='_n',how='inner').reset_index()
        for lab,sub in [('NR hit, DP miss',w[(w.hit_n==1)&(w.hit_d==0)]),('DP hit, NR miss',w[(w.hit_d==1)&(w.hit_n==0)])]:
            L.append(f'{band}x {lab}: {len(sub)} draws on {sub.date.nunique()} dates')
            for (dt,gs),s2 in list(sub.groupby(['date','gids']))[:6]:
                gm=' + '.join(f"{gg.loc[x,'match']} ({gg.loc[x,'goals']:.0f}g)" if x in gg.index and pd.notna(gg.loc[x,'goals']) else x for x in gs.split('|'))
                bl=collections.Counter(l for v in s2.bustlegs_d if v for l in v.split(';')) if lab.startswith('NR') else collections.Counter(l for v in s2.bustlegs_n if v for l in v.split(';'))
                L.append(f'   {dt} {gm}: {len(s2)} draws; legs that busted the other arm: {bl.most_common(5)}')
    # cashing pairs detail
    hits=t[t.hit==1].groupby(['build','band','date','gids']).size().reset_index(name='n')
    for r in hits[hits.build.isin(['DP','NR'])].itertuples():
        gm=' + '.join(f"{gg.loc[x,'match']} ({gg.loc[x,'goals']:.0f}g)" if x in gg.index and pd.notna(gg.loc[x,'goals']) else x for x in r.gids.split('|'))
        L.append(f'  cashed {r.build} {r.band}x {r.date} {gm} x{r.n}')
    J['autopsy']=dict(role=dict(rc_),fam=dict(fc),toplegs=lc.most_common(40))
    # ---- seeds
    seeds=list(range(2601,2606))
    with Pool(5) as pp: res=pp.map(simulate,[(sd,['DP','NR']) for sd in seeds])
    T=pd.concat([r[0] for r in res]); T.to_csv(H/'seed_tickets.csv',index=False)
    L.append('## Seeds 2601-2605: DP vs NR')
    for band in BANDS:
        diffs=[];rq=[];rn=[]
        for sd in seeds:
            s=T[(T.seed==sd)&(T.band==band)]; a_=s[s.build=='DP'].set_index(['date','draw']); n_=s[s.build=='NR'].set_index(['date','draw'])
            w=a_[['pnl']].join(n_[['pnl']],lsuffix='_q',rsuffix='_n',how='inner')
            diffs.append(float((w.pnl_q-w.pnl_n).mean()) if len(w) else float('nan'))
            rq.append(ratio(s[s.build=='DP'],'hit','imp')[0] if (s.build=='DP').any() else float('nan')); rn.append(ratio(s[s.build=='NR'],'hit','imp')[0] if (s.build=='NR').any() else float('nan'))
        s=T[T.band==band]
        PQ,pq=ratio(s[s.build=='DP'],'hit','imp') if (s.build=='DP').any() else (float('nan'),[float('nan')]*2)
        PN,pn=ratio(s[s.build=='NR'],'hit','imp')
        npos=int(np.nansum(np.array(diffs)>0)); cl='SIGN-STABLE' if npos>=4 and PQ>PN else ('SIGN-STABLE-NEG' if npos<=1 and PQ<PN else 'UNSTABLE')
        J['seeds'][str(band)]=dict(diffs=diffs,RQ=rq,RN=rn,pooledQ=PQ,pooledQ_ci=pq,pooledN=PN,pooledN_ci=pn,call=cl)
        L.append(f'{band}x: DP R '+' '.join(f'{v:.2f}' for v in rq)+' | NR R '+' '.join(f'{v:.2f}' for v in rn)+' | diff '+' '.join(f'{v:+.2f}' for v in diffs)+f' | pooled DP {PQ:.2f} [{pq[0]:.2f}, {pq[1]:.2f}] NR {PN:.2f} [{pn[0]:.2f}, {pn[1]:.2f}] | {cl}')
    txt='\n'.join(L); print(txt); (H/'results.txt').write_text(txt+'\n'); (H/'results.json').write_text(json.dumps(J,indent=1,default=float))
