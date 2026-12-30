#!/usr/bin/env python3
"""FBQ-FS-20261228-1733-0019 v7b -- sharp-book (Pinnacle/Circa) vs Kalshi panel.

Audit row FBQ-847: "Pinnacle/Circa game-line moves as a lead signal for stale
Kalshi game/spread/total asks".

Research only. Builds a read-only derived parquet (no DB access) joining:
  (a) the existing entry panel (real Kalshi yes/no bid/ask, one snapshot/game),
  (b) Kalshi ask HISTORY from research/model_continuous/quote_time_log/log
      (the same source the panel was built from; filtered to the panel's
      pro-sport game keys, pregame, side=yes, minutes_to_tip in (0,180]),
  (c) sharp-book snapshots from data/odds_api_historical/game_snapshots
      (The Odds API hourly book snapshots) joined through
      research/freebuff_runs/matchup_rating_work/consensus_games.parquet
      event_id -> (home_code, away_code, et_date) -> panel game_key.

Scope: NBA / NFL / NHL only (panel_games carries home/away codes only for the
three pro sports; NCAAB book coverage also stops at 2026-12-24). NCAAB rows are
excluded from this sub-study and reported as a coverage limit.

Pre-declared (fixed before any ROI was computed):
  sharp book preference per snapshot:
      pinnacle -> circasports -> mean of available {pinnacle, circasports,
      betonlineag, lowvig, betus}
  t1 = latest book snapshot with ts <= kalshi entry snapshot ts (lag <= 120 min)
  t0 = latest book snapshot with ts <= t_k - 60 min (lag from t_k in [30,180] min)
  kalshi t0 ask = latest kalshi snapshot in [t_k - 150 min, t_k - 30 min]
  spread rung (team T, line L): p_book = 1 - Phi((L - m_T) / sigma_hist),
      m_T = -home_point if T is home else +home_point   (Kalshi spread lines are
      unsigned "team wins by over L", L >= 1.5 for both teams)
  total rung (line L): p_book = 1 - Phi((L - book_total) / sigma_hist)
  edge = p_book(t1) - yes_ask
  gap  = (p_book(t1) - p_book(t0)) - (yes_ask(t_k) - yes_ask(t0_kalshi))

Outputs (new files only):
  .../fbq_fs_20261228_1733_0019_work/v7/sharpbook_panel.parquet
  .../fbq_fs_20261228_1733_0019_work/v7/sharpbook_meta.json
"""
from __future__ import annotations

import glob
import json
import math
import os
import sys

import duckdb
import numpy as np
import pandas as pd

WORK = os.path.dirname(os.path.abspath(__file__))
if WORK not in sys.path:
    sys.path.insert(0, WORK)

ROOT = "/workspace/master-betting"
FR = os.path.join(ROOT, "research/freebuff_runs")
QTL = os.path.join(ROOT, "research/model_continuous/quote_time_log/log")
BOOKDIR = os.path.join(ROOT, "data/odds_api_historical/game_snapshots")
V7DIR = os.path.join(WORK, "v7")
OUT = os.path.join(V7DIR, "sharpbook_panel.parquet")
META = os.path.join(V7DIR, "sharpbook_meta.json")

DATE_MIN, DATE_MAX = "20261203", "20261226"
PRO_SPORTS = ("NBA", "NFL", "NHL")
SHARP_SET = ["pinnacle", "circasports", "betonlineag", "lowvig", "betus"]
PREF = ["pinnacle", "circasports"]
T1_MAX_LAG_MIN = 120.0
T0_MIN_LAG_MIN = 30.0
T0_MAX_LAG_MIN = 180.0
K0_MIN_LAG_MIN = 30.0
K0_MAX_LAG_MIN = 150.0


