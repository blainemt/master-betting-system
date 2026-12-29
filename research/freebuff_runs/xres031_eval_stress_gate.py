#!/usr/bin/env python3
"""Independent, read-only integrity and adversarial stress gate for research artifacts.

Standard-library only. The gate parses experiment scripts (never imports or runs
them) and reads JSON/JSONL/CSV inputs without modifying them. Generated files
are restricted to this script's directory.

Performance metrics are emitted only for ledgers whose row-level price source is
explicitly ``kalshi_ask`` or ``consensus_main``. ``translated_main_fair`` and
unspecified/fair-only prices are not eligible for an ROI or edge calculation.
Maker execution ROI is intentionally withheld; it requires a fill-conditional
shadow_quotes.db simulation with ask-crosses-bid-pretip data.
"""
from __future__ import annotations

import argparse
import ast
import csv
import datetime as _dt
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Iterable
from zoneinfo import ZoneInfo


ROOT = Path(__file__).resolve().parent
PROTECTED_DBS = ("master.db", "odds_hist.db", "pm.db", "snapshots.db")
ALLOWED_PRICE_SOURCES = {"kalshi_ask", "consensus_main"}
EXPECTED_F3_SEASONS = ("2024-25", "2025-26", "2026-27")
DEFAULT_TAKER_FEE = 0.07
DEFAULT_MAKER_FEE = 0.0175
EASTERN = ZoneInfo("America/New_York")


def _norm_key(value: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value).lower())


def _walk(obj: Any) -> Iterable[tuple[str, Any]]:
    if isinstance(obj, dict):
        for key, value in obj.items():
            yield str(key), value
            yield from _walk(value)
    elif isinstance(obj, list):
        for value in obj:
            yield from _walk(value)


def _values(obj: Any, keys: Iterable[str]) -> list[Any]:
    wanted = {_norm_key(k) for k in keys}
    return [v for k, v in _walk(obj) if _norm_key(k) in wanted]


def _first_value(obj: Any, keys: Iterable[str]) -> Any:
    values = _values(obj, keys)
    return values[0] if values else None


def _as_list(value: Any) -> list[Any]:
    if isinstance(value, (tuple, list, set)):
        return list(value)
    return [] if value is None else [value]


def _check(name: str, passed: bool | None, severity: str, reason: str,
           details: dict[str, Any] | None = None) -> dict[str, Any]:
    return {"name": name, "passed": passed, "severity": severity,
            "reason": reason, "details": details or {}}


def _constant(node: ast.AST, constants: dict[str, Any]) -> Any:
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        values = [_constant(value, constants) for value in node.elts]
        if all(value is not None for value in values):
            return values
    if isinstance(node, ast.Name):
        return constants.get(node.id)
    if isinstance(node, ast.JoinedStr):
        return "".join(str(_constant(v, constants) or "") for v in node.values)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left, right = _constant(node.left, constants), _constant(node.right, constants)
        if isinstance(left, str) and isinstance(right, str):
            return left + right
    return None


def _call_name(node: ast.AST) -> str:
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
    return ".".join(reversed(parts))


def _literal_string(node: ast.AST, constants: dict[str, Any]) -> str:
    value = _constant(node, constants)
    if isinstance(value, str):
        return value
    if isinstance(value, (tuple, list)):
        return " ".join(str(part) for part in value)
    return ""


def _read_script_ast(script_path: str | Path | None) -> tuple[str | None, ast.AST | None, str | None]:
    if not script_path:
        return None, None, "no experiment script supplied"
    path = Path(script_path)
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        return None, None, f"script unavailable: {type(exc).__name__}"
    try:
        return text, ast.parse(text, filename=str(path)), None
    except SyntaxError as exc:
        return text, None, f"script does not parse: {exc.msg} at line {exc.lineno}"


def _db_and_live_check(text: str | None, tree: ast.AST | None,
                       parse_error: str | None) -> dict[str, Any]:
    if tree is None:
        return _check("protected_db_and_live_hygiene", None, "unknown",
                       parse_error or "no experiment script supplied")

    constants: dict[str, Any] = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            value_node = node.value
            if value_node is None:
                continue
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            value = _constant(value_node, constants)
            for target in targets:
                if isinstance(target, ast.Name) and value is not None:
                    constants[target.id] = value

    findings: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        name = _call_name(node.func).lower()
        args = list(node.args)
        first = _literal_string(args[0], constants) if args else ""
        joined = " ".join([name, first] + [_literal_string(a, constants) for a in args])
        joined += " " + " ".join(
            f"{kw.arg}={_literal_string(kw.value, constants)}" for kw in node.keywords
        )
        rendered = ast.unparse(node).lower()
        lowered = f"{joined} {rendered}".lower()

        is_protected_db = any(db in lowered for db in PROTECTED_DBS)
        if is_protected_db:
            write_mode = False
            mode = None
            if name in {"open", "io.open", "pathlib.path.open", "path.open"}:
                mode_node = args[1] if len(args) > 1 else next(
                    (kw.value for kw in node.keywords if kw.arg == "mode"), None)
                mode = _constant(mode_node, constants) if mode_node else "r"
                write_mode = not (isinstance(mode, str) and all(c not in mode for c in "wax+"))
            elif name.endswith("sqlite3.connect") or name == "sqlite3.connect":
                uri = next((kw.value for kw in node.keywords if kw.arg == "uri"), None)
                uri_value = bool(_constant(uri, constants)) if uri else False
                read_uri = "mode=ro" in first.lower()
                write_mode = not (uri_value and read_uri)
                mode = "sqlite uri mode=ro" if not write_mode else "sqlite default/write-capable"
            elif "duckdb.connect" in name or name.endswith("connect") and ".duckdb" in lowered:
                # DuckDB connects read/write by default; only explicit read_only=True is safe.
                read_only = any(kw.arg in {"read_only", "read_only_mode"}
                                and _constant(kw.value, constants) is True for kw in node.keywords)
                write_mode, mode = not read_only, "read_only" if read_only else "default/write-capable"
            elif name.rsplit(".", 1)[-1] in {"write_text", "write_bytes", "unlink", "rename", "replace"}:
                write_mode, mode = True, "path mutation method"
            if write_mode:
                findings.append(f"write-capable open of protected database ({mode}) at line {node.lineno}")

        terminal = name.rsplit(".", 1)[-1]
        if re.search(r"(place|create|submit|cancel|amend|replace)_order|orders\.(create|submit|cancel)", name):
            findings.append(f"possible live order/API call {name} at line {node.lineno}")
        if terminal in {"post", "put", "patch", "delete"} and re.search(
                r"(trade|order|portfolio|exchange|kalshi).*(api|/orders|/portfolio)|/trade", lowered):
            findings.append(f"possible trading API request {name} at line {node.lineno}")
        if name in {"os.system", "os.popen", "subprocess.run", "subprocess.call", "subprocess.popen",
                    "subprocess.check_call", "subprocess.check_output"} and re.search(
                r"\bgit\s+push\b", lowered):
            findings.append(f"git push command at line {node.lineno}")

    unique = list(dict.fromkeys(findings))
    if unique:
        return _check("protected_db_and_live_hygiene", False, "critical",
                      "; ".join(unique[:12]), {"finding_count": len(unique), "findings": unique[:12]})
    return _check("protected_db_and_live_hygiene", True, "info",
                  "AST scan found no protected-DB write opens, recognized live-order calls, trading API requests, or subprocess git push.",
                  {"ast_scan": "completed", "protected_db_filenames": list(PROTECTED_DBS)})


