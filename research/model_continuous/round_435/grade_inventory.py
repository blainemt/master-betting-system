import collections,gzip,hashlib,json
from pathlib import Path
D=Path('research/model_continuous/round_435');S=Path('research/codex_buckwild_2026-11-17/lanes/nba_gamelines/round_6');P=Path('research/model_continuous/round_310')
raw=gzip.decompress((D/'grades.jsonl.gz').read_bytes()); forecast=gzip.decompress((D/'forecasts.jsonl.gz').read_bytes())
prior=gzip.decompress((P/'grades.jsonl.gz').read_bytes());pf=gzip.decompress((P/'forecasts.jsonl.gz').read_bytes())
def rows(x):return [json.loads(s) for s in x.splitlines() if s.strip()]
g,og,f,of=map(rows,(raw,prior,forecast,pf));
def counts(a):return collections.Counter(r.get('ticker') for r in a)
c,oc,fc,ofc=map(counts,(g,og,f,of));G={r['ticker']:r for r in g if c[r.get('ticker')]==1};O={r['ticker']:r for r in og if oc[r.get('ticker')]==1};F={r['ticker']:r for r in f if fc[r.get('ticker')]==1};OF={r['ticker']:r for r in of if ofc[r.get('ticker')]==1}
out={'grades_sha256':hashlib.sha256(raw).hexdigest(),'forecasts_sha256':hashlib.sha256(forecast).hexdigest(),'current_grade_rows':len(g),'prior_grade_rows':len(og),'new_tickers':len(G.keys()-O.keys()),'missing_prior_grade_tickers':len(O.keys()-G.keys()),'changed_prior_grade_tickers':sum(G[k]!=O[k] for k in G.keys()&O.keys()),'duplicate_grade_tickers':sum(v!=1 for v in c.values()),'changed_prior_forecasts':sum(F.get(k)!=v for k,v in OF.items()),'new_forecasts':len(F.keys()-OF.keys()),'duplicate_forecast_tickers':sum(v!=1 for v in fc.values())}
(D/'grade_inventory.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
