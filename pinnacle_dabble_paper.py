"""Forward paper angle paper:pinnacle_vs_dabble (HYPOTHESES_R3.md §3). Recorder-only, no network.

Each Dabble prop leg with a two-sided Pinnacle quote at the identical event/market/player/strike,
captured within 10 minutes, whose Pinnacle power-devig fair probability on the Dabble-offered side
is >= .58, is frozen once (first observation) via edge_log.log_legs (pregame only).
Dabble payouts use base tables times per-pick multipliers (dabble_payouts.py).
Only tiers with a known payout alongside a standard partner count toward go-rule stats.
Go-rule stats also count only cross-game-eligible legs (another qualifying leg on a different event that slate-day),
since same-game picks get a reduced entry multiplier. Comparator: 2-leg All-In 57.74%.
"""
import json, os, random, sqlite3
from datetime import datetime, timezone, timedelta
from pathlib import Path

TAG = 'paper:pinnacle_vs_dabble'
TAG_FLOOR = 'paper:dabble_floor'
START = '2026-10-21'
THRESHOLD = .58
import dabble_payouts as dp
BREAK_EVEN = dp.DEFAULT_BREAK_EVEN  # 2-pick All-In, US 3x = sqrt(1/3) = 57.74%
WINDOW_S = 600
CAP = 200


def _db():
    root = Path(os.environ.get('MB_DATA_DIR', Path(__file__).resolve().parent/'data'))
    return Path(os.environ.get('MB_SNAPSHOT_DB', root/'snapshots.db'))


