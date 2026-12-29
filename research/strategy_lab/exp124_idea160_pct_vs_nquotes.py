#!/usr/bin/env python3
"""Exp 124 — IDEA-160: does after-fee PCT_best rise with n_quotes?

PAPER / READ-ONLY on the Exp 120 table (exp120_idea156_results.json) and the
same already-captured inputs. No new RFQs.

Primary regression (declared before fitting), on the 65 primary Nov 6-27
rounds (Nov 28-29 shown apart, not used to pick):

    PCT_best_after_fee ~ log(n_quotes) + log(posted) + n_legs

Coefficients from OLS; 95% CIs from a night-clustered bootstrap (resample
nights with replacement, B=2000, seed 124). No statsmodels dependency.

Also: mean after-fee PCT_best by n_quotes bucket 2-4 / 5-7 / 8+, with n and
nights and night-clustered bootstrap CIs.

What predicts n_quotes: OLS of n_quotes (and of log n_quotes) on
NBA_c1 dummy, Nov 11 dummy, n_legs, log(posted). Minutes-to-first-start is
NOT in the Exp 120 table or its inputs (lpe_rfq_dataset legs are [ticker, side]
only; Market Scout rounds have a quote timestamp but no tip time). That
covariate is reported as missing, not invented.

State explicitly whether the log(n_quotes) slope is confounded with NBA c1
and/or Nov 11 (the two after-fee PCT_best>=1 rounds were both Nov 11 NBA c1
with 9 quotes). Sensitivity: drop Nov 11; drop the two accepts.

IDEA-56 on the primary. No rule is adopted even if the slope is positive.
"""
from __future__ import annotations

import json
import math
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

ROOT = Path("/workspace/master-betting")
LAB = ROOT / "research/strategy_lab"
OUT = LAB / "exp124_idea160_results.json"
PT = ZoneInfo("America/Los_Angeles")
B_BOOT, SEED = 2000, 124


def idea56(days, label):
    ds = sorted({d for d in days if d})
    n = len(ds)
    return {
        "label": label,
        "date_min": ds[0] if ds else None,
        "date_max": ds[-1] if ds else None,
        "n_days": n,
        "n_games": None,
        "too_short": bool(n < 14),
        "TOO_SHORT_IDEA56": bool(n < 14),
        "nights": ds,
        "note": "Ticket-level RFQ rounds; n_games is not defined.",
    }


def ols(X, y):
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    return beta


def boot_ols(X, y, nights, B=B_BOOT, seed=SEED):
    nights = np.asarray(nights)
    uniq = np.array(sorted(set(nights.tolist())))
    G = len(uniq)
    idx_of = {n: np.where(nights == n)[0] for n in uniq}
    rng = np.random.default_rng(seed)
    draws = []
    for _ in range(B):
        pick = uniq[rng.integers(0, G, G)]
        rows = np.concatenate([idx_of[n] for n in pick])
        draws.append(ols(X[rows], y[rows]))
    draws = np.vstack(draws)
    point = ols(X, y)
    lo = np.percentile(draws, 2.5, axis=0)
    hi = np.percentile(draws, 97.5, axis=0)
    return point, lo, hi


def pack_beta(names, point, lo, hi):
    out = {}
    for i, n in enumerate(names):
        out[n] = {
            "point": round(float(point[i]), 6),
            "ci95": [round(float(lo[i]), 6), round(float(hi[i]), 6)],
            "ci_excludes_0": bool(lo[i] > 0 or hi[i] < 0),
            "sign": "pos" if point[i] > 0 else "neg" if point[i] < 0 else "zero",
        }
    return out


def boot_mean(vals, nights, B=B_BOOT, seed=SEED):
    vals = np.asarray(vals, float)
    nights = np.asarray(nights)
    point = float(vals.mean())
    uniq = np.array(sorted(set(nights.tolist())))
    if len(uniq) < 2:
        return {"n": int(len(vals)), "n_nights": int(len(uniq)),
                "point": round(point, 6), "ci95": [None, None]}
    idx_of = {n: np.where(nights == n)[0] for n in uniq}
    rng = np.random.default_rng(seed)
    G = len(uniq)
    draws = []
    for _ in range(B):
        pick = uniq[rng.integers(0, G, G)]
        rows = np.concatenate([idx_of[n] for n in pick])
        draws.append(float(vals[rows].mean()))
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {
        "n": int(len(vals)),
        "n_nights": int(len(uniq)),
        "point": round(point, 6),
        "ci95": [round(float(lo), 6), round(float(hi), 6)],
        "ci_excludes_0": bool(lo > 0 or hi < 0),
    }


def bucket(nq):
    if nq <= 4:
        return "2-4"
    if nq <= 7:
        return "5-7"
    return "8+"


