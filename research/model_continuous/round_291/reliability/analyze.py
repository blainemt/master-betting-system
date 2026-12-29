#!/usr/bin/env python3
"""Reproduce the pre-existing reliability script through round 136, save audit."""
import contextlib, hashlib, io, json, math
from collections import Counter, defaultdict
from pathlib import Path

base = Path('research/model_continuous')
source = base / 'reliability_2026-11-29/reliability.py'
out = base / 'round_291/reliability'
code = source.read_text().replace('range(48, 130)', 'range(48, 137)')
assert code != source.read_text()
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    env = {'__name__': '__reliability_refresh__'}
    exec(compile(code, str(source), 'exec'), env)
(out / 'reliability.out').write_text(buf.getvalue())
rows = env['rows']
assert len(rows) == len({(r['ticker'],r['side']) for r in rows})
assert all(r.get('ticker') and r.get('side') in ('yes','no') and 0 <= r['_p'] <= 1 and 0 <= r['_ask'] <= 1 for r in rows)
# Independent direct arithmetic and original cutoffs on the actual retained rows.
T0 = env['T0']
for r in rows:
    parse = env['parse']
    start = parse(r.get('start_utc') or r.get('scheduled_start'))
    assert start > T0 and T0 <= parse(r['model_p_observed_at']) < start and T0 <= parse(r['ask_observed_at']) < start and parse(r.get('settlement_ts') or r.get('settlement_utc')) > T0
    assert r['_y'] in (0,1) and r['_y'] == env['y_of'](r)

def bucket(p):
    return '<50' if p < .5 else '50-60' if p < .6 else '60-70' if p < .7 else '70-80' if p < .8 else '80-90' if p < .9 else '90-95' if p < .95 else '95+'

def summarize(rs):
    n=len(rs)
    return {'n':n,'hits':sum(r['_y'] for r in rs),'mean_p':sum(r['_p'] for r in rs)/n,'mean_ask':sum(r['_ask'] for r in rs)/n,'games':len({r.get('event_id') or r.get('game') for r in rs})}

by=defaultdict(list)
for r in rows:
    by[('ALL',bucket(r['_p']))].append(r)
    by[(r['_sport'],bucket(r['_p']))].append(r)
# Audit all eligible duplicate rows separately, keeping originals' first occurrence.
seen={}; conflicts=[]; duplicate_count=0; source_hashes={}
retained_keys={(q['ticker'],q['side']) for q in rows}
fields=('model_p','ask','result','market_result','start_utc','model_p_observed_at','ask_observed_at','settlement_ts','settlement_utc')
for i in range(48,137):
    for f in sorted((base / f'round_{i}').glob('results*.json')):
        data=json.loads(f.read_text())
        if not isinstance(data.get('cohort'),list): continue
        source_hashes[str(f)]=hashlib.sha256(f.read_bytes()).hexdigest()
        for r in data['cohort']:
            key=(r.get('ticker'),r.get('side'))
            if key not in retained_keys: continue
            if key in seen:
                duplicate_count+=1
                diff={k:[seen[key].get(k),r.get(k)] for k in fields if seen[key].get(k)!=r.get(k) and seen[key].get(k) is not None and r.get(k) is not None}
                if diff: conflicts.append({'key':key,'file':str(f),'differences':diff})
            else: seen[key]=r
assert len(seen)==len(rows)
summary={'n':len(rows),'hits':sum(r['_y'] for r in rows),'games':len({r.get('event_id') or r.get('game') for r in rows}), 'missing_event_identity':sum(not (r.get('event_id') or r.get('game')) for r in rows),'start_dates_utc':dict(Counter(str(r.get('start_utc') or r.get('scheduled_start'))[:10] for r in rows)), 'round_contributions':dict(sorted(Counter(r['_round'] for r in rows).items())), 'sports':dict(Counter(r['_sport'] for r in rows)), 'buckets':{f'{k[0]} / {k[1]}':summarize(v) for k,v in sorted(by.items())},'opposite_side_rows':sum((r['ticker'],'no' if r['side']=='yes' else 'yes') in retained_keys for r in rows),'duplicate_rows':duplicate_count,'duplicate_conflicts':conflicts,'inputs_sha256':source_hashes,'original_script_sha256':hashlib.sha256(source.read_bytes()).hexdigest()}
(out/'results.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n')
print(json.dumps({k:v for k,v in summary.items() if k not in ('inputs_sha256','duplicate_conflicts')},indent=2))
print('duplicate_conflicts',len(conflicts))
