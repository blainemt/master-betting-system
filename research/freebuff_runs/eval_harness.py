#!/usr/bin/env python3
# FROZEN EVALUATION ENTRYPOINT — RESEARCH WORKERS MAY NOT EDIT THIS FILE.
"""XRES-004: sealed evaluation harness entrypoint (frozen).

This file is a frozen facade over `frozen_evaluator.py` (the canonical core). It does not edit or
replace the core; it adds:
  - a declarative split spec (JSON) that owns split selection and strict chronological checks;
  - a single output JSON with harness version, predictions sha256, split check and canonical metrics
    (OOS Brier, log loss, calibration bins, fee-adjusted ROI at price/ask, clustered bootstrap CI, n);
  - optional append-only logging through `experiment_ledger.py` / `experiment_log.jsonl`.

Read-only with respect to data and SQLite. Never writes prediction files. Only writes the requested
metrics JSON (--out) and, when enabled, appends one ledger row.

Split spec (JSON file or inline JSON object)
  required: "mode" in {"all", "split_column", "walk_forward", "date_range"}
  common  : "date_col" (default = resolved date column), "group_col" (default = resolved gid/group)
  mode "all"           : evaluate every row. Use for already-saved OOS test-row files. If a split
                         column with train/test labels exists it is checked; no leakage is ignored.
  mode "split_column"  : "split_col" (default split). Checks train strictly precedes test and no
                         shared game/group id; evaluates TEST/OOS rows only.
  mode "walk_forward"  : "n_folds" (default 3), "min_train_frac" (default 0.4). Builds expanding
                         chronological folds on distinct dates, verifies every fold (time + group),
                         evaluates held-out fold rows (pooled OOS) and reports per-fold metrics.
  mode "date_range"    : "test_start" / "test_end" (inclusive), "train_before" (default true).
                         Evaluates rows in range; if prior rows exist, verifies they are strictly
                         earlier (and no shared group id) before scoring.

Usage
  python3 eval_harness.py version
  python3 eval_harness.py validate-split --preds FILE --split-spec SPEC [--col canonical=actual ...]
  python3 eval_harness.py eval --preds FILE --split-spec SPEC [--study-id ID --variant-id V]
        [--family F --status keep|discard|crash] [--parent-variant P] [--description TEXT]
        [--col p_model=col ...] [--liquidity taker|maker] [--fee-series standard|maker_fee|combo]
        [--stake dollar|contract] [--bootstrap N] [--out metrics.json] [--log PATH] [--no-log]

Exit codes: 0 ok, 2 input/usage error, 3 lookahead/group leakage (nothing scored).
"""
# FROZEN EVALUATION ENTRYPOINT — RESEARCH WORKERS MAY NOT EDIT THIS FILE.
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import frozen_evaluator as fe  # noqa: E402

HARNESS_VERSION = "eval_harness/1.0.0"
CORE_HARNESS_VERSION = fe.HARNESS_VERSION
VALID_MODES = ("all", "split_column", "walk_forward", "date_range")
SPEC_VERSION = "split_spec/1.0"


def _sha256_file(path):
    return fe.sha256_file(path) if path and os.path.exists(path) else None


def core_sha256():
    return _sha256_file(os.path.join(HERE, "frozen_evaluator.py"))


def load_split_spec(spec):
    """Accept a path to a JSON file or an inline JSON object string/dict."""
    if isinstance(spec, dict):
        obj = spec
    elif isinstance(spec, str) and spec.strip().startswith("{"):
        obj = json.loads(spec)
    else:
        if not spec or not os.path.exists(spec):
            raise fe.InputError("split spec not found: %s" % spec)
        with open(spec) as f:
            obj = json.load(f)
    if not isinstance(obj, dict):
        raise fe.InputError("split spec must be a JSON object")
    mode = str(obj.get("mode", "")).strip().lower()
    if mode not in VALID_MODES:
        raise fe.InputError("split spec mode must be one of %s (got %r)" % (", ".join(VALID_MODES), mode))
    obj = dict(obj)
    obj["mode"] = mode
    return obj


def _clean_spec(spec):
    return {k: spec[k] for k in sorted(spec)}


