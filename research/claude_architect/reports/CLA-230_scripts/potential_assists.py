#!/usr/bin/env python3
"""CLA-230 prototype: NBA-03 potential assists and assist-to-pass %.

SHADOW / POST-MORTEM ONLY. Nothing here places, sizes, vetoes or re-prices a leg.
Inputs are files only (JSON / JSONL): no SQLite, no network, no production import.

STATUS: this Python port has NOT been executed. The runner that produced the
CLA-230 report refuses every `python3` form, so every number in the report came
from the single-line jq programs saved beside this file (stage1..stage5 *.jq).
Run `python3 -m unittest test_potential_assists -v` first: the tests assert
equality with the jq outputs stored in tests/expected_*.jsonl.

Pipeline (each stage mirrors one jq program):
  stage 1  assist_network(game)            ev rows  -> passer-to-shooter assist counts
  stage 2  walkforward_targets(pg, an)     strictly prior lost-target features per player-game
  stage 3  build_state(pg, an, cutoff)     as-of state for a slate (league, teams, players)
  stage 4  shadow_rows(state, w, pred, sb) one shadow row per slate player (schema cla230.nba03.v1)
  stage 5  postmortem_rows(state, pg)      settled split volume / conversion / share

`ev` and `pg` rows are the CLA-140 extracts (ev140.jsonl, pg140.jsonl); the ESPN
summary parser and lineup tracker that build them are in
../CLA-140_scripts/README.md sections 1-2 (jq, ran) and
../CLA-140_scripts/cla140_potential_assist_twin.py (Python, never executed).

Definitions (twin = box/play-by-play stand-in; true tracking counts are not on disk):
  PA_t(W)   = A_t(W) * TA_t(W) / TM_t(W)     potential-assist twin, shot type t
  xFG_t     = (TM_t(all prior) + 150 * league_t) / (TA_t(all prior) + 150)
  luckN     = (A(last N) - sum_t PA_t * xFG_t) / games
  a2p       = A / (A + FGA + 0.44 * FTA + TOV)    assist-to-pass twin
  tos_prev  = share of the player's last-20-game assists that went to teammates
              who did not play in the team's previous game on disk
  tos_out   = same share for teammates listed Out, or absent from the slate roster
"""
import argparse
import json
import math
import re
import sys
from datetime import datetime, timedelta, timezone

SCHEMA = "cla230.nba03.v1"
PM_SCHEMA = "cla230.nba03.pm.v1"
FEATURE_SET = "nba03_potential_assists_assist_to_pass"
TYPES = ("3", "R", "M")
K_ONFLOOR = 150.0        # shrinkage, on-floor teammate FG% by shot type
K_SHOOTER = 50.0         # shrinkage, a shooter's own 3P% / 2P%
WINDOW = 20
MIN_PRIOR = 8
MIN_MEAN_MINUTES = 12.0
HOT_LUCK10 = 0.20        # shadow label only
COLD_LUCK10 = -0.15      # shadow label only
TGT_LOST = 0.20          # shadow label only (fixed before any result was read)
TGT_CONCENTRATED = 0.40  # shadow label only
LOW_SAMPLE_GAMES = 12
SUFFIXES = ("jr", "sr", "ii", "iii", "iv")
DTD_STATUSES = ("Day-To-Day", "Questionable", "Doubtful")
APPLIES_TO = ["kalshi_nba_assists_yes_prot", "kalshi_nba_assists_no", "dabble_nba_assists",
              "prebet_audit", "post_mortem"]
NOTES = ("shadow only; twin from ESPN play-by-play, not NBA tracking; "
         "never changes a probability, stake or leg list")


# ---------------------------------------------------------------- helpers
def r4(x):
    """Round to 4 places, halves away from zero (jq `round`)."""
    if x is None:
        return None
    v = x * 10000.0
    return math.copysign(math.floor(abs(v) + 0.5), v) / 10000.0


