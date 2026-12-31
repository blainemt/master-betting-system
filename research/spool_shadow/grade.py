#!/usr/bin/env python3
"""
Walk-forward Grader for Spool-Style LLM Swarm Shadow Forecaster.
Reads research/spool_shadow/forecasts/*.jsonl, fetches read-only Kalshi settlements,
computes Brier, Log Loss, 85-95% hit - ask, fee-adjusted ROI, walk-forward Platt/Isotonic
calibration, Arm B walk-forward logistic stacking, date-clustered 95% CIs, and BH FDR.
"""
import json
import math
import random
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from scipy import stats
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

ROOT = Path("/workspace/master-betting")
OUT_DIR = ROOT / "research" / "spool_shadow"
FORECAST_DIR = OUT_DIR / "forecasts"
REPORT_DIR = OUT_DIR / "reports"
SETTLE_CACHE = OUT_DIR / "settlement_cache.json"
COST_LOG = OUT_DIR / "cost_log.jsonl"


def kalshi_fee(p: float) -> float:
    return math.ceil(round(0.07 * p * (1.0 - p) * 100.0, 10)) / 100.0


def clip_p(p: float) -> float:
    return max(1e-4, min(1.0 - 1e-4, float(p)))


def logit(p: float) -> float:
    p = clip_p(p)
    return math.log(p / (1.0 - p))


def brier(p: float, y: int) -> float:
    return (p - y) ** 2


def logloss(p: float, y: int) -> float:
    p = clip_p(p)
    return -(y * math.log(p) + (1 - y) * math.log(1.0 - p))


def wilson_ci(k: int, n: int, z: float = 1.959964):
    if n == 0:
        return [None, None]
    phat = k / n
    denom = 1.0 + z * z / n
    center = (phat + z * z / (2 * n)) / denom
    half = (z / denom) * math.sqrt(phat * (1 - phat) / n + z * z / (4 * n * n))
    return [round(max(0.0, center - half), 4), round(min(1.0, center + half), 4)]


def cluster_bootstrap_ci(rows: list, value_fn, n_boot: int = 1000, seed: int = 42):
    by_date = defaultdict(list)
    for r in rows:
        by_date[r["slate_date"]].append(r)
    dates = sorted(by_date.keys())
    if len(dates) < 3:
        vals = [value_fn(r) for r in rows]
        if len(vals) < 2:
            return {"ci95": [None, None], "clustered": False, "n_dates": len(dates)}
        m = float(np.mean(vals))
        se = float(np.std(vals, ddof=1) / math.sqrt(len(vals)))
        return {"ci95": [round(m - 1.96 * se, 5), round(m + 1.96 * se, 5)], "clustered": False, "n_dates": len(dates)}
    rng = random.Random(seed)
    boots = []
    for _ in range(n_boot):
        sampled = [rng.choice(dates) for _ in dates]
        vals = [value_fn(r) for d in sampled for r in by_date[d]]
        if vals:
            boots.append(float(np.mean(vals)))
    boots.sort()
    lo = boots[int(0.025 * len(boots))]
    hi = boots[int(0.975 * len(boots))]
    return {"ci95": [round(lo, 5), round(hi, 5)], "clustered": True, "n_dates": len(dates)}


def fetch_settlements(tickers: set) -> dict:
    cache = json.loads(SETTLE_CACHE.read_text()) if SETTLE_CACHE.exists() else {}
    updated = False
    for t in sorted(tickers):
        if t in cache and cache[t].get("result") in ("yes", "no"):
            continue
        url = f"https://api.elections.kalshi.com/trade-api/v2/markets/{t}"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "spool-shadow/1.0"})
            with urllib.request.urlopen(req, timeout=10) as r:
                m = json.loads(r.read().decode()).get("market", {})
            st = m.get("status")
            res = m.get("result")
            if st in ("finalized", "settled") and res in ("yes", "no"):
                cache[t] = {
                    "status": st,
                    "result": res,
                    "y_yes": 1 if res == "yes" else 0,
                    "close_price": float(m.get("last_price_dollars") or 0) or None,
                    "checked_utc": datetime.now(timezone.utc).isoformat(),
                }
                updated = True
        except Exception:
            pass
    if updated:
        SETTLE_CACHE.write_text(json.dumps(cache, indent=2, sort_keys=True))
    return cache