def _split_check(artifact: Any) -> dict[str, Any]:
    train_vals = _values(artifact, ("train_seasons", "training_seasons"))
    test_vals = _values(artifact, ("test_seasons", "testing_seasons", "test_season"))
    train_seasons = sorted({str(s) for value in train_vals for s in _as_list(value)
                            if re.search(r"20\d\d-\d\d", str(s))})
    test_seasons = sorted({str(s) for value in test_vals for s in _as_list(value)
                           if re.search(r"20\d\d-\d\d", str(s))})

    overlap_values = _values(artifact, ("zero_gid_overlap", "gid_overlap", "n_gid_overlap",
                                        "date_overlap", "n_date_overlap"))
    overlap_evidence = []
    for value in overlap_values:
        if isinstance(value, bool):
            overlap_evidence.append(value)
        elif isinstance(value, (int, float)):
            overlap_evidence.append(value == 0)
    overlap_ok = bool(overlap_evidence) and all(overlap_evidence)

    distinct_dates: set[str] = set()
    for value in _values(artifact, ("dates", "train_dates", "test_dates", "date_range")):
        for item in _as_list(value):
            if isinstance(item, str) and re.match(r"^20\d\d-\d\d-\d\d", item):
                distinct_dates.add(item[:10])
    dates_span = None
    if len(distinct_dates) >= 2:
        try:
            dates = sorted(_dt.date.fromisoformat(d) for d in distinct_dates)
            dates_span = (dates[-1] - dates[0]).days
        except ValueError:
            pass
    folds = _values(artifact, ("folds", "fold_diag", "walk_forward_folds"))
    fold_count = max((len(v) for v in folds if isinstance(v, list)), default=0)
    complete_split = bool(train_seasons and test_seasons and overlap_ok)
    broad = len(test_seasons) >= 2 or (len(train_seasons) >= 2 and fold_count >= 2)
    broad = broad or (fold_count >= 2 and dates_span is not None and dates_span >= 90)

    if not train_seasons or not test_seasons:
        return _check("split_and_leakage", False, "high",
                      "explicit train_seasons and test_seasons are missing or could not be parsed.",
                      {"train_seasons": train_seasons, "test_seasons": test_seasons,
                       "zero_overlap_evidence": overlap_ok, "fold_count": fold_count})
    if not overlap_ok:
        return _check("split_and_leakage", False, "critical",
                      "zero gid/date overlap is not explicitly established, or a reported overlap is nonzero.",
                      {"train_seasons": train_seasons, "test_seasons": test_seasons,
                       "overlap_values": overlap_values, "fold_count": fold_count})
    if not broad:
        return _check("split_and_leakage", False, "high",
                      "split evidence is limited to one test season/fold or lacks evidence of multi-season coverage.",
                      {"train_seasons": train_seasons, "test_seasons": test_seasons,
                       "fold_count": fold_count, "date_span_days": dates_span})
    return _check("split_and_leakage", True, "info",
                  "explicit train/test seasons and zero-overlap evidence are present with multi-season/fold coverage.",
                  {"train_seasons": train_seasons, "test_seasons": test_seasons,
                   "fold_count": fold_count, "date_span_days": dates_span})


