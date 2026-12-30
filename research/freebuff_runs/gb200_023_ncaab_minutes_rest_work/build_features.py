#!/usr/bin/env python3
"""Build enriched NCAAB leg tables for GB200-023 (research only).

Universes:
  A) real_distinct_legs NCAAB (real Kalshi ticket legs; 80-95c band; discovery + holdout)
  B) kalshi_legs_85_95 NCAAB (real Kalshi 85-95c asks; pre-holdout dates only)
  C) fs_parlay_legs NCAAB 80-95 (multi-season book_game_contract; supporting descriptive only)
"""
import os
import re
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C

RE_TRAIL_DIGITS = re.compile(r"\d+$")
RE_LAST_DIGITS = re.compile(r"(\d+(?:\.\d+)?)$")


def parse_ticker_suffix(s):
    s = str(s)
    parts = s.split("-")
    return parts[-1] if parts else ""


def parse_team_code(suffix, family):
    if family.lower() == "total":
        return None
    code = RE_TRAIL_DIGITS.sub("", suffix)
    if not code or code.isdigit():
        return None
    return code


def parse_line(suffix, family):
    if family.lower() == "moneyline" or family.lower() == "ml":
        return np.nan
    m = RE_LAST_DIGITS.search(suffix)
    if not m:
        return np.nan
    try:
        return float(m.group(1))
    except Exception:
        return np.nan


def build_real_legs(g, tg, matcher):
    d = pd.read_parquet(f"{C.INPUTS}/real_distinct_legs.parquet")
    df = d[d["sport"].astype(str).str.lower() == "cbb"].copy()
    df["game_key"] = df["game_key"].astype(str)
    ukeys = df["game_key"].dropna().unique()
    mm = {k: matcher.match(k) for k in ukeys}
    df["game_id"] = df["game_key"].map(lambda k: mm.get(k, {}).get("game_id"))
    df["match_score"] = df["game_key"].map(lambda k: mm.get(k, {}).get("match_score"))
    df["code_map"] = df["game_key"].map(lambda k: mm.get(k, {}).get("code_map"))
    df["suffix"] = df["market_ticker"].map(parse_ticker_suffix)
    df["team_code"] = [parse_team_code(s, f) for s, f in zip(df["suffix"], df["mtype"])]
    df["line"] = [parse_line(s, f) for s, f in zip(df["suffix"], df["mtype"])]
    df["spread_line"] = np.where(df["mtype"] == "spread", df["line"], np.nan)
    df["total_line"] = np.where(df["mtype"] == "total", df["line"], np.nan)

    def subj_team(row):
        cm = row["code_map"]
        if isinstance(cm, dict) and row["team_code"]:
            return cm.get(row["team_code"])
        return None

    df["subject_team"] = df.apply(subj_team, axis=1)
    df = df.merge(g, on="game_id", how="left", suffixes=("", "_g"))
    # dominant date for clusters: game ET date when matched, else placed date
    df["slate_date"] = df["slate_date"].fillna(df["placed_date"].astype(str))
    df["date"] = df["slate_date"]
    df["price_band"] = np.where(df["price"] < 0.85, "0.80-0.85",
                                np.where(df["price"] < 0.90, "0.85-0.90", "0.90-0.95"))
    df["is_prop"] = df["mtype"].astype(str).str.startswith("prop")
    df["live_flag"] = df["live"].fillna(False).astype(bool)
    df["fold"] = C.assign_folds_real(df)
    df["subject_is_fav"] = (df["subject_team"].notna()) & (df["subject_team"] == df["fav_team"])
    df["subject_is_home"] = (df["subject_team"].notna()) & (df["subject_team"] == df["home_team"])

    # subject-team features from team_games
    tf = tg.copy()
    tf_cols = ["game_id", "team", "rest_days", "b2b", "three_in_four", "four_in_six",
               "games_last_7", "games_last_14", "prior_margin_l10", "prior_total_l10",
               "prior_win_pct", "opp_rest_days", "opp_b2b", "opp_three_in_four",
               "role_starter_share_l5", "role_top3_share_l5", "role_top1_share_l5",
               "hhi_l5", "n_used_l5", "role_starter_share_std_l5", "role_top3_share_std_l5",
               "any_core_absent_prev", "star_absent_prev", "core_absent_prev", "continuity_prev"]
    tf = tf[[c for c in tf_cols if c in tf.columns]].rename(
        columns={c: "subj_" + c for c in tf_cols if c in tf.columns and c not in ("game_id", "team")})
    df = df.merge(tf, left_on=["game_id", "subject_team"], right_on=["game_id", "team"],
                  how="left", suffixes=("", "_tf"))
    if "team" in df.columns:
        df = df.drop(columns=["team"])
    return df


