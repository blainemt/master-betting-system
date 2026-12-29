#!/usr/bin/env python3
import os
for v in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[v]='1'
from pathlib import Path
import json,hashlib,subprocess
import numpy as np,pandas as pd,requests
P=Path(__file__).resolve().parent
src=P.parent/'round_50'; manifest={r['season']:r['sha256'] for r in json.loads((src/'sources.json').read_text())}
rng=np.random.default_rng(13200); selected=[]
for season in ('2022-23','2023-24','2024-25','2025-26'):
 f=src/f'game_logs_{season}.parquet'; assert hashlib.sha256(f.read_bytes()).hexdigest()==manifest[season]
 d=pd.read_parquet(f,columns=['game_id','game_date','team','opponent','home','player_name','minutes'])
 d['game_id']=d.game_id.astype(str);d['game_date']=pd.to_datetime(d.game_date,errors='coerce')
 d=d[d.game_id.str.fullmatch(r'002\d{7}') & d.game_date.between(f'{season[:4]}-10-01',f'{int(season[:4])+1}-06-30')]
 games=[]
 for gid,g in d.groupby('game_id',sort=True):
  if g.game_date.nunique()!=1 or g.team.nunique()!=2 or set(g.home.unique())!={0,1}: continue
  away=g[g.home.eq(0)];home=g[g.home.eq(1)]
  if away.team.nunique()!=1 or home.team.nunique()!=1 or away.opponent.nunique()!=1 or home.opponent.nunique()!=1:continue
  a=away.team.iloc[0];h=home.team.iloc[0]
  if away.opponent.iloc[0]!=h or home.opponent.iloc[0]!=a:continue
  games.append((gid,g.game_date.iloc[0].strftime('%Y%m%d'),a,h))
 ix=rng.choice(len(games),5,replace=False)
 for i in ix:
  gid,date,a,h=games[i]; a={'SAN':'SAS','GS':'GSW','NO':'NOP','NY':'NYK','SA':'SAS','PHO':'PHX'}.get(a,a);h={'SAN':'SAS','GS':'GSW','NO':'NOP','NY':'NYK','SA':'SAS','PHO':'PHX'}.get(h,h)
  selected.append(dict(season=season,game_id=gid,date=date,away=a,home=h,url=f'https://statsdmz.nba.com/pdfs/{date}/{date}_{a}{h}.pdf'))
assert selected == json.loads((P/'selection.json').read_text())
print('selection and source hashes verified:', len(selected), 'games')