def _add(values):
    """Left-to-right float sum (jq `add`); Python 3.12 `sum` is compensated."""
    total = 0
    for v in values:
        total = total + v
    return total


def _c(row, key):
    return (row.get("c") or {}).get(key) or 0


def _tsum(rows, t):
    return (_add(_c(r, "A" + t) for r in rows), _add(_c(r, t + "a") for r in rows),
            _add(_c(r, t + "m") for r in rows))


def _mean(values):
    values = list(values)
    return _add(values) / len(values) if values else None


def _sd(values):
    values = list(values)
    if len(values) < 2:
        return 0
    m = _mean(values)
    return math.sqrt(_add((v - m) * (v - m) for v in values) / (len(values) - 1))


def _clip(x, lo, hi):
    return lo if x < lo else hi if x > hi else x


def _sig(x):
    return 1.0 / (1.0 + math.exp(-x))


def _dot(w, x):
    total = 0
    for a, b in zip(w, x):
        total = total + a * b
    return total


def name_tokens(name):
    low = "".join(chr(ord(ch) + 32) if "A" <= ch <= "Z" else ch for ch in name)
    return [t for t in re.sub(r"[^a-z ]", "", low).split(" ") if t]


def drop_suffix(tokens):
    return tokens[:-1] if len(tokens) > 1 and tokens[-1] in SUFFIXES else tokens


def player_key(name):
    return "".join(name_tokens(name))


def player_key_nosuffix(name):
    return "".join(drop_suffix(name_tokens(name)))


def kalshi_player_key(name):
    tokens = drop_suffix(name_tokens(name))
    if not tokens:
        return ""
    return (tokens[0][:1] + "".join(tokens[1:])).upper()


POSITION_CODES = ("PG", "SG", "SF", "PF")


def ticker_player_key(ticker):
    """Kalshi NBA prop ticker -> the key to look up in `kalshi_player_key`.

    KXNBAASTPROT-26DEC21CHIMIA-CHIJGIDDEY3-4 -> JGIDDEY. The third segment is a
    three-letter Kalshi team code, initial + surname, then a jersey number; a few
    tickers carry a position code (PG/SG/SF/PF) in place of the number (CLA-228).
    Multi-word surnames are spelled both ways on Kalshi, so a miss should be
    retried against the surname's last word by the caller.
    """
    parts = ticker.split("-")
    if len(parts) < 3 or len(parts[2]) < 5:
        return None
    body = parts[2][3:]
    stripped = body.rstrip("0123456789")
    if stripped == body and body[-2:] in POSITION_CODES:
        stripped = body[:-2]
    return stripped or None


def pacific_date(iso):
    """ESPN UTC stamp -> fixed UTC-8 calendar date (same rule as pg140 `d`)."""
    dt = datetime.strptime(iso[:16], "%Y-%m-%dT%H:%M") - timedelta(hours=8)
    return dt.strftime("%Y-%m-%d")


# ---------------------------------------------------------------- stage 1
def assist_network(game):
    """One ev140 row -> [{g, id: passer, tg: {shooter: {a3, a2}}}]."""
    net = {}
    for e in game["ev"]:
        if e[9] == 1 and e[5] is not None and e[4] is not None:
            key = "a3" if e[8] == "3" else "a2"
            cell = net.setdefault(e[5], {}).setdefault(e[4], {})
            cell[key] = cell.get(key, 0) + 1
    return [{"g": game["id"], "id": pid, "tg": net[pid]} for pid in sorted(net)]


def _an_index(an_rows):
    idx = {}
    for r in an_rows:
        idx.setdefault(r["g"], {})[r["id"]] = r["tg"]
    return idx


def _merge_targets(tg_maps):
    merged = {}
    for tg in tg_maps:
        for j, v in (tg or {}).items():
            cell = merged.setdefault(j, {"a3": 0, "a2": 0})
            cell["a3"] += v.get("a3") or 0
            cell["a2"] += v.get("a2") or 0
    return merged


