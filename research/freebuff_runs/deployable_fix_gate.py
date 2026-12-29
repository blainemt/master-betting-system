#!/usr/bin/env python3
"""Pass 178 (Dec 25 2026): shared DEPLOYABLE_FIX gate for Freebuff / OpenCode study JSONs.

Why
  FBQ-561 / FBQ-569 stamped DEPLOYABLE_FIX=True from a strict *historical* F1/F2 pass alone while
  KELLY_MLP_MKT lost to the Kalshi mid on F3 (ALL delta_brier +0.000011, 0 F3 calibration cells with
  delta_brier < 0 and BH q <= 0.05). SLQ-061 / FBQ-462 stamped it because CMP_GLM beat the
  continuous-Gaussian strawman B1_cont_GLM while losing to the Kalshi mid on 3 of 3 F3 series.
  Each study computed the flag in its own script; there was no shared check.

Rule (tightened)
  DEPLOYABLE_FIX may stay True only if the candidate model(s) show at least one *passing* F3
  calibration cell against the Kalshi mid / market price:
    - delta_brier (model - mid) < 0, AND
    - BH q <= 0.05 when the study reports q for that cell, AND
    - >= 15 ET dates when the study reports dates for that cell.
  It is forced to False when
    - the candidate loses to the Kalshi mid on the F3 ALL / pooled cell (delta_brier >= 0), OR
    - 0 F3 calibration cells pass against the Kalshi mid (including: no F3 vs-mid evidence at all), OR
    - the only F3 baseline the candidate beats is a non-market strawman (B1_cont_GLM / Gaussian).
  EDGE studies are reported but not changed (EDGE has its own post-fee ROI gate).

Candidate models: verdict.hist_pass_cells / gates.hist_pass model names when present; otherwise every
model that appears in the F3 vs-mid evidence.

Usage
  python3 deployable_fix_gate.py STUDY.json [STUDY2.json ...] [--json]
Exit codes: 0 = no claimed DEPLOYABLE_FIX is rejected, 1 = at least one claimed DEPLOYABLE_FIX is
rejected by the tightened gate, 2 = input error.
Read-only: never writes the study files.
"""
import json
import os
import sys

MIN_DATES = 15
MAX_Q = 0.05
STRAWMAN_BASELINES = ("B1_cont_GLM", "B1_cont", "Gauss", "Gaussian", "B1_gauss", "B1_Gaussian")
MID_BASELINES = ("B1_mid", "B1_kalshi_mid", "kalshi_mid", "mid", "B1_market", "market")


def _num(v):
    if isinstance(v, bool) or v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if f == f else None


def claimed_deployable(study):
    for key in ("verdict", "gates"):
        v = study.get(key)
        if isinstance(v, dict) and "DEPLOYABLE_FIX" in v:
            return bool(v.get("DEPLOYABLE_FIX"))
    if "DEPLOYABLE_FIX" in study:
        return bool(study.get("DEPLOYABLE_FIX"))
    return None


def candidate_models(study):
    out = []
    v = study.get("verdict")
    if isinstance(v, dict):
        for c in v.get("hist_pass_cells") or []:
            if isinstance(c, dict) and c.get("model"):
                out.append(str(c["model"]))
    g = study.get("gates")
    if isinstance(g, dict):
        for c in g.get("hist_pass") or []:
            if isinstance(c, dict) and c.get("model"):
                out.append(str(c["model"]))
    seen, res = set(), []
    for m in out:
        if m not in seen:
            seen.add(m)
            res.append(m)
    return res


def _is_all_cell(name):
    return str(name or "").upper() in ("ALL", "POOLED", "POOLED_ALL", "OVERALL")


