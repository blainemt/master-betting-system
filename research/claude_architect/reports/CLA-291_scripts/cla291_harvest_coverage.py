#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CLA-291 harvest coverage prototype (research only, standard library only).

NOT EXECUTED. python3 is refused in the runner that wrote this file. Every
number in the CLA-291 report came from the jq stage programs saved beside this
file (stage_a ... stage_g). This module is a line-by-line port of those
programs; test_cla291_harvest_coverage.py asserts equality with the jq outputs
saved under fixtures/. Run the tests before trusting anything here.

What it does
  * audits the Reddit harvest by sport and by sport x leg class,
  * joins it to placed 0.90+ exposure and attributed dollars lost,
  * emits annotation-only shadow rows (probability shift 0, no veto),
  * ranks the unread high-signal threads,
  * replays the research-gap flag walk-forward (the flag is NOT a leg signal).

It never opens a database, never places bets, never writes outside the
research reports tree.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import tempfile
from datetime import date, timedelta

VERSION = "cla291-v1"
RUN_DATE_DEFAULT = "2026-12-27"
WINDOW_DAYS = 60
HI_SCORE = 12
CORE = ("nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb")
LEG_CLASSES = ("prot_floor", "std_floor", "no_ceiling", "tail_total", "spread", "moneyline")
PRIMARY = {"nba": "NBAanalytics", "nfl": "NFLstatheads", "nhl": "HockeyAnalytics",
           "ncaab": "CollegeBasketball", "ncaaf": "CFBAnalysis", "mlb": "Sabermetrics"}
RETAG = {"CFBAnalysis": "ncaaf", "hockeygoalies": "nhl", "collegehockey": "nhl",
         "mlb": "mlb", "EVbetting": "betting", "ParlayAPI": "betting"}
# Standing scope rule: six core sports only. A thread tagged with one of these
# maps to no sport even when its text names a core sport.
EXCLUDED_TAGS = frozenset(("soccer", "tennis", "mma"))

UNDER_MISS_SHARE = 0.05
UNDER_CER = 0.25
HYST_MISS_SHARE = 0.04
HYST_CER = 0.35
STALE_DAYS = 60
UNREAD_MIN = 20
MIN_TRAIN = 50

SPORT_PATTERNS = [
    ("nba", re.compile(r"\bnba\b")),
    ("nfl", re.compile(r"\bnfl\b")),
    ("nhl", re.compile(r"\bnhl\b|hockey")),
    ("mlb", re.compile(r"\bmlb\b|baseball")),
    ("ncaab", re.compile(r"college basketball|ncaab|\bcbb\b|march madness|kenpom")),
    ("ncaaf", re.compile(r"college football|\bcfb\b|ncaaf")),
]
FAM_PATTERNS = [
    ("prop", re.compile(r"rebound|assist|three-point|3-point|three point|threes|\b3pt|\b3pm|points prop|player points|player prop|\bprops?\b|\bppg\b|strikeout|shots on goal|\bsog\b|rushing yards|receiving yards|passing yards|points per game")),
    ("total", re.compile(r"over/under|over under|\bo/u\b|totals|game total|total points|total goals|total runs")),
    ("spread", re.compile(r"spread|\bats\b|point differential|margin of victory|handicap|puck line|run line")),
    ("moneyline", re.compile(r"moneyline|money line|win probability|win prob|\belo\b")),
]
# Longest prefixes first. KXNCAAWB (women) and everything else is out of scope.
SERIES_PREFIX = [("KXNCAAMB", "ncaab"), ("KXNCAAF", "ncaaf"), ("KXNBA", "nba"),
                 ("KXNFL", "nfl"), ("KXNHL", "nhl"), ("KXMLB", "mlb")]

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(HERE))))
DEFAULT_POSTS = os.path.join(REPO, "research", "discovery", "reddit_alpha", "posts.jsonl")
DEFAULT_STATE = os.path.join(REPO, "research", "discovery", "reddit_alpha", "state.json")
DEFAULT_PLACED = os.path.join(REPO, "research", "claude_architect", "reports", "CLA-103_scripts", "panel_plc.jsonl")
DEFAULT_TRACKED = os.path.join(REPO, "research", "claude_architect", "reports", "CLA-103_scripts", "panel_trk.jsonl")
DEFAULT_DEC26 = os.path.join(REPO, "research", "claude_architect", "reports", "CLA-173_scripts", "dec26.jsonl")
DEFAULT_LEDGER = os.path.join(REPO, "research", "loss_autopsy", "legs_all.jsonl")
DEFAULT_PREV = os.path.join(HERE, "prev_snapshot_20261226.json")


# ----------------------------------------------------------------------------
# jq-compatible helpers
# ----------------------------------------------------------------------------
def jq_round(x):
    """jq round: half away from zero (C round), not Python banker rounding."""
    if x >= 0:
        return float(math.floor(x + 0.5))
    return -float(math.floor(-x + 0.5))


def r2(x):
    return jq_round(x * 100) / 100


def r3(x):
    return jq_round(x * 1000) / 1000


def r4(x):
    return jq_round(x * 10000) / 10000


def r5(x):
    return jq_round(x * 100000) / 100000


def jq_add(xs):
    """jq add: plain left-to-right sum, None for an empty list.

    Python 3.12+ sum() uses compensated summation on floats, which can differ
    from jq in the last bit, so a manual loop is used on purpose.
    """
    acc = None
    for x in xs:
        acc = x if acc is None else acc + x
    return acc


def alt(v, default):
    """jq alternative operator: v // default (None and False both fall through)."""
    return default if (v is None or v is False) else v


def truthy(v):
    return not (v is None or v is False)


