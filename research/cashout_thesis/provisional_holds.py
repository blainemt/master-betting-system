#!/usr/bin/env python3
"""GB-218: fill hold outcomes for sold tickets from leg results, using final box scores when Kalshi has not settled yet.
Writes provisional_holds.json. Provisional = derived from final game state, not Kalshi settlement."""
import importlib.util, json, glob, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
spec = importlib.util.spec_from_file_location("kq", "/tmp/kq.py"); kq = importlib.util.module_from_spec(spec); spec.loader.exec_module(kq)
from ticket_eval import Context, eval_leg  # noqa

bf = json.loads((HERE / "backfill_sold.json").read_text())
receipts = {}
for f in glob.glob("/workspace/master-betting/data/real_bets/*.json"):
    try:
        d = json.load(open(f))
    except Exception:
        continue
    if isinstance(d, dict) and d.get("ticket"):
        receipts.setdefault(d["ticket"], d)

ctx = Context(None)
out = {}
for r in bf["sold_tickets"]:
    t = r["ticket"]
    if r.get("hold_paid") is not None:
        out[t] = {"hold_paid": r["hold_paid"], "outcome": r["hold_outcome"], "source": "kalshi_settlement"}
        continue
    rc = receipts.get(t)
    if not rc:
        out[t] = {"hold_paid": None, "outcome": "no_receipt"}
        continue
    lost, unknown, notes = [], [], []
    factor = [1.0]
    for l in rc["legs"]:
        lt = l.get("market_ticker") or l.get("ticker")
        st, b = kq.req("GET", "/trade-api/v2/markets/" + lt)
        m = (b or {}).get("market", b) or {}
        res = m.get("result")
        side = str(l.get("side")).lower()
        if res in ("yes", "no"):
            if res != side:
                lost.append(lt)
            continue
        if res == "scalar":
            # Protected Pick settled at fair value (e.g. Durant DNP, 0.92): scale the payout.
            try:
                v = float(m.get("settlement_value_dollars"))
                factor[0] *= v if side == "yes" else 1 - v
                notes.append(f"{lt}: scalar settlement {v}")
            except Exception:
                unknown.append(lt)
            continue
        try:
            ev = eval_leg(l, ctx, None)
        except Exception as e:
            unknown.append(lt); notes.append(f"{lt}: eval error {e}"); continue
        if ev.get("state") == "lost":
            lost.append(lt); notes.append(f"{lt}: final state lost ({(ev.get('thesis') or '')[:90]})")
        elif ev.get("state") != "won":
            unknown.append(lt); notes.append(f"{lt}: {ev.get('state')} ({(ev.get('thesis') or '')[:90]})")
    payout = float(rc.get("payout") or rc.get("contracts") or 0)
    if lost:
        out[t] = {"hold_paid": 0.0, "outcome": "lost", "source": "provisional_final_state", "lost_legs": lost, "notes": notes}
    elif not unknown:
        out[t] = {"hold_paid": payout * factor[0], "outcome": "won" if factor[0] == 1.0 else "scalar", "source": "provisional_final_state", "notes": notes}
    else:
        out[t] = {"hold_paid": None, "outcome": "unsettled", "open_legs": unknown, "notes": notes}
    print(t, out[t]["outcome"], out[t].get("source"), "lost", len(lost), "open", len(unknown))
    for n in notes[:8]:
        print("    ", n)
(HERE / "provisional_holds.json").write_text(json.dumps(out, indent=1))
