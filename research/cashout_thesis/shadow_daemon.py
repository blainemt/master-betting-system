#!/usr/bin/env python3
"""GB-218 shadow daemon: thesis-driven cash-out recommendations for open Kalshi parlays. Never sells.

Each cycle:
  - read research/live_tracker/latest.json (open Kalshi tickets) and each ticket's receipt legs (data/real_bets)
  - evaluate every leg with OUR live leg-risk engine (in-game state from ESPN play-by-play/box; leg settlement from Kalshi GET)
  - read the combo sell bid read-only (GET /markets/{ticker}); the combo book is usually empty, then the sell value is unknown
  - decide (decision.py), append to decisions.jsonl, write recommendations for the Live Tracker:
        research/live_tracker/cashout_thesis_recommendations.json
  - grade finished tickets: first recommendation vs what holding paid
"""
from __future__ import annotations

import argparse
import fcntl
import glob
import importlib.util
import json
import os
import re
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
ROOT = Path("/workspace/master-betting")
sys.path.insert(0, str(HERE))
from ticket_eval import Context, eval_leg, parse_iso  # noqa
from decision import decide, net_proceeds  # noqa
import sell_path  # noqa

PT = ZoneInfo("America/Los_Angeles")
LATEST = ROOT / "research/live_tracker/latest.json"
TRACKER_OUT = ROOT / "research/live_tracker/cashout_thesis_recommendations.json"
DECISIONS = HERE / "decisions.jsonl"
GRADES = HERE / "grades.jsonl"
HEARTBEAT = HERE / "heartbeat.json"
STATE = HERE / "state.json"
_kq = None


def kq():
    global _kq
    if _kq is None:
        spec = importlib.util.spec_from_file_location("kq", "/tmp/kq.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _kq = mod
    return _kq


_mkt_cache: dict = {}


def market(ticker, max_age=60):
    c = _mkt_cache.get(ticker)
    if c and time.time() - c[0] < max_age:
        return c[1]
    try:
        st, b = kq().req("GET", "/trade-api/v2/markets/" + ticker)
        m = (b or {}).get("market", b) if st == 200 else None
    except Exception:
        m = None
    _mkt_cache[ticker] = (time.time(), m)
    return m


def receipt_for(name):
    tag = name.split(" · ")[0].strip()
    fs = sorted(glob.glob(str(ROOT / f"data/real_bets/*_{tag}.json")))
    for f in reversed(fs):
        try:
            d = json.loads(Path(f).read_text())
            if d.get("legs"):
                return d
        except Exception:
            continue
    return None


MIN_REAL_BID = 0.01
QUOTE_MAX_AGE_S = 600.0   # a recorded RFQ quote older than 10 min is not a current cash-out offer



def candidate_verdicts(d, legs_eval, payout, stake):
    """Shadow-only: what each preregistered candidate rule (H1-H8) would say at this moment."""
    import rules
    tp, net = d.get("our_ticket_p"), d.get("sell_net")
    if tp is None or not net or net <= 0 or not payout:
        return None
    open_legs = [l for l in legs_eval if l.get("state") not in ("won", "lost")]
    dead = bool(d.get("legacy_dead_legs"))
    clocks = []
    for l in open_legs:
        gc = l.get("game_clock")
        if isinstance(gc, (int, float)):
            clocks.append(float(gc))
        elif isinstance(gc, str):
            m = re.search(r"P(\d+)\s+(\d+):(\d+)", gc)
            if m:
                per, mm, ss = int(m.group(1)), int(m.group(2)), int(m.group(3))
                clocks.append((mm * 60 + ss) / 60 + max(0, 4 - per) * 12)
    ml = max(clocks) if clocks else None
    return {n: bool(rules.rule(n, tp, net, payout, stake, len(open_legs), ml, dead)) for n in rules.RULES}


def sell_quote(ticker, contracts):
    m = market(ticker, max_age=30)
    if not m:
        return None
    try:
        bid = float(m.get("yes_bid_dollars") or 0)
    except Exception:
        bid = 0.0
    # Combo books show dust bids (e.g. $0.0002) that are not a real cash-out offer.
    if bid < MIN_REAL_BID:
        return {"bid": bid, "net": None, "source": "market_book_empty" if bid <= 0 else "market_book_dust"}
    g, fee, net = net_proceeds(contracts, bid)
    return {"bid": bid, "net": net, "source": "market_book"}


def load_state():
    try:
        return json.loads(STATE.read_text())
    except Exception:
        return {"tickets": {}}


def save_json(path, obj):
    tmp = Path(str(path) + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1))
    os.replace(tmp, path)


