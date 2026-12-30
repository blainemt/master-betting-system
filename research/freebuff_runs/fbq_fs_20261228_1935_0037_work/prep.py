#!/usr/bin/env python3
"""FBQ-FS-20261228-1935-0037 lightweight local prep: compact derived inputs for Agent37.

Read-only derived inputs only (no SQLite opened, no live files touched):
  - research/compute_lanes_gb175/inputs/fs_parlay_legs.parquet
      price_source == 'book_contract'      (NFL/NHL real-vig prop contracts 2023-24..2025-26)
      price_source == 'book_game_contract' (NCAAB real-vig game contracts 2024-25..2025-26)
      (translated_main_fair rows are NEVER read/used)
  - research/freebuff_runs/gh029_work/panel_NBA.parquet (multi-book NBA prop consensus, nb>=3)
  - research/freebuff_runs/fbq880_work/f3_panel.parquet (Dec-2026 real Kalshi, <=2026-12-26)
  - research/freebuff_runs/fbq_fs_20261228_1901_0033_work/inputs/batch19_box.parquet, box_compact.parquet
  - research/freebuff_runs/fs_nhl_work/box_players.parquet

Outputs (inputs/):
  hist_legs.parquet, f3_legs.parquet, player_games_hist.parquet,
  box_nba_player_games.parquet, box_nhl_player_games.parquet, inputs_meta.json
"""
import json
import os
import time
import unicodedata

import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
HERE = os.path.dirname(os.path.abspath(__file__))
IN = os.path.join(HERE, "inputs")
os.makedirs(IN, exist_ok=True)
T0 = time.time()
CUTOFF = "2026-12-26"


def log(m):
    print(f"[prep {time.time() - T0:6.1f}s] {m}", flush=True)


def norm_name(s):
    s = s.astype(str)
    s = s.str.lower().str.replace(r"[^a-z ]", " ", regex=True)
    return s.str.replace(r"\s+", " ", regex=True).str.strip()


FS = os.path.join(ROOT, "research/compute_lanes_gb175/inputs/fs_parlay_legs.parquet")

meta = {}

# ---------------------------------------------------------------- historical book_contract / book_game_contract
log("reading fs_parlay_legs real-vig sources (filter price_source in book_contract, book_game_contract)")
cols = ["sport", "season", "date", "gid", "player_key", "market", "side", "line",
        "ask", "fair", "hit", "price_source", "actual"]
fl = pd.read_parquet(FS, columns=cols,
                     filters=[("price_source", "in", ["book_contract", "book_game_contract"])])
fl["date"] = fl["date"].astype(str)
fl["gid"] = fl["gid"].astype(str)
fl["player_key"] = fl["player_key"].astype(str)
fl = fl[~fl["date"].str[5:10].isin(["11-28", "11-29"])].copy()
fl = fl[fl["date"] <= "2026-06-30"].copy()
log(f"real-vig source rows={len(fl)} by source={fl['price_source'].value_counts().to_dict()}")

hist_parts = []

# ---- book_contract: NFL/NHL props (YES=over; paired YES/NO per leg)
bc = fl[fl["price_source"] == "book_contract"].copy()
log(f"book_contract rows={len(bc)} legs_expected={len(bc)//2}")
key = ["sport", "season", "date", "gid", "player_key", "market", "line"]
w = bc.pivot_table(index=key, columns="side", values=["ask", "fair", "hit"], aggfunc="first")
w.columns = ["_".join(c) for c in w.columns]
w = w.reset_index()
act = bc.groupby(key)["actual"].first().reset_index()
w = w.merge(act, on=key, how="left")
w["yes_ask"], w["no_ask"] = w["ask_YES"], w["ask_NO"]
w["fair_yes"], w["fair_no"] = w["fair_YES"], w["fair_NO"]
w["y_yes"], w["y_no"] = w["hit_YES"], w["hit_NO"]
w["source"] = "book_contract"
w["market_group"] = "prop"
w["yes_is_over"] = True
w["leg_key"] = (w["sport"].astype(str) + "|" + w["gid"].astype(str) + "|" + w["player_key"].astype(str)
                + "|" + w["market"].astype(str) + "|" + w["line"].astype(str))