def _target_list(merged, shooters, f3, f2):
    """Implied potential assists per target: assists / the shooter's shrunk FG%."""
    out = []
    for j in sorted(merged):
        s = shooters.get(j) or {"m3": 0, "a3": 0, "m2": 0, "a2": 0}
        p3 = (s["m3"] + K_SHOOTER * f3) / (s["a3"] + K_SHOOTER)
        p2 = (s["m2"] + K_SHOOTER * f2) / (s["a2"] + K_SHOOTER)
        out.append({"j": j, "a": merged[j]["a3"] + merged[j]["a2"],
                    "pa": merged[j]["a3"] / p3 + merged[j]["a2"] / p2})
    return out


def _part(targets, a_total, pa_total, played):
    if played is None:
        return {"tos": None, "sha": None}
    out_a = _add(x["a"] for x in targets if x["j"] not in played)
    inn = [x for x in targets if x["j"] in played]
    sha = None
    if inn:
        sha = _add(x["a"] for x in inn) / _add(x["pa"] for x in inn) - a_total / pa_total
    return {"tos": out_a / a_total, "sha": sha}


# ---------------------------------------------------------------- stage 2
def walkforward_targets(pg_rows, an_rows):
    """Strictly prior lost-target features for every player-game (backtest table)."""
    an = _an_index(an_rows)
    pg = [r for r in pg_rows if "tg" not in r and r["min"] > 0]
    by_date = {}
    for r in pg:
        by_date.setdefault(r["d"], []).append(r)
    league, acc = {}, {"m3": 0, "a3": 0, "m2": 0, "a2": 0}
    for d in sorted(by_date):
        league[d] = None if acc["a3"] == 0 else {"f3": acc["m3"] / acc["a3"],
                                                 "f2": acc["m2"] / acc["a2"]}
        for r in by_date[d]:
            acc["m3"] += r["tpm"]
            acc["a3"] += r["tpa"]
            acc["m2"] += r["fgm"] - r["tpm"]
            acc["a2"] += r["fga"] - r["tpa"]
    games = {}
    for r in pg:
        games.setdefault(r["g"], []).append(r)
    order = sorted(games, key=lambda g: (games[g][0]["dt"], g))
    shooters, hist, last, out = {}, {}, {}, []
    for g in order:
        rows = games[g]
        played = {}
        for r in rows:
            played.setdefault(r["t"], set()).add(r["id"])
        lg = league[rows[0]["d"]]
        for r in rows:
            h = hist.get(r["id"], [])
            if len(h) < MIN_PRIOR or lg is None:
                continue
            targets = _target_list(_merge_targets(h), shooters, lg["f3"], lg["f2"])
            a_total = _add(x["a"] for x in targets)
            if a_total <= 0:
                continue
            pa_total = _add(x["pa"] for x in targets)
            top = sorted(targets, key=lambda x: -x["a"])[:3]
            out.append({"g": r["g"], "id": r["id"], "d": r["d"], "t": r["t"], "nh": len(h),
                        "Apbp": a_total, "ntg": len(targets),
                        "top1": max(x["a"] for x in targets) / a_total,
                        "hhi": _add((x["a"] / a_total) * (x["a"] / a_total) for x in targets),
                        "xc_all": a_total / pa_total,
                        "prev": _part(targets, a_total, pa_total, last.get(r["t"])),
                        "real": _part(targets, a_total, pa_total, played.get(r["t"])),
                        "tg3": [{"j": x["j"], "s": x["a"] / a_total} for x in top]})
        for r in rows:
            s = shooters.setdefault(r["id"], {"m3": 0, "a3": 0, "m2": 0, "a2": 0})
            s["m3"] += r["tpm"]
            s["a3"] += r["tpa"]
            s["m2"] += r["fgm"] - r["tpm"]
            s["a2"] += r["fga"] - r["tpa"]
            hist[r["id"]] = (hist.get(r["id"], []) + [an.get(r["g"], {}).get(r["id"])])[-WINDOW:]
        last.update(played)
    return out


