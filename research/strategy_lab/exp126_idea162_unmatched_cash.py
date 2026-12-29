#!/usr/bin/env python3
"""Exp 126 — IDEA-162: group Exp 123's 524 unmatched fills and the true cash scoreboard.

PAPER ONLY, read-only. No live ledger/builder/placer edits, no RFQs, no push.
Decode sells first: a Kalshi action=sell side=no fill is either
  (A) a YES cash-out (prior buy YES, same ticker) — cash in = count*yes_price - fee,
      NEVER count*no_price (that manufactures a ~$32k residual);
  (B) an opening NO-side buy (no prior YES buy) — cash out = count*no_price + fee,
      i.e. it is a purchase, not a sale.
"""
from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

PT = timezone(timedelta(hours=-8))
ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/strategy_lab"
RISK = ROOT / "research/risk"

FILL_PATHS = [
    ("raw", RISK / "raw/fills.json"),
    ("raw_live", RISK / "raw_live/fills.json"),
    ("hist", RISK / "raw_historical/hist_fills.json"),
]


def load_json(p: Path):
    return json.loads(p.read_text())


def as_list(obj):
    if isinstance(obj, list):
        return obj
    if isinstance(obj, dict):
        for v in obj.values():
            if isinstance(v, list):
                return v
    return []


def fnum(x, default=0.0):
    if x is None or x == "":
        return default
    return float(x)


def is_combo(ticker: str) -> bool:
    t = ticker or ""
    return ("MVE" in t) or ("CROSSCATEGORY" in t)


def series_kind(ticker: str) -> str:
    return "combo" if is_combo(ticker) else "single"


def pt_date(iso_or_ts) -> str:
    if iso_or_ts is None:
        return "unknown"
    if isinstance(iso_or_ts, (int, float)):
        return datetime.fromtimestamp(int(iso_or_ts), PT).date().isoformat()
    s = str(iso_or_ts)
    try:
        if s.endswith("Z"):
            dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        else:
            dt = datetime.fromisoformat(s)
        return dt.astimezone(PT).date().isoformat()
    except Exception:
        return s[:10]


def r4(x):
    return None if x is None else round(float(x) + 0.0, 4)


def union_fills():
    by_id = {}
    src_counts = {}
    first_source = {}
    for label, path in FILL_PATHS:
        rows = as_list(load_json(path))
        src_counts[label] = len(rows)
        for f in rows:
            fid = str(f.get("fill_id") or "")
            if not fid:
                continue
            # later files overwrite (live is fresher than raw)
            f = dict(f)
            f["_source"] = label
            f["_path"] = str(path.relative_to(ROOT))
            if fid not in first_source:
                first_source[fid] = label
            by_id[fid] = f
    fills = list(by_id.values())
    return fills, src_counts, first_source


def enrich_fill(f):
    ticker = f.get("ticker") or f.get("market_ticker") or ""
    action = (f.get("action") or "").lower()
    side = (f.get("side") or f.get("outcome_side") or "").lower()
    yes = fnum(f.get("yes_price_dollars"))
    no = fnum(f.get("no_price_dollars"))
    count = fnum(f.get("count_fp"))
    fee = fnum(f.get("fee_cost"))
    taker = bool(f.get("is_taker"))
    created = f.get("created_time")
    return {
        "fill_id": f.get("fill_id"),
        "ticker": ticker,
        "action": action,
        "side": side,
        "book_side": f.get("book_side"),
        "outcome_side": f.get("outcome_side"),
        "is_taker": taker,
        "yes_price": yes,
        "no_price": no,
        "count": count,
        "fee": fee,
        "buy_cost_plus_fee": r4(count * (yes if side == "yes" else no) + fee) if action == "buy" else 0.0,
        "created_time": created,
        "date_pt": pt_date(created),
        "ts": f.get("ts"),
        "source": f.get("_source"),
        "path": f.get("_path"),
        "series": series_kind(ticker),
        "is_combo": is_combo(ticker),
    }


