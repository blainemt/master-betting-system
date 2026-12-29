#!/usr/bin/env python3
"""GH-029 panel builder: read-only multi-book prop snapshots -> compact panels.

Reads data/odds_hist.db strictly read-only via URI mode=ro + PRAGMA query_only=ON.
Outcomes come from derived fs_parlay_work/stage/fs_parlay_base_{NBA,NHL,NFL}.parquet
(ET-date aligned, event_id keys; no raw box JSON slicing).
Writes only under research/freebuff_runs/gh029_work/.
"""
import os, re, time, unicodedata, sqlite3
import numpy as np
import pandas as pd

HERE = "/workspace/master-betting/research/freebuff_runs"
WORK = os.path.join(HERE, "gh029_work")
DB_URI = "file:/workspace/master-betting/data/odds_hist.db?mode=ro"
os.makedirs(WORK, exist_ok=True)

SPORTS = {
    "basketball_nba": ("NBA", {
        "player_points": "NBA_points", "player_rebounds": "NBA_rebounds",
        "player_assists": "NBA_assists", "player_threes": "NBA_threes"}),
    "icehockey_nhl": ("NHL", {
        "player_points": "NHL_points", "player_shots_on_goal": "NHL_sog"}),
    "americanfootball_nfl": ("NFL", {
        "player_reception_yds": "NFL_reception_yds",
        "player_receptions": "NFL_receptions", "player_rush_yds": "NFL_rush_yds"}),
}


def norm_name(x):
    x = unicodedata.normalize("NFKD", str(x)).encode("ascii", "ignore").decode().lower()
    x = re.sub(r"\([^)]*\)", " ", x)
    x = re.sub(r"\btotal\b", " ", x)
    x = re.sub(r"\b(jr|sr|ii|iii|iv|v)\.?\b", " ", x)
    x = re.sub(r"\b([a-z])\.", r"\1 ", x)
    x = re.sub(r"[^a-z0-9 ]", " ", x)
    return re.sub(r"\s+", " ", x).strip()


def am2p(a):
    a = np.asarray(a, dtype=float)
    out = np.full(a.shape, np.nan, dtype=float)
    pos = a > 0
    neg = a < 0
    out[pos] = 100.0 / (a[pos] + 100.0)
    out[neg] = (-a[neg]) / ((-a[neg]) + 100.0)
    return out


def season_of(dates):
    y = dates.str[:4].astype(int).values
    m = dates.str[5:7].astype(int).values
    yy = np.where(m >= 8, y, y - 1)
    return pd.Series([f"{v}-{str((v + 1) % 100).zfill(2)}" for v in yy], index=dates.index)