w["n_books"] = np.nan
bc_audit = {
    "rows": int(len(bc)), "legs": int(len(w)),
    "hit_complement_rate": float((w["y_yes"] + w["y_no"] == 1).mean()),
    "fair_sum_med": float((w["fair_yes"] + w["fair_no"]).median()),
    "ask_sum_med": float((w["yes_ask"] + w["no_ask"]).median()),
    "ask_gt_fair_rate": float((w["yes_ask"] >= w["fair_yes"] - 1e-9).mean()),
    "y_consistency_yes_over": float(((w["actual"] > w["line"]).astype(float) == w["y_yes"]).mean()),
    "dates": int(w["date"].nunique()), "date_min": w["date"].min(), "date_max": w["date"].max(),
    "seasons": w["season"].value_counts().to_dict(),
}
log(f"book_contract audit={bc_audit}")
hist_parts.append(w[["source", "sport", "season", "date", "gid", "leg_key", "player_key", "market",
                     "market_group", "line", "yes_ask", "no_ask", "fair_yes", "fair_no",
                     "y_yes", "y_no", "actual", "yes_is_over", "n_books"]])

# player-game history for book_contract (NFL/NHL) - dedupe actual per player-game
pg = bc.groupby(["sport", "market", "player_key", "gid", "date"])["actual"].first().reset_index()
pg["source"] = "book_contract"
pg["player_key"] = pg["player_key"].astype(str)
player_parts = [pg[["source", "sport", "market", "player_key", "gid", "date", "actual"]]]
log(f"book_contract player_games={len(pg)}")

# ---- book_game_contract: NCAAB game contracts (total/spread/moneyline)
bg = fl[fl["price_source"] == "book_game_contract"].copy()
log(f"book_game_contract rows={len(bg)} legs_expected={len(bg)//2}")
bg["orientation"] = bg["player_key"].str.split("|").str[-1]
key2 = ["sport", "season", "date", "gid", "market", "line"]
w2 = bg.pivot_table(index=key2, columns="side", values=["ask", "fair", "hit"], aggfunc="first")
w2.columns = ["_".join(c) for c in w2.columns]
w2 = w2.reset_index()
ori = bg[bg["side"] == "YES"].groupby(key2)["orientation"].first().reset_index()
w2 = w2.merge(ori, on=key2, how="left")
w2["yes_ask"], w2["no_ask"] = w2["ask_YES"], w2["ask_NO"]
w2["fair_yes"], w2["fair_no"] = w2["fair_YES"], w2["fair_NO"]
w2["y_yes"], w2["y_no"] = w2["hit_YES"], w2["hit_NO"]
w2["source"] = "book_game_contract"
w2["market_group"] = w2["market"].astype(str)
w2["player_key"] = (w2["gid"].astype(str) + "|" + w2["market"].astype(str) + "|"
                    + w2["orientation"].astype(str).fillna("na"))
w2["leg_key"] = (w2["sport"].astype(str) + "|" + w2["gid"].astype(str) + "|" + w2["market"].astype(str)
                  + "|" + w2["line"].astype(str))
w2["actual"] = np.nan
w2["n_books"] = np.nan
# for total contracts, over side is YES if orientation in {home_or_over,total} else NO when away_or_under
w2["yes_is_over"] = np.where(w2["market_group"] == "total",
                             np.where(w2["orientation"].isin(["home_or_over", "over"]), True, False),
                             False)
bg_audit = {
    "rows": int(len(bg)), "legs": int(len(w2)),
    "hit_complement_rate": float((w2["y_yes"] + w2["y_no"] == 1).mean()),
    "fair_sum_med": float((w2["fair_yes"] + w2["fair_no"]).median()),
    "ask_sum_med": float((w2["yes_ask"] + w2["no_ask"]).median()),
    "ask_gt_fair_rate": float((w2["yes_ask"] >= w2["fair_yes"] - 1e-9).mean()),
    "dates": int(w2["date"].nunique()), "date_min": w2["date"].min(), "date_max": w2["date"].max(),
    "seasons": w2["season"].value_counts().to_dict(),
    "markets": w2["market_group"].value_counts().to_dict(),
    "orientation_counts": w2["orientation"].value_counts(dropna=False).to_dict(),
}
log(f"book_game_contract audit={bg_audit}")
hist_parts.append(w2[["source", "sport", "season", "date", "gid", "leg_key", "player_key", "market",
                      "market_group", "line", "yes_ask", "no_ask", "fair_yes", "fair_no",
                      "y_yes", "y_no", "actual", "yes_is_over", "n_books"]])

