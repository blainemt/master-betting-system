from pathlib import Path
import base64, gzip, hashlib, json
here=Path(__file__).resolve().parent
source=here.parent/'round_5'/'enrollment_receipts.json.gz'
j=json.loads(gzip.open(source,'rt').read());books=[]
for row in j['reads']:
 r=row['response'];body=base64.b64decode(r['body_base64'],validate=True)
 if '/orderbook' not in r['url']: continue
 x=json.loads(body); book=x.get('orderbook_fp',{})
 books.append({'hash_matches_receipt':hashlib.sha256(body).hexdigest()==r['sha256'],'status':r['status'],'top_keys':sorted(x),'book_keys':sorted(book),'yes_levels':len(book.get('yes_dollars',[])),'no_levels':len(book.get('no_dollars',[])),'has_receipt_bounds':bool(r.get('start_utc') and r.get('end_utc')),'has_top_level_source_timestamp':any(k in x for k in ['ts','timestamp','updated_time'])})
result={'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'books':books,'limitation':'Hashes verify archived bytes against archived metadata; neither proves source, trusted capture time, execution, or independent witnessing.'}
(here/'specimen_audit.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
