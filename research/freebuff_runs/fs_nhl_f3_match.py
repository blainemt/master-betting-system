#!/usr/bin/env python3
"""FS-NHL helper: match Dec-2026 Kalshi prop nodes and real ticket legs to box/panel.

All inputs read-only from research/freebuff_runs/fs_nhl_work/. ET slate dates are explicit.
Outputs: f3_matched.parquet, sidecar_matched.parquet, real_bets_matched.parquet, match_coverage.json
"""
from __future__ import annotations

import json
import os
import re
import unicodedata

import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
WORK = os.path.join(HERE, "fs_nhl_work")


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode("ascii")
    s = s.lower().replace("-", " ").replace("'", "").replace(".", " ")
    s = re.sub(r"\s+", " ", s).strip()
    return s


def name_parts(full):
    toks = norm_name(full).split()
    while len(toks) > 1 and toks[-1] in ("jr", "sr", "ii", "iii", "iv"):
        toks = toks[:-1]
    if not toks:
        return "", ""
    return toks[0][:1], toks[-1]


def main():
    fb = pd.read_parquet(os.path.join(WORK, "box_players.parquet"))
    fb["pid"] = fb["pid"].astype(str)
    fb["gid"] = fb["gid"].astype(str)
    panel = pd.read_parquet(os.path.join(WORK, "panel.parquet"))
    panel["gid"] = panel["gid"].astype(str)
    panel["pid"] = panel["pid"].astype(str)
    fcols = [c for c in panel.columns if c not in ("date_et", "season", "team", "opp")]
    # box lookup unique key
    bkey = fb.drop_duplicates(["slate_date_et", "team", "first_initial", "last_name"])[
        ["gid", "slate_date_et", "team", "first_initial", "last_name", "opp", "home", "pid", "name_box", "position",
         "position_group", "goals", "assists", "points", "sog", "toi_min", "shifts", "pp_goals"]
    ].copy()

    cov = {}

    # ---- F3 KXNHLPTS nodes ----
    f3 = pd.read_parquet(os.path.join(WORK, "f3_nhl.parquet"))
    raw_nodes = len(f3)
    f3 = f3[f3["result"].isin(["yes", "no"])].copy()
    f3["hit"] = (f3["result"] == f3["side"].astype(str).str.lower()).astype(float)
    f3["first_initial"] = f3["player"].map(lambda s: name_parts(s)[0])
    f3["last_name"] = f3["player"].map(lambda s: name_parts(s)[1])
    m = f3.merge(bkey, on=["slate_date_et", "team", "first_initial", "last_name"], how="left")
    box_matched = m["pid"].notna()
    # outcome agreement where box matched
    out_from_box = m["points"]
    # Kalshi YES wins if points >= floor(line)+1
    calc_yes = out_from_box >= (np.floor(pd.to_numeric(m["line"], errors="coerce")) + 1)
    agree = np.where(box_matched, (calc_yes == (m["result"].astype(str).str.lower() == "yes")), np.nan)
    # join panel features/outcome
    mp = m.merge(
        panel[["gid", "pid"] + [c for c in fcols if c not in ("gid", "pid", "y_goals", "y_assists", "y_points", "y_sog")]].rename(columns={"team": "team_panel", "opp": "opp_panel"}),
        on=["gid", "pid"], how="left",
    )
    panel_matched = mp["y_points"].notna() if "y_points" in mp.columns else pd.Series(False, index=mp.index)
    # If y_points excluded above, merge it explicitly
    mp2 = mp.merge(panel[["gid", "pid", "y_goals", "y_assists", "y_points", "y_sog"]],
                   on=["gid", "pid"], how="left", suffixes=("", "_panel"))
    ycol = "y_points_panel" if "y_points_panel" in mp2.columns else "y_points"
    mp2["panel_points"] = mp2[ycol]
    mp2["panel_matched"] = mp2["panel_points"].notna()
    # agreement panel vs box and vs Kalshi
    mp2["panel_box_agree"] = np.where(mp2["panel_matched"] & mp2["pid"].notna(), mp2["panel_points"] == mp2["points"], np.nan)
    yes_from_panel = mp2["panel_points"] >= (np.floor(pd.to_numeric(mp2["line"], errors="coerce")) + 1)
    mp2["panel_kalshi_agree"] = np.where(mp2["panel_matched"], yes_from_panel == (mp2["result"].astype(str).str.lower() == "yes"), np.nan)
    mp2["slate_date"] = mp2["slate_date_et"]
    mp2.to_parquet(os.path.join(WORK, "f3_matched.parquet"), index=False)
    cov["f3"] = {
        "raw_nodes": int(raw_nodes),
        "valid_result_nodes": int(len(f3)),
        "tickers": int(f3["ticker"].nunique()),
        "et_dates": int(f3["slate_date_et"].nunique()),
        "et_min": str(f3["slate_date_et"].min()),
        "et_max": str(f3["slate_date_et"].max()),
        "box_matched_nodes": int(box_matched.sum()),
        "box_match_rate": round(float(box_matched.mean()), 4),
        "box_result_agreement": round(float(np.nanmean(agree)), 4) if np.isfinite(agree).any() else None,
        "panel_matched_nodes": int(mp2["panel_matched"].sum()),
        "panel_match_rate": round(float(mp2["panel_matched"].mean()), 4),
        "panel_box_agreement": round(float(np.nanmean(mp2["panel_box_agree"])), 4) if mp2["panel_box_agree"].notna().any() else None,
        "panel_kalshi_agreement": round(float(np.nanmean(mp2["panel_kalshi_agree"])), 4) if mp2["panel_kalshi_agree"].notna().any() else None,
        "by_side": {str(k): int(v) for k, v in f3["side"].value_counts().items()},
        "by_line": {str(k): int(v) for k, v in f3["line"].value_counts().sort_index().items()},
        "by_date": {str(k): int(v) for k, v in f3["slate_date_et"].value_counts().sort_index().items()},
        "panel_matched_by_date": {str(k): int(v) for k, v in mp2.loc[mp2["panel_matched"], "slate_date_et"].value_counts().sort_index().items()},
        "ask_summary": {str(k): round(float(v), 4) for k, v in pd.to_numeric(f3["ask"], errors="coerce").describe().items()},
    }

    # ---- sidecar ----
    sc = pd.read_parquet(os.path.join(WORK, "sidecar_nhl.parquet"))
    sc = sc[sc["result"].isin(["yes", "no"])].copy() if "result" in sc.columns else sc
    if len(sc):
        fmeta = pd.read_parquet(os.path.join(WORK, "f3_nhl.parquet"))[
            ["ticker", "side", "player", "team", "line", "slate_date_et"]
        ].drop_duplicates(["ticker", "side"])
        sc = sc.merge(fmeta, on=["ticker", "side"], how="left")
        sc["first_initial"] = sc["player"].map(lambda s: name_parts(s)[0] if pd.notna(s) else "")
        sc["last_name"] = sc["player"].map(lambda s: name_parts(s)[1] if pd.notna(s) else "")
        sc["hit"] = (sc["result"] == sc["side"].astype(str).str.lower()).astype(float)
        sm = sc.merge(bkey[["gid", "slate_date_et", "team", "first_initial", "last_name", "pid", "points"]],
                      on=["slate_date_et", "team", "first_initial", "last_name"], how="left")
        sm = sm.merge(panel[["gid", "pid", "y_points"]], on=["gid", "pid"], how="left")
        sm.to_parquet(os.path.join(WORK, "sidecar_matched.parquet"), index=False)
        cov["sidecar"] = {
            "nodes": int(len(sc)),
            "tickers": int(sc["ticker"].nunique()),
            "et_dates": int(sc["tip_et"].nunique()),
            "box_matched": int(sm["pid"].notna().sum()),
            "panel_matched": int(sm["y_points"].notna().sum()),
            "with_result": int(sc["result"].notna().sum()),
        }

    # ---- real ticket legs ----
    rb = pd.read_parquet(os.path.join(WORK, "real_bets_nhl.parquet"))
    rbm = rb.merge(
        bkey[["gid", "slate_date_et", "team", "first_initial", "last_name", "pid", "points"]].rename(columns={"slate_date_et": "date_et"}),
        on=["date_et", "team", "first_initial", "last_name"], how="left",
    )
    # fallback: match ignoring team if unmatched (but same date/name may be unique)
    miss = rbm["pid"].isna()
    if miss.any():
        b2 = bkey[["gid", "slate_date_et", "team", "first_initial", "last_name", "pid", "points"]].rename(
            columns={"slate_date_et": "date_et", "team": "team_box", "pid": "pid2", "points": "points2", "gid": "gid2"})
        r2 = rb[miss].merge(b2, on=["date_et", "first_initial", "last_name"], how="left")
        r2 = r2.drop_duplicates(["ticker", "side"])
        for c in ["gid", "pid", "points", "team_box", "gid2", "pid2"]:
            pass
        # simple overwrite for matched
        idx = r2["pid2"].notna()
        for i, row in r2[idx].iterrows():
            tgt = (rbm["ticker"] == row["ticker"]) & (rbm["side"] == row["side"])
            rbm.loc[tgt, "gid"] = row["gid2"]
            rbm.loc[tgt, "pid"] = row["pid2"]
            rbm.loc[tgt, "points"] = row["points2"]
    rbm["outcome"] = pd.to_numeric(rbm["points"], errors="coerce")
    floor_line = np.floor(pd.to_numeric(rbm["line"], errors="coerce"))
    rbm["hit"] = np.where(
        rbm["side"].astype(str).str.lower() == "no",
        (rbm["outcome"] <= floor_line).astype(float),
        (rbm["outcome"] > floor_line).astype(float),
    )
    rbm.loc[rbm["outcome"].isna(), "hit"] = np.nan
    rbm.to_parquet(os.path.join(WORK, "real_bets_matched.parquet"), index=False)
    cov["real_bets"] = {
        "rows": int(len(rb)),
        "unique_tickers": int(rb["ticker"].nunique()),
        "box_matched": int(rbm["outcome"].notna().sum()),
        "with_ask": int(rb["ask"].notna().sum()),
        "by_market_side_date": {f"{k[0]}|{k[1]}|{k[2]}": int(v) for k, v in rbm.groupby(["market", "side", "date_et"]).size().items()},
    }
    with open(os.path.join(WORK, "match_coverage.json"), "w") as fh:
        json.dump(cov, fh, indent=2)
    print(json.dumps(cov, indent=2))


if __name__ == "__main__":
    main()
