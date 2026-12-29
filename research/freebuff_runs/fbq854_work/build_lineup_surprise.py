import ast, numpy as np, pandas as pd
from collections import defaultdict, deque
from pathlib import Path
ROOT=Path('/workspace/master-betting'); W=ROOT/'research/freebuff_runs/fbq529_work'; SC=W/'sc_agg'
LG=0.22
def shr(n,d,k=80): return (n+k*LG)/(d+k) if d+k>0 else LG
G=pd.read_parquet(W/'games_2026.parquet')
G['slate_date']=(pd.to_datetime(G['game_utc'],utc=True).dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d'))
G=G[G.game_type.isin(['R','F','D'])].sort_values(['slate_date','game_pk'])
BG=pd.read_parquet(SC/'bg_2026.parquet').merge(G[['game_pk','slate_date']],on='game_pk',how='left')
BG=BG[BG.slate_date.notna()]
bydate={d:g for d,g in BG.groupby('slate_date')}
bst=defaultdict(lambda: {'k':0.,'pa':0.,'h':{'L':{'k':0.,'pa':0.},'R':{'k':0.,'pa':0.}}})
team_l10=defaultdict(lambda: deque(maxlen=10))
rows=[]
for sd,grp in G.groupby('slate_date',sort=True):
    # compute current-game team rolling lineup k from prior games (team_l10 contains per-player k/pa sums from last 10 games)
    upd=[]
    for r in grp.itertuples():
        for col,tid,hcol in [('away_lineup',r.away_id,'home_lineup'),('home_lineup',r.home_id,'away_lineup')]:
            sval=getattr(r,col)
            lu=ast.literal_eval(sval) if isinstance(sval,str) and sval.startswith('[') else []
            hand='R'
            # team prior lineup k rate: average of individual batter shrunk career-to-date rates in prior 10 games
            hist=team_l10[(int(tid),'all')]
            if hist:
                # each entry: dict batter->(k,pa) for that game
                agg=defaultdict(lambda:[0.,0.])
                for h in hist:
                    for bid,(k,pa) in h.items(): agg[bid][0]+=k; agg[bid][1]+=pa
                vals=[shr(k,pa,80) for k,pa in agg.values()]
                tm_prior=float(np.mean(vals)) if vals else LG
            else: tm_prior=LG
            vals_now=[shr(bst[int(b)]['k'],bst[int(b)]['pa'],80) for b in lu if int(b) in bst]
            lineup_k=float(np.mean(vals_now)) if vals_now else LG
            rows.append(dict(game_pk=int(r.game_pk),slate_date=sd,team_id=int(tid),opp_id=int(r.home_id if col=='away_lineup' else r.away_id),
                             tm_prior=tm_prior,lineup_k=lineup_k,n_lu=len(lu),n_known=len(vals_now)))
            # capture today's batter-k for updating
            upd.append((int(tid),{int(b):(bst[int(b)]['k'],bst[int(b)]['pa']) for b in lu}))
    # update batter state with today's bg
    bgd=bydate.get(sd)
    if bgd is not None:
        for b in bgd.itertuples():
            st=bst[int(b.batter)]; st['k']+=float(b.k or 0); st['pa']+=float(b.pa or 0)
    for tid,lu in upd: team_l10[(tid,'all')].append(lu)
df=pd.DataFrame(rows)
print('n',len(df),'corr tm_prior vs lineup_k',df[['tm_prior','lineup_k']].corr().iloc[0,1].round(4))
df['surp']=df.lineup_k-df.tm_prior
print(df[['tm_prior','lineup_k','surp']].describe().round(4).to_string())
print('surp by qcut',df.groupby(pd.qcut(df.surp,5,duplicates='drop'),observed=True).agg(n=('surp','size'),mean=('surp','mean')).round(4).to_string())
df.to_parquet(ROOT/'research/freebuff_runs/fbq854_work/team_lineup_prior.parquet',index=False)
