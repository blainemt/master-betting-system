"""Dated game-clustered evaluation of prior-slate-only calibrator predictions."""
import json
import math
import random
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts import fit_cal_blend as fc


def main():
    rows=fc.load(); slates=sorted({r['slate'] for r in rows}); diffs={'raw':[], 'real_market':[]}
    model_only=[]
    ll=lambda p,y: -y*math.log(max(1e-9,p))-(1-y)*math.log(max(1e-9,1-p))
    for slate in slates[1:]:
        params=fc.fit([r for r in rows if r['slate']<slate])
        test=[r for r in rows if r['slate']==slate]
        mp=dict(params,blend={})
        for r in test:
            p=fc.apply(params,r)
            model_only.append(dict(slate=slate,event=r['event'],raw=r['p'],cal=fc.apply(mp,r),y=r['y']))
            if r['m'] is None:continue
            for key,base in [('raw',r['p']),('real_market',r['m'])]:
                diffs[key].append((r['event'],slate,ll(p,r['y'])-ll(base,r['y'])))
    def summary(rs):
        groups={}
        for e,s,d in rs:groups.setdefault(e,[]).append(d)
        cs=[(sum(v),len(v)) for v in groups.values()]; rng=random.Random(1031);bs=[]
        for _ in range(2000):
            draw=rng.choices(cs,k=len(cs));bs.append(sum(x for x,n in draw)/sum(n for x,n in draw))
        bs.sort();ci=[bs[50],bs[1949]] if len(cs)>=2 else None
        return dict(n=len(rs),games=len(cs),dates=sorted({s for e,s,d in rs}),diff=sum(d for e,s,d in rs)/len(rs),ci95=ci,passed=bool(ci and ci[1]<0 and len({s for e,s,d in rs})>=2))
    live=json.loads((ROOT/'data/iteration/cal_blend_v1.json').read_text())
    doc=dict(version='cal_blend_v1-refit-2026-10-31',vs_raw=summary(diffs['raw']),vs_real_market=summary(diffs['real_market']),every_forward_night_passed=live['live'],live=live['live'],base_model_promoted=False)
    path=ROOT/'data/iteration/cal_blend_gate_2026-10-31.json';path.write_text(json.dumps(doc,indent=2))
    reg=ROOT/'data/iteration/registry.json';r=json.loads(reg.read_text());r.setdefault('calibrator_refits',[])
    r['calibrator_refits']=[x for x in r['calibrator_refits'] if x['version']!=doc['version']]+[doc]
    reg.write_text(json.dumps(r,indent=2)+'\n')
    diag=[]
    for slate in slates[1:]:
        rs=[r for r in model_only if r['slate']==slate];ys=[r['y'] for r in rs]
        diag.append(dict(slate=slate,n=len(rs),ll_raw=fc.logloss([r['raw'] for r in rs],ys),ll_platt=fc.logloss([r['cal'] for r in rs],ys),brier_raw=fc.brier([r['raw'] for r in rs],ys),brier_platt=fc.brier([r['cal'] for r in rs],ys)))
    (ROOT/'data/iteration/model_only_calibrator_2026-10-31.json').write_text(json.dumps(dict(deployed=False,method='Earlier-slate-only Platt; diagnostic, no new base-model version promoted',walk_forward=diag),indent=2))
    print(json.dumps(doc,indent=2))

if __name__=='__main__':main()