# ---------------------------------------------------------------- stage 3
def _pax(rows, xfg):
    tot = {"A": 0, "pa": 0, "xa": 0, "tm": 0, "ta": 0, "a3": 0}
    for t in TYPES:
        a, ta, tm = _tsum(rows, t)
        pa = a * ta / tm if tm > 0 else 0
        tot["A"] += a
        tot["pa"] += pa
        tot["xa"] += pa * xfg[t]
        tot["tm"] += tm
        tot["ta"] += ta
        if t == "3":
            tot["a3"] = a
    return tot


def build_state(pg_rows, an_rows, cutoff):
    """As-of state from every game with Pacific date < cutoff (the slate date)."""
    an = _an_index(an_rows)
    pg = [r for r in pg_rows if "sec" in r and r["min"] > 0 and r["d"] < cutoff]
    lg = {t: _add(_c(r, t + "m") for r in pg) / _add(_c(r, t + "a") for r in pg) for t in TYPES}
    own = {"f3": _add(r["tpm"] for r in pg) / _add(r["tpa"] for r in pg),
           "f2": _add(r["fgm"] - r["tpm"] for r in pg) / _add(r["fga"] - r["tpa"] for r in pg)}
    shooters, by_team, by_player = {}, {}, {}
    for r in pg:
        s = shooters.setdefault(r["id"], {"m3": 0, "a3": 0, "m2": 0, "a2": 0})
        s["m3"] += r["tpm"]
        s["a3"] += r["tpa"]
        s["m2"] += r["fgm"] - r["tpm"]
        s["a2"] += r["fga"] - r["tpa"]
        by_team.setdefault(r["t"], []).append(r)
        by_player.setdefault(r["id"], []).append(r)
    teams = {}
    for t, rows in by_team.items():
        latest = rows[0]
        for r in rows:
            if r["dt"] >= latest["dt"]:      # last maximal row, as jq max_by
                latest = r
        teams[t] = {"kind": "team", "team": t, "last_g": latest["g"], "last_d": latest["d"],
                    "games": len({r["g"] for r in rows}),
                    "played": [r["id"] for r in rows if r["g"] == latest["g"]]}
    players = {}
    for pid, rows in by_player.items():
        h = sorted(rows, key=lambda r: r["dt"])
        if len(h) < MIN_PRIOR:
            continue
        cur, w, v, u = h[-1], h[-WINDOW:], h[-10:], h[-5:]
        xfg = {}
        for t in TYPES:
            _, ta, tm = _tsum(h, t)
            xfg[t] = (tm + K_ONFLOOR * lg[t]) / (ta + K_ONFLOOR)
        p20, p10, p5 = _pax(w, xfg), _pax(v, xfg), _pax(u, xfg)
        share = {}
        for t in TYPES:
            a, _, tm = _tsum(w, t)
            share[t] = a / tm if tm > 0 else 0
        n20 = len(w)
        a20 = _add(r["ast"] for r in w)
        m20 = _add(r["min"] for r in w)
        denom = a20 + _add(r["fga"] for r in w) + 0.44 * _add(r["fta"] for r in w) \
            + _add(r["tov"] for r in w)
        merged = _merge_targets(an.get(r["g"], {}).get(r["id"]) for r in w)
        targets = sorted(_target_list(merged, shooters, own["f3"], own["f2"]),
                         key=lambda x: -x["a"])
        a_pbp = _add(x["a"] for x in targets)
        pa_pbp = _add(x["pa"] for x in targets)
        players[pid] = {
            "kind": "player", "id": cur["id"], "name": cur["n"], "team": cur["t"],
            "pos": cur.get("pos"), "last_g": cur["g"], "last_d": cur["d"], "np": len(h),
            "n20": n20, "m20": a20 / n20, "min20": m20 / n20,
            "l3": _mean(r["min"] for r in h[-3:]), "sdA": _sd(r["ast"] for r in w),
            "str": _mean(1 if r["st"] else 0 for r in u),
            "r36": 36 * a20 / m20 if m20 > 0 else None,
            "pa36": 36 * p20["pa"] / m20 if m20 > 0 else None,
            "pa20": p20["pa"] / n20,
            "conv20": p20["A"] / p20["pa"] if p20["pa"] > 0 else None,
            "xconv": p20["xa"] / p20["pa"] if p20["pa"] > 0 else None,
            "luck20": (p20["A"] - p20["xa"]) / n20,
            "luck10": (p10["A"] - p10["xa"]) / len(v),
            "luck5": (p5["A"] - p5["xa"]) / len(u),
            "a2p": a20 / max(denom, 1),
            "ash": p20["A"] / p20["tm"] if p20["tm"] > 0 else 0,
            "mix3": p20["a3"] / max(p20["A"], 1),
            "share": share, "xfg": xfg, "Apbp": a_pbp, "ntg": len(targets),
            "top1": targets[0]["a"] / a_pbp if a_pbp > 0 else None,
            "hhi": _add((x["a"] / a_pbp) * (x["a"] / a_pbp) for x in targets) if a_pbp > 0 else None,
            "xc_all": a_pbp / pa_pbp if pa_pbp > 0 else None,
            "tg": [{"j": x["j"], "a": x["a"], "pa": x["pa"]} for x in targets]}
    league = {"kind": "league", "cutoff": cutoff,
              "last_d": max(r["d"] for r in pg) if pg else None,
              "games": len({r["g"] for r in pg}), "onfloor_fg": lg, "own_fg": own}
    return {"league": league, "teams": teams, "players": players}


