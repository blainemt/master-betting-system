#!/usr/bin/env python3
"""CLA-041 tables: NBA sharp-book closing lines and player-prop alt floors.

READ-ONLY. In-memory DuckDB over parquet under data/odds_api_historical/.
Opens no SQLite/DuckDB file (checkpoint.sqlite included). Writes CSVs to --out
(default: ./out beside this script).

UNTESTED: written in a session where python3 was refused. Each table runs in
its own try block, prints the error and continues.

  python3 q01_cla041_tables.py                      # I, G1, P1, P2, L
  python3 q01_cla041_tables.py --scores s.csv       # + G3
  python3 q01_cla041_tables.py --boxscores b.csv    # + D
Optional inputs:
  --scores     CSV event_id,home_score,away_score            (final, incl. OT)
  --boxscores  CSV event_id,player,pts,reb,ast,fg3m          (player = Odds API name)
Table K (Kalshi cells) and G2 are specified in the report (section 7) and are
NOT implemented here: K needs a ticker->(player, stat, threshold) parser that
must be checked against forward_tracker/log.jsonl before it is trusted.
"""
import argparse
import os
import traceback
from statistics import NormalDist

import duckdb
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
ROOT = os.path.join(REPO, "data", "odds_api_historical")
N = NormalDist()
SEED = 20261226
# [H] dispersion prior sigma = A * sqrt(line + 1). Points 31.5 -> 8.6. Table L tests it.
SIGMA_A = {"player_points": 1.5, "player_rebounds": 1.25, "player_assists": 1.25, "player_threes": 1.15}
STAT_COL = {"player_points": "pts", "player_rebounds": "reb", "player_assists": "ast", "player_threes": "fg3m"}
BANDS = [0.85, 0.90, 0.94, 0.96, 0.98]


def connect():
    con = duckdb.connect(":memory:")
    con.execute("CREATE MACRO rawp(a) AS CASE WHEN a < 0 THEN -a / (-a + 100.0) ELSE 100.0 / (a + 100.0) END")
    eo = os.path.join(ROOT, "event_odds", "sport=nba", "kind=*", "*.parquet")
    gs = os.path.join(ROOT, "game_snapshots", "sport=nba", "*.parquet")
    cols = [r[0] for r in con.execute(
        f"DESCRIBE SELECT * FROM read_parquet('{eo}', union_by_name=true, hive_partitioning=false)").fetchall()]
    who = "COALESCE(" + ", ".join(c for c in ("description", "player") if c in cols) + ")"
    con.execute(f"""
        CREATE VIEW eo AS
        SELECT kind, event_id, home_team, away_team, bookmaker, market, outcome, {who} AS who,
               CAST(point AS DOUBLE) AS point, CAST(price AS DOUBLE) AS price,
               rawp(CAST(price AS DOUBLE)) AS q,
               CAST(snapshot_ts AS TIMESTAMP) AS snap, CAST(commence_time AS TIMESTAMP) AS tip,
               TRY_CAST(book_last_update AS TIMESTAMP) AS upd
        FROM read_parquet('{eo}', union_by_name=true, hive_partitioning=false)
        WHERE bookmaker IS NOT NULL AND price IS NOT NULL
          AND CAST(snapshot_ts AS TIMESTAMP) < CAST(commence_time AS TIMESTAMP)""")
    con.execute(f"""
        CREATE VIEW gs AS
        SELECT event_id, home_team, away_team, bookmaker, market, outcome,
               CAST(point AS DOUBLE) AS point, rawp(CAST(price AS DOUBLE)) AS q,
               CAST(snapshot_ts AS TIMESTAMP) AS snap, CAST(commence_time AS TIMESTAMP) AS tip
        FROM read_parquet('{gs}', union_by_name=true, hive_partitioning=false)
        WHERE price IS NOT NULL AND CAST(snapshot_ts AS TIMESTAMP) < CAST(commence_time AS TIMESTAMP)""")
    # two-sided main props; one row per (kind, event, book, market, player) at the rung nearest 50%
    con.execute("""
        CREATE VIEW main2 AS
        WITH p AS (
          SELECT o.kind, o.event_id, o.bookmaker, o.market, o.who, o.point, o.snap, o.tip, o.upd,
                 o.q / (o.q + u.q) AS nv_over, o.q + u.q - 1 AS overround
          FROM eo o JOIN eo u USING (kind, event_id, bookmaker, market, who, point)
          WHERE o.outcome = 'Over' AND u.outcome = 'Under'
            AND o.market IN ('player_points','player_rebounds','player_assists','player_threes'))
        SELECT * FROM p
        QUALIFY ROW_NUMBER() OVER (PARTITION BY kind, event_id, bookmaker, market, who
                                   ORDER BY ABS(nv_over - 0.5)) = 1""")
    return con


