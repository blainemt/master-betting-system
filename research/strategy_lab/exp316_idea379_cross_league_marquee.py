#!/usr/bin/env python3
"""
Exp 316 — IDEA-379 + V-379a: Cross-League Primetime / Standalone Marquee High-Total Alt-OVER Veto.
PAPER ONLY. Read-only offline backtest.
"""
import glob
import hashlib
import json
import os
import random
from datetime import datetime, timezone

import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
SPEC_PATH = os.path.join(ROOT, "research/strategy_lab/exp316_spec.md")
OUT_JSON = os.path.join(ROOT, "research/strategy_lab/exp316_idea379_cross_league_marquee.json")
OUT_MD = os.path.join(ROOT, "research/strategy_lab/exp316_idea379_cross_league_marquee.md")

N_BOOT = 2000
SEED = 20261223


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def date_boot_diff(df_a, df_b, col, n_boot=N_BOOT, seed=SEED):
    if len(df_a) == 0 or len(df_b) == 0:
        return {"n_a": len(df_a), "n_b": len(df_b), "n_days_a": 0, "n_days_b": 0, "mean_a": None, "mean_b": None, "diff": None, "ci95": [None, None], "p_two": None}
    ga = df_a.groupby("date")[col].agg(["sum", "count"])
    gb = df_b.groupby("date")[col].agg(["sum", "count"])
    all_dates = sorted(set(ga.index) | set(gb.index))
    as_l = [float(ga.loc[d, "sum"]) if d in ga.index else 0.0 for d in all_dates]
    ac_l = [int(ga.loc[d, "count"]) if d in ga.index else 0 for d in all_dates]
    bs_l = [float(gb.loc[d, "sum"]) if d in gb.index else 0.0 for d in all_dates]
    bc_l = [int(gb.loc[d, "count"]) if d in gb.index else 0 for d in all_dates]
    ma = sum(as_l) / sum(ac_l)
    mb = sum(bs_l) / sum(bc_l)
    obs = ma - mb
    nd = len(all_dates)
    if nd < 2:
        return {"n_a": len(df_a), "n_b": len(df_b), "n_days_a": int(len(ga)), "n_days_b": int(len(gb)), "mean_a": round(ma, 5), "mean_b": round(mb, 5), "diff": round(obs, 5), "ci95": [None, None], "p_two": None}
    rng = random.Random(seed)
    boots = []
    ge0 = le0 = 0
    for _ in range(n_boot):
        sa = ca = sb = cb = 0.0
        for _ in range(nd):
            i = rng.randrange(nd)
            sa += as_l[i]; ca += ac_l[i]
            sb += bs_l[i]; cb += bc_l[i]
        if ca == 0 or cb == 0:
            continue
        d = (sa / ca) - (sb / cb)
        boots.append(d)
        if d >= 0.0:
            ge0 += 1
        if d <= 0.0:
            le0 += 1
    boots.sort()
    nb = len(boots)
    lo = boots[int(0.025 * nb)]
    hi = boots[int(0.975 * nb)]
    p_two = min(1.0, 2.0 * min(ge0, le0) / nb)
    return {
        "n_a": int(len(df_a)),
        "n_b": int(len(df_b)),
        "n_days_a": int(len(ga)),
        "n_days_b": int(len(gb)),
        "date_min": min(all_dates),
        "date_max": max(all_dates),
        "mean_a": round(ma, 5),
        "mean_b": round(mb, 5),
        "diff": round(obs, 5),
        "ci95": [round(lo, 5), round(hi, 5)],
        "p_two": round(p_two, 5),
    }


def season_breakdown(df_a, df_b, col):
    out = {}
    seasons = sorted(set(df_a["season"].unique()) | set(df_b["season"].unique()))
    pos = neg = 0
    for s in seasons:
        sa = df_a[df_a["season"] == s][col]
        sb = df_b[df_b["season"] == s][col]
        if len(sa) > 0 and len(sb) > 0:
            d = float(sa.mean() - sb.mean())
            out[str(s)] = {"n_a": int(len(sa)), "n_b": int(len(sb)), "diff": round(d, 4)}
            if d < 0:
                neg += 1
            elif d > 0:
                pos += 1
    return out, f"{neg}/{neg+pos} neg"