def _split_column_flow(df, colmap, spec, date_col, group_col):
    split_col = spec.get("split_col") or colmap.get("split")
    if not split_col or split_col not in df.columns:
        raise fe.InputError("split_column mode needs a split column in the predictions file (spec split_col=%r)" % split_col)
    if not date_col or date_col not in df.columns:
        raise fe.InputError("split_column mode needs a date column (spec date_col=%r)" % date_col)
    lab = df[split_col].astype(str).str.lower().str.strip()
    info = fe.check_split_labels(df, date_col, split_col, group_col)
    if not info.get("checked"):
        raise fe.InputError(info.get("reason", "split labels not recognizable"))
    mask = lab.isin(fe.TEST_LABELS)
    if not mask.any():
        raise fe.InputError("split column %r has no test/OOS rows" % split_col)
    check = {
        "mode": "split_column", "status": "CLEAN", "split_col": split_col,
        "checks": [
            "train max %s < test min %s" % (info["train_max"], info["test_min"]),
            "split rows: train=%d test/oos=%d" % (info["n_train"], info["n_test"]),
        ],
        "split_info": info,
    }
    return df[mask].copy(), check


def _walk_forward_flow(df, colmap, spec, date_col, group_col):
    if not date_col or date_col not in df.columns:
        raise fe.InputError("walk_forward mode needs a date column (spec date_col=%r)" % date_col)
    n_folds = int(spec.get("n_folds", 3))
    min_frac = float(spec.get("min_train_frac", 0.4))
    folds = fe.walk_forward_splits(df, date_col, n_folds, min_frac)
    if not folds:
        raise fe.InputError("walk_forward produced no folds")
    t = fe.parse_times(df[date_col])
    fold_infos = []
    index_parts = []
    for i, (tr_idx, te_idx) in enumerate(folds):
        # walk_forward_splits already checks time; re-check with group ids when present.
        fe.assert_chronological(
            t.iloc[tr_idx], t.iloc[te_idx],
            df[group_col].iloc[tr_idx] if group_col and group_col in df.columns else None,
            df[group_col].iloc[te_idx] if group_col and group_col in df.columns else None,
        )
        index_parts.append(te_idx)
        fold_infos.append({
            "fold": i + 1, "n_train": int(len(tr_idx)), "n_test": int(len(te_idx)),
            "train_max": str(t.iloc[tr_idx].max()), "test_min": str(t.iloc[te_idx].min()),
            "test_max": str(t.iloc[te_idx].max()),
        })
    test_idx = index_parts[0]
    for part in index_parts[1:]:
        import numpy as np
        test_idx = np.concatenate([test_idx, part])
    check = {
        "mode": "walk_forward", "status": "CLEAN", "n_folds": len(folds),
        "checks": ["%d chronological folds verified; no shared game/group ids" % len(folds)],
        "folds": fold_infos,
    }
    return df.iloc[test_idx].copy(), check, [df.iloc[te].copy() for _, te in folds]


def _date_range_flow(df, colmap, spec, date_col, group_col):
    if not date_col or date_col not in df.columns:
        raise fe.InputError("date_range mode needs a date column (spec date_col=%r)" % date_col)
    if not spec.get("test_start") and not spec.get("test_end"):
        raise fe.InputError("date_range mode needs test_start and/or test_end")
    import pandas as pd
    t = fe.parse_times(df[date_col])
    if t.isna().any():
        raise fe.InputError("%d unparseable dates in %r" % (int(t.isna().sum()), date_col))
    lo = pd.to_datetime(spec["test_start"], utc=True) if spec.get("test_start") else None
    hi = pd.to_datetime(spec["test_end"], utc=True) if spec.get("test_end") else None
    mask = pd.Series(True, index=df.index)
    if lo is not None:
        mask &= t >= lo
    if hi is not None:
        mask &= t <= hi
    if not mask.any():
        raise fe.InputError("date_range selected 0 rows")
    test_df = df[mask].copy()
    checks = ["selected %d rows in date range %s..%s" % (int(mask.sum()), spec.get("test_start"), spec.get("test_end"))]
    status = "UNVERIFIED_NO_PRIOR_TRAIN"
    if spec.get("train_before", True) and lo is not None:
        train_mask = t < lo
        if train_mask.any():
            info = fe.assert_chronological(
                t[train_mask], t[mask],
                df[group_col][train_mask] if group_col and group_col in df.columns else None,
                df[group_col][mask] if group_col and group_col in df.columns else None,
            )
            checks.append("prior train max %s < test min %s (n_train=%d)" % (info["train_max"], info["test_min"], info["n_train"]))
            status = "CLEAN"
        else:
            checks.append("no prior train rows in file; test range checked only")
            status = "CLEAN_ROW_FILE_ONLY"
    elif lo is not None:
        status = "CLEAN_ROW_FILE_ONLY"
    check = {"mode": "date_range", "status": status, "checks": checks}
    return test_df, check, None