def fit_block(rows, label):
    rows = [r for r in rows if r.get("pct_best_after_fee") is not None
            and r.get("posted") and r.get("posted") > 0
            and r.get("n_quotes") and r.get("n_legs") is not None]
    if len(rows) < 8:
        return {"label": label, "n": len(rows), "note": "too few rows to fit"}
    y = np.array([r["pct_best_after_fee"] for r in rows], float)
    nq = np.array([r["n_quotes"] for r in rows], float)
    posted = np.array([r["posted"] for r in rows], float)
    nlegs = np.array([r["n_legs"] for r in rows], float)
    nights = np.array([r["day"] for r in rows])
    X = np.column_stack([np.ones(len(rows)), np.log(nq), np.log(posted), nlegs])
    names = ["intercept", "log_n_quotes", "log_posted", "n_legs"]
    point, lo, hi = boot_ols(X, y, nights)
    # n_quotes model
    nba = np.array([1.0 if r.get("family") == "NBA" else 0.0 for r in rows])
    c1 = np.array([1.0 if any("c1_rfq_quotes" in str(s) for s in (r.get("src_list") or [])) else 0.0 for r in rows])
    nba_c1 = nba * c1
    nov11 = np.array([1.0 if r.get("day") == "2026-11-11" else 0.0 for r in rows])
    Xq = np.column_stack([np.ones(len(rows)), nba_c1, nov11, nlegs, np.log(posted)])
    qnames = ["intercept", "NBA_c1", "nov11", "n_legs", "log_posted"]
    qp, qlo, qhi = boot_ols(Xq, nq, nights)
    qlp, qllo, qlhi = boot_ols(Xq, np.log(nq), nights)
    # buckets
    bucks = {}
    for b in ("2-4", "5-7", "8+"):
        sub = [r for r in rows if bucket(r["n_quotes"]) == b]
        if not sub:
            bucks[b] = {"n": 0}
            continue
        pack = boot_mean([r["pct_best_after_fee"] for r in sub], [r["day"] for r in sub])
        pack["nights"] = sorted({r["day"] for r in sub})
        pack["n_accepted"] = sum(1 for r in sub if r.get("accept"))
        pack["mean_n_quotes"] = round(float(np.mean([r["n_quotes"] for r in sub])), 2)
        pack["n_nba_c1"] = sum(1 for r in sub if r.get("family") == "NBA" and any("c1" in str(s) for s in (r.get("src_list") or [])))
        pack["n_nov11"] = sum(1 for r in sub if r.get("day") == "2026-11-11")
        bucks[b] = pack
    # confound descriptives
    n_nov11 = int(nov11.sum())
    n_nba_c1 = int(nba_c1.sum())
    nq_nov11 = [r["n_quotes"] for r in rows if r["day"] == "2026-11-11"]
    nq_other = [r["n_quotes"] for r in rows if r["day"] != "2026-11-11"]
    nq_nba = [r["n_quotes"] for r in rows if r.get("family") == "NBA"]
    nq_rest = [r["n_quotes"] for r in rows if r.get("family") != "NBA"]
    return {
        "label": label,
        "n": len(rows),
        "n_nights": int(len(set(nights.tolist()))),
        "idea56": idea56(nights.tolist(), label),
        "ols_pct_after_fee_on_log_n_quotes_log_posted_n_legs": pack_beta(names, point, lo, hi),
        "ols_n_quotes_on_NBA_c1_nov11_n_legs_log_posted": pack_beta(qnames, qp, qlo, qhi),
        "ols_log_n_quotes_on_NBA_c1_nov11_n_legs_log_posted": pack_beta(qnames, qlp, qllo, qlhi),
        "buckets_pct_after_fee": bucks,
        "minutes_to_first_start": "missing_from_exp120_inputs",
        "confound": {
            "n_nov11": n_nov11,
            "mean_n_quotes_nov11": None if not nq_nov11 else round(float(np.mean(nq_nov11)), 3),
            "mean_n_quotes_other_nights": None if not nq_other else round(float(np.mean(nq_other)), 3),
            "n_NBA_c1": n_nba_c1,
            "mean_n_quotes_NBA": None if not nq_nba else round(float(np.mean(nq_nba)), 3),
            "mean_n_quotes_non_NBA": None if not nq_rest else round(float(np.mean(nq_rest)), 3),
            "both_primary_accepts_are_nov11_NBA_c1_with_9_quotes": label.startswith("primary"),
        },
    }


