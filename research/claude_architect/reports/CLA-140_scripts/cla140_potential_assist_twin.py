#!/usr/bin/env python3
"""CLA-140 prototype: potential-assist and assist-to-pass twins from ESPN play-by-play.

SHADOW / POST-MORTEM ONLY. This module never places, sizes, vetoes or re-prices a leg.
It reads ESPN summary JSON files (data/raw/nba_v2/summary/<game_id>.json), nothing else:
no SQLite, no network, no production import.

Status: written in a runner that refuses Python, so the numbers in the CLA-140 report
came from the single-line jq programs in README.md, not from this file. Run
`python3 cla140_potential_assist_twin.py --selftest` before any other use and compare
`--build` output with pg140.jsonl / feat140.jsonl row for row.

Twin definitions (all strictly prior games unless marked "tonight"):
  PA_t(W)   = A_t(W) * TA_t(W) / TM_t(W)        potential assists of shot type t in window W
              A  = assists by the player on made shots of type t
              TA = teammate field-goal attempts of type t while the player was on the floor
              TM = teammate makes of type t while the player was on the floor
              t in {"3" three, "R" layup or dunk, "M" other two}; putbacks and tips excluded
  xFG_t     = (TM_t(all prior) + 150 * league_t) / (TA_t(all prior) + 150)
  XA(W)     = sum_t PA_t(W) * xFG_t             assists expected at normal teammate shooting
  luckN     = (A(last N) - XA(last N)) / games  assists per game owed to teammate shot-making
  pa36      = 36 * PA(last 20) / minutes(last 20)
  a2p       = A / (A + FGA + 0.44 * FTA + TOV)  share of terminal actions that are assists
              (stands in for assists per pass; passes are not in the play-by-play)
"""
import argparse
import glob
import json
import math
import os
import sys
from collections import defaultdict

TYPES = ("3", "R", "M")
K_SHRINK = 150.0
WINDOW = 20
MIN_PRIOR = 8
MIN_MEAN_MINUTES = 12.0
HOT_LUCK10 = 0.20      # shadow label only
COLD_LUCK10 = -0.15    # shadow label only
NON_EVIDENCE = ("Technical", "Ejection", "Timeout", "Challenge", "Review", "Delay",
                "End Period", "End Game", "Flopping")


def _clock_seconds(display):
    if ":" in display:
        m, s = display.split(":")
        return int(m) * 60 + float(s)
    return float(display)


def elapsed(period, clock_display):
    c = _clock_seconds(clock_display)
    if period <= 4:
        return (period - 1) * 720 + 720 - c
    return 2880 + (period - 5) * 300 + 300 - c


def period_end(period):
    return period * 720 if period <= 4 else 2880 + (period - 4) * 300


def points_attempted(play):
    pa = play.get("pointsAttempted")
    if pa is not None:
        return pa
    text = play.get("text") or ""
    if "free throw" in text:
        return 1
    return 3 if "three point" in text else 2


def shot_type(play):
    if points_attempted(play) == 3:
        return "3"
    kind = (play.get("type") or {}).get("text") or ""
    if "Putback" in kind or "Tip" in kind:
        return "P"
    if "Layup" in kind or "Dunk" in kind:
        return "R"
    return "M"


def _pair(value):
    try:
        a, b = str(value or "0-0").split("-")
        return int(a), int(b)
    except ValueError:
        return 0, 0


