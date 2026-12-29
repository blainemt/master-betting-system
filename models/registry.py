"""Model registry: loads stdlib runtimes, exposes prop probabilities and lockable forecast sets."""
import math
import json
import logging
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from . import nhl, nba, nfl
from .harness import pois_sf
from .v2 import runtime as v2
from . import nba_event_forecasts
SHIPPED = {}
ET = ZoneInfo("America/New_York")
NHL_ABBR = {"TB": "TBL", "NJ": "NJD", "SJ": "SJS", "LA": "LAK", "UTAH": "UTA", "WSH": "WSH"}
RT = {}


def participation_rejection(e, player, market):
    """A rejected tagged export blocks both date and older-runtime fallbacks."""
    for day in dict.fromkeys(_dates(e)[1:]):
        receipt = v2.participation_review(e['league'], day, player, market)
        if receipt is None:
            continue
        event = dict(e)
        identity = receipt['raw_identity']
        reasons = list(receipt['reasons'])
        if not event.get('event_id') or str(identity.get('event_id') or '') != str(event['event_id']):
            reasons.append('event_mismatch')
        teams = {event.get('home_abbr'), event.get('away_abbr')} - {None,''}
        if len(teams) != 2 or identity.get('team') not in teams:
            reasons.append('team_mismatch')
        if reasons:
            receipt.update(resolved=False, reasons=sorted(set(reasons)))
            return receipt
    return None


def log_participation_rejection(e, player, market, receipt):
    logging.getLogger(__name__).warning('prop_participation_abstain %s', json.dumps(
        dict(event_id=e['event_id'], league=e['league'], player=player,
             market=market, receipt=receipt), sort_keys=True))
def load():
    RT["nhl"] = nhl.Runtime(); RT["nba"] = nba.Runtime(); RT["nfl"] = nfl.Runtime()
    for lg in ("nhl", "nba", "nfl"):
        try: SHIPPED[lg] = v2.shipped(lg)
        except Exception: SHIPPED[lg] = {}
    return {k: v.ok for k, v in RT.items()}

def v2_prob(e, market, line, player):
    """v2 (offline-trained, precomputed) probability for markets whose chosen family beat v1 on the held-out season."""
    lg = e["league"]
    if line is None: return None
    if lg == "nba": return nba_event_forecasts.lookup(e, market, line, player)["probability"]
    if participation_rejection(e, player, market) is not None: return None
    st, d_et, d_utc = _dates(e)
    for d in (d_et, d_utc):
        p = v2.p_over(lg, d, player, market, line)
        if p is not None: return p
    return None

def _dates(e):
    st = datetime.fromisoformat(e["start_utc"])
    return st, st.astimezone(ET).date().isoformat(), st.astimezone(timezone.utc).date().isoformat()

def prop_prob(e, market, line, player):
    """P(over line) for a prop, or None. market like 'player_points'."""
    lg = e["league"]; rt = RT.get(lg)
    if lg == "nba":
        daily = nba_event_forecasts.lookup(e, market, line, player)
        if daily["status"] != "absent": return daily["probability"]
    if participation_rejection(e, player, market) is not None: return None
    p2 = None if lg == "nba" else v2_prob(e, market, line, player)
    if p2 is not None: return p2
    if not rt or not rt.ok or line is None: return None
    st, d_et, d_utc = _dates(e)
    if lg == "nhl" and market == "player_shots_on_goal": return rt.predict(player, d_et, line)
    if lg == "nba": return rt.predict(player, d_utc, market, line)
    if lg == "nfl" and market in ("player_receptions", "player_reception_yds", "player_pass_yds"):
        return rt.predict(player, None, st, market, line)
    return None

def prop_side_prob(e, market, selection, line, player):
    """Exact side win probability; integer Less excludes equality/push mass."""
    from engine import projection_guard as guard
    if e["league"] == "nba":
        slate = _dates(e)[0].astimezone(guard.PT).date().isoformat()
        daily = nba_event_forecasts.lookup(e, market, line, player, selection,
                                          strict_under=guard.enabled(slate, "INTEGER_UNDER_FIX"))
        if daily["status"] != "absent": return daily["probability"]
    if participation_rejection(e, player, market) is not None: return None
    slate = _dates(e)[0].astimezone(guard.PT).date().isoformat()
    if selection == 'under' and line is not None and float(line).is_integer() and guard.enabled(slate, 'INTEGER_UNDER_FIX'):
        for day in _dates(e)[1:]:
            masses = v2.probabilities(e['league'], day, player, market, line)
            if masses is not None:
                if masses.get('saturated') or masses.get('rejected'): return None
                payload = v2._load(e['league'], day) or {}
                pl = payload.get('players', {}).get(nhl_norm(player), {})
                quantiles = pl.get('markets', {}).get(market, {}).get('quantiles')
                if quantiles:
                    return (sum(v < line for v in quantiles) + .5) / (len(quantiles) + 1)
                return masses['under']
        # Legacy discrete runtimes expose survival functions. P(X < k) =
        # 1-P(X > k-1). A left-limit also preserves empirical yard quantiles.
        over = prop_prob(e, market, math.nextafter(float(line), -math.inf), player)
        return None if over is None else 1 - over
    over = prop_prob(e, market, line, player)
    return None if over is None else (over if selection == 'over' else 1 - over)


def make_model_fn(lg):
    def fn(e, market, selection, line, player):
        if not market.startswith("PROP:") or selection not in ("over", "under"): return None
        return prop_side_prob(e, market[5:], selection, line, player)
    return fn

