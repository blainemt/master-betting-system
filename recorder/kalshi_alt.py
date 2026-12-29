"""Public Kalshi ladders. No execution or paid feeds. YES counting strike N+ maps to line N-.5."""
import json
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from urllib.parse import urlencode
from urllib.error import HTTPError
from models.harness import norm_name
from .schedule import utc

BASE='https://api.elections.kalshi.com/trade-api/v2'
SERIES={
 'nba': {
     'KXNBAPTS':'player_points','KXNBAREB':'player_rebounds','KXNBAAST':'player_assists',
     'KXNBA3PT':'player_threes','KXNBAPRA':'player_points_rebounds_assists','KXNBAPA':'player_points_assists',
     'KXNBAPTSPROT':'player_points_protected','KXNBAREBPROT':'player_rebounds_protected',
     'KXNBAASTPROT':'player_assists_protected','KXNBA3PTPROT':'player_threes_protected',
     'KXNBAPRAPROT':'player_points_rebounds_assists_protected',
     'KXNBASPREAD':'SPREAD','KXNBATOTAL':'TOTAL',
 },
 'nhl': {'KXNHLPTS':'player_points','KXNHLGOAL':'player_goals','KXNHLSOG':'player_shots_on_goal','KXNHLSAVES':'player_saves','KXNHLSPREAD':'SPREAD','KXNHLTOTAL':'TOTAL'},
 'nfl': {'KXNFLPASSYDS':'player_pass_yds','KXNFLRECYDS':'player_reception_yds','KXNFLRSHYDS':'player_rush_yds','KXNFLREC':'player_receptions','KXNFLSPREAD':'SPREAD','KXNFLTOTAL':'TOTAL'}}

def number(m,key):
    value=m.get(key+'_dollars')
    if value is not None:return float(value)
    value=m.get(key)
    return float(value)/100 if value is not None else None

def size(m,key):
    value=m.get(key+'_fp',m.get(key))
    return float(value) if value is not None else None

def parse_market(m,series):
    market=next((v[series] for v in SERIES.values() if series in v),'COMBO')
    sub=m.get('yes_sub_title') or m.get('title','')
    player='';line=None;threshold=None;team=''
    if market.startswith('player_'):
        match=re.match(r'(.+?):\s*(\d+(?:\.\d+)?)\+',sub)
        if match:player=match[1].strip();threshold=float(match[2]);line=threshold-.5
        # Never infer >= semantics from floor_strike alone.
        if threshold is None:return None
    elif market=='TOTAL':
        match=re.search(r'[Oo]ver\s+(\d+(?:\.\d+)?)',sub)
        if match:line=float(match[1])
    elif market=='SPREAD':
        match=re.search(r'(.+?) wins by over (\d+(?:\.\d+)?)',sub)
        if match:team=match[1];line=-float(match[2])
    if market in ('TOTAL','SPREAD') and line is None:return None
    return dict(series=series,ticker=m['ticker'],kalshi_event=m.get('event_ticker',''),market=('PROP:'+market if player else market),player=player,player_norm=norm_name(player),line=line,threshold=threshold,team=team,floor_strike=m.get('floor_strike'),last_price=number(m,'last_price'),**{key:number(m,key) for key in ('yes_bid','yes_ask','no_bid','no_ask')},**{key:size(m,key) for key in ('yes_bid_size','yes_ask_size','no_bid_size','no_ask_size')},raw_json=json.dumps(m,sort_keys=True))

def match_event(ke,events):
    from app import team_match
    title=ke.get('title','').split(':')[0]
    parts=re.split(r' vs\.? | at ',title)
    token=ke.get('event_ticker','').split('-')
    if len(parts)!=2 or len(token)<2:return None
    matches=[e for e in events if utc(e['start_utc']).astimezone(ZoneInfo('America/New_York')).strftime('%y%b%d').upper()==token[1][:7] and all(any(team_match(p.strip(),e[s],e.get(s+'_abbr')) for s in ('home','away')) for p in parts)]
    return matches[0] if len(matches)==1 else None

def discover(src):
    cached=src.c.execute("SELECT body FROM kalshi_alt_cache WHERE key='sports_series'").fetchone()
    if cached:return json.loads(cached[0])
    data=src.get('Kalshi ladders','',BASE+'/series?category=Sports')
    series=data.get('series',[])
    src.c.execute('INSERT OR IGNORE INTO kalshi_alt_cache VALUES(?,?,?)',('sports_series',json.dumps(series),src.stamp));src.c.commit()
    return series

def capture(src,lg,events,force=False, *, only_series=None, min_interval=300):
    """Shared durable throttle (default 5m); bounded callers may select a series
    and shorter interval. Failures reserve the interval too; force never bypasses it.
    """
    from .kalshi_offer_inventory import OfferInventory, now as inventory_now
    catalog=discover(src) if only_series is None else []
    combos={s['ticker']:'COMBO' for s in catalog if s.get('ticker','').startswith(('KXMVE','KXNFLCOMBO'))}
    series=dict(SERIES.get(lg,{}))
    if lg=='nfl':series.update(combos);series.setdefault('KXNFLCOMBO','COMBO')
    if only_series is not None:
        series={k:v for k,v in series.items() if k in only_series}
    counts={}
    for ticker in series:
        previous=src.c.execute('SELECT fetched_at FROM kalshi_alt_series_run WHERE series=?',(ticker,)).fetchone()
        if previous and src.now-utc(previous[0])<timedelta(seconds=min_interval):continue
        # Reserve even failed attempts, preventing storms on optional/absent series.
        src.c.execute('INSERT OR REPLACE INTO kalshi_alt_series_run VALUES(?,?)',(ticker,src.now.isoformat()));src.c.commit()
        cursor='';n=0
        inventory=OfferInventory(src,lg,ticker,series[ticker])
        try:
            while True:
                params=dict(series_ticker=ticker,status='open',with_nested_markets='true',limit=200)
                if cursor:params['cursor']=cursor
                url=BASE+'/events?'+urlencode(params)
                requested_at=inventory_now()
                data=src.get('Kalshi ladders',lg,url)
                inventory.page(data,url,cursor,requested_at,lambda ke:match_event(ke,events))
                for ke in data.get('events',[]):
                    event=match_event(ke,events)
                    if getattr(src,'today_only',False) and event is None:continue
                    for m in ke.get('markets',[]):
                        if m.get('status') not in ('open','active'):continue
                        row=parse_market(m,ticker)
                        if row is None:continue
                        row.pop('team')
                        row.update(event_id=event['event_id'] if event else '',start_utc=event['start_utc'] if event else None)
                        if row['player']:
                            # Preserve display spelling from our latest quotes, using the shared normalizer.
                            row['player']=getattr(src,'player_names',{}).get(row['player_norm'],row['player'])
                        n+=src.add('kalshi_ladder_snapshot','Kalshi ladders',lg,**row)
                src.c.commit()  # no SQLite writer held during the next HTTP request
                cursor=data.get('cursor')
                if not cursor:break
            counts[ticker]=n
        except HTTPError as ex:
            inventory.finish(error=ex)
            if ex.code not in (400,404):raise
            counts[ticker]='unavailable HTTP '+str(ex.code)
        except Exception as ex:
            inventory.finish(error=ex)
            raise
        else:
            inventory.finish()
    return counts
