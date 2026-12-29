"""Pure research helpers. No credentials, network, orders, or shared writes."""
from datetime import datetime, timezone
from decimal import Decimal, ROUND_CEILING
from pathlib import Path
import gzip
import json
import math
import sqlite3

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FIX = ROOT / 'research/codex_fix_newplayers_2026-11-02'
VERSION = 'kalshi-paper-system-2026-11-02-v1'


def stamp(value):
    try:
        t = datetime.fromisoformat(value.replace('Z', '+00:00'))
        return t.astimezone(timezone.utc) if t.tzinfo else None
    except (AttributeError, TypeError, ValueError):
        return None


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def connect(name):
    c = sqlite3.connect(f'file:{ROOT}/data/{name}.db?mode=ro', uri=True, timeout=30)
    c.row_factory = sqlite3.Row
    return c


def read_rows(path):
    with gzip.open(path, 'rt') as f:
        return [json.loads(s) for s in f]


def save(name, value):
    (HERE / name).write_text(json.dumps(value, indent=2, allow_nan=False, default=str)+'\n')


def write_rows(name, rows):
    with gzip.open(HERE / name, 'wt') as f:
        for r in rows:
            f.write(json.dumps(r, allow_nan=False, default=str)+'\n')


def fee(price, count=1, rate=.07, quantum='.01'):
    """Round *total debit* up; cent ceiling is conservative vs current centicent.

    Caller must supply the correct series multiplier/rate. Props normally have
    zero maker fees, special-series maker .0175, non-NFL-independent combos .035.
    Historical actual receipt fees always take precedence over this assumption.
    """
    if not number(price) or not 0 < price < 1 or not number(count) or count <= 0:
        raise ValueError('invalid contract price/count')
    p, n, a, q = map(Decimal, (str(price), str(count), str(rate), str(quantum)))
    if a < 0 or q <= 0:
        raise ValueError('invalid fee rate/rounding')
    if not a:
        return 0.
    cost = p*n
    debit = ((cost+a*n*p*(1-p))/q).to_integral_value(rounding=ROUND_CEILING)*q
    return float(debit-cost)


def cost(price, count=1, rate=.07, quantum='.01'):
    return price*count+fee(price, count, rate, quantum)


def kelly(p, unit_cost, fraction=.25):
    # f is the fraction of bankroll at risk, with all entry costs included.
    if not 0 < unit_cost < 1 or not 0 < p < 1:
        return 0.
    return max(0., fraction*(p-unit_cost)/(1-unit_cost))


def select(rows, n=6, min_edge=.03, haircut=.05, max_per_event=2):
    """Outcome-blind fixed research selector; one player across all markets."""
    pool = []
    for r in rows:
        if not .10 <= r['ask'] <= .90 or not number(r.get('model_p')):
            continue
        debit = cost(r['ask'])
        robust = max(.001, r['model_p']-haircut)
        if robust-debit < min_edge:
            continue
        pool.append(dict(r, cost=debit, p_risk=robust, net_edge=robust-debit))
    pool.sort(key=lambda r: (-r['net_edge']/r['cost'], r['ticker'], r['selection']))
    chosen, players, events = [], set(), {}
    for r in pool:
        who = (r.get('sport', 'nba'), r['player_key'])
        if who in players or events.get(r['event_id'], 0) >= max_per_event:
            continue
        chosen.append(r); players.add(who)
        events[r['event_id']] = events.get(r['event_id'], 0)+1
        if len(chosen) >= n:
            break
    return chosen
