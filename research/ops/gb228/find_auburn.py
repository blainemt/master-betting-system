import json
rows=[json.loads(l) for l in open('data/real_kalshi_combos.jsonl') if '"combo_fill"' in l and 'AUB' in l]
seen=set()
for r in rows:
    if not str(r.get('slate_date') or r.get('ts_pt') or '').startswith('2026-12-30'): continue
    for l in r.get('legs') or []:
        if 'AUB' in str(l.get('ticker')) and (l['ticker'],l['side']) not in seen:
            seen.add((l['ticker'],l['side']))
            print(json.dumps({k:v for k,v in l.items() if k not in ('rules_secondary','rules_primary')})[:2500]); print()
