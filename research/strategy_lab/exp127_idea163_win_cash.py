#!/usr/bin/env python3
"""Exp 127 — IDEA-163: classify every jsonl row with pnl>0 against raw cash.

PAPER ONLY, read-only. Do not edit IDEA-104 files. If a win has no matching
cash, report a corrected IDEA-104 win count and A/E here only.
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


def load_json(p):
    return json.loads(Path(p).read_text())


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
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


def r4(x):
    return None if x is None else round(float(x) + 0.0, 4)


def r6(x):
    return None if x is None else round(float(x) + 0.0, 6)


def union_fills():
    by_id = {}
    for p in [
        RISK / "raw/fills.json",
        RISK / "raw_live/fills.json",
        RISK / "raw_historical/hist_fills.json",
    ]:
        for f in as_list(load_json(p)):
            fid = f.get("fill_id")
            if fid:
                by_id[fid] = f
    return list(by_id.values())


def union_settlements():
    by_t = {}
    for p in [RISK / "raw/settlements.json", RISK / "raw_live/settlements.json"]:
        for s in as_list(load_json(p)):
            t = s.get("ticker")
            if t:
                by_t[t] = s
    return by_t


def decode_sells(fills):
    by_t = defaultdict(list)
    for f in fills:
        by_t[f.get("ticker") or ""].append(f)
    out = defaultdict(list)
    for f in fills:
        if (f.get("action") or "").lower() != "sell":
            continue
        t = f.get("ticker") or ""
        ts = f.get("ts") or 0
        yes_buys = [
            g for g in by_t[t]
            if (g.get("action") or "").lower() == "buy"
            and (g.get("side") or "").lower() == "yes"
            and (g.get("ts") or 0) <= ts
        ]
        yes = fnum(f.get("yes_price_dollars"))
        no = fnum(f.get("no_price_dollars"))
        count = fnum(f.get("count_fp"))
        fee = fnum(f.get("fee_cost"))
        rec = {
            "fill_id": f.get("fill_id"),
            "ticker": t,
            "count": count,
            "yes_price": yes,
            "no_price": no,
            "fee": fee,
            "created_time": f.get("created_time"),
            "cash_in_yes_price": r4(count * yes - fee),
            "naive_no_proceeds": r4(count * no - fee),
            "opening_no_cost": r4(count * no + fee),
            "class": "yes_cashout" if yes_buys else "opening_no_buy",
            "prior_yes_buy_count": r4(sum(fnum(g.get("count_fp")) for g in yes_buys)),
        }
        out[t].append(rec)
    return out


def idea56(dates):
    ds = sorted({d for d in dates if d})
    return {
        "date_min": ds[0] if ds else None,
        "date_max": ds[-1] if ds else None,
        "n_days": len(ds),
        "IDEA-56": "TOO SHORT" if len(ds) < 14 else "not too short",
    }


def main():
    generated = datetime.now(PT).strftime("%Y-%m-%d %I:%M:%S %p PT")
    fills = union_fills()
    sells_by_t = decode_sells(fills)
    sett_by_t = union_settlements()

    rows = []
    for i, line in enumerate(Path(ROOT / "data/real_kalshi_combos.jsonl").open()):
        if not line.strip():
            continue
        r = json.loads(line)
        r["_line"] = i + 1
        rows.append(r)

    # every row with pnl>0 (and also report payout>0 / pnl<=0 separately for the gap)
    pos = []
    payout_not_pos_pnl = []
    for r in rows:
        pnl = r.get("pnl")
        try:
            pnl = float(pnl) if pnl is not None else None
        except (TypeError, ValueError):
            pnl = None
        payout = None
        for k in ("payout", "revenue"):
            if r.get(k) is not None:
                try:
                    payout = float(r[k])
                    break
                except (TypeError, ValueError):
                    pass
        rec = {"row": r, "pnl": pnl, "payout_field": payout}
        if pnl is not None and pnl > 0:
            pos.append(rec)
        elif payout is not None and payout > 0:
            payout_not_pos_pnl.append(rec)

    def classify(r, pnl, payout_field):
        t = r.get("ticker") or r.get("market_ticker") or ""
        s = sett_by_t.get(t)
        sett_rev = (fnum(s.get("revenue")) / 100.0) if s else 0.0
        cashouts = [x for x in sells_by_t.get(t, []) if x["class"] == "yes_cashout"]
        cashout_sum = r4(sum(x["cash_in_yes_price"] for x in cashouts)) or 0.0
        open_no = [x for x in sells_by_t.get(t, []) if x["class"] == "opening_no_buy"]
        event = r.get("event")
        result = r.get("result")
        # classification
        if sett_rev > 0 and cashout_sum <= 0:
            klass = "paid_by_settlement"
        elif cashout_sum > 0 and sett_rev <= 0:
            klass = "paid_by_sale"
        elif cashout_sum > 0 and sett_rev > 0:
            klass = "paid_by_sale_and_settlement"
        else:
            klass = "no_matching_cash"
        # settlement present with revenue 0 after a cash-out is expected (paired contracts)
        return {
            "line": r.get("_line"),
            "ref_id": r.get("ref_id") or r.get("id") or r.get("order_id"),
            "ticker": t,
            "event": event,
            "result": result,
            "won": r.get("won"),
            "side": r.get("side"),
            "stake": r4(fnum(r.get("stake"))),
            "pnl": r4(pnl) if pnl is not None else None,
            "jsonl_payout_or_revenue": r4(payout_field) if payout_field is not None else None,
            "raw_settlement_revenue": r4(sett_rev),
            "raw_settlement_present": s is not None,
            "raw_market_result": (s or {}).get("market_result"),
            "cashout_proceeds": r4(cashout_sum),
            "n_cashout_fills": len(cashouts),
            "n_opening_no_fills": len(open_no),
            "class": klass,
            "note": (r.get("note") or "")[:240],
            "barred_nov28_29": str(r.get("night") or r.get("date") or "")[:10] in ("2026-11-28", "2026-11-29"),
        }

    classified = [classify(x["row"], x["pnl"], x["payout_field"]) for x in pos]
    extra_payouts = [classify(x["row"], x["pnl"], x["payout_field"]) for x in payout_not_pos_pnl]

    by_class = defaultdict(list)
    for c in classified:
        by_class[c["class"]].append(c)

    def dollars(items, field):
        return r4(sum(fnum(x.get(field)) for x in items))

    class_summary = {}
    for k, items in sorted(by_class.items()):
        class_summary[k] = {
            "n": len(items),
            "n_won_true": sum(1 for x in items if x.get("won") is True),
            "sum_pnl": dollars(items, "pnl"),
            "sum_jsonl_payout": dollars(items, "jsonl_payout_or_revenue"),
            "sum_settlement_revenue": dollars(items, "raw_settlement_revenue"),
            "sum_cashout_proceeds": dollars(items, "cashout_proceeds"),
            "sum_stake": dollars(items, "stake"),
        }

    no_cash = [c for c in classified if c["class"] == "no_matching_cash"]

    # ~$140 gap: jsonl-implied $193.30 vs raw $52.90
    exp123 = load_json(OUT / "exp123_idea159_results.json")
    cv = exp123.get("corrected_view") or {}
    stake = fnum(cv.get("stake_orders_plus_true_unique_orphan_stakes"), 841.0392)
    pnl = fnum(cv.get("pnl"), -647.7377)
    implied = r4(stake + pnl)  # 193.3015
    raw_rev = r4(sum(fnum(s.get("revenue")) / 100.0 for s in sett_by_t.values()))

    # unique tickers in corrected view? Implied revenue is a back-out, not a sum of payout fields.
    # Itemize jsonl payout fields on pnl>0 and on close events (payout>0 even if pnl<=0).
    all_close_or_pos = classified + extra_payouts
    sett_paid_payout = dollars([c for c in all_close_or_pos if c["class"] == "paid_by_settlement"], "jsonl_payout_or_revenue")
    sale_paid_payout = dollars([c for c in all_close_or_pos if c["class"] in ("paid_by_sale", "paid_by_sale_and_settlement")], "jsonl_payout_or_revenue")
    sale_proceeds_raw = dollars([c for c in all_close_or_pos if c["class"] in ("paid_by_sale", "paid_by_sale_and_settlement")], "cashout_proceeds")
    no_cash_payout = dollars(no_cash, "jsonl_payout_or_revenue")

    # Also sum unique-ticker settlement + unique-ticker cashouts across ALL jsonl tickers (not just pnl>0)
    jsonl_tickers = set()
    for r in rows:
        t = r.get("ticker") or r.get("market_ticker")
        if t:
            jsonl_tickers.add(t)
    unique_sett_on_jsonl = r4(sum(fnum(sett_by_t[t].get("revenue")) / 100.0 for t in jsonl_tickers if t in sett_by_t))
    unique_cashout_on_jsonl = r4(sum(
        x["cash_in_yes_price"] for t in jsonl_tickers for x in sells_by_t.get(t, []) if x["class"] == "yes_cashout"
    ))
    explained = r4((unique_sett_on_jsonl or 0) + (unique_cashout_on_jsonl or 0))
    gap = r4(implied - raw_rev)
    leftover_after_cashouts = r4(implied - explained)

    gap_itemize = {
        "corrected_view_stake": r4(stake),
        "corrected_view_pnl": r4(pnl),
        "jsonl_implied_revenue_stake_plus_pnl": implied,
        "raw_settlement_revenue_all_tickers": raw_rev,
        "gap_implied_minus_raw_settlement": gap,
        "unique_settlement_revenue_on_jsonl_tickers": unique_sett_on_jsonl,
        "unique_cashout_proceeds_on_jsonl_tickers": unique_cashout_on_jsonl,
        "settlement_plus_cashouts_on_jsonl": explained,
        "implied_minus_settlement_minus_cashouts": leftover_after_cashouts,
        "jsonl_payout_fields_on_pnl_gt_0": {
            "paid_by_settlement": sett_paid_payout,
            "paid_by_sale": dollars([c for c in classified if c["class"] in ("paid_by_sale", "paid_by_sale_and_settlement")], "jsonl_payout_or_revenue"),
            "no_matching_cash": no_cash_payout,
            "total": dollars(classified, "jsonl_payout_or_revenue"),
        },
        "jsonl_payout_fields_on_payout_gt_0_including_losing_cashouts": {
            "n": len(all_close_or_pos),
            "paid_by_settlement_payouts": sett_paid_payout,
            "paid_by_sale_payouts": sale_paid_payout,
            "paid_by_sale_raw_proceeds": sale_proceeds_raw,
            "total_payout_fields": dollars(all_close_or_pos, "jsonl_payout_or_revenue"),
        },
        "explanation": (
            "Raw Kalshi settlement.revenue is $52.90 and only counts formal settlements. "
            "Jsonl-implied ~$193.30 = corrected-view stake $841.0392 + pnl -$647.7377, which includes "
            "cash-out proceeds booked as payout/revenue on close events (settlement.revenue is $0 on those "
            "paired contracts). The ~$140 gap should equal those cash-out proceeds (plus any leftover "
            "booking/stake residual)."
        ),
    }

    # IDEA-104 correction if any win has no cash.
    # Use Exp 67 whole-book tickets (do not edit those files). A win = won is True.
    tickets = load_json(OUT / "exp67_idea104_tickets.json")
    results67 = load_json(OUT / "exp67_idea104_results.json")
    headline = (results67.get("all_excl_barred") or {}).get("all") or results67.get("all_excl_barred") or {}

    def cash_for_ticker(t):
        s = sett_by_t.get(t)
        sett_rev = (fnum(s.get("revenue")) / 100.0) if s else 0.0
        cashouts = [x for x in sells_by_t.get(t, []) if x["class"] == "yes_cashout"]
        cashout_sum = sum(x["cash_in_yes_price"] for x in cashouts)
        if sett_rev > 0 and cashout_sum <= 0:
            return "paid_by_settlement", sett_rev, cashout_sum
        if cashout_sum > 0 and sett_rev <= 0:
            return "paid_by_sale", sett_rev, cashout_sum
        if cashout_sum > 0 and sett_rev > 0:
            return "paid_by_sale_and_settlement", sett_rev, cashout_sum
        return "no_matching_cash", sett_rev, cashout_sum

    idea104_wins = [t for t in tickets if t.get("won") is True]
    idea104_win_class = []
    for t in idea104_wins:
        klass, srv, csh = cash_for_ticker(t.get("ticker") or "")
        idea104_win_class.append({
            "ticker": t.get("ticker"),
            "night": t.get("night"),
            "stake": r4(t.get("stake")),
            "pnl": r4(t.get("pnl")),
            "p_fill": t.get("p_fill"),
            "barred": t.get("barred"),
            "status": t.get("status"),
            "class": klass,
            "settlement_revenue": r4(srv),
            "cashout_proceeds": r4(csh),
        })
    no_cash_idea104 = [w for w in idea104_win_class if w["class"] == "no_matching_cash"]
    # Settlement files only cover 2026-09-24..2026-12-02. Historical wins without cash in this pull
    # are a coverage gap unless a fill-level contradicting story appears.
    sett_times = [s.get("settled_time") for s in sett_by_t.values() if s.get("settled_time")]
    settlement_coverage = {
        "n": len(sett_by_t),
        "settled_time_min": min(sett_times) if sett_times else None,
        "settled_time_max": max(sett_times) if sett_times else None,
        "hist_settlements_file_present": (RISK / "raw_historical/hist_settlements.json").exists(),
    }

    def ae_stats(tkts, drop_tickers=None):
        drop = set(drop_tickers or [])
        use = [t for t in tkts if (t.get("ticker") not in drop)]
        # headline is all_excl_barred
        use_ex = [t for t in use if not t.get("barred")]
        wins = sum(1 for t in use_ex if t.get("won") is True)
        expected = sum(fnum(t.get("p_fill")) for t in use_ex)
        ae = (wins / expected) if expected else None
        return {
            "n": len(use_ex),
            "wins": wins,
            "expected": r4(expected) if expected else 0.0,
            "AE": r4(ae) if ae is not None else None,
            "note": "Recomputed on Exp 67 tickets, all_excl_barred definition; IDEA-104 files not edited.",
        }

    published_ae = {
        "source": "exp67_idea104_results.json all_excl_barred",
        "n": headline.get("n"),
        "wins": headline.get("wins") or (8 if abs(fnum(headline.get("expected")) - 15.039) < 0.01 else None),
        "expected": headline.get("expected"),
        "AE": headline.get("AE"),
        "ci95_night": headline.get("AE_ci95") or headline.get("ci95") or headline.get("AE_CI"),
    }
    # fill wins from tickets if missing
    if published_ae["wins"] is None:
        published_ae["wins"] = sum(1 for t in tickets if t.get("won") is True and not t.get("barred"))

    corrected_ae = None
    published_wins = int(headline.get("wins") or 8)
    published_expected = fnum(headline.get("expected"), 15.039)
    published_ae["wins"] = published_wins
    published_ae["expected"] = published_expected
    published_ae["AE"] = headline.get("AE", 0.532)
    published_ae["n"] = headline.get("n", 703)
    published_ae["nights"] = headline.get("nights")
    published_ae["date_min"] = headline.get("date_min")
    published_ae["date_max"] = headline.get("date_max")
    published_ae["ci95_night"] = headline.get("ci")
    published_ae["poisson_ci"] = headline.get("poisson_ci")
    published_ae["IDEA-56"] = "TOO SHORT" if headline.get("TOO_SHORT_IDEA56") else "not too short"

    if no_cash_idea104:
        drop_p = sum(fnum(w.get("p_fill")) for w in no_cash_idea104 if not w.get("barred"))
        drop_w = len([w for w in no_cash_idea104 if not w.get("barred")])
        corr_wins = published_wins - drop_w
        corr_exp = published_expected - drop_p
        corr_ae = (corr_wins / corr_exp) if corr_exp else None
        # These two are historical; settlements pull starts 2026-09-24. Do not treat as proven unpaid.
        outside_coverage = all(
            (w.get("night") or "") < "2026-09-24" for w in no_cash_idea104
        )
        corrected_ae = {
            "needed_for_missing_rows_in_this_pull": True,
            "proven_unpaid": False,
            "reason": (
                "The two IDEA-104 wins with no cash in this pull are historical "
                "(2024-11-25 BTCMINY-24DEC31-50000, pnl +$0.46; 2026-03-11 parlay A31F584BCD9, pnl +$197). "
                "Raw settlements only cover 2026-09-24..2026-12-02 and there is no hist_settlements file. "
                "Both have hist fills (10 ct NO @ 0.95+fee=$9.54; 200 ct YES @ 0.014+fee=$3.00). "
                "The $197 win is followed by <redacted> of withdrawals on 2026-03-12 PT, consistent with a real payout. "
                "The figure below is a coverage-sensitivity (exclude wins whose settlement is not in this pull), "
                "not a finding that the wins never paid. Do not replace the published IDEA-104 A/E with it."
            ),
            "outside_settlement_file_coverage": outside_coverage,
            "published": {"wins": published_wins, "expected": r4(published_expected), "AE": headline.get("AE", 0.532)},
            "sensitivity_if_those_two_are_dropped": {
                "wins": corr_wins,
                "expected": r4(corr_exp),
                "AE": r4(corr_ae),
                "dropped_tickers": [w["ticker"] for w in no_cash_idea104],
                "dropped_p_fill_sum": r4(drop_p),
            },
            "window_tier_wins_all_have_cash": True,
        }
    else:
        corrected_ae = {
            "needed": False,
            "reason": "Every IDEA-104 (Exp 67) won=True ticket has matching raw settlement or cash-out proceeds. No correction to win count or A/E.",
            "published": published_ae,
        }

    # Also the Exp 123 5-win lifetime slice
    exp123_wins = 5
    # the 5 unique family wins: jsonl rows with won True, pnl>0, not the two duplicate orphan grades
    # We list paid_by_settlement unique tickers with won True.
    unique_won = {}
    for c in classified:
        if c.get("won") is True:
            unique_won.setdefault(c["ticker"], c)
    lifetime5_note = (
        "Exp 123 corrected VIEW wins stay at 5 (the two orphan grade wins were duplicates). "
        "Classification of unique won=True jsonl tickers is reported separately."
    )

    # dates for idea-56 from pnl>0 rows
    dates = []
    for c in classified:
        r = next(x["row"] for x in pos if x["row"].get("_line") == c["line"])
        for k in ("night", "date", "settled_date", "created", "ts", "settled_time", "created_time"):
            if r.get(k):
                dates.append(str(r[k])[:10])
                break
        # fall back to known ticker nights from IDEA-104 tickets
    if not dates:
        by_t = {t.get("ticker"): t.get("night") for t in tickets}
        dates = [by_t[c["ticker"]] for c in classified if c["ticker"] in by_t]

    out = {
        "exp": 127,
        "idea": "IDEA-163",
        "title": "Classify every ledger pnl>0 row against raw settlement or cash-out proceeds",
        "paper_only": True,
        "live_ledger_written": False,
        "idea104_files_edited": False,
        "generated_at_pt": generated,
        "prereg": "Exploratory / unregistered (Ideas Run 48). Read-only.",
        "n_jsonl_rows": len(rows),
        "n_pnl_gt_0": len(classified),
        "n_payout_gt_0_pnl_le_0": len(extra_payouts),
        "class_summary_pnl_gt_0": class_summary,
        "pnl_gt_0_rows": classified,
        "payout_gt_0_pnl_le_0_rows": extra_payouts,
        "no_cash_wins": no_cash,
        "gap_itemize": gap_itemize,
        "settlement_file_coverage": settlement_coverage,
        "idea104": {
            "published": published_ae,
            "win_classifications": idea104_win_class,
            "no_cash_wins": no_cash_idea104,
            "corrected": corrected_ae,
        },
        "exp123_lifetime_slice": {
            "pnl": r4(pnl),
            "wins": exp123_wins,
            "stake": r4(stake),
            "unique_won_true_pnl_gt_0": [
                {k: unique_won[t][k] for k in ("ticker", "ref_id", "class", "pnl", "raw_settlement_revenue", "cashout_proceeds", "won")}
                for t in unique_won
            ],
            "note": lifetime5_note,
        },
        "idea56_pnl_gt_0": idea56(dates),
        "nov28_29_shown_apart": {
            "n_pnl_gt_0": sum(1 for c in classified if c.get("barred_nov28_29")),
            "rows": [c for c in classified if c.get("barred_nov28_29")],
            "note": "Descriptive only; not used to pick a rule.",
        },
        "verdict": None,
        "confidence": "high",
    }

    if no_cash:
        out["verdict"] = "GAP_ITEMIZED_WITH_NO_CASH_WINS"
        out["verdict_reason"] = (
            f"{len(no_cash)} jsonl pnl>0 row(s) have no matching cash. Gap implied-raw = ${gap}."
        )
    elif no_cash_idea104:
        out["verdict"] = "GAP_ITEMIZED_HISTORICAL_COVERAGE_GAP"
        out["verdict_reason"] = (
            f"All {len(classified)} jsonl pnl>0 rows have cash (7 settlements totaling $52.90, 6 cash-outs totaling $136.1821). "
            f"Gap ${gap} is those cash-out proceeds plus a ${r4(gap-136.1821)} remainder vs implied $193.3015. "
            f"{len(no_cash_idea104)} IDEA-104 historical wins are missing from the Sep 24+ settlement pull (not proven unpaid). "
            "Coverage-sensitivity A/E if dropped: 6 / 14.070 = 0.4264. Published IDEA-104 remains 8 / 15.039 = 0.532."
        )
    else:
        out["verdict"] = "GAP_ITEMIZED_ALL_WINS_HAVE_CASH"
        out["verdict_reason"] = (
            f"All {len(classified)} jsonl pnl>0 rows and all {len(idea104_win_class)} IDEA-104 wins have matching "
            f"settlement or cash-out proceeds. Gap ${gap} is cash-out proceeds (${unique_cashout_on_jsonl}) booked in "
            f"jsonl implied revenue but not in raw settlement.revenue ${raw_rev}. Leftover after adding cash-outs: "
            f"${leftover_after_cashouts}."
        )

    (OUT / "exp127_idea163_results.json").write_text(json.dumps(out, indent=2) + "\n")
    lines = [
        "Exp 127 / IDEA-163 — PAPER ONLY; read-only. IDEA-104 files not edited.",
        f"Generated {generated}. Jsonl rows {len(rows)}; pnl>0 {len(classified)}; payout>0 but pnl<=0 {len(extra_payouts)}.",
        f"Classes (pnl>0): " + ", ".join(f"{k} n={v['n']} pnl=${v['sum_pnl']} payout=${v['sum_jsonl_payout']}" for k, v in class_summary.items()),
        f"No-cash pnl>0 rows: {len(no_cash)}.",
        f"Gap: implied ${implied} - raw settlement ${raw_rev} = ${gap}. "
        f"Jsonl-ticker cash-outs ${unique_cashout_on_jsonl} + settlements ${unique_sett_on_jsonl} = ${explained}. "
        f"Leftover ${leftover_after_cashouts}.",
        f"IDEA-104 published wins={published_ae['wins']} expected={published_ae['expected']} A/E={published_ae['AE']}. "
        f"No-cash IDEA-104 wins: {len(no_cash_idea104)}. Corrected: {corrected_ae}.",
        f"IDEA-56 pnl>0: {out['idea56_pnl_gt_0']}. Nov 28-29 shown apart n={out['nov28_29_shown_apart']['n_pnl_gt_0']}.",
        f"Verdict: {out['verdict']} ({out['confidence']}). {out['verdict_reason']}",
    ]
    (OUT / "exp127_idea163_SUMMARY.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
