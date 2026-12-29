#!/usr/bin/env python3
"""CLA-300 availability / void-risk overlay: Python port of the jq stages.

NOT EXECUTED. Python is refused in the research runner that produced this
file, so every number in the CLA-300 report came from the jq stage programs
saved beside it (stage_*.jq). This port mirrors those programs line by line
and test_cla300_availability.py asserts equality with the jq-produced
fixtures under tests/. Run the tests before any use.

Research / shadow only: every output row carries action "none" and
stake_usd 0. Nothing here places orders, sends RFQs or opens a database.

Stages
  l1b  label_row      slim ESPN injury row -> label row (team code, key, tier)
  l2   asof_avail     label rows + v3 shadow rows -> rows with .avail
  b4   overlay_v4     row with .avail -> cla300.source_status.v4
  f    swap_plan      v4 candidate rows (one slate) -> cla300.swap_plan.v1
  c4   player_board   v4 rows -> cla300.player_status.v2
  d4   ticket_rollup  v4 ticket-leg rows -> cla300.ticket_status.v2
"""
import argparse
import calendar
import json
import math
import re
import sys
import time

SNAP_MAX_AGE_MIN = 180
FRESH_NOTE_SECONDS = 86400
MID_TOLERANCE = 0.005

# Frozen 2026-12-27 on Dec 3-25 player-games, estimator (voids + 20*base)/(n + 20),
# base 34/1489. OUT_OLD and DTD_OTHER rest on one player-game each and take the
# tracker-listed value by rule.
VOID_TABLE_V2 = {
    "OUT": 0.4416, "QUESTIONABLE_FRESH": 0.2364, "QUESTIONABLE_OLD": 0.0134,
    "PROBABLE": 0.0176, "NOT_LISTED": 0.0072, "DTD_OTHER": 0.276, "OUT_OLD": 0.276,
    "TRK_DAY_TO_DAY": 0.276, "TRK_QUESTIONABLE": 0.0792, "TRK_NOT_LISTED": 0.0099,
    "TRK_OTHER_LISTED": 0.276,
}
SHOULD_CELLS = ("QUESTIONABLE_FRESH", "OUT_OLD", "DTD_OTHER", "TRK_DAY_TO_DAY",
                "TRK_QUESTIONABLE", "TRK_OTHER_LISTED")

TEAM_CODES = {
    "Atlanta Hawks": "ATL", "Boston Celtics": "BOS", "Brooklyn Nets": "BKN",
    "Charlotte Hornets": "CHA", "Chicago Bulls": "CHI", "Cleveland Cavaliers": "CLE",
    "Dallas Mavericks": "DAL", "Denver Nuggets": "DEN", "Detroit Pistons": "DET",
    "Golden State Warriors": "GSW", "Houston Rockets": "HOU", "Indiana Pacers": "IND",
    "LA Clippers": "LAC", "Los Angeles Lakers": "LAL", "Memphis Grizzlies": "MEM",
    "Miami Heat": "MIA", "Milwaukee Bucks": "MIL", "Minnesota Timberwolves": "MIN",
    "New Orleans Pelicans": "NOP", "New York Knicks": "NYK", "Oklahoma City Thunder": "OKC",
    "Orlando Magic": "ORL", "Philadelphia 76ers": "PHI", "Phoenix Suns": "PHX",
    "Portland Trail Blazers": "POR", "Sacramento Kings": "SAC", "San Antonio Spurs": "SAS",
    "Toronto Raptors": "TOR", "Utah Jazz": "UTA", "Washington Wizards": "WAS",
}
NAME_SUFFIXES = ("JR", "SR", "II", "III", "IV")

RE_OUT = re.compile(
    "ruled out|won.t play|will not play|is out for|out for |will miss|sidelined|will sit|"
    "is expected to miss|re-evaluated|out indefinitely|remains out|not expected to play|unavailable")
RE_DOUBTFUL = re.compile("doubtful")
RE_QUESTIONABLE = re.compile("questionable|game-time|uncertain")
RE_PROBABLE = re.compile(
    "probable|available|will play|expected to play|will return|will start|cleared|"
    "off the bench|good to go|will be active")
