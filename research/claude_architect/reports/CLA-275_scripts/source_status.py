#!/usr/bin/env python3
"""CLA-275 source-status prototype (shadow only, research code, executed and unit-tested).

Three layers, each "as of" one decision time, each written as JSON rows that the
Kalshi parlay builder, the Dabble 16-leg builder and the pre-bet audit can read:

  leg   (cla275.source_status.leg.v1)   one row per candidate leg: phase, quote
        change age, logger look age, model age, book state, injury label, a gate
        (ALLOW / REQUOTE / NO_COVERAGE / BLOCK), void risk, and the consumer fields
        builder_hint, audit_check and p_use. Field names shared with the jq sidecar
        of CLA-272 (cla272.source_status.v3) keep the same meaning, so one reader
        serves both.
  feed  (cla275.source_status.feed.v1)  one row per input feed and sport: tracker
        logger, model forecast file, injury snapshot, scoreboard snapshot.
  scout (cla275.source_status.scout.v1) one row per web source and discovery run,
        parsed from research/discovery/*_prefetch.json and the "Source status"
        section of *_discovery.md (the literal subject of the brief heading).

Read-only: reads JSON / JSONL / markdown files, writes JSON files where --out points.
Opens no database, calls no network API, places nothing. stake_usd is always 0.

Evidence behind each threshold is in the CLA-275 report (and CLA-182, CLA-209, CLA-213, CLA-272).
"""
from __future__ import annotations

import argparse
import bisect
import glob
import json
import os
import re
from datetime import datetime, timezone

SCHEMA_LEG = "cla275.source_status.leg.v1"
SCHEMA_FEED = "cla275.source_status.feed.v1"
SCHEMA_SCOUT = "cla275.source_status.scout.v1"
SCHEMA_TICKET = "cla275.source_status.ticket.v1"

CORE = ("nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb")
ALIAS = {"cbb": "ncaab", "cfb": "ncaaf", "ncaam": "ncaab"}
PREFIX_SPORT = (("KXNCAAMB", "ncaab"), ("KXNCAAB", "ncaab"), ("KXNCAAF", "ncaaf"), ("KXNBA", "nba"),
                ("KXNFL", "nfl"), ("KXNHL", "nhl"), ("KXMLB", "mlb"))

# ---- thresholds (frozen 2026-12-27; report section 4.3 gives the source of each) -----
LOOK_STALE_MIN = 90.0      # no logger run covering the sport for this long   -> REQUOTE
TIPPING_MIN = 15.0         # 0..15 min after scheduled start = "tipping", later = "live"
EMPTY_BOOK_BID = 0.30      # bid missing or under 30c ...
EMPTY_BOOK_WIDTH = 0.08    # ... and ask - bid of 8c or more               -> BLOCK
WIDE_WIDTH = 0.045         # telemetry only
MODEL_STALE_H = 6.0        # telemetry only
SETTLING_MIN = 35.0        # telemetry only (price drop or first listing inside 35 min)
# P(leg voids). NBA rows are the table frozen by CLA-272 (section 4.6 there); the None key is the
# value used when no label is on file. NHL has no label source: base rate measured in CLA-275.
VOID_TABLE = {"nba": {"Not listed": 0.0099, "Day-To-Day": 0.2756, "Questionable": 0.0785, None: 0.0217},
              "nhl": {None: 0.013}}

PASS, FLAG, BLOCK, UNVERIFIED = "PASS", "FLAG", "BLOCK", "UNVERIFIED"
_RANK = {PASS: 0, UNVERIFIED: 1, FLAG: 2, BLOCK: 3}   # same order as research/preflight/prebet_audit.py:76


# ---- small helpers ------------------------------------------------------------------
def ep(x):
    """ISO-8601 string (offset or Z) or number -> epoch seconds; None stays None."""
    if x is None or x == "":
        return None
    if isinstance(x, (int, float)):
        return float(x)
    return datetime.fromisoformat(str(x).replace("Z", "+00:00")).timestamp()


