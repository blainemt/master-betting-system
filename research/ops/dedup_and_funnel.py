#!/usr/bin/env python3
"""Deterministic hypothesis-hash deduplicator + two-stage funnel helper.

Purpose
-------
1. Hash any hypothesis/combo specification deterministically (SHA-256 over a
   canonical JSON form) and block re-runs of families/variants that are already
   killed in ``research/dreamer/hypothesis_families.jsonl`` (plus dead variants
   in ``research/freebuff_runs/experiment_log.jsonl``).
2. Standard two-stage compute funnel:
      Stage 1: fast, vectorised NumPy row filter (no Python row loops).
      Stage 2: deep simulation callback, called only on Stage-1 survivors that
               pass the dedup guard.

Nothing here touches databases, running processes, or live models. The module
is stdlib + NumPy only and writes no files unless the caller does so.

CLI examples
------------
  python3 research/ops/dedup_and_funnel.py check \
      --spec '{"family":"positive_correlation_stacks","sport":"NBA","market":"1H_total_NO"}'
  python3 research/ops/dedup_and_funnel.py check --family calibration_probability_models
  python3 research/ops/dedup_and_funnel.py registry-info
  python3 research/ops/dedup_and_funnel.py filter \
      --input some_table.parquet --filters '{"n":{">=":100},"roi_post_fee":{">":0}}'
  python3 research/ops/dedup_and_funnel.py selftest

Exit codes for ``check``: 0 = allowed, 2 = blocked (killed/dedup hit),
3 = usage/input error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
import time
from pathlib import Path
from typing import Any, Callable, Iterable

ROOT = Path(__file__).resolve().parents[2]
DREAMER_FAMILIES = ROOT / "research" / "dreamer" / "hypothesis_families.jsonl"
LEGACY_FAMILIES = ROOT / "research" / "freebuff_runs" / "hypothesis_families.jsonl"
EXPERIMENT_LOG = ROOT / "research" / "freebuff_runs" / "experiment_log.jsonl"

DEAD_STATUSES = {
    "discard", "discarded", "dead", "dead_end", "dead-end", "killed",
    "invalid", "invalid_fee", "rejected", "failed", "negative", "no_edge",
    "retired", "retired_dead_end",
}
KILLED_YIELD_FLAGS = {"RETIRED_DEAD_END"}
KILLED_DEAD_END_RATE = 0.85
KILLED_MIN_TESTS = 50
NEGATIVE_ROI_KILL = -0.02
NEGATIVE_ROI_MIN_N = 100


# ---------------------------------------------------------------------------
# Deterministic canonical hashing
# ---------------------------------------------------------------------------
def _norm_value(value: Any) -> Any:
    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return str(value)
        if value == 0:
            return 0.0
        # Stable 12-significant-digit representation; avoids 1 vs 1.0 drift.
        return float(f"{value:.12g}")
    if isinstance(value, str):
        return re.sub(r"\s+", " ", value.strip().lower())
    if isinstance(value, (list, tuple)):
        return [_norm_value(v) for v in value]
    if isinstance(value, set):
        return sorted((_norm_value(v) for v in value), key=lambda x: canonical_json(x))
    if isinstance(value, dict):
        return {str(k).strip().lower(): _norm_value(v) for k, v in sorted(value.items(), key=lambda kv: str(kv[0]).lower())}
    return str(value)


def canonical_json(spec: Any) -> str:
    """Canonical JSON string for a spec (dict/list/scalar); strings are parsed
    as JSON when possible, otherwise treated as a single combo label."""
    if isinstance(spec, str):
        text = spec.strip()
        if text.startswith("{") or text.startswith("["):
            try:
                spec = json.loads(text)
            except ValueError:
                spec = {"combo": text}
        else:
            spec = {"combo": text}
    return json.dumps(_norm_value(spec), sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def combo_hash(spec: Any) -> str:
    """Deterministic SHA-256 hex digest of a hypothesis/combo spec."""
    return hashlib.sha256(canonical_json(spec).encode("utf-8")).hexdigest()


def _norm_name(value: Any) -> str:
    if value is None:
        return ""
    return re.sub(r"[^a-z0-9]+", "_", str(value).strip().lower()).strip("_")


def _extract_family(spec: Any) -> str:
    if isinstance(spec, str):
        try:
            spec = json.loads(spec)
        except ValueError:
            return ""
    if not isinstance(spec, dict):
        return ""
    for key in ("family", "hypothesis_family", "family_id", "family_name"):
        if spec.get(key):
            return _norm_name(spec[key])
    return ""


def _extract_variant(spec: Any) -> str:
    if isinstance(spec, str):
        try:
            spec = json.loads(spec)
        except ValueError:
            return _norm_name(spec)
    if not isinstance(spec, dict):
        return ""
    for key in ("variant_id", "variant", "combo_id", "combo", "name", "label"):
        if spec.get(key):
            return _norm_name(spec[key])
    return ""


# ---------------------------------------------------------------------------
# Registry of killed families / variants
# ---------------------------------------------------------------------------
class DedupRegistry:
    """In-memory registry built from the dreamer ledger + experiment log.

    Attributes
    ----------
    killed_families : dict[str, str]
        normalized family -> reason
    deprioritized_families : dict[str, str]
    killed_variants : set[str]
        SHA-256 hashes of (family, variant_id) pairs that are dead.
    killed_hashes : set[str]
        Extra exact combo hashes (e.g. from a caller-supplied registry file).
    """

    def __init__(self, killed_families=None, deprioritized_families=None,
                 killed_variants=None, killed_hashes=None, stats=None):
        self.killed_families = dict(killed_families or {})
        self.deprioritized_families = dict(deprioritized_families or {})
        self.killed_variants = set(killed_variants or ())
        self.killed_hashes = set(killed_hashes or ())
        self.stats = dict(stats or {})

    # ---- construction -----------------------------------------------------
    @classmethod
    def load(cls, files: Iterable[Path] | None = None,
             families_path: Path | None = None,
             legacy_families_path: Path | None = None,
             experiment_log: Path | None = None,
             extra_killed_hashes: Iterable[str] | None = None) -> "DedupRegistry":
        fam_paths = [p for p in (families_path or DREAMER_FAMILIES,
                                 legacy_families_path or LEGACY_FAMILIES) if Path(p).exists()]
        if files:
            fam_paths.extend(Path(p) for p in files if Path(p).exists())
        killed_fams: dict[str, str] = {}
        deprio_fams: dict[str, str] = {}
        killed_vars: set[str] = set()
        fam_rows = 0
        for path in fam_paths:
            with open(path, "r", encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        row = json.loads(line)
                    except ValueError:
                        continue
                    fam = _norm_name(row.get("family"))
                    if not fam:
                        continue
                    fam_rows += 1
                    retired = row.get("retired") is True
                    flag = str(row.get("yield_flag") or "").upper()
                    der = row.get("dead_end_rate")
                    vt = row.get("versions_tested")
                    promoted = row.get("promoted_to_paper_test") is True
                    verdict = str(row.get("verdict") or "")
                    reason = None
                    if retired or flag in KILLED_YIELD_FLAGS or flag.startswith("RETIRED"):
                        reason = f"family retired/dead-end ({flag or 'retired'})"
                    if reason:
                        killed_fams.setdefault(fam, reason)
                        best = row.get("best_variant")
                        if best:
                            killed_vars.add(combo_hash({"family": fam, "variant_id": _norm_name(best)}))
                    elif flag.startswith("DEPRIORITIZE"):
                        deprio_fams.setdefault(fam, f"family deprioritized ({flag})")

        exp_path = Path(experiment_log or EXPERIMENT_LOG)
        exp_rows = 0
        exp_killed = 0
        if exp_path.exists():
            with open(exp_path, "r", encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        row = json.loads(line)
                    except ValueError:
                        continue
                    exp_rows += 1
                    fam = _norm_name(row.get("family"))
                    var = _norm_name(row.get("variant_id"))
                    status = _norm_name(row.get("status"))
                    roi = row.get("roi_post_fee")
                    n = row.get("n")
                    dead = status in DEAD_STATUSES
                    if not dead and roi is not None and n is not None:
                        try:
                            dead = float(roi) <= NEGATIVE_ROI_KILL and int(n) >= NEGATIVE_ROI_MIN_N
                        except (TypeError, ValueError):
                            dead = False
                    if not dead:
                        continue
                    exp_killed += 1
                    if fam and var:
                        killed_vars.add(combo_hash({"family": fam, "variant_id": var}))
                    if var:
                        # Also allow specs that only carry a variant_id/combo.
                        killed_vars.add(combo_hash({"variant_id": var}))
                    ps = row.get("preds_sha256")
                    if ps:
                        killed_vars.add(str(ps))
                    sid = row.get("study_id")
                    if sid and var:
                        killed_vars.add(combo_hash({"study_id": _norm_name(sid), "variant_id": var}))

        for h in (extra_killed_hashes or ()):
            if h:
                killed_vars.add(str(h))
        stats = {
            "family_rows": fam_rows,
            "killed_families": len(killed_fams),
            "deprioritized_families": len(deprio_fams),
            "experiment_rows": exp_rows,
            "experiment_killed": exp_killed,
            "killed_variant_hashes": len(killed_vars),
            "family_files": [str(p) for p in fam_paths],
            "experiment_log": str(exp_path),
        }
        reg = cls(killed_fams, deprio_fams, killed_vars, extra_killed_hashes, stats)
        return reg

    # ---- checks -----------------------------------------------------------
    def check(self, spec: Any) -> dict:
        """Return a deterministic verdict for a hypothesis/combo spec."""
        h = combo_hash(spec)
        if h in self.killed_hashes:
            return {"allowed": False, "status": "killed", "hash": h, "reason": "exact combo hash in killed registry"}
        if isinstance(spec, str):
            try:
                parsed = json.loads(spec)
            except ValueError:
                parsed = None
        else:
            parsed = spec
        fam = _extract_family(spec)
        var = _extract_variant(spec)
        if fam and fam in self.killed_families:
            return {"allowed": False, "status": "killed", "hash": h, "family": fam,
                    "reason": "killed family: " + self.killed_families[fam]}
        if h in self.killed_variants:
            return {"allowed": False, "status": "killed", "hash": h, "family": fam or None,
                    "reason": "killed variant hash matched"}
        if fam and var:
            vh = combo_hash({"family": fam, "variant_id": var})
            if vh in self.killed_variants:
                return {"allowed": False, "status": "killed", "hash": h, "family": fam,
                        "variant": var, "reason": "killed family+variant pair"}
        if isinstance(parsed, dict):
            vid = _norm_name(parsed.get("variant_id"))
            if vid and combo_hash({"variant_id": vid}) in self.killed_variants:
                return {"allowed": False, "status": "killed", "hash": h, "family": fam or None,
                        "variant": vid, "reason": "killed variant_id"}
            ps = parsed.get("preds_sha256")
            if ps and str(ps) in self.killed_variants:
                return {"allowed": False, "status": "killed", "hash": h,
                        "reason": "preds_sha256 already logged as dead"}
            sid = _norm_name(parsed.get("study_id"))
            if sid and vid and combo_hash({"study_id": sid, "variant_id": vid}) in self.killed_variants:
                return {"allowed": False, "status": "killed", "hash": h,
                        "reason": "killed study_id+variant_id"}
        if fam and fam in self.deprioritized_families:
            return {"allowed": True, "status": "deprioritized", "hash": h, "family": fam,
                    "reason": self.deprioritized_families[fam]}
        return {"allowed": True, "status": "allowed", "hash": h, "family": fam or None}

    def is_killed(self, spec: Any) -> tuple[bool, str]:
        r = self.check(spec)
        return (not r["allowed"]), r.get("reason", "")

    def filter_allowed(self, specs: Iterable[Any]) -> tuple[list[Any], list[dict]]:
        allowed, blocked = [], []
        for spec in specs:
            r = self.check(spec)
            (allowed if r["allowed"] else blocked).append(spec if r["allowed"] else r)
        return allowed, blocked


# ---------------------------------------------------------------------------
# Stage-1 vectorised NumPy filter -> Stage-2 deep simulation
# ---------------------------------------------------------------------------
def _numpy_columns(data: Any) -> dict[str, Any]:
    """Convert dict / pandas DataFrame / pyarrow Table / list-of-dicts to numpy columns."""
    import numpy as np
    if data is None:
        return {}
    if isinstance(data, dict):
        return {k: np.asarray(v) for k, v in data.items()}
    # pyarrow Table / RecordBatch
    if hasattr(data, "to_pydict") and hasattr(data, "column_names"):
        return {k: np.asarray(v) for k, v in data.to_pydict().items()}
    # pandas DataFrame
    if hasattr(data, "columns") and hasattr(data, "__getitem__"):
        out = {}
        for c in list(data.columns):
            col = data[c]
            out[str(c)] = col.to_numpy() if hasattr(col, "to_numpy") else np.asarray(col)
        return out
    if isinstance(data, (list, tuple)) and data and isinstance(data[0], dict):
        keys = sorted({k for row in data for k in row})
        return {k: np.asarray([row.get(k) for row in data]) for k in keys}
    raise TypeError("unsupported Stage-1 data type; pass dict, DataFrame, pyarrow Table, or list[dict]")


def stage1_filter(data: Any, filters: dict | None = None) -> tuple[Any, dict[str, Any], dict]:
    """Fast NumPy row filter.

    Filter grammar: ``{"col": {">=": 1, "<": 5}, "col2": {"in": ["a", "b"]}}``.
    Supported ops: >, >=, <, <=, ==, !=, in, not_in, between/range [lo, hi],
    not_null, is_null, contains (case-insensitive substring for strings).
    Returns ``(row_mask, columns, info)``. Comparisons on NaN are False.
    """
    import numpy as np
    cols = _numpy_columns(data)
    n = 0
    for v in cols.values():
        n = len(v)
        break
    mask = np.ones(n, dtype=bool)
    t0 = time.perf_counter()
    steps = {}
    for col, ops in (filters or {}).items():
        if col not in cols:
            raise KeyError(f"filter column not found: {col}")
        arr = cols[col]
        if isinstance(ops, dict):
            for op, target in ops.items():
                op_key = str(op).lower()
                if op_key == "not_null":
                    m = ~np.equal(arr, None) if arr.dtype == object else ~np.isnan(arr.astype(float)) if np.issubdtype(arr.dtype, np.floating) else np.ones(n, dtype=bool)
                    if m.dtype != bool:
                        import pandas as pd
                        m = ~pd.isna(arr)
                elif op_key == "is_null":
                    if arr.dtype == object:
                        m = np.equal(arr, None)
                    elif np.issubdtype(arr.dtype, np.floating):
                        m = np.isnan(arr)
                    else:
                        m = np.zeros(n, dtype=bool)
                elif op_key == "contains":
                    m = np.array([str(target).lower() in str(x).lower() if x is not None else False for x in arr], dtype=bool)
                elif op_key == "in":
                    tset = set(target)
                    m = np.array([x in tset for x in arr], dtype=bool)
                elif op_key == "not_in":
                    tset = set(target)
                    m = np.array([x not in tset for x in arr], dtype=bool)
                elif op_key in ("between", "range"):
                    lo, hi = target
                    m = (arr >= lo) & (arr <= hi)
                else:
                    try:
                        if op_key == ">":
                            m = arr > target
                        elif op_key == ">=":
                            m = arr >= target
                        elif op_key == "<":
                            m = arr < target
                        elif op_key == "<=":
                            m = arr <= target
                        elif op_key == "==":
                            m = arr == target
                        elif op_key == "!=":
                            m = arr != target
                        else:
                            raise ValueError(f"unknown filter op: {op}")
                    except TypeError:
                        m = np.array([False] * n, dtype=bool)
                m = np.asarray(m, dtype=bool)
                mask &= m
                steps[f"{col}:{op}"] = int(m.sum())
        else:
            m = np.asarray(arr == ops, dtype=bool)
            mask &= m
            steps[f"{col}:=="] = int(m.sum())
    info = {
        "n_input": int(n),
        "n_survived": int(mask.sum()),
        "kept_fraction": float(mask.mean()) if n else 0.0,
        "elapsed_stage1_s": time.perf_counter() - t0,
        "steps": steps,
    }
    return mask, cols, info


def rows_from_columns(cols: dict[str, Any], indices: Iterable[int]) -> list[dict]:
    """Materialise surviving rows as plain Python dicts (Stage-2 input)."""
    idx = [int(i) for i in indices]
    return [{k: (v[i].item() if hasattr(v[i], "item") else v[i]) for k, v in cols.items()} for i in idx]


def two_stage_funnel(data: Any, filters: dict | None,
                     deep_sim: Callable[[dict], Any],
                     spec_fn: Callable[[dict], Any] | None = None,
                     registry: DedupRegistry | None = None,
                     stage2_limit: int | None = None,
                     run_stage2: bool = True) -> dict:
    """Run Stage-1 NumPy filter, then Stage-2 deep simulation on survivors.

    Parameters
    ----------
    data : dict / DataFrame / pyarrow Table / list[dict] of candidate rows.
    filters : Stage-1 filter grammar for :func:`stage1_filter`.
    deep_sim : callable(row_dict) -> JSON-serialisable result. Called only on
        survivors that pass the dedup guard. Set ``run_stage2=False`` to only
        evaluate Stage 1 (useful for cheap dry runs).
    spec_fn : optional callable(row_dict) -> hypothesis/combo spec for dedup.
        Defaults to using the row itself as the spec.
    registry : optional :class:`DedupRegistry`. Built from defaults if None.
    stage2_limit : optional cap on Stage-2 calls after dedup.
    """
    mask, cols, info = stage1_filter(data, filters)
    survivors = [int(i) for i in mask.nonzero()[0]]
    if not run_stage2:
        return {"funnel": {**info, "n_dedup_skipped": 0, "n_stage2": 0},
                "results": [], "skipped": []}
    reg = registry if registry is not None else DedupRegistry.load()
    rows = rows_from_columns(cols, survivors)
    results, skipped = [], []
    t0 = time.perf_counter()
    n_called = 0
    for row in rows:
        spec = spec_fn(row) if spec_fn else row
        verdict = reg.check(spec)
        if not verdict["allowed"]:
            skipped.append({"row": row, "hash": verdict["hash"], "reason": verdict.get("reason", "")})
            continue
        if stage2_limit is not None and n_called >= stage2_limit:
            break
        n_called += 1
        try:
            out = deep_sim(row)
            results.append({"row": row, "result": out})
        except Exception as exc:  # never let one candidate kill the funnel
            results.append({"row": row, "error": repr(exc)})
    info.update({
        "n_dedup_skipped": len(skipped),
        "n_stage2": n_called,
        "elapsed_stage2_s": time.perf_counter() - t0,
    })
    return {"funnel": info, "results": results, "skipped": skipped}


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def _read_table(path: Path):
    suffix = path.suffix.lower()
    if suffix in (".parquet", ".pq"):
        import pyarrow.parquet as pq
        return pq.read_table(path)
    if suffix in (".jsonl", ".ndjson"):
        rows = []
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            for line in fh:
                if line.strip():
                    rows.append(json.loads(line))
        return rows
    if suffix == ".json":
        obj = json.loads(path.read_text(encoding="utf-8"))
        return obj if isinstance(obj, list) else ([obj] if isinstance(obj, dict) else [])
    if suffix == ".csv":
        import csv
        with open(path, "r", encoding="utf-8", newline="") as fh:
            return [dict(r) for r in csv.DictReader(fh)]
    raise ValueError(f"unsupported input format: {suffix}")


def _selftest() -> int:
    import numpy as np
    reg = DedupRegistry.load()
    print(json.dumps({"registry": reg.stats}, indent=1, sort_keys=True))
    a = {"family": "positive_correlation_stacks", "sport": "NBA", "market": "1H_total_NO", "line": 109.5}
    b = {"line": 109.5, "market": "1h_total_no", "sport": "nba", "family": "POSITIVE_CORRELATION_STACKS"}
    ok = combo_hash(a) == combo_hash(b)
    killed = reg.check({"family": "calibration_probability_models", "variant_id": "x"})
    allowed = reg.check({"family": "brand_new_idea", "variant_id": "v1"})
    # Stage 1 NumPy filter + Stage 2 callback with dedup guard.
    n = 20000
    rng = np.random.default_rng(7)
    data = {
        "id": np.arange(n),
        "roi": rng.normal(0.0, 0.03, n),
        "n": rng.integers(5, 500, n),
        "family": np.array(["brand_new_idea"] * n, dtype=object),
    }
    calls = {"n": 0}

    def deep(row):
        calls["n"] += 1
        return {"id": int(row["id"]), "ok": True}

    out = two_stage_funnel(
        data,
        {"roi": {">=": 0.02}, "n": {">=": 100}},
        deep,
        spec_fn=lambda row: {"family": row["family"], "variant_id": f"cand_{row['id']}"},
        registry=reg,
    )
    stage_ok = (out["funnel"]["n_stage2"] == out["funnel"]["n_survived"] > 0
                and calls["n"] == out["funnel"]["n_stage2"])
    # Killed family must be skipped.
    data2 = {"id": np.arange(10), "family": np.array(["calibration_probability_models"] * 10, dtype=object)}
    out2 = two_stage_funnel(data2, {}, deep, spec_fn=lambda r: r, registry=reg)
    dedup_ok = out2["funnel"]["n_dedup_skipped"] == 10 and out2["funnel"]["n_stage2"] == 0
    print(json.dumps({
        "hash_deterministic": ok,
        "hash": combo_hash(a),
        "killed_family_blocked": (not killed["allowed"]),
        "allowed_family_ok": allowed["allowed"],
        "stage1_survivors": out["funnel"]["n_survived"],
        "stage2_calls": out["funnel"]["n_stage2"],
        "stage_ok": stage_ok,
        "dedup_skip_ok": dedup_ok,
        "selftest_pass": bool(ok and (not killed["allowed"]) and allowed["allowed"] and stage_ok and dedup_ok),
    }, indent=1, sort_keys=True))
    return 0 if (ok and (not killed["allowed"]) and allowed["allowed"] and stage_ok and dedup_ok) else 1


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd")

    pc = sub.add_parser("check", help="check one hypothesis/combo spec against killed registry")
    pc.add_argument("--spec", help="JSON spec (or plain combo string)")
    pc.add_argument("--spec-file", help="path to JSON file with spec")
    pc.add_argument("--family")
    pc.add_argument("--variant")
    pc.add_argument("--experiment-log", default=str(EXPERIMENT_LOG))
    pc.add_argument("--families", default=str(DREAMER_FAMILIES))

    pr = sub.add_parser("registry-info", help="print registry counts and killed families")
    pr.add_argument("--families", default=str(DREAMER_FAMILIES))
    pr.add_argument("--experiment-log", default=str(EXPERIMENT_LOG))

    pf = sub.add_parser("filter", help="Stage-1 NumPy filter on a table file (summary only)")
    pf.add_argument("--input", required=True)
    pf.add_argument("--filters", default="{}", help="JSON filter grammar")
    pf.add_argument("--top", type=int, default=0, help="optional sample of survivor rows (default 0)")

    ps = sub.add_parser("selftest", help="run deterministic hash + funnel self-test")

    args = p.parse_args(argv)
    if args.cmd == "selftest":
        return _selftest()
    if args.cmd == "registry-info":
        reg = DedupRegistry.load(families_path=Path(args.families), experiment_log=Path(args.experiment_log))
        print(json.dumps({"stats": reg.stats, "killed_families": reg.killed_families,
                          "deprioritized_families": reg.deprioritized_families}, indent=1, sort_keys=True))
        return 0
    if args.cmd == "check":
        if args.spec_file:
            spec = json.loads(Path(args.spec_file).read_text(encoding="utf-8"))
        elif args.spec:
            text = args.spec.strip()
            try:
                spec = json.loads(text)
            except ValueError:
                spec = text
        elif args.family or args.variant:
            spec = {}
            if args.family:
                spec["family"] = args.family
            if args.variant:
                spec["variant_id"] = args.variant
        else:
            pc.error("provide --spec, --spec-file, --family, or --variant")
            return 3
        reg = DedupRegistry.load(families_path=Path(args.families), experiment_log=Path(args.experiment_log))
        result = reg.check(spec)
        print(json.dumps(result, sort_keys=True))
        return 0 if result["allowed"] else 2
    if args.cmd == "filter":
        try:
            filters = json.loads(args.filters)
            data = _read_table(Path(args.input))
            mask, cols, info = stage1_filter(data, filters)
            out = {"input": args.input, "funnel": info}
            if args.top:
                idx = [int(i) for i in mask.nonzero()[0][:args.top]]
                out["sample"] = rows_from_columns(cols, idx)
            print(json.dumps(out, indent=1, sort_keys=True, default=str))
            return 0
        except Exception as exc:
            print(json.dumps({"error": repr(exc)}), file=sys.stderr)
            return 3
    p.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
