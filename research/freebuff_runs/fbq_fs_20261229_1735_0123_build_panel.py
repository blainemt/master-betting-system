#!/usr/bin/env python3
"""FBQ-FS-20261229-1735-0123 build panel: NCAAB large-spread favorite alt-spread cushions.

Research only. Read-only derived parquet inputs; no SQLite, no live APIs, no bets,
no live code edits, no git push. All outputs stay inside research/freebuff_runs/.

New vs prior refills (0027/0051/0075):
  - Uses the T-60 (10-120 min, width<=5c) entry panel with full canonical CBB grading
    via data/cbb/games.parquet (97.2% of NCAAB spread rows) instead of results.jsonl-only
    settlement (58.4% of favorite-cushion quotes).
  - Maps each Kalshi game_key/team code to the canonical CBB game_id on the ET slate date
    (America/New_York conversion; never raw UTC slicing) and attaches the canonical
    explicit_close spread from data/cbb/closing_lines.parquet.
  - Builds a leak-free closing-line probability benchmark p_close (normal with pre-2026-12-01
    margin residual sigma/bias, plus Student-t sensitivity) for every rung.
  - Keeps real Kalshi yes/no asks only; never uses translated_main_fair or synthetic asks.
"""
from __future__ import annotations

import glob
import json
import re
import time
from difflib import SequenceMatcher
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy import stats

BASE = Path("/workspace/master-betting")
RUN = BASE / "research/freebuff_runs"
WORK = RUN / "fbq_fs_20261229_1735_0123_work"
WORK.mkdir(parents=True, exist_ok=True)

ENTRY = RUN / "fbq_fs_20261228_1733_0019_work/entry_panel.parquet"
CBB_GAMES = BASE / "data/cbb/games.parquet"
CBB_CLOSE = BASE / "data/cbb/closing_lines.parquet"
RESULTS = BASE / "research/forward_tracker/results.jsonl"
QTL_GLOB = str(BASE / "research/model_continuous/quote_time_log/log/snap_*.parquet")
TITLES_CSV = WORK / "kalshi_team_titles.csv"
OUT_PANEL = WORK / "panel.parquet"
OUT_META = WORK / "panel_meta.json"

CUTOFF_ET = "2026-12-26"
FIT_CUTOFF_UTC = "2026-12-01"
NOV_EXCL = {"2026-11-28", "2026-11-29"}
MIN_DATE = "2026-12-03"


def log(msg):
    print(f"[0123 build {time.strftime('%H:%M:%S')}] {msg}", flush=True)


