"""Forward-tracked unders: Model % vs actual hit rate for graded PREGAME under picks.

Sources (deduped to the earliest capture per exact contract league/event/player/market/line):
pick_log (production + real entries; post-start and placed-in-game rows excluded) and official graded lists.
Read-only. Supports the "unders-only list" decision: a market qualifies only on forward evidence.
"""
import json
import math
from collections import defaultdict

BUCKETS = [(0, .5), (.5, .6), (.6, .7), (.7, .8), (.8, .89), (.89, 1.0001)]
QUALIFY_N = 100          # forward legs needed before a market can join an unders-only list
QUALIFY_LO = 0.60        # Wilson lower bound must clear this hit rate


def wilson(k, n, z=1.96):
    if not n: return None, None
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - h) / d, (c + h) / d


def rows(c, selection='under'):
    if selection not in ('under', 'over'):
        raise ValueError('selection must be under or over')
    out = {}
    q = """SELECT p.id, p.shown_at, p.league, p.event_id, p.player, p.market, p.selection, p.line, p.venue, p.model_prob,
                  p.result, p.flags, coalesce(p.start_utc, e.start_utc) AS st
           FROM pick_log p LEFT JOIN events e USING(event_id)
           WHERE p.selection=? AND p.result IN ('win','loss') AND p.model_prob IS NOT NULL ORDER BY p.shown_at, p.id"""
    for r in c.execute(q, (selection,)):
        r = dict(r)
        if 'placed_in_game' in (r['flags'] or '') or not r['st'] or not r['shown_at'] < r['st']: continue
        key = (r['league'], r['event_id'], r['player'] or '', r['market'], r['line'])
        out.setdefault(key, dict(source='pick_log', league=r['league'], market=r['market'], venue=r['venue'], player=r['player'],
                                 line=r['line'], p=r['model_prob'], y=int(r['result'] == 'win'), date=r['st'][:10]))
    try:
        import daily_top50
        for snap in sorted(daily_top50.official(c, '*'), key=lambda s: s['created_at']):
            grades = dict(c.execute('SELECT idx, result FROM list_grades WHERE snapshot_id=?', (snap['id'],)).fetchall())
            for i, r in enumerate(snap['rows']):
                if r.get('selection') != selection or grades.get(i) not in ('win', 'loss') or r.get('hit_prob') is None: continue
                cap = r.get('frozen_at') or r.get('shown_at') or snap['created_at']
                if not r.get('start_utc') or not cap < r['start_utc']: continue
                key = (r.get('league'), r.get('event_id'), r.get('player') or '', r.get('market'), r.get('line'))
                out.setdefault(key, dict(source='list', league=r.get('league'), market=r.get('market'), venue=r.get('venue'),
                                         player=r.get('player'), line=r.get('line'), p=r['hit_prob'], y=int(grades[i] == 'win'),
                                         date=r['start_utc'][:10]))
    except Exception:
        pass  # lists are optional evidence; pick_log alone still renders
    return list(out.values())


def summarize(rs):
    n = len(rs); k = sum(r['y'] for r in rs)
    lo, hi = wilson(k, n)
    mp = sum(r['p'] for r in rs) / n if n else None
    return dict(n=n, hits=k, hit_rate=k / n if n else None, model=mp, gap=(k / n - mp) if n else None, lo=lo, hi=hi)


def report(c):
    rs = rows(c)
    by = lambda f: {k: summarize(v) for k, v in sorted(_group(rs, f).items(), key=lambda kv: -len(kv[1]))}
    bucket = lambda r: next((f'{lo:.0%}–{min(hi, 1):.0%}' for lo, hi in BUCKETS if lo <= r['p'] < hi), '?')
    markets = by(lambda r: f"{r['league']} · {str(r['market']).removeprefix('PROP:player_').replace('_', ' ')}")
    qualifies = {m: s for m, s in markets.items() if s['n'] >= QUALIFY_N and s['lo'] is not None and s['lo'] >= QUALIFY_LO}
    return dict(overall=summarize(rs), buckets={b: s for b, s in sorted(by(bucket).items())}, markets=markets,
                venues=by(lambda r: r['venue'] or '?'), dates={d: s for d, s in sorted(by(lambda r: r['date']).items())},
                qualifies=qualifies, n_rows=len(rs))


def _group(rs, f):
    g = defaultdict(list)
    for r in rs: g[f(r)].append(r)
    return g
