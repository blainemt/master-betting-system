#!/usr/bin/env python3
"""FBQ-795 local lightweight input prep.

Builds compact panels under research/freebuff_runs/fbq795_work/:
  hist_panel.parquet      historical NBA YES props (real-vig consensus_main)
  box_compact.parquet     compact box score player-games + names
  roster.parquet          season/team/pid name+position roster
  injury_hist.parquet     dated official injury-report editions 2023-24..2026-12-16
  injury_raw_ext.parquet  dated raw ESPN injury snapshots Nov-Dec 2026 (extension)
  f3_panel.parquet        Dec-2026 Kalshi NBA player props (quote log+results)
  f3_coverage_audit.json  full quote_time_log+results coverage audit
Reads derived files only. Never writes databases. Keeps local memory low.
"""
from __future__ import annotations

import glob
import json
import os
import re
import time
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/freebuff_runs"
WORK = OUT / "fbq795_work"
WORK.mkdir(parents=True, exist_ok=True)
QDIR = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
NOV_EXCL = {"11-28", "11-29"}
TEAMMAP = {
    "Atlanta Hawks": "ATL", "Boston Celtics": "BOS", "Brooklyn Nets": "BKN",
    "Charlotte Hornets": "CHA", "Chicago Bulls": "CHI", "Cleveland Cavaliers": "CLE",
    "Dallas Mavericks": "DAL", "Denver Nuggets": "DEN", "Detroit Pistons": "DET",
    "Golden State Warriors": "GS", "Houston Rockets": "HOU", "Indiana Pacers": "IND",
    "LA Clippers": "LAC", "Los Angeles Lakers": "LAL", "Memphis Grizzlies": "MEM",
    "Miami Heat": "MIA", "Milwaukee Bucks": "MIL", "Minnesota Timberwolves": "MIN",
    "New Orleans Pelicans": "NO", "New York Knicks": "NY", "Oklahoma City Thunder": "OKC",
    "Orlando Magic": "ORL", "Philadelphia 76ers": "PHI", "Phoenix Suns": "PHX",
    "Portland Trail Blazers": "POR", "Sacramento Kings": "SAC", "San Antonio Spurs": "SA",
    "Toronto Raptors": "TOR", "Utah Jazz": "UTAH", "Washington Wizards": "WSH",
}


def log(msg: str) -> None:
    print(f"[prep {time.strftime('%H:%M:%S')}] {msg}", flush=True)


def norm_name(s) -> str:
    if s is None or (isinstance(s, float) and np.isnan(s)):
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", " ", s)
    toks = [t for t in s.split() if t not in ("jr", "sr", "ii", "iii", "iv", "v")]
    return " ".join(toks)


def conv_inj(p) -> str:
    p = str(p)
    if "," in p:
        last, first = [x.strip() for x in p.split(",", 1)]
        p = first + " " + last
    return norm_name(p)


def season_of(dt: str) -> str:
    y = int(str(dt)[:4])
    m = int(str(dt)[5:7])
    return f"{y}-{(y + 1) % 100:02d}" if m >= 9 else f"{y - 1}-{y % 100:02d}"


def build_box():
    t0 = time.time()
    with open(OUT / "fbq491_work/box_all.pkl", "rb") as f:
        b = pd.read_pickle(f)
    b = b.reset_index(drop=True)
    # name map: athletes json + 2026-27 box names + fs_nba_base prop player names
    nm = {}
    for f in os.listdir(ROOT / "data/nba_factors/athletes"):
        try:
            d = json.load(open(ROOT / "data/nba_factors/athletes" / f))
            nm[str(f).replace(".json", "")] = d.get("displayName")
        except Exception:
            pass
    for pid, name in b.loc[b["name"].notna(), ["pid", "name"]].drop_duplicates().itertuples(index=False):
        nm.setdefault(str(pid), name)
    base = pd.read_parquet(OUT / "fs_nba_base.parquet", columns=["pid", "player"]).drop_duplicates("pid")
    for pid, name in base.itertuples(index=False):
        nm.setdefault(str(pid), name)
    b["pid"] = b["pid"].astype(str)
    b["gid"] = b["gid"].astype(str)
    b["nm"] = b["pid"].map(nm)
    b["nn"] = b["nm"].map(norm_name)
    for c in ["min", "pts", "reb", "ast", "tpm", "fga", "fta", "tov", "starter", "dnp"]:
        b[c] = pd.to_numeric(b[c], errors="coerce").fillna(0.0)
    b["posg"] = b["posg"].fillna("UNK").astype(str)
    b["date_et"] = b["date_et"].astype(str).str[:10]
    b["season_label"] = b["season_label"].astype(str)
    cols = ["season_label", "gid", "date_et", "pid", "team", "opp", "posg", "starter", "dnp",
            "min", "pts", "reb", "ast", "tpm", "fga", "fta", "tov", "nn"]
    b[cols].to_parquet(WORK / "box_compact.parquet", index=False)
    # roster with mode posg per season/team/pid
    ros = (b.groupby(["season_label", "team", "pid", "nn"], as_index=False)
           .agg(posg=("posg", lambda s: s.mode().iloc[0] if len(s) else "UNK"),
                first_date=("date_et", "min"), last_date=("date_et", "max")))
    ros.to_parquet(WORK / "roster.parquet", index=False)
    # pid->nn global fallback
    pnm = b.drop_duplicates("pid")[["pid", "nn", "nm"]]
    pnm.to_parquet(WORK / "pid_names.parquet", index=False)
    log(f"box rows={len(b)} pids={b.pid.nunique()} name_nonnull={b.nm.notna().mean():.4f} "
        f"roster={len(ros)} in {time.time()-t0:.1f}s")