del bc, bg, fl, w, w2, ori
# drop broken empty entries
hist_parts = [p for p in hist_parts if len(p)]

# ---- gh029 multi-book NBA props consensus (nb>=3, final pregame snapshot)
log("reading gh029 panel_NBA (final pregame snapshot, nb>=3 consensus)")
np_cols = ["sport", "season", "date_et", "event_id", "market", "pn", "line",
           "po", "pu", "pnv", "nb", "y_over", "actual", "ev_pos", "n_snap_ev"]
nb_df = pd.read_parquet(os.path.join(ROOT, "research/freebuff_runs/gh029_work/panel_NBA.parquet"),
                        columns=np_cols)
nb_df = nb_df[nb_df["ev_pos"] == nb_df["n_snap_ev"]].copy()
nb_df["event_id"] = nb_df["event_id"].astype(str)
nb_df["date"] = nb_df["date_et"].astype(str)
nb_df = nb_df[~nb_df["date"].str[5:10].isin(["11-28", "11-29"])].copy()
g = nb_df.groupby(["event_id", "market", "pn", "line"], sort=False).agg(
    yes_ask=("po", "median"), no_ask=("pu", "median"), fair_yes=("pnv", "median"),
    nb=("nb", "max"), y_yes=("y_over", "max"), actual=("actual", "max"),
    season=("season", "first"), date=("date", "first")).reset_index()
g = g[(g["nb"] >= 3) & g["y_yes"].isin([0, 1])].copy()
g["fair_no"] = 1.0 - g["fair_yes"]
g["y_no"] = 1.0 - g["y_yes"]
g["source"] = "gh029_nba"
g["sport"] = "NBA"
g["market_group"] = "prop"
g["yes_is_over"] = True
g["player_key"] = g["pn"].astype(str)
g["leg_key"] = ("NBA|" + g["event_id"].astype(str) + "|" + g["player_key"].astype(str) + "|"
                + g["market"].astype(str) + "|" + g["line"].astype(str))
g["n_books"] = g["nb"]
nba_audit = {
    "legs": int(len(g)), "seasons": g["season"].value_counts().to_dict(),
    "dates": int(g["date"].nunique()), "date_min": g["date"].min(), "date_max": g["date"].max(),
    "ask_sum_med": float((g["yes_ask"] + g["no_ask"]).median()),
    "fair_sum_med": float((g["fair_yes"] + g["fair_no"]).median()),
    "ask_gt_fair_rate": float((g["yes_ask"] >= g["fair_yes"] - 1e-9).mean()),
    "y_consistency_yes_over": float(((g["actual"] > g["line"]).astype(float) == g["y_yes"]).mean()),
}
log(f"gh029_nba audit={nba_audit}")
g["gid"] = g["event_id"].astype(str)
hist_parts.append(g[["source", "sport", "season", "date", "gid", "leg_key", "player_key", "market",
                     "market_group", "line", "yes_ask", "no_ask", "fair_yes", "fair_no",
                     "y_yes", "y_no", "actual", "yes_is_over", "n_books"]])
# gh029 player games (NBA)
pg_nba = nb_df.groupby(["market", "pn", "event_id", "date"], sort=False)["actual"].first().reset_index()
pg_nba["source"] = "gh029_nba"
pg_nba["sport"] = "NBA"
pg_nba["player_key"] = pg_nba["pn"].astype(str)
pg_nba["gid"] = pg_nba["event_id"].astype(str)
player_parts.append(pg_nba[["source", "sport", "market", "player_key", "gid", "date", "actual"]])

hist = pd.concat(hist_parts, ignore_index=True)
for c in ["yes_ask", "no_ask", "fair_yes", "fair_no", "y_yes", "y_no", "actual", "line"]:
    hist[c] = pd.to_numeric(hist[c], errors="coerce")
