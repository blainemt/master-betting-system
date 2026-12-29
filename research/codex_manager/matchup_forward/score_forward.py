"""Read-only scorer for the paper forward log: joins settled results (pick_log.result by pick_log_id, mode=ro) and prints, per night and
pooled, Brier / log loss of: ask, p_flag_off, B1 (frozen), and the would-be term, for rows where the term was computable (needs
projected_stat + f_ewm3 for the form term). Rows the term could not score are excluded from BOTH sides of the comparison.
Writes a NEW file score_<UTC timestamp>.json (never overwrites). Gate rules themselves live in research/matchup_features/PREREG_PHASE3.md
(G1 each night n>=30 term beats B1 on Brier AND LL; G2 game-clustered bootstrap CI; G3 >=7 nights): use p3_forward.py for the verdict;
this file is the leg-keyed, ask-aware view. Optional: --venue Dabble  (the gate's venue)."""
import sys, os, json, glob, math, sqlite3
from datetime import datetime, timezone
HERE = os.path.dirname(os.path.abspath(__file__)); DB = os.path.join(HERE, '..', '..', '..', 'data', 'master.db')
venue = sys.argv[sys.argv.index('--venue') + 1] if '--venue' in sys.argv else None
recs = [json.loads(l) for f in sorted(glob.glob(f'{HERE}/forward_NBA_*.jsonl')) for l in open(f)]
if venue: recs = [r for r in recs if r['venue'] == venue]
c = sqlite3.connect(f'file:{DB}?mode=ro', uri=True, timeout=30); c.execute('pragma query_only=1')
res = {}
ids = [r['pick_log_id'] for r in recs]
for i in range(0, len(ids), 900):
    ch = ids[i:i + 900]
    for a, b in c.execute(f"select id, result from pick_log where id in ({','.join('?' * len(ch))})", ch): res[a] = b
c.close()
clip = lambda p: min(1 - 1e-6, max(1e-6, p))
br = lambda p, y: (p - y) ** 2
ll = lambda p, y: -(y * math.log(clip(p)) + (1 - y) * math.log(1 - clip(p)))
out = dict(venue=venue, n_logged=len(recs), terms={})
for t in ('nba_form_ewm3', 'nba_b2b'):
    by = {}
    for r in recs:
        y = {'win': 1, 'loss': 0}.get(res.get(r['pick_log_id']))
        pt = r.get('p_would_' + t)
        if y is None or pt is None or r.get('ask') is None: continue
        by.setdefault(r['pt_date'], []).append((y, r['ask'], r['p_flag_off'], r['p_b1_' + t], pt, r['event_id']))
    nights = []
    for d, v in sorted(by.items()):
        row = dict(night=d, n=len(v), games=len({x[5] for x in v}))
        for name, k in (('ask', 1), ('flag_off', 2), ('b1', 3), ('term', 4)):
            row['brier_' + name] = sum(br(x[k], x[0]) for x in v) / len(v); row['ll_' + name] = sum(ll(x[k], x[0]) for x in v) / len(v)
        row['term_beats_b1'] = bool(row['brier_term'] < row['brier_b1'] and row['ll_term'] < row['ll_b1']); row['evaluable'] = len(v) >= 30
        nights.append(row)
    out['terms'][t] = dict(nights=nights, n_settled_scoreable=sum(r['n'] for r in nights), evaluable_nights=sum(r['evaluable'] for r in nights))
    print(t, 'scoreable settled rows', out['terms'][t]['n_settled_scoreable'], 'evaluable nights', out['terms'][t]['evaluable_nights'])
    for r in nights: print('  ', r['night'], 'n', r['n'], 'brier ask/off/b1/term %.4f %.4f %.4f %.4f' % (r['brier_ask'], r['brier_flag_off'], r['brier_b1'], r['brier_term']), 'term>b1' if r['term_beats_b1'] else 'term<=b1')
fn = f"{HERE}/score_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.json"
if not os.path.exists(fn): json.dump(out, open(fn, 'w'), indent=1)
print('wrote', os.path.basename(fn))
