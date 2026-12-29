#!/usr/bin/env python3
"""Exp 120 — IDEA-156: after-fee PCT_best on existing RFQ rounds with 2+ maker quotes.

PAPER / READ-ONLY. No new RFQs, no live change, no network.

Sources (already captured):
  - research/strategy_lab/lpe_rfq_dataset.json (c1_rfq_quotes + safe_leg_requote_log;
    this is the Exp 94 round table)
  - research/market_scout/large_parlay/rounds_dataset.json
  - research/market_scout/RFQ_LADDER_2026-12-01.csv
Union by rfq id; keep the record with the most quote ratios. Eligible if n_quotes >= 2.

PCT_best = best maker quote multiple / ask-product (posted) multiple.
PCT_best_after_fee uses the Exp 94 fee_adj definition:
    p = 1 / (posted * PCT_best)
    PCT_after_fee = PCT_best / (1 + 0.07 * (1 - p))
The 7% is applied once; it is not stacked on a ratio that is already net of fee.
(The ladder CSV's ratio_quote_over_product_net_of_fees is reported as a comparison
only and is not the primary after-fee number.)

best/median quote ratio = max(ratios) / median(ratios).

Share of rounds with PCT_best_after_fee >= 1.0 and >= 1.2, overall and by leg
family, with night-clustered bootstrap CIs (B=2000, seed 120).
Leg family = sport mix of the ticket's legs (NBA, NHL, NFL, CFB, mixed).
n_legs buckets are a secondary split, not the family definition.

Frozen rule (declared before scoring): accept only if PCT_best_after_fee >= 1.0.
Score accepted rounds with EV = PCT_best_after_fee * h^n, h = Exp 87 pool
0.9841 [0.9792, 0.9890] (the 0.87-0.99 chalk pool; Exp 91 reports 0.98411122).
Sensitivity at the CI endpoints is reported. This EV is a model quantity, not
a settlement EV. Settlement Y is shown if present but is not used to pick.

Best-of-k quotes are order statistics: P(max PCT >= 1) is inflated relative to
a single random quote. We report whether PCT_best >= 1 happens at all, and
how often, on raw and after-fee PCT, including vs the median quote.

Windows: primary = nights in [2026-11-06, 2026-11-27]; barred Nov 28-29 shown
apart and not used to pick; later (Nov 30, Dec 1, ...) one-look descriptive.
IDEA-56 on the primary eligible (2+ quote) set.
"""
from __future__ import annotations

import csv, json, math, re, sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lpe_common import boot_cluster, holdout_line

ROOT = Path("/workspace/master-betting")
LAB = ROOT / "research/strategy_lab"
OUT = LAB / "exp120_idea156_results.json"
PT = ZoneInfo("America/Los_Angeles")
H_HAT, H_LO, H_HI = 0.9841, 0.9792, 0.9890
B_BOOT, SEED = 2000, 120
FEE_C = 0.07


def fee_adj_pct(pct, posted):
    if not posted or not pct or posted * pct <= 0:
        return None
    p = 1.0 / (posted * pct)
    if p >= 1:
        return None
    return pct / (1.0 + FEE_C * (1.0 - p))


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


def family_from_tickers(tickers):
    sports = set()
    for t in tickers:
        if not t:
            continue
        m = re.match(r"(KX[A-Z]+)", str(t))
        s = m.group(1) if m else str(t)
        if "NFL" in s:
            sports.add("NFL")
        elif "NBA" in s:
            sports.add("NBA")
        elif "NHL" in s:
            sports.add("NHL")
        elif "CFB" in s or "NCAAF" in s:
            sports.add("CFB")
        elif "CBB" in s or "NCAAB" in s or "NCAAMB" in s:
            sports.add("CBB")
        else:
            sports.add("OTHER")
    if not sports:
        return "UNK"
    if len(sports) == 1:
        return next(iter(sports))
    return "MIXED:" + "+".join(sorted(sports))