def bh_adjust(pvals):
    valid = [(i, p) for i, p in enumerate(pvals) if p is not None]
    out = [None] * len(pvals)
    if not valid:
        return out
    m = len(valid)
    valid.sort(key=lambda x: x[1])
    running = 1.0
    for r in range(m - 1, -1, -1):
        idx, p = valid[r]
        running = min(running, p * m / (r + 1))
        out[idx] = round(min(1.0, running), 5)
    return out


def holm_adjust(pvals):
    valid = [(i, p) for i, p in enumerate(pvals) if p is not None]
    out = [None] * len(pvals)
    if not valid:
        return out
    m = len(valid)
    valid.sort(key=lambda x: x[1])
    running = 0.0
    for r0, (idx, p) in enumerate(valid):
        running = max(running, min(1.0, p * (m - r0)))
        out[idx] = round(running, 5)
    return out


def load_nba():
    parts = []
    sbr = pd.read_parquet(os.path.join(ROOT, "research/freebuff_runs/gh003_work/gh003_sbr_odds_store.parquet"))
    s_nba = sbr[(sbr["sport"] == "nba") & (sbr["season"] == 2021)].copy()
    s_nba["date"] = s_nba["game_date"].astype(str).str.slice(0, 4) + "-" + s_nba["game_date"].astype(str).str.slice(4, 6) + "-" + s_nba["game_date"].astype(str).str.slice(6, 8)
    s_nba["season_str"] = "2021-22"
    home_fav = s_nba["p_home_fair_ml"].fillna(0.5) >= 0.5
    abs_sp = s_nba["close_spread_abs"].fillna(0.0)
    s_nba["line"] = s_nba["close_total_line"].astype(float)
    s_nba["actual"] = s_nba["final_total"].astype(float)
    s_nba["fav_actual"] = np.where(home_fav, s_nba["home_score"], s_nba["away_score"]).astype(float)
    s_nba["dog_actual"] = np.where(home_fav, s_nba["away_score"], s_nba["home_score"]).astype(float)
    s_nba["fav_imp"] = (s_nba["line"] + abs_sp) / 2.0
    s_nba["dog_imp"] = (s_nba["line"] - abs_sp) / 2.0
    s_nba["tip_ts"] = np.nan
    s_nba["tip_hour_utc"] = np.nan
    parts.append(s_nba[["season_str", "date", "line", "actual", "fav_actual", "dog_actual", "fav_imp", "dog_imp", "tip_ts", "tip_hour_utc"]].rename(columns={"season_str": "season"}))

    fb = pd.read_csv(os.path.join(ROOT, "research/freebuff_runs/fbq189_games_clean.csv"))
    fb["line"] = fb["total"].astype(float)
    fb["actual"] = (fb["home_score"] + fb["away_score"]).astype(float)
    home_fav = fb["hs"] <= 0.0
    abs_sp = fb["hs"].abs().astype(float)
    fb["fav_actual"] = np.where(home_fav, fb["home_score"], fb["away_score"]).astype(float)
    fb["dog_actual"] = np.where(home_fav, fb["away_score"], fb["home_score"]).astype(float)
    fb["fav_imp"] = (fb["line"] + abs_sp) / 2.0
    fb["dog_imp"] = (fb["line"] - abs_sp) / 2.0
    fb["tip_ts"] = np.nan
    fb["tip_hour_utc"] = np.nan
    parts.append(fb[["season", "date", "line", "actual", "fav_actual", "dog_actual", "fav_imp", "dog_imp", "tip_ts", "tip_hour_utc"]])

    v2_rows = []
    for fp in glob.glob(os.path.join(ROOT, "data/raw/nba_v2/summary/*.json")):
        try:
            d = json.load(open(fp))
        except Exception:
            continue
        comp = d.get("header", {}).get("competitions", [{}])[0]
        if not comp.get("status", {}).get("type", {}).get("completed"):
            continue
        pc = (d.get("pickcenter") or [{}])[0]
        ou = pc.get("overUnder")
        if ou is None:
            continue
        cs = {c["homeAway"]: c for c in comp.get("competitors", [])}
        if "home" not in cs or "away" not in cs:
            continue
        dt_str = comp.get("date")
        if not dt_str:
            continue
        dt = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
        dt_et = dt.timestamp() - 5 * 3600
        gdate = datetime.fromtimestamp(dt_et, tz=timezone.utc).strftime("%Y-%m-%d")
        if gdate in ("2026-11-28", "2026-11-29"):
            continue
        hs = float(pc.get("spread") or 0.0)
        h_sc = float(cs["home"]["score"])
        a_sc = float(cs["away"]["score"])
        hf = hs <= 0.0
        abs_s = abs(hs)
        v2_rows.append({
            "season": "2026-27",
            "date": gdate,
            "line": float(ou),
            "actual": h_sc + a_sc,
            "fav_actual": h_sc if hf else a_sc,
            "dog_actual": a_sc if hf else h_sc,
            "fav_imp": (float(ou) + abs_s) / 2.0,
            "dog_imp": (float(ou) - abs_s) / 2.0,
            "tip_ts": dt.timestamp(),
            "tip_hour_utc": dt.hour + dt.minute / 60.0,
        })
    v2_df = pd.DataFrame(v2_rows)
    if len(v2_df):
        ts_arr = v2_df["tip_ts"].to_numpy()
        sim = np.array([int(np.sum(np.abs(ts_arr - t) <= 900)) for t in ts_arr])
        v2_df["sim_tips"] = sim
        v2_df["in_7pm_et"] = (v2_df["tip_hour_utc"] >= 23.0) | (v2_df["tip_hour_utc"] <= 0.5)
    parts.append(v2_df.drop(columns=["sim_tips", "in_7pm_et"], errors="ignore"))

    nba = pd.concat(parts, ignore_index=True)
    nba = nba[~nba["date"].isin(["2026-11-28", "2026-11-29"])].dropna(subset=["line", "actual"]).reset_index(drop=True)
    nba["resid"] = nba["actual"] - nba["line"]
    nba["alt_over_125"] = (nba["actual"] > (nba["line"] - 12.5)).astype(float)
    nba["fav_resid"] = nba["fav_actual"] - nba["fav_imp"]
    nba["dog_resid"] = nba["dog_actual"] - nba["dog_imp"]
    nba["games_on_date"] = nba.groupby("date")["date"].transform("count")
    nba["is_xmas"] = nba["date"].str.endswith("-12-25")

    if len(v2_df):
        v2_df["resid"] = v2_df["actual"] - v2_df["line"]
        v2_df["alt_over_125"] = (v2_df["actual"] > (v2_df["line"] - 12.5)).astype(float)
    return nba, v2_df