def state_to_rows(state):
    return ([state["league"]] + [state["teams"][t] for t in sorted(state["teams"])]
            + [state["players"][p] for p in sorted(state["players"])])


def state_from_rows(rows):
    state = {"league": None, "teams": {}, "players": {}}
    for r in rows:
        if r.get("kind") == "league":
            state["league"] = r
        elif r.get("kind") == "team":
            state["teams"][r["team"]] = r
        elif r.get("kind") == "player":
            state["players"][r["id"]] = r
    return state


# ---------------------------------------------------------------- stage 4
def _events(scoreboards):
    out = []
    for sb in scoreboards:
        for ev in sb.get("events") or []:
            comp = ev["competitions"][0]["competitors"]
            out.append({"id": ev["id"], "date": ev["date"], "pd": pacific_date(ev["date"]),
                        "teams": [{"a": c["team"]["abbreviation"], "ha": c["homeAway"]}
                                  for c in comp]})
    return out


def shadow_rows(state, weights, pred, scoreboards, generated_at_utc=None):
    """One shadow row per player in the production forecast file for the slate."""
    if generated_at_utc is None:
        generated_at_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    league, teams, players = state["league"], state["teams"], state["players"]
    slate = list(pred["players"].values())
    by_id = {}
    for p in slate:
        by_id[p.get("athlete_id") or "none"] = p
    event_teams = {}
    for p in slate:
        event_teams.setdefault(p["event_id"], set()).add(p["team"])
    events = _events(scoreboards)
    rows = []
    for p in slate:
        s = players.get(p.get("athlete_id") or "none")
        tm = teams.get(p["team"])
        played = set(tm["played"]) if tm else None
        ev = next((e for e in events if e["id"] == p["event_id"]), None)
        miss = len({e["id"] for e in events
                    if e["id"] != p["event_id"] and tm is not None
                    and any(t["a"] == p["team"] for t in e["teams"])
                    and tm["last_d"] < e["pd"] < pred["date"]})
        if p.get("injury_effective_status") == "Out":
            status = "PLAYER_OUT"
        elif s is None:
            status = "NO_HISTORY"
        elif s["min20"] < MIN_MEAN_MINUTES:
            status = "LOW_MINUTES"
        elif s["conv20"] is None:
            status = "NO_ASSIST_HISTORY"
        else:
            status = "OK"
        tg = None
        if s is not None and s["Apbp"] > 0:
            lst = []
            for x in s["tg"]:
                q = by_id.get(x["j"])
                lst.append({"j": x["j"], "a": x["a"], "pa": x["pa"],
                            "st": q.get("injury_effective_status") if q else None,
                            "tm": q.get("team") if q else None,
                            "nm": (q.get("display") if q else None)
                            or (players[x["j"]]["name"] if x["j"] in players else None)})
            a_pbp = s["Apbp"]
            inn = [x for x in lst if played is not None and x["j"] in played]
            tg = {
                "n_targets": len(lst), "top1_share": r4(s["top1"]), "hhi": r4(s["hhi"]),
                "xconv_targets": r4(s["xc_all"]),
                "tos_prev": None if played is None else r4(
                    _add(x["a"] for x in lst if x["j"] not in played) / a_pbp),
                "tos_out": r4(_add(x["a"] for x in lst
                                   if x["st"] == "Out" or x["tm"] != p["team"]) / a_pbp),
                "tos_dtd": r4(_add(x["a"] for x in lst
                                   if x["tm"] == p["team"] and x["st"] in DTD_STATUSES) / a_pbp),
                "sha_prev": None if (played is None or not inn) else r4(
                    _add(x["a"] for x in inn) / _add(x["pa"] for x in inn) - s["xc_all"]),
                "top": [{"player_id": x["j"], "name": x["nm"], "share": r4(x["a"] / a_pbp),
                         "status": "OFF_SLATE_ROSTER" if x["tm"] != p["team"] else x["st"]}
                        for x in lst[:3]]}
        market = (p.get("markets") or {}).get("player_assists") or {}
        rungs = []
        if status == "OK":
            m = s["m20"]
            sq = math.sqrt(m + 1)
            ctl = [_clip((s["l3"] - s["min20"]) / 5, -2, 2), (s["min20"] - 28) / 8,
                   s["sdA"] / sq - 0.8, s["str"]]
            pmf = market.get("pmf")
            for k in weights["rungs"]:
                z = (k - 0.5 - m) / sq
                x = [1, z, z * z, math.log(m + 1) - 1.5] + ctl
                if k <= m - 1:
                    region = "floor"
                elif m + 2 <= k <= m + 9:
                    region = "ceiling"
                else:
                    continue
                if region == "floor":
                    p_ref = _sig(_dot(weights["fl"]["w0"], x))
                else:
                    p_ref = 1 - _sig(_dot(weights["ce"]["w0"], x))
                prod_p = None
                if pmf is not None:
                    below = _add(pmf[:k])
                    prod_p = r4(1 - below if region == "floor" else below)
                rungs.append({"k": k, "region": region,
                              "side": "yes" if region == "floor" else "no",
                              "p_ref": r4(p_ref), "prod_p": prod_p})
        flags = []
        if s is not None and s["luck10"] >= HOT_LUCK10:
            flags.append("PA_HOT_CONV")
        if s is not None and s["luck10"] <= COLD_LUCK10:
            flags.append("PA_COLD_CONV")
        if tg is not None and (tg["tos_prev"] or 0) >= TGT_LOST:
            flags.append("PA_TGT_LOST")
        if tg is not None and tg["tos_out"] >= TGT_LOST:
            flags.append("PA_TGT_OUT")
        if tg is not None and tg["top1_share"] >= TGT_CONCENTRATED:
            flags.append("PA_TGT_CONCENTRATED")
        if miss > 0:
            flags.append("PA_STALE_STATE")
        if s is not None and s["n20"] < LOW_SAMPLE_GAMES:
            flags.append("PA_LOW_SAMPLE")
        if s is not None and s["team"] != p["team"]:
            flags.append("PA_TEAM_CHANGED")
        opp = sorted(event_teams[p["event_id"]] - {p["team"]})
        home_away = None
        if ev is not None:
            home_away = next((t["ha"] for t in ev["teams"] if t["a"] == p["team"]), None)
        features = None
        if s is not None:
            features = {"n20": s["n20"], "m20": r4(s["m20"]), "min20": r4(s["min20"]),
                        "r36": r4(s["r36"]), "pa36_tw": r4(s["pa36"]), "pa20_tw": r4(s["pa20"]),
                        "conv20_tw": r4(s["conv20"]), "xconv_tw": r4(s["xconv"]),
                        "luck20_tw": r4(s["luck20"]), "luck10_tw": r4(s["luck10"]),
                        "luck5_tw": r4(s["luck5"]), "mu_delucked": r4(s["m20"] - s["luck20"]),
                        "a2p_tw": r4(s["a2p"]), "ash_tw": r4(s["ash"]), "mix3_tw": r4(s["mix3"])}
        rows.append({
            "schema_version": SCHEMA, "feature_set": FEATURE_SET, "mode": "shadow",
            "generated_at_utc": generated_at_utc, "sport": "NBA", "slate_date": pred["date"],
            "espn_event_id": p["event_id"], "tip_utc": p.get("game_tip_utc"), "team": p["team"],
            "opponent": opp[0] if opp else None, "home_away": home_away,
            "player_id": p.get("athlete_id"), "player_name": p["display"],
            "player_key": player_key(p["display"]),
            "player_key_nosuffix": player_key_nosuffix(p["display"]),
            "kalshi_player_key": kalshi_player_key(p["display"]),
            "injury_status": p.get("injury_effective_status"),
            "injury_asof_utc": pred.get("injuries_asof"), "status": status,
            "asof_last_game_date": s["last_d"] if s else None,
            "asof_games": s["np"] if s else None,
            "state_cutoff": league["cutoff"], "state_last_date": league["last_d"],
            "team_games_missing": miss, "features": features, "targets": tg,
            "prod": {"mean": r4(market.get("mean")), "sd": r4(market.get("predictive_sd")),
                     "projected_minutes": r4(p.get("projected_minutes"))},
            "rungs": rungs, "flags": flags, "applies_to": list(APPLIES_TO),
            "promoted": False, "action": "NONE", "leg_adjust_pp": 0, "max_stake_change_usd": 0,
            "notes": NOTES})
    return rows


