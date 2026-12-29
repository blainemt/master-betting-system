# scout267: CBB letdown / bounce-back after big upsets, and conference openers. read-only, exploratory.
# Upset win = won outright as a 10+ pt closing underdog; upset loss = lost outright as a 10+ pt closing favorite.
# Measures the team's NEXT game (same season) ATS residual vs that game's close, and total residual.
import pandas as pd, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
g=pd.read_parquet('data/cbb/games.parquet'); g=g[g.final==True].copy(); g['t']=pd.to_datetime(g.start_utc,utc=True)
cl=pd.read_parquet('data/cbb/closing_lines.parquet').dropna(subset=['total','home_spread']).sort_values('priority').drop_duplicates('game_id')
d=g.merge(cl[['game_id','total','home_spread']],on='game_id')
d['tr']=d.home_score+d.away_score-d.total; d['mr']=d.home_score-d.away_score+d.home_spread
H=pd.DataFrame({'game_id':d.game_id,'season':d.season,'t':d.t,'team':d.home_id,'conf':d.home_conference,'oconf':d.away_conference,'spread':d.home_spread,'marg':d.home_score-d.away_score,'ats':d.mr,'tr':d.tr})
A=pd.DataFrame({'game_id':d.game_id,'season':d.season,'t':d.t,'team':d.away_id,'conf':d.away_conference,'oconf':d.home_conference,'spread':-d.home_spread,'marg':d.away_score-d.home_score,'ats':-d.mr,'tr':d.tr})
L=pd.concat([H,A]).sort_values('t'); gb=L.groupby(['season','team'])
L['prev_spread']=gb.spread.shift(1); L['prev_marg']=gb.marg.shift(1); L['prev_ats']=gb.ats.shift(1)
L['upw']=(L.prev_spread>=10)&(L.prev_marg>0); L['upl']=(L.prev_spread<=-10)&(L.prev_marg<0)
L['bigcov']=L.prev_ats>=15; L['bigmiss']=L.prev_ats<=-15
def row(lbl,y):
    if len(y)<60: P(f'  {lbl:46s} n={len(y)} (too few)'); return
    nz=y.ats[y.ats!=0]
    P(f'  {lbl:46s} n={len(y):5d} ATS resid {y.ats.mean():+5.2f} (se {y.ats.std()/np.sqrt(len(y)):.2f}) cover {100*(nz>0).mean():5.1f}% | total resid {y.tr.mean():+5.2f}')
for name,x in (('train <=2025',L[L.season<=2025]),('holdout 2026+',L[L.season>=2026])):
    x=x.dropna(subset=['prev_spread'])
    P(f'== {name} team-games with a prior game n={len(x)}')
    row('all (baseline)',x)
    row('after upset WIN as 10+ dog',x[x.upw])
    row('  ...and now favored',x[x.upw&(x.spread<0)])
    row('after upset LOSS as 10+ fav',x[x.upl])
    row('  ...and now favored',x[x.upl&(x.spread<0)])
    row('after covering by 15+',x[x.bigcov])
    row('after missing cover by 15+',x[x.bigmiss])
# conference openers: first game of season where both teams in same conference
L2=L[L.conf==L.oconf].copy(); L2['k']=L2.groupby(['season','team']).cumcount()
op=L2[L2.k==0].game_id; opg=d[d.game_id.isin(op)&(d.home_conference==d.away_conference)]
P('== conference openers (game is first in-conference game for at least one team)')
for name,x in (('train <=2025',opg[opg.season<=2025]),('holdout 2026+',opg[opg.season>=2026])):
    nz=x.mr[x.mr!=0]
    P(f'  {name}: n={len(x)} home ATS resid {x.mr.mean():+5.2f} (se {x.mr.std()/np.sqrt(len(x)):.2f}) home cover {100*(nz>0).mean():5.1f}% total resid {x.tr.mean():+5.2f} (se {x.tr.std()/np.sqrt(len(x)):.2f}) under+10 {100*(x.tr<10).mean():5.1f}%')
    rest=d[(d.home_conference==d.away_conference)&~d.game_id.isin(op)&((d.season<=2025) if 'train' in name else (d.season>=2026))]
    P(f'    other conf games: n={len(rest)} home ATS {rest.mr.mean():+5.2f} total resid {rest.tr.mean():+5.2f} under+10 {100*(rest.tr<10).mean():5.1f}%')
open('research/web_scout/scout267_cbb_upset_next.out.txt','w').write('\n'.join(out)+'\n')
