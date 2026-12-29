"""CLA-250 prototype: bench depth and roster continuity shadow feed (catalog NCAAB-02).

NOT EXECUTED in the worker session that wrote it: every `python3` form is
refused there. The four stages below are a line-for-line port of the jq
programs saved beside this file (stage_a_team_game.jq, stage_b_asof.jq,
stage_c_shadow.jq, stage_d_postmortem.jq). Those jq programs are what ran
and what produced every number in the report. Before using this module run

    python3 bench_depth_continuity.py --selftest tests
    python3 -m unittest test_bench_depth_continuity -v

Both compare the port with the jq outputs in tests/out_stage_*.jsonl.

Read-only by design: it takes parsed JSON and returns lists of dicts. It
opens no database, places no order, sends no RFQ and writes a file only when
the caller passes --out. Nothing here changes a probability or a stake:
every row carries prob_adjustment 0 and shadow_only true.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "cla250.bench.v1"
PM_SCHEMA = "cla250.bench.pm.v1"
FEED = "NCAAB-02"

COMP_MARGIN = 12          # competitive game: final margin <= 12
DEEP_BENCH = 0.38         # team bench_share_comp at or above this is "deep"
STAR_MIN = 30.0           # player last-10 mean minutes at or above this
HI_CONT = 0.22            # both teams' roster continuity at or above this
D1_PRIOR_MIN = 3000       # prior-season minutes below this: not a usable D1 id
MIN_HISTORY = {"nba": (5, 3), "ncaab": (3, 2)}   # (all games, competitive games)
MIN_PLAYER_GAMES = 5      # player window is null below this
STALE_DAYS = 4            # team window older than this is OK_STALE
MISS_SHARE = 0.15         # share of scheduled games with no box above this is OK_STALE
SHORT_MIN = 4             # realised minutes this far under the window mean
RAN_DEEP = 0.05           # realised bench share this far over the as-of share
SHADOW_LOGODDS_DELTA = -1.138   # walk-forward shift through 2026-12-26; never applied
SLATE_OFFSET_S = 36000    # slate = date of (tip - 10 h), UTC
CONTINUITY_CUT = "T15:00"  # 10:00 ET on the slate date, compared as UTC text

CONSUMER = {"parlay_builder": "ignore", "dabble_builder": "ignore",
            "prebet_audit": "log", "postmortem": "tag"}
PLAYER_FLAGS = {"DEEP_BENCH_TEAM", "STAR_MIN30", "DEEP_BENCH_STAR_FLOOR", "STALE_TEAM_WINDOW",
                "PLAYER_THIN", "TEAM_CHANGED", "LISTED_OUT", "LISTED_UNCERTAIN"}
GAME_FLAGS = {"HI_CONTINUITY_PAIR", "BOTH_DEEP_BENCH", "STALE_TEAM_WINDOW"}
STATUSES = {"OK", "OK_STALE", "THIN_SAMPLE", "NO_HISTORY", "NON_D1_PAIR", "NO_CONTINUITY"}


# ----------------------------------------------------------------- helpers

def r4(x):
    """Round to 4 decimals, half away from zero (jq `round`, not Python's)."""
    if x is None:
        return None
    v = x * 10000
    return (math.floor(v + 0.5) if v >= 0 else -math.floor(-v + 0.5)) / 10000


def _fold(xs):
    """Plain left fold. Python 3.12+ sum() compensates; jq `add` does not."""
    total = 0
    for x in xs:
        total = total + x
    return total


def _mean(xs):
    xs = list(xs)
    return None if not xs else _fold(xs) / len(xs)


def _ts(iso):
    return datetime.strptime(iso[:16], "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc).timestamp()


def slate_of(tip_iso):
    """Slate date = UTC date of tip minus 10 hours."""
    return datetime.fromtimestamp(_ts(tip_iso) - SLATE_OFFSET_S, tz=timezone.utc).strftime("%Y-%m-%d")


def name_key(name):
    return re.sub("[^a-z]", "", (name or "").lower())


def _num(s):
    try:
        return float(s) if "." in str(s) else int(s)
    except (TypeError, ValueError):
        return 0


def _or(*vals):
    """jq `a // b // c`: first value that is neither None nor False."""
    for v in vals:
        if v is not None and v is not False:
            return v
    return vals[-1] if vals else None


# ----------------------------------------------------------------- stage A

def stage_a(summary):
    """One ESPN summary (NBA or NCAAB) -> one row per team with a usable box."""
    hdr = summary.get("header") or {}
    c = (hdr.get("competitions") or [{}])[0]
    if (((c.get("status") or {}).get("type") or {}).get("completed")) is not True:
        return []
    slug = (hdr.get("league") or {}).get("slug") or ""
    sport = {"nba": "nba", "mens-college-basketball": "ncaab"}.get(slug)
    if sport is None:
        return []
    teams = {}
    for k in c.get("competitors") or []:
        team = k.get("team") or {}
        teams[k.get("homeAway")] = {
            "id": team.get("id"),
            "ab": team.get("abbreviation"),
            "sc": _num(k.get("score") if k.get("score") is not None else "0"),
            "d1": ((((team.get("groups") or {}).get("parent") or {}).get("slug")) or "") == "ncaa-division-i",
        }
    if "home" not in teams or "away" not in teams:
        return []
    out = []
    for b in (summary.get("boxscore") or {}).get("players") or []:
        stats = ((b.get("statistics") or [None])[0]) or {}
        labels = stats.get("labels") or []
        if "MIN" not in labels:
            continue
        mi = labels.index("MIN")
        ha = "home" if (b.get("team") or {}).get("id") == teams["home"]["id"] else "away"
        me, op = teams[ha], teams["away" if ha == "home" else "home"]
        players = []
        for a in stats.get("athletes") or []:
            if a.get("didNotPlay") or False:
                continue
            st = a.get("stats") or []
            m = _num(st[mi]) if mi < len(st) and st[mi] is not None else 0
            if m > 0:
                ath = a.get("athlete") or {}
                players.append({"id": ath.get("id"), "nm": ath.get("displayName") or "",
                                "st": 1 if a.get("starter") else 0, "min": m})
        if len(players) < 5:
            continue
        tm = _fold(p["min"] for p in players)
        ns = _fold(p["st"] for p in players)
        mar = me["sc"] - op["sc"]
        d1 = True if sport == "nba" else bool(me["d1"] and op["d1"])
        out.append({
            "sport": sport, "g": hdr.get("id"), "dt": c.get("date"), "slate": slate_of(c.get("date")),
            "t": me["id"], "ab": me["ab"], "opp": op["id"], "oab": op["ab"], "ha": ha,
            "neutral": _or(c.get("neutralSite"), False), "mar": mar, "d1": d1,
            "comp": bool(d1 and abs(mar) <= COMP_MARGIN), "tm": tm,
            "bm": _fold(p["min"] for p in players if p["st"] == 0),
            "ns": ns, "n10": sum(1 for p in players if p["min"] >= 10), "np": len(players),
            "qok": bool(ns == 5 and tm >= 195),
            "pl": [[p["id"], p["st"], p["min"], p["nm"]] for p in players],
        })
    return out


def continuity_runs(receipts):
    """data/cbb/roster_continuity_snapshots.json -> run-length rows for stage B.

    Drops any receipt whose values sum to 1 or less (the all-zero receipt of
    2026-12-03T06:59Z) and merges consecutive receipts with one sha256. A
    version that returns after a different one starts a new run, so a revert
    is kept.
    """
    good = sorted((r for r in receipts if _fold(r["teams"].values()) > 1), key=lambda r: r["fetched_at"])
    runs = []
    for r in good:
        if runs and runs[-1]["sha"] == r["sha256"]:
            runs[-1]["fl"] = r["fetched_at"]
            runs[-1]["nr"] += 1
        else:
            runs.append({"src": "snap", "f": r["fetched_at"], "fl": r["fetched_at"], "nr": 1,
                         "sha": r["sha256"], "teams": r["teams"]})
    return runs


# ----------------------------------------------------------------- stage B

def _team_state(hist, min_all, min_comp):
    comp = [x for x in hist if x["comp"]]
    ng, ngc = len(hist), len(comp)
    return {
        "ng": ng, "ngc": ngc,
        "bsh": r4(_fold(x["bm"] for x in hist) / _fold(x["tm"] for x in hist)) if ng >= min_all else None,
        "bshc": r4(_fold(x["bm"] for x in comp) / _fold(x["tm"] for x in comp)) if ngc >= min_comp else None,
        "n10": r4(_mean(x["n10"] for x in hist)) if ng >= min_all else None,
        "n10c": r4(_mean(x["n10"] for x in comp)) if ngc >= min_comp else None,
        "bsh5": (r4(_fold(x["bm"] for x in hist[-5:]) / _fold(x["tm"] for x in hist[-5:]))
                 if ng >= min_all else None),
    }


def stage_b(rows):
    """Mixed rows (stage A history, targets `tg: 1`, `src` snap / csv / sched) -> as-of rows.

    Every feature uses games on a strictly earlier slate than the row's own.
    """
    versions = sorted((r for r in rows if r.get("src") == "snap"), key=lambda r: r["f"])
    prior_min = {r["t"]: r["pm"] for r in rows if r.get("src") == "csv"}
    main = [r for r in rows if r.get("src") is None]
    hist = [r for r in main if (r.get("tg") or 0) == 0]
    have = {r["g"] for r in hist}
    season_start = {}
    for r in hist:
        season_start[r["sport"]] = min(season_start.get(r["sport"], r["slate"]), r["slate"])
    sched = {}
    for r in rows:
        if r.get("src") == "sched":
            for side in ("h", "a"):
                sched.setdefault(r["sport"] + "|" + r[side], []).append((r["slate"], r["g"]))
    player_hist = {}
    for r in hist:
        if r["sport"] == "nba":
            for p in r["pl"]:
                player_hist.setdefault(p[0], []).append((r["slate"], r["ab"], p[1], p[2]))
    for k in player_hist:
        player_hist[k].sort(key=lambda x: x[0])
    team_hist = {}
    for r in hist:
        team_hist.setdefault(r["sport"] + "|" + r["t"], []).append(r)
    for k in team_hist:
        team_hist[k].sort(key=lambda r: r["dt"])

    out = []
    for c in main:
        min_all, min_comp = MIN_HISTORY[c["sport"]]
        key = c["sport"] + "|" + c["t"]
        h = [x for x in team_hist.get(key, []) if x["slate"] < c["slate"] and x["qok"]]
        a = _team_state(h, min_all, min_comp)
        ldt = h[-1]["dt"] if h else None
        start = season_start.get(c["sport"], "0")
        a["ldt"] = ldt
        a["lag"] = None if ldt is None else r4((_ts(c["dt"]) - _ts(ldt)) / 86400)
        a["miss"] = sum(1 for s, g in sched.get(key, []) if start <= s < c["slate"] and g not in have)
        v = None
        if c["sport"] == "ncaab":
            usable = [x for x in versions if x["f"] < c["slate"] + CONTINUITY_CUT]
            v = usable[-1] if usable else None
        row = {k: val for k, val in c.items() if k != "pl"}
        row["a"] = a
        is_cbb = c["sport"] == "ncaab"
        row["pm_ok"] = (prior_min.get(c["t"], 0) >= D1_PRIOR_MIN) if is_cbb else None
        row["opp_pm_ok"] = (prior_min.get(c["opp"], 0) >= D1_PRIOR_MIN) if is_cbb else None
        row["cont"] = (None if (not is_cbb or v is None or prior_min.get(c["t"], 0) < D1_PRIOR_MIN)
                       else r4(v["teams"].get(c["t"])))
        row["cv"] = v["f"] if v else None
        row["cvl"] = v["fl"] if v else None
        if c["sport"] == "nba":
            ps = []
            for p in c["pl"]:
                ph = [x for x in player_hist.get(p[0], []) if x[0] < c["slate"]]
                pn, last = len(ph), ph[-10:]
                ps.append({
                    "id": p[0], "nm": p[3], "st": p[1], "min": p[2],
                    "inj": p[4] if len(p) > 4 else None, "pn": pn,
                    "mm10": r4(_mean(x[3] for x in last)) if pn >= MIN_PLAYER_GAMES else None,
                    "sr10": r4(_mean(x[2] for x in last)) if pn >= MIN_PLAYER_GAMES else None,
                    "lt": ph[-1][1] if pn else None, "ls": ph[-1][0] if pn else None,
                })
            row["ps"] = ps
        else:
            row["ps"] = None
        out.append(row)
    return out


# ----------------------------------------------------------------- stage C

def _tstat(r):
    if r is None:
        return "NO_ROW"
    a = r["a"]
    if a["ng"] == 0:
        return "NO_HISTORY"
    if a["bshc"] is None or a["ng"] < MIN_HISTORY[r["sport"]][0]:
        return "THIN_SAMPLE"
    if (a["lag"] or 0) > STALE_DAYS or (a["miss"] / (a["ng"] + a["miss"])) > MISS_SHARE:
        return "OK_STALE"
    return "OK"


def _tfeat(r):
    if r is None:
        return None
    a = r["a"]
    return {"team_id": r["t"], "team": r["ab"], "status": _tstat(r), "bench_share_comp": a["bshc"],
            "bench_share_raw": a["bsh"], "bench_share_last5": a["bsh5"], "n10_comp": a["n10c"],
            "bench_games": a["ng"], "bench_comp_games": a["ngc"], "days_since_last": a["lag"],
            "missing_games": a["miss"], "source_max_game_utc": a["ldt"],
            "roster_continuity": r["cont"], "d1_prior_minutes_ok": r["pm_ok"]}


def _deep(r):
    return bool(r is not None and r["sport"] == "nba" and r["a"]["bshc"] is not None
                and r["a"]["ng"] >= 5 and r["a"]["bshc"] >= DEEP_BENCH)


def _leak_ok(r):
    if r is None:
        return True
    return bool((r["a"]["ldt"] is None or r["a"]["ldt"] < r["dt"]) and (r["cv"] is None or r["cv"] < r["dt"]))


def stage_c(stage_b_rows):
    """Target rows of stage B -> shadow rows (one per game, one per NBA player)."""
    targets = [r for r in stage_b_rows if r.get("tg") == 1]
    by_key = {r["g"] + "|" + r["t"]: r for r in targets}
    out = []
    for r in targets:
        o = by_key.get(r["g"] + "|" + r["opp"])
        st = _tstat(r)
        base = {"schema": SCHEMA, "feed": FEED, "sport": r["sport"].upper(), "shadow_only": True,
                "slate": r["slate"], "game_id": r["g"], "tip_utc": r["dt"],
                "asof_utc": _or(r.get("fc"), r.get("cvl"), r["a"]["ldt"])}
        if r["ha"] == "home":
            ocont = o["cont"] if o else None
            cmin = (min(r["cont"], ocont)
                    if r["sport"] == "ncaab" and r["cont"] is not None and ocont is not None else None)
            ost = _tstat(o)
            if r["sport"] == "ncaab" and not (r["pm_ok"] and bool(o and o["pm_ok"])):
                status = "NON_D1_PAIR"
            elif r["sport"] == "ncaab" and cmin is None:
                status = "NO_CONTINUITY"
            else:
                status = next((s for s in ("NO_HISTORY", "THIN_SAMPLE", "OK_STALE") if s in (st, ost)), "OK")
            hi = cmin is not None and cmin >= HI_CONT
            flags = []
            if hi:
                flags.append("HI_CONTINUITY_PAIR")
            if _deep(r) and _deep(o):
                flags.append("BOTH_DEEP_BENCH")
            if st == "OK_STALE" or ost == "OK_STALE":
                flags.append("STALE_TEAM_WINDOW")
            row = dict(base)
            row.update({"scope": "game", "leak_ok": _leak_ok(r) and _leak_ok(o), "neutral": r["neutral"],
                        "home": _tfeat(r), "away": _tfeat(o), "continuity_min": cmin,
                        "continuity_version_ts": r["cv"], "continuity_last_seen_ts": r["cvl"],
                        "status": status, "flags": flags,
                        "applies_to": ["total:yes_over"] if hi else [],
                        "prob_adjustment": 0, "consumer": dict(CONSUMER)})
            out.append(row)
        for p in r.get("ps") or []:
            star = p["mm10"] is not None and p["mm10"] >= STAR_MIN
            dp = _deep(r)
            inj = (p["inj"] or "").lower()
            flags = []
            if dp:
                flags.append("DEEP_BENCH_TEAM")
            if star:
                flags.append("STAR_MIN30")
            if dp and star:
                flags.append("DEEP_BENCH_STAR_FLOOR")
            if st == "OK_STALE":
                flags.append("STALE_TEAM_WINDOW")
            if p["pn"] < MIN_PLAYER_GAMES:
                flags.append("PLAYER_THIN")
            if p["lt"] is not None and p["lt"] != r["ab"]:
                flags.append("TEAM_CHANGED")
            if inj.startswith("out"):
                flags.append("LISTED_OUT")
            elif re.search("doubt|question|day|game", inj):
                flags.append("LISTED_UNCERTAIN")
            if st in ("NO_HISTORY", "THIN_SAMPLE"):
                status = st
            elif p["pn"] < MIN_PLAYER_GAMES:
                status = "THIN_SAMPLE"
            else:
                status = st
            a = r["a"]
            row = dict(base)
            row.update({
                "scope": "player", "leak_ok": _leak_ok(r), "team": r["ab"], "opp": r["oab"],
                "home_away": r["ha"], "player_id": p["id"], "player": p["nm"],
                "name_key": name_key(p["nm"]), "inj_status": p["inj"], "proj_min": r4(p["min"]),
                "status": status, "flags": flags,
                "applies_to": ["player_points:yes", "player_rebounds:yes"] if (dp and star) else [],
                "prob_adjustment": 0,
                "shadow_logodds_delta": SHADOW_LOGODDS_DELTA if (dp and star) else None,
                "features": {"bench_share_comp": a["bshc"], "bench_share_raw": a["bsh"],
                             "bench_share_last5": a["bsh5"], "n10_comp": a["n10c"],
                             "bench_games": a["ng"], "bench_comp_games": a["ngc"],
                             "days_since_last": a["lag"], "missing_games": a["miss"],
                             "source_max_game_utc": a["ldt"], "player_games": p["pn"],
                             "player_min10": p["mm10"], "player_start_rate10": p["sr10"],
                             "player_last_team": p["lt"], "player_last_slate": p["ls"]},
                "opp_ctx": (None if o is None else {"bench_share_comp": o["a"]["bshc"],
                                                    "bench_games": o["a"]["ng"],
                                                    "days_since_last": o["a"]["lag"]}),
                "consumer": dict(CONSUMER)})
            out.append(row)
    return out


# ----------------------------------------------------------------- stage D

def stage_d(stage_a_rows, legs):
    """Graded NBA player legs -> post-mortem rows.

    The pre-game part (T, P, deep, star, flag_a) uses slates before the leg's
    `sd`. The `real` part and the tags built from it use the leg's own game
    and are outcomes: never feed them back as features.
    """
    hist = [r for r in stage_a_rows if r.get("L") is None and r.get("sport") == "nba"]
    team_hist, player_hist, names, tg = {}, {}, {}, {}
    for r in hist:
        team_hist.setdefault(r["ab"], []).append(r)
        tg[r["g"] + "|" + r["ab"]] = r
        for p in r["pl"]:
            player_hist.setdefault(p[0], []).append((r["slate"], r["ab"], p[1], p[2], r["g"]))
            names.setdefault(name_key(p[3]), set()).add(p[0])
    for k in team_hist:
        team_hist[k].sort(key=lambda r: r["dt"])
    for k in player_hist:
        player_hist[k].sort(key=lambda x: x[0])
    unique_name = {k: next(iter(v)) for k, v in names.items() if len(v) == 1}

    out = []
    for leg in legs:
        pid = leg.get("id") or unique_name.get(name_key(leg.get("nm")))
        allg = player_hist.get(pid, []) if pid else []
        ph = [x for x in allg if x[0] < leg["sd"]]
        pn, last = len(ph), ph[-10:]
        tm = ph[-1][1] if pn else None
        T = None
        if tm is not None:
            h = [x for x in team_hist.get(tm, []) if x["slate"] < leg["sd"] and x["qok"]]
            s = _team_state(h, 5, 3)
            T = {"ng": s["ng"], "ngc": s["ngc"], "bsh": s["bsh"], "bshc": s["bshc"], "n10c": s["n10c"],
                 "ls": h[-1]["slate"] if h else None}
        now = next((x for x in allg if x[0] == leg["sd"]), None)
        g = tg.get(now[4] + "|" + now[1]) if now else None
        P = {"pn": pn,
             "mm10": r4(_mean(x[3] for x in last)) if pn >= MIN_PLAYER_GAMES else None,
             "sr10": r4(_mean(x[2] for x in last)) if pn >= MIN_PLAYER_GAMES else None}
        deep = bool(T is not None and T["bshc"] is not None and T["ng"] >= 5 and T["bshc"] >= DEEP_BENCH)
        star = bool(P["mm10"] is not None and P["mm10"] >= STAR_MIN)
        mk = leg.get("side") == "yes" and leg.get("stat") in ("pts", "reb")
        real = None
        if now is not None:
            real = {"min": now[3], "st": now[2],
                    "absh": r4(g["bm"] / g["tm"]) if g else None,
                    "mar": g["mar"] if g else None, "comp": g["comp"] if g else None}
        short = bool(real is not None and P["mm10"] is not None and real["min"] <= P["mm10"] - SHORT_MIN)
        blow = bool(real is not None and real["comp"] is False)
        tags = []
        if mk and deep and star:
            tags.append("DEEP_BENCH_STAR_FLOOR")
        if deep:
            tags.append("DEEP_BENCH_TEAM")
        if short:
            tags.append("MINUTES_SHORT")
        if blow:
            tags.append("BLOWOUT")
        if (real is not None and real["absh"] is not None and T is not None and T["bshc"] is not None
                and real["absh"] >= T["bshc"] + RAN_DEEP):
            tags.append("BENCH_RAN_DEEP")
        if real is None:
            tags.append("NO_BOX")
        if leg.get("y") != 0:
            cause = None
        elif real is None:
            cause = "unknown"
        elif leg.get("side") != "yes":
            cause = "no_side"
        elif short and blow:
            cause = "minutes_blowout"
        elif short:
            cause = "minutes_other"
        else:
            cause = "rate"
        row = dict(leg)
        row.update({"schema": PM_SCHEMA, "pid": pid or None, "tm": tm, "T": T, "P": P,
                    "known": bool(T is not None and T["bshc"] is not None and T["ng"] >= 5
                                  and P["mm10"] is not None),
                    "deep": deep, "star": star, "flag_a": bool(mk and deep and star),
                    "real": real, "tags": tags, "cause": cause})
        out.append(row)
    return out


# ------------------------------------------------- validator and read side

def validate_row(row):
    """Return a list of problems with one stage C row (empty list = valid)."""
    bad = []
    if row.get("schema") != SCHEMA:
        bad.append("schema")
    if row.get("shadow_only") is not True:
        bad.append("shadow_only must be true")
    if row.get("prob_adjustment") != 0:
        bad.append("prob_adjustment must be 0")
    if row.get("leak_ok") is not True:
        bad.append("leak_ok is false: a source is not older than tip")
    if row.get("scope") not in ("player", "game"):
        bad.append("scope")
    if row.get("status") not in STATUSES:
        bad.append("status")
    allowed = PLAYER_FLAGS if row.get("scope") == "player" else GAME_FLAGS
    if not set(row.get("flags") or []) <= allowed:
        bad.append("unknown flag")
    if row.get("consumer") != CONSUMER:
        bad.append("consumer")
    for k in ("slate", "game_id", "tip_utc", "sport"):
        if not row.get(k):
            bad.append("missing " + k)
    if row.get("scope") == "player":
        if not row.get("player_id") or "features" not in row:
            bad.append("player fields")
        want = "DEEP_BENCH_STAR_FLOOR" in (row.get("flags") or [])
        if bool(row.get("applies_to")) != want:
            bad.append("applies_to does not match the flag")
    return bad


def index_rows(rows):
    """Lookup tables for the builders and the audit."""
    idx = {"player": {}, "name": {}, "game": {}}
    dup = set()
    for r in rows:
        if r["scope"] == "game":
            idx["game"][r["game_id"]] = r
            continue
        idx["player"][(r["game_id"], r["player_id"])] = r
        k = (r["slate"], r["name_key"])
        if k in idx["name"]:
            dup.add(k)
        idx["name"][k] = r
    for k in dup:
        del idx["name"][k]
    return idx


def annotate_leg(idx, market, side, game_id=None, player_id=None, slate=None, player_name=None):
    """What the pre-bet audit logs for one candidate leg.

    market/side use the row's own vocabulary: ("player_points", "yes"),
    ("player_rebounds", "yes"), ("total", "yes_over"). A *PROT ticker maps to
    the same market as its plain twin. Never returns a probability.
    """
    row = None
    if player_id is not None and game_id is not None:
        row = idx["player"].get((game_id, player_id))
    if row is None and player_name is not None and slate is not None:
        row = idx["name"].get((slate, name_key(player_name)))
    if row is None and player_id is None and player_name is None and game_id is not None:
        row = idx["game"].get(game_id)
    if row is None:
        return {"found": False, "applies": False, "flags": [], "status": None, "prob_adjustment": 0}
    applies = (market + ":" + side) in row["applies_to"]
    return {"found": True, "applies": applies, "flags": row["flags"], "status": row["status"],
            "prob_adjustment": 0,
            "shadow_logodds_delta": row.get("shadow_logodds_delta") if applies else None}


def swap_pool(rows, slate, exclude_player_ids=()):
    """Different-player replacements for a flagged star floor, for use only if
    the flag is ever promoted. Stars on teams that are not deep-bench, not
    listed out or uncertain, with a full window. It never proposes a tighter
    rung on the flagged player: the standing rule is to change player.
    """
    skip = set(exclude_player_ids)
    block = {"DEEP_BENCH_TEAM", "LISTED_OUT", "LISTED_UNCERTAIN", "PLAYER_THIN", "TEAM_CHANGED"}
    pool = [r for r in rows
            if r["scope"] == "player" and r["slate"] == slate and r["player_id"] not in skip
            and "STAR_MIN30" in r["flags"] and not (block & set(r["flags"]))
            and r["status"] in ("OK", "OK_STALE")]
    return sorted(pool, key=lambda r: (-r["features"]["player_min10"], r["player_id"]))


# --------------------------------------------------------------------- CLI

def _read_jsonl(path):
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _selftest(tests_dir):
    d = Path(tests_dir)
    a = [row for s in _read_jsonl(d / "fixture_summaries.json") for row in stage_a(s)]
    assert a == _read_jsonl(d / "out_stage_a.jsonl"), "stage A differs from the jq output"
    b = stage_b(_read_jsonl(d / "fixture_stage_a_rows.jsonl") + _read_jsonl(d / "fixture_inputs_b.jsonl"))
    assert b == _read_jsonl(d / "out_stage_b.jsonl"), "stage B differs from the jq output"
    c = stage_c(b)
    assert c == _read_jsonl(d / "out_stage_c.jsonl"), "stage C differs from the jq output"
    assert all(not validate_row(r) for r in c), "a stage C row fails validation"
    dd = stage_d(_read_jsonl(d / "fixture_stage_a_rows.jsonl"), _read_jsonl(d / "fixture_legs.jsonl"))
    assert dd == _read_jsonl(d / "out_stage_d.jsonl"), "stage D differs from the jq output"
    print("selftest passed: stages A-D equal the jq outputs")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--selftest", metavar="TESTS_DIR")
    ap.add_argument("--stage", choices=["a", "b", "c", "d"])
    ap.add_argument("--inputs", nargs="*", default=[], help="JSON or JSONL files, in the README order")
    ap.add_argument("--legs", help="stage d only: normalised leg JSONL")
    ap.add_argument("--out", help="write JSONL here instead of stdout")
    args = ap.parse_args(argv)
    if args.selftest:
        _selftest(args.selftest)
        return 0
    rows = [r for p in args.inputs for r in _read_jsonl(p)]
    if args.stage == "a":
        res = [row for s in rows for row in stage_a(s)]
    elif args.stage == "b":
        res = stage_b(rows)
    elif args.stage == "c":
        res = stage_c(rows)
        problems = [(r.get("game_id"), validate_row(r)) for r in res if validate_row(r)]
        if problems:
            print("validation failed: %r" % problems[:5], file=sys.stderr)
            return 2
    elif args.stage == "d":
        res = stage_d(rows, _read_jsonl(args.legs))
    else:
        ap.error("give --selftest or --stage")
    sink = open(args.out, "w") if args.out else sys.stdout
    for r in res:
        sink.write(json.dumps(r, separators=(",", ":")) + "\n")
    if args.out:
        sink.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