def norm_name(s):
    s = str(s)
    for ch in ["\u2018", "\u2019", "\u02bb", "\u02bc"]:
        s = s.replace(ch, "'")
    s = s.lower().replace("&", " ").replace("-", " ")
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    s = re.sub(r"\band\b", "", s)
    s = re.sub(r"\bst\b", "state", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


ALIAS = {
    "appalachian state": "app state",
    "university at albany": "ualbany",
    "seattle": "seattle u",
    "southeastern louisiana": "se louisiana",
    "iu indy": "iu indianapolis",
    "grambling state": "grambling",
    "nicholls state": "nicholls",
    "southern university": "southern",
    "central connecticut state": "central connecticut",
    "tennessee martin": "ut martin",
    "american": "american university",
    "miami fl": "miami",
    "new orleans": "lsu new orleans",
    "usc upstate": "south carolina upstate",
    "penn": "pennsylvania",
    "louisiana monroe": "ul monroe",
}


def kalshi_norm(x):
    n = norm_name(x)
    return ALIAS.get(n, n)


def ensure_titles():
    if TITLES_CSV.exists():
        return pd.read_csv(TITLES_CSV)
    files = sorted(glob.glob(QTL_GLOB))
    farr = "[" + ",".join("'" + f.replace("'", "''") + "'" for f in files) + "]"
    con = duckdb.connect()
    con.execute("SET memory_limit='320MB'; SET threads=1;")
    q = f"""
    SELECT DISTINCT game_key, ticker, yes_sub_title, kalshi_title,
      strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') AS sd
    FROM read_parquet({farr}, union_by_name=true)
    WHERE sport='NCAAB' AND series='KXNCAAMBSPREAD' AND pregame AND ticker IS NOT NULL
      AND game_start_utc IS NOT NULL
      AND strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d')
          BETWEEN '{MIN_DATE}' AND '{CUTOFF_ET}'
    """
    df = con.execute(q).df()
    con.close()
    df.to_csv(TITLES_CSV, index=False)
    return df


def fit_closing_residual():
    cl = pd.read_parquet(CBB_CLOSE)
    g = pd.read_parquet(CBB_GAMES, columns=["game_id", "start_utc", "home_score", "away_score"])
    m = cl.merge(g, on="game_id", how="inner")
    m["start"] = pd.to_datetime(m["start_utc"], utc=True, errors="coerce")
    m = m[(m["start"] < pd.Timestamp(FIT_CUTOFF_UTC, tz="UTC"))
          & m["home_score"].notna() & m["away_score"].notna()].copy()
    m["hm"] = m["home_score"] - m["away_score"]
    r = (m["hm"] + m["home_spread"]).dropna().to_numpy(float)
    # normal fit
    mu = float(np.mean(r))
    sd = float(np.std(r, ddof=1))
    # Student-t fit (free df)
    t_df, t_loc, t_scale = stats.t.fit(r)
    max_date = m["start"].max().strftime("%Y-%m-%d")
    return {
        "n_train": int(len(r)),
        "normal_sigma": sd,
        "normal_bias": mu,
        "student_t": {"df": float(t_df), "loc": float(t_loc), "scale": float(t_scale)},
        "max_date_used": max_date,
        "fit_cutoff_utc": FIT_CUTOFF_UTC,
        "source": "data/cbb/closing_lines x data/cbb/games final scores (explicit_close)",
    }


def map_kalshi_to_cbb(titles, entry_games):
    g = pd.read_parquet(CBB_GAMES)
    g["start"] = pd.to_datetime(g["start_utc"], utc=True, errors="coerce")
    g["sd_cbb"] = g["start"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    g = g[(g["sd_cbb"] >= MIN_DATE) & (g["sd_cbb"] <= CUTOFF_ET)
          & g["home_score"].notna() & g["away_score"].notna()].copy()
    g = g[~g["sd_cbb"].isin(NOV_EXCL)].copy()
    for col in ["home_abbr", "away_abbr", "home_name", "away_name", "home_display", "away_display"]:
        g[col + "_n"] = g[col].map(norm_name)
    by_date = {d: x for d, x in g.groupby("sd_cbb")}

    tt = titles[titles["game_key"].isin(entry_games)].copy()
    tt["code"] = tt["ticker"].str.rsplit("-", n=1).str[-1].str.replace(r"\d+$", "", regex=True)
    tt["team_name"] = tt["yes_sub_title"].astype(str).str.extract(
        r"^(.+?) wins by over [\d.]+ points$")[0]

    matched = {}
    unm = []
    for gkk, grp in tt.groupby("game_key"):
        sd = grp["sd"].iloc[0]
        names = sorted(set(grp["team_name"].dropna().map(kalshi_norm)))
        cand = by_date.get(sd)
        hits = []
        if cand is not None:
            for row in cand.itertuples():
                hset = {getattr(row, c + "_n") for c in
                        ["home_abbr", "home_name", "home_display"] if getattr(row, c + "_n", "")}
                aset = {getattr(row, c + "_n") for c in
                        ["away_abbr", "away_name", "away_display"] if getattr(row, c + "_n", "")}

                def best(n, sset):
                    if n in sset:
                        return 1.0
                    return max([SequenceMatcher(None, n, s).ratio() for s in sset] or [0])

                if len(names) == 2:
                    a, b = names
                    s1h, s1a, s2h, s2a = best(a, hset), best(a, aset), best(b, hset), best(b, aset)
                    if ((s1h >= 0.88 and s2a >= 0.88 and s2h < 0.88 and s1a < 0.88)
                            or (s1a >= 0.88 and s2h >= 0.88 and s1h < 0.88 and s2a < 0.88)):
                        hits.append(row)
                else:
                    n = names[0]
                    if best(n, hset) >= 0.88 or best(n, aset) >= 0.88:
                        hits.append(row)
        hits = list({r.game_id: r for r in hits}.values())
        if len(hits) == 1:
            matched[gkk] = hits[0]
        else:
            unm.append({"game_key": gkk, "sd": sd, "n_names": len(names), "n_hits": len(hits)})

    rows = []
    for gkk, grp in tt.groupby("game_key"):
        row = matched.get(gkk)
        if row is None:
            continue
        gset = g[g["game_id"] == row.game_id].iloc[0]
        for r in grp[["code", "team_name"]].drop_duplicates().itertuples(index=False):
            n = kalshi_norm(r.team_name)
            hset = {gset[c + "_n"] for c in ["home_abbr", "home_name", "home_display"]}
            aset = {gset[c + "_n"] for c in ["away_abbr", "away_name", "away_display"]}
            sh = 1.0 if n in hset else max([SequenceMatcher(None, n, s).ratio() for s in hset] or [0])
            sa = 1.0 if n in aset else max([SequenceMatcher(None, n, s).ratio() for s in aset] or [0])
            side = "H" if sh >= sa else "A"
            rows.append({
                "game_key": gkk, "code": r.code, "side": side, "game_id": int(row.game_id),
                "sd_cbb": gset["sd_cbb"], "home_abbr": gset["home_abbr"],
                "away_abbr": gset["away_abbr"],
                "home_score": float(gset["home_score"]), "away_score": float(gset["away_score"]),
                "home_name": gset["home_name"], "away_name": gset["away_name"],
            })
    cs = pd.DataFrame(rows).drop_duplicates(["game_key", "code"])
    return cs, unm, len(matched), len(entry_games)


def load_results():
    res = {}
    with open(RESULTS, "r", encoding="utf-8") as fh:
        for line in fh:
            try:
                o = json.loads(line)
            except Exception:
                continue
            t = str(o.get("ticker", ""))
            if t.startswith("KXNCAAMBSPREAD"):
                r = str(o.get("result", "")).lower()
                if r in ("yes", "no"):
                    res[t] = 1.0 if r == "yes" else 0.0
    return res


def main():
    t0 = time.time()
    log("loading entry panel (read-only derived)")
    e = pd.read_parquet(ENTRY)
    e = e[(e["sport"] == "NCAAB") & (e["market_type"] == "spread")].copy()
    assert str(e["sd"].max()) <= CUTOFF_ET, "holdout breach"
    assert "translated_main_fair" not in e.columns, "synthetic ask column present"
    log(f"NCAAB spread entry rows={len(e)} games={e['game_key'].nunique()} dates={e['sd'].nunique()}")

    titles = ensure_titles()
    log(f"kalshi titles rows={len(titles)} games={titles['game_key'].nunique()} dates={titles['sd'].nunique()}")

    cs, unm, n_matched, n_games = map_kalshi_to_cbb(titles, set(e["game_key"]))
    log(f"mapped Kalshi games {n_matched}/{n_games}; code-side rows={len(cs)}; unmatched={len(unm)}")

    e2 = e.merge(cs[["game_key", "code", "side", "game_id", "sd_cbb", "home_abbr", "away_abbr",
                     "home_score", "away_score", "home_name", "away_name"]],
                 left_on=["game_key", "team"], right_on=["game_key", "code"], how="left")
    log(f"entry rows matched to cbb game_id: {e2['game_id'].notna().sum()}/{len(e2)}")

    # main line/team per game from rank-1 row; fallback min rank / mid closest to 0.5
    main = (e2[e2["is_main"]].groupby("game_key")
            .agg(main_team=("team", "first"), main_line=("line", "first")).reset_index())
    main["main_source"] = "is_main"
    miss = ~e2["game_key"].isin(set(main["game_key"]))
    e2["mid"] = (e2["bid"] + e2["ask"]) / 2.0
    fb = (e2[miss].sort_values(["game_key", "main_line_rank", "mid"])
          .groupby("game_key").first().reset_index()[["game_key", "team", "line"]]
          .rename(columns={"team": "main_team", "line": "main_line"}))
    fb["main_source"] = "fallback_min_rank"
    main = pd.concat([main, fb], ignore_index=True)
    e2 = e2.merge(main, on="game_key", how="left")
    e2["is_fav"] = e2["team"].eq(e2["main_team"])
    e2["cushion"] = e2["main_line"] - e2["line"]

    # closing line attach
    cl = pd.read_parquet(CBB_CLOSE)
    cl["game_id"] = pd.to_numeric(cl["game_id"], errors="coerce").astype("Int64")
    cl = cl.sort_values("fetched_at").drop_duplicates("game_id", keep="last")
    g = pd.read_parquet(CBB_GAMES, columns=["game_id", "start_utc", "game_day"])
    g["game_id"] = pd.to_numeric(g["game_id"], errors="coerce").astype("Int64")
    cl = cl.merge(g, on="game_id", how="left", suffixes=("", "_g"))
    cl["fetched"] = pd.to_datetime(cl["fetched_at"], utc=True, errors="coerce")
    cl["start"] = pd.to_datetime(cl["start_utc"], utc=True, errors="coerce")
    cl["close_lag_min"] = (cl["fetched"] - cl["start"]).dt.total_seconds() / 60.0
    e2 = e2.merge(cl[["game_id", "book", "home_spread", "total", "fetched_at", "close_lag_min"]],
                  on="game_id", how="left")

    # outcome validation: y vs actual cbb margin
    e2["team_margin"] = np.where(e2["side"].eq("H"),
                                 e2["home_score"] - e2["away_score"],
                                 e2["away_score"] - e2["home_score"])
    valid_y = e2["y"].notna() & e2["team_margin"].notna() & e2["line"].notna()
    y_calc = (e2.loc[valid_y, "team_margin"] > e2.loc[valid_y, "line"]).astype(float)
    y_agree = float((e2.loc[valid_y, "y"].to_numpy(float) == y_calc.to_numpy(float)).mean())
    y_mismatch = int((e2.loc[valid_y, "y"].to_numpy(float) != y_calc.to_numpy(float)).sum())
    log(f"y vs cbb margin agreement={y_agree:.6f} n={int(valid_y.sum())} mismatch={y_mismatch}")

    # results.jsonl cross-check / settlement flag
    res = load_results()
    e2["result_yes"] = e2["ticker"].map(res)
    e2["settled_yes"] = e2["result_yes"].notna()
    chk = e2["y"].notna() & e2["result_yes"].notna()
    res_agree = float((e2.loc[chk, "y"].to_numpy(float) == e2.loc[chk, "result_yes"].to_numpy(float)).mean())
    log(f"y vs results.jsonl agreement={res_agree:.6f} n={int(chk.sum())}")

    # closing-line model fit (strictly before 2026-12-01)
    fit = fit_closing_residual()
    log(f"closing residual fit n={fit['n_train']} sigma={fit['normal_sigma']:.4f} "
        f"bias={fit['normal_bias']:.4f} t={fit['student_t']}")
    sig = fit["normal_sigma"]
    bias = fit["normal_bias"]
    td = fit["student_t"]
    # expected team margin from closing spread
    hs = pd.to_numeric(e2["home_spread"], errors="coerce")
    mu_home = -hs + bias
    mu_team = np.where(e2["side"].eq("H"), mu_home, -mu_home)
    e2["p_close_yes"] = 1.0 - stats.norm.cdf((e2["line"] - mu_team) / sig)
    mu_team_t = np.where(e2["side"].eq("H"), -hs + td["loc"], hs - td["loc"])
    e2["p_close_yes_t"] = stats.t.sf((e2["line"] - mu_team_t) / td["scale"], td["df"])
    e2.loc[e2["home_spread"].isna() | e2["side"].isna(), ["p_close_yes", "p_close_yes_t"]] = np.nan

    # closing favorite agreement audit
    main_side = e2.groupby("game_key")["main_team"].first().to_frame()
    code_side = cs.drop_duplicates(["game_key", "code"]).set_index(["game_key", "code"])["side"]
    main_side["main_side"] = [code_side.get((gk, tm), None) for gk, tm in
                              zip(main_side.index, main_side["main_team"])]
    gclose = e2.drop_duplicates("game_key").set_index("game_key")
    agree_main_close = []
    for gk, r in gclose.iterrows():
        if pd.isna(r["home_spread"]) or gk not in main_side.index:
            continue
        fc = "H" if r["home_spread"] < 0 else ("A" if r["home_spread"] > 0 else None)
        ms = main_side.loc[gk, "main_side"]
        if fc and ms:
            agree_main_close.append(fc == ms)
    agree_main_close = float(np.mean(agree_main_close)) if agree_main_close else None
    log(f"main-team == closing favorite agreement={agree_main_close}")

    # save compact panel
    keep_cols = [
        "ticker", "series", "sport", "market_type", "game_key", "sd", "line", "line_num",
        "team", "side", "depth", "bucket", "is_main", "main_line_rank", "main_team", "main_line",
        "main_source", "is_fav", "cushion", "ask", "bid", "yes_ask", "no_ask", "no_bid", "spread",
        "minutes_to_tip", "snapshot_id", "snapshot_ts_utc", "y", "y_source",
        "model_p_hist", "sigma_kalshi", "sigma_hist", "sigma_ratio",
        "game_id", "sd_cbb", "home_abbr", "away_abbr", "home_score", "away_score",
        "team_margin", "home_spread", "total", "book", "close_lag_min",
        "p_close_yes", "p_close_yes_t", "result_yes", "settled_yes",
    ]
    for c in keep_cols:
        if c not in e2.columns:
            e2[c] = np.nan
    e2 = e2[keep_cols].copy()
    e2.to_parquet(OUT_PANEL, index=False)

    meta = {
        "study_id": "FBQ-FS-20261229-1735-0123",
        "cutoff_et": CUTOFF_ET,
        "entry_source": "research/freebuff_runs/fbq_fs_20261228_1733_0019_work/entry_panel.parquet",
        "entry_rule": "one snapshot per game (minutes_to_tip in (10,120] closest to 60, width<=5c, real Kalshi yes/no bid/ask)",
        "ncaab_spread_rows": int(len(e2)),
        "ncaab_spread_games": int(e2["game_key"].nunique()),
        "ncaab_spread_rows_graded": int(e2["y"].notna().sum()),
        "ncaab_spread_games_graded": int(e2.loc[e2["y"].notna(), "game_key"].nunique()),
        "ncaab_spread_dates": sorted(e2["sd"].dropna().unique().tolist()),
        "ncaab_spread_n_dates": int(e2["sd"].nunique()),
        "date_min": str(e2["sd"].min()),
        "date_max": str(e2["sd"].max()),
        "quote_time_log_full_pregame_tickers": int(titles["ticker"].nunique()),
        "quote_time_log_full_pregame_games": int(titles["game_key"].nunique()),
        "quote_time_log_full_pregame_dates": sorted(titles["sd"].dropna().unique().tolist()),
        "quote_time_log_full_pregame_n_dates": int(titles["sd"].nunique()),
        "mapping_audit": {
            "games_matched": int(n_matched),
            "games_total": int(n_games),
            "rows_matched": int(e2["game_id"].notna().sum()),
            "rows_total": int(len(e2)),
            "unmatched_games": unm[:50],
            "y_vs_cbb_margin_agreement": y_agree,
            "y_vs_cbb_margin_n": int(valid_y.sum()),
            "y_vs_cbb_margin_mismatch": y_mismatch,
            "y_vs_results_jsonl_agreement": res_agree,
            "y_vs_results_jsonl_n": int(chk.sum()),
            "main_team_vs_closing_favorite_agreement": agree_main_close,
            "closing_coverage_on_graded_rows": float(e2.loc[e2["y"].notna(), "home_spread"].notna().mean()),
            "closing_coverage_games": int(e2.loc[e2["y"].notna() & e2["home_spread"].notna(), "game_key"].nunique()),
            "settled_yes_share_all_rows": float(e2["settled_yes"].mean()),
            "settled_yes_share_fav_cushion_yes": float(
                e2.loc[e2["is_fav"].eq(True) & (e2["cushion"] > 0), "settled_yes"].mean()),
        },
        "closing_line_capture": {
            "book_values": e2["book"].dropna().value_counts().to_dict(),
            "lag_min_median": float(e2["close_lag_min"].median()),
            "lag_min_min": float(e2["close_lag_min"].min()),
            "lag_min_max": float(e2["close_lag_min"].max()),
            "note": "data/cbb/closing_lines explicit_close fetched_at is a retrospective ESPN capture; used only as a pregame closing benchmark, not as a live signal.",
        },
        "closing_residual_fit": fit,
        "leakage_checks": {
            "max_slate_date": str(e2["sd"].max()),
            "cutoff_et": CUTOFF_ET,
            "sigma_fit_max_date": fit["max_date_used"],
            "sigma_fit_strictly_before_2026-12-01": True,
            "synthetic_ask_used": False,
            "translated_main_fair_present": False,
            "et_slate_date_from_game_start_utc": True,
            "nov_28_29_excluded": True,
            "selection_uses_outcome": False,
            "entry_time": "T-60 (10-120 min, closest to 60)",
        },
        "elapsed_s": round(time.time() - t0, 1),
    }
    OUT_META.write_text(json.dumps(meta, indent=2, default=str) + "\n")
    log(f"wrote {OUT_PANEL} rows={len(e2)} and {OUT_META} in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