def legs_tickers(legs):
    out = []
    for item in legs or []:
        if isinstance(item, (list, tuple)) and item:
            out.append(item[0])
        elif isinstance(item, dict):
            out.append(item.get("ticker") or item.get("market_ticker") or "")
        elif isinstance(item, str):
            out.append(item)
    return out


def nbk(n):
    if n is None:
        return "unk"
    if n <= 10:
        return "<=10"
    if n <= 25:
        return "11-25"
    if n <= 39:
        return "26-39"
    return "40+"


def boot_share(flags, days, B=B_BOOT, seed=SEED):
    if not flags:
        return None
    point = float(np.mean(flags))
    days = list(days)
    if len(set(days)) < 2:
        return {"n": int(len(flags)), "n_nights": int(len(set(days))),
                "point": round(point, 4), "ci95": [None, None], "ci_excludes_target": None}
    ci = boot_cluster(list(np.asarray(flags, float)), days, lambda s: float(np.mean(s)), B=B, seed=seed)
    lo, hi = ci[0], ci[1]
    return {
        "n": int(len(flags)),
        "n_nights": int(len(set(days))),
        "point": round(point, 4),
        "ci95": [None if lo is None else round(float(lo), 4),
                 None if hi is None else round(float(hi), 4)],
        "ci_excludes_0": bool(lo is not None and (lo > 0 or hi < 0)),
    }


def boot_median(vals, days, B=B_BOOT, seed=SEED):
    if not vals:
        return None
    point = float(np.median(vals))
    days = list(days)
    if len(set(days)) < 2:
        return {"n": int(len(vals)), "n_nights": int(len(set(days))),
                "point": round(point, 4), "ci95": [None, None]}
    ci = boot_cluster(list(np.asarray(vals, float)), days, lambda s: float(np.median(s)), B=B, seed=seed)
    lo, hi = ci[0], ci[1]
    return {
        "n": int(len(vals)),
        "n_nights": int(len(set(days))),
        "point": round(point, 4),
        "ci95": [None if lo is None else round(float(lo), 4),
                 None if hi is None else round(float(hi), 4)],
    }


