# scout274: follow-up to #273. Does the CBB shadow forecast's mean_total (research/cbb_track_2026-11-30/shadow/forecasts.jsonl, used by the
# forward tracker's synthetic_alt_total legs) run high vs the book close and vs actual scores? And is sd_total right? read-only, exploratory.
import json, pandas as pd, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
latest={}
for ln in open('research/cbb_track_2026-11-30/shadow/forecasts.jsonl'):
    try: r=json.loads(ln)
    except: continue
    if r.get('record_type')!='forecast' or r.get('dry_run') or r.get('mean_total') is None: continue
    if r.get('observed_at','')>r.get('start_utc','z'): continue  # pre-tip only
    k=str(r['game_id'])
    if k not in latest or r['run_id']>latest[k]['run_id']: latest[k]=r
F=pd.DataFrame([dict(game_id=k,mt=v['mean_total'],sdt=v.get('sd_total'),pdate=v.get('pacific_date'),keys=','.join(sorted(v.keys()))) for k,v in latest.items()])
P('latest pre-tip forecasts:',len(F),'dates',F.pdate.min(),'to',F.pdate.max())
P('record keys:',F['keys'].iloc[0][:600])
g=pd.read_parquet('data/cbb/games.parquet'); g=g[g.final==True].copy(); g['game_id']=g.game_id.astype(str)
cl=pd.read_parquet('data/cbb/closing_lines.parquet').dropna(subset=['total']).sort_values('priority').drop_duplicates('game_id'); cl['game_id']=cl.game_id.astype(str)
d=F.merge(g[['game_id','home_score','away_score']],on='game_id').merge(cl[['game_id','total']],on='game_id',how='left')
d['act']=d.home_score+d.away_score
P('forecasts with final score:',len(d),'with book close:',d.total.notna().sum())
P(f'  model mean_total {d.mt.mean():.2f}; actual {d.act.mean():.2f}; actual - model {(d.act-d.mt).mean():+.2f} (se {(d.act-d.mt).std()/np.sqrt(len(d)):.2f}); sd(actual-model) {(d.act-d.mt).std():.2f}; mean sd_total {d.sdt.mean():.2f}')
c=d.dropna(subset=['total'])
P(f'  with close (n={len(c)}): model - close {(c.mt-c.total).mean():+.2f} (sd {(c.mt-c.total).std():.2f}); actual - close {(c.act-c.total).mean():+.2f} (se {(c.act-c.total).std()/np.sqrt(len(c)):.2f}); actual - model {(c.act-c.mt).mean():+.2f}')
P(f'  sd(actual-close) {(c.act-c.total).std():.2f} vs sd(actual-model) {(c.act-c.mt).std():.2f}')
for lo,hi in [(-99,-3),(-3,-1),(-1,1),(1,3),(3,99)]:
    y=c[((c.mt-c.total)>=lo)&((c.mt-c.total)<hi)]
    if len(y)>=30: P(f'  model-close in [{lo},{hi}): n={len(y):4d} actual-close {(y.act-y.total).mean():+5.2f} (se {(y.act-y.total).std()/np.sqrt(len(y)):.2f}) actual-model {(y.act-y.mt).mean():+5.2f}')
# coverage of the model's own z: share of games with |actual-model| > 1.0365 sd_total (should be 30% under Normal)
z=(d.act-d.mt)/d.sdt
P(f'  z mean {z.mean():+.3f} sd {z.std():.3f}; P(z>1.036) {100*(z>1.036).mean():.1f}% (Normal 15.0); P(z<-1.036) {100*(z<-1.036).mean():.1f}% (Normal 15.0)')
open('research/web_scout/scout274_cbb_mean_total_vs_close.out.txt','w').write('\n'.join(out)+'\n')
