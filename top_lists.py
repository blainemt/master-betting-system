"""Per-sport daily lists (PAPER): Props 50 (Dabble player props) and All 100 (props + game markets).

RANKING PROBABILITY = OUR MODEL ONLY (see model_prob): projection pmf for props, game_model adapter for game markets.
Rows without a model of ours go to market_only (unranked). The source notes below describe the market COMPARISON column.

Inputs are pick_log rows frozen pregame by the scheduler (ranking_source='scheduled_pregame', shown_at < start_utc,
start_utc > generated_at). Nothing is re-fetched; every price shown is a stored quote frozen with the pick.

Probability source (labelled per row, never mixed silently):
  model           - daily distribution exact-side probability after tail_runtime calibration/availability;
                    raw_model_prob preserves the distribution input (game rows use their labelled adapter)
  market-implied  - no-vig sportsbook consensus at the exact strike (gap ~ minus the vig by definition)
  market-derived  - alt strike priced from the no-vig main line through the frozen kalshi-alt distribution
                    (normal sd NBA/NFL, Poisson NHL totals; models.lab.kalshi_alt.fair_probability). Still market, not model.
Break-even is the cost of the actual price: Kalshi fee-inclusive ask, Dabble payout-table per-leg break-even, or the
median captured sportsbook price at that exact line. gap = hit probability - break-even.
"""
import json
import math
import statistics
from datetime import datetime, timezone

import daily_top50 as d

SPORTS = ('nba', 'nfl', 'nhl', 'mlb')
LISTS = {'props50': ('list:top50_props:', 50), 'all100': ('list:top100_all:', 100)}
MAX_PER_PLAYER = 2
MAX_PER_EVENT = {'props50': 6, 'all100': 10}
BIG_GAP = 0.10                     # >=10 pts over break-even => "check" badge until the bucket proves calibrated
GAP_BUCKETS = ((0.10, 0.20), (0.20, 1.0))
PROVEN_N = 200
import dabble_payouts as dp
DABBLE_REF = dp.DEFAULT            # 2-pick All-In (US 3x) unless a ticket style names a leg count; see dabble_payouts.py
SKIP_BOOKS = {'Kalshi', 'Dabble', 'Underdog', 'PrizePicks', 'DK Pick6'}
MAX_SD = 2.5                       # alt strikes beyond 2.5 sd of the main line are outside the registered buckets
CHECK = 'check: likely model error unless news/stale line'


DABBLE_MAX_AGE_H = 2
VENUE_MAX_AGE_H = 2



def registry_review(rows, now=None):
    """Final selected-population review; retains rejected comparator forecasts."""
    from research.calibration_registry.adapters import review
    return review(rows, 'top_lists', now)

def player_matches(a, b):
    from models.harness import norm_name
    a, b = norm_name(a), norm_name(b)
    if a == b: return True
    aa, bb = a.split(), b.split()
    return bool(len(aa) > 1 and len(bb) > 1 and aa[-1] == bb[-1] and aa[0][0] == bb[0][0])


def dabble_quote(c, r, now, check_age=True):
    """Validate the strike against the latest capture, never a sportsbook ladder."""
    quotes = [dict(q) for q in c.execute("SELECT * FROM quotes WHERE book='Dabble' AND event_id=? AND market=?", (r['event_id'], r['market']))]
    quotes = [q for q in quotes if player_matches(q.get('player'), r.get('player')) and q.get('fetched_at') and d._ts(q['fetched_at']) <= now]
    if not quotes: return None, 'no Dabble line at this strike'
    latest = max(d._ts(q['fetched_at']) for q in quotes)
    if any(q.get('line') != r.get('line') for q in quotes if d._ts(q['fetched_at']) == latest):
        return None, 'no Dabble line at latest capture (stale strike)'
    same = [q for q in quotes if d._ts(q['fetched_at']) == latest and q.get('line') == r.get('line') and q.get('selection') in (r['selection'], 'under' if r['selection'] == 'over' else 'over')]
    if not same: return None, 'no Dabble line at latest capture (stale strike)'
    if check_age and (now - latest).total_seconds() > DABBLE_MAX_AGE_H * 3600: return None, 'Dabble quote older than 2h'
    priced = [q for q in same if q.get('price') is not None]
    if not priced: return None, 'Dabble price not captured'
    q = next((q for q in priced if q['selection'] == r['selection']), priced[0])
    return q, None


def venue_eligibility(c, r, now):
    if r.get('venue') == 'Dabble':
        q, why = dabble_quote(c, r, now)
        if why: return why
        r['venue_price'] = q['price'] if q['selection'] == r['selection'] else None
        if q['selection'] != r['selection']: r['dabble_other_side'] = q['price']
        opposite = c.execute("SELECT price FROM quotes WHERE book='Dabble' AND event_id=? AND market=? AND line IS ? AND selection<>? AND player IS ? AND fetched_at=? AND price IS NOT NULL LIMIT 1", (r['event_id'], r['market'], r.get('line'), r['selection'], q.get('player'), q['fetched_at'])).fetchone()
        if opposite: r['dabble_other_side'] = opposite[0]
        r['line_as_of'] = q['fetched_at']
        return None
    if r.get('venue') == 'Kalshi' and r.get('kalshi_ticker'):
        r['line_as_of'] = r['shown_at']
        at = d._ts(r['shown_at'])
        return None if 0 <= (now-at).total_seconds() <= VENUE_MAX_AGE_H*3600 else 'venue quote older than 2h'
    qs = [dict(q) for q in c.execute('SELECT * FROM quotes WHERE event_id=? AND market=? AND selection=? AND line IS ?', (r['event_id'], r['market'], r['selection'], r.get('line')))]
    qs = [q for q in qs if player_matches(q.get('player'), r.get('player')) and (q['book'] == 'Kalshi' if r.get('venue') == 'Kalshi' else q['book'] not in SKIP_BOOKS) and q.get('price') is not None and q.get('fetched_at') and 0 <= (now-d._ts(q['fetched_at'])).total_seconds() <= VENUE_MAX_AGE_H*3600]
    if not qs: return 'no fresh venue quote at this strike'
    if r.get('venue') == 'Kalshi':
        q = max(qs, key=lambda q: d._ts(q['fetched_at']))
        r['venue_price'] = q.get('ask') if q.get('ask') is not None else q['price']
        r['line_as_of'] = q['fetched_at']
    if r.get('venue') != 'Kalshi':
        r['book_prices_json'] = json.dumps([dict(q, captured_at=q['fetched_at']) for q in qs])
    return None


