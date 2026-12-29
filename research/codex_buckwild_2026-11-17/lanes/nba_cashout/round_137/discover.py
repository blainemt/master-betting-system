#!/usr/bin/env python3
"""Bounded GET-only native MVE discovery; never submits an order or RFQ."""
import base64, datetime as dt, gzip, hashlib, json, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

ROOT=Path(__file__).resolve().parent
BASE='https://api.elections.kalshi.com/trade-api/v2/markets'
SERIES=('KXMVESPORTSMULTIGAMEEXTENDED','KXMVECROSSCATEGORY')
SPECS={'NBA':('KXNBA','26DEC01'),'NFL':('KXNFL','26DEC06')}
LIMIT=2_000_000
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None
opener=urllib.request.build_opener(NoRedirect)
def stamp(): return dt.datetime.now(dt.timezone.utc).isoformat()
def fetch(url):
    result={'url':url,'started_utc':stamp()}
    try:
        req=urllib.request.Request(url,headers={'Accept':'application/json','User-Agent':'paper-mve-discovery/1'},method='GET')
        with opener.open(req,timeout=8) as response:
            result['http_status']=response.status
            raw=response.read(LIMIT+1)
        if len(raw)>LIMIT: result['error']='response_too_large'; return result,None
        result['sha256']=hashlib.sha256(raw).hexdigest()
        result['body_base64']=base64.b64encode(raw).decode()
        try: body=json.loads(raw)
        except (ValueError,UnicodeDecodeError): result['error']='invalid_json'; body=None
        return result,body
    except urllib.error.HTTPError as e:
        result['http_status']=e.code; result['error']='http_error'; return result,None
    except (urllib.error.URLError,TimeoutError,OSError) as e:
        result['error']=type(e).__name__; return result,None
    finally: result['ended_utc']=stamp()
def candidate(m,sport):
    prefix,day=SPECS[sport]
    if not isinstance(m,dict) or m.get('status') not in ('active','open'): return None
    ticker=m.get('ticker'); legs=m.get('mve_selected_legs')
    if not isinstance(ticker,str) or not ticker.startswith('KXMVE') or not isinstance(legs,list) or not 2<=len(legs)<=12: return None
    pairs=[]
    for leg in legs:
        if not isinstance(leg,dict): return None
        t,s=leg.get('market_ticker'),leg.get('side')
        if not isinstance(t,str) or not t.startswith(prefix) or day not in t or s not in ('yes','no'): return None
        pairs.append({'ticker':t,'side':s})
    if len({p['ticker'] for p in pairs})!=len(pairs): return None
    return {'ticker':ticker,'legs':pairs,'sport':sport}
def main():
    output=ROOT/'listing_receipts.json.gz'; selected=ROOT/'candidate_roster.json'
    if output.exists() or selected.exists(): raise SystemExit('Refusing overwrite')
    receipts=[]; found={'NBA':{},'NFL':{}}; summary={}; conflicts=set()
    for series in SERIES:
        cursor=''; seen=set(); stop='page_cap'; pages=0; rows=0
        for page in range(1,11):
            params={'series_ticker':series,'status':'open','limit':100}
            if cursor: params['cursor']=cursor
            receipt,body=fetch(BASE+'?'+urllib.parse.urlencode(params)); receipt.update(series=series,page=page); receipts.append(receipt); pages+=1
            if not isinstance(body,dict) or not isinstance(body.get('markets'),list): stop='request_or_structure_error'; break
            rows+=len(body['markets'])
            for m in body['markets']:
                for sport in SPECS:
                    x=candidate(m,sport)
                    if x:
                        old=found[sport].get(x['ticker'])
                        if old and old!=x: conflicts.add(x['ticker'])
                        else: found[sport][x['ticker']]=x
            cursor=body.get('cursor')
            if cursor in ('',None): stop='cursor_exhausted'; break
            if not isinstance(cursor,str) or cursor in seen: stop='bad_or_repeated_cursor'; break
            seen.add(cursor)
            time.sleep(.1)
        summary[series]={'pages':pages,'rows':rows,'stop':stop,'complete':stop=='cursor_exhausted'}
    roster={s:[found[s][t] for t in sorted(found[s]) if t not in conflicts][:5] for s in SPECS}
    listing={'created_utc':stamp(),'receipts':receipts,'summary':summary,'conflicting_tickers':sorted(conflicts)}
    encoded=json.dumps(listing,sort_keys=True,separators=(',',':')).encode()
    with output.open('xb') as f:
        with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as z: z.write(encoded)
    manifest={'created_utc':stamp(),'listing_sha256':hashlib.sha256(output.read_bytes()).hexdigest(),'summary':summary,'candidate_counts':{s:len(found[s]) for s in SPECS},'candidates':roster,'eligibility':'UNVERIFIED: official schedule and all-starts-after-commit checks required; no books read'}
    with selected.open('x') as f: json.dump(manifest,f,indent=2,sort_keys=True); f.write('\n')
    print(json.dumps({'summary':summary,'counts':manifest['candidate_counts'],'selected':{s:len(roster[s]) for s in SPECS},'conflicts':len(conflicts)}))
if __name__=='__main__': main()
