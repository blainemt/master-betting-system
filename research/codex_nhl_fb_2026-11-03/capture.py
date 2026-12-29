"""Bounded unauthenticated public GETs; all receipts stay in this directory."""
import argparse
from datetime import date,datetime,timedelta,timezone
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from urllib.parse import urlencode
from common import HERE,dump
from feeds.football_boards import Cache
from feeds.dabble_board import API,parse_fixtures
from dabble_td import parse_anytime


def capture(day,days=4):
    cache=Cache(root=HERE/'sources',capture=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S'))
    from recent_cfb import refresh
    recent_count=refresh(day,cache)
    events=[];errors=[]
    sports={'nhl':'hockey/nhl','nfl':'football/nfl','cfb':'football/college-football'}
    for offset in range(days):
        when=(date.fromisoformat(day)+timedelta(days=offset)).isoformat()
        for sport,slug in sports.items():
            params={'dates':when.replace('-',''),'limit':1000}
            if sport=='cfb':params['groups']=80
            url='https://site.api.espn.com/apis/site/v2/sports/'+slug+'/scoreboard?'+urlencode(params)
            result=cache.get(url)
            if result.get('error'):errors.append(dict(url=url,error=result['error']))
            for e in result['data'].get('events',[]):
                comp=e['competitions'][0];ts={t['homeAway']:t['team'] for t in comp['competitors']}
                row=dict(sport=sport,event_id=str(e['id']),start_utc=comp['date'],date=when,
                         season=int(e.get('season',{}).get('year',when[:4]))-(sport=='nhl'),
                         neutral=comp.get('neutralSite',False),captured_at=result.get('fetched_at'),
                         completed=comp.get('status',e.get('status',{})).get('type',{}).get('completed',False),
                         status=comp.get('status',e.get('status',{})).get('type',{}).get('name'))
                # ESPN hockey season.year denotes the ending year. Football's
                # season.year is its actual season, including January playoffs.
                for side in ['home','away']:
                    t=ts[side];row[side]=t['id'] if sport=='cfb' else t['abbreviation']
                    for key in ['displayName','shortDisplayName','abbreviation','name','location']:
                        row[side+'_'+key]=t.get(key)
                events.append(row)
    board=[]
    result=cache.get(API+'/competitions/active')
    if result.get('error'):errors.append(dict(url=result['url'],error=result['error']))
    for comp in result['data'].get('data',{}).get('activeCompetitions',[]):
        code=str(comp.get('code','')).upper();name=str(comp.get('name','')).upper()
        sport='nhl' if code in ['NHL','US NHL'] else 'nfl' if code=='NFL' else None
        if not sport:continue
        r=cache.get(f"{API}/frontend-api/competitions/{comp['id']}/sport-fixtures")
        if r.get('error'):errors.append(dict(url=r['url'],error=r['error']))
        board.extend(dict(b,captured_at=r.get('fetched_at')) for b in parse_fixtures(sport,r['data']))
        if sport=='nfl':board.extend(dict(b,captured_at=r.get('fetched_at')) for b in parse_anytime(r['data']))
    catalog=cache.get('https://api.elections.kalshi.com/trade-api/v2/series?category=Sports')
    prefixes=('KXNHL','KXNFL','KXNCAAF','KXCFB')
    suffixes={'GAME','SPREAD','TOTAL','TEAMTOTAL','TEAMTOTALS','1HSPREAD','1HTOTAL','H1SPREAD','H1TOTAL','1HGAME'}
    series={s['ticker'] for s in catalog['data'].get('series',[]) if any(s.get('ticker','').startswith(p) and s['ticker'][len(p):] in suffixes for p in prefixes)}
    series.update(['KXNHLGAME','KXNHLSPREAD','KXNHLTOTAL','KXNFLGAME','KXNFLSPREAD','KXNFLTOTAL','KXNCAAFGAME','KXNCAAFSPREAD','KXNCAAFTOTAL'])
    markets=[]
    for series_id in sorted(series):
        cursor=''
        for page in range(6):
            params=dict(series_ticker=series_id,status='open',with_nested_markets='true',limit=200)
            if cursor:params['cursor']=cursor
            r=cache.get('https://api.elections.kalshi.com/trade-api/v2/events?'+urlencode(params))
            if r.get('error'):errors.append(dict(url=r['url'],error=r['error']));break
            for event in r['data'].get('events',[]):
                for m in event.get('markets',[]):
                    markets.append(dict(m,series=series_id,event_title=event.get('title'),captured_at=r.get('fetched_at')))
            cursor=r['data'].get('cursor')
            if not cursor:break
        if cursor:errors.append(dict(series=series_id,error='bounded pagination incomplete'))
    value=dict(captured_at=datetime.now(timezone.utc).isoformat(),requested_date=day,days=days,
               events=list({(e['sport'],e['event_id']):e for e in events}.values()),
               dabble=board,kalshi=markets,errors=errors,receipts=cache.receipts,
               discovered_game_series=sorted(series))
    value['local_recent_cfb_summaries']=recent_count
    dump(HERE/'current_sources.json',value)
    print(json.dumps(dict(events=len(value['events']),dabble=len(board),kalshi=len(markets),errors=errors)),flush=True)
    return value


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--date',default=datetime.now(timezone.utc).date().isoformat())
    p.add_argument('--days',type=int,default=4);a=p.parse_args()
    if not 1<=a.days<=8:p.error('--days must be 1..8')
    capture(a.date,a.days)
