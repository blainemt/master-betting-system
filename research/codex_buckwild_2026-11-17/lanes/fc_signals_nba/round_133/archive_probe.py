"""Six fixed pre-seal F6 documents: CDX metadata only; never print URLs."""
import datetime as dt
import json
import sqlite3
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
prior = json.loads((HERE.parent / 'round_123/custody_sample.json').read_text())['sample']
con = sqlite3.connect('file:research/firecrawl_sources/fc_signals.db?mode=ro', uri=True, timeout=10)
con.row_factory = sqlite3.Row
con.execute('BEGIN')
results = []
for split in ('discovery', 'validation'):
    start, end = (('2026-10-21','2026-11-15') if split == 'discovery' else ('2026-11-16','2026-11-23'))
    for item in prior[split]:
        rows = con.execute('''SELECT DISTINCT p.doc_id, s.game_date_pt, p.game_key, p.tip_time, d.url
            FROM picks p JOIN schedule s ON s.game_key=p.game_key AND s.sport='nba'
            JOIN docs d ON d.doc_id=p.doc_id
            WHERE p.sport='nba' AND s.game_date_pt BETWEEN ? AND ? AND p.doc_id LIKE ?
            ORDER BY p.doc_id,s.game_date_pt,p.game_key''', (start,end,item['doc_id_prefix']+'%')).fetchall()
        unique_ids = {r['doc_id'] for r in rows}
        record = {'split':split, 'id_prefix':item['doc_id_prefix'], 'linked_dates':len(rows), 'status':'not_queried', 'by_lead':None, 'digest_present':None, 'extraction_receipt':'not_recovered'}
        if len(unique_ids) != 1 or not rows or rows[0]['game_date_pt'] != item['game_date_pt']:
            record['status']='ambiguous_or_unmatched'
            results.append(record)
            continue
        r = rows[0]
        tip = dt.datetime.fromisoformat(r['tip_time'].replace('Z','+00:00'))
        url = urllib.parse.urlsplit(r['url'] or '')
        if tip.tzinfo is None or url.scheme not in ('http','https') or url.username or url.password or url.hostname not in ('youtube.com','www.youtube.com','youtu.be','m.youtube.com'):
            record['status']='unsafe_or_unsupported_public_url_or_tip'
            results.append(record)
            continue
        params = urllib.parse.urlencode({'url':r['url'], 'output':'json','filter':'statuscode:200', 'collapse':'digest','limit':'5','to':tip.astimezone(dt.timezone.utc).strftime('%Y%m%d%H%M%S'),'fl':'timestamp,digest,statuscode'})
        # The archive receives only the public source URL, never DB rows or credentials.
        req = urllib.request.Request('https://web.archive.org/cdx/search/cdx?'+params, headers={'User-Agent':'NBA-predecision-source-custody-audit/1.0'})
        try:
            with urllib.request.urlopen(req, timeout=6) as response:
                raw = response.read(100_001)
            if len(raw)>100_000:
                raise ValueError('oversized_response')
            values=json.loads(raw)
            if not isinstance(values,list) or not values or values[0] != ['timestamp','digest','statuscode']:
                raise ValueError('invalid_schema')
            seen=[]
            record['digest_present']=0
            for row in values[1:]:
                if not isinstance(row,list) or len(row)!=3 or row[2]!='200':
                    raise ValueError('invalid_row')
                t=dt.datetime.strptime(row[0],'%Y%m%d%H%M%S').replace(tzinfo=dt.timezone.utc)
                if t>tip:
                    raise ValueError('out_of_bounds')
                seen.append(t)
                record['digest_present'] += int(bool(row[1]) and row[1]!='-')
            record['status']='ok'
            record['captures_returned']=len(seen)
            record['by_lead']={str(lead):sum(t<=tip-dt.timedelta(minutes=lead) for t in seen) for lead in (90,30,5)}
        except urllib.error.HTTPError as exc:
            record['status']='http_error'
            record['http_code']=exc.code
        except (urllib.error.URLError, TimeoutError, OSError):
            record['status']='network_or_timeout'
        except (ValueError, json.JSONDecodeError):
            record['status']='invalid_response'
        if record['status'] != 'ok':
            record['by_lead'] = None
            record['digest_present'] = None
        results.append(record)
con.close()
out={'method':'six fixed sample IDs; CDX metadata only; up to five per URL through game tip; no page bytes, assertion, prices or outcomes', 'archive_provider':'Internet Archive CDX','results':results}
(HERE/'archive_results.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
print(json.dumps(out,indent=2,sort_keys=True))
