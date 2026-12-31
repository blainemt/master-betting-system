#!/usr/bin/env python3
"""GB-221 item 6 SHADOW: build the more-legs 250x/500x/1000x tickets from the latest prewarm pool and
write them to research/accel/ladder/shadow/. Does not touch the placer, places nothing, sends no RFQs.

Decision (replay, research/accel/ladder/REPLAY_ITEM6.md): on the live strict qualifying pool the
more-legs build raises the estimated filled multiple only modestly (e.g. Dec 30 AM 250x tier 13.7x ->
25.3x) and never reaches the ~523x posted needed for a filled 250x, because only ~25-40 legs pass the
live model/fee checks. It becomes the default for 250x+ only once the qualifying pool is wide enough
(items 2-4) and forward shadow slates show higher filled multiples with every leg >= the 85% floor."""
import json, sys, datetime as dt
from pathlib import Path
ROOT = Path('/workspace/master-betting'); OUT = ROOT/'research/accel/ladder/shadow'
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT/'research/accel/ladder'))
import replay_more_legs as RP
import more_legs_ladder as ML
import fill_curve as FC


def main():
    cfg = dict(RP.v.load_cfg()); cfg.update(_ordered_strict=False, _ordered_side_first_off=True, side_first_gate=False)
    d = json.load(open(ROOT/'data/prewarm_pool/latest_pool.json'))
    legs, seen = [], set()
    for l in d.get('legs', []):
        k = (l.get('market_ticker') or l.get('ticker'), str(l.get('side')).lower())
        if k in seen:
            continue
        seen.add(k); legs.append(RP.prep(l))
    q = [l for l in legs if RP.qualifies(l, cfg)]
    base, _ = RP.ol.build([dict(l) for l in q], [50.0, 100.0, 250.0, 500.0, 1000.0], dict(cfg))
    new = ML.build_more_legs(base, q, RP.compatible_fn(cfg), lambda l: RP.ol.rank(l, cfg))
    out = dict(mode='shadow', generated_pt=dt.datetime.now().astimezone().isoformat(timespec='seconds'),
               pool_generated_pt=d.get('generated_pt'), pool_legs=len(legs), qualifying=len(q), tiers={})
    for t in (250.0, 500.0, 1000.0):
        b, n = base.get(t) or [], new.get(t) or []
        out['tiers'][str(int(t))] = dict(
            baseline=dict(legs=len(b), posted=round(ML.posted(b), 1), est_filled=round(FC.expected_filled(ML.posted(b)), 1)),
            more_legs=dict(legs=len(n), posted=round(ML.posted(n), 1), est_filled=round(FC.expected_filled(ML.posted(n)), 1),
                           posted_needed=ML.POSTED_NEEDED.get(t),
                           min_recal_p=min((l['_rp'] for l in n if l.get('_rp') is not None), default=None),
                           tickets=[dict(ticker=l['ticker'], side=l['side'], side_ask=l['side_ask'],
                                         recal_p=l.get('_rp')) for l in n]))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT/'latest.json').write_text(json.dumps(out, indent=1, default=str))
    stamp = dt.datetime.now().strftime('%Y%m%dT%H%M')
    (OUT/f'shadow_{stamp}.json').write_text(json.dumps(out, indent=1, default=str))
    print(json.dumps({k: {kk: {x: y for x, y in vv.items() if x != 'tickets'} for kk, vv in v.items()}
                      for k, v in out['tiers'].items()}))


if __name__ == '__main__':
    main()