def eval_group(rows: list, p_key: str, label: str) -> dict:
    if not rows:
        return {"label": label, "n": 0}
    b_p = [brier(r[p_key], r["y_yes"]) for r in rows]
    b_mid = [brier(r["mid_yes"], r["y_yes"]) for r in rows]
    ll_p = [logloss(r[p_key], r["y_yes"]) for r in rows]
    ll_mid = [logloss(r["mid_yes"], r["y_yes"]) for r in rows]
    db = [a - b for a, b in zip(b_p, b_mid)]
    pval = float(stats.ttest_1samp(db, 0.0, alternative="less").pvalue) if len(db) >= 5 else None

    band_rows = []
    for r in rows:
        p = r[p_key]
        side = "yes" if p >= 0.5 else "no"
        p_side = p if side == "yes" else 1.0 - p
        ask = r["yes_ask"] if side == "yes" else r["no_ask"]
        hit = r["y_yes"] if side == "yes" else (1 - r["y_yes"])
        if 0.85 <= ask <= 0.95 and p_side >= 0.85:
            fee = kalshi_fee(ask)
            cost = ask + fee
            pnl = (1.0 - cost) if hit == 1 else -cost
            band_rows.append({"slate_date": r["slate_date"], "ask": ask, "hit": hit, "cost": cost, "pnl": pnl, "roi": pnl / cost})

    band_summary = {"n": len(band_rows)}
    if band_rows:
        hits = sum(x["hit"] for x in band_rows)
        hit_rate = hits / len(band_rows)
        mean_ask = float(np.mean([x["ask"] for x in band_rows]))
        tot_cost = sum(x["cost"] for x in band_rows)
        tot_pnl = sum(x["pnl"] for x in band_rows)
        band_summary.update({
            "hits": hits,
            "hit_rate": round(hit_rate, 4),
            "hit_wilson_ci95": wilson_ci(hits, len(band_rows)),
            "mean_ask": round(mean_ask, 4),
            "hit_minus_ask": round(hit_rate - mean_ask, 4),
            "fee_adj_roi": round(tot_pnl / tot_cost, 4),
            "roi_ci": cluster_bootstrap_ci(band_rows, lambda x: x["roi"]),
        })

    return {
        "label": label,
        "n": len(rows),
        "n_dates": len({r["slate_date"] for r in rows}),
        "brier": round(float(np.mean(b_p)), 5),
        "brier_mid": round(float(np.mean(b_mid)), 5),
        "dBrier_vs_mid": round(float(np.mean(db)), 5),
        "dBrier_ci": cluster_bootstrap_ci(rows, lambda r: brier(r[p_key], r["y_yes"]) - brier(r["mid_yes"], r["y_yes"])),
        "logloss": round(float(np.mean(ll_p)), 5),
        "logloss_mid": round(float(np.mean(ll_mid)), 5),
        "p_val_brier_lt_mid": round(pval, 5) if pval is not None else None,
        "band_85_95": band_summary,
    }


def bh_adjust(pvals: dict, q: float = 0.10) -> dict:
    valid = [(k, v) for k, v in pvals.items() if v is not None]
    m = len(pvals)
    valid.sort(key=lambda x: x[1])
    out = {k: {"p": v, "q": None, "pass": False} for k, v in pvals.items()}
    prev_q = 1.0
    for rank in range(len(valid), 0, -1):
        k, p = valid[rank - 1]
        adj = min(prev_q, p * m / rank)
        prev_q = adj
        out[k] = {"p": round(p, 5), "q": round(adj, 5), "pass": adj <= q}
    return out


def add_walkforward_calibration(rows: list):
    dates = sorted({r["slate_date"] for r in rows})
    for r in rows:
        r["cal_platt_p"] = r["swarm_p_yes"]
        r["cal_iso_p"] = r["swarm_p_yes"]
        r["stack_p"] = r.get("model_p_yes")
        r["has_wf_cal"] = False
    if len(dates) < 2:
        return
    for d in dates[1:]:
        train = [r for r in rows if r["slate_date"] < d]
        test = [r for r in rows if r["slate_date"] == d]
        if len(train) < 10 or len({r["y_yes"] for r in train}) < 2:
            continue
        X_tr = np.array([[logit(r["swarm_p_yes"])] for r in train])
        y_tr = np.array([r["y_yes"] for r in train])
        X_te = np.array([[logit(r["swarm_p_yes"])] for r in test])
        lr = LogisticRegression(C=1.0).fit(X_tr, y_tr)
        iso = IsotonicRegression(y_min=0.01, y_max=0.99, out_of_bounds="clip").fit(
            [r["swarm_p_yes"] for r in train], y_tr
        )
        p_platt = lr.predict_proba(X_te)[:, 1]
        p_iso = iso.predict([r["swarm_p_yes"] for r in test])
        for r, pp, pi in zip(test, p_platt, p_iso):
            r["cal_platt_p"] = round(float(pp), 4)
            r["cal_iso_p"] = round(float(pi), 4)
            r["has_wf_cal"] = True

        tr_b = [r for r in train if r["arm"] == "B_modeled" and r.get("model_p_yes") is not None]
        te_b = [r for r in test if r["arm"] == "B_modeled" and r.get("model_p_yes") is not None]
        if len(tr_b) >= 10 and len({r["y_yes"] for r in tr_b}) >= 2 and te_b:
            Xb_tr = np.array([[logit(r["model_p_yes"]), logit(r["swarm_p_yes"])] for r in tr_b])
            yb_tr = np.array([r["y_yes"] for r in tr_b])
            Xb_te = np.array([[logit(r["model_p_yes"]), logit(r["swarm_p_yes"])] for r in te_b])
            lrb = LogisticRegression(C=1.0).fit(Xb_tr, yb_tr)
            pb = lrb.predict_proba(Xb_te)[:, 1]
            for r, p in zip(te_b, pb):
                r["stack_p"] = round(float(p), 4)


