"""Verified, YES-only Kalshi alternate strikes; frozen by daily_top50."""
import fcntl
import json
import math
from collections import Counter
from datetime import datetime, timezone
from urllib.parse import urlencode

import daily_top50 as d
import top_lists as t
from engine import blowout, parlay_rules

SPORTS = ('nba', 'nfl', 'nhl')
# Each build publishes 50; retain margin for downstream player/game selection.
TARGET = 120
NOTE = ('same-game legs are correlated. Combo legs require Model >=89%, yes ask <=90c, confirmed starters, no known back-to-back, '
        'Model no more than 15 points above ask, fewer than four fouls, and blowout checks. Maximum one leg per player and two per game; joint Model >=10% and estimated EV >=0. Independent products are estimates; '
        'quote markup median 1.10059432 from five observations on 2026-10-21.')



def registry_review(rows, now=None):
    from research.calibration_registry.adapters import review
    return review(rows, 'alt50', now)

def tag(sport):
    return 'list:alt50:' + sport


def parlay(rows, core_only=True, research_override_rules=False, allow_longshot=False):
    """Default (research/kalshi_postmortem H3): bench or back-to-back NBA legs (core False) are excluded."""
    rows, registry_rejected = registry_review(rows)
    if not rows:
        return dict(model=None, price=None, payout=None, executable_multiplier=None, registry_rejected=registry_rejected)
    if any(not blowout.eligible(r) for r in rows):
        raise ValueError('High blowout risk legs are excluded from parlays')
    if core_only and any(r.get('core') is False for r in rows):
        raise ValueError('Bench or back-to-back legs are excluded from parlays (core_only=False to override)')
    if not research_override_rules:
        reasons = parlay_rules.combo_reasons(rows)
        if reasons:
            raise ValueError("; ".join(reasons))
    from engine.leg_floor import check_slip
    violations=check_slip(rows,'kalshi',allow_longshot=allow_longshot)
    if violations: raise ValueError('Leg floor guard: '+str(violations))
    prices = [r['yes_ask'] / 100 for r in rows]
    price = math.prod(prices)
    return dict(model=None, price=None, payout=None, est_quote=None,
                est_payout=None, est_markup=None, model_ev_per_dollar=None,
                marginal_ask_product_scenario=price,
                independent_hit_scenario=math.prod(r['registry_calibrated_probability'] for r in rows),
                certified_joint_probability=None, executable_multiplier=None,
                probability_assumption='Marginal independence scenario only; executable price and EV unknown')


def fetch_markets(tickers):
    """Use the refresh lock, shared HTTP spacing, and persistent 429 backoff."""
    from recorder.kalshi_refresh import lock_path, backoff_until
    from recorder.storage import connect
    from recorder.http import Client
    from recorder.kalshi_alt import BASE
    p = lock_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    out = {}
    with p.open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        c = connect()
        try:
            if backoff_until(c):
                raise RuntimeError('Kalshi public API on backoff')
            client = Client(limit=2 + math.ceil(len(tickers) / 50), backoff=c)
            for i in range(0, len(tickers), 50):
                data = client.json(BASE + '/markets?' + urlencode(dict(tickers=','.join(tickers[i:i+50]), limit=1000)))
                if 'markets' not in data:
                    raise ValueError('Missing market response')
                out.update((m['ticker'], m) for m in data['markets'])
        finally:
            c.close()
    return out


def placeable(row, market, now):
    from recorder.kalshi_alt import number
    if d._ts(row['start_utc']) <= now:
        return 'game started'
    if not market:
        return 'missing ticker'
    if market.get('status') not in ('open', 'active'):
        return 'closed'
    for key in ('close_time', 'expiration_time'):
        if market.get(key) and d._ts(market[key]) <= now:
            return 'closed'
    try:
        ask = number(market, 'yes_ask')
        if ask is None or not math.isfinite(ask) or not .01 <= ask <= .99:
            return 'no valid YES ask'
    except (TypeError, ValueError):
        return 'no valid YES ask'
    return None


def verify(rows, now=None, fetch=None):
    """Fail closed on lock/backoff/HTTP failure; never publish stale captured prices."""
    counts = Counter()
    ranked = sort_rows(rows)
    by_ticker = {}
    for r in ranked:
        by_ticker.setdefault(r['kalshi_ticker'], []).append(r)
    tickers = list(by_ticker)
    now = now or datetime.now(timezone.utc)
    out = []
    processed = 0
    from recorder.kalshi_alt import number
    for i in range(0, len(tickers), 50):
        batch = tickers[i:i+50]
        try:
            markets = (fetch or fetch_markets)(batch)
        except Exception:
            return [], dict(candidates=len(rows), verified=0,
                            dropped={'verification unavailable': len(rows)})
        for ticker in batch:
            m = markets.get(ticker)
            for r in by_ticker[ticker]:
                processed += 1
                why = placeable(r, m, now)
                if why:
                    counts[why] += 1
                    continue
                ask = number(m, 'yes_ask')
                out.append(dict(r, yes_ask=ask * 100, venue_price=ask, implied=ask,
                                break_even=ask, gap=r['hit_prob'] - ask, price_text=f'{ask*100:g}¢'))
        if len(out) >= TARGET:
            break
    if processed < len(rows):
        counts['not verified (below cutoff)'] = len(rows) - processed
    return sort_rows(out), dict(candidates=len(rows), verified=len(out), dropped=dict(counts))