# eligibility filters
hist["overround"] = hist["yes_ask"] + hist["no_ask"] - 1.0
n0 = len(hist)
hist = hist.dropna(subset=["yes_ask", "no_ask", "fair_yes", "fair_no", "y_yes", "y_no", "line"]).copy()
hist = hist[(hist["yes_ask"].between(0.02, 0.98)) & (hist["no_ask"].between(0.02, 0.98))]
hist = hist[(hist["fair_yes"].between(0.005, 0.995)) & (hist["fair_no"].between(0.005, 0.995))]
hist = hist[(hist["overround"] >= -0.01) & (hist["overround"] <= 0.12)]
hist = hist[(hist["y_yes"].isin([0, 1])) & (hist["y_no"].isin([0, 1]))]
hist = hist[hist["date"] <= CUTOFF].copy()
hist["fair_eq_ask_rate"] = np.isclose(hist["fair_yes"], hist["yes_ask"], atol=1e-9).astype(int)
hist_audit = {
    "rows_before_filters": int(n0), "rows": int(len(hist)),
    "by_source": hist["source"].value_counts().to_dict(),
    "by_sport": hist["sport"].value_counts().to_dict(),
    "by_market_group": hist["market_group"].value_counts().to_dict(),
    "dates": int(hist["date"].nunique()), "date_min": hist["date"].min(), "date_max": hist["date"].max(),
    "fair_eq_ask_rate": float(hist["fair_eq_ask_rate"].mean()),
    "low_ask_005_035_legs": int((hist[["yes_ask", "no_ask"]].min(axis=1).between(0.05, 0.35)).sum()),
    "low_ask_by_source": hist[hist[["yes_ask", "no_ask"]].min(axis=1).between(0.05, 0.35)]["source"].value_counts().to_dict(),
    "low_ask_by_sport": hist[hist[["yes_ask", "no_ask"]].min(axis=1).between(0.05, 0.35)]["sport"].value_counts().to_dict(),
    "low_ask_by_season": hist[hist[["yes_ask", "no_ask"]].min(axis=1).between(0.05, 0.35)]["season"].value_counts().to_dict(),
}
log(f"hist legs final={len(hist)} audit={hist_audit}")
hist.to_parquet(os.path.join(IN, "hist_legs.parquet"), index=False)
del hist, hist_parts, nb_df, g

player_hist = pd.concat(player_parts, ignore_index=True)
player_hist["date"] = player_hist["date"].astype(str)
player_hist["actual"] = pd.to_numeric(player_hist["actual"], errors="coerce")
player_hist = player_hist.dropna(subset=["actual"]).drop_duplicates(["source", "sport", "market", "player_key", "gid", "date"])
player_hist.to_parquet(os.path.join(IN, "player_games_hist.parquet"), index=False)
log(f"player_games_hist={len(player_hist)}")
meta["hist_audit"] = hist_audit
meta["book_contract_audit"] = bc_audit
meta["book_game_contract_audit"] = bg_audit
meta["gh029_nba_audit"] = nba_audit

# ---------------------------------------------------------------- F3 real Kalshi panel (<=2026-12-26)
log("reading fbq880 f3_panel (slate_date<=2026-12-26)")
f3cols = ["sport", "series", "market_type", "ticker", "line", "side", "bid", "ask", "spread",
          "result", "hit", "model_p", "model_p_raw", "slate_date", "minutes_to_tip", "game_key",
          "event_ticker", "game_id", "player", "team", "player_n", "main_line_rank", "injury_status", "volume"]
f3 = pd.read_parquet(os.path.join(ROOT, "research/freebuff_runs/fbq880_work/f3_panel.parquet"),
                     columns=f3cols)
