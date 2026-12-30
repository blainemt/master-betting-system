#!/usr/bin/env python3
"""XRES-005: blind independent recomputation gate before a study is promoted to MASTER_FINDINGS.md.

Usage
  python3 blind_recompute.py --preds <csv|json|jsonl|parquet> --claimed <study_metrics.json>
        [--tol 0.005] [--min-n 50] [--train <train_rows file>] [--col p_model=pred_logistic ...]
        [--liquidity taker|maker] [--fee-series standard|maker_fee|combo] [--stake dollar|contract]
        [--claims-path a.b.c] [--map claimed_key=metric ...] [--strict-units] [--json]

Blindness
- Reads ONLY (1) the raw predictions/outcomes table and (2) the numeric claims in the --claimed JSON.
- Refuses markdown/text narratives (.md/.txt) as --claimed, never opens the study report, and never
  looks at any verdict/label text. Only numbers (and the split metadata used for leakage checks) count.

What it recomputes (via frozen_evaluator.py, the XRES-004 canonical definitions)
  n, hit_rate, brier, brier_model, brier_market, brier_skill_vs_market, log_loss, ece_10bin,
  roi_pre_fee / roi_post_fee (flat $1, exact cent-rounded Kalshi fees), one-contract ROI variants,
  avg_clv (if p_close present).

Claim discovery
- Every numeric leaf in the claimed JSON whose key matches a known metric name is a claim.
  Units: key ending in _pct/_percent -> /100; a value for a proportion metric (hit_rate, roi, ece, clv)
  with 1.5 < |v| <= 100 is treated as percent. --map adds explicit claimed_key=metric aliases.
- If nothing is recognized, falls back to a numeric "n" claim only if present, else blocks.

Gates (all must pass)
  1. at least one metric claim recognized and recomputable
  2. every comparable claim within --tol of the recomputed value (absolute)
  3. n >= --min-n (recomputed)
  4. chronological split clean: a 'split' column with train/test labels must be chronological;
     --train rows must all precede the prediction rows; fold metadata (n_train/n_test + season order)
     in the claimed JSON must not overlap. No date column at all -> blocked (cannot verify).

  5. promotion edge (Pass 178, Dec 25 2026): the recomputed brier_skill_vs_market must be > 0. A model
     that does not beat the market price on Brier is not promotable, even when every claim reproduces.
     If brier_skill_vs_market cannot be recomputed (no p_market column) the edge is UNVERIFIED and the
     result stays PROMOTE_OK (reproduction only), with promotion_edge="UNVERIFIED" in the JSON.

  6. label sanity (CLA-004): inverted binary labels block promotion as LABEL_INVERTED / PROMOTE_BLOCKED.

Results
  PROMOTE_OK        reproduction gates 1-4 pass and brier_skill_vs_market > 0 (or not recomputable)
  REPRO_OK_NO_EDGE  reproduction gates 1-4 pass but brier_skill_vs_market <= 0 (numbers reproduce,
                    no edge over the market). Exit code stays 0 so callers that read rc as
                    "claims reproduced" keep working; callers deciding promotion must check result.
  PROMOTE_BLOCKED   a reproduction gate failed

Exit codes: 0 = PROMOTE_OK or REPRO_OK_NO_EDGE, 1 = PROMOTE_BLOCKED, 2 = usage/input error (also PROMOTE_BLOCKED).
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import frozen_evaluator as fe  # noqa: E402

# claimed key (normalized) -> recomputed metric
CLAIM_KEYS = {
    "n": "n", "n_oos": "n", "n_test": "n", "sample_size": "n", "n_samples": "n", "n_legs": "n", "rows": "n",
    "hit_rate": "hit_rate", "hit": "hit_rate", "win_rate": "hit_rate", "accuracy": "hit_rate", "hit_all": "hit_rate",
    "brier": "brier", "brier_score": "brier",
    "brier_model": "brier_model", "model_brier": "brier_model",
    "brier_market": "brier_market", "market_brier": "brier_market",
    "brier_skill": "brier_skill_vs_market", "brier_skill_score": "brier_skill_vs_market",
    "brier_skill_vs_market": "brier_skill_vs_market", "bss": "brier_skill_vs_market",
    "log_loss": "log_loss", "logloss": "log_loss", "model_logloss": "log_loss",
    "ece": "ece_10bin", "ece_10bin": "ece_10bin", "calibration_error": "ece_10bin", "ece_10": "ece_10bin",
    "roi": "roi_post_fee", "net_roi": "roi_post_fee", "roi_post_fee": "roi_post_fee",
    "roi_after_fees": "roi_post_fee", "fee_adjusted_roi": "roi_post_fee", "roi_net": "roi_post_fee",
    "roi_pre_fee": "roi_pre_fee", "gross_roi": "roi_pre_fee",
    "roi_one_contract_post_fee": "roi_one_contract_post_fee",
    "roi_one_contract_pre_fee": "roi_one_contract_pre_fee",
    "avg_clv": "avg_clv", "clv": "avg_clv", "mean_clv": "avg_clv",
    # subset-style keys used by filter studies (the --preds file must be that subset)
    "n_kept": "n", "kept_n": "n", "hit_kept": "hit_rate", "kept_hit_rate": "hit_rate",
    "roi_kept": "roi_post_fee", "roi_kept_pct": "roi_post_fee",
}
PROPORTION_METRICS = {"hit_rate", "roi_post_fee", "roi_pre_fee", "roi_one_contract_post_fee",
                      "roi_one_contract_pre_fee", "ece_10bin", "avg_clv"}


def norm_key(k):
    return re.sub(r"[^a-z0-9]+", "_", str(k).strip().lower()).strip("_")


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def walk_claims(obj, path, extra_map, found):
    if isinstance(obj, dict):
        for k, v in obj.items():
            p = path + "." + str(k) if path else str(k)
            nk = norm_key(k)
            metric = extra_map.get(nk) or extra_map.get(p) or CLAIM_KEYS.get(nk)
            pct_key = nk.endswith("_pct") or nk.endswith("_percent")
            if metric is None and pct_key:
                base = re.sub(r"_(pct|percent)$", "", nk)
                metric = extra_map.get(base) or CLAIM_KEYS.get(base)
            if metric is not None and is_num(v):
                found.append({"path": p, "key": nk, "metric": metric, "claimed_raw": v, "pct_key": pct_key})
            elif metric is not None and isinstance(v, str):
                try:
                    fv = float(v.strip().rstrip("%"))
                    found.append({"path": p, "key": nk, "metric": metric, "claimed_raw": fv,
                                  "pct_key": pct_key or v.strip().endswith("%")})
                except ValueError:
                    pass
            if isinstance(v, (dict, list)):
                walk_claims(v, p, extra_map, found)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            if isinstance(v, (dict, list)):
                walk_claims(v, "%s[%d]" % (path, i), extra_map, found)


def convert_units(claim, strict):
    v = float(claim["claimed_raw"])
    metric = claim["metric"]
    if metric == "n":
        return v, "count"
    if claim["pct_key"]:
        return v / 100.0, "percent_key"
    if metric in PROPORTION_METRICS and 1.5 < abs(v) <= 100.0 and not strict:
        return v / 100.0, "assumed_percent"
    return v, "fraction"


def check_fold_metadata(obj, problems, checked):
    """Look for fold records with n_train/n_test and season labels; flag impossible orderings."""
    if isinstance(obj, dict):
        keys = {norm_key(k): k for k in obj}
        if "train_max_date" in keys and "test_min_date" in keys:
            try:
                import pandas as pd
                a = pd.to_datetime(obj[keys["train_max_date"]], utc=True)
                b = pd.to_datetime(obj[keys["test_min_date"]], utc=True)
                checked.append("train_max_date/test_min_date")
                if not a < b:
                    problems.append("claimed fold metadata: train_max_date %s >= test_min_date %s" % (a, b))
            except Exception:
                pass
        if "n_train" in keys and "n_test" in keys:
            ts = obj.get(keys.get("test_season", ""), None) if "test_season" in keys else None
            trs = obj.get(keys.get("train_seasons", ""), None) if "train_seasons" in keys else None
            if isinstance(ts, str) and trs is not None:
                tr_list = trs if isinstance(trs, list) else [trs]
                checked.append("fold seasons %s vs train %s" % (ts, tr_list))
                for s in tr_list:
                    if isinstance(s, str) and s >= ts and re.match(r"^\d{4}", s) and re.match(r"^\d{4}", ts):
                        problems.append("claimed fold metadata: train season %s is not before test season %s" % (s, ts))
        for v in obj.values():
            if isinstance(v, (dict, list)):
                check_fold_metadata(v, problems, checked)
    elif isinstance(obj, list):
        for v in obj:
            if isinstance(v, (dict, list)):
                check_fold_metadata(v, problems, checked)


def _label_sanity_module():
    import importlib.util
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "label_sanity.py")
    spec = importlib.util.spec_from_file_location("_freebuff_label_sanity", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _check_labels(df, colmap):
    try:
        return _label_sanity_module().check_prediction_labels(df, colmap)
    except Exception as e:
        return {"label_sanity": "FAIL", "label_sanity_code": "LABEL_CHECK_ERROR",
                "promotion": "PROMOTE_BLOCKED",
                "diagnostic": "LABEL_CHECK_ERROR / PROMOTE_BLOCKED: %s: %s" % (type(e).__name__, e)}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Blind recomputation gate (XRES-005).")
    ap.add_argument("--preds", required=True)
    ap.add_argument("--claimed", required=True)
    ap.add_argument("--tol", type=float, default=0.005)
    ap.add_argument("--min-n", type=int, default=50)
    ap.add_argument("--train", help="optional file of training rows (dates) used to fit the model")
    ap.add_argument("--col", action="append", default=[])
    ap.add_argument("--liquidity", default="taker")
    ap.add_argument("--fee-series", default="standard")
    ap.add_argument("--stake", choices=["dollar", "contract"], default="dollar")
    ap.add_argument("--claims-path", help="only read claims under this dotted path in the claimed JSON")
    ap.add_argument("--map", action="append", default=[], help="claimed_key=metric")
    ap.add_argument("--strict-units", action="store_true", help="do not auto-convert values >1.5 to percent")
    ap.add_argument("--bootstrap", type=int, default=1000)
    ap.add_argument("--json", action="store_true", help="print machine-readable JSON only")
    a = ap.parse_args(argv)

    blocks, notes = [], []
    # ---- claimed JSON (numbers only) ----
    if not os.path.exists(a.claimed):
        print("PROMOTE_BLOCKED: claimed file not found: %s" % a.claimed)
        return 2
    if a.claimed.lower().endswith((".md", ".txt", ".markdown")):
        print("PROMOTE_BLOCKED: --claimed must be a JSON metrics file, not a narrative (%s)" % a.claimed)
        return 2
    try:
        with open(a.claimed) as f:
            claimed = json.load(f)
    except Exception as e:
        print("PROMOTE_BLOCKED: --claimed is not valid JSON (%s)" % e)
        return 2
    scope = claimed
    if a.claims_path:
        for part in a.claims_path.split("."):
            if isinstance(scope, list) and part.isdigit():
                scope = scope[int(part)]
            elif isinstance(scope, dict) and part in scope:
                scope = scope[part]
            else:
                print("PROMOTE_BLOCKED: --claims-path %s not found" % a.claims_path)
                return 2
    extra_map = {}
    for m in a.map:
        if "=" in m:
            k, v = m.split("=", 1)
            extra_map[norm_key(k)] = v.strip()

    # ---- recompute from raw rows ----
    try:
        overrides = fe._overrides(a.col)
        df = fe.load_table(a.preds)
        colmap = fe.resolve_columns(df, overrides)
        rows_note = None
        split_pre = None
        if "split" in colmap and "date" in colmap:
            try:
                split_pre = ("ok", fe.check_split_labels(df, colmap["date"], colmap["split"], colmap.get("group")))
            except fe.LookaheadError as e:
                split_pre = ("leak", str(e))
        if "split" in colmap:
            lab = df[colmap["split"]].astype(str).str.lower().str.strip()
            if lab.isin(fe.TRAIN_LABELS).any() and lab.isin(fe.TEST_LABELS).any():
                n_before = len(df)
                df = df[lab.isin(fe.TEST_LABELS)].copy()
                rows_note = "split column present: metrics recomputed on %d test/OOS rows only (%d train rows excluded)" % (len(df), n_before - len(df))
            elif lab.isin(fe.TRAIN_LABELS).all():
                raise fe.InputError("predictions file contains only train-labelled rows; supply the OOS/test rows")
        metrics = fe.evaluate(df, colmap, liquidity=a.liquidity, fee_series=a.fee_series, stake=a.stake, B=a.bootstrap)
    except Exception as e:
        print("PROMOTE_BLOCKED: cannot recompute from %s (%s: %s)" % (a.preds, type(e).__name__, e))
        return 2

    # ---- split checks ----
    split = {"status": "UNVERIFIED", "checks": []}
    problems = []
    if "date" not in colmap:
        problems.append("predictions have no date/time column; chronological split cannot be verified")
    else:
        t = fe.parse_times(df[colmap["date"]])
        if t.isna().any():
            problems.append("%d unparseable dates in predictions" % int(t.isna().sum()))
        else:
            split["checks"].append("dates parseable (%s .. %s)" % (t.min().date(), t.max().date()))
        if split_pre is not None and split_pre[0] == "leak":
            problems.append(split_pre[1])
        elif split_pre is not None:
            info = split_pre[1]
            if info.get("checked"):
                split["checks"].append("split labels chronological: train_max %s < test_min %s" % (info["train_max"], info["test_min"]))
            else:
                notes.append(info.get("reason", "split labels not checked"))
        elif "split" in colmap:
            try:
                info = fe.check_split_labels(df, colmap["date"], colmap["split"], colmap.get("group"))
                if info.get("checked"):
                    split["checks"].append("split labels chronological: train_max %s < test_min %s" % (info["train_max"], info["test_min"]))
                else:
                    notes.append(info.get("reason", "split labels not checked"))
            except fe.LookaheadError as e:
                problems.append(str(e))
        if a.train:
            try:
                tr = fe.load_table(a.train)
                tcm = fe.resolve_columns(tr, overrides)
                if "date" not in tcm:
                    problems.append("--train file has no date column")
                else:
                    info = fe.assert_chronological(fe.parse_times(tr[tcm["date"]]), t,
                                                   tr[tcm["group"]] if "group" in tcm and "group" in colmap else None,
                                                   df[colmap["group"]] if "group" in tcm and "group" in colmap else None)
                    split["checks"].append("train rows precede predictions: train_max %s < test_min %s" % (info["train_max"], info["test_min"]))
            except fe.LookaheadError as e:
                problems.append(str(e))
            except Exception as e:
                problems.append("could not check --train: %s" % e)
    fold_checked = []
    check_fold_metadata(scope, problems, fold_checked)
    if fold_checked:
        split["checks"].append("claimed fold metadata checked (%d records)" % len(fold_checked))
    if problems:
        split["status"] = "LEAK_OR_UNVERIFIED"
        blocks.extend(problems)
    elif split["checks"]:
        split["status"] = "CLEAN"

    # ---- compare claims ----
    found = []
    walk_claims(scope, "", extra_map, found)
    comparisons = []
    for c in found:
        val, units = convert_units(c, a.strict_units)
        metric = c["metric"]
        rec = metrics.get(metric)
        comp = {"claim_path": c["path"], "metric": metric, "claimed_raw": c["claimed_raw"],
                "claimed": val, "units": units, "recomputed": rec}
        if rec is None:
            comp["status"] = "NOT_RECOMPUTABLE"
            comp["reason"] = "metric not computable from the supplied columns"
        else:
            diff = float(rec) - float(val)
            comp["diff"] = diff
            if metric == "n":
                comp["status"] = "MATCH" if int(round(val)) == int(rec) else "MISMATCH"
            else:
                comp["status"] = "MATCH" if abs(diff) <= a.tol else "MISMATCH"
        comparisons.append(comp)

    if rows_note:
        notes.append(rows_note)
    comparable = [c for c in comparisons if c["status"] in ("MATCH", "MISMATCH")]
    metric_claims = [c for c in comparable if c["metric"] != "n"]
    if not comparable:
        blocks.append("no recognized numeric metric claims found in --claimed (use --map claimed_key=metric or --claims-path)")
    elif not metric_claims:
        notes.append("only a sample-size claim was comparable")
    for c in comparable:
        if c["status"] == "MISMATCH":
            blocks.append("mismatch %s (%s): claimed %.6f vs recomputed %.6f, diff %+.6f (tol %.4f)"
                          % (c["claim_path"], c["metric"], c["claimed"], c["recomputed"], c["diff"], a.tol))
    n = metrics.get("n") or 0
    if n < a.min_n:
        blocks.append("sample size n=%d < %d" % (n, a.min_n))

    label_check = _check_labels(df, colmap)
    if label_check["label_sanity"] == "FAIL":
        blocks.append(label_check["diagnostic"])
    ok = not blocks
    # Pass 178: PROMOTE_OK must not be emitted when the model does not beat the market on Brier.
    skill = metrics.get("brier_skill_vs_market")
    edge_notes = []
    if not ok:
        label, promotion_edge = "PROMOTE_BLOCKED", "NOT_EVALUATED"
    elif skill is None:
        label, promotion_edge = "PROMOTE_OK", "UNVERIFIED"
        edge_notes.append("brier_skill_vs_market not recomputable (no market price column); promotion edge unverified")
    elif float(skill) <= 0.0:
        label, promotion_edge = "REPRO_OK_NO_EDGE", "FAIL"
        edge_notes.append("brier_skill_vs_market %.8f <= 0: claims reproduce but the model does not beat the "
                          "market price on Brier; not promotable" % float(skill))
    else:
        label, promotion_edge = "PROMOTE_OK", "PASS"
    result = {"result": label, "preds": a.preds,
              "label_sanity": label_check["label_sanity"],
              "label_sanity_code": label_check.get("label_sanity_code"),
              "label_check": label_check,
              "reproduction_ok": ok, "promotion_edge": promotion_edge,
              "brier_skill_vs_market": skill,
              "preds_sha256": fe.sha256_file(a.preds) if os.path.exists(a.preds) else None,
              "claimed": a.claimed, "tol": a.tol, "n_recomputed": n, "split": split,
              "comparisons": comparisons, "blocks": blocks, "notes": notes,
              "edge_notes": edge_notes,
              "recomputed": {k: v for k, v in metrics.items() if k != "calibration_bins"},
              "harness_version": fe.HARNESS_VERSION}
    result = fe._jsonable(result)
    if a.json:
        print(json.dumps(result, indent=2, allow_nan=False))
    else:
        print("%s  preds=%s  claimed=%s" % (result["result"], a.preds, a.claimed))
        print("  n=%s  split=%s (%s)" % (n, split["status"], "; ".join(split["checks"]) or "no split evidence"))
        for c in comparisons:
            if c["status"] == "NOT_RECOMPUTABLE":
                print("  --   %-40s %-24s claimed=%s  not recomputable (%s)" % (c["claim_path"], c["metric"], c["claimed_raw"], c["reason"]))
            else:
                print("  %-4s %-40s %-24s claimed=%.6f recomputed=%.6f diff=%+.6f%s"
                      % ("OK" if c["status"] == "MATCH" else "DIFF", c["claim_path"], c["metric"], c["claimed"],
                         c["recomputed"], c["diff"], "  [%s]" % c["units"] if c["units"] not in ("fraction", "count") else ""))
        for b in blocks:
            print("  BLOCK: " + b)
        for x in notes:
            print("  NOTE: " + x)
        for x in edge_notes:
            print("  EDGE: " + x)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