RE_POS_SUFFIX = re.compile("(PG|SG|SF|PF)$")


# ---------------------------------------------------------------- jq helpers
def jq_round(x):
    """jq round: half away from zero. Never use Python round here."""
    if x is None:
        return None
    r = math.floor(abs(x) + 0.5)
    return int(r if x >= 0 else -r)


def r4(x):
    return jq_round(x * 10000) / 10000


def alt(v, default):
    """jq `v // default`: replaces null and false only, keeps 0."""
    return default if v is None or v is False else v


def jq_key(v):
    """Ordering used by jq sort/group_by/max: null < false < true < numbers < strings < arrays."""
    if v is None:
        return (0, 0)
    if v is False:
        return (1, 0)
    if v is True:
        return (2, 0)
    if isinstance(v, (int, float)):
        return (3, v)
    if isinstance(v, str):
        return (4, v)
    return (5, tuple(jq_key(i) for i in v))


def group_by(rows, keyf):
    """jq group_by: groups sorted by key, input order kept inside a group."""
    out, last = [], object()
    for r in sorted(rows, key=lambda r: jq_key(keyf(r))):
        k = jq_key(keyf(r))
        if not out or k != last:
            out.append([])
            last = k
        out[-1].append(r)
    return out


def jq_max(vals):
    best = None
    for v in vals:
        if best is None or jq_key(v) >= jq_key(best):
            best = v
    return best


def max_by(rows, keyf):
    """jq max_by: the LAST of tied maxima."""
    best = None
    for r in rows:
        if best is None or jq_key(keyf(r)) >= jq_key(keyf(best)):
            best = r
    return best


def ascii_upcase(s):
    return "".join(chr(ord(c) - 32) if "a" <= c <= "z" else c for c in s)


def ascii_downcase(s):
    return "".join(chr(ord(c) + 32) if "A" <= c <= "Z" else c for c in s)


def epoch(iso):
    """'2026-12-20T23:00:00Z' -> epoch seconds (jq fromdateiso8601)."""
    return calendar.timegm(time.strptime(iso, "%Y-%m-%dT%H:%M:%SZ"))


def todate(t):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))


# ---------------------------------------------------------------- stage L1b
def name_key(full):
    """First initial + remaining name tokens, letters only, generational suffix dropped."""
    s = re.sub("[^A-Z ]", "", ascii_upcase(full))
    words = [w for w in s.split(" ") if len(w) > 0 and w not in NAME_SUFFIXES]
    if not words:
        return ""
    return words[0][0:1] + "".join(words[1:])


def tier_from_note(st, sc):
    c = ascii_downcase(sc or "")
    if st == "Suspension":
        return "OUT"
    if RE_OUT.search(c):
        return "OUT"
    if RE_DOUBTFUL.search(c):
        return "DOUBTFUL"
    if RE_QUESTIONABLE.search(c):
        return "QUESTIONABLE"
    if RE_PROBABLE.search(c):
        return "PROBABLE"
    if st == "Out":
        return "OUT"
    return "DTD_OTHER"


def label_row(raw, sport="nba"):
    full = (raw.get("fn") or "") + " " + (raw.get("ln") or "")
    dt = raw.get("dt")
    return {
        "lab": 1, "sport": sport, "ts": epoch(raw["ts"]),
        "team": TEAM_CODES.get(raw.get("tm"), "UNK"),
        "key": name_key(full), "name": full,
        "st": raw.get("st"), "fs": raw.get("fs"),
        "note_t": None if dt is None else epoch(dt[0:16] + ":00Z"),
        "tier": tier_from_note(raw.get("st"), raw.get("sc")),
    }


def label_rows(raws, sport="nba"):
    return [label_row(r, sport) for r in raws]


