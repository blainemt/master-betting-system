#!/usr/bin/env python3
"""V4 candidate freeze: shrink-to-ask w per sport|market on LAST pre-tip tracker rows through Dec 10 PT (both sides). Same form as V1-V3."""
import json,hashlib,subprocess,numpy as np,pandas as pd
D=pd.read_csv('health_rows_last.csv.gz')
def ll(y,p):p=np.clip(p,.001,.999);return -y*np.log(p)-(1-y)*np.log1p(-p)
fits={}
for (sp,m),G in D.groupby(['sport','market']):
    a,p,y=G.ask.to_numpy(),G.p.to_numpy(),G.y.to_numpy();ws=np.linspace(0,1,101);L=[ll(y,a+w*(p-a)).mean() for w in ws];w=float(ws[int(np.argmin(L))])
    fits[f'{sp}|{m}']=dict(w=round(w,2),n=len(G),games=int(G.game.nunique()),dates=sorted(G.date.unique()),in_sample_ll=float(min(L)),ll_ask=float(L[0]),ll_served=float(L[-1]))
raw=D[(D.sport=='nba')&(pd.to_numeric(D.raw,errors='coerce')>=.95)]
out=dict(fitted_at=subprocess.check_output(['date','-Is'],text=True).strip(),fit_through_pt='2026-12-10',source='forward_tracker log.jsonl last pre-tip snapshot per ticker-side (src=live), native Kalshi results; health_rows_last.csv.gz',form='q=ask+w*(served_p-ask), served_p = tracker cal_p',fits=fits,
 nba_raw_ge_95_rows=int(len(raw)),input_sha256={'health_rows_last.csv.gz':hashlib.sha256(open('health_rows_last.csv.gz','rb').read()).hexdigest()},
 limitations='Selected tracker rows, not an unselected population; date-level sample small (5-8 dates). Training only; no same-data promotion.')
json.dump(out,open('frozen_refits_v4.json','w'),indent=1)
for k,v in fits.items():print(k,v['w'],v['n'],v['games'],len(v['dates']),round(v['ll_ask']-v['in_sample_ll'],5))
print('nba raw>=.95',len(raw))
