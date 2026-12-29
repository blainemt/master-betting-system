"""CLA-403 booster-engine leg rules v2 (follow-through on CLA-364).

Research prototype only. NOT executed: python3 was refused in this runner, so
this is a port of the jq stages in README.md (Q3 rule replay, Q-pool admission).
Never import this from production code; it places nothing and sends nothing.

Changes against CLA-364 section 8 (see report section 3):
  * team tails split: total/team-total NO = booster; total YES = bulk; spreads = shadow
  * TOTAL_NO band 0.85 <= a < 0.97 (CLA-364 used 0.82)
  * NHL prior gate is log-only (no block)
  * solo-game rule replaced by "one game-level leg per game"
  * per-game caps by sport (NBA 6 player legs, NHL 1 per team, others 3)
  * rung targets are composition-aware (no fixed 118/404/2105 table; 1000x not auto-infeasible)
  * fixed R >= 0.69 budget dropped (it rejects every ticket of 45+ legs at 2c width);
    budget is ebar >= -0.14 plus half-width <= 1.5c on bulk legs
  * dabble16 no longer reuses the Kalshi admission bands (CLA-364 port blocked
    every NO ceiling at 95c+, which emptied the Dabble pool)
"""
import math
from collections import defaultdict

CORE_LIVE = {"nba", "nfl", "nhl", "ncaaf", "mlb"}   # NCAAB excluded on live tickets
NEAR_CERTAIN = 0.99
MAX_W = 0.05
BULK_MAX_W = 0.03
PER_GAME_PLAYER_CAP = {"nba": 6, "nfl": 3, "ncaaf": 2, "mlb": 3}   # NHL handled per team
NHL_PER_TEAM_CAP = 1


def comp(leg):
    """Component class from series name, side and protected flag."""
    s, sd = leg["series"].upper(), leg["side"]
    if leg.get("player"):
        if sd == "yes":
            return "PROT_YES" if leg.get("protected") or "PROT" in s else "STD_YES"
        return "NO_CEIL"
    if "SPREAD" in s or "WINMARGIN" in s:
        return "SPREAD_" + sd.upper()
    if "TOTAL" in s:
        return "TOTAL_" + sd.upper()          # TOTAL_NO / TOTAL_YES (incl. team totals)
    if "GAME" in s:
        return "ML_" + sd.upper()
    return "OTHER"


def mid(leg):
    return (leg["a"] + leg["b"]) / 2.0


def p_leg(leg):
    """Selection probability: the tight-quote mid, never raised by research uplifts."""
    m = mid(leg)
    if leg["comp"] == "PROT_YES" and leg["a"] < 0.96:
        return m - 0.06                       # protected haircut (CLA-277/283)
    return m


