#!/usr/bin/env python3
"""GB-221 item 6 sensitivity: same more-legs construction, but on the WIDER qualifying pool that the
leg_veto lane's coverage / sharp-only in-house model work is meant to unlock: ask 0.85-0.95 and
best_p (in-house model or sharp) >= 0.85, protected props only, allowed sports, same Kalshi
compatibility. Shows what more-legs can pay once the qualifying pool is wide. Descriptive only."""
import json, sys, math, collections, statistics
sys.path.insert(0, '/workspace/master-betting'); sys.path.insert(0, '/workspace/master-betting/research/accel/ladder')
import replay_more_legs as RP
import more_legs_ladder as ML
import fill_curve as FC

cfg = dict(RP.v.load_cfg())
compat = RP.compatible_fn(cfg)

def wide_ok(l):
    a = RP.num(l.get('side_ask')); b = RP.num(l.get('best_p'))
    if a is None or not (0.85 - 1e-9 <= a <= 0.95 + 1e-9) or b is None or b < 0.85 - 1e-9:
        return False
    if l.get('sport') not in cfg.get('allowed_sports', []):
        return False
    tk = str(l['ticker'])
    if (l.get('kind') in ('prop', 'player_prop') or RP.v.is_prop(l)) and 'PROT' not in tk.split('-')[0].upper():
        return False
    return True

def rank(l):
    a = float(l['side_ask']); b = RP.num(l.get('best_p')) or 0
    pref = 0.85 - 1e-9 <= a <= 0.92 + 1e-9
    score = (b - a) + 0.35 * (-math.log(a))
    return (0 if pref else 1, -round(score, 8), str(l['ticker']))

out = []
for day in ['2026-12-27', '2026-12-28', '2026-12-29', '2026-12-30']:
    for slot, hh in {'AM': ['0930', '1030', '1200'], 'PM': ['1525', '1600', '1800']}.items():
        f = RP.snap_for(day, hh)
        if not f:
            continue
        d = json.load(open(f))
        legs, seen = [], set()
        for l in d.get('legs', []):
            tk = l.get('market_ticker') or l.get('ticker')
            if RP.tdate(tk) != day or (tk, str(l.get('side')).lower()) in seen:
                continue
            seen.add((tk, str(l.get('side')).lower()))
            legs.append(RP.prep(l))
        w = [l for l in legs if wide_ok(l)]
        strict = [l for l in legs if RP.qualifies(l, cfg)]
        row = dict(day=day, slot=slot, wide_qualifying=len(w), strict_qualifying=len(strict), tiers={})
        for t in (250.0, 500.0, 1000.0):
            sel = ML.extend([], w, ML.POSTED_NEEDED.get(t), compat, rank)
            s = RP.summarize(sel)
            s['reached_posted_target'] = (ML.POSTED_NEEDED.get(t) is None) or ML.posted(sel) >= ML.POSTED_NEEDED[t]
            row['tiers'][str(int(t))] = s
        out.append(row)
        print(f"== {day} {slot} wide={len(w)} strict={len(strict)}")
        for t, s in row['tiers'].items():
            print(f"  {t:>5} legs={s['legs']:3d} posted={s['posted']:10.1f} estF={s['est_filled']:7.1f} reached={s['reached_posted_target']} leg_hit={s['leg_hit']} ({s['leg_hits']}/{s['graded']}) mean_best_p_floor_ok min_ask={s['min_ask']} all_hit={s['all_hit']}")
json.dump(out, open('/workspace/master-betting/research/accel/ladder/replay_widened.json', 'w'), indent=1)
