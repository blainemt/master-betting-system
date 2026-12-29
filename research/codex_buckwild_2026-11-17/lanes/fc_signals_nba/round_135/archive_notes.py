#!/usr/bin/env python3
"""Bounded pre-seal archive-to-note diagnostic; never persist text or URLs."""
import base64, datetime as dt, hashlib, importlib.util, json, re, sqlite3
import unicodedata, urllib.parse
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('prior134', HERE.parent/'round_134'/'verify_archive.py')
prior = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)
CAPTURES = {'0bc2358c': [('20261112234640', {'90': False, '30': True, '5': True})],
            '0b1372db': [('20261121183749', {'90': True, '30': True, '5': True}),
                         ('20261122004118', {'90': False, '30': False, '5': True})]}
MARKERS = ('captionTracks', 'transcriptRenderer', 'transcriptSegmentRenderer')

def normalize(s):
    return ' '.join(''.join(c if c.isalnum() else ' ' for c in unicodedata.normalize('NFKC', s).casefold()).split())

def spans(s):
    tokens = normalize(s).split()
    return {' '.join(tokens[i:i+8]) for i in range(len(tokens)-7)
            if len(' '.join(tokens[i:i+8])) >= 40}

def fields(obj):
    if isinstance(obj, dict):
        for key, value in obj.items():
            if key == 'injury_or_rotation_notes':
                if isinstance(value, str) and value.strip(): yield value.strip()
                elif isinstance(value, list):
                    yield from (x.strip() for x in value if isinstance(x, str) and x.strip())
            else: yield from fields(value)
    elif isinstance(obj, list):
        for value in obj: yield from fields(value)

def main():
    con=sqlite3.connect('file:research/firecrawl_sources/fc_signals.db?mode=ro', uri=True, timeout=10)
    con.row_factory=sqlite3.Row
    con.execute('BEGIN')
    result=[]
    for split,start,end,prefix,expected in prior.SAMPLES:
        rows=con.execute('''SELECT p.doc_id,s.game_date_pt,p.game_key,p.tip_time AS tip,
            p.raw,d.url FROM picks p JOIN schedule s ON s.game_key=p.game_key AND s.sport='nba'
            JOIN docs d ON d.doc_id=p.doc_id WHERE p.sport='nba' AND s.game_date_pt BETWEEN ? AND ?
            AND p.doc_id LIKE ? ORDER BY p.doc_id,s.game_date_pt,p.game_key''',
            (start,end,prefix+'%')).fetchall()
        out={'split':split,'id_prefix':prefix,'pick_rows':len(rows),'captures':[]}
        result.append(out)
        if not rows or len({r['doc_id'] for r in rows}) != 1 or rows[0]['game_date_pt'] != expected:
            out['status']='ambiguous_or_unmatched'; continue
        row=rows[0]; parsed=urllib.parse.urlsplit(row['url'] or '')
        tip=prior.prior.parse(row['tip'])
        if not tip or parsed.scheme not in ('http','https') or parsed.username or parsed.password or parsed.hostname not in ('youtube.com','www.youtube.com','youtu.be','m.youtube.com'):
            out['status']='unsafe_url_or_tip'; continue
        notes=set(); failed=0
        for r in rows:
            try: notes.update(fields(json.loads(r['raw'])))
            except (ValueError,TypeError): failed+=1
        out.update({'game_date_pt':expected,'json_parse_failures':failed,'unique_nonempty_notes':len(notes),
                    'notes_with_qualifying_span':sum(bool(spans(x)) for x in notes),'status':'ok'})
        params=urllib.parse.urlencode({'url':row['url'],'output':'json','filter':'statuscode:200',
          'collapse':'digest','limit':'5','to':tip.astimezone(dt.timezone.utc).strftime('%Y%m%d%H%M%S'),
          'fl':'timestamp,digest,statuscode'})
        status,body=prior.get('https://web.archive.org/cdx/search/cdx?'+params,100000)
        digest_by_stamp={}
        if status=='ok':
            try:
                v=json.loads(body)
                if not isinstance(v,list) or not v or v[0]!=['timestamp','digest','statuscode'] or len(v)>6: raise ValueError
                for item in v[1:]:
                    if not isinstance(item,list) or len(item)!=3 or item[2]!='200': raise ValueError
                    if not re.fullmatch('[0-9]{14}', item[0]) or not re.fullmatch('[A-Za-z2-7]{32}', item[1]): raise ValueError
                    digest_by_stamp[item[0]]=item[1]
            except (ValueError,TypeError,UnicodeDecodeError): status='invalid_schema';digest_by_stamp={}
        out['cdx_status']=status
        for stamp, lead in CAPTURES[prefix]:
            rec={'capture_utc':stamp,'by_lead_from_round_134':lead}
            out['captures'].append(rec)
            captured=dt.datetime.strptime(stamp,'%Y%m%d%H%M%S').replace(tzinfo=dt.timezone.utc)
            if captured>tip-dt.timedelta(minutes=5): rec['status']='cutoff_violation';continue
            status,payload=prior.get('https://web.archive.org/web/'+stamp+'id_/'+row['url'],2*1024*1024)
            rec['status']=status
            if status!='ok': continue
            rec['byte_count']=len(payload)
            rec['sha256']=hashlib.sha256(payload).hexdigest()
            digest=digest_by_stamp.get(stamp)
            rec['sha1_matches_cdx']=None if digest is None else base64.b32encode(hashlib.sha1(payload).digest()).decode().upper()==digest.upper()
            page=payload.decode('utf-8',errors='replace')
            rec['markers']={marker:marker.casefold() in page.casefold() for marker in MARKERS}
            normalized_page=' '+normalize(page)+' '
            rec['notes_with_exact_eight_token_overlap']=sum(any(' '+span+' ' in normalized_page for span in spans(note)) for note in notes)
    con.close()
    output={'scope':'two fixed selected pre-seal IDs and three fixed captures; no source text persisted', 'documents':result}
    (HERE/'results.json').write_text(json.dumps(output,indent=2,sort_keys=True)+'\n')
    print(json.dumps(output,indent=2,sort_keys=True))
if __name__=='__main__': main()
