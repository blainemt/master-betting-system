#!/usr/bin/env python3
"""Append-only public GET cache and resumable college source inventory.

Run from repo root; no credentials. Never overwrites or re-downloads a cached URL.
The two Kalshi tiers must both be enumerated. Output is observational, not a bet.
"""
import argparse, concurrent.futures, datetime as dt, gzip, hashlib, json, os, time, threading
from pathlib import Path
from urllib.parse import urlencode
import requests

ROOT=Path(__file__).resolve().parents[2]
RAW=ROOT/'data/raw/college_pregame'
OUT=Path(__file__).resolve().parent
K='https://api.elections.kalshi.com/trade-api/v2'
_local=threading.local()
S=['KXNCAAFGAME','KXNCAAFSPREAD','KXNCAAFTOTAL','KXNCAAMBGAME','KXNCAAMBSPREAD','KXNCAAMBTOTAL']

def get(url, params=None):
    if params: url += '?'+urlencode(sorted(params.items()))
    key=hashlib.sha256(url.encode()).hexdigest(); receipt=RAW/'urls'/f'{key}.json'
    if receipt.exists():
        meta=json.loads(receipt.read_text()); raw=gzip.decompress((RAW/'objects'/f"{meta['sha256']}.gz").read_bytes())
        if hashlib.sha256(raw).hexdigest()!=meta['sha256']: raise ValueError('cache checksum mismatch')
        return json.loads(raw)
    for attempt in range(5):
        try:
            if not hasattr(_local,'session'):_local.session=requests.Session()
            r=_local.session.get(url,timeout=45,headers={'User-Agent':'CollegeResearch/1.0 public research'}); r.raise_for_status(); obj=r.json(); break
        except (requests.RequestException,ValueError):
            if attempt==4: raise
            time.sleep(min(2**attempt,12))
    raw=r.content; digest=hashlib.sha256(raw).hexdigest(); (RAW/'objects').mkdir(parents=True,exist_ok=True);(RAW/'urls').mkdir(parents=True,exist_ok=True)
    p=RAW/'objects'/f'{digest}.gz'
    if not p.exists():
        tmp=p.with_name(p.name+f'.{os.getpid()}.{threading.get_ident()}.tmp'); tmp.write_bytes(gzip.compress(raw,mtime=0)); os.replace(tmp,p)
    meta={'url':url,'sha256':digest,'bytes':len(raw),'fetched_at':dt.datetime.now(dt.timezone.utc).isoformat(),'status':r.status_code}
    tmp=receipt.with_suffix('.tmp');tmp.write_text(json.dumps(meta)+'\n');os.replace(tmp,receipt)
    time.sleep(.4)
    return obj

def markets(item):
    series,tier=item; cursor=''; pages=0; rows=[]
    try:
        while True:
            params={'series_ticker':series,'limit':1000}
            if tier=='live':params['status']='settled'
            if cursor:params['cursor']=cursor
            d=get(K+('/markets' if tier=='live' else '/historical/markets'),params)
            rows.extend(d.get('markets',[])); pages+=1
            cursor=d.get('cursor') or ''
            if not cursor:break
            if pages%20==0: print(series,tier,'pages',pages,'markets',len(rows),flush=True)
        result={'series':series,'tier':tier,'pages':pages,'markets':len(rows),'complete':True,'error':None}
    except Exception as e:result={'series':series,'tier':tier,'pages':pages,'markets':len(rows),'complete':False,'error':str(e)}
    path=OUT/f'markets_{series}_{tier}.jsonl'
    with path.open('w') as f:
        for x in rows:f.write(json.dumps(x,separators=(',',':'))+'\n')
    print(json.dumps(result),flush=True)
    return result

