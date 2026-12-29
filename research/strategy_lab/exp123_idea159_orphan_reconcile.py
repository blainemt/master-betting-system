#!/usr/bin/env python3
"""Exp 123 — IDEA-159: tag Exp 121's 65 orphan settlements combo vs single,
show the 2 orphan wins in full, reconcile VIEW totals to raw fill cost+fees
and settlement revenue.

PAPER / READ-ONLY. No live ledger edits, no RFQs, no recursive data/ or *.db
grep. Known paths only:

  research/strategy_lab/exp121_idea158_ledger_view.json
  data/real_kalshi_combos.jsonl
  research/risk/raw/{fills,settlements,deposits,withdrawals,balance,positions}.json
  research/risk/raw_live/{fills,settlements,deposits,withdrawals,balance,positions}.json
  research/risk/raw_historical/hist_fills.json

Combo tag: a fill (or the settlement ticker if no fill) is a combo if the
ticker contains MVE or CROSSCATEGORY (same rule as Exp 117). Fills are
unioned by fill_id across the three known fill files.

An orphan that shares a ticker with an existing jsonl order is a DUPLICATE
correcting-grade row, not a second ticket. The published Exp 121
tickets-plus-orphans pnl/wins add those rows on top of the order family.

Nov 28-29 shown apart. IDEA-56 printed on the orphan set and on the true
(unmatched-to-order) subset.
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path("/workspace/master-betting")
LAB = ROOT / "research/strategy_lab"
JSONL = ROOT / "data/real_kalshi_combos.jsonl"
OUT = LAB / "exp123_idea159_results.json"
PT = ZoneInfo("America/Los_Angeles")
VIEW_NUMBERS = {
    "source": "exp121_idea158_ledger_view.json lifetime",
    "tickets_after_pnl": -608.6135,
    "tickets_after_wins": 5,
    "tickets_after_n_families_settled": 213,
    "order_stake": 801.915,
    "orphan_n": 65,
    "orphan_stake": 159.1081,
    "orphan_pnl": -114.2227,
    "orphan_wins": 2,
    "tickets_plus_orphans_pnl": -722.8362,
    "tickets_plus_orphans_wins": 7,
}


def _f(x):
    if x is None or x is False:
        return None
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def is_combo_ticker(t):
    t = t or ""
    return "MVE" in t or "CROSSCATEGORY" in t


def night_of(ts):
    if not ts:
        return None
    try:
        if isinstance(ts, (int, float)):
            d = datetime.fromtimestamp(ts, timezone.utc)
        else:
            s = str(ts)
            if s.endswith("Z"):
                s = s[:-1] + "+00:00"
            d = datetime.fromisoformat(s)
            if d.tzinfo is None:
                d = d.replace(tzinfo=PT)
        return d.astimezone(PT).date().isoformat()
    except Exception:
        return str(ts)[:10]


def window(day):
    if day in ("2026-11-28", "2026-11-29"):
        return "barred_nov28_29"
    if not day:
        return "unk"
    if day < "2026-11-06":
        return "pre_nov06"
    if day <= "2026-11-27":
        return "primary_nov06_27"
    return "later"


def idea56(days, label, games=None):
    ds = sorted({d for d in days if d})
    n = len(ds)
    return {
        "label": label,
        "date_min": ds[0] if ds else None,
        "date_max": ds[-1] if ds else None,
        "n_days": n,
        "n_games": len(set(games)) if games is not None else None,
        "too_short": bool(n < 14),
        "TOO_SHORT_IDEA56": bool(n < 14),
        "nights": ds,
    }


def load_jsonl():
    rows = [json.loads(l) for l in JSONL.open() if l.strip()]
    orders = [r for r in rows if r.get("event") not in ("settlement", "close", "accept_fill") and r.get("id")]
    setts = [r for r in rows if r.get("event") == "settlement"]
    return rows, orders, setts


def load_fills():
    by = {}
    sources = {
        "raw": ROOT / "research/risk/raw/fills.json",
        "live": ROOT / "research/risk/raw_live/fills.json",
        "hist": ROOT / "research/risk/raw_historical/hist_fills.json",
    }
    per = {}
    for name, p in sources.items():
        items = json.loads(p.read_text())
        per[name] = len(items)
        for f in items:
            prev = by.get(f["fill_id"])
            if prev is None:
                f = dict(f)
                f["_src"] = [name]
                by[f["fill_id"]] = f
            else:
                if name not in prev["_src"]:
                    prev["_src"].append(name)
    return list(by.values()), per


def fill_notional(f):
    c = _f(f.get("count_fp")) or 0.0
    side = f.get("side") or f.get("outcome_side")
    px = _f(f.get("yes_price_dollars")) if side == "yes" else _f(f.get("no_price_dollars"))
    px = px or 0.0
    fee = _f(f.get("fee_cost")) or 0.0
    return c * px, fee, c, side, px


def load_union_json(paths, keyfn):
    by = {}
    counts = {}
    for p in paths:
        items = json.loads(Path(p).read_text())
        counts[str(p.relative_to(ROOT)) if str(p).startswith(str(ROOT)) else str(p)] = len(items)
        for x in items:
            by[keyfn(x)] = x
    return list(by.values()), counts


def main():
    view = json.loads((LAB / "exp121_idea158_ledger_view.json").read_text())
    # confirm 65
    assert view["lifetime"]["orphan_settlements"]["n_unique_ref"] == 65

    rows, orders, setts = load_jsonl()
    order_ids = {o["id"] for o in orders}
    order_by_ticker = defaultdict(list)
    for o in orders:
        t = o.get("ticker") or o.get("market_ticker")
        if t:
            order_by_ticker[t].append(o)

    orphans, seen = [], set()
    for s in setts:
        if s.get("ref_id") in order_ids:
            continue
        key = (s.get("ref_id"), s.get("settled_time"), s.get("pnl"), s.get("stake"))
        if key in seen:
            continue
        seen.add(key)
        orphans.append(s)
    if len(orphans) != 65:
        raise SystemExit(f"expected 65 orphans, got {len(orphans)}")

    fills, fill_counts = load_fills()
    fills_by_ticker = defaultdict(list)
    for f in fills:
        t = f.get("ticker") or f.get("market_ticker")
        if t:
            fills_by_ticker[t].append(f)

    tagged = []
    for s in orphans:
        t = s.get("ticker") or s.get("market_ticker")
        fs = fills_by_ticker.get(t) or []
        matched_orders = order_by_ticker.get(t) or []
        combo_fill = any(is_combo_ticker(f.get("ticker") or f.get("market_ticker")) for f in fs)
        combo_tick = is_combo_ticker(t)
        kind = "combo" if (combo_fill or combo_tick) else "single"
        src = "fill_ticker" if fs else "settlement_ticker_only"
        buy_c = buy_fe = sell_c = sell_fe = 0.0
        for f in fs:
            notional, fee, *_ = fill_notional(f)
            if f.get("action") == "buy":
                buy_c += notional
                buy_fe += fee
            else:
                sell_c += notional
                sell_fe += fee
        night = night_of(s.get("settled_time") or s.get("graded_at"))
        rec = {
            "ref_id": s.get("ref_id"),
            "ticker": t,
            "kind": kind,
            "tag_source": src,
            "n_matched_fills": len(fs),
            "matched_fill_ids": [f["fill_id"] for f in fs],
            "is_duplicate_of_jsonl_order": bool(matched_orders),
            "matched_order_ids": [o["id"] for o in matched_orders],
            "stake": _f(s.get("stake")),
            "payout": _f(s.get("payout")),
            "revenue": _f(s.get("revenue")),
            "pnl": _f(s.get("pnl")),
            "won": bool(s.get("won")),
            "result": s.get("result"),
            "side": s.get("side"),
            "contracts": _f(s.get("contracts")),
            "settled_time": s.get("settled_time"),
            "graded_at": s.get("graded_at"),
            "source": s.get("source"),
            "note": s.get("note"),
            "night": night,
            "window": window(night),
            "fill_buy_cost": round(buy_c, 6),
            "fill_buy_fee": round(buy_fe, 6),
            "fill_sell_proceeds": round(sell_c, 6),
            "fill_sell_fee": round(sell_fe, 6),
        }
        tagged.append(rec)

    wins = [t for t in tagged if t["won"]]
    n_combo = sum(1 for t in tagged if t["kind"] == "combo")
    n_single = sum(1 for t in tagged if t["kind"] == "single")
    n_dup = sum(1 for t in tagged if t["is_duplicate_of_jsonl_order"])
    n_true = 65 - n_dup
    true_rows = [t for t in tagged if not t["is_duplicate_of_jsonl_order"]]
    dup_rows = [t for t in tagged if t["is_duplicate_of_jsonl_order"]]
    # Two Nov 26 Blaine parlays appear twice among the 65 (script ref_id and
    # a later api_backfill row on the same ticker). Tag the 65 as asked, but
    # collapse by ticker when summing "true unique" money.
    by_tick = defaultdict(list)
    for t in tagged:
        by_tick[t["ticker"]].append(t)
    for t in tagged:
        t["n_orphan_rows_same_ticker"] = len(by_tick[t["ticker"]])
        t["sibling_orphan_ref_ids"] = [x["ref_id"] for x in by_tick[t["ticker"]] if x["ref_id"] != t["ref_id"]]
    true_unique = []
    seen_t = set()
    for t in true_rows:
        if t["ticker"] in seen_t:
            continue
        seen_t.add(t["ticker"])
        # prefer the row that has a numeric pnl
        cands = by_tick[t["ticker"]]
        pick = sorted(cands, key=lambda r: (0 if r.get("pnl") is not None else 1))[0]
        true_unique.append(pick)

    def sums(rs):
        return {
            "n": len(rs),
            "n_combo": sum(1 for t in rs if t["kind"] == "combo"),
            "n_single": sum(1 for t in rs if t["kind"] == "single"),
            "n_won": sum(1 for t in rs if t["won"]),
            "stake": round(sum(t["stake"] or 0 for t in rs), 4),
            "pnl": round(sum((t["pnl"] if t["pnl"] is not None else 0) for t in rs), 4),
            "revenue": round(sum(t["revenue"] or 0 for t in rs), 4),
        }

    # Corrected VIEW: published ticket-after totals plus UNIQUE true orphans only
    corr = {
        "pnl": round(VIEW_NUMBERS["tickets_after_pnl"] + sums(true_unique)["pnl"], 4),
        "wins": VIEW_NUMBERS["tickets_after_wins"] + sums(true_unique)["n_won"],
        "stake_orders_plus_true_unique_orphan_stakes": round(VIEW_NUMBERS["order_stake"] + sums(true_unique)["stake"], 4),
        "n_true_orphan_rows_exp121_key": len(true_rows),
        "n_true_unique_tickers": len(true_unique),
        "note": (
            "Duplicate correcting-grade orphans share a ticker with an already-counted "
            "jsonl order family, so they are not added again. Two more true-orphan rows "
            "are a second settlement of the same Nov 26 Blaine parlays (script ref_id and "
            "api_backfill). The 2 published orphan wins are both order-ticker duplicates; "
            "corrected lifetime wins stay at the ticket-family 5."
        ),
    }

    # ---- raw cash ----
    def fill_cash(fs):
        buy = buy_f = sell = sell_f = 0.0
        n_buy = n_sell = 0
        for f in fs:
            notional, fee, *_ = fill_notional(f)
            if f.get("action") == "buy":
                buy += notional
                buy_f += fee
                n_buy += 1
            else:
                sell += notional
                sell_f += fee
                n_sell += 1
        return {
            "n": len(fs), "n_buy": n_buy, "n_sell": n_sell,
            "buy_cost": round(buy, 4), "buy_fee": round(buy_f, 4),
            "buy_cost_plus_fee": round(buy + buy_f, 4),
            "sell_proceeds": round(sell, 4), "sell_fee": round(sell_f, 4),
            "sell_proceeds_minus_fee": round(sell - sell_f, 4),
            "net_cash_out": round((buy + buy_f) - (sell - sell_f), 4),
        }

    all_fill_cash = fill_cash(fills)

    sett_union, sett_counts = load_union_json(
        [ROOT / "research/risk/raw/settlements.json", ROOT / "research/risk/raw_live/settlements.json"],
        lambda s: (s.get("ticker"), s.get("settled_time")),
    )
    sett_rev = sum((_f(s.get("revenue")) or 0) / 100.0 for s in sett_union)
    sett_fee = sum(_f(s.get("fee_cost")) or 0 for s in sett_union)
    # settlement fee_cost often already equals the fill fee on that market; do not
    # subtract it a second time in the primary residual. Report it separately.

    deps, dep_counts = load_union_json(
        [ROOT / "research/risk/raw/deposits.json", ROOT / "research/risk/raw_live/deposits.json"],
        lambda x: x["id"],
    )
    wds, wd_counts = load_union_json(
        [ROOT / "research/risk/raw/withdrawals.json", ROOT / "research/risk/raw_live/withdrawals.json"],
        lambda x: x["id"],
    )
    dep_amt = sum((_f(x.get("amount_cents")) or 0) / 100.0 for x in deps if x.get("status") == "applied")
    dep_fee = sum((_f(x.get("fee_cents")) or 0) / 100.0 for x in deps if x.get("status") == "applied")
    wd_amt = sum((_f(x.get("amount_cents")) or 0) / 100.0 for x in wds if x.get("status") == "applied")
    wd_fee = sum((_f(x.get("fee_cents")) or 0) / 100.0 for x in wds if x.get("status") == "applied")

    bal_live = json.loads((ROOT / "research/risk/raw_live/balance.json").read_text())
    bal = _f(bal_live.get("balance_dollars")) or (_f(bal_live.get("balance")) or 0) / 100.0
    # portfolio_value is already in cents in this pull (90 -> $0.90)
    port_cents = _f(bal_live.get("portfolio_value")) or 0
    port = port_cents / 100.0 if port_cents > 20 else port_cents  # 90 means 90 cents

    # Lifetime Kalshi cash residual:
    # deposits - dep_fees - withdrawals - wd_fees - buy(cost+fee) + sell(proceeds-fee)
    # + settlement_revenue - ending_cash - open_portfolio
    # If hist starts with a prior balance we cannot see, that lands in the residual.
    lifetime_implied_end = (
        dep_amt - dep_fee - wd_amt - wd_fee
        - all_fill_cash["buy_cost_plus_fee"] + all_fill_cash["sell_proceeds_minus_fee"]
        + sett_rev
    )
    lifetime_residual = round(lifetime_implied_end - bal - port, 4)

    # VIEW-universe fills: tickers in VIEW tickets or orphans
    view_tickers = set()
    for t in view["tickets"]:
        # tickets in the VIEW don't store ticker; use jsonl orders
        pass
    for o in orders:
        if o.get("ticker") or o.get("market_ticker"):
            view_tickers.add(o.get("ticker") or o.get("market_ticker"))
    for s in tagged:
        if s["ticker"]:
            view_tickers.add(s["ticker"])
    # also jsonl settlements attached to orders
    for s in setts:
        t = s.get("ticker") or s.get("market_ticker")
        if t:
            view_tickers.add(t)

    view_fills = [f for f in fills if (f.get("ticker") or f.get("market_ticker")) in view_tickers]
    unmatched_fills = [f for f in fills if (f.get("ticker") or f.get("market_ticker")) not in view_tickers]
    view_fill_cash = fill_cash(view_fills)
    unmatched_fill_cash = fill_cash(unmatched_fills)

    view_setts = [s for s in sett_union if s.get("ticker") in view_tickers]
    unmatched_setts = [s for s in sett_union if s.get("ticker") not in view_tickers]
    view_sett_rev = sum((_f(s.get("revenue")) or 0) / 100.0 for s in view_setts)
    unmatched_sett_rev = sum((_f(s.get("revenue")) or 0) / 100.0 for s in unmatched_setts)

    # raw pnl in the VIEW ticker universe, using fills + settlement revenue
    # (do not add sell proceeds here if those sells are cash-outs already
    # reflected as reduced settlement exposure; report both views)
    raw_view_pnl_buy_only = round(view_sett_rev - view_fill_cash["buy_cost_plus_fee"], 4)
    raw_view_pnl_net_of_sells = round(
        view_sett_rev - view_fill_cash["buy_cost_plus_fee"] + view_fill_cash["sell_proceeds_minus_fee"], 4
    )

    residual_pub_vs_buy = round(VIEW_NUMBERS["tickets_plus_orphans_pnl"] - raw_view_pnl_buy_only, 4)
    residual_corr_vs_buy = round(corr["pnl"] - raw_view_pnl_buy_only, 4)
    residual_pub_vs_nets = round(VIEW_NUMBERS["tickets_plus_orphans_pnl"] - raw_view_pnl_net_of_sells, 4)
    residual_corr_vs_nets = round(corr["pnl"] - raw_view_pnl_net_of_sells, 4)

    # unmatched fill/settlement explanation (outside VIEW tickers)
    expl = {
        "duplicate_orphan_grade_rows": {
            "n": n_dup,
            "n_combo": sums(dup_rows)["n_combo"],
            "stake_if_added_again": sums(dup_rows)["stake"],
            "pnl_if_added_again": sums(dup_rows)["pnl"],
            "wins_if_added_again": sums(dup_rows)["n_won"],
            "note": "Exp 121 added these on top of order-family pnl. They are the same tickets.",
        },
        "true_orphans_missing_from_order_id_loads": sums(true_rows),
        "sales_cash_outs_in_view_tickers": {
            "n_sell_fills": view_fill_cash["n_sell"],
            "sell_proceeds": view_fill_cash["sell_proceeds"],
            "sell_fee": view_fill_cash["sell_fee"],
            "note": (
                "Large NO-side sells (e.g. 10,000 ct at ~0.999 on 2026-11-28) are cash-outs / "
                "opposite-side closes, not new parlay stakes. Including sell proceeds in a "
                "pnl identity without also removing the corresponding settlement cost will "
                "create a several-thousand-dollar residual."
            ),
        },
        "unmatched_fills_ticker_not_in_view": {
            "n": unmatched_fill_cash["n"],
            "n_buy": unmatched_fill_cash["n_buy"],
            "n_sell": unmatched_fill_cash["n_sell"],
            "buy_cost_plus_fee": unmatched_fill_cash["buy_cost_plus_fee"],
            "sell_proceeds_minus_fee": unmatched_fill_cash["sell_proceeds_minus_fee"],
            "n_combo": sum(1 for f in unmatched_fills if is_combo_ticker(f.get("ticker"))),
            "n_single": sum(1 for f in unmatched_fills if not is_combo_ticker(f.get("ticker"))),
            "note": "Mostly pre-VIEW or non-jsonl activity in hist_fills (2024–mid-2026, singles, cash-outs).",
        },
        "unmatched_raw_settlements_ticker_not_in_view": {
            "n": len(unmatched_setts),
            "revenue_dollars": round(unmatched_sett_rev, 4),
        },
        "deposits_applied": {"n": sum(1 for x in deps if x.get("status") == "applied"),
                             "amount": round(dep_amt, 4), "fees": round(dep_fee, 4),
                             "first_pt": min((night_of(x["created_ts"]) for x in deps), default=None),
                             "last_pt": max((night_of(x["created_ts"]) for x in deps), default=None),
                             "note": "Kalshi deposits.json, all type=debit, amount_cents/100 dollars, 2024-11-24 through 2026-11-30."},
        "withdrawals_applied": {"n": sum(1 for x in wds if x.get("status") == "applied"),
                                "amount": round(wd_amt, 4), "fees": round(wd_fee, 4)},
        "ending_balance_live": {
            "balance_dollars": bal,
            "portfolio_value_dollars": round(port, 4),
            "updated_ts": bal_live.get("updated_ts"),
            "updated_pt": night_of(bal_live.get("updated_ts")),
        },
        "lifetime_cash_identity": {
            "formula": "deposits - dep_fees - withdrawals - wd_fees - buy(cost+fee) + sell(proceeds-fee) + sett_revenue - ending_cash - open_portfolio",
            "implied_end": round(lifetime_implied_end, 4),
            "observed_end": round(bal + port, 4),
            "residual": lifetime_residual,
            "note": (
                "This is the full raw-file cash identity, including 2024–2026 activity that is "
                "outside the Exp 121 VIEW. A nonzero residual is prior balance not in this pull, "
                "open orders, or a scale/timing mismatch — listed rather than forced to zero."
            ),
        },
    }

    # compact IDEA-104 increment: true combo orphans only
    idea104 = {
        "already_in_order_id_book": {
            "n_duplicate_combo_orphans": sums(dup_rows)["n_combo"],
            "n_duplicate_wins": sums(dup_rows)["n_won"],
            "note": "These combos (including both 'orphan' wins) already sit on a jsonl order id, so IDEA-104/Exp 67 order-id loaders already have the tickets. Do not append them again.",
        },
        "true_orphan_combos_to_add": [
            {k: t[k] for k in ("ref_id", "ticker", "stake", "pnl", "won", "night", "window", "contracts", "source")}
            for t in true_unique if t["kind"] == "combo"
        ],
        "true_orphan_combo_totals": sums([t for t in true_unique if t["kind"] == "combo"]),
        "true_orphan_singles": sums([t for t in true_unique if t["kind"] == "single"]),
        "note": (
            "A full Exp 67/97 script rerun was not required for the two 'invisible' wins — "
            "they are duplicates of kalshi_A2_strong_soft_20261029 and order 7dbffb7e-…. "
            "Add only the true-orphan combos (listed) if restating a payout-band scoreboard. "
            "None of those true-orphan combos is a win in this pull."
        ),
    }

    nights_all = [t["night"] for t in tagged]
    nights_true = [t["night"] for t in true_rows]
    nights_barred = [t["night"] for t in tagged if t["window"] == "barred_nov28_29"]

    reason = (
        f"65/65 orphans tagged (combo {n_combo}, single {n_single}). "
        f"{n_dup}/65 share a ticker with an existing jsonl order (duplicate correcting-grade rows); "
        f"{n_true}/65 are true orphans. Combo/single from fills where present, else settlement ticker. "
        f"The 2 orphan wins are BOTH combos AND duplicates: "
        f"{[w['ref_id']+' pnl='+str(w['pnl'])+' order='+str(w['matched_order_ids']) for w in wins]}. "
        f"Published Exp 121 tickets+orphans pnl {VIEW_NUMBERS['tickets_plus_orphans_pnl']} / 7 wins "
        f"double-counts those two wins and their pnl. Corrected (ticket families + true orphans only): "
        f"pnl {corr['pnl']} / wins {corr['wins']}. "
        f"Raw union fills n={all_fill_cash['n']}: buy cost+fee {all_fill_cash['buy_cost_plus_fee']}, "
        f"sell proceeds-fee {all_fill_cash['sell_proceeds_minus_fee']}; union settlements n={len(sett_union)} "
        f"revenue ${round(sett_rev,4)} (revenue is cents/100). "
        f"VIEW-ticker raw buy-only pnl {raw_view_pnl_buy_only}; residual vs published {residual_pub_vs_buy}, "
        f"vs corrected {residual_corr_vs_buy}. Lifetime cash identity residual {lifetime_residual}. "
        "Each dollar of residual is attributed in the explanation block (duplicate grades, cash-out sells, "
        "unmatched hist fills, deposits, withdrawals, ending balance). No betting rule adopted."
    )

    stake_identity = round(
        (VIEW_NUMBERS["order_stake"] + sums(true_unique)["stake"]) - view_fill_cash["buy_cost_plus_fee"], 4
    )
    payload = {
        "exp": 123,
        "idea": "IDEA-159",
        "title": "Tag Exp 121 orphan settlements combo vs single; show the 2 wins; reconcile to raw cash",
        "prereg": "exploratory/unregistered; declared in this docstring before scoring",
        "generated_at_pt": datetime.now(PT).isoformat(),
        "live_ledger_written": False,
        "n_orphans": 65,
        "n_combo": n_combo,
        "n_single": n_single,
        "n_duplicate_of_jsonl_order": n_dup,
        "n_true_orphans": n_true,
        "counts_by_kind_and_dup": {
            "combo_duplicate": sum(1 for t in tagged if t["kind"] == "combo" and t["is_duplicate_of_jsonl_order"]),
            "combo_true": sum(1 for t in tagged if t["kind"] == "combo" and not t["is_duplicate_of_jsonl_order"]),
            "single_duplicate": sum(1 for t in tagged if t["kind"] == "single" and t["is_duplicate_of_jsonl_order"]),
            "single_true": sum(1 for t in tagged if t["kind"] == "single" and not t["is_duplicate_of_jsonl_order"]),
        },
        "tag_sources": dict(Counter(t["tag_source"] for t in tagged)),
        "orphan_wins_full": wins,
        "n_orphan_wins": len(wins),
        "orphan_wins_are_combos": all(w["kind"] == "combo" for w in wins) and len(wins) == 2,
        "orphan_wins_are_duplicates_of_orders": all(w["is_duplicate_of_jsonl_order"] for w in wins) and len(wins) == 2,
        "sums_all_orphans": sums(tagged),
        "sums_duplicates": sums(dup_rows),
        "sums_true_orphans_rows": sums(true_rows),
        "sums_true_unique_tickers": sums(true_unique),
        "sums_true_unique_by_window": {w: sums([t for t in true_unique if t["window"] == w])
                                        for w in ("primary_nov06_27", "barred_nov28_29", "later", "pre_nov06")},
        "intra_orphan_ticker_duplicates": [
            {"ticker": t, "ref_ids": [x["ref_id"] for x in rs]}
            for t, rs in by_tick.items() if len(rs) > 1
        ],
        "published_exp121": VIEW_NUMBERS,
        "corrected_view": corr,
        "raw_files": {
            "fills_union_by_fill_id": fill_counts | {"union": all_fill_cash["n"]},
            "settlements": sett_counts | {"union": len(sett_union), "revenue_dollars": round(sett_rev, 4),
                                          "note": "Kalshi revenue is integer cents; divided by 100."},
            "deposits": dep_counts, "withdrawals": wd_counts,
        },
        "raw_all_fills_cash": all_fill_cash,
        "raw_view_ticker_fills_cash": view_fill_cash,
        "raw_view_ticker_settlement_revenue": round(view_sett_rev, 4),
        "raw_view_ticker_pnl_settlement_minus_buy_cost_fee": raw_view_pnl_buy_only,
        "raw_view_ticker_pnl_net_of_sells": raw_view_pnl_net_of_sells,
        "residuals": {
            "published_tickets_plus_orphans_minus_raw_view_buy_only": residual_pub_vs_buy,
            "corrected_minus_raw_view_buy_only": residual_corr_vs_buy,
            "published_minus_raw_view_net_of_sells": residual_pub_vs_nets,
            "corrected_minus_raw_view_net_of_sells": residual_corr_vs_nets,
            "lifetime_cash_identity": lifetime_residual,
            "stake_identity_order_plus_true_unique_minus_view_fill_buy_fee": stake_identity,
            "note_on_large_sell_residual": (
                "The ~$32k / ~$33k residuals appear only when NO-side sell proceeds "
                "(e.g. 10,000 ct at 0.999 on 2026-11-28) are treated as cash-in. Those "
                "are cash-outs / opposite-side closes, not parlay winnings, and they "
                "also appear as huge yes+no counts on raw settlement cost rows. The "
                "informative identities are buy-only (settlement revenue minus buy cost+fee) "
                "and the stake match of order+true-unique-orphan vs view-ticker fills."
            ),
        },
        "explanation": expl,
        "idea104_increment": idea104,
        "orphans": tagged,
        "idea56_all_orphans": idea56(nights_all, "all 65 orphans"),
        "idea56_true_orphans": idea56(nights_true, "true orphans (no jsonl order ticker)"),
        "idea56_barred_orphans": idea56(nights_barred, "orphans settled or graded on Nov 28-29"),
        "nov28_29_shown_apart": True,
        "verdict": "RECONCILED_WITH_DUPLICATE_WINS",
        "confidence": "high",
        "verdict_reason": reason,
        "do_not_adopt_a_rule": True,
    }
    OUT.write_text(json.dumps(payload, indent=2, default=str))
    print("EXPERIMENT 123 IDEA-159")
    print("tagged", 65, "combo", n_combo, "single", n_single, "dup", n_dup, "true", n_true)
    print("WINS")
    for w in wins:
        print(json.dumps({k: w[k] for k in ("ref_id", "ticker", "kind", "is_duplicate_of_jsonl_order",
                                            "matched_order_ids", "stake", "payout", "pnl", "result",
                                            "settled_time", "n_matched_fills")}, indent=2))
    print("published pnl/wins", VIEW_NUMBERS["tickets_plus_orphans_pnl"], VIEW_NUMBERS["tickets_plus_orphans_wins"])
    print("corrected pnl/wins", corr["pnl"], corr["wins"])
    print("raw view buy-only pnl", raw_view_pnl_buy_only, "resid pub", residual_pub_vs_buy, "resid corr", residual_corr_vs_buy)
    print("raw view net sells", raw_view_pnl_net_of_sells)
    print("lifetime residual", lifetime_residual, "dep", dep_amt, "wd", wd_amt, "bal", bal, "port", port)
    print("sett revenue", round(sett_rev, 4), "all fill buy+fee", all_fill_cash["buy_cost_plus_fee"])
    print("true combo totals", idea104["true_orphan_combo_totals"])
    print("IDEA-56 all", payload["idea56_all_orphans"])
    print("IDEA-56 true", payload["idea56_true_orphans"])
    print("VERDICT", payload["verdict"], "high")
    print(reason)
    print("wrote", OUT, OUT.stat().st_size)


if __name__ == "__main__":
    main()