# ---------------------------------------------------------------- stage 5
def postmortem_rows(state, pg_rows):
    """Split each settled player-game of the cutoff date into volume / conversion / share."""
    league, players = state["league"], state["players"]
    tonight = [r for r in pg_rows if "sec" in r and r["min"] > 0 and r["d"] == league["cutoff"]]
    played = {}
    for r in tonight:
        played.setdefault(r["g"] + "|" + r["t"], set()).add(r["id"])
    out = []
    for c in tonight:
        s = players.get(c["id"])
        if s is None or s["conv20"] is None or s["min20"] < MIN_MEAN_MINUTES:
            continue
        epa = _add(s["share"][t] * _c(c, t + "a") * s["xfg"][t] for t in TYPES)
        epm = _add(s["share"][t] * _c(c, t + "m") for t in TYPES)
        mu_d = s["m20"] - s["luck20"]
        parts = [("volume", epa - mu_d), ("conversion", epm - epa), ("share", c["ast"] - epm)]
        cls, best = None, -1.0
        for name, value in parts:              # ties go to the later part, as jq max_by
            if abs(value) >= best:
                cls, best = name, abs(value)
        here = played[c["g"] + "|" + c["t"]]
        tos_real = None
        if s["Apbp"] > 0:
            tos_real = r4(_add(x["a"] for x in s["tg"] if x["j"] not in here) / s["Apbp"])
        out.append({
            "schema_version": PM_SCHEMA, "feature_set": FEATURE_SET, "mode": "post_mortem",
            "sport": "NBA", "slate_date": c["d"], "espn_event_id": c["g"], "team": c["t"],
            "opponent": c.get("opp"), "player_id": c["id"], "player_name": c["n"],
            "ast": c["ast"], "min": c["min"], "m20": r4(s["m20"]), "min20": r4(s["min20"]),
            "exp_assists_at_makes": r4(epm), "exp_assists_at_attempts": r4(epa),
            "pm_total": r4(c["ast"] - s["m20"]), "pm_vol": r4(parts[0][1]),
            "pm_conv": r4(parts[1][1]), "pm_share": r4(parts[2][1]),
            "pm_base": r4(0 - s["luck20"]), "pm_class": cls,
            "pm_min_ratio": r4(c["min"] / s["min20"]), "tos_real": tos_real,
            "onfloor_tm_fga": _add(_c(c, t + "a") for t in TYPES),
            "onfloor_tm_fgm": _add(_c(c, t + "m") for t in TYPES)})
    return out


