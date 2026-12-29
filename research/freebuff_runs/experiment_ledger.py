#!/usr/bin/env python3
# FROZEN LEDGER HELPER — append-only; never rewrites, reorders, or deletes lines.
"""XRES-004: append-only experiment ledger helper.

Canonical ledger: research/freebuff_runs/experiment_log.jsonl (one compact JSON object per line).
Writes go only through `frozen_evaluator.append_log` (fcntl.flock + O_APPEND + fsync). This module
never truncates or rewrites existing lines.

Normalized row fields
  ts_pt, study_id, variant_id, parent_variant, family, git_commit, harness_version,
  preds_sha256, oos_metric, brier, log_loss, roi_pre_fee, roi_post_fee, p_value, n,
  status (keep|discard|crash), description, preds_path, note

`oos_metric` is a compact dict of the canonical post-fee OOS metrics; the flat fields are kept for
compatibility with frozen_evaluator.multiplicity().

Usage
  python3 experiment_ledger.py count [--log PATH] [--study-id ID] [--family F] [--json]
  python3 experiment_ledger.py append --study-id ID --variant-id V --status keep|discard|crash
        [--preds FILE] [--split-spec SPEC] [--col canonical=actual ...] [--parent-variant P]
        [--description TEXT] [--family F] [--liquidity taker|maker] [--fee-series standard|maker_fee|combo]
        [--stake dollar|contract] [--bootstrap N] [--log PATH] [--git-commit SHA] [--no-log]
  python3 experiment_ledger.py show [--log PATH] [--limit N]
"""
# FROZEN LEDGER HELPER — append-only.
import argparse
import collections
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import frozen_evaluator as fe  # noqa: E402

LEDGER_PATH = os.path.join(HERE, "experiment_log.jsonl")
VALID_STATUS = ("keep", "discard", "crash")


def current_git_commit():
    try:
        out = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=HERE, stderr=subprocess.DEVNULL)
        return out.decode().strip()
    except Exception:
        return None


def _int_or_none(v):
    try:
        return int(v) if v is not None else None
    except Exception:
        return None


def normalize_row(row):
    """Return a copy with the required XRES-004 ledger fields when available."""
    out = dict(row)
    m = out.get("oos_metric")
    if not isinstance(m, dict):
        m = {}
        for k in ("brier", "log_loss", "roi_pre_fee", "roi_post_fee", "p_value"):
            if out.get(k) is not None:
                m[k] = out.get(k)
        out["oos_metric"] = m
    out.setdefault("parent_variant", None)
    out.setdefault("git_commit", None)
    out.setdefault("description", out.get("note"))
    out.setdefault("family", fe._family_of(out.get("study_id")))
    for k in ("ts_pt", "study_id", "variant_id", "harness_version", "preds_sha256", "n", "status"):
        out.setdefault(k, None)
    return out


def read_ledger(log_path=None):
    return [normalize_row(r) for r in fe.read_log(log_path or LEDGER_PATH)]


def _latest_counts(rows, key):
    grouped = collections.defaultdict(dict)
    for i, r in enumerate(rows):
        if "_corrupt" in r:
            continue
        k = r.get(key)
        if k is None:
            k = "_missing_%s" % key
        grouped[k][r.get("variant_id") or "_row%d" % i] = r
    out = {}
    for k, variants in grouped.items():
        st = collections.Counter(v.get("status") for v in variants.values())
        out[str(k)] = {
            "variants_tried": len(variants),
            "status_counts": {s: int(st.get(s, 0)) for s in VALID_STATUS},
            "rows_in_scope": sum(1 for r in rows if r.get(key) == k),
        }
    return out