# ---------------------------------------------------------------- stage L2
def build_snapshots(labels):
    """-> (snapshots sorted by time, set of sports that have a label source)."""
    by_ts, sports = {}, set()
    for r in labels:
        by_ts.setdefault(r["ts"], {})[r["sport"] + "|" + r["team"] + "|" + r["key"]] = {
            "tier": r.get("tier"), "st": r.get("st"), "fs": r.get("fs"), "note_t": r.get("note_t")}
        sports.add(r["sport"])
    snaps = [{"t": t, "m": m} for t, m in sorted(by_ts.items())]
    return snaps, sports


def avail_for(row, snaps, sports):
    if row.get("player_key") is None or row.get("asof_utc") is None or row.get("sport") not in sports:
        return None
    T = epoch(row["asof_utc"])
    tok = row["player_key"].split("-")[1]
    tm, k = tok[0:3], re.sub("[0-9]", "", tok[3:])
    s = None
    for snap in snaps:            # sorted ascending: keep the last one at or before T
        if snap["t"] <= T:
            s = snap
    if s is None:
        return {"src": "espn_snapshot", "snap_utc": None, "snap_age_min": None,
                "tier": None, "note_age_h": None, "fresh": None}
    pre = row["sport"] + "|" + tm + "|"
    e = s["m"].get(pre + k) or s["m"].get(pre + RE_POS_SUFFIX.sub("", k))
    nt = None if e is None else e.get("note_t")
    return {
        "src": "espn_snapshot", "snap_utc": todate(s["t"]),
        "snap_age_min": jq_round((T - s["t"]) / 60),
        "tier": "NOT_LISTED" if e is None else e["tier"],
        "note_age_h": None if nt is None else jq_round((T - nt) / 360) / 10,
        "fresh": None if nt is None else (T - nt) < FRESH_NOTE_SECONDS,
    }


def asof_avail(labels, rows):
    snaps, sports = build_snapshots(labels)
    out = []
    for row in rows:
        r = dict(row)
        r["avail"] = avail_for(row, snaps, sports)
        out.append(r)
    return out


# ---------------------------------------------------------------- stage B4
def void_cell(row):
    a = row.get("avail")
    use = (a is not None and a.get("tier") is not None and a.get("snap_age_min") is not None
           and a["snap_age_min"] <= SNAP_MAX_AGE_MIN)
    if use:
        t = a["tier"]
        if t in ("OUT", "DOUBTFUL"):
            return use, ("OUT_OLD" if a.get("fresh") is False else "OUT")
        if t == "QUESTIONABLE":
            return use, ("QUESTIONABLE_OLD" if a.get("fresh") is False else "QUESTIONABLE_FRESH")
        return use, t
    inj = row.get("inj_label")
    if inj is None:
        return use, None
    return use, {"Not listed": "TRK_NOT_LISTED", "Day-To-Day": "TRK_DAY_TO_DAY",
                 "Questionable": "TRK_QUESTIONABLE"}.get(inj, "TRK_OTHER_LISTED")


def overlay_v4(row):
    a = row.get("avail")
    use, cell = void_cell(row)
    pri = "must" if cell == "OUT" else ("should" if cell in SHOULD_CELLS else "none")
    flags = [f for f in alt(row.get("flags"), []) if f != "VOID_RISK_INJ"]
    flags += ["VOID_RISK_OUT"] if pri == "must" else (["VOID_RISK_INJ"] if pri == "should" else [])
    status = "RED" if "PHASE_LIVE_NO_LIVE_P" in flags else ("AMBER" if flags else "GREEN")
    if status == "RED":
        audit = "BLOCK"
    elif "VOID_RISK_OUT" in flags or "VOID_RISK_INJ" in flags or "PHASE_TIPPING" in flags:
        audit = "FLAG"
    elif status == "AMBER":
        audit = "UNVERIFIED"
    else:
        audit = "PASS"
    cls = row.get("cls")
    if status == "RED":
        hint = "exclude"
    elif pri != "none" and cls in ("floor", "ceil"):
        hint = "swap_player"
    elif audit == "UNVERIFIED":
        hint = "unverified"
    else:
        hint = "ok"
    out = {k: v for k, v in row.items() if k != "avail"}
    out.update({
        "schema": "cla300.source_status.v4",
        "avail_src": "espn_snapshot" if use else ("tracker_label" if cell is not None else None),
        "avail_tier": None if a is None else a.get("tier"),
        "avail_fresh": None if a is None else a.get("fresh"),
        "avail_note_age_h": None if a is None else a.get("note_age_h"),
        "avail_snap_utc": None if a is None else a.get("snap_utc"),
        "avail_snap_age_min": None if a is None else a.get("snap_age_min"),
        "void_cell": cell,
        "void_p": None if cell is None else VOID_TABLE_V2.get(cell),
        "swap_priority": pri,
        "prot_exit_cover": (row.get("prot") is True and cls == "floor"),
        "flags": flags, "status": status, "audit_check": audit, "builder_hint": hint,
        "p_use": None if status == "RED" else row.get("p_ref"),
    })
    return out


