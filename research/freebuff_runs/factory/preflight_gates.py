#!/usr/bin/env python3
"""Millisecond deterministic pre-flight gates for the master-betting research factory.

Run this BEFORE any Agent37 / DAEX / Runpod / Freebuff launch. It is pure standard
library, read-only on shared state, and fails closed (exit 1) when any gate fails.

Gates
  1. fee_formula       Exact Kalshi fee self-test + static 100x-scale scan of the
                       launch script + declared fee rates/formula in the spec.
  2. holdout_date      max_date <= 2026-12-26. Dec 27+ and the Dec 28..Feb 25 sealed
                       holdout must not appear in data/split fields or script code.
  3. protected_db_seal Zero references to master.db, pm.db, snapshots.db,
                       odds_hist.db, :8787; uploaded inputs must not be .db files.
  4. hypothesis_dedup  Canonical SHA-256 hash + near-duplicate Jaccard check against
                       hypothesis_families.jsonl (+ local hypothesis registry).

Usage
  python3 preflight_gates.py --spec example_spec.json --script example_job.py
  python3 preflight_gates.py --spec spec.json --script job.py --json --record
  python3 preflight_gates.py --hypothesis "..." --script job.py

Exit codes: 0 = all gates PASS, 1 = at least one gate FAIL, 2 = usage/input error.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import math
import re
import sys
import time
from pathlib import Path

VERSION = "factory-preflight/1.1"

HOLDOUT_MAX_DATE = _dt.date(2026, 12, 26)
SEALED_WINDOW = (_dt.date(2026, 12, 27), _dt.date(2027, 2, 25))

TAKER_RATE = 0.07
MAKER_RATES = {"standard": 0.0, "maker_fee": 0.0175, "combo": 0.035}
CANONICAL_FEE_FORMULA = "ceil(rate*contracts*price*(1-price)*100)/100"

PROTECTED_TOKENS = ("master.db", "pm.db", "snapshots.db", "odds_hist.db", ":8787")
PROTECTED_INPUT_SUFFIXES = (".db", ".db-wal", ".db-shm", ".sqlite", ".sqlite3")

FACTORY_DIR = Path(__file__).resolve().parent
FREEBUFF_ROOT = FACTORY_DIR.parent
DEFAULT_FAMILY_FILE = FREEBUFF_ROOT / "hypothesis_families.jsonl"
DEFAULT_LOCAL_REGISTRY = FACTORY_DIR / "hypothesis_registry.jsonl"

DATE_RE = re.compile(r"\b(20\d{2})-(\d{2})-(\d{2})\b")
MAX_SCAN_BYTES = 2_000_000

# Keys whose values are run timestamps / sealed-window metadata, not data dates.
_SKIP_DATE_KEY_RE = re.compile(
    r"(sealed|timestamp|(^|_)ts$|created|updated|preflight|started|finished|verdict|runtime|checked|recorded)",
    re.IGNORECASE,
)
_FEE_ISH_RE = re.compile(r"(fee|taker|maker|0\.07|0\.0175|0\.035)")
_SCALE_100_RE = re.compile(r"\*\s*100(?:\.0+)?\b")
_DIV_100_RE = re.compile(r"/\s*100(?:\.0+)?\b")

STOPWORDS = frozenset(
    """a an and are as at be by for from has have in into is it its of on or that the
    this to was were will with without via per vs using use new""".split()
)


class PreflightInputError(Exception):
    """Bad CLI input / unreadable file (exit code 2)."""


# ---------------------------------------------------------------------------
# Kalshi fee (exact frozen_evaluator schedule, numpy-free)
# ---------------------------------------------------------------------------
def fee_rate(liquidity: str = "taker", fee_series: str = "standard") -> float:
    liq = str(liquidity or "taker").strip().lower()
    if liq in ("taker", "take"):
        return TAKER_RATE
    if liq in ("maker", "resting", "limit", "maker_series", "combo_maker"):
        if liq == "maker_series":
            return MAKER_RATES["maker_fee"]
        if liq == "combo_maker":
            return MAKER_RATES["combo"]
        fs = str(fee_series or "standard").strip().lower()
        if fs not in MAKER_RATES:
            raise ValueError("unknown fee_series %r" % (fee_series,))
        return MAKER_RATES[fs]
    raise ValueError("unknown liquidity %r" % (liquidity,))


def kalshi_fee(contracts, price, liquidity: str = "taker", fee_series: str = "standard") -> float:
    """Exact Kalshi fee in dollars for one order: ceil(rate*C*P*(1-P)*100)/100."""
    c = float(contracts)
    p = min(1.0, max(0.0, float(price)))
    rate = fee_rate(liquidity, fee_series)
    if rate == 0.0:
        return 0.0
    cents = round(rate * c * p * (1.0 - p) * 100.0, 6)
    return math.ceil(cents - 1e-9) / 100.0


_FEE_VECTORS = (
    # (contracts, price, liquidity, fee_series, expected_usd)
    (1, 0.50, "taker", "standard", 0.02),
    (10, 0.50, "taker", "standard", 0.18),
    (100, 0.50, "taker", "standard", 1.75),
    (1, 0.10, "taker", "standard", 0.01),
    (1, 0.90, "taker", "standard", 0.01),
    (1, 0.00, "taker", "standard", 0.00),
    (1, 1.00, "taker", "standard", 0.00),
    (10, 0.50, "maker", "standard", 0.00),
    (10, 0.50, "maker", "maker_fee", 0.05),
    (10, 0.50, "maker", "combo", 0.09),
    (10, 0.50, "maker_series", "standard", 0.05),
    (10, 0.50, "combo_maker", "standard", 0.09),
)


def fee_self_test() -> dict:
    """Assert exact fee formula against fixed vectors and anti-100x bounds."""
    checks = []
    for c, p, liq, series, expected in _FEE_VECTORS:
        got = kalshi_fee(c, p, liq, series)
        ok = abs(got - expected) < 1e-12
        checks.append(
            {
                "contracts": c,
                "price": p,
                "liquidity": liq,
                "fee_series": series,
                "expected_usd": expected,
                "got_usd": got,
                "ok": ok,
            }
        )
    # 100x bug detectors: a fee of 1 contract at 50c must be 2 cents, never $2.
    scale_bounds = [
        ("fee(1,0.50) == 0.02", kalshi_fee(1, 0.50) == 0.02),
        ("fee(10,0.50) == 0.18", kalshi_fee(10, 0.50) == 0.18),
        ("fee(100,0.50) == 1.75", kalshi_fee(100, 0.50) == 1.75),
        ("fee(1,0.50) < 0.05", kalshi_fee(1, 0.50) < 0.05),
    ]
    for label, ok in scale_bounds:
        checks.append({"label": label, "ok": bool(ok)})
    failures = [c for c in checks if not c["ok"]]
    return {"ok": not failures, "vectors_checked": len(checks), "failures": failures}


def _source_lines(text: str):
    for i, line in enumerate(text.splitlines(), 1):
        yield i, line


def _fee_static_scan(source: str, label: str) -> dict:
    """Static scan for the classic 100x Kalshi fee bug in a launch script."""
    suspects = []
    warnings = []
    for lineno, line in _source_lines(source):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        code = line.split("#", 1)[0]
        if not _FEE_ISH_RE.search(code):
            continue
        if _SCALE_100_RE.search(code) and not _DIV_100_RE.search(code):
            if "_ceil_cent" in code or "cents" in code.lower():
                continue
            suspects.append(
                {
                    "file": label,
                    "line": lineno,
                    "issue": "fee expression multiplies by 100 without dividing by 100 (100x risk)",
                    "excerpt": stripped[:160],
                }
            )
        if re.search(r"\bround\s*\(", code) and "ceil" not in code and "fee" in code.lower():
            warnings.append(
                {
                    "file": label,
                    "line": lineno,
                    "warning": "fee rounding uses round(); exact Kalshi schedule rounds UP (ceil)",
                    "excerpt": stripped[:160],
                }
            )
    return {"ok": not suspects, "suspects": suspects, "warnings": warnings}


def gate_fee_formula(spec: dict | None, script_sources: dict[str, str]) -> dict:
    self_test = fee_self_test()
    static = []
    for label, src in script_sources.items():
        res = _fee_static_scan(src, label)
        static.append(res)
    spec_issues = []
    if isinstance(spec, dict) and isinstance(spec.get("fee_model"), dict):
        fm = spec["fee_model"]
        taker = fm.get("taker_rate")
        if taker is not None:
            try:
                if abs(float(taker) - TAKER_RATE) > 1e-12:
                    spec_issues.append(
                        "fee_model.taker_rate=%r != 0.07" % (taker,)
                    )
            except (TypeError, ValueError):
                spec_issues.append("fee_model.taker_rate is not numeric: %r" % (taker,))
        makers = fm.get("maker_rates")
        if isinstance(makers, dict):
            for k, expected in MAKER_RATES.items():
                if k in makers:
                    try:
                        if abs(float(makers[k]) - expected) > 1e-12:
                            spec_issues.append(
                                "fee_model.maker_rates.%s=%r != %r" % (k, makers[k], expected)
                            )
                    except (TypeError, ValueError):
                        spec_issues.append("fee_model.maker_rates.%s not numeric" % k)
        formula = fm.get("formula")
        if formula is not None:
            norm = re.sub(r"\s+", "", str(formula))
            canon = re.sub(r"\s+", "", CANONICAL_FEE_FORMULA)
            if norm != canon:
                spec_issues.append(
                    "fee_model.formula=%r != canonical %r" % (formula, CANONICAL_FEE_FORMULA)
                )
    static_ok = all(s["ok"] for s in static)
    ok = bool(self_test["ok"] and static_ok and not spec_issues)
    details = {
        "self_test_vectors": self_test["vectors_checked"],
        "self_test_failures": self_test["failures"],
        "static_scan": static,
        "spec_issues": spec_issues,
    }
    return {"ok": ok, "detail": "vectors=%d static_ok=%s spec_issues=%d" % (
        self_test["vectors_checked"], static_ok, len(spec_issues)), "details": details}


# ---------------------------------------------------------------------------
# Holdout date lock
# ---------------------------------------------------------------------------
def _iter_spec_values(obj, path=()):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if _SKIP_DATE_KEY_RE.search(str(k)):
                continue
            yield from _iter_spec_values(v, path + (str(k),))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _iter_spec_values(v, path + ("[%d]" % i,))
    elif isinstance(obj, str):
        yield ".".join(path), obj


def _parse_date(match) -> _dt.date | None:
    try:
        return _dt.date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
    except ValueError:
        return None


def gate_holdout_date(spec: dict | None, script_sources: dict[str, str]) -> dict:
    violations = []
    checked = []
    has_spec_date = False
    if isinstance(spec, dict):
        for json_path, value in _iter_spec_values(spec):
            for m in DATE_RE.finditer(value):
                d = _parse_date(m)
                if d is None:
                    continue
                checked.append({"source": "spec", "where": json_path, "date": m.group(0)})
                if d <= HOLDOUT_MAX_DATE:
                    has_spec_date = True
                else:
                    in_sealed = SEALED_WINDOW[0] <= d <= SEALED_WINDOW[1]
                    violations.append(
                        {
                            "source": "spec",
                            "where": json_path,
                            "date": m.group(0),
                            "issue": "date > 2026-12-26%s"
                            % (" (sealed holdout window)" if in_sealed else ""),
                        }
                    )
    for label, src in script_sources.items():
        for lineno, line in _source_lines(src):
            if line.lstrip().startswith("#"):
                continue
            code = line.split("#", 1)[0]
            for m in DATE_RE.finditer(code):
                d = _parse_date(m)
                if d is None:
                    continue
                checked.append({"source": "script", "where": "%s:%d" % (label, lineno), "date": m.group(0)})
                if d > HOLDOUT_MAX_DATE:
                    in_sealed = SEALED_WINDOW[0] <= d <= SEALED_WINDOW[1]
                    violations.append(
                        {
                            "source": "script",
                            "where": "%s:%d" % (label, lineno),
                            "date": m.group(0),
                            "issue": "date > 2026-12-26%s"
                            % (" (sealed holdout window)" if in_sealed else ""),
                        }
                    )
    missing_declaration = bool(spec is not None and not has_spec_date)
    if missing_declaration:
        violations.append(
            {
                "source": "spec",
                "where": "data.max_date/split",
                "issue": "spec declares no data/split date <= 2026-12-26",
            }
        )
    ok = not violations
    max_seen = max((c["date"] for c in checked), default=None)
    return {
        "ok": ok,
        "detail": "max_date=%s checked=%d violations=%d" % (max_seen, len(checked), len(violations)),
        "details": {
            "cutoff": HOLDOUT_MAX_DATE.isoformat(),
            "sealed_window": [SEALED_WINDOW[0].isoformat(), SEALED_WINDOW[1].isoformat()],
            "max_date_seen": max_seen,
            "dates_checked": len(checked),
            "violations": violations,
        },
    }


# ---------------------------------------------------------------------------
# Protected DB / live-port seal
# ---------------------------------------------------------------------------
def _find_tokens(text: str, label: str) -> list[dict]:
    low = text.lower()
    hits = []
    for tok in PROTECTED_TOKENS:
        start = 0
        while True:
            idx = low.find(tok.lower(), start)
            if idx < 0:
                break
            lineno = text.count("\n", 0, idx) + 1
            hits.append({"token": tok, "where": "%s:%d" % (label, lineno)})
            start = idx + 1
            if len(hits) > 50:
                return hits
    return hits


def _iter_spec_strings(obj, path=()):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from _iter_spec_strings(v, path + (str(k),))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _iter_spec_strings(v, path + ("[%d]" % i,))
    elif isinstance(obj, str):
        yield ".".join(path), obj


def gate_protected_db_seal(spec: dict | None, script_sources: dict[str, str], input_paths=()) -> dict:
    hits = []
    input_issues = []
    if isinstance(spec, dict):
        for json_path, value in _iter_spec_strings(spec):
            for tok in PROTECTED_TOKENS:
                if tok.lower() in value.lower():
                    hits.append({"token": tok, "where": "spec:" + json_path})
            low = value.lower()
            for suf in PROTECTED_INPUT_SUFFIXES:
                if low.endswith(suf) or (suf + "?") in low:
                    input_issues.append({"where": "spec:" + json_path, "issue": "protected/raw DB path reference: %s" % value[:120]})
    for label, src in script_sources.items():
        hits.extend(_find_tokens(src, "script:" + label))
    for p in input_paths:
        low = str(p).lower()
        for tok in PROTECTED_TOKENS:
            if tok.lower() in low:
                hits.append({"token": tok, "where": "input:" + str(p)})
        for suf in PROTECTED_INPUT_SUFFIXES:
            if low.endswith(suf) or low.endswith(suf + "-wal") or low.endswith(suf + "-shm"):
                input_issues.append({"where": "input:" + str(p), "issue": "uploaded input must be an exported research file, not a DB: %s" % p})
    ok = not hits and not input_issues
    return {
        "ok": ok,
        "detail": "protected_hits=%d db_input_issues=%d" % (len(hits), len(input_issues)),
        "details": {"protected_hits": hits, "db_input_issues": input_issues},
    }


# ---------------------------------------------------------------------------
# Hypothesis hash deduplication
# ---------------------------------------------------------------------------
def normalize_hypothesis(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", str(text).lower()))


def hypothesis_hash(text: str) -> str:
    return hashlib.sha256(normalize_hypothesis(text).encode("utf-8")).hexdigest()


def _tokens(text: str) -> frozenset:
    return frozenset(
        w for w in re.findall(r"[a-z0-9]+", str(text).lower())
        if len(w) > 2 and w not in STOPWORDS
    )


def _jaccard(a: frozenset, b: frozenset) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / float(len(a | b))


def _load_registry(family_file, extra_paths, local_registry) -> tuple[list[dict], list[str]]:
    entries = []
    sources = []
    seen_paths = set()
    paths = []
    for p in (local_registry, family_file, *extra_paths):
        if p is None:
            continue
        rp = str(Path(p).resolve())
        if rp in seen_paths:
            continue
        seen_paths.add(rp)
        paths.append(Path(p))
    for path in paths:
        if not path.exists():
            continue
        sources.append(str(path))
        try:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for i, line in enumerate(lines, 1):
            if not line.strip():
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(rec, dict):
                continue
            texts = []
            for key in ("hypothesis", "hypothesis_text", "text"):
                v = rec.get(key)
                if isinstance(v, str) and v.strip():
                    texts.append(v)
            if not texts:
                for key in ("family", "study", "best_variant", "variant", "title", "domain"):
                    v = rec.get(key)
                    if isinstance(v, str) and v.strip():
                        texts.append(v.replace("_", " "))
            for t in texts:
                entries.append(
                    {
                        "source": "%s:%d" % (path.name, i),
                        "label": t[:140],
                        "hash": hypothesis_hash(t),
                        "tokens": _tokens(t),
                    }
                )
    return entries, sources


def _extract_hypothesis(spec: dict | None, explicit: str | None) -> tuple[str | None, str | None, str | None]:
    """Return (text, declared_hash, family)."""
    text = explicit
    declared_hash = None
    family = None
    if isinstance(spec, dict):
        h = spec.get("hypothesis")
        if isinstance(h, dict):
            if text is None and isinstance(h.get("text"), str):
                text = h["text"]
            declared_hash = h.get("hash") or h.get("hypothesis_hash")
            family = h.get("family")
        elif isinstance(h, str) and text is None:
            text = h
        if family is None:
            family = spec.get("family")
    return text, declared_hash, family


def gate_hypothesis_dedup(
    spec: dict | None,
    explicit_hypothesis: str | None,
    family_file=None,
    extra_registries=(),
    local_registry=None,
    near_threshold: float = 0.85,
) -> dict:
    text, declared_hash, family = _extract_hypothesis(spec, explicit_hypothesis)
    if not text or len(normalize_hypothesis(text).split()) < 4:
        return {
            "ok": False,
            "detail": "missing/short hypothesis (need >= 4 normalized tokens)",
            "details": {"hypothesis": text, "family": family},
        }
    norm = normalize_hypothesis(text)
    h = hypothesis_hash(text)
    tok = _tokens(text)
    issues = []
    if declared_hash and str(declared_hash).lower() != h:
        issues.append(
            {
                "issue": "declared hypothesis hash does not match canonical text hash",
                "declared": declared_hash,
                "computed": h,
            }
        )
    if family_file is None:
        family_file = DEFAULT_FAMILY_FILE
    if local_registry is None:
        local_registry = DEFAULT_LOCAL_REGISTRY
    entries, sources = _load_registry(family_file, extra_registries, local_registry)
    exact = []
    near = []
    for e in entries:
        if e["hash"] == h or normalize_hypothesis(e["label"]) == norm:
            exact.append({"source": e["source"], "label": e["label"], "hash": e["hash"]})
            continue
        if len(tok) >= 3 and len(e["tokens"]) >= 3:
            score = _jaccard(tok, e["tokens"])
            if score >= near_threshold:
                near.append(
                    {
                        "source": e["source"],
                        "label": e["label"],
                        "jaccard": round(score, 4),
                    }
                )
    near.sort(key=lambda x: -x["jaccard"])
    if exact:
        issues.append({"issue": "exact hypothesis-hash duplicate", "matches": exact[:5]})
    if near:
        issues.append({"issue": "near-duplicate hypothesis (jaccard >= %.2f)" % near_threshold, "matches": near[:5]})
    ok = not issues
    return {
        "ok": ok,
        "detail": "hash=%s registry=%d exact=%d near=%d" % (h[:12], len(entries), len(exact), len(near)),
        "details": {
            "hypothesis": text,
            "normalized": norm,
            "hash": h,
            "declared_hash": declared_hash,
            "family": family,
            "registry_size": len(entries),
            "registry_sources": sources,
            "near_threshold": near_threshold,
            "issues": issues,
        },
    }


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------
def _read_script(path: str) -> tuple[str, str]:
    p = Path(path)
    if not p.exists() or not p.is_file():
        raise PreflightInputError("script not found: %s" % path)
    data = p.read_bytes()[:MAX_SCAN_BYTES]
    return data.decode("utf-8", errors="replace"), p.name


def run_preflight(
    spec: dict | None = None,
    spec_path: str | None = None,
    scripts=(),
    input_paths=(),
    hypothesis: str | None = None,
    family_file=None,
    registries=(),
    local_registry=None,
    near_threshold: float = 0.85,
) -> dict:
    t_start = time.perf_counter()
    script_sources = {}
    script_hashes = {}
    for sp in scripts or ():
        src, name = _read_script(sp)
        script_sources[sp] = src
        script_hashes[sp] = hashlib.sha256(src.encode("utf-8")).hexdigest()[:16]
    # Collect uploaded input paths declared in the spec as well.
    declared_inputs = list(input_paths or ())
    if isinstance(spec, dict):
        data = spec.get("data")
        if isinstance(data, dict) and isinstance(data.get("inputs"), list):
            for item in data["inputs"]:
                if isinstance(item, str):
                    declared_inputs.append(item)
                elif isinstance(item, dict) and isinstance(item.get("path"), str):
                    declared_inputs.append(item["path"])
        comp = spec.get("compute")
        if isinstance(comp, dict) and isinstance(comp.get("inputs"), list):
            for item in comp["inputs"]:
                if isinstance(item, str):
                    declared_inputs.append(item)

    gate_fns = (
        ("fee_formula", lambda: gate_fee_formula(spec, script_sources)),
        ("holdout_date", lambda: gate_holdout_date(spec, script_sources)),
        ("protected_db_seal", lambda: gate_protected_db_seal(spec, script_sources, declared_inputs)),
        (
            "hypothesis_dedup",
            lambda: gate_hypothesis_dedup(
                spec,
                hypothesis,
                family_file=family_file,
                extra_registries=registries,
                local_registry=local_registry,
                near_threshold=near_threshold,
            ),
        ),
    )
    gates = {}
    for name, fn in gate_fns:
        t0 = time.perf_counter()
        try:
            res = fn()
        except Exception as exc:  # fail closed, keep deterministic detail
            res = {"ok": False, "detail": "gate error: %s: %s" % (type(exc).__name__, exc), "details": {}}
        res["ms"] = round((time.perf_counter() - t0) * 1000.0, 3)
        gates[name] = res

    fp_payload = {
        "spec": spec,
        "spec_path": spec_path,
        "script_hashes": script_hashes,
        "hypothesis": hypothesis,
    }
    fingerprint = hashlib.sha256(
        json.dumps(fp_payload, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
    ).hexdigest()
    failures = [
        {"gate": name, "detail": g.get("detail"), "details": g.get("details") if not g.get("ok") else None}
        for name, g in gates.items()
        if not g.get("ok")
    ]
    ok = not failures
    return {
        "gate_version": VERSION,
        "ok": ok,
        "verdict": "PASS" if ok else "FAIL",
        "elapsed_ms": round((time.perf_counter() - t_start) * 1000.0, 3),
        "checked_at_pt": _dt.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %Z"),
        "target": {
            "spec": spec_path,
            "scripts": list(scripts or ()),
            "hypothesis_provided": bool(hypothesis),
        },
        "fingerprint_sha256": fingerprint,
        "gates": gates,
        "failures": failures,
    }


def _record_hypothesis(spec: dict | None, explicit: str | None, registry_path: Path) -> str:
    text, _, family = _extract_hypothesis(spec, explicit)
    if not text:
        return "not recorded (no hypothesis)"
    rec = {
        "recorded_at_pt": _dt.datetime.now().astimezone().strftime("%Y-%m-%dT%H:%M:%S%z"),
        "hypothesis": text,
        "hash": hypothesis_hash(text),
        "family": family,
        "source": "preflight_gates",
    }
    registry_path.parent.mkdir(parents=True, exist_ok=True)
    with registry_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, sort_keys=True) + "\n")
    return "recorded to %s" % registry_path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Millisecond deterministic pre-flight gates")
    ap.add_argument("--spec", help="typed factory spec JSON")
    ap.add_argument("--script", action="append", default=[], help="launch script to scan (repeatable)")
    ap.add_argument("--input", action="append", default=[], help="uploaded input path to check (repeatable)")
    ap.add_argument("--hypothesis", help="hypothesis text (overrides/used without spec)")
    ap.add_argument("--family-file", default=str(DEFAULT_FAMILY_FILE), help="hypothesis_families.jsonl")
    ap.add_argument("--registry", action="append", default=[], help="extra hypothesis JSONL registry (repeatable)")
    ap.add_argument("--local-registry", default=str(DEFAULT_LOCAL_REGISTRY), help="local hash registry JSONL")
    ap.add_argument("--near-threshold", type=float, default=0.85, help="Jaccard near-duplicate threshold")
    ap.add_argument("--record", action="store_true", help="append passing hypothesis to local registry")
    ap.add_argument("--json", action="store_true", dest="as_json", help="print full JSON result")
    ap.add_argument("--out", help="write full JSON result to this path")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    if not args.spec and not args.script and not args.hypothesis:
        ap.error("provide at least --spec, --script, or --hypothesis")
    spec = None
    if args.spec:
        try:
            spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
        except FileNotFoundError:
            print("ERROR: spec not found: %s" % args.spec, file=sys.stderr)
            return 2
        except json.JSONDecodeError as exc:
            print("ERROR: spec is not valid JSON: %s" % exc, file=sys.stderr)
            return 2
    try:
        result = run_preflight(
            spec=spec,
            spec_path=args.spec,
            scripts=args.script,
            input_paths=args.input,
            hypothesis=args.hypothesis,
            family_file=args.family_file,
            registries=args.registry,
            local_registry=args.local_registry,
            near_threshold=args.near_threshold,
        )
    except PreflightInputError as exc:
        print("ERROR: %s" % exc, file=sys.stderr)
        return 2

    if args.record and result["ok"]:
        result["recorded"] = _record_hypothesis(spec, args.hypothesis, Path(args.local_registry))
    if args.out:
        Path(args.out).write_text(json.dumps(result, indent=2, sort_keys=False) + "\n", encoding="utf-8")
    if args.as_json:
        print(json.dumps(result, indent=2, sort_keys=False))
    elif not args.quiet:
        print("PREFLIGHT %s  elapsed_ms=%.3f" % (result["verdict"], result["elapsed_ms"]))
        for name, g in result["gates"].items():
            print("  [%s] %-18s %s (%s)" % ("PASS" if g.get("ok") else "FAIL", name, g.get("detail"), ("%.3fms" % g.get("ms", 0.0))))
        for fail in result["failures"]:
            print("  FAILURE %s: %s" % (fail["gate"], fail["detail"]), file=sys.stderr)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