def iso(t):
    return None if t is None else datetime.fromtimestamp(t, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def slate_pt(tip):
    """Slate date in Pacific standard time (the convention of CLA-182 / CLA-209)."""
    return None if tip is None else datetime.fromtimestamp(tip - 28800, tz=timezone.utc).strftime("%Y-%m-%d")


def mid_of(ask, bid):
    if ask is None:
        return None
    return (ask + bid) / 2.0 if bid else ask


def sport_of(ticker, sport=None):
    if sport:
        s = ALIAS.get(str(sport).lower(), str(sport).lower())
        return s if s in CORE else None
    for pre, s in PREFIX_SPORT:
        if ticker.startswith(pre):
            return s
    return None


def is_prot(ticker):
    return "PROT" in ticker.split("-")[0]


def std_ticker(ticker):
    """*PROT series map to the standard series the tracker quotes."""
    head, _, rest = ticker.partition("-")
    return head.replace("PROT", "") + "-" + rest


def leg_class(ticker, side):
    seg = ticker.split("-")
    if len(seg) >= 4:
        return "floor" if side == "yes" else "ceil"
    head = seg[0]
    return "tot" if "TOTAL" in head else ("spr" if "SPREAD" in head else "ml")


def player_key(ticker):
    seg = std_ticker(ticker).split("-")
    return seg[1] + "-" + seg[2] if len(seg) >= 4 else None


def unit_key(ticker):
    """One exposure unit: player-game for props, game for game markets."""
    return player_key(ticker) or std_ticker(ticker).split("-")[1]


def norm_row(r):
    """Raw tracker row (log.jsonl) or slim CLA-182 row (q.jsonl) -> common shape."""
    if "t" in r and "a" in r:
        return {"t": r["t"], "mg": r.get("mg"), "a": r.get("a"), "b": r.get("b"), "cp": r.get("cp"),
                "mp": r.get("mp"), "inj": r.get("inj"), "tip": r.get("tip")}
    return {"t": ep(r.get("logged_at")), "mg": ep(r.get("model_generated")), "a": r.get("ask"),
            "b": r.get("bid"), "cp": r.get("cal_p"), "mp": r.get("model_p"), "inj": r.get("injury"),
            "tip": ep(r.get("tip"))}


def _rows(rows):
    return [x if ("t" in x and "a" in x and "inj" in x) else norm_row(x) for x in rows]


def label_class(label):
    if label is None or str(label).strip() == "":
        return "unknown"
    return "not_listed" if str(label).strip().lower() == "not listed" else "listed"


def void_p_of(sport, label, table=None):
    """(probability, basis). A listed label missing from the table takes the Day-To-Day value."""
    t = (table or VOID_TABLE).get(sport)
    if t is None:
        return None, "no_label_source"
    if label is None or str(label).strip() == "":
        return t.get(None), "sport_base_rate"
    if label in t:
        return t[label], "label_table"
    return t.get("Day-To-Day", t.get(None)), "label_table_default_listed"


def change_kind(cur, prev):
    if cur is None:
        return None
    if prev is None:
        return "first"
    if prev["a"] == cur["a"] and prev["b"] == cur["b"]:
        return "model_only"
    m1, m0 = mid_of(cur["a"], cur["b"]), mid_of(prev["a"], prev["b"])
    if m1 is None or m0 is None or m1 == m0:
        return "px_flat"
    return "px_up" if m1 > m0 else "px_dn"


def last_at_or_before(sorted_times, t):
    i = bisect.bisect_right(sorted_times, t)
    return sorted_times[i - 1] if i else None


def player_labels(rows_by_leg, asof):
    """Player-level injury label: the label on the player's most recently changed leg row at or
    before the decision time. Needed because the tracker's change test ignores the label
    (research/forward_tracker/ft_common.py:61), so one leg's last row can carry an old label.
    rows_by_leg: {"<ticker>:<side>": [rows]}; asof: epoch, ISO string, or a function of the leg key."""
    out = {}
    for leg, rows in rows_by_leg.items():
        pk = player_key(leg.rsplit(":", 1)[0])
        if pk is None:
            continue
        t_as = asof(leg) if callable(asof) else ep(asof)
        past = [x for x in _rows(rows) if x["t"] is not None and x["t"] <= t_as]
        if not past:
            continue
        cur = max(past, key=lambda x: x["t"])
        if cur.get("inj") is None:
            continue
        if pk not in out or cur["t"] > out[pk]["t"]:
            out[pk] = {"label": cur["inj"], "t": cur["t"]}
    return out


# ---- leg layer ----------------------------------------------------------------------
def leg_status(ticker, side, asof, rows, run_times, sport=None, live_p=None, tip=None,
               ticket_tag=None, player_label=None, void_table=None):
    """Status of one candidate leg at decision time `asof`.

    rows         tracker rows of the standard-series twin (norm_row shape or raw), any order;
                 rows logged after `asof` are ignored, so the function is safe for replay.
    run_times    sorted epoch seconds of logger runs that covered this sport.
    live_p       in-game probability attached to the leg, if any (None = none).
    tip          scheduled start (epoch or ISO); defaults to the tracker rows' tip.
    player_label {"label", "t"} from player_labels(); defaults to the leg's own current row.
    Returns None for anything outside the six core sports.
    """
    sp = sport_of(ticker, sport)
    if sp is None:
        return None
    asof = ep(asof)
    rs = _rows(rows)
    past = sorted((x for x in rs if x["t"] is not None and x["t"] <= asof), key=lambda x: x["t"])
    cur = past[-1] if past else None
    prev = past[-2] if len(past) > 1 else None
    if tip is not None:
        tip = ep(tip)
    elif cur is not None and cur.get("tip") is not None:
        tip = cur["tip"]            # the schedule as it was known at the decision time
    else:
        tip = next((x["tip"] for x in rs if x.get("tip") is not None), None)
    look = last_at_or_before(run_times, asof) if run_times else None

    mtt = None if tip is None else (tip - asof) / 60.0
    phase = "unknown" if mtt is None else ("pre" if mtt > 0 else ("tipping" if mtt >= -TIPPING_MIN else "live"))
    ca = None if cur is None else (asof - cur["t"]) / 60.0
    la = None if look is None else (asof - look) / 60.0
    mage = None if cur is None or cur["mg"] is None else (asof - cur["mg"]) / 3600.0
    ask = None if cur is None else cur["a"]
    bid = None if cur is None else cur["b"]
    width = None if ask is None else ask - (bid or 0.0)
    kind = change_kind(cur, prev)
    empty = ask is not None and (not bid or bid < EMPTY_BOOK_BID) and width >= EMPTY_BOOK_WIDTH - 1e-9
    if player_label is not None:
        label, label_src, label_t = player_label.get("label"), "player_rollup", player_label.get("t")
    else:
        label, label_src, label_t = (None if cur is None else cur["inj"]), (None if cur is None or cur["inj"] is None else "leg_row"), (None if cur is None else cur["t"])
    lab = label_class(label)
    prot = is_prot(ticker)
    cls = leg_class(ticker, side)

    flags, telemetry = [], []
    if phase in ("tipping", "live") and live_p is None:
        flags.append("PHASE_STARTED_NO_LIVE_P")
    if phase == "unknown":
        flags.append("PHASE_UNKNOWN")
    if cur is None:
        flags.append("NO_TRACKER_QUOTE")
    elif la is None or la > LOOK_STALE_MIN:
        flags.append("LOOK_STALE_90M")
    if empty:
        flags.append("EMPTY_BOOK")
    if cur is not None and cur["cp"] is None:
        flags.append("NO_MODEL_P")
    if lab == "listed":
        flags.append("VOID_RISK_INJ")
    if not empty and width is not None and bid and width >= WIDE_WIDTH - 1e-9:
        telemetry.append("QUOTE_WIDE_5C")
    if ca is not None and ca <= SETTLING_MIN and kind in ("px_dn", "first"):
        telemetry.append("QUOTE_SETTLING")
    if mage is not None and mage >= MODEL_STALE_H:
        telemetry.append("MODEL_STALE_6H")

    if "PHASE_STARTED_NO_LIVE_P" in flags or "EMPTY_BOOK" in flags:
        gate = "BLOCK"
    elif cur is None:
        gate = "NO_COVERAGE"
    elif "LOOK_STALE_90M" in flags or phase == "unknown":
        gate = "REQUOTE"
    else:
        gate = "ALLOW"
    void_p, void_basis = void_p_of(sp, label, void_table)
    void_risk = "elevated" if lab == "listed" else "low"
    status = {"BLOCK": "RED", "NO_COVERAGE": "GREY", "REQUOTE": "AMBER"}.get(gate) or ("AMBER" if void_risk == "elevated" or "NO_MODEL_P" in flags else "GREEN")

    p_ref = mid_of(ask, bid)
    if gate != "ALLOW" or p_ref is None:
        p_use, basis = None, "none"
    elif live_p is not None and phase != "pre":
        p_use, basis = live_p, "live_p"
    elif prot:
        p_use, basis = None, "prot_needs_own_ask"   # twin mid overstates *PROT YES legs (CLA-205 / CLA-210)
    else:
        # a YES prop row on the standard series describes the twin of the *PROT leg the builder must buy:
        # gate, phase and void fields carry over to the *PROT leg, this probability does not
        p_use, basis = round(p_ref, 4), ("mid_of_standard_twin" if cls == "floor" else "mid")

    checks = {
        "source_phase": BLOCK if "PHASE_STARTED_NO_LIVE_P" in flags else (UNVERIFIED if phase == "unknown" else PASS),
        "source_book": UNVERIFIED if cur is None else (BLOCK if empty else PASS),
        "source_look": UNVERIFIED if (cur is None or la is None) else (FLAG if la > LOOK_STALE_MIN else PASS),
        "source_model": UNVERIFIED if (cur is None or cur["cp"] is None) else PASS,
        "source_void_risk": FLAG if void_risk == "elevated" else (UNVERIFIED if (lab == "unknown" and cls in ("floor", "ceil")) else PASS),
    }
    audit_check = max(checks.values(), key=lambda v: _RANK[v])
    hint = ("exclude" if gate == "BLOCK" else "unverified" if gate in ("NO_COVERAGE", "REQUOTE") else
            "swap_player" if void_risk == "elevated" else "ok")
    actions = {
        "kalshi_parlay": {"BLOCK": "DROP_SWAP_PLAYER", "NO_COVERAGE": "USE_OWN_QUOTE", "REQUOTE": "REFRESH_QUOTE"}.get(gate)
                         or ("PREFER_OTHER_PLAYER" if void_risk == "elevated" else "KEEP"),
        "dabble16": "SWAP_PLAYER" if (gate == "BLOCK" or void_risk == "elevated") else
                    {"NO_COVERAGE": "USE_OWN_QUOTE", "REQUOTE": "REFRESH_QUOTE"}.get(gate, "KEEP"),
    }
    r4 = lambda v: None if v is None else round(v, 4)
    r1 = lambda v: None if v is None else round(v, 1)
    return {
        "schema": SCHEMA_LEG, "asof_utc": iso(asof), "slate": slate_pt(tip), "sport": sp,
        "leg": ticker + ":" + side, "ticker": ticker, "side": side, "cls": cls,
        "prot": prot, "prot_required": cls == "floor", "twin_leg": std_ticker(ticker) + ":" + side,
        "player_key": player_key(ticker), "unit": unit_key(ticker), "ticket_tag": ticket_tag,
        "tip_utc": iso(tip), "min_to_tip": r1(mtt), "phase": phase,
        "quote_changed_utc": None if cur is None else iso(cur["t"]), "quote_change_age_min": r1(ca),
        "last_look_utc": iso(look), "look_age_min": r1(la), "last_change_kind": kind,
        "model_generated_utc": None if cur is None else iso(cur["mg"]), "model_age_h": None if mage is None else round(mage, 2),
        "trk_ask": ask, "trk_bid": bid, "width": r4(width), "p_ref": r4(p_ref),
        "p_model": None if cur is None else cur["cp"], "p_live": live_p,
        "inj_label": label, "inj_label_src": label_src,
        "inj_label_age_min": None if (label is None or label_t is None) else r1((asof - label_t) / 60.0),
        "void_risk": void_risk, "void_p": void_p, "void_p_basis": void_basis,
        "flags": flags, "telemetry": telemetry, "gate": gate, "status": status,
        "p_use": p_use, "p_use_basis": basis, "builder_hint": hint, "audit_check": audit_check,
        "audit_checks": checks, "actions": actions, "swap_rule": "different_player_never_tighter_rung",
        "action": "none", "stake_usd": 0.0, "void": None, "result": None,
    }


def slip_summary(leg_rows, n_required=16):
    """Dabble 16-leg view of a list of leg-status rows: exactly-16 check and standing odds."""
    n = len(leg_rows)
    p_all_stand = 1.0
    seen, dup_units = set(), 0
    for r in leg_rows:
        p_all_stand *= 1.0 - (r.get("void_p") or 0.0)
        if r["unit"] in seen:
            dup_units += 1
        seen.add(r["unit"])
    must_swap = [r["leg"] for r in leg_rows if r["actions"]["dabble16"] == "SWAP_PLAYER"]
    refresh = [r["leg"] for r in leg_rows if r["actions"]["dabble16"] in ("REFRESH_QUOTE", "USE_OWN_QUOTE")]
    ps = [r["p_use"] for r in leg_rows if r.get("p_use") is not None]
    return {"n_legs": n, "exactly_16": n == n_required, "n_swap_player": len(must_swap), "swap_player": must_swap,
            "n_unverified": len(refresh), "unverified": refresh, "dup_units": dup_units,
            "p_all_legs_stand": round(p_all_stand, 4),
            "expected_hits_on_scored": round(sum(ps), 3) if ps else None, "n_scored": len(ps),
            "ready": n == n_required and not must_swap and not refresh}


def ticket_verdict(leg_rows, venue, ticket=None, stake_usd=0.0):
    """One row per Kalshi ticket or Dabble slip. Standing rules: *PROT on every Kalshi YES player prop,
    exactly 16 legs on Dabble. Verdict words and order match prebet_audit.py."""
    rule_flags = []
    if venue == "dabble" and len(leg_rows) != 16:
        rule_flags.append("DABBLE_NOT_16")
    if venue == "kalshi":
        if any(r["prot_required"] and not r["prot"] for r in leg_rows):
            rule_flags.append("YES_PROP_NOT_PROT")
    worst = max([r["audit_check"] for r in leg_rows] + [BLOCK if rule_flags else PASS], key=lambda v: _RANK[v])
    out = {"schema": SCHEMA_TICKET, "venue": venue, "ticket": ticket, "n_legs": len(leg_rows),
           "stake_usd": round(float(stake_usd), 2), "rule_flags": rule_flags, "audit_check": worst,
           "n_block": sum(1 for r in leg_rows if r["gate"] == "BLOCK"),
           "n_unverified": sum(1 for r in leg_rows if r["gate"] in ("NO_COVERAGE", "REQUOTE")),
           "n_swap_player": sum(1 for r in leg_rows if r["builder_hint"] == "swap_player"),
           "block_legs": [r["leg"] for r in leg_rows if r["gate"] == "BLOCK"],
           "action": "none"}
    if venue == "dabble":
        out["slip"] = slip_summary(leg_rows)
    return out


def grade(row, result=None, void=None):
    """Post-mortem: attach the settled result (1 hit, 0 miss) or a void to a leg-status row."""
    out = dict(row, result=result, void=void)
    if void:
        out["postmortem"] = "void_listed_player" if row["void_risk"] == "elevated" else "void_unflagged"
    elif result is None:
        out["postmortem"] = "ungraded"
    elif result == 1:
        out["postmortem"] = "hit"
    else:
        out["postmortem"] = {"BLOCK": "miss_on_blocked_leg", "NO_COVERAGE": "miss_unverified_leg",
                             "REQUOTE": "miss_unverified_leg"}.get(row["gate"], "miss_on_allowed_leg")
    return out


# ---- feed layer ---------------------------------------------------------------------
def load_runs(path):
    """runs.jsonl -> {sport: sorted [epoch]} plus 'ALL'."""
    out = {}
    with open(path) as fh:
        for ln in fh:
            try:
                r = json.loads(ln)
                t = ep(r["run_at"])
            except Exception:
                continue
            for sp in (r.get("by_sport") or {}):
                out.setdefault(ALIAS.get(sp, sp), []).append(t)
            out.setdefault("ALL", []).append(t)
    for v in out.values():
        v.sort()
    return out


def feed_status(asof, slate, runs_by_sport, predictions_dir=None, snapshots_dir=None, sports=CORE):
    """One row per (feed, sport). Uses stamps written inside files or in file names, never a
    later file than `asof`, so a replay cannot see the future."""
    asof = ep(asof)
    rows = []

    def add(feed, sp, stamp, limit_min, source):
        age = None if stamp is None else (asof - stamp) / 60.0
        st = UNVERIFIED if age is None else (PASS if age <= limit_min else FLAG)
        rows.append({"schema": SCHEMA_FEED, "asof_utc": iso(asof), "slate": slate, "feed": feed, "sport": sp,
                     "stamp_utc": iso(stamp), "age_min": None if age is None else round(age, 1),
                     "limit_min": limit_min, "status": st, "source": source})

    for sp in sports:
        add("tracker_logger", sp, last_at_or_before(runs_by_sport.get(sp, []), asof), LOOK_STALE_MIN, "research/forward_tracker/runs.jsonl")
        stamp, src = None, None
        if predictions_dir:
            for f in sorted(glob.glob(os.path.join(predictions_dir, "%s_%s*.json" % ("cfb" if sp == "ncaaf" else sp, slate)))):
                if "provenance" in f or "games" in os.path.basename(f):
                    continue
                try:
                    with open(f) as fh:
                        head = fh.read(4000)
                    m = re.search(r'"generated"\s*:\s*"([^"]+)"', head)
                    g = ep(m.group(1)) if m else None
                except Exception:
                    g = None
                if g is not None and g <= asof and (stamp is None or g > stamp):
                    stamp, src = g, f
        add("model_forecast", sp, stamp, MODEL_STALE_H * 60.0, src)
        inj_t, inj_src, sb_t, sb_src = None, None, None, None
        day = os.path.join(snapshots_dir, slate) if snapshots_dir else None
        if day and os.path.isdir(day):
            base = ep(slate + "T00:00:00-08:00")
            for name in os.listdir(day):
                m = re.match(r"^%s_inj_(\d{2})(\d{2})PT\.json$" % sp, name)
                if m:
                    t = base + int(m.group(1)) * 3600 + int(m.group(2)) * 60
                    if t <= asof and (inj_t is None or t > inj_t):
                        inj_t, inj_src = t, os.path.join(day, name)
                m = re.match(r"^%s_sb_(\d{2})(\d{2})\d*PT\.json$" % sp, name)
                if m:
                    t = base + int(m.group(1)) * 3600 + int(m.group(2)) * 60
                    if t <= asof and (sb_t is None or t > sb_t):
                        sb_t, sb_src = t, os.path.join(day, name)
        add("injury_snapshot", sp, inj_t, 90.0, inj_src)
        add("scoreboard_snapshot", sp, sb_t, 30.0, sb_src)
    return rows


def feed_rollup(feed_rows):
    """{sport: worst status over feeds} with the order PASS < UNVERIFIED < FLAG."""
    out = {}
    for r in feed_rows:
        cur = out.get(r["sport"], PASS)
        out[r["sport"]] = r["status"] if _RANK[r["status"]] > _RANK[cur] else cur
    return out


# ---- scout layer (the literal "Source status this run" section) -----------------------
def classify_fetch(raw):
    s = str(raw).strip().lower()
    if s in ("200", "ok"):
        return "ok"
    if s in ("403", "401"):
        return "blocked"
    if s == "429" or "rate" in s:
        return "throttled"
    if "timeout" in s:
        return "timeout"
    if "skip" in s:
        return "skipped"
    if "placeholder" in s or "html" in s:
        return "placeholder"
    return "error"


def scout_rows(discovery_dir):
    rows = []
    for f in sorted(glob.glob(os.path.join(discovery_dir, "*_prefetch.json"))):
        run = os.path.basename(f)[:10]
        try:
            with open(f) as fh:
                st = (json.load(fh).get("statuses") or {})
        except Exception:
            st = {}
        for src, raw in st.items():
            state = classify_fetch(raw)
            rows.append({"schema": SCHEMA_SCOUT, "run_date": run, "layer": "prefetch", "source": src,
                         "family": src.split(":")[0], "raw_status": raw, "state": state, "usable": state == "ok"})
    for f in sorted(glob.glob(os.path.join(discovery_dir, "*_discovery.md"))):
        run = os.path.basename(f)[:10]
        on = False
        with open(f) as fh:
            for ln in fh:
                if ln.startswith("## "):
                    on = ln.lower().startswith("## source status")
                    continue
                if on and ln.startswith("- "):
                    txt = ln[2:].strip()
                    low = txt.lower()
                    fam = ("reddit" if "reddit" in low else "hn" if "hacker news" in low else "arxiv" if "arxiv" in low
                           else "websearch" if "websearch" in low else "budget" if low.startswith("pages used") else "other")
                    state = ("placeholder" if "placeholder" in low else "empty" if "0 hits" in low else
                             "throttled" if ("429" in low and "used the abs page" not in low) else
                             "ok" if ("reachable" in low or "used the abs page" in low or fam == "budget") else "error")
                    rows.append({"schema": SCHEMA_SCOUT, "run_date": run, "layer": "scout_note", "source": fam,
                                 "family": fam, "raw_status": txt, "state": state,
                                 "usable": state == "ok" and fam != "budget"})
    return rows


def scout_rollup(rows):
    out = {}
    for r in rows:
        if r["family"] == "budget":
            continue
        d = out.setdefault(r["family"], {"runs": set(), "usable_runs": set(), "attempts": 0, "usable": 0})
        d["runs"].add(r["run_date"]); d["attempts"] += 1
        if r["usable"]:
            d["usable"] += 1; d["usable_runs"].add(r["run_date"])
    return {k: {"runs": len(v["runs"]), "usable_runs": len(v["usable_runs"]), "attempts": v["attempts"],
                "usable": v["usable"], "advice": "keep" if v["usable_runs"] else "stop_spending_fetch_budget"}
            for k, v in sorted(out.items())}


# ---- CLI ------------------------------------------------------------------------------
def date_code(slate):
    return datetime.strptime(slate, "%Y-%m-%d").strftime("%y%b%d").upper()


def build_shadow(slate, asof, log_path, runs_path, out_dir, predictions_dir=None, snapshots_dir=None):
    code = date_code(slate)
    by_leg, meta = {}, {}
    with open(log_path) as fh:
        for ln in fh:
            if code not in ln:
                continue
            try:
                r = json.loads(ln)
            except Exception:
                continue
            if code not in str(r.get("ticker", "")):
                continue
            by_leg.setdefault(r["leg"], []).append(norm_row(r))
            meta[r["leg"]] = (r["ticker"], r["side"], r.get("sport"), r.get("player"), r.get("team"), r.get("market"), r.get("threshold"), r.get("game_id"))
    runs = load_runs(runs_path)
    labels = player_labels(by_leg, asof)
    out = []
    for leg, rows in sorted(by_leg.items()):
        tk, sd, sp, player, team, market, thr, gid = meta[leg]
        row = leg_status(tk, sd, asof, rows, runs.get(ALIAS.get(sp, sp), []), sport=sp, player_label=labels.get(player_key(tk)))
        if row is None or row["quote_changed_utc"] is None:
            continue
        row.update({"player": player, "team": team, "market": market, "threshold": thr, "game_id": gid})
        out.append(row)
    feeds = feed_status(asof, slate, runs, predictions_dir, snapshots_dir)
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "shadow_leg_status_%s.jsonl" % slate), "w") as fh:
        for r in out:
            fh.write(json.dumps(r, separators=(",", ":")) + "\n")
    with open(os.path.join(out_dir, "shadow_feed_status_%s.json" % slate), "w") as fh:
        json.dump({"schema": SCHEMA_FEED, "asof_utc": iso(ep(asof)), "slate": slate,
                   "rollup": feed_rollup(feeds), "feeds": feeds}, fh, indent=1)
    return out, feeds


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd")
    s = sub.add_parser("shadow"); s.add_argument("--slate", required=True); s.add_argument("--asof", required=True)
    s.add_argument("--log", required=True); s.add_argument("--runs", required=True); s.add_argument("--out", required=True)
    s.add_argument("--predictions"); s.add_argument("--snapshots")
    c = sub.add_parser("scout"); c.add_argument("--dir", required=True); c.add_argument("--out", required=True)
    a = ap.parse_args()
    if a.cmd == "shadow":
        legs, feeds = build_shadow(a.slate, a.asof, a.log, a.runs, a.out, a.predictions, a.snapshots)
        gates, hints = {}, {}
        for r in legs:
            gates[r["gate"]] = gates.get(r["gate"], 0) + 1
            hints[r["builder_hint"]] = hints.get(r["builder_hint"], 0) + 1
        print(json.dumps({"slate": a.slate, "legs": len(legs), "gates": gates, "builder_hint": hints, "feed_rollup": feed_rollup(feeds)}))
    elif a.cmd == "scout":
        rows = scout_rows(a.dir)
        with open(a.out, "w") as fh:
            for r in rows:
                fh.write(json.dumps(r, separators=(",", ":")) + "\n")
        print(json.dumps({"rows": len(rows), "rollup": scout_rollup(rows)}))
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
