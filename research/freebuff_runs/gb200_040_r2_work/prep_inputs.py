#!/usr/bin/env python3
"""GB200-040-R2 NCAAF calibration: prepare compact, read-only research inputs.

Outputs (under this work dir's inputs/):
  kalshi_ncaaf.csv        2026 NCAAF Kalshi 85-95c pregame legs (10,816)
  model_ncaaf.csv         distinct 2026 NCAAF model legs with model_prob (86; 61 settled)
  holdout_model.csv       subset of model_ncaaf with ET placed date >= 2026-12-28 (scored once later)
  hist_ml.csv             2023-2024 pregame-only consensus closing moneyline games
  hist_spread.csv         2023-2024 pregame-only consensus spread games
  hist_total.csv          2023-2024 pregame-only consensus total games
  hist_ml_liveinj.csv     red-team only: prior-lane style consensus INCLUDING live-odds book
No database is opened. All source parquet/csv files are read only.
"""
import glob
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
WORK = ROOT / "research/freebuff_runs/gb200_040_r2_work"
INP = WORK / "inputs"
INP.mkdir(parents=True, exist_ok=True)
HOLDOUT_START = "2026-12-28"


def dec(o):
    o = pd.to_numeric(o, errors="coerce")
    return np.where(o > 0, o / 100.0 + 1.0, 100.0 / np.abs(o) + 1.0)


# ---------------------------------------------------------------- Kalshi 85-95
k = pd.read_csv(ROOT / "research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz")
kx = k[k["sport"].astype(str).str.upper() == "NCAAF"].copy()
kx["y"] = pd.to_numeric(kx["outcome_hit"], errors="coerce")
kx = kx[kx["y"].isin([0, 1]) & kx["ask"].notna() & kx["bid"].notna()].copy()
kx["y"] = kx["y"].astype(float)
kx["ask"] = kx["ask"].astype(float)
kx["bid"] = kx["bid"].astype(float)
kx["mid"] = (kx["ask"] + kx["bid"]) / 2.0
kx["width"] = (kx["ask"] - kx["bid"]).round(4)
kx["date"] = kx["date"].astype(str)
kx["game"] = kx["game"].astype(str)
kx["stat_family"] = kx["stat_family"].fillna("unknown").astype(str)
kx["leg_type"] = kx["leg_type"].fillna("unknown").astype(str)
kx["side"] = kx["side"].fillna("unknown").astype(str)
kx["quote"] = pd.to_numeric(kx["quote_minutes_before_start"], errors="coerce")
q = kx["quote"]
kx["quote_grp"] = np.where(q == 60, "q60", np.where(q == 30, "q30", np.where(q <= 15, "qle15", "qother")))
kx["narrow60m"] = ((q == 60) & (kx["width"] <= 0.0100001)).astype(int)
kx["fold"] = np.where(kx["date"] <= "2026-10-17", 1,
              np.where(kx["date"] <= "2026-11-07", 2, 3))
kx["sport"] = "NCAAF"
kx["is_holdout"] = (kx["date"] >= HOLDOUT_START).astype(int)
keep = ["date", "game", "stat_family", "leg_type", "side", "quote", "quote_grp",
        "ask", "bid", "mid", "width", "narrow60m", "y", "fold", "sport", "is_holdout"]
kx[keep].to_csv(INP / "kalshi_ncaaf.csv", index=False)
print("kalshi", len(kx), "dates", kx.date.nunique(), "games", kx.game.nunique(),
      "holdout", int(kx.is_holdout.sum()))

# ---------------------------------------------------------------- model universe
d = pd.read_csv(ROOT / "research/claude_handoff/real_ticket_legs_export.csv")
x = d[d["sport"].astype(str).str.lower() == "ncaaf"].copy()
x["dt"] = pd.to_datetime(x["time_placed_utc"], utc=True, errors="coerce")
x["date"] = x["dt"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
s = x[x["model_prob"].notna()].sort_values("time_placed_utc").copy()
s["model_p"] = pd.to_numeric(s["model_prob"], errors="coerce")
s["price"] = pd.to_numeric(s["fill_price"], errors="coerce")
s = s[s["model_p"].notna()].copy()
u = s.drop_duplicates(["market_or_ticker", "side", "date"]).copy()
t = u["market_or_ticker"].astype(str)
u["mtype"] = np.select(
    [t.str.startswith("KXNCAAFGAME"), t.str.startswith("KXNCAAFSPREAD"),
     t.str.startswith("KXNCAAFTEAMTOTAL"), t.str.startswith("KXNCAAFTOTAL")],
    ["Moneyline", "Spread", "TeamTotal", "Total"], default="Other")
u["game"] = t.str.extract(r"-(\d{2}[A-Z]{3}\d{2}[A-Z]+)-", expand=False).fillna(t)
u["y"] = u["leg_result"].map({"hit": 1.0, "miss": 0.0})
u = u[u["y"].notna()].copy()
u["is_holdout"] = (u["date"] >= HOLDOUT_START).astype(int)
u["sport"] = "NCAAF"
cols = ["date", "game", "market_or_ticker", "side", "mtype", "model_p", "price", "y",
        "is_holdout", "sport"]
u = u[cols].sort_values(["date", "game", "market_or_ticker", "side"]).reset_index(drop=True)
u[u["is_holdout"] == 0].to_csv(INP / "model_ncaaf_discovery.csv", index=False)
u[u["is_holdout"] == 1].to_csv(INP / "holdout_model.csv", index=False)
print("model rows settled", len(u), "disc", int((u.is_holdout == 0).sum()),
      "holdout", int((u.is_holdout == 1).sum()),
      "disc dates", u.loc[u.is_holdout == 0, "date"].value_counts().sort_index().to_dict(),
      "holdout dates", u.loc[u.is_holdout == 1, "date"].value_counts().sort_index().to_dict())

# ---------------------------------------------------------------- historical lake
cl = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(
    str(ROOT / "data/lake/sport=ncaaf/table=closing_lines_espn/season=*/part.parquet")))],
    ignore_index=True)