def cycle(dry_sell=True):
    now = datetime.now(PT)
    latest = json.loads(LATEST.read_text())
    gen = parse_iso(latest.get("generated_at"))
    stale = gen is None or (datetime.now(timezone.utc) - gen).total_seconds() > 20 * 60
    ctx = Context(None)
    state = load_state()
    out_rows = []
    for row in latest.get("rows", []):
        if row.get("platform") != "Kalshi":
            continue
        name = row.get("name") or ""
        status = row.get("status")
        tstate = state["tickets"].setdefault(name, {"first_reco": None, "graded": False, "ticker": row.get("ticker")})
        if status != "live" or row.get("closed"):
            continue
        rc = receipt_for(name)
        if not rc:
            out_rows.append({"ticket": name, "decision": "NO_RECEIPT"})
            continue
        legs_eval = []
        for l in rc["legs"]:
            lt = l.get("ticker") or l.get("market_ticker")
            m = market(lt, max_age=90)
            res = (m or {}).get("result") or None
            legs_eval.append(eval_leg(l, ctx, res if res in ("yes", "no") else None))
        contracts = float(row.get("contracts") or rc.get("contracts") or 0)
        stake = float(row.get("stake") or rc.get("stake") or 0)
        payout = float(row.get("payout") or contracts)
        sell = sell_quote(row.get("ticker"), contracts)
        if (not sell or sell.get("net") is None) and row.get("ticker"):
            # Combo books are empty; use the latest recorded RFQ cash-out quote for this ticket (read-only lake).
            try:
                import quote_feed
                q = quote_feed.latest_quote(row.get("ticker"), contracts, max_age_s=QUOTE_MAX_AGE_S)
            except Exception:
                q = None
            if q:
                g, fee, net = net_proceeds(contracts, q["bid"])
                sell = {"bid": q["bid"], "net": net, "source": "rfq_quote_recorded", "quote_age_s": q.get("age_s")}
            elif sell is not None:
                sell = dict(sell, source=(sell.get("source") or "") + "+no_recent_rfq_quote")
        d = decide({"name": name, "stake": stake, "payout": payout}, legs_eval, sell)
        cand = candidate_verdicts(d, legs_eval, payout, stake)
        # market-implied ticket chance from the tracker, logged for comparison only (never used in the decision)
        kalshi_implied = row.get("hit_pct")
        rec = {"ts_pt": now.isoformat(timespec="seconds"), "ticket": name, "ticker": row.get("ticker"),
               "tracker_stale": stale, **d, "kalshi_implied_ticket_pct_logged_only": kalshi_implied,
               "legs": [{k: l.get(k) for k in ("ticker", "side", "state", "p", "thesis", "game_clock")} for l in legs_eval],
               "shadow": True, "candidates": cand}
        with open(DECISIONS, "a") as f:
            f.write(json.dumps(rec) + "\n")
        try:
            import sys as _tsys
            from pathlib import Path as _TPath
            _troot = str(_TPath(__file__).resolve().parents[2])
            if _troot not in _tsys.path:
                _tsys.path.append(_troot)
            from research.telemetry.lane_hooks import emit_cashout
            emit_cashout(rec)
        except Exception:
            pass

        if d["decision"] == "CASH_OUT" and not tstate.get("first_reco"):
            tstate["first_reco"] = {"rule_version": d.get("rule_version"), "ts_pt": rec["ts_pt"], "sell_net": d["sell_net"], "our_ticket_p": d["our_ticket_p"],
                                    "thesis": d["thesis"]}
            sell_path.execute(d, {"name": name, "ticker": row.get("ticker"), "contracts": contracts})
        out_rows.append({"ticket": name, "ticker": row.get("ticker"), "decision": d["decision"],
                         "our_ticket_p": d["our_ticket_p"], "hold_ev": d["hold_ev"], "sell_net": d["sell_net"], "sell_source": d.get("sell_source"),
                         "near_max": d.get("near_max"), "stake": stake, "payout": payout, "thesis": d["thesis"], "reasons": d["reasons"], "reason_code": d.get("reason_code"),
                         "candidates": cand, "rule_version": d.get("rule_version"), "dead_leg_reasons": d.get("dead_leg_reasons"), "legs": rec["legs"]})
    save_json(STATE, state)
    save_json(TRACKER_OUT, {"generated_at": now.isoformat(timespec="seconds"), "mode": "shadow",
                            "live_auto_cashout": "OFF", "note": "Thesis-driven cash-out recommendations (shadow). "
                            "Probabilities are ours from in-game state; Kalshi sell value is comparison only.",
                            "tickets": out_rows})
    grade(state, latest)
    save_json(STATE, state)
    save_json(HEARTBEAT, {"ts_pt": now.isoformat(timespec="seconds"), "tickets": len(out_rows),
                          "decisions": {r["decision"]: sum(1 for x in out_rows if x["decision"] == r["decision"]) for r in out_rows}})
    return out_rows


