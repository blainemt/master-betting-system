"""Point-in-time feature primitives. Missing history returns None; future input fails."""
import math
import statistics
from forward_logger import timestamp

def history_asof(rows, decision):
    for r in rows:
        if timestamp(r['published_at']) > decision or timestamp(r['game_end_at']) >= decision:
            raise ValueError('future or unfinished game in feature history')
    return sorted(rows,key=lambda r:timestamp(r['game_end_at']),reverse=True)

def player_streak(rows,decision):
    h=history_asof(rows,decision)
    if len(h)<30: return None
    v=[float(r['value']) for r in h[:30]]
    if not all(math.isfinite(x) for x in v): return None
    sd=statistics.pstdev(v)
    if sd==0: return None
    return {'value':max(-2.5,min(2.5,(statistics.fmean(v[:5])-statistics.fmean(v))/sd)),
            'known_at':max(timestamp(r['published_at']) for r in h[:30]).isoformat()}

def matchup_allowance(rows, league_mean, league_published_at, decision):
    h=history_asof(rows,decision)
    if len(h)<15 or timestamp(league_published_at)>decision: return None
    v=[float(r['value']) for r in h[:15]]
    if not all(math.isfinite(x) for x in v) or not math.isfinite(float(league_mean)):return None
    return {'value':statistics.fmean(v)-float(league_mean),
            'known_at':max([timestamp(league_published_at)]+[timestamp(r['published_at']) for r in h[:15]]).isoformat()}
