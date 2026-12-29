# scout326: first on-disk test of scout #59 (final-exam weeks lower CBB shooting). Exam window proxy = Dec 6-20 (ET date);
# compare totals residual (actual - close) and points vs market for regular-season games in exam window vs Nov 15-Dec 5 and Dec 21-Jan 10.
# read-only, exploratory.
import pandas as pd, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
cl=pd.read_parquet('data/cbb/closing_lines.parquet').dropna(subset=['home_spread','total']).sort_values('priority').drop_duplicates('game_id')
g=pd.read_parquet('data/cbb/games.parquet'); g=g[g.final==True].copy()
g['et']=pd.to_datetime(g.start_utc,utc=True).dt.tz_convert('US/Eastern')
d=g.merge(cl[['game_id','home_spread','total']],on='game_id')
d['tr']=d.home_score+d.away_score-d.total; d['hr']=(d.home_score-d.away_score)+d.home_spread
md=d.et.dt.month*100+d.et.dt.day
d['win']=np.select([(md>=1115)&(md<=1205),(md>=1206)&(md<=1220),(md>=1221)|(md<=110)],['pre (Nov15-Dec5)','exam (Dec6-20)','break (Dec21-Jan10)'],'other')
d['conf']=(d.home_conference==d.away_conference)
d['neu']=d.neutral.fillna(False).astype(bool)
if 'possessions' in d: d['ppp']=(d.home_score+d.away_score)/d.possessions/2*100
def rep(x,lbl):
    if len(x)<60: P(f'   {lbl:34s} n={len(x)} (too few)'); return
    s=x.tr.std()/np.sqrt(len(x))
    extra=f' ppp {x.ppp.mean():5.1f}' if 'ppp' in x else ''
    P(f'   {lbl:34s} n={len(x):5d} tot resid {x.tr.mean():+5.2f} (se {s:.2f}) over% {(x.tr>0).mean()*100:4.1f} close {x.total.mean():6.1f} home ATS {x.hr.mean():+5.2f}{extra}')
for s in sorted(d.season.unique()):
    P(f'== season {s}')
    for w in ['pre (Nov15-Dec5)','exam (Dec6-20)','break (Dec21-Jan10)']:
        rep(d[(d.season==s)&(d.win==w)&~d.conf],w+' nonconf')
tr=d[d.season<=2026]
P('== pooled train 2024-26, non-conference only')
for w in ['pre (Nov15-Dec5)','exam (Dec6-20)','break (Dec21-Jan10)']:
    rep(tr[(tr.win==w)&~tr.conf],w); rep(tr[(tr.win==w)&~tr.conf&~tr.neu],'  '+w+' true home')
P('== pooled train, exam window by home spread band (buy games vs competitive)')
x=tr[~tr.conf]
for lo,hi in ((-99,-15),(-15,-5),(-5,99)):
    for w in ['pre (Nov15-Dec5)','exam (Dec6-20)','break (Dec21-Jan10)']:
        rep(x[(x.win==w)&(x.home_spread>lo)&(x.home_spread<=hi)],f'spread ({lo},{hi}] {w[:5]}')
open('research/web_scout/scout326_cbb_exam_window.out.txt','w').write('\n'.join(out)+'\n')