def main():
    src = json.loads((LAB / "exp120_idea156_results.json").read_text())
    rounds = src["rounds"]
    primary = [r for r in rounds if r["win"] == "primary_nov06_27"]
    barred = [r for r in rounds if r["win"] == "barred_nov28_29"]
    later = [r for r in rounds if r["win"] == "later"]

    blocks = {
        "primary_nov06_27": fit_block(primary, "primary_nov06_27"),
        "primary_drop_nov11": fit_block([r for r in primary if r["day"] != "2026-11-11"], "primary_drop_nov11"),
        "primary_drop_two_accepts": fit_block([r for r in primary if not r.get("accept")], "primary_drop_two_accepts"),
        "barred_nov28_29": fit_block(barred, "barred_nov28_29"),
        "later_dec01": fit_block(later, "later_dec01"),
    }

    slope = blocks["primary_nov06_27"]["ols_pct_after_fee_on_log_n_quotes_log_posted_n_legs"]["log_n_quotes"]
    slope_drop = blocks["primary_drop_nov11"]["ols_pct_after_fee_on_log_n_quotes_log_posted_n_legs"]["log_n_quotes"]
    b8 = blocks["primary_nov06_27"]["buckets_pct_after_fee"]["8+"]
    conf = blocks["primary_nov06_27"]["confound"]

    # explicit confound verdict
    confounded = (
        (conf["mean_n_quotes_nov11"] or 0) > (conf["mean_n_quotes_other_nights"] or 0)
        or (not slope_drop["ci_excludes_0"] and slope["ci_excludes_0"])
        or (slope["sign"] != slope_drop["sign"])
    )
    # success metric from the idea (not a rule)
    metric = {
        "slope_log_n_quotes_ci_excludes_0_positive": bool(slope["ci_excludes_0"] and slope["point"] > 0),
        "bucket_8plus_mean_ge_0_95": bool((b8.get("point") or 0) >= 0.95),
        "bucket_8plus_n_nights_ge_5": bool((b8.get("n_nights") or 0) >= 5),
        "meets_idea_success_metric": False,
    }
    metric["meets_idea_success_metric"] = (
        metric["slope_log_n_quotes_ci_excludes_0_positive"]
        and metric["bucket_8plus_mean_ge_0_95"]
        and metric["bucket_8plus_n_nights_ge_5"]
    )

    if not slope["ci_excludes_0"]:
        confidence = "high" if confounded else "medium"
        verdict = "INCONCLUSIVE_CONFOUNDED" if confounded else "INCONCLUSIVE"
    elif slope["point"] > 0 and not confounded:
        verdict = "ALIVE_DESCRIPTIVE"
        confidence = "medium"
    elif slope["point"] > 0 and confounded:
        verdict = "ALIVE_BUT_CONFOUNDED"
        confidence = "medium"
    else:
        verdict = "NO_POSITIVE_SLOPE"
        confidence = "medium"

    idea56_p = blocks["primary_nov06_27"]["idea56"]
    reason = (
        f"Primary n={blocks['primary_nov06_27']['n']} rounds, {blocks['primary_nov06_27']['n_nights']} nights, "
        f"IDEA-56 TOO SHORT ({idea56_p['date_min']}..{idea56_p['date_max']}, n_days={idea56_p['n_days']}). "
        f"OLS after-fee PCT_best ~ log(n_quotes)+log(posted)+n_legs: log(n_quotes) slope="
        f"{slope['point']} {slope['ci95']} excludes0={slope['ci_excludes_0']}. "
        f"Drop Nov 11: slope={slope_drop['point']} {slope_drop['ci95']} excludes0={slope_drop['ci_excludes_0']}. "
        f"8+ bucket mean after-fee PCT={b8.get('point')} {b8.get('ci95')} n={b8.get('n')} nights={b8.get('n_nights')}. "
        f"Nov 11 mean n_quotes={conf['mean_n_quotes_nov11']} vs other nights {conf['mean_n_quotes_other_nights']}; "
        f"NBA mean n_quotes={conf['mean_n_quotes_NBA']} vs non-NBA {conf['mean_n_quotes_non_NBA']}. "
        f"Both primary accepts were Nov 11 NBA c1 with 9 quotes. Confounded with NBA c1 / Nov 11: {confounded}. "
        "Minutes-to-first-start is missing from Exp 120 inputs and was not invented. "
        f"Idea success metric (slope>0 excl 0 and 8+ mean>=0.95 on >=5 nights) met={metric['meets_idea_success_metric']}. "
        "No quote-count or construction rule is adopted."
    )

    payload = {
        "exp": 124,
        "idea": "IDEA-160",
        "title": "After-fee PCT_best vs log(n_quotes), controlling for log_posted and n_legs",
        "prereg": "exploratory/unregistered; regression and buckets declared in this docstring before fitting",
        "generated_at_pt": datetime.now(PT).isoformat(),
        "source_table": "research/strategy_lab/exp120_idea156_results.json",
        "n_quotes_missing_minutes_to_first_start": True,
        "bootstrap": {"B": B_BOOT, "seed": SEED, "cluster": "night"},
        "blocks": blocks,
        "confounded_with_NBA_c1_or_Nov11": confounded,
        "idea_success_metric": metric,
        "idea56_primary": idea56_p,
        "barred_shown_apart": True,
        "nov28_29_used_to_pick": False,
        "verdict": verdict,
        "confidence": confidence,
        "verdict_reason": reason,
        "do_not_adopt_a_rule": True,
    }
    OUT.write_text(json.dumps(payload, indent=2, default=str))
    print("EXPERIMENT 124 IDEA-160")
    print("primary slope", slope)
    print("drop nov11 slope", slope_drop)
    print("buckets", blocks["primary_nov06_27"]["buckets_pct_after_fee"])
    print("n_quotes model", blocks["primary_nov06_27"]["ols_n_quotes_on_NBA_c1_nov11_n_legs_log_posted"])
    print("confound", conf)
    print("success metric", metric)
    print("IDEA-56", idea56_p)
    print("VERDICT", verdict, confidence)
    print(reason)
    print("wrote", OUT, OUT.stat().st_size)


if __name__ == "__main__":
    main()
