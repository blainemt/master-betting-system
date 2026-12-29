"""MR-44 read-only probe. Builds Dec 9 lists in memory (master.db mode=ro, no freeze), then re-reviews the
gate-rejected rows against (A) live v3, (B) in-memory v3 clone with a window covering now, (C) clone B plus a
non-empty certificate list, (D) a synthetic row with every scope/receipt field filled. Nothing written except probe JSON."""
import os, sys, json, sqlite3, pathlib, collections
os.environ['SCHEDULER'] = '0'
root = pathlib.Path(__file__).resolve().parents[3]
os.chdir(root); sys.path.insert(0, str(root))
import app
def ro():
    c = sqlite3.connect(f'file:{root}/data/master.db?mode=ro', uri=True, timeout=30, factory=app.AppConnection)
    c.row_factory = sqlite3.Row; c.execute('PRAGMA query_only=1'); return c
app.db = ro
from datetime import datetime, timezone, timedelta
import top_lists as t
from research.calibration_registry import registry as R
from research.calibration_registry.adapters import POLICIES, CONTRACTS
now = datetime.now(timezone.utc)
v3 = R.current()
day = now.replace(hour=0, minute=0, second=0, microsecond=0)
B = dict(v3, published_at=(day-timedelta(hours=2)).isoformat(), training_grades_before=(day-timedelta(hours=1)).isoformat(),
         evaluation_start=day.isoformat(), valid_until=(day+timedelta(days=2)).isoformat())
C = dict(B, operational_certificates=[{'scope': 'hypothetical'}])
out = dict(asof=now.isoformat(), lists={})
def strip(rej):
    s = []
    for r in rej:
        x = {k: v for k, v in r.items() if not k.startswith('registry_') and k not in ('raw_probability','delivery_probability','real_ticket_eligible','probability_label')}
        x.update(r.get('comparator_probabilities') or {}); s.append(x)
    return s
with ro() as c:
    for kind in t.LISTS:
        for sport in t.SPORTS:
            x = t.build(c, '2026-12-09', sport, kind, now=now)
            rej = x.get('registry_rejected') or []
            res = dict(rows=len(x['rows']), considered=x['considered'], registry_rejected=len(rej))
            if rej:
                raw, fields = CONTRACTS['top_lists']
                dec = [dict(r, registry_required_selection_policy=POLICIES['top_lists']) for r in strip(rej)]
                for name, reg in (('A_live_v3', v3), ('B_fresh_window', B), ('C_fresh_window_plus_cert', C)):
                    acc, rj = R.review_pool(dec, 'top_lists', now, raw, fields, registry=reg)
                    res[name] = dict(accepted=len(acc), reasons=dict(collections.Counter(z for r in rj for z in r['registry_reasons']).most_common()))
            out['lists'][f'{kind}:{sport}'] = res
# D: synthetic Kalshi row with every scope, receipt, chronology and availability field filled
cap = (now - timedelta(minutes=1)).isoformat()
syn = dict(model_version='v', probability_source_kind='market_only', population='exact_kalshi_contract', period='full_game',
           settlement='kalshi_gt_integer_binary', selection_policy=POLICIES['top_lists'], line_distance_band='b', availability_policy='a',
           sport='nhl', market='total', side='over', venue='kalshi', ticker='KX-T', line=5.5, p=0.6,
           offer_evidence=dict(receipt_id='r', receipt_sha256='s', captured_at=cap, contract_rules_sha256='h'),
           projection_at=(now - timedelta(minutes=5)).isoformat(), start_utc=(now + timedelta(hours=3)).isoformat(),
           availability_evidence=dict(status='confirmed', receipt_id='r', captured_at=cap),
           registry_required_selection_policy=POLICIES['top_lists'])
for name, reg in (('D_synthetic_perfect_row_fresh_window', B), ('D_synthetic_perfect_row_fresh_window_plus_cert', C)):
    a = R.annotate(syn, 'top_lists', now, 'p', reg)
    out[name] = dict(real_ticket_eligible=a['real_ticket_eligible'], reasons=a['registry_reasons'])
json.dump(out, open(pathlib.Path(__file__).with_name('probe_gate_dec09.json'), 'w'), indent=1, default=str)
print(json.dumps(out, indent=1, default=str))
