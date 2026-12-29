"""Accept-time freshness gate for live Kalshi combo snipes.

Tonight's lesson (2026-10-21): quotes and game state went stale between selection and accept.
Before ANY accept, the caller must:
  1. rescan every leg's live market + game state (each row < MAX_AGE_S old),
  2. refetch the RFQ quote (< MAX_AGE_S old, still open, same rfq/market),
  3. re-run engine.parlay_rules.combo_reasons on the rebuilt legs (89% Model %, <=90c, live mid,
     starters, fouls, blowout, 1 leg/player, 2/game, joint >= 10%, EV >= 0),
  4. abort if any leg ask moved more than LEG_MOVE_TOL or the combo YES price rose above plan.

`check` is pure. `guarded_accept` only calls the `accept` callable it is handed when every check
passes; this module never talks to Kalshi's order/accept endpoints itself. The CLI is a read-only
dry run (public market-data GETs + ESPN) that prints the verdict and NEVER accepts.

python3 -m research.live_snipe.freshness --plan /tmp/plan.json [--quote /tmp/quote.json]
plan.json: {"market": "...", "rfq": "...", "yes_price": 0.123, "legs": [{ticker, ask, game, who, stat, strike, side?, ...}]}
"""
import json
import math
import os
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from engine import parlay_rules  # noqa: E402

MAX_AGE_S = 60.0
LEG_MOVE_TOL = 0.02      # dollars: either direction (down = market lost faith, up = we overpay)
COMBO_REL_TOL = 0.02     # combo YES price may not exceed plan by more than 2%
LIVE_STATES = ('in',)


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def default_rebuild(row):
    from research.live_snipe.select_combo import to_leg
    return to_leg(row)


def quote_yes(quote):
    """Combo YES price implied by a maker quote (we take YES = 1 - maker NO bid)."""
    if quote.get('yes_price') is not None:
        return float(quote['yes_price'])
    nb = quote.get('no_bid_dollars')
    return None if nb is None else 1 - float(nb)


def check(plan, fresh_rows, quote, quote_fetched_at, now=None, rebuild=None,
          max_age=MAX_AGE_S, leg_tol=LEG_MOVE_TOL, combo_tol=COMBO_REL_TOL):
    """Return dict(ok, reasons, legs, yes_price). Fails closed on anything missing."""
    now = time.time() if now is None else now
    rebuild = rebuild or default_rebuild
    reasons = []
    planned = {l['ticker']: l for l in plan.get('legs') or []}
    if not planned:
        reasons.append('Plan has no legs')
    fresh = {r.get('ticker'): r for r in fresh_rows or []}
    legs = []
    for t, pl in planned.items():
        r = fresh.get(t)
        if r is None:
            reasons.append(f'{t}: no fresh rescan'); continue
        ts = r.get('scan_ts')
        if not _num(ts) or now - ts > max_age or ts - now > 5:
            reasons.append(f'{t}: live state stale ({"missing ts" if not _num(ts) else f"{now - ts:.0f}s old"})')
        if r.get('state') is not None and r['state'] not in LIVE_STATES:
            reasons.append(f'{t}: game no longer live ({r["state"]})')
        qt = r.get('quote_ts', ts)
        if not _num(qt) or now - qt > max_age or qt - now > 5:
            reasons.append(f'{t}: market quote stale')
        if r.get('state') is None:
            reasons.append(f'{t}: missing live state')
        if r.get('est_stale'):
            reasons.append(f'{t}: Model % not recomputed from fresh state')
        if r.get('market_status') not in (None, 'active', 'open'):
            reasons.append(f'{t}: market {r["market_status"]}')
        old, new = pl.get('ask'), r.get('ask')
        if not _num(new):
            reasons.append(f'{t}: no fresh ask')
        elif _num(old) and abs(new - old) > leg_tol + 1e-12:
            reasons.append(f'{t}: ask moved {old:.2f} -> {new:.2f}')
        try:
            leg = rebuild(r)
        except Exception as ex:  # malformed row must abort, not crash past the gate
            reasons.append(f'{t}: rebuild failed ({type(ex).__name__})'); continue
        legs.append(leg)
    if legs and len(legs) == len(planned):
        reasons += parlay_rules.combo_reasons(legs)
    # Quote freshness and price.
    yes = None
    if not quote:
        reasons.append('No fresh quote')
    else:
        if not _num(quote_fetched_at) or now - quote_fetched_at > max_age or quote_fetched_at - now > 5:
            reasons.append('Quote stale or fetch time unknown')
        if quote.get('status') != 'open':
            reasons.append(f'Quote status {quote.get("status")}')
        if plan.get('rfq') and quote.get('rfq_id') not in (None, plan['rfq']):
            reasons.append('Quote belongs to a different RFQ')
        if plan.get('market') and quote.get('market_ticker') not in (None, plan['market']):
            reasons.append('Quote is for a different market')
        yes = quote_yes(quote)
        py = plan.get('yes_price')
        if not _num(yes) or not 0 < yes < 1:
            reasons.append('Quote price missing')
        elif _num(py) and yes > py * (1 + combo_tol) + 1e-12:
            reasons.append(f'Combo price moved {py:.4f} -> {yes:.4f}')
    return dict(ok=not reasons, reasons=reasons, legs=legs, yes_price=yes, checked_at=now)


