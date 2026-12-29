"""Read-only news opportunity scan; all pick writes go through edge_log.log_legs."""
import argparse
import json
import math
import os
import sqlite3
import statistics
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from models.harness import norm_name
from models.lab import vacated
from models.lab.kalshi_alt import artifact, bucket
from recorder.schedule import utc
from recorder.storage import path
from engine import opportunity
from research.lean import SQLiteRows

TAG = 'paper:news_opp'
MIN_DELTA = {'points': 1., 'rebounds': .5, 'assists': .5, 'threes': .3}
VENUES = ('Dabble', 'Underdog', 'FanDuel', 'Bovada', 'Kalshi')


def probability(price):
    price = float(price)
    if not math.isfinite(price) or price == 0:
        raise ValueError('invalid price')
    return 100/(price+100) if price > 0 else -price/(100-price)


def power_devig(a, b):
    """Same power de-vig as app.novig, without importing app or its workers."""
    pa, pb = probability(a), probability(b)
    lo, hi = .00001, 100.
    for _ in range(60):
        k = (lo+hi)/2
        if pa**k+pb**k > 1:
            lo = k
        else:
            hi = k
    k = (lo+hi)/2
    return pa**k/(pa**k+pb**k)


def updated_probability(line, p0, delta, dispersion):
    from scipy.optimize import brentq
    from scipy.stats import nbinom
    if not 0 < p0 < 1 or dispersion <= 0:
        raise ValueError('invalid anchor/dispersion')
    def sf(mu):
        return float(nbinom.sf(math.floor(line), dispersion, dispersion/(dispersion+mu)))
    hi = max(100., line*4)
    while sf(hi) < p0:
        hi *= 2
    mu = brentq(lambda m: sf(m)-p0, 1e-9, hi)
    return sf(max(1e-9, mu+delta))


def stale_quote(rows, cut, now):
    """Latest strictly pre-news capture; any subsequent price/line change rejects."""
    rows = [q for q in rows if utc(q['fetched_at']) <= utc(now)]
    before = [q for q in rows if utc(q['fetched_at']) < utc(cut)]
    if not before:
        return None
    stamp = max(utc(q['fetched_at']) for q in before)
    latest = [q for q in before if utc(q['fetched_at']) == stamp]
    identities = {(q['line'], q.get('price'), q.get('ask')) for q in latest}
    if len(identities) != 1:
        return None
    q = latest[-1]
    if any((r['line'], r.get('price'), r.get('ask')) != (q['line'], q.get('price'), q.get('ask')) for r in rows if utc(r['fetched_at']) >= utc(cut)):
        return None
    return q


def anchor(rows, line, cut):
    """Pre-news exact-strike Pinnacle, else paired FD+BOV median; latest capture."""
    pairs = {}
    for book in ('Pinnacle', 'FanDuel', 'Bovada'):
        qs = [q for q in rows if q['book'] == book and utc(q['fetched_at']) < utc(cut)]
        if not qs:
            continue
        stamp = max(utc(q['fetched_at']) for q in qs)
        capture = [q for q in qs if utc(q['fetched_at']) == stamp and q['line'] == line]
        sides = {s: [q for q in capture if q['selection'] == s] for s in ('over', 'under')}
        if any(len({q['price'] for q in sides[s]}) != 1 for s in sides):
            continue
        over, under = sides['over'][0], sides['under'][0]
        pairs[book] = (power_devig(over['price'], under['price']), [over, under])
    if 'Pinnacle' in pairs:
        return pairs['Pinnacle'][0], pairs['Pinnacle'][1], 'Pinnacle'
    if 'FanDuel' in pairs and 'Bovada' in pairs:
        return statistics.median([pairs[b][0] for b in ('FanDuel', 'Bovada')]), pairs['FanDuel'][1]+pairs['Bovada'][1], 'FD+BOV'
    return None


def _read():
    # All five tables are append-only. Freeze their ID ceilings in one short
    # read transaction, then reopen bounded cursors only when rows are needed.
    tables = ('news_event', 'event_snapshot', 'line_snapshot', 'kalshi_ladder_snapshot', 'injury_snapshot')
    with closing(sqlite3.connect(f'file:{path()}?mode=ro', uri=True)) as db:
        db.execute('BEGIN')
        ceilings = {t: db.execute('SELECT coalesce(max(id),0) FROM '+t).fetchone()[0] for t in tables}
    return {t: SQLiteRows(path(), t, max_id=ceilings[t]) for t in tables}