_ASCII_LOWER = {c: c + 32 for c in range(ord("A"), ord("Z") + 1)}


def ascii_lower(s):
    return s.translate(_ASCII_LOWER)


def window_start(asof, days=WINDOW_DAYS):
    return (date.fromisoformat(asof) - timedelta(days=days)).isoformat()


def days_between(later, earlier):
    return (date.fromisoformat(later) - date.fromisoformat(earlier)).days


def ask_ok(a):
    return a is not None and a >= 0.90 and a < 1


def read_jsonl(path):
    rows = []
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def read_json(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


# ----------------------------------------------------------------------------
# Tagging (stage B) and class mappers
# ----------------------------------------------------------------------------
def retag(post):
    sub = post.get("subreddit")
    if sub in RETAG:
        return RETAG[sub]
    return post.get("sport")


def n_comments(post):
    return len(alt(post.get("top_comments"), []))


def thread_text(post):
    return ascii_lower(str(alt(post.get("title"), "")) + " " + str(alt(post.get("selftext"), "")))


def tag_thread(post):
    """Stage B row for one thread, or None when it maps to no core sport."""
    t = thread_text(post)
    s = retag(post)
    if s in CORE:
        sps = [s]
    elif s in EXCLUDED_TAGS:
        sps = []
    else:
        sps = [name for name, pat in SPORT_PATTERNS if pat.search(t)]
    if not sps:
        return None
    return {
        "id": post.get("id"),
        "sub": post.get("subreddit"),
        "d": alt(post.get("created_date"), ""),
        "sc": alt(post.get("alpha_score"), 0),
        "cm": n_comments(post),
        "tag": s,
        "sps": sps,
        "fg": [name for name, pat in FAM_PATTERNS if pat.search(t)],
    }


def tag_threads(posts):
    out = []
    for p in posts:
        row = tag_thread(p)
        if row is not None:
            out.append(row)
    return out


def in_season(s, md):
    if s == "nba":
        return md >= "10-20" or md <= "06-20"
    if s == "nhl":
        return md >= "10-05" or md <= "06-25"
    if s == "nfl":
        return md >= "09-05" or md <= "02-15"
    if s == "ncaab":
        return md >= "11-01" or md <= "04-08"
    if s == "ncaaf":
        return md >= "08-25" or md <= "01-20"
    return md >= "03-25" and md <= "11-02"


def placed_class(fam, sd, prot):
    """Leg class of a CLA-103 placed-panel row (jq def cls)."""
    fam = fam or ""
    if "TOTAL" in fam:
        return "tail_total"
    if "SPREAD" in fam:
        return "spread"
    if fam == "GAME" or fam == "1H":
        return "moneyline"
    if sd == "yes" and truthy(prot):
        return "prot_floor"
    if sd == "yes":
        return "std_floor"
    return "no_ceiling"


def series_class(market, side):
    """Leg class of a Kalshi series name plus side (jq def kcls, exact mirror)."""
    market = market or ""
    if "TOTAL" in market:
        return "tail_total"
    if "SPREAD" in market:
        return "spread"
    if market.endswith("GAME") or market.endswith("ML"):
        return "moneyline"
    if side == "yes" and market.endswith("PROT"):
        return "prot_floor"
    if side == "yes":
        return "std_floor"
    return "no_ceiling"


def tracked_class(fam, sd):
    """Leg class of a tracked-panel row (stage D tracked def cls)."""
    fam = fam or ""
    if "player" in fam:
        return "yes_floor" if sd == "yes" else "no_ceiling"
    if "total" in fam:
        return "tail_total"
    if "spread" in fam:
        return "spread"
    return "moneyline"


def fam_group(leg_class):
    if leg_class == "tail_total":
        return "total"
    if leg_class == "spread":
        return "spread"
    if leg_class == "moneyline":
        return "moneyline"
    return "prop"


def series_of(ticker):
    return (ticker or "").split("-")[0]


def sport_from_series(series):
    """Core sport of a Kalshi series, or None when out of scope."""
    for prefix, sp in SERIES_PREFIX:
        if (series or "").startswith(prefix):
            return sp
    return None


def ticker_class(ticker, side):
    """Leg class from a ticker string. Adds one case the jq kcls lacks:
    a bare first-half or first-quarter winner series (ends in 1H or 1Q)."""
    series = series_of(ticker)
    if series.endswith("1H") or series.endswith("1Q"):
        return "moneyline"
    return series_class(series, side)


def ledger_sport(sp):
    if sp == "cbb":
        return "ncaab"
    if sp == "cfb":
        return "ncaaf"
    return sp


# ----------------------------------------------------------------------------
# Dollars lost, attributed to the missed legs of losing tickets
# ----------------------------------------------------------------------------
def attributed_loss(ledger, w0, t, by_class):
    """Equal split of each losing ticket's loss across its missed legs.

    Mirrors the jq: window on slate_date, ticket kept when the first row's
    ticket_pnl < 0 and it has a missed leg. Void legs are not misses. A ticket
    with a positive result (cash-out) is skipped. jq would raise on a null
    ticket_pnl; here such a ticket is skipped.
    """
    tickets = {}
    for r in ledger:
        d = r.get("slate_date")
        if d is None or not (w0 <= d < t):
            continue
        tickets.setdefault(r.get("combo"), []).append(r)
    parts = []
    for combo in sorted(tickets):
        rows = tickets[combo]
        pnl = rows[0].get("ticket_pnl")
        missed = [r for r in rows if r.get("result") == "miss"]
        if pnl is None or not (pnl < 0) or not missed:
            continue
        nm = len(missed)
        groups = {}
        for r in missed:
            sp = ledger_sport(r.get("sport"))
            key = (sp + "|" + series_class(r.get("market"), r.get("side"))) if by_class else sp
            groups[key] = groups.get(key, 0) + 1
        for key in sorted(groups):
            parts.append((key, (0 - pnl) * groups[key] / nm))
    out = {}
    for key, usd in parts:
        out[key] = usd if key not in out else out[key] + usd
    return out


# ----------------------------------------------------------------------------
# Flags
# ----------------------------------------------------------------------------
def sport_flags(msh, cer, hi, placed_90, season, staleness_days, unread_hi,
                prev_flags=None, hysteresis=False):
    """Sport-level flags from UNROUNDED miss share and coverage ratio.

    Raw rule (default, equals the jq): UNDER_COVERED when miss share >= 0.05
    and cer < 0.25. Hysteresis variant: a sport already flagged stays flagged
    while miss share >= 0.04 and cer < 0.35.
    """
    m = msh if msh is not None else 0
    under = m >= UNDER_MISS_SHARE and cer is not None and cer < UNDER_CER
    if hysteresis and not under and prev_flags and "UNDER_COVERED" in prev_flags:
        under = m >= HYST_MISS_SHARE and cer is not None and cer < HYST_CER
    flags = []
    if under:
        flags.append("UNDER_COVERED")
    if hi == 0 and placed_90 > 0:
        flags.append("NO_COVERAGE")
    if season and (staleness_days is None or staleness_days > STALE_DAYS):
        flags.append("STALE")
    if unread_hi >= UNREAD_MIN:
        flags.append("UNREAD")
    if placed_90 == 0 and not season:
        flags.append("IDLE")
    return flags


# ----------------------------------------------------------------------------
# Stage A: per-sport audit
# ----------------------------------------------------------------------------
def sport_audit(posts, placed, ledger, asof=RUN_DATE_DEFAULT, prev_flags=None, hysteresis=False):
    t = asof
    w0 = window_start(t)
    md = t[5:10]
    P = [{"s": retag(p), "sub": p.get("subreddit"), "d": alt(p.get("created_date"), ""),
          "sc": alt(p.get("alpha_score"), 0), "cm": n_comments(p)} for p in posts]
    W = [r for r in placed if ask_ok(r.get("a")) and w0 <= r["d"] < t]
    usd = attributed_loss(ledger, w0, t, by_class=False)
    rows = []
    for s in CORE:
        p = [x for x in P if x["s"] == s]
        h = [x for x in p if x["sc"] >= HI_SCORE]
        w = [x for x in W if x.get("sp") == s]
        dd = [x["d"] for x in p if x["sub"] == PRIMARY[s] and x["d"] != "" and x["d"] < t]
        ld = max(dd) if dd else None
        n = len(w)
        rows.append({
            "sp": s,
            "threads": len(p),
            "dated": len([x for x in p if x["d"] != ""]),
            "hi": len(h),
            "hi_asof": len([x for x in h if x["d"] != "" and x["d"] < t]),
            "hi_cm": len([x for x in h if x["cm"] > 0]),
            "unread_hi": len([x for x in h if x["cm"] == 0]),
            "primary": PRIMARY[s],
            "latest_dated": ld,
            "staleness_days": None if ld is None else days_between(t, ld),
            "in_season": in_season(s, md),
            "placed_90": n,
            "miss_90": len([x for x in w if x["y"] == 0]),
            "hit_90": r4(jq_add([x["y"] for x in w]) / n) if n > 0 else None,
            "ask_90": r4(jq_add([x["a"] for x in w]) / n) if n > 0 else None,
            "usd_lost": jq_round(usd.get(s, 0) * 100) / 100,
        })
    th = sum(r["hi"] for r in rows)
    tm = sum(r["miss_90"] for r in rows)
    for r in rows:
        csh = (r["hi"] / th) if th > 0 else None
        msh = (r["miss_90"] / tm) if tm > 0 else None
        cer = ((csh if csh is not None else 0) / msh) if (msh is not None and msh > 0) else None
        r["cov_share"] = None if csh is None else r4(csh)
        r["miss_share"] = None if msh is None else r4(msh)
        r["cer"] = None if cer is None else r4(cer)
        r["flags"] = sport_flags(msh, cer, r["hi"], r["placed_90"], r["in_season"],
                                 r["staleness_days"], r["unread_hi"],
                                 prev_flags=(prev_flags or {}).get(r["sp"]), hysteresis=hysteresis)
    total = jq_add([usd[k] for k in sorted(usd)])
    return {
        "asof": t,
        "window": [w0, t],
        "tot_hi": th,
        "tot_miss": tm,
        # jq raises here when no losing ticket is in the window; the port returns 0.
        "usd_total": 0.0 if total is None else jq_round(total * 100) / 100,
        "rows": rows,
    }


# ----------------------------------------------------------------------------
# Stage C: sport x leg-class shadow cells (annotation only)
# ----------------------------------------------------------------------------
def shadow_cells(tags, placed, ledger, asof=RUN_DATE_DEFAULT):
    t = asof
    w0 = window_start(t)
    md = t[5:10]
    L = [{"sp": r.get("sp"), "d": r.get("d"), "a": r.get("a"), "y": r.get("y"), "g": r.get("g"),
          "k": placed_class(r.get("fam"), r.get("sd"), r.get("prot"))}
         for r in placed if ask_ok(r.get("a"))]
    W = [r for r in L if w0 <= r["d"] < t]
    tm = len([r for r in W if r["y"] == 0])
    usd = attributed_loss(ledger, w0, t, by_class=True)
    sp0 = {}
    for s in CORE:
        p = [x for x in tags if x.get("tag") == s]
        h = [x for x in p if x["sc"] >= HI_SCORE]
        dd = [x["d"] for x in p if x.get("sub") == PRIMARY[s] and x["d"] != "" and x["d"] < t]
        ld = max(dd) if dd else None
        sp0[s] = {"threads": len(p), "hi": len(h),
                  "hi_cm": len([x for x in h if x["cm"] > 0]),
                  "unread_hi": len([x for x in h if x["cm"] == 0]),
                  "latest_dated": ld,
                  "staleness_days": None if ld is None else days_between(t, ld)}
    th = sum(sp0[s]["hi"] for s in CORE)
    out = []
    for s in CORE:
        ws = [r for r in W if r["sp"] == s]
        ms = len([r for r in ws if r["y"] == 0])
        msh = (ms / tm) if tm > 0 else 0
        csh = (sp0[s]["hi"] / th) if th > 0 else 0
        cer = (csh / msh) if msh > 0 else None
        season = in_season(s, md)
        fl = sport_flags(msh, cer, sp0[s]["hi"], len(ws), season,
                         sp0[s]["staleness_days"], sp0[s]["unread_hi"])
        for k in LEG_CLASSES:
            fg = fam_group(k)
            wc = [r for r in ws if r["k"] == k]
            n = len(wc)
            ft = [x for x in tags if s in x.get("sps", []) and fg in x.get("fg", [])
                  and x["d"] != "" and x["d"] < t]
            fam_hi = len([x for x in ft if x["sc"] >= HI_SCORE])
            mu = (jq_add([r["y"] - r["a"] for r in wc]) / n) if n > 0 else None
            clusters = {}
            for r in wc:
                clusters.setdefault(r["g"], []).append(r["y"] - r["a"] - mu)
            cl = [jq_add(clusters[g]) for g in sorted(clusters)]
            G = len(cl)
            se = None
            if G > 1:
                se = jq_round(math.sqrt((G / (G - 1)) * jq_add([c * c for c in cl])) / n * 10000) / 100
            out.append({
                "run_date": t,
                "ver": VERSION,
                "sp": s,
                "leg_class": k,
                "fam_group": fg,
                "sp_threads": sp0[s]["threads"],
                "sp_hi": sp0[s]["hi"],
                "sp_unread_hi": sp0[s]["unread_hi"],
                "sp_latest_dated": sp0[s]["latest_dated"],
                "sp_staleness_days": sp0[s]["staleness_days"],
                "in_season": season,
                "win_start": w0,
                "win_end": t,
                "sp_placed_90": len(ws),
                "sp_miss_90": ms,
                "cov_share": r4(csh),
                "miss_share": r4(msh),
                "cer": None if cer is None else r4(cer),
                "sp_flags": fl,
                "fam_threads_asof": len(ft),
                "fam_hi_asof": fam_hi,
                "fam_unread_hi": len([x for x in ft if x["sc"] >= HI_SCORE and x["cm"] == 0]),
                "placed_90": n,
                "miss_90": len([r for r in wc if r["y"] == 0]),
                "games": G,
                "hit_90": r4(jq_add([r["y"] for r in wc]) / n) if n > 0 else None,
                "ask_90": r4(jq_add([r["a"] for r in wc]) / n) if n > 0 else None,
                "gap_pp": (jq_round(mu * 100 * 100) / 100) if n > 0 else None,
                "gap_se_game_pp": se,
                "usd_lost": jq_round(usd.get(s + "|" + k, 0) * 100) / 100,
                "cell_flags": ["CELL_NO_THREADS"] if (n > 0 and fam_hi == 0) else [],
                "p_shift_logodds": 0,
                "rank_shift": 0,
                "veto": False,
                "use": "ANNOTATION_ONLY",
            })
    return out


# ----------------------------------------------------------------------------
# Stage E: ranked backlog of unread high-signal threads
# ----------------------------------------------------------------------------
def read_next(tags, placed, state, asof=RUN_DATE_DEFAULT):
    t = asof
    w0 = window_start(t)
    done = set((state or {}).get("comments_done") or [])
    P = [x for x in tags if x.get("tag") in CORE]
    M = [r for r in placed if ask_ok(r.get("a")) and w0 <= r["d"] < t and r["y"] == 0]
    tm = len(M)
    H = [x for x in P if x["sc"] >= HI_SCORE]
    th = len(H)
    w = {}
    for s in CORE:
        if tm == 0 or th == 0:
            w[s] = 0.0  # jq divides by zero here and raises; the port returns weight 0
            continue
        msh = len([r for r in M if r.get("sp") == s]) / tm
        csh = len([x for x in H if x["tag"] == s]) / th
        raw = msh / (csh if csh > 0.01 else 0.01)
        w[s] = jq_round((10 if raw > 10 else raw) * 1000) / 1000
    rows = []
    for x in H:
        if x["cm"] != 0:
            continue
        rows.append({"id": x["id"], "sp": x["tag"], "sub": x.get("sub"), "d": x["d"], "sc": x["sc"],
                     "w": w[x["tag"]], "attempted": x["id"] in done,
                     "pri": jq_round(x["sc"] * w[x["tag"]] * 100) / 100, "fg": x.get("fg", [])})
    rows.sort(key=lambda r: (1 if r["attempted"] else 0, -r["pri"], -r["sc"], r["id"]))
    for i, r in enumerate(rows):
        r["rank"] = i + 1
    return rows


# ----------------------------------------------------------------------------
# Stage F: snapshot diff and the pull-allocation flag
# ----------------------------------------------------------------------------
def snapshot_counts(posts):
    """Counts by the harvester's ORIGINAL sport tag: [threads, score>=12, with comments]."""
    cur = {}
    n = 0
    hi = 0
    for p in posts:
        n += 1
        is_hi = alt(p.get("alpha_score"), 0) >= HI_SCORE
        if is_hi:
            hi += 1
        c = cur.setdefault(p.get("sport"), [0, 0, 0])
        c[0] += 1
        c[1] += 1 if is_hi else 0
        c[2] += 1 if n_comments(p) > 0 else 0
    return {"total": n, "hi": hi, "by_tag": cur}


def snapshot_diff(prev, posts):
    cur = snapshot_counts(posts)
    by_sp = []
    for s in CORE:
        c = cur["by_tag"].get(s, [0, 0, 0])
        q = prev["by_tag"].get(s, [0, 0, 0])
        by_sp.append({"sp": s, "d_threads": c[0] - q[0], "d_hi": c[1] - q[1], "d_cm": c[2] - q[2]})
    return {
        "new_total": cur["total"] - prev["total"],
        "new_hi": cur["hi"] - prev["hi"],
        "by_sp": by_sp,
        "other_tags": [{"k": k, "n": v[0]} for k, v in cur["by_tag"].items() if k not in CORE],
    }


def pull_flags(diff, flags_by_sport):
    """MISALLOCATED_PULL: an IDLE sport took at least half of the new core-sport
    threads while a sport flagged UNDER_COVERED or NO_COVERAGE received none."""
    new_core = sum(r["d_threads"] for r in diff["by_sp"])
    if new_core <= 0:
        return []
    delta = {r["sp"]: r["d_threads"] for r in diff["by_sp"]}
    idle_heavy = [s for s in CORE if "IDLE" in flags_by_sport.get(s, []) and delta.get(s, 0) >= 0.5 * new_core]
    starved = [s for s in CORE
               if ("UNDER_COVERED" in flags_by_sport.get(s, []) or "NO_COVERAGE" in flags_by_sport.get(s, []))
               and delta.get(s, 0) == 0]
    return ["MISALLOCATED_PULL"] if (idle_heavy and starved) else []


def join_pull(sport_rows, diff):
    """Copies of the stage A sport rows with the snapshot diff joined on.

    With a diff: d_threads, d_hi, d_cm per sport, and MISALLOCATED_PULL appended
    to the flags of each IDLE sport that took at least half of the new
    core-sport threads when pull_flags fires. Without a diff (no previous
    snapshot): the three fields are None and the flags are untouched. The input
    rows are never modified, so sport_audit keeps its parity with the jq.
    """
    out = []
    if diff is None:
        for r in sport_rows:
            out.append(dict(r, flags=list(r["flags"]), d_threads=None, d_hi=None, d_cm=None))
        return out
    delta = {d["sp"]: d for d in diff["by_sp"]}
    fired = pull_flags(diff, {r["sp"]: r["flags"] for r in sport_rows})
    new_core = sum(d["d_threads"] for d in diff["by_sp"])
    for r in sport_rows:
        d = delta.get(r["sp"], {})
        flags = list(r["flags"])
        if fired and "IDLE" in flags and d.get("d_threads", 0) >= 0.5 * new_core:
            flags.append("MISALLOCATED_PULL")
        out.append(dict(r, flags=flags, d_threads=d.get("d_threads"), d_hi=d.get("d_hi"), d_cm=d.get("d_cm")))
    return out


# ----------------------------------------------------------------------------
# As-of flag history and the walk-forward flag replay (stage D)
# ----------------------------------------------------------------------------
def hi_threads(posts):
    """Dated high-signal threads of the six sports: the only harvest input of the as-of flag."""
    out = []
    for p in posts:
        s = retag(p)
        d = alt(p.get("created_date"), "")
        if alt(p.get("alpha_score"), 0) >= HI_SCORE and d != "" and s in CORE:
            out.append({"s": s, "d": d})
    return out


def exposure_rows(placed):
    return [{"sp": r.get("sp"), "d": r.get("d"), "y": r.get("y")} for r in placed if ask_ok(r.get("a"))]


def flag_history(his, exposure, dates):
    """One row per date and sport, using only threads and settled legs dated before it."""
    out = []
    for t in dates:
        w0 = window_start(t)
        w = [e for e in exposure if w0 <= e["d"] < t]
        tm = len([e for e in w if e["y"] == 0])
        h = [x for x in his if x["d"] < t]
        th = len(h)
        for s in CORE:
            hi = len([x for x in h if x["s"] == s])
            ws = [e for e in w if e["sp"] == s]
            ms = len([e for e in ws if e["y"] == 0])
            msh = (ms / tm) if tm > 0 else 0
            csh = (hi / th) if th > 0 else 0
            cer = (csh / msh) if msh > 0 else None
            out.append({"d": t, "sp": s, "hi": hi, "placed": len(ws), "miss": ms,
                        "msh": r4(msh), "csh": r4(csh), "cer": None if cer is None else r4(cer),
                        "under": msh >= UNDER_MISS_SHARE and cer is not None and cer < UNDER_CER,
                        "nocov": hi == 0 and len(ws) > 0})
    return out


def gap_flags_asof(his, window_rows, t):
    """Research-gap flag per sport as of t: UNDER_COVERED or NO_COVERAGE."""
    tm = len([e for e in window_rows if e["y"] == 0])
    h = [x for x in his if x["d"] < t]
    th = len(h)
    fl = {}
    for s in CORE:
        hi = len([x for x in h if x["s"] == s])
        ws = [e for e in window_rows if e["sp"] == s]
        ms = len([e for e in ws if e["y"] == 0])
        msh = (ms / tm) if tm > 0 else 0
        csh = (hi / th) if th > 0 else 0
        cer = (csh / msh) if msh > 0 else 99
        fl[s] = (msh >= UNDER_MISS_SHARE and cer < UNDER_CER) or (hi == 0 and len(ws) > 0)
    return fl


def clip(p):
    return 0.005 if p < 0.005 else (0.995 if p > 0.995 else p)


def log_odds(p):
    return math.log(p / (1 - p))


def sigmoid(z):
    return 1 / (1 + math.exp(0 - z))


def nshift(rows):
    """One-parameter shift on the log-odds scale: 8 Newton steps from 0."""
    if not rows:
        return 0.0
    sy = jq_add([r["y"] for r in rows])
    d = 0
    for _ in range(8):
        p = [sigmoid(r["lx"] + d) for r in rows]
        d = d + ((sy - jq_add(p)) / (jq_add([q * (1 - q) for q in p]) + 0.000001))
    return d


def placed_legs(placed):
    """Placed 0.90+ legs for the replay (x = ask)."""
    out = []
    for r in placed:
        if ask_ok(r.get("a")):
            out.append({"sp": r.get("sp"), "d": r.get("d"), "g": r.get("g"), "x": r["a"], "y": r.get("y"),
                        "lx": log_odds(clip(r["a"])),
                        "k": placed_class(r.get("fam"), r.get("sd"), r.get("prot"))})
    return out


def tracked_legs(tracked, dec26):
    """Tracked legs (x = mid >= 0.90, model present) plus the Dec 26 holdout
    (mid of bid and ask >= 0.90, quote narrower than 5c)."""
    out = []
    # Same order as the jq input stream: tracked panel first, then the holdout file.
    for r in tracked:
        m = r.get("m")
        if m is not None and m >= 0.90 and m < 1 and r.get("c") is not None:
            out.append({"sp": r.get("sp"), "d": r.get("d"), "g": r.get("g"), "x": m, "c": r.get("c"),
                        "y": r.get("y"), "hold": False, "lx": log_odds(clip(m)),
                        "k": tracked_class(r.get("fam"), r.get("sd"))})
    for r in dec26:
        a, b = r.get("a"), r.get("b")
        if a is not None and b is not None and (a - b) < 0.05 and (a + b) / 2 >= 0.90 and (a + b) / 2 < 1:
            m = (a + b) / 2
            out.append({"sp": r.get("sp"), "d": r.get("d"), "g": r.get("g"), "x": m, "c": r.get("c"),
                        "y": r.get("y"), "hold": True, "lx": log_odds(clip(m)),
                        "k": tracked_class(r.get("mk"), r.get("sd"))})
    return out


def wf_flag_replay(his, legs, first_test_index, exposure=None, min_train=MIN_TRAIN):
    """Walk-forward replay of the research-gap flag as a one-shift correction.

    For each test date t: flags use threads dated before t and placed 0.90+
    legs settled in the 60 days before t; the pooled, flagged-group and
    unflagged-group shifts are fitted on legs dated before t. When exposure
    is None the legs themselves are the exposure (placed panel).
    """
    dates = sorted({l["d"] for l in legs})
    out = []
    for t in dates[first_test_index:]:
        w0 = window_start(t)
        tr = [l for l in legs if l["d"] < t]
        if exposure is None:
            w = [l for l in tr if l["d"] >= w0]
        else:
            w = [e for e in exposure if w0 <= e["d"] < t]
        fl = gap_flags_asof(his, w, t)
        pool = nshift(tr)
        trf = [l for l in tr if fl.get(l["sp"])]
        tru = [l for l in tr if not fl.get(l["sp"])]
        sf = nshift(trf) if len(trf) >= min_train else pool
        su = nshift(tru) if len(tru) >= min_train else pool
        fs = ",".join(s for s in CORE if fl.get(s))
        for l in legs:
            if l["d"] != t:
                continue
            flagged = bool(fl.get(l["sp"]))
            row = {"sp": l["sp"], "k": l["k"], "d": l["d"], "g": l["g"], "x": l["x"], "y": l["y"],
                   "fl": flagged, "p_pool": sigmoid(l["lx"] + pool),
                   "p_flag": sigmoid(l["lx"] + (sf if flagged else su)), "sf": sf, "su": su, "fs": fs}
            if "hold" in l:
                row["hold"] = l["hold"]
                row["c"] = l.get("c")
            out.append(row)
    return out


def _clustered(vals, keys, n):
    mu = jq_add(vals) / n
    sums = {}
    for v, k in zip(vals, keys):
        sums[k] = (v - mu) if k not in sums else sums[k] + (v - mu)
    D = len(sums)
    se = None
    if D > 1:
        se = r5(math.sqrt((D / (D - 1)) * jq_add([sums[k] * sums[k] for k in sorted(sums)])) / n)
    return [r5(mu), se]


def score_rows(rows):
    """Hit rate, mean input, calibration gap and Brier scores with clustered errors."""
    n = len(rows)
    if n == 0:
        return {"n": 0}
    # Plain multiplication, as in the jq; pow() is not guaranteed to be bit-identical.
    b0 = [(r["x"] - r["y"]) * (r["x"] - r["y"]) for r in rows]
    bp = [(r["p_pool"] - r["y"]) * (r["p_pool"] - r["y"]) for r in rows]
    bf = [(r["p_flag"] - r["y"]) * (r["p_flag"] - r["y"]) for r in rows]
    r0 = [r["y"] - r["x"] for r in rows]
    dk = [r["d"] for r in rows]
    gk = [r["g"] for r in rows]
    return {
        "n": n,
        "D": len(set(dk)),
        "G": len(set(gk)),
        "hit": r5(jq_add([r["y"] for r in rows]) / n),
        "x": r5(jq_add([r["x"] for r in rows]) / n),
        "gap_d": _clustered(r0, dk, n),
        "gap_g": _clustered(r0, gk, n),
        "B0": r5(jq_add(b0) / n),
        "Bpool": r5(jq_add(bp) / n),
        "Bflag": r5(jq_add(bf) / n),
        "dfr_d": _clustered([f - z for f, z in zip(bf, b0)], dk, n),
        "dfr_g": _clustered([f - z for f, z in zip(bf, b0)], gk, n),
        "dfp_g": _clustered([f - z for f, z in zip(bf, bp)], gk, n),
    }


# ----------------------------------------------------------------------------
# Reader helpers: parlay builder, Dabble 16-leg builder, pre-bet audit
# ----------------------------------------------------------------------------
def index_cells(cells):
    return {(c["sp"], c["leg_class"]): c for c in cells}


def annotate_leg(leg, cells):
    """Return a copy of the leg with hc_ annotation keys. Never changes a
    probability, a rank or eligibility: hc_p_shift_logodds is 0.0, hc_rank_shift
    is 0 and hc_veto is False on every leg.

    A Kalshi leg carries ticker and side (default yes). A Dabble leg carries
    sport (or league) and leg_class. Lints are advisory strings for the pre-bet
    audit; they do not remove a leg.
    """
    idx = cells if isinstance(cells, dict) else index_cells(cells)
    out = dict(leg)
    lints = []
    ticker = leg.get("ticker")
    side = (leg.get("side") or "yes").lower()
    if ticker:
        series = series_of(ticker)
        sp = sport_from_series(series)
        k = ticker_class(ticker, side)
        if sp is not None and k == "std_floor":
            lints.append("YES_PROP_NOT_PROT")
    else:
        sp = leg.get("sport") or leg.get("league")
        sp = ledger_sport(sp.lower()) if isinstance(sp, str) else None
        if sp not in CORE:
            sp = None
        k = leg.get("leg_class")
    if sp is None:
        lints.append("OUT_OF_SCOPE_SPORT")
    cell = idx.get((sp, k)) if sp is not None else None
    out["hc_sport"] = sp
    out["hc_leg_class"] = k
    out["hc_sp_flags"] = list(cell["sp_flags"]) if cell else []
    out["hc_cell_flags"] = list(cell["cell_flags"]) if cell else []
    for name in ("cov_share", "miss_share", "cer", "fam_hi_asof", "placed_90", "hit_90",
                 "ask_90", "gap_pp", "gap_se_game_pp", "run_date"):
        out["hc_" + name] = cell.get(name) if cell else None
    out["hc_p_shift_logodds"] = 0.0
    out["hc_rank_shift"] = 0
    out["hc_veto"] = False
    out["hc_use"] = "ANNOTATION_ONLY"
    out["hc_ver"] = VERSION
    out["hc_lints"] = lints
    return out


def annotate_ticket(legs, cells):
    """Annotate every leg of a ticket. Same legs, same order, same count, or it raises."""
    idx = cells if isinstance(cells, dict) else index_cells(cells)
    out = [annotate_leg(l, idx) for l in legs]
    if len(out) != len(legs):
        raise ValueError("annotation changed the leg count")
    for src, dst in zip(legs, out):
        for key, val in src.items():
            if dst.get(key) != val:
                raise ValueError("annotation changed leg field " + str(key))
        if dst["hc_p_shift_logodds"] != 0.0 or dst["hc_rank_shift"] != 0 or dst["hc_veto"] is not False:
            raise ValueError("annotation must not shift, re-rank or veto a leg")
    return out


def annotate_dabble_slip(legs, cells):
    """Dabble slips are exactly 16 legs: 16 in and 16 out, or it raises."""
    if len(legs) != 16:
        raise ValueError("a Dabble slip must have exactly 16 legs, got " + str(len(legs)))
    out = annotate_ticket(legs, cells)
    if len(out) != 16:
        raise ValueError("a Dabble slip must have exactly 16 legs after annotation")
    return out


# ----------------------------------------------------------------------------
# CLI
# ----------------------------------------------------------------------------
def _safe_out_dir(path):
    real = os.path.realpath(path)
    ok_root = os.path.realpath(os.path.join(REPO, "research", "claude_architect", "reports"))
    tmp_root = os.path.realpath(tempfile.gettempdir())
    if not (real.startswith(ok_root + os.sep) or real == ok_root or real.startswith(tmp_root + os.sep)):
        raise SystemExit("refusing to write outside the research reports tree: " + real)
    return real


def _write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, separators=(",", ":")) + "\n")


