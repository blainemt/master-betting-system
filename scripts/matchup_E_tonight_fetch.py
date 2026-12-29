"""One-shot unauthenticated final-only NBA/NHL October30 accounting cache."""
import json,time,urllib.request,hashlib
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'research/loop_runs/matchup_2026-10-30';RAW=ROOT/'data/raw/matchup_E'
def main():
    rows=json.loads((OUT/'E_OCT30_POSTED_INPUTS.json').read_text())['rows'];receipts=[];stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    def fetch(url,name):
        path=RAW/(name+'.json')
        if path.exists():return json.loads(path.read_text())
        try:
            req=urllib.request.Request(url,headers={'User-Agent':'public-fullgame-research/1.0'})
            with urllib.request.urlopen(req,timeout=40) as r:body=r.read()
            d=json.loads(body);path.write_bytes(body);receipts.append(dict(url=url,path=str(path.relative_to(ROOT)),downloaded=datetime.now(timezone.utc).isoformat(),sha256=hashlib.sha256(body).hexdigest()));return d
        except Exception as e:receipts.append(dict(url=url,error=str(e)));return {}
        finally:time.sleep(1.2)
    for eid in sorted(set(r['event_id'] for r in rows if r['league']=='nba')):
        done=RAW/f'nba_summary_{eid}.json'
        if done.exists():continue
        d=fetch(f'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={eid}',f'tonight_nba_{eid}_{stamp}')
        comp=d.get('header',{}).get('competitions',[{}])[0];completed=comp.get('status',{}).get('type',{}).get('completed',False)
        if completed:done.write_text(json.dumps(d))
        print('NBA',eid,'completed',completed,flush=True)
    score=fetch('https://api-web.nhle.com/v1/score/2026-10-30','tonight_nhl_score_'+stamp)
    for game in score.get('games',[]):
        gid=game['id']
        if game.get('gameState') not in ['OFF','FINAL']:print('NHL',gid,'unknown/live',flush=True);continue
        fetch(f'https://api-web.nhle.com/v1/gamecenter/{gid}/boxscore',f'nhl_box_{gid}')
        fetch(f'https://api-web.nhle.com/v1/gamecenter/{gid}/play-by-play',f'nhl_pbp_{gid}')
        print('NHL',gid,'final cached',flush=True)
    (OUT/f'E_TONIGHT_FETCH_{stamp}.json').write_text(json.dumps(receipts,indent=2));print('tonight fetch receipts',len(receipts),flush=True)
if __name__=='__main__':main()
