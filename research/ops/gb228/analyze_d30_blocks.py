import json
rows=[json.loads(l) for l in open('data/real_kalshi_combos.jsonl') if '"combo_fill"' in l]
rows=[r for r in rows if r.get('event')=='combo_fill' and str(r.get('slate_date') or r.get('ts_pt') or '').startswith('2026-12-30')]
for r in rows:
    v=r.get('prebet_audit_verdict')
    print(r.get('ts_pt','')[:19], r.get('tag') or r.get('ticket'), r.get('placer'), v, json.dumps(r.get('audit_override'))[:200], r.get('prebet_receipt_path'))
