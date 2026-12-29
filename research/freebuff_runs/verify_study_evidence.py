#!/usr/bin/env python3
"""Evidence-gated study verifier for Freebuff / OpenCode research studies (zero dependencies).

Usage
    python3 verify_study_evidence.py <study_dir_or_json_or_md> [--min-n 50] [--json] [--quiet]

A study may be promoted into MASTER_FINDINGS.md only if this exits 0 (PASS). "Done" means verified evidence.

What it checks
  1. Artifacts: the study has a non-empty report (.md) and/or metrics (.json). Every output file the study
     references (paths ending in .csv/.json/.parquet/.md/.txt/.log/.py/.pkl, in backticks, markdown links or
     JSON strings) must exist and be non-empty. Resolution tries: the path as given from the repo root, from
     research/freebuff_runs/, and from the study's own directory. Placeholder paths (<id>, *, {..}, YYYY) and
     URLs are skipped. CSV/JSON artifacts of the study are parsed; unparsable ones fail.
  2. Out-of-sample evidence: the report/JSON must mention out-of-sample / OOS / holdout / walk-forward /
     forward test, and at least one evaluation metric (ROI, Brier, log loss, AUC, calibration/ECE, hit rate,
     CLV, PnL, accuracy, Sharpe, RMSE/MAE) must appear.
  3. Sample size n: numeric n values are collected from JSON keys like n, n_test, n_oos, n_legs, n_games,
     sample_size, count..., from CSV columns with those names, and from report text like "n = 1,234" or
     "1,234 OOS legs". At least one n must be found.
  4. Red flags (FAIL): tiny sample (largest n found < --min-n, default 50); no OOS/holdout language; no
     metric; NaN / Inf / Infinity values in JSON, CSV or report tables; referenced artifacts missing or empty;
     a positive verdict (EDGE / DEPLOYABLE FIX / PROFITABLE) with no backing data artifact (.json/.csv/.parquet).
  Warnings (do not fail): some (not all) n values < min-n, e.g. small subgroup cells.

Exit codes: 0 PASS, 1 FAIL (missing-evidence lines are printed), 2 bad usage / path not found.
"""
import csv
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
csv.field_size_limit(min(sys.maxsize, 2**31 - 1))

REF_RE = re.compile(r"(?<![\w/])((?:[A-Za-z0-9_.\-]+/)*[A-Za-z0-9_\-]+(?:\.[A-Za-z0-9_\-]+)*\.(?:csv|json|jsonl|parquet|md|txt|log|py|pkl))\b")
PLACEHOLDER_RE = re.compile(r"[<>{}*$]|YYYY|NNN|\.\.\.")
OOS_RE = re.compile(r"out[- ]of[- ]sample|\boos\b|walk[-_]?forward|\bwf\b|hold[- ]?out|held[- ]out|walk[- ]forward|forward[- ]test|test[_ ]season|test[_ ]fold", re.I)
METRIC_RE = re.compile(r"\broi\b|brier|log[- _]?loss|logloss|\bauc\b|calibrat|\bece\b|hit[- ]rate|hit rate|\bclv\b|p&l|\bpnl\b|profit|accuracy|sharpe|\brmse\b|\bmae\b|ev\b", re.I)
N_KEY_RE = re.compile(r"^(n|n_[a-z0-9_]+|[a-z0-9_]+_n|num_[a-z0-9_]+|sample_size|samples|n_samples|count|n_obs|rows|n_rows|legs|n_legs|games|n_games)$", re.I)
N_TEXT_RES = [
    re.compile(r"\bn(?:_[a-z]+)?\s*[=:]\s*\**\s*([0-9][0-9,]*)", re.I),
    re.compile(r"\b([0-9][0-9,]{1,})\s+(?:oos\s+|out-of-sample\s+|held-out\s+|test\s+)?(?:legs|games|rows|bets|observations|samples|tickets|contracts|slips|pairs|events)\b", re.I),
    re.compile(r"sample size\s*(?:of|[=:])?\s*\**\s*([0-9][0-9,]*)", re.I),
]
BAD_TOKEN_RE = re.compile(r"(?<![A-Za-z0-9_])(?:nan|NaN|NAN|-?inf|-?Inf|-?INF|Infinity|-Infinity)(?![A-Za-z0-9_])")
POS_VERDICT_RE = re.compile(r"verdict[^\n]{0,40}?\b(EDGE|DEPLOYABLE FIX|PROFITABLE|DEPLOY)\b", re.I)
NEG_BEFORE_RE = re.compile(r"\b(NO|NOT|ZERO|WITHOUT)\s+(?:VERIFIED\s+|TRADEABLE\s+|CLEAR\s+)?$", re.I)
DATA_EXT = (".json", ".csv", ".jsonl", ".parquet", ".pkl")


def _num(s):
    try:
        return int(str(s).replace(",", ""))
    except Exception:
        return None


