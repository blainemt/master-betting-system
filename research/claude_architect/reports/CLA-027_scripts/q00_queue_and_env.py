"""CLA-027 q00: print the brief from queue.json and check analysis libs. Read-only."""
import json, importlib

q = json.load(open('/workspace/master-betting/research/claude_architect/queue.json'))
items = q if isinstance(q, list) else (q.get('items') or q.get('queue') or q.get('briefs') or q)
if isinstance(items, dict):
    print('keys', list(items.keys())[:20])
else:
    for it in items:
        if it.get('id') in ('CLA-027',):
            print(json.dumps(it, indent=1)[:6000])
    print('--- all ids/titles')
    for it in items:
        print(it.get('id'), '|', it.get('status'), '|', (it.get('title') or '')[:110])

for m in ('duckdb', 'pandas', 'pyarrow', 'numpy', 'scipy', 'sklearn', 'statsmodels', 'lightgbm', 'polars'):
    try:
        mod = importlib.import_module(m)
        print(m, getattr(mod, '__version__', '?'))
    except Exception as e:
        print(m, 'MISSING', type(e).__name__)
