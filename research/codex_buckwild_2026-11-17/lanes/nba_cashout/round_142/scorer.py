#!/usr/bin/env python3
"""Offline calculation core. Inputs are normalized assertions, not exchange evidence."""
import math


def number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def level(price, size):
    return number(price) and 0 < price < 1 and number(size) and size >= 1


def selected_ask(opposite_bid, size):
    """Complement a bid on the opposite underlying side, preserving size."""
    if not level(opposite_bid, size):
        raise ValueError('invalid opposite bid or size')
    return 1 - opposite_bid, size


def fee(p):
    return .07 * p * (1-p)


def score(record):
    errors = []
    for key in ('capture_verified', 'finality_verified', 'rules_verified', 'terminal_verified'):
        if record.get(key) is not True:
            errors.append(key + '_missing')
    legs = record.get('legs')
    if not isinstance(legs, list) or not legs:
        return {'eligible': False, 'reasons': errors + ['invalid_legs']}
    statuses = []
    asks = []
    seen = set()
    games = set()
    for leg in legs:
        if not isinstance(leg, dict):
            errors.append('invalid_leg')
            continue
        ticker, side, state, game = (leg.get(k) for k in ('ticker', 'side', 'status', 'game'))
        if not isinstance(ticker, str) or not ticker or ticker in seen:
            errors.append('invalid_or_duplicate_ticker')
        else:
            seen.add(ticker)
        if side not in ('yes', 'no'):
            errors.append('invalid_side')
        if not isinstance(game, str) or not game:
            errors.append('invalid_game')
        else:
            games.add(game)
        statuses.append(state)
        if state not in ('won', 'lost', 'open'):
            errors.append('unknown_status')
        if state == 'open':
            if not level(leg.get('ask'), leg.get('ask_size')):
                errors.append('missing_or_invalid_open_ask')
            elif isinstance(ticker, str) and side in ('yes', 'no'):
                asks.append((leg['ask'], ticker, side))
    if 'won' not in statuses:
        errors.append('no_final_winner')
    if 'open' not in statuses:
        errors.append('no_open_leg')
    if 'lost' in statuses:
        errors.append('lost_leg')
    bid, size, payout = record.get('bid'), record.get('bid_size'), record.get('payout')
    if not level(bid, size):
        errors.append('missing_or_invalid_bid')
    if not number(payout) or payout not in (0, 1):
        errors.append('nonbinary_payout')
    entry = record.get('entry_ask')
    if entry is not None and not level(entry, record.get('entry_size')):
        errors.append('invalid_entry')
    if errors:
        return {'eligible': False, 'reasons': sorted(set(errors))}
    ask, ticker, side = min(asks)
    stressed_bid, stressed_ask = max(0, bid-.01), min(1, ask+.01)
    net_sale = bid-fee(bid)
    result = {'eligible': True, 'games': sorted(games),
              'cheapest': {'ask': ask, 'ticker': ticker, 'side': side},
              'sale_minus_hold': net_sale-payout,
              'sale_minus_hold_stress': stressed_bid-fee(stressed_bid)-payout,
              'ceiling_gap': net_sale-ask-fee(ask),
              'ceiling_gap_stress': stressed_bid-fee(stressed_bid)-stressed_ask-fee(stressed_ask),
              'sale_roi': None, 'hold_roi': None, 'sale_roi_stress': None}
    if entry is not None:
        cost = entry+fee(entry)
        stressed_entry = min(1, entry+.01)
        stressed_cost = stressed_entry+fee(stressed_entry)
        result.update(sale_roi=(net_sale-cost)/cost,
                      hold_roi=(payout-cost)/cost,
                      sale_roi_stress=(stressed_bid-fee(stressed_bid)-stressed_cost)/stressed_cost)
    return result


def game_components(game_sets):
    """Return lists of row indices, connected transitively by shared game IDs."""
    sets = [set(x) for x in game_sets]
    parent = list(range(len(sets)))
    def root(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    owner = {}
    for i, games in enumerate(sets):
        if not games or any(not isinstance(g, str) or not g for g in games):
            raise ValueError('each ticket requires valid game identities')
        for game in games:
            if game in owner:
                parent[root(i)] = root(owner[game])
            else:
                owner[game] = i
    groups = {}
    for i in range(len(sets)):
        groups.setdefault(root(i), []).append(i)
    return sorted(groups.values(), key=lambda x: x[0])
