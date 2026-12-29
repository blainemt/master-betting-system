import gzip,hashlib,json,time
from pathlib import Path
D=Path('research/model_continuous/round_437'); S=Path('research/codex_buckwild_2026-11-17/lanes/nba_gamelines/round_6');P=Path('research/model_continuous/round_436')
def stable(path):
 for _ in range(10):
  a=path.read_bytes();b=path.read_bytes()
  if a==b and (not a or a.endswith(b'\n')):return a
  time.sleep(.5)
 raise RuntimeError('source changing')
def parse(x):
 rows=[json.loads(r) for r in x.splitlines() if r.strip()];d={r['ticker']:r for r in rows};assert len(d)==len(rows);return d
manifest={};current={};old={}
for name in ('grades','forecasts'):
 b=stable(S/(name+'.jsonl')); current[name]=parse(b);old[name]=parse(gzip.decompress((P/(name+'.jsonl.gz')).read_bytes())); assert all(current[name].get(k)==v for k,v in old[name].items()),name+' prior changed';(D/(name+'.jsonl.gz')).write_bytes(gzip.compress(b,mtime=0));manifest[name]={'sha256':hashlib.sha256(b).hexdigest(),'lines':len(current[name])}
inv={'grades_sha256':manifest['grades']['sha256'],'forecasts_sha256':manifest['forecasts']['sha256'],'current_grade_rows':len(current['grades']),'prior_grade_rows':len(old['grades']),'new_tickers':len(current['grades'].keys()-old['grades'].keys()),'prior_forecast_rows':len(old['forecasts']),'new_forecasts':len(current['forecasts'].keys()-old['forecasts'].keys()),'missing_or_changed_prior_grade_rows':0,'missing_or_changed_prior_forecast_rows':0}
(D/'snapshot_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n');(D/'grade_inventory.json').write_text(json.dumps(inv,indent=2)+'\n');print(json.dumps(inv,indent=2))