def side_text(r):
    if r.get('venue') == 'Kalshi' and r.get('player'):
        return f"{math.floor(r['line']) + 1:g}+ (YES)"
    return r['selection'].title() + ('' if r.get('line') is None else f" {r['line']:g}")


def venue_text(r):
    at = r.get('line_as_of')
    if r.get('venue') == 'Kalshi' and at:
        return f"Kalshi {r['price_text']} · {d._ts(at).astimezone(d.PT).strftime('%-I:%M %p PT')}"
    return f"{r['venue']} {r['price_text']}" + (f" · as of {d._ts(at).astimezone(d.PT).strftime('%b %-d %-I:%M %p PT')}" if at else '')


def tag(kind, sport): return LISTS[kind][0] + sport


def implied(price):
    p = d.american(price)
    return None if p is None else (100 / (p + 100) if p > 0 else -p / (100 - p))


def dabble_break_even(n=None, mode=None):
    return dp.break_even(n or DABBLE_REF[0], mode or DABBLE_REF[1])


def books_at(r):
    try: return json.loads(r.get('book_prices_json') or '[]')
    except ValueError: return []


def latest_by_book(books):
    last = {}
    for b in books:
        if b.get('book') in SKIP_BOOKS or d.american(b.get('price')) is None: continue
        if b['book'] not in last or (b.get('captured_at') or '') > last[b['book']]: last[b['book']] = b.get('captured_at') or ''
    return [b for b in books if b.get('book') in last and (b.get('captured_at') or '') == last[b['book']] and d.american(b.get('price')) is not None]


def anchor(books, market, selection):
    """(main line, no-vig prob of `selection`, n books) from each book's latest two-sided capture; None if <2 books agree."""
    from app import novig
    rows = latest_by_book(books)
    per = {}
    for b in rows:
        if b['selection'] != selection or b.get('line') is None: continue
        opp_line = -b['line'] if market == 'SPREAD' else b['line']
        o = next((x for x in rows if x['book'] == b['book'] and x['selection'] != b['selection'] and x.get('line') == opp_line), None)
        if o: per.setdefault(b['book'], []).append((b['line'], novig(b['price'], o['price'])[0]))
    pairs = [v[0] for v in per.values() if len({x[0] for x in v}) == 1]   # main line must be unambiguous per book
    if len(pairs) < 2: return None
    counts = {}
    for line, _ in pairs: counts[line] = counts.get(line, 0) + 1
    main = max(counts, key=lambda k: (counts[k], -abs(k)))
    same = [p for line, p in pairs if line == main]
    if len(same) < 2: return None
    return main, statistics.median(same), len(same)


def median_price(r):
    same = [d.american(b['price']) for b in latest_by_book(books_at(r)) if b.get('selection') == r['selection'] and b.get('line') == r.get('line')]
    if not same: return None
    probs = sorted(implied(p) for p in same)
    mid = statistics.median(probs)
    return min(same, key=lambda p: abs(implied(p) - mid))


def price_game(r):
    """Probability, source and note for a game-market leg, or (None, None, reason)."""
    from models.v2.runtime import RETIRED_GAME_LEAGUES
    if r['league'].upper() not in RETIRED_GAME_LEAGUES and r.get('model_prob') is not None and r.get('blended_prob') is not None and r.get('fair_prob') is not None:
        return r['blended_prob'], 'model', 'game-line model blended with no-vig market'
    if r.get('fair_prob') is not None:
        return r['fair_prob'], 'market-implied', f"no-vig consensus at this strike ({r.get('n_books') or '?'} books)"
    m = r['market']
    if m not in ('SPREAD', 'TOTAL') or r.get('line') is None: return None, None, 'no model and no no-vig price at this strike'
    side = 'over' if m == 'TOTAL' else r['selection']
    a = anchor(books_at(r), m, side)
    if not a: return None, None, 'no two-book no-vig main line to anchor the alt strike'
    main, p, n = a
    if r['league'] == 'nhl' and m == 'SPREAD': return None, None, 'NHL alt puck line: no regulation-margin model (OT tie mass)'
    if r['league'] == 'nhl' and float(r['line']).is_integer(): return None, None, 'NHL integer total (push mass not modelled)'
    if r['league'] not in ('nba', 'nfl', 'nhl'): return None, None, f"no alt distribution registered for {r['league']}"
    from models.lab.kalshi_alt import fair_probability
    try:
        if r['league'] == 'nhl' and float(main).is_integer():
            # Integer main total: the no-vig price excludes the push, so solve P(X>main | X!=main) = p.
            from scipy.optimize import brentq
            from scipy.stats import poisson
            mu = brentq(lambda mu: poisson.sf(main, mu) / (1 - poisson.pmf(main, mu)) - p, 1e-6, 30)
            q, sd = float(poisson.sf(math.floor(r['line']), mu)), math.sqrt(mu)
        else:
            q, sd = fair_probability(r['league'], m, r['line'], main, p)
    except (ValueError, KeyError): return None, None, 'alt distribution failed'
    if abs(r['line'] - main) / sd > MAX_SD: return None, None, f'alt strike > {MAX_SD} sd from main line'
    if m == 'TOTAL' and r['selection'] == 'under': q = 1 - q
    dist = 'Poisson' if r['league'] == 'nhl' else f'normal sd {sd:g}'
    return q, 'market-derived', f"alt from no-vig main {format(main, '+g' if m == 'SPREAD' else 'g')} ({p:.1%} {side}, {n} books) via {dist}"


