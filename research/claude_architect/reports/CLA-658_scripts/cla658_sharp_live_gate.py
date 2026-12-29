#!/usr/bin/env python3
"""CLA-658 shadow gate: reverse-engineered sharp recipes x live/sharp inputs.

RESEARCH / SHADOW ONLY. NEVER EXECUTED in the authoring runner (python3 was
refused). Reads JSONL, writes JSONL. Opens no database, no network, places
nothing, sends no RFQ. p_leg is always the current tight Kalshi mid.

Input leg row (one JSON object per line), all times epoch seconds UTC:
  {
    "sport": "nba", "ticker": "...", "side": "yes", "leg_class": "std_yes",
    "is_prop": true, "slate_date": "2026-12-28",
    "screen": {"ts": ..., "ask": 0.89, "bid": 0.87, "last_change_ts": ...},
    "submit": {"ts": ..., "ask": 0.89, "bid": 0.88, "last_change_ts": ...},
    "book_screen": {"snap_ts": ..., "last_update": ..., "kind": "one_sided",
                    "over_raw_implied": [0.93, 0.94], "two_way": null},
    "book_submit": {...same shape...},
    "news": {"evaluated": true, "events": [{"ts": ..., "kind": "OUT",
             "rel": "team", "min10": 31.0}]},
    "game": {"start_ts": ..., "status": "pre"},
    "nhl": {"goalie_confirmed": false, "p1_start": 0.55, "goalie_sensitive": true}
  }
two_way, when present: [[p_over_book1, p_under_book1], ...] as decimal implied probabilities.

Usage:
  python3 cla658_sharp_live_gate.py --legs legs.jsonl --out shadow.jsonl
  python3 cla658_sharp_live_gate.py --selftest
"""
import argparse
import datetime as _dt
import json
import math
import statistics
import sys

SCHEMA = "cla658.sharp_live_gate.v1"
CORE_SPORTS = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}

# Constants (report section 5.2). Thresholds come from earlier briefs / the
# external recipe, not tuned here, except S658_K (fit Dec 15-20, shadow only).
DELTA = {"yes": -0.2698, "no": -0.4890}      # CLA-285 one-sided calibration, fit Dec 15-20
DELTA_FIT_WINDOW = "2026-12-15..2026-12-20"
ONE_SIDED_MARGIN = 1.07
MAX_K_AGE_S = 5400                           # G-AGE 90 min
MAX_K_WIDTH = 0.05
STEAM_DROP = -0.02                           # G-STEAM
BOOK_MOVE_AGAINST = -0.02                    # G-MOVE
MAX_SYNC_S = 300                             # book snapshot within 5 min of Kalshi quote
NEWS_WINDOW_S = 1200                         # G-NEWS 20 min
NEWS_MIN_MINUTES = 20.0
INPLAY_GUARD_S = 60
GOALIE_P1_MIN = 0.60
S658_GAP = 0.03
S658_K = 0.618                               # shadow log-odds shift (T5 W1 fit)


def _clip(p, lo=0.001, hi=0.999):
    return min(hi, max(lo, p))


def logit(p):
    p = _clip(p)
    return math.log(p / (1.0 - p))


def sigmoid(z):
    return 1.0 / (1.0 + math.exp(-z))


def power_devig(p_over, p_under, iters=60):
    """Return k-power devigged P(over): find k with p_over**k + p_under**k = 1."""
    lo, hi = 0.5, 5.0
    for _ in range(iters):
        k = (lo + hi) / 2.0
        s = p_over ** k + p_under ** k
        if s > 1.0:
            lo = k
        else:
            hi = k
    k = (lo + hi) / 2.0
    return p_over ** k


def book_side_prob(book, side):
    """Our-side book probability, or (None, 'none')."""
    if not book:
        return None, "none"
    tw = book.get("two_way")
    if tw:
        vals = [power_devig(o, u) for o, u in tw if o and u]
        if vals:
            po = statistics.median(vals)
            return (po if side == "yes" else 1.0 - po), "two_way_power"
    raw = book.get("over_raw_implied")
    if raw:
        ro = _clip(statistics.median(raw) / ONE_SIDED_MARGIN)
        po = sigmoid(logit(ro) + DELTA[side])
        # DELTA is fitted on the side's own rows, applied to the Over probability
        return (po if side == "yes" else 1.0 - po), "one_sided_cal"
    return None, "none"


def _mid(q):
    if not q or q.get("ask") is None or q.get("bid") is None:
        return None
    return (q["ask"] + q["bid"]) / 2.0