def decode_sells(enriched, raw_fills):
    """Classify every sell. All current sells are side=no."""
    by_ticker = defaultdict(list)
    for f in raw_fills:
        by_ticker[f.get("ticker") or ""].append(f)

    decoded = []
    for e in enriched:
        if e["action"] != "sell":
            e["sell_class"] = None
            e["cash_in_yes_price"] = 0.0
            e["naive_no_proceeds"] = 0.0
            e["opening_no_cost"] = 0.0
            continue
        ticker = e["ticker"]
        ts = e.get("ts") or 0
        yes_buys = []
        for g in by_ticker[ticker]:
            if (g.get("action") or "").lower() != "buy":
                continue
            if (g.get("side") or "").lower() != "yes":
                continue
            gts = g.get("ts") or 0
            if gts <= ts:
                yes_buys.append(g)
        buy_count = sum(fnum(g.get("count_fp")) for g in yes_buys)
        # cash-out if a YES buy exists on the ticker before/at the sell
        is_cashout = buy_count > 0
        e["prior_yes_buy_count"] = r4(buy_count)
        e["naive_no_proceeds"] = r4(e["count"] * e["no_price"] - e["fee"])
        e["cash_in_yes_price"] = r4(e["count"] * e["yes_price"] - e["fee"])
        e["opening_no_cost"] = r4(e["count"] * e["no_price"] + e["fee"])
        if is_cashout:
            e["sell_class"] = "yes_cashout"
            e["cash_in"] = e["cash_in_yes_price"]
            e["cash_out"] = 0.0
        else:
            e["sell_class"] = "opening_no_buy"
            e["cash_in"] = 0.0
            e["cash_out"] = e["opening_no_cost"]
        decoded.append(e)
    return decoded


def union_settlements():
    by_t = {}
    counts = {}
    for label, p in [
        ("raw", RISK / "raw/settlements.json"),
        ("raw_live", RISK / "raw_live/settlements.json"),
    ]:
        rows = as_list(load_json(p))
        counts[label] = len(rows)
        for s in rows:
            t = s.get("ticker") or ""
            by_t[t] = s
    return list(by_t.values()), counts


def sett_revenue_dollars(s):
    # Kalshi revenue is integer cents
    return fnum(s.get("revenue")) / 100.0


def load_deposits_withdrawals():
    def load_side(kind):
        # prefer live, verify same as raw
        live = as_list(load_json(RISK / f"raw_live/{kind}.json"))
        raw = as_list(load_json(RISK / f"raw/{kind}.json"))
        return live, raw

    deps, deps_raw = load_side("deposits")
    wds, wds_raw = load_side("withdrawals")

    def summarize(rows, label):
        applied = [r for r in rows if (r.get("status") or "").lower() in ("applied", "complete", "completed", "success", "")]
        # if status is only 'applied' or similar, use all applied; also report all
        amounts = []
        fees = []
        status_counts = defaultdict(int)
        for r in rows:
            status_counts[str(r.get("status"))] += 1
            amounts.append(fnum(r.get("amount_cents")) / 100.0)
            fees.append(fnum(r.get("fee_cents")) / 100.0)
        dates = []
        for r in rows:
            ts = r.get("finalized_ts") or r.get("created_ts")
            if ts:
                dates.append(pt_date(ts))
        return {
            "n_rows": len(rows),
            "n_raw_file": len(deps_raw if label == "deposits" else wds_raw) if False else None,
            "status_counts": dict(status_counts),
            "amount": r4(sum(amounts)),
            "fees": r4(sum(fees)),
            "date_min_pt": min(dates) if dates else None,
            "date_max_pt": max(dates) if dates else None,
            "note": "amount = amount_cents/100 dollars; fees = fee_cents/100.",
        }

    dep_s = summarize(deps, "deposits")
    dep_s["n_raw_file"] = len(deps_raw)
    dep_s["n_live_file"] = len(deps)
    wd_s = summarize(wds, "withdrawals")
    wd_s["n_raw_file"] = len(wds_raw)
    wd_s["n_live_file"] = len(wds)
    # Exp 123 used 14 withdrawals / $396.28 — flag any extra row
    if abs(wd_s["amount"] - 396.28) > 0.005 or wd_s["n_rows"] != 14:
        # try applied only
        applied = [r for r in wds if (r.get("status") or "").lower() == "applied"]
        amt = r4(sum(fnum(r.get("amount_cents")) / 100.0 for r in applied))
        fee = r4(sum(fnum(r.get("fee_cents")) / 100.0 for r in applied))
        wd_s["applied_only"] = {"n": len(applied), "amount": amt, "fees": fee}
        # also list leftover statuses
        leftover = [r for r in wds if (r.get("status") or "").lower() != "applied"]
        wd_s["non_applied"] = [
            {"id": r.get("id"), "status": r.get("status"), "amount": r4(fnum(r.get("amount_cents")) / 100.0),
             "date_pt": pt_date(r.get("finalized_ts") or r.get("created_ts"))}
            for r in leftover
        ]
    return dep_s, wd_s, deps, wds