def price_leg(r):
    """(break_even, venue_text, price_text, break_even_source) at the actual price; None break-even if unpriced."""
    v = r.get('venue')
    if v == 'Kalshi' and r.get('venue_price') is not None:
        ask = float(r['venue_price'])
        be = r.get('venue_implied') or ask
        return be, 'Kalshi', f'{ask*100:.0f}¢', 'Kalshi ask + taker fee'
    if v == 'Dabble':
        flags = r.get('flags') or []
        flags = json.loads(flags) if isinstance(flags, str) else flags
        details = {}
        for flag in flags:
            if isinstance(flag, dict):
                details.update(flag)
            elif isinstance(flag, str) and flag.startswith('{'):
                try: details.update(json.loads(flag))
                except (ValueError, TypeError): pass
        ref = f'Dabble {DABBLE_REF[0]}-pick {DABBLE_REF[1].replace("_", "-")} per-leg break-even'
        opposite = r.get('dabble_other_side', r.get('dabble_other', details.get('dabble_other_side')))
        if opposite is None:
            opposite = next((b.get('price') for b in books_at(r)
                             if b.get('book') == 'Dabble' and b.get('selection') != r.get('selection')
                             and b.get('line') == r.get('line')), None)
        tier = dp.leg_tier(r.get('venue_price'), opposite)
        multiplier = tier['multiplier']
        # Explicitly captured tiers may be known even when no price mapping exists.
        multiplier = r.get('leg_multiplier', details.get('leg_multiplier', multiplier))
        r['dabble_multiplier'] = multiplier
        be = dp.leg_break_even(2, 'all_in', multiplier)
        if be is not None:
            source = ref + f' ({multiplier:g}x' + (' inferred' if multiplier != 1.0 else '') + '; reference partners)'
            if DABBLE_REF[1] == 'all_in':
                source += ''.join('; ' + flag for flag in dp.payout_flags(DABBLE_REF[0], [multiplier]))
            return be, 'Dabble', "pick'em", source
        if multiplier is not None or r.get('venue_price') is not None or (r.get('venue_implied') and any(isinstance(f, str) and 'non-standard Dabble multiplier' in f for f in flags)):
            return None, 'Dabble', 'adjusted?', 'Dabble ' + dp.ADJUSTED + ' — no break-even; excluded from gap stats'
        return None, 'Dabble', 'unpriced', 'Dabble price not captured'
    mp = median_price(r)
    if mp is None: return None, v or '—', '—', 'no captured price at this line'
    return implied(mp), 'Sportsbook', d.fmt_price(mp), 'median captured sportsbook price'


def styles(row):
    s = []
    if row['venue'] == 'Dabble':
        s.append("Dabble pick'em")
        if row.get('break_even') is not None and row.get('hit_prob') is not None:
            s += [k for k, (n, m, be) in dp.chip_styles().items() if row['hit_prob'] > be]
    if row['venue'] == 'Kalshi': s.append('Kalshi')
    if row['venue'] == 'Sportsbook': s.append('Sportsbook ref')
    if row['kind'] == 'game': s.append('Alt line' if row['alt'] else 'Main line')
    if row.get('prob_source') == 'model' and row['hit_prob'] >= .95: s.append('Model 95%+')
    if row['hit_prob'] >= .80: s.append('Parlay anchor ≥80%')
    elif row['hit_prob'] >= .70: s.append('Safe ≥70%')
    if row['gap'] is not None and row['gap'] > 0: s.append('Beats break-even')
    return s


def model_prob(r, date, as_of=None):
    """Our own model's probability for this exact strike and side, or None. Never a market number."""
    if r.get('player'):
        from models.v2 import runtime
        from datetime import date as D, timedelta
        from engine import projection_guard as guard, injury_gate
        from models.harness import norm_name
        mk = r['market'].removeprefix('PROP:')
        rejected = None
        for day in (date, (D.fromisoformat(date) - timedelta(days=1)).isoformat()):
            p = runtime.probabilities(r['league'], day, r['player'], mk, r.get('line'))
            if p is not None:
                meta = runtime._load(r['league'], day) or {}
                pl = meta.get('players', {}).get(norm_name(r['player']), {})
                m = pl.get('markets', {}).get(mk, {})
                skip = runtime.forecast_skip(pl, m, p)
                if skip: return dict(prob=None, skip=skip)
                if p.get(r['selection']) is None: return dict(prob=None, skip='forecast rejected')
                if pl.get('cold_start'):
                    if rejected: continue
                    return dict(prob=None, unranked='cold-start prior (no player history): not ranked')
                candidate = dict(prob=float(p[r['selection']]), injury_status=pl.get('injury_status'), version=f"{meta.get('model_version')}:{m.get('family')}:{meta.get('generated', '')[:16]}",
                                 projection_generated=meta.get('generated'), projection_team=pl.get('team'), projection_event_id=pl.get('event_id'),
                                 note=f"projection {m.get('family')} mean {m.get('mean', float('nan')):.1f} → P({r['selection']} {r['line']:g}) from its own pmf" + (f"; push {p['push']:.0%}" if p.get('push') else ''))
                # Wave E: retain the exact unmodified exposure-model probability,
                # so _row applies the same tail/presentation transform to both.
                if p.get('model_incumbent') is not None:
                    baseline = float(p['model_incumbent'][r['selection']])
                    candidate['model_incumbent'] = baseline
                    candidate['incumbent_projection'] = dict(candidate, prob=baseline,
                                                            note='incumbent before NHL split-TOI fallback')
                if guard.enabled(date):
                    why = guard.reason(meta, pl, r, date, as_of or datetime.now(timezone.utc).isoformat())
                    if why:
                        guard.log_abstention(r, why)
                        if rejected is None:
                            rejected = dict(prob=None, unranked=why, model_incumbent=candidate.get('model_incumbent', candidate['prob']), incumbent_projection=candidate.get('incumbent_projection', candidate))
                        return rejected
                candidate['model_incumbent'] = (rejected or {}).get('model_incumbent', candidate.get('model_incumbent', candidate['prob']))
                if rejected: candidate['incumbent_projection'] = rejected['incumbent_projection']
                return candidate
        return rejected
    import game_model
    return game_model.probability(r['league'], date, r, r['market'], r['selection'], r.get('line'))