def _all_rows_flow(df, colmap, spec, date_col, group_col):
    checks = []
    status = "UNVERIFIED_NO_SPLIT"
    if date_col and date_col in df.columns:
        t = fe.parse_times(df[date_col])
        if t.notna().any():
            checks.append("dates %s..%s (%d unparseable)" % (t.min(), t.max(), int(t.isna().sum())))
    split_col = spec.get("split_col") or colmap.get("split")
    if split_col and split_col in df.columns and date_col and date_col in df.columns:
        info = fe.check_split_labels(df, date_col, split_col, group_col)
        if info.get("checked"):
            checks.append("split labels chronological: train max %s < test min %s" % (info["train_max"], info["test_min"]))
            status = "CLEAN_TEST_LABELS_VERIFIED"
        else:
            checks.append(info.get("reason", "split labels not checked"))
    return df.copy(), {"mode": "all", "status": status, "checks": checks}, None


def evaluate_with_spec(preds_path, split_spec, overrides=None, liquidity="taker", fee_series="standard",
                       stake="dollar", B=2000, cluster_col=None):
    """Score a predictions file under a frozen split spec. Read-only except returning metrics."""
    spec = load_split_spec(split_spec)
    if not preds_path or not os.path.exists(preds_path):
        raise fe.InputError("predictions file not found: %s" % preds_path)
    df = fe.load_table(preds_path)
    colmap = fe.resolve_columns(df, overrides or {})
    date_col = spec.get("date_col") or colmap.get("date")
    group_col = spec.get("group_col") or colmap.get("group")
    mode = spec["mode"]

    per_fold = None
    if mode == "all":
        eval_df, check, per_fold = _all_rows_flow(df, colmap, spec, date_col, group_col)
    elif mode == "split_column":
        eval_df, check = _split_column_flow(df, colmap, spec, date_col, group_col)
    elif mode == "walk_forward":
        eval_df, check, fold_dfs = _walk_forward_flow(df, colmap, spec, date_col, group_col)
        per_fold = []
        for i, fdf in enumerate(fold_dfs):
            fm = fe.evaluate(fdf, colmap, liquidity=liquidity, fee_series=fee_series, stake=stake,
                             B=min(B, 1000), cluster_col=cluster_col)
            per_fold.append({
                "fold": i + 1, "n": fm.get("n"), "brier": fm.get("brier"),
                "log_loss": fm.get("log_loss"), "roi_pre_fee": fm.get("roi_pre_fee"),
                "roi_post_fee": fm.get("roi_post_fee"),
                "roi_post_fee_boot95_cluster": fm.get("roi_post_fee_boot95_cluster"),
            })
        check["per_fold_metrics"] = per_fold
    else:
        eval_df, check, per_fold = _date_range_flow(df, colmap, spec, date_col, group_col)

    metrics = fe.evaluate(eval_df, colmap, liquidity=liquidity, fee_series=fee_series,
                          stake=stake, B=B, cluster_col=cluster_col)
    result = dict(metrics)
    result.update({
        "harness_version": HARNESS_VERSION,
        "split_spec_version": SPEC_VERSION,
        "core_harness_version": CORE_HARNESS_VERSION,
        "frozen_evaluator_sha256": core_sha256(),
        "preds_file": os.path.basename(str(preds_path)),
        "preds_sha256": _sha256_file(preds_path),
        "split_spec": _clean_spec(spec),
        "split_check": check,
        "evaluated_rows": int(len(eval_df)),
    })
    return fe._jsonable(result)