def collect_inputs(target):
    """Return (study_dir, primary_files list, label)."""
    if not os.path.exists(target):
        for cand in (target + ".md", target + ".json", os.path.join(HERE, target),
                     os.path.join(HERE, target + ".md"), os.path.join(HERE, target + ".json")):
            if os.path.exists(cand):
                target = cand
                break
    target = os.path.abspath(target)
    if os.path.isdir(target):
        files = sorted(os.path.join(target, f) for f in os.listdir(target)
                       if os.path.isfile(os.path.join(target, f)) and f.endswith((".md", ".json", ".csv")))
        return target, files, target
    if os.path.isfile(target):
        d = os.path.dirname(target)
        stem = os.path.splitext(os.path.basename(target))[0]
        sib = [os.path.join(d, stem + e) for e in (".md", ".json") if os.path.isfile(os.path.join(d, stem + e))]
        return d, sorted(set(sib + [target])), target
    return None, [], target


_BASENAME_INDEX = None


def _basename_index():
    """Map bare filename -> first path under research/ (built once, skips .git)."""
    global _BASENAME_INDEX
    if _BASENAME_INDEX is None:
        idx = {}
        for root, dirs, files in os.walk(os.path.join(REPO, "research")):
            dirs[:] = [d for d in dirs if d not in (".git", "__pycache__", "node_modules")]
            for f in files:
                idx.setdefault(f, os.path.join(root, f))
        _BASENAME_INDEX = idx
    return _BASENAME_INDEX


def resolve(ref, study_dir):
    if os.path.isabs(ref):
        return ref if os.path.exists(ref) else None
    for base in (REPO, os.path.join(REPO, "research"), HERE, study_dir, os.getcwd()):
        p = os.path.normpath(os.path.join(base, ref))
        if os.path.exists(p):
            return p
    if "/" not in ref:
        return _basename_index().get(ref)
    return None


