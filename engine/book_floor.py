"""Sportsbook-anchored negative-binomial floor probabilities.

LIVE since slate 2026-10-30: Kalshi floor/soft-leg Model % = 50/50 blend of the
incumbent model and Book-NB (B1 promotion; Brier +0.0016 [+0.0002,+0.0033] on 281
soft floors, +0.015 [+0.006,+0.023] on 87 recorded Kalshi legs). Raw model falls back
when no book main line exists. Kill switch: BOOK_FLOOR_BLEND=0 (force on: =1).

T1 provenance: odds_hist modal paired no-vig main lines, 2023-25 fit;
NBA PTS/REB/AST/3PM r=8/12/12/8, NHL SOG r=8. Production report
sizes are frozen pre-2026-10 refits documented in B1_refit.json. No live
model probability is replaced. Integer book lines are rejected: their
conditional no-push probability does not identify an unconditional tail.
"""
import math
import os
from collections import Counter, defaultdict
from datetime import datetime
from functools import lru_cache
from statistics import median

from scipy.stats import nbinom
from models.harness import norm_name

SIZES = {('nba', 'points'): 8., ('nba', 'rebounds'): 12.,
         ('nba', 'assists'): 12., ('nba', 'threes'): 5.,
         ('nhl', 'shots_on_goal'): 8., ('nhl', 'points'): 2.}
PROVENANCE = 'B1 pre-2026-10 odds_hist refit; research/loop_runs/build_2026-10-29/B1_refit.json'
BOOKS = ('FanDuel', 'Pinnacle', 'Bovada', 'DraftKings', 'BetOnline.ag', 'BetRivers', 'BetMGM')


def stat_name(market):
    return market.removeprefix('PROP:').removeprefix('player_')


def dt(value):
    result = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if result.tzinfo is None: raise ValueError('timezone required')
    return result


@lru_cache(maxsize=32768)
def book_floor_prob(line, p_over_nv, floor_k, market, league):
    """P(X >= integer k); return None for unsupported/invalid book inputs."""
    size = SIZES.get((league, stat_name(market)))
    if size is None: return None
    try:
        line, p, k = float(line), float(p_over_nv), float(floor_k)
    except (TypeError, ValueError): return None
    if not all(map(math.isfinite, (line, p, k))) or line < 0 or not 0 < p < 1 or k != int(k): return None
    if abs(line % 1 - .5) > 1e-8: return None
    if k <= 0: return 1.
    lo, hi = 0., max(10., 2 * (line + 1))
    tail = lambda mu: float(nbinom.sf(math.floor(line), size, size / (size + mu)))
    while tail(hi) < p:
        hi *= 2
        if hi > 1e9: return None
    for _ in range(48):
        mid = (lo + hi) / 2
        if tail(mid) < p: lo = mid
        else: hi = mid
    mu = (lo + hi) / 2
    return float(nbinom.sf(int(k) - 1, size, size / (size + mu)))


LIVE_FROM = '2026-10-30'
BLEND_WEIGHT = .5
BLEND_PROVENANCE = 'B1 Book-NB 50/50 blend, promoted 2026-10-29 for slates >= 2026-10-30 (research/loop_runs/build_2026-10-29/B1_SUMMARY.md)'


def blend_live(slate_date):
    """Promoted blend is default-on for slates dated LIVE_FROM or later."""
    flag = os.environ.get('BOOK_FLOOR_BLEND')
    if flag == '0': return False
    if flag == '1': return True
    return str(slate_date)[:10] >= LIVE_FROM


def blended(model, book_nb, slate_date):
    """Return (live Model %, source). Falls back to the incumbent model without a usable Book-NB."""
    if model is None: return None, 'none'
    if not blend_live(slate_date): return model, 'model'
    try: b = float(book_nb)
    except (TypeError, ValueError): return model, 'model (no book line)'
    if not math.isfinite(b) or not 0 <= b <= 1: return model, 'model (no book line)'
    return (1 - BLEND_WEIGHT) * model + BLEND_WEIGHT * b, 'blend50(model,book_nb)'


# MR-37 (2026-12-08): NBA role-player points legs. Book-NB at p >= .80 with main line < 15 ran
# -2.9pp (2025) / -3.5pp (2026-27) too confident; flat cut fit on 2023-25 only, scored out of
# sample on 2026-27 (research/model_continuous/used_leg_fixes_2026-12-08/REPORT.md).
# Kill switch: NBA_ROLE_PTS_CUT=0. Applies to the Book-NB half only; row keeps pre_fix_p.
ROLE_PTS_CUT = -0.026037055150047155
ROLE_PTS_MAX_LINE = 15.0
ROLE_PTS_MIN_P = .80