# ---------------------------------------------------------------- consumer helpers
def index_feed(rows):
    """Lookups the three consumers need. Only status == OK rows carry usable features."""
    by_id, by_kalshi, by_name = {}, {}, {}
    for r in rows:
        if r.get("schema_version") != SCHEMA:
            continue
        by_id[(r["slate_date"], r["player_id"])] = r
        by_kalshi[(r["slate_date"], r["kalshi_player_key"])] = r
        by_name[(r["slate_date"], r["player_key_nosuffix"])] = r
    return {"by_id": by_id, "by_kalshi": by_kalshi, "by_name": by_name}


def audit_note(row, rung, side):
    """Text for the pre-bet audit. Returns None when the row should be ignored."""
    if row is None or row.get("status") != "OK" or row.get("promoted"):
        return None
    hit = next((x for x in row["rungs"] if x["k"] == rung and x["side"] == side), None)
    parts = []
    if hit is not None:
        parts.append("ref %.3f vs model %s" % (hit["p_ref"], hit["prod_p"]))
    if row["flags"]:
        parts.append("flags " + ",".join(row["flags"]))
    return "; ".join(parts) if parts else None


# ---------------------------------------------------------------- CLI
def _read_jsonl(path):
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _read_json(path):
    with open(path) as fh:
        return json.load(fh)