def _multiplicity_retention_check(artifact: Any) -> dict[str, Any]:
    n_tests_values = _values(artifact, ("n_tests", "family_size", "n_hypotheses", "n_primary_tests"))
    n_tests = max((int(v) for v in n_tests_values if isinstance(v, (int, float))), default=0)
    text_values = [str(v).lower() for k, v in _walk(artifact)
                   if _norm_key(k) in {"correction", "method", "family", "multiplicity_method"}
                   and isinstance(v, (str, list, dict))]
    correction_declared = any(any(token in s for token in ("bh", "benjamini", "holm"))
                              for s in text_values)
    correction_declared = correction_declared or any(
        _norm_key(k) in {"bhq", "qbh", "holmp", "adjustedp", "padj"}
        for k, _ in _walk(artifact))
    dropped = _values(artifact, ("dropped_failed_rows", "dropped_series", "failed_rows_dropped",
                                 "silently_dropped_rows", "n_forecasts_dropped"))
    retention = _values(artifact, ("forecast_retention", "forecast_retention_pct",
                                   "retention_rate", "retained_fraction"))
    retention_ok = any(v is True or (isinstance(v, (int, float)) and v >= 1.0)
                       for v in retention)
    dropped_ok = bool(dropped) and all((v == 0 or v is False) for v in dropped)
    if n_tests > 1 and not correction_declared:
        mult_ok, mult_reason = False, f"n_tests={n_tests} but no BH/Holm correction is explicitly recorded."
    elif n_tests > 1:
        mult_ok, mult_reason = True, f"multiple-testing correction recorded for n_tests={n_tests}."
    elif n_tests == 1:
        mult_ok, mult_reason = True, "single-test family; correction is not required."
    else:
        mult_ok, mult_reason = None, "test-family size is not explicit."

    if any(v not in (0, False) for v in dropped):
        ret_ok, ret_reason = False, f"explicit dropped-row/series count is nonzero: {dropped[:4]}"
    elif retention_ok or dropped_ok:
        ret_ok, ret_reason = True, "explicit 100% retention or zero dropped-row evidence is recorded."
    else:
        ret_ok, ret_reason = None, "100% forecast/series retention is not explicitly recorded."
    passed = False if mult_ok is False or ret_ok is False else (True if mult_ok and ret_ok else None)
    severity = "high" if passed is False else ("info" if passed else "unknown")
    return _check("multiplicity_and_survival_bias", passed, severity,
                  f"Multiplicity: {mult_reason} Retention: {ret_reason}",
                  {"n_tests": n_tests or None, "correction_declared": correction_declared,
                   "dropped_counts": dropped, "retention_values": retention})


def _fee_formula_in_script(text: str | None) -> bool:
    if not text:
        return False
    compact = re.sub(r"\s+", "", text.lower())
    patterns = (
        r"(?:np\.)?ceil\(rate\*p\*\(1(?:\.0)?-p\)\*100(?:\.0)?\)\/100(?:\.0)?",
        r"ceil\(fee_rate\*price\*\(1(?:\.0)?-price\)\*100(?:\.0)?\)\/100(?:\.0)?",
        # Common floating-point stabilization around the same cent-ceiling formula.
        r"(?:np\.)?ceil\(np\.round\(0\.(?:07|0175)\*p\*\(1\.0-p\)\*100\.0,6\)-1e-9\)\/100\.0",
    )
    return any(re.search(p, compact) for p in patterns)


def _reference_check(artifact: Any, script_text: str | None) -> dict[str, Any]:
    baseline = _first_value(artifact, ("n_baseline", "baseline_rows", "n_reference"))
    challenger = _first_value(artifact, ("n_challenger", "challenger_rows", "n_candidate"))
    if baseline is None or challenger is None:
        rows = _values(artifact, ("reproduction", "rows"))
        for value in rows:
            if isinstance(value, list) and value:
                paired = [(r.get("n_sel", r.get("selected_n")), r.get("ref_n", r.get("n")))
                          for r in value if isinstance(r, dict)]
                paired = [(a, b) for a, b in paired if isinstance(a, (int, float)) and isinstance(b, (int, float))]
                if paired:
                    baseline, challenger = [x[0] for x in paired], [x[1] for x in paired]
                    break
    row_equal = None
    row_details: Any = None
    if baseline is not None and challenger is not None:
        if isinstance(baseline, (list, tuple)) or isinstance(challenger, (list, tuple)):
            b, c = list(baseline), list(challenger)
            row_equal = len(b) == len(c) and b == c
            row_details = {"n_pairs": len(b), "all_equal": row_equal}
        else:
            row_equal = baseline == challenger
            row_details = {"n_baseline": baseline, "n_challenger": challenger}
    formula = _fee_formula_in_script(script_text)
    if not formula:
        formula_values = _values(artifact, ("kalshi_fee_formula", "fee_formula"))
        formula = any(isinstance(v, str) and "ceil" in v.lower() and "p*(1-p)" in v.replace(" ", "").lower()
                      and "100" in v for v in formula_values)
    if row_equal is False or not formula:
        passed, severity = False, "high"
    elif row_equal is True and formula:
        passed, severity = True, "info"
    else:
        passed, severity = None, "unknown"
    reasons = []
    reasons.append("baseline/challenger row count is identical" if row_equal else
                   "baseline/challenger row-count equality is absent" if row_equal is None else
                   "baseline/challenger row counts differ")
    reasons.append("exact Kalshi fee formula is evidenced" if formula else
                   "exact Kalshi fee formula is not evidenced")
    return _check("reference_integrity", passed, severity, "; ".join(reasons) + ".",
                  {"row_count_evidence": row_details, "exact_kalshi_fee_formula": formula})


def detect(artifact: Any, script_path: str | Path | None = None) -> dict[str, Any]:
    """Return deterministic Layer A checks and an aggregate pass/severity/reason."""
    text, tree, parse_error = _read_script_ast(script_path)
    checks = [
        _db_and_live_check(text, tree, parse_error),
        _split_check(artifact),
        _multiplicity_retention_check(artifact),
        _reference_check(artifact, text),
    ]
    fails = [c for c in checks if c["passed"] is False]
    unknowns = [c for c in checks if c["passed"] is None]
    if fails:
        severity = max((c["severity"] for c in fails), key=lambda s: {"critical": 4, "high": 3, "medium": 2, "low": 1, "info": 0}.get(s, 0))
        passed = False
        reason = "; ".join(f"{c['name']}: {c['reason']}" for c in fails)
    elif unknowns:
        passed, severity = None, "unknown"
        reason = "; ".join(f"{c['name']}: {c['reason']}" for c in unknowns)
    else:
        passed, severity, reason = True, "info", "All deterministic AutoFA integrity detectors passed."
    return {"passed": passed, "severity": severity, "reason": reason, "checks": checks}