def admit(leg, g1_on=True):
    """Return a decision code. First block wins. g1_on: CLA-394 YES-floor regime gate."""
    s, c, a, b = leg["sport"], leg["comp"], leg["a"], leg["b"]
    if s == "ncaab":
        return "BLOCK_NCAAB"
    if s not in CORE_LIVE:
        return "BLOCK_SCOPE"
    if leg.get("phase", "pregame") != "pregame":
        return "BLOCK_LIVE"
    if b is None or a - b > MAX_W + 1e-9 or leg.get("size", 5) < 5:
        return "BLOCK_QUOTE"
    if leg.get("quote_age_min", 0) > 120:
        return "BLOCK_STALE"
    if a >= NEAR_CERTAIN:
        return "BLOCK_NEAR_CERTAIN"
    if c == "STD_YES":
        return "BLOCK_YES_NOT_PROT"
    if c == "PROT_YES":
        floor = 0.97 if s == "nfl" else 0.96
        return "ADMIT_PROT_ANCHOR" if a >= floor else "BLOCK_PROT_LT96"
    if c == "NO_CEIL":
        if a < 0.85:
            return "BLOCK_NO_CEIL_TRAP"
        if a >= 0.95:
            return "BLOCK_FILLER_95"
        if a - b > BULK_MAX_W + 1e-9:
            return "BLOCK_BULK_WIDTH"
        return "ADMIT_NO_CEIL_BULK"
    if c.startswith("SPREAD_"):
        return "SHADOW_SPREAD"                # -4.4 pp on 219 placed legs
    if c == "TOTAL_NO":
        if not (0.85 <= a < 0.97):
            return "BLOCK_BAND"
        if s == "ncaaf" and leg.get("line_age_min", 999) > 60:
            return "BLOCK_STALE_LINE"
        if s == "nhl" and not leg.get("goalies_confirmed", False):
            return "HOLD_GOALIES"
        if s == "mlb":
            return "SHADOW_MLB"
        return "ADMIT_TOTAL_NO_BOOSTER"
    if c == "TOTAL_YES":
        if not (0.85 <= a < 0.95):
            return "BLOCK_BAND"
        if s in ("nfl", "ncaaf") and not leg.get("dome", False):
            w = leg.get("wind_mph")
            if w is None or w >= 15:
                return "BLOCK_WIND"
        if a - b > BULK_MAX_W + 1e-9:
            return "BLOCK_BULK_WIDTH"
        if s == "mlb":
            return "SHADOW_MLB"
        return "ADMIT_TOTAL_YES_BULK"
    if c == "ML_YES":
        return "ADMIT_ML_ANCHOR" if a >= 0.85 else "BLOCK_ML_LT85"
    return "BLOCK_OTHER"


def kappa(leg):
    p = p_leg(leg)
    return math.log(leg["a"]) / math.log(p) if 0 < p < 1 else 0.0


def fill_ratio(rung, yes_share):
    """Planning ratio filled/posted from the Dec 27 receipts (CLA-394 grid, report 2.4).

    NO-only tickets filled at 0.99-1.02 of posted through 500x and 0.655 at 1000x.
    YES/PROT-heavy tickets filled at 0.76-0.86 at 50x, 0.67-0.75 at 100x,
    0.35-0.46 at 250x, and 0.01-0.33 at 500x+ (the three multi-sport PROT 1000x
    tickets all stopped at 19 ticks, 492x). A ratio that spread cannot be planned,
    so 500x+ with YES legs returns None. Tickets with 1-10% YES legs were never
    observed; treating them as NO-only is an untested assumption (report F3).
    """
    if yes_share <= 0.10:
        return 1.0 if rung <= 500 else 0.65
    return {50: 0.78, 100: 0.70, 250: 0.42}.get(rung, None)   # None = not reachable


def posted_target(rung, yes_share, margin=1.05):
    r = fill_ratio(rung, yes_share)
    if r is None:
        return None
    return rung / r * margin


def per_game_ok(leg, legs):
    g, s = leg["g"], leg["sport"]
    same = [x for x in legs if x["g"] == g]
    game_level = [x for x in same if not x.get("player")]
    if not leg.get("player"):
        return len(game_level) == 0          # one game-level leg per game
    players = [x for x in same if x.get("player")]
    if s == "nhl":
        team = leg.get("team")
        return sum(1 for x in players if x.get("team") == team) < NHL_PER_TEAM_CAP
    return len(players) < PER_GAME_PLAYER_CAP.get(s, 3)