# ---------------------------------------------------------------- stage F
def series_of(row):
    return row["ticker"].split("-")[0].replace("PROT", "", 1)


def swap_plan(rows):
    """One plan row per flagged (or rung-capped) prop leg. Never proposes the same player."""
    out = []
    for x in rows:
        if not ((x.get("swap_priority") in ("must", "should") or x.get("rung_capped") is True)
                and x.get("p_ref") is not None and x.get("cls") in ("floor", "ceil")):
            continue
        pool = [r for r in rows
                if r.get("asof_utc") == x.get("asof_utc") and r.get("sport") == x.get("sport")
                and r.get("cls") == x.get("cls") and r.get("player_key") is not None
                and r.get("player_key") != x.get("player_key") and r.get("status") == "GREEN"
                and r.get("phase") == "pre" and r.get("capped") is not True
                and r.get("p_ref") is not None and r["p_ref"] >= (x["p_ref"] - MID_TOLERANCE)]
        p1 = [r for r in pool if series_of(r) == series_of(x)]
        lvl, cands = (1, p1) if p1 else ((2, pool) if pool else (None, []))
        ranked = sorted(cands, key=lambda r: (abs(r["p_ref"] - x["p_ref"]), alt(r.get("width"), 1), r["leg"]))
        s = ranked[0] if ranked else None
        out.append({
            "schema": "cla300.swap_plan.v1", "asof_utc": x.get("asof_utc"), "slate": x.get("slate"),
            "sport": x.get("sport"), "leg": x.get("leg"), "player_key": x.get("player_key"),
            "player": x.get("player"), "cls": x.get("cls"), "series": series_of(x),
            "p_ref": x.get("p_ref"), "void_cell": x.get("void_cell"), "void_p": x.get("void_p"),
            "swap_priority": x.get("swap_priority"),
            "swap_reason": "rung_capped" if x.get("rung_capped") is True else "void_risk",
            "swap_leg": None if s is None else s.get("leg"),
            "swap_player_key": None if s is None else s.get("player_key"),
            "swap_player": None if s is None else s.get("player"),
            "swap_level": lvl,
            "swap_p_ref": None if s is None else s.get("p_ref"),
            "d_mid": None if s is None else jq_round((s["p_ref"] - x["p_ref"]) * 10000) / 10000,
            "swap_void_p": None if s is None else s.get("void_p"),
            "swap_needs_prot_twin": x.get("cls") == "floor",
            "n_candidates": len(cands),
            "plan": "drop_leg" if s is None else "swap",
            "action": "none", "stake_usd": 0,
        })
    return out


