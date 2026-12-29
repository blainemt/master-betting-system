"""Download and retain only preregistered pre-2023-24 public source rows."""
import csv, io, requests
from pathlib import Path
D=Path(__file__).resolve().parent
url='https://raw.githubusercontent.com/piblop/nba-history-explorer/main/data/nba_games.csv'
r=requests.get(url,stream=True,timeout=30); r.raise_for_status()
lines=(line.decode('utf8') for line in r.iter_lines() if line)
reader=csv.DictReader(lines); fields=['game_id','date','season','type','neutral','home','away','home_pts','away_pts']
out=D/'historical_2013_2018.csv'
with out.open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=fields); w.writeheader()
 for row in reader:
  if '2013-10-29'<=row['date']<='2018-04-11' and row['type']=='Regular season': w.writerow({k:row[k] for k in fields})
print('saved',out)