def build_rung(pool, rung, slate_stake_usd, ticket_stake_usd, unit_usage_usd,
               used_count, g1_on=True, max_prot_anchors=2):
    """Greedy kappa-ranked build. Returns a ticket dict or an infeasible code.

    unit_usage_usd: dollars already placed on each unit u on this slate (all waves).
    """
    cand = [dict(l, dec=admit(l, g1_on)) for l in pool]
    cand = [l for l in cand if l["dec"].startswith("ADMIT")]
    # boosters first (they carry the measured edge), then by kappa, reuse last, then p
    order = {"ADMIT_TOTAL_NO_BOOSTER": 0, "ADMIT_PROT_ANCHOR": 1, "ADMIT_ML_ANCHOR": 1}
    cand.sort(key=lambda l: (order.get(l["dec"], 2), used_count.get(l["key"], 0) >= 2,
                             -kappa(l), -p_leg(l), l["key"]))
    unit_cap = max(10.0, 0.25 * slate_stake_usd)
    legs, units, ladders, lnm, n_prot = [], set(), set(), 0.0, 0
    # Plan on the NO-only target while building (anchors sort early, so a running
    # YES share would be transiently high); the real composition is checked after.
    need_build = posted_target(rung, 0.0)
    for l in cand:
        if lnm >= math.log(need_build):
            break
        if l["u"] in units or l["lad"] in ladders:
            continue
        if not per_game_ok(l, legs):
            continue
        if unit_usage_usd.get(l["u"], 0.0) + ticket_stake_usd > unit_cap:
            continue                          # K11: switch player, never tighten the rung
        if l["comp"] == "PROT_YES" and n_prot >= max_prot_anchors:
            continue
        if l["sport"] == "ncaaf" and sum(x["sport"] == "ncaaf" for x in legs) >= 2:
            continue
        legs.append(l); units.add(l["u"]); ladders.add(l["lad"]); lnm += -math.log(l["a"])
        n_prot += l["comp"] == "PROT_YES"
    yes_share = sum(1 for x in legs if x["side"] == "yes") / max(1, len(legs))
    need = posted_target(rung, yes_share)
    if need is None:
        return {"feasible": False, "why": "RUNG_UNPLANNABLE_YES_HEAVY"}
    if lnm < math.log(need):
        return {"feasible": False, "why": "RUNG_INFEASIBLE_UNDER_CAPS", "posted": math.exp(lnm)}
    ln_r = sum(math.log(p_leg(l) / l["a"]) for l in legs)
    ebar = ln_r / lnm
    ok = ebar >= -0.14
    return {"feasible": ok, "why": None if ok else "BUDGET_EBAR", "legs": legs,
            "posted": math.exp(lnm), "posted_target": need, "R_mid": math.exp(ln_r),
            "ebar": ebar, "exp_miss": sum(1 - p_leg(l) for l in legs),
            "p_all_mid": math.exp(sum(math.log(p_leg(l)) for l in legs)),
            "fill_ratio_plan": fill_ratio(rung, yes_share)}


def dabble_p(leg):
    """Dabble leg probability from the matching Kalshi quote, capped by band history.

    Q4: 95-96c legs hit 96.3-97.5%; 97-98c legs hit 94.9% (NO ceilings) to 100%
    (PROT, small n); 99c+ mixed. Cap at 0.965 so ranking does not chase 97c+ asks.
    """
    return min(mid(leg), 0.965)


def dabble_eligible(leg):
    s, c = leg["sport"], leg["comp"]
    if s not in CORE_LIVE:          # also excludes ncaab
        return False
    if leg["b"] is None or leg["a"] - leg["b"] > MAX_W + 1e-9:
        return False
    if c in ("SPREAD_NO", "SPREAD_YES", "OTHER"):
        return False
    if c in ("STD_YES", "PROT_YES") and mid(leg) < 0.96:
        return False                 # YES floors need a Kalshi mid of 0.96+
    return mid(leg) >= 0.95


def dabble16(pool):
    cand = sorted((l for l in pool if dabble_eligible(l)),
                  key=lambda l: (-dabble_p(l), l["key"]))
    out, units, per_game = [], set(), defaultdict(int)
    for l in cand:
        if l["u"] in units or per_game[l["g"]] >= 2:
            continue
        out.append(l); units.add(l["u"]); per_game[l["g"]] += 1
        if len(out) == 16:
            break
    if len(out) != 16:
        return None                  # exactly 16 or nothing
    ps = [dabble_p(l) for l in out]
    return {"legs": out, "p_all": math.prod(ps), "exp_miss": sum(1 - p for p in ps)}
