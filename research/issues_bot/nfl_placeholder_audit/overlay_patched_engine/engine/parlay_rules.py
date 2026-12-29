"""Enforced Kalshi combo admission, selection and offline quote estimates."""
import math
from datetime import date as D, timedelta
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMBO_FEE = 0.07
STARTER_MIN = 0.8
WINDOW = 5


@lru_cache(maxsize=1)
def _raw():
    import pandas as pd
    p = ROOT / 'data/projection_cache/nba_raw.pkl'
    return pd.read_pickle(p) if p.exists() else None


def starter_rate(athlete_id, before, raw=None):
    """Share of the player's last WINDOW games (minutes > 0, strictly before `before`) that he started."""
    raw = _raw() if raw is None else raw
    if raw is None or not athlete_id:
        return None
    d = raw[(raw.pid.astype(str) == str(athlete_id)) & (raw.opportunity > 0) & (raw.date.astype(str) < str(before))]
    d = d.sort_values('date').tail(WINDOW)
    return float(d.starter.mean()) if len(d) else None


def back_to_back(c, team_abbr, date):
    """True if the team had an NBA game on the previous PT calendar day (from the events table)."""
    if c is None or not team_abbr:
        return None
    import daily_top50 as d
    lo, hi = d.day_bounds((D.fromisoformat(date) - timedelta(days=1)).isoformat())
    row = c.execute("SELECT 1 FROM events WHERE league='nba' AND start_utc>=? AND start_utc<? AND (home_abbr=? OR away_abbr=?) LIMIT 1",
                    (lo, hi, team_abbr, team_abbr)).fetchone()
    return bool(row)


def confirmed_lineup_role(row, player, team_abbr, conn=None):
    """True/False from the latest confirmed pregame lineup (5 listed starters for the player's team) before the
    row's cutoff; None when no confirmed lineup exists. A player missing from a confirmed starting five is bench."""
    import sqlite3
    from datetime import datetime, timezone
    from models.harness import norm_name
    team = next((row.get(s) for s in ('home', 'away') if team_abbr and row.get(s + '_abbr') == team_abbr), None)
    if not team or not row.get('event_id') or not row.get('start_utc'):
        return None
    def ts(v): return datetime.fromisoformat(str(v).replace('Z', '+00:00')).astimezone(timezone.utc)
    cutoff = min(ts(row['start_utc']), ts(row.get('shown_at') or row.get('frozen_at') or datetime.now(timezone.utc).isoformat()))
    try:
        if conn is None:
            from recorder.storage import path
            if not path().exists():
                return None
            conn = sqlite3.connect(f'file:{path()}?mode=ro', uri=True)
        rows = conn.execute("SELECT player,fetched_at FROM lineup_snapshot WHERE league='nba' AND event_id=? AND team=? AND starter=1 "
                            "AND status='confirmed' ORDER BY fetched_at DESC", (str(row['event_id']), team)).fetchall()
    except sqlite3.Error:
        return None
    rows = [(n, at) for n, at in rows if ts(at) < cutoff]
    if not rows:
        return None
    latest = rows[0][1]
    five = {norm_name(n) for n, at in rows if at == latest}
    if len(five) < 5:
        return None
    return norm_name(player) in five


