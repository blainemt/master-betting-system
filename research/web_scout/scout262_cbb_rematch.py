# scout262: test of logged CBB rematch/revenge ideas (#47 Sippl/Flack, Pomeroy note). Same-season second meetings:
# does the first meeting's ATS residual carry into the second meeting's ATS residual, and do favorites that lost the first meeting cover? read-only, exploratory
import pandas as pd, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
cl=pd.read_parquet('data/cbb/closing_lines.parquet').dropna(subset=['home_spread']).sort_values('priority').drop_duplicates('game_id')
g=pd.read_parquet('data/cbb/games.parquet'); g=g[g.final==True]
d=g.merge(cl[['game_id','home_spread','total']],on='game_id')
d['t']=pd.to_datetime(d.start_utc,utc=True)
d['pair']=[tuple(sorted((a,b))) for a,b in zip(d.home_id,d.away_id)]
d=d.sort_values('t')
rows=[]
for (season,pair),x in d.groupby(['season','pair']):
    if len(x)<2: continue
    f,s=x.iloc[0],x.iloc[1]
    A=pair[0]
    def persp(r):  # margin, spread-residual and line for team A
        sg=1 if r.home_id==A else -1
        m=sg*(r.home_score-r.away_score); line=-sg*r.home_spread  # A expected margin
        return m, m-line, line, sg
    m1,r1,l1,_=persp(f); m2,r2,l2,sg2=persp(s)
    rows.append(dict(season=season,m1=m1,r1=r1,l1=l1,m2=m2,r2=r2,l2=l2,tot_res2=s.home_score+s.away_score-s.total if pd.notna(s.total) else np.nan,tot_res1=f.home_score+f.away_score-f.total if pd.notna(f.total) else np.nan,gap=(s.t-f.t).days,month2=s.t.month))
R=pd.DataFrame(rows)
P('same-season rematch pairs with closes:',len(R),'seasons',sorted(R.season.unique().tolist()),'| median days between',R.gap.median())
for name,x in (('train <=2025',R[R.season<=2025]),('holdout 2026+',R[R.season>=2026]),('all',R)):
    if len(x)<100: P(f'== {name} n={len(x)} (too few)'); continue
    b=np.polyfit(x.r1,x.r2,1)[0]; c=np.corrcoef(x.r1,x.r2)[0,1]
    P(f'== {name} n={len(x)}: slope game2 ATS resid on game1 ATS resid {b:+.3f} (corr {c:+.3f}, se ~{1/np.sqrt(len(x)):.3f}) | line move game1->game2 per game1 resid {np.polyfit(x.r1,x.l2-x.l1,1)[0]:+.3f}')
    for lbl,m in (('A beat number by 10+ in game 1',x.r1>=10),('A within +-10',x.r1.abs()<10),('A missed number by 10+',x.r1<=-10)):
        y=x[m]; nz=y[y.r2!=0]
        P(f'    {lbl:32s} n={len(y):4d} game2 A resid {y.r2.mean():+5.2f} (se {y.r2.std()/np.sqrt(len(y)):.2f}) A covers {100*(nz.r2>0).mean():5.1f}%')
    # favorite in game 2 who lost game 1 outright
    fav=np.where(x.l2>0,1,-1)  # +1 if A favored in game 2
    favres=x.r2*fav; favlost1=(x.m1*fav)<0
    for lbl,m in (('game2 fav LOST game 1 (revenge fav)',favlost1),('game2 fav WON game 1',~favlost1)):
        y=favres[m&(x.l2!=0)]; nz=y[y!=0]
        P(f'    {lbl:36s} n={len(y):4d} fav resid {y.mean():+5.2f} (se {y.std()/np.sqrt(len(y)):.2f}) fav covers {100*(nz>0).mean():5.1f}%')
    tt=x.dropna(subset=['tot_res1','tot_res2'])
    if len(tt)>100: P(f'    totals: slope game2 total resid on game1 total resid {np.polyfit(tt.tot_res1,tt.tot_res2,1)[0]:+.3f} (n={len(tt)})')
open('research/web_scout/scout262_cbb_rematch.out.txt','w').write('\n'.join(out)+'\n')