def sort_rows(rows):
    return sorted(rows, key=lambda r: (r['uncalibrated'], -r['hit_prob'], r['kalshi_ticker']))


def candidates(c, date, now, sport):
    """Only mapped recorder contracts with independent model support; no sportsbook relabeling."""
    from recorder.kalshi_alt import parse_market
    from app import team_match
    lo, hi = d.day_bounds(date)
    events = {r['event_id']: dict(r) for r in c.execute('SELECT * FROM events WHERE start_utc>=? AND start_utc<? AND start_utc>?', (lo, hi, now.isoformat()))
              if r['league'] in (SPORTS if sport == 'all' else (sport,))}
    if not events:
        return []
    s = t.snap_db()
    if s is None:
        return []
    try:
        import sqlite3
        from engine import book_floor
        s.row_factory = sqlite3.Row
        try:
            book_index = book_floor.QuoteIndex.from_connections(c, s, events)
        except Exception:
            book_index = book_floor.QuoteIndex()
        s.row_factory = None
        records = s.execute(f"SELECT event_id,ticker,series,raw_json,player,fetched_at FROM kalshi_ladder_snapshot WHERE fetched_at<=? AND event_id IN ({','.join('?' for _ in events)}) ORDER BY fetched_at DESC", (now.isoformat(), *events)).fetchall()
    finally:
        s.close()
    anchors = d.candidates(c, date, now)
    out, seen = [], set()
    risk_cache, core_cache = {}, {}
    for eid, ticker, series, raw, player, at in records:
        if ticker in seen or eid not in events:
            continue
        seen.add(ticker)
        e = events[eid]
        m = json.loads(raw)
        parsed = parse_market(m, series)
        if not parsed or (parsed['player'] and e['league'] != 'nba'):
            continue
        if d._ts(at) >= d._ts(e['start_utc']):
            continue
        mk, line = parsed['market'], parsed['line']
        if not parsed['player'] and mk not in ('SPREAD', 'TOTAL'):
            continue
        sel = 'over'
        if mk == 'SPREAD':
            sides = [side for side in ('home', 'away') if team_match(parsed['team'], e[side], e.get(side+'_abbr'))]
            if len(sides) != 1:
                continue
            sel = sides[0]
        # Kalshi strict "over N" cannot push at N: normalize to a half point for our model/grader.
        if not parsed['player'] and float(line).is_integer():
            line += -.5 if mk == 'SPREAD' else .5
        r = dict(e, league=e['league'], player=player or None, market=mk, selection=sel, line=line,
                 venue='Kalshi', venue_price=parsed['yes_ask'], flags=[], shown_at=at, book_prices_json='[]')
        risk_key = (eid, at)
        if risk_key not in risk_cache:
            risk_cache[risk_key] = blowout.cached(r)
        r.update(risk_cache[risk_key])
        if r['player']:
            try:
                core_key = (eid, r['player'], at)
                if core_key not in core_cache:
                    core_cache[core_key] = parlay_rules.core_status(r, c, date)
                r.update(core_cache[core_key])
            except Exception:
                r.update(starter_rate=None, b2b=None, core=None)
        matching = [x for x in anchors if x['event_id'] == eid and x['market'] == mk
                    and (not r['player'] or t.player_matches(x.get('player'), r['player']))]
        r['book_prices_json'] = json.dumps([b for x in matching for b in t.books_at(x)])
        fair = next((x.get('fair_prob') for x in matching if x.get('line') == line and x['selection'] == sel and x.get('fair_prob') is not None), None)
        mp = t.model_prob(r, date)
        if not mp or mp.get('prob') is None or mp.get('skip') or mp.get('unranked'):
            continue
        raw_p = mp['prob']
        calibration, prob = None, raw_p
        if r['player']:
            from engine import tail_runtime
            tail = tail_runtime.adjust(e['league'], mk, sel, raw_p, fair, injury_status=mp.get('injury_status'), distance_sd=t.kalshi_tail_distance(r))
            if tail['prob'] is None:
                continue  # unknown appearance probability cannot be multiplied safely
            prob, calibration = tail['prob'], tail['method']
            bucket = (tail_runtime._load('tail_calibrator.json') or {}).get('markets', {}).get(e['league']+'|'+mk.removeprefix('PROP:'))
        else:
            bucket = None  # current game adapter has no fitted calibration buckets
        if not math.isfinite(prob) or not 0 <= prob <= 1:
            continue
        model_incumbent, model_source = prob, 'model'
        bf = dict(book_nb=None, book_nb_anchor=None, book_nb_provenance=None)
        if r['player']:
            # B1 promotion: Kalshi player floor Model % = 50/50 blend with Book-NB (slates >= LIVE_FROM).
            try:
                bf = book_index.fields(e['league'], eid, r['player'], mk, math.floor(line) + 1, e['start_utc'], min(now, d._ts(at)).isoformat())
            except Exception:
                pass
            prob, model_source = book_floor.blended(prob, bf['book_nb'], date)
        uncal = (not bucket or not calibration or 'uncalibrated' in calibration or calibration.startswith('proxy-')
                 or e['league'] == 'nfl' or (e['league'] == 'nba' and mk == 'SPREAD')
                 or (e['league'] == 'nhl' and mk == 'PROP:player_points'))
        who = r['player'] or (e[sel] if sel in ('home', 'away') else mk.title())
        strike = (f"{math.floor(line)+1:g}+ {d.market_name(mk)}" if r['player'] else
                  f"{who} {line:+g}" if mk == 'SPREAD' else f"Over {line:g}")
        out.append(dict(r, **bf, kalshi_ticker=ticker, raw_p=raw_p, hit_prob=prob, model_incumbent=model_incumbent, model_source=model_source, prob_source='model', model_version=mp.get('version'),
                        market_source=None, market_prob=None, kind='prop' if r['player'] else 'game',
                        calibration=calibration, uncalibrated=uncal, flags=(['UNCALIBRATED'] if uncal else []) + (['High blowout risk; parlay excluded'] if r.get('blowout_high') else []) + (['Bench or back-to-back; parlay excluded'] if r.get('core') is False else []) + (['Core: starter, rested'] if r.get('core') else []),
                        who=who, strike=strike, game=f"{e['away']} @ {e['home']}",
                        start_pt=d._ts(e['start_utc']).astimezone(d.PT).strftime('%-I:%M %p PT')))
    return out


