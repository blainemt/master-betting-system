#!/usr/bin/env python3
"""CLA-164 prototype: NCAAB possession-type twin and shadow rows.

NEVER EXECUTED. Python was refused in the research runner, so this file is a
specification that mirrors the jq programs in README.md. Before any use, run it
and compare its output with ptype_game_2027.jsonl and game_ptype_feats.jsonl.

Reads ESPN summary JSON files and a game table (JSONL). Opens no database.
Writes only the --out path. Places nothing and edits nothing. Shadow only:
every row carries action "none".
"""
import argparse
import json
import os
from collections import defaultdict

TYPES = ("TS", "TD", "EM", "HE", "HM", "HL", "U")
HALF = ("EM", "HE", "HM", "HL")
K_SHARE = 150.0          # pseudo-possessions for shares
K_PPP = 225.0            # pseudo-possessions for points per possession
MIN_GAMES = 4            # earlier D1 games needed before a team gets rates
MIN_POSS = 40            # a game counts only if both teams have this many possessions
LATE_CLOCK_CUT = 0.064   # one SD of the matchup late-clock share (report section 5)
STEAL_CUT = 0.005        # tercile cut of the centred game steal-transition share (section 9.4)
SOURCE = "espn_pbp_ptype_twin_v1"
SUM_KEYS = ("n", "p", "nt", "ns", "nl", "pt", "hto", "h3", "hr", "hj")


def clock_seconds(play):
    parts = ((play.get("clock") or {}).get("displayValue") or "0:00").split(":")
    try:
        if len(parts) == 2:
            return float(parts[0]) * 60 + float(parts[1])
        return float(parts[0])
    except ValueError:
        return 0.0


def period_start(p):
    return (p - 1) * 1200 if p <= 2 else 2400 + (p - 3) * 300


def elapsed(play):
    p = (play.get("period") or {}).get("number") or 1
    return period_start(p) + (1200 if p <= 2 else 300) - clock_seconds(play)


def kind(play):
    t = (play.get("type") or {}).get("text") or ""
    if "FreeThrow" in t:
        return "F"
    if "Shot" in t and t != "Block Shot":
        return "S"
    if "Turnover" in t:
        return "T"
    if t == "Offensive Rebound":
        return "O"
    if t == "Defensive Rebound":
        return "D"
    if t == "Steal":
        return "L"
    return "-"


def shot_kind(play):
    t = (play.get("type") or {}).get("text") or ""
    if (play.get("scoreValue") or 0) == 3:
        return "3"
    return "R" if t in ("LayUpShot", "DunkShot", "TipShot") else "J"


def classify(start_kind, first):
    """Possession type from how it started and seconds to the first action."""
    if first is None or first < 0:
        return "U"
    if first <= 10:
        return {"L": "TS", "D": "TD", "M": "EM"}.get(start_kind, "HE")
    return "HM" if first <= 20 else "HL"


def blank():
    return {"n": 0, "p": 0, "t": 0, "a3": 0, "ar": 0, "aj": 0, "f": 0, "o": 0}