MODEL_IDS = {("nhl", "player_shots_on_goal"): "nhl_sog", ("nba", "player_points"): "nba_points", ("nba", "player_rebounds"): "nba_rebounds",
             ("nba", "player_assists"): "nba_assists", ("nba", "player_threes"): "nba_threes", ("nfl", "player_receptions"): "nfl_wr_rec",
             ("nfl", "player_reception_yds"): "nfl_wr_yds", ("nfl", "player_pass_yds"): "nfl_qb_yds", ("nfl", "targets6"): "nfl_wr6",
             ("nhl", "player_points"): "nhl_points", ("nfl", "player_rush_yds"): "nfl_rb_rush_yds"}

def lock_set(e, prop_lines):
    """Forecasts to lock for an event: list of dicts(model, player, market, line, prob). prop_lines: {(market, player): line} from captured props."""
    lg = e["league"]; rt = RT.get(lg); out = []
    if not rt or not rt.ok: return out
    st, d_et, d_utc = _dates(e)
    if lg == "nhl":
        teams = {NHL_ABBR.get(e["home_abbr"], e["home_abbr"]), NHL_ABBR.get(e["away_abbr"], e["away_abbr"])}
        for name, team, lam, lam0 in rt.candidates(teams, d_et):
            lines = {prop_lines.get(("player_shots_on_goal", nhl_norm(name)))} - {None} or {1.5, 2.5}
            for L in sorted(lines): out.append(dict(model="nhl_sog", player=name, market="player_shots_on_goal", line=L, prob=pois_sf(L, lam), mean=lam, base=pois_sf(L, lam0)))
    elif lg == "nba":
        teams = {e["home_abbr"], e["away_abbr"]}
        for key, h in rt.by.items():
            if h[-1]["team"] not in teams or (st.date() - datetime.fromisoformat(h[-1]["date"]).date()).days > 200: continue
            if sum(x["minutes"] for x in h[-10:]) / len(h[-10:]) < 12: continue   # rotation players only
            name = h[-1]["name"]
            for mk in ("player_points", "player_rebounds", "player_assists", "player_threes"):
                mu = rt.mean(name, d_utc, mk)
                if mu is None: continue
                L = prop_lines.get((mk, nhl_norm(name)), math.floor(mu) + 0.5)
                b = [x for x in h if x["date"] < d_utc][-10:]; k = mk.replace("player_", "")
                bm = sum(x[k] for x in b) / len(b) if b else None
                out.append(dict(model=MODEL_IDS[("nba", mk)], player=name, market=mk, line=L, prob=rt.predict(name, d_utc, mk, L), mean=mu, base=None if bm is None else pois_sf(L, max(bm, .05))))
    elif lg == "nfl":
        teams = {nfl.fix(e["home_abbr"]), nfl.fix(e["away_abbr"])}
        for name, team, p, f in rt.wr_candidates(teams, st):
            out.append(dict(model="nfl_wr6", player=name, market="targets6", line=5.5, prob=p, mean=f["p8"], base=(f["hits"] + 1) / (f["n"] + 2)))
            for mk, base in (("player_receptions", f["r8"]), ("player_reception_yds", f["y8"])):
                L = prop_lines.get((mk, nhl_norm(name)), (math.floor(base) + 0.5) if mk == "player_receptions" else round(base) + 0.5)
                pr = rt.predict(name, team, st, mk, L)
                if pr is not None: out.append(dict(model=MODEL_IDS[("nfl", mk)], player=name, market=mk, line=L, prob=pr, mean=None, base=None))
    out += v2_lock_set(e, prop_lines)
    kept = []
    for o in out:
        rejection = participation_rejection(e, o['player'], o['market'])
        if rejection is not None:
            log_participation_rejection(e, o['player'], o['market'], rejection)
        elif o['prob'] is not None:
            kept.append(o)
    return kept

def v2_lock_set(e, prop_lines):
    """Lock v2 forecasts side by side with v1 (model id suffix _v2) so live grading compares them."""
    lg = e["league"]; out = []
    if not SHIPPED.get(lg): return out
    if lg == "nba": return nba_event_forecasts.lock_set(e, prop_lines, SHIPPED[lg], MODEL_IDS)
    st, d_et, d_utc = _dates(e)
    if lg == "nhl": teams = {NHL_ABBR.get(e["home_abbr"], e["home_abbr"]), NHL_ABBR.get(e["away_abbr"], e["away_abbr"])}
    elif lg == "nfl": teams = {nfl.fix(e["home_abbr"]), nfl.fix(e["away_abbr"])}
    else: teams = {e["home_abbr"], e["away_abbr"]}
    pls = v2.players(lg, d_et) or v2.players(lg, d_utc)
    for key, pl in pls.items():
        if pl.get("team") not in teams: continue
        for mk, m in pl.get("markets", {}).items():
            if mk not in SHIPPED[lg]: continue
            rejection = participation_rejection(e, pl['display'], mk)
            if rejection is not None:
                log_participation_rejection(e, pl['display'], mk, rejection)
                continue
            if mk == "targets6": L = 5.5
            else:
                mu = m.get("mean")
                if mu is None: continue
                L = prop_lines.get((mk, key), math.floor(mu) + 0.5 if mu < 15 else round(mu) + 0.5)
            p = v2.p_over(lg, d_et, pl["display"], mk, L)
            if p is None: p = v2.p_over(lg, d_utc, pl["display"], mk, L)
            mid = MODEL_IDS.get((lg, mk), f"{lg}_{mk.replace('player_', '')}") + "_v2"
            out.append(dict(model=mid, player=pl["display"], market=mk, line=L, prob=p, mean=m.get("mean"), base=None))
    return out

def nhl_norm(n):
    from .harness import norm_name; return norm_name(n)