def run(asof, posts_path, placed_path, ledger_path, state_path, out_dir, prev_path=None):
    posts = read_jsonl(posts_path)
    placed = read_jsonl(placed_path)
    ledger = read_jsonl(ledger_path)
    state = read_json(state_path) if os.path.exists(state_path) else {}
    tags = tag_threads(posts)
    audit = sport_audit(posts, placed, ledger, asof)
    cells = shadow_cells(tags, placed, ledger, asof)
    backlog = read_next(tags, placed, state, asof)
    diff = None
    if prev_path and os.path.exists(prev_path):
        diff = snapshot_diff(read_json(prev_path), posts)
    out_dir = _safe_out_dir(out_dir)
    os.makedirs(out_dir, exist_ok=True)
    sport_rows = [dict(r, run_date=asof, ver=VERSION, win_start=audit["window"][0], win_end=audit["window"][1])
                  for r in join_pull(audit["rows"], diff)]
    _write_jsonl(os.path.join(out_dir, "harvest_coverage_sport.jsonl"), sport_rows)
    _write_jsonl(os.path.join(out_dir, "harvest_coverage_cells.jsonl"), cells)
    _write_jsonl(os.path.join(out_dir, "harvest_read_next.jsonl"), backlog)
    return audit, cells, backlog


def selftest():
    """Golden values measured with the jq stages on 2026-12-27 (run date 2026-12-27)."""
    need = [DEFAULT_POSTS, DEFAULT_PLACED, DEFAULT_LEDGER, DEFAULT_STATE]
    missing = [p for p in need if not os.path.exists(p)]
    if missing:
        print("SKIP selftest, missing: " + ", ".join(missing))
        return 0
    posts = read_jsonl(DEFAULT_POSTS)
    placed = read_jsonl(DEFAULT_PLACED)
    ledger = read_jsonl(DEFAULT_LEDGER)
    state = read_json(DEFAULT_STATE)
    tags = tag_threads(posts)
    audit = sport_audit(posts, placed, ledger, RUN_DATE_DEFAULT)
    cells = shadow_cells(tags, placed, ledger, RUN_DATE_DEFAULT)
    backlog = read_next(tags, placed, state, RUN_DATE_DEFAULT)
    by = {r["sp"]: r for r in audit["rows"]}
    checks = [
        ("threads tagged to a core sport", len(tags), 3122),
        ("tot_hi", audit["tot_hi"], 257),
        ("tot_miss", audit["tot_miss"], 228),
        ("usd_total", audit["usd_total"], 396.77),
        ("nhl cer", by["nhl"]["cer"], 0.1314),
        ("ncaab cer", by["ncaab"]["cer"], 0.071),
        ("nhl flags", by["nhl"]["flags"], ["UNDER_COVERED", "STALE"]),
        ("ncaab flags", by["ncaab"]["flags"], ["UNDER_COVERED"]),
        ("ncaaf flags", by["ncaaf"]["flags"], ["NO_COVERAGE", "STALE"]),
        ("nfl flags", by["nfl"]["flags"], ["STALE", "UNREAD"]),
        ("nba flags", by["nba"]["flags"], ["UNREAD"]),
        ("mlb flags", by["mlb"]["flags"], ["UNREAD", "IDLE"]),
        ("cells", len(cells), 36),
        ("cells placed", sum(c["placed_90"] for c in cells), 2983),
        ("cells miss", sum(c["miss_90"] for c in cells), 228),
        ("backlog rows", len(backlog), 221),
        ("backlog attempted", len([r for r in backlog if r["attempted"]]), 10),
        ("backlog first id", backlog[0]["id"] if backlog else None, "at9z9r"),
    ]
    if os.path.exists(DEFAULT_PREV):
        diff = snapshot_diff(read_json(DEFAULT_PREV), posts)
        mlb = [r for r in diff["by_sp"] if r["sp"] == "mlb"][0]
        checks.append(("new threads since Dec 26", diff["new_total"], 192))
        checks.append(("new mlb threads", mlb["d_threads"], 192))
        checks.append(("pull flag", pull_flags(diff, {r["sp"]: r["flags"] for r in audit["rows"]}),
                       ["MISALLOCATED_PULL"]))
    his = hi_threads(posts)
    wf = wf_flag_replay(his, placed_legs(placed), 10)
    sc = score_rows(wf)
    checks += [("placed replay n", sc["n"], 2773), ("placed replay B0", sc["B0"], 0.07109),
               ("placed replay Bflag", sc["Bflag"], 0.07117)]
    if os.path.exists(DEFAULT_TRACKED) and os.path.exists(DEFAULT_DEC26):
        legs = tracked_legs(read_jsonl(DEFAULT_TRACKED), read_jsonl(DEFAULT_DEC26))
        wft = wf_flag_replay(his, legs, 5, exposure=exposure_rows(placed))
        main_rows = [r for r in wft if not r["hold"]]
        hold_rows = [r for r in wft if r["hold"]]
        s1, s2 = score_rows(main_rows), score_rows(hold_rows)
        checks += [("tracked replay n", s1["n"], 6131), ("tracked replay B0", s1["B0"], 0.05653),
                   ("tracked replay Bflag", s1["Bflag"], 0.05655), ("Dec 26 n", s2["n"], 330),
                   ("Dec 26 B0", s2["B0"], 0.05166), ("Dec 26 Bflag", s2["Bflag"], 0.05164)]
    bad = 0
    for name, got, want in checks:
        if isinstance(want, float):
            ok = got is not None and abs(got - want) < 1e-9
        else:
            ok = got == want
        bad += 0 if ok else 1
        print(("PASS " if ok else "FAIL ") + name + ": got " + repr(got) + ", want " + repr(want))
    return 1 if bad else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="CLA-291 harvest coverage audit (research only).")
    ap.add_argument("--asof", default=RUN_DATE_DEFAULT, help="run date, YYYY-MM-DD")
    ap.add_argument("--posts", default=DEFAULT_POSTS)
    ap.add_argument("--placed", default=DEFAULT_PLACED)
    ap.add_argument("--ledger", default=DEFAULT_LEDGER)
    ap.add_argument("--state", default=DEFAULT_STATE)
    ap.add_argument("--prev", default=DEFAULT_PREV,
                    help="previous snapshot JSON (total, hi, by_tag); skipped when the file is missing")
    ap.add_argument("--out-dir", default=HERE)
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    audit, cells, backlog = run(args.asof, args.posts, args.placed, args.ledger, args.state, args.out_dir,
                                prev_path=args.prev)
    for r in audit["rows"]:
        print(r["sp"], r["hi"], r["placed_90"], r["miss_90"], r["cer"], ",".join(r["flags"]))
    print("cells", len(cells), "backlog", len(backlog), "usd_total", audit["usd_total"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
