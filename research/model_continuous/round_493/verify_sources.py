#!/usr/bin/env python3
"""Check published aggregates and source structure; never read raw outcomes."""
import hashlib
import json
from pathlib import Path
import re
import pyarrow.parquet as pq

p257 = Path('research/web_scout/scout257_ml_vs_spread.py')
p258 = Path('research/web_scout/scout258_cbb_ml_vs_spread.py')
r257 = Path('research/web_scout/scout257_ml_vs_spread.out.txt')
r258 = Path('research/web_scout/scout258_cbb_ml_vs_spread.out.txt')
refresh = Path('research/model_continuous/reliability_2026-11-29/2026-12-09_REFRESH.md')
a, b = p257.read_text(), p258.read_text()
x, y = r257.read_text(), r258.read_text()
assert "last[k]=dict(lead=lead,r=r,m=(a+b)/2,a=a)" in a
assert "for (tk,side),v in last.items():" in a
assert "r['market']=='spread' and tk in res" in a
assert "pd.read_parquet('data/cbb/closing_lines.parquet')" in b
assert "d.season<=2025" in b and "d.season>=2026" in b
assert 'games with ML + spread-implied margins near tip and settled >=70% spread legs: 59' in x
assert 'spread legs mid 0.70-0.97: 306' in x
all_block = x.split('\nall\n',1)[1].split('\nsettle<=',1)[0]
counts = [int(n) for n in re.findall(r'\bn=\s*(\d+)', all_block)]
assert counts == [8,145,102,51] and sum(counts) == 306
assert 'games 16950 seasons [2024, 2025, 2026, 2027]' in y
assert '== train <=2025 n=10488' in y and '== holdout 2026+ n=6462' in y
assert 10488 + 6462 == 16950
assert '5,020 sides in 16 games with 2,304 hits' in refresh.read_text()
schema = pq.ParquetFile('data/cbb/closing_lines.parquet').schema_arrow.names
assert 'fetched_at' in schema
out = {'published_scout_257_games':59,'published_scout_257_sides':306,'published_group_counts':counts,'published_scout_258_train':10488,'published_scout_258_later':6462,'published_scout_258_total':16950,'closing_schema':schema,'scope':'Published aggregate and code/schema checks only; no raw outcomes or rescoring. fetched_at is not established as the original book quote timestamp.','sha256':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [p257,p258,r257,r258,refresh]}}
Path('research/model_continuous/round_493/source_verification.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
