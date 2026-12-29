"""Resolve exact captured Kalshi contracts without guessing a team or a sign.

Only the paper scanner imports this module. A conventional spread handicap
and the actual settlement inequality are deliberately separate fields.
"""
import json
import math
import re

from common import market, number

ALIASES = {
    'nba': {'NO': 'NOP', 'NY': 'NYK', 'GS': 'GSW', 'SA': 'SAS', 'UTAH': 'UTA', 'WSH': 'WAS', 'PHO': 'PHX'},
    'nhl': {'LA': 'LAK', 'NJ': 'NJD', 'SJ': 'SJS', 'TB': 'TBL', 'WAS': 'WSH', 'VEG': 'VGK'},
    'nfl': {'LA': 'LAR', 'WSH': 'WAS', 'JAC': 'JAX'},
}


def canonical_offer(snapshot, event, exchange):
    if exchange not in ('yes', 'no'):
        raise ValueError('exchange side must be yes or no')
    raw = json.loads(snapshot['raw_json'])
    sport = str(snapshot['league']).lower()
    mk = market(snapshot['market'])
    errors = []
    floor = number(raw.get('floor_strike'))
    stored_floor = number(snapshot.get('floor_strike'))
    if floor is not None and stored_floor is not None and floor != stored_floor:
        errors.append('raw and captured settlement thresholds disagree')
    # A row from an older schema without the raw threshold is not exact proof.
    line = number(snapshot.get('line'))
    fields = dict(market=mk, side='over' if exchange == 'yes' else 'under', team='',
                  line=line, settlement_stat='count', settlement_threshold=floor,
                  settlement_comparator='>' if exchange == 'yes' else '<=',
                  event_mapping_certified=False)
    if mk != 'ml':
        if raw.get('strike_type') != 'greater' or floor is None or raw.get('cap_strike') is not None:
            errors.append('unsupported or missing exact settlement inequality')
    if mk in ('ml', 'spread', 'team_total'):
        def alias(value):
            value = str(value or '').upper()
            return ALIASES.get(sport, {}).get(value, value)
        suffix = str(snapshot['ticker']).split('-', 2)[-1]
        match = re.fullmatch(r'([A-Z]+)(?:-?\d+(?:\.\d+)?)?', suffix)
        target = alias(match.group(1)) if match else ''
        home, away = alias(event.get('home_abbr')), alias(event.get('away_abbr'))
        if not home or not away or home == away or target not in (home, away):
            errors.append('unverified ticker team and event home/away mapping')
            fields.update(side='unknown', team=target)
        else:
            ticker_side = 'home' if target == home else 'away'
            selected = ticker_side if exchange == 'yes' else ('away' if ticker_side == 'home' else 'home')
            fields.update(team=target if mk == 'team_total' else (home if selected == 'home' else away),
                          ticker_team=target, ticker_team_side=ticker_side)
            if mk in ('ml', 'spread'):
                fields['side'] = selected
            if mk == 'ml':
                fields.update(line=None, settlement_stat='winner', settlement_threshold=None,
                              settlement_comparator='wins' if exchange == 'yes' else 'does_not_win')
            elif mk == 'spread' and floor is not None:
                if line is not None and line != -floor:
                    errors.append('captured spread handicap disagrees with settlement threshold')
                # YES: selected margin > strike; NO includes equality.
                fields.update(line=-floor if exchange == 'yes' else floor,
                              settlement_stat=selected + '_margin',
                              settlement_threshold=floor if exchange == 'yes' else -floor,
                              settlement_comparator='>' if exchange == 'yes' else '>=')
            elif mk == 'team_total':
                fields['settlement_stat'] = ticker_side + '_score'
    elif mk == 'total':
        fields['settlement_stat'] = 'game_total'
    elif not mk.startswith('player_'):
        errors.append('unsupported market family')
    if mk.startswith('player_') and floor is not None and line is not None and math.floor(line) != math.floor(floor):
        errors.append('captured player line disagrees with settlement threshold')
    fields['event_mapping_certified'] = not errors
    return fields, errors


def pmf_probability(pmf, threshold, exchange):
    """Count support is 0,1,...; strict YES and its equality-inclusive NO."""
    values = [number(v) for v in pmf]
    if not values or any(v is None or v < 0 for v in values) or abs(sum(values) - 1) >= 1e-4:
        raise ValueError('invalid frozen PMF')
    if number(threshold) is None or exchange not in ('yes', 'no'):
        raise ValueError('unverified PMF settlement threshold or side')
    yes = sum(v for i, v in enumerate(values) if i > threshold)
    return min(1., max(0., yes if exchange == 'yes' else 1 - yes))