def build_kalshi_legs(g, tg, matcher):
    k = pd.read_csv(f"{C.INPUTS}/kalshi_legs_85_95.csv.gz")
    df = k[k["sport"] == "NCAAB"].copy()
    df["game_key"] = df["game"].astype(str).str.replace("NCAAB:", "", regex=False)
    df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
    df = df[df["date"] < C.HOLDOUT_START].copy()
    ukeys = df["game_key"].dropna().unique()
    mm = {gk: matcher.match(gk) for gk in ukeys}
    df["game_id"] = df["game_key"].map(lambda x: mm.get(x, {}).get("game_id"))
    df["match_score"] = df["game_key"].map(lambda x: mm.get(x, {}).get("match_score"))
    df["code_map"] = df["game_key"].map(lambda x: mm.get(x, {}).get("code_map"))
    df["suffix"] = df["kalshi_ticker"].map(parse_ticker_suffix)
    df["team_code"] = [parse_team_code(s, f) for s, f in zip(df["suffix"], df["stat_family"])]
    df["line"] = [parse_line(s, f) for s, f in zip(df["suffix"], df["stat_family"])]
    df["spread_line"] = np.where(df["stat_family"] == "Spread", df["line"], np.nan)
    df["total_line"] = np.where(df["stat_family"] == "Total", df["line"], np.nan)

    def subj_team(row):
        cm = row["code_map"]
        if isinstance(cm, dict) and row["team_code"]:
            return cm.get(row["team_code"])
        return None

    df["subject_team"] = df.apply(subj_team, axis=1)
    df["hit"] = df["outcome_hit"].astype(int)
    df["price"] = df["ask"].astype(float)
    df["spread_w"] = (df["ask"].astype(float) - df["bid"].astype(float))
    df = df.merge(g, on="game_id", how="left", suffixes=("", "_g"))
    df["slate_date"] = df["date"]
    df["subject_is_fav"] = (df["subject_team"].notna()) & (df["subject_team"] == df["fav_team"])
    df["subject_is_home"] = (df["subject_team"].notna()) & (df["subject_team"] == df["home_team"])

    tf = tg.copy()
    tf_cols = ["game_id", "team", "rest_days", "b2b", "three_in_four", "four_in_six",
               "games_last_7", "games_last_14", "prior_margin_l10", "prior_total_l10",
               "prior_win_pct", "opp_rest_days", "opp_b2b", "opp_three_in_four",
               "role_starter_share_l5", "role_top3_share_l5", "role_top1_share_l5",
               "hhi_l5", "n_used_l5", "role_starter_share_std_l5", "role_top3_share_std_l5",
               "any_core_absent_prev", "star_absent_prev", "core_absent_prev", "continuity_prev"]
    tf = tf[[c for c in tf_cols if c in tf.columns]].rename(
        columns={c: "subj_" + c for c in tf_cols if c in tf.columns and c not in ("game_id", "team")})
    df = df.merge(tf, left_on=["game_id", "subject_team"], right_on=["game_id", "team"],
                  how="left", suffixes=("", "_tf"))
    if "team" in df.columns:
        df = df.drop(columns=["team"])

    # chronological 3 folds by date volume (no outcome use)
    dates = sorted(df["date"].dropna().unique())
    counts = df.groupby("date").size().reindex(dates).fillna(0).values
    cum = np.cumsum(counts)
    cut1 = dates[int(np.searchsorted(cum, cum[-1] / 3.0))]
    cut2 = dates[int(np.searchsorted(cum, 2.0 * cum[-1] / 3.0))]
    df["fold"] = np.where(df["date"] <= cut1, 1, np.where(df["date"] <= cut2, 2, 3))
    df.attrs["fold_cuts"] = (cut1, cut2)
    return df


