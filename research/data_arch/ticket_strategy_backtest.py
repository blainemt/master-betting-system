"""Ticket-construction backtest on placed Kalshi legs, pre-holdout only (slate_date < 2026-12-28).
Design window: slates 2026-12-01..2026-12-20. Validation window: 2026-12-21..2026-12-27.
The 12/28-2/25 holdout is never read.
Payout proxy = product(1/ask) of legs (independent-pricing approximation; real RFQ combo quotes can differ).
One leg per game (highest ask) to limit same-game correlation, unless noted.
"""
import sys, json, math, collections, itertools
sys.path.insert(0, 'research/data_arch')
from leg_universe import load, mp, game_key

L = [d for d in load() if d.get('ask') is not None]
DESIGN = lambda s: s <= '2026-12-20'
VALID = lambda s: '2026-12-21' <= s <= '2026-12-27'

BAD_MARKETS = {'KXNCAAMBTOTAL', 'KXNBAPTSPROT', 'KXNFLRECPROT', 'KXNFLRECYDSPROT', 'KXNFLSPREAD'}

def eligible(d, rule):
    a = d['ask']
    if a < rule['min_ask'] or a > rule.get('max_ask', 0.995):
        return False
    if rule.get('exclude_bad') and d['market'] in BAD_MARKETS:
        return False
    if rule.get('sports') and d['sport'] not in rule['sports']:
        return False
    if rule.get('side') and d['side'] != rule['side']:
        return False
    if rule.get('pregame_only') and d.get('placed_in_game') is True:
        return False
    m = mp(d)
    if rule.get('model_floor') is not None:
        if m is None or m < rule['model_floor']:
            return False
    if rule.get('model_not_below_ask') and m is not None and m < a - rule.get('tol', 0.0):
        return False
    if rule.get('drop_big_model_edge') and m is not None and m - a >= 0.05:
        return False
    if rule.get('minutes_gate') and d.get('player') and d['sport'] in ('nba',):
        lm = d.get('l5_min') if d.get('l5_min') is not None else d.get('season_min')
        if lm is not None and lm < 25:
            return False
    return True

def slate_pool(slate, rule):
    v = [d for d in L if d['slate_date'] == slate and eligible(d, rule)]
    if rule.get('one_per_game', True):
        g = collections.defaultdict(list)
        for d in v:
            g[game_key(d['ticker'])].append(d)
        v = [max(x, key=lambda d: (d['ask'], mp(d) or 0)) for x in g.values()]
    # rank: highest ask first (safest), tie by model
    v.sort(key=lambda d: (-d['ask'], -(mp(d) or 0)))
    return v

def build(pool, target, max_legs=None):
    legs, mult = [], 1.0
    for d in pool:
        if mult >= target:
            break
        if max_legs and len(legs) >= max_legs:
            break
        legs.append(d)
        mult *= 1 / d['ask']
    return legs, mult

def evaluate(rule, targets, window, max_legs=None):
    slates = sorted(set(d['slate_date'] for d in L if window(d['slate_date'])))
    out = {}
    for t in targets:
        res = []
        for s in slates:
            pool = slate_pool(s, rule)
            legs, mult = build(pool, t, max_legs)
            if not legs:
                continue
            miss = sum(d['result'] == 'miss' for d in legs)
            res.append(dict(slate=s, n=len(legs), mult=round(mult, 2), reached=mult >= t * 0.9, miss=miss, won=miss == 0,
                            exp_win=round(math.prod(d['ask'] for d in legs), 4)))
        n = len(res)
        out[str(t)] = dict(tickets=n, won=sum(r['won'] for r in res), reached=sum(r['reached'] for r in res),
                           avg_legs=round(sum(r['n'] for r in res) / n, 1) if n else 0,
                           avg_mult=round(sum(r['mult'] for r in res) / n, 2) if n else 0,
                           pnl_2p50=round(sum((2.5 * r['mult'] if r['won'] else 0) - 2.5 for r in res), 2),
                           detail=res)
    return out

RULES = {
    'R0_ask90': dict(min_ask=0.90),
    'R1_ask93': dict(min_ask=0.93),
    'R2_ask95': dict(min_ask=0.95),
    'R3_ask93_nobad': dict(min_ask=0.93, exclude_bad=True),
    'R4_ask93_nobad_pregame': dict(min_ask=0.93, exclude_bad=True, pregame_only=True),
    'R5_ask90_nobad_model': dict(min_ask=0.90, exclude_bad=True, model_floor=0.90, drop_big_model_edge=True, minutes_gate=True, pregame_only=True),
    'R6_ask93_nobad_model_minutes': dict(min_ask=0.93, exclude_bad=True, drop_big_model_edge=True, minutes_gate=True, pregame_only=True),
    'R7_ask95_nobad': dict(min_ask=0.95, exclude_bad=True, pregame_only=True),
    'R8_ask90_no_side': dict(min_ask=0.90, side='no', exclude_bad=True, pregame_only=True),
}
TARGETS = [3, 5, 10, 20, 50]
report = {}
for name, rule in RULES.items():
    report[name] = {'design': evaluate(rule, TARGETS, DESIGN), 'validation': evaluate(rule, TARGETS, VALID)}
json.dump(report, open('research/data_arch/ticket_strategy_backtest.json', 'w'), indent=1)
for name in RULES:
    for w in ('design', 'validation'):
        line = []
        for t in TARGETS:
            o = report[name][w][str(t)]
            line.append(f"{t}x:{o['won']}/{o['tickets']} avg{o['avg_mult']}x legs{o['avg_legs']} pnl${o['pnl_2p50']}")
        print(name, w, ' | '.join(line))
