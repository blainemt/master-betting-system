#!/usr/bin/env python3
"""CLA-700 phase + quote-shape gate v3 (shadow only, research prototype).

Port of stage_v3.jq (the jq body that produced shadow_v3_dec26_pregame.jsonl and
shadow_v3_dec26_live.jsonl), with the fixes listed below.  UNEXECUTED: python3
needs approval in the runner where this was written, so neither this file nor
test_cla700_gate_v3.py has been run.  The jq stage is the executed reference.

Shadow only.  This module never places orders, never sends or accepts RFQs,
never opens a database and never touches the network.  It reads one prewarm
pool JSON (and optionally an ESPN start side file) and writes JSONL rows with
schema ``cla700.phase_shape_gate.v3``.

Rules (ids are the strings written to ``blocks`` / ``holds``):
  blocks: ncaab_excluded, start_clock_untrusted, in_game_on_pregame_ticket,
          ask_missing, live_non_tight_book, prot_yes_under_96c,
          below_floor_on_p_shadow, moneyline_no_not_allowed (port only)
  holds:  requote_non_tight_book, quote_stale
  flags:  pool_phase_stale:<pool>-><v3>, kalshi_clock_implies_started,
          p_shadow_ask_minus_5c (port only, non-blocked rows priced off the ask)

Differences from stage_v3.jq (all intentional):
  (a) leg_type game_total_no maps to family booster_no (jq: "game_total_no").
  (b) kalshi_clock_implies_started fires when phase is pregame OR unknown
      (jq: pregame only, so it never fired on the untrusted-clock legs).
  (c) quote clock: a per-leg quote_ts if present, else the pool document's
      generated_pt (CLA-677 v2 defect V1); recorded in ``quote_clock``.
  (d) t_submit default: live mode = pool generated time, pregame = generated +
      lag (V2); an explicit --t-submit must carry a UTC offset (V9).
  (e) ESPN starts keyed by "<SPORT>|<full game_key>" so NBA/NHL teams sharing
      letters cannot collide (jq keyed the 6-letter suffix and only for NBA
      games with token 26DEC26).  A "<SPORT>|<suffix>" key is accepted as a
      fallback and documented as collision-prone.
  (g) moneyline NO is blocked (the placer rejects player/non-team NO);
      team-total YES stays allowed (V5, V6).
  (i) gates dict L0/QS/PRICE/QUOTE_AGE/N1/X1; N1 and X1 are NOT_EVALUATED
      because the pool carries no stamped injury-change or bookmaker time;
      injury_status is copied into the row (V8).
  (n) the p_shadow_ask_minus_5c flag is set only on non-blocked rows (V11).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime, timedelta, timezone

SCHEMA = "cla700.phase_shape_gate.v3"
CORE_SPORTS = {"NBA", "NFL", "NHL", "MLB", "NCAAF", "NCAAB"}  # NCAAB then blocked
TRUSTED_CLOCKS = {"espn+odds_api", "espn_scoreboard", "odds_api_commence"}
ESPN_CODE_MAP = {"WSH": "WAS", "UTAH": "UTA", "NO": "NOP", "GS": "GSW", "NY": "NYK", "SA": "SAS"}
MONTHS = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
          "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12}
MON_ABBR = {v: k for k, v in MONTHS.items()}
PT_OFFSET = timedelta(hours=-8)  # December: PST

# thresholds (same literals as stage_v3.jq)
PREGAME_MIN_MINUTES = 2.0          # mins_to_start >= 2 -> pregame
TIGHT_MAX_WIDTH = 0.045            # width <= 0.045 -> TIGHT (j650 TIGHT = 1-4c)
WIDE_MAX_WIDTH = 0.075             # 0.045 < width <= 0.075 -> WIDE
MIN_BID = 0.30                     # bid < 0.30 -> ONESIDED
LIVE_HAIRCUT = 0.05                # non-tight p_shadow = ask - 0.05
PROT_YES_MIN_ASK = 0.96
ODDS_TOKEN_WINDOW_S = 129600       # 36 h around token date 20:00Z
KALSHI_LAG_S = 10800               # Kalshi occurrence runs ~3 h late (CLA-649)
PREGAME_QUOTE_MAX_MIN = 90
LIVE_QUOTE_MAX_MIN = 2


# ----------------------------------------------------------------- helpers
def jq_round(x: float, places: int = 0) -> float:
    """jq/C round(): half away from zero (Python round() is banker's)."""
    k = 10 ** places
    y = x * k
    return math.copysign(math.floor(abs(y) + 0.5), y) / k


def parse_iso(s):
    """Parse ISO strings seen in pools/ESPN: ...Z, ...+00:00, ...-08:00, YYYY-MM-DDTHH:MMZ.
    Returns an aware datetime or None.  Naive strings are rejected (None)."""
    if s is None or s == "":
        return None
    t = s.strip()
    if t.endswith("Z"):
        t = t[:-1] + "+00:00"
    try:
        d = datetime.fromisoformat(t)
    except ValueError:
        return None
    if d.tzinfo is None:
        return None
    return d.astimezone(timezone.utc)


def parse_t_submit(s: str) -> datetime:
    """--t-submit must carry an explicit offset (V9)."""
    t = s.strip()
    if t.endswith("Z"):
        t = t[:-1] + "+00:00"
    d = datetime.fromisoformat(t)  # raises ValueError on garbage
    if d.tzinfo is None:
        raise ValueError("t_submit must carry a UTC offset, e.g. 2026-12-26T19:34:00-08:00")
    return d.astimezone(timezone.utc)


def token_date(game_key):
    """'26DEC26DETCHI' -> 2026-12-26T20:00Z (the jq tokd)."""
    if not game_key or len(game_key) < 7:
        return None
    try:
        y = 2000 + int(game_key[0:2])
        m = MONTHS[game_key[2:5]]
        d = int(game_key[5:7])
    except (KeyError, ValueError):
        return None
    return datetime(y, m, d, 20, 0, tzinfo=timezone.utc)


def to_iso_z(d):
    return None if d is None else d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def family(leg) -> str:
    lt = leg.get("leg_type")
    if lt == "prot_yes_floor":
        return "prot_floor_yes"
    if lt in ("spread_no", "tail_total_no", "team_total_no", "game_total_no"):  # fix (a)
        return "booster_no"
    if lt == "team_total_yes":
        return "team_total_yes"
    if lt == "moneyline_yes":
        return "moneyline_yes"
    if lt == "moneyline_no" or (leg.get("kind") == "moneyline" and leg.get("side") == "no"):
        return "moneyline_no"
    return lt or "other"


def quote_shape(ask, bid):
    if ask is None:
        return "NOQUOTE", None
    width = (ask - bid) if bid is not None else None
    if bid is None or MIN_BID > bid or width > WIDE_MAX_WIDTH:
        return "ONESIDED", width
    if width > TIGHT_MAX_WIDTH:
        return "WIDE", width
    return "TIGHT", width


# ----------------------------------------------------------------- ESPN starts
def espn_starts_from_scoreboard(doc, sport="NBA"):
    """ESPN scoreboard JSON -> {"NBA|26DEC26DETCHI": aware dt}.  The date token is the
    Pacific calendar date of the scheduled start (Kalshi tokens are local dates)."""
    out = {}
    for ev in doc.get("events", []):
        name = ev.get("shortName") or ""
        if " @ " not in name:
            continue
        away, home = [ESPN_CODE_MAP.get(x, x) for x in name.split(" @ ")]
        st = parse_iso(ev.get("date"))
        if st is None:
            continue
        pt = st + PT_OFFSET
        tok = "%02d%s%02d" % (pt.year % 100, MON_ABBR[pt.month], pt.day)
        out["%s|%s%s%s" % (sport, tok, away, home)] = st
    return out


def load_espn_side_file(path):
    with open(path) as fh:
        raw = json.load(fh)
    out = {}
    for k, v in raw.items():
        d = parse_iso(v)
        if d is not None:
            out[k] = d
    return out


def espn_lookup(espn, sport, game_key):
    if not espn or not game_key:
        return None
    full = espn.get("%s|%s" % (sport, game_key))
    if full is not None:
        return full
    return espn.get("%s|%s" % (sport, game_key[7:]))  # collision-prone fallback


# ----------------------------------------------------------------- core gate
def gate_leg(leg, generated_pt, t_submit, mode="pregame", floor=0.85, espn=None):
    """Score one pool leg.  generated_pt: the pool document's generated_pt string.
    t_submit: aware datetime.  Returns a shadow row dict."""
    if mode not in ("pregame", "live"):
        raise ValueError("mode must be pregame or live")
    g = parse_iso(generated_pt)
    if g is None:
        raise ValueError("pool generated_pt missing or without offset")
    ts = t_submit

    # quote clock, fix (c)
    q_leg = parse_iso(leg.get("quote_ts")) if leg.get("quote_ts") else None
    q_at, quote_clock = (q_leg, "leg_quote_ts") if q_leg is not None else (g, "pool_generated")
    q_age = (ts - q_at).total_seconds() / 60.0

    a, b = leg.get("side_ask"), leg.get("side_bid")
    qs, w = quote_shape(a, b)
    if qs == "TIGHT":
        p = (a + b) / 2
    elif a is not None:
        p = a - LIVE_HAIRCUT
    else:
        p = None

    sport = leg.get("sport") or ""
    gk = leg.get("game_key") or ""
    es = espn_lookup(espn, sport, gk)
    oc = parse_iso(leg.get("sharp_commence_utc")) if leg.get("start_source") == "odds_api_commence" else None
    td = token_date(gk)
    oc_ok = oc is not None and td is not None and abs((oc - td).total_seconds()) < ODDS_TOKEN_WINDOW_S
    cands = [x for x in (es, oc if oc_ok else None) if x is not None]
    st = min(cands) if cands else None
    if es is not None and oc_ok:
        cs = "espn+odds_api"
    elif es is not None:
        cs = "espn_scoreboard"
    elif oc_ok:
        cs = "odds_api_commence"
    else:
        cs = leg.get("start_source") or "none"
    m = None if st is None else (st - ts).total_seconds() / 60.0
    if m is None:
        ph = "unknown"
    elif m >= PREGAME_MIN_MINUTES:
        ph = "pregame"
    else:
        ph = "live"
    ko = parse_iso(leg.get("occurrence_utc"))
    k_started = ko is not None and ts >= ko - timedelta(seconds=KALSHI_LAG_S)
    f = family(leg)

    blocks = []
    if sport.lower() == "ncaab":
        blocks.append("ncaab_excluded")
    if ph == "unknown":
        blocks.append("start_clock_untrusted")
    if ph == "live" and mode == "pregame":
        blocks.append("in_game_on_pregame_ticket")
    if qs == "NOQUOTE":
        blocks.append("ask_missing")
    if ph == "live" and qs != "TIGHT":
        blocks.append("live_non_tight_book")
    if f == "prot_floor_yes" and a is not None and PROT_YES_MIN_ASK > a:
        blocks.append("prot_yes_under_96c")
    if p is not None and floor > p:
        blocks.append("below_floor_on_p_shadow")
    if f == "moneyline_no":  # fix (g), port only
        blocks.append("moneyline_no_not_allowed")

    holds = []
    if ph == "pregame" and qs in ("WIDE", "ONESIDED"):
        holds.append("requote_non_tight_book")
    if (ph == "pregame" and q_age > PREGAME_QUOTE_MAX_MIN) or (ph == "live" and q_age > LIVE_QUOTE_MAX_MIN):
        holds.append("quote_stale")

    pool_phase = leg.get("phase")
    flags = []
    if pool_phase != ph:
        flags.append("pool_phase_stale:%s->%s" % (pool_phase or "", ph))
    if k_started and ph in ("pregame", "unknown"):  # fix (b)
        flags.append("kalshi_clock_implies_started")
    if not blocks and qs != "TIGHT" and p is not None:  # fix (n)
        flags.append("p_shadow_ask_minus_5c")

    action = "block" if blocks else ("hold" if holds else "pass")

    def gstate(block_ids, hold_ids=()):
        if any(x in blocks for x in block_ids):
            return "BLOCK"
        if any(x in holds for x in hold_ids):
            return "HOLD"
        return "PASS"

    gates = {
        "L0": gstate(("start_clock_untrusted", "in_game_on_pregame_ticket", "ncaab_excluded")),
        "QS": gstate(("ask_missing", "live_non_tight_book"), ("requote_non_tight_book",)),
        "PRICE": gstate(("prot_yes_under_96c", "below_floor_on_p_shadow", "moneyline_no_not_allowed")),
        "QUOTE_AGE": gstate((), ("quote_stale",)),
        "N1": "NOT_EVALUATED",
        "X1": "NOT_EVALUATED",
    }

    return {
        "schema": SCHEMA,
        "pool_generated_pt": generated_pt,
        "t_submit": to_iso_z(ts),
        "ticket_mode": mode,
        "ticker": leg.get("ticker"),
        "side": leg.get("side"),
        "sport": leg.get("sport"),
        "series": leg.get("series"),
        "game_key": leg.get("game_key"),
        "player": leg.get("player"),
        "family": f,
        "phase": ph,
        "phase_pool": pool_phase,
        "clock_source": cs,
        "start_trusted_utc": to_iso_z(st),
        "mins_to_start": None if m is None else jq_round(m, 1),
        "espn_odds_gap_min": ((oc - es).total_seconds() / 60.0) if (es is not None and oc_ok) else None,
        "kalshi_implied_started": k_started,
        "ask": a,
        "bid": b,
        "width": w,
        "quote_shape": qs,
        "quote_clock": quote_clock,
        "quote_age_min": jq_round(q_age),
        "p_shadow": None if p is None else jq_round(p, 3),
        "injury_status": leg.get("injury_status"),
        "gates": gates,
        "blocks": blocks,
        "holds": holds,
        "flags": flags,
        "action": action,
    }


def default_t_submit(generated_pt, mode, lag_min=15):
    g = parse_iso(generated_pt)
    if g is None:
        raise ValueError("pool generated_pt missing or without offset")
    return g if mode == "live" else g + timedelta(minutes=lag_min)


def gate_pool(pool_doc, mode="pregame", floor=0.85, lag_min=15, espn=None, t_submit=None):
    gen = pool_doc.get("generated_pt")
    ts = t_submit if t_submit is not None else default_t_submit(gen, mode, lag_min)
    return [gate_leg(leg, gen, ts, mode=mode, floor=floor, espn=espn) for leg in pool_doc.get("legs", [])]


# ----------------------------------------------------------------- consumers
def late_slate_live_games(rows) -> int:
    """L0-LS: distinct games whose recomputed phase is live (replaces count_live_games on pool phase)."""
    return len({r.get("game_key") for r in rows if r.get("phase") == "live"})


def late_slate_source(rows):
    """L0-LS: late-slate mode may only source from games that have not started."""
    return [r for r in rows if r.get("phase") == "pregame"]


def ticket_audit(rows, mode="pregame"):
    """Pre-bet audit: a pregame ticket FAILS if any leg is not pregame on the
    trusted clock, or its clock is untrusted.  Any blocked leg also fails."""
    in_game = [r["ticker"] for r in rows if r.get("phase") != "pregame"]
    untrusted = [r["ticker"] for r in rows if r.get("clock_source") not in TRUSTED_CLOCKS]
    blocked = [r["ticker"] for r in rows if r.get("action") == "block"]
    reasons = []
    if mode == "pregame" and in_game:
        reasons.append("leg_not_pregame_at_submit")
    if untrusted:
        reasons.append("leg_clock_untrusted")
    if blocked:
        reasons.append("leg_blocked")
    return {
        "status": "FAIL" if reasons else "PASS",
        "ticket_mode": mode,
        "n_legs": len(rows),
        "n_not_pregame": len(in_game),
        "n_untrusted_clock": len(untrusted),
        "n_blocked": len(blocked),
        "reasons": reasons,
        "failing_tickers": sorted(set(in_game + untrusted + blocked)),
    }


def dabble16_replace(slate_legs, pool_rows):
    """Keep a Dabble slip at exactly 16 legs: replace every leg whose phase is not
    pregame with the highest-p_shadow passing pool row from a player not already
    on the slip (and a ticker not already on it).  Raises ValueError if impossible."""
    if len(slate_legs) != 16:
        raise ValueError("Dabble slips are exactly 16 legs; got %d" % len(slate_legs))
    keep = [dict(x) for x in slate_legs if x.get("phase") == "pregame"]
    need = 16 - len(keep)
    players = {x.get("player") for x in keep}
    tickers = {x.get("ticker") for x in keep}
    # players on legs being replaced are also excluded (switch player, never re-use)
    players |= {x.get("player") for x in slate_legs if x.get("phase") != "pregame"}
    cands = sorted(
        (r for r in pool_rows if r.get("action") == "pass" and r.get("phase") == "pregame"
         and r.get("player") and r.get("p_shadow") is not None),
        key=lambda r: (-r["p_shadow"], r.get("ticker") or ""))
    added = []
    for r in cands:
        if len(added) == need:
            break
        if r.get("player") in players or r.get("ticker") in tickers:
            continue
        added.append({"player": r["player"], "game_key": r.get("game_key"), "phase": r["phase"],
                      "ticker": r.get("ticker"), "side": r.get("side"), "p_shadow": r["p_shadow"],
                      "replaced": True})
        players.add(r["player"])
        tickers.add(r.get("ticker"))
    if len(added) < need:
        raise ValueError("cannot keep 16 legs: need %d replacements, found %d" % (need, len(added)))
    out = keep + added
    assert len(out) == 16
    return out


def time_ticket_legs(rows, starts):
    """Post-mortem timing of placed ticket legs (the Dec 26 out-of-sample join).
    rows: dicts with a game key in "game" (or "game_key") and a placement time "ts"
    (ISO with offset).  starts: {game_key: aware datetime | ISO string} from a
    trusted clock (ESPN scoreboard, else Odds API commence).  Adds
    ld = minutes from placement to start (negative = placed in-game) and
    timing in {"pregame", "in_game", "untimed_leg" (blank ts), "untimed_game"}."""
    norm = {k: (parse_iso(v) if isinstance(v, str) else v) for k, v in (starts or {}).items()}
    out = []
    for r in rows:
        gk = r.get("game") or r.get("game_key")
        placed = parse_iso(r.get("ts")) if r.get("ts") else None
        st = norm.get(gk)
        if placed is None:
            ld, timing = None, "untimed_leg"
        elif st is None:
            ld, timing = None, "untimed_game"
        else:
            ld = (st - placed).total_seconds() / 60.0
            timing = "in_game" if ld <= 0 else "pregame"
        out.append(dict(r, ld=ld, timing=timing))
    return out


# ----------------------------------------------------------------- selftest / CLI
def _selftest():
    gen = "2026-12-26T19:27:18-08:00"
    espn = {"NBA|26DEC26MEMLAC": parse_iso("2026-12-27T03:30Z")}
    base = {"ticker": "T", "side": "no", "sport": "NBA", "leg_type": "spread_no", "kind": "spread",
            "phase": "pregame", "side_ask": 0.99, "side_bid": 0.98, "game_key": "26DEC27MEMLAL",
            "start_source": "odds_api_commence", "sharp_commence_utc": "2026-12-28T02:10:00Z",
            "occurrence_utc": "2026-12-28T05:00:00+00:00"}
    ts = default_t_submit(gen, "pregame")
    r = gate_leg(base, gen, ts, espn=espn)
    assert r["action"] == "pass" and r["phase"] == "pregame" and r["p_shadow"] == 0.985, r
    live = dict(base, game_key="26DEC26MEMLAC", sharp_commence_utc="2026-12-27T03:40:00Z")
    r = gate_leg(live, gen, ts, espn=espn)
    assert r["phase"] == "live" and "in_game_on_pregame_ticket" in r["blocks"], r
    assert r["clock_source"] == "espn+odds_api" and r["espn_odds_gap_min"] == 10.0, r
    unk = dict(base, start_source="kalshi_occurrence_datetime(unreliable)", sharp_commence_utc=None,
               game_key="26DEC26WASMIN", sport="NFL", occurrence_utc="2026-12-27T04:00:00+00:00")
    r = gate_leg(unk, gen, ts, espn=espn)
    assert r["blocks"] == ["start_clock_untrusted"] and "kalshi_clock_implies_started" in r["flags"], r
    print("selftest ok (4 cases)")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pool")
    ap.add_argument("--out")
    ap.add_argument("--mode", choices=("pregame", "live"), default="pregame")
    ap.add_argument("--floor", type=float, default=0.85)
    ap.add_argument("--lag-min", type=float, default=15)
    ap.add_argument("--t-submit", help="ISO time WITH offset; default: build+lag (pregame) or build (live)")
    ap.add_argument("--espn-starts", help='JSON side file {"NBA|26DEC26DETCHI": "2026-12-27T01:00Z"}')
    ap.add_argument("--espn-scoreboard", help="ESPN NBA scoreboard JSON (schedule fields only)")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        _selftest()
        return 0
    if not args.pool or not args.out:
        ap.error("--pool and --out are required unless --selftest")
    espn = {}
    if args.espn_scoreboard:
        with open(args.espn_scoreboard) as fh:
            espn.update(espn_starts_from_scoreboard(json.load(fh), "NBA"))
    if args.espn_starts:
        espn.update(load_espn_side_file(args.espn_starts))
    ts = parse_t_submit(args.t_submit) if args.t_submit else None
    with open(args.pool) as fh:
        pool = json.load(fh)
    rows = gate_pool(pool, mode=args.mode, floor=args.floor, lag_min=args.lag_min, espn=espn, t_submit=ts)
    with open(args.out, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r, separators=(",", ":")) + "\n")
    summary = {"rows": len(rows),
               "action": {k: sum(1 for r in rows if r["action"] == k) for k in ("pass", "hold", "block")},
               "late_slate_live_games": late_slate_live_games(rows)}
    print(json.dumps(summary))
    return 0


if __name__ == "__main__":
    sys.exit(main())
