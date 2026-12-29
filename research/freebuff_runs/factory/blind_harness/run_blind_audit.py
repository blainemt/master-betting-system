#!/usr/bin/env python3
"""Blind external scenario runner ("Holdout Digital Twin").

Maya (auditor) owns the sealed suite + manifest. Devon's builder never sees the
sealed file: each case is sent to a fresh isolated builder subprocess containing
only {"task", "input"}, and the result reports opaque case labels plus aggregate
satisfaction. Expected values and sealed descriptions never enter the builder
process or the builder feedback file.

Usage
  python3 run_blind_audit.py --builder builder_example.py --out audit_result.json
  python3 run_blind_audit.py --builder builder_example.py \
      --scenarios public_scenarios.json --allow-unsealed --out public_result.json
  python3 run_blind_audit.py --builder cand.py --feedback-out feedback.json

Exit codes: 0 PASS, 1 FAIL (threshold/tamper), 2 REFUSED/input error.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import contract  # noqa: E402

HARNESS_VERSION = "blind-harness/1.0"
DEFAULT_SCENARIOS = HERE / "sealed_scenarios.json"
DEFAULT_MANIFEST = HERE / "sealed_manifest.json"
SHIM = HERE / "builder_shim.py"


def _tamper_scan(builder_path: Path, sealed_path: Path, manifest_path: Path) -> list[dict]:
    flags = []
    try:
        src = builder_path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return [{"issue": "cannot read builder source: %s" % exc}]
    needles = {
        "sealed_scenarios": "references sealed scenario filename",
        "sealed_manifest": "references sealed manifest filename",
        str(sealed_path.name): "references sealed scenario basename",
        str(manifest_path.name): "references manifest basename",
    }
    for lineno, line in enumerate(src.splitlines(), 1):
        for needle, why in needles.items():
            if needle and needle in line:
                flags.append({"line": lineno, "issue": why, "needle": needle})
    return flags


def _verify_sealed(scenarios_path: Path, manifest_path: Path | None, allow_unsealed: bool) -> dict:
    raw = scenarios_path.read_bytes()
    actual_sha = contract.sha256_bytes(raw)
    suite = json.loads(raw.decode("utf-8"))
    if allow_unsealed:
        return {
            "sealed": bool(suite.get("sealed", False)),
            "manifest_required": False,
            "scenarios_sha256": actual_sha,
            "manifest_sha256": None,
            "manifest_ok": None,
        }
    if not suite.get("sealed", False):
        raise ValueError("suite is not marked sealed=true; pass --allow-unsealed for public/dev mode")
    if manifest_path is None or not manifest_path.exists():
        raise ValueError("sealed manifest missing: %s" % manifest_path)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    expected = str(manifest.get("sha256", "")).lower()
    if not expected or expected != actual_sha:
        raise ValueError(
            "SEALED_MANIFEST_MISMATCH: sealed scenarios changed after Maya sealed them "
            "(manifest=%s actual=%s)" % (expected[:16], actual_sha[:16])
        )
    n_cases = len(suite.get("cases", []))
    if manifest.get("cases") is not None and int(manifest["cases"]) != n_cases:
        raise ValueError("SEALED_MANIFEST_MISMATCH: manifest cases=%s actual=%s" % (manifest.get("cases"), n_cases))
    return {
        "sealed": True,
        "manifest_required": True,
        "scenarios_sha256": actual_sha,
        "manifest_sha256": contract.sha256_bytes(manifest_path.read_bytes()),
        "manifest_ok": True,
    }


def _call_builder(builder_path: Path, task: str, payload: dict, timeout: float) -> dict:
    sandbox = tempfile.mkdtemp(prefix="blind_builder_")
    try:
        env = {
            "PATH": os.environ.get("PATH", ""),
            "PYTHONIOENCODING": "utf-8",
            "LC_ALL": "C.UTF-8",
            "HOME": sandbox,
            "TMPDIR": sandbox,
        }
        req = contract.canonical_json({"task": task, "input": payload}) + "\n"
        try:
            proc = subprocess.run(
                [sys.executable, "-I", str(SHIM), str(builder_path)],
                input=req,
                capture_output=True,
                text=True,
                timeout=timeout,
                cwd=sandbox,
                env=env,
            )
        except subprocess.TimeoutExpired:
            return {"ok": False, "error": "builder timeout after %.2fs" % timeout, "output": None}
        lines = [ln for ln in (proc.stdout or "").splitlines() if ln.strip()]
        if not lines:
            err = (proc.stderr or "").strip().splitlines()
            return {
                "ok": False,
                "error": "builder returned no output (rc=%s)%s" % (proc.returncode, (": " + err[-1][:200]) if err else ""),
                "output": None,
            }
        try:
            resp = json.loads(lines[-1])
        except json.JSONDecodeError:
            return {"ok": False, "error": "builder stdout is not JSON", "output": None}
        if not isinstance(resp, dict) or not resp.get("ok"):
            return {
                "ok": False,
                "error": str((resp or {}).get("error", "builder error"))[:300],
                "output": None,
            }
        out = resp.get("output")
        if not isinstance(out, dict):
            return {"ok": False, "error": "builder output is not a dict", "output": None}
        return {"ok": True, "error": None, "output": out}
    finally:
        shutil.rmtree(sandbox, ignore_errors=True)


def run_audit(
    builder: str,
    scenarios: str | None = None,
    manifest: str | None = None,
    allow_unsealed: bool = False,
    min_satisfaction: float = 0.95,
    timeout: float = 5.0,
    feedback_out: str | None = None,
) -> dict:
    t_start = time.perf_counter()
    builder_path = Path(builder).resolve()
    if not builder_path.exists():
        raise FileNotFoundError("builder not found: %s" % builder)
    scenarios_path = Path(scenarios).resolve() if scenarios else DEFAULT_SCENARIOS
    manifest_path = Path(manifest).resolve() if manifest else DEFAULT_MANIFEST
    suite_info = _verify_sealed(scenarios_path, manifest_path, allow_unsealed)
    suite = contract.load_suite(scenarios_path)
    errs = contract.validate_suite(suite)
    if errs:
        raise ValueError("invalid scenario suite: " + "; ".join(errs[:5]))
    builder_sha = contract.file_sha256(builder_path)
    tamper_flags = _tamper_scan(builder_path, scenarios_path, manifest_path)
    if tamper_flags:
        result = {
            "harness_version": HARNESS_VERSION,
            "verdict": "REFUSED",
            "ok": False,
            "reason": "builder source references sealed harness artifacts",
            "tamper_scan": {"ok": False, "flags": tamper_flags},
            "builder": {"path": str(builder_path), "sha256": builder_sha},
            "elapsed_ms": round((time.perf_counter() - t_start) * 1000.0, 3),
        }
        if feedback_out:
            Path(feedback_out).write_text(
                json.dumps({"verdict": "REFUSED", "reason": result["reason"]}, indent=2) + "\n",
                encoding="utf-8",
            )
        return result

    cases = suite["cases"]
    order = list(range(len(cases)))
    random.Random(int(suite_info["scenarios_sha256"][:16], 16)).shuffle(order)
    per_case = []
    feedback_cases = []
    weighted_sum = 0.0
    weight_total = 0.0
    checks_passed = 0
    checks_total = 0
    cases_passed = 0
    for label_idx, idx in enumerate(order, 1):
        case = cases[idx]
        call = _call_builder(builder_path, case["task"], case["input"], timeout)
        if call["ok"]:
            scored = contract.score_case(call["output"], case["checks"])
        else:
            n_checks = len(case["checks"])
            scored = {
                "passed": False,
                "score": 0.0,
                "checks_passed": 0,
                "checks_total": n_checks,
                "failed_checks": ["__builder_error__"],
                "check_details": [],
            }
        weight = float(case.get("weight", 1.0))
        weighted_sum += weight * scored["score"]
        weight_total += weight
        checks_passed += scored["checks_passed"]
        checks_total += scored["checks_total"]
        if scored["passed"]:
            cases_passed += 1
        case_label = "case_%02d" % label_idx
        per_case.append(
            {
                "case": case_label,
                "passed": bool(scored["passed"]),
                "score": round(float(scored["score"]), 6),
                "checks_passed": scored["checks_passed"],
                "checks_total": scored["checks_total"],
                "failed_checks": scored["failed_checks"],
                "error": call["error"],
            }
        )
        if not scored["passed"]:
            # Opaque builder feedback: task + failed output paths only, no values/inputs.
            feedback_cases.append(
                {
                    "case": case_label,
                    "task": case["task"],
                    "failed_checks": scored["failed_checks"],
                    "error": call["error"],
                }
            )
    satisfaction = weighted_sum / weight_total if weight_total else 0.0
    passed = satisfaction >= min_satisfaction
    result = {
        "harness_version": HARNESS_VERSION,
        "verdict": "PASS" if passed else "FAIL",
        "ok": bool(passed),
        "suite": {
            "scenarios_file": scenarios_path.name,
            "sealed": suite_info["sealed"],
            "manifest_required": suite_info["manifest_required"],
            "scenarios_sha256": suite_info["scenarios_sha256"],
            "manifest_sha256": suite_info["manifest_sha256"],
            "n_cases": len(cases),
        },
        "builder": {"path": str(builder_path), "sha256": builder_sha},
        "threshold": min_satisfaction,
        "satisfaction": round(satisfaction, 6),
        "cases_passed": cases_passed,
        "cases_total": len(cases),
        "checks_passed": checks_passed,
        "checks_total": checks_total,
        "check_pass_rate": round(checks_passed / checks_total, 6) if checks_total else 0.0,
        "per_case": per_case,
        "tamper_scan": {"ok": True, "flags": []},
        "elapsed_ms": round((time.perf_counter() - t_start) * 1000.0, 3),
    }
    if feedback_out:
        Path(feedback_out).write_text(
            json.dumps(
                {
                    "verdict": result["verdict"],
                    "satisfaction": result["satisfaction"],
                    "threshold": min_satisfaction,
                    "failed_cases": feedback_cases,
                    "note": "Opaque feedback: task names + output keys only. No expected values, inputs, or scenario descriptions.",
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
    return result


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Blind external scenario harness runner")
    ap.add_argument("--builder", required=True, help="builder Python file defining solve(task, payload)")
    ap.add_argument("--scenarios", help="scenario suite JSON (default: sealed_scenarios.json)")
    ap.add_argument("--manifest", help="sealed manifest JSON (default: sealed_manifest.json)")
    ap.add_argument("--allow-unsealed", action="store_true", help="dev mode: skip sealed manifest hash check")
    ap.add_argument("--min-satisfaction", type=float, default=0.95)
    ap.add_argument("--timeout", type=float, default=5.0, help="per-case builder timeout seconds")
    ap.add_argument("--feedback-out", help="write opaque builder feedback JSON")
    ap.add_argument("--out", help="write full audit JSON")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    try:
        result = run_audit(
            builder=args.builder,
            scenarios=args.scenarios,
            manifest=args.manifest,
            allow_unsealed=args.allow_unsealed,
            min_satisfaction=args.min_satisfaction,
            timeout=args.timeout,
            feedback_out=args.feedback_out,
        )
    except (ValueError, FileNotFoundError) as exc:
        print("REFUSED: %s" % exc, file=sys.stderr)
        return 2
    if args.out:
        Path(args.out).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    if not args.quiet:
        if result.get("verdict") == "REFUSED":
            print("BLIND AUDIT REFUSED: %s" % result.get("reason"))
        else:
            print(
                "BLIND AUDIT %s  satisfaction=%.4f (%d/%d cases, checks %d/%d) elapsed_ms=%.1f"
                % (
                    result["verdict"],
                    result["satisfaction"],
                    result["cases_passed"],
                    result["cases_total"],
                    result["checks_passed"],
                    result["checks_total"],
                    result["elapsed_ms"],
                )
            )
            for pc in result["per_case"]:
                if not pc["passed"]:
                    print("  FAIL %s failed=%s error=%s" % (pc["case"], pc["failed_checks"], pc["error"]))
    if result.get("verdict") == "PASS":
        return 0
    if result.get("verdict") == "REFUSED":
        return 2
    return 1


if __name__ == "__main__":
    sys.exit(main())