def hold_value(ticker, legs, contracts):
    """What holding paid: settlement revenue if settled; None if not settled yet."""
    m = market(ticker, max_age=120)
    if not m:
        return None
    res = m.get("result")
    if res == "yes":
        return float(contracts), "won"
    if res == "no":
        sv = m.get("settlement_value_dollars")
        try:
            v = float(sv) if sv is not None else 0.0
        except Exception:
            v = 0.0
        return float(contracts) * v, "lost"
    return None


def grade(state, latest):
    rows = {r.get("name"): r for r in latest.get("rows", [])}
    for name, ts in state["tickets"].items():
        if ts.get("graded") or not ts.get("ticker"):
            continue
        row = rows.get(name) or {}
        if row.get("status") == "live" and not row.get("closed"):
            continue
        contracts = float(row.get("contracts") or 0) or None
        hv = hold_value(ts["ticker"], None, contracts or 0)
        if hv is None:
            continue
        hold, outcome = hv
        fr = ts.get("first_reco")
        g = {"graded_pt": datetime.now(PT).isoformat(timespec="seconds"), "ticket": name, "ticker": ts["ticker"],
             "hold_paid": round(hold, 4), "hold_outcome": outcome, "recommended": bool(fr),
             "cashout_net": fr["sell_net"] if fr else None,
             "delta": round(fr["sell_net"] - hold, 4) if fr and fr.get("sell_net") is not None else None,
             "first_reco": fr, "source": "shadow"}
        with open(GRADES, "a") as f:
            f.write(json.dumps(g) + "\n")
        ts["graded"] = True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--loop", action="store_true")
    ap.add_argument("--interval", type=float, default=90.0)
    a = ap.parse_args()
    lockf = open(HERE / "daemon.lock", "w")
    try:
        fcntl.flock(lockf, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("already running")
        return 0
    while True:
        try:
            rows = cycle()
            print(datetime.now(PT).isoformat(timespec="seconds"), "cycle ok", len(rows),
                  {r["decision"]: sum(1 for x in rows if x["decision"] == r["decision"]) for r in rows}, flush=True)
        except Exception:
            traceback.print_exc()
        if not a.loop:
            break
        time.sleep(a.interval)
    return 0


if __name__ == "__main__":
    sys.exit(main())