def confirmed_nhl_participation(row, conn=None):
    """Return explicit pregame NHL skater participation, otherwise None.

    Recorder contract: confirmed starter=1 denotes a named skater explicitly IN
    published confirmed forward/defense lines; confirmed starter=0 denotes an
    explicit scratch/OUT. Starter means participation, not opening shift here.
    Scratch-list absence, roster presence, probable lines and goalie evidence
    never establish IN. Latest player capture before the explicit lineup_asof
    (otherwise quote time) and puck drop wins; unknown/conflicting captures fail closed. No historical inference.
    """
    import sqlite3
    from datetime import datetime
    from models.harness import norm_name
    if (row.get('league') != 'nhl' or not row.get('player') or row.get('live')
            or not str(row.get('market', '')).upper().startswith('PROP:')):
        return None
    owned = conn is None
    def ts(value):
        stamp = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
        if stamp.tzinfo is None:
            raise ValueError('Timezone required')
        return stamp
    try:
        cutoff = min(ts(row['start_utc']), ts(row.get('lineup_asof') or row.get('shown_at') or row['frozen_at']))
        if owned:
            from recorder.storage import path
            if not path().exists(): return None
            conn = sqlite3.connect(path().resolve().as_uri() + '?mode=ro', uri=True)
        rows = conn.execute("SELECT player,team,starter,status,fetched_at FROM lineup_snapshot WHERE league='nhl' AND event_id=?", (str(row['event_id']),)).fetchall()
        evidence = [(team, flag, status, ts(at)) for name, team, flag, status, at in rows
                    if norm_name(name) == norm_name(row['player']) and ts(at) < cutoff]
        if not evidence: return None
        latest = max(at for _, _, _, at in evidence)
        states = {(team, flag, status) for team, flag, status, at in evidence if at == latest}
        if len(states) != 1: return None
        team, flag, status = states.pop()
        teams = {row.get(k) for k in ('home', 'away', 'home_abbr', 'away_abbr')} - {None, ''}
        if team not in teams or status != 'confirmed' or flag not in (0, 1): return None
        return bool(flag)
    except (sqlite3.Error, ValueError, TypeError, KeyError):
        return None
    finally:
        if owned and conn is not None: conn.close()


def player_meta(league, date, player):
    from models.v2 import runtime
    from models.harness import norm_name
    meta = runtime._load(league, date) or {}
    return (meta.get('players') or {}).get(norm_name(player or ''), {})


def core_status(row, c=None, date=None, meta=None, raw=None):
    """Pregame NBA core/role or explicit NHL prop participation; unknown stays None."""
    if row.get('league') == 'nhl' and row.get('player') and str(row.get('market', '')).upper().startswith('PROP:'):
        role = confirmed_nhl_participation(row)
        return dict(starter_rate=None, pregame_starter=role, in_lineup=role, b2b=None, core=None)
    if row.get('league') != 'nba' or not row.get('player'):
        return dict(starter_rate=None, b2b=None, core=None)
    date = date or str(row.get('start_utc', ''))[:10]
    meta = player_meta('nba', date, row['player']) if meta is None else meta
    sr = starter_rate(meta.get('athlete_id'), date, raw)
    b2b = back_to_back(c, meta.get('team'), date)
    role = None
    if row.get('event_id') and row.get('start_utc'):
        from engine import blowout
        role = blowout.pregame_role(row, row['player'])  # explicit pregame lineup beats last season's starts
        if role is None:
            role = confirmed_lineup_role(row, row['player'], meta.get('team'))
    starter = role if role is not None else (None if sr is None else sr >= STARTER_MIN)
    core = None if starter is None or b2b is None else (starter and not b2b)
    confirmed = confirmed_lineup_role(row, row["player"], meta.get("team"))
    return dict(starter_rate=sr, pregame_starter=role, in_lineup=confirmed, b2b=b2b, core=core)


def quote_estimate(prices):
    """Expected RFQ quote for YES on all legs (prices as 0-1 asks)."""
    if not prices:
        return dict(legs=0, leg_product=None, est_quote=None, est_cost_per_contract=None, est_payout_multiple=None)
    prod = math.prod(prices)
    q = prod * FITTED_MARKUP
    return dict(legs=len(prices), leg_product=prod, est_quote=q, est_cost_per_contract=q * (1 + COMBO_FEE),
                est_payout_multiple=1 / (q * (1 + COMBO_FEE)), est_markup=FITTED_MARKUP)