def summarize(log_path=None):
    """Count variants tried per study and per family for BH/Holm (includes discards and crashes)."""
    rows = read_ledger(log_path)
    good = [r for r in rows if "_corrupt" not in r]
    per_study = _latest_counts(good, "study_id")
    per_family = _latest_counts(good, "family")
    status_all = collections.Counter(r.get("status") for r in good)
    ledger_abs = os.path.abspath(log_path or LEDGER_PATH)
    ledger_ref = os.path.relpath(ledger_abs, HERE)
    return {
        "ledger": ledger_ref,
        "raw_rows": len(rows),
        "corrupt_rows": len(rows) - len(good),
        "distinct_studies": len(per_study),
        "distinct_families": len(per_family),
        "status_counts_raw_rows": {s: int(status_all.get(s, 0)) for s in VALID_STATUS},
        "variants_per_study": dict(sorted(per_study.items(), key=lambda kv: (-kv[1]["variants_tried"], kv[0]))),
        "variants_per_family": dict(sorted(per_family.items(), key=lambda kv: (-kv[1]["variants_tried"], kv[0]))),
    }


def append_row(row, log_path=None):
    """Append one row through frozen_evaluator.append_log (O_APPEND + flock). Never rewrites."""
    log_path = log_path or LEDGER_PATH
    norm = normalize_row(row)
    norm = fe._jsonable(norm)
    fe.append_log(norm, log_path)
    return norm


def append_evaluation(study_id, variant_id, status=None, family=None, parent_variant=None,
                      description=None, preds_path=None, preds_sha256=None, metrics=None,
                      harness_version=None, log_path=None, git_commit=None, write_log=True,
                      w_tokens_generated=None):
    """Build and append a canonical ledger row from metrics.

    `w_tokens_generated` is the per-variant generated (completion) token count W, excluding
    cached/prompt reads. It is stored on the row and in oos_metric; `w_cumulative` is the
    running per-study sum of w_tokens_generated over prior rows plus this one. Both are optional
    (None when the worker has not instrumented token usage).
    """
    status = status or "discard"
    if status not in VALID_STATUS:
        raise fe.InputError("status must be one of %s" % ", ".join(VALID_STATUS))
    metrics = metrics or {}
    pv = metrics.get("p_value_roi_post_fee_le0", metrics.get("p_value"))
    try:
        w_gen = None if w_tokens_generated is None else int(w_tokens_generated)
    except Exception:
        w_gen = None
    w_cum = w_gen
    if w_gen is not None:
        try:
            prior = [r for r in read_ledger(log_path) if r.get("study_id") == study_id and r.get("w_tokens_generated") is not None]
            w_cum = (sum(int(r["w_tokens_generated"]) for r in prior) if prior else 0) + w_gen
        except Exception:
            w_cum = w_gen
    row = {
        "ts_pt": fe.now_pt(),
        "study_id": study_id,
        "variant_id": variant_id,
        "parent_variant": parent_variant,
        "family": family or fe._family_of(study_id),
        "status": status,
        "n": metrics.get("n"),
        "brier": metrics.get("brier"),
        "log_loss": metrics.get("log_loss"),
        "roi_pre_fee": metrics.get("roi_pre_fee"),
        "roi_post_fee": metrics.get("roi_post_fee"),
        "p_value": pv,
        "oos_metric": {
            "brier": metrics.get("brier"),
            "log_loss": metrics.get("log_loss"),
            "roi_pre_fee": metrics.get("roi_pre_fee"),
            "roi_post_fee": metrics.get("roi_post_fee"),
            "p_value": pv,
            "w_tokens_generated": w_gen,
            "w_cumulative": w_cum,
        },
        "preds_sha256": preds_sha256 or metrics.get("preds_sha256"),
        "preds_path": os.path.basename(str(preds_path)) if preds_path else metrics.get("preds_file"),
        "harness_version": harness_version or metrics.get("harness_version") or fe.HARNESS_VERSION,
        "git_commit": git_commit if git_commit is not None else current_git_commit(),
        "description": description,
        "w_tokens_generated": w_gen,
        "w_cumulative": w_cum,
    }
    if row["preds_sha256"] is None and preds_path and os.path.exists(preds_path):
        row["preds_sha256"] = fe.sha256_file(preds_path)
    if write_log:
        return append_row(row, log_path)
    return normalize_row(row)