def features(leg, now=None):
    s, x = leg.get("screen") or {}, leg.get("submit") or leg.get("screen") or {}
    t = x.get("ts") if now is None else now
    f = {}
    f["k_ask"], f["k_bid"] = x.get("ask"), x.get("bid")
    f["k_mid"] = _mid(x)
    f["k_w"] = (x["ask"] - x["bid"]) if f["k_mid"] is not None else None
    lc = x.get("last_change_ts")
    f["k_age_s"] = (t - lc) if (t is not None and lc is not None) else None
    ms = _mid(s)
    f["k_move"] = (f["k_mid"] - ms) if (f["k_mid"] is not None and ms is not None) else 0.0

    side = leg.get("side", "yes")
    bs, bx = leg.get("book_screen"), leg.get("book_submit") or leg.get("book_screen")
    pbx, kind = book_side_prob(bx, side)
    pbs, _ = book_side_prob(bs, side)
    f["bk_p"], f["bk_kind"] = pbx, kind
    f["bk_n_books"] = len((bx or {}).get("two_way") or (bx or {}).get("over_raw_implied") or [])
    lu = (bx or {}).get("last_update")
    f["bk_age_s"] = (t - lu) if (t is not None and lu is not None) else None
    snap = (bx or {}).get("snap_ts")
    f["bk_sync_s"] = abs(snap - x["ts"]) if (snap is not None and x.get("ts") is not None) else None
    f["gap"] = (pbx - f["k_mid"]) if (pbx is not None and f["k_mid"] is not None) else None
    f["bk_move"] = (pbx - pbs) if (pbx is not None and pbs is not None) else None

    news = leg.get("news") or {}
    if not news.get("evaluated"):
        f["news_flag"], f["news_kind"], f["news_age_s"] = None, None, None
    else:
        start = (s.get("ts") or t or 0) - NEWS_WINDOW_S
        hits = [e for e in news.get("events", [])
                if e.get("ts") is not None and e["ts"] >= start
                and (e.get("rel") == "own" or (e.get("min10") or 0) >= NEWS_MIN_MINUTES)]
        if hits:
            last = max(hits, key=lambda e: e["ts"])
            f["news_flag"], f["news_kind"] = True, last.get("kind")
            f["news_age_s"] = (t - last["ts"]) if t is not None else None
        else:
            f["news_flag"], f["news_kind"], f["news_age_s"] = False, None, None

    g = leg.get("game") or {}
    st = g.get("start_ts")
    if st is None or t is None:
        f["in_play"] = True                       # fail closed
    else:
        f["in_play"] = (t >= st - INPLAY_GUARD_S) or g.get("status") not in (None, "pre")
    n = leg.get("nhl") or {}
    f["goalie_confirmed"] = n.get("goalie_confirmed")
    f["p1_start"] = n.get("p1_start")
    f["goalie_sensitive"] = bool(n.get("goalie_sensitive"))
    return f


def gates(leg, f):
    """First match wins. Returns (gate, verdict, not_evaluated list)."""
    ne = []
    if f["bk_p"] is None or f["bk_sync_s"] is None:
        ne.append("G-MOVE")
    if f["news_flag"] is None:
        ne.append("G-NEWS")
    if leg.get("sport") == "nhl" and f["goalie_sensitive"] and f["p1_start"] is None \
            and not f["goalie_confirmed"]:
        ne.append("G-GOALIE")
    if f["k_mid"] is None:
        return "G-AGE", "BLOCK", ne
    if f["in_play"]:
        return "G-INPLAY", "BLOCK", ne
    if (f["k_age_s"] is None or f["k_age_s"] > MAX_K_AGE_S) or f["k_w"] > MAX_K_WIDTH + 1e-9:
        return "G-AGE", "REQUOTE", ne
    if f["k_move"] <= STEAM_DROP + 1e-9:
        return "G-STEAM", "RESCREEN", ne
    if (f["bk_move"] is not None and f["bk_sync_s"] is not None
            and f["bk_sync_s"] <= MAX_SYNC_S and f["bk_move"] <= BOOK_MOVE_AGAINST + 1e-9):
        return "G-MOVE", "REQUOTE", ne
    if f["news_flag"] is None:
        return "G-NEWS", "NOT_EVALUATED", ne
    if f["news_flag"]:
        return "G-NEWS", "HOLD", ne
    if leg.get("sport") == "nhl" and f["goalie_sensitive"] and not f["goalie_confirmed"]:
        if f["p1_start"] is None:
            return "G-GOALIE", "NOT_EVALUATED", ne
        if f["p1_start"] < GOALIE_P1_MIN:
            return "G-GOALIE", "HOLD", ne
    return "PASS", "PASS", ne


def s658(leg, f):
    flag = (leg.get("sport") == "nba" and bool(leg.get("is_prop"))
            and f["bk_kind"] == "one_sided_cal" and f["gap"] is not None
            and f["bk_sync_s"] is not None and f["bk_sync_s"] <= MAX_SYNC_S
            and f["gap"] >= S658_GAP - 1e-9)
    p_shadow = sigmoid(logit(f["k_mid"]) + S658_K) if (flag and f["k_mid"] is not None) else None
    return flag, p_shadow


def mismatch_flag(leg, f):
    return (leg.get("sport") == "ncaab" and leg.get("leg_class") in ("spread", "tail_total")
            and f["gap"] is not None and f["gap"] >= S658_GAP - 1e-9)


