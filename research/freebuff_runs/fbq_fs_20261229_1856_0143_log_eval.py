#!/usr/bin/env python3
"""FBQ-FS-20261229-1856-0143: official frozen_evaluator logging + blind recompute.

Logs every non-empty ALL-sport formal ROI cell (78 cells, including primary and the
near-miss ladder / inverse / walk-forward selector cells) via frozen_evaluator.py
(status=discard, taker, standard fee series, flat $1 stake). Each temporary
prediction CSV is deleted immediately after its eval/blind run (disk hygiene).
Runs blind_recompute.py on the primary canonical prediction file and saves the
result JSON. Then reads the official logged multiplicity view.

Inputs are the same read-only derived panel/games used by the analyze script.
No SQLite/DB opened; no bets/orders/APIs; no live model edits; no git commit/push.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path("/workspace/master-betting")
RUN = BASE / "research/freebuff_runs"
WORK = RUN / "fbq_fs_20261229_1856_0143_work"
STUDY = "FBQ-FS-20261229-1856-0143"
FAMILY = "matchup_dominant_side"
EVALS = WORK / "evals"
EVALS.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(RUN))
import fbq_fs_20261229_1856_0143_analyze as an  # noqa: E402

PRIMARY_VID = "model_dom_ml_yes_all_all"


def canonical_preds(d, cell):
    """Canonical frozen-evaluator prediction frame with real ask as p_market."""
    if "model_p" in d.columns and d["model_p"].notna().all():
        pmod = d["model_p"].astype(float).to_numpy()
    else:
        pmod = d["mid_side"].astype(float).to_numpy()
    return pd.DataFrame({
        "date": d["sd"].astype(str).to_numpy(),
        "outcome": d["hit"].astype(float).to_numpy(),
        "p_market": d["ask"].astype(float).to_numpy(),
        "p_model": np.clip(pmod, 1e-4, 1.0 - 1e-4),
        "game_id": d["game_key"].astype(str).to_numpy(),
        "split": "test",
    })


def main():
    p, games, panel_raw, entry = an.load_merged()
    cells = list(an.iter_cells(p)) + an.fixed_selectors(p) + an.expanding_selectors(p)
    cells = [c for c in cells
             if c["sport"] == "ALL" and c["formal"] and c["stat_name"] == "roi_post_fee" and len(c["d"]) > 0]
    # primary first for stable log ordering
    cells.sort(key=lambda c: (c["variant_id"] != PRIMARY_VID, c["family"], c["variant_id"]))
    vids = [c["variant_id"] for c in cells]
    assert len(vids) == len(set(vids)), "duplicate variant ids in ALL menu"
    assert PRIMARY_VID in vids, "primary missing from ALL menu"

    led_path = RUN / f"{STUDY}_multiple_testing_ledger.csv"
    led = pd.read_csv(led_path) if led_path.exists() else pd.DataFrame()
    pvals = {}
    if len(led):
        for vid, g in led.groupby("variant_id"):
            pv = pd.to_numeric(g["p"], errors="coerce").dropna()
            if len(pv):
                pvals[str(vid)] = float(pv.iloc[0])

    rows = []
    for cell in cells:
        vid = cell["variant_id"]
        d = cell["d"]
        preds = canonical_preds(d, cell)
        tmp = WORK / f"tmp_preds_{vid}.csv"
        preds.to_csv(tmp, index=False)
        out = EVALS / f"eval_{vid}.json"
        note = f"{cell['family']} | {cell['note']}"[:200]
        cmd = [sys.executable, str(RUN / "frozen_evaluator.py"), "eval",
               "--preds", str(tmp), "--study-id", STUDY, "--variant-id", vid,
               "--family", FAMILY, "--status", "discard", "--liquidity", "taker",
               "--fee-series", "standard", "--stake", "dollar",
               "--out", str(out), "--bootstrap", "2000", "--note", note]
        pv = pvals.get(vid)
        if pv is not None and np.isfinite(pv):
            cmd += ["--p-value", f"{pv:.10g}"]
        r = subprocess.run(cmd, capture_output=True, text=True)
        rec = {"variant_id": vid, "family": cell["family"], "side": cell["side"],
               "n": int(len(preds)), "rc": r.returncode}
        if r.returncode != 0:
            rec["stderr"] = r.stderr[-500:]
            print(f"{vid} FAILED rc={r.returncode} {r.stderr[-300:]}", flush=True)
        else:
            j = json.loads(out.read_text())
            m = j["metrics"]
            rec.update({
                "n_eval": m.get("n"), "hit_rate": m.get("hit_rate"),
                "roi_post_fee": m.get("roi_post_fee"),
                "p_value_roi_post_fee_le0": m.get("p_value_roi_post_fee_le0"),
                "brier_skill_vs_market": m.get("brier_skill_vs_market"),
                "label_sanity": m.get("label_sanity"),
                "ledger_p": pv,
            })
            print(f"{vid} n={m.get('n')} hit={m.get('hit_rate'):.4f} roi={m.get('roi_post_fee'):.6f} "
                  f"p_boot={m.get('p_value_roi_post_fee_le0')} label={m.get('label_sanity')}", flush=True)
            if vid == PRIMARY_VID:
                (RUN / f"{STUDY}_eval_primary.json").write_text(json.dumps(j, indent=2) + "\n")
                # Strip nested diagnostic blocks that blind_recompute's recursive claim
                # walker misreads as global n/brier claims; top-level metrics unchanged.
                mc = {k: v for k, v in m.items() if k not in ("calibration_bins", "label_check")}
                claims_path = EVALS / "primary_claims_metrics.json"
                claims_path.write_text(json.dumps({
                    "study_id": STUDY, "variant_id": vid,
                    "source_eval": str(out.relative_to(RUN)),
                    "note": "top-level numeric metrics copied from eval_primary.json; nested calibration_bins/label_check removed for blind_recompute",
                    "metrics": mc,
                }, indent=2) + "\n")
                cmd2 = [sys.executable, str(RUN / "blind_recompute.py"),
                        "--preds", str(tmp), "--claimed", str(claims_path),
                        "--claims-path", "metrics", "--tol", "0.005", "--min-n", "50",
                        "--liquidity", "taker", "--fee-series", "standard",
                        "--stake", "dollar", "--bootstrap", "1000", "--json"]
                r2 = subprocess.run(cmd2, capture_output=True, text=True)
                try:
                    bj = json.loads(r2.stdout)
                except Exception:
                    bj = {"raw_stdout": r2.stdout[-2000:], "rc": r2.returncode}
                bj["_returncode"] = r2.returncode
                bj["_claims_file"] = str(claims_path.relative_to(RUN))
                bj["_eval_file"] = str(out.relative_to(RUN))
                bj["_note"] = ("blind_recompute claims JSON copies all top-level metrics from eval_primary; "
                               "nested calibration_bins/label_check diagnostics stripped because the blind walker treats their nested n/brier as global claims")
                (RUN / f"{STUDY}_blind_recompute.json").write_text(json.dumps(bj, indent=2) + "\n")
                print(f"BLIND rc={r2.returncode} result={bj.get('result')} promotion_edge={bj.get('promotion_edge')} "
                      f"reproduction_ok={bj.get('reproduction_ok')} skill={bj.get('brier_skill_vs_market')}", flush=True)
        rows.append(rec)
        tmp.unlink(missing_ok=True)

    pd.DataFrame(rows).to_csv(WORK / "frozen_eval_summary.csv", index=False)

    r3 = subprocess.run([sys.executable, str(RUN / "frozen_evaluator.py"), "multiplicity",
                         "--study-id", STUDY, "--scope", "study"], capture_output=True, text=True)
    try:
        mj = json.loads(r3.stdout)
    except Exception:
        mj = {"raw": r3.stdout[-2000:], "stderr": r3.stderr[-500:], "rc": r3.returncode}
    (WORK / "multiplicity_frozen.json").write_text(json.dumps(mj, indent=2) + "\n")
    print(f"multiplicity rc={r3.returncode} rows={mj.get('rows_in_scope') or mj.get('n_rows')} "
          f"variants_tried={mj.get('variants_tried')} status_counts={mj.get('status_counts')}", flush=True)
    left = sorted(p.name for p in WORK.glob("tmp_preds_*"))
    print(f"remaining tmp preds files: {len(left)}; logged_cells={len(rows)}; failed={sum(1 for x in rows if x['rc'] != 0)}")


if __name__ == "__main__":
    main()
