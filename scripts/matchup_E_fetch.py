"""Polite public NHL PBP supplement for completed cached October games."""
import json,time,urllib.request
from pathlib import Path
from datetime import datetime
ROOT=Path(__file__).resolve().parents[1];RAW=ROOT/'data/raw/matchup_E';OUT=ROOT/'research/loop_runs/matchup_2026-10-30'
def main():
    RAW.mkdir(parents=True,exist_ok=True);rows=[]
    for p in sorted((ROOT/'data/raw/nhl_box').glob('202602*.json')):
        b=json.loads(p.read_text());day=b.get('gameDate','')
        if not ('2026-10-01'<=day<='2026-10-30') or b.get('gameState') not in ['OFF','FINAL']:continue
        gid=b['id'];dest=RAW/f'nhl_pbp_{gid}.json';url=f'https://api-web.nhle.com/v1/gamecenter/{gid}/play-by-play'
        if dest.exists():continue
        try:
            req=urllib.request.Request(url,headers={'User-Agent':'public-sports-research/1.0'})
            with urllib.request.urlopen(req,timeout=30) as r:body=r.read()
            d=json.loads(body)
            if str(d.get('id'))!=str(gid) or d.get('gameState') not in ['OFF','FINAL']:raise ValueError('identity/completion')
            dest.write_bytes(body);rows.append(dict(url=url,path=str(dest.relative_to(ROOT)),downloaded=datetime.now().astimezone().isoformat(),bytes=len(body)))
            print('cached',gid,flush=True)
        except Exception as e:rows.append(dict(url=url,error=str(e)));print('blocked',gid,str(e),flush=True)
        time.sleep(1.2)
    (OUT/'E_NHL_FETCH_RECEIPTS.json').write_text(json.dumps(rows,indent=2));print('NHL supplement',len(rows),flush=True)
if __name__=='__main__':main()
