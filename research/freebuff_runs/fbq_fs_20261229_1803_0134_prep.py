#!/usr/bin/env python3
"""FBQ-FS-20261229-1803-0134 (other_research; focus ALL): prep.

Cross-sport (NBA/NFL/NHL) player-prop near-miss line inversion and inverse-side
walk-forward study. Lightweight local prep only: copies already-derived compact
parquet inputs into the study work dir, checks F3 multi-date coverage, and writes
coverage_audit.json + meta.json.

Research only. Read-only derived inputs; no SQLite opened; no bets/APIs; no git
commit/push; no live model edits. All data used <= 2026-12-26. All new files are
inside research/freebuff_runs/.
"""
from __future__ import annotations

import glob
import json
import shutil
import time
from pathlib import Path

import pandas as pd

ROOT = Path("/workspace/master-betting")
FR = ROOT / "research" / "freebuff_runs"
WORK = FR / "fbq_fs_20261229_1803_0134_work"
INP = WORK / "inputs"
INP.mkdir(parents=True, exist_ok=True)

MAX_DATE = "2026-12-26"
T0 = time.time()


def log(msg: str) -> None:
    print(f"[{time.time() - T0:6.1f}s] {msg}", flush=True)


def copy_input(src: Path, name: str) -> dict:
    dst = INP / name
    if not dst.exists():
        shutil.copy2(src, dst)
    n_rows = None
    cols = None
    try:
        d = pd.read_parquet(dst)
        n_rows = int(len(d))
        cols = list(d.columns)
    except Exception:
        pass
    return {"src": str(src), "dst": str(dst), "rows": n_rows, "cols": cols}


def main() -> None:
    copies = {}
    srcs = {
        "hist_alt_panel.parquet": FR / "fbq_fs_20261228_1935_0039_work/inputs/hist_alt_panel.parquet",
        "f3_alt_panel.parquet": FR / "fbq_fs_20261228_1935_0039_work/inputs/f3_alt_panel.parquet",
        "box_compact.parquet": FR / "fbq_fs_20261228_0809_0009_work/inputs/box_compact.parquet",
        "batch19_box.parquet": FR / "fbq_fs_20261228_0809_0009_work/inputs/batch19_box.parquet",
        "nhl_box_player_games.parquet": ROOT / "research/runpod_gpu/batch19_build/data/nhl_box_player_games.parquet",
    }
    for name, src in srcs.items():
        copies[name] = copy_input(src, name)
        log(f"input {name}: rows={copies[name]['rows']} src={src}")

    # ---- F3 multi-date coverage audit (quote_time_log + results.jsonl) ----
    # Reuse the exact CoS-064 definitions; filter ET slate dates to Dec 3-26, 2026.
    quote_files = sorted(glob.glob(str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")))
    qcov = {}
    try:
        import duckdb

        farr = "[" + ",".join("'" + p.replace("'", "''") + "'" for p in quote_files) + "]"
        con = duckdb.connect(config={"memory_limit": "300MB", "threads": 1})
        q = con.execute(f"""
          SELECT COUNT(*) rows, COUNT(DISTINCT ticker) legs,
                 COUNT(DISTINCT CAST(timezone('America/New_York',
                     CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
                 MIN(CAST(timezone('America/New_York',
                     CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
                 MAX(CAST(timezone('America/New_York',
                     CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
          FROM read_parquet({farr}, union_by_name=true)
          WHERE pregame
            AND CAST(timezone('America/New_York',
                    CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)
                BETWEEN DATE '2026-12-03' AND DATE '2026-12-26'
        """).fetchdf().iloc[0].to_dict()
        con.close()
        qcov = {k: (str(v) if k in ("d0", "d1") else int(v)) for k, v in q.items()}
    except Exception as e:  # pragma: no cover
        qcov = {"error": str(e)}

    res_rows = 0
    dec = 0
    dts = set()
    tickers = set()
    with open(ROOT / "research/forward_tracker/results.jsonl") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            res_rows += 1
            if o.get("status") == "finalized" and o.get("result") in ("yes", "no"):
                t = str(o.get("ticker", ""))
                s = str(o.get("settled", ""))
                if s.startswith("2026-12") and s[:10] <= MAX_DATE:
                    dec += 1
                    dts.add(s[:10])
                    tickers.add(t)
    res_summary = {
        "results_rows": res_rows,
        "dec2026_finalized_le_2026-12-26": dec,
        "settled_dates": len(dts),
        "unique_tickers": len(tickers),
        "date_min": min(dts) if dts else None,
        "date_max": max(dts) if dts else None,
    }

    f3 = pd.read_parquet(INP / "f3_alt_panel.parquet")
    f3["date"] = f3["date"].astype(str)
    f3m = f3[f3["rung_bucket"] == "main"]
    f3_block = {
        "rows_all_rungs": int(len(f3)),
        "rows_main": int(len(f3m)),
        "tickers": int(f3["ticker"].nunique()),
        "et_dates": int(f3["date"].nunique()),
        "date_min": str(f3["date"].min()),
        "date_max": str(f3["date"].max()),
        "games": int(f3["game_id"].nunique()),
        "by_sport_market": {f"{k[0]}|{k[1]}": int(v) for k, v in f3.groupby(["sport", "market"]).size().items()},
        "main_by_sport_market": {f"{k[0]}|{k[1]}": int(v) for k, v in f3m.groupby(["sport", "market"]).size().items()},
        "date_definition": "game_start_utc converted to America/New_York slate_date before grouping",
    }
    h = pd.read_parquet(INP / "hist_alt_panel.parquet")
    h["date"] = h["date"].astype(str)
    hm = h[h["rung_bucket"] == "main"]
    hist_block = {
        "rows_all_rungs": int(len(h)),
        "rows_main": int(len(hm)),
        "date_min": str(h["date"].min()),
        "date_max": str(h["date"].max()),
        "main_by_sport_market": {f"{k[0]}|{k[1]}": int(v) for k, v in hm.groupby(["sport", "market"]).size().items()},
        "main_by_season": {str(k): int(v) for k, v in hm["season"].value_counts().items()},
        "fair_eq_ask_rate": float((hm["fair_yes"] - hm["ask_yes"]).abs().lt(1e-6).mean()),
    }

    cov = {
        "study_id": "FBQ-FS-20261229-1803-0134",
        "family": "other_research",
        "max_date_used": MAX_DATE,
        "quote_time_log": {"quote_files": len(quote_files), **qcov},
        "results_jsonl": res_summary,
        "multi_date_gate_15dates_23klegs": bool(
            qcov.get("et_dates", 0) >= 15 and qcov.get("legs", 0) >= 23000
            and res_summary["dec2026_finalized_le_2026-12-26"] >= 23000
        ),
        "f3_prop_panel": f3_block,
        "hist_prop_panel": hist_block,
        "inputs_copied": copies,
    }
    (INP / "coverage_audit.json").write_text(json.dumps(cov, indent=2))
    meta = {
        "study_id": "FBQ-FS-20261229-1803-0134",
        "family": "other_research",
        "focus_sport": "ALL",
        "objective": "Cross-sport (NBA/NFL/NHL) player-prop near-miss line inversion and inverse-side walk-forward test",
        "max_date_used": MAX_DATE,
        "inputs": copies,
    }
    (INP / "meta.json").write_text(json.dumps(meta, indent=2))
    log(f"coverage gate={cov['multi_date_gate_15dates_23klegs']} qcov={qcov} res={res_summary}")
    log(f"f3 main={f3_block['rows_main']} dates={f3_block['et_dates']} hist main={hist_block['rows_main']}")


if __name__ == "__main__":
    main()