# Median yes_price/prod_ask, n=5 usable observations, 2026-10-21,
# data/live_snipe/combos_2026-10-21.jsonl. Sparse counts preclude a length fit.
FITTED_MARKUP = 1.1005943209333042
MIN_JOINT_P = 0.10
MIN_EV = 0.0
# Model-versus-ask disagreement cap; market mid is never confidence.
MAX_MODEL_ASK_GAP = 0.15


def model_probability(leg):
    """Our model fields only, in canonical precedence; never mid/implied/blended."""
    # 'p' from picks.rank_legs is the neutral 0.5 placeholder when source == 'unknown_neutral': missing, not a model p.
    return next((leg[k] for k in ('model_p', 'p_model', 'model_prob', 'hit_prob', 'p')
                 if leg.get(k) is not None and not (k == 'p' and leg.get('source') == 'unknown_neutral')), None)


def normalize(leg):
    """Adapt display rows without substituting market probability for Model %."""
    r = dict(leg)
    r['p'] = model_probability(leg)
    r['ask'] = leg.get('ask')
    if r['ask'] is None and leg.get('yes_ask') is not None:
        r['ask'] = leg['yes_ask'] / 100
    r['game'] = leg.get('event_id') or leg.get('game')
    market = str(leg.get('market', '')).lower()
    r['kind'] = ('prop' if leg.get('player') else
                 'total' if 'total' in market else 'spread' if 'spread' in market else leg.get('kind', 'ml'))
    if 'starter' not in r:
        r['starter'] = leg.get('pregame_starter')
    if 'in_lineup' not in r:
        r['in_lineup'] = None
    return r


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def admit(leg, *, ranked=False, ranked_unders=False):
    """Fail closed on missing Model %, ask, or confirmed prop lineup evidence.

    p must be our model probability. Display/live blends cannot override it.
    Prices are dollars, not cents. ranked_unders is a PAPER board-only
    exception for unknown prop roles; confirmed bench still fails.
    """
    r = normalize(leg)
    reasons = []
    from models.gamelines_certified import gate_leg
    game_gate = gate_leg(r)
    if not game_gate['eligible']:
        reasons.append('Game-line certification: ' + game_gate['reason'])
    source = str(r.get('prob_source') or '').lower()
    detail = str(r.get('probability_source') or '').lower()
    if source in ('market', 'market_implied', 'market-implied', 'market_derived', 'market_blend') or 'market-implied fallback' in detail:
        reasons.append('Independent model probability required; market fallback is not a model')
    p, ask = r.get('p'), r.get('ask')
    if not _number(p) or not (0 < p <= 1 if ranked else .89 <= p <= 1):
        reasons.append('Model probability must be > 0 and <= 1' if ranked else 'Model probability must be >= 0.89 and <= 1')
    if not ranked and (not _number(ask) or not 0 < ask <= .90):
        reasons.append('Kalshi yes ask must be > 0 and <= 0.90')
    if not ranked and _number(p) and _number(ask) and p - ask > MAX_MODEL_ASK_GAP + 1e-12:
        reasons.append(f'Model % exceeds Kalshi ask by > {MAX_MODEL_ASK_GAP:.2f} (market disagreement; long-shot by price)')
    prop = r['kind'] == 'prop'
    if prop:
        from engine import injury_gate
        if injury_gate.blocked(r.get('injury_status')):
            reasons.append('Player unavailable due to injury/status')
        if not ranked and (injury_gate.tagged(r.get('injury_status')) or r.get('injury_soft_ok') is False):
            reasons.append('Injury status tagged or feed stale/unknown')
        unknown_ok = ranked and ranked_unders and r.get('selection') == 'under'
        lineup_blocked = (r.get('starter') is False or r.get('in_lineup') is False) if unknown_ok else (r.get('starter') is not True or r.get('in_lineup') is not True)
        if lineup_blocked:
            reasons.append('Prop requires a starter in the confirmed lineup')
        if r.get('b2b') is True or r.get('core') is False:
            reasons.append('Bench or back-to-back prop excluded')
        if _number(r.get('fouls')) and r['fouls'] >= 4:
            reasons.append('Four or more fouls')
    margin = r.get('margin')
    period = r.get('period', 0)
    second_half = str(period).upper() in ('2H', 'H2', '3', '4', 'Q3', 'Q4', 'OT') or (_number(period) and period >= 3)
    live_blowout = r.get('live') and _number(margin) and (abs(margin) >= 20 or (second_half and abs(margin) >= 15))
    from engine import blowout
    projected = blowout.risk(r.get('league'), r.get('blowout_spread'), r.get('blowout_total'))['blowout_high']
    if (prop or r.get('minutes_dependent')) and (live_blowout or projected or r.get('blowout_high') or r.get('projected_blowout')):
        reasons.append('Current/projected blowout: minutes-dependent leg excluded')
    if r['kind'] == 'total' and not r.get('total_anchor'):
        if r.get('pace_extrapolated') or r.get('estimator') in ('pace', 'pace-extrapolated', 'pace_extrapolated'):
            reasons.append('Pace-extrapolated total requires total_anchor')
    return not reasons, reasons