# ---------------------------------------------------------------- stage C4
def player_board(rows):
    """Run on ONE as-of at a time: rows of a player are merged across as-of times."""
    out = []
    props = [r for r in rows if r.get("player_key") is not None]
    for g in group_by(props, lambda r: [r.get("sport"), r.get("player_key")]):
        h = g[0]
        any_red = any(r.get("status") == "RED" for r in g)
        any_amber = any(r.get("status") == "AMBER" for r in g)
        out.append({
            "schema": "cla300.player_status.v2", "asof_utc": h.get("asof_utc"), "slate": h.get("slate"),
            "sport": h.get("sport"), "player_key": h.get("player_key"), "player": h.get("player"),
            "team": h.get("team"), "game": h["ticker"].split("-")[1], "tip_utc": h.get("tip_utc"),
            "min_to_tip": h.get("min_to_tip"), "inj_label": h.get("inj_label"),
            "avail_src": h.get("avail_src"), "avail_tier": h.get("avail_tier"),
            "avail_fresh": h.get("avail_fresh"), "avail_note_age_h": h.get("avail_note_age_h"),
            "avail_snap_age_min": h.get("avail_snap_age_min"), "void_cell": h.get("void_cell"),
            "void_p": h.get("void_p"), "swap_priority": h.get("swap_priority"),
            "n_legs": len(g),
            "n_floor": sum(1 for r in g if r.get("cls") == "floor"),
            "n_ceil": sum(1 for r in g if r.get("cls") == "ceil"),
            "status": "RED" if any_red else ("AMBER" if any_amber else "GREEN"),
            "builder_hint": ("exclude" if any_red else
                             ("swap_player" if h.get("swap_priority") != "none" else h.get("builder_hint"))),
            "action": "none",
        })
    return out


# ---------------------------------------------------------------- stage D4
AUDIT_RANK = {"PASS": 0, "UNVERIFIED": 1, "FLAG": 2, "BLOCK": 3}


def ticket_rollup(rows):
    out = []
    legs = [r for r in rows if r.get("ticket") is not None]
    for L in group_by(legs, lambda r: r.get("ticket")):
        h = L[0]
        P = []
        for g in group_by([r for r in L if r.get("player_key") is not None], lambda r: r.get("player_key")):
            vps = [r.get("void_p") for r in g if r.get("void_p") is not None]
            pri = ("must" if any(r.get("swap_priority") == "must" for r in g) else
                   ("should" if any(r.get("swap_priority") == "should" for r in g) else "none"))
            P.append({"vp": max(vps) if vps else None, "pri": pri})
        n_must = sum(1 for p in P if p["pri"] == "must")
        not_prot = sum(1 for r in L if r.get("cls") == "floor" and not r.get("prot"))
        rf = []
        if h.get("venue") == "dabble" and len(L) != 16:
            rf.append("DABBLE_NOT_16")
        if h.get("venue") == "dabble" and n_must > 0:
            rf.append("DABBLE_OUT_PLAYER")
        if h.get("venue") == "kalshi" and not_prot > 0:
            rf.append("YES_PROP_NOT_PROT")
        if h.get("ticket_n_legs") is not None and h.get("ticket_n_legs") != len(L):
            rf.append("LEG_COUNT_MISMATCH")
        vp = [p["vp"] for p in P if p["vp"] is not None]
        p_no_void = 1
        for v in vp:
            p_no_void = p_no_void * (1 - v)
        n_red = sum(1 for r in L if r.get("status") == "RED")
        n_amber = sum(1 for r in L if r.get("status") == "AMBER")
        worst = max_by(L, lambda r: AUDIT_RANK.get(r.get("audit_check")))
        out.append({
            "schema": "cla300.ticket_status.v2", "ticket": h.get("ticket"),
            "ticket_tag": h.get("ticket_tag"), "venue": h.get("venue"),
            "slate": jq_max([r.get("slate") for r in L]),
            "asof_utc": jq_max([r.get("asof_utc") for r in L]),
            "n_legs": len(L), "n_legs_declared": h.get("ticket_n_legs"),
            "n_green": sum(1 for r in L if r.get("status") == "GREEN"),
            "n_amber": n_amber, "n_red": n_red,
            "n_unverified": sum(1 for r in L if r.get("audit_check") == "UNVERIFIED"),
            "n_players": len(P), "n_players_must_swap": n_must,
            "n_players_should_swap": sum(1 for p in P if p["pri"] == "should"),
            "n_players_void_p_unknown": sum(1 for p in P if p["vp"] is None),
            "exp_void_players": r4(sum(vp) if vp else 0),
            "p_no_void": r4(p_no_void),
            "n_yes_prop": sum(1 for r in L if r.get("cls") == "floor"),
            "n_yes_prop_not_prot": not_prot,
            "n_yes_prop_exit_covered": sum(1 for r in L if r.get("prot_exit_cover") is True),
            "sports": sorted(set(r.get("sport") for r in L), key=jq_key),
            "dabble_16_ok": (len(L) == 16) if h.get("venue") == "dabble" else None,
            "rule_flags": rf, "rule_check": "BLOCK" if rf else "PASS",
            "worst_status": "RED" if n_red > 0 else ("AMBER" if n_amber > 0 else "GREEN"),
            "audit_check": worst.get("audit_check"),
            "action": "none", "stake_usd": 0,
            "placed_stake_usd": h.get("placed_stake_usd"), "ticket_price": h.get("ticket_price"),
        })
    return out


