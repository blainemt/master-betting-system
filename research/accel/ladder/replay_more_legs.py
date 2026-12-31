#!/usr/bin/env python3
"""GB-221 item 6 replay: on past prewarm-pool snapshots (the pool the placer builds from), rebuild the
live ordered ladder offline, then apply the more-legs construction to the 250x/500x/1000x tiers.
Compare posted multiple, curve-estimated filled multiple, leg count, per-leg quality (forward-
recalibrated model p, ask, realized hit rate) and realized all-legs-hit.

Qualifying legs = pool legs passing the live ordered-ladder checks that can be evaluated offline:
ask 0.85-0.95, forward-recalibrated in-house model p >= 0.85 and >= ask + fee, protected props only,
allowed sports, sharp disagreement <= 7pp. The mandatory model gate's fresh re-price and the side-first
check need live data and are not replayed, so the replayed qualifying pool is a superset of live.
Baseline = the live ordered_ladder.build on the same qualifying pool (offline cfg).
Descriptive replay; Dec 28-30 is the holdout and is reported, not used to tune anything.
Read-only. No bets, no RFQs."""
import json, glob, math, os, re, sys, collections, statistics
from pathlib import Path
ROOT = Path('/workspace/master-betting'); OUT = ROOT/'research/accel/ladder'
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(OUT))
from research.live_snipe import leg_policy_v2 as v
from research.live_snipe import ordered_ladder as ol
from research.live_snipe import forward_recal as FR
import more_legs_ladder as ML
import fill_curve as FC

