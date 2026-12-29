"""Offline ladder board. Admission is delegated unchanged to parlay_rules.

Quotes remain historical evidence, never an assertion of current executability.
"""
from collections import Counter
from datetime import datetime, timezone

from engine import parlay_rules


def fields(row):
    """Canonical scanner fields; never infer a starter from model probability."""
    r = dict(row)
    p = parlay_rules.model_probability(r)
    ask = parlay_rules.normalize(r)['ask']
    if ask is None and str(r.get('venue', '')).lower() == 'kalshi':
        ask = r.get('venue_price')
    r.update(p_model=p, hit_prob=p, ask=ask, venue_price=ask)
    if 'pregame_starter' not in r:
        r['pregame_starter'] = r.get('starter')
    r.setdefault('in_lineup', None)
    return r


def select(rows):
    """Filter before ranking so an expensive strike cannot hide an admitted one."""
    accepted, failures, near, candidate_rows = [], Counter(), [], []
    counts = Counter(considered=0, model89=0, ask90=0, model89_and_ask90=0, numeric_admitted=0, admitted=0)
    cohorts, side_cohorts = {}, {}
    for row in rows:
        r = fields(row)
        counts['considered'] += 1
        p, ask = r['p_model'], r['ask']
        p_ok = parlay_rules._number(p) and .89 <= p <= 1
        ask_ok = parlay_rules._number(ask) and 0 < ask <= .90
        counts['model89'] += int(p_ok)
        counts['ask90'] += int(ask_ok)
        counts['model89_and_ask90'] += int(p_ok and ask_ok)
        numeric = p_ok and ask_ok and p - ask <= parlay_rules.MAX_MODEL_ASK_GAP + 1e-12
        counts['numeric_admitted'] += int(numeric)
        ok, reasons = parlay_rules.admit(r)
        candidate_rows.append(dict(r, combo_eligible=ok, combo_rejection_reasons=reasons))
        counts['admitted'] += int(ok)
        key = f"{r.get('league', 'unknown')}|{r.get('market', 'unknown')}"
        cohort = cohorts.setdefault(key, Counter(scored=0, model89=0, ask90=0, model89_and_ask90=0, numeric_admitted=0, admitted=0))
        cohort.update(scored=1, model89=int(p_ok), ask90=int(ask_ok),
                      model89_and_ask90=int(p_ok and ask_ok), numeric_admitted=int(numeric), admitted=int(ok))
        side_key = f"{key}|{r.get('selection', 'unknown')}|{r.get('contract_side', 'unspecified')}"
        side_cell = side_cohorts.setdefault(side_key, Counter(scored=0, model89=0, ask90=0, model89_and_ask90=0, numeric_admitted=0, admitted=0))
        side_cell.update(scored=1, model89=int(p_ok), ask90=int(ask_ok),
                         model89_and_ask90=int(p_ok and ask_ok), numeric_admitted=int(numeric), admitted=int(ok))
        if ok:
            accepted.append(dict(r, combo_eligible=True, combo_rejection_reasons=[]))
        else:
            failures.update(reasons)
            if parlay_rules._number(p) and 0 <= p <= 1 and parlay_rules._number(ask) and 0 < ask <= 1:
                near.append(dict(r, combo_eligible=False, combo_rejection_reasons=reasons,
                                 gate_margin=min(p - .89, .90 - ask),
                                 model_shortfall=max(0, .89 - p), ask_excess=max(0, ask - .90),
                                 disagreement_excess=max(0, p - ask - parlay_rules.MAX_MODEL_ASK_GAP)))
    accepted.sort(key=lambda r: (r['p_model'] / r['ask'], r['p_model']), reverse=True)
    for i, r in enumerate(accepted, 1):
        r['rank'] = i
    near.sort(key=lambda r: (-r['gate_margin'], r['disagreement_excess'], -r['p_model'], r['ask']))
    return dict(candidate_rows=candidate_rows, side_cohorts={k: dict(v) for k, v in side_cohorts.items()}, cohorts={k: dict(v) for k, v in cohorts.items()}, near_misses=near[:50], near_miss_count=len(near), rows=accepted, considered=counts['considered'], counts=dict(counts),
                excluded=dict(failures), empty_reason=None if accepted else
                'No cached legs pass unchanged admission rules; see failure counters.')


