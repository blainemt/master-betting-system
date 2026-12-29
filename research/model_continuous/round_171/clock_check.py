import csv,gzip,hashlib,json,math
from pathlib import Path
r=Path('/workspace/master-betting/research/model_continuous'); src=r/'round_125/live_clock_rows.csv.gz'; sums={'clock_brier':0.,'ignore_brier':0.,'clock_ll':0.,'ignore_ll':0.}; games=set();dates=set();n=0;hits=0
with gzip.open(src,'rt',newline='') as f:
 for row in csv.DictReader(f):
  y=int(row['y']);p=float(row['p_clock']);q=float(row['p_ignore']);pc=max(.001,min(.999,p));qc=max(.001,min(.999,q));sums['clock_brier']+=(p-y)**2;sums['ignore_brier']+=(q-y)**2;sums['clock_ll']+=-y*math.log(pc)-(1-y)*math.log1p(-pc);sums['ignore_ll']+=-y*math.log(qc)-(1-y)*math.log1p(-qc);n+=1;hits+=y;games.add(row['gid']);dates.add(row['date'])
out={'source':'research/model_continuous/round_125/live_clock_rows.csv.gz','sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'snapshots':n,'games':len(games),'dates':len(dates),'hits':hits,'n_live_asks':0,'brier_clock_minus_ignore':(sums['clock_brier']-sums['ignore_brier'])/n,'ll_clock_minus_ignore':(sums['clock_ll']-sums['ignore_ll'])/n,'interpretation':'recalculation of previously scored exposed unpriced historical snapshots; not new comparisons'}
old=json.loads((r/'round_125/live_clock_results.json').read_text())['overall'];assert n==old['n'] and len(games)==old['games'] and hits==old['hits'];assert abs(out['brier_clock_minus_ignore']-old['brier_clock_minus_ignore'])<1e-11 and abs(out['ll_clock_minus_ignore']-old['ll_clock_minus_ignore'])<1e-11
(r/'round_171/clock_check.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
