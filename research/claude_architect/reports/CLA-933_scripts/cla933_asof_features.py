"""CLA-933 prototype: as-of MLB venue-season drift and series carry features.

NOT EXECUTED. Written in a runner where Python is not available; the numbers in
the CLA-933 report came from the jq programs in README.md, not from this file.
Shadow use only: nothing here may feed a live ticket, stake or veto.

Definitions (report section 3):
  res = final_total - close_total
  sn  = this season's earlier-date home games for the home club
  sv  = sum(res - league_centre) over those games / (sn + 20)
  pn  = games at the same venue on the previous 4 calendar days
  cs  = sum(res) over those games / (pn + 2)
Only earlier calendar dates feed a game's features (doubleheader-safe).
"""
from collections import defaultdict
import math

SHRINK_DRIFT, MIN_HOME, HOT, COLD = 20, 10, 0.5, -0.5
SHRINK_SERIES, SERIES_DAYS = 2, 4
LEAGUE_MIN_GAMES, LEAGUE_DEFAULT = 50, 0.4
GAMMA_CEIL = 0.27  # shadow tilt on the ceiling bust logit per unit sv


def asof_features(games):
    """games: iterable of dicts with keys season, date (datetime.date),
    start_utc, game_pk, venue, home, close_total, final_total (None if unplayed).
    Returns one feature dict per game."""
    games = sorted(games, key=lambda g: (g["date"], g["start_utc"]))
    by_date = defaultdict(list)
    for g in games:
        by_date[g["date"]].append(g)

    out, season = [], None
    lg_sum, lg_n = 0.0, 0
    home_sum, home_n = defaultdict(float), defaultdict(int)
    venue_hist = defaultdict(list)  # venue -> [(date, res)]

    for day in sorted(by_date):
        todays = by_date[day]
        if todays[0]["season"] != season:  # reset each season
            season, lg_sum, lg_n = todays[0]["season"], 0.0, 0
            home_sum.clear()
            home_n.clear()
        centre = lg_sum / lg_n if lg_n >= LEAGUE_MIN_GAMES else LEAGUE_DEFAULT

        for g in todays:
            n = home_n[g["home"]]
            sv = (home_sum[g["home"]] - n * centre) / (n + SHRINK_DRIFT)
            prev = [r for d, r in venue_hist[g["venue"]]
                    if 1 <= (day - d).days <= SERIES_DAYS]
            cs = sum(prev) / (len(prev) + SHRINK_SERIES)
            if n < MIN_HOME:
                cls = "early"
            elif sv >= HOT:
                cls = "hot"
            elif sv <= COLD:
                cls = "cold"
            else:
                cls = "mid"
            out.append({
                "game_pk": g["game_pk"], "sn": n, "sv": round(sv, 4),
                "drift_class": cls, "pn": len(prev), "cs": round(cs, 4),
            })

        for g in todays:  # update state only after the whole day is emitted
            if g.get("final_total") is None:
                continue
            res = g["final_total"] - g["close_total"]
            lg_sum += res
            lg_n += 1
            home_sum[g["home"]] += res
            home_n[g["home"]] += 1
            venue_hist[g["venue"]].append((day, res))
    return out


def shadow_ceiling_p(p_base_bust, sv, eligible):
    """Shadow bust probability for a NO Over ceiling leg. Never used for sizing."""
    if not eligible or not 0.0 < p_base_bust < 1.0:
        return p_base_bust
    logit = math.log(p_base_bust / (1.0 - p_base_bust)) + GAMMA_CEIL * sv
    return 1.0 / (1.0 + math.exp(-logit))


def rung_variance(p_desc):
    """Variance of the number of busted nested rungs under the baseline.
    p_desc: rung bust probabilities sorted from most to least likely.
    Var(N) = sum((2j-1) * p_j) - (sum p)^2. Used for the model-variance z."""
    s = sum(p_desc)
    return sum((2 * j + 1) * p for j, p in enumerate(p_desc)) - s * s
