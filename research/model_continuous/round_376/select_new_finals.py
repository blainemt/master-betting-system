"""Offline selection only. Caller must supply a complete, independently verified scored-ID set.

This does not fetch, grade, establish terminal exchange settlement, authenticate the
status feed, or establish that the caller's scored-ID set is complete.
"""
def select_new_finals(priced_ids, statuses, scored_ids):
    def identifier(value):
        if not isinstance(value, str) or not value or value.strip() != value:
            raise ValueError('invalid game ID')
        return value

    priced = [identifier(x) for x in priced_ids]
    if len(priced) != len(set(priced)):
        raise ValueError('duplicate priced game ID')
    if not isinstance(scored_ids, (set, frozenset)):
        raise ValueError('explicit scored-ID set required')
    scored = {identifier(x) for x in scored_ids}
    if not scored.issubset(priced):
        raise ValueError('scored ID outside priced cohort')
    seen = set()
    selected = []
    for status in statuses:
        if not isinstance(status, dict):
            raise ValueError('invalid status record')
        game_id = identifier(status.get('game_id'))
        if game_id in seen or game_id not in priced:
            raise ValueError('duplicate or unknown status game ID')
        seen.add(game_id)
        state, completed = status.get('state'), status.get('completed')
        if (state, completed) not in (('pre', False), ('in', False), ('post', True)) or type(completed) is not bool:
            raise ValueError('ambiguous status')
        if state == 'post' and game_id not in scored:
            selected.append(game_id)
    return sorted(selected)