def kalshi_fee(price: float, rate: float) -> float:
    """Kalshi per-contract fee, rounded up to cents: ceil(rate*p*(1-p)*100)/100."""
    return math.ceil(rate * price * (1.0 - price) * 100.0 - 1e-12) / 100.0


def load_ledger(path: str | Path) -> list[dict[str, Any]]:
    """Read JSON array/object, JSONL, or CSV ledger. SQLite is never accepted here."""
    p = Path(path)
    if p.suffix.lower() in {".db", ".sqlite", ".sqlite3", ".db-wal", ".db-shm"}:
        raise ValueError("SQLite ledgers are not accepted by --ledger; supply a derived JSON/JSONL/CSV file")
    if p.suffix.lower() == ".csv":
        with p.open("r", encoding="utf-8", newline="") as handle:
            return list(csv.DictReader(handle))
    raw = p.read_text(encoding="utf-8")
    try:
        data = json.loads(raw)
        if isinstance(data, list):
            return [r for r in data if isinstance(r, dict)]
        if isinstance(data, dict):
            for key in ("trades", "legs", "rows", "ledger", "oos_trades", "oos_legs"):
                if isinstance(data.get(key), list):
                    return [r for r in data[key] if isinstance(r, dict)]
            return [data]
    except json.JSONDecodeError:
        pass
    rows = []
    for line in raw.splitlines():
        if line.strip():
            record = json.loads(line)
            if isinstance(record, dict):
                rows.append(record)
    return rows


def _row_value(row: dict[str, Any], names: Iterable[str]) -> Any:
    normalized = {_norm_key(k): v for k, v in row.items()}
    for name in names:
        key = _norm_key(name)
        if key in normalized:
            return normalized[key]
    return None


def _number(value: Any) -> float | None:
    if isinstance(value, bool):
        return float(value)
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def _slate_date(row: dict[str, Any]) -> str | None:
    value = _row_value(row, ("slate_date", "game_date", "date"))
    if not isinstance(value, str):
        return None
    value = value.strip()
    if re.fullmatch(r"20\d\d-\d\d-\d\d", value):
        return value
    iso = value[:-1] + "+00:00" if value.endswith(("Z", "z")) else value
    try:
        instant = _dt.datetime.fromisoformat(iso)
    except ValueError:
        return None
    if instant.tzinfo is None:
        # A timestamp without an offset cannot be safely converted to an ET slate date.
        return None
    return instant.astimezone(EASTERN).date().isoformat()


