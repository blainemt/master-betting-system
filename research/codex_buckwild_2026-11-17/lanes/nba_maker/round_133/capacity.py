"""Synthetic disjoint-witness selection. Does not certify executions or connect to a venue."""


def select(claims):
    """Claims are (unique claim_id, nonempty list of (canonical_trade_id, unit_index)).

    Canonical IDs and independently valid witness sets are asserted by the caller.
    Selection is greedy, all-or-nothing, and is not an execution simulation.
    """
    if not isinstance(claims, list):
        raise ValueError('claims must be a list')
    prepared, claim_ids = [], set()
    for claim in claims:
        if not isinstance(claim, tuple) or len(claim) != 2:
            raise ValueError('invalid claim')
        name, units = claim
        if not isinstance(name, str) or not name.strip() or name in claim_ids:
            raise ValueError('invalid or duplicate claim id')
        if not isinstance(units, list) or not units:
            raise ValueError('empty or invalid witness')
        unique = set()
        for unit in units:
            if not isinstance(unit, tuple) or len(unit) != 2:
                raise ValueError('invalid unit')
            trade, index = unit
            if (not isinstance(trade, str) or not trade.strip() or
                    type(index) is not int or index < 0):
                raise ValueError('invalid unit identity')
            if unit in unique:
                raise ValueError('duplicate unit inside claim')
            unique.add(unit)
        claim_ids.add(name)
        prepared.append((name, unique))
    used, accepted, rejected = set(), [], []
    for name, units in prepared:
        if units.isdisjoint(used):
            accepted.append(name)
            used.update(units)
        else:
            rejected.append(name)
    return {'accepted': accepted, 'rejected': rejected}
