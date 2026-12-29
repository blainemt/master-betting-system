"""Read-only probe: build Nov 10 NBA All100 (no freeze) and tabulate registry rejection reasons,
then re-review the same rows against a hypothetical v3-clone whose window covers now (in memory only)."""
import sqlite3, json, collections, sys
from datetime import datetime, timezone
sys.path.insert(0, '.')
import top_lists
from research.calibration_registry import registry as R
from research.calibration_registry.adapters import POLICIES, CONTRACTS
now = datetime.now(timezone.utc)
c = sqlite3.connect('file:data/master.db?mode=ro', uri=True, timeout=30); c.row_factory = sqlite3.Row
out = {}
for kind in ('all100', 'props50'):
    data = top_lists.build(c, '2026-11-10', 'nba', kind, now=now)
    rej = data['registry_rejected']
    cnt = collections.Counter(x for r in rej for x in r['registry_reasons'])
    first = collections.Counter(r['registry_reason'] for r in rej)
    # hypothetical registry: v3 content with a window covering now
    hyp = dict(R.current(), evaluation_start=(now.replace(hour=0, minute=0, second=0, microsecond=0)).isoformat(),
               valid_until='2026-11-11T08:00:00+00:00', published_at='2026-11-09T00:00:00+00:00',
               training_grades_before='2026-11-09T00:00:00+00:00')
    raw, fields = CONTRACTS['top_lists']
    strip = [{k: v for k, v in r.items() if not k.startswith('registry_') and k not in ('raw_probability','delivery_probability','real_ticket_eligible','probability_label')} for r in rej]
    for r, o in zip(strip, rej): r.update(o.get('comparator_probabilities') or {})
    dec = [dict(r, registry_required_selection_policy=POLICIES['top_lists']) for r in strip]
    acc2, rej2 = R.review_pool(dec, 'top_lists', now, raw, fields, registry=hyp)
    cnt2 = collections.Counter(x for r in rej2 for x in r['registry_reasons'])
    out[kind] = dict(rows=len(data['rows']), rejected=len(rej), reason_counts=dict(cnt), first_reason=dict(first),
                     hypothetical_fresh_window_accepted=len(acc2), hypothetical_reason_counts=dict(cnt2))
print(json.dumps(out, indent=1))
json.dump(dict(asof=now.isoformat(), results=out), open('research/grok_work/registry_2026-11-10/probe_gate.json', 'w'), indent=1)