R = json.load(open(ROOT/'research/accel/market_results.json'))
T = json.load(open(ROOT/'research/accel/tickets_raw.json'))
MON = {m: i+1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
DR = re.compile(r"-(\d\d)([A-Z]{3})(\d\d)")


def tdate(tk):
    m = DR.search(tk or '')
    return f"20{m.group(1)}-{MON[m.group(2)]:02d}-{int(m.group(3)):02d}" if m else None


def num(x):
    try:
        if x is None or isinstance(x, bool):
            return None
        f = float(x)
        return f if math.isfinite(f) else None
    except (TypeError, ValueError):
        return None


def outcome(tk, side):
    r = R.get(tk)
    if not r or r.get('result') not in ('yes', 'no'):
        return None
    return int(r['result'] == str(side).lower())


def fee(a):
    try:
        return float(FR.fee_per_contract(a))
    except Exception:
        return 0.07 * a * (1 - a)


def prep(l):
    d = dict(l)
    d['ticker'] = d.get('ticker') or d.get('market_ticker')
    ps = d.get('prob_source')
    mp = num(d.get('model_p')) if ps in ('model', 'model+sharp') else None
    rp = None
    if mp is not None:
        try:
            rc = FR.recalibrate(mp, d)
            rp = rc.get('recal_p') if rc.get('active') else mp
        except Exception:
            rp = mp
        d['cal_source'] = 'v2:replay'
        d['model_gate'] = {'ok': True, 'model_p': mp, 'recal_p': rp}
    d['_rp'] = rp
    return d


def qualifies(d, cfg):
    a = num(d.get('side_ask')); rp = d.get('_rp')
    if a is None or not (0.85 - 1e-9 <= a <= 0.95 + 1e-9):
        return False
    if rp is None or rp < 0.85 - 1e-9 or rp + 1e-9 < a + fee(a):
        return False
    if d.get('sport') not in cfg.get('allowed_sports', []):
        return False
    tk = str(d['ticker'])
    if d.get('kind') in ('prop', 'player_prop') and 'PROT' not in tk.split('-')[0].upper():
        return False
    if v.is_prop(d) and 'PROT' not in tk.split('-')[0].upper():
        return False
    sharp = num(d.get('sharp_p'))
    if sharp is not None and 0 < sharp < 1 and abs(rp - sharp) > 0.07 + 1e-12:
        return False
    return True


def compatible_fn(cfg):
    def ok(sel, l):
        return v._true_max_compatible(sel, l, cfg)
    return ok


def snap_for(day, hhmm_list):
    fs = sorted(glob.glob(str(ROOT/'data/prewarm_pool'/f'pool_{day.replace("-", "")}T*.json')))
    best = None
    for target in hhmm_list:
        c = [f for f in fs if f[-9:-5] <= target]
        if c:
            best = c[-1]; break
    return best


def summarize(legs):
    n = len(legs)
    outs = [outcome(l['ticker'], l.get('side')) for l in legs]
    graded = [o for o in outs if o is not None]
    rps = [l['_rp'] for l in legs if l.get('_rp') is not None]
    asks = [num(l.get('side_ask')) for l in legs if num(l.get('side_ask')) is not None]
    pm = ML.posted(legs)
    return dict(legs=n, posted=round(pm, 1), est_filled=round(FC.expected_filled(pm), 1),
                min_recal_p=round(min(rps), 4) if rps else None,
                mean_recal_p=round(statistics.mean(rps), 4) if rps else None,
                share_recal_ge85=round(sum(1 for p in rps if p >= 0.85 - 1e-9)/len(rps), 4) if rps else None,
                min_ask=round(min(asks), 3) if asks else None,
                graded=len(graded), leg_hits=sum(graded),
                leg_hit=round(sum(graded)/len(graded), 4) if graded else None,
                all_hit=(all(o == 1 for o in outs) if outs and len(graded) == n else None))


def main():
    cfg = dict(v.load_cfg())
    cfg['_ordered_strict'] = False  # offline: model_gate is synthesized from the snapshot's in-house model_p
    cfg['_ordered_side_first_off'] = True  # side-first needs live main lines; not replayable offline
    cfg['side_first_gate'] = False
    compat = compatible_fn(cfg)
    rank = lambda l: ol.rank(l, cfg)
    days = ['2026-12-27', '2026-12-28', '2026-12-29', '2026-12-30']
    slots = {'AM': ['0930', '1030', '1200'], 'PM': ['1525', '1600', '1800']}
    rows = []
    for day in days:
        for slot, hh in slots.items():
            f = snap_for(day, hh)
            if not f:
                continue
            d = json.load(open(f))
            legs = []
            seen = set()
            for l in d.get('legs', []):
                tk = l.get('market_ticker') or l.get('ticker')
                if tdate(tk) != day:
                    continue
                k = (tk, str(l.get('side')).lower())
                if k in seen:
                    continue
                seen.add(k)
                legs.append(prep(l))
            q = [l for l in legs if qualifies(l, cfg)]
            try:
                base, info = ol.build([dict(l) for l in q], [50.0, 100.0, 250.0, 500.0, 1000.0], dict(cfg))
            except Exception as e:
                print('build failed', f, type(e).__name__, e)
                continue
            new = ML.build_more_legs(base, q, compat, rank)
            row = dict(day=day, slot=slot, snapshot=os.path.basename(f), pool_day_legs=len(legs), qualifying=len(q), tiers={})
            for t in (250.0, 500.0, 1000.0):
                b = base.get(t) or base.get(int(t)) or []
                n_ = new.get(t) or new.get(int(t)) or []
                row['tiers'][str(int(t))] = dict(baseline=summarize(b), more_legs=summarize(n_))
            rows.append(row)
    # actual placed tickets by day and tier for reference
    actual = collections.defaultdict(list)
    for t in T:
        if t.get('paper') or t['slate'] not in days:
            continue
        asks = [num(l.get('side_ask')) for l in t['legs']]
        pm = math.prod(1/a for a in asks) if asks and all(asks) else None
        actual[(t['slate'], t.get('target'))].append(dict(tag=t['tag'], legs=t['n_legs'], posted=round(pm, 1) if pm else None,
                                                        fill=t.get('fill_mult')))
    res = dict(rows=rows, actual={f'{k[0]}|{k[1]}': v_ for k, v_ in actual.items()},
               posted_needed={str(k): v_ for k, v_ in ML.POSTED_NEEDED.items()})
    json.dump(res, open(OUT/'replay_more_legs.json', 'w'), indent=1, default=str)
    for r in rows:
        print(f"== {r['day']} {r['slot']} {r['snapshot']} pool_day_legs={r['pool_day_legs']} qualifying={r['qualifying']}")
        for t, x in r['tiers'].items():
            b, n_ = x['baseline'], x['more_legs']
            print(f"  {t:>5} base legs={b['legs']:3d} posted={b['posted']:8.1f} estF={b['est_filled']:7.1f} hit={b['leg_hit']} minrp={b['min_recal_p']} allhit={b['all_hit']}"
                  f" | more legs={n_['legs']:3d} posted={n_['posted']:8.1f} estF={n_['est_filled']:7.1f} hit={n_['leg_hit']} minrp={n_['min_recal_p']} allhit={n_['all_hit']}")


if __name__ == '__main__':
    main()