def market_compare(r, kind):
    """Market comparison probability at this strike (no-vig consensus, else derived from the no-vig main line). Comparison only."""
    if r.get('fair_prob') is not None: return r['fair_prob'], 'no-vig consensus'
    if kind == 'game':
        p, src, note = price_game(r)
        if p is not None and src == 'market-derived': return p, 'derived from no-vig main line'
    return None, None


def kalshi_tail_distance(r):
    """Use the study's main-line anchor and frozen NB dispersion, not model mean."""
    if not r.get('player') or r.get('line') is None:
        return None
    # The study prefers Pinnacle, otherwise a two-book main-line consensus.
    pin = [q for q in latest_by_book(books_at(r)) if str(q.get('book', '')).lower() == 'pinnacle']
    a = None
    overs = [q for q in pin if q.get('selection') == 'over' and q.get('line') is not None]
    if len({q['line'] for q in overs}) == 1:
        q = overs[0]
        under = next((v for v in pin if v.get('selection') == 'under' and v.get('line') == q['line']), None)
        if under:
            po, pu = implied(q['price']), implied(under['price'])
            a = (q['line'], po / (po + pu), 1)
    a = a or anchor(books_at(r), r['market'], 'over')
    if not a:
        return None
    from models.lab.kalshi_alt import artifact, bucket, fair_probability
    main, p, _ = a
    cell = artifact()['parameters'].get(f"{r['league']}|{r['market']}|{bucket(main)}")
    if not cell:
        return None
    try:
        _, sd = fair_probability(r['league'], r['market'], r['line'], main, p, dispersion=cell['dispersion'])
        return (r['line'] - main) / sd
    except (ValueError, KeyError, ZeroDivisionError):
        return None


def _row(r, kind, mp, priced, date):
    be, venue, ptxt, be_src = priced
    book, best = d.best_price(r)
    sel = r['selection']
    who = r.get('player') or (r.get('home') if sel == 'home' else r.get('away') if sel == 'away' else f"{r.get('away')} @ {r.get('home')}")
    fair, fair_src = market_compare(r, kind)
    prob = mp['prob'] if mp else None
    raw_prob, tail = prob, None
    if mp and r.get('player') and prob is not None:
        # MODEL_V2 TAILCAL: served tails are overconfident at book-hung strikes (research/engine/TAILCAL.md). Rank on the
        # calibrated P(win incl. DNP risk); raw model prob is kept in raw_model_prob.
        from engine import tail_runtime
        tail = tail_runtime.adjust(r['league'], r['market'], sel, prob, fair if fair_src == 'no-vig consensus' else None, mp.get('injury_status'), distance_sd=kalshi_tail_distance(r))
        if tail: prob = tail['prob'] if tail['prob'] is not None else tail['p_if_plays']
    gap = None if be is None or prob is None else prob - be
    main = None
    if kind == 'game' and r['market'] in ('SPREAD', 'TOTAL'):
        a = anchor(books_at(r), r['market'], 'over' if r['market'] == 'TOTAL' else sel)
        main = a[0] if a else None
    flags = json.loads(r.get('flags') or '[]') if isinstance(r.get('flags'), str) else (r.get('flags') or [])
    row = dict(injury_status=(mp or {}).get('injury_status') or r.get('injury_status'), pick_log_id=r.get('id'), league=r['league'], event_id=r['event_id'], kind=kind,
               game=f"{r.get('away') or '?'} @ {r.get('home') or '?'}", start_utc=r['start_utc'],
               start_pt=d._ts(r['start_utc']).astimezone(d.PT).strftime('%-I:%M %p PT'), player=r.get('player'), who=who,
               market=r['market'], market_label=d.market_name(r['market']), selection=sel, line=r.get('line'),
               venue=venue, venue_price=r.get('venue_price'), price_text=ptxt, break_even=be, break_even_source=be_src,
               best_book=book, best_price=best, median_price=median_price(r) if venue == 'Sportsbook' else None,
               hit_prob=prob, raw_model_prob=raw_prob, calibration=tail and tail['method'], play_prob=tail and tail['play_prob'],
               play_source=tail and tail['play_source'], p_if_plays=tail and tail['p_if_plays'], prob_source='model' if mp else ('market-implied' if fair_src == 'no-vig consensus' else 'market-derived' if fair is not None else 'none'),
               prob_note=mp['note'] if mp else 'no model of ours for this market', model_prob=prob, model_version=mp['version'] if mp else None,
               market_prob=fair, market_source=fair_src,
               edge=None if fair is None or prob is None else prob - fair, gap=gap,
               check=bool(mp and gap is not None and gap >= BIG_GAP),
               market_disagrees=any('model disagrees strongly' in f for f in flags),
               alt=main is not None and r.get('line') != main, main_line=main, confidence=r.get('confidence'),
               reason=mp['note'] if mp else 'market-only: ' + (fair_src or 'no market comparison'),
               frozen_at=r['shown_at'], pipeline_model_version=r.get('model_version'))
    if str(venue).lower() == 'kalshi':
        from engine import parlay_rules
        from engine.placeable import fields
        for key in ('pregame_starter', 'starter', 'in_lineup', 'b2b', 'core',
                    'blowout_spread', 'blowout_total', 'blowout_high', 'projected_blowout'):
            if key in r:
                row[key] = r[key]
        row.update(fields(row))
        row['combo_eligible'], row['combo_rejection_reasons'] = parlay_rules.admit(row)
    row['line_as_of'] = r.get('line_as_of')
    row['side_text'] = side_text(row)
    if venue == 'Dabble': row['dabble_multiplier'] = r.get('dabble_multiplier')
    row['styles'] = styles(row) if prob is not None else []
    # Wave I paper-only exact payout metadata; no ranking/filter change.
    # Capture adapter must supply the COMPLETE final adjusted hit-count schedule
    # and all partner probabilities; a named leg multiplier cannot supply either.
    if venue == 'Dabble' and date >= '2026-10-31' and prob is not None:
        from dabble_payouts import exact_leg_qualification
        schedule = r.get('actual_payout_schedule_hits')
        partners = r.get('actual_partner_probabilities')
        try:
            schedule = ({int(k): v for k, v in schedule.items()}
                        if schedule is not None and partners is not None else None)
            row['paper_payout_qualification'] = exact_leg_qualification(
                prob, partners or (), schedule)
        except (TypeError, ValueError, AttributeError):
            row['paper_payout_qualification'] = dict(
                paper_only=True, qualified=False, break_even=None,
                reason='invalid or incomplete final-slip payout inputs')
    from models.history_metadata import snapshot
    row.update(snapshot(r))
    return row