def save(df, name, out):
    os.makedirs(out, exist_ok=True)
    df.to_csv(os.path.join(out, name + ".csv"), index=False)
    print(f"\n=== {name} ({len(df)} rows) ===")
    print(df.head(40).to_string(index=False))


def cluster_ci(df, col, cluster="event_id", draws=2000):
    """Game-clustered bootstrap 95% CI of mean(col)."""
    g = df.groupby(cluster)[col].agg(["sum", "count"]).to_numpy()
    if len(g) < 5:
        return (np.nan, np.nan)
    rng = np.random.default_rng(SEED)
    idx = rng.integers(0, len(g), size=(draws, len(g)))
    m = g[idx, 0].sum(axis=1) / g[idx, 1].sum(axis=1)
    return tuple(np.percentile(m, [2.5, 97.5]))


def band(p):
    for lo, hi in zip(BANDS[:-1], BANDS[1:]):
        if lo <= p < hi:
            return f"{lo:.2f}-{hi:.2f}"
    return None


def medians(con):
    """Per-book implied median and per-player consensus, by kind."""
    m = con.execute("SELECT * FROM main2").df()
    sig = m["market"].map(SIGMA_A) * np.sqrt(m["point"] + 1.0)
    m["sigma"] = sig
    m["m_book"] = m["point"] + (m["nv_over"] - 0.5) / (0.39894 / sig)
    m["fresh"] = (m["snap"] - m["upd"]).dt.total_seconds() <= 600
    m["lead_h"] = (m["tip"] - m["snap"]).dt.total_seconds() / 3600.0
    key = ["kind", "event_id", "market", "who"]
    cons = m.groupby(key).agg(cons_median=("m_book", "median"), n_books=("m_book", "size"),
                              disp_sd=("m_book", "std"), sigma=("sigma", "median"),
                              lead_h=("lead_h", "median")).reset_index()
    fresh = m[m["fresh"]].groupby(key)["m_book"].std().rename("disp_sd_fresh").reset_index()
    return m, cons.merge(fresh, on=key, how="left")


def table_I(con, out):
    save(con.execute("""SELECT kind, market, bookmaker, COUNT(*) n_rows, COUNT(DISTINCT event_id) events
                        FROM eo GROUP BY ALL ORDER BY kind, market, n_rows DESC""").df(), "I1_inventory", out)
    save(con.execute("""
        WITH r AS (SELECT kind, event_id, bookmaker, market, who, point,
                          COUNT(DISTINCT outcome) sides, MAX(CASE WHEN outcome='Over' THEN q END) q_over
                   FROM eo WHERE market LIKE 'player_%_alternate' GROUP BY ALL)
        SELECT market, bookmaker, COUNT(*) rungs, COUNT(DISTINCT event_id) events,
               AVG(CASE WHEN sides = 1 THEN 1.0 ELSE 0 END) share_one_sided,
               SUM(CASE WHEN q_over >= 0.85 AND q_over < 0.90 THEN 1 ELSE 0 END) raw_85_90,
               SUM(CASE WHEN q_over >= 0.90 AND q_over < 0.94 THEN 1 ELSE 0 END) raw_90_94,
               SUM(CASE WHEN q_over >= 0.94 AND q_over < 0.96 THEN 1 ELSE 0 END) raw_94_96,
               SUM(CASE WHEN q_over >= 0.96 AND q_over < 0.98 THEN 1 ELSE 0 END) raw_96_98
        FROM r GROUP BY ALL ORDER BY market, rungs DESC""").df(), "I2_alt_player_rungs", out)


