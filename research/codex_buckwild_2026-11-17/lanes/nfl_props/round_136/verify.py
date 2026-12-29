from pathlib import Path
import hashlib,json
import numpy as np
import pandas as pd
D=Path(__file__).resolve().parent
r=pd.read_csv(D/'scored.csv.gz'); prior=pd.read_csv(D.parent/'round_135/scored.csv.gz')
keys=['season','game','team']; z=r.merge(prior,on=keys,validate='one_to_one',suffixes=('_new','_prior'))
assert len(z)==len(r)==len(prior)
assert (z.hit_new==z.hit_prior).all()
assert (z.joint_flag==z.receiver_flag_new*z.qb_flag_new).all()
for col in ['receiver_flag','qb_flag','home','week','qb_attempts','passprod','rec_targets','rec_yards','share','rec_floor_rate','A','B']:
 assert np.allclose(z[col+'_new'],z[col+'_prior'],atol=1e-12)
max_diff=float(np.max(np.abs(z.filtered_new-z.full_prior)))
assert max_diff<1e-7
j=json.loads((D/'results.json').read_text()); v=r[r.season.isin([2024,2025])];y=v.hit.to_numpy()
loss=lambda p:float(np.mean(-y*np.log(p)-(1-y)*np.log1p(-p)))
assert abs(loss(v.filtered.to_numpy())-j['results']['validation']['filtered']['log_loss'])<1e-12
assert abs(loss(v.full.to_numpy())-j['results']['validation']['full']['log_loss'])<1e-12
assert int(v.joint_flag.sum())==j['results']['validation']['joint_positive']
assert hashlib.sha256((D/'PREREG.md').read_bytes()).hexdigest()==j['prereg_sha256']
out={'rows_matched':len(z),'joint_product_matches':True,'max_base_probability_difference_from_r135':max_diff,'validation_losses_recomputed':True,'validation_joint_positive_recounted':True,'prereg_hash_matches':True,'limitations':'Does not independently rebuild upstream join/cohort, refit challenger, authenticate source vintage, settlement, or bootstrap.'}
(D/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