def junk(r, kind):
    if r.get('venue') == 'Kalshi' and r.get('venue_price') is not None and not (0.06 < float(r['venue_price']) < 0.97): return 'Kalshi contract priced outside 6¢–97¢'
    if kind == 'game' and r.get('venue') == 'Dabble': return 'Dabble game line (Dabble is props only)'
    return None


def kalshi_prop_rows(snap_c, c, sport, date, now):
    """Kalshi player-prop ladder strikes (latest pregame capture per ticker) as candidate legs priced at ask + taker fee."""
    if snap_c is None: return []
    from models.lab.kalshi_alt import fee
    lo, hi = d.day_bounds(date)
    ev = {r['event_id']: dict(r) for r in c.execute('SELECT * FROM events WHERE league=? AND start_utc>=? AND start_utc<? AND start_utc>?', (sport, lo, hi, now.isoformat()))}
    if not ev: return []
    try:
        q = snap_c.execute(f"SELECT event_id,market,player,line,yes_ask,no_ask,fetched_at,ticker FROM kalshi_ladder_snapshot WHERE market LIKE 'PROP:%' AND fetched_at<=? AND event_id IN ({','.join('?' * len(ev))}) ORDER BY fetched_at DESC",
                           (now.isoformat(), *ev)).fetchall()
    except Exception: return []
    out, seen = [], set()
    for eid, mk, player, line, ya, na, at, tk in q:
        if tk in seen or not player or line is None: continue
        seen.add(tk)
        e = ev[eid]
        if at >= e['start_utc']: continue
        for sel, ask in (('over', ya),):
            if ask is None or not 0 < ask < 1: continue
            out.append(dict(id=None, league=sport, event_id=eid, player=player, market=mk, selection=sel, line=line, venue='Kalshi', venue_price=ask,
                            venue_implied=ask + fee(ask), fair_prob=None, flags='[]', shown_at=at, start_utc=e['start_utc'], home=e['home'], away=e['away'],
                            home_abbr=e.get('home_abbr'), away_abbr=e.get('away_abbr'), book_prices_json='[]', model_version=None, confidence=None, kalshi_ticker=tk))
    return out


def snap_db():
    try:
        from recorder.storage import path
        import sqlite3
        p = path()
        if not p.exists(): return None
        return sqlite3.connect(f'file:{p}?mode=ro', uri=True)
    except Exception: return None