def table_G1(con, out):
    save(con.execute("""
        WITH last AS (SELECT event_id, MAX(snap) snap FROM gs GROUP BY 1),
        ml AS (SELECT g.event_id, g.bookmaker,
                      MAX(CASE WHEN outcome = home_team THEN q END) qh,
                      MAX(CASE WHEN outcome = away_team THEN q END) qa
               FROM gs g JOIN last USING (event_id, snap) WHERE market = 'h2h' GROUP BY ALL),
        nv AS (SELECT event_id, bookmaker, qh / (qh + qa) nv_home, qh + qa - 1 overround
               FROM ml WHERE qh IS NOT NULL AND qa IS NOT NULL),
        pin AS (SELECT event_id, nv_home pin_home FROM nv WHERE bookmaker = 'pinnacle')
        SELECT bookmaker, COUNT(*) games, AVG(overround) mean_overround,
               AVG(nv_home - pin_home) mean_gap_to_pin, AVG(ABS(nv_home - pin_home)) mean_abs_gap,
               QUANTILE_CONT(ABS(nv_home - pin_home), 0.9) p90_abs_gap,
               AVG(CASE WHEN ABS(nv_home - pin_home) >= 0.02 THEN 1.0 ELSE 0 END) share_ge_2pp
        FROM nv JOIN pin USING (event_id) GROUP BY 1 HAVING COUNT(*) >= 50
        ORDER BY mean_overround""").df(), "G1_moneyline_close_vs_pinnacle", out)


def table_P(con, out):
    m, cons = medians(con)
    p1 = m[m["kind"] == "close"].groupby(["market", "bookmaker"]).agg(
        quotes=("m_book", "size"), events=("event_id", "nunique"),
        mean_overround=("overround", "mean"), fresh_share=("fresh", "mean")).reset_index()
    save(p1, "P1_main_prop_hold_by_book", out)
    c = cons[cons["kind"] == "close"]
    save(c.groupby("market").agg(players=("who", "size"), events=("event_id", "nunique"),
                                 mean_books=("n_books", "mean"), mean_disp_sd=("disp_sd", "mean"),
                                 mean_disp_sd_fresh=("disp_sd_fresh", "mean")).reset_index(),
         "P1b_consensus_dispersion", out)
    key = ["event_id", "market", "who"]
    mv = cons[cons["kind"] == "open"].merge(c, on=key, suffixes=("_open", "_close"))
    mv["move"] = mv["cons_median_close"] - mv["cons_median_open"]
    mv["lead_bucket"] = np.select([mv["lead_h_open"] >= 18, mv["lead_h_open"] >= 7], ["18h+", "7-18h"], "<7h")
    save(mv.groupby(["market", "lead_bucket"]).agg(
        n=("move", "size"), events=("event_id", "nunique"), mean_move=("move", "mean"),
        mean_abs_move=("move", lambda s: s.abs().mean()),
        share_ge_half=("move", lambda s: (s.abs() >= 0.5).mean()),
        share_ge_one=("move", lambda s: (s.abs() >= 1.0).mean())).reset_index(), "P2_median_move_open_close", out)
    return m, cons


def alt_rungs(con, m, cons):
    """Close alt Over rungs joined to the same book's main-line hold and the consensus median."""
    a = con.execute("""SELECT event_id, bookmaker, REPLACE(market, '_alternate', '') AS market, who, point, q
                       FROM eo WHERE kind = 'close' AND market LIKE 'player_%_alternate'
                         AND outcome = 'Over'""").df()
    hold = m[m["kind"] == "close"][["event_id", "bookmaker", "market", "who", "overround"]]
    c = cons[cons["kind"] == "close"][["event_id", "market", "who", "cons_median", "sigma", "n_books"]]
    a = a.merge(hold, on=["event_id", "bookmaker", "market", "who"], how="left").merge(
        c, on=["event_id", "market", "who"], how="inner")
    a = a[a["n_books"] >= 2].copy()
    v = a["overround"].fillna(a["overround"].median())
    a["p_alt_prop"] = a["q"] / (1 + v)
    a["p_alt_add"] = a["q"] - v / 2
    a["z_floor"] = (a["cons_median"] - a["point"]) / a["sigma"]
    a["p_main"] = a["z_floor"].map(N.cdf)
    a["gap_prop"] = a["p_alt_prop"] - a["p_main"]
    a["gap_add"] = a["p_alt_add"] - a["p_main"]
    a["band"] = a["p_alt_prop"].map(band)
    return a


def table_L(a, out):
    d = a[a["band"].notna()]
    save(d.groupby(["market", "band", "bookmaker"]).agg(
        rungs=("q", "size"), events=("event_id", "nunique"), mean_raw=("q", "mean"),
        mean_p_main=("p_main", "mean"), ladder_gap_prop=("gap_prop", "mean"),
        ladder_gap_add=("gap_add", "mean"), mean_z=("z_floor", "mean")).reset_index(), "L_ladder_gap", out)
    sign = d.groupby(["market", "event_id"])["gap_prop"].mean().reset_index()
    save(sign.groupby("market").agg(events=("event_id", "size"),
                                    events_alt_richer=("gap_prop", lambda s: int((s > 0).sum()))).reset_index(),
         "L2_ladder_gap_sign_by_event", out)


