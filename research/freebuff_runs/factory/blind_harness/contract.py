#!/usr/bin/env python3
"""Shared contract for the blind external scenario harness (Maya's side).

A scenario suite is a JSON document:
  {
    "schema_version": "blind-scenario/1.0",
    "sealed": true,
    "cases": [
      {"case_id": "S-01", "task": "kalshi_fee",
       "input": {...},
       "checks": [{"path": "fee_usd", "op": "approx", "value": 0.02, "tol": 1e-12}],
       "description": "sealed audit note", "weight": 1.0}
    ]
  }

The builder receives ONLY {"task": <task>, "input": <input>} for one case at a time.
The builder never receives checks, descriptions, case ids, or the sealed file path.

Documented builder tasks (public contract; builder = a Python file defining
`solve(task: str, payload: dict) -> dict`):
  kalshi_fee       payload {contracts, price, liquidity, fee_series}
                   -> {"fee_usd": float} using ceil(rate*C*P*(1-P)*100)/100,
                      taker=0.07, maker standard=0.0, maker_fee=0.0175, combo=0.035
  holdout_check    payload {dates: [YYYY-MM-DD, ...]}
                   -> {"ok": bool, "max_allowed": "2026-12-26",
                       "violations": [dates > 2026-12-26]}
  protected_refs   payload {text: str}
                   -> {"ok": bool, "hits": sorted unique lower-case matches of
                       master.db, pm.db, snapshots.db, odds_hist.db, :8787}
  hypothesis_hash  payload {text: str}
                   -> {"hash": sha256(lowercase alphanumeric tokens joined by one space)}
  net_pnl          payload {contracts, price, fee_usd, won}
                   -> {"net_usd": (contracts if won else 0) - contracts*price - fee_usd}
"""
from __future__ import annotations

import hashlib
import json
import math
import re

SCHEMA_VERSION = "blind-scenario/1.0"
CHECK_OPS = {
    "eq", "approx", "le", "ge", "lt", "gt", "in", "not_in",
    "contains", "len_eq", "truthy", "falsy", "exists", "is_null",
}
_MISSING = object()


def canonical_json(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_obj(obj) -> str:
    return sha256_bytes(canonical_json(obj).encode("utf-8"))


def file_sha256(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_suite(path) -> dict:
    with open(path, "r", encoding="utf-8") as fh:
        doc = json.load(fh)
    return doc


def validate_suite(doc: dict) -> list[str]:
    errs = []
    if not isinstance(doc, dict):
        return ["suite root must be an object"]
    if doc.get("schema_version") != SCHEMA_VERSION:
        errs.append("schema_version must be %r" % SCHEMA_VERSION)
    cases = doc.get("cases")
    if not isinstance(cases, list) or not cases:
        errs.append("cases must be a non-empty list")
        return errs
    seen = set()
    for i, c in enumerate(cases):
        tag = "cases[%d]" % i
        if not isinstance(c, dict):
            errs.append(tag + " must be an object")
            continue
        cid = c.get("case_id")
        if not isinstance(cid, str) or not cid:
            errs.append(tag + ".case_id missing")
        elif cid in seen:
            errs.append(tag + ".case_id duplicate: %s" % cid)
        else:
            seen.add(cid)
        if not isinstance(c.get("task"), str) or not c["task"]:
            errs.append(tag + ".task missing")
        if not isinstance(c.get("input"), dict):
            errs.append(tag + ".input must be an object")
        checks = c.get("checks")
        if not isinstance(checks, list) or not checks:
            errs.append(tag + ".checks must be a non-empty list")
            continue
        for j, ch in enumerate(checks):
            ctag = "%s.checks[%d]" % (tag, j)
            if not isinstance(ch, dict):
                errs.append(ctag + " must be an object")
                continue
            if not isinstance(ch.get("path"), str) or not ch["path"]:
                errs.append(ctag + ".path missing")
            op = ch.get("op")
            if op not in CHECK_OPS:
                errs.append(ctag + ".op invalid: %r" % (op,))
            if op in ("eq", "approx", "le", "ge", "lt", "gt", "in", "not_in", "contains", "len_eq") and "value" not in ch:
                errs.append(ctag + ".value required for op %s" % op)
            if ch.get("weight") is not None:
                try:
                    if float(ch["weight"]) <= 0:
                        errs.append(ctag + ".weight must be > 0")
                except (TypeError, ValueError):
                    errs.append(ctag + ".weight must be numeric")
        w = c.get("weight", 1.0)
        try:
            if float(w) <= 0:
                errs.append(tag + ".weight must be > 0")
        except (TypeError, ValueError):
            errs.append(tag + ".weight must be numeric")
    return errs


def get_path(obj, dotted: str):
    cur = obj
    for part in dotted.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        elif isinstance(cur, list):
            try:
                cur = cur[int(part)]
            except (ValueError, IndexError):
                return _MISSING
        else:
            return _MISSING
    return cur


def _is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v))


def eval_check(output, check: dict) -> bool:
    val = get_path(output, check["path"]) if isinstance(output, dict) else _MISSING
    op = check.get("op")
    exp = check.get("value")
    if op == "exists":
        return val is not _MISSING
    if op == "is_null":
        return val is None
    if val is _MISSING:
        return False
    if op == "truthy":
        return bool(val)
    if op == "falsy":
        return not bool(val)
    if op == "eq":
        if isinstance(exp, bool):
            return isinstance(val, bool) and val is exp
        if isinstance(exp, (int, float)):
            return _is_num(val) and abs(float(val) - float(exp)) < 1e-12
        return val == exp
    if op == "approx":
        if not _is_num(val) or not _is_num(exp):
            return False
        tol = float(check.get("tol", 1e-9))
        return abs(float(val) - float(exp)) <= tol
    if op in ("le", "ge", "lt", "gt"):
        if not _is_num(val) or not _is_num(exp):
            return False
        a, b = float(val), float(exp)
        return {"le": a <= b, "ge": a >= b, "lt": a < b, "gt": a > b}[op]
    if op == "in":
        if not isinstance(exp, (list, tuple, str, dict)):
            return False
        try:
            return val in exp
        except TypeError:
            return False
    if op == "not_in":
        if not isinstance(exp, (list, tuple, str, dict)):
            return False
        try:
            return val not in exp
        except TypeError:
            return False
    if op == "contains":
        try:
            return exp in val
        except TypeError:
            return False
    if op == "len_eq":
        try:
            return len(val) == int(exp)
        except (TypeError, ValueError):
            return False
    return False


def score_case(output, checks) -> dict:
    """Return per-case score = passed checks / total checks."""
    passed = 0
    failed_paths = []
    details = []
    for ch in checks:
        ok = eval_check(output, ch)
        details.append({"path": ch.get("path"), "op": ch.get("op"), "ok": bool(ok)})
        if ok:
            passed += 1
        else:
            failed_paths.append(str(ch.get("path")))
    total = len(checks)
    return {
        "passed": passed == total,
        "score": (passed / total) if total else 0.0,
        "checks_passed": passed,
        "checks_total": total,
        "failed_checks": failed_paths,
        "check_details": details,
    }


def normalize_hypothesis(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", str(text).lower()))


def hypothesis_hash(text: str) -> str:
    return hashlib.sha256(normalize_hypothesis(text).encode("utf-8")).hexdigest()