def build_fs_legs(g):
    f = pd.read_parquet(f"{C.INPUTS}/fs_parlay_legs.parquet",
                        columns=["sport", "season", "date", "gid", "market", "side", "line",
                                 "ask", "fair", "hit", "price_source"])
    df = f[(f["sport"] == "NCAAB") & (f["ask"] >= C.BAND_LO) & (f["ask"] < C.BAND_HI)].copy()
    df["game_key"] = df["gid"].astype(str)
    df["game_id"] = df["gid"].astype(str)
    df["date"] = df["date"].astype(str)
    df["price"] = df["ask"].astype(float)
    df["hit"] = df["hit"].astype(int)
    df["mtype"] = df["market"].astype(str)
    df["stat_family"] = "ML"
    df = df.merge(g, on="game_id", how="left", suffixes=("", "_g"))
    df["slate_date"] = df["slate_date"].fillna(df["date"])
    df["fold"] = np.where(df["season"].astype(str) == df["season"].astype(str).min(), 1, 2)
    return df


def main():
    g, tg = C.build_or_load_features(cache=True)
    g["game_id"] = g["game_id"].astype(str)
    tg["game_id"] = tg["game_id"].astype(str)
    vocab = C.ticker_code_vocab()
    matcher = C.GameMatcher(g, vocab)

    real = build_real_legs(g, tg, matcher)
    kal = build_kalshi_legs(g, tg, matcher)
    fs = build_fs_legs(g)

    real.to_parquet(f"{C.WORK}/cache_real_cbb.parquet", index=False)
    kal.to_parquet(f"{C.WORK}/cache_kalshi_cbb.parquet", index=False)
    fs.to_parquet(f"{C.WORK}/cache_fs_cbb.parquet", index=False)

    b_real = real[(real["price"] >= C.BAND_LO) & (real["price"] < C.BAND_HI)]
    print("REAL cbb all", real.shape, "band", b_real.shape)
    print("  discovery", (b_real["is_holdout"] == 0).sum(), "games", b_real[b_real["is_holdout"] == 0]["game_key"].nunique(),
          "dates", b_real[b_real["is_holdout"] == 0]["slate_date"].nunique())
    print("  holdout", (b_real["is_holdout"] == 1).sum(), "games", b_real[b_real["is_holdout"] == 1]["game_key"].nunique(),
          "dates", b_real[b_real["is_holdout"] == 1]["slate_date"].nunique())
    print("  match rate", round(b_real["game_id"].notna().mean(), 4))
    print("  subject team known", round(b_real["subject_team"].notna().mean(), 4))
    for c in ["b2b_home", "three_in_four_home", "fav_b2b", "dog_b2b", "any_b2b", "any_three_in_four",
              "expected_blowout", "role_starter_share_l5_home", "any_core_absent", "subject_rest_days",
              "subj_role_starter_share_l5"]:
        if c in b_real.columns:
            print(f"  {c}: nonnull={b_real[c].notna().mean():.3f} mean={b_real[c].mean():.3f}")
    print("  folds disc:", b_real[b_real["is_holdout"] == 0]["fold"].value_counts().to_dict())

    print("\nKALSHI cbb", kal.shape, "dates", kal["date"].nunique(), "games", kal["game_key"].nunique())
    print("  match rate", round(kal["game_id"].notna().mean(), 4), "subject known", round(kal["subject_team"].notna().mean(), 4),
          "team legs", round(kal["subject_team"].notna().mean(), 4))
    print("  folds:", kal["fold"].value_counts().to_dict(), "cuts", kal.attrs.get("fold_cuts"))
    print("  fold date ranges:", kal.groupby("fold")["date"].agg(["min", "max"]).to_dict("index"))
    for c in ["b2b_home", "three_in_four_home", "any_b2b", "any_three_in_four", "expected_blowout",
              "role_starter_share_l5_home", "any_core_absent"]:
        if c in kal.columns:
            print(f"  {c}: nonnull={kal[c].notna().mean():.3f} mean={kal[c].mean():.3f}")

    print("\nFS cbb band", fs.shape, "hit", round(fs["hit"].mean(), 4), "ask", round(fs["price"].mean(), 4),
          "fair==ask", round((fs["fair"] == fs["price"]).mean(), 4))
    print("  match rate", round(fs["game_id"].isin(g["game_id"]).mean(), 4),
          "rest nonnull", round(fs["rest_days_home"].notna().mean(), 3),
          "role nonnull", round(fs["role_starter_share_l5_home"].notna().mean(), 3))
    print("  price_source:", fs["price_source"].value_counts().to_dict())
    print("  folds:", fs.groupby("fold")["hit"].agg(["size", "mean"]).to_dict("index"))


if __name__ == "__main__":
    main()