def f3_mid_cells(study, models=None):
    """F3 calibration cells of candidate models vs the Kalshi mid / market.

    Each cell: {cell, model, delta_brier, q, dates, source}. q is the worst (max) BH q across the
    clusters reported for the same cell; delta is model - mid (negative = model better).
    """
    models = set(models or [])
    cells = {}

    def add(cell, model, delta, q, dates, source):
        if delta is None:
            return
        if models and model is not None and str(model) not in models:
            return
        key = (str(cell), str(model))
        cur = cells.get(key)
        if cur is None:
            cells[key] = {"cell": cell, "model": model, "delta_brier": delta, "q": q, "dates": dates,
                          "source": source}
            return
        if q is not None:
            cur["q"] = q if cur["q"] is None else max(cur["q"], q)
        if cur["dates"] is None and dates is not None:
            cur["dates"] = dates

    # Layout A: f3_calibration rows with base_brier (Kalshi mid) and delta_brier.
    for r in study.get("f3_calibration") or []:
        if not isinstance(r, dict):
            continue
        if "delta_brier" in r and ("base_brier" in r or "mid_brier" in r or "brier_mid" in r):
            add(r.get("cell"), r.get("model"), _num(r.get("delta_brier")), _num(r.get("bh_q")),
                _num(r.get("dates", r.get("n_days"))), "f3_calibration")

    # Layout B: tests with part == f3_calib (delta vs the Kalshi mid baseline).
    tests = study.get("tests") or []
    if isinstance(tests, dict):
        tests = list(tests.values())
    strawman_beats = []
    for t in tests:
        if not isinstance(t, dict):
            continue
        extra = t.get("extra") if isinstance(t.get("extra"), dict) else {}
        if t.get("part") == "f3_calib" and t.get("metric") == "delta_brier":
            add(t.get("cell"), t.get("model"), _num(t.get("point")), _num(t.get("bh_q", t.get("q_bh"))),
                _num(t.get("dates", t.get("n_days"))), "tests.f3_calib")
        # Layout C: score_f3 tests vs a named baseline (B1_mid = Kalshi mid, B1_cont_GLM = strawman).
        if t.get("kind") == "score_f3" and extra.get("metric", "brier") == "brier":
            base = str(extra.get("baseline") or "")
            delta = _num(t.get("delta", extra.get("delta")))
            cell = "%s|%s" % (extra.get("sport"), extra.get("stat"))
            model = None
            parts = str(t.get("id") or "").split("|")
            if len(parts) >= 4:
                model = parts[3]
            if base in MID_BASELINES:
                add(cell, model, delta, _num(t.get("q_bh", t.get("bh_q"))), _num(t.get("n_days")),
                    "tests.score_f3.B1_mid")
            elif base in STRAWMAN_BASELINES and delta is not None and delta < 0:
                strawman_beats.append({"cell": cell, "model": model, "baseline": base, "delta_brier": delta})

    # Layout D: per-series F3 summaries with brier_mid and brier_<model>.
    for sect in ("f3_calibration", "f3_summaries"):
        for r in study.get(sect) or []:
            if not isinstance(r, dict) or "brier_mid" not in r:
                continue
            mid = _num(r.get("brier_mid"))
            if mid is None:
                continue
            for k, v in r.items():
                if not k.startswith("brier_") or k in ("brier_mid",):
                    continue
                m = k[len("brier_"):]
                if m.lower().startswith(("gauss", "hurdle", "cont")):
                    bm = _num(v)
                    continue
                bm = _num(v)
                if bm is None:
                    continue
                cell = "%s|%s" % (r.get("sport"), r.get("stat"))
                add(cell, m, bm - mid, None, _num(r.get("n_days", r.get("n_dates"))), sect + ".brier_mid")
                bg = _num(r.get("brier_Gauss_GLM", r.get("brier_Gauss")))
                if bg is not None and bm < bg:
                    strawman_beats.append({"cell": cell, "model": m, "baseline": "B1_cont_GLM",
                                           "delta_brier": bm - bg})
    return list(cells.values()), strawman_beats


def _passes(c):
    if c["delta_brier"] is None or not c["delta_brier"] < 0:
        return False
    if c["q"] is not None and c["q"] > MAX_Q:
        return False
    if c["dates"] is not None and c["dates"] < MIN_DATES:
        return False
    return True


def _deploy_label_check(study, preds=None):
    import importlib.util
    try:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "label_sanity.py")
        spec = importlib.util.spec_from_file_location("_freebuff_label_sanity", path)
        ls = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ls)

        # Propagate failures recorded by the evaluators that produced this study.
        def recorded(obj, depth=0):
            if not isinstance(obj, dict) or depth > 4:
                return None
            if obj.get("label_sanity") == "FAIL" or obj.get("label_sanity_code") == "LABEL_INVERTED":
                detail = obj.get("label_check")
                if isinstance(detail, dict) and detail.get("label_sanity") == "FAIL":
                    return detail
                return {"label_sanity": "FAIL",
                        "label_sanity_code": obj.get("label_sanity_code") or "LABEL_INVERTED",
                        "promotion": "PROMOTE_BLOCKED",
                        "diagnostic": obj.get("diagnostic") or obj.get("label_diagnostic")
                        or "LABEL_INVERTED / PROMOTE_BLOCKED: study recorded a failed label-sanity check"}
            for key in ("label_check", "frozen_evaluator", "blind_recompute", "metrics", "gates", "verdict"):
                found = recorded(obj.get(key), depth + 1)
                if found is not None:
                    return found
            return None

        previous = recorded(study)
        if previous is not None:
            return previous

        if preds is None:
            for key in ("predictions", "prediction_rows"):
                if key in study and study[key] is not None:
                    preds = study[key]
                    break
        if preds is None:
            return {"label_sanity": "SKIPPED", "label_sanity_code": None,
                    "diagnostic": "label sanity not checked: no prediction rows supplied"}

        import pandas as pd
        fpath = os.path.join(os.path.dirname(os.path.abspath(__file__)), "frozen_evaluator.py")
        fspec = importlib.util.spec_from_file_location("_freebuff_frozen_for_labels", fpath)
        fe = importlib.util.module_from_spec(fspec)
        fspec.loader.exec_module(fe)
        if isinstance(preds, (str, os.PathLike)):
            df = fe.load_table(preds)
        elif isinstance(preds, pd.DataFrame):
            df = preds
        else:
            df = pd.DataFrame(preds)
        colmap = fe.resolve_columns(df)
        if "split" in colmap:
            lab = df[colmap["split"]].astype(str).str.lower().str.strip()
            if lab.isin(fe.TRAIN_LABELS).any() and lab.isin(fe.TEST_LABELS).any():
                df = df[lab.isin(fe.TEST_LABELS)]
        return ls.check_prediction_labels(df, colmap)
    except Exception as e:
        return {"label_sanity": "FAIL", "label_sanity_code": "LABEL_CHECK_ERROR",
                "promotion": "PROMOTE_BLOCKED",
                "diagnostic": "LABEL_CHECK_ERROR / PROMOTE_BLOCKED: %s: %s" % (type(e).__name__, e)}