def shadow_row(leg, stage="submit", now=None):
    if leg.get("sport") not in CORE_SPORTS:
        raise ValueError("non-core sport rejected: %r" % leg.get("sport"))
    f = features(leg, now)
    gate, verdict, ne = gates(leg, f)
    flag, p_shadow = s658(leg, f)
    ts = now if now is not None else (leg.get("submit") or leg.get("screen") or {}).get("ts")
    row = {
        "schema": SCHEMA,
        "eval_ts": _dt.datetime.fromtimestamp(ts, _dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if ts else None,
        "stage": stage, "slate_date": leg.get("slate_date"), "sport": leg.get("sport"),
        "ticker": leg.get("ticker"), "side": leg.get("side"), "leg_class": leg.get("leg_class"),
        "delta_yes": DELTA["yes"], "delta_no": DELTA["no"], "delta_fit_window": DELTA_FIT_WINDOW,
        "gate": gate, "verdict": verdict, "not_evaluated": ne,
        "p_leg": f["k_mid"], "s658_flag": flag, "p_shadow": p_shadow,
        "mismatch_flag": mismatch_flag(leg, f),
        "placed": None, "ticket_label": None, "outcome": None,
    }
    for k in ("k_mid", "k_ask", "k_bid", "k_w", "k_age_s", "k_move", "bk_p", "bk_kind",
              "bk_n_books", "bk_age_s", "bk_sync_s", "bk_move", "gap", "news_flag",
              "news_kind", "news_age_s", "in_play", "goalie_confirmed", "p1_start"):
        row[k] = f[k]
    return row


def rank(rows):
    """Survivors only; tiers of 5c on p_leg, S658-1 first within a tier, then p_leg."""
    ok = [r for r in rows if r["verdict"] == "PASS"]
    return sorted(ok, key=lambda r: (-math.floor(r["p_leg"] * 20), not r["s658_flag"], -r["p_leg"]))


def _selftest():
    assert abs(power_devig(0.5, 0.5) - 0.5) < 1e-9
    p, kind = book_side_prob({"over_raw_implied": [0.963, 0.963]}, "yes")
    assert kind == "one_sided_cal" and abs(p - sigmoid(logit(0.9) - 0.2698)) < 1e-9
    base = {"sport": "nba", "ticker": "T", "side": "yes", "leg_class": "std_yes", "is_prop": True,
            "slate_date": "2026-12-28",
            "screen": {"ts": 1000, "ask": 0.88, "bid": 0.86, "last_change_ts": 900},
            "submit": {"ts": 4000, "ask": 0.88, "bid": 0.86, "last_change_ts": 3900},
            "book_screen": {"snap_ts": 1000, "last_update": 990, "over_raw_implied": [0.99]},
            "book_submit": {"snap_ts": 3950, "last_update": 3940, "over_raw_implied": [0.99]},
            "news": {"evaluated": True, "events": []},
            "game": {"start_ts": 10000, "status": "pre"}}
    r = shadow_row(base)
    assert r["verdict"] == "PASS" and abs(r["p_leg"] - 0.87) < 1e-9, r
    assert r["s658_flag"] is True and r["p_shadow"] > 0.87          # book 0.902 vs mid 0.87
    import copy
    b = copy.deepcopy(base); b["submit"]["ask"], b["submit"]["bid"] = 0.86, 0.84
    assert shadow_row(b)["gate"] == "G-STEAM"
    b = copy.deepcopy(base); b["book_submit"]["over_raw_implied"] = [0.93]
    assert shadow_row(b)["gate"] == "G-MOVE"
    b = copy.deepcopy(base); b["news"] = {"evaluated": False}
    r2 = shadow_row(b); assert r2["verdict"] == "NOT_EVALUATED" and "G-NEWS" in r2["not_evaluated"]
    b = copy.deepcopy(base); b["news"]["events"] = [{"ts": 3500, "kind": "OUT", "rel": "team", "min10": 30}]
    assert shadow_row(b)["verdict"] == "HOLD"
    b = copy.deepcopy(base); b["game"]["start_ts"] = 4030
    assert shadow_row(b)["gate"] == "G-INPLAY"
    b = copy.deepcopy(base); b["submit"]["last_change_ts"] = 4000 - 5401
    assert shadow_row(b)["gate"] == "G-AGE"
    b = copy.deepcopy(base); b["sport"] = "nhl"; b["nhl"] = {"goalie_confirmed": False, "p1_start": 0.4, "goalie_sensitive": True}
    assert shadow_row(b)["gate"] == "G-GOALIE"
    b = copy.deepcopy(base); b["sport"] = "tennis"
    try:
        shadow_row(b); raise AssertionError("tennis accepted")
    except ValueError:
        pass
    print("selftest ok")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--legs")
    ap.add_argument("--out")
    ap.add_argument("--stage", default="submit")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        _selftest()
        return 0
    if not (a.legs and a.out):
        ap.error("--legs and --out are required")
    with open(a.legs) as fi, open(a.out, "w") as fo:
        for line in fi:
            line = line.strip()
            if line:
                fo.write(json.dumps(shadow_row(json.loads(line), a.stage)) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