def ticket_reasons(legs, *, max_per_game=2):
    """Admission, concentration caps and no uncertified game-line joints."""
    if isinstance(max_per_game, bool) or not isinstance(max_per_game, int) or max_per_game < 1:
        raise ValueError('max_per_game must be a positive integer')
    reasons = [reason for leg in legs for reason in admit(leg)[1]]
    players, games, joint_groups = set(), {}, {}
    for leg in legs:
        r = normalize(leg)
        player = ' '.join(str(r.get('player') or '').casefold().split())
        if player:
            if player in players: reasons.append('At most one leg per player')
            players.add(player)
        game = r.get('game')
        if not game:
            reasons.append('Game identity required for correlation cap')
        else:
            joint_groups.setdefault(str(game), []).append(r)
            games[game] = games.get(game, 0) + 1
            if games[game] > max_per_game:
                reasons.append('At most two legs per game' if max_per_game == 2 else f'At most {max_per_game} leg(s) per game')
    # This builder has marginal certificates only. A concentration cap cannot
    # certify a game-line joint, including a game line paired with a prop.
    from models.gamelines_certified import gate_leg
    if any(len(group) > 1 and any(gate_leg(r)['reason'] != 'outside_game_line_rebuild_scope'
                                 for r in group) for group in joint_groups.values()):
        reasons.append('Game-line certification: same_game_joint_not_certified')
    return reasons


def combo_reasons(legs, markup=None, complete=True, allow_longshot=False, *, max_per_game=2):
    """Full ticket gate for any Kalshi combo a surface returns: per-leg admission, player/game caps,
    joint Model % >= MIN_JOINT_P and (for a finished ticket) EV >= MIN_EV at the estimated quote."""
    from engine.leg_floor import check_slip
    reasons = ticket_reasons(legs, max_per_game=max_per_game)
    reasons.extend('Leg floor: ' + str(v) for v in check_slip([dict(l, model_probability=model_probability(l)) for l in legs], 'kalshi', allow_longshot=allow_longshot))
    if not legs or reasons:
        return reasons
    markup = FITTED_MARKUP if markup is None else markup
    rs = [normalize(l) for l in legs]
    jp = math.prod(r['p'] for r in rs)
    price = math.prod(r['ask'] for r in rs) * markup
    if jp < MIN_JOINT_P - 1e-12:
        reasons.append(f'Joint probability below {MIN_JOINT_P:.2f} floor')
    if complete and jp / price - 1 < MIN_EV - 1e-12:
        reasons.append('EV below zero floor')
    return reasons