def _quotes(data, event_id=None):
    out = []
    def rows(table):
        source = data[table]
        if event_id is not None and isinstance(source, SQLiteRows):
            return source.filtered("league='nba' AND event_id=?", (event_id,))
        return source
    for r in rows('line_snapshot'):
        if event_id is not None and r['event_id'] != event_id:
            continue
        if r['league'] != 'nba' or r['selection'] not in ('over', 'under'):
            continue
        out.append(dict(r, book=r['source'], market=r['market'].removeprefix('PROP:')))
    for r in rows('kalshi_ladder_snapshot'):
        if event_id is not None and r['event_id'] != event_id:
            continue
        if r['league'] != 'nba' or not r['market'].startswith('PROP:'):
            continue
        for side, prefix in (('over', 'yes'), ('under', 'no')):
            out.append(dict(r, book='Kalshi', market=r['market'].removeprefix('PROP:'), selection=side, line=r['floor_strike'] if r['floor_strike'] is not None else r['line'], price=None, ask=r[prefix+'_ask'], size=r[prefix+'_ask_size']))
    return out


def _old_rows():
    master = Path(os.environ.get('MB_DATA_DIR', opportunity.ROOT/'data'))/'master.db'
    with sqlite3.connect(f'file:{master}?mode=ro', uri=True) as db:
        db.row_factory = sqlite3.Row
        rows = [dict(r) for r in db.execute("SELECT * FROM pick_log WHERE flags LIKE '%paper:news_opp%'")]
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='pick_settlement'").fetchone():
            settled = {r[0]: json.loads(r[1]) for r in db.execute('SELECT pick_id,payload FROM pick_settlement')}
            for r in rows:
                r.update(settled.get(r['id'], {}))
    return rows


def _identity(r):
    tags = json.loads(r['flags']) if isinstance(r['flags'], str) else r['flags']
    news = next((t for t in tags if t.startswith('news_event:')), None)
    return news, r['event_id'], norm_name(r['player']), r['market'], r['line'], r['venue']



def _metadata(row):
    tags = json.loads(row['flags']) if isinstance(row['flags'], str) else row['flags']
    for tag in tags:
        if tag.startswith('{'):
            value = json.loads(tag)
            if 'venue_break_even' in value and 'p0' in value:
                return value
    raise ValueError('missing frozen news opportunity metadata')


def settlement(row, quotes, snapshot):
    """Frozen exact-strike sharp CLV and single-leg ROI, including DFS proxies."""
    missing = dict(close_status='no close captured', close_nv=None, prob_clv=None, line_clv=None, profit=None)
    try:
        meta = _metadata(row); start = utc(row['start_utc'])
        # Survivors subsequently declared out before start are excluded, never losses.
        with sqlite3.connect(f'file:{snapshot}?mode=ro', uri=True) as db:
            db.row_factory = sqlite3.Row
            news = [dict(r) for r in db.execute('SELECT * FROM news_event WHERE sport=? AND event_id=?', (row['league'], row['event_id']))]
        if any(norm_name(n['player']) == norm_name(row['player']) and utc(n['first_seen_at']) < start and (n['kind'] == 'starter_scratched' or n['new_status'] in ('out', 'doubtful')) for n in news):
            return dict(missing, result='void', profit=0., news_opp_excluded=True)
        matched = [dict(q, book=q.get('book', q.get('source'))) for q in quotes if q['event_id'] == row['event_id'] and q['market'].removeprefix('PROP:') == row['market'] and norm_name(q.get('player') or '') == norm_name(row['player'])]
        ref = anchor(matched, row['line'], start)
        result = dict(missing)
        be = meta['venue_break_even']
        result['profit'] = (1/be-1) if row.get('result') == 'win' else -1. if row.get('result') == 'loss' else 0. if row.get('result') in ('void', 'push') else None
        if ref:
            over, sources, source = ref
            fair = over if row['selection'] == 'over' else 1-over
            result.update(close_status='captured', close_nv=fair, prob_clv=fair-be, close_at=max(q['fetched_at'] for q in sources), reference_source=source, news_opp_close_over=over)
        return result
    except (ValueError, TypeError, KeyError, sqlite3.Error, OSError):
        return missing