def load_nhl():
    sbr = pd.read_parquet(os.path.join(ROOT, "research/freebuff_runs/gh003_work/gh003_sbr_odds_store.parquet"))
    s_nhl = sbr[(sbr["sport"] == "nhl") & (sbr["season"] == 2021)].copy()
    s_nhl["date"] = s_nhl["game_date"].astype(str).str.slice(0, 4) + "-" + s_nhl["game_date"].astype(str).str.slice(4, 6) + "-" + s_nhl["game_date"].astype(str).str.slice(6, 8)
    s_nhl["season_str"] = "2021-22"
    s_nhl["line"] = s_nhl["close_total_line"].astype(float)
    s_nhl["actual"] = s_nhl["final_total"].astype(float)
    p_h = s_nhl["p_home_fair_ml"].fillna(0.5).astype(float)
    hf = p_h >= 0.5
    s_nhl["p_fav"] = np.where(hf, p_h, 1.0 - p_h)
    s_nhl["fav_actual"] = np.where(hf, s_nhl["home_score"], s_nhl["away_score"]).astype(float)
    s_nhl["dog_actual"] = np.where(hf, s_nhl["away_score"], s_nhl["home_score"]).astype(float)
    s_nhl["tip_ts"] = np.nan
    s_nhl["sim_tips"] = np.nan

    ga = pd.read_pickle(os.path.join(ROOT, "research/nhl_factors/games_analysis.pkl")).copy()
    ga["date"] = ga["date"].astype(str).str.slice(0, 10)
    ga = ga[~ga["date"].isin(["2026-11-28", "2026-11-29"])].dropna(subset=["close_tot", "total", "gf_h_fin", "ga_h_fin"]).reset_index(drop=True)
    ga["season_str"] = ga["season"].map({2023: "2023-24", 2024: "2024-25", 2025: "2025-26", 2026: "2026-27"})
    ga["line"] = ga["close_tot"].astype(float)
    ga["actual"] = ga["total"].astype(float)
    p_h2 = ga["close_p_ml"].fillna(0.5).astype(float)
    hf2 = p_h2 >= 0.5
    ga["p_fav"] = np.where(hf2, p_h2, 1.0 - p_h2)
    ga["fav_actual"] = np.where(hf2, ga["gf_h_fin"], ga["ga_h_fin"]).astype(float)
    ga["dog_actual"] = np.where(hf2, ga["ga_h_fin"], ga["gf_h_fin"]).astype(float)
    ts_list = []
    for s in ga["start_h"]:
        try:
            ts_list.append(datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp())
        except Exception:
            ts_list.append(np.nan)
    ga["tip_ts"] = ts_list
    ts_arr = ga["tip_ts"].to_numpy()
    sim = np.array([int(np.sum(np.abs(ts_arr - t) <= 900)) if not np.isnan(t) else np.nan for t in ts_arr])
    ga["sim_tips"] = sim

    cols = ["season_str", "date", "line", "actual", "p_fav", "fav_actual", "dog_actual", "tip_ts", "sim_tips"]
    nhl = pd.concat([s_nhl[cols], ga[cols]], ignore_index=True).rename(columns={"season_str": "season"})
    nhl = nhl.dropna(subset=["line", "actual"]).reset_index(drop=True)
    nhl["resid"] = nhl["actual"] - nhl["line"]
    nhl["alt_over_45"] = (nhl["actual"] >= 5.0).astype(float)
    nhl["alt_over_35"] = (nhl["actual"] >= 4.0).astype(float)
    nhl["games_on_date"] = nhl.groupby("date")["date"].transform("count")

    seasons_ord = sorted(nhl["season"].unique())
    nhl["fav_imp"] = np.nan
    nhl["dog_imp"] = np.nan
    for i, s in enumerate(seasons_ord):
        if i == 0:
            continue
        tr = nhl[(nhl["season"].isin(seasons_ord[:i])) & (nhl["actual"] > 0)]
        x = (tr["p_fav"] - 0.5).to_numpy()
        y = (tr["fav_actual"] / tr["actual"]).to_numpy()
        xm, ym = x.mean(), y.mean()
        b = float(np.sum((x - xm) * (y - ym)) / np.sum((x - xm) ** 2))
        a = float(ym - b * xm)
        m = nhl["season"] == s
        share = np.clip(a + b * (nhl.loc[m, "p_fav"] - 0.5), 0.35, 0.75)
        nhl.loc[m, "fav_imp"] = nhl.loc[m, "line"] * share
        nhl.loc[m, "dog_imp"] = nhl.loc[m, "line"] * (1.0 - share)
    nhl["fav_resid"] = nhl["fav_actual"] - nhl["fav_imp"]
    nhl["dog_resid"] = nhl["dog_actual"] - nhl["dog_imp"]
    return nhl