def build(c, date, sport, kind='all100', now=None, limit=None, diagnostic=False, extra_candidates=None):
    now = now or datetime.now(timezone.utc)
    limit = limit or LISTS[kind][1]
    rows = [r for r in d.candidates(c, date, now) if r['league'] == sport]
    if extra_candidates:
        from diagnostic_lists import _merge as _merge_diagnostic
        extra = [r for r in extra_candidates if not sport or r.get('league') == sport]
        if kind == 'props50':
            extra = [r for r in extra if r.get('player') and r.get('venue') == 'Dabble']
        rows = _merge_diagnostic(rows, extra)
    sport_pool_count = len(rows)
    lo, hi = d.day_bounds(date)
    event_count = c.execute('SELECT count(*) FROM events WHERE league=? AND start_utc>=? AND start_utc<? AND start_utc>?', (sport, lo, hi, now.isoformat())).fetchone()[0] if kind == 'props50' else 0
    if kind == 'props50': rows = [r for r in rows if r.get('player') and r.get('venue') == 'Dabble']
    missing_dabble_pool = kind == 'props50' and not rows
    snap_c = snap_db()
    if kind == 'all100':
        ladders = kalshi_prop_rows(snap_c, c, sport, date, now)
        # Carry the captured sportsbook anchors into synthetic Kalshi rows.
        for leg in ladders:
            books = []
            for r in rows:
                if (r['event_id'], r.get('player'), r['market']) == (leg['event_id'], leg['player'], leg['market']):
                    books.extend(books_at(r))
            leg['book_prices_json'] = json.dumps(books)
        rows += ladders
    if snap_c: snap_c.close()
    from engine import injury_gate
    injury = injury_gate.load(now)
    rows = injury.filter(rows)
    excluded, pool, market_only = {}, [], {}
    def ex(k): excluded[k] = excluded.get(k, 0) + 1
    reason_counts = dict(no_events=int(event_count == 0), missing_candidate_pool=int(missing_dabble_pool and event_count > 0), missing_quotes=0, model_gate=0, other_gate=0)
    for r in rows:
        k = 'prop' if r.get('player') else 'game'
        why = junk(r, k)
        if not why and r.get('venue') == 'Kalshi' and r.get('player') and r['selection'] != 'over': why = 'Kalshi player props require X+ YES'
        if not why: why = venue_eligibility(c, r, now)
        if why:
            ex(why)
            reason_counts['missing_quotes' if 'Dabble' in why and any(w in why.lower() for w in ('line', 'price', 'quote', 'capture')) else 'other_gate'] += 1
            continue
        mp = model_prob(r, date, as_of=now.isoformat())
        if mp and mp.get('skip'):
            ex(mp['skip']); reason_counts['model_gate'] += 1
            continue
        note = mp.get('unranked') if mp else None
        incumbent_projection = (mp or {}).get('incumbent_projection')
        incumbent = (_row(r, k, incumbent_projection, price_leg(r), date)['hit_prob']
                     if incumbent_projection else None)
        if note: mp = None
        x = injury.annotate(_row(r, k, mp, price_leg(r), date))
        x['model_incumbent'] = incumbent if incumbent_projection else x.get('hit_prob')
        x['probability_provenance'] = dict(
            route='top_lists', displayed_field='hit_prob', ranking_field='hit_prob',
            input_field='raw_model_prob', input_probability=x.get('raw_model_prob'),
            transformation=x.get('calibration') or 'identity',
            output_probability=x.get('hit_prob'), source=x.get('prob_source'),
            model_version=x.get('model_version'),
            incumbent_field='model_incumbent',
            incumbent_semantics='same route before distribution/provenance repair')
        for field in ('projection_generated', 'projection_team', 'projection_event_id'):
            x[field] = (mp or incumbent_projection or {}).get(field)
        if note: x['reason'] = note; ex(note)
        if mp is None:
            reason_counts['model_gate'] += 1
            # Not ranked by probability: we have no model for it. One row per market-side (main/nearest strike kept).
            key = (x['event_id'], x['player'] or '', x['market'], x['selection'])
            o = market_only.get(key)
            if o is None or (x['main_line'] is not None and x['line'] == x['main_line']) or (o['market_prob'] is None and x['market_prob'] is not None): market_only[key] = x
            continue
        pool.append(x)
    ladders = {}
    for x in pool:
        ladders.setdefault((x['event_id'], x['player'] or '', x['market'], x['selection']), []).append(x)
    pool.sort(key=lambda x: (x['hit_prob'], x['gap'] if x['gap'] is not None else -1), reverse=True)
    out, seen, per_player, per_event = [], set(), {}, {}
    cap = MAX_PER_EVENT[kind]
    for x in pool:
        key = (x['event_id'], x['player'] or '', x['market'], x['selection'] if x['kind'] == 'game' else '')
        if key in seen: ex('other strike/side of an already-listed ladder'); continue
        if x['player'] and per_player.get((x['event_id'], x['player']), 0) >= MAX_PER_PLAYER: ex(f'over {MAX_PER_PLAYER} markets for one player'); continue
        if per_event.get(x['event_id'], 0) >= cap: ex(f'over {cap} legs from one game'); continue
        seen.add(key); per_event[x['event_id']] = per_event.get(x['event_id'], 0) + 1
        if x['player']: per_player[(x['event_id'], x['player'])] = per_player.get((x['event_id'], x['player']), 0) + 1
        lad = ladders[(x['event_id'], x['player'] or '', x['market'], x['selection'])]
        x = dict(x, rank=len(out) + 1, ladder=[dict(line=y['line'], venue=y['venue'], price_text=y['price_text'], line_as_of=y.get('line_as_of'), break_even=y['break_even'], hit_prob=y['hit_prob'], gap=y['gap'],
                                                    market_prob=y['market_prob'], prob_source=y['prob_source']) for y in sorted(lad, key=lambda y: -y['hit_prob']) if y['line'] != x['line'] or y['venue'] != x['venue']])
        out.append(x)
        if len(out) >= limit: break
    import app, edge_log
    ok, late = edge_log.pregame_split(app, out, now)
    if late: excluded['started before list generation'] = len(late)
    for i, x in enumerate(ok): x['rank'] = i + 1
    mo, _ = edge_log.pregame_split(app, sorted(market_only.values(), key=lambda x: (x['start_utc'], x['game'], x['market'], x['who'])), now)
    from engine import blowout
    ok = [blowout.annotate(r) for r in ok]
    mo = [blowout.annotate(r) for r in mo]
    if diagnostic:
        from diagnostic_lists import UNCERTIFIED, mark_diagnostic
        ok = mark_diagnostic(ok)
        mo = mark_diagnostic(mo)
        registry_rejected = []
        empty_reason = None
    else:
        ok, registry_rejected = registry_review(ok, now)
        empty_reason = 'No certified selected-policy probabilities; see registry_rejected.' if registry_rejected else None
    if kind == 'props50' and not ok:
        empty_reason = ('No eligible scheduled pregame Dabble player-prop captures for this date and sport.'
                        if missing_dabble_pool and not diagnostic else 'No Dabble candidates passed quote/model eligibility: ' + json.dumps(excluded, sort_keys=True))
    if kind == 'props50' and not ok and not rows and not event_count:
        empty_reason = 'No upcoming scheduled events for this date and sport; no Dabble candidates.'
    readiness = dict(reason_counts=reason_counts, scheduled_events=event_count, sport_candidates=sport_pool_count, dabble_candidates=len(rows), ranked_rows=len(ok)) if kind == 'props50' else {}
    status = d.PAPER
    list_tag = tag(kind, sport)
    if diagnostic:
        from diagnostic_lists import UNCERTIFIED
        status = f'{UNCERTIFIED}. PAPER only.'
        list_tag = f'diagnostic:{kind}:{sport}'
        if not ok:
            empty_reason = empty_reason or 'No diagnostic candidates after eligibility filters.'
    return dict(registry_rejected=registry_rejected, readiness=readiness, empty_reason=empty_reason, tag=list_tag, kind=kind, sport=sport, date=date, generated_at=now.isoformat(), status=status, certified=not diagnostic, diagnostic=bool(diagnostic), rows=ok, market_only=mo,
                considered=len(rows), excluded=excluded,
                rules=dict(readiness_counts=readiness, empty_reason=empty_reason, limit=limit, max_per_player=MAX_PER_PLAYER, max_per_event=cap, big_gap=BIG_GAP, dabble_reference=list(DABBLE_REF),
                           source='pick_log scheduled_pregame (shown_at<start_utc, start_utc>generated_at) + pregame Kalshi prop ladder captures; edge_log.pregame_split',
                           probability="OUR model only: projection pmf (models.v2.runtime) for props, game_model adapter for game markets; market no-vig is a comparison column",
                           sort='our model probability, descending (one entry per player-market / game-market-side; most likely strike, ladder attached); market-only rows unranked'))


