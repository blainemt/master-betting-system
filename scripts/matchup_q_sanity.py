"""Independent shuffle and dominant-market-anchor ablation receipts."""
import os
for name in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS']:os.environ[name]='1'
import sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import numpy as np
import pandas as pd
from scipy.special import expit,logit
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from engine.matchup.cfb_playbyplay import GROUPS
from models.v2.cfb.metrics import losses
OUT=ROOT/'research/loop_runs/matchup_2026-10-30'

def main():
    features=pd.read_pickle(ROOT/'data/raw/matchup_q/pbp_features.pkl.gz');chosen=json.loads((ROOT/'models/v2/cfb/results.json').read_text())['markets'];rows=[]
    for s in (ROOT/'research/loop_runs/nflcfb_2026-10-30/C_PREDICTIONS.jsonl').open():
        r=json.loads(s)
        if r['market'] in ['player_pass_yds','player_rush_yds','player_reception_yds'] and r['family']==chosen[r['market']]['chosen'] and r['line_type']=='pseudo':rows.append(r)
    frame=pd.DataFrame(rows).merge(features,on=['event','player_id','market','date'],validate='one_to_one');report={'shuffle':{},'market_anchor_ablation':{},'real_receipt_checks':[]}
    for market,mf in frame.groupby('market'):
        train=mf[mf.date<'2026-09-14'];test=mf[(mf.date>='2026-09-14')&(mf.date<'2026-09-21')]
        scale=StandardScaler().fit(train[GROUPS['PBP_ALL']]);a=scale.transform(train[GROUPS['PBP_ALL']]);b=scale.transform(test[GROUPS['PBP_ALL']]);y=train.y_binary.to_numpy().copy();yt=test.y_binary.to_numpy().copy();rng=np.random.default_rng(10302026);rng.shuffle(y);rng.shuffle(yt)
        clf=LogisticRegression(C=.01,max_iter=300).fit(a,y);p=clf.predict_proba(b)[:,1];base=np.repeat(y.mean(),len(yt));loss=float(losses(yt,p)[:,1].mean());bl=float(losses(yt,base)[:,1].mean())
        report['shuffle'][market]=dict(n_train=len(y),n_test=len(yt),train_max_date=train.date.max(),test_min_date=test.date.min(),shuffled_logloss=loss,base_rate_logloss=bl,within_point1_of_base=bool(abs(loss-bl)<.1),note='Shuffled standalone feature learner, not a promotion candidate; no calibration selection from this run')
    for pth in sorted(OUT.glob('Q_REAL_*.jsonl')):
        r=pd.read_json(pth,lines=True,convert_dates=False);y=r.truth.to_numpy();p=r.p.to_numpy();b=r.p_baseline.to_numpy();glm=r.old_research_GLM.to_numpy()
        # Remove the market anchor, keeping exactly the same small feature logit offset.
        feature_offset=logit(np.clip(p,.001,.999))-logit(np.clip(b,.001,.999));ablated=expit(logit(np.clip(glm,.001,.999))+feature_offset)
        report['market_anchor_ablation'][pth.stem]=dict(n=len(r),full_ll_gain_vs_old_GLM=float((losses(y,glm)-losses(y,p))[:,1].mean()),without_market_anchor_ll_gain_vs_old_GLM=float((losses(y,glm)-losses(y,ablated))[:,1].mean()),interpretation='Large old-GLM advantage is chiefly market anchoring; new incremental features must separately beat market')
        assert (r.train_max_date<r.snapshot_date).all() and (r.snapshot_date<r.source_quote_pt_date).all()
        assert (r.feature_max_date<r.snapshot_date).all()
        report['real_receipt_checks'].append(dict(file=pth.name,n=len(r),games=r.event.nunique(),dates=r.date.nunique(),strict_snapshot_before_quote=True))
    (OUT/'Q_SANITY.json').write_text(json.dumps(report,indent=2))
    print('Q sanity',len(report['real_receipt_checks']),'quote-safe real receipt groups; shuffled controls recorded')
if __name__=='__main__':main()
