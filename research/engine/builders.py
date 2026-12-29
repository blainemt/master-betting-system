"""Shared adapter for megaparlay, lockalts and coinflip; no venue side effects."""
from collections import defaultdict
import math
from .types import Leg


def price_groups(engine, legs, require_certified=True):
    """Price arbitrary canonical legs, using joint p within each game.

    Input rows: {game_id, leg: canonical Leg/dict}. Different-game independence
    is an explicit portfolio assumption. Current r2 has no certified groups;
    builders must opt into research mode to inspect it, never for admission.
    """
    groups=defaultdict(list)
    for row in legs:
        groups[str(row['game_id'])].append(row['leg'])
    if not groups:
        raise ValueError('at least one grouped leg required')
    prices={gid:engine.price(gid,values) for gid,values in groups.items()}
    if require_certified and not all(p['certified'] and p['promoted'] for p in prices.values()):
        raise ValueError('joint-engine-r2 is research only; no certified production admission')
    return dict(games=prices,joint_p=math.prod(p['joint_p'] for p in prices.values()),
        independence_across_games_assumed=True,certified=False,promoted=False)
