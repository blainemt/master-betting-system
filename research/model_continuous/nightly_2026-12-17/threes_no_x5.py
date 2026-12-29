"""Re-check NBA 3PT NO X<=5 (Dec 16 nightly KEEP decision) on Dec 16 last-quote tracker rows (new, post-decision)."""
import json,numpy as np,pandas as pd
meta={}
for l in open('/workspace/master-betting/research/forward_tracker/log.jsonl'):
    if '"player_threes"' in l:r=json.loads(l);meta[r['ticker']]=r.get('threshold')
H=pd.read_csv('health_rows_last.csv.gz');H=H[(H.sport=='nba')&(H.market=='player_threes')&(H.side=='no')].copy();H['k']=H.ticker.map(meta)
def boot(d,col):
    t=d.groupby('game')[col].agg(['sum','count']);s,n=t['sum'].to_numpy(),t['count'].to_numpy();i=np.random.default_rng(20261217).integers(0,len(n),(10000,len(n)));b=s[i].sum(1)/n[i].sum(1);return [round(float(s.sum()/n.sum()),5),np.quantile(b,[.025,.975]).round(5).tolist()]
for lab,z in [('dec16',H[(H.date=='2026-12-16')&(H.k<=5)]),('dec01_16',H[(H.date>='2026-12-01')&(H.k<=5)])]:
    z=z.copy();z['hp']=z.y-z.p;z['bd']=(z.p-z.y)**2-(z.ask-z.y)**2
    print(lab,'n',len(z),'games',z.game.nunique(),'dates',z.date.nunique(),'hit',round(z.y.mean(),4),'p',round(z.p.mean(),4),'ask',round(z.ask.mean(),4),'hit-p',boot(z,'hp'),'brier p-ask',boot(z,'bd'))
