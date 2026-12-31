#!/usr/bin/env python3
"""F3 coverage audit for FBQ-FS-20261229-1942-0156 (data <= 2026-12-26, ET slate dates)."""
import glob
import json
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path("/workspace/master-betting")
WORK = ROOT / "research/freebuff_runs/fbq_fs_20261229_1942_0156_work"
files = sorted(glob.glob(str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")))
farr = "['" + "','".join(files) + "']"
con = duckdb.connect()
con.execute("SET memory_limit='256MB'; SET threads=1; SET preserve_insertion_order=false;")
con.execute("SET temp_directory='/tmp/fbq0156_cov_duck'")
q = f"""
SELECT count(*) AS rows, count(distinct ticker) AS legs, count(distinct game_key) AS gids,
 count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS et_dates,
 min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS d0,
 max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS d1
FROM read_parquet({farr}, union_by_name=True)
WHERE CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) <= DATE '2026-12-26'
"""
cutq = con.execute(q).df().iloc[0].to_dict()
con.close()

n_rows = 0
dates_cut = set()
with open(ROOT / "research/forward_tracker/results.jsonl", encoding="utf-8") as fh:
    for line in fh:
        line = line.strip()
        if not line:
            continue
        try:
            o = json.loads(line)
        except Exception:
            continue
        n_rows += 1
        ts = o.get("settled") or o.get("fetched_at")
        if ts:
            try:
                d = str(pd.Timestamp(ts).tz_convert("America/New_York").date())
                if d <= "2026-12-26":
                    dates_cut.add(d)
            except Exception:
                pass

cov = {
    "quote_time_log_files": len(files),
    "quote_time_log_le_2026_12_26": {k: (str(v) if k in ("d0", "d1") else int(v)) for k, v in cutq.items()},
    "results_jsonl_all_rows": n_rows,
    "results_jsonl_le_2026_12_26": {
        "n_rows": n_rows,
        "unique_settled_dates": len(dates_cut),
        "date_min": min(dates_cut) if dates_cut else None,
        "date_max": max(dates_cut) if dates_cut else None,
    },
    "full_f3_coverage_gate": bool(int(cutq["et_dates"]) >= 15 and int(cutq["legs"]) >= 23000
                                  and n_rows >= 23000 and len(dates_cut) >= 15),
}
json.dump(cov, open(WORK / "coverage_audit.json", "w"), indent=2, default=str)
print(json.dumps(cov, indent=2, default=str))
