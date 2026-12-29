#!/usr/bin/env python3
import csv,gzip,hashlib,json,math
from pathlib import Path
D=Path(__file__).resolve().parent;R=D.parents[2];p=R/'research/model_continuous/round_158/corrected_rows.csv.gz';saved=json.loads((p.parent/'corrected_results.json').read_text()); games=set();n=0;hits=0;db=0.;dl=0.
with gzip.open(p,'rt',newline='') as f:
 for row in csv.DictReader(f):
  y=int(row['y']);a=float(row['p_clock']);b=float(row['p_ignore']);games.add(row['gid']);n+=1;hits+=y;db+=(a-y)**2-(b-y)**2
  a=min(.999,max(.001,a));b=min(.999,max(.001,b));dl+=-y*math.log(a)-(1-y)*math.log1p(-a)+y*math.log(b)+(1-y)*math.log1p(-b)
db/=n;dl/=n;o=saved['overall'];assert n==o['n'] and len(games)==o['games'] and hits==o['hits'] and abs(db-o['brier_clock_minus_ignore'])<1e-10 and abs(dl-o['ll_clock_minus_ignore'])<1e-10
assert saved['n_ask']==0
out={'source_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'snapshots':n,'games':len(games),'hits_repeated_snapshots':hits,'n_ask':0,'brier_clock_minus_ignore':db,'ll_clock_minus_ignore':dl,'notice':'Verification of already scored, exposed, unpriced data; not new held-out or authenticated live observations.'};(D/'live_clock_verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