def _filter_summary(summary, study_id=None, family=None):
    if study_id:
        return {"study_id": study_id, **summary["variants_per_study"].get(study_id, {
            "variants_tried": 0, "status_counts": {s: 0 for s in VALID_STATUS}, "rows_in_scope": 0})}
    if family:
        return {"family": family, **summary["variants_per_family"].get(family, {
            "variants_tried": 0, "status_counts": {s: 0 for s in VALID_STATUS}, "rows_in_scope": 0})}
    return summary


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    ap = argparse.ArgumentParser(description="XRES-004 append-only experiment ledger helper.")
    sub = ap.add_subparsers(dest="cmd")
    c = sub.add_parser("count")
    c.add_argument("--log")
    c.add_argument("--study-id")
    c.add_argument("--family")
    c.add_argument("--json", action="store_true")
    s = sub.add_parser("show")
    s.add_argument("--log")
    s.add_argument("--limit", type=int, default=20)
    a2 = sub.add_parser("append")
    a2.add_argument("--study-id", required=True)
    a2.add_argument("--variant-id", required=True)
    a2.add_argument("--status", choices=list(VALID_STATUS), required=True)
    a2.add_argument("--family")
    a2.add_argument("--parent-variant")
    a2.add_argument("--description")
    a2.add_argument("--preds")
    a2.add_argument("--split-spec")
    a2.add_argument("--col", action="append", default=[])
    a2.add_argument("--liquidity", default="taker")
    a2.add_argument("--fee-series", default="standard")
    a2.add_argument("--stake", choices=["dollar", "contract"], default="dollar")
    a2.add_argument("--bootstrap", type=int, default=2000)
    a2.add_argument("--log")
    a2.add_argument("--git-commit")
    a2.add_argument("--no-log", action="store_true")
    a = ap.parse_args(argv)

    if a.cmd == "count":
        summary = summarize(a.log)
        if a.study_id or a.family:
            out = {"ledger": summary["ledger"], **_filter_summary(summary, a.study_id, a.family)}
        else:
            out = summary
        print(json.dumps(out, indent=2, allow_nan=False))
        return 0
    if a.cmd == "show":
        rows = read_ledger(a.log)
        for r in rows[-max(1, a.limit):]:
            print(json.dumps(r, allow_nan=False))
        return 0
    if a.cmd == "append":
        try:
            overrides = fe._overrides(a.col)
            metrics = {}
            preds_sha = None
            harness_version = None
            if a.preds:
                if a.split_spec:
                    import eval_harness as eh
                    result = eh.evaluate_with_spec(a.preds, a.split_spec, overrides=overrides,
                                                   liquidity=a.liquidity, fee_series=a.fee_series,
                                                   stake=a.stake, B=a.bootstrap)
                    metrics = result
                    preds_sha = result.get("preds_sha256")
                    harness_version = result.get("harness_version")
                else:
                    df = fe.load_table(a.preds)
                    cm = fe.resolve_columns(df, overrides)
                    metrics = fe.evaluate(df, cm, liquidity=a.liquidity, fee_series=a.fee_series,
                                          stake=a.stake, B=a.bootstrap)
                    if os.path.exists(a.preds):
                        preds_sha = fe.sha256_file(a.preds)
                    harness_version = fe.HARNESS_VERSION
            row = append_evaluation(
                study_id=a.study_id, variant_id=a.variant_id, family=a.family, status=a.status,
                parent_variant=a.parent_variant, description=a.description, preds_path=a.preds,
                preds_sha256=preds_sha, metrics=metrics, harness_version=harness_version,
                log_path=a.log, git_commit=a.git_commit, write_log=not a.no_log,
            )
            print(json.dumps({"row": row, "logged": not a.no_log,
                              "ledger": os.path.relpath(os.path.abspath(a.log or LEDGER_PATH), HERE)}, indent=2, allow_nan=False))
            return 0
        except Exception as ex:
            print(json.dumps({"status": "ERROR", "error": "%s: %s" % (type(ex).__name__, ex)}))
            return 2
    ap.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
