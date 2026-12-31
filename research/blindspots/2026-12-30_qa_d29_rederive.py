#!/usr/bin/env python3
"""QA-2026-12-30-0757: re-derive Dec 29/30 placed-ticket facts from data/real_kalshi_combos.jsonl (read-only)."""
import json, collections, statistics as st
rows=[json.loads(l) for l in open('data/real_kalshi_combos.jsonl') if l.strip()]
ev=collections.Counter(r.get('event') for r in rows)
print('events', ev.most_common(12))
fills=[r for r in rows if r.get('event')=='combo_fill' and str(r.get('slate_date',''))>='2026-12-29']
print('fills slate>=12-29', len(fills))
lk=collections.Counter()
for r in fills[:1]:
    print('leg keys', sorted(r['legs'][0].keys()))
for r in fills:
    legs=r.get('legs') or []
    mp=sum(1 for g in legs if g.get('model_p') is not None); sa=sum(1 for g in legs if g.get('side_ask') is not None or g.get('ask') is not None)
    mf=sum(1 for g in legs if g.get('model_floor') is not None)
    print(r.get('slate_date'), (r.get('tag') or '')[:24].ljust(24), 'n',len(legs),'mp',mp,'ask',sa,'mfloor',mf,'f2f',r.get('fill_to_fair'),'verdict',r.get('prebet_audit_verdict'),'stake',r.get('stake'),'placer',str(r.get('placer'))[-28:])
