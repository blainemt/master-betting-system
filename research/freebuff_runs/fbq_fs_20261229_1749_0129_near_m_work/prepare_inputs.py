#!/usr/bin/env python3
"""FBQ-FS-20261229-1749-0129 near-miss line inversion (NBA) — lightweight input prep.

Builds compact read-only inputs inside this new work directory only:
  inputs/hist_panel.parquet    historical NBA YES props (real-vig consensus_main, <= 2026-04-12)
  inputs/box_compact.parquet   NBA player-game box scores (prior-game features)
  inputs/batch19_box.parquet   Dec-2026 NBA box scores incl. 2026-12-26 actuals
  inputs/f3_panel.parquet      Dec-2026 real Kalshi NBA props, ET slate_date <= 2026-12-26
                               (18 dates; built from shared derived fbq880 panel, paired yes/no)

No SQLite databases opened. No live model files edited. Writes only under this work dir.
"""
from __future__ import annotations

import json
import re
import shutil
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
RUNS = ROOT / "research/freebuff_runs"
WORK = RUNS / "fbq_fs_20261229_1749_0129_near_m_work"
INP = WORK / "inputs"
INP.mkdir(parents=True, exist_ok=True)
CUTOFF = "2026-12-26"

SER = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}


def norm_name(s) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", " ", s)
    toks = [t for t in s.split() if t not in ("jr", "sr", "ii", "iii", "iv", "v")]
    return " ".join(toks)


