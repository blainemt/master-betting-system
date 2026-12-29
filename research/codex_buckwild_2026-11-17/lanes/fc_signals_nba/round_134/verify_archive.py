"""Two pre-seal NBA source IDs; bounded archive recovery; never output URLs or content."""
import base64
import datetime as dt
import hashlib
import importlib.util
import json
import re
import sqlite3
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

P = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('prior', P.parent/'round_120'/'audit_news.py')
prior = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)
SAMPLES = [('discovery','2026-10-21','2026-11-15','0bc2358c','2026-11-12'),
           ('validation','2026-11-16','2026-11-23','0b1372db','2026-11-21')]
LEADS = (90, 30, 5)
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None
opener = urllib.request.build_opener(NoRedirect())
def get(url, cap):
    request=urllib.request.Request(url,headers={'User-Agent':'NBA-source-provenance-audit/1.0','Accept-Encoding':'identity'})
    try:
        with opener.open(request,timeout=12) as response:
            if response.status != 200: return 'non_200',None
            body=response.read(cap+1)
        if len(body)>cap: return 'oversize',None
        return 'ok',body
    except urllib.error.HTTPError as e:
        return ('redirect' if 300 <= e.code < 400 else 'http_'+str(e.code)),None
    except (urllib.error.URLError,TimeoutError,OSError): return 'network_or_timeout',None

def run():
    con=sqlite3.connect('file:research/firecrawl_sources/fc_signals.db?mode=ro',uri=True,timeout=10)
    con.row_factory=sqlite3.Row
    con.execute('BEGIN')
    schema={t:[r['name'] for r in con.execute('PRAGMA table_info("'+t+'")')] for t in ('docs','picks')}
    results=[]
    for split,start,end,prefix,expected in SAMPLES:
        rows=con.execute('''SELECT DISTINCT p.doc_id,s.game_date_pt,p.game_key,p.tip_time AS tip,
          p.published_before_tip AS flag,d.url,d.scrape_time AS doc_scraped,
          d.publish_time AS published,d.publish_time_quality AS quality
          FROM picks p JOIN schedule s ON s.game_key=p.game_key AND s.sport='nba'
          JOIN docs d ON d.doc_id=p.doc_id WHERE p.sport='nba'
          AND s.game_date_pt BETWEEN ? AND ? AND p.doc_id LIKE ?
          ORDER BY p.doc_id,s.game_date_pt,p.game_key''',(start,end,prefix+'%')).fetchall()
        out={'split':split,'id_prefix':prefix,'linked_rows':len(rows),'status':'unmatched',
             'independent_extraction_receipt':'not_established','captures':[]}
        results.append(out)
        if len({r['doc_id'] for r in rows})!=1 or not rows or rows[0]['game_date_pt']!=expected:
            continue
        row=dict(rows[0]); tip=prior.parse(row['tip']); parsed=urllib.parse.urlsplit(row['url'] or '')
        if not tip or parsed.scheme not in ('http','https') or parsed.username or parsed.password or parsed.hostname not in ('youtube.com','www.youtube.com','youtu.be','m.youtube.com'):
            out['status']='unsafe_url_or_tip'; continue
        out['game_date_pt']=row['game_date_pt']
        known=prior.known(row); scraped=prior.parse(row['doc_scraped'])
        out['published_flag']=row['flag']
        out['known_by_lead']={str(x):bool(row['flag']==1 and known and known<=tip-dt.timedelta(minutes=x)) for x in LEADS}
        out['document_scrape_by_lead']={str(x):bool(scraped and scraped<=tip-dt.timedelta(minutes=x)) for x in LEADS}
        params=urllib.parse.urlencode({'url':row['url'],'output':'json','filter':'statuscode:200','collapse':'digest','limit':'5','to':tip.astimezone(dt.timezone.utc).strftime('%Y%m%d%H%M%S'),'fl':'timestamp,digest,statuscode'})
        status,body=get('https://web.archive.org/cdx/search/cdx?'+params,100000)
        out['status']='cdx_'+status
        if status!='ok': continue
        try:
            values=json.loads(body)
            if not isinstance(values,list) or not values or values[0]!=['timestamp','digest','statuscode'] or len(values)>6:
                raise ValueError
            candidates=[]
            for item in values[1:]:
                if not isinstance(item,list) or len(item)!=3 or item[2]!='200': raise ValueError
                stamp,digest,_=item
                captured=dt.datetime.strptime(stamp,'%Y%m%d%H%M%S').replace(tzinfo=dt.timezone.utc)
                if captured>tip: raise ValueError
                if captured<=tip-dt.timedelta(minutes=5) and re.fullmatch('[A-Za-z2-7]{32}',digest or ''):
                    candidates.append((stamp,digest,captured))
        except (ValueError,TypeError,UnicodeDecodeError,json.JSONDecodeError):
            out['status']='cdx_invalid_schema'; continue
        out['status']='cdx_ok';out['returned_captures']=len(values)-1
        for stamp,digest,captured in candidates[:2]:
            record={'capture_utc':captured.isoformat(),'by_lead':{str(x):captured<=tip-dt.timedelta(minutes=x) for x in LEADS}}
            out['captures'].append(record)
            # URL is validated above; do not print or persist it.
            status,payload=get('https://web.archive.org/web/'+stamp+'id_/'+row['url'],2*1024*1024)
            record['replay_status']=status
            if status!='ok': break
            record['byte_count']=len(payload)
            record['sha1_matches_cdx']=base64.b32encode(hashlib.sha1(payload).digest()).decode('ascii').upper()==digest.upper()
    con.close()
    result={'method':'two fixed previously selected document IDs; read-only permitted dates; CDX and raw replay only; no source contents or outcomes',
            'schema_columns':schema,'results':results,
            'interpretation':'No independent extraction attestation or exact source-to-extraction linkage established by this bounded schema review.'}
    (P/'verification.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps(result,indent=2,sort_keys=True))
if __name__=='__main__':run()
