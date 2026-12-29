#!/usr/bin/env python3
"""Save public GET evidence and read-only local participation snapshots."""
from pathlib import Path
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import sqlite3
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent/'context_20261103'

def fetch(item):
    name,url = item
    receipt = dict(url=url,method='GET',fetched_at=datetime.now(timezone.utc).isoformat())
    try:
        request = urllib.request.Request(url,headers={'User-Agent':'Nov3 local research; public GET'})
        with urllib.request.urlopen(request,timeout=25) as response:
            body=response.read()
            receipt['status']=response.status
        (OUT/name).write_bytes(body)
        receipt['sha256']=hashlib.sha256(body).hexdigest()
    except Exception as exc:
        receipt['error']=str(exc)
    return name,receipt

def main():
    OUT.mkdir(exist_ok=False)
    targets=[
        ('espn_nhl.json','https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/scoreboard?dates=20261103&limit=1000'),
        ('espn_cfb.json','https://site.api.espn.com/apis/site/v2/sports/football/college-football/scoreboard?dates=20261103&limit=1000&groups=80'),
        ('nhl_schedule.json','https://api-web.nhle.com/v1/schedule/2026-11-03'),
        ('rotowire_lineups.html','https://www.rotowire.com/hockey/nhl-lineups.php'),
    ]
    with ThreadPoolExecutor(max_workers=4) as pool:
        receipts=dict(pool.map(fetch,targets))
    (OUT/'receipts.json').write_text(json.dumps(receipts,indent=2)+'\n')
    c=sqlite3.connect(f'file:{ROOT}/data/snapshots.db?mode=ro',uri=True)
    c.row_factory=sqlite3.Row
    evidence={}
    for table in ('lineup_snapshot','goalie_snapshot','injury_snapshot'):
        evidence[table]=[dict(r) for r in c.execute(
            f"SELECT * FROM {table} WHERE league='nhl' AND fetched_at >= '2026-11-03T08:00:00' ORDER BY fetched_at,id")]
    c.close()
    (OUT/'local_participation.json').write_text(json.dumps(evidence,indent=2)+'\n')
    print(json.dumps(dict(public=receipts,local_counts={k:len(v) for k,v in evidence.items()}),indent=2))

if __name__=='__main__':
    main()
