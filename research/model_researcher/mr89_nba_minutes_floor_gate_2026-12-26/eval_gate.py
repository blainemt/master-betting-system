import pandas as pd, numpy as np, re, unicodedata, json, gc, math
OUT='research/model_researcher/mr89_nba_minutes_floor_gate_2026-12-26/'
def norm_name(s):
    s=unicodedata.normalize("NFKD",str(s)).encode("ascii","ignore").decode().lower()
    s=re.sub(r"[^a-z ]"," ",s); s=re.sub(r"\b(jr|sr|ii|iii|iv|v)\b"," ",s)
    return " ".join([t for t in s.split() if t])
box=pd.read_parquet(OUT+'nba_box_minutes.parquet')
box=box[~box.dnp & (box['min']>0)].copy()
box=box.sort_values('game_utc')
byk={k:v for k,v in box.groupby('pk')}
cache={}
def l5(pk,sd):
    key=(pk,sd)
    if key in cache: return cache[key]
    v=byk.get(pk); out=(np.nan,np.nan,np.nan,0)
    if v is not None and isinstance(sd,str):
        prev=v[v.slate_date<sd].tail(5)
        if len(prev)>=3:
            out=(float(prev['min'].min()), float(np.percentile(prev['min'],10)), float(prev.starter.mean()), len(prev))
    cache[key]=out; return out
def fee_ceil(a):
    # ceil to the cent of 0.07*a*(1-a); guard float noise
    return np.ceil(np.round(7*a*(1-a),6))/100
B=2000
def boot_ci(vals_fn, clusters, seed=42):
    uc, inv = np.unique(clusters, return_inverse=True)
    idx_by=[np.where(inv==i)[0] for i in range(len(uc))]
    rng=np.random.default_rng(seed)
    out=[]
    for b in range(B):
        pick=rng.integers(0,len(uc),len(uc))
        ii=np.concatenate([idx_by[j] for j in pick])
        out.append(vals_fn(ii))
    out=np.array(out,dtype=float)
    return [float(np.nanpercentile(out,2.5)), float(np.nanpercentile(out,97.5))]

g=pd.read_parquet('/tmp/mr89/f3_nba_graded.parquet')
g=g[g.market_type.astype(str).str.startswith('prop') & (g.ask_valid==True) & g.ask.notna() & (g.ask>0) & (g.ask<1)].copy()
g['pk']=g.player.map(norm_name)
F=[l5(p,s) for p,s in zip(g.pk,g.slate_date_et)]
g[['l5_min','l5_p10','l5_sr','l5_n']]=pd.DataFrame(F,index=g.index)
g['y']=g.y.astype(float)
g['fee_c']=fee_ceil(g.ask.values); g['fee_k']=0.07*g.ask*(1-g.ask)
g['roi_c']=g.y-g.ask-g.fee_c; g['roi_k']=g.y-g.ask-g.fee_k
print('F3 NBA prop rows',len(g),'games',g.game_key.nunique(),'dates',g.slate_date_et.nunique(),'L5 matched',round(g.l5_min.notna().mean(),4),'proj missing',round(g.proj_minutes.isna().mean(),4))
print('dates',sorted(g.slate_date_et.unique()))
has=g.l5_min.notna()
rules={
 'R1_L5MIN18': has & (g.l5_min<18),
 'R2_L5P10_18': has & (g.l5_p10<=18),
 'R3_BENCH': has & (g.l5_sr<0.5),
 'R4_PROJ18': g.proj_minutes.notna() & (g.proj_minutes<=18),
 'R5_PROJ18_YES': g.proj_minutes.notna() & (g.proj_minutes<=18) & (g.side=='yes'),
}
for k,v in rules.items(): g[k]=v.values
bands=[(0.80,0.85),(0.85,0.90),(0.90,0.95),(0.95,1.0001),(0.80,1.0001)]
def cell(d):
    if len(d)==0: return {'n':0}
    return {'n':int(len(d)),'games':int(d.game_key.nunique()),'dates':int(d.slate_date_et.nunique()),'hit':round(float(d.y.mean()),4),'ask':round(float(d.ask.mean()),4),'model':round(float(d.model_p.mean()),4) if d.model_p.notna().any() else None,'hit_minus_ask_pp':round(float(d.y.mean()-d.ask.mean())*100,2),'roi_ceil':round(float(d.roi_c.mean()),4),'roi_cont':round(float(d.roi_k.mean()),4)}
