"""Read-only live sources. Retain small evidence, never bulk market captures."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
import json
import sys
import urllib.request

sys.dont_write_bytecode = True
ROOT = Path('/workspace/master-betting')
BASE = ROOT/'research/codex_nov5_best_mix'
DEST = ROOT/'research/live_snipe/nov5/best_mix'
SPORT_PATH = {'nba':'basketball/nba','nfl':'football/nfl','nhl':'hockey/nhl'}
PROP = {'KXNBAPTS':'player_points','KXNBAREB':'player_rebounds',
        'KXNBAAST':'player_assists','KXNBA3PT':'player_threes','KXNBAPRA':'player_points_rebounds_assists',
        'KXNFLPASSYDS':'player_pass_yds','KXNFLRSHYDS':'player_rush_yds',
        'KXNFLRECYDS':'player_reception_yds','KXNFLREC':'player_receptions',
        'KXNHLPTS':'player_points','KXNHLSOG':'player_shots_on_goal','KXNHLSHOTS':'player_shots_on_goal'}
GAME = {f'KX{s.upper()}{suf}':kind for s in SPORT_PATH for suf,kind in
        [('GAME','ML'),('SPREAD','SPREAD'),('TOTAL','TOTAL'),('TEAMTOTAL','TEAM_TOTAL')]}
GAME.update({f'{prefix}{suf}':kind for prefix in ('KXNCAAMB','KXNCAAF')
             for suf,kind in [('GAME','ML'),('SPREAD','SPREAD'),('TOTAL','TOTAL'),('TEAMTOTAL','TEAM_TOTAL')]})

def save(path, obj):
    path.write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n')

def stamp(): return datetime.now(timezone.utc).isoformat()

class Sources:
    def __init__(self):
        self.receipts=[]
        self.auth={}
        exec(Path('/tmp/kq.py').read_text().split('import sys')[0],self.auth)

    def public(self,url):
        at=stamp()
        with urllib.request.urlopen(url,timeout=35) as f: d=json.load(f)
        self.receipts.append(dict(method='GET',url=url,status=200,captured_at=at))
        return d,at

    def get(self,path):
        assert path.startswith(('/trade-api/v2/markets','/trade-api/v2/multivariate_event_collections/KXMVECROSSCATEGORY-R'))
        at=stamp();status,payload=self.auth['req']('GET',path)
        # Bound receipt size: request inventory is by event, no ticker list dumps.
        self.receipts.append(dict(method='GET',path=path.split('?')[0],status=status,captured_at=at))
        if status!=200: raise RuntimeError(('GET failed',status,path[:150]))
        return payload,at

    def public_evidence(self):
        jobs=[]
        for sport,path in SPORT_PATH.items():
            for day in (['20261105','20261108','20261109'] if sport=='nfl' else ['20261105']):
                jobs.append((sport,day,f'https://site.api.espn.com/apis/site/v2/sports/{path}/scoreboard?dates={day}&limit=1000'))
            jobs.append((sport,'injuries',f'https://site.api.espn.com/apis/site/v2/sports/{path}/injuries?limit=1000'))
        def pull(job):
            sport,kind,url=job;d,at=self.public(url)
            if kind=='injuries':
                d=dict(timestamp=d.get('timestamp'),injuries=[dict(team=t.get('displayName'),injuries=[
                    {k:i.get(k) for k in ('status','date','shortComment','longComment','athlete')}
                    for i in t.get('injuries',[])]) for t in d.get('injuries',[])])
                for t in d['injuries']:
                    for i in t['injuries']:
                        i['athlete']={k:i['athlete'].get(k) for k in ('id','displayName')}
            else:
                d=dict(events=[dict(id=e['id'],date=e['date'],shortName=e.get('shortName'),status=e['status'],
                    competitions=[dict(id=c['id'],date=c.get('date'),neutralSite=c.get('neutralSite'),
                        competitors=[dict(homeAway=t['homeAway'],team={k:t['team'].get(k) for k in
                            ('id','abbreviation','displayName')}) for t in c['competitors']],odds=c.get('odds',[]))
                        for c in e['competitions']]) for e in d.get('events',[])])
            return sport,kind,dict(url=url,captured_at=at,payload=d)
        with ThreadPoolExecutor(max_workers=5) as pool: data=list(pool.map(pull,jobs))
        out={s:{k:v for ss,k,v in data if ss==s} for s in SPORT_PATH}
        teams={(s,t['team']['id']) for s in ('nba','nfl') for k,w in out[s].items() if k!='injuries'
               for e in w['payload']['events'] for t in e['competitions'][0]['competitors']}
        def depth(job):
            s,tid=job;url=f'https://site.api.espn.com/apis/site/v2/sports/{SPORT_PATH[s]}/teams/{tid}/depthcharts'
            try:
                d,at=self.public(url);roles=[]
                for chart in d.get('depthchart',[]):
                    for pos,p in chart.get('positions',{}).items():
                        for rank,a in enumerate(p.get('athletes',[])[:3]):
                            roles.append(dict(name=a['displayName'],athlete_id=a['id'],position=pos,rank=rank+1))
                return s,dict(team=d.get('team',{}).get('abbreviation'),url=url,captured_at=at,
                              source_timestamp=d.get('timestamp'),roles=roles)
            except Exception as ex:return s,dict(team_id=tid,url=url,error=str(ex))
        with ThreadPoolExecutor(max_workers=5) as pool:
            depths=list(pool.map(depth,sorted(teams)))
        out['depths']={s:[d for ss,d in depths if ss==s] for s in ('nba','nfl')}
        save(BASE/'public_evidence.json',out)
        print('Fresh schedules, injuries and depth roles captured',flush=True)
        return out

    def markets(self):
        wrapper,at=self.get('/trade-api/v2/multivariate_event_collections/KXMVECROSSCATEGORY-R')
        c=wrapper.get('multivariate_contract',wrapper)
        supported=set(PROP)|set(GAME)
        events=[];inventory=[]
        for e in c['associated_events']:
            ticker=e['ticker'];series=ticker.split('-')[0]
            days=['26NOV05','26NOV08','26NOV09'] if series.startswith('KXNFL') else ['26NOV05']
            if not any(d in ticker for d in days):continue
            if series in supported:events.append(e)
            elif series.startswith(('KXNBA','KXNHL','KXNFL','KXNCAA')):
                inventory.append(dict(event=ticker,reason='no_supported_exact_date_model_in_this_comparison'))
        save(BASE/'collection_inventory.json',dict(captured_at=at,size_max=c.get('size_max'),
             evaluated_events=len(events),other_event_counts={s:sum(r['event'].split('-')[0]==s for r in inventory)
                 for s in sorted({r['event'].split('-')[0] for r in inventory})}))
        fields=('ticker','event_ticker','title','subtitle','yes_sub_title','floor_strike','cap_strike',
                'strike_type','status','yes_ask_dollars','yes_bid_dollars','yes_ask_size_fp','rules_primary')
        def pull(e):
            result=[];cursor=''
            while True:
                q=dict(event_ticker=e['ticker'],limit=1000)
                if cursor:q['cursor']=cursor
                d,at=self.get('/trade-api/v2/markets?'+urlencode(q))
                for m in d.get('markets',[]):
                    result.append(dict({k:m.get(k) for k in fields},captured_at=at,event_size_max=e.get('size_max')))
                cursor=d.get('cursor')
                if not cursor:break
            return result
        with ThreadPoolExecutor(max_workers=5) as pool:
            result=[m for rows in pool.map(pull,events) for m in rows]
        print('Live supported markets in memory:',len(result),'events:',len(events),flush=True)
        return result