f3["slate_date"] = f3["slate_date"].astype(str)
f3 = f3[(f3["slate_date"] <= CUTOFF) & (~f3["slate_date"].str[5:10].isin(["11-28", "11-29"]))].copy()
f3["side"] = f3["side"].astype(str).str.lower()
log(f"f3 side rows <=cutoff={len(f3)} legs={f3['ticker'].nunique()} dates={f3['slate_date'].nunique()}")
yrow = f3[f3["side"] == "yes"].drop_duplicates("ticker").set_index("ticker")
nrow = f3[f3["side"] == "no"].drop_duplicates("ticker").set_index("ticker")
common = yrow.index.intersection(nrow.index)
yrow = yrow.loc[common]
nrow = nrow.loc[common]
f3l = pd.DataFrame({
    "source": "f3", "sport": yrow["sport"].astype(str).values, "season": "2026-27-F3",
    "date": yrow["slate_date"].astype(str).values, "gid": yrow["game_key"].astype(str).values,
    "leg_key": yrow.index.astype(str).values, "ticker": yrow.index.astype(str).values,
    "player_key": yrow["player_n"].fillna("").astype(str).values,
    "series": yrow["series"].astype(str).values,
    "market": yrow["series"].astype(str).values,
    "line": pd.to_numeric(yrow["line"], errors="coerce").values,
    "yes_ask": pd.to_numeric(yrow["ask"], errors="coerce").values,
    "no_ask": pd.to_numeric(nrow["ask"], errors="coerce").values,
    "yes_bid": pd.to_numeric(yrow["bid"], errors="coerce").values,
    "no_bid": pd.to_numeric(nrow["bid"], errors="coerce").values,
    "spread_yes": pd.to_numeric(yrow["spread"], errors="coerce").values,
    "spread_no": pd.to_numeric(nrow["spread"], errors="coerce").values,
    "y_yes": pd.to_numeric(yrow["hit"], errors="coerce").values,
    "y_no": pd.to_numeric(nrow["hit"], errors="coerce").values,
    "model_p_yes": pd.to_numeric(yrow["model_p"], errors="coerce").values,
    "model_p_no": pd.to_numeric(nrow["model_p"], errors="coerce").values,
    "minutes_to_tip": pd.to_numeric(yrow["minutes_to_tip"], errors="coerce").values,
    "main_line_rank": pd.to_numeric(yrow["main_line_rank"], errors="coerce").values,
    "injury_status": yrow["injury_status"].astype(str).values,
    "player": yrow["player"].astype(str).values,
    "team": yrow["team"].astype(str).values,
    "game_id": yrow["game_id"].astype(str).values,
    "event_ticker": yrow["event_ticker"].astype(str).values,
    "player_n": yrow["player_n"].astype(str).values,
})
mid_yes = (f3l["yes_bid"] + f3l["yes_ask"]) / 2.0
mid_no = (f3l["no_bid"] + f3l["no_ask"]) / 2.0
s = mid_yes + mid_no
f3l["fair_yes"] = np.where(s > 0, mid_yes / s, np.nan)
f3l["fair_no"] = 1.0 - f3l["fair_yes"]

mgroup = {
    "KXNBAPTS": "prop", "KXNBAREB": "prop", "KXNBAAST": "prop", "KXNBA3PT": "prop",
    "KXNHLPTS": "prop", "KXNCAAMBTOTAL": "total", "KXNCAAMBSPREAD": "spread",
    "KXNCAAMBGAME": "moneyline",
}
override = {  # parity-odd 2026-12-08 / 2026-12-09 totals and spreads
    "KXNCAAMBTOTAL": "total",
}
f3l["market_group"] = f3l["series"].map(mgroup).fillna("other")
f3l["yes_is_over"] = f3l["market_group"].isin(["prop", "total"])
f3l["overround"] = f3l["yes_ask"] + f3l["no_ask"] - 1.0
f3l["fair_eq_ask_rate"] = np.isclose(f3l["fair_yes"], f3l["yes_ask"], atol=1e-9).astype(int)
# ELIGIBILITY: both sides real spread <=0.05, asks 0.02..0.98, outcomes complementary
n0 = len(f3l)
f3l = f3l.dropna(subset=["yes_ask", "no_ask", "yes_bid", "no_bid", "fair_yes", "fair_no",
                         "y_yes", "y_no", "line", "spread_yes", "spread_no"]).copy()
f3l = f3l[(f3l["spread_yes"] <= 0.0501) & (f3l["spread_no"] <= 0.0501)]
f3l = f3l[(f3l["yes_ask"].between(0.02, 0.98)) & (f3l["no_ask"].between(0.02, 0.98))]
f3l = f3l[(f3l["fair_yes"].between(0.005, 0.995)) & (f3l["fair_no"].between(0.005, 0.995))]
f3l = f3l[(f3l["y_yes"].isin([0, 1])) & (f3l["y_no"].isin([0, 1]))]
f3l = f3l[(f3l["y_yes"] + f3l["y_no"] == 1)]

# ---- F3 NBA actuals + pid from batch19_box / box_compact / 0033 f3_panel ticker->pid
log("joining F3 NBA actuals/pid from batch19_box + box_compact")
b19 = pd.read_parquet(os.path.join(ROOT, "research/freebuff_runs/fbq_fs_20261228_1901_0033_work/inputs/batch19_box.parquet"),
                      columns=["game_id", "date", "team", "pid", "player", "dnp", "minutes", "pts", "reb", "ast", "tpm"])
b19["gid"] = b19["game_id"].astype(str)
b19["date"] = b19["date"].astype(str)
b19["pid"] = b19["pid"].astype(str)
b19["pn"] = norm_name(b19["player"])
for c in ["minutes", "pts", "reb", "ast", "tpm"]:
    b19[c] = pd.to_numeric(b19[c], errors="coerce")
