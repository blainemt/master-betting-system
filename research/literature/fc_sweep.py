"""Firecrawl discovery sweep (guarded by fc_common: daily budget + live 15k CREDIT_FLOOR)."""
import sys, json, os
sys.path.insert(0, '/workspace/master-betting/research/firecrawl_sources'); import fc_common as f
Q = [l.strip() for l in open(sys.argv[1]) if l.strip() and not l.startswith('#')]
out = json.load(open('raw/fc_search.json')) if os.path.exists('raw/fc_search.json') else {}
for q in Q:
    if q in out: continue
    try: r = f.search(q, 'literature', limit=10)
    except f.BudgetExceeded as e: print('STOP', e); break
    web = ((r or {}).get('data') or {}).get('web', []) if isinstance((r or {}).get('data'), dict) else ((r or {}).get('data') or [])
    out[q] = [dict(title=w.get('title'), url=w.get('url'), desc=w.get('description')) for w in web]
    for w in web: f.check_hidden((w.get('title') or '') + ' ' + (w.get('description') or ''), w.get('url'), 'literature')
    json.dump(out, open('raw/fc_search.json', 'w'))
print(len(out), sum(len(v) for v in out.values()))