def load_rounds():
    by = {}

    def add(rec, src):
        rfq = rec.get("rfq")
        if not rfq or rec.get("n_quotes", 0) < 2:
            return
        ratios = [float(x) for x in rec["ratios"] if x is not None and float(x) > 0]
        if len(ratios) < 2:
            return
        rec = dict(rec)
        rec["ratios"] = ratios
        rec["n_quotes"] = len(ratios)
        rec["src_list"] = [src]
        prev = by.get(rfq)
        if prev is None or rec["n_quotes"] > prev["n_quotes"]:
            if prev:
                rec["src_list"] = sorted(set(prev.get("src_list", []) + [src]))
            by[rfq] = rec
        else:
            prev["src_list"] = sorted(set(prev.get("src_list", []) + [src]))

    # Exp 94 / requote / c1
    D = json.loads((LAB / "lpe_rfq_dataset.json").read_text())
    for r in D:
        add({
            "rfq": r["rfq"],
            "day": r.get("date"),
            "posted": r.get("posted"),
            "ratios": list(r.get("ratios") or []),
            "n_quotes": len(r.get("ratios") or []),
            "n_legs": r.get("n_legs"),
            "family": family_from_tickers(legs_tickers(r.get("legs"))),
            "Y": r.get("Y"),
            "src_raw": r.get("src"),
        }, "lpe_rfq_dataset:" + str(r.get("src")))

    # Market Scout rounds
    MS = json.loads((ROOT / "research/market_scout/large_parlay/rounds_dataset.json").read_text())
    for r in MS:
        nq = int(r.get("nq") or 0)
        pct = r.get("pct")
        # only the best is stored; cannot form best/median without the other quotes
        # unless nq>=2 AND we have more than the single pct. Skip median if only one ratio.
        if nq < 2 or not pct or not r.get("posted"):
            continue
        # We only have the best PCT, not the full quote list. Still eligible for
        # PCT_best shares if we can confirm nq>=2, but best/median is missing.
        add({
            "rfq": r["rfq"],
            "day": r.get("day"),
            "posted": r.get("posted"),
            "ratios": [float(pct)],  # will fail n_quotes>=2 unless already present
            "n_quotes": nq,
            "n_legs": r.get("n"),
            "family": "UNK",
            "Y": None,
            "src_raw": "ms_rounds",
            "ms_nq": nq,
            "ms_pct_allin": r.get("pct_allin"),
            "best_only": True,
        }, "market_scout_rounds")

    # Ladder CSV: notes contain quote_yes_prices min/med/max; n_quotes given.
    # PCT_best raw = ratio_quote_over_product_raw; also have quote multiples.
    path = ROOT / "research/market_scout/RFQ_LADDER_2026-12-01.csv"
    for row in csv.DictReader(path.open()):
        try:
            nq = int(row.get("n_quotes") or 0)
        except ValueError:
            continue
        if nq < 2:
            continue
        raw = row.get("ratio_quote_over_product_raw")
        posted = row.get("product_leg_asks")
        # posted multiple = 1 / product_leg_asks
        try:
            prod = float(posted)
            posted_mult = 1.0 / prod if prod > 0 else None
            pct = float(raw)
        except (TypeError, ValueError):
            continue
        notes = row.get("notes") or ""
        # quote_yes_prices min/med/max
        m = re.search(r"quote_yes_prices min/med/max=([0-9.]+)/([0-9.]+)/([0-9.]+)", notes)
        ratios = [pct]
        best_over_med = None
        if m:
            qmin, qmed, qmax = map(float, m.groups())
            if qmin > 0 and qmed > 0:
                # payout multiples: 1/q ; best is 1/qmin
                best_over_med = (1.0 / qmin) / (1.0 / qmed)
                # reconstruct three ratios vs posted: (1/q) / posted_mult = (1/q)*prod
                if posted_mult:
                    ratios = [(1.0 / q) / posted_mult for q in (qmin, qmed, qmax) if q > 0]
        day = None
        ts = row.get("ts") or ""
        if ts:
            try:
                day = datetime.fromisoformat(ts).astimezone(PT).date().isoformat()
            except Exception:
                day = ts[:10]
        # NFL Dec 6 games in notes → family NFL; ladder is NFL
        fam = "NFL" if "DEC" in notes or "NFL" in notes else "UNK"
        rec = {
            "rfq": row.get("rfq_id"),
            "day": day,
            "posted": posted_mult,
            "ratios": ratios,
            "n_quotes": nq,
            "n_legs": int(row["n_legs"]) if row.get("n_legs") else None,
            "family": fam,
            "Y": None,
            "src_raw": "ms_ladder_2026-12-01",
            "ladder_net_ratio": float(row["ratio_quote_over_product_net_of_fees"]) if row.get("ratio_quote_over_product_net_of_fees") else None,
            "ladder_best_over_med": best_over_med,
            "ladder_variant": row.get("variant") or row.get("test"),
        }
        add(rec, "market_scout_ladder")
    return list(by.values())


def enrich(r):
    rs = sorted(r["ratios"], reverse=True)
    r["pct_best"] = rs[0]
    r["pct_med"] = float(np.median(rs)) if rs else None
    r["best_over_median"] = (rs[0] / r["pct_med"]) if r["pct_med"] else None
    if r.get("ladder_best_over_med") and (len(rs) < 2 or r.get("best_only")):
        r["best_over_median"] = r["ladder_best_over_med"]
    r["pct_best_after_fee"] = fee_adj_pct(r["pct_best"], r.get("posted"))
    r["pct_med_after_fee"] = fee_adj_pct(r["pct_med"], r.get("posted")) if r["pct_med"] else None
    r["win"] = window(r.get("day"))
    n = r.get("n_legs")
    r["n_legs_band"] = nbk(n)
    r["h_n"] = (H_HAT ** n) if n is not None else None
    paf = r["pct_best_after_fee"]
    r["EV_h"] = (paf * (H_HAT ** n)) if (paf is not None and n is not None) else None
    r["EV_h_lo"] = (paf * (H_LO ** n)) if (paf is not None and n is not None) else None
    r["EV_h_hi"] = (paf * (H_HI ** n)) if (paf is not None and n is not None) else None
    r["accept"] = bool(paf is not None and paf >= 1.0)
    return r