def build(c, date, now=None, sport='all', fetch=None, pool=None, diagnostic=False):
    if sport not in (*SPORTS, 'all'):
        raise ValueError('Alt 50 supports nba, nfl, nhl, all')
    at = now or datetime.now(timezone.utc)
    pool = candidates(c, date, at, sport) if pool is None else pool
    from engine import injury_gate
    injury = injury_gate.load(at)
    pool = injury.filter(pool)
    rows, counts = verify(pool, now=now, fetch=fetch)
    rows = injury.filter(rows)
    at = now or datetime.now(timezone.utc)
    # Check time again after all batches complete.
    late = [r for r in rows if d._ts(r['start_utc']) <= at]
    if late:
        counts['dropped']['game started'] = counts['dropped'].get('game started', 0) + len(late)
        rows = [r for r in rows if d._ts(r['start_utc']) > at]
        counts['verified'] = len(rows)
    from models.history_metadata import annotate
    rows = [annotate(dict(r, rank=i+1)) for i, r in enumerate(sort_rows(rows)[:50])]
    if diagnostic:
        from diagnostic_lists import mark_diagnostic
        rows = mark_diagnostic(rows)
        registry_rejected = []
        list_tag = f'diagnostic:alt50:{sport}'
    else:
        rows, registry_rejected = registry_review(rows, at)
        list_tag = tag(sport)
    return dict(registry_rejected=registry_rejected, tag=list_tag, kind='alt50', sport=sport, date=date, generated_at=at.isoformat(), certified=not diagnostic, diagnostic=bool(diagnostic),
                as_of=at.astimezone(d.PT).strftime('%Y-%m-%d %-I:%M:%S %p PT'), rows=rows, verification=counts,
                considered=len(pool), excluded=counts['dropped'], rules=dict(verification=counts, limit=50, note=NOTE))


def to_md(data, version=None):
    lines = [f"# Alt 50 · {data['sport'].upper()} · {data['date']}", '',
             f"As of {data['as_of']} · version {version or 'not frozen'}", '',
             'Verification: ' + json.dumps(data['verification']), '',
             data['rules'].get('readiness', ''), data['rules'].get('price_check', ''), '',
             '| Rank | Sport | Player / market | Strike | Game | Start PT | Model % | Pre-blend % | Book-NB % | Kalshi YES ask (¢) | Implied % | Gap | Blowout risk | Flags | Kalshi ticker |',
             '|' + '---|'*15]
    for r in data['rows']:
        cells = [r['rank'], r['league'].upper(), r['who'], r['strike'], r['game'], r['start_pt'], f"{r['hit_prob']:.1%}",
                 f"{r.get('model_incumbent', r['hit_prob']):.1%}", '—' if r.get('book_nb') is None else f"{r['book_nb']:.1%}",
                 f"{r['yes_ask']:g}", f"{r['implied']:.1%}", f"{r['gap']:+.1%}", blowout.label(r), ', '.join(r['flags']), r['kalshi_ticker']]
        lines.append('| ' + ' | '.join(str(x).replace('|', '\\|').replace('\n', ' ') for x in cells) + ' |')
    if not data['rows']:
        lines.insert(6, 'Empty: ' + (d.registry_empty_reason(data) or data['rules'].get('readiness') or json.dumps(data['verification'].get('dropped') or {'reason': 'No eligible mapped pregame candidates.'})))
    return '\n'.join(lines) + '\n'