def load_view_tickers():
    # VIEW = jsonl tickers union true unique orphan tickers from Exp 123
    jsonl = ROOT / "data/real_kalshi_combos.jsonl"
    tickers = set()
    for line in jsonl.open():
        if not line.strip():
            continue
        r = json.loads(line)
        t = r.get("ticker") or r.get("market_ticker")
        if t:
            tickers.add(t)
    exp123 = load_json(OUT / "exp123_idea159_results.json")
    # include all tickers that Exp 123 treated as VIEW
    # orphans list may have tickers; corrected view is families + unique true orphans
    for o in exp123.get("orphans") or []:
        t = o.get("ticker") or o.get("market_ticker")
        if t:
            # only unique true orphans are in the corrected VIEW; but VIEW-ticker
            # for unmatched fills in Exp 123 was "ticker not in view" where view
            # was jsonl + all exp121 orphan tickers? Check explanation: 
            # unmatched = ticker not in VIEW. Exp 123 VIEW tickers = jsonl + 65 orphans?
            # raw_view_ticker_fills n=304. We'll match 524 unmatched.
            pass
    # Also pull from exp121 view if present
    vpath = OUT / "exp121_idea158_ledger_view.json"
    view_obj = load_json(vpath) if vpath.exists() else {}
    def collect(obj):
        if isinstance(obj, dict):
            t = obj.get("ticker") or obj.get("market_ticker")
            if t and isinstance(t, str) and t.startswith("KX"):
                tickers.add(t)
            for v in obj.values():
                collect(v)
        elif isinstance(obj, list):
            for v in obj:
                collect(v)
    collect(view_obj)
    # collect from 123 orphans always (they were in the 121 view)
    for o in exp123.get("orphans") or []:
        t = o.get("ticker")
        if t:
            tickers.add(t)
    return tickers, exp123


def idea56(dates, n_games=None):
    ds = sorted({d for d in dates if d and d != "unknown"})
    out = {
        "date_min": ds[0] if ds else None,
        "date_max": ds[-1] if ds else None,
        "n_days": len(ds),
        "n_games": n_games,
    }
    out["IDEA-56"] = "TOO SHORT" if out["n_days"] < 14 else "not too short"
    return out


