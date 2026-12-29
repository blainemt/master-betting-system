import csv, json, math, hashlib
from pathlib import Path
from datetime import datetime
import numpy as np
r=Path('/workspace/master-betting/research/model_continuous'); src=r/'round_168/cohort.csv'; result=json.loads((r/'round_171/results.json').read_text()); saved=list(csv.DictReader((r/'round_171/cohort.csv').open()))
assert hashlib.sha256(src.read_bytes()).hexdigest()==result['source_sha256']
original=list(csv.DictReader(src.open())); valid=[]
for row in original:
 try:
  bid=float(row['yes_bid']);ask=float(row['yes_ask']);last=float(row['last']);mid=float(row['mid']);y=int(row['y']);age=(datetime.fromisoformat(row['scheduled_start_utc'])-datetime.fromisoformat(row['candle_end_utc'])).total_seconds()/3600
  if not all(math.isfinite(v) for v in [bid,ask,last,mid,age]) or not (0<bid<=ask<1 and 0<last<1 and 0<mid<1 and age>=0 and y in [0,1]):continue
  valid.append((row,age,100*(ask-bid),last-mid))
 except (KeyError,ValueError,TypeError):continue
train=[v for v in valid if v[0]['date_pt']<='2026-11-20'];test=[v for v in valid if '2026-11-21'<=v[0]['date_pt']<='2026-11-28']
assert len(train)==result['train_n'] and len(test)==result['test_n']==len(saved) and len({v[0]['game_id'] for v in test})==result['test_games']
assert len({v[0]['date_pt'] for v in train})==result['train_dates'] and len({v[0]['date_pt'] for v in test})==result['test_dates'] and sum(int(v[0]['y']) for v in test)==result['test_hits']
for a,b in zip(test,saved):
 row,age,width,_=a
 assert row['ticker']==b['ticker'] and row['game_id']==b['game_id'] and row['date_pt']==b['date'] and int(row['y'])==int(b['y'])
 for val,key in [(float(row['yes_ask']),'ask'),(float(row['last']),'last'),(float(row['mid']),'mid'),(age,'age'),(width,'width')]: assert abs(val-float(b[key]))<1e-12
for inter,key in [(False,'additive'),(True,'interaction')]:
 n=4 if inter else 3
 x=np.array([[1,a,w,a*w][:n] for _,a,w,_ in train]);z=np.array([d for _,_,_,d in train]);reg=np.eye(n);reg[0,0]=0
 # Solve an augmented least-squares problem independently of normal equations.
 beta=np.linalg.lstsq(np.vstack((x,reg)),np.r_[z,np.zeros(n)],rcond=None)[0]
 assert np.allclose(beta,result['coef_'+key],rtol=0,atol=1e-10)
 div=[]; probs=[]
 for row,age,width,d in test:
  pred=np.dot([1,age,width,age*width][:n],beta); div.append((pred-d)**2);probs.append(max(.001,min(.999,float(row['mid'])+pred)))
 assert abs(sum(div)/len(div)-result['divergence_mse_'+key])<1e-12
 for p,s in zip(probs,saved):assert abs(p-float(s['p_'+('add' if key=='additive' else key)]))<1e-10
for name,col in [('interaction','p_interaction'),('additive','p_add'),('mid','mid'),('ask','ask')]:
 p=[float(s[col]) for s in saved];y=[int(s['y']) for s in saved];brier=sum((a-b)**2 for a,b in zip(p,y))/len(p); ll=sum(-b*math.log(max(.001,min(.999,a)))-(1-b)*math.log1p(-max(.001,min(.999,a))) for a,b in zip(p,y))/len(p)
 assert abs(brier-result['scores'][name]['brier'])<1e-12 and abs(ll-result['scores'][name]['ll'])<1e-12
assert result['test_dates']<10 and result['bootstrap'] is None
print('PASS: source hash, split, joins, augmented least squares fits, saved probabilities, losses, dates and hit counts')