def review(rows):
    """Frozen GO/STOP gates and descriptive market-move calibration; no promotion."""
    import numpy as np
    from models.methods_m1.core import bootstrap
    unique = {}
    for row in sorted(rows, key=lambda r: (r.get('shown_at', ''), r.get('id', 0))):
        if not row.get('news_opp_excluded'):
            unique.setdefault(_identity(row), row)
    rows = list(unique.values())
    settled = [r for r in rows if r.get('result') in ('win', 'loss', 'push')]
    clv = [r for r in rows if r.get('prob_clv') is not None and r.get('result') != 'void']
    wins = sum(r['prob_clv'] > 0 for r in clv); n = len(clv)
    ci = None
    if n:
        z = 1.95996398454; p = wins/n; den = 1+z*z/n
        mid = (p+z*z/(2*n))/den; half = z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
        ci = [mid-half, mid+half]
    priced = [r for r in settled if r.get('profit') is not None]
    roi = bootstrap([r['event_id'] for r in priced], [r['profit'] for r in priced])['ci'] if priced else [None, None]
    news = {_identity(r)[0] for r in settled if _identity(r)[0]}
    go = len(settled) >= 200 and ci is not None and ci[0] > .5 and roi[0] is not None and roi[0] > 0 and len(news) >= 30
    stop = len(settled) >= 100 and ci is not None and ci[1] < .5
    x = []; y = []
    for r in clv:
        try:
            meta = _metadata(r)
            pair = (meta['p1']-meta['p0'], r['news_opp_close_over']-meta['p0'])
            x.append(pair[0]); y.append(pair[1])
        except (KeyError, ValueError):
            continue
    slope = float(np.cov(x, y, ddof=0)[0, 1]/np.var(x)) if len(x) >= 2 and np.var(x) > 0 else None
    binary = [r for r in settled if r.get('result') in ('win', 'loss')]
    return dict(n=len(settled), hit_rate=sum(r['result']=='win' for r in binary)/len(binary) if binary else None, roi=sum(r['profit'] for r in priced)/len(priced) if priced else None, mean_clv=sum(r['prob_clv'] for r in clv)/n if n else None, clv_n=n, distinct_news_events=len(news), clv_win_rate=wins/n if n else None, clv_ci95=ci, roi_ci95=roi, market_move_calibration_slope=slope, go=go, pause_new_entries=stop, status='GO criteria met; paper only' if go else 'stop: CLV failure' if stop else 'paper: collecting evidence', automatic_promotion=False)


def freeze(rows):
    from edge_log import log_legs
    old = _old_rows()
    if review(old).get('pause_new_entries'):
        return 0
    identities = {_identity(r) for r in old}; fresh = []
    for r in rows:
        identity = _identity(r)
        if identity not in identities:
            fresh.append(r); identities.add(identity)
    if not fresh:
        return 0
    # Match recorder.news.freeze's application/log_legs interface, without app import
    # (which can start schedulers). This adapter only supplies the existing DB handle.
    from contextlib import contextmanager
    class Store:
        @staticmethod
        @contextmanager
        def db():
            master = Path(os.environ.get('MB_DATA_DIR', opportunity.ROOT/'data'))/'master.db'
            with sqlite3.connect(master, timeout=30) as db:
                db.row_factory = sqlite3.Row
                yield db
    return log_legs(Store, fresh)


_HIST = {}


def _history(ttl=3600):
    """Box-score history, cached per process for an hour (the recorder calls scan every minute)."""
    import time
    if not _HIST or time.time() - _HIST['at'] > ttl:
        _HIST.update(at=time.time(), rows=vacated.raw('nba'))
    return _HIST['rows']