def guarded_accept(plan, rescan, fetch_quote, accept, clock=time.time, log=None, rebuild=None):
    """rescan(tickers) -> rows with scan_ts; fetch_quote() -> (quote, fetched_at); accept(quote) only if ok.

    The verdict is computed immediately before accept with the same clock; nothing is retried here.
    """
    rows = rescan([l['ticker'] for l in plan.get('legs') or []])
    quote, fetched = fetch_quote()
    verdict = check(plan, rows, quote, fetched, now=clock(), rebuild=rebuild)
    if log:
        log(dict(stage='freshness_check', ok=verdict['ok'], reasons=verdict['reasons'], yes=verdict['yes_price'], ts=verdict['checked_at']))
    if not verdict['ok']:
        return dict(verdict, accepted=False)
    return dict(verdict, accepted=True, response=accept(quote))


# ---------- read-only rescan (public endpoints only) ----------
def _get(url):
    with urllib.request.urlopen(url, timeout=20) as r:
        return json.load(r)


ESPN_FIX = {'GS': 'GSW', 'SA': 'SAS', 'NY': 'NYK', 'NO': 'NOP', 'UTAH': 'UTA', 'WSH': 'WAS'}


def rescan_public(plan_legs, espn_ids, get=_get, clock=time.time):
    """Fresh rows for planned legs from Kalshi public market data + ESPN summary (read-only)."""
    from research.live_snipe.live_state import fetch_live_state, player_state, estimate_live_prop
    out, games = [], {}
    for g, eid in espn_ids.items():
        try:
            games[g] = fetch_live_state(eid, get=get, clock=clock)
        except (ValueError, KeyError, TypeError, OSError):
            games[g] = {}
    for pl in plan_legs:
        quote_ts = clock()
        m = get(f"https://api.elections.kalshi.com/trade-api/v2/markets/{pl['ticker']}").get('market', {})
        ya, yb = float(m.get('yes_ask_dollars') or 0), float(m.get('yes_bid_dollars') or 0)
        side_no = pl.get('side') == 'no'
        ask, bid = (1 - yb, 1 - ya) if side_no else (ya, yb)
        gs = games.get(pl.get('game'), {})
        ps = player_state(pl, gs)
        row = dict(pl, ask=ask, bid=bid, market_status=m.get('status'), scan_ts=gs.get('fetched_at'), quote_ts=quote_ts, state=gs.get('state'),
                   period=gs.get('period', pl.get('period')), clock=gs.get('clock', pl.get('clock')),
                   margin=gs.get('margin', pl.get('margin')))
        if ps:
            row.update(fouls=ps.get('fouls'), minutes_played=ps.get('mins'), mins=ps.get('mins'), starter=ps.get('starter'), on_floor=ps.get('on_floor'))
        row.update(blowout_high=gs.get('blowout_high'), garbage_time=gs.get('garbage_time'), scores=gs.get('scores'), lead_home=gs.get('lead_home'), pace_ratio=gs.get('pace_ratio'))
        if pl.get('kind') == 'game_line' or str(pl.get('stat', '')).startswith('KXNBA'):
            # Game lines: select_combo.to_leg recomputes Model % (live_v2.game_line_v2) from these fields.
            row.update(kind='game_line', rem_game=gs.get('rem_game'),
                       cur=gs.get('total') if pl.get('stat') == 'KXNBATOTAL' else gs.get('lead_home'))
            row['est_stale'] = gs.get('rem_game') is None or row.get('cur') is None
        else:
            probability, flags = estimate_live_prop(row, gs)
            row.update(cur=ps.get(pl.get('stat')), p_model=probability, est=probability,
                       live_estimated=True, risk_flags=flags, est_stale=probability is None)
        row['model_ts'] = clock() if not row.get('est_stale') else None
        out.append(row)
    return out


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    def arg(k, d=None): return argv[argv.index(k) + 1] if k in argv else d
    plan = json.load(open(arg('--plan')))
    ids = json.loads(arg('--espn', '{}'))
    rows = rescan_public(plan['legs'], ids)
    q = json.load(open(arg('--quote'))) if arg('--quote') else None
    v = check(plan, rows, q, os.path.getmtime(arg('--quote')) if q else None)
    print(json.dumps(dict(ok=v['ok'], reasons=v['reasons'], yes_price=v['yes_price']), indent=2))
    print('DRY RUN: this tool never accepts, places or cancels orders.')
    return 0 if v['ok'] else 2


if __name__ == '__main__':
    sys.exit(main())
