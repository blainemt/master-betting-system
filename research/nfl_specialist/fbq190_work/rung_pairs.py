import pandas as pd, numpy as np, re, unicodedata, math
L=pd.read_parquet('kalshi_ladders_last.parquet')
M=pd.read_parquet('main_pairs_graded.parquet')
keep=M[['event_id','player','week','game_id','receptions','receiving_yards','line_rec','line_ryd']].rename(columns={'line_rec':'main_rec','line_ryd':'main_ryd'})
rec=L[L.market=='PROP:player_receptions'].drop(columns=['market'])
ryd=L[L.market=='PROP:player_reception_yds'].drop(columns=['market'])
X=rec.merge(ryd,on=['event_id','player'],suffixes=('_rec','_ryd'))
X=X.merge(keep,on=['event_id','player'],how='inner')
X['rec_over']=(X.receptions>X.line_rec).astype(int); X['ryd_over']=(X.receiving_yards>X.line_ryd).astype(int)
X['OO']=X.rec_over*X.ryd_over; X['UU']=(1-X.rec_over)*(1-X.ryd_over)
X['rec_is_main']=X.line_rec==X.main_rec; X['ryd_is_main']=X.line_ryd==X.main_ryd
print('rung pairs', len(X), 'player-games', X.groupby(['event_id','player']).ngroups)
X.to_parquet('rung_pairs_graded.parquet')
def fee(c,coef=0.07): return math.ceil(coef*c*(1-c)*100-1e-9)/100 if 0<c<1 else 0.0
def boot_ci(df, col_hit, col_cost, B=2000, seed=7):
    rng=np.random.default_rng(seed)
    g=df.groupby('event_id')[[col_hit,col_cost]].sum(); n=df.groupby('event_id').size()
    gs=g.index.values; H=g[col_hit].values; C=g[col_cost].values
    idx=rng.integers(0,len(gs),size=(B,len(gs)))
    r=(H[idx].sum(1)-C[idx].sum(1))/C[idx].sum(1)
    return np.percentile(r,2.5), np.percentile(r,97.5)
rows=[]
def summ(df,pat,label):
    if len(df)==0: return
    if pat=='OO': a,b=df.over_rec,df.over_ryd
    else: a,b=df.under_rec,df.under_ryd
    d=df.copy(); d['hit']=d[pat]; d['pa']=a*b
    d['ct']=[c+fee(c) for c in d.pa]
    lo,hi=boot_ci(d,'hit','ct')
    rows.append(dict(bucket=label,pat=pat,n=len(d),player_games=d.groupby(['event_id','player']).ngroups,games=d.event_id.nunique(),
        joint_hit=d.hit.mean(),mean_prod_ask=d.pa.mean(),J_vs_ask=d.hit.mean()/d.pa.mean(),
        roi_nofee=(d.hit.sum()-d.pa.sum())/d.pa.sum(),roi_taker=(d.hit.sum()-d.ct.sum())/d.ct.sum(),ci_lo=lo,ci_hi=hi,
        Hstar_taker=d.pa.sum()/d.ct.sum()*0 + (d.pa.mean()/ (d.ct.mean()/1) ) ))
main=X[X.rec_is_main & X.ryd_is_main]
for pat in ['OO','UU']:
    summ(main,pat,'main x main')
    for lo,hi in [(0,0.3),(0.3,0.5),(0.5,0.7),(0.7,0.85),(0.85,1.01)]:
        if pat=='OO': a,b=X.over_rec,X.over_ryd
        else: a,b=X.under_rec,X.under_ryd
        sub=X[(a>=lo)&(a<hi)&(b>=lo)&(b<hi)]
        summ(sub,pat,f'both legs side-ask [{lo},{hi})')
    # soft alt: both >=0.75
    if pat=='OO': a,b=X.over_rec,X.over_ryd
    else: a,b=X.under_rec,X.under_ryd
    summ(X[(a>=0.75)&(b>=0.75)],pat,'both legs side-ask >=0.75')
    summ(X[(a>=0.75)&(b>=0.75)&(X.week>=14)],pat,'both >=0.75, wk14-15 only')
    summ(X[(a>=0.75)&(b>=0.75)&(X.week<=13)],pat,'both >=0.75, wk8-13')
R=pd.DataFrame(rows).drop(columns=['Hstar_taker'])
R.to_csv('rung_pairs_summary.csv',index=False)
print(R.round(4).to_string())