def _num(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def parse_events(summary):
    """Flatten one ESPN summary into box rows and ordered events."""
    comp = summary["header"]["competitions"][0]
    teams = [{"tid": c["team"]["id"], "a": c["team"]["abbreviation"], "ha": c["homeAway"]}
             for c in comp["competitors"]]
    box = []
    for grp in summary.get("boxscore", {}).get("players", []) or []:
        tid = grp["team"]["id"]
        stats = grp["statistics"][0]
        names = stats["names"]
        for ath in stats.get("athletes", []) or []:
            st = dict(zip(names, ath.get("stats") or []))
            fgm, fga = _pair(st.get("FG"))
            tpm, tpa = _pair(st.get("3PT"))
            ftm, fta = _pair(st.get("FT"))
            box.append({"t": tid, "id": ath["athlete"]["id"],
                        "n": ath["athlete"].get("displayName"),
                        "pos": (ath["athlete"].get("position") or {}).get("abbreviation"),
                        "s": bool(ath.get("starter")), "min": _num(st.get("MIN")),
                        "ast": _num(st.get("AST")), "tov": _num(st.get("TO")),
                        "fgm": fgm, "fga": fga, "tpm": tpm, "tpa": tpa, "ftm": ftm, "fta": fta})
    events = []
    for p in summary.get("plays", []) or []:
        kind_text = (p.get("type") or {}).get("text") or ""
        if kind_text == "Substitution":
            kind = 1
        elif any(k in kind_text for k in NON_EVIDENCE):
            kind = 2
        else:
            kind = 0
        parts = p.get("participants") or []
        p0 = parts[0]["athlete"]["id"] if len(parts) > 0 else None
        p1 = parts[1]["athlete"]["id"] if len(parts) > 1 else None
        made = bool(p.get("scoringPlay"))
        events.append({
            "el": elapsed(p["period"]["number"], p["clock"]["displayValue"]),
            "per": p["period"]["number"], "team": (p.get("team") or {}).get("id"),
            "kind": kind, "p0": p0, "p1": p1,
            "fga": bool(p.get("shootingPlay")) and points_attempted(p) >= 2,
            "made": made, "ty": shot_type(p),
            "assisted": made and " assists" in (p.get("text") or "")})
    return {"id": summary["header"]["id"], "date": comp["date"], "teams": teams,
            "box": box, "ev": events}


def game_counts(game):
    """Track lineups and count, per player, on-floor teammate shots and own assists by type."""
    team_of = {b["id"]: b["t"] for b in game["box"]}
    starters = {b["id"] for b in game["box"] if b["s"]}
    tids = [t["tid"] for t in game["teams"]]
    first = defaultdict(dict)          # period -> player -> "in" | "on"
    for e in game["ev"]:
        seen = first[e["per"]]
        if e["kind"] == 1:
            if e["p0"] is not None and e["p0"] not in seen:
                seen[e["p0"]] = "in"
            if e["p1"] is not None and e["p1"] not in seen:
                seen[e["p1"]] = "on"
        elif e["kind"] == 0:
            for pid in (e["p0"], e["p1"]):
                if pid is not None and pid not in seen:
                    seen[pid] = "on"
    on = set(starters)
    sec = defaultdict(float)
    cnt = defaultdict(lambda: defaultdict(int))
    period, t = 1, 0.0

    def credit(dt):
        if dt > 0:
            for pid in on:
                sec[pid] += dt

    for e in game["ev"]:
        if e["per"] != period:
            credit(period_end(period) - t)
            t = period_end(period)
            seen = first.get(e["per"], {})
            start = [pid for pid, v in seen.items() if v == "on"]
            prev = sorted(on)
            for tid in tids:
                have = sum(1 for pid in start if team_of.get(pid) == tid)
                if have < 5:
                    fill = [pid for pid in prev if team_of.get(pid) == tid and pid not in seen]
                    start += fill[:5 - have]
            on = set(start)
            period = e["per"]
        credit(e["el"] - t)
        t = max(t, e["el"])
        if e["fga"] and e["team"] is not None:
            for pid in on:
                if team_of.get(pid) == e["team"] and pid != e["p0"]:
                    cnt[pid][e["ty"] + "a"] += 1
                    if e["made"]:
                        cnt[pid][e["ty"] + "m"] += 1
            if e["assisted"] and e["p1"] is not None:
                cnt[e["p1"]]["A" + e["ty"]] += 1
        if e["kind"] == 1:
            on.discard(e["p1"])
            if e["p0"] is not None:
                on.add(e["p0"])
    credit(period_end(period) - t)
    abbr = {tm["tid"]: tm["a"] for tm in game["teams"]}
    rows = []
    for b in game["box"]:
        if b["min"] <= 0:
            continue
        opp = [a for tid, a in abbr.items() if tid != b["t"]]
        rows.append({"g": game["id"], "dt": game["date"], "id": b["id"], "n": b["n"],
                     "t": abbr.get(b["t"]), "opp": opp[0] if opp else None, "pos": b["pos"],
                     "st": b["s"], "min": b["min"], "ast": b["ast"], "tov": b["tov"],
                     "fga": b["fga"], "fta": b["fta"], "sec": sec.get(b["id"], 0.0),
                     "c": dict(cnt.get(b["id"], {}))})
    return rows


def _tsum(rows, ty):
    a = sum(r["c"].get("A" + ty, 0) for r in rows)
    ta = sum(r["c"].get(ty + "a", 0) for r in rows)
    tm = sum(r["c"].get(ty + "m", 0) for r in rows)
    return a, ta, tm


def league_rates(rows_before):
    """League on-floor teammate FG% by type from rows dated strictly before the slate."""
    out = {}
    for ty in TYPES:
        _, ta, tm = _tsum(rows_before, ty)
        if ta == 0:
            return None
        out[ty] = tm / ta
    return out


def _pax(rows, xfg):
    a_tot = pa_tot = xa_tot = tm_tot = 0.0
    a3 = 0.0
    for ty in TYPES:
        a, ta, tm = _tsum(rows, ty)
        pa = a * ta / tm if tm > 0 else 0.0
        a_tot += a
        pa_tot += pa
        xa_tot += pa * xfg[ty]
        tm_tot += tm
        if ty == "3":
            a3 = a
    return {"A": a_tot, "pa": pa_tot, "xa": xa_tot, "tm": tm_tot, "a3": a3}


def features(history, league):
    """history: the player's earlier game rows this season, oldest first. league: league_rates()."""
    if league is None or len(history) < MIN_PRIOR:
        return None
    w, v, u = history[-WINDOW:], history[-10:], history[-5:]
    n20 = len(w)
    a20 = sum(r["ast"] for r in w)
    m20 = sum(r["min"] for r in w)
    if m20 / n20 < MIN_MEAN_MINUTES:
        return None
    xfg = {}
    for ty in TYPES:
        _, ta, tm = _tsum(history, ty)
        xfg[ty] = (tm + K_SHRINK * league[ty]) / (ta + K_SHRINK)
    p20, p10, p5 = _pax(w, xfg), _pax(v, xfg), _pax(u, xfg)
    if p20["pa"] <= 0:
        return None
    share = {}
    for ty in TYPES:
        a, _, tm = _tsum(w, ty)
        share[ty] = a / tm if tm > 0 else 0.0
    denom = a20 + sum(r["fga"] for r in w) + 0.44 * sum(r["fta"] for r in w) + sum(r["tov"] for r in w)
    luck20 = (p20["A"] - p20["xa"]) / n20
    return {"n_prior": len(history), "n20": n20, "m20": a20 / n20, "min20": m20 / n20,
            "r36": 36 * a20 / m20, "pa36_tw": 36 * p20["pa"] / m20,
            "conv20_tw": p20["A"] / p20["pa"], "xconv_tw": p20["xa"] / p20["pa"],
            "luck20_tw": luck20, "luck10_tw": (p10["A"] - p10["xa"]) / len(v),
            "luck5_tw": (p5["A"] - p5["xa"]) / len(u),
            "a2p_tw": a20 / max(denom, 1.0),
            "ash_tw": p20["A"] / p20["tm"] if p20["tm"] > 0 else 0.0,
            "mix3_tw": p20["a3"] / max(p20["A"], 1.0),
            "mu_delucked": a20 / n20 - luck20, "_share": share, "_xfg": xfg}


def postmortem(feat, tonight):
    """Split tonight's assists minus the prior mean into volume, conversion and share parts."""
    share, xfg = feat["_share"], feat["_xfg"]
    epa = sum(share[ty] * tonight["c"].get(ty + "a", 0) * xfg[ty] for ty in TYPES)
    epm = sum(share[ty] * tonight["c"].get(ty + "m", 0) for ty in TYPES)
    vol = epa - feat["mu_delucked"]
    conv = epm - epa
    shr = tonight["ast"] - epm
    parts = {"volume": vol, "conversion": conv, "share": shr}
    cls = max(parts, key=lambda k: abs(parts[k]))
    return {"pm_total": tonight["ast"] - feat["m20"], "pm_vol": vol, "pm_conv": conv,
            "pm_share": shr, "pm_base": -feat["luck20_tw"], "pm_class": cls,
            "pm_min_ratio": tonight["min"] / feat["min20"] if feat["min20"] else None}


def shadow_row(leg, feat):
    """leg: dict with ticker, player, rung, side, ask, bid, is_prot. Returns the shadow record."""
    row = {"schema": "cla140_pa_twin_v1", "sport": "NBA", "stat": "assists", "action": "none"}
    row.update({k: leg.get(k) for k in ("ts_utc", "slate_date", "ticker", "player_id", "player",
                                        "team", "opp", "rung", "side", "is_prot", "ask", "bid")})
    if leg.get("ask") is not None and leg.get("bid") is not None:
        row["width"] = round(leg["ask"] - leg["bid"], 4)
    if feat is None:
        row["twin_status"] = "no_features"
        return row
    row["twin_status"] = "ok"
    row.update({k: round(val, 4) for k, val in feat.items() if not k.startswith("_")})
    row["flag_hot_conv"] = feat["luck10_tw"] >= HOT_LUCK10
    row["flag_cold_conv"] = feat["luck10_tw"] <= COLD_LUCK10
    return row


def build(summary_dir):
    games = []
    for path in sorted(glob.glob(os.path.join(summary_dir, "*.json"))):
        with open(path) as fh:
            try:
                games.append(parse_events(json.load(fh)))
            except (KeyError, ValueError, TypeError):
                continue
    rows = [r for g in sorted(games, key=lambda g: g["date"]) for r in game_counts(g)]
    by_player = defaultdict(list)
    out = []
    for r in rows:                      # rows are in tip order
        day = r["dt"][:10]
        before = [x for x in rows if x["dt"][:10] < day]
        feat = features(by_player[r["id"]], league_rates(before) if before else None)
        if feat is not None:
            rec = {"g": r["g"], "id": r["id"], "nm": r["n"], "ast": r["ast"], "min": r["min"]}
            rec.update({k: v for k, v in feat.items() if not k.startswith("_")})
            rec.update(postmortem(feat, r))
            out.append(rec)
        by_player[r["id"]].append(r)
    return out


def selftest():
    def play(seq, period, clock, kind, team, ids, made=False, pa=2, text="", shooting=False):
        return {"type": {"text": kind}, "period": {"number": period},
                "clock": {"displayValue": clock}, "team": {"id": team},
                "participants": [{"athlete": {"id": i}} for i in ids],
                "scoringPlay": made, "shootingPlay": shooting, "pointsAttempted": pa, "text": text}

    def athlete(i, starter, mins, ast):
        return {"athlete": {"id": i, "displayName": i, "position": {"abbreviation": "G"}},
                "starter": starter, "stats": [str(mins), "0", "0-0", "0-0", "0-0", str(ast), "0"]}

    names = ["MIN", "PTS", "FG", "3PT", "FT", "AST", "TO"]
    home = [athlete("h%d" % i, i < 5, 48 if i < 5 else 0, 0) for i in range(6)]
    away = [athlete("a%d" % i, i < 5, 48, 0) for i in range(5)]
    home[0]["stats"][5] = "2"
    summary = {"header": {"id": "T1", "competitions": [{"date": "2026-11-01T00:00Z", "competitors": [
        {"team": {"id": "H", "abbreviation": "HOM"}, "homeAway": "home"},
        {"team": {"id": "A", "abbreviation": "AWY"}, "homeAway": "away"}]}]},
        "boxscore": {"players": [
            {"team": {"id": "H"}, "statistics": [{"names": names, "athletes": home}]},
            {"team": {"id": "A"}, "statistics": [{"names": names, "athletes": away}]}]},
        "plays": [
            play(1, 1, "11:30", "Jump Shot", "H", ["h1", "h0"], True, 3,
                 "h1 makes three point jumper (h0 assists)", True),
            play(2, 1, "11:00", "Jump Shot", "H", ["h2"], False, 3, "h2 misses three point jumper", True),
            play(3, 1, "10:30", "Driving Layup Shot", "H", ["h3", "h0"], True, 2,
                 "h3 makes layup (h0 assists)", True),
            play(4, 1, "10:00", "Tip Shot", "H", ["h4"], True, 2, "h4 makes tip shot", True),
            play(5, 1, "9:00", "Free Throw - 1 of 1", "H", ["h1"], True, 1, "h1 makes free throw", True),
            play(6, 1, "0:00", "End Period", None, [])]}
    rows = {r["id"]: r for r in game_counts(parse_events(summary))}
    c = rows["h0"]["c"]
    assert c == {"3a": 2, "3m": 1, "A3": 1, "Ra": 1, "Rm": 1, "AR": 1, "Pa": 1, "Pm": 1}, c
    assert rows["h1"]["c"].get("3a") == 1 and rows["h1"]["c"].get("A3") is None
    assert abs(rows["h0"]["sec"] - 720) < 1e-9, rows["h0"]["sec"]
    hist = [{"ast": 5, "min": 30, "fga": 10, "fta": 2, "tov": 2,
             "c": {"3a": 20, "3m": 8, "A3": 3, "Ra": 10, "Rm": 6, "AR": 1, "Ma": 10, "Mm": 4, "AM": 1}}
            for _ in range(10)]
    league = {"3": 0.35, "R": 0.63, "M": 0.44}
    f = features(hist, league)
    pa = 3 * 20 / 8 + 1 * 10 / 6 + 1 * 10 / 4
    assert abs(f["pa36_tw"] - 36 * pa / 30) < 1e-9
    x3 = (80 + 150 * 0.35) / (200 + 150)
    xr = (60 + 150 * 0.63) / (100 + 150)
    xm = (40 + 150 * 0.44) / (100 + 150)
    xa = 7.5 * x3 + (10 / 6) * xr + 2.5 * xm
    assert abs(f["luck20_tw"] - (5 - xa)) < 1e-9
    assert abs(f["mu_delucked"] - xa) < 1e-9
    pm = postmortem(f, hist[0])
    assert abs(pm["pm_vol"] + pm["pm_conv"] + pm["pm_share"] + pm["pm_base"] - pm["pm_total"]) < 1e-9
    row = shadow_row({"ticker": "X", "rung": 4, "side": "yes", "ask": 0.93, "bid": 0.91}, f)
    assert row["action"] == "none" and row["width"] == 0.02
    print("selftest ok")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--build", metavar="SUMMARY_DIR", help="print one JSON feature row per player-game")
    args = ap.parse_args(argv)
    if args.selftest:
        selftest()
        return 0
    if args.build:
        for rec in build(args.build):
            sys.stdout.write(json.dumps(rec) + "\n")
        return 0
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