def main():
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    forecasts = []
    for p in sorted(FORECAST_DIR.glob("*.jsonl")):
        with p.open() as f:
            for line in f:
                if line.strip():
                    forecasts.append(json.loads(line))

    total_cost, total_tokens, total_calls = 0.0, 0, 0
    if COST_LOG.exists():
        with COST_LOG.open() as f:
            for line in f:
                if not line.strip():
                    continue
                d = json.loads(line)
                total_cost += float(d.get("est_cost_usd", 0.0))
                total_tokens += int(d.get("prompt_tokens", 0)) + int(d.get("completion_tokens", 0))
                total_calls += 1

    valid = [r for r in forecasts if r.get("forecast_utc", "") < r.get("tip_utc", "")]
    violations = len(forecasts) - len(valid)
    settlements = fetch_settlements({r["ticker"] for r in valid})

    settled = []
    for r in valid:
        s = settlements.get(r["ticker"])
        if s and s.get("result") in ("yes", "no"):
            row = dict(r)
            row["y_yes"] = s["y_yes"]
            row["result"] = s["result"]
            settled.append(row)

    add_walkforward_calibration(settled)

    arm_a = [r for r in settled if r["arm"] == "A_unmodeled"]
    arm_a_period = [r for r in arm_a if r["market_family"] == "period"]
    arm_a_prop = [r for r in arm_a if r["market_family"] == "prop"]
    arm_b = [r for r in settled if r["arm"] == "B_modeled" and r.get("model_p_yes") is not None]

    use_cal = any(r["has_wf_cal"] for r in settled)
    p_eval = "cal_platt_p" if use_cal else "swarm_p_yes"

    res = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "total_forecasts": len(forecasts),
        "pretip_violations": violations,
        "settled_n": len(settled),
        "settled_slates": sorted({r["slate_date"] for r in settled}),
        "pending_n": len(valid) - len(settled),
        "pending_slates": sorted({r["slate_date"] for r in valid if r["ticker"] not in settlements}),
        "walkforward_calibrated": use_cal,
        "cost": {"calls": total_calls, "tokens": total_tokens, "est_usd": round(total_cost, 4)},
        "metrics": {
            "arm_a_all": eval_group(arm_a, p_eval, "Arm A Unmodeled (All)"),
            "arm_a_period": eval_group(arm_a_period, p_eval, "Arm A Periods"),
            "arm_a_prop": eval_group(arm_a_prop, p_eval, "Arm A Props"),
            "arm_b_model_only": eval_group(arm_b, "model_p_yes", "Arm B Model Only"),
            "arm_b_swarm_only": eval_group(arm_b, p_eval, "Arm B Swarm Only"),
            "arm_b_stack": eval_group(arm_b, "stack_p", "Arm B Walk-Forward Stack"),
        },
    }

    pvals = {
        "H1_arm_a_brier": res["metrics"]["arm_a_all"].get("p_val_brier_lt_mid"),
        "H3_arm_a_period_brier": res["metrics"]["arm_a_period"].get("p_val_brier_lt_mid"),
        "H4_arm_a_prop_brier": res["metrics"]["arm_a_prop"].get("p_val_brier_lt_mid"),
        "H5_arm_b_stack_brier": res["metrics"]["arm_b_stack"].get("p_val_brier_lt_mid"),
    }
    res["bh_fdr_q05"] = bh_adjust(pvals, q=0.05)

    (REPORT_DIR / "latest_grade.json").write_text(json.dumps(res, indent=2))
    md_lines = [
        f"# Spool Shadow Grade Report ({res['generated_utc']})",
        f"- Forecasts: **{res['total_forecasts']}** (pre-tip violations: {res['pretip_violations']})",
        f"- Settled: **{res['settled_n']}** across slates {res['settled_slates']} | Pending: **{res['pending_n']}** ({res['pending_slates']})",
        f"- Cost so far: **USD {res['cost']['est_usd']:.4f}** ({res['cost']['tokens']:,} tokens across {res['cost']['calls']} calls)",
        f"- Walk-forward calibrated: {res['walkforward_calibrated']}",
        "",
    ]
    for k, m in res["metrics"].items():
        if m["n"] == 0:
            md_lines.append(f"- **{m['label']}**: n=0 (awaiting settlement)")
        else:
            b85 = m["band_85_95"]
            md_lines.append(
                f"- **{m['label']}** (n={m['n']}, dates={m['n_dates']}): "
                f"Brier={m['brier']} vs mid={m['brier_mid']} (d={m['dBrier_vs_mid']}, CI={m['dBrier_ci']['ci95']}); "
                f"85-95% band n={b85['n']}" + (f", hit-ask={b85['hit_minus_ask']}, feeROI={b85['fee_adj_roi']}" if b85["n"] else "")
            )
    (REPORT_DIR / "latest_grade.md").write_text("\n".join(md_lines) + "\n")
    print("\n".join(md_lines))


if __name__ == "__main__":
    main()
