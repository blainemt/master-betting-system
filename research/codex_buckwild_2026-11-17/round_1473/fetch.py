"""Fetch only the preregistered historical dates, never retain other seasons."""
import csv, requests
from pathlib import Path
D=Path(__file__).resolve().parent
url='https://raw.githubusercontent.com/piblop/nba-history-explorer/main/data/nba_games.csv'
r=requests.get(url,stream=True,timeout=60);r.raise_for_status()
reader=csv.DictReader(line.decode('utf8') for line in r.iter_lines() if line)
fields=['game_id','date','season','type','neutral','home','away','home_pts','away_pts']
with (D/'games_2008_2013.csv').open('x',newline='') as f:
 w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
 for row in reader:
  if '2008-10-28'<=row['date']<='2013-04-17' and row['type']=='Regular season':w.writerow({k:row[k] for k in fields})