def build_hist():
    t0 = time.time()
    cols = ["gid", "date", "season", "market", "line", "p_market", "y", "actual", "min_actual",
            "pid", "team", "player", "yes_ask", "no_ask", "spread_proxy", "market_width",
            "fee_ceil", "tip_utc", "decision_ts_utc"]
    h = pd.read_parquet(OUT / "fbq791_work/hist_nba_props_panel.parquet", columns=cols)
    h["gid"] = h["gid"].astype(str)
    h["pid"] = h["pid"].astype(str)
    h["date"] = h["date"].astype(str).str[:10]
    h["season"] = h["season"].astype(str)
    h["market"] = h["market"].astype(str)
    h["y"] = pd.to_numeric(h["y"], errors="coerce")
    h["min_actual"] = pd.to_numeric(h["min_actual"], errors="coerce")
    h = h[h["market"].isin(["pts", "reb", "ast", "tpm"]) & h["y"].isin([0, 1])].copy()
    h.to_parquet(WORK / "hist_panel.parquet", index=False)
    log(f"hist rows={len(h)} seasons={h.groupby('season').size().to_dict()} "
        f"dates={h.date.nunique()} in {time.time()-t0:.1f}s")


def build_injury_hist():
    t0 = time.time()
    d = pd.read_parquet(
        OUT / "gh011_work/gh011_injury_snapshots.parquet",
        columns=["report_utc", "game_date", "team", "player", "status"])
    d["game_date"] = d["game_date"].astype(str).str[:10]
    d["team_ab"] = d["team"].map(TEAMMAP)
    d["nn"] = d["player"].map(conv_inj)
    d["season"] = d["game_date"].map(season_of)
    # roster key from box
    ros = pd.read_parquet(WORK / "roster.parquet", columns=["season_label", "team", "pid", "nn"]).drop_duplicates()
    keymap = {}
    for s, tm, pid, nn in ros.itertuples(index=False):
        keymap[(s, tm, nn)] = pid
    d["pid"] = [keymap.get((s, tm, nn)) for s, tm, nn in zip(d["season"], d["team_ab"], d["nn"])]
    d["report_utc"] = pd.to_datetime(d["report_utc"], utc=True)
    out = d[["game_date", "report_utc", "team_ab", "pid", "nn", "status"]].rename(columns={"team_ab": "team"})
    out = out.drop_duplicates(["game_date", "report_utc", "team", "nn"])
    out.to_parquet(WORK / "injury_hist.parquet", index=False)
    outmatched = out["pid"].notna().mean()
    log(f"injury_hist rows={len(out)} dates={out.game_date.nunique()} "
        f"pid_match={outmatched:.4f} out_rows={int((out.status=='Out').sum())} in {time.time()-t0:.1f}s")


def build_injury_raw_ext():
    t0 = time.time()
    ros = pd.read_parquet(WORK / "roster.parquet", columns=["season_label", "team", "pid", "nn"]).drop_duplicates()
    keymap = {}
    for s, tm, pid, nn in ros.itertuples(index=False):
        if s == "2026-27":
            keymap[(tm, nn)] = pid
    rows = []
    for f in sorted(glob.glob(str(ROOT / "data/raw/nba_v2/injuries/*.json"))):
        try:
            d = json.load(open(f))
        except Exception:
            continue
        ts = d.get("timestamp")
        if not ts:
            continue
        for tm in d.get("injuries", []):
            tab = TEAMMAP.get(tm.get("displayName"))
            for inj in tm.get("injuries", []):
                ath = inj.get("athlete", {}) or {}
                nm = ath.get("displayName") or ((ath.get("firstName", "") + " " + ath.get("lastName", "")).strip())
                nn = norm_name(nm)
                rows.append((ts, tab, nn, keymap.get((tab, nn)), str(inj.get("status"))))
    r = pd.DataFrame(rows, columns=["snapshot_ts_utc", "team", "nn", "pid", "status"])
    r["snapshot_ts_utc"] = pd.to_datetime(r["snapshot_ts_utc"], utc=True)
    r = r.drop_duplicates(["snapshot_ts_utc", "team", "nn"])
    r.to_parquet(WORK / "injury_raw_ext.parquet", index=False)
    log(f"injury_raw rows={len(r)} snapshots={r.snapshot_ts_utc.nunique()} "
        f"ts=[{r.snapshot_ts_utc.min()}..{r.snapshot_ts_utc.max()}] pid_match={r.pid.notna().mean():.4f} "
        f"in {time.time()-t0:.1f}s")