def evaluate(study, preds=None):
    """Return dict with claimed, tightened DEPLOYABLE_FIX, reasons and the F3 evidence used."""
    res = _evaluate_f3(study)
    check = _deploy_label_check(study, preds)
    res["label_sanity"] = check["label_sanity"]
    res["label_sanity_code"] = check.get("label_sanity_code")
    res["label_check"] = check
    if check["label_sanity"] == "FAIL":
        res["DEPLOYABLE_FIX"] = False
        res["rejected"] = True
        res["result"] = "PROMOTE_BLOCKED"
        res["reasons"] = list(res["reasons"]) + [check["diagnostic"]]
    return res


def _evaluate_f3(study):
    """Return dict with claimed, tightened DEPLOYABLE_FIX, reasons and the F3 evidence used."""
    claimed = claimed_deployable(study)
    models = candidate_models(study)
    cells, straw = f3_mid_cells(study, models)
    if not cells and models:
        # candidate names did not match F3 model labels; fall back to all F3 models
        cells, straw = f3_mid_cells(study, None)
        models_used = sorted({str(c["model"]) for c in cells})
    else:
        models_used = models
    passing = [c for c in cells if _passes(c)]
    all_cells = [c for c in cells if _is_all_cell(c["cell"])]
    reasons = []
    if not cells:
        reasons.append("0 passing F3 calibration cells vs Kalshi mid (no F3 vs-mid calibration evidence found)")
    else:
        lost_all = [c for c in all_cells if c["delta_brier"] is not None and c["delta_brier"] >= 0]
        if lost_all:
            reasons.append("loses to Kalshi mid on F3 %s cell (delta_brier %s)" % (
                "/".join(sorted({str(c["cell"]) for c in lost_all})),
                ", ".join("%+.8f" % c["delta_brier"] for c in lost_all)))
        if not passing:
            reasons.append("0 passing F3 calibration cells vs Kalshi mid (need delta_brier < 0, BH q <= %.2f "
                           "when reported, >= %d ET dates when reported; %d cells checked)" % (MAX_Q, MIN_DATES, len(cells)))
        if not passing and straw:
            reasons.append("beats only non-market strawman baseline(s) %s on F3" %
                           ", ".join(sorted({s["baseline"] for s in straw})))
    evidence_ok = bool(passing) and not any(r.startswith("loses to Kalshi mid") for r in reasons)
    tightened = bool(claimed) and evidence_ok
    return {
        "claimed_DEPLOYABLE_FIX": claimed,
        "DEPLOYABLE_FIX": tightened if claimed is not None else evidence_ok,
        "rejected": bool(claimed) and not evidence_ok,
        "candidate_models": models_used,
        "f3_mid_cells_checked": len(cells),
        "f3_mid_passing_cells": [{"cell": c["cell"], "model": c["model"], "delta_brier": c["delta_brier"],
                                  "q": c["q"], "dates": c["dates"]} for c in passing],
        "strawman_beats": straw[:20],
        "reasons": reasons if (claimed or not evidence_ok) else [],
    }


def main(argv):
    as_json = "--json" in argv
    paths = []
    preds = None
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == "--preds":
            if i + 1 >= len(argv):
                print("ERROR: --preds requires a prediction file")
                return 2
            preds = argv[i + 1]
            i += 2
            continue
        if arg != "--json":
            paths.append(arg)
        i += 1
    if preds is not None and len(paths) != 1:
        print("ERROR: --preds requires exactly one study file")
        return 2
    if not paths:
        print(__doc__)
        return 2
    rc = 0
    out = []
    for p in paths:
        try:
            with open(p) as f:
                study = json.load(f)
        except Exception as e:
            print("ERROR %s: %s" % (p, e))
            return 2
        res = evaluate(study, preds=preds)
        res["study"] = os.path.basename(p)
        out.append(res)
        if res["rejected"]:
            rc = 1
        if not as_json:
            print("%s claimed_DEPLOYABLE_FIX=%s tightened_DEPLOYABLE_FIX=%s rejected=%s candidates=%s "
                  "f3_mid_cells=%d passing=%d" % (res["study"], res["claimed_DEPLOYABLE_FIX"], res["DEPLOYABLE_FIX"],
                                                 res["rejected"], res["candidate_models"], res["f3_mid_cells_checked"],
                                                 len(res["f3_mid_passing_cells"])))
            for r in res["reasons"]:
                print("  - " + r)
    if as_json:
        print(json.dumps(out, indent=2))
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