def sort_rows(rows, how):
    if how == 'gap': return sorted(rows, key=lambda r: (r['gap'] is None, -(r['gap'] or 0)))
    return sorted(rows, key=lambda r: r['rank'])


def gap_calibration(c):
    """Per gap bucket over graded model rows of v1 top lists: n, hit rate, mean prob, mean break-even, proven flag.
    Proven only with n>=PROVEN_N and the 95% lower bound of the hit rate above the mean break-even."""
    d.ensure(c)
    out = []
    graded = []
    for s in c.execute("SELECT id,rows_json FROM list_snapshots WHERE version=1 AND (tag LIKE 'list:top50_props:%' OR tag LIKE 'list:top100_all:%')"):
        rows = json.loads(s[1]); g = d.grades(c, s[0])
        graded += [(rows[i], v) for i, v in g.items() if v in ('win', 'loss') and i < len(rows)]
    for lo, hi in GAP_BUCKETS:
        b = [(r, v) for r, v in graded if r.get('prob_source') == 'model' and r.get('gap') is not None and lo <= r['gap'] < hi]
        n = len(b); w = sum(v == 'win' for _, v in b)
        hr = w / n if n else None
        be = sum(r['break_even'] for r, _ in b) / n if n else None
        lb = hr - 1.96 * math.sqrt(hr * (1 - hr) / n) if n else None
        out.append(dict(bucket=f'{lo:.0%}–{hi:.0%}' if hi < 1 else f'≥{lo:.0%}', lo=lo, n=n, hit_rate=hr, expected=sum(r['hit_prob'] for r, _ in b) / n if n else None,
                        break_even=be, proven=bool(n >= PROVEN_N and lb is not None and lb > be)))
    return out


def model_calibration(c):
    """Reliability of OUR model's own probabilities: graded v1 top-list rows with prob_source='model' only, 5-pt buckets from 50%."""
    d.ensure(c)
    graded = []
    for s in [(x['id'], x['tag'], x['list_date'], x['rows_json']) for x in d.official(c, '*') if x['tag'].startswith(('list:top50_props:', 'list:top100_all:', 'list:alt50:'))]:
        rows = json.loads(s[3]); g = d.grades(c, s[0])
        graded += [dict(rows[i], result=v, tag=s[1], list_date=s[2]) for i, v in g.items() if v in ('win', 'loss') and i < len(rows) and rows[i].get('prob_source') == 'model' and 'market_source' in rows[i] and rows[i].get('hit_prob') is not None]
    # one grade per unique leg (Props 50 and All 100 share legs)
    uniq = {}
    for r in graded: uniq.setdefault((r['list_date'], r['event_id'], r.get('player') or '', r['market'], r['selection'], r.get('line'), r.get('venue')), r)
    legs = list(uniq.values())
    edges = [0, .5, .55, .6, .65, .7, .75, .8, .85, .9, .95, 1.0001]
    buckets = []
    for lo, hi in zip(edges, edges[1:]):
        b = [r for r in legs if lo <= r['hit_prob'] < hi]
        n = len(b); w = sum(r['result'] == 'win' for r in b)
        hr = w / n if n else None
        se = math.sqrt(hr * (1 - hr) / n) if n else None
        buckets.append(dict(lo=lo, hi=min(hi, 1.0), n=n, wins=w, hit_rate=hr, mean_prob=sum(r['hit_prob'] for r in b) / n if n else None,
                            ci95=[max(0, hr - 1.96 * se), min(1, hr + 1.96 * se)] if n else None,
                            mean_break_even=(sum(r['break_even'] for r in b if r.get('break_even') is not None) / max(1, sum(r.get('break_even') is not None for r in b))) if n else None))
    n = len(legs)
    brier = sum((r['hit_prob'] - (r['result'] == 'win')) ** 2 for r in legs) / n if n else None
    return dict(generated=datetime.now(timezone.utc).isoformat(), legs=n, brier=brier, buckets=buckets,
                by_version={v: sum(1 for r in legs if r.get('model_version') == v) for v in sorted({r.get('model_version') or '?' for r in legs})},
                rule='graded (official) lists only; prob_source=model rows built under the model-only rules; one grade per unique leg; pushes excluded')