def game_types(summary):
    """Return {team_id: {type: counts}} for one final game, else None."""
    comp = ((summary.get("header") or {}).get("competitions") or [{}])[0]
    if ((comp.get("status") or {}).get("type") or {}).get("name") != "STATUS_FINAL":
        return None
    ev = []
    for play in summary.get("plays") or []:
        k = kind(play)
        team = (play.get("team") or {}).get("id")
        if k == "-" or team is None:
            continue
        ev.append({"k": k, "x": team, "t": elapsed(play),
                   "p": (play.get("period") or {}).get("number") or 1,
                   "sc": bool(play.get("scoringPlay")),
                   "v": play.get("scoreValue") or 0, "sh": shot_kind(play)})
    # A steal logged before its own turnover at the same second goes behind it.
    for i in range(len(ev) - 1):
        if ev[i]["k"] == "L" and ev[i + 1]["k"] == "T" and ev[i]["t"] == ev[i + 1]["t"]:
            ev[i], ev[i + 1] = ev[i + 1], ev[i]

    agg = defaultdict(lambda: {y: blank() for y in TYPES})

    def close(s):
        if s is None:
            return
        cell = agg[s["team"]][classify(s["start_kind"], s["first"])]
        cell["n"] += 1
        cell["p"] += s["pts"]
        if s["first_kind"] == "T":
            cell["t"] += 1
        elif s["first_kind"] == "F":
            cell["f"] += 1
        elif s["first_shot"] == "3":
            cell["a3"] += 1
        elif s["first_shot"] == "R":
            cell["ar"] += 1
        elif s["first_shot"] == "J":
            cell["aj"] += 1
        cell["o"] += s["oreb"]

    cur, last_t, last_kind, last_per = None, 0.0, "-", 0
    for e in ev:
        if cur is None or e["p"] != last_per or e["x"] != cur["team"]:
            close(cur)
            if e["p"] != last_per:
                start_kind, t0 = "P", period_start(e["p"])
            elif e["k"] == "D":
                start_kind, t0 = "D", e["t"]
            elif e["k"] == "L":
                start_kind, t0 = "L", e["t"]
            elif last_kind == "M":
                start_kind, t0 = "M", last_t
            else:
                start_kind, t0 = "X", last_t
            cur = {"team": e["x"], "start_kind": start_kind, "t0": t0, "first": None,
                   "first_kind": None, "first_shot": None, "pts": 0, "oreb": 0}
            last_per = e["p"]
        if cur["first"] is None and e["k"] in ("S", "F", "T"):
            cur["first"] = e["t"] - cur["t0"]
            cur["first_kind"] = e["k"]
            cur["first_shot"] = e["sh"] if e["k"] == "S" else None
        if e["k"] == "O":
            cur["oreb"] = 1
        if e["k"] in ("S", "F") and e["sc"]:
            cur["pts"] += 1 if e["k"] == "F" else e["v"]
        last_t = e["t"]
        last_kind = ("M" if e["sc"] else "m") if e["k"] in ("S", "F") else e["k"]
    close(cur)
    return dict(agg)


def side(cells):
    """Collapse one team's type cells to the sums the features need."""
    def tot(field, types=TYPES):
        return sum(cells[y][field] for y in types) if cells else 0
    return {"n": tot("n"), "p": tot("p"), "nt": tot("n", ("TS", "TD")),
            "ns": tot("n", ("TS",)), "nl": tot("n", ("HL",)),
            "pt": tot("p", ("TS", "TD")), "hto": tot("t", HALF),
            "h3": tot("a3", HALF), "hr": tot("ar", HALF), "hj": tot("aj", HALF)}


def shrink(num, den, k, league):
    return (num + k * league) / (den + k)


def league_rates(S):
    def ratio(a, b, default):
        return a / b if b > 0 else default
    return {"tr": ratio(S["nt"], S["n"], 0.245), "ts": ratio(S["ns"], S["n"], 0.09),
            "hl": ratio(S["nl"], S["n"], 0.2), "pt": ratio(S["pt"], S["nt"], 1.17),
            "ph": ratio(S["p"] - S["pt"], S["n"] - S["nt"], 1.03),
            "pp": ratio(S["p"], S["n"], 1.06)}


def team_rates(s, L):
    if s is None or s["g"] < MIN_GAMES:
        return None
    return {
        "g": s["g"], "n": s["n"], "last": s["last"],
        "tr_o": shrink(s["nt"], s["n"], K_SHARE, L["tr"]),
        "ts_o": shrink(s["ns"], s["n"], K_SHARE, L["ts"]),
        "hl_o": shrink(s["nl"], s["n"], K_SHARE, L["hl"]),
        "pt_o": shrink(s["pt"], s["nt"], K_PPP, L["pt"]),
        "ph_o": shrink(s["p"] - s["pt"], s["n"] - s["nt"], K_PPP, L["ph"]),
        "pp_o": shrink(s["p"], s["n"], K_PPP, L["pp"]),
        "tr_d": shrink(s["ont"], s["on"], K_SHARE, L["tr"]),
        "ts_d": shrink(s["ons"], s["on"], K_SHARE, L["ts"]),
        "hl_d": shrink(s["onl"], s["on"], K_SHARE, L["hl"]),
        "pt_d": shrink(s["opt"], s["ont"], K_PPP, L["pt"]),
        "ph_d": shrink(s["op"] - s["opt"], s["on"] - s["ont"], K_PPP, L["ph"]),
        "pp_d": shrink(s["op"], s["on"], K_PPP, L["pp"]),
    }


