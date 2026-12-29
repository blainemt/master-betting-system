"""Paper exposure accounting; factor overlap is not a calibrated correlation."""
from collections import defaultdict


def game_key(leg):
    """Unknown events never imply a shared game; sport namespaces event IDs."""
    event = leg.get('event_id')
    return (leg.get('league'), str(event)) if event not in (None, '') else None


def factor_exposure(tickets, stake, max_game_legs=3):
    """Count stake once per ticket/factor, including duplicate ticket names.

    Legs counts occurrences across builds. Stake is overlapping capital at risk,
    not an allocation, loss forecast, or a sum to add across factors.
    """
    groups = {}
    total = len(tickets) * stake
    for index, (name, legs) in enumerate(tickets):
        for leg in legs:
            game = game_key(leg)
            factors = []
            if leg.get('player'):
                factors.append(('Player', (leg.get('league'), str(leg['player']).strip().casefold()), str(leg['player'])))
            if game:
                label = str(leg.get('game_label') or leg['event_id'])
                factors.append(('Game', game, label))
                if leg.get('selection') in ('over', 'under'):
                    factors.append(('Script (assumed)', (game, leg['selection']), label+' · '+leg['selection']))
            for kind, key, label in factors:
                row = groups.setdefault((kind, key), dict(kind=kind, label=label, legs=0, tickets={}, per_ticket=defaultdict(int)))
                row['legs'] += 1
                row['tickets'][index] = str(name)
                row['per_ticket'][index] += 1
    result = []
    for row in groups.values():
        count = len(row['tickets'])
        row.update(count=count, dollars=count*stake, share=count*stake/total if total else 0,
                   warning=row['kind']=='Game' and row['legs'] > max_game_legs,
                   max_in_ticket=max(row['per_ticket'].values()))
        result.append(row)
    return sorted(result, key=lambda r: (-r['count'], -r['legs'], r['kind'], r['label']))