def main():
    # 1) copy shared derived panels (read-only source, local snapshot copy)
    shutil.copy2(RUNS / "fbq795_work/hist_panel.parquet", INP / "hist_panel.parquet")
    shutil.copy2(RUNS / "fbq795_work/box_compact.parquet", INP / "box_compact.parquet")
    shutil.copy2(
        RUNS / "fbq_fs_20261228_1901_0033_work/inputs/batch19_box.parquet",
        INP / "batch19_box.parquet",
    )

    # 2) build F3 paired panel from shared derived fbq880 panel, cutoff <= 2026-12-26
    b = pd.read_parquet(RUNS / "fbq880_work/f3_panel.parquet")
    b = b[
        (b["sport"] == "NBA")
        & b["series"].isin(SER)
        & (b["slate_date"].astype(str).str[:10] <= CUTOFF)
    ].copy()
    b["side"] = b["side"].astype(str).str.lower()
    b["minutes_to_tip"] = pd.to_numeric(b["minutes_to_tip"], errors="coerce")
    b = b[b["minutes_to_tip"] > 0]
    b = b[b["minutes_to_tip"] <= 240.0]
    yes = b[b["side"] == "yes"].rename(
        columns={"bid": "yes_bid", "ask": "yes_ask", "mid": "mid_yes",
                 "snapshot_ts_utc": "decision_ts_utc", "game_start_utc": "game_start_ts"}
    )
    no = b[b["side"] == "no"][["ticker", "bid", "ask"]].rename(
        columns={"bid": "no_bid", "ask": "no_ask"}
    )
    d = yes.merge(no, on="ticker", how="inner")
    for c in ["yes_ask", "no_ask", "yes_bid", "no_bid", "line"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["spr_yes"] = d["yes_ask"] - d["yes_bid"]
    d["spr_no"] = d["no_ask"] - d["no_bid"]
    d = d[
        (d["yes_ask"] > 0) & (d["yes_ask"] < 1)
        & (d["no_ask"] > 0) & (d["no_ask"] < 1)
        & (d["yes_bid"] >= 0) & (d["no_bid"] >= 0)
        & (d["spr_yes"] >= 0) & (d["spr_yes"] <= 0.05 + 1e-9)
        & (d["spr_no"] >= 0) & (d["spr_no"] <= 0.05 + 1e-9)
    ].copy()
    d = d[d["line"].notna() & np.isclose((d["line"] * 2) % 2, 1)]
    d = d[d["result"].isin(["yes", "no"])].copy()
    d["y"] = (d["result"].astype(str).str.lower() == "yes").astype(float)
    d["date"] = d["slate_date"].astype(str).str[:10]
    d = d[d["date"] <= CUTOFF].copy()
    d["market"] = d["series"].map(SER)
    d["sport"] = "NBA"
    d["gid"] = d["game_id"].astype(str).str.replace(r"\.0$", "", regex=True)
    d["p_market"] = ((d["yes_bid"] + d["yes_ask"]) / 2.0 + 1.0
                     - (d["no_bid"] + d["no_ask"]) / 2.0) / 2.0
    d["mid_yes"] = (d["yes_bid"] + d["yes_ask"]) / 2.0
    d["market_width"] = ((d["spr_yes"] + d["spr_no"]) / 2.0).clip(lower=0)
    d["spread_proxy"] = np.maximum(d["spr_yes"], d["spr_no"]).clip(lower=0)
    d["fee_ceil"] = np.ceil(0.07 * d["p_market"] * (1.0 - d["p_market"]) * 100.0 - 1e-12) / 100.0
    d["season"] = "2026-27"
    d["team"] = d["team"].astype(str).replace({"None": "", "nan": ""})
    d["player"] = d["player"].astype(str).replace({"None": "", "nan": ""})
    d["injury_status"] = d["injury_status"].astype(str).replace({"None": "", "nan": ""})
    d["nn"] = d["player"].map(norm_name)

    # pid mapping via box roster (2026-27 first, then any-season fallback)
    bc = pd.read_parquet(INP / "box_compact.parquet")
    ros = bc[["season_label", "team", "pid", "nn"]].drop_duplicates()
    r26 = ros[ros["season_label"].astype(str) == "2026-27"]
    k26 = {(str(t).upper(), n): str(p) for t, p, n in
           r26[["team", "pid", "nn"]].itertuples(index=False)}
    kall = {}
    for t, p, n in ros[["team", "pid", "nn"]].itertuples(index=False):
        kall.setdefault((str(t).upper(), n), str(p))
    d["pid"] = [k26.get((str(t).upper(), n)) or kall.get((str(t).upper(), n))
                for t, n in zip(d["team"], d["nn"])]

    keep = ["ticker", "series", "market", "gid", "date", "slate_date", "line", "p_market",
            "mid_yes", "yes_ask", "no_ask", "yes_bid", "no_bid", "y", "minutes_to_tip",
            "decision_ts_utc", "game_start_ts", "team", "player", "nn", "pid",
            "injury_status", "market_width", "spread_proxy", "fee_ceil"]
    d[keep].sort_values(["date", "gid", "pid", "market", "line", "ticker"]).to_parquet(
        INP / "f3_panel.parquet", index=False
    )

    # ET slate-date consistency check
    gs = pd.to_datetime(d["game_start_ts"], utc=True, errors="coerce")
    etd = gs.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    et_mismatch = int((etd != d["date"]).sum())

    audit = {
        "cutoff": CUTOFF,
        "f3_rows": int(len(d)),
        "f3_dates": int(d["date"].nunique()),
        "f3_date_min": str(d["date"].min()),
        "f3_date_max": str(d["date"].max()),
        "f3_dates_list": sorted(d["date"].unique().tolist()),
        "f3_tickers": int(d["ticker"].nunique()),
        "f3_gids": int(d["gid"].nunique()),
        "f3_markets": d["market"].value_counts().to_dict(),
        "f3_rows_by_date": {k: int(v) for k, v in d.groupby("date").size().items()},
        "f3_pid_null": int(d["pid"].isna().sum()),
        "f3_et_date_mismatch_vs_game_start_ts": et_mismatch,
        "hist_rows": int(len(pd.read_parquet(INP / "hist_panel.parquet"))),
        "batch19_box_max_date": str(pd.read_parquet(INP / "batch19_box.parquet")["date"].astype(str).max()),
        "box_compact_max_date_2026_27": str(
            pd.read_parquet(INP / "box_compact.parquet").query("season_label == '2026-27'")["date_et"].astype(str).max()
        ),
    }
    (WORK / "input_audit.json").write_text(json.dumps(audit, indent=2))
    print(json.dumps(audit, indent=2))


if __name__ == "__main__":
    main()