def make_cell(cid, label, df_a, df_b, col, unit):
    r = date_boot_diff(df_a, df_b, col)
    sb, scons = season_breakdown(df_a, df_b, col)
    r.update({
        "cell_id": cid,
        "label": label,
        "unit": unit,
        "season_consistency": scons,
        "by_season": sb,
    })
    return r


def main():
    spec_sha = sha256_file(SPEC_PATH)
    nba, nba_v2 = load_nba()
    nhl = load_nhl()

    nba_hi = nba[nba["line"] >= 230.0]
    nhl_hi = nhl[nhl["line"] >= 6.5]
    nhl_hi_ts = nhl_hi[nhl_hi["sim_tips"].notna()]
    nhl_hi_wf = nhl_hi[nhl_hi["fav_resid"].notna()]

    v2_single = nba_v2[nba_v2["sim_tips"] <= 2]
    v2_crowd = nba_v2[nba_v2["in_7pm_et"] & (nba_v2["sim_tips"] >= 3)]
    v2_single_hi = v2_single[v2_single["line"] >= 230.0]
    v2_crowd_hi = v2_crowd[v2_crowd["line"] >= 230.0]

    cells = [
        make_cell("M01", "NBA >=230 total resid (<=3 vs >=7 games/date)", nba_hi[nba_hi["games_on_date"] <= 3], nba_hi[nba_hi["games_on_date"] >= 7], "resid", "pts"),
        make_cell("M02", "NBA >=230 alt-OVER line-12.5 (<=3 vs >=7 games/date)", nba_hi[nba_hi["games_on_date"] <= 3], nba_hi[nba_hi["games_on_date"] >= 7], "alt_over_125", "prob"),
        make_cell("M03", "NBA >=230 fav team-total resid (<=3 vs >=7 games/date)", nba_hi[nba_hi["games_on_date"] <= 3], nba_hi[nba_hi["games_on_date"] >= 7], "fav_resid", "pts"),
        make_cell("M04", "NBA >=230 dog team-total resid (<=3 vs >=7 games/date)", nba_hi[nba_hi["games_on_date"] <= 3], nba_hi[nba_hi["games_on_date"] >= 7], "dog_resid", "pts"),
        make_cell("M05", "NBA ALL alt-OVER line-12.5 (<=3 vs >=7 games/date)", nba[nba["games_on_date"] <= 3], nba[nba["games_on_date"] >= 7], "alt_over_125", "prob"),
        make_cell("M06", "V-379a NBA Xmas Day vs non-Xmas total resid (all)", nba[nba["is_xmas"]], nba[~nba["is_xmas"]], "resid", "pts"),
        make_cell("M07", "V-379a NBA Xmas Day vs non-Xmas alt-OVER line-12.5 (all)", nba[nba["is_xmas"]], nba[~nba["is_xmas"]], "alt_over_125", "prob"),
        make_cell("M08", "V-379a NBA Xmas Day >=230 vs non-Xmas >=230 alt-OVER line-12.5", nba_hi[nba_hi["is_xmas"]], nba_hi[~nba_hi["is_xmas"]], "alt_over_125", "prob"),
        make_cell("M09", "V-379a NBA 2026-27 single-win (<=2 tips) vs crowded 7PM ET alt-OVER (all)", v2_single, v2_crowd, "alt_over_125", "prob"),
        make_cell("M10", "V-379a NBA 2026-27 single-win (<=2 tips) vs crowded 7PM ET alt-OVER (>=230)", v2_single_hi, v2_crowd_hi, "alt_over_125", "prob"),
        make_cell("M11", "NHL >=6.5 total resid (<=3 vs >=7 games/date)", nhl_hi[nhl_hi["games_on_date"] <= 3], nhl_hi[nhl_hi["games_on_date"] >= 7], "resid", "goals"),
        make_cell("M12", "NHL >=6.5 alt-OVER >=4.5 goals (<=3 vs >=7 games/date)", nhl_hi[nhl_hi["games_on_date"] <= 3], nhl_hi[nhl_hi["games_on_date"] >= 7], "alt_over_45", "prob"),
        make_cell("M13", "NHL >=6.5 single-win (<=2 tips) vs crowded (>=5 tips) total resid", nhl_hi_ts[nhl_hi_ts["sim_tips"] <= 2], nhl_hi_ts[nhl_hi_ts["sim_tips"] >= 5], "resid", "goals"),
        make_cell("M14", "NHL >=6.5 single-win (<=2 tips) vs crowded (>=5 tips) alt-OVER >=4.5", nhl_hi_ts[nhl_hi_ts["sim_tips"] <= 2], nhl_hi_ts[nhl_hi_ts["sim_tips"] >= 5], "alt_over_45", "prob"),
        make_cell("M15", "NHL >=6.5 fav team-total resid (<=3 vs >=7, WF implied)", nhl_hi_wf[nhl_hi_wf["games_on_date"] <= 3], nhl_hi_wf[nhl_hi_wf["games_on_date"] >= 7], "fav_resid", "goals"),
        make_cell("M16", "NHL >=6.5 dog team-total resid (<=3 vs >=7, WF implied)", nhl_hi_wf[nhl_hi_wf["games_on_date"] <= 3], nhl_hi_wf[nhl_hi_wf["games_on_date"] >= 7], "dog_resid", "goals"),
    ]

    pvals = [c["p_two"] for c in cells]
    for c, bq, hq in zip(cells, bh_adjust(pvals), holm_adjust(pvals)):
        c["bh_q"] = bq
        c["holm_p"] = hq

    baselines = {
        "nba_n": int(len(nba)),
        "nba_date_min": str(nba["date"].min()),
        "nba_date_max": str(nba["date"].max()),
        "nba_n_days": int(nba["date"].nunique()),
        "nba_seasons": nba["season"].value_counts().sort_index().to_dict(),
        "nba_alt_over_125_rate_all": round(float(nba["alt_over_125"].mean()), 4),
        "nba_alt_over_125_rate_hi230": round(float(nba_hi["alt_over_125"].mean()), 4),
        "nba_v2_n": int(len(nba_v2)),
        "nba_v2_n_days": int(nba_v2["date"].nunique()),
        "nhl_n": int(len(nhl)),
        "nhl_date_min": str(nhl["date"].min()),
        "nhl_date_max": str(nhl["date"].max()),
        "nhl_n_days": int(nhl["date"].nunique()),
        "nhl_seasons": nhl["season"].value_counts().sort_index().to_dict(),
        "nhl_hi65_alt_over_45_rate": round(float(nhl_hi["alt_over_45"].mean()), 4),
        "nhl_hi65_alt_over_35_rate": round(float(nhl_hi["alt_over_35"].mean()), 4),
    }

    out = {
        "exp": 316,
        "title": "IDEA-379 + V-379a: Cross-League Primetime / Standalone Marquee High-Total Alt-OVER Veto",
        "spec_sha256": spec_sha,
        "baselines": baselines,
        "n_formal_cells": len(cells),
        "cells": cells,
    }
    with open(OUT_JSON, "w") as f:
        json.dump(out, f, indent=2)

    lines = [
        "# Exp 316 — IDEA-379 + V-379a: Cross-League Primetime / Standalone Marquee High-Total Alt-OVER Veto",
        f"- **Spec SHA-256:** {spec_sha}",
        f"- **NBA:** {baselines['nba_n']} games ({baselines['nba_date_min']}..{baselines['nba_date_max']}, {baselines['nba_n_days']} dates, seasons {baselines['nba_seasons']}; 2022-23 gap noted). Baseline actual > line - 12.5 = {baselines['nba_alt_over_125_rate_all']*100:.2f}% (all) / {baselines['nba_alt_over_125_rate_hi230']*100:.2f}% (>=230).",
        f"- **NHL:** {baselines['nhl_n']} games ({baselines['nhl_date_min']}..{baselines['nhl_date_max']}, {baselines['nhl_n_days']} dates, seasons {baselines['nhl_seasons']}; 2022-23 gap noted). Baseline >=6.5 actual >= 4.5 = {baselines['nhl_hi65_alt_over_45_rate']*100:.2f}% (>=3.5 = {baselines['nhl_hi65_alt_over_35_rate']*100:.2f}%).",
        "",
        "## Formal Family (16 cells, date-clustered 95% CI, BH + Holm)",
        "| Cell | Label | n_a / n_b | Days_a / Days_b | Mean_a vs Mean_b | Diff | Date 95% CI | Seasons | p | BH q | Holm p |",
        "|---|---|---:|---:|---|---:|---|---|---:|---:|---:|",
    ]
    for c in cells:
        u = c["unit"]
        if u == "prob":
            mv = f"{c['mean_a']*100:.2f}% vs {c['mean_b']*100:.2f}%" if c["mean_a"] is not None else "n/a"
            dv = f"{c['diff']*100:+.2f}pp" if c["diff"] is not None else "n/a"
            ci = f"[{c['ci95'][0]*100:+.2f}pp, {c['ci95'][1]*100:+.2f}pp]" if c["ci95"][0] is not None else "n/a"
        else:
            mv = f"{c['mean_a']:+.3f} vs {c['mean_b']:+.3f}" if c["mean_a"] is not None else "n/a"
            dv = f"{c['diff']:+.3f}" if c["diff"] is not None else "n/a"
            ci = f"[{c['ci95'][0]:+.3f}, {c['ci95'][1]:+.3f}]" if c["ci95"][0] is not None else "n/a"
        lines.append(f"| {c['cell_id']} | {c['label']} | {c['n_a']}/{c['n_b']} | {c['n_days_a']}/{c['n_days_b']} | {mv} | {dv} | {ci} | {c['season_consistency']} | {c['p_two']} | {c['bh_q']} | {c['holm_p']} |")

    with open(OUT_MD, "w") as f:
        f.write("\n".join(lines) + "\n")
    print("WROTE", OUT_JSON, OUT_MD)
    print("BASELINES:", json.dumps(baselines))
    for c in cells:
        print(f"{c['cell_id']} {c['label']}: n={c['n_a']}/{c['n_b']} mA={c['mean_a']} mB={c['mean_b']} diff={c['diff']} ci={c['ci95']} {c['season_consistency']} p={c['p_two']} bh={c['bh_q']} holm={c['holm_p']}")


if __name__ == "__main__":
    main()