def pack_shares(rows, label):
    rows = [r for r in rows if r.get("pct_best_after_fee") is not None]
    if not rows:
        return {"label": label, "n": 0}
    days = [r["day"] for r in rows]
    flags1 = [1.0 if r["pct_best_after_fee"] >= 1.0 else 0.0 for r in rows]
    flags12 = [1.0 if r["pct_best_after_fee"] >= 1.2 else 0.0 for r in rows]
    flags1_raw = [1.0 if r["pct_best"] >= 1.0 else 0.0 for r in rows]
    bom = [r["best_over_median"] for r in rows if r.get("best_over_median")]
    evs = [r["EV_h"] for r in rows if r.get("accept") and r.get("EV_h") is not None]
    ev_days = [r["day"] for r in rows if r.get("accept") and r.get("EV_h") is not None]
    nights = sorted({d for d in days if d})
    games = None
    return {
        "label": label,
        "n": len(rows),
        "n_accepted_pct_after_fee_ge_1": int(sum(flags1)),
        "share_pct_after_fee_ge_1": boot_share(flags1, days),
        "share_pct_after_fee_ge_1_2": boot_share(flags12, days),
        "share_pct_raw_ge_1": boot_share(flags1_raw, days),
        "median_pct_best": boot_median([r["pct_best"] for r in rows], days),
        "median_pct_best_after_fee": boot_median([r["pct_best_after_fee"] for r in rows], days),
        "median_best_over_median": boot_median(bom, [r["day"] for r in rows if r.get("best_over_median")]) if bom else None,
        "n_with_best_over_median": len(bom),
        "accepted_EV_pct_x_h_n": boot_median(evs, ev_days) if evs else {"n": 0},
        "accepted_mean_EV_pct_x_h_n": (
            boot_share  # placeholder, replaced below
            and None
        ),
        "idea56": holdout_line(nights, None, label),
        "nights": nights,
        "date_min": min(nights) if nights else None,
        "date_max": max(nights) if nights else None,
        "n_days": len(nights),
    }


def mean_pack(vals, days):
    if not vals:
        return {"n": 0}
    point = float(np.mean(vals))
    if len(set(days)) < 2:
        return {"n": int(len(vals)), "n_nights": int(len(set(days))),
                "point": round(point, 6), "ci95": [None, None]}
    ci = boot_cluster(list(np.asarray(vals, float)), list(days), lambda s: float(np.mean(s)), B=B_BOOT, seed=SEED)
    lo, hi = ci[0], ci[1]
    return {"n": int(len(vals)), "n_nights": int(len(set(days))),
            "point": round(point, 6),
            "ci95": [None if lo is None else round(float(lo), 6),
                     None if hi is None else round(float(hi), 6)]}