def build(c, snapshots, date, now=None, sports=('nba', 'nfl', 'nhl', 'mlb')):
    """Score captured upcoming pregame prop sides and game markets with cached models.

    Uses the same calibrated Model % as top_lists; no network or quote refresh.
    Confirmed roles and risk are read as of each quote, never synthesized.
    """
    import top_lists as t
    from engine import blowout
    now = now or datetime.now(timezone.utc)
    from engine import injury_gate
    injury = injury_gate.load(now)
    scored, model_failures = [], Counter()
    risk_cache, role_cache = {}, {}
    coverage = Counter()
    candidate_cohorts, excluded_cohorts = Counter(), Counter()
    source_cohorts, exclusion_cohorts = {}, {}
    for sport in sports:
        candidates = t.kalshi_prop_rows(snapshots, c, sport, date, now)
        candidates += cached_extra_rows(c, snapshots, sport, date, now)
        for r in candidates:
            r = injury.annotate(r)
            if r.get('injury_blocked'):
                model_failures['Player unavailable due to injury/status'] += 1
                continue
            cohort = f"{sport}|{r['market']}"
            source = r.get('candidate_source', 'ladder_yes')
            source_cell = source_cohorts.setdefault(f'{cohort}|{source}', Counter(candidates=0, scored=0))
            source_cell['candidates'] += 1
            candidate_cohorts[cohort] += 1
            coverage[f"{r['market']}:{r.get('contract_side', 'yes')}"] += 1
            mp = t.model_prob(r, date)
            if not mp or mp.get('prob') is None or mp.get('skip') or mp.get('unranked'):
                excluded_cohorts[cohort] += 1
                reason = (mp or {}).get('skip') or (mp or {}).get('unranked') or missing_model_reason(r)
                model_failures[reason] += 1
                exclusion_cohorts.setdefault(cohort, Counter())[reason] += 1
                continue
            risk_key = (r['event_id'], r['shown_at'])
            role_key = (*risk_key, r.get('player'))
            if risk_key not in risk_cache:
                risk_cache[risk_key] = blowout.cached(r, snapshots)
            if role_key not in role_cache:
                role_cache[role_key] = parlay_rules.core_status(r, c, date)
            r.update(risk_cache[risk_key])
            r.update(role_cache[role_key])
            x = t._row(r, 'prop' if r.get('player') else 'game', mp, t.price_leg(r), date)
            # _row is a display adapter: retain all frozen admission evidence.
            scored.append(injury.annotate(dict(r, **dict(x, p_model=x.get('hit_prob')))))
            source_cell['scored'] += 1
    result = select(scored)
    for key, n in candidate_cohorts.items():
        cell = result['cohorts'].setdefault(key, dict(scored=0, model89=0, ask90=0, model89_and_ask90=0, numeric_admitted=0, admitted=0))
        cell.update(candidates=n, model_excluded=excluded_cohorts[key])
    result['coverage'] = dict(coverage)
    result['model_excluded'] = dict(model_failures)
    result['source_cohorts'] = {k: dict(v) for k, v in source_cohorts.items()}
    result['model_excluded_cohorts'] = {k: dict(v) for k, v in exclusion_cohorts.items()}
    result['ladder_considered'] = result['considered'] + sum(model_failures.values())
    result.update(tag='list:placeable', kind='placeable', sport='all', date=date,
                  generated_at=now.isoformat(), rules=dict(source='cached pregame ladder + calibrated cached model; no live revalidation',
                  thresholds='engine.parlay_rules.admit unchanged', empty_reason=result['empty_reason'],
                  readiness_counts=result['counts'], near_misses=result['near_misses'],
                  model_excluded=result['model_excluded'], coverage=result['coverage'],
                  notice='Cached diagnostics only; not a bet ticket'))
    return result


