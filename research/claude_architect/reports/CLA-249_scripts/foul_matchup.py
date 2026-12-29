#!/usr/bin/env python3
"""CLA-249 prototype: NCAAB-01 "foul drawing vs opponent foul rate" shadow feed.

Research prototype. Reads ESPN summary JSON files (data/cbb/summaries/*.json) or the
stage-1 JSONL this module writes. Never opens a database, never calls a network or
trading API, never writes outside the path given with --out.

Stages
  extract     ESPN summaries -> one JSON line per game (team box, player box, DraftKings line)
  walk        games -> as-of feature row per game (strictly earlier Eastern dates only)
  state       games + cutoff date -> team state table usable for any upcoming pairing
  feed        games + slate date -> shadow rows (schema cla249.ncaab01.v1)
  postmortem  shadow rows + final games -> graded rows (schema cla249.ncaab01.pm.v1)

Stake impact of every row is $0.00: the feed is a shadow log, not a probability input.
"""
import argparse
import datetime as dt
import glob
import json
import math
import os
import re
import sys

try:
    from zoneinfo import ZoneInfo
    ET = ZoneInfo("America/New_York")
except Exception:  # pragma: no cover
    ET = dt.timezone(dt.timedelta(hours=-5))

SCHEMA = "cla249.ncaab01.v1"
PM_SCHEMA = "cla249.ncaab01.pm.v1"
FEATURE_VERSION = "cla249_v1"

K_FTR = 120.0          # pseudo field-goal attempts for free-throw-rate shrinkage (CLA-069 def sh)
K_PFR = 150.0          # pseudo possessions for foul-rate shrinkage
MIN_GAMES = 3          # features are null below this many earlier games
FT_POSS_W = 0.475      # college free-throw weight in the box possession formula
PRIOR_FTR = 0.35       # league prior before any game is seen
PRIOR_PFR = 0.25
MIN_CUT_N = 150        # earlier games needed before tercile cuts exist
PL_MIN_G = 6           # player rows: earlier games
PL_MIN_MM = 22.0       # player rows: mean minutes
HI_FTA36 = 5.0         # foul-drawer classes (CLA-159 section 2)
LO_FTA36 = 2.5
MIN_CAL_N = 300        # (ft_add, realised FTA/FGA) pairs needed before the walk-forward line replaces the prior slope
PRIOR_SLOPE = 0.6      # prior pass-through of ft_add to realised FTA/FGA (this season's pooled slope is about 0.6; in-sample)
PL_K_MIN = 120.0       # pseudo-minutes for the player free-throw-rate shrinkage
PL_OPP_PASS = 0.5      # share of the opponent index passed through to a player's expected attempts
FTR_RESID_SD = 0.150   # SD of realised FTA/FGA around ft_add (CLA-159 section 3: 0.159 * sqrt(1 - 0.33^2))
SURPRISE_Z = 1.5       # post-mortem tag threshold
D1_PARENT_GROUP = "50"


# ----------------------------------------------------------------------------- helpers
def shrunk(num, den, k, prior):
    """(num + k * prior) / (den + k)."""
    return (num + k * prior) / (den + k)


def possessions(box):
    """Box-score possessions: FGA - ORB + TOV + 0.475 * FTA."""
    return box["fga"] - box["orb"] + box["tov"] + FT_POSS_W * box["fta"]


def name_key(name):
    """Letters-only lower-case join key (Dabble / Kalshi player joins)."""
    return re.sub(r"[^a-z]", "", (name or "").lower())


def _pair(v):
    try:
        a, b = str(v).split("-")
        return int(a), int(b)
    except Exception:
        return None, None


def _int(v):
    try:
        return int(float(v))
    except Exception:
        return None


def _et_day(iso_utc):
    s = iso_utc.replace("Z", "+00:00")
    if re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}\+", s):
        s = s[:16] + ":00" + s[16:]
    t = dt.datetime.fromisoformat(s)
    return t.astimezone(ET).date().isoformat(), t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ----------------------------------------------------------------------------- stage 1