def norm_cdf(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def p_rung(L, m, sigma):
    if not np.isfinite(L) or not np.isfinite(m) or not np.isfinite(sigma) \
            or sigma <= 0:
        return np.nan
    return float(min(max(1.0 - norm_cdf((L - m) / sigma), 1e-4), 1 - 1e-4))


def load_panel_with_home():
    import run_v6_variants as V6  # noqa: E402
    df, _w, _m = V6.load_panel()
    n0 = len(df)
    pg = pd.read_parquet(os.path.join(FR, "matchup_rating_work",
                                      "panel_games.parquet"),
                         columns=["game_key", "home_team", "away_team"])
    df = df.merge(pg, on="game_key", how="left")
    assert len(df) == n0, "row duplication in home merge"
    return df


def extract_kalshi_history(game_keys):
    files = sorted(glob.glob(os.path.join(QTL, "snap_*.parquet")))
    keep = [f for f in files
            if DATE_MIN <= os.path.basename(f)[5:13] <= DATE_MAX]
    assert keep, "no quote-log files in window"
    keys = ", ".join("'" + k.replace("'", "''") + "'" for k in game_keys)
    con = duckdb.connect()
    con.execute("SET memory_limit='900MB'; SET threads=2;")
    q = f"""
        SELECT ticker, snapshot_ts_utc, yes_ask, minutes_to_tip, snapshot_id
        FROM read_parquet({repr(keep)})
        WHERE side='yes' AND market_type IN ('spread','total')
          AND pregame AND ask_valid
          AND yes_ask > 0 AND yes_ask < 1
          AND minutes_to_tip > 0 AND minutes_to_tip <= 180
          AND game_key IN ({keys})
    """
    df = con.execute(q).fetchdf()
    con.close()
    df["ts"] = pd.to_datetime(df["snapshot_ts_utc"], utc=True, format="mixed")
    return df


def load_book_series(event_ids):
    frames = []
    for sport in PRO_SPORTS:
        files = sorted(glob.glob(os.path.join(BOOKDIR, f"sport={sport.lower()}",
                                              "snap_*.parquet")))
        keep = [f for f in files
                if DATE_MIN <= os.path.basename(f)[5:13] <= DATE_MAX]
        for f in keep:
            frames.append(pd.read_parquet(
                f, columns=["event_id", "snapshot_ts", "bookmaker", "market",
                            "outcome", "point", "home_team"]))
    b = pd.concat(frames, ignore_index=True)
    b = b[b["event_id"].isin(set(event_ids))]
    b["ts"] = pd.to_datetime(b["snapshot_ts"], utc=True, format="mixed")
    b = b[b["market"].isin(["spreads", "totals"])]

    pieces = []
    sp = b[(b["market"] == "spreads") &
           (b["outcome"] == b["home_team"])][
        ["event_id", "ts", "bookmaker", "point"]].rename(
        columns={"point": "line_val"})
    sp["kind"] = "spread"
    to = b[(b["market"] == "totals") & (b["outcome"] == "Over")][
        ["event_id", "ts", "bookmaker", "point"]].rename(
        columns={"point": "line_val"})
    to["kind"] = "total"
    for d in (sp, to):
        d = d.dropna(subset=["line_val"])
        if not len(d):
            continue
        d["rank"] = d["bookmaker"].apply(
            lambda x: PREF.index(x) if x in PREF else (
                SHARP_SET.index(x) if x in SHARP_SET else 99))
        d = d[d["rank"] < 99]
        nbooks = d.groupby(["event_id", "ts", "kind"]).size().rename(
            "n_books").reset_index()
        prim = (d[d["rank"] <= 1].sort_values(["event_id", "ts", "rank"])
                .drop_duplicates(["event_id", "ts"], keep="first"))
        prim = prim[["event_id", "ts", "kind", "line_val", "rank"]]
        sec = (d.groupby(["event_id", "ts", "kind"], as_index=False)
               .agg(all_mean=("line_val", "mean")))
        m = prim.merge(sec, on=["event_id", "ts", "kind"], how="outer")
        m["line_val"] = m["line_val"].fillna(m["all_mean"])
        m = m.drop(columns=["all_mean"])
        m = m.merge(nbooks, on=["event_id", "ts", "kind"], how="left")
        m["src"] = np.where(m["rank"].notna(), "pref", "sharp_mean")
        pieces.append(m)
    ser = pd.concat(pieces, ignore_index=True)
    return ser


def main():
    for target in (OUT, META):
        if os.path.exists(target):
            raise SystemExit(f"NO-OVERWRITE guard: refusing existing {target}")
    os.makedirs(V7DIR, exist_ok=True)

    panel = load_panel_with_home()
    pro = panel[panel["sport"].isin(PRO_SPORTS)].copy()
    game_keys = sorted(pro["game_key"].unique())
    print(f"panel pro rows={len(pro)} games={len(game_keys)}")

    # ---- consensus event ids --------------------------------------------
    cons = pd.read_parquet(os.path.join(FR, "matchup_rating_work",
                                        "consensus_games.parquet"),
                           columns=["sport", "event_id", "et_date",
                                    "home_code", "away_code"])
    cons = cons[cons["sport"].isin(PRO_SPORTS)].drop_duplicates(
        ["sport", "et_date", "home_code", "away_code"])
    gm = pro[["game_key", "sport", "sd", "home_team", "away_team"]].drop_duplicates()
    j = gm.merge(cons, left_on=["sport", "sd", "home_team", "away_team"],
                 right_on=["sport", "et_date", "home_code", "away_code"],
                 how="inner")
    j = j.drop_duplicates(["game_key", "event_id"])
    print(f"game->event matches: {j['game_key'].nunique()}/{len(game_keys)}")
    ev_map = j.set_index("game_key")["event_id"].to_dict()
    home_map = j.drop_duplicates("game_key").set_index("game_key")[
        "home_team"].to_dict()

    pro["event_id"] = pro["game_key"].map(ev_map)
    _home = pro["game_key"].map(home_map)
    pro["is_home"] = pd.Series([None if pd.isna(h) else bool(t == h)
                                for t, h in zip(pro["team"], _home)],
                               index=pro.index)

    # ---- kalshi ask history ---------------------------------------------
    print("extracting kalshi ask history ...")
    hist = extract_kalshi_history([k for k in game_keys if k in ev_map])
    print(f"  history rows={len(hist)} tickers={hist['ticker'].nunique()} "
          f"snapshots={hist['snapshot_id'].nunique()}")

    # ---- sharp book series ----------------------------------------------
    print("loading sharp-book snapshots ...")
    ser = load_book_series(list(ev_map.values()))
    print(f"  book series rows={len(ser)} events={ser['event_id'].nunique()}")

    # ---- t_k and kalshi t0 ask ------------------------------------------
    pro["tk"] = pd.to_datetime(pro["snapshot_ts_utc"], utc=True,
                               format="mixed")
    lk = pro[["ticker", "tk"]].drop_duplicates()
    hist_s = hist[["ticker", "ts", "yes_ask"]].sort_values("ts")
    lk = lk.sort_values("tk")
    k0 = pd.merge_asof(lk, hist_s, left_on="tk", right_on="ts", by="ticker",
                       direction="backward",
                       tolerance=pd.Timedelta(minutes=K0_MAX_LAG_MIN))
    k0["k0_lag_min"] = (k0["tk"] - k0["ts"]).dt.total_seconds() / 60.0
    k0.loc[k0["k0_lag_min"] < K0_MIN_LAG_MIN, ["ts", "yes_ask"]] = np.nan
    k0 = k0.rename(columns={"ts": "k0_ts", "yes_ask": "k0_ask"})
    pro = pro.merge(k0[["ticker", "tk", "k0_ts", "k0_ask", "k0_lag_min"]],
                    on=["ticker", "tk"], how="left")

    # ---- book t1 / t0 ----------------------------------------------------
    sp_ser = ser[ser["kind"] == "spread"][["event_id", "ts", "line_val",
                                           "n_books", "src"]].rename(
        columns={"line_val": "b1"})
    to_ser = ser[ser["kind"] == "total"][["event_id", "ts", "line_val",
                                          "n_books", "src"]].rename(
        columns={"line_val": "b1"})

    def attach_book(df_sub, bser):
        left = df_sub[["ticker", "event_id", "tk"]].drop_duplicates()
        left = left.sort_values("tk")
        b = bser.sort_values("ts")
        m = pd.merge_asof(left, b, left_on="tk", right_on="ts",
                          by="event_id", direction="backward",
                          tolerance=pd.Timedelta(minutes=T1_MAX_LAG_MIN))
        m = m.rename(columns={"ts": "t1_ts", "n_books": "t1_books",
                              "src": "t1_src"})
        m["t1_lag_min"] = (m["tk"] - m["t1_ts"]).dt.total_seconds() / 60.0
        # t0: latest book <= tk - 60min, lag from tk in [30,180]
        m["target0"] = m["tk"] - pd.Timedelta(minutes=60)
        b0 = b.rename(columns={"ts": "ts0", "b1": "b0", "n_books": "t0_books",
                               "src": "t0_src"})
        m2 = pd.merge_asof(m.sort_values("target0"),
                           b0.sort_values("ts0"), left_on="target0",
                           right_on="ts0", by="event_id",
                           direction="backward",
                           tolerance=pd.Timedelta(minutes=T0_MAX_LAG_MIN))
        m2["t0_lag_min"] = (m2["tk"] - m2["ts0"]).dt.total_seconds() / 60.0
        m2.loc[m2["t0_lag_min"] < T0_MIN_LAG_MIN, ["ts0", "b0"]] = np.nan
        m2.loc[m2["ts0"] >= m2["t1_ts"], ["ts0", "b0"]] = np.nan
        return m2

    spm = attach_book(pro[pro["market_type"] == "spread"], sp_ser)
    tom = attach_book(pro[pro["market_type"] == "total"], to_ser)

    # ---- p_book / edge / gap --------------------------------------------
    def finish(df_sub, book_map, is_spread):
        d = df_sub.copy()
        bm = book_map.drop(columns=[c for c in ("target0",) if c in book_map])
        d = d.merge(bm, on=["ticker", "event_id", "tk"], how="left")
        sigma = pd.to_numeric(d["sigma_hist"], errors="coerce")
        L = pd.to_numeric(d["line"], errors="coerce")
        if is_spread:
            home_pt = d["b1"]
            m1 = np.where(d["is_home"].eq(True), -home_pt, home_pt)
            m0 = np.where(d["is_home"].eq(True), -d["b0"], d["b0"])
        else:
            m1 = d["b1"]
            m0 = d["b0"]
        d["p_t1"] = [p_rung(l, m, s) for l, m, s in zip(L, m1, sigma)]
        d["p_t0"] = [p_rung(l, m, s) for l, m, s in zip(L, m0, sigma)]
        ya = pd.to_numeric(d["yes_ask"], errors="coerce")
        d["edge"] = d["p_t1"] - ya
        d["sharp_move"] = d["p_t1"] - d["p_t0"]
        d["kalshi_move"] = ya - pd.to_numeric(d["k0_ask"], errors="coerce")
        d["gap"] = d["sharp_move"] - d["kalshi_move"]
        return d

    sp_rows = finish(pro[pro["market_type"] == "spread"], spm, True)
    to_rows = finish(pro[pro["market_type"] == "total"], tom, False)
    sb = pd.concat([sp_rows, to_rows], ignore_index=True)

    keep_cols = ["ticker", "game_key", "sport", "market_type", "team", "line",
                 "sd", "bucket", "depth", "main_line_rank", "sigma_hist",
                 "yes_ask", "yes_bid", "no_ask", "y", "snapshot_ts_utc",
                 "event_id", "is_home", "t1_ts", "t1_lag_min", "t1_books",
                 "t1_src", "t0_ts", "t0_lag_min", "t0_books", "k0_ts",
                 "k0_lag_min", "k0_ask", "p_t1", "p_t0", "edge",
                 "sharp_move", "kalshi_move", "gap"]
    sb = sb[[c for c in keep_cols if c in sb.columns]]
    sb.to_parquet(OUT, index=False)

    meta = dict(
        panel_pro_rows=int(len(pro)), panel_pro_games=len(game_keys),
        games_matched_event=int(j["game_key"].nunique()),
        history_rows=int(len(hist)),
        book_series_rows=int(len(ser)),
        book_events=int(ser["event_id"].nunique()),
        out_rows=int(len(sb)),
        with_event=int(sb["event_id"].notna().sum()),
        with_edge=int(sb["edge"].notna().sum()),
        with_gap=int(sb["gap"].notna().sum()),
        by_sport={k: int(v) for k, v in sb["sport"].value_counts().items()},
        t1_lag_min_median=float(sb["t1_lag_min"].median())
        if sb["t1_lag_min"].notna().any() else None,
        t0_lag_min_median=float(sb["t0_lag_min"].median())
        if sb["t0_lag_min"].notna().any() else None,
        k0_lag_min_median=float(sb["k0_lag_min"].median())
        if sb["k0_lag_min"].notna().any() else None,
        t1_src_counts={k: int(v) for k, v in
                       sb["t1_src"].value_counts(dropna=False).items()},
        predeclared=dict(sharp_pref=PREF, sharp_set=SHARP_SET,
                         t1_max_lag_min=T1_MAX_LAG_MIN,
                         t0_window_min=[T0_MIN_LAG_MIN, T0_MAX_LAG_MIN],
                         k0_window_min=[K0_MIN_LAG_MIN, K0_MAX_LAG_MIN],
                         sports=list(PRO_SPORTS)),
        max_sd=str(sb["sd"].max()),
        synthetic_ask_used=False)
    with open(META, "w") as f:
        json.dump(meta, f, indent=1, default=str)
    print(json.dumps(meta, indent=1, default=str))


if __name__ == "__main__":
    main()