def build_sport(sport):
    tag, mm = SPORTS[sport]
    con = sqlite3.connect(DB_URI, uri=True)
    con.execute("PRAGMA query_only=ON")
    d = pd.read_sql_query(
        "select event_id, commence_time, book, market, player, line, over_price, under_price, snapshot_ts "
        "from prop_lines where sport = ?", con, params=(sport,))
    con.close()
    n_raw = len(d)
    d["pn"] = d["player"].map(norm_name)
    d["ms"] = d["market"].map(mm)
    d["snap"] = pd.to_datetime(d["snapshot_ts"], utc=True)
    d["ct"] = pd.to_datetime(d["commence_time"], utc=True)
    post = d["snap"] > d["ct"]
    n_post = int(post.sum())
    d = d[~post].copy()
    d["date_et"] = d["ct"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    d["season"] = season_of(d["date_et"])
    d["line"] = pd.to_numeric(d["line"], errors="coerce")
    d = d[np.isfinite(d["line"])].copy()

    po = am2p(d["over_price"].values)
    pu = am2p(d["under_price"].values)
    d["po"] = po.astype("float32")
    d["pu"] = pu.astype("float32")
    bad_price = (~np.isfinite(po)) | (~np.isfinite(pu)) | (po < 0.01) | (po > 0.99) | (pu < 0.01) | (pu > 0.99) \
        | (d["over_price"].abs().values > 5000) | (d["under_price"].abs().values > 5000)
    d["conflict_price"] = bad_price
    overround = po + pu
    d["overround"] = overround.astype("float32")
    # invalid overround dropped from analysis universe (FBQ-011 bounds -0.02..0.50)
    ok_or = np.isfinite(overround) & (overround >= 0.98) & (overround <= 1.50)
    d = d[(~d["conflict_price"]) & ok_or].copy()
    d["overround"] = d["overround"].astype("float32")
    d["pnv"] = (d["po"] / (d["po"] + d["pu"])).astype("float32")

    # normalized duplicate detection at same book/event/market/player/snapshot
    dupkey = ["event_id", "book", "ms", "pn", "snap"]
    d["_dup_n"] = d.groupby(dupkey)["line"].transform("size")
    d["conflict_dup"] = d["_dup_n"] > 1
    d.drop(columns=["_dup_n"], inplace=True)
    # remove exact same-book/same-line duplicate rows so consensus counts books once;
    # kept row retains conflict_dup=True so gates reject the pair.
    d = d.drop_duplicates(subset=["event_id", "book", "ms", "pn", "snap", "line"], keep="first").copy()

    # snapshot ordering per event
    srank = d[["event_id", "snap"]].drop_duplicates().sort_values(["event_id", "snap"])
    srank["ev_pos"] = srank.groupby("event_id").cumcount() + 1
    d = d.merge(srank, on=["event_id", "snap"], how="left")
    d["n_snap_ev"] = d.groupby("event_id")["snap"].transform("nunique").astype("int8")
    d["ev_pos"] = d["ev_pos"].astype("int8")
    d["lead_min"] = ((d["ct"] - d["snap"]).dt.total_seconds() / 60.0).astype("float32")

    # exact-key consensus across books (same event/snapshot/market/pn/line)
    grp = ["event_id", "snap", "ms", "pn", "line"]
    g = d.groupby(grp, sort=False)["pnv"].agg(psum="sum", nb="count", pmed="median", pmean="mean").reset_index()
    d = d.merge(g, on=grp, how="left")
    d["nb"] = d["nb"].astype("int16")
    peers = d["nb"] - 1
    d["cons"] = np.where(peers >= 2, (d["psum"] - d["pnv"]) / peers, np.nan).astype("float32")
    d["cons_med"] = d["pmed"].astype("float32")
    d["cons_mean"] = d["pmean"].astype("float32")
    d["dev"] = (d["pnv"] - d["cons"]).astype("float32")
    d["edge_over"] = (d["cons"] - d["po"]).astype("float32")
    d["edge_under"] = ((1.0 - d["cons"]) - d["pu"]).astype("float32")
    d["edge"] = np.maximum(d["edge_over"], d["edge_under"]).astype("float32")
    side = (d["edge_under"].values > d["edge_over"].values).astype("int8")
    d["side"] = side
    d["raw_p"] = np.where(side == 0, d["po"], d["pu"]).astype("float32")
    d["fair_p"] = np.where(side == 0, d["cons"], 1.0 - d["cons"]).astype("float32")
    d["conflict_hold"] = (d["overround"] > 1.12) | (d["overround"] < 1.03)
    d["conflict_outlier8"] = d["dev"].abs() >= 0.08
    d["conflict_outlier10"] = d["dev"].abs() >= 0.10

    d["sport"] = tag
    # transitions for multi-snapshot events (also quote age for all multi rows)
    multi = d[d["n_snap_ev"] >= 3].copy()
    multi = multi.sort_values(["event_id", "book", "ms", "pn", "snap"]).reset_index(drop=True)
    mkey = ["event_id", "book", "ms", "pn"]
    g2 = multi.groupby(mkey, sort=False)
    for c in ["line", "over_price", "under_price", "po", "pu", "pnv", "cons", "snap", "ct", "ev_pos", "lead_min"]:
        multi["next_" + c] = g2[c].shift(-1)
        multi["prev_" + c] = g2[c].shift(1)
    multi["has_prev"] = multi["prev_snap"].notna()
    multi["has_next"] = multi["next_snap"].notna()
    multi["gap_h"] = ((multi["snap"] - multi["prev_snap"]).dt.total_seconds() / 3600.0).astype("float32")
    multi["next_gap_h"] = ((multi["next_snap"] - multi["snap"]).dt.total_seconds() / 3600.0).astype("float32")
    same_line = multi["line"] == multi["prev_line"]
    same_ov = multi["over_price"] == multi["prev_over_price"]
    same_un = multi["under_price"] == multi["prev_under_price"]
    multi["same_all"] = multi["has_prev"] & same_line & same_ov & same_un
    multi["one_sided"] = multi["has_prev"] & same_line & (same_ov ^ same_un)
    multi["line_chg_prices_same"] = multi["has_prev"] & (~same_line) & same_ov & same_un
    multi["conflict_asym"] = multi["one_sided"]
    multi["conflict_linechg_samep"] = multi["line_chg_prices_same"]
    # quote age observed since last quote change (first observed snapshot age=0)
    changed = ~(same_line & same_ov & same_un)
    changed.iloc[0] = True
    # handle first row of each key: groupby cumcount == 0
    first_row = (g2.cumcount() == 0).values if hasattr(g2, "cumcount") else None
    first_row = multi.groupby(mkey, sort=False).cumcount().values == 0
    changed = changed.values | first_row
    last_change = np.zeros(len(multi), dtype="int64")
    snap_ns = multi["snap"].astype("int64").values
    # iterate group boundaries vectorized via groupby indices
    idx = multi.groupby(mkey, sort=False).indices
    for _, ix in idx.items():
        lc = snap_ns[ix[0]]
        for j, r in enumerate(ix):
            if changed[r]:
                lc = snap_ns[r]
            last_change[r] = lc
    # snap dtype is datetime64[us, UTC] in this pandas build -> microseconds
    unit_per_min = 60_000_000.0 if str(multi["snap"].dtype).find("[us") >= 0 else 60_000_000_000.0
    multi["quote_age_min"] = ((snap_ns - last_change) / unit_per_min).astype("float32")
    # stale vs consensus: book unchanged from prev while consensus moved >=1pp
    multi["d_cons_prev"] = (multi["cons"] - multi["prev_cons"]).astype("float32")
    multi["stale_cons_1pp"] = multi["same_all"] & (multi["d_cons_prev"].abs() >= 0.01)
    multi["stale_cons_05pp"] = multi["same_all"] & (multi["d_cons_prev"].abs() >= 0.005)
    multi["next_dev"] = (multi["next_pnv"] - multi["next_cons"]).astype("float32")
    multi["prev_dev"] = (multi["prev_pnv"] - multi["prev_cons"]).astype("float32")
    # closing consensus for exact line at event's final snapshot
    last_pos = d["ev_pos"] == d["n_snap_ev"]
    close = d[last_pos].groupby(["event_id", "ms", "pn", "line"], sort=False)["pnv"].median().rename("close_cons").reset_index()
    d = d.merge(close, on=["event_id", "ms", "pn", "line"], how="left")
    multi = multi.merge(close, on=["event_id", "ms", "pn", "line"], how="left")
    multi["close_fair_side"] = np.where(multi["side"] == 0, multi["close_cons"], 1.0 - multi["close_cons"]).astype("float32")
    multi["clv_entry"] = (multi["close_fair_side"] - multi["raw_p"]).astype("float32")

    # outcome merge from derived parlay base (ET-date verified elsewhere)
    b = pd.read_parquet(os.path.join(HERE, "fs_parlay_work/stage", f"fs_parlay_base_{tag}.parquet"),
                        columns=["event_id", "player", "market_short", "line", "y_over", "actual", "date", "season"])
    b["pn"] = b["player"].map(norm_name)
    b["line"] = pd.to_numeric(b["line"], errors="coerce")
    b = b.drop_duplicates(["event_id", "market_short", "pn", "line"])
    b = b.rename(columns={"market_short": "ms", "season": "season_base", "date": "date_base"})
    for frame in (d, multi):
        pass
    d = d.merge(b[["event_id", "ms", "pn", "line", "y_over", "actual", "season_base", "date_base"]],
                on=["event_id", "ms", "pn", "line"], how="left")
    multi = multi.merge(b[["event_id", "ms", "pn", "line", "y_over", "actual", "season_base", "date_base"]],
                        on=["event_id", "ms", "pn", "line"], how="left")
    d["y_side"] = np.where(d["side"] == 0, d["y_over"], 1.0 - d["y_over"])
    multi["y_side"] = np.where(multi["side"] == 0, multi["y_over"], 1.0 - multi["y_over"])

    # bring trajectory attrs (quote age, conflicts/staleness) back to main panel
    add_cols = ["quote_age_min", "conflict_asym", "conflict_linechg_samep", "stale_cons_1pp",
                "stale_cons_05pp", "gap_h", "next_gap_h", "prev_dev", "next_dev", "has_prev", "has_next"]
    mm = multi[["event_id", "book", "ms", "pn", "snap", "line"] + add_cols].copy()
    d = d.merge(mm, on=["event_id", "book", "ms", "pn", "snap", "line"], how="left")
    d["quote_age_min"] = d["quote_age_min"].fillna(0.0).astype("float32")
    for c in ["conflict_asym", "conflict_linechg_samep", "stale_cons_1pp", "stale_cons_05pp", "has_prev", "has_next"]:
        d[c] = d[c].fillna(False).astype(bool)
    # future CLV only for pre-closing multi snapshots with same-line closing consensus
    d["clv_entry"] = np.where(d["ev_pos"] < d["n_snap_ev"],
                              np.where(d["side"] == 0, d["close_cons"], 1.0 - d["close_cons"]) - d["raw_p"], np.nan).astype("float32")
    d["is_closing"] = (d["ev_pos"] == d["n_snap_ev"]).astype(bool)

    # slim columns
    keep = ["sport", "season", "date_et", "event_id", "book", "market", "ms", "pn", "line",
            "over_price", "under_price", "snap", "lead_min", "ev_pos", "n_snap_ev", "nb",
            "po", "pu", "pnv", "overround", "cons", "cons_med", "cons_mean", "dev",
            "edge_over", "edge_under", "edge", "side", "raw_p", "fair_p",
            "conflict_price", "conflict_dup", "conflict_hold", "conflict_outlier8",
            "conflict_outlier10", "y_over", "actual", "y_side", "close_cons",
            "season_base", "date_base", "quote_age_min", "conflict_asym",
            "conflict_linechg_samep", "stale_cons_1pp", "stale_cons_05pp", "has_prev",
            "gap_h", "next_gap_h", "prev_dev", "next_dev", "clv_entry", "is_closing"]
    d["sport"] = tag
    for c in ["season", "date_et", "event_id", "book", "market", "ms", "pn", "season_base", "date_base"]:
        d[c] = d[c].astype("category")
    d["snap"] = d["snap"].astype("int64")
    out = d[keep].copy()
    out.to_parquet(os.path.join(WORK, f"panel_{tag}.parquet"), index=False)

    mkeep = [c for c in keep if c in multi.columns] + ["prev_snap", "next_snap", "prev_line", "next_line", "prev_over_price", "next_over_price",
                    "prev_under_price", "next_under_price", "prev_pnv", "next_pnv", "prev_cons", "next_cons",
                    "prev_ev_pos", "next_ev_pos", "prev_lead_min", "next_lead_min", "has_prev", "has_next",
                    "gap_h", "next_gap_h", "same_all", "one_sided", "line_chg_prices_same",
                    "conflict_asym", "conflict_linechg_samep", "quote_age_min", "d_cons_prev",
                    "stale_cons_1pp", "stale_cons_05pp", "next_dev", "prev_dev", "close_fair_side", "clv_entry"]
    for c in ["prev_snap", "next_snap"]:
        multi[c] = multi[c].astype("int64")
    mkeep = list(dict.fromkeys(mkeep))
    mout = multi[mkeep].copy()
    mout.to_parquet(os.path.join(WORK, f"panel_multi_{tag}.parquet"), index=False)

    return dict(sport=tag, raw_rows=n_raw, post_tip_dropped=n_post, panel_rows=int(len(out)),
                events=int(d["event_id"].nunique()), dates=int(d["date_et"].nunique()),
                matched_outcome_rows=int(out["y_over"].notna().sum()),
                matched_outcome_rate=float(out["y_over"].notna().mean()),
                multi_rows=int(len(mout)), multi_events=int(multi["event_id"].nunique()),
                multi_matched=int(mout["y_over"].notna().sum()),
                multi_seasons=multi.drop_duplicates("event_id").groupby("season", observed=True)["event_id"].nunique().to_dict(),
                conflict_price_dropped=int(bad_price.sum()))


if __name__ == "__main__":
    t0 = time.time()
    out = {}
    for sp in SPORTS:
        info = build_sport(sp)
        out[sp] = {k: (v if not hasattr(v, "item") else v.item()) for k, v in info.items()}
        print(sp, info, flush=True)
    import json
    with open(os.path.join(WORK, "build_summary.json"), "w") as fh:
        json.dump(out, fh, indent=2, default=str)
    print("elapsed", round(time.time() - t0, 1))