def parse_summary(d):
    """ESPN summary dict -> game dict, or None when the header is unusable."""
    h = d.get("header") or {}
    comps = h.get("competitions") or []
    if not comps or not comps[0].get("date"):
        return None
    c = comps[0]
    try:
        day, tip = _et_day(c["date"])
    except Exception:
        return None
    status = ((c.get("status") or {}).get("type") or {}).get("name")
    g = {"id": str(h.get("id")), "day": day, "tip_utc": tip, "neutral": bool(c.get("neutralSite")),
         "status": status, "final": status == "STATUS_FINAL",
         "ot": ((c.get("status") or {}).get("period") or 0) > 2}
    for comp in c.get("competitors") or []:
        side = "home" if comp.get("homeAway") == "home" else "away"
        team = comp.get("team") or {}
        parent = ((team.get("groups") or {}).get("parent") or {}).get("id")
        g[side] = {"id": str(comp.get("id")), "abbr": team.get("abbreviation"),
                   "name": team.get("displayName") or team.get("location"),
                   "d1": parent == D1_PARENT_GROUP, "score": _int(comp.get("score"))}
    if "home" not in g or "away" not in g:
        return None
    g["d1"] = g["home"]["d1"] and g["away"]["d1"]
    g["close_total"] = g["close_spread_home"] = None
    for pc in d.get("pickcenter") or []:
        if pc.get("overUnder") is not None and pc.get("spread") is not None:
            g["close_total"], g["close_spread_home"] = float(pc["overUnder"]), float(pc["spread"])
            g["line_provider"] = (pc.get("provider") or {}).get("name")
            break
    bs = d.get("boxscore") or {}
    box = {}
    for bt in bs.get("teams") or []:
        st = {s.get("name"): s.get("displayValue") for s in bt.get("statistics") or []}
        fgm, fga = _pair(st.get("fieldGoalsMade-fieldGoalsAttempted"))
        ftm, fta = _pair(st.get("freeThrowsMade-freeThrowsAttempted"))
        tov = _int(st.get("totalTurnovers"))
        if tov is None:
            tov = _int(st.get("turnovers"))
        b = {"fga": fga, "fgm": fgm, "fta": fta, "ftm": ftm, "orb": _int(st.get("offensiveRebounds")),
             "tov": tov, "pf": _int(st.get("fouls"))}
        if all(v is not None for v in b.values()) and b["fga"] > 0:
            box[str((bt.get("team") or {}).get("id"))] = b
    g["box"] = box
    players = {}
    for bp in bs.get("players") or []:
        tid = str((bp.get("team") or {}).get("id"))
        stats = (bp.get("statistics") or [{}])[0]
        keys = stats.get("keys") or []
        ix = {k: i for i, k in enumerate(keys)}
        rows = []
        for a in stats.get("athletes") or []:
            v = a.get("stats") or []
            if a.get("didNotPlay") or not v or "minutes" not in ix:
                continue
            mins = _int(v[ix["minutes"]]) or 0
            if mins <= 0:
                continue
            ftm, fta = _pair(v[ix["freeThrowsMade-freeThrowsAttempted"]]) if "freeThrowsMade-freeThrowsAttempted" in ix else (0, 0)
            rows.append({"aid": str((a.get("athlete") or {}).get("id")),
                         "name": (a.get("athlete") or {}).get("displayName"),
                         "st": 1 if a.get("starter") else 0, "min": mins,
                         "pts": _int(v[ix["points"]]) or 0 if "points" in ix else 0,
                         "fta": fta or 0, "ftm": ftm or 0,
                         "pf": (_int(v[ix["fouls"]]) or 0) if "fouls" in ix else 0})
        players[tid] = rows
    g["players"] = players
    return g


def extract(summaries_dir):
    games = []
    for path in sorted(glob.glob(os.path.join(summaries_dir, "*.json"))):
        if path.endswith(".receipt.json"):
            continue
        try:
            with open(path, "r", encoding="utf-8") as fh:
                g = parse_summary(json.load(fh))
        except Exception:
            g = None
        if g:
            games.append(g)
    games.sort(key=lambda x: (x["day"], x["id"]))
    return games


