"""Polite, persistent cache of ESPN public JSON responses only."""
import hashlib
import json
import time
import urllib.request
from pathlib import Path
from datetime import datetime
from .parsers import norm

CACHE=Path('data/outside_models/espn_cache')
LEAGUES={'nfl':('football','nfl'),'cfb':('football','college-football'),'nba':('basketball','nba')}

def fetch(url):
    if not url.startswith(('https://site.api.espn.com/','https://sports.core.api.espn.com/')):raise ValueError('ESPN URL required')
    CACHE.mkdir(parents=True,exist_ok=True);path=CACHE/(hashlib.sha256(url.encode()).hexdigest()+'.json')
    if path.exists():return json.loads(path.read_text())['response']
    time.sleep(.3)
    req=urllib.request.Request(url,headers={'User-Agent':'master-betting/1.0 (+personal research)'})
    with urllib.request.urlopen(req,timeout=20) as r:data=json.load(r)
    path.write_text(json.dumps({'url':url,'response':data},sort_keys=True));return data

def schedule(league,date=None,week=None):
    sport,lg=LEAGUES[league]
    query=f'week={week}&seasontype=2&dates=2026' if week is not None else f'dates={date.replace("-", "")}'
    if league=='cfb':query+='&groups=80&limit=300'
    data=fetch(f'https://site.api.espn.com/apis/site/v2/sports/{sport}/{lg}/scoreboard?{query}')
    out=[]
    for e in data.get('events',[]):
        c=e['competitions'][0];sides={v['homeAway']:v for v in c['competitors']}
        if set(sides)!={'home','away'}:continue
        row=dict(event_id=e['id'],start_utc=e['date'],completed=c.get('status',e.get('status',{})).get('type',{}).get('completed',False),week=e.get('week',{}).get('number',data.get('week',{}).get('number')))
        for side,v in sides.items():
            t=v['team'];row[side]=t.get('displayName','');row[side+'_aliases']={norm(t.get(k,'')) for k in ('displayName','shortDisplayName','abbreviation','name','location')}-{''};row[side+'_score']=float(v['score']) if row['completed'] and v.get('score') is not None else None
        out.append(row)
    return out

def matches(name,event,side):
    aliases=set(event.get(side+'_aliases',[]))|{norm(event.get(side,''))}
    # Explicit conventional aliases; never use substring matching across schools.
    alias={'la':'lar','wsh':'was','jac':'jax','oak':'lv','sd':'lac','stl':'lar','sanjosest':'sanjosestate','fiu':'floridainternational','umass':'massachusetts','uconn':'connecticut','pitt':'pittsburgh','olemiss':'mississippi','miamifl':'miami','usc':'usc','appstate':'appalachianstate','ulmonroe':'louisianamonroe'}
    n=norm(name);return n in aliases or alias.get(n,n) in {alias.get(a,a) for a in aliases}

def resolve(row,events):
    if row.get('event_id'):
        found=[e for e in events if e['event_id']==row['event_id']]
    elif row.get('opponents'):
        a,b=row['opponents'];found=[e for e in events if (matches(a,e,'away') and matches(b,e,'home')) or (matches(b,e,'away') and matches(a,e,'home'))]
    else:found=[e for e in events if matches(row['home'],e,'home') and matches(row['away'],e,'away')]
    return found[0] if len(found)==1 else None

def odds(league,event_id):
    sport,lg=LEAGUES[league];data=fetch(f'https://sports.core.api.espn.com/v2/sports/{sport}/leagues/{lg}/events/{event_id}/competitions/{event_id}/odds');out=[]
    for item in data.get('items',[]):
        provider=item.get('provider',{});row={'provider':provider,'home':{},'away':{}}
        for side in ('home','away'):
            for when in ('open','close'):
                v=item.get(side+'TeamOdds',{}).get(when,{})
                def val(key):
                    x=v.get(key,{}).get('american');
                    try:return float(x)
                    except (ValueError,TypeError):return None
                row[side][when]={'line':val('pointSpread'),'price':val('spread'),'moneyline':val('moneyLine')}
        out.append(row)
    return out