sch = pd.concat([pd.read_parquet(ROOT / f"data/lake/sport=ncaaf/table=schedule/season={y}/part.parquet")
                 for y in [2023, 2024]], ignore_index=True)
sch = sch[sch["completed"] == True].copy()  # noqa: E712
sch_cols = ["game_id", "season", "week", "home_points", "away_points", "neutral_site",
            "conference_game", "home_division", "away_division", "fbs_game",
            "home_rank", "away_rank", "home_team", "away_team"]
g = cl.merge(sch[sch_cols], on="game_id", how="inner", suffixes=("", "_s"))
# season/week live in the schedule merge (closing has season too -> season_s)
g["season"] = g["season_s"] if "season_s" in g.columns else g["season"]
g["week"] = g["week"] if "week" in g.columns else g.get("week_s")
g = g[g["home_points"].notna() & g["away_points"].notna()].copy()
g["home_win"] = (g["home_points"] > g["away_points"]).astype(float)
g["date"] = g["game_date"].astype(str)
print("closing rows merged", len(g), "games", g.game_id.nunique(),
      "books", sorted(g.book.unique())[:20])

# ML per book
g["h_dec"] = dec(g["home_ml"])
g["a_dec"] = dec(g["away_ml"])
g["ph_raw"] = 1.0 / g["h_dec"]
g["pa_raw"] = 1.0 / g["a_dec"]
g["ph_fair"] = g["ph_raw"] / (g["ph_raw"] + g["pa_raw"])
ml_all = g[g["ph_fair"].notna() & np.isfinite(g["ph_fair"])].copy()


def make_ml(df, out_name):
    cons = df.groupby(["game_id", "season"]).agg(
        p_fair=("ph_fair", "mean"), p_vig=("ph_raw", "mean"),
        home_win=("home_win", "first"), date=("date", "first"),
        week=("week", "first"), n_books=("book", "nunique"),
        neutral=("neutral_site", "first"), fbs=("fbs_game", "first"),
        conf=("conference_game", "first"),
        home_rank=("home_rank", "first"), away_rank=("away_rank", "first"),
        home_div=("home_division", "first"), away_div=("away_division", "first"),
        home_team=("home_team", "first"), away_team=("away_team", "first"),
    ).reset_index()
    fav_home = cons["p_fair"].values >= 0.5
    cons["p"] = np.where(fav_home, cons["p_fair"], 1 - cons["p_fair"])
    cons["price_vig"] = np.where(fav_home, cons["p_vig"], 1 - cons["p_vig"])
    cons["y"] = np.where(fav_home, cons["home_win"], 1 - cons["home_win"])
    cons["fav_home"] = fav_home.astype(int)
    cons["fav_ranked"] = np.where(fav_home, cons["home_rank"].notna(), cons["away_rank"].notna()).astype(int)
    cons["fav_fbs"] = np.where(fav_home, cons["home_div"] == "fbs", cons["away_div"] == "fbs").astype(int)
    cons["dog_fbs"] = np.where(fav_home, cons["away_div"] == "fbs", cons["home_div"] == "fbs").astype(int)
    cons["sport"] = "NCAAF"
    cons = cons.sort_values(["season", "date", "game_id"]).reset_index(drop=True)
    cons["fold5"] = cons.groupby("season").cumcount().mul(5).floordiv(cons.groupby("season")["game_id"].transform("size")).astype(int) + 1
    cols = ["season", "game_id", "date", "week", "p", "price_vig", "y", "n_books",
            "neutral", "fbs", "conf", "fav_ranked", "fav_fbs", "dog_fbs",
            "home_team", "away_team", "fold5", "sport"]
    cons[cols].to_csv(INP / out_name, index=False)
    print(out_name, len(cons), cons.groupby("season").size().to_dict(),
          "hit", round(cons.y.mean(), 4), "p", round(cons.p.mean(), 4))


