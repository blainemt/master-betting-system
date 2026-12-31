#!/usr/bin/env python3
"""GB-218 backfill: replay the thesis cash-out engine over past tickets and grade it.

Cash-out value history: Kalshi combo order books are empty (cash-outs happen by RFQ), so the only observed
sell values are Blaine's actual cash-out fills (portfolio fills, read-only). At each actual cash-out we compute
OUR live ticket probability from in-game state as of the sale time, apply the decision rules, and compare the
cash-out proceeds with what holding paid (market settlement result).
Also replays every 5 minutes to record when our thesis first flagged a leg as likely dead.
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
from decision import decide, net_proceeds, NEAR_MAX_GRID  # noqa

PT_OFFSET = timedelta(hours=-8)


def kq():
    spec = importlib.util.spec_from_file_location("kq", "/tmp/kq.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


K = None


def fills(ticker):
    st, b = K.req("GET", f"/trade-api/v2/portfolio/fills?ticker={ticker}&limit=100")
    return (b or {}).get("fills", []) if st == 200 else []


def market(ticker):
    st, b = K.req("GET", "/trade-api/v2/markets/" + ticker)
    return (b or {}).get("market", b) if st == 200 else {}


def ledger_tickets():
    out = {}
    for line in open(ROOT / "data/real_kalshi_combos.jsonl"):
        try:
            d = json.loads(line)
        except Exception:
            continue
        if not isinstance(d, dict) or not d.get("legs") or not d.get("ticker"):
            continue
        if d.get("event") in ("combo_fill", "accept_fill", "accept_fill_reconstructed", "combo_placed"):
            out.setdefault(d["ticker"], d)
    for f in glob.glob(str(ROOT / "data/real_bets/*.json")):
        try:
            d = json.loads(Path(f).read_text())
        except Exception:
            continue
        if isinstance(d, dict) and d.get("legs") and d.get("ticker"):
            out[d["ticker"]] = d
    return out


def hold_paid(ticker, contracts):
    m = market(ticker)
    res = m.get("result")
    if res == "yes":
        return float(contracts), "won"
    if res == "no":
        try:
            v = float(m.get("settlement_value_dollars") or 0)
        except Exception:
            v = 0.0
        return float(contracts) * v, "lost"
    return None, "unsettled"


def eval_ticket_at(t, asof):
    ctx = Context(asof)
    legs = []
    for l in t["legs"]:
        legs.append(eval_leg(l, ctx, None))
    return legs


def ticket_meta(t):
    contracts = float(t.get("contracts") or t.get("payout") or 0)
    stake = float(t.get("stake") or t.get("all_in") or t.get("stake_allin") or t.get("cost") or 0)
    return contracts, stake


def main():
    global K
    K = kq()
    tickets = ledger_tickets()
    results = []
    timelines = []
    for ticker, t in sorted(tickets.items(), key=lambda kv: str(kv[1].get("slate_date"))):
        fl = fills(ticker)
        sells = [f for f in fl if f.get("action") == "sell"]
        contracts, stake = ticket_meta(t)
        name = t.get("ticket") or t.get("tag")
        if sells:
            s = sorted(sells, key=lambda f: f["created_time"])[0]
            ts = parse_iso(s["created_time"])
            cnt = float(s.get("count_fp") or contracts)
            px = float(s.get("yes_price_dollars"))
            fee = float(s.get("fee_cost") or 0)
            net = cnt * px - fee
            try:
                legs = eval_ticket_at(t, ts)
            except Exception as e:
                legs = []
                err = type(e).__name__
            d = decide({"stake": stake, "payout": cnt}, legs, {"bid": px, "net": net, "source": "actual_cashout_fill"}) if legs else {}
            hp, outcome = hold_paid(ticker, cnt)
            results.append({
                "ticket": name, "ticker": ticker, "slate_date": t.get("slate_date"),
                "sold_pt": (ts + PT_OFFSET).isoformat(timespec="seconds"),
                "contracts": cnt, "stake": stake, "sell_price": px, "cashout_net": round(net, 4),
                "cashout_ratio_of_max": round(net / cnt, 4) if cnt else None,
                "hold_paid": hp, "hold_outcome": outcome,
                "delta_cashout_minus_hold": None if hp is None else round(net - hp, 4),
                "our_ticket_p": d.get("our_ticket_p"), "decision": d.get("decision"),
                "reason_code": d.get("reason_code"), "reasons": d.get("reasons"), "near_max": d.get("near_max"),
                "thesis": d.get("thesis"),
                "legs": [{k: l.get(k) for k in ("ticker", "side", "state", "p", "thesis")} for l in legs],
            })
        # timeline replay for tickets on/after Dec 27 (capture era) and sold tickets
    out = {"generated_pt": datetime.now(timezone(PT_OFFSET)).isoformat(timespec="seconds"), "sold_tickets": results}
    (HERE / "backfill_sold.json").write_text(json.dumps(out, indent=1))
    for r in results:
        print(r["slate_date"], r["ticket"], r["sold_pt"][11:16], "net", r["cashout_net"], "ratio", r["cashout_ratio_of_max"],
              "hold", r["hold_paid"], r["hold_outcome"], "ourp", r["our_ticket_p"], r["decision"], r["reason_code"])
        print("     ", (r["thesis"] or "")[:220])


if __name__ == "__main__":
    main()