def legs_needed(target_multiple, p_leg=.9, ask_leg=.9, markup=FITTED_MARKUP):
    """Minimum count for a gross payout multiple; floors are checked by select."""
    if not all(_number(x) for x in (target_multiple, p_leg, ask_leg, markup)) or target_multiple <= 0 or not 0 < p_leg <= 1 or not 0 < ask_leg < 1 or markup <= 0:
        raise ValueError('Invalid target, probability, ask or markup')
    return max(1, math.ceil(math.log(target_multiple * markup) / -math.log(ask_leg) - 1e-12))


def payout_table(max_legs=15):
    """Typical 89% Model / 90c ask legs; gross quote, no extra fee assumed."""
    return [dict(n_legs=n, joint_p=.89**n, price=(price := .9**n*FITTED_MARKUP),
                 payout_multiple=1/price, ev_per_dollar=.89**n/price-1)
            for n in range(1, max_legs+1)]


def select(legs, target_payout=None, stake=10, markup=None, allow_longshot=False, *, max_per_game=2):
    """Greedy independent-product selector. target_payout is gross dollars.

    Rank by 1-log(p)/log(ask), descending (smaller probability loss per
    unit price loss is better). Never add a leg below joint-p/EV floors.
    """
    markup = FITTED_MARKUP if markup is None else markup
    if not _number(stake) or stake <= 0 or not _number(markup) or markup <= 0:
        raise ValueError('Positive stake and markup required')
    if target_payout is not None and (not _number(target_payout) or target_payout <= 0):
        raise ValueError('Positive target payout required')
    ticket_reasons([], max_per_game=max_per_game)
    accepted, rejected = [], []
    for leg in legs:
        ok, reasons = admit(leg)
        if ok: accepted.append(leg)
        else: rejected.append((leg, reasons))
    accepted.sort(key=lambda l: 1-math.log(normalize(l)['p'])/math.log(normalize(l)['ask']), reverse=True)
    chosen = []; jp = 1.; product = 1.; needed = None
    # Compute count needed on the correlation-compatible greedy path, even if
    # a safety floor later prevents selecting that many legs.
    path = []; path_price = 1.
    for leg in accepted:
        if ticket_reasons(path+[leg], max_per_game=max_per_game): continue
        path.append(leg); path_price *= normalize(leg)['ask']
        if target_payout is not None and stake/(path_price*markup) >= target_payout:
            needed = len(path); break
    for leg in accepted:
        reasons = ticket_reasons(chosen+[leg], max_per_game=max_per_game)
        r = normalize(leg)
        new_p, new_price = jp*r['p'], product*r['ask']*markup
        if new_p < MIN_JOINT_P: reasons.append('Joint probability below 0.10 floor')
        if new_p/new_price-1 < MIN_EV: reasons.append('EV below zero floor')
        if reasons:
            rejected.append((leg, reasons)); continue
        chosen.append(leg); jp = new_p; product *= r['ask']
        if target_payout is not None and stake/(product*markup) >= target_payout: break
    from engine.leg_floor import check_slip
    violations=check_slip([dict(l,model_probability=model_probability(l)) for l in chosen],
                          'kalshi',allow_longshot=allow_longshot)
    if violations:
        rejected.extend((l,['Leg floor guard']) for l in chosen)
        chosen=[]
    price = product*markup if chosen else None
    feasible = bool(chosen) and (target_payout is None or stake/price >= target_payout)
    return dict(legs=chosen, n_legs=len(chosen), joint_p=jp if chosen else None,
                joint_price=price, payout_multiple=1/price if price else None,
                ev_per_dollar=jp/price-1 if price else None, legs_needed_for_target=needed,
                feasible=feasible, rejected=rejected, max_per_game=max_per_game,
                probability_note='Independent marginal product; game cap reduces concentration but does not certify joint calibration.',
                message='Target satisfied under enforced rules' if feasible else
                'Infeasible: insufficient admitted, correlation-compatible legs or joint probability/EV floor; rules were not relaxed')