b19["dnp"] = b19["dnp"].astype(str).str.lower().isin(["true", "1"])
b19_map = b19.drop_duplicates(["gid", "pn"])[["gid", "pn", "pid", "date", "team", "dnp", "minutes", "pts", "reb", "ast", "tpm"]]
nb_mask = f3l["sport"] == "NBA"
nb = f3l[nb_mask].copy()
nb["pn_norm"] = norm_name(nb["player"])
bm = b19.drop_duplicates(["gid", "pn"])[["gid", "pn", "pid", "date", "team", "dnp", "minutes", "pts", "reb", "ast", "tpm"]].rename(
    columns={"gid": "gid_b19", "pn": "pn_b19", "pid": "pid_b19", "date": "date_b19", "team": "team_b19",
             "dnp": "dnp_b19", "minutes": "min_b19", "pts": "pts_b19", "reb": "reb_b19",
             "ast": "ast_b19", "tpm": "tpm_b19"})
nb = nb.merge(bm, left_on=["game_id", "pn_norm"], right_on=["gid_b19", "pn_b19"], how="left")
# 0033 f3_panel ticker -> pid fallback
p33 = pd.read_parquet(os.path.join(ROOT, "research/freebuff_runs/fbq_fs_20261228_1901_0033_work/inputs/f3_panel.parquet"),
                      columns=["ticker", "pid"])
p33["pid"] = p33["pid"].astype(str)
p33_map = p33.drop_duplicates("ticker")[["ticker", "pid"]].rename(columns={"pid": "pid_33"})
nb = nb.merge(p33_map, on="ticker", how="left")
nb["pid"] = nb["pid_b19"].where(nb["pid_b19"].notna(), nb["pid_33"])
# actual stats from batch19 by (gid, pid) as fallback/enrichment
bp = b19.drop_duplicates(["gid", "pid"])[["gid", "pid", "pts", "reb", "ast", "tpm", "dnp", "minutes"]].rename(
    columns={"gid": "gid_bp", "pid": "pid_bp", "pts": "pts_bp", "reb": "reb_bp", "ast": "ast_bp",
             "tpm": "tpm_bp", "dnp": "dnp_bp", "minutes": "min_bp"})
nb = nb.merge(bp, left_on=["game_id", "pid"], right_on=["gid_bp", "pid_bp"], how="left")
for c in ["pts", "reb", "ast", "tpm"]:
    v1 = pd.to_numeric(nb[c + "_b19"], errors="coerce")
    v2 = pd.to_numeric(nb[c + "_bp"], errors="coerce")
    nb[c + "_val"] = v1.where(v1.notna(), v2)
min_all = pd.to_numeric(nb["min_b19"], errors="coerce")
min_all = min_all.where(min_all.notna(), pd.to_numeric(nb["min_bp"], errors="coerce"))
dnp_all = (nb["dnp_b19"].astype(str).str.lower().isin(["true", "1"])
          | nb["dnp_bp"].astype(str).str.lower().isin(["true", "1"]))
nb["dnp_flag"] = dnp_all | (min_all <= 0)
market_stat = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}
nb["actual"] = np.nan
for ser, stat in market_stat.items():
    m = nb["series"] == ser
    nb.loc[m, "actual"] = nb.loc[m, stat + "_val"]
nba_f3_match = float(nb["actual"].notna().mean())
# replace NBA rows in f3l
f3l = f3l[~nb_mask].copy()
drop_cols = [c for c in nb.columns if c.startswith(("gid_b19", "pn_b19", "pid_b19", "date_b19", "team_b19",
                                                   "dnp_b19", "min_b19", "pts_b19", "reb_b19", "ast_b19",
                                                   "tpm_b19", "pid_33", "gid_bp", "pid_bp", "pts_bp",
                                                   "reb_bp", "ast_bp", "tpm_bp", "dnp_bp", "min_bp",
                                                   "pts_val", "reb_val", "ast_val", "tpm_val"))]
f3l = pd.concat([f3l, nb.drop(columns=drop_cols)], ignore_index=True)
log(f"F3 NBA actual match rate={nba_f3_match:.4f}")

