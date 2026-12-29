"""Correct inherited top/bottom paper-rule mismatch without changing frozen scores."""
import json
import pandas as pd
from models.nhl_situ import analysis as A
from models.nhl_situ.round2 import OUT


def main():
    r=json.loads((OUT/'round1.json').read_text());g=pd.read_pickle(OUT/'games_analysis.pkl');g['cl']=g.date
    for k,(mk,f,dr) in A.game_factors(g).items():
        p,y,dp,dn=A.market_cols(g,mk)
        df=pd.DataFrame(dict(p=p,y=y,r=y-p,dpos=dp,dneg=dn,season=g.season,cl=g.cl))
        r['tests'][k]['paper']=A.paper_factor(df,f*(dr if dr else 1))
        r['tests'][k]['GO']=False # final unified family/gates are applied by report.py
    d=A.load_props();F=A.prop_factors(d,g);d['cl']=d.gid
    for k,(mk,f,dr) in F.items():
        z=d[d.mkt==mk];df=pd.DataFrame(dict(p=z.market_p,y=z.y,r=z.y-z.market_p,dpos=z.med_over,dneg=z.med_under,season=z.season,cl=z.cl))
        r['tests'][k]['paper']=A.paper_factor(df,f[z.index]*dr);r['tests'][k]['GO']=False
    (OUT/'round1.json').write_text(json.dumps(r,indent=2))
    print('paper audit complete',flush=True)

if __name__=='__main__':main()
