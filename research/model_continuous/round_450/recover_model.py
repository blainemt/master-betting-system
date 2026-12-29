#!/usr/bin/env python3
"""Recover the original published training fit; no test-window scoring."""
import hashlib, json, sys
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
HERE=Path(__file__).resolve().parent
SRC=HERE.parent/'cbb_rest_form_2026-12-02'
sys.path.insert(0,str(SRC))
from common import sample_frame,add_form

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    saved=json.loads((SRC/'results.json').read_text())
    x,_=sample_frame()
    tr=x[x.game_day < saved['split']['first_test_date']].copy()
    assert len(tr)==saved['n_train']
    m=tr.home_score-tr.away_score
    b0=float((tr.raw_margin*m).sum()/(tr.raw_margin**2).sum())
    assert abs(b0-saved['b0'])<1e-12
    tr=add_form(tr,b0); tr['neutral']=tr.neutral.astype(float)
    cols=['raw_margin','neutral','rest_diff','short_diff','form_diff','travel_diff']
    mu=tr[cols].mean(); sd=tr[cols].std()
    model=LogisticRegression(C=saved['chosen']['M_all']['C'],max_iter=1000).fit((tr[cols]-mu)/sd,(tr.home_score>tr.away_score).astype(float))
    old=pd.read_csv(SRC/'coefficients.csv').query("target == 'logit_homewin'").set_index('feature').loc[cols]
    delta=float(np.max(np.abs(model.coef_[0]-old.coef_per_sd.to_numpy())))
    scale_delta=float(np.max(np.abs(sd.to_numpy()-old.sd.to_numpy())))
    assert delta<1e-9 and scale_delta<1e-9,(delta,scale_delta)
    out={'columns':cols,'mean':mu.to_list(),'sd':sd.to_list(),'coef':model.coef_[0].tolist(),'intercept':float(model.intercept_[0]),'b0':b0,'C':saved['chosen']['M_all']['C'],'n_train':len(tr),'max_coef_difference':delta,'max_sd_difference':scale_delta,'source_hashes':{str(p.relative_to(HERE.parent.parent.parent)):sha(p) for p in [SRC/'common.py',SRC/'results.json',SRC/'coefficients.csv',SRC/'sample_split.json']}}
    (HERE/'frozen_model.json').write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps(out,indent=2))
if __name__=='__main__': main()
