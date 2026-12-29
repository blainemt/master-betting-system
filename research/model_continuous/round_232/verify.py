#!/usr/bin/env python3
import csv,gzip,json,math,re
from pathlib import Path
import pandas as pd
root=Path('/workspace/master-betting'); out=root/'research/model_continuous/round_232'; r=json.loads((out/'results.json').read_text()); assert r['n']==0 and r['rows']==[]
df=pd.read_pickle('/workspace/scratch/blindspots_2026-12-01/p4/exp66_D.pkl'); sub=df[df.ticker.str.startswith('KXNBAPTS-') & ~df.ticket.str.contains('nov29|live',case=False,regex=True) & ~df.live].copy();sub=sub[sub.ticker.str.extract(r'-(\d\d[A-Z]{3}\d\d)',expand=False).map(lambda x: bool(x) and '2026-10-21'<=pd.to_datetime(x,format='%y%b%d').date().isoformat()<'2026-11-29')];assert len(sub)==r['counts']['points_prelonglist']
named=[]
for row in sub.itertuples():
    path=root/row.ticket
    if not path.is_file():continue
    ls=json.loads(path.read_text());ls=ls if isinstance(ls,list) else ls.get('legs',[])
    for z in ls:
        if z.get('ticker')==row.ticker and str(z.get('side','')).lower()==row.side and str(z.get('player','')).lower() in ('marvin bagley iii','michael porter jr.','deandre ayton','demar derozan','nikola vucevic','keldon johnson','rj barrett','brandon miller','miles bridges','cj mccollum'):
            named.append((row.ticker,row.side,row.player if hasattr(row,'player') else z.get('player'),*[None if pd.isna(getattr(row,k)) else float(getattr(row,k)) for k in ('ask','price','asknow')]))
assert len(named)==1 and all(v is None for v in named[0][3:])
p=root/'research/model_continuous/round_158/corrected_rows.csv.gz'
with gzip.open(p,'rt',newline='') as f: rows=list(csv.DictReader(f))
def loss(p,y):
    p=min(.999,max(.001,float(p)));return -int(y)*math.log(p)-(1-int(y))*math.log1p(-p)
b=math.fsum((float(x['p_clock'])-int(x['y']))**2-(float(x['p_ignore'])-int(x['y']))**2 for x in rows)/len(rows)
l=math.fsum(loss(x['p_clock'],x['y'])-loss(x['p_ignore'],x['y']) for x in rows)/len(rows)
c=json.loads((out/'clock_check.json').read_text()); assert len(rows)==c['snapshots'] and len({x['gid'] for x in rows})==c['games'] and abs(b-c['brier_clock_minus_ignore'])<1e-12 and abs(l-c['logloss_clock_minus_ignore'])<1e-12
result={'source_points_rows':len(sub),'explicit_named_player_rows':len(named),'named_rows_with_saved_price':0,'named_rows':named,'clock_n':len(rows),'clock_games':len({x['gid'] for x in rows}),'clock_brier':b,'clock_logloss':l};(out/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