res={'meta':{'rows':int(len(g)),'games':int(g.game_key.nunique()),'dates':int(g.slate_date_et.nunique()),'l5_match':float(g.l5_min.notna().mean())}}
splits={'dev':g.slate_date_et<'2026-12-19','holdout':g.slate_date_et>='2026-12-19','full':g.slate_date_et>='0'}
for rn in rules:
    res[rn]={}
    for sn,sm in splits.items():
        res[rn][sn]={}
        for side in ['yes','no','both']:
            base=g[sm] if side=='both' else g[sm & (g.side==side)]
            rr={}
            for lo,hi in bands:
                b=base[(base.ask>=lo)&(base.ask<hi)]
                fl=b[b[rn]]; rt=b[~b[rn]]
                e={'ungated':cell(b),'flagged':cell(fl),'retained':cell(rt)}
                if len(fl)>=5 and len(b)>=5:
                    fg=fl.game_key.values; fd=fl.slate_date_et.values
                    ha=(fl.y-fl.ask).values; rc=fl.roi_c.values
                    e['flagged']['hit_minus_ask_ci_game']=boot_ci(lambda ii: ha[ii].mean(), fg)
                    e['flagged']['hit_minus_ask_ci_date']=boot_ci(lambda ii: ha[ii].mean(), fd)
                    e['flagged']['roi_ceil_ci_game']=boot_ci(lambda ii: rc[ii].mean(), fg)
                    # improvement of retained ROI vs ungated ROI, game clustered on all legs in band
                    allg=b.game_key.values; roiv=b.roi_c.values; keep=(~b[rn]).values.astype(float)
                    def imp(ii, roiv=roiv, keep=keep):
                        k=keep[ii]
                        if k.sum()==0: return np.nan
                        return (roiv[ii]*k).sum()/k.sum() - roiv[ii].mean()
                    e['retained_minus_ungated_roi_ceil']=round(float(rt.roi_c.mean()-b.roi_c.mean()),4) if len(rt) else None
                    e['retained_minus_ungated_roi_ceil_ci_game']=boot_ci(imp, allg)
                    hav=(b.y-b.ask).values
                    def imp2(ii, hav=hav, keep=keep):
                        k=keep[ii]
                        if k.sum()==0: return np.nan
                        return (hav[ii]*k).sum()/k.sum() - hav[ii].mean()
                    e['retained_minus_ungated_hit_minus_ask']=round(float((rt.y-rt.ask).mean()-(b.y-b.ask).mean()),4) if len(rt) else None
                    e['retained_minus_ungated_hma_ci_game']=boot_ci(imp2, allg)
                rr[f'{lo:.2f}-{min(hi,1):.2f}']=e
            res[rn][sn][side]=rr
    gc.collect()
# shrinkage
for sn_name, flagrule in [('S1_SHRINK50','R4_PROJ18'),('S2_BENCH_SHRINK50','R3_BENCH')]:
    res[sn_name]={}
    for sn,sm in splits.items():
        d=g[sm & g.model_p.notna() & (g.model_p>=0.80)].copy()
        p=d.model_p.values; a=d.ask.values; fl=d[flagrule].values
        pn=np.where(fl, a+0.5*(p-a), p)
        y=d.y.values
        db=(pn-y)**2-(p-y)**2
        eps=1e-6
        ll=lambda q: -(y*np.log(np.clip(q,eps,1-eps))+(1-y)*np.log(1-np.clip(q,eps,1-eps)))
        dl=ll(pn)-ll(p)
        e={'n':int(len(d)),'n_flagged':int(fl.sum()),'games':int(d.game_key.nunique()),'brier_model':float(((p-y)**2).mean()),'brier_new':float(((pn-y)**2).mean()),'dBrier':float(db.mean()),'dLL':float(dl.mean()),
           'hit':float(y.mean()),'model':float(p.mean()),'new':float(pn.mean())}
        if len(d)>10:
            e['dBrier_ci_game']=boot_ci(lambda ii: db[ii].mean(), d.game_key.values)
            e['dLL_ci_game']=boot_ci(lambda ii: dl[ii].mean(), d.game_key.values)
        if fl.sum()>5:
            e['flagged_hit']=float(y[fl].mean()); e['flagged_model']=float(p[fl].mean()); e['flagged_new']=float(pn[fl].mean()); e['flagged_ask']=float(a[fl].mean())
        res[sn_name][sn]=e
json.dump(res,open(OUT+'f3_gate_results.json','w'),indent=1,default=float)
# print compact
for rn in rules:
  for sn in splits:
    for side in ['yes','no','both']:
      e=res[rn][sn][side]['0.80-1.00']
      print(rn,sn,side,'| ung',e['ungated'].get('n'),e['ungated'].get('hit_minus_ask_pp'),e['ungated'].get('roi_ceil'),'| flag',e['flagged'].get('n'),e['flagged'].get('games'),e['flagged'].get('hit'),e['flagged'].get('ask'),e['flagged'].get('hit_minus_ask_pp'),e['flagged'].get('hit_minus_ask_ci_game'),'roi',e['flagged'].get('roi_ceil'),e['flagged'].get('roi_ceil_ci_game'),'| ret-ung roi',e.get('retained_minus_ungated_roi_ceil'),e.get('retained_minus_ungated_roi_ceil_ci_game'))
for s in ['S1_SHRINK50','S2_BENCH_SHRINK50']:
  for sn in splits: print(s,sn,res[s][sn])