def main():
    raw = load_rounds()
    rows = [enrich(r) for r in raw]
    # drop best-only MS rows that never got a 2nd ratio from another source
    rows = [r for r in rows if len(r["ratios"]) >= 2 or (r.get("ms_nq") or 0) >= 2 and r.get("pct_best")]
    # For MS-only best-only, len(ratios)==1: include for share-of-best if nq>=2,
    # but we cannot compute best/median. Keep them tagged.
    eligible = [r for r in rows if r.get("pct_best") is not None and r.get("posted")]

    def sl(rs, win=None, fam=None, band=None):
        out = rs
        if win:
            out = [r for r in out if r["win"] == win]
        if fam:
            out = [r for r in out if r["family"] == fam]
        if band:
            out = [r for r in out if r["n_legs_band"] == band]
        return out

    windows = ["primary_nov06_27", "barred_nov28_29", "later", "pre_nov06"]
    families = sorted({r["family"] for r in eligible})
    bands = ["<=10", "11-25", "26-39", "40+"]

    shares = {}
    for w in windows:
        pack = pack_shares(sl(eligible, win=w), w)
        evs = [r["EV_h"] for r in sl(eligible, win=w) if r.get("accept") and r.get("EV_h") is not None]
        evd = [r["day"] for r in sl(eligible, win=w) if r.get("accept") and r.get("EV_h") is not None]
        pack["accepted_mean_EV_pct_x_h_n"] = mean_pack(evs, evd)
        # sensitivity
        for lab, key in (("lo", "EV_h_lo"), ("hi", "EV_h_hi")):
            vs = [r[key] for r in sl(eligible, win=w) if r.get("accept") and r.get(key) is not None]
            pack[f"accepted_mean_EV_h_{lab}"] = mean_pack(vs, evd)
        shares[w] = pack
        shares[w]["by_family"] = {}
        for f in families:
            sub = sl(eligible, win=w, fam=f)
            if sub:
                shares[w]["by_family"][f] = pack_shares(sub, f"{w}|{f}")
        shares[w]["by_n_legs"] = {}
        for b in bands:
            sub = sl(eligible, win=w, band=b)
            if sub:
                shares[w]["by_n_legs"][b] = pack_shares(sub, f"{w}|{b}")

    prim = sl(eligible, win="primary_nov06_27")
    n_ge1_raw = sum(1 for r in prim if r["pct_best"] >= 1)
    n_ge1_fee = sum(1 for r in prim if r.get("pct_best_after_fee") is not None and r["pct_best_after_fee"] >= 1)
    n_ge12 = sum(1 for r in prim if r.get("pct_best_after_fee") is not None and r["pct_best_after_fee"] >= 1.2)
    med_ge1 = sum(1 for r in prim if r.get("pct_med_after_fee") is not None and r["pct_med_after_fee"] >= 1)
    max_pct = max((r["pct_best"] for r in prim), default=None)
    max_paf = max((r["pct_best_after_fee"] for r in prim if r.get("pct_best_after_fee") is not None), default=None)

    # order-statistic note data
    nq = [r["n_quotes"] for r in prim]
    idea56 = holdout_line([r["day"] for r in prim if r.get("day")], None, "primary 2+ quotes")

    # sources
    src_counts = defaultdict(int)
    for r in eligible:
        for s in r.get("src_list") or [r.get("src_raw")]:
            src_counts[s] += 1

    # compact row list for audit (no huge legs)
    compact = []
    for r in eligible:
        compact.append({
            "rfq": r["rfq"], "day": r.get("day"), "win": r["win"],
            "family": r["family"], "n_legs": r.get("n_legs"),
            "n_quotes": r["n_quotes"], "posted": r.get("posted"),
            "pct_best": None if r["pct_best"] is None else round(r["pct_best"], 6),
            "pct_best_after_fee": None if r["pct_best_after_fee"] is None else round(r["pct_best_after_fee"], 6),
            "best_over_median": None if r.get("best_over_median") is None else round(r["best_over_median"], 4),
            "accept": r["accept"],
            "EV_h": None if r.get("EV_h") is None else round(r["EV_h"], 6),
            "Y": r.get("Y"),
            "src_list": r.get("src_list"),
        })

    # Does PCT_best>=1 happen at all?
    happens_primary_raw = bool(n_ge1_raw)
    happens_primary_fee = bool(n_ge1_fee)
    happens_any_fee = any(r.get("pct_best_after_fee") is not None and r["pct_best_after_fee"] >= 1 for r in eligible)

    if not prim:
        verdict = "UNSCOREABLE"
        conf = "high"
        reason = "No 2+ quote rounds in the primary Nov 6-27 window."
    elif happens_primary_fee:
        verdict = "ALIVE_DESCRIPTIVE"
        conf = "high"
        reason = (
            f"Primary n={len(prim)} rounds with 2+ quotes. "
            f"PCT_best_after_fee>=1 in {n_ge1_fee}/{len(prim)}; >=1.2 in {n_ge12}/{len(prim)}. "
            f"Raw PCT_best>=1 in {n_ge1_raw}/{len(prim)}. "
            f"Median-quote after-fee >=1 in {med_ge1}/{len(prim)} "
            f"(order-statistic contrast: the best-of-k threshold fires more often than a typical quote). "
            "The frozen rule is scored with EV=PCT_after_fee*h^n; no rule is adopted."
        )
    else:
        verdict = "DEAD_OR_EMPTY_RULE"
        conf = "high"
        reason = (
            f"Primary n={len(prim)} rounds with 2+ quotes. "
            f"PCT_best_after_fee>=1 never happens ({n_ge1_fee}/{len(prim)}; raw >=1 in {n_ge1_raw}/{len(prim)}; "
            f"max after-fee PCT_best={max_paf}). The frozen accept-if-PCT_best>=1.0 rule selects an empty set "
            "on the primary. Best-of-k is an order statistic and still never clears 1 after the fee. "
            "No rule is adopted."
        )

    payload = {
        "exp": 120,
        "idea": "IDEA-156",
        "title": "After-fee PCT_best on existing 2+ maker-quote RFQ rounds; frozen PCT_best>=1 rule",
        "prereg": "exploratory/unregistered; rule and fee definition declared in this docstring before scoring",
        "generated_at_pt": datetime.now(PT).isoformat(),
        "h_pool_exp87": {"h": H_HAT, "ci95": [H_LO, H_HI], "source": "Exp 87 / Exp 91 0.87-0.99 chalk pool"},
        "fee_definition": "Exp 94 fee_adj_pct: PCT/(1+0.07*(1-p)), p=1/(posted*PCT); fee applied once",
        "n_eligible": len(eligible),
        "n_primary": len(prim),
        "n_barred": len(sl(eligible, "barred_nov28_29")),
        "n_later": len(sl(eligible, "later")),
        "source_counts": dict(src_counts),
        "shares": shares,
        "primary_does_pct_best_ge_1_happen": {
            "raw": happens_primary_raw,
            "after_fee": happens_primary_fee,
            "n_raw_ge_1": n_ge1_raw,
            "n_after_fee_ge_1": n_ge1_fee,
            "n_after_fee_ge_1_2": n_ge12,
            "n_median_after_fee_ge_1": med_ge1,
            "max_pct_best_raw": None if max_pct is None else round(float(max_pct), 6),
            "max_pct_best_after_fee": None if max_paf is None else round(float(max_paf), 6),
            "median_n_quotes": int(np.median(nq)) if nq else None,
            "order_statistic_note": (
                "PCT_best is the max of k maker quotes, so P(PCT_best>=1) is larger than "
                "P(a single quote >=1). Contrast share_pct_after_fee_ge_1 with the median-quote "
                "rate n_median_after_fee_ge_1. A rule that fires only because we picked the best "
                "of k is not a random-quote edge."
            ),
        },
        "happens_any_window_after_fee_ge_1": happens_any_fee,
        "idea56_primary": idea56,
        "barred_shown_apart": True,
        "nov28_29_used_to_pick": False,
        "rounds": compact,
        "verdict": verdict,
        "confidence": conf,
        "verdict_reason": reason + f" IDEA-56 primary: {idea56}",
        "do_not_adopt_a_rule": True,
    }
    OUT.write_text(json.dumps(payload, indent=2, default=str))
    print("EXPERIMENT 120 IDEA-156")
    print("eligible", len(eligible), "primary", len(prim), "barred", payload["n_barred"], "later", payload["n_later"])
    print("primary share ge1", shares["primary_nov06_27"].get("share_pct_after_fee_ge_1"))
    print("primary share ge1.2", shares["primary_nov06_27"].get("share_pct_after_fee_ge_1_2"))
    print("happen raw/fee", happens_primary_raw, happens_primary_fee, "n", n_ge1_raw, n_ge1_fee, "max_paf", max_paf)
    print("accepted EV", shares["primary_nov06_27"].get("accepted_mean_EV_pct_x_h_n"))
    print("by family primary", {k: v.get("n") for k, v in shares["primary_nov06_27"]["by_family"].items()})
    print("IDEA-56", idea56)
    print("VERDICT", verdict, conf)
    print(reason)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