def _normalize_ledger(rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    normalized = []
    rejected = {"missing_price_source": 0, "synthetic_or_unrecognized_price_source": 0,
                "invalid_price_or_outcome": 0, "missing_cluster_keys": 0}
    for row in rows:
        source = str(_row_value(row, ("price_source", "ask_source", "execution_price_source")) or "").strip().lower()
        if not source:
            rejected["missing_price_source"] += 1
            continue
        if source not in ALLOWED_PRICE_SOURCES:
            rejected["synthetic_or_unrecognized_price_source"] += 1
            continue
        if source == "consensus_main":
            price = _number(_row_value(row, ("consensus_main", "consensus_main_price", "price")))
        else:
            price = _number(_row_value(row, ("kalshi_ask", "ask", "price", "entry_price")))
        outcome = _number(_row_value(row, ("outcome", "y", "won", "hit", "label")))
        if price is None or outcome not in (0.0, 1.0) or not 0 < price < 1:
            rejected["invalid_price_or_outcome"] += 1
            continue
        date = _slate_date(row)
        game = _row_value(row, ("game_id", "gid", "event_id"))
        if date is None or game is None:
            rejected["missing_cluster_keys"] += 1
            continue
        season = _row_value(row, ("season", "test_season", "fold"))
        selected_value = _row_value(row, ("selected", "is_selected", "trade_selected", "signal"))
        if selected_value is None:
            selected = True
        elif isinstance(selected_value, bool):
            selected = selected_value
        elif _number(selected_value) is not None:
            selected = _number(selected_value) != 0
        else:
            selected = str(selected_value).strip().lower() in {"true", "yes", "selected", "signal"}
        normalized.append({"price": price, "outcome": int(outcome), "source": source,
                           "date": str(date), "game": str(game), "cluster": (str(date), str(game)),
                           "season": str(season) if season is not None else "unknown",
                           "selected": selected, "has_selection_flag": selected_value is not None})
    return normalized, {"input_rows": len(rows), "eligible_rows": len(normalized), "rejected_rows": rejected}


def _f3_coverage_check(artifact: Any, rows: list[dict[str, Any]]) -> dict[str, Any]:
    coverage = _first_value(artifact, ("dec2026_f3_coverage", "f3_coverage", "forward_f3_coverage"))
    if not isinstance(coverage, dict):
        return {"status": "not_evaluable", "passed": False,
                "reason": "explicit Dec-2026 F3 coverage metadata is missing (must document quote_time_log + results.jsonl sources, ET dates, >=15 dates, >=23k legs)."}
    date_counts = [_number(v) for k, v in _walk(coverage) if _norm_key(k) in {"ndates", "datecount", "distinctdates"}]
    leg_counts = [_number(v) for k, v in _walk(coverage) if _norm_key(k) in {"nlegs", "legsrows", "joinedlegs", "f3legs"}]
    source_text = json.dumps(coverage, ensure_ascii=True).lower()
    timezone_text = " ".join(str(v).lower() for k, v in _walk(coverage)
                              if _norm_key(k) in {"timezone", "slatetimezone", "datejoinkey", "datebasis"})
    metadata_ok = (max([n for n in date_counts if n is not None], default=0) >= 15
                   and max([n for n in leg_counts if n is not None], default=0) >= 23000
                   and "quote_time_log" in source_text and "results.jsonl" in source_text
                   and ("america/new_york" in timezone_text or "slate_date_et" in timezone_text
                        or "eastern time" in timezone_text))
    f3_rows = [r for r in rows if r["date"].startswith("2026-12-")
               and r["season"].startswith("2026-27")]
    f3_dates = {r["date"] for r in f3_rows}
    ledger_ok = len(f3_dates) >= 15 and len(f3_rows) >= 23000
    passed = metadata_ok and ledger_ok
    return {"status": "passed" if passed else "failed", "passed": passed,
            "reason": "full multi-date Dec-2026 F3 source/date/leg coverage established." if passed else
                      "F3 coverage incomplete: requires explicit quote_time_log + results.jsonl provenance, America/New_York slate dates, at least 15 dates, and at least 23,000 Dec-2026 F3 ledger rows.",
            "metadata_date_count": max([n for n in date_counts if n is not None], default=None),
            "metadata_leg_count": max([n for n in leg_counts if n is not None], default=None),
            "metadata_sources_present": {"quote_time_log": "quote_time_log" in source_text,
                                         "results.jsonl": "results.jsonl" in source_text},
            "metadata_timezone": timezone_text or None,
            "ledger_dec2026_f3_rows": len(f3_rows), "ledger_distinct_et_slate_dates": len(f3_dates)}


def _trade_net(row: dict[str, Any], fee_rate: float, slippage: float) -> tuple[float, float]:
    fee = kalshi_fee(row["price"], fee_rate) if row["source"] == "kalshi_ask" else 0.0
    cost = row["price"] + fee + slippage
    return row["outcome"] - cost, cost


def _aggregate_return(rows: list[dict[str, Any]], fee_rate: float, slippage: float) -> float | None:
    pnl = cost = 0.0
    for row in rows:
        net, invested = _trade_net(row, fee_rate, slippage)
        pnl += net
        cost += invested
    return pnl / cost if cost > 0 else None


def _percentile(values: list[float], q: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    pos = (len(ordered) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    return ordered[lo] if lo == hi else ordered[lo] * (hi - pos) + ordered[hi] * (pos - lo)


def _permutation_test(rows: list[dict[str, Any]], fee_rate: float, permutations: int,
                     seed: int) -> dict[str, Any]:
    # Shuffle labels within date/game clusters across selected and unselected
    # candidate rows. This preserves each game's outcome multiset while testing
    # whether the frozen selection mask is associated with outcomes.
    import random
    groups: dict[tuple[str, str], list[int]] = {}
    for i, row in enumerate(rows):
        groups.setdefault(row["cluster"], []).append(i)
    selected_indices = [i for i, row in enumerate(rows) if row["selected"]]
    movable_groups = [indices for indices in groups.values()
                      if any(rows[i]["selected"] for i in indices)
                      and any(not rows[i]["selected"] for i in indices)
                      and len({rows[i]["outcome"] for i in indices}) > 1]
    if not all(row["has_selection_flag"] for row in rows):
        return {"status": "not_evaluable", "reason": "ledger must retain the full OOS candidate universe and mark selected rows; trade-only rows cannot define a meaningful label-permutation null.",
                "n_clusters": len(groups)}
    if len(groups) < 20 or len(movable_groups) < 10 or not selected_indices:
        return {"status": "not_evaluable", "reason": "too few mixed selected/unselected date/game clusters for a cluster-preserving null.",
                "n_clusters": len(groups), "movable_clusters": len(movable_groups)}
    selected_rows = [rows[i] for i in selected_indices]
    observed = _aggregate_return(selected_rows, fee_rate, 0.0)
    rng = random.Random(seed)
    outcomes = [r["outcome"] for r in rows]
    selected_cost = sum(_trade_net(row, fee_rate, 0.0)[1] for row in selected_rows)
    null = []
    for _ in range(permutations):
        selected_wins = 0
        for indices in groups.values():
            if indices not in movable_groups:
                selected_wins += sum(outcomes[i] for i in indices if rows[i]["selected"])
                continue
            shuffled_labels = [outcomes[i] for i in indices]
            rng.shuffle(shuffled_labels)
            selected_wins += sum(label for i, label in zip(indices, shuffled_labels)
                                 if rows[i]["selected"])
        null.append((selected_wins - selected_cost) / selected_cost)
    p_value = (1 + sum(value >= observed for value in null)) / (len(null) + 1) if null else None
    p95 = _percentile(null, 0.95)
    passed = bool(observed is not None and p95 is not None and observed > p95 and p_value is not None and p_value < 0.05)
    return {"status": "evaluated", "n_clusters": len(groups), "movable_clusters": len(movable_groups),
            "permutations": len(null), "observed_net_return": observed,
            "null_p95": p95, "one_sided_p_value": p_value, "passed": passed,
            "cluster_method": "shuffle binary labels within date/game clusters across a frozen selected/unselected candidate mask"}


def _fee_stress(rows: list[dict[str, Any]]) -> dict[str, Any]:
    all_kalshi = [r for r in rows if r["source"] == "kalshi_ask"]
    all_consensus = [r for r in rows if r["source"] == "consensus_main"]
    kalshi = [r for r in all_kalshi if r["selected"]]
    consensus = [r for r in all_consensus if r["selected"]]
    if not kalshi:
        return {"status": "not_evaluable", "reason": "no explicitly sourced real Kalshi ask rows; synthetic/fair prices are excluded.",
                "n_consensus_main_rows": len(consensus)}
    scenarios = {}
    for label, rate in (("taker_2x_fee", 2 * DEFAULT_TAKER_FEE),
                        ("maker_2x_fee_withheld", 2 * DEFAULT_MAKER_FEE)):
        if label.startswith("maker"):
            scenarios[label] = {"status": "withheld", "reason": "maker-priced ROI requires shadow_quotes.db fill-conditional adverse-selection simulation."}
            continue
        scenarios[label] = {"status": "evaluated", "roi_no_extra_slippage": _aggregate_return(kalshi, rate, 0.0),
                            "roi_plus_1c_slippage": _aggregate_return(kalshi, rate, 0.01),
                            "roi_plus_2c_slippage": _aggregate_return(kalshi, rate, 0.02),
                            "fee_rate": rate, "fee_formula": "ceil(rate*p*(1-p)*100)/100"}
    return {"status": "evaluated", "n_kalshi_ask_rows": len(kalshi),
            "n_consensus_main_rows_reported_separately": len(consensus), "scenarios": scenarios}


def _plateau_check(artifact: Any) -> dict[str, Any]:
    value = _first_value(artifact, ("parameter_plateau", "plateau_stress", "parameter_sensitivity"))
    if not isinstance(value, dict):
        return {"status": "not_evaluable", "reason": "artifact has no precomputed OOS +/-20% parameter perturbation metrics."}
    base = _number(value.get("base_roi", value.get("base_metric")))
    perturbed = value.get("perturbed_rois", value.get("perturbed_metrics"))
    perturbations = value.get("perturbations", [])
    if base is None or base <= 0 or not isinstance(perturbed, list) or not perturbed:
        return {"status": "not_evaluable", "reason": "positive base metric and perturbed metric vector are required."}
    deltas = [_number(v) for v in perturbations if _number(v) is not None]
    has_both_sides = any(v <= -0.2 for v in deltas) and any(v >= 0.2 for v in deltas)
    metrics = [_number(v) for v in perturbed]
    metrics = [v for v in metrics if v is not None]
    if not metrics or not has_both_sides:
        return {"status": "not_evaluable", "reason": "perturbation metadata does not establish complete +/-20% coverage."}
    ratio = min(metrics) / base
    return {"status": "evaluated", "base_metric": base, "minimum_perturbed_metric": min(metrics),
            "plateau_retention_ratio": ratio, "n_perturbations": len(metrics),
            "covers_minus20_and_plus20": has_both_sides, "passed": ratio >= 0.8}


def _max_drawdown(rows: list[dict[str, Any]], fee_rate: float) -> float:
    daily: dict[str, float] = {}
    for row in rows:
        net, _ = _trade_net(row, fee_rate, 0.0)
        daily[row["date"]] = daily.get(row["date"], 0.0) + net
    equity, peak, max_dd = 0.0, 0.0, 0.0
    for day in sorted(daily):
        equity += daily[day]
        peak = max(peak, equity)
        max_dd = min(max_dd, equity - peak)
    return max_dd


def _regime_check(rows: list[dict[str, Any]]) -> dict[str, Any]:
    selected_rows = [r for r in rows if r["selected"]]
    seasons = {s: [r for r in selected_rows if r["season"] == s] for s in EXPECTED_F3_SEASONS}
    missing = [s for s, group in seasons.items() if not group]
    if missing:
        return {"status": "not_evaluable", "reason": "expected multi-regime seasons are missing from the eligible ledger.",
                "missing_seasons": missing}
    details = {}
    for season, group in seasons.items():
        # Report Kalshi asks and real-vig consensus separately; fee stress is only applied to Kalshi asks.
        detail = {}
        for source in sorted({r["source"] for r in group}):
            subset = [r for r in group if r["source"] == source]
            rate = DEFAULT_TAKER_FEE if source == "kalshi_ask" else 0.0
            roi = _aggregate_return(subset, rate, 0.0)
            dd = _max_drawdown(subset, rate)
            detail[source] = {"n": len(subset), "net_return": roi, "max_drawdown_per_contract": dd,
                              "positive": bool(roi is not None and roi > 0), "non_catastrophic_drawdown": dd > -1.0}
        details[season] = detail
    applicable = [v for season in details.values() for v in season.values()]
    passed = bool(applicable) and all(v["positive"] and v["non_catastrophic_drawdown"] for v in applicable)
    return {"status": "evaluated", "seasons": details, "catastrophic_drawdown_floor": -1.0,
            "passed": passed, "fee_note": "Kalshi taker formula on kalshi_ask; no Kalshi fee applied to consensus_main."}


def stress_suite(artifact: Any, ledger_rows: list[dict[str, Any]] | None = None,
                 permutations: int = 1000, seed: int = 31031) -> dict[str, Any]:
    """Run Layer B. Numeric return metrics require eligible row-level prices and labels."""
    result: dict[str, Any] = {"performance_claim_policy": {
        "eligible_price_sources": sorted(ALLOWED_PRICE_SOURCES),
        "excluded_sources": ["translated_main_fair", "fair", "unlabeled/unspecified"],
        "maker_roi": "withheld without shadow_quotes.db fill-conditional adverse-selection simulation"}}
    if ledger_rows is None:
        result.update({"status": "not_evaluable", "reason": "no optional OOS trade/leg ledger supplied.",
                       "permutation_test": {"status": "not_evaluable"},
                       "fee_and_slippage": {"status": "not_evaluable"},
                       "parameter_plateau": _plateau_check(artifact),
                       "multi_regime_stability": {"status": "not_evaluable"}})
        return result
    rows, counts = _normalize_ledger(ledger_rows)
    result["ledger_eligibility"] = counts
    result["full_f3_coverage"] = _f3_coverage_check(artifact, rows)
    if not result["full_f3_coverage"]["passed"]:
        result.update({"status": "not_evaluable", "reason": result["full_f3_coverage"]["reason"],
                       "permutation_test": {"status": "not_evaluable"},
                       "fee_and_slippage": {"status": "not_evaluable"},
                       "parameter_plateau": {"status": "not_evaluable"},
                       "multi_regime_stability": {"status": "not_evaluable"}})
        return result
    if not rows:
        result.update({"status": "not_evaluable", "reason": "no eligible real-vig consensus_main or real Kalshi ask rows.",
                       "permutation_test": {"status": "not_evaluable"},
                       "fee_and_slippage": _fee_stress(rows),
                       "parameter_plateau": _plateau_check(artifact),
                       "multi_regime_stability": _regime_check(rows)})
        return result
    all_kalshi = [r for r in rows if r["source"] == "kalshi_ask"]
    all_consensus = [r for r in rows if r["source"] == "consensus_main"]
    kalshi = [r for r in all_kalshi if r["selected"]]
    consensus = [r for r in all_consensus if r["selected"]]
    result["observed_net_return_by_source"] = {
        "kalshi_ask_taker": _aggregate_return(kalshi, DEFAULT_TAKER_FEE, 0.0) if kalshi else None,
        "consensus_main_no_venue_fee": _aggregate_return(consensus, 0.0, 0.0) if consensus else None,
        "n_kalshi_ask": len(kalshi), "n_consensus_main": len(consensus)}
    perm_rows = all_kalshi if all_kalshi else all_consensus
    perm_fee = DEFAULT_TAKER_FEE if all_kalshi else 0.0
    result["permutation_test"] = _permutation_test(perm_rows, perm_fee, permutations, seed)
    result["fee_and_slippage"] = _fee_stress(rows)
    result["parameter_plateau"] = _plateau_check(artifact)
    result["multi_regime_stability"] = _regime_check(rows)
    statuses = [result[k].get("status") for k in ("permutation_test", "fee_and_slippage",
                 "parameter_plateau", "multi_regime_stability")]
    result["status"] = "evaluated" if any(s == "evaluated" for s in statuses) else "not_evaluable"
    return result


def evaluate(artifact_path: str | Path, script_path: str | Path | None = None,
             ledger_path: str | Path | None = None, permutations: int = 1000,
             seed: int = 31031) -> dict[str, Any]:
    with Path(artifact_path).open("r", encoding="utf-8") as handle:
        artifact = json.load(handle)
    ledger_rows = load_ledger(ledger_path) if ledger_path else None
    return {"artifact": Path(artifact_path).name, "script": Path(script_path).name if script_path else None,
            "layer_a_integrity": detect(artifact, script_path),
            "layer_b_stress": stress_suite(artifact, ledger_rows, permutations, seed),
            "overall_gate": "FAIL" if detect(artifact, script_path)["passed"] is False else
                            "HOLD" if detect(artifact, script_path)["passed"] is None else "PASS_INTEGRITY_ONLY"}


def _study_id(name: str) -> str | None:
    match = re.search(r"(?:fbq|slq|xres|ext|ppa|gh|ess)[-_]?\d+", name, re.I)
    if not match:
        return None
    compact = re.sub(r"[-_]", "", match.group(0)).upper()
    split = re.match(r"([A-Z]+)(\d+)", compact)
    return f"{split.group(1)}-{split.group(2)}" if split else compact


def _audit_pairs(directory: Path, count: int, includes: list[str]) -> list[tuple[Path, Path]]:
    pairs = []
    for artifact in directory.glob("*.json"):
        script = artifact.with_suffix(".py")
        if script.is_file() and artifact.name != "xres031_harness_adversarial_eval_gate_stress_suite.json":
            pairs.append((max(artifact.stat().st_mtime, script.stat().st_mtime), artifact, script))
    pairs.sort(key=lambda x: (x[0], x[1].name), reverse=True)
    selected: dict[str, tuple[Path, Path]] = {a.name: (a, s) for _, a, s in pairs[:count]}
    requested = [s.lower().replace("_", "-") for s in includes]
    for _, artifact, script in pairs:
        sid = (_study_id(artifact.name) or "").lower().replace("_", "-")
        if any(sid == req or req in artifact.stem.lower().replace("_", "-") for req in requested):
            selected[artifact.name] = (artifact, script)
    return sorted(selected.values(), key=lambda pair: pair[0].name)


def _audit(directory: Path, count: int, includes: list[str]) -> dict[str, Any]:
    pairs = _audit_pairs(directory, count, includes)
    studies = []
    detector_counts: dict[str, dict[str, int]] = {}
    for artifact_path, script_path in pairs:
        try:
            with artifact_path.open("r", encoding="utf-8") as handle:
                artifact = json.load(handle)
            integrity = detect(artifact, script_path)
            stress = stress_suite(artifact, None)
            study = _first_value(artifact, ("study", "task", "id")) or _study_id(artifact_path.name)
            studies.append({"study": study, "artifact": artifact_path.name, "script": script_path.name,
                            "integrity_disposition": "PASS" if integrity["passed"] is True else
                                                    "FAIL" if integrity["passed"] is False else "HOLD",
                            "detectors": integrity["checks"],
                            "quantitative_stress_status": "NOT_EVALUABLE_NO_LEDGER",
                            "stress_gates": {k: v.get("status", "not_evaluable") for k, v in stress.items()
                                             if isinstance(v, dict) and "status" in v},
                            "overall_adversarial_status": "FAIL" if integrity["passed"] is False else "HOLD",
                            "reason": integrity["reason"]})
            for check in integrity["checks"]:
                counts = detector_counts.setdefault(check["name"], {"pass": 0, "fail": 0, "unknown": 0})
                state = "unknown" if check["passed"] is None else "pass" if check["passed"] else "fail"
                counts[state] += 1
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            studies.append({"study": _study_id(artifact_path.name), "artifact": artifact_path.name,
                            "script": script_path.name, "integrity_disposition": "HOLD",
                            "overall_adversarial_status": "HOLD",
                            "reason": f"artifact could not be parsed ({type(exc).__name__})."})
    return {"audit_scope": {"directory": str(directory), "most_recent_pairs_requested": count,
                            "explicitly_included": includes, "pairs_audited": len(studies),
                            "selection_note": "The audit includes the latest paired studies plus required named studies; older named studies are added when outside the latest-N window."},
            "detector_counts": detector_counts,
            "false_positive_rate": None, "false_negative_rate": None,
            "error_rate_note": "Historical labels of truly leaky versus genuinely structural studies are not available; FP/FN rates are therefore not statistically identifiable from artifact presence or gate outcomes.",
            "studies": studies,
            "cli_integration": [
                "After an experiment writes its result JSON, run this verifier as a separate process:",
                "python3 /workspace/master-betting/research/freebuff_runs/xres031_eval_stress_gate.py /workspace/master-betting/research/freebuff_runs/<result>.json --script /workspace/master-betting/research/freebuff_runs/<experiment>.py --output /workspace/master-betting/research/freebuff_runs/<result>_stress_gate.json",
                "For empirical stress tests, provide the full OOS candidate universe as JSON/JSONL/CSV with price_source=kalshi_ask or consensus_main, binary outcome, price, date/slate_date, game_id/gid, selected (true/false), and season. The selected flag is required for a meaningful permutation null.",
                "For any Dec-2026 F3 evaluation, the result JSON must also record dec2026_f3_coverage with n_dates>=15, n_legs>=23000, source_files containing both quote_time_log and results.jsonl, and timezone=America/New_York; raw UTC timestamps are converted to ET slate dates before clustering.",
                "Never pass translated_main_fair/fair-only prices for performance metrics. Maker ROI requires a separate fill-conditional shadow_quotes.db simulation and is withheld by this harness."],
            "interpretation": "HOLD means missing evidence, not a clean study. PASS_INTEGRITY_ONLY does not assert an edge or survival of quantitative stress gates."}


def _ensure_output_in_root(path: str | Path) -> Path:
    candidate = Path(path)
    if not candidate.is_absolute():
        candidate = ROOT / candidate
    resolved = candidate.resolve()
    if resolved.parent != ROOT:
        raise ValueError(f"output must be directly inside {ROOT}")
    return resolved


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact", nargs="?", help="result JSON to evaluate (read-only)")
    parser.add_argument("--script", help="experiment .py to AST-scan; never executed")
    parser.add_argument("--ledger", help="optional derived OOS JSON/JSONL/CSV ledger (read-only)")
    parser.add_argument("--permutations", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=31031)
    parser.add_argument("--output", help="write result JSON directly inside research/freebuff_runs/")
    parser.add_argument("--audit-directory", help="audit paired JSON/.py files in this directory (nonrecursive)")
    parser.add_argument("--audit-count", type=int, default=10,
                        help="number of most recent pairs to include before required named studies")
    parser.add_argument("--include-study", action="append", default=[],
                        help="study identifier or filename fragment to add to audit")
    parser.add_argument("--audit-json", default="xres031_harness_adversarial_eval_gate_stress_suite.json")
    parser.add_argument("--audit-markdown", default="xres031_harness_adversarial_eval_gate_stress_suite.md")
    args = parser.parse_args(argv)

    try:
        if args.audit_directory:
            directory = Path(args.audit_directory).resolve()
            if directory != ROOT:
                raise ValueError(f"audit inputs must be directly under {ROOT}")
            includes = args.include_study or ["FBQ-370", "FBQ-371", "FBQ-335"]
            report = _audit(directory, args.audit_count, includes)
            json_path = _ensure_output_in_root(args.audit_json)
            md_path = _ensure_output_in_root(args.audit_markdown)
            json_path.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
            lines = ["# XRES-031 Adversarial Eval & Stress-Gate Retrospective Audit", "",
                     f"- Paired studies audited: **{report['audit_scope']['pairs_audited']}**",
                     f"- Latest paired studies requested: **{args.audit_count}**; required named studies added if outside that window.",
                     "- Quantitative OOS stress runs: **not evaluated** in this retrospective because no separate eligible OOS trade/leg ledgers were supplied.",
                     "- False-positive / false-negative rates: **not estimable**; there is no independent historical truth-label set.",
                     "- Result JSON: `" + json_path.name + "`", "",
                     "## Historical scorecard", "",
                     "| Study | Integrity | Quantitative stress | Disposition | Key reason |",
                     "|---|---|---|---|---|"]
            for study in report["studies"]:
                reason = re.sub(r"\s+", " ", study["reason"]).replace("|", "\\|")
                lines.append(f"| {study.get('study') or study['artifact']} | {study['integrity_disposition']} | NOT EVALUABLE | {study['overall_adversarial_status']} | {reason[:260]} |")
            lines += ["", "## Detector results", "", "Counts are descriptive gate outcomes, not FP/FN rates.", "",
                      "| Detector | Pass | Fail | Unknown |", "|---|---:|---:|---:|"]
            for name, counts in sorted(report["detector_counts"].items()):
                lines.append(f"| {name} | {counts['pass']} | {counts['fail']} | {counts['unknown']} |")
            lines += ["", "## CLI integration", ""] + [f"{i+1}. {item}" for i, item in enumerate(report["cli_integration"])]
            lines += ["", "## Gate semantics", "", report["interpretation"], "",
                      "Price eligibility is explicit: `translated_main_fair`, fair-only, and unspecified prices never produce ROI/edge metrics. Kalshi fee stress uses `ceil(rate*p*(1-p)*100)/100`. Maker-priced ROI remains withheld until a fill-conditional adverse-selection simulation is supplied.", ""]
            md_path.write_text("\n".join(lines), encoding="utf-8")
            print(json.dumps({"audit_json": json_path.name, "audit_markdown": md_path.name,
                              "pairs_audited": report["audit_scope"]["pairs_audited"],
                              "detector_counts": report["detector_counts"]}, indent=2))
            return 0

        if not args.artifact:
            parser.error("provide an artifact JSON or --audit-directory")
        result = evaluate(args.artifact, args.script, args.ledger, args.permutations, args.seed)
        if args.output:
            output = _ensure_output_in_root(args.output)
            output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        print(json.dumps(result, indent=2, allow_nan=False))
        return 0 if result["overall_gate"] != "FAIL" else 2
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"xres031 gate error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
