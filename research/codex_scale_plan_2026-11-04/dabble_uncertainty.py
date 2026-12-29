"""Recompute delivered and displayed normal-line hit rates by date clusters."""
import csv
import gzip
import json
import shutil
from collections import defaultdict
import numpy as np
from common import ROOT, HERE, save, digest, wilson

def stats(rows):
    rows=[r for r in rows if r['result'] in ['win','loss']]
    groups=defaultdict(lambda:[0,0])
    for r in rows:
        groups[r.get('game_date',r.get('date'))][0]+=int(r['result']=='win')
        groups[r.get('game_date',r.get('date'))][1]+=1
    arr=np.array(list(groups.values()));rng=np.random.default_rng(20261104)
    if not len(arr):return dict(n=0)
    chosen=arr[rng.integers(0,len(arr),size=(4000,len(arr)))].sum(axis=1)
    rates=chosen[:,0]/chosen[:,1];w=int(arr[:,0].sum());n=int(arr[:,1].sum())
    return dict(wins=w,n=n,hit=w/n,wilson95=wilson(w,n),date_cluster95=np.quantile(rates,[.025,.975]).tolist(),
                dates=len(arr),games=len({r['event_id'] for r in rows}))

def main():
    source=ROOT/'data/iteration/dabble_2026-11-04/inputs/normal_line_audit_2026-10-21_2026-11-03.json.gz'
    out=HERE/'dabble_normal_audit.json.gz'
    if not out.exists():shutil.copyfile(source,out)
    elif digest(source)!=digest(out):raise ValueError('source audit changed')
    comparison=json.load(gzip.open(out,'rt'))
    rows=list(csv.DictReader((ROOT/'data/iteration/dabble_2026-11-04/dabble_ledger.csv').open()))
    delivered=[r for r in rows if r['cohort']=='delivered' and r['period']=='full_game']
    # Same exact contract identity as grader; player is normalized for punctuation.
    from analyze_markets import norm
    unique={tuple(str(r[k]) for k in ['league','event_id','market','line','side'])+(norm(r['player']),):r for r in delivered}
    delivered=list(unique.values());result={}
    for label,rs in [('delivered',delivered),('displayed',comparison['Dabble'])]:
        for side in ['less','more']:
            sub=[r for r in rs if r['side']==side]
            result[label+'_'+side]=stats(sub)
            result[label+'_nonTD_'+side]=stats([r for r in sub if r['market'] not in ['anytime_td','rush_tds','rec_tds','pass_tds']])
    save('dabble_cluster_results.json',dict(results=result,audit_sha256=digest(out),note='Date bootstrap with very few slates is descriptive, not a new holdout or proof of adjusted payout ROI.'))

if __name__=='__main__':main()
