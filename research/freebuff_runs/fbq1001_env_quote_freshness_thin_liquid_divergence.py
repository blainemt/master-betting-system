#!/usr/bin/env python3
"""FBQ-1001: Quote freshness and liquidity behind losing Kalshi-versus-book divergences.

Driver pipeline (research only; all outputs inside research/freebuff_runs/):
  build_panel -> add_features -> eval_panel -> feature_discovery_panel ->
  feature_discovery_multiseason -> h3_nfl_receiving -> f3_audit ->
  combine_ledger -> make_preds (OOS CSV + frozen_evaluator) -> build_report -> hygiene.

Verdict: NO EDGE (primary Kalshi Dec-2026 gate fails; H3 and multi-season Kalshi WF INCONCLUSIVE).
Use --report-only to rebuild report + metrics JSON from existing compact work JSONs.
Use --all (default) to rebuild from read-only shared inputs.
"""
import argparse, json, subprocess, sys
from pathlib import Path

ROOT=Path("/workspace/master-betting")
RUN=ROOT/"research/freebuff_runs"
W=RUN/"fbq1001_work"
STUDY="fbq1001_env_quote_freshness_thin_liquid_divergence"
REPORT=RUN/f"{STUDY}.md"; METRICS=RUN/f"{STUDY}.json"; PREDS=RUN/f"{STUDY}_preds.csv"

STAGES=["build_panel.py","add_features.py","eval_panel.py","feature_discovery_panel.py",
        "feature_discovery_multiseason.py","h3_nfl_receiving.py","f3_audit.py",
        "combine_ledger.py","make_preds.py","build_report.py"]

def guard():
    for path in (REPORT,METRICS):
        r=subprocess.run(["git","-C",str(ROOT),"ls-files","--error-unmatch",str(path.relative_to(ROOT))],capture_output=True,text=True)
        if r.returncode==0:
            raise SystemExit(f"NO-OVERWRITE GUARD: {path} is git-tracked; aborting")

def run(stage):
    p=W/stage
    if not p.exists(): raise SystemExit(f"missing stage script: {p}")
    print(f"[FBQ-1001] stage {stage}",flush=True)
    r=subprocess.run([sys.executable,str(p)],cwd=str(ROOT))
    if r.returncode!=0: raise SystemExit(f"stage {stage} failed rc={r.returncode}")

def hygiene():
    # Disk hygiene: no certified EDGE/DEPLOYABLE winner -> delete preds and intermediate parquets.
    verdict=json.load(open(METRICS)).get("verdict") if METRICS.exists() else None
    if verdict not in ("EDGE","DEPLOYABLE FIX"):
        if PREDS.exists():
            PREDS.unlink(); print(f"[FBQ-1001] removed {PREDS.name} (verdict {verdict})")
    for name in ["proto_panel.parquet","proto_entry.parquet","panel_filtered.parquet","panel_features.parquet"]:
        f=W/name
        if f.exists():
            f.unlink(); print(f"[FBQ-1001] removed intermediate {name}")
    for f in W.glob("_tmp_*.csv"):
        f.unlink(); print(f"[FBQ-1001] removed temp {f.name}")

def main():
    ap=argparse.ArgumentParser(description="FBQ-1001 reproducible pipeline")
    ap.add_argument("--report-only",action="store_true",help="only rebuild report + metrics JSON from compact work JSONs")
    ap.add_argument("--all",action="store_true",help="rebuild all stages from shared inputs (default)")
    args=ap.parse_args()
    guard()
    if args.report_only:
        run("build_report.py")
    else:
        for stage in STAGES: run(stage)
        hygiene()
    m=json.load(open(METRICS))
    print(f"[FBQ-1001] done verdict={m.get('verdict')} n_primary={m.get('primary',{}).get('P1_SYNC_DIVPOS',{}).get('n')} report={REPORT.name}")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
