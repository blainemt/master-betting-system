# scout281: do CBB neutral-site games (Nov-Dec multi-team events, conf tournaments, March) need a different anchor sd or mean than campus games?
# Total resid (final - close total) and margin resid (home margin + close home spread), by neutral flag x season x phase. read-only, exploratory.
import numpy as np, pandas as pd
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
g=pd.read_parquet('data/cbb/games.parquet'); g=g[g.final==True].copy(); g['game_id']=g.game_id.astype(str)
cl=pd.read_parquet('data/cbb/closing_lines.parquet').sort_values('priority').drop_duplicates('game_id'); cl['game_id']=cl.game_id.astype(str)
d=g.merge(cl[['game_id','total','home_spread']],on='game_id')
d['rt']=d.home_score+d.away_score-d.total; d['rm']=d.home_score-d.away_score+d.home_spread
m=pd.to_datetime(d.start_utc,utc=True).dt.tz_convert('America/New_York').dt.month
d['phase']=np.where(m.isin([11,12]),'Nov-Dec',np.where(m.isin([3,4]),'Mar-Apr','Jan-Feb'))
d['neutral']=d.neutral.fillna(False).astype(bool)
P('games:',len(d),'neutral share',round(d.neutral.mean(),3),'by season neutral n',d[d.neutral].groupby('season').size().to_dict())
def row(x,lbl):
    t=x.dropna(subset=['total']); s=x.dropna(subset=['home_spread'])
    if len(t)<100: return
    # cushion holds: under close+15, over close-15 (total); fav/dog +-10 around the close margin -> |rm|<10 symmetric band
    P(f'  {lbl:32s} nT={len(t):5d} tot resid {t.rt.mean():+5.2f} (se {t.rt.std()/np.sqrt(len(t)):.2f}) sd {t.rt.std():5.2f} | P(|rt|<15) {100*(t.rt.abs()<15).mean():4.1f} || nS={len(s):5d} margin resid sd {s.rm.std():5.2f} P(|rm|<10) {100*(s.rm.abs()<10).mean():4.1f}')
fit=d[d.season.isin([2024,2025,2026])]
P('== fit seasons 2024-26, by neutral x phase')
for ph in ['Nov-Dec','Jan-Feb','Mar-Apr']:
    for nu in [False,True]:
        row(fit[(fit.phase==ph)&(fit.neutral==nu)],f'{ph} neutral={nu}')
P('== Nov-Dec by season')
for sea in sorted(d.season.unique()):
    for nu in [False,True]:
        row(d[(d.season==sea)&(d.phase=='Nov-Dec')&(d.neutral==nu)],f'{sea} Nov-Dec neutral={nu}')
# variance ratio test, Nov-Dec 2024-26
a=fit[(fit.phase=='Nov-Dec')&fit.neutral].rt.dropna(); b=fit[(fit.phase=='Nov-Dec')&~fit.neutral].rt.dropna()
P(f'== Nov-Dec 2024-26 total sd ratio neutral/campus {a.std()/b.std():.3f}; Levene-style mean |resid-median| {np.mean(np.abs(a-a.median())):.2f} vs {np.mean(np.abs(b-b.median())):.2f}')
a=fit[(fit.phase=='Nov-Dec')&fit.neutral].rm.dropna(); b=fit[(fit.phase=='Nov-Dec')&~fit.neutral].rm.dropna()
P(f'   margin sd ratio neutral/campus {a.std()/b.std():.3f}; n {len(a)} vs {len(b)}')
open('research/web_scout/scout281_cbb_neutral_dispersion.out.txt','w').write('\n'.join(out)+'\n')