def scoreboard(item):
    sport,day=item
    league='football/college-football' if sport=='cfb' else 'basketball/mens-college-basketball'
    url=f'https://site.api.espn.com/apis/site/v2/sports/{league}/scoreboard'
    try:
        x=get(url,{'dates':day.strftime('%Y%m%d'),'groups':50 if sport=='cbb' else 80,'limit':1000})
        events=x.get('events',[])
        p=OUT/f'scoreboard_{sport}_{day:%Y%m%d}.json';p.write_text(json.dumps({'events':events},separators=(',',':'))+'\n')
        return {'sport':sport,'date':day.isoformat(),'events':len(events),'error':None}
    except Exception as e:return {'sport':sport,'date':day.isoformat(),'events':0,'error':str(e)}

def cfb_all(item):
    day,group=item
    try:
        x=get('https://site.api.espn.com/apis/site/v2/sports/football/college-football/scoreboard',{'dates':day.strftime('%Y%m%d'),'groups':group,'limit':100})
        es=x.get('events',[]);path=OUT/f'scoreboard_cfb_{day:%Y%m%d}_{group}.json';path.write_text(json.dumps({'events':es},separators=(',',':'))+'\n')
        return {'date':day.isoformat(),'group':group,'events':len(es),'at_limit':len(es)>=100,'error':None}
    except Exception as e:return {'date':day.isoformat(),'group':group,'events':0,'error':str(e)}

def historical_cfb(item):
    start,group=item; end=start+dt.timedelta(days=6)
    try:
        x=get('https://site.api.espn.com/apis/site/v2/sports/football/college-football/scoreboard',{'dates':f'{start:%Y%m%d}-{end:%Y%m%d}','groups':group,'limit':1000})
        events=x.get('events',[]); path=OUT/f'cfb_board_{start:%Y%m%d}_{group}.json'
        path.write_text(json.dumps({'events':events},separators=(',',':'))+'\n')
        return {'date':start.isoformat(),'group':group,'events':len(events),'error':None}
    except Exception as e:return {'date':start.isoformat(),'group':group,'events':0,'error':str(e)}

def summary(event):
    try:
        x=get('https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/summary',{'event':event})
        path=OUT/'summaries'/f'{event}.json';path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(x,separators=(',',':'))+'\n')
        return {'event':event,'error':None}
    except Exception as e:return {'event':event,'error':str(e)}

def main():
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['markets','scoreboards','cfb_history','summaries','cfb_all']);p.add_argument('--sport',choices=['cbb','cfb','both'],default='both');p.add_argument('--from-date',default='2026-11-05');p.add_argument('--through',default='2026-11-27');a=p.parse_args()
    if a.mode=='markets':items=[(s,t) for s in S for t in ['live','historical']];fn=markets
    elif a.mode=='scoreboards':
        start=dt.date.fromisoformat(a.from_date);end=dt.date.fromisoformat(a.through);days=[start+dt.timedelta(days=i) for i in range((end-start).days+1)];items=[(s,d) for s in (['cfb','cbb'] if a.sport=='both' else [a.sport]) for d in days];fn=scoreboard
    elif a.mode=='cfb_all':
        start=dt.date.fromisoformat(a.from_date);end=dt.date.fromisoformat(a.through);items=[(start+dt.timedelta(days=i),g) for i in range((end-start).days+1) for g in (80,81)];fn=cfb_all
    elif a.mode=='cfb_history':
        items=[]
        for year in range(2021,2027):
            first=dt.date(year,8,1); last=min(dt.date(year+1,1,31),dt.date(2026,11,27))
            for i in range(0,(last-first).days+1,7):
                for group in (80,81):items.append((first+dt.timedelta(days=i),group))
        fn=historical_cfb
    else:
        items=[]
        for path in OUT.glob('scoreboard_cbb_*.json'):
            for event in json.loads(path.read_text()).get('events',[]):
                if event.get('status',{}).get('type',{}).get('completed') and str(event.get('status',{}).get('type',{}).get('name','')).startswith('STATUS_FINAL'):
                    items.append(event['id'])
        items=sorted(set(items));fn=summary
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex: results=list(ex.map(fn,items))
    (OUT/(a.mode+'_collection.json')).write_text(json.dumps(results,indent=2)+'\n')
    print(json.dumps({'mode':a.mode,'items':len(items),'errors':sum(bool(x.get('error')) for x in results)}),flush=True)
if __name__=='__main__':main()