def _append_to_ledger(preds_path, result, args):
    """Append one row through experiment_ledger (which calls frozen_evaluator.append_log)."""
    import experiment_ledger as le
    row = le.append_evaluation(
        study_id=args.study_id, variant_id=args.variant_id, family=args.family,
        status=args.status, parent_variant=args.parent_variant, description=args.description,
        preds_path=preds_path, preds_sha256=result.get("preds_sha256"), metrics=result,
        harness_version=HARNESS_VERSION, log_path=args.log, git_commit=args.git_commit,
    )
    return row


def _without_heavy(d):
    out = dict(d)
    out.pop("calibration_bins", None)
    return out


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    ap = argparse.ArgumentParser(description="Frozen XRES-004 evaluation harness entrypoint (wraps frozen_evaluator.py).")
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("version")
    v = sub.add_parser("validate-split")
    v.add_argument("--preds", required=True)
    v.add_argument("--split-spec", required=True)
    v.add_argument("--col", action="append", default=[])
    e = sub.add_parser("eval")
    e.add_argument("--preds", required=True)
    e.add_argument("--split-spec", required=True)
    e.add_argument("--study-id")
    e.add_argument("--variant-id")
    e.add_argument("--family")
    e.add_argument("--status", choices=["keep", "discard", "crash"], default="discard")
    e.add_argument("--parent-variant")
    e.add_argument("--description")
    e.add_argument("--col", action="append", default=[])
    e.add_argument("--liquidity", default="taker")
    e.add_argument("--fee-series", default="standard")
    e.add_argument("--stake", choices=["dollar", "contract"], default="dollar")
    e.add_argument("--bootstrap", type=int, default=2000)
    e.add_argument("--out")
    e.add_argument("--log")
    e.add_argument("--no-log", action="store_true")
    e.add_argument("--git-commit")
    a = ap.parse_args(argv)

    if a.cmd == "version" or a.cmd is None:
        print(json.dumps({
            "harness_version": HARNESS_VERSION, "split_spec_version": SPEC_VERSION,
            "core_harness_version": CORE_HARNESS_VERSION,
            "frozen_evaluator_sha256": core_sha256(),
        }, indent=2))
        return 0
    try:
        overrides = fe._overrides(a.col)
        if a.cmd == "validate-split":
            spec = load_split_spec(a.split_spec)
            df = fe.load_table(a.preds)
            cm = fe.resolve_columns(df, overrides)
            dc = spec.get("date_col") or cm.get("date")
            gc = spec.get("group_col") or cm.get("group")
            # Run the split flow only; raises on leakage.
            if spec["mode"] == "all":
                _, check, _ = _all_rows_flow(df, cm, spec, dc, gc)
            elif spec["mode"] == "split_column":
                _, check = _split_column_flow(df, cm, spec, dc, gc)
            elif spec["mode"] == "walk_forward":
                _, check, _ = _walk_forward_flow(df, cm, spec, dc, gc)
            else:
                _, check, _ = _date_range_flow(df, cm, spec, dc, gc)
            print(json.dumps({"split_check": check, "harness_version": HARNESS_VERSION}, indent=2))
            return 0
        if a.cmd == "eval":
            result = evaluate_with_spec(a.preds, a.split_spec, overrides=overrides, liquidity=a.liquidity,
                                        fee_series=a.fee_series, stake=a.stake, B=a.bootstrap)
            log_row = None
            if not a.no_log and a.study_id and a.variant_id:
                log_row = _append_to_ledger(a.preds, result, a)
            payload = {"result": result}
            if log_row is not None:
                payload["log_row"] = log_row
            if a.out:
                with open(a.out, "w") as f:
                    json.dump(payload, f, indent=2, allow_nan=False)
            print(json.dumps(payload, indent=2, allow_nan=False))
            return 0
    except fe.LookaheadError as ex:
        print(json.dumps({"status": "LEAKAGE", "error": str(ex), "harness_version": HARNESS_VERSION}))
        return 3
    except Exception as ex:
        print(json.dumps({"status": "ERROR", "error": "%s: %s" % (type(ex).__name__, ex),
                          "harness_version": HARNESS_VERSION}))
        return 2
    return 1


if __name__ == "__main__":
    sys.exit(main())