def role_points_cut_live():
    return os.environ.get('NBA_ROLE_PTS_CUT') != '0'


def role_points_cut(league, stat, book_nb, anchor):
    """Return (book_nb_after_cut, applied). Only NBA points, main line < 15, Book-NB >= .80."""
    if not role_points_cut_live() or league != 'nba' or stat_name(stat) != 'points' or not anchor: return book_nb, False
    try:
        b, line = float(book_nb), float(anchor['line'])
    except (TypeError, ValueError, KeyError): return book_nb, False
    if not (math.isfinite(b) and math.isfinite(line)) or line >= ROLE_PTS_MAX_LINE or b < ROLE_PTS_MIN_P: return book_nb, False
    return min(1., max(0., b + ROLE_PTS_CUT)), True


def gate_passes(row):
    """Explicit opt-in only. Missing book coverage is retained, never imputed."""
    p = row.get('book_nb')
    return os.environ.get('BOOK_FLOOR_GATE') != '1' or p is None or p >= .80


def implied(price):
    price = float(price)
    if not math.isfinite(price) or price == 0: raise ValueError('invalid American odds')
    return 100 / (100 + price) if price > 0 else -price / (100 - price)


class QuoteIndex:
    """Paired quotes; latest snapshot per book, then modal strike across books.

    Both sides must share a fetch timestamp. No cross-time pairing. Selection
    is independent of the target floor and result. Modal ties favor closest
    no-vig to .5, then smaller strike. This is an inferred main-line proxy;
    quote stores do not expose a main-line flag. Missing coverage stays null.
    """
    def __init__(self, quotes=()):
        self.rows = defaultdict(list)
        pairs = defaultdict(dict)
        for q in quotes:
            try:
                if q['book'] not in BOOKS or q['selection'] not in ('over', 'under'): continue
                line = float(q['line'])
                if not math.isfinite(line) or line < 0: continue
                time = dt(q['fetched_at'])
                key = (q['league'], str(q['event_id']), norm_name(q['player']), stat_name(q['market']), q['book'], time, line)
                pairs[key][q['selection']] = implied(q['price'])
            except (TypeError, ValueError, KeyError): continue
        for key, sides in pairs.items():
            if set(sides) != {'over', 'under'}: continue
            self.rows[key[:4]].append(dict(book=key[4], time=key[5], line=key[6], p=sides['over'] / sum(sides.values())))

    @classmethod
    def from_connections(cls, master, snapshots, event_ids):
        ids = list(event_ids)
        if not ids: return cls()
        rows = []
        # Bound queries to the requested games; supplied connections must be read-only.
        for conn, table, book in ((master, 'quotes', 'book'), (snapshots, 'line_snapshot', 'source')):
            marks = ','.join('?' for _ in ids)
            sql = f"SELECT league,event_id,player,market,selection,line,price,fetched_at,{book} AS book FROM {table} WHERE event_id IN ({marks}) AND market LIKE 'PROP:%' AND player IS NOT NULL AND selection IN ('over','under') AND {book} != 'Kalshi'"
            rows.extend(dict(r) for r in conn.execute(sql, ids))
        return cls(rows)

    def anchor(self, league, event_id, player, market, start_utc, asof):
        start, cutoff = dt(start_utc), dt(asof)
        candidates = [q for q in self.rows.get((league, str(event_id), norm_name(player), stat_name(market)), [])
                      if q['time'] < start and q['time'] <= cutoff]
        latest = {}
        for q in candidates:
            if q['book'] not in latest or q['time'] > latest[q['book']]: latest[q['book']] = q['time']
        candidates = [q for q in candidates if q['time'] == latest[q['book']]
                      and abs(q['line'] % 1 - .5) < 1e-8]
        byline = defaultdict(list)
        for q in candidates: byline[q['line']].append(q)
        if not byline: return None
        line = min(byline, key=lambda x: (-len(byline[x]), abs(median(q['p'] for q in byline[x]) - .5), x))
        qq = byline[line]
        return dict(line=line, p_over_nv=median(q['p'] for q in qq), n_books=len(qq),
                    latest_at=max(q['time'] for q in qq).isoformat(),
                    earliest_at=min(q['time'] for q in qq).isoformat(),
                    method='latest-paired-per-book modal-line proxy',
                    books=sorted(q['book'] for q in qq))

    def fields(self, league, event_id, player, market, k, start_utc, asof):
        anchor = self.anchor(league, event_id, player, market, start_utc, asof)
        p = book_floor_prob(anchor['line'], anchor['p_over_nv'], k, market, league) if anchor else None
        return dict(book_nb=p, book_nb_anchor=anchor, book_nb_provenance=PROVENANCE)
