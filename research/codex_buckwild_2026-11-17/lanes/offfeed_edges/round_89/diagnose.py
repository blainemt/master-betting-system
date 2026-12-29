import datetime as dt, hashlib, json, time, urllib.error, urllib.request
from pathlib import Path

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl): return None

def now(): return dt.datetime.now(dt.timezone.utc).isoformat()
url='https://external-api.kalshi.com/trade-api/v2/markets/?series_ticker=KXNHLGAME&status=open&limit=100'
req=urllib.request.Request(url, headers={'Accept':'application/json','User-Agent':'paper-research-receipt/1.0'}, method='GET')
r={'url':url,'started_utc':now()}; start=time.monotonic_ns()
try:
    try: response=urllib.request.build_opener(NoRedirect()).open(req,timeout=15)
    except urllib.error.HTTPError as e: response=e
    with response:
        data=response.read(32769)
        r.update(status=response.status, received_utc=now(), elapsed_ns=time.monotonic_ns()-start,
                 headers={k:response.headers[k] for k in ['Content-Type','Server','Via'] if response.headers.get(k)},
                 bytes_read=len(data), oversized=len(data)>32768)
        if len(data)<=32768:
            r['sha256']=hashlib.sha256(data).hexdigest()
            if response.status==200:
                try:
                    obj=json.loads(data)
                    r['active_matching_count']=sum(isinstance(m,dict) and m.get('status')=='active' and str(m.get('ticker','')).startswith('KXNHLGAME-') for m in obj['markets'])
                except (ValueError,KeyError,TypeError): r['parse_error']='malformed_discovery'
            else:
                try: r['error_body_utf8']=data.decode('utf-8')
                except UnicodeError: r['body_error']='non_utf8'
except (urllib.error.URLError,OSError,ValueError) as e:
    r.update(received_utc=now(),elapsed_ns=time.monotonic_ns()-start,error=type(e).__name__)
p=Path(__file__).resolve().parent/'diagnostic.json'
with p.open('x') as f: json.dump(r,f,indent=2); f.write('\n')
print(json.dumps({k:v for k,v in r.items() if k!='error_body_utf8'}))
