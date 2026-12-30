"""Per-sport / per-market calibration of placed Kalshi legs, pre-holdout only (slate < 2026-12-28).
Read-only on research/loss_autopsy/legs_all.jsonl. Dedupes legs reused across tickets by (ticker, side)."""
import json, collections, math
rows = {}
for l in open('research/loss_autopsy/legs_all.jsonl'):
    d = json.loads(l)
    sd = d.get('slate_date') or d.get('date')
    if not sd or sd >= '2026-12-28':
        continue
    if d.get('result') not in ('hit', 'miss'):
        continue
    k = (d['ticker'], d.get('side'))
    if k in rows:
        continue
    rows[k] = d

def brier(ps, ys):
    return sum((p - y) ** 2 for p, y in zip(ps, ys)) / len(ps) if ps else None

def ll(ps, ys):
    e = 1e-6
    return -sum(y * math.log(max(p, e)) + (1 - y) * math.log(max(1 - p, e)) for p, y in zip(ps, ys)) / len(ps) if ps else None

def ece(ps, ys, bins=10):
    b = collections.defaultdict(list)
    for p, y in zip(ps, ys):
        b[min(int(p * bins), bins - 1)].append((p, y))
    return sum(len(v) * abs(sum(p for p, _ in v) / len(v) - sum(y for _, y in v) / len(v)) for v in b.values()) / len(ps)

def summ(ds):
    ys = [1 if d['result'] == 'hit' else 0 for d in ds]
    ask = [d['ask'] for d in ds if d.get('ask') is not None]
    mp = [(d.get('cal_p') if d.get('cal_p') is not None else d.get('model_p')) for d in ds]
    have_m = [(m, y) for m, y in zip(mp, ys) if m is not None]
    have_a = [(d['ask'], y) for d, y in zip(ds, ys) if d.get('ask') is not None]
    out = dict(n=len(ds), hit=round(sum(ys) / len(ys), 4))
    if have_a:
        pa = [p for p, _ in have_a]; ya = [y for _, y in have_a]
        out.update(mean_ask=round(sum(pa) / len(pa), 4), brier_ask=round(brier(pa, ya), 4), ll_ask=round(ll(pa, ya), 4), ece_ask=round(ece(pa, ya), 4))
    if have_m:
        pm = [p for p, _ in have_m]; ym = [y for _, y in have_m]
        out.update(n_model=len(pm), mean_model=round(sum(pm) / len(pm), 4), brier_model=round(brier(pm, ym), 4), ll_model=round(ll(pm, ym), 4), ece_model=round(ece(pm, ym), 4))
    # model vs market on same rows
    both = [((d.get('cal_p') if d.get('cal_p') is not None else d.get('model_p')), d['ask'], y) for d, y in zip(ds, ys) if d.get('ask') is not None and (d.get('cal_p') is not None or d.get('model_p') is not None)]
    if both:
        out['brier_model_same'] = round(brier([b[0] for b in both], [b[2] for b in both]), 4)
        out['brier_ask_same'] = round(brier([b[1] for b in both], [b[2] for b in both]), 4)
        out['model_beats_market'] = out['brier_model_same'] < out['brier_ask_same']
    return out

allr = list(rows.values())
res = {'n_unique_legs': len(allr), 'window': [min(d['slate_date'] for d in allr), max(d['slate_date'] for d in allr)]}
by = collections.defaultdict(list)
for d in allr:
    by[d['sport']].append(d)
res['by_sport'] = {s: summ(v) for s, v in sorted(by.items())}
bm = collections.defaultdict(list)
for d in allr:
    bm[(d['sport'], d['market'])].append(d)
res['by_sport_market'] = {f'{s}|{m}': summ(v) for (s, m), v in sorted(bm.items()) if len(v) >= 30}
# high-prob legs only (>=0.85 ask), the ladder regime
hi = collections.defaultdict(list)
for d in allr:
    if d.get('ask') is not None and d['ask'] >= 0.85:
        hi[d['sport']].append(d)
res['by_sport_ask_ge_85'] = {s: summ(v) for s, v in sorted(hi.items())}
json.dump(res, open('research/data_arch/sport_parity.json', 'w'), indent=1)
print(json.dumps(res, indent=1))
