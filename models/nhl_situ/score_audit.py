"""Reproduce proper scores and full probability reliability for frozen candidates."""
import json
import numpy as np
import pandas as pd
from models.nhl_situ import analysis as A
from models.nhl_situ.round2 import OUT, metrics


def score_periods(df, cols):
    out={}
    # Paired eligibility is shared across the candidates, with market as baseline.
    z=df.dropna(subset=['p','y']+cols)
    for period,mask in [('selection2024',z.season==2024),('confirmation2025plus',z.season>=2025)]:
        x=z[mask]
        out[period]={c:metrics(x[c],x.y) if len(x) else dict(n=0) for c in ['p']+cols}
    return out


def main():
    g=pd.read_pickle(OUT/'games_analysis.pkl'); d=A.load_props(); A.prop_factors(d,g)
    result={}
    feats=[c for c in g.columns if c.endswith(('_h','_a')) and c.split('_')[0] in ('rest','b2b','three','tz','east','travel','trip','homecoming','backup','goalie','g','pdo10','sh10','shot','comeback','pull','en','ppg','pens','block','hits','fo','miss','bottom','ref','rink','divisional')]
    feats=[c for c in feats if g[c].dtype!=object and c not in ('goalie_h','goalie_a') and not c.startswith(('gf','ga'))]
    pfe=['t_rink_sog','oz_share','t_miss_toi_F','t_miss_toi_D','pp_share5','pp_promo','t_ref_rate','o_block_rate','o_goalie_b2b','impl_vs_form','team_impl','t_bottom_share','t_divisional','t_east_shift','t_tz_shift','t_b2b','o_b2b','t_rest','o_rest','t_travel_km','t_trip_idx','o_backup','o_pdo10','t_pdo10','o_hits','t_comeback','o_shot_minus_goal','t_shot_minus_goal']
    for mk in ('ML','TOT','PL','SOG','PTS'):
        f=feats if mk in ('ML','TOT','PL') else pfe
        if mk in ('ML','TOT','PL'):
            p,y,dp,dn=A.market_cols(g,mk)
            x=pd.concat([g[f],pd.DataFrame(dict(p=p,y=y,season=g.season,dpos=dp,dneg=dn,cl=g.date))],axis=1).dropna(subset=['p','y']).reset_index(drop=True)
        else:
            z=d[d.mkt==mk]
            x=pd.concat([z[f].astype(float),pd.DataFrame(dict(p=z.market_p,y=z.y.astype(float),season=z.season,C1=z.C1,C2=z.C2,dpos=z.med_over,dneg=z.med_under,cl=z.gid))],axis=1).reset_index(drop=True)
        C=A.choose_C(x,f)
        x['ridge']=A.walk_forward(x,f,'ridge',C);x['gbm']=A.walk_forward(x,f,'gbm')
        result[mk]=score_periods(x,['ridge','gbm']+(['C1','C2'] if mk in ('SOG','PTS') else []))
        result[mk]['paper']={c:A.paper_model(x,c) for c in ('ridge','gbm')}
        print(mk,'scores complete',flush=True)
    # Standalone distributions at real main strikes (same earlier-only fitted means).
    standalone=pd.DataFrame([A.ladder(A.joint(r.lam_sa_h,r.lam_sa_a),r.q) for r in g.itertuples()],index=g.index)
    for mk in ('ML','TOT','PL'):
        p,y,_,_=A.market_cols(g,mk)
        if mk=='ML': sa=standalone.home_win
        elif mk=='TOT': sa=pd.Series([standalone.loc[i].get(f'tot_over_{t}',np.nan) for i,t in zip(g.index,g.close_tot)],index=g.index)
        else: sa=pd.Series([standalone.loc[i,'home_margin_gt_1.5'] if h else 1-standalone.loc[i,'home_margin_gt_-1.5'] for i,h in zip(g.index,g.close_pl_fav_home)],index=g.index)
        result[mk+'-standalone']=score_periods(pd.DataFrame(dict(p=p,y=y,sa=sa,season=g.season)),['sa'])
    # Regulation-goal dispersion diagnostic: training only, never select on confirmation.
    train=g[(g.season==2023)&(g.date>='2023-12-01')]
    result['dispersion_training']=dict(n_team_games=2*len(train),pearson=float(np.mean(np.r_[(train.reg_h-train.lam_sa_h)**2/train.lam_sa_h,(train.reg_a-train.lam_sa_a)**2/train.lam_sa_a])),note='Descriptive training diagnostic; conditional MA-NB bootstrap gate and implementation are in ladder_audit.py.')
    (OUT/'scores.json').write_text(json.dumps(result,indent=2,allow_nan=False))

if __name__=='__main__':main()