def missing_model_reason(row):
    """Explain unsupported cached coverage without substituting market prices."""
    if row.get('player'):
        return 'No cached model'
    from models.v2.runtime import RETIRED_GAME_LEAGUES
    if row['league'].upper() in RETIRED_GAME_LEAGUES:
        return 'NBA/NHL game artifacts retired; no supported cached simulator result'
    if row['market'] == 'TOTAL':
        return 'No supported cached total model'
    return 'No matching supported cached game forecast'


def cached_extra_rows(c, snapshots, sport, date, now):
    """Use captured NO asks and game contracts; never synthesize 1-YES prices.

    Integer game thresholds require explicit greater-than metadata and are
    converted to equivalent half-points so NO includes equality without a push.
    """
    if c is None:
        return []
    import json
    import sqlite3
    import daily_top50 as d
    from models.lab.kalshi_alt import fee
    out = []
    for r in d.candidates(c, date, now):
        if (r['league'] != sport or r.get('venue') != 'Kalshi'
                or not parlay_rules._number(r.get('venue_price'))
                or not 0 < r['venue_price'] < 1):
            continue
        prop = bool(r.get('player')) and r['market'].startswith('PROP:')
        if prop or (not r.get('player') and r['market'] in ('ML', 'SPREAD', 'TOTAL')
                    and (r['market'] == 'ML' or (parlay_rules._number(r.get('line'))
                         and not float(r['line']).is_integer()))):
            out.append(dict(r, candidate_source='scheduled_pregame'))
    lo, hi = d.day_bounds(date)
    events = {r['event_id']: dict(r) for r in c.execute(
        'SELECT * FROM events WHERE league=? AND start_utc>=? AND start_utc<? AND start_utc>?',
        (sport, lo, hi, now.isoformat()))}
    # Direct quotes require an explicit captured ask, never midpoint/price.
    try:
        quotes = c.execute("SELECT event_id,market,selection,line,ask,fetched_at FROM quotes WHERE league=? AND book='Kalshi' AND market IN ('ML','SPREAD','TOTAL') AND pregame=1 AND fetched_at<=? ORDER BY fetched_at DESC,id DESC", (sport, now.isoformat())).fetchall()
    except sqlite3.Error:
        quotes = []
    # Prop quotes are a separate captured source: scheduled picks may omit
    # unders, and a ladder capture need not exist for every priced contract.
    quotes = [(*q, None) for q in quotes]
    try:
        quotes += c.execute("SELECT event_id,market,selection,line,ask,fetched_at,player FROM quotes WHERE league=? AND book='Kalshi' AND market LIKE 'PROP:%' AND pregame=1 AND fetched_at<=? ORDER BY fetched_at DESC,id DESC", (sport, now.isoformat())).fetchall()
    except sqlite3.Error:
        pass
    quote_seen = set()
    for eid, market, selection, line, ask, at, player in quotes:
        key = (eid, market, selection, line, player)
        if key in quote_seen or eid not in events:
            continue
        quote_seen.add(key)
        event = events[eid]
        if d._ts(at) >= d._ts(event['start_utc']) or not parlay_rules._number(ask) or not 0 < ask < 1:
            continue
        prop = market.startswith('PROP:')
        if prop and not player:
            continue
        if selection not in (('over', 'under') if prop or market == 'TOTAL' else ('home', 'away')):
            continue
        if market != 'ML' and (not parlay_rules._number(line) or float(line).is_integer()):
            continue
        # Replace older display freezes of the same exact contract.
        out = [r for r in out if (r['event_id'], r['market'], r['selection'], r.get('line'), r.get('player')) != key]
        out.append(dict(event, id=None, market=market, player=player, selection=selection,
                        candidate_source='master_quote',
                        line=line, venue='Kalshi', venue_price=ask, venue_implied=ask + fee(ask),
                        shown_at=at, flags='[]', book_prices_json='[]', model_version=None, confidence=None))
    if snapshots is None:
        return out
    try:
        rows = snapshots.execute('SELECT event_id,market,player,line,yes_ask,no_ask,fetched_at,ticker,raw_json FROM kalshi_ladder_snapshot WHERE league=? AND fetched_at<=? ORDER BY fetched_at DESC,id DESC',
                                 (sport, now.isoformat())).fetchall()
    except sqlite3.Error:
        return out
    seen = set()
    for eid, market, player, line, ya, na, at, ticker, raw in rows:
        if ticker in seen or eid not in events:
            continue
        seen.add(ticker)
        event = events[eid]
        if d._ts(at) >= d._ts(event['start_utc']) or (line is None and market != 'ML'):
            continue
        prop = market.startswith('PROP:') and bool(player)
        if not prop and market not in ('ML', 'SPREAD', 'TOTAL'):
            continue
        selection = 'over'
        if market in ('ML', 'SPREAD'):
            from app import team_match
            try:
                sub = json.loads(raw or '{}').get('yes_sub_title', '')
            except (ValueError, TypeError):
                continue
            if market == 'SPREAD':
                team, sep, _ = sub.partition(' wins by over ')
                if not sep:
                    continue
            else:
                team = sub  # ML requires an explicit, unambiguous YES team.
            matches = [side for side in ('home', 'away') if team_match(team, event[side], event.get(side + '_abbr'))]
            if len(matches) != 1:
                continue
            selection = matches[0]
        captured_line = line
        if not prop and market != 'ML' and float(line).is_integer():
            try:
                metadata = json.loads(raw or '{}')
                floor = metadata.get('floor_strike')
                if (metadata.get('strike_type') != 'greater'
                        or not parlay_rules._number(floor)
                        or abs(float(line)) != floor):
                    continue
            except (ValueError, TypeError):
                continue
            # Integer-valued scores: > N equals >= N+1; NO is <= N.
            line = -(floor + .5) if market == 'SPREAD' else floor + .5
        for side, ask in (('yes', ya), ('no', na)):
            if prop and side == 'yes':
                continue
            if not parlay_rules._number(ask) or not 0 < ask < 1:
                continue
            sel = selection if side == 'yes' else {'over': 'under', 'home': 'away', 'away': 'home'}[selection]
            strike = -line if market == 'SPREAD' and side == 'no' else line
            out.append(dict(event, id=None, market=market, player=player or None,
                            candidate_source='ladder_' + side,
                            line=strike, captured_line=captured_line, selection=sel, venue='Kalshi', venue_price=ask,
                            venue_implied=ask + fee(ask), shown_at=at, kalshi_ticker=ticker,
                            contract_side=side, flags='[]', book_prices_json='[]',
                            model_version=None, confidence=None))
    return out


def ranked_confident(rows, now=None):
    """Rank confirmed pregame research legs by our model, independent of price."""
    from engine.pregame import pregame
    accepted, seen = [], set()
    for row in rows:
        r = fields(row)
        if (not pregame(r, now) or not parlay_rules.admit(r, ranked=True)[0]
                or r.get('degenerate') or r.get('model_degenerate')):
            continue
        key = (r.get('event_id') or r.get('game'), r.get('player'),
               r.get('market'), r.get('selection'), r.get('line'), r.get('contract_side'))
        if key in seen:
            continue
        seen.add(key)
        accepted.append(r)
    accepted.sort(key=lambda r: r['p_model'], reverse=True)
    return [dict(r, model_rank=i) for i, r in enumerate(accepted, 1)]
