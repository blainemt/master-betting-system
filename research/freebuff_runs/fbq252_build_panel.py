#!/usr/bin/env python3
"""FBQ-252 step 1: build entry->late passive-quote pair panel.

Research only. odds_hist.db opened STRICTLY read-only (URI mode=ro).
Writes only under research/freebuff_runs/fbq252_work/.

Pair construction mirrors FBQ-217 (raw implied prob, mean across books per
snapshot, per-side series, early = latest snapshot with mtt>360, mid = latest
with 60<=mtt<=360, late = latest pre-tip snapshot with 0<=mtt<60; Nov 28-29
excluded by ET date). Adds: time-to-tip sub-bucket of the entry snapshot,
no-vig probabilities, cross-book dispersion / sharp-vs-soft features at entry,
prior line velocity, and realized outcomes joined from fs_parlay_legs.parquet
(read-only parquet, keyed on ET date + normalized player + market + line).
"""
import os
import re
import sqlite3
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(os.path.dirname(os.path.abspath(__file__)))
WORK = HERE / "fbq252_work"
WORK.mkdir(parents=True, exist_ok=True)
DB = "/workspace/master-betting/data/odds_hist.db"
SPORTS_DB = {"NBA": "basketball_nba", "NHL": "icehockey_nhl", "NFL": "americanfootball_nfl"}
MKT_MAP = {
    "NBA": {"player_points": "pts", "player_rebounds": "reb", "player_assists": "ast", "player_threes": "tpm"},
    "NHL": {"player_points": "player_points", "player_shots_on_goal": "player_shots_on_goal"},
    "NFL": {"player_reception_yds": "player_reception_yds", "player_receptions": "player_receptions",
            "player_rush_yds": "player_rush_yds"},
}
SHARP = {"betonlineag", "bovada"}
RETAIL = {"draftkings", "fanduel", "betmgm"}
BAD_MD = {"11-28", "11-29"}


def imp_raw(american):
    x = np.asarray(american, float)
    return np.where(x > 0, 100.0 / (x + 100.0), np.where(x < 0, -x / (-x + 100.0), np.nan))


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-z0-9 ]", "", s.lower())
    return re.sub(r"\s+", " ", s).strip()


