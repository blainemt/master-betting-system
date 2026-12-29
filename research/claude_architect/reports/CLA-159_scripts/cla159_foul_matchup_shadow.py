"""CLA-159 shadow prototype: NCAAB foul-drawing vs opponent foul-rate matchup.

NEVER EXECUTED (Python was refused in the research runner). Pure standard library.
Reads nothing and writes nothing by itself: feed `walk()` a date-sorted list of game dicts.

The report's numbers use CLA-069's play-by-play possession counts. This file uses the
box-score possession formula, so check that its `gfoul` matches tg159.jsonl at r >= 0.98
before logging anything.

Stake impact: $0.00. Shadow only. Never a veto, never a stake change.
"""

K_FTR, K_PFR, MIN_GAMES = 120.0, 150.0, 3
FEATURE_VERSION = "cla159_v1"


def shrunk(num, den, k, prior):
    return (num + k * prior) / (den + k)


def poss(b):
    """Box-score possessions with the college free-throw weight."""
    return b["fga"] - b["orb"] + b["tov"] + 0.475 * b["fta"]


def walk(games):
    """games: dicts sorted by Eastern date with keys id, day, home, away and, once final,
    box = {team_id: {fga, fta, orb, tov, pf}}.
    Yields one feature row per game built from earlier dates only."""
    team = {}
    lg = {"fta": 0.0, "fga": 0.0, "pf": 0.0, "poss": 0.0}
    by_day = {}
    for g in games:
        by_day.setdefault(g["day"], []).append(g)
    for day in sorted(by_day):
        l_ftr = lg["fta"] / lg["fga"] if lg["fga"] else 0.35
        l_pfr = lg["pf"] / lg["poss"] if lg["poss"] else 0.25
        for g in by_day[day]:  # read state first
            h, a = team.get(g["home"]), team.get(g["away"])
            row = {
                "feature_version": FEATURE_VERSION,
                "sport": "ncaab",
                "espn_event_id": g["id"],
                "slate_date": day,
                "home_id": g["home"],
                "away_id": g["away"],
                "league_ftr": l_ftr,
                "league_pfr": l_pfr,
                "n_prior_home": h["g"] if h else 0,
                "n_prior_away": a["g"] if a else 0,
                "gfoul": None,
                "gft": None,
            }
            if h and a and h["g"] >= MIN_GAMES and a["g"] >= MIN_GAMES:
                f = {}
                for tag, s in (("home", h), ("away", a)):
                    f[tag] = {
                        "ftr_o": shrunk(s["fta"], s["fga"], K_FTR, l_ftr),
                        "ftr_d": shrunk(s["ofta"], s["ofga"], K_FTR, l_ftr),
                        "pfr": shrunk(s["pf"], s["oposs"], K_PFR, l_pfr),
                        "dfr": shrunk(s["opf"], s["poss"], K_PFR, l_pfr),
                    }
                fa_h = f["home"]["ftr_o"] + f["away"]["ftr_d"] - l_ftr
                fa_a = f["away"]["ftr_o"] + f["home"]["ftr_d"] - l_ftr
                fo_h = f["home"]["dfr"] + f["away"]["pfr"] - l_pfr
                fo_a = f["away"]["dfr"] + f["home"]["pfr"] - l_pfr
                row.update(
                    home=f["home"],
                    away=f["away"],
                    ft_add_home=fa_h,
                    ft_add_away=fa_a,
                    foul_add_home=fo_h,
                    foul_add_away=fo_a,
                    gfoul=fo_h + fo_a,
                    gft=fa_h + fa_a,
                )
            yield row
        for g in by_day[day]:  # then update with the day's finals
            if "box" not in g:
                continue
            for me, opp in ((g["home"], g["away"]), (g["away"], g["home"])):
                b, o = g["box"][me], g["box"][opp]
                s = team.setdefault(
                    me,
                    dict(g=0, fta=0.0, fga=0.0, pf=0.0, poss=0.0,
                         ofta=0.0, ofga=0.0, opf=0.0, oposs=0.0),
                )
                s["g"] += 1
                s["fta"] += b["fta"]
                s["fga"] += b["fga"]
                s["pf"] += b["pf"]
                s["poss"] += poss(b)
                s["ofta"] += o["fta"]
                s["ofga"] += o["fga"]
                s["opf"] += o["pf"]
                s["oposs"] += poss(o)
                lg["fta"] += b["fta"]
                lg["fga"] += b["fga"]
                lg["pf"] += b["pf"]
                lg["poss"] += poss(b)


def tercile(x, earlier_values):
    """0, 1 or 2 from cuts on earlier logged games; None until 150 values exist."""
    v = sorted(earlier_values)
    if x is None or len(v) < 150:
        return None
    lo, hi = v[len(v) // 3], v[2 * len(v) // 3]
    return 0 if x <= lo else (1 if x <= hi else 2)


def foul_edge(row, close_spread_home):
    """dft for the favourite: ft_add(favourite) - ft_add(underdog). None without features."""
    if row.get("gft") is None or close_spread_home is None:
        return None
    d = row["ft_add_home"] - row["ft_add_away"]
    return d if close_spread_home < 0 else -d