def build_f3():
    t0 = time.time()
    f = pd.read_parquet(OUT / "fbq791_work/f3_panel_raw.parquet")
    f = f[f["series"].isin(["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT"])].copy()
    f["gid"] = f["gid"].astype(str)
    f["slate_date"] = pd.to_datetime(f["slate_date"]).dt.strftime("%Y-%m-%d")
    f["date"] = f["slate_date"]
    f["nn"] = f["player"].map(norm_name)
    ros = pd.read_parquet(WORK / "roster.parquet", columns=["season_label", "team", "pid", "nn"]).drop_duplicates()
    r26 = ros[ros.season_label == "2026-27"]
    k26 = {(t, n): p for t, p, n in r26[["team", "pid", "nn"]].itertuples(index=False)}
    kall = {}
    for t, p, n in ros[["team", "pid", "nn"]].itertuples(index=False):
        kall.setdefault((t, n), p)
    f["pid"] = [k26.get((t, n)) or kall.get((t, n))
                for t, n in zip(f["team"].astype(str), f["nn"])]
    keep = ["ticker", "series", "market", "gid", "date", "slate_date", "line", "p_market", "mid_yes",
            "yes_ask", "no_ask", "yes_bid", "no_bid", "y", "minutes_to_tip", "decision_ts_utc",
            "game_start_ts", "team", "player", "nn", "pid", "injury_status", "market_width",
            "spread_proxy", "fee_ceil"]
    f[keep].to_parquet(WORK / "f3_panel.parquet", index=False)
    log(f"f3 rows={len(f)} dates={f.date.nunique()} tickers={f.ticker.nunique()} "
        f"pid_match={f['pid'].notna().mean():.4f} out_rows_in_panel={int((f.isna().sum()).sum())} "
        f"in {time.time()-t0:.1f}s")


def audit_f3_coverage():
    t0 = time.time()
    res = set()
    with open(RESULTS, encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            tick = str(o.get("ticker", ""))
            r = str(o.get("result", "")).lower()
            if tick and o.get("status") == "finalized" and r in ("yes", "no"):
                res.add(tick)
    log(f"results binary tickers={len(res)}")
    cols = ["ticker", "sport", "side", "game_key", "game_start_utc", "pregame",
            "ask_valid", "minutes_to_tip"]
    legs = 0
    tickers = set()
    games = set()
    dates = set()
    for f in sorted(glob.glob(str(QDIR / "*.parquet"))):
        try:
            pf = pq.ParquetFile(f)
        except Exception:
            continue
        for batch in pf.iter_batches(batch_size=200000, columns=cols):
            df = batch.to_pandas()
            df = df[(df["pregame"] == True) & (df["ask_valid"] == True)]  # noqa: E712
            df = df[(df["minutes_to_tip"] > 0) & df["game_start_utc"].notna()]
            if df.empty:
                continue
            df = df[df["ticker"].astype(str).isin(res)]
            if df.empty:
                continue
            gs = pd.to_datetime(df["game_start_utc"], utc=True, errors="coerce")
            et = gs.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
            ok = et.notna() & (et >= "2026-12-01") & (et <= "2026-12-31") & \
                 ~et.str[5:].isin(list(NOV_EXCL))
            df = df[ok]
            et = et[ok]
            if df.empty:
                continue
            legs += int(len(df))
            tickers.update(df["ticker"].astype(str).tolist())
            games.update(df["game_key"].astype(str).tolist())
            dates.update(et.tolist())
    audit = {
        "filter": "quote_time_log pregame & ask_valid & minutes_to_tip>0 & game_start_utc nonnull, "
                  "joined to results.jsonl finalized yes/no tickers, ET slate_date Dec-2026, Nov28-29 excluded",
        "legs": legs,
        "tickers": len(tickers),
        "games": len(games),
        "et_dates": len(dates),
        "date_min": min(dates) if dates else None,
        "date_max": max(dates) if dates else None,
        "dates": sorted(dates),
        "gate_15_dates_23k_tickers": bool(len(dates) >= 15 and len(tickers) >= 23000),
        "results_binary_tickers": len(res),
        "runtime_s": round(time.time() - t0, 1),
    }
    with open(WORK / "f3_coverage_audit.json", "w", encoding="utf-8") as fh:
        json.dump(audit, fh, indent=1)
    log(f"f3 coverage legs={legs} tickers={len(tickers)} dates={len(dates)} "
        f"[{audit['date_min']}..{audit['date_max']}] gate={audit['gate_15_dates_23k_tickers']} "
        f"in {time.time()-t0:.1f}s")


if __name__ == "__main__":
    build_box()
    build_hist()
    build_injury_hist()
    build_injury_raw_ext()
    build_f3()
    audit_f3_coverage()
    log("DONE")
