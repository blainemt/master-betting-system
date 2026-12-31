#!/usr/bin/env python3
"""GB-218 timeline backfill: replay every candidate cash-out rule along observed RFQ cash-out quotes.

For each of our Dec 30 tickets that has recorded RFQ cash-out quotes (quote_feed.py, read-only), evaluate
OUR live ticket probability from in-game state as of each quote (best YES bid per RFQ, net of fees), and
apply the shadow decision (H5 band + EV/thesis) and each preregistered candidate H1-H8.
A rule's cash-out for a ticket is its FIRST CASH_OUT moment while we still held the ticket (before Blaine's
actual sale, if he sold). delta = cash-out net at that moment - what holding paid.
Held tickets (never sold) are included, so rules are also tested where Blaine did not cash out.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path("/workspace/master-betting")
sys.path.insert(0, str(HERE))
from ticket_eval import Context, eval_leg, parse_iso  # noqa
from decision import decide, net_proceeds  # noqa
import rules  # noqa
import quote_feed  # noqa

PT = timezone(timedelta(hours=-8))


def kq():
    spec = importlib.util.spec_from_file_location("kq", "/tmp/kq.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def receipts():
    out = {}
    for f in sorted(glob.glob(str(ROOT / "data/real_bets/2026-12-30_*.json"))):
        try:
            d = json.loads(Path(f).read_text())
        except Exception:
            continue
        if isinstance(d, dict) and d.get("legs") and d.get("ticker") and d.get("ticket"):
            out[d["ticket"]] = d
    return out


def hold_paid(K, ticker, contracts):
    st, b = K.req("GET", "/trade-api/v2/markets/" + ticker)
    m = (b or {}).get("market", b) or {}
    res = m.get("result")
    if res == "yes":
        return float(contracts), "won", "kalshi_settlement"
    if res == "no":
        try:
            v = float(m.get("settlement_value_dollars") or 0)
        except Exception:
            v = 0.0
        return float(contracts) * v, "lost", "kalshi_settlement"
    if res == "scalar":
        try:
            return float(contracts) * float(m.get("settlement_value_dollars")), "scalar", "kalshi_settlement"
        except Exception:
            pass
    return None, "unsettled", None


def sale_time(K, ticker):
    st, b = K.req("GET", f"/trade-api/v2/portfolio/fills?ticker={ticker}&limit=100")
    fl = (b or {}).get("fills", []) if st == 200 else []
    sells = sorted([f for f in fl if f.get("action") == "sell"], key=lambda f: f["created_time"])
    if not sells:
        return None, None
    s = sells[0]
    cnt = sum(float(f.get("count_fp") or 0) for f in sells)
    net = sum(float(f.get("count_fp") or 0) * float(f.get("yes_price_dollars")) - float(f.get("fee_cost") or 0) for f in sells)
    return parse_iso(s["created_time"]), {"contracts": cnt, "net": round(net, 4)}


def leg_final_outcome(K, rc, ctx_final):
    """Provisional hold outcome from leg results / final game state (used until the combo settles)."""
    lost, unknown, notes, scalar = [], [], [], []
    payout = float(rc.get("contracts") or rc.get("payout") or 0)
    factor = 1.0
    for l in rc["legs"]:
        lt = l.get("market_ticker") or l.get("ticker")
        st, b = K.req("GET", "/trade-api/v2/markets/" + lt)
        m = (b or {}).get("market", b) or {}
        res = m.get("result")
        side = str(l.get("side")).lower()
        if res in ("yes", "no"):
            if res != side:
                lost.append(lt)
            continue
        if res == "scalar":
            try:
                v = float(m.get("settlement_value_dollars"))
                factor *= v if side == "yes" else 1 - v
                scalar.append((lt, v))
            except Exception:
                unknown.append(lt)
            continue
        try:
            ev = eval_leg(l, ctx_final, None)
        except Exception:
            unknown.append(lt)
            continue
        if ev.get("state") == "lost":
            lost.append(lt)
        elif ev.get("state") != "won":
            unknown.append(lt)
            notes.append(f"{lt}: {ev.get('state')} {(ev.get('thesis') or '')[:80]}")
    if lost:
        return 0.0, "lost", "provisional_final_state", notes
    if unknown:
        return None, "unsettled", None, notes
    return payout * factor, ("won" if factor == 1.0 else "won_scalar"), "provisional_final_state", notes


def clocks_left(legs):
    import re
    cl = []
    for l in legs:
        if l.get("state") in ("won", "lost"):
            continue
        gc = l.get("game_clock")
        if isinstance(gc, str):
            m = re.search(r"P(\d+)\s+(\d+):(\d+)", gc)
            if m:
                per, mm, ss = int(m.group(1)), int(m.group(2)), int(m.group(3))
                cl.append((mm * 60 + ss) / 60 + max(0, 4 - per) * 12)
    return max(cl) if cl else None


def main():
    K = kq()
    rcs = receipts()
    quotes = quote_feed.load_quotes()
    by_ticker = {}
    for q in quotes:
        by_ticker.setdefault(q["market_ticker"], []).append(q)
    bf = json.loads((HERE / "backfill_sold.json").read_text())
    sold_eval = {r["ticket"]: r for r in bf["sold_tickets"]}
    out = {"generated_pt": datetime.now(PT).isoformat(timespec="seconds"), "tickets": []}
    for name, rc in sorted(rcs.items()):
        ticker = rc["ticker"]
        contracts = float(rc.get("contracts") or 0)
        stake = float(rc.get("stake") or 0)
        qs = by_ticker.get(ticker, [])
        sold_at, sale = sale_time(K, ticker)
        hp, outcome, src = hold_paid(K, ticker, contracts)
        notes = []
        if hp is None:
            hp, outcome, src, notes = leg_final_outcome(K, rc, Context(None))
        points = []
        for b in quote_feed.best_per_rfq(qs, contracts):
            ts = datetime.fromtimestamp(b["ts_ms"] / 1000, timezone.utc)
            if sold_at and ts >= sold_at:
                continue
            ctx = Context(ts)
            legs = []
            for l in rc["legs"]:
                try:
                    legs.append(eval_leg(l, ctx, None))
                except Exception as e:
                    legs.append({"ticker": l.get("ticker"), "state": "open", "p": None, "thesis": f"eval error {type(e).__name__}"})
            g, fee, net = net_proceeds(contracts, b["bid"])
            d = decide({"stake": stake, "payout": contracts}, legs, {"bid": b["bid"], "net": net, "source": "rfq_quote_recorded"})
            tp = d.get("our_ticket_p")
            open_legs = [l for l in legs if l.get("state") not in ("won", "lost")]
            dead = bool(d.get("legacy_dead_legs"))
            ml = clocks_left(legs)
            cand = {n: bool(rules.rule(n, tp, net, contracts, stake, len(open_legs), ml, dead)) for n in rules.RULES}
            cand["SHADOW_DEFAULT"] = d["decision"] == "CASH_OUT"
            points.append({"ts_pt": ts.astimezone(PT).isoformat(timespec="seconds"), "bid": b["bid"], "net": round(net, 4),
                           "ratio": round(net / contracts, 4) if contracts else None, "our_ticket_p": tp,
                           "decision": d["decision"], "reason_code": d.get("reason_code"), "thesis": d.get("thesis"),
                           "n_open": len(open_legs), "rules": cand, "reasons": d.get("reasons"),
                           "legs_open": [{"t": l.get("ticker"), "side": l.get("side"), "p": None if l.get("p") is None else round(l["p"], 3),
                                          "thesis": l.get("thesis")} for l in open_legs]})
        # Blaine's actual sale as the last observable point for sold tickets
        if sold_at and name not in sold_eval:
            # shared combo market: borrow the sale-time evaluation from a sibling ticket on the same ticker
            sib = next((r for r in bf["sold_tickets"] if r["ticker"] == ticker), None)
            if sib:
                sold_eval[name] = sib
        if sold_at and name in sold_eval:
            se = sold_eval[name]
            tp = se.get("our_ticket_p")
            legs = se.get("legs") or []
            open_legs = [l for l in legs if l.get("state") not in ("won", "lost")]
            dead = any(l.get("p") is not None and l["p"] <= 0.35 and l["state"] == "open" for l in legs)
            # Shared combo markets (e.g. D30_MAX tickets) were sold as one fill; scale proceeds to this ticket's contracts.
            fill_cnt = float(se.get("contracts") or contracts)
            scale = contracts / fill_cnt if fill_cnt else 1.0
            s_net = round(se["cashout_net"] * scale, 4)
            g2, fee2, _n2 = net_proceeds(contracts, se["sell_price"])
            d2 = decide({"stake": stake, "payout": contracts}, legs, {"bid": se["sell_price"], "net": s_net, "source": "actual_cashout_fill"})
            cand = {n: bool(rules.rule(n, tp, s_net, contracts, stake, len(open_legs), None, dead)) for n in rules.RULES}
            cand["SHADOW_DEFAULT"] = d2["decision"] == "CASH_OUT"
            points.append({"ts_pt": se["sold_pt"], "bid": se["sell_price"], "net": s_net,
                           "ratio": round(s_net / contracts, 4) if contracts else None, "our_ticket_p": tp, "decision": d2.get("decision"),
                           "reason_code": se.get("reason_code"), "thesis": se.get("thesis"), "n_open": len(open_legs),
                           "rules": cand, "blaine_sale": True})
        out["tickets"].append({"ticket": name, "ticker": ticker, "contracts": contracts, "stake": stake,
                               "sold_by_blaine": bool(sold_at), "blaine_sale": sale,
                               "hold_paid": hp, "hold_outcome": outcome, "hold_source": src, "hold_notes": notes,
                               "n_points": len(points), "points": points})
        print(name, "points", len(points), "sold", bool(sold_at), "hold", hp, outcome, src, flush=True)
    (HERE / "timeline_backfill.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