def table_D(a, box_path, out):
    box = duckdb.sql(f"SELECT * FROM read_csv_auto('{box_path}')").df()
    d = a.merge(box, left_on=["event_id", "who"], right_on=["event_id", "player"], how="inner")
    print(f"box-score match: {d['event_id'].nunique()} of {a['event_id'].nunique()} events "
          f"(abort reading below 95%)")
    stat = np.select([d["market"] == k for k in STAT_COL], [d[c] for c in STAT_COL.values()], np.nan)
    d["hit"] = (stat > d["point"]).astype(float)
    d = d[d["band"].notna()]
    rows = []
    for (mk, b), g in d.groupby(["market", "band"]):
        lo, hi = cluster_ci(g.assign(e=g["hit"] - g["p_alt_prop"]), "e")
        k_lo, k_hi = 0.5, 3.0          # power map: mean(q ** k) = hit rate
        for _ in range(40):
            k = (k_lo + k_hi) / 2
            k_lo, k_hi = (k, k_hi) if (g["q"] ** k).mean() > g["hit"].mean() else (k_lo, k)
        rows.append(dict(market=mk, band=b, rungs=len(g), events=g["event_id"].nunique(), hit=g["hit"].mean(),
                         raw=g["q"].mean(), p_prop=g["p_alt_prop"].mean(), p_add=g["p_alt_add"].mean(),
                         p_main=g["p_main"].mean(), hit_minus_prop=(g["hit"] - g["p_alt_prop"]).mean(),
                         ci_lo=lo, ci_hi=hi, power_k=k))
    import pandas as pd
    save(pd.DataFrame(rows), "D_player_floor_calibration", out)


def table_G3(con, scores_path, out):
    df = con.execute(f"""
        WITH s AS (SELECT * FROM read_csv_auto('{scores_path}')),
        r AS (SELECT a.event_id, a.bookmaker, a.outcome team, a.point, a.q / (a.q + b.q) nv,
                     CASE WHEN a.outcome = a.home_team THEN s.home_score - s.away_score
                          ELSE s.away_score - s.home_score END + a.point AS cover, YEAR(a.tip) yr
              FROM eo a JOIN eo b ON a.kind = b.kind AND a.event_id = b.event_id AND a.bookmaker = b.bookmaker
                   AND a.market = b.market AND a.outcome <> b.outcome AND a.point = -b.point
              JOIN s ON s.event_id = a.event_id
              WHERE a.market = 'alternate_spreads' AND a.kind IN ('close', 'close_alts'))
        SELECT event_id, team, point, yr, MEDIAN(nv) nv, COUNT(*) books, MAX(cover) cover
        FROM r GROUP BY ALL HAVING COUNT(*) >= 2 AND MEDIAN(nv) >= 0.85 AND MEDIAN(nv) < 0.98
               AND MAX(cover) <> 0""").df()
    df["band"] = df["nv"].map(band)
    df["hit"] = (df["cover"] > 0).astype(float)
    df["e"] = df["hit"] - df["nv"]
    rows = []
    for (yr, b), g in df[df["band"].notna()].groupby(["yr", "band"]):
        lo, hi = cluster_ci(g, "e")
        rows.append(dict(year=yr, band=b, rungs=len(g), games=g["event_id"].nunique(), hit=g["hit"].mean(),
                         nv=g["nv"].mean(), hit_minus_nv=g["e"].mean(), ci_lo=lo, ci_hi=hi))
    import pandas as pd
    save(pd.DataFrame(rows), "G3_alt_spread_calibration", out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(HERE, "out"))
    ap.add_argument("--scores")
    ap.add_argument("--boxscores")
    args = ap.parse_args()
    con = connect()
    state = {}

    def run(name, fn):
        try:
            return fn()
        except Exception:  # keep going; first-run faults are expected
            print(f"\n!!! {name} failed")
            traceback.print_exc()

    run("I", lambda: table_I(con, args.out))
    run("G1", lambda: table_G1(con, args.out))
    pm = run("P", lambda: table_P(con, args.out))
    if pm:
        state["a"] = run("alt", lambda: alt_rungs(con, *pm))
    if state.get("a") is not None:
        run("L", lambda: table_L(state["a"], args.out))
        if args.boxscores:
            run("D", lambda: table_D(state["a"], args.boxscores, args.out))
    if args.scores:
        run("G3", lambda: table_G3(con, args.scores, args.out))


if __name__ == "__main__":
    main()