# ---------------------------------------------------------------- void table
def fit_void_table(rows, k=20, warmup_dates=5):
    """Walk-forward void table. rows: {"d": slate date, "cell": str, "v": 0/1}, one per player-game.

    Returns (predictions, table). A date is predicted from strictly earlier dates only;
    the first `warmup_dates` dates only train. p = (voids + k*base) / (n + k).
    `table` is the state after the last date (the frozen table).
    """
    cells, tot_s, tot_n, preds = {}, 0, 0, []
    for i, g in enumerate(group_by(rows, lambda r: r["d"])):
        if i >= warmup_dates and tot_n > 0:
            base = tot_s / tot_n
            for r in g:
                c = cells.get(r["cell"], {"s": 0, "n": 0})
                p = (c["s"] + k * base) / (c["n"] + k)
                preds.append({"d": r["d"], "cell": r["cell"], "v": r["v"], "p": p,
                              "l0": (r["v"] - base) ** 2, "l1": (r["v"] - p) ** 2})
        for r in g:
            c = cells.setdefault(r["cell"], {"s": 0, "n": 0})
            c["s"] += r["v"]
            c["n"] += 1
            tot_s += r["v"]
            tot_n += 1
    base = tot_s / tot_n if tot_n else None
    table = {c: {"n": v["n"], "voids": v["s"],
                 "void_p": None if base is None else r4((v["s"] + k * base) / (v["n"] + k))}
             for c, v in cells.items()}
    return preds, table


# ---------------------------------------------------------------- CLI
def read_jsonl(path):
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def write_jsonl(path, rows):
    fh = sys.stdout if path in (None, "-") else open(path, "w", encoding="utf-8")
    for r in rows:
        fh.write(json.dumps(r, separators=(",", ":"), ensure_ascii=False) + "\n")
    if fh is not sys.stdout:
        fh.close()


def main(argv=None):
    ap = argparse.ArgumentParser(description="CLA-300 availability overlay (shadow only)")
    ap.add_argument("--stage", required=True, choices=["l1b", "l2", "b4", "f", "c4", "d4"])
    ap.add_argument("--in", dest="inp", nargs="+", required=True,
                    help="input JSONL; for l2 give the label file first, then the row file")
    ap.add_argument("--out", default="-")
    a = ap.parse_args(argv)
    if a.stage == "l1b":
        out = label_rows(read_jsonl(a.inp[0]))
    elif a.stage == "l2":
        if len(a.inp) != 2:
            ap.error("l2 needs two inputs: labels.jsonl rows.jsonl")
        out = asof_avail(read_jsonl(a.inp[0]), read_jsonl(a.inp[1]))
    elif a.stage == "b4":
        out = [overlay_v4(r) for r in read_jsonl(a.inp[0])]
    elif a.stage == "f":
        out = swap_plan(read_jsonl(a.inp[0]))
    elif a.stage == "c4":
        out = player_board(read_jsonl(a.inp[0]))
    else:
        out = ticket_rollup(read_jsonl(a.inp[0]))
    write_jsonl(a.out, out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