def _ts(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00'))


def implied(a):
    return 100/(a+100) if a > 0 else -a/(100-a)


def power_devig(po, pu):
    lo, hi = .00001, 100.
    for _ in range(80):
        k = (lo+hi)/2
        if po**k+pu**k > 1: lo = k
        else: hi = k
    k = (lo+hi)/2
    return po**k/(po**k+pu**k)


def all_matched(path=None, now=None, lookback_h=12):
    path = path or _db(); now = now or datetime.now(timezone.utc)
    if not Path(path).exists(): return []
    since = (now-timedelta(hours=lookback_h)).isoformat()
    with sqlite3.connect(f'file:{path}?mode=ro', uri=True) as c:
        rows = c.execute("SELECT source,league,event_id,market,player,selection,line,price,fetched_at FROM line_snapshot WHERE market LIKE 'PROP:%' AND source IN ('Dabble','Pinnacle') AND price IS NOT NULL AND fetched_at>=? AND fetched_at<=?", (since, now.isoformat())).fetchall()
    caps = {}
    for s, lg, e, m, p, sel, line, price, f in rows:
        caps.setdefault((s, lg, e, m, p, line, f), {})[sel] = price
    pin = {}
    for (s, lg, e, m, p, line, f), q in caps.items():
        if s == 'Pinnacle' and 'over' in q and 'under' in q: pin.setdefault((lg, e, m, p, line), []).append((f, q))
    out = []
    for (s, lg, e, m, p, line, f), q in sorted(caps.items(), key=lambda kv: kv[0][6]):
        if s != 'Dabble': continue
        near = [(abs((_ts(pf)-_ts(f)).total_seconds()), pf, pq) for pf, pq in pin.get((lg, e, m, p, line), [])]
        near = [x for x in near if x[0] <= WINDOW_S]
        if not near: continue
        _, pf, pq = min(near)
        fo = power_devig(implied(pq['over']), implied(pq['under']))
        for side, fair in (('over', fo), ('under', 1-fo)):
            if side not in q: continue
            out.append(dict(league=lg, event_id=e, market=m, player=p, line=line, selection=side, fair=fair, dabble_price=q[side], dabble_other=q.get('under' if side == 'over' else 'over'), dabble_at=f, pinnacle_at=pf, pinnacle=pq))
    return out


def candidates(path=None, now=None, lookback_h=12):
    return [x for x in all_matched(path, now, lookback_h) if x['fair'] >= THRESHOLD]


def _floor_key(x):
    return tuple(x[k] for k in ('event_id', 'player', 'market', 'selection'))


def _floor_options(path=None, now=None):
    out, seen = [], set()
    for x in all_matched(path, now):
        key = _floor_key(x)
        if key in seen: continue
        seen.add(key)  # Freeze the first matched observation, including its tier.
        tier = dp.leg_tier(x['dabble_price'], x['dabble_other'])
        if tier['multiplier'] is None: continue
        x = dict(x, **tier)
        x['leg_key'] = ':'.join(str(x[k]) for k in ('league', 'event_id', 'player', 'market', 'selection', 'line'))
        out.append(x)
    return out


def _floor_pairs(options):
    pairs = []
    for i, first in enumerate(options):
        for second in options[i+1:]:
            if first['event_id'] == second['event_id']: continue
            multipliers = [first['multiplier'], second['multiplier']]
            payout = dp.entry_payout(2, 'all_in', multipliers)
            if payout is None: continue
            ev = first['fair'] * second['fair'] * payout - 1
            if ev <= 0: continue
            pairs.append(dict(legs=[first, second], multipliers=multipliers,
                              entry_payout=payout, joint_ev=ev,
                              floor_lifted=dp.floor_lifted(2, multipliers),
                              confidence=[first['confidence'], second['confidence']],
                              flags=dp.payout_flags(2, multipliers)))
    used, out = set(), []
    for pair in sorted(pairs, key=lambda p: p['joint_ev'], reverse=True):
        keys = {_floor_key(x) for x in pair['legs']}
        if used & keys: continue
        used.update(keys)
        out.append(pair)
    return out


def floor_report(path=None, now=None):
    """Positive cross-event candidate pairs from recorder quotes, without logging."""
    return _floor_pairs(_floor_options(path, now))


def generate_floor(a, now=None):
    """Withdrawn floor angle; retained as a no-op for compatibility."""
    return []


def generate(a, now=None):
    import edge_log
    now = now or datetime.now(timezone.utc)
    if now.isoformat()[:10] < START: return []
    with a.db() as c:
        prev = [dict(r) for r in c.execute('SELECT event_id,player,market,selection,result,flags FROM pick_log WHERE flags LIKE ?', ('%'+TAG+'%',)) if TAG in json.loads(r['flags'] or '[]')]
    if sum(r['result'] in ('win', 'loss', 'push') for r in prev) >= CAP: return []
    seen = {(r['event_id'], r['player'], r['market']) for r in prev}
    legs = []
    for x in candidates(now=now):
        key = (x['event_id'], x['player'], x['market'])
        if key in seen: continue
        seen.add(key)
        with a.db() as c:
            ev = c.execute('SELECT start_utc FROM events WHERE event_id=?', (x['event_id'],)).fetchone()
        if not ev or not ev[0] or _ts(ev[0]) <= now: continue
        multiplier, status = dp.leg_multiplier(x['dabble_price'], x['dabble_other'])
        adj_be = dp.leg_break_even(multiplier=multiplier)
        details = dict(leg_multiplier=multiplier, leg_break_even=adj_be, adjustment=status, adjusted_break_even=adj_be, pinnacle_fair=x['fair'], pinnacle_over=x['pinnacle']['over'], pinnacle_under=x['pinnacle']['under'], pinnacle_at=x['pinnacle_at'], dabble_at=x['dabble_at'], dabble_other_side=x['dabble_other'], break_even=BREAK_EVEN, threshold=THRESHOLD)
        if status in (dp.BOOSTED, dp.SHIELDED): details['inferred_flag'] = dp.INFERRED_FLAG
        leg = dict(league=x['league'], event_id=x['event_id'], player=x['player'], market=x['market'], selection=x['selection'], line=x['line'], venue='Dabble', book='Dabble', venue_price=x['dabble_price'], venue_implied=implied(x['dabble_price']), p=x['fair'], p_model=x['fair'], p_market=x['fair'], fair_prob=x['fair'], start_utc=ev[0], paper_only=True, angle='pinnacle_vs_dabble', model_version='pinnacle_vs_dabble-v1', ranking_source=TAG, confidence='paper',
                   book_prices=[dict(book='Pinnacle', line=x['line'], selection=s, price=x['pinnacle'][s], captured_at=x['pinnacle_at']) for s in ('over', 'under')]+[dict(book='Dabble', line=x['line'], selection=x['selection'], price=x['dabble_price'], captured_at=x['dabble_at'])],
                   flags=['paper only', TAG, 'frozen_model=pinnacle_vs_dabble-v1', json.dumps(details, sort_keys=True)])
        leg['leg_key'] = ':'.join(str(leg[k]) for k in ('angle', 'league', 'event_id', 'player', 'market', 'selection', 'line'))
        legs.append(leg)
    if legs: edge_log.log_legs(a, legs)
    return legs


def _details(r):
    for f in json.loads(r.get('flags') or '[]') if isinstance(r.get('flags'), str) else r.get('flags') or []:
        if isinstance(f, str) and f.startswith('{'):
            try: return json.loads(f)
            except ValueError: pass
    return {}


def annotate(rows):
    """Adds adjustment status and cross-game eligibility (another qualifying leg, different event, same PT slate-day)."""
    from zoneinfo import ZoneInfo
    out = []
    for r in rows:
        d = _details(r)
        if 'leg_multiplier' in d:
            multiplier = d['leg_multiplier']
            status = d.get('adjustment') or dp.ADJUSTED
        else:
            multiplier, status = dp.leg_multiplier(r.get('venue_price'), d.get('dabble_other_side'))
            # Historical standard freezes predate recorded multipliers/prices.
            if d.get('adjustment') == dp.STANDARD:
                multiplier, status = 1.0, dp.STANDARD
        day = _ts(r['start_utc']).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat() if r.get('start_utc') else None
        out.append(dict(r, adjustment=status, leg_multiplier=multiplier, leg_break_even=dp.leg_break_even(multiplier=multiplier), slate_day=day))
    events = {}
    for r in out: events.setdefault(r['slate_day'], set()).add(r['event_id'])
    for r in out: r['cross_game_eligible'] = bool(r['slate_day'] and len(events[r['slate_day']] - {r['event_id']}) > 0)
    return out


def _hit(b, value=None):
    groups = {}
    for r in b: groups.setdefault(r['event_id'], []).append(value(r) if value else int(r['result'] == 'win'))
    hit = sum(sum(v) for v in groups.values())/len(b) if b else None
    ci = None
    if len(groups) >= 10:
        rng = random.Random(871); vals = list(groups.values()); boot = []
        for _ in range(3000):
            s = [x for g in rng.choices(vals, k=len(vals)) for x in g]; boot.append(sum(s)/len(s))
        boot.sort(); ci = [boot[74], boot[2924]]
    return dict(n=len(b), games=len(groups), hit_rate=hit, hit_ci95=ci)


def _joint_pairs(counted):
    """Greedy disjoint 2-pick All-In diagnostic, within each PT slate day."""
    days = {}
    for r in counted:
        fair = _details(r).get('pinnacle_fair')
        if fair is None:
            fair = r.get('market_nv')
        if fair is not None:
            days.setdefault(r['slate_day'], []).append((float(fair), r))
    pairs = []
    for legs in days.values():
        legs.sort(key=lambda x: x[0] * x[1]['leg_multiplier'], reverse=True)
        while legs:
            p, first = legs.pop(0)
            partner = next((i for i, (_, r) in enumerate(legs) if r['event_id'] != first['event_id']
                            and dp.entry_payout(2, 'all_in', [first['leg_multiplier'], r['leg_multiplier']]) is not None), None)
            if partner is None:
                continue
            q, second = legs.pop(partner)
            multipliers = [first['leg_multiplier'], second['leg_multiplier']]
            pairs.append((dp.entry_ev([p, q], multipliers),
                          int(first['result'] == second['result'] == 'win'),
                          dp.entry_break_even_product(2, multipliers)))
    size = len(pairs)
    return dict(n_pairs=size, mean_entry_ev=sum(x[0] for x in pairs)/size if size else None,
                pair_hit_rate=sum(x[1] for x in pairs)/size if size else None,
                mean_required_product_break_even=sum(x[2] for x in pairs)/size if size else None,
                entry='2-pick all_in', independent_legs=True)


def review(rows, n=dp.DEFAULT_LEGS, mode=dp.DEFAULT_MODE):
    """Gate on a game-clustered CI of hit minus each eligible leg's own break-even."""
    be = dp.break_even(n, mode)
    a = annotate(rows); b = [r for r in a if r.get('result') in ('win', 'loss')]
    counted = [r for r in b if r['cross_game_eligible']
               and dp.entry_payout(2, 'all_in', [r['leg_multiplier'], 1.0]) is not None
               and dp.leg_break_even(n, mode, r['leg_multiplier']) is not None]
    for r in counted:
        r['leg_break_even'] = dp.leg_break_even(n, mode, r['leg_multiplier'])
    main = _hit(counted)
    margin = _hit(counted, lambda r: int(r['result'] == 'win') - r['leg_break_even'])
    fair = [float(r['market_nv']) for r in counted if r.get('market_nv') is not None]
    return dict(main, floor_flags=dp.payout_flags(n), joint=_joint_pairs(counted), entry=f'{n}-pick {mode}', break_even=be, mean_pinnacle_fair=sum(fair)/len(fair) if fair else None,
                hit_gate=bool(margin['hit_ci95'] and margin['hit_ci95'][0] > 0),
                mean_leg_break_even=sum(r['leg_break_even'] for r in counted)/len(counted) if counted else None,
                mean_hit_minus_break_even=margin['hit_rate'], hit_minus_break_even_ci95=margin['hit_ci95'],
                frozen_boosted=sum(r['adjustment'] == dp.BOOSTED for r in a),
                frozen_shielded=sum(r['adjustment'] == dp.SHIELDED for r in a),
                frozen_unknown=sum(r['leg_multiplier'] is None for r in a),
                frozen=len(a), frozen_standard=sum(r['adjustment'] == dp.STANDARD for r in a),
                frozen_flagged_adjusted=sum(r['adjustment'] != dp.STANDARD for r in a),
                frozen_same_game_only=sum(not r['cross_game_eligible'] for r in a),
                all_legs=_hit(b), flagged_adjusted=_hit([r for r in b if r['adjustment'] != dp.STANDARD]),
                break_evens=dict(all_in={k: round(v, 4) for k, v in dp.all_in_break_evens().items()}, hedge={k: round(v, 4) for k, v in dp.hedge_break_evens().items()}))
