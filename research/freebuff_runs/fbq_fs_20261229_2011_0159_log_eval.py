#!/usr/bin/env python3
"""FBQ-FS-20261229-2011-0159: frozen_evaluator + blind_recompute on canonical slices.

Runs frozen_evaluator.eval for each canonical OOS slice, blind_recompute on the
same slice, records sha256, then deletes the raw canonical parquet dumps per
disk hygiene (no EDGE winner; evaluation JSONs and report remain).
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pandas as pd

ROOT = Path("/workspace/master-betting")
RUN = ROOT / "research/freebuff_runs"
WORK = RUN / "fbq_fs_20261229_2011_0159_work"
CANON = WORK / "canonical"
EV = WORK / "evals"
EV.mkdir(parents=True, exist_ok=True)
STUDY = "FBQ-FS-20261229-2011-0159"
FAMILY = "prop_markets_alt_lines"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    files = sorted(CANON.glob("*.parquet"))
    summary = []
    hashes = []
    for p in files:
        name = p.stem
        out = EV / f"eval_{name}.json"
        if out.exists():
            j = json.loads(out.read_text())
            m = j.get("metrics", {})
            rc = 0
            print(f"{name} REUSE eval JSON n={m.get('n')}", flush=True)
        else:
            cmd = [
                sys.executable, str(RUN / "frozen_evaluator.py"), "eval",
                "--preds", str(p), "--study-id", STUDY, "--variant-id", name,
                "--family", FAMILY, "--status", "discard", "--liquidity", "taker",
                "--fee-series", "standard", "--stake", "dollar",
                "--out", str(out), "--bootstrap", "1000",
                "--note", f"canonical OOS slice {name} (reproduction gate only)",
            ]
            r = subprocess.run(cmd, capture_output=True, text=True)
            rc = r.returncode
            if rc != 0:
                print(f"{name} EVAL FAILED rc={rc} {r.stderr[-300:]}", flush=True)
                m = {}
            else:
                j = json.loads(out.read_text())
                m = j.get("metrics", {})
        rec = {"slice": name, "n": m.get("n"), "rc": rc} if rc == 0 else {"slice": name, "n": None, "rc": rc}
        if rc == 0:
            rec.update({
                "n": m.get("n"), "hit_rate": m.get("hit_rate"),
                "roi_post_fee": m.get("roi_post_fee"),
                "p_value_roi_post_fee_le0": m.get("p_value_roi_post_fee_le0"),
                "brier_skill_vs_market": m.get("brier_skill_vs_market"),
                "label_sanity": m.get("label_sanity"),
            })
            claims = {"n": m.get("n"), "hit_rate": m.get("hit_rate"),
                      "brier": m.get("brier"), "brier_model": m.get("brier_model"),
                      "brier_market": m.get("brier_market"),
                      "brier_skill_vs_market": m.get("brier_skill_vs_market"),
                      "log_loss": m.get("log_loss"), "ece_10bin": m.get("ece_10bin"),
                      "roi_pre_fee": m.get("roi_pre_fee"), "roi_post_fee": m.get("roi_post_fee"),
                      "study_id": STUDY, "variant_id": name}
            claims = {k: v for k, v in claims.items() if v is not None}
            cpath = EV / f"blind_claims_{name}.json"
            cpath.write_text(json.dumps(claims, indent=2) + "\n")
            print(f"{name} n={m.get('n')} hit={m.get('hit_rate'):.4f} "
                  f"roi={m.get('roi_post_fee'):.6f} label={m.get('label_sanity')}", flush=True)
            cmd2 = [
                sys.executable, str(RUN / "blind_recompute.py"),
                "--preds", str(p), "--claimed", str(cpath),
                "--tol", "0.005", "--min-n", "50", "--liquidity", "taker",
                "--fee-series", "standard", "--stake", "dollar",
                "--bootstrap", "1000", "--json",
            ]
            r2 = subprocess.run(cmd2, capture_output=True, text=True)
            try:
                bj = json.loads(r2.stdout)
            except Exception:
                bj = {"raw_stdout": r2.stdout[-2000:], "raw_stderr": r2.stderr[-1000:]}
            bj["_returncode"] = r2.returncode
            (EV / f"blind_result_{name}.json").write_text(json.dumps(bj, indent=2) + "\n")
            rec["blind_result"] = bj.get("result")
            rec["blind_reproduction_ok"] = bj.get("reproduction_ok")
            rec["blind_promotion_edge"] = bj.get("promotion_edge")
            rec["blind_n_claims_match"] = sum(1 for c in bj.get("comparisons", [])
                                              if c.get("status") == "MATCH")
            rec["blind_n_claims_diff"] = sum(1 for c in bj.get("comparisons", [])
                                             if c.get("status") == "DIFF")
            print(f"  BLIND rc={r2.returncode} result={bj.get('result')} "
                  f"repro={bj.get('reproduction_ok')} edge={bj.get('promotion_edge')}", flush=True)
        summary.append(rec)
        hashes.append(f"{sha256(p)}  {p.name}  n_rows={len(pd.read_parquet(p))}")
        p.unlink()

    pd.DataFrame(summary).to_csv(WORK / "frozen_eval_summary.csv", index=False)
    (WORK / "canonical_sha256.txt").write_text("\n".join(hashes) + "\n")
    r3 = subprocess.run([
        sys.executable, str(RUN / "frozen_evaluator.py"), "multiplicity",
        "--study-id", STUDY, "--scope", "study",
    ], capture_output=True, text=True)
    try:
        mj = json.loads(r3.stdout)
    except Exception:
        mj = {"raw": r3.stdout[-2000:], "stderr": r3.stderr[-500:], "rc": r3.returncode}
    (WORK / "multiplicity_frozen.json").write_text(json.dumps(mj, indent=2) + "\n")
    print(f"multiplicity rc={r3.returncode} rows={mj.get('rows_in_scope')} "
          f"variants_tried={mj.get('variants_tried')} counts={mj.get('status_counts')}", flush=True)


if __name__ == "__main__":
    main()