def scan(now=None, dry_run=False):
    now = utc(now or datetime.now(timezone.utc)); skipped = Counter(); candidates = []
    def result(frozen=0):
        return dict(as_of=now.isoformat(), dry_run=dry_run, candidates=candidates, candidate_count=len(candidates), frozen=frozen, skipped=dict(sorted(skipped.items())))
    try:
        data = _read()
    except (sqlite3.Error, OSError, ValueError, TypeError, KeyError):
        skipped['snapshot_unavailable'] += 1
        return result()
    events = {}
    for e in data['event_snapshot']:
        try:
            if e['league'] != 'nba' or utc(e['fetched_at']) > now:
                continue
            utc(e['start_utc'])
            previous = events.get(e['event_id'])
            if previous is None or (utc(e['fetched_at']), e['id']) > (utc(previous['fetched_at']), previous['id']):
                events[e['event_id']] = e
        except (ValueError, TypeError, KeyError):
            skipped['invalid_event_snapshot'] += 1
    triggers = []
    for n in data['news_event']:
        if n['sport'] != 'nba' or not (n['kind'] == 'injury_status' and n['new_status'] in ('out', 'doubtful') or n['kind'] == 'starter_scratched'):
            skipped['non_trigger'] += 1; continue
        try:
            seen = utc(n['first_seen_at'])
        except (ValueError, TypeError, KeyError):
            skipped['invalid_news_timestamp'] += 1; continue
        if seen > now:
            skipped['future_news'] += 1; continue
        e = events.get(n['event_id'])
        if not e:
            skipped['missing_event'] += 1; continue
        if (utc(e['start_utc'])-now).total_seconds() < 180:
            skipped['started_or_within_3m'] += 1; continue
        triggers.append((n, e))
    if not triggers:
        return result()
    try:
        history = _history(); beta = opportunity.load_beta(); params = artifact()['parameters']
        old = _old_rows()
    except (ValueError, KeyError, OSError, sqlite3.Error, ImportError):
        skipped['model_or_ledger_unavailable'] += len(triggers)
        return result()
    identities = {_identity(r) for r in old}
    for n, e in triggers:
        try:
            # Retain only this event's quote history, including complete original
            # provenance. No lookback cutoff: old pre-news anchors stay valid.
            quotes = _quotes(data, n['event_id'])
            cut = utc(n['first_seen_at']); day = cut.date().isoformat()
            # Resolve full team name via captured event's authoritative abbreviations.
            if n['team'] in (e['home'], e['home_abbr']):
                team = e['home_abbr']
            elif n['team'] in (e['away'], e['away_abbr']):
                team = e['away_abbr']
            else:
                skipped['team_unmapped'] += 1; continue
            team_history = [r for r in history if r['team'] == team]
            roster = opportunity.prior(team_history, day)
            names = defaultdict(list)
            for p in roster:
                names[norm_name(p['name'])].append(p['pid'])
            absent_player = names.get(norm_name(n['player']), [])
            if len(absent_player) != 1:
                skipped['absent_not_rotation_or_ambiguous'] += 1; continue
            aliases = {team, n['team'], e['home'] if team == e['home_abbr'] else e['away']}
            def outs(at):
                latest = {}
                observations = [(r['fetched_at'], r['id'], r['player'], r['status']) for r in data['injury_snapshot'] if r['league'] == 'nba' and r['team'] in aliases and utc(r['fetched_at']) <= at]
                observations += [(r['first_seen_at'], r['id'], r['player'], 'out' if r['kind'] == 'starter_scratched' else r['new_status']) for r in data['news_event'] if r['sport'] == 'nba' and r['event_id'] == n['event_id'] and r['team'] in aliases and utc(r['first_seen_at']) <= at]
                for stamp, rid, name, status in sorted(observations):
                    latest[norm_name(name)] = status
                return {name for name, status in latest.items() if status in ('out', 'doubtful', 'scratched')}
            at_news = outs(cut); current_out = outs(now)
            if norm_name(n['player']) not in current_out:
                skipped['absent_now_active'] += 1; continue
            absent_ids = {pid for name in at_news for pid in names.get(name, [])} | set(absent_player)
            projections = opportunity.project(team_history, absent_ids, day, beta)
            for pid, p in projections.items():
                name = norm_name(p['name'])
                if len(names[name]) != 1 or name in current_out:
                    skipped['survivor_out_or_ambiguous'] += 1; continue
                qs = [q for q in quotes if q['event_id'] == n['event_id'] and norm_name(q.get('player') or '') == name and utc(q['fetched_at']) <= now]
                for stat, minimum in MIN_DELTA.items():
                    delta = p['delta'][stat]; market = 'player_'+stat
                    if abs(delta) < minimum:
                        skipped['delta_below_threshold'] += 1; continue
                    side = 'over' if delta > 0 else 'under'
                    market_rows = [q for q in qs if q['market'] == market]
                    for venue in VENUES:
                        target = [q for q in market_rows if q['book'] == venue and q['selection'] == side]
                        if not target:
                            skipped['no_venue_quote'] += 1; continue
                        # Each strike independently; changed line captures also invalidate
                        # disappearance/replacement of a pre-news offered strike.
                        strikes = {q['line'] for q in target if q['line'] is not None and utc(q['fetched_at']) < cut}
                        if not strikes:
                            skipped['no_pre_news_quote'] += 1
                        for line in strikes:
                            strike_rows = [q for q in target if q['line'] == line]
                            q = stale_quote(strike_rows, cut, now)
                            latest_pre = max((utc(r['fetched_at']) for r in target if utc(r['fetched_at']) < cut), default=None)
                            if not q or utc(q['fetched_at']) != latest_pre or any(r['line'] != line for r in target if utc(r['fetched_at']) >= cut):
                                skipped['quote_changed_or_ambiguous'] += 1; continue
                            ref = anchor(market_rows, line, cut)
                            if not ref:
                                skipped['no_pre_news_anchor'] += 1; continue
                            fitted = params.get(f'nba|PROP:{market}|{bucket(line)}')
                            if not fitted:
                                skipped['dispersion_unavailable'] += 1; continue
                            p0, refs, source = ref
                            p1 = updated_probability(line, p0, delta, fitted['dispersion'])
                            fair = p1 if side == 'over' else 1-p1
                            if venue == 'Kalshi':
                                ask = q.get('ask'); size = q.get('size')
                                if ask is None or not 0 < ask < .99 or size is None or size < 1:
                                    skipped['non_executable_ask'] += 1; continue
                                be = ask+.07*ask*(1-ask)
                                price = 100*(1-be)/be if be <= .5 else -100*be/(1-be)
                            else:
                                be = probability(q['price']); price = q['price']
                            if fair-be < .03:
                                skipped['edge_below_0.03'] += 1; continue
                            age = (now-utc(q['fetched_at'])).total_seconds()
                            ref_age = (now-max(utc(r['fetched_at']) for r in refs)).total_seconds()
                            tags = [TAG, f"news_event:{n['id']}", 'venue:'+venue, f'delta:{delta:.12g}', f"beta:{p['beta']:.12g}", f'p0:{p0:.12g}', f'p1:{p1:.12g}', f'quote_age:{age:.3f}', f'ref_age:{ref_age:.3f}']
                            evidence = dict(news=n, delta_minutes=p['delta_minutes'], rate=p['rate'][stat], delta=delta, beta=p['beta'], p0=p0, p1=p1, venue_break_even=be, reference=source, quote_age_seconds=age, ref_age_seconds=ref_age, beta_sha256=json.loads(opportunity.ARTIFACT.read_text())['sha256'])
                            tags.append(json.dumps(evidence, sort_keys=True))
                            leg = dict(league='nba', event_id=n['event_id'], player=p['name'], market=market, selection=side, line=line, venue=venue, venue_price=price, venue_implied=be, fair_prob=fair, abs_edge=fair-be, rel_edge=fair/be-1, n_books=len({r['book'] for r in refs}), p=fair, p_model=fair, p_market=be, start_utc=e['start_utc'], book_prices=[dict(r, captured_at=r['fetched_at']) for r in [q, *refs]], flags=tags, ranking_source=TAG)
                            identity = _identity(leg)
                            if identity in identities:
                                skipped['already_frozen'] += 1; continue
                            identities.add(identity); candidates.append(leg)
        except (ValueError, TypeError, KeyError, OverflowError):
            skipped['invalid_event_data'] += 1
    if dry_run:
        return result()
    try:
        return result(freeze(candidates))
    except (sqlite3.Error, OSError, ValueError):
        skipped['freeze_unavailable'] += len(candidates)
        return result()


def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args(); report = scan(dry_run=args.dry_run)
    print(json.dumps({k: v for k, v in report.items() if k != 'candidates'}, sort_keys=True))


if __name__ == '__main__':
    main()