def write_calibration(c, outdir):
    from pathlib import Path
    cal = model_calibration(c)
    outdir = Path(outdir); outdir.mkdir(parents=True, exist_ok=True)
    (outdir / 'list_model_calibration.json').write_text(json.dumps(cal, indent=2))
    pc = lambda v: '—' if v is None else f'{v:.1%}'
    L = ['# Our model calibration (top lists, model-source rows only)', '', f"Generated {cal['generated']} · {cal['legs']} graded legs · Brier {'—' if cal['brier'] is None else format(cal['brier'], '.4f')}", '',
         '| Model prob bucket | N | Hit rate | 95% CI | Mean model prob | Mean break-even |', '|---|---|---|---|---|---|']
    for b in cal['buckets']:
        L.append(f"| {b['lo']:.0%}–{b['hi']:.0%} | {b['n']} | {pc(b['hit_rate'])} | {'—' if not b['ci95'] else pc(b['ci95'][0]) + '–' + pc(b['ci95'][1])} | {pc(b['mean_prob'])} | {pc(b['mean_break_even'])} |")
    L += ['', 'Rule: ' + cal['rule'] + '. Model versions: ' + (', '.join(f'{k} ({v})' for k, v in cal['by_version'].items()) or 'none') + '.']
    (outdir / 'list_model_calibration.md').write_text('\n'.join(L) + '\n')
    return cal


def apply_proven(rows, cal):
    proven = [b['lo'] for b in cal if b['proven']]
    for r in rows:
        if r.get('check') and any(r['gap'] >= lo for lo in proven): r['check'] = False
    return rows


def changes(prev, cur):
    """What changed between two snapshot row lists, keyed per player-market / game-market-side."""
    def k(r): return (r['event_id'], r.get('player') or '', r['market'], r['selection'] if not r.get('player') else '')
    a = {k(r): r for r in (prev or [])}; b = {k(r): r for r in cur}
    added = [r for x, r in b.items() if x not in a]
    dropped = [r for x, r in a.items() if x not in b]
    moved = []
    for x, r in b.items():
        o = a.get(x)
        if not o: continue
        bits = []
        if o.get('line') != r.get('line') or o.get('selection') != r.get('selection'): bits.append(f"strike {o['selection']} {o.get('line')} → {r['selection']} {r.get('line')}")
        if abs((r['hit_prob'] or 0) - (o['hit_prob'] or 0)) >= .02: bits.append(f"prob {o['hit_prob']:.1%} → {r['hit_prob']:.1%}")
        if o.get('price_text') != r.get('price_text'): bits.append(f"price {o.get('price_text')} → {r.get('price_text')}")
        if bits: moved.append((r, bits))
    return dict(added=added, dropped=dropped, moved=moved)


def to_md(data, version=None):
    t = 'Props 50 (Dabble player props)' if data['kind'] == 'props50' else 'All 100 (props + game markets)'
    banner = data.get('uncertified_label') or data.get('banner') or (d.PAPER if not data.get('diagnostic') else 'UNCERTIFIED — diagnostic, not proven edge')
    L = [f"# {data['sport'].upper()} {t} — {data['date']}", '',
         f"**{banner}.** Most to least likely. Generated {d._ts(data['generated_at']).astimezone(d.PT).strftime('%a %b %-d %-I:%M %p PT')}"
         + (f" · frozen as `{data['tag']}` v{version}" if version else ' · not frozen') + '.', '',
         '| # | Game / time PT | Player / team | Market | Side & line | Venue / price | Model % | Source | Break-even | Gap | Model − market no-vig | Ladder | Note |', '|' + '---|' * 13]
    for r in data['rows']:
        line = '' if r['line'] is None else f" {r['line']:g}"
        lad = ', '.join(f"{x['line']:g} {x['price_text']}" + (f" ({x['hit_prob']:.0%})" if x.get('hit_prob') is not None else '') for x in r['ladder'][:6] if x.get('line') is not None)
        edge = '—' if r['edge'] is None else f"{r['edge']*100:+.1f} pts"
        gap = '—' if r['gap'] is None else f"{r['gap']*100:+.1f} pts" + (' ⚠ ' + CHECK if r['check'] else '')
        L.append(f"| {r['rank']} | {r['game']} · {r['start_pt']} | {r['who']} | {r['market_label']} | {side_text(r)} | {venue_text(r)} | "
                 f"{r['hit_prob']:.1%} | {r['prob_source']} ({r.get('model_version') or '?'}) | {'—' if r['break_even'] is None else format(r['break_even'], '.1%')} | {gap} | {edge} | {lad or '—'} | {r['reason']} |")
    if not data['rows']:
        L.append('| — | ' + (d.registry_empty_reason(data) or data.get('empty_reason') or 'No eligible pregame-frozen legs for games that have not started.') + ' |' + ' |' * 11)
    mo = data.get('market_only') or []
    if mo:
        L += ['', f"## Market-only, no model of ours ({len(mo)} market-sides) — not ranked by probability", '', '| Game / time PT | Player / team | Market | Side & line | Venue / price | Market prob | Why unranked |', '|---|---|---|---|---|---|---|']
        for r in mo[:60]:
            L.append(f"| {r['game']} · {r['start_pt']} | {r['who']} | {r['market_label']} | {side_text(r)} | {venue_text(r)} | "
                     f"{'—' if r['market_prob'] is None else format(r['market_prob'], '.1%') + ' (' + r['market_source'] + ')'} | {r['reason']} |")
        if len(mo) > 60: L.append(f'| … {len(mo) - 60} more in the JSON/page | | | | | | |')
    L += ['', f"Considered {data['considered']} frozen legs. Excluded: " + ('; '.join(f'{k}: {v}' for k, v in sorted(data['excluded'].items(), key=lambda x: -x[1])) or 'none') + '.', '',
          f"Gap = hit probability − break-even at the actual price. Model rows with gap ≥ {BIG_GAP:.0%} carry '{CHECK}' until that gap bucket proves calibrated "
          f"(n≥{PROVEN_N}, hit-rate 95% lower bound above break-even). Ranking uses our model only; market no-vig is a comparison column; markets we have no model for are listed separately, unranked."]
    if data.get('kalshi_refresh'): L.insert(2, data['kalshi_refresh'] + '\n')
    if data.get('readiness'):
        L += ['', 'Readiness: ' + json.dumps(data['readiness'], sort_keys=True)]
    return '\n'.join(L) + '\n'
