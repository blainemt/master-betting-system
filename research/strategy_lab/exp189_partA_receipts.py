"""Exp 189 Part A receipts step (added after the spec was hashed; disclosed in exp189_ADDENDUM_1.md).
Descriptive only: legs in Dec 1-3 filled tickets that a gap>=+3pp veto (same-side consensus minus ask, Exp 189 join) would remove."""
import json, glob, collections, numpy as np, pandas as pd
R = '/workspace/master-betting'; SD = f'{R}/research/strategy_lab'
M = pd.read_pickle('/workspace/exp189_work/partA_matched.pkl')
key = {(r.ticker, r.side): (r.gap, r.y, r.a) for r in M.itertuples()}
tick = {}
for f in sorted(glob.glob(f'{R}/data/real_bets/dec0[123]*_receipt.json')):
    x = json.load(open(f)); oid = x.get('order_id')
    if not oid or not x.get('fills'): continue
    day = f.split('/')[-1][:5]
    tick.setdefault(oid, dict(file=f.split('/')[-1], day=day, legs=x.get('legs') or [], n_legs=x.get('n_legs')))
L = []
for oid, t in tick.items():
    for g in t['legs']:
        if g.get('status') not in (None, 'active'): continue
        k = (g['ticker'], g['side']); gp = key.get(k)
        L.append(dict(oid=oid, day=t['day'], ticker=g['ticker'], side=g['side'], ask=g.get('live_ask'), model_p=g.get('model_p'), cal=g.get('cal_use'),
                      joined=gp is not None, gap=None if gp is None else gp[0], y=None if gp is None else gp[1]))
D = pd.DataFrame(L)
V = D[D.joined & (D.gap >= 3)]
out = dict(spec_sha256=open(f'{SD}/exp189_SHA256_spec.txt').read().split()[0], tickets=len(tick), legs=len(D), legs_unique=int(D.drop_duplicates(['ticker','side']).shape[0]),
           legs_joinable_to_book_consensus=int(D.joined.sum()), joined_share=round(float(D.joined.mean()), 4), date_min='2026-12-01', date_max='2026-12-03', n_days=3,
           legs_vetoed=int(len(V)), vetoed_unique=int(V.drop_duplicates(['ticker','side']).shape[0]), tickets_touched=int(V.oid.nunique()),
           E_miss_removed_model_p=round(float((1 - V.model_p.astype(float)).sum()), 3), E_miss_removed_cal=round(float((1 - V.cal.astype(float)).sum()), 3),
           actual_misses_in_vetoed=int((V.y == 0).sum()), by_day_legs=D.groupby('day').size().to_dict(), by_day_vetoed=V.groupby('day').size().to_dict(),
           total_E_miss_all_legs_model_p=round(float((1 - D.model_p.astype(float)).sum()), 3),
           vetoed_rows=V.to_dict('records'),
           note='Descriptive on the gap>=+3 rule over ALL asks (not the model_p>=.80 restriction, which has no testable n). Counts legs, not tickets; a vetoed leg would make its ticket invalid/re-priced, so E[miss] change here is a per-leg sum, not a ticket-level recompute.')
json.dump(out, open(f'{SD}/exp189_partA_receipts_results.json', 'w'), indent=1, default=str)
print({k: v for k, v in out.items() if k != 'vetoed_rows'}); print(V.head(20).to_string())