def matchup(a, b, L):
    """Offence a against defence b. Additive expectation for each rate."""
    m = {k: a[k + "_o"] + b[k + "_d"] - L[k] for k in ("tr", "ts", "hl", "pt", "ph", "pp")}
    m["mixd"] = m["tr"] * m["pt"] + (1 - m["tr"]) * m["ph"] - m["pp"]
    m["tdep"] = a["tr_o"] * a["pt_o"] / a["pp_o"]
    m["deny"] = (a["tr_o"] - L["tr"]) * (L["tr"] - b["tr_d"])
    return m


def update(state, team, day, own, opp):
    s = state.setdefault(team, defaultdict(float))
    s["g"] += 1
    s["last"] = day
    for k in SUM_KEYS:
        s[k] += own[k]
        s["o" + k] += opp[k]


def main():
    ap = argparse.ArgumentParser(description="NCAAB possession-type shadow rows (CLA-164)")
    ap.add_argument("--summaries", required=True, help="directory of ESPN summary JSON files")
    ap.add_argument("--games", required=True,
                    help="JSONL game table with id, day (Eastern date), d1, h_id, a_id, ou, spread")
    ap.add_argument("--out", required=True, help="shadow JSONL to write")
    ap.add_argument("--stamp", default="", help="UTC timestamp to put on every row")
    args = ap.parse_args()

    by_day = defaultdict(list)
    with open(args.games) as fh:
        for line in fh:
            if line.strip():
                g = json.loads(line)
                if g.get("d1") and g.get("day"):
                    by_day[g["day"]].append(g)

    state, league = {}, defaultdict(float)
    with open(args.out, "w") as out:
        for day in sorted(by_day):
            L = league_rates(league)          # earlier dates only
            finished = []
            for g in by_day[day]:
                fh_, fa_ = team_rates(state.get(g["h_id"]), L), team_rates(state.get(g["a_id"]), L)
                if fh_ and fa_:
                    mh, ma = matchup(fh_, fa_, L), matchup(fa_, fh_, L)
                    g_ts = (mh["ts"] + ma["ts"]) / 2 - L["ts"]
                    g_hl = (mh["hl"] + ma["hl"]) / 2 - L["hl"]
                    g_tr = (mh["tr"] + ma["tr"]) / 2 - L["tr"]
                    steal = "high" if g_ts >= STEAL_CUT else "low" if g_ts <= -STEAL_CUT else "mid"
                    for is_home, team, opp, f, fo, m in (
                            (True, g["h_id"], g["a_id"], fh_, fa_, mh),
                            (False, g["a_id"], g["h_id"], fa_, fh_, ma)):
                        row = {"ts_utc": args.stamp, "source": SOURCE, "game_id": g["id"],
                               "date_et": day, "team_id": team, "opp_id": opp, "is_home": is_home,
                               "g_prior_team": int(f["g"]), "g_prior_opp": int(fo["g"]),
                               "n_poss_prior_team": int(f["n"]), "n_poss_prior_opp": int(fo["n"]),
                               "asof_max_date": max(f["last"], fo["last"]),
                               "tr_exp": m["tr"], "ts_exp": m["ts"], "hl_exp": m["hl"],
                               "pt_exp": m["pt"], "ph_exp": m["ph"], "pp_exp": m["pp"],
                               "mixd": m["mixd"], "tdep": m["tdep"], "deny": m["deny"],
                               "L_tr": L["tr"], "L_ts": L["ts"], "L_hl": L["hl"],
                               "g_ts_c": g_ts, "g_hl_c": g_hl, "g_tr_c": g_tr,
                               "flag_late_clock": (m["hl"] - L["hl"]) >= LATE_CLOCK_CUT,
                               "flag_steal_env": steal,
                               "ou_close": g.get("ou"), "spread_close": g.get("spread"),
                               "action": "none"}
                        assert row["asof_max_date"] < day, "look-ahead in as-of state"
                        out.write(json.dumps(row) + "\n")
                path = os.path.join(args.summaries, str(g["id"]) + ".json")
                if os.path.exists(path):
                    with open(path) as sf:
                        cells = game_types(json.load(sf))
                    if cells:
                        sh, sa = side(cells.get(g["h_id"])), side(cells.get(g["a_id"]))
                        if sh["n"] >= MIN_POSS and sa["n"] >= MIN_POSS:
                            finished.append((g, sh, sa))
            for g, sh, sa in finished:        # update only after the whole date is written
                update(state, g["h_id"], day, sh, sa)
                update(state, g["a_id"], day, sa, sh)
                for k in SUM_KEYS:
                    league[k] += sh[k] + sa[k]


if __name__ == "__main__":
    main()
