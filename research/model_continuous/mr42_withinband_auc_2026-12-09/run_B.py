import json
from mr42_lib import *
P,T,PO=pooled()
# need fallback flag from raw leg_grades
fb=set(); 
latest={}
for l in open(ROOT+'/data/real_kalshi_combos.jsonl'):
    r=json.loads(l)
    if r.get('row_type')=='leg_grades': latest[r['ticker']]=r
for t,r in latest.items():
    for l in r['legs']:
        if l.get('model_source')=='market_fallback' and l.get('model_p') is None: fb.add((l['market_ticker'],l['side']))
P['fb']=[(a,b) in fb for a,b in zip(P.ticker,P.side)]
G=P[P.fb & P.y.notna() & P.ask.notna()].reset_index(drop=True)
print('FB graded with ask',len(G),'of',int(P.fb.sum()), 'dates',G.gdate.value_counts().to_dict())
rng=np.random.default_rng(SEED)
def stat(d):
    if len(d)==0: return {'n':0}
    codes,u=pd.factorize(d.game); n=len(u)
    y=d.y.values;a=d.ask.values;r=d.ret.values
    f=lambda w:(lambda ww:( (ww*y).sum()/ww.sum(), (ww*a).sum()/ww.sum(), (ww*r).sum()/ww.sum()))(w[codes])
    pt=f(np.ones(n)); bs=np.array([f(boot_W(n,rng)) for _ in range(B)])
    ci=lambda i:[round(float(np.percentile(bs[:,i],2.5)),4),round(float(np.percentile(bs[:,i],97.5)),4)]
    gap=bs[:,0]-bs[:,1]
    return dict(n=len(d),games=n,hits=int(y.sum()),hit=round(pt[0],4),hit_ci=ci(0),ask=round(pt[1],4),hit_minus_ask=round(pt[0]-pt[1],4),
        hma_ci=[round(float(np.percentile(gap,2.5)),4),round(float(np.percentile(gap,97.5)),4)],ret=round(pt[2],4),ret_ci=ci(2),breakeven_haircut=round(pt[1]-pt[0],4))
out={}
NHLNO=G[(G.series.isin(['KXNHLGOAL','KXNHLAST','KXNHLPTS']))&(G.side=='no')]
out['FB_all']=stat(G); out['FB_NHL_NO_props']=stat(NHLNO)
out['FB_NHL_NO_props_threshold1']=stat(NHLNO[NHLNO.ticker.str.endswith('-1')])
for (sp,mg,sd),g in G.groupby(['sport','mg','side']): out[f'FB|{sp}|{mg}|{sd}']=stat(g.reset_index(drop=True))
for s,g in G.groupby('series'): out[f'FBseries|{s}']=stat(g.reset_index(drop=True))
# comparator: MODEL legs matched on sport x side x band (FB-weighted)
def matched(fbd,pool,label):
    pool=pool[pool.model_p.notna()&pool.y.notna()&pool.ask.notna()]
    pool=pool.assign(k=pool.sport+'|'+pool.side+'|'+pool.band.astype(str))
    fbd=fbd.assign(k=fbd.sport+'|'+fbd.side+'|'+fbd.band.astype(str))
    rows=[];tot=0;acc=0;unm=0
    for k,g in fbd.groupby('k'):
        m=pool[pool.k==k]
        if len(m)<5: unm+=len(g); continue
        rows.append((k,len(g),len(m),g.y.mean()-g.ask.mean(),m.y.mean()-m.ask.mean(),g.ret.mean(),m.ret.mean()))
    w=np.array([r[1] for r in rows]);
    if not len(w): return {'label':label,'matched_fb_legs':0,'unmatched_fb_legs':unm}
    fbg=np.average([r[3] for r in rows],weights=w); mg_=np.average([r[4] for r in rows],weights=w)
    fbr=np.average([r[5] for r in rows],weights=w); mr=np.average([r[6] for r in rows],weights=w)
    # bootstrap by game across both
    pk=pool.copy(); fk=fbd.copy(); fg=fk.game.unique(); pg=pk.game.unique()
    def calc(fk,pk):
        pm={k:g for k,g in pk.groupby('k')}; rr=[]
        for k,g in fk.groupby('k'):
            m=pm.get(k)
            if m is None or len(m)<5: continue
            rr.append((len(g),g.y.mean()-g.ask.mean()-(m.y.mean()-m.ask.mean()),g.ret.mean()-m.ret.mean()))
        if not rr: return (np.nan,np.nan)
        w=np.array([x[0] for x in rr]); return (np.average([x[1] for x in rr],weights=w),np.average([x[2] for x in rr],weights=w))
    bs=[]
    fgrp={g:d for g,d in fk.groupby('game')}; pgrp={g:d for g,d in pk.groupby('game')}
    r2=np.random.default_rng(SEED)
    for _ in range(500):  # reduced draws for the matched comparator (runtime); stated in report
        a=pd.concat([fgrp[g] for g in r2.choice(fg,len(fg))]); b=pd.concat([pgrp[g] for g in r2.choice(pg,len(pg))])
        bs.append(calc(a,b))
    bs=np.array(bs)
    return dict(label=label,matched_fb_legs=int(w.sum()),unmatched_fb_legs=unm,model_legs_in_strata=int(sum(r[2] for r in rows)),
        fb_hit_minus_ask=round(fbg,4),model_hit_minus_ask=round(mg_,4),diff_hma=round(fbg-mg_,4),
        diff_hma_ci=[round(float(np.nanpercentile(bs[:,0],2.5)),4),round(float(np.nanpercentile(bs[:,0],97.5)),4)],
        diff_ret=round(fbr-mr,4),diff_ret_ci=[round(float(np.nanpercentile(bs[:,1],2.5)),4),round(float(np.nanpercentile(bs[:,1],97.5)),4)],boot_draws=500)
out['cmp_NHL_NO_vs_model_P']=matched(NHLNO,P[~P.fb],'FB NHL NO props vs picked MODEL legs (leg_grades)')
out['cmp_NHL_NO_vs_model_T']=matched(NHLNO,T,'FB NHL NO props vs tracker MODEL legs (NHL points only)')
out['cmp_FBall_vs_model_P']=matched(G,P[~P.fb],'All FB legs vs picked MODEL legs')
out['cmp_FBall_vs_model_T']=matched(G,T,'All FB legs vs tracker MODEL legs')
# R2 haircut counts
for X in (0.02,0.04,0.06):
    k=NHLNO[(NHLNO.ask-X)>=0.80]; out[f'R2_haircut_{X}_kept']=stat(k.reset_index(drop=True))
# model-legs in NHL no props on Dec 8 / elsewhere
M=P[P.model_p.notna()&P.y.notna()&P.ask.notna()&(P.sport=='nhl')&(P.side=='no')]
out['modelP_NHL_NO_picked']=stat(M.reset_index(drop=True))
Mt=T[T.model_p.notna()&T.y.notna()&(T.sport=='nhl')&(T.side=='no')&(T.ask>=0.85)]
out['tracker_NHL_NO_ask_ge_.85']=stat(Mt.reset_index(drop=True))
json.dump(out,open('results_B.json','w'),indent=1,default=str)
for k,v in out.items(): print(k,json.dumps(v,default=str)[:450])
