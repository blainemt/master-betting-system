#!/usr/bin/env python3
"""Round 593 light union-membership check for the 48 eligible Dec 28 NFL YES
tickers: count membership by source and confirm the 13 residual tickers are
absent from every prior scored source."""
from __future__ import annotations

import glob
import json
from pathlib import Path

import pandas as pd

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent


def main():
    df = pd.read_csv(ROUND / "legs_dec28_qtl_nfl_yes.csv")
    resid = sorted(df["ticker"].astype(str))
    # 48 eligible YES tickers from the union-free snapshot set (preflight log)
    pre = json.load(open(ROUND / "preflight_593.json"))
    snap_files = [ROOT / "research/model_continuous/quote_time_log/log" / f for f in pre["snapshot_files_with_nfl"]]
    parts = []
    for f in snap_files:
        d = pd.read_parquet(f, columns=["snapshot_ts_utc", "game_date_pt", "ticker", "sport", "side", "ask", "model_p", "ask_valid", "pregame", "minutes_to_tip"])
        d = d[(d["game_date_pt"].astype(str) == "2026-12-28") & (d["sport"].astype(str).str.upper() == "NFL")]
        if len(d):
            parts.append(d)
    q = pd.concat(parts, ignore_index=True)
    q["side"] = q["side"].astype(str).str.lower()
    for c in ("ask", "model_p", "minutes_to_tip"):
        q[c] = pd.to_numeric(q[c], errors="coerce")
    q = q[(q["pregame"] == True) & (q["ask_valid"] == True) & (q["minutes_to_tip"] > 0)
          & (q["ask"] > 0) & (q["ask"] < 1) & (q["model_p"] > 0) & (q["model_p"] < 1)
          & (q["side"].isin(["yes", "no"]))]
    q = q.sort_values("snapshot_ts_utc").groupby(["ticker", "side"], as_index=False).tail(1)
    all_yes = sorted(set(q[q["side"] == "yes"]["ticker"].astype(str)))
    assert len(all_yes) == 48, len(all_yes)

    sources = {}
    ft = set()
    for line in open(ROOT / "research/forward_tracker/results.jsonl"):
        if '"ticker"' in line:
            try:
                ft.add(str(json.loads(line)["ticker"]))
            except Exception:
                pass
    sources["ft_results"] = ft
    ch = set()
    for line in open(ROOT / "research/strategy_lab/chalk_capture/data/settled.jsonl"):
        try:
            ch.add(str(json.loads(line)["ticker"]))
        except Exception:
            pass
    sources["chalk_settled"] = ch
    for p in sorted(glob.glob(str(ROOT / "research/model_continuous/round_*/legs*.csv"))) + \
            sorted(glob.glob(str(ROOT / "research/model_continuous/round_*/events*.csv"))):
        if "/round_593/" in p:
            continue
        try:
            dd = pd.read_csv(p)
        except Exception:
            continue
        s = set()
        for c in ("ticker", "ticker_ml", "ticker_sp"):
            if c in dd.columns:
                s |= set(dd[c].dropna().astype(str))
        if s:
            sources[p.split("/round_")[-1]] = s

    by_source = {}
    in_any = set()
    for name, s in sources.items():
        hit = [t for t in all_yes if t in s]
        if hit:
            by_source[name] = len(hit)
            in_any |= set(hit)
    resid_hits = {t: [name for name, s in sources.items() if t in s] for t in resid}
    out = {
        "eligible_yes_tickers": len(all_yes),
        "in_prior_union": len(in_any),
        "not_in_prior_union": len([t for t in all_yes if t not in in_any]),
        "by_source": by_source,
        "residual_tickers": len(resid),
        "residual_any_source_hits": {k: v for k, v in resid_hits.items() if v},
        "residual_all_zero_overlap": all(len(v) == 0 for v in resid_hits.values()),
        "residual_match_settled_csv": set(resid) == set(t for t in all_yes if t not in in_any),
    }
    (ROUND / "union_check_593.json").write_text(json.dumps(out, indent=2, sort_keys=True) + "\n")
    print(json.dumps(out, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
