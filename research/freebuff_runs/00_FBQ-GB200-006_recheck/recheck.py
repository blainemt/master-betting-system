"""Independent recheck of GB200-006 headlines. Lightweight, read-only inputs."""
import numpy as np, pandas as pd, json

def summ(df, hitcol, pcol, label):
    n=len(df)
    if n==0: print(f"{label}: n=0"); return
    print(f"{label}: n={n} hit={df[hitcol].mean():.4f} price={df[pcol].mean():.4f} edge_pp={(df[hitcol].mean()-df[pcol].mean())*100:+.2f} dates={df['date'].nunique() if 'date' in df else df['placed_date'].nunique()} games={(df['game'].nunique() if 'game' in df else df['game_key'].nunique())}")

k = pd.read_csv('research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz')
u1 = k[k.sport=='NBA'].copy(); u1['date']=u1['date'].astype(str)
print("== U1 NBA =="); summ(u1,'outcome_hit','ask','U1 all')
summ(u1[u1.stat_family=='Spread'],'outcome_hit','ask','U1 Spread')
summ(u1[(u1.ask>=0.93)&(u1.ask<=0.95)],'outcome_hit','ask','U1 ask .93-.95')
summ(u1[(u1.ask-u1.bid)>=0.03],'outcome_hit','ask','U1 wide>=3c')
summ(u1[(u1.ask-u1.bid)<=0.01],'outcome_hit','ask','U1 tight<=1c')
tot=u1[u1.stat_family=='Total']
summ(tot[tot.quote_minutes_before_start>120],'outcome_hit','ask','U1 Total early>120m')
summ(tot[tot.quote_minutes_before_start<=30],'outcome_hit','ask','U1 Total late<=30m')
early_over = tot[(tot.quote_minutes_before_start>120)&(tot.side=='yes')]
summ(early_over,'outcome_hit','ask','U1 Total early & OVER(yes)')
tpm=u1[u1.stat_family=='3PM']
summ(tpm[tpm.side=='yes'],'outcome_hit','ask','U1 3PM YES')

r = pd.read_parquet('research/gb200_zero_miss/inputs/real_distinct_legs.parquet')
nba=r[r.sport=='nba'].copy()
print("\n== holdout integrity ==")
print("mismatch is_holdout vs placed_date>=2026-12-28:", int(((nba.is_holdout==1)!=(nba.placed_date>='2026-12-28')).sum()))
disc=nba[(nba.is_holdout==0)&(nba.price>=0.80)&(nba.price<=0.95)]
hold=nba[(nba.is_holdout==1)&(nba.price>=0.80)&(nba.price<=0.95)]
print("== U2 =="); summ(disc,'hit','price','U2 disc .80-.95'); summ(hold,'hit','price','U2 holdout .80-.95')
summ(disc[disc.mtype=='spread'],'hit','price','U2 disc spread')
summ(hold[hold.mtype=='spread'],'hit','price','U2 hold spread')
summ(disc[(disc.price>=0.93)&(disc.price<=0.95)],'hit','price','U2 disc .93-.95 (U1-18 proxy disc)')
summ(hold[(hold.price>=0.93)&(hold.price<=0.95)],'hit','price','U2 hold .93-.95 (U1-18 proxy)')
summ(disc[disc.mtype=='prop_pts'],'hit','price','U2 disc prop_pts'); summ(hold[hold.mtype=='prop_pts'],'hit','price','U2 hold prop_pts')
summ(disc[disc.mtype=='prop_ast'],'hit','price','U2 disc prop_ast'); summ(hold[hold.mtype=='prop_ast'],'hit','price','U2 hold prop_ast')
summ(disc[disc.prot==True],'hit','price','U2 disc prot=True'); summ(hold[hold.prot==True],'hit','price','U2 hold prot=True')

print("\n== fs guardrail (NBA, ask/fair .80-.95) ==")
fs=pd.read_parquet('research/gb200_zero_miss/inputs/fs_parlay_legs.parquet', columns=['sport','price_source','ask','fair','market','side'])
f=fs[(fs.sport=='NBA')&(fs.ask>=0.80)&(fs.ask<=0.95)]
print(f.groupby('price_source').size().to_string())
t=f[f.price_source=='translated_main_fair']
print("translated fair==ask frac:", float((np.abs(t.fair-t.ask)<1e-9).mean()), "n=",len(t))
c=f[f.price_source=='consensus_main']
print("consensus n=",len(c), "markets:", c.market.value_counts().to_dict(), "sides:", c.side.value_counts().to_dict())

print("\n== ledger BH recompute ==")
def bh(p):
    p=np.asarray(p,float); m=len(p); o=np.argsort(p); ranked=p[o]
    q=ranked*m/(np.arange(m)+1); q=np.minimum.accumulate(q[::-1])[::-1]; q=np.clip(q,0,1)
    out=np.empty(m); out[o]=q; return out
leds=[]
for fn in ['research/freebuff_runs/00_FBQ-GB200-006_work/gb200_006_variant_ledger.csv','research/freebuff_runs/00_FBQ-GB200-006_work/gb200_006_round2_variant_ledger.csv']:
    d=pd.read_csv(fn); print(fn, d.shape, list(d.columns)[:14]); leds.append(d)
alll=pd.concat(leds, ignore_index=True)
pc='p_cons' if 'p_cons' in alll.columns else [c for c in alll.columns if 'p_' in c]
print("p cols:", [c for c in alll.columns if c.startswith('p') or 'q' in c or 'verdict' in c.lower()])
if 'p_cons' in alll.columns:
    q=bh(alll['p_cons'].values)
    stored=alll[[c for c in alll.columns if c=='q_cons' or 'bh' in c.lower()]]
    print("stored q cols:", stored.columns.tolist())
    if len(stored.columns):
        print("max |recomputed-stored|:", float(np.abs(q-stored.iloc[:,0].values).max()))
    print("n BH<=0.10:", int((q<=0.10).sum()), "Bonf 0.05/114:", int((alll['p_cons'].values<0.05/114).sum()))
    idcol=[c for c in alll.columns if c in ('rule_id','id','variant')][0] if any(c in alll.columns for c in ('rule_id','id','variant')) else alll.columns[0]
    print("passing:", alll.loc[q<=0.10, idcol].tolist())
    vc='verdict' if 'verdict' in alll.columns else None
    if vc: print(alll[vc].value_counts().to_string())
print("\nDONE")