def walk_json(obj, ns, bad, path="$"):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, bool):
                pass
            elif isinstance(v, (int, float)) and N_KEY_RE.match(str(k)) and float(v).is_integer() and v >= 0:
                ns.append((int(v), "json %s.%s" % (path, k)))
            walk_json(v, ns, bad, "%s.%s" % (path, k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj[:200000]):
            walk_json(v, ns, bad, "%s[%d]" % (path, i))
    elif isinstance(obj, float) and not math.isfinite(obj):
        bad.append("json %s = %r" % (path, obj))


def scan_csv(p, ns, bad, fails):
    try:
        with open(p, newline="", errors="replace") as f:
            rd = csv.reader(f)
            header = next(rd, [])
            ncols = [i for i, h in enumerate(header) if N_KEY_RE.match(h.strip())]
            rows = 0
            for row in rd:
                rows += 1
                for i, cell in enumerate(row):
                    c = cell.strip()
                    if c and BAD_TOKEN_RE.fullmatch(c):
                        if len(bad) < 50:
                            bad.append("csv %s row %d col %s = %s" % (os.path.basename(p), rows, header[i] if i < len(header) else i, c))
                    if i in ncols:
                        v = _num(c)
                        if v is None:
                            try:
                                fv = float(c)
                                v = int(fv) if fv.is_integer() else None
                            except Exception:
                                v = None
                        if v is not None and v >= 0:
                            ns.append((v, "csv %s.%s" % (os.path.basename(p), header[i])))
    except Exception as e:
        fails.append("artifact unreadable CSV %s: %s" % (p, e))


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    min_n = 50
    if "--min-n" in argv:
        try:
            min_n = int(argv[argv.index("--min-n") + 1])
            args.remove(str(min_n))
        except Exception:
            print("bad --min-n", file=sys.stderr)
            return 2
    as_json = "--json" in argv
    if len(args) != 1:
        print(__doc__)
        return 2
    study_dir, prim, label = collect_inputs(args[0])
    if study_dir is None:
        print("FAIL: path not found: %s" % args[0])
        return 2

    fails, warns, info = [], [], {}
    reports = [p for p in prim if p.endswith(".md")]
    jsons = [p for p in prim if p.endswith(".json")]
    nonempty = [p for p in prim if os.path.getsize(p) > 0]
    if not prim:
        fails.append("no study report (.md) or metrics (.json) found in %s" % label)
    for p in prim:
        if os.path.getsize(p) == 0:
            fails.append("empty study file: %s" % os.path.relpath(p, REPO))
    if not reports and not jsons:
        fails.append("no .md report or .json metrics for the study")

    text = ""
    if os.path.isdir(os.path.abspath(args[0])) or os.path.isdir(label):
        text += "\n" + "\n".join(os.path.basename(p) for p in prim)
    for p in prim:
        if p.endswith(".py"):
            continue
        try:
            if p.endswith(".csv"):
                with open(p, errors="replace") as fh:
                    text += "\n" + fh.readline()  # header names carry metric labels
            else:
                text += "\n" + open(p, errors="replace").read()
        except Exception as e:
            fails.append("cannot read %s: %s" % (p, e))

    ns, bad = [], []
    data_artifacts = set()
    parsed_json = 0
    for p in jsons:
        if os.path.getsize(p) == 0:
            continue
        try:
            walk_json(json.load(open(p)), ns, bad)
            parsed_json += 1
            data_artifacts.add(p)
        except Exception as e:
            fails.append("artifact unparsable JSON %s: %s" % (os.path.relpath(p, REPO), e))

    # referenced artifacts
    refs = set()
    for m in REF_RE.finditer(text):
        ref = m.group(1)
        if PLACEHOLDER_RE.search(ref) or "://" in ref:
            continue
        refs.add(ref)
    checked, missing = [], []
    primary_set = set(prim)
    for ref in sorted(refs):
        p = resolve(ref, study_dir)
        if p is None:
            missing.append(ref)
            continue
        if os.path.isdir(p):
            continue
        if os.path.getsize(p) == 0:
            fails.append("referenced artifact is empty: %s" % ref)
            continue
        checked.append(ref)
        if p.endswith(DATA_EXT) and p not in primary_set:
            data_artifacts.add(p)
            if p.endswith(".csv"):
                scan_csv(p, ns, bad, fails)
            elif p.endswith(".json"):
                try:
                    walk_json(json.load(open(p)), ns, bad)
                except Exception as e:
                    fails.append("artifact unparsable JSON %s: %s" % (ref, e))
    for p in prim:
        if p.endswith(".csv") and os.path.getsize(p) > 0:
            scan_csv(p, ns, bad, fails)
            data_artifacts.add(p)
    for ref in missing:
        fails.append("referenced artifact missing: %s" % ref)

    # n from report text
    for rx in N_TEXT_RES:
        for m in rx.finditer(text):
            v = _num(m.group(1))
            if v is not None:
                ns.append((v, "text '%s'" % m.group(0).strip()[:40]))

    # NaN / Inf in report text or JSON literal tokens (json.load already catches JSON NaN via walk)
    for p in reports:
        for ln, line in enumerate(open(p, errors="replace"), 1):
            if BAD_TOKEN_RE.search(line) and "|" in line or re.search(r"[=:]\s*\**(?:nan|NaN|-?inf|Infinity)\b", line):
                bad.append("report %s:%d: %s" % (os.path.basename(p), ln, line.strip()[:100]))

    oos = bool(OOS_RE.search(text))
    metric = bool(METRIC_RE.search(text))
    if not oos:
        fails.append("missing out-of-sample evidence: no out-of-sample / OOS / holdout / walk-forward language found")
    if not metric:
        fails.append("missing evaluation metric (ROI, Brier, log loss, AUC, calibration, hit rate, CLV, ...)")
    if not ns:
        fails.append("missing sample size n (no n / n_test / sample_size / 'n = ...' found)")
    else:
        max_n = max(v for v, _ in ns)
        small = [(v, src) for v, src in ns if v < min_n]
        if max_n < min_n:
            fails.append("tiny sample: largest n found is %d (< %d)" % (max_n, min_n))
        elif small:
            warns.append("%d sample-size values < %d (smallest %d, e.g. %s); largest n = %d" % (
                len(small), min_n, min(v for v, _ in small), small[0][1], max_n))
        info["max_n"] = max_n
        info["n_values_found"] = len(ns)
    if bad:
        fails.append("NaN/Inf values found (%d): %s" % (len(bad), "; ".join(bad[:8])))

    # positive verdict needs backing data artifacts
    verdicts = []
    for m in POS_VERDICT_RE.finditer(text):
        pre = text[max(0, m.start(1) - 25):m.start(1)]
        if NEG_BEFORE_RE.search(pre):
            continue
        verdicts.append(m.group(0).strip()[:60])
    if verdicts and not data_artifacts:
        fails.append("positive verdict claimed (%s) without backing data artifacts (.json/.csv/.parquet)" % verdicts[0])

    info.update({"study": os.path.relpath(label, REPO), "reports": [os.path.relpath(p, REPO) for p in reports],
                 "json": [os.path.relpath(p, REPO) for p in jsons], "referenced_ok": len(checked),
                 "referenced_missing": missing, "oos_language": oos, "metric_found": metric,
                 "data_artifacts": len(data_artifacts), "positive_verdict_claims": verdicts[:3]})
    ok = not fails
    if as_json:
        print(json.dumps({"result": "PASS" if ok else "FAIL", "failures": fails, "warnings": warns, **info}, indent=2))
    else:
        print("%s %s" % ("PASS" if ok else "FAIL", info["study"]))
        for w in warns:
            print("  WARN: " + w)
        for f in fails:
            print("  MISSING/FLAG: " + f)
        if "--quiet" not in argv:
            print("  info: " + json.dumps({k: info[k] for k in ("referenced_ok", "oos_language", "metric_found", "data_artifacts") if k in info}
                                         | ({"max_n": info["max_n"]} if "max_n" in info else {})))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
