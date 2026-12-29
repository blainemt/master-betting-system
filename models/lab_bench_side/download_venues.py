"""Bounded, sequential ESPN venue metadata download; only authorized output paths."""
from pathlib import Path
import requests,time,json
ROOT=(Path(__file__).resolve().parents[2]/'data/raw/bench_side'); ROOT.mkdir(parents=True,exist_ok=True)
for year in (2022,2023):
 for month in [f'{year}{m:02d}' for m in (10,11,12)]+[f'{year+1}{m:02d}' for m in (1,2,3,4)]:
  p=ROOT/f'espn_{month}.json'
  if p.exists():continue
  url=f'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={month}&limit=1000'
  r=requests.get(url,timeout=40);r.raise_for_status();j=r.json()
  p.write_text(json.dumps(j));print(month,len(j.get('events',[])),flush=True);time.sleep(1)