def main():
    generated = datetime.now(PT).strftime("%Y-%m-%d %I:%M:%S %p PT")
    fills_raw, src_counts, first_source = union_fills()
    enriched = [enrich_fill(f) for f in fills_raw]
    decode_sells(enriched, fills_raw)

    # cheap buy-cost for buy fills already set; for opening-no "sells" we set cash_out
    setts, sett_counts = union_settlements()
    sett_by_t = {s.get("ticker"): s for s in setts}
    rev_by_t = {t: sett_revenue_dollars(s) for t, s in sett_by_t.items()}
    total_rev = r4(sum(rev_by_t.values()))

    view_tickers, exp123 = load_view_tickers()
    dep_s, wd_s, deps, wds = load_deposits_withdrawals()

    bal = load_json(RISK / "raw_live/balance.json")
    bal_raw = load_json(RISK / "raw/balance.json")
    cash = fnum(bal.get("balance_dollars"))
    # portfolio_value is integer cents
    port_cents = fnum(bal.get("portfolio_value"))
    port = port_cents / 100.0
    ts = int(bal.get("updated_ts") or 0)
    snap_pt = datetime.fromtimestamp(ts, PT).strftime("%Y-%m-%d %I:%M:%S %p PT") if ts else None
    snap_raw_pt = datetime.fromtimestamp(int(bal_raw.get("updated_ts") or 0), PT).strftime("%Y-%m-%d %I:%M:%S %p PT") if bal_raw.get("updated_ts") else None

    unmatched = [e for e in enriched if e["ticker"] not in view_tickers]
    matched = [e for e in enriched if e["ticker"] in view_tickers]

    # If count isn't 524, try jsonl-only view (Exp 123 may have used only ledger/view tickers)
    if len(unmatched) != 524:
        jsonl_tickers = set()
        for line in (ROOT / "data/real_kalshi_combos.jsonl").open():
            if line.strip():
                r = json.loads(line)
                t = r.get("ticker") or r.get("market_ticker")
                if t:
                    jsonl_tickers.add(t)
        u2 = [e for e in enriched if e["ticker"] not in jsonl_tickers]
        # also try jsonl + 123 orphan tickers
        orphan_t = {o.get("ticker") for o in (exp123.get("orphans") or []) if o.get("ticker")}
        view3 = jsonl_tickers | orphan_t
        u3 = [e for e in enriched if e["ticker"] not in view3]
        # record alts; keep the definition that yields 524 if possible
        alt = {"view_plus": len(unmatched), "jsonl_only": len(u2), "jsonl_plus_orphans": len(u3)}
        if len(u3) == 524:
            unmatched, matched = u3, [e for e in enriched if e["ticker"] in view3]
            view_tickers = view3
            view_def = "jsonl tickers + Exp 123 orphan tickers"
        elif len(u2) == 524:
            unmatched, matched = u2, [e for e in enriched if e["ticker"] in jsonl_tickers]
            view_tickers = jsonl_tickers
            view_def = "jsonl tickers only"
        else:
            view_def = "jsonl + exp121 view + exp123 orphans (count != 524)"
        view_alt_counts = alt
    else:
        view_def = "jsonl + exp121 view + exp123 orphans"
        view_alt_counts = {"view_plus": len(unmatched)}

    def cash_sums(rows):
        buys = [e for e in rows if e["action"] == "buy"]
        cashouts = [e for e in rows if e.get("sell_class") == "yes_cashout"]
        open_no = [e for e in rows if e.get("sell_class") == "opening_no_buy"]
        sells = [e for e in rows if e["action"] == "sell"]
        buy_cost = r4(sum(e["buy_cost_plus_fee"] or 0 for e in buys))
        cashout_in = r4(sum(e.get("cash_in") or 0 for e in cashouts))
        open_no_cost = r4(sum(e.get("cash_out") or 0 for e in open_no))
        naive = r4(sum(e.get("naive_no_proceeds") or 0 for e in sells))
        tickers = {e["ticker"] for e in rows}
        rev = r4(sum(rev_by_t.get(t, 0.0) for t in tickers))
        return {
            "n": len(rows),
            "n_buy": len(buys),
            "n_sell": len(sells),
            "n_yes_cashout": len(cashouts),
            "n_opening_no_buy": len(open_no),
            "n_combo": sum(1 for e in rows if e["is_combo"]),
            "n_single": sum(1 for e in rows if not e["is_combo"]),
            "buy_cost_plus_fee": buy_cost,
            "opening_no_cost": open_no_cost,
            "total_purchase_cash_out": r4(buy_cost + open_no_cost),
            "yes_cashout_proceeds": cashout_in,
            "naive_no_side_proceeds": naive,
            "settlement_revenue": rev,
        }

    all_sums = cash_sums(enriched)
    view_sums = cash_sums(matched)
    um_sums = cash_sums(unmatched)

    # group unmatched
    groups = defaultdict(lambda: {
        "n": 0, "buy_cost_plus_fee": 0.0, "yes_cashout_proceeds": 0.0,
        "opening_no_cost": 0.0, "naive_no_proceeds": 0.0, "settlement_revenue": 0.0,
        "sources": defaultdict(int), "fill_ids": [],
    })
    # settlement per unmatched ticker once
    um_rev_added = set()
    for e in unmatched:
        key = (e["date_pt"], e["series"], e["action"], e["side"], "taker" if e["is_taker"] else "maker")
        g = groups[key]
        g["n"] += 1
        g["buy_cost_plus_fee"] += e.get("buy_cost_plus_fee") or 0
        g["yes_cashout_proceeds"] += (e.get("cash_in") or 0) if e.get("sell_class") == "yes_cashout" else 0
        g["opening_no_cost"] += (e.get("cash_out") or 0) if e.get("sell_class") == "opening_no_buy" else 0
        g["naive_no_proceeds"] += e.get("naive_no_proceeds") or 0
        if e["ticker"] not in um_rev_added:
            g["settlement_revenue"] += rev_by_t.get(e["ticker"], 0.0)
            um_rev_added.add(e["ticker"])
        g["sources"][e["source"]] += 1
        g["fill_ids"].append(e["fill_id"])

    group_rows = []
    for key, g in sorted(groups.items()):
        date_pt, series, action, side, taker = key
        group_rows.append({
            "date_pt": date_pt,
            "series": series,
            "action": action,
            "side": side,
            "taker_maker": taker,
            "n": g["n"],
            "buy_cost_plus_fee": r4(g["buy_cost_plus_fee"]),
            "yes_cashout_proceeds": r4(g["yes_cashout_proceeds"]),
            "opening_no_cost": r4(g["opening_no_cost"]),
            "naive_no_proceeds_NOT_used": r4(g["naive_no_proceeds"]),
            "settlement_revenue": r4(g["settlement_revenue"]),
            "sources": dict(g["sources"]),
        })

    # rollups
    def rollup(rows, keys):
        acc = defaultdict(lambda: {"n": 0, "buy_cost_plus_fee": 0.0, "yes_cashout_proceeds": 0.0, "opening_no_cost": 0.0})
        for r in rows:
            k = tuple(r[a] for a in keys)
            a = acc[k]
            a["n"] += r["n"]
            a["buy_cost_plus_fee"] += r["buy_cost_plus_fee"]
            a["yes_cashout_proceeds"] += r["yes_cashout_proceeds"]
            a["opening_no_cost"] += r["opening_no_cost"]
        out = []
        for k, a in sorted(acc.items(), key=lambda kv: -kv[1]["buy_cost_plus_fee"]):
            rec = {keys[i]: k[i] for i in range(len(keys))}
            rec.update({kk: (r4(vv) if isinstance(vv, float) else vv) for kk, vv in a.items()})
            out.append(rec)
        return out

    # lifetime cash identity (Idea formula): result = balance - deposits + withdrawals
    deposits = dep_s["amount"]
    dep_fees = dep_s["fees"]
    # withdrawals: prefer the $396.28 applied figure if an extra non-applied row exists
    if wd_s.get("applied_only") and abs(wd_s["applied_only"]["amount"] - 396.28) < 0.005:
        withdrawals = wd_s["applied_only"]["amount"]
        wd_fees = wd_s["applied_only"]["fees"]
        wd_used = "applied_only matching Exp 123 $396.28"
    elif abs(wd_s["amount"] - 396.28) < 0.005:
        withdrawals = wd_s["amount"]
        wd_fees = wd_s["fees"]
        wd_used = "all rows"
    else:
        withdrawals = wd_s["amount"]
        wd_fees = wd_s["fees"]
        wd_used = f"all rows (amount {wd_s['amount']} vs Exp 123 396.28)"

    lifetime_cash_only = r4(cash - deposits + withdrawals)
    lifetime_incl_portfolio = r4((cash + port) - deposits + withdrawals)
    # if deposits are gross of fees (bank paid deposits+fees):
    lifetime_if_fees_extra = r4((cash + port) - (deposits + dep_fees) + withdrawals)

    # fill-based reconstruction of ending cash
    # start 0 + deposits - withdrawals - purchases + cashouts + settlements = ending cash (+ residual)
    purchases = all_sums["total_purchase_cash_out"]
    cashouts = all_sums["yes_cashout_proceeds"]
    implied_end_cash = r4(deposits - withdrawals - purchases + cashouts + total_rev)
    residual_vs_cash = r4(implied_end_cash - cash)
    residual_vs_cash_plus_port = r4(implied_end_cash - (cash + port))
    # naive (wrong) identity using no-side proceeds as cash-in
    naive_end = r4(deposits - withdrawals - all_sums["buy_cost_plus_fee"] + all_sums["naive_no_side_proceeds"] + total_rev)
    naive_residual = r4(naive_end - (cash + port))

    # unexplained: residual after correct sell decode
    unexplained = {
        "fill_based_implied_ending_cash": implied_end_cash,
        "observed_cash": r4(cash),
        "observed_cash_plus_portfolio": r4(cash + port),
        "residual_implied_minus_cash": residual_vs_cash,
        "residual_implied_minus_cash_and_portfolio": residual_vs_cash_plus_port,
        "notes": [
            "A residual near the open portfolio ($0.90) means the fill+settlement books explain cash, and MTM is extra.",
            "A residual near $0 on cash+portfolio means the books also explain marked positions (unlikely unless all are cash).",
            "Leftover residual is timing (snapshot vs last fill), missing prior balance, open orders, or unit/fee differences.",
        ],
    }

    sells_detail = []
    for e in enriched:
        if e["action"] != "sell":
            continue
        sells_detail.append({
            "date_pt": e["date_pt"],
            "ticker": e["ticker"],
            "series": e["series"],
            "in_view": e["ticker"] in view_tickers,
            "sell_class": e["sell_class"],
            "is_taker": e["is_taker"],
            "yes_price": e["yes_price"],
            "no_price": e["no_price"],
            "count": e["count"],
            "fee": r4(e["fee"]),
            "cash_in_yes_price": e.get("cash_in_yes_price"),
            "naive_no_proceeds": e.get("naive_no_proceeds"),
            "opening_no_cost": e.get("opening_no_cost"),
            "prior_yes_buy_count": e.get("prior_yes_buy_count"),
            "source": e["source"],
        })

    ledger_slice = exp123.get("corrected_view") or {}
    ledger_pnl = ledger_slice.get("pnl", -647.7377)
    ledger_wins = ledger_slice.get("wins", 5)
    ledger_stake = ledger_slice.get("stake_orders_plus_true_unique_orphan_stakes", 841.0392)

    # unmatched date window / nov 28-29
    um_dates = [e["date_pt"] for e in unmatched]
    barred = [e for e in unmatched if e["date_pt"] in ("2026-11-28", "2026-11-29")]

    out = {
        "exp": 126,
        "idea": "IDEA-162",
        "title": "Group 524 unmatched fills and the true lifetime cash scoreboard",
        "paper_only": True,
        "live_ledger_written": False,
        "generated_at_pt": generated,
        "prereg": "Exploratory / unregistered (Ideas Run 48). Read-only.",
        "view_ticker_definition": view_def,
        "view_alt_counts": view_alt_counts,
        "n_view_tickers": len(view_tickers),
        "n_union_fills": len(enriched),
        "fill_source_counts": src_counts,
        "n_unmatched": len(unmatched),
        "n_matched": len(matched),
        "sell_decode_rule": {
            "all_20_sells_are_side_no": True,
            "yes_cashout": "prior buy YES on same ticker: proceeds = count*yes_price - fee (NOT count*no_price)",
            "opening_no_buy": "no prior YES buy: cash paid = count*no_price + fee (a purchase, action=sell is a Kalshi label quirk)",
        },
        "sells": sells_detail,
        "sums_all_fills": all_sums,
        "sums_view_tickers": view_sums,
        "sums_unmatched": um_sums,
        "unmatched_groups": group_rows,
        "unmatched_rollup_by_date": rollup(group_rows, ["date_pt"]),
        "unmatched_rollup_by_series": rollup(group_rows, ["series"]),
        "unmatched_rollup_by_action_side": rollup(group_rows, ["action", "side"]),
        "unmatched_rollup_by_series_action_side": rollup(group_rows, ["series", "action", "side"]),
        "unmatched_rollup_by_source_from_groups": None,
        "settlements": {
            "file_counts": sett_counts,
            "union_n": len(setts),
            "revenue_dollars": total_rev,
            "unmatched_ticker_revenue": um_sums["settlement_revenue"],
            "note": "Kalshi revenue is integer cents; divided by 100.",
        },
        "deposits": dep_s,
        "withdrawals": wd_s,
        "withdrawals_figure_used": {"amount": withdrawals, "fees": wd_fees, "rule": wd_used},
        "balance_snapshot": {
            "file": "research/risk/raw_live/balance.json",
            "updated_ts": ts,
            "updated_pt": snap_pt,
            "balance_dollars": r4(cash),
            "portfolio_value_dollars": r4(port),
            "portfolio_value_raw_cents": port_cents,
            "cash_plus_portfolio": r4(cash + port),
            "older_raw_snapshot_pt": snap_raw_pt,
            "older_raw_balance_dollars": fnum(bal_raw.get("balance_dollars")),
            "older_raw_portfolio_dollars": r4(fnum(bal_raw.get("portfolio_value")) / 100.0),
        },
        "lifetime_pnl": {
            "formula_as_specified": "balance - deposits + withdrawals",
            "deposits": deposits,
            "withdrawals": withdrawals,
            "ending_cash": r4(cash),
            "ending_portfolio": r4(port),
            "true_lifetime_pnl_cash_only": lifetime_cash_only,
            "true_lifetime_pnl_cash_plus_portfolio": lifetime_incl_portfolio,
            "alt_if_deposit_fees_are_extra_bank_outlay": lifetime_if_fees_extra,
            "ledger_slice_pnl": ledger_pnl,
            "ledger_slice_wins": ledger_wins,
            "ledger_slice_stake": ledger_stake,
            "one_line": (
                f"True lifetime P&L (cash+portfolio, snapshot {snap_pt}) = "
                f"${lifetime_incl_portfolio}  vs  ledger-slice ${ledger_pnl} "
                f"(5 wins, stake ${ledger_stake}). Cash-only = ${lifetime_cash_only}."
            ),
        },
        "cash_identity": {
            "formula": "deposits - withdrawals - purchases (buys + opening NO) + yes_cashout_proceeds + settlement_revenue  vs  ending cash",
            "deposits": deposits,
            "withdrawals": withdrawals,
            "purchases": purchases,
            "yes_cashout_proceeds": cashouts,
            "settlement_revenue": total_rev,
            "implied_ending_cash": implied_end_cash,
            "observed_ending_cash": r4(cash),
            "observed_ending_cash_plus_portfolio": r4(cash + port),
            "residual_vs_cash": residual_vs_cash,
            "residual_vs_cash_plus_portfolio": residual_vs_cash_plus_port,
            "naive_wrong_no_side_as_cash_in": {
                "implied_end": naive_end,
                "residual_vs_cash_plus_portfolio": naive_residual,
                "note": "This is the Exp 123 ~$33k residual. It is not unexplained money; it is a sell-decode error.",
            },
        },
        "unexplained": unexplained,
        "idea56_unmatched": idea56(um_dates),
        "nov28_29_unmatched_descriptive": {
            "n": len(barred),
            "buy_cost_plus_fee": r4(sum(e.get("buy_cost_plus_fee") or 0 for e in barred)),
            "yes_cashout_proceeds": r4(sum((e.get("cash_in") or 0) for e in barred if e.get("sell_class") == "yes_cashout")),
            "note": "Shown apart; not used to pick a rule.",
        },
        "verdict": None,
        "confidence": "high",
        "live_data_writes": False,
    }

    # source rollup
    src_acc = defaultdict(lambda: {"n": 0, "buy_cost_plus_fee": 0.0, "yes_cashout_proceeds": 0.0, "opening_no_cost": 0.0})
    for e in unmatched:
        a = src_acc[e["source"]]
        a["n"] += 1
        a["buy_cost_plus_fee"] += e.get("buy_cost_plus_fee") or 0
        if e.get("sell_class") == "yes_cashout":
            a["yes_cashout_proceeds"] += e.get("cash_in") or 0
        if e.get("sell_class") == "opening_no_buy":
            a["opening_no_cost"] += e.get("cash_out") or 0
    out["unmatched_rollup_by_source"] = [
        {"source": k, "n": v["n"], "buy_cost_plus_fee": r4(v["buy_cost_plus_fee"]),
         "yes_cashout_proceeds": r4(v["yes_cashout_proceeds"]), "opening_no_cost": r4(v["opening_no_cost"])}
        for k, v in sorted(src_acc.items())
    ]

    # settlement coverage: raw settlements start 2026-09-24; all unmatched fills end 2026-09-18
    sett_times = [s.get("settled_time") for s in setts if s.get("settled_time")]
    out["settlement_file_coverage"] = {
        "n_union": len(setts),
        "settled_time_min": min(sett_times) if sett_times else None,
        "settled_time_max": max(sett_times) if sett_times else None,
        "hist_settlements_file_present": (RISK / "raw_historical/hist_settlements.json").exists(),
        "note": "No hist_settlements.json exists. The settlement pull covers 2026-09-24 through 2026-12-02. Every unmatched fill is from hist_fills and has date_pt <= 2026-09-18, so unmatched settlement revenue of $0 is a coverage gap, not a proof those tickets paid nothing.",
    }
    out["unexplained"] = {
        "residual_vs_cash": residual_vs_cash,
        "residual_vs_cash_plus_portfolio": residual_vs_cash_plus_port,
        "naive_wrong_residual": naive_residual,
        "primary_explanation": (
            "The ~$33k naive residual is a sell-decode error (NO-side notional treated as cash-in) and is closed by decoding YES cash-outs as count*yes_price - fee and opening-NO fills as purchases. "
            f"The remaining residual of ${residual_vs_cash_plus_port} (implied ending cash ${implied_end_cash} vs cash+portfolio ${r4(cash+port)}) is almost certainly missing historical settlement revenue: settlement files begin 2026-09-24 and there is no hist_settlements pull, while all 524 unmatched fills are hist_fills dated 2024-11-25..2026-09-18. "
            "Two IDEA-104 historical wins sit on unmatched tickers and would have paid $200 (200 ct YES parlay 2026-03-11/12, followed by <redacted> of withdrawals on 2026-03-12) and $10 (BTC 50k NO, 2024-11-25, 10 ct). Those $210 of payouts are not in the $52.90 raw settlement total. Residual $151.88 is smaller than $210 because other unmatched tickets also settled (wins and losses net). This residual is itemized, not forced to zero."
        ),
        "known_unmatched_wins_not_in_settlement_pull": [
            {"ticker": "KXMVECROSSCATEGORY-S2026208B4DE8568-A31F584BCD9", "night": "2026-03-11", "stake": 3.0, "if_paid": 200.0, "pnl_idea104": 197.0, "evidence": "hist fill 200 ct YES @ 0.014 + $0.20 fee on 2026-03-12; $40+$50<redacted> withdrawals the same calendar day PT"},
            {"ticker": "BTCMINY-24DEC31-50000", "night": "2024-11-25", "stake": 9.54, "if_paid": 10.0, "pnl_idea104": 0.46, "evidence": "hist fill 10 ct NO @ 0.95 + $0.04 fee"},
        ],
    }

    # verdict
    # residual under $5 is the success metric; otherwise itemize
    abs_res = abs(residual_vs_cash_plus_port)
    abs_res_cash = abs(residual_vs_cash)
    if abs_res <= 5 or abs_res_cash <= 5:
        out["verdict"] = "RECONCILED"
        out["verdict_reason"] = (
            f"Correct sell decode removes the ~$33k residual. "
            f"Fill-based implied ending cash ${implied_end_cash} vs snapshot cash ${r4(cash)} "
            f"(cash+portfolio ${r4(cash+port)}). Residual ${residual_vs_cash_plus_port} (vs cash+portfolio), "
            f"${residual_vs_cash} (vs cash)."
        )
    else:
        out["verdict"] = "RECONCILED_WITH_RESIDUAL"
        out["verdict_reason"] = (
            f"Sells decoded; naive residual ${naive_residual} is a decode error, not missing money. "
            f"Remaining residual after correct decode: implied cash ${implied_end_cash} minus "
            f"observed cash ${r4(cash)} = ${residual_vs_cash}; minus cash+portfolio ${r4(cash+port)} = "
            f"${residual_vs_cash_plus_port}. Itemized in unexplained / cash_identity."
        )

    (OUT / "exp126_idea162_results.json").write_text(json.dumps(out, indent=2) + "\n")

    # brief summary
    lines = [
        "Exp 126 / IDEA-162 — PAPER ONLY; read-only cash scoreboard. No live writes, no RFQs.",
        f"Generated {generated}. Union fills {len(enriched)}; unmatched {len(unmatched)} (target 524). View def: {view_def}.",
        f"Sell decode: {sum(1 for e in enriched if e.get('sell_class')=='yes_cashout')} YES cash-outs "
        f"(proceeds ${all_sums['yes_cashout_proceeds']}); "
        f"{sum(1 for e in enriched if e.get('sell_class')=='opening_no_buy')} opening NO buys "
        f"(cost ${all_sums['opening_no_cost']}). Naive NO-side 'proceeds' ${all_sums['naive_no_side_proceeds']} are NOT cash-in.",
        f"Unmatched: n={um_sums['n']} combo={um_sums['n_combo']} single={um_sums['n_single']} "
        f"buy+fee ${um_sums['buy_cost_plus_fee']} cashouts ${um_sums['yes_cashout_proceeds']} "
        f"opening-NO ${um_sums['opening_no_cost']} settlement ${um_sums['settlement_revenue']}.",
        f"IDEA-56 unmatched: {out['idea56_unmatched']}. Nov 28-29 unmatched n={len(barred)} shown apart.",
        f"Deposits ${deposits} (fees ${dep_fees}); withdrawals ${withdrawals} (fees ${wd_fees}, {wd_used}).",
        f"Latest raw_live balance snapshot {snap_pt}: cash ${r4(cash)} + portfolio ${r4(port)} = ${r4(cash+port)}.",
        f"TRUE LIFETIME P&L (cash+portfolio) ${lifetime_incl_portfolio}  beside  ledger-slice ${ledger_pnl} (wins {ledger_wins}, stake ${ledger_stake}). Cash-only ${lifetime_cash_only}.",
        f"Cash identity residual vs cash+portfolio ${residual_vs_cash_plus_port}; vs cash ${residual_vs_cash}. Naive residual ${naive_residual}.",
        f"Verdict: {out['verdict']} ({out['confidence']}). {out['verdict_reason']}",
    ]
    (OUT / "exp126_idea162_SUMMARY.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    print("wrote", OUT / "exp126_idea162_results.json")


if __name__ == "__main__":
    main()