# ----------------------------------------------------------------------------- stage 2
class State:
    """Season-to-date sums. Only update() changes it; features read it."""

    def __init__(self):
        self.teams, self.players = {}, {}
        self.league = {"fta": 0.0, "fga": 0.0, "pf": 0.0, "poss": 0.0, "games": 0}
        self.max_day = None
        self.gfoul_hist = []  # gfoul of earlier D1-vs-D1 games that had features
        # realised FTR on ft_add over earlier dates; sf / sr = realised FTA over raw expected FTA (level fix)
        self.cal = {"n": 0, "sx": 0.0, "sy": 0.0, "sxx": 0.0, "sxy": 0.0, "sf": 0.0, "sr": 0.0}

    def absorb(self, g, m):
        """Add one scored game to the state: box sums, tercile history, calibration pairs."""
        if not self.update(g):
            return
        if m.get("gfoul") is None:
            return
        if g.get("d1"):
            self.gfoul_hist.append(m["gfoul"])
        for side in ("home", "away"):
            b = g["box"][g[side]["id"]]
            x, y = m["ft_add_" + side], b["fta"] / b["fga"]
            c = self.cal
            c["n"] += 1; c["sx"] += x; c["sy"] += y; c["sxx"] += x * x; c["sxy"] += x * y
            c["sf"] += b["fta"]; c["sr"] += m["exp_ftr_" + side] * m[side]["fga_pg"]

    def fta_level(self):
        """Realised FTA over raw expected FTA on earlier dates (FTA/FGA and FGA are negatively related)."""
        c = self.cal
        return c["sf"] / c["sr"] if c["n"] >= MIN_CAL_N and c.get("sr", 0) > 0 else 1.0

    def cal_coef(self):
        """Intercept and slope of realised FTA/FGA on ft_add over earlier dates, or None."""
        c = self.cal
        if c["n"] < MIN_CAL_N:
            return None
        vx = c["sxx"] - c["sx"] ** 2 / c["n"]
        if vx <= 0:
            return None
        b = (c["sxy"] - c["sx"] * c["sy"] / c["n"]) / vx
        return (c["sy"] - b * c["sx"]) / c["n"], b

    def exp_ftr(self, ft_add, L):
        co = self.cal_coef()
        return (co[0] + co[1] * ft_add) if co else (L["ftr"] + PRIOR_SLOPE * (ft_add - L["ftr"]))

    def usable(self, g):
        b = g.get("box") or {}
        return bool(g.get("final")) and g["home"]["id"] in b and g["away"]["id"] in b

    def update(self, g):
        if not self.usable(g):
            return False
        for me, opp in ((g["home"]["id"], g["away"]["id"]), (g["away"]["id"], g["home"]["id"])):
            b, o = g["box"][me], g["box"][opp]
            s = self.teams.setdefault(me, {"g": 0, "fta": 0.0, "fga": 0.0, "ftm": 0.0, "pf": 0.0, "poss": 0.0,
                                           "ofta": 0.0, "ofga": 0.0, "opf": 0.0, "oposs": 0.0, "last_day": None})
            s["g"] += 1
            s["fta"] += b["fta"]; s["fga"] += b["fga"]; s["ftm"] += b["ftm"]; s["pf"] += b["pf"]
            s["poss"] += possessions(b)
            s["ofta"] += o["fta"]; s["ofga"] += o["fga"]; s["opf"] += o["pf"]; s["oposs"] += possessions(o)
            s["last_day"] = g["day"]
            lg = self.league
            lg["fta"] += b["fta"]; lg["fga"] += b["fga"]; lg["pf"] += b["pf"]; lg["poss"] += possessions(b)
            for p in (g.get("players") or {}).get(me, []):
                q = self.players.setdefault(p["aid"], {"g": 0, "min": 0.0, "pts": 0.0, "pts2": 0.0, "fta": 0.0,
                                                       "ftm": 0.0, "pf": 0.0, "w": [], "name": p.get("name"),
                                                       "team": me, "st": 0})
                q["g"] += 1; q["min"] += p["min"]; q["pts"] += p["pts"]; q["pts2"] += p["pts"] ** 2
                q["fta"] += p["fta"]; q["ftm"] += p["ftm"]; q["pf"] += p["pf"]; q["st"] += p["st"]
                q["w"] = (q["w"] + [p["pts"]])[-10:]
                q["team"], q["name"], q["last_day"] = me, p.get("name") or q["name"], g["day"]
        self.league["games"] += 1
        if self.max_day is None or g["day"] > self.max_day:
            self.max_day = g["day"]
        return True

    def league_rates(self):
        lg = self.league
        return {"ftr": lg["fta"] / lg["fga"] if lg["fga"] > 0 else PRIOR_FTR,
                "pfr": lg["pf"] / lg["poss"] if lg["poss"] > 0 else PRIOR_PFR}

    def team_feats(self, tid, L=None):
        s = self.teams.get(tid)
        if s is None or s["g"] < MIN_GAMES:
            return None
        L = L or self.league_rates()
        return {"g": s["g"], "last_day": s["last_day"],
                "ftr_o": shrunk(s["fta"], s["fga"], K_FTR, L["ftr"]),
                "ftr_d": shrunk(s["ofta"], s["ofga"], K_FTR, L["ftr"]),
                "pfr": shrunk(s["pf"], s["oposs"], K_PFR, L["pfr"]),
                "dfr": shrunk(s["opf"], s["poss"], K_PFR, L["pfr"]),
                "ft_pct": (s["ftm"] / s["fta"]) if s["fta"] > 0 else None,
                "fga_pg": s["fga"] / s["g"], "poss_pg": s["poss"] / s["g"]}

    def cuts(self):
        v = sorted(self.gfoul_hist)
        if len(v) < MIN_CUT_N:
            return None
        return [v[len(v) // 3], v[2 * len(v) // 3]]

    def player_rows(self, tid, opp_feats, L):
        out = []
        for aid, q in self.players.items():
            if q["team"] != tid or q["g"] < PL_MIN_G or q["min"] <= 0:
                continue
            mm = q["min"] / q["g"]
            if mm < PL_MIN_MM:
                continue
            mp = q["pts"] / q["g"]
            fta36 = 36.0 * q["fta"] / q["min"]
            var = (q["pts2"] - q["pts"] ** 2 / q["g"]) / (q["g"] - 1)
            opp_idx = (opp_feats["ftr_d"] / L["ftr"]) if opp_feats else None
            lg_pm = self.league["fta"] / (400.0 * self.league["games"]) if self.league["games"] else 0.0
            rate_pm = (q["fta"] + PL_K_MIN * lg_pm) / (q["min"] + PL_K_MIN)
            out.append({"athlete_id": aid, "player": q["name"], "player_key": name_key(q["name"]),
                        "g": q["g"], "last_day": q.get("last_day"), "mean_min": mm, "mean_pts": mp,
                        "sd_pts": math.sqrt(var) if var > 0 else 0.0,
                        "fta36": fta36, "pf36": 36.0 * q["pf"] / q["min"],
                        "ft_share_pts": (q["ftm"] / q["pts"]) if q["pts"] > 0 else None,
                        "drawer_class": drawer_class(fta36),
                        "opp_ftr_d_index": opp_idx,
                        "pm": fta36 * opp_idx if opp_idx is not None else None,
                        "exp_fta": (rate_pm * mm * (1.0 + PL_OPP_PASS * (opp_idx - 1.0))) if opp_idx is not None else None,
                        "last10_pts": list(q["w"])})
        out.sort(key=lambda r: -r["mean_min"])
        return out


def drawer_class(fta36):
    if fta36 is None:
        return None
    return "HI" if fta36 >= HI_FTA36 else ("LO" if fta36 < LO_FTA36 else "MID")


def tercile(x, cuts):
    if x is None or cuts is None:
        return None
    return 0 if x <= cuts[0] else (1 if x <= cuts[1] else 2)


def matchup(state, home_id, away_id):
    """As-of matchup block for one pairing. Null features when either team is short of games."""
    L = state.league_rates()
    h, a = state.team_feats(home_id, L), state.team_feats(away_id, L)
    cuts = state.cuts()
    m = {"league_ftr": L["ftr"], "league_pfr": L["pfr"], "asof_max_game_date": state.max_day,
         "n_prior_home": state.teams.get(home_id, {}).get("g", 0),
         "n_prior_away": state.teams.get(away_id, {}).get("g", 0),
         "home": h, "away": a, "gfoul_cuts": cuts, "n_cut_games": len(state.gfoul_hist)}
    keys = ("ft_add_home", "ft_add_away", "ft_mult_home", "ft_mult_away", "foul_add_home", "foul_add_away",
            "gfoul", "gft", "dft_home", "exp_ftr_home", "exp_ftr_away", "exp_fta_home", "exp_fta_away", "gfoul_tercile")
    m["exp_ftr_source"] = "walk_forward_fit" if state.cal_coef() else "prior_slope"
    if h is None or a is None:
        m.update({k: None for k in keys})
        return m
    m["ft_add_home"] = h["ftr_o"] + a["ftr_d"] - L["ftr"]
    m["ft_add_away"] = a["ftr_o"] + h["ftr_d"] - L["ftr"]
    m["ft_mult_home"] = h["ftr_o"] * a["ftr_d"] / L["ftr"]
    m["ft_mult_away"] = a["ftr_o"] * h["ftr_d"] / L["ftr"]
    m["foul_add_home"] = h["dfr"] + a["pfr"] - L["pfr"]
    m["foul_add_away"] = a["dfr"] + h["pfr"] - L["pfr"]
    m["gfoul"] = m["foul_add_home"] + m["foul_add_away"]
    m["gft"] = m["ft_add_home"] + m["ft_add_away"]
    m["dft_home"] = m["ft_add_home"] - m["ft_add_away"]
    m["exp_ftr_home"] = state.exp_ftr(m["ft_add_home"], L)
    m["exp_ftr_away"] = state.exp_ftr(m["ft_add_away"], L)
    m["exp_fta_level"] = state.fta_level()
    m["exp_fta_home"] = m["exp_ftr_home"] * h["fga_pg"] * m["exp_fta_level"]
    m["exp_fta_away"] = m["exp_ftr_away"] * a["fga_pg"] * m["exp_fta_level"]
    m["gfoul_tercile"] = tercile(m["gfoul"], cuts)
    return m


def _actual(g):
    b = g.get("box") or {}
    hid, aid = g["home"]["id"], g["away"]["id"]
    if not g.get("final") or hid not in b or aid not in b:
        return None
    return {"home": dict(b[hid], pts=g["home"]["score"], poss=possessions(b[hid])),
            "away": dict(b[aid], pts=g["away"]["score"], poss=possessions(b[aid]))}


def walk(games, with_players=False):
    """Yield (game, matchup block, actual, player rows) per game, using earlier dates only.

    All games of a date are scored from the state before that date, then the date's
    final games are added to the state. A game never sees itself or a same-date game."""
    state = State()
    by_day = {}
    for g in games:
        by_day.setdefault(g["day"], []).append(g)
    for day in sorted(by_day):
        scored = []
        for g in by_day[day]:
            m = matchup(state, g["home"]["id"], g["away"]["id"])
            pl = None
            if with_players and m["home"] and m["away"]:
                L = {"ftr": m["league_ftr"], "pfr": m["league_pfr"]}
                pl = {"home": state.player_rows(g["home"]["id"], m["away"], L),
                      "away": state.player_rows(g["away"]["id"], m["home"], L)}
            scored.append((g, m, _actual(g), pl))
        for item in scored:
            yield item
        for g, m, _, _ in scored:
            state.absorb(g, m)


def state_asof(games, cutoff_day):
    """State built from games on Eastern dates strictly before cutoff_day (gfoul history included)."""
    state = State()
    for g, m, _, _ in _walk_until(games, cutoff_day, state):
        pass
    return state


def _walk_until(games, cutoff_day, state):
    by_day = {}
    for g in games:
        if g["day"] < cutoff_day:
            by_day.setdefault(g["day"], []).append(g)
    for day in sorted(by_day):
        scored = [(g, matchup(state, g["home"]["id"], g["away"]["id"]), None, None) for g in by_day[day]]
        for item in scored:
            yield item
        for g, m, _, _ in scored:
            state.absorb(g, m)


# ----------------------------------------------------------------------------- stage 3
def _audit(m, slate_date, generated_at_utc, tip_utc):
    flags = []
    if m["home"] is None or m["away"] is None:
        flags.append("FEATURES_NULL_UNDER_%d_GAMES" % MIN_GAMES)
    if m["gfoul_cuts"] is None:
        flags.append("NO_TERCILE_CUTS_UNDER_%d_GAMES" % MIN_CUT_N)
    asof_ok = m["asof_max_game_date"] is None or m["asof_max_game_date"] < slate_date
    if not asof_ok:
        flags.append("ASOF_NOT_BEFORE_SLATE")
    stale = None
    if m["asof_max_game_date"]:
        stale = (dt.date.fromisoformat(slate_date) - dt.date.fromisoformat(m["asof_max_game_date"])).days
        if stale > 14:
            flags.append("STATE_STALE_OVER_14_DAYS")
    pre_tip = None
    if tip_utc and generated_at_utc:
        pre_tip = generated_at_utc < tip_utc
        if not pre_tip:
            flags.append("GENERATED_AFTER_TIP")
    return {"asof_ok": asof_ok, "state_age_days": stale, "generated_before_tip": pre_tip, "flags": flags}


def shadow_rows(state, slate_games, slate_date, generated_at_utc, with_players=True):
    """Shadow rows for one slate. state must hold only games before slate_date."""
    rows = []
    for g in slate_games:
        m = matchup(state, g["home"]["id"], g["away"]["id"])
        audit = _audit(m, slate_date, generated_at_utc, g.get("tip_utc"))
        fav = None
        if g.get("close_spread_home") is not None and g["close_spread_home"] != 0:
            fav = "home" if g["close_spread_home"] < 0 else "away"
        dft_fav = None
        if m["dft_home"] is not None and fav:
            dft_fav = m["dft_home"] if fav == "home" else -m["dft_home"]
        edge_side = None
        if m["dft_home"] is not None and m["dft_home"] != 0:
            edge_side = "home" if m["dft_home"] > 0 else "away"
        base = {"schema": SCHEMA, "feature_version": FEATURE_VERSION, "sport": "ncaab",
                "generated_at_utc": generated_at_utc, "slate_date": slate_date,
                "espn_event_id": g["id"], "tip_utc": g.get("tip_utc"),
                "shadow_only": True, "stake_impact_usd": 0.0, "p_adjust": 0.0, "action": "none"}
        game_row = dict(base, row_type="game",
                        home_id=g["home"]["id"], away_id=g["away"]["id"],
                        home_abbr=g["home"].get("abbr"), away_abbr=g["away"].get("abbr"),
                        home_name=g["home"].get("name"), away_name=g["away"].get("name"),
                        d1=bool(g.get("d1")), neutral=bool(g.get("neutral")),
                        close_total=g.get("close_total"), close_spread_home=g.get("close_spread_home"),
                        dft_fav=dft_fav,
                        consumer={
                            "parlay_builder": {"h1_no_over_tiebreak": (m["gfoul_tercile"] == 2) if m["gfoul_tercile"] is not None else None,
                                               "h2_foul_edge_side": edge_side,
                                               "use": "log_only"},
                            "dabble_16": {"use": "log_only", "leg_count_required": 16},
                            "prebet_audit": {"veto": False, "use": "log_only"}},
                        audit=audit, graded=None)
        game_row.update(m)
        rows.append(game_row)
        if with_players and m["home"] and m["away"]:
            L = {"ftr": m["league_ftr"], "pfr": m["league_pfr"]}
            for side, opp in (("home", "away"), ("away", "home")):
                for p in state.player_rows(g[side]["id"], m[opp], L):
                    rows.append(dict(base, row_type="player", side=side, team_id=g[side]["id"],
                                     team_abbr=g[side].get("abbr"), opp_id=g[opp]["id"],
                                     opp_abbr=g[opp].get("abbr"),
                                     opp_pfr=m[opp]["pfr"], opp_ftr_d=m[opp]["ftr_d"],
                                     team_ft_add=m["ft_add_" + side], prot_required_on_yes=True,
                                     audit={"asof_ok": audit["asof_ok"], "flags": audit["flags"]}, **p))
    return rows


REQUIRED_GAME_KEYS = ("schema", "feature_version", "sport", "row_type", "generated_at_utc", "slate_date",
                      "espn_event_id", "home_id", "away_id", "asof_max_game_date", "n_prior_home", "n_prior_away",
                      "league_ftr", "league_pfr", "home", "away", "ft_add_home", "ft_add_away", "ft_mult_home",
                      "ft_mult_away", "foul_add_home", "foul_add_away", "gfoul", "gft", "dft_home", "dft_fav",
                      "exp_ftr_home", "exp_ftr_away", "exp_fta_home", "exp_fta_away", "exp_ftr_source", "gfoul_tercile", "gfoul_cuts", "close_total", "close_spread_home", "consumer", "audit",
                      "shadow_only", "stake_impact_usd", "p_adjust", "action")
REQUIRED_PLAYER_KEYS = ("schema", "row_type", "espn_event_id", "slate_date", "team_id", "opp_id", "athlete_id",
                        "player", "player_key", "g", "mean_min", "mean_pts", "fta36", "pf36", "drawer_class",
                        "opp_ftr_d_index", "pm", "exp_fta", "prot_required_on_yes", "stake_impact_usd", "p_adjust")


def validate_row(row):
    """Return a list of schema problems (empty when the row is valid)."""
    req = REQUIRED_GAME_KEYS if row.get("row_type") == "game" else REQUIRED_PLAYER_KEYS
    bad = ["missing:" + k for k in req if k not in row]
    if row.get("schema") != SCHEMA:
        bad.append("schema")
    if row.get("stake_impact_usd") != 0.0 or row.get("p_adjust") != 0.0:
        bad.append("non_zero_impact")
    if row.get("sport") != "ncaab":
        bad.append("sport")
    return bad


# ----------------------------------------------------------------------------- stage 4
def postmortem(game_row, g):
    """Grade one shadow game row against the final game. Exact split of the total miss."""
    act = _actual(g)
    if act is None or game_row.get("ft_add_home") is None:
        return dict(schema=PM_SCHEMA, espn_event_id=game_row["espn_event_id"], slate_date=game_row["slate_date"],
                    graded=False, reason="no_final_box" if act is None else "features_null")
    out = {"schema": PM_SCHEMA, "espn_event_id": game_row["espn_event_id"], "slate_date": game_row["slate_date"],
           "graded": True, "gfoul": game_row["gfoul"], "gfoul_tercile": game_row["gfoul_tercile"]}
    exp_ftm_tot, ftm_tot = 0.0, 0.0
    for side in ("home", "away"):
        a = act[side]
        real_ftr = a["fta"] / a["fga"]
        z = (real_ftr - game_row["exp_ftr_" + side]) / FTR_RESID_SD
        ftp = (game_row[side] or {}).get("ft_pct") or 0.71
        exp_ftm = game_row["exp_fta_" + side] * ftp
        exp_ftm_tot += exp_ftm
        ftm_tot += a["ftm"]
        out[side] = {"fta": a["fta"], "fga": a["fga"], "ftm": a["ftm"], "pf": a["pf"], "pts": a["pts"],
                     "real_ftr": real_ftr, "exp_ftr": game_row["exp_ftr_" + side], "ft_add": game_row["ft_add_" + side], "ftr_surprise_z": z,
                     "exp_fta": game_row["exp_fta_" + side], "fta_surprise": a["fta"] - game_row["exp_fta_" + side],
                     "exp_ftm": exp_ftm, "ft_pts_surprise": a["ftm"] - exp_ftm,
                     "tag": "WHISTLE_HIGH" if z >= SURPRISE_Z else ("WHISTLE_LOW" if z <= -SURPRISE_Z else "WHISTLE_NORMAL")}
    total = act["home"]["pts"] + act["away"]["pts"]
    out["total"] = total
    out["ft_pts_surprise_total"] = ftm_tot - exp_ftm_tot
    if game_row.get("close_total") is not None:
        miss = total - game_row["close_total"]
        out["total_minus_close"] = miss
        out["field_pts_part"] = miss - out["ft_pts_surprise_total"]  # exact: miss = ft part + field part
        out["miss_driver"] = (None if abs(miss) < 10 else
                              ("free_throws" if abs(out["ft_pts_surprise_total"]) >= 0.5 * abs(miss)
                               and out["ft_pts_surprise_total"] * miss > 0 else "field_scoring_or_pace"))
    if game_row.get("close_spread_home") is not None:
        out["home_margin_minus_spread"] = (act["home"]["pts"] - act["away"]["pts"]) + game_row["close_spread_home"]
        if game_row.get("dft_home"):
            sign = 1 if game_row["dft_home"] > 0 else -1
            out["foul_edge_side_covered"] = out["home_margin_minus_spread"] * sign > 0
    return out


# ----------------------------------------------------------------------------- io / cli
def read_jsonl(path):
    with open(path, "r", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, separators=(",", ":"), sort_keys=True) + "\n")


def flat_feature_row(g, m, act):
    r = {"id": g["id"], "day": g["day"], "d1": g.get("d1"), "neutral": g.get("neutral"), "ot": g.get("ot"),
         "home_id": g["home"]["id"], "away_id": g["away"]["id"],
         "close_total": g.get("close_total"), "close_spread_home": g.get("close_spread_home")}
    r.update({k: v for k, v in m.items() if k not in ("home", "away")})
    r["home"], r["away"] = m["home"], m["away"]
    r["act"] = act
    return r


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("extract"); p.add_argument("--summaries", required=True); p.add_argument("--out", required=True)
    p = sub.add_parser("walk"); p.add_argument("--games", required=True); p.add_argument("--out", required=True)
    p = sub.add_parser("state"); p.add_argument("--games", required=True); p.add_argument("--cutoff", required=True); p.add_argument("--out", required=True)
    p = sub.add_parser("feed"); p.add_argument("--games", required=True); p.add_argument("--slate-date", required=True)
    p.add_argument("--slate", default=None, help="JSONL of upcoming games: id, tip_utc, home{id,abbr,name}, away{...}, optional d1, close_total, close_spread_home")
    p.add_argument("--generated-at-utc", default=None); p.add_argument("--out", required=True)
    p = sub.add_parser("postmortem"); p.add_argument("--feed", required=True); p.add_argument("--games", required=True); p.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "extract":
        games = extract(a.summaries)
        write_jsonl(a.out, games)
        print("games", len(games), "final", sum(1 for g in games if g["final"]), "days", games[0]["day"], games[-1]["day"])
    elif a.cmd == "walk":
        rows = [flat_feature_row(g, m, act) for g, m, act, _ in walk(read_jsonl(a.games))]
        write_jsonl(a.out, rows)
        print("rows", len(rows), "with_features", sum(1 for r in rows if r["gfoul"] is not None))
    elif a.cmd == "state":
        st = state_asof(read_jsonl(a.games), a.cutoff)
        L = st.league_rates()
        rows = [{"row_type": "league", "cutoff": a.cutoff, "asof_max_game_date": st.max_day, "league_ftr": L["ftr"],
                 "league_pfr": L["pfr"], "gfoul_cuts": st.cuts(), "n_cut_games": len(st.gfoul_hist),
                 "feature_version": FEATURE_VERSION}]
        for tid in sorted(st.teams, key=lambda x: int(x) if x.isdigit() else 0):
            f = st.team_feats(tid, L)
            if f:
                rows.append(dict(row_type="team", team_id=tid, **f))
        write_jsonl(a.out, rows)
        print("teams", len(rows) - 1, "asof", st.max_day)
    elif a.cmd == "feed":
        games = read_jsonl(a.games)
        st = state_asof(games, a.slate_date)
        slate = read_jsonl(a.slate) if a.slate else [g for g in games if g["day"] == a.slate_date]
        gen = a.generated_at_utc or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        rows = shadow_rows(st, slate, a.slate_date, gen)
        bad = [b for r in rows for b in validate_row(r)]
        if bad:
            print("schema problems:", sorted(set(bad)), file=sys.stderr)
            return 1
        write_jsonl(a.out, rows)
        print("slate games", len(slate), "rows", len(rows), "game rows with features",
              sum(1 for r in rows if r["row_type"] == "game" and r["gfoul"] is not None))
    elif a.cmd == "postmortem":
        games = {g["id"]: g for g in read_jsonl(a.games)}
        rows = [postmortem(r, games[r["espn_event_id"]]) for r in read_jsonl(a.feed)
                if r.get("row_type") == "game" and r["espn_event_id"] in games]
        write_jsonl(a.out, rows)
        print("graded", sum(1 for r in rows if r["graded"]), "of", len(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