pregame_ml = ml_all[~ml_all["book"].astype(str).str.contains("Live", case=False, na=False)].copy()
make_ml(pregame_ml, "hist_ml.csv")
make_ml(ml_all, "hist_ml_liveinj.csv")

# Spread and total: game-level consensus at modal line, pregame only
gd = g[~g["book"].astype(str).str.contains("Live", case=False, na=False)].copy()


def aggregate_line(df, line_col, odd_h_col, odd_a_col, outcome_fn, out_name):
    rows = []
    dfl = df[df[line_col].notna() & df[odd_h_col].notna() & df[odd_a_col].notna()].copy()
    dfl["h_raw"] = 1.0 / dec(dfl[odd_h_col])
    dfl["a_raw"] = 1.0 / dec(dfl[odd_a_col])
    dfl["p_home"] = dfl["h_raw"] / (dfl["h_raw"] + dfl["a_raw"])
    dfl = dfl[np.isfinite(dfl["p_home"])].copy()
    for gid, grp in dfl.groupby("game_id"):
        mode_line = grp[line_col].mode().iloc[0]
        sub = grp[np.isclose(grp[line_col].astype(float), float(mode_line))]
        if len(sub) == 0:
            continue
        yh = outcome_fn(sub.iloc[0])
        if yh is None:
            continue
        p_home = sub["p_home"].mean()
        vig_home = sub["h_raw"].mean()
        pick_home = p_home >= 0.5
        rows.append({
            "season": int(sub["season"].iloc[0]),
            "game_id": str(gid),
            "date": str(sub["date"].iloc[0]),
            "week": sub["week"].iloc[0],
            "line": float(mode_line),
            "p_home": float(p_home),
            "vig_home": float(vig_home),
            "y_home": float(yh),
            "n_books": int(sub["book"].nunique()),
        })
    r = pd.DataFrame(rows)
    fav_home = r["p_home"].values >= 0.5
    r["p"] = np.where(fav_home, r["p_home"], 1 - r["p_home"])
    r["price_vig"] = np.where(fav_home, r["vig_home"], 1 - r["vig_home"])
    r["y"] = np.where(fav_home, r["y_home"], 1 - r["y_home"])
    r["sport"] = "NCAAF"
    r = r.sort_values(["season", "date", "game_id"]).reset_index(drop=True)
    r["fold5"] = r.groupby("season").cumcount().mul(5).floordiv(r.groupby("season")["game_id"].transform("size")).astype(int) + 1
    cols = ["season", "game_id", "date", "week", "line", "p", "price_vig", "y",
            "n_books", "fold5", "sport"]
    r[cols].to_csv(INP / out_name, index=False)
    print(out_name, len(r), r.groupby("season").size().to_dict(),
          "hit", round(r.y.mean(), 4), "p", round(r.p.mean(), 4))


def spread_outcome(row):
    cover = (row["home_points"] - row["away_points"]) + row["home_spread"]
    if abs(cover) < 1e-9:
        return None
    return 1.0 if cover > 0 else 0.0


def total_outcome(row):
    diff = (row["home_points"] + row["away_points"]) - row["total"]
    if abs(diff) < 1e-9:
        return None
    return 1.0 if diff > 0 else 0.0


# for spread, outcome function needs the spread line column
aggregate_line(gd, "home_spread", "home_spread_odds", "away_spread_odds", spread_outcome, "hist_spread.csv")
aggregate_line(gd, "total", "over_odds", "under_odds", total_outcome, "hist_total.csv")

# diagnostics summary
diag = {
    "kalshi_rows": int(len(kx)), "kalshi_dates": int(kx.date.nunique()), "kalshi_games": int(kx.game.nunique()),
    "kalshi_holdout_rows": int(kx.is_holdout.sum()),
    "model_rows_settled": int(len(u)), "model_discovery_rows": int((u.is_holdout == 0).sum()),
    "model_holdout_rows": int((u.is_holdout == 1).sum()),
    "model_corr_p_price": float(np.corrcoef(u["model_p"], u["price"])[0, 1]),
    "model_mean_diff_p_minus_price": float((u["model_p"] - u["price"]).mean()),
    "hist_ml_games": int(len(pd.read_csv(INP / "hist_ml.csv"))),
    "hist_spread_games": int(len(pd.read_csv(INP / "hist_spread.csv"))),
    "hist_total_games": int(len(pd.read_csv(INP / "hist_total.csv"))),
}
(WORK / "prep_diag.json").write_text(json.dumps(diag, indent=1))
print("DIAG", json.dumps(diag))
