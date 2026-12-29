import collections,gzip,hashlib,json
from pathlib import Path
D=Path('research/model_continuous/round_436'); P=Path('research/model_continuous/round_435')
def get(d,n):
 b=gzip.decompress((d/(n+'.jsonl.gz')).read_bytes()); rows=[json.loads(x) for x in b.splitlines() if x.strip()]; c=collections.Counter(x.get('ticker') for x in rows); assert None not in c and all(v==1 for v in c.values()); return b,{x['ticker']:x for x in rows}
g,G=get(D,'grades'); f,F=get(D,'forecasts'); _,O=get(P,'grades'); _,OF=get(P,'forecasts')
manifest=json.loads((D/'snapshot_manifest.json').read_text()); assert hashlib.sha256(g).hexdigest()==manifest['grades']['sha256'] and hashlib.sha256(f).hexdigest()==manifest['forecasts']['sha256']
assert all(G.get(k)==v for k,v in O.items()),'prior grades changed or missing'
assert all(F.get(k)==v for k,v in OF.items()),'prior forecasts changed or missing'
r={'grades_sha256':hashlib.sha256(g).hexdigest(),'forecasts_sha256':hashlib.sha256(f).hexdigest(),'current_grade_rows':len(G),'prior_grade_rows':len(O),'new_tickers':len(G.keys()-O.keys()),'prior_forecast_rows':len(OF),'new_forecasts':len(F.keys()-OF.keys()),'missing_or_changed_prior_grade_rows':0,'missing_or_changed_prior_forecast_rows':0}
(D/'grade_inventory.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2))
