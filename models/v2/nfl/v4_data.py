"""Free-source write-once cache and additive fresh NFL observations."""
import json,urllib.request,hashlib
from pathlib import Path
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
import pandas as pd
import core
CACHE=core.ROOT/'data/raw/nfl_v4'

def cached_get(name,url):
 """Never redownload a cached success OR failure. New runs get new issuance keys."""
 CACHE.mkdir(parents=True,exist_ok=True);p=CACHE/name;receipt=CACHE/(name+'.receipt.json')
 if p.exists():return p
 if receipt.exists():return None
 meta={'url':url,'fetched_at':datetime.now(timezone.utc).isoformat()}
 try:
  with urllib.request.urlopen(url,timeout=40) as response:body=response.read();meta['status']=response.status
  with p.open('xb') as f:f.write(body)
  meta.update(bytes=len(body),sha256=hashlib.sha256(body).hexdigest())
 except Exception as e:meta['error']=str(e)
 with receipt.open('x') as f:json.dump(meta,f,indent=2)
 return p if p.exists() else None

def load_current():
 d,g=core.load();p=CACHE/'stats_player_week_2026.csv'
 if not p.exists():return d,g
 fresh=pd.read_csv(p,low_memory=False);fresh=fresh[fresh.position.isin(['WR','TE','QB','RB']) & fresh.player_id.notna()].copy()
 fresh['date']=fresh.game_id.map(g.gameday)
 today=datetime.now(ZoneInfo('America/Los_Angeles')).date().isoformat()
 fresh=fresh[fresh.date.notna() & fresh.date.lt(today)]
 fresh['namekey']=fresh.player_display_name.map(core.norm_name)
 snaps=CACHE/'snap_counts_2026.csv'
 if snaps.exists():
  s=pd.read_csv(snaps);s['namekey']=s.player.map(core.norm_name);s=s.groupby(['game_id','team','namekey'],as_index=False).offense_pct.max().rename(columns={'offense_pct':'snap'})
  fresh=fresh.merge(s,on=['game_id','team','namekey'],how='left')
 for c in core.STATS:fresh[c]=pd.to_numeric(fresh[c],errors='coerce').fillna(0) if c in fresh else 0.
 # Old observations are preserved for exact operational parity. Only append new dates.
 fresh=fresh[fresh.date.gt(d.date.max())]
 d=pd.concat([d,fresh],ignore_index=True).sort_values(['date','game_id','player_id'])
 return d,g


def write_forecast(result,root=None):
 """Exclusive creation at both preferred paths; no existing forecast is rewritten."""
 root=Path(root) if root else core.ROOT/'data/predictions'
 base=root/f"nfl_{result['date']}.json"
 choices=[base,base.with_name(base.stem+'_v4.json')]
 choices.append(base.with_name(base.stem+'_v4_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')+'.json'))
 for p in choices:
  try:
   with p.open('x') as stream:json.dump(result,stream,indent=2,allow_nan=False)
   return p
  except FileExistsError:continue
 raise FileExistsError('No unused NFL forecast output path')