# ---- F3 NHL actuals/pid from fs_nhl_work/box_players.parquet
log("joining F3 NHL actuals/pid from box_players")
nh_box = pd.read_parquet(os.path.join(ROOT, "research/freebuff_runs/fs_nhl_work/box_players.parquet"),
                         columns=["gid", "slate_date_et", "team", "opp", "pid", "first_initial", "last_name", "points"])
nh_box["date"] = nh_box["slate_date_et"].astype(str)
nh_box["pid"] = nh_box["pid"].astype(str)
nh_box["pn2"] = (nh_box["first_initial"].astype(str) + " " + nh_box["last_name"].astype(str)).str.lower().str.replace(r"[^a-z ]", " ", regex=True).str.replace(r"\s+", " ", regex=True).str.strip()
nh_box["team"] = nh_box["team"].astype(str)
nh_box["points"] = pd.to_numeric(nh_box["points"], errors="coerce")
nh_mask = f3l["sport"] == "NHL"
nh = f3l[nh_mask].copy()
def _pn2(x):
    parts = str(x).split()
    if not parts:
        return ""
    return (parts[0][0] + " " + parts[-1]).lower()
nh["pn2"] = nh["player"].map(_pn2)
b_t = nh_box.drop_duplicates(["date", "team", "pn2"])[["date", "team", "pn2", "pid", "points"]]
b_n = nh_box.drop_duplicates(["date", "pn2"])[["date", "pn2", "pid", "points"]]
b_t = nh_box.drop_duplicates(["date", "team", "pn2"])[["date", "team", "pn2", "pid", "points"]].rename(
    columns={"pid": "pid_nh", "points": "points_nh"})
b_n = nh_box.drop_duplicates(["date", "pn2"])[["date", "pn2", "pid", "points"]].rename(
    columns={"pid": "pid_nh2", "points": "points_nh2"})
nh = nh.merge(b_t, on=["date", "team", "pn2"], how="left")
nh = nh.merge(b_n, on=["date", "pn2"], how="left")
nh["pid"] = nh["pid_nh"].where(nh["pid_nh"].notna(), nh["pid_nh2"])
nh["actual"] = pd.to_numeric(nh["points_nh"], errors="coerce")
nh["actual"] = nh["actual"].where(nh["actual"].notna(), pd.to_numeric(nh["points_nh2"], errors="coerce"))
nhl_f3_match = float(nh["actual"].notna().mean())
nh["dnp_flag"] = False
nh["pid"] = nh["pid"].astype(str)
f3l = f3l[~nh_mask].copy()
drop_nh = [c for c in ["pn2", "pid_nh", "points_nh", "pid_nh2", "points_nh2"] if c in nh.columns]
f3l = pd.concat([f3l, nh.drop(columns=drop_nh)], ignore_index=True)
log(f"F3 NHL actual match rate={nhl_f3_match:.4f}")

f3_audit = {
    "rows_pair_before_filters": int(n0), "legs": int(len(f3l)),
    "by_sport": f3l["sport"].value_counts().to_dict(),
    "by_series": f3l["series"].value_counts().to_dict(),
    "by_market_group": f3l["market_group"].value_counts().to_dict(),
    "dates": int(f3l["date"].nunique()), "date_min": f3l["date"].min(), "date_max": f3l["date"].max(),
    "games": int(f3l["gid"].nunique()),
    "fair_eq_ask_rate": float(f3l["fair_eq_ask_rate"].mean()),
    "yes_no_complement_rate": float((f3l["y_yes"] + f3l["y_no"] == 1).mean()),
    "low_ask_005_035_legs": int((f3l[["yes_ask", "no_ask"]].min(axis=1).between(0.05, 0.35)).sum()),
    "low_ask_by_sport": f3l[f3l[["yes_ask", "no_ask"]].min(axis=1).between(0.05, 0.35)]["sport"].value_counts().to_dict(),
    "low_ask_by_market_group": f3l[f3l[["yes_ask", "no_ask"]].min(axis=1).between(0.05, 0.35)]["market_group"].value_counts().to_dict(),
    "nba_actual_match_rate": nba_f3_match,
    "nhl_actual_match_rate": nhl_f3_match,
    "actual_present_share_by_sport": f3l.groupby("sport")["actual"].apply(lambda s: float(s.notna().mean())).round(4).to_dict(),
    "dnp_excluded_nba": int(nb["dnp_flag"].sum()) if "dnp_flag" in nb.columns else None,
    "model_p_no_present_share": float(f3l["model_p_no"].notna().mean()),
}
# actual consistency for F3 matched (actual>line <=> y_yes==1)
cons_rows = f3l[f3l["actual"].notna() & f3l["line"].notna()].copy()
f3_audit["actual_outcome_consistency"] = float(((cons_rows["actual"] > cons_rows["line"]).astype(float) == cons_rows["y_yes"]).mean()) if len(cons_rows) else None
f3_audit["actual_consistency_n"] = int(len(cons_rows))
log(f"F3 legs final={len(f3l)} audit={ {k: f3_audit[k] for k in ['legs','dates','games','fair_eq_ask_rate','low_ask_005_035_legs','nba_actual_match_rate','nhl_actual_match_rate','actual_outcome_consistency']} }")