def _emit(rows):
    for r in rows:
        sys.stdout.write(json.dumps(r, separators=(",", ":")) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description="CLA-230 NBA-03 shadow prototype (files in, JSONL out)")
    sub = ap.add_subparsers(dest="cmd")
    a = sub.add_parser("network")
    a.add_argument("ev")
    a = sub.add_parser("targets")
    a.add_argument("--pg", required=True)
    a.add_argument("--an", required=True)
    a = sub.add_parser("state")
    a.add_argument("--pg", required=True)
    a.add_argument("--an", required=True)
    a.add_argument("--cutoff", required=True, help="slate date, YYYY-MM-DD")
    a = sub.add_parser("shadow")
    a.add_argument("--state", required=True)
    a.add_argument("--weights", required=True)
    a.add_argument("--pred", required=True)
    a.add_argument("--scoreboard", nargs="*", default=[])
    a = sub.add_parser("postmortem")
    a.add_argument("--state", required=True)
    a.add_argument("--pg", required=True)
    args = ap.parse_args(argv)
    if args.cmd == "network":
        for game in _read_jsonl(args.ev):
            _emit(assist_network(game))
    elif args.cmd == "targets":
        _emit(walkforward_targets(_read_jsonl(args.pg), _read_jsonl(args.an)))
    elif args.cmd == "state":
        _emit(state_to_rows(build_state(_read_jsonl(args.pg), _read_jsonl(args.an), args.cutoff)))
    elif args.cmd == "shadow":
        _emit(shadow_rows(state_from_rows(_read_jsonl(args.state)), _read_json(args.weights),
                          _read_json(args.pred), [_read_json(p) for p in args.scoreboard]))
    elif args.cmd == "postmortem":
        _emit(postmortem_rows(state_from_rows(_read_jsonl(args.state)), _read_jsonl(args.pg)))
    else:
        ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