def load_quotes():
    uri = f"file:{DB}?mode=ro"
    con = sqlite3.connect(uri, uri=True)
    parts = []
    try:
        for sp, dbs in SPORTS_DB.items():
            x = pd.read_sql_query(
                "SELECT event_id, commence_time, snapshot_ts, book, market, player, line, over_price, under_price "
                "FROM prop_lines WHERE sport=?", con, params=[dbs])
            x["sport"] = sp
            parts.append(x)
    finally:
        con.close()
    q = pd.concat(parts, ignore_index=True)
    q["ct"] = pd.to_datetime(q["commence_time"], utc=True)
    q["st"] = pd.to_datetime(q["snapshot_ts"], utc=True)
    q["mtt"] = (q["ct"] - q["st"]).dt.total_seconds() / 60.0
    q = q[q.mtt >= 0].copy()
    q["date"] = q["ct"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    q = q[~q["date"].str[5:].isin(BAD_MD)].copy()
    q["line_r"] = q["line"].astype(float).round(3)
    po = imp_raw(q["over_price"].to_numpy(float))
    pu = imp_raw(q["under_price"].to_numpy(float))
    ok = np.isfinite(po) & np.isfinite(pu) & (po > 0) & (pu > 0)
    q = q[ok].copy()
    po, pu = po[ok], pu[ok]
    q["nv_over"] = po / (po + pu)
    q["hold"] = po + pu - 1.0
    q["name_norm"] = q["player"].map(norm_name)
    q["mkt"] = [MKT_MAP[s].get(m) for s, m in zip(q["sport"], q["market"])]
    q = q[q.mkt.notna()].copy()
    q["book_sharp"] = q.book.isin(SHARP).astype(int)
    q["book_retail"] = q.book.isin(RETAIL).astype(int)
    # long format: one row per side
    q["over_raw"] = po
    q["under_raw"] = pu
    base = ["sport", "event_id", "date", "name_norm", "player", "mkt", "market", "line_r", "book",
            "book_sharp", "book_retail", "mtt", "st", "nv_over", "hold"]
    over = q[base + ["over_raw"]].rename(columns={"over_raw": "p_raw"})
    over["side"] = "over"
    over["nv"] = over["nv_over"]
    under = q[base + ["under_raw"]].rename(columns={"under_raw": "p_raw"})
    under["side"] = "under"
    under["nv"] = 1.0 - over["nv_over"].to_numpy()
    lq = pd.concat([over, under], ignore_index=True).drop(columns=["nv_over"])
    return lq


def snapshot_agg(lq):
    key = ["sport", "event_id", "date", "name_norm", "player", "mkt", "market", "line_r", "side", "st"]
    lq = lq.copy()
    lq["p_sh"] = np.where(lq.book_sharp == 1, lq.p_raw, np.nan)
    lq["p_rt"] = np.where(lq.book_retail == 1, lq.p_raw, np.nan)
    g = lq.groupby(key, as_index=False).agg(
        mtt=("mtt", "first"), n_books=("book", "nunique"),
        p=("p_raw", "mean"), nv=("nv", "mean"), p_std=("p_raw", "std"),
        p_min=("p_raw", "min"), p_max=("p_raw", "max"),
        p_sharp=("p_sh", "mean"), p_soft=("p_rt", "mean"),
    )
    g["p_std"] = g["p_std"].fillna(0.0)
    g["sr_gap"] = g["p_sharp"] - g["p_soft"]
    return g


def build_pairs(sn):
    key = ["sport", "event_id", "date", "name_norm", "player", "mkt", "market", "line_r", "side"]
    sn = sn.sort_values(key + ["mtt"]).copy()
    late_pool = sn[(sn.mtt >= 0) & (sn.mtt < 60)]
    # latest pre-tip snapshot in late window = min mtt
    late = late_pool.sort_values("mtt").groupby(key, as_index=False).first()
    late = late[key + ["mtt", "p", "nv", "st"]].rename(columns={"mtt": "mtt_late", "p": "p_late",
                                                               "nv": "nv_late", "st": "st_late"})
    entries = []
    for name, lo, hi in [("early", 360.0, np.inf), ("mid", 60.0, 360.0)]:
        pool = sn[(sn.mtt > lo) & (sn.mtt <= hi)] if name == "early" else sn[(sn.mtt >= lo) & (sn.mtt <= hi)]
        e = pool.sort_values("mtt").groupby(key, as_index=False).first()  # latest in window
        e["entry_window"] = name
        entries.append(e)
    ent = pd.concat(entries, ignore_index=True)
    # prior line velocity: earliest snapshot strictly earlier than the entry (larger mtt)
    prior = sn.sort_values("mtt", ascending=False).groupby(key, as_index=False).first()
    prior = prior[key + ["p", "mtt"]].rename(columns={"p": "p_first", "mtt": "mtt_first"})
    ent = ent.merge(prior, on=key, how="left")
    pr = ent.merge(late, on=key, how="inner")
    pr = pr.rename(columns={"p": "p_entry", "nv": "nv_entry", "mtt": "mtt_entry", "st": "st_entry"})
    pr = pr[pr.p_entry.between(0.01, 0.99)].copy()
    pr["vel_c"] = np.where((pr.mtt_first > pr.mtt_entry + 1e-6),
                           100.0 * (pr.p_entry - pr.p_first), np.nan)
    bins = [0, 60, 120, 360, 720, np.inf]
    labels = ["T0_60-120", "T1_120-360", "T2_360-720", "T3_720+"]
    pr["tip_bucket"] = pd.cut(pr.mtt_entry, bins=[60, 120, 360, 720, np.inf], labels=labels, right=False).astype(str)
    return pr


def attach_outcomes(pr):
    cols = ["sport", "date", "gid", "entity", "market", "line", "actual", "season", "hit", "side"]
    fs = pd.read_parquet(HERE / "fs_parlay_legs.parquet", columns=cols)
    fs = fs[fs.sport.isin(["NBA", "NHL", "NFL"])].copy()
    fs["date"] = fs["date"].astype(str)
    fs["name_norm"] = fs["entity"].map(norm_name)
    fs["line_r"] = fs["line"].astype(float).round(3)
    fs = fs[fs.actual.notna() & (fs.actual != fs.line)].copy()
    fs["y_over"] = (fs.actual > fs.line).astype(int)
    fs["gid"] = fs.gid.astype(str)
    fs = fs.drop_duplicates(["sport", "date", "name_norm", "market", "line_r"])
    fs = fs[["sport", "date", "name_norm", "market", "line_r", "y_over", "gid", "season", "actual"]]
    fs = fs.rename(columns={"market": "mkt_fs"})
    m = pr.merge(fs, left_on=["sport", "date", "name_norm", "mkt", "line_r"],
                 right_on=["sport", "date", "name_norm", "mkt_fs", "line_r"], how="left")
    m = m.drop(columns=["mkt_fs"], errors="ignore")
    return m


def main():
    lq = load_quotes()
    print("quote-side rows", len(lq), flush=True)
    sn = snapshot_agg(lq)
    print("snapshot rows", len(sn), flush=True)
    pr = build_pairs(sn)
    print("pairs (pre-outcome)", len(pr), pr.groupby(["sport", "entry_window"]).size().to_dict(), flush=True)
    m = attach_outcomes(pr)
    m["matched"] = m.y_over.notna()
    print("outcome match rate by sport", m.groupby("sport").matched.mean().round(3).to_dict(), flush=True)
    y0 = m["date"].str[:4].astype(int) - (m["date"].str[5:7].astype(int) < 9).astype(int)
    m["season_odds"] = y0.astype(str) + "-" + ((y0 + 1) % 100).astype(str).str.zfill(2)
    m.to_parquet(WORK / "pairs_all.parquet", index=False)
    print("wrote", WORK / "pairs_all.parquet", len(m), flush=True)


if __name__ == "__main__":
    main()