f3_keep = ["source", "sport", "season", "date", "gid", "leg_key", "ticker", "player_key", "market", "series",
           "market_group", "line", "yes_ask", "no_ask", "yes_bid", "no_bid", "fair_yes", "fair_no",
           "y_yes", "y_no", "actual", "yes_is_over", "model_p_yes", "model_p_no", "spread_yes", "spread_no",
           "minutes_to_tip", "main_line_rank", "injury_status", "player", "team", "pid", "dnp_flag", "overround"]
for c in f3_keep:
    if c not in f3l.columns:
        f3l[c] = np.nan
f3l[f3_keep].to_parquet(os.path.join(IN, "f3_legs.parquet"), index=False)
meta["f3_audit"] = f3_audit

# ---------------------------------------------------------------- box history tables for prior features (F3)
log("building box history tables")
bc_df = pd.read_parquet(os.path.join(ROOT, "research/freebuff_runs/fbq_fs_20261228_1901_0033_work/inputs/box_compact.parquet"),
                        columns=["season_label", "gid", "date_et", "pid", "team", "dnp", "min", "pts", "reb", "ast", "tpm"])
bc_df["date"] = bc_df["date_et"].astype(str)
bc_df["pid"] = bc_df["pid"].astype(str)
bc_df["gid"] = bc_df["gid"].astype(str)
bc_df["min"] = pd.to_numeric(bc_df["min"], errors="coerce")
for c in ["pts", "reb", "ast", "tpm"]:
    bc_df[c] = pd.to_numeric(bc_df[c], errors="coerce")
bc_df["dnp"] = bc_df["dnp"].astype(str).str.lower().isin(["true", "1"]) | (bc_df["min"] <= 0)
b19_hist = b19[["gid", "date", "pid", "minutes", "pts", "reb", "ast", "tpm", "dnp"]].rename(columns={"minutes": "min"}).copy()
b19_hist["gid"] = b19_hist["gid"].astype(str)
bc_all = pd.concat([b19_hist[["gid", "date", "pid", "min", "pts", "reb", "ast", "tpm", "dnp"]],
                    bc_df[["gid", "date", "pid", "min", "pts", "reb", "ast", "tpm", "dnp"]]], ignore_index=True)
bc_all = bc_all[bc_all["date"] <= CUTOFF].copy()
# prefer most recent source on duplicate (b19 first then box_compact; drop dup pid/date keeping first)
conf = bc_all.groupby(["pid", "date"])[["pts", "reb", "ast", "tpm"]].nunique().max().max()
bc_all = bc_all.drop_duplicates(["pid", "date"], keep="first")
bc_all.to_parquet(os.path.join(IN, "box_nba_player_games.parquet"), index=False)
log(f"box_nba_player_games={len(bc_all)} conflict_max={conf}")

nh_hist = nh_box[["pid", "date", "points"]].rename(columns={"points": "points"})
nh_hist = nh_hist[nh_hist["date"] <= CUTOFF].drop_duplicates(["pid", "date"])
nh_hist.to_parquet(os.path.join(IN, "box_nhl_player_games.parquet"), index=False)
log(f"box_nhl_player_games={len(nh_hist)}")

meta["created"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
meta["inputs_note"] = ("All sources are derived files <=2026-12-26. Historical real-vig sources use "
                       "price_source in {book_contract, book_game_contract, gh029 multi-book consensus}; "
                       "translated_main_fair zero-vig rows excluded. F3 uses real Kalshi asks from quote_time_log-derived panel.")
meta["box_nba_overlap_conflict_max"] = float(conf) if conf == conf else None
with open(os.path.join(IN, "inputs_meta.json"), "w") as fh:
    json.dump(meta, fh, indent=2)
log("prep done")
