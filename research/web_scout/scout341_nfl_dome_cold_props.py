"""scout-2026-12-11-341: first test of TESTABLE_IDEAS #15 NFL-DOME-COLD (registered, never tested) with a calendar/venue proxy (no temperature on disk):
players from dome/warm teams playing at cold open-air stadiums in Dec-Jan vs other games. Over-side y minus no-vig p, game-clustered. Read-only, exploratory."""
import pandas as pd, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
WARM={'ARI','ATL','DAL','DET','HOU','IND','LV','LA','LAR','LAC','MIN','NO','MIA','TB','JAX'}
COLD={'BUF','NE','GB','CHI','CLE','PIT','NYG','NYJ','PHI','DEN','KC','CIN','BAL','WAS'}
frames=[]
for mk in ['receiving_yards','receptions','rushing_yards']:
    x=pd.read_pickle(f'data/projection_cache/nfl_{mk}_scored.pkl'); x['mk']=mk; frames.append(x)
x=pd.concat(frames,ignore_index=True)
if 'modal' in x.columns and x.modal.dtype==bool: x=x[x.modal]
P('rows',len(x),'cols has team:', 'team' in x.columns)
p=x.gid.astype(str).str.split('_',expand=True); x['away']=p[2]; x['home']=p[3]
x['dt']=pd.to_datetime(x.date); x['late']=x.dt.dt.month.isin([12,1])
x['rm']=x.y-x.market_p
x['grp']=np.select([
    (x.team.isin(WARM))&(x.home.isin(COLD))&(x.team!=x.home)&x.late,
    (x.team.isin(WARM))&x.late,
    (x.team==x.home)&(x.home.isin(COLD))&x.late,
    (x.home.isin(COLD))&x.late],
    ['warm_at_cold_late','warm_other_late','cold_home_late','cold_venue_late_other'],'rest')
def row(q,lab):
    gg=q.groupby('gid').rm.sum(); se=float(np.sqrt(len(gg)*gg.var(ddof=0))/len(q)) if len(q) else float('nan')
    P(f"  {lab:24s} n {len(q):6d} games {q.gid.nunique():4d} y-mkt {q.rm.mean():+.4f} (se {se:.4f})")
P('A. all three markets pooled')
for k in ['warm_at_cold_late','warm_other_late','cold_home_late','cold_venue_late_other','rest']: row(x[x.grp==k],k)
P('B. by market, warm_at_cold_late vs rest')
for mk in ['receiving_yards','receptions','rushing_yards']:
    q=x[x.mk==mk]; row(q[q.grp=='warm_at_cold_late'],mk+' warm@cold'); row(q[q.grp=='rest'],mk+' rest')
q=x[x.grp=='warm_at_cold_late']
P('C. warm_at_cold_late by season:',' '.join(f"{s}:{q[q.dt.dt.year.where(q.dt.dt.month!=1,q.dt.dt.year-1)==s].rm.mean():+.4f}(n{(q.dt.dt.year.where(q.dt.dt.month!=1,q.dt.dt.year-1)==s).sum()})" for s in (2023,2024,2025)))
P('   high-p unders (market_p<=0.25) in warm_at_cold_late: n',int((q.market_p<=0.25).sum()),'under hit',f"{1-q[q.market_p<=0.25].y.mean():.3f}" if (q.market_p<=0.25).sum() else '-', 'vs no-vig under p',f"{1-q[q.market_p<=0.25].market_p.mean():.3f}" if (q.market_p<=0.25).sum() else '-')
open('research/web_scout/scout341_nfl_dome_cold_props.out.txt','w').write('\n'.join(out)+'\n')
