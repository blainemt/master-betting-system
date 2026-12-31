#!/usr/bin/env python3
"""Deep-dive red-team of the single NEW discovery-pass KEEP (R2b) and home/away match coverage."""
import os, json, warnings
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd

ROOT = "/workspace/master-betting"
INP = os.path.join(ROOT, "research", "gb200_zero_miss", "inputs")
PRIOR_R1 = os.path.join(ROOT, "research", "freebuff_runs", "00_FBQ-GB200-038-R1_ncaaf_F_subm_work")
OUT = os.path.dirname(os.path.abspath(__file__))

k = pd.read_csv(os.path.join(INP, "kalshi_legs_85_95.csv.gz"))
d = k[k["sport"] == "NCAAF"].copy()
d["date"] = d["date"].astype(str)
d["dt"] = pd.to_datetime(d["date"])
d["ask"] = pd.to_numeric(d["ask"], errors="coerce")
d["bid"] = pd.to_numeric(d["bid"], errors="coerce")
d["hit"] = pd.to_numeric(d["outcome_hit"], errors="coerce")
d["mid"] = ((d["ask"] + d["bid"]) / 2).round(4)
d["width"] = (d["ask"] - d["bid"]).round(4)
d = d[d["ask"].notna() & d["hit"].notna()].copy()
d = d[d["date"] < "2026-12-28"].reset_index(drop=True)
parts = d["kalshi_ticker"].str.split("-")
d["gamecode"] = parts.str[1].str.replace(r"^\d{2}[A-Z]{3}\d{2}", "", regex=True)
d["legcode"] = parts.str[2]
d["team_tok"] = d["legcode"].str.replace(r"\d+$", "", regex=True)
d["leg_line"] = pd.to_numeric(d["legcode"].str.extract(r"(\d+)$")[0], errors="coerce")
d["game_key"] = d["date"] + "|" + d["gamecode"].astype(str)
d["stat_family"] = d["stat_family"].astype(str)
d["side"] = d["side"].astype(str)
d["fold"] = np.where(d["date"] <= "2026-10-17", "F1", np.where(d["date"] <= "2026-11-07", "F2", "F3"))

join = pd.read_csv(os.path.join(PRIOR_R1, "join_games_038.csv"))
join["game_id"] = join["game_id"].astype(str)
s = pd.read_parquet(os.path.join(ROOT, "data", "lake", "sport=ncaaf", "table=schedule", "season=2026", "part.parquet"))
meta = s[["game_id", "conference_game", "home_rank", "away_rank", "home_conference", "away_conference",
          "home_division", "away_division", "home_abbreviation", "away_abbreviation", "attendance",
          "week", "neutral_site"]].copy()
meta["game_id"] = meta["game_id"].astype(str)
j2 = join.merge(meta, on="game_id", how="left")
d = d.merge(j2[["date", "game", "conference_game", "home_rank", "away_rank", "home_conference",
                "away_conference", "home_division", "away_division", "home_abbreviation",
                "away_abbreviation", "attendance", "week", "neutral_site"]], on=["date", "game"], how="left")
home_ab = d["home_abbreviation"].astype(str).str.upper()
away_ab = d["away_abbreviation"].astype(str).str.upper()
tok = d["team_tok"].astype(str).str.upper()
d["leg_home_away"] = np.select([d["stat_family"] == "Total", tok == home_ab, tok == away_ab],
                               ["Total", "home", "away"], default="unmatched")
hr = pd.to_numeric(d["home_rank"], errors="coerce")
ar = pd.to_numeric(d["away_rank"], errors="coerce")
d["rank_struct"] = np.select([hr.notna() & ar.notna(), hr.notna() & ar.isna(), hr.isna() & ar.notna()],
                             ["both_ranked", "home_ranked", "away_ranked"], default="none")
d["attend_bin"] = np.select([pd.to_numeric(d["attendance"], errors="coerce").isna(),
                             pd.to_numeric(d["attendance"], errors="coerce") <= 25000],
                            ["missing", "low<=25k"], default="high>25k")
d["fam_max_line"] = d.groupby(["game_key", "stat_family"])["leg_line"].transform("max")
d["alt_dist"] = (d["fam_max_line"] - d["leg_line"]).round(4)
d["legs_game"] = d.groupby("game_key")["kalshi_ticker"].transform("size")
d["week_bin"] = np.select([pd.to_numeric(d["week"], errors="coerce") <= 4,
                           pd.to_numeric(d["week"], errors="coerce") <= 8], ["w1-4", "w5-8"], default="w9-13")
d["ask_band"] = pd.cut(d["ask"], bins=[0.85, 0.89, 0.93, 0.9500001], right=False,
                       labels=["85-89", "89-93", "93-95"]).astype(str)
d["width_bin"] = np.select([d["width"] <= 0.0201, d["width"] <= 0.0501], ["narrow<=2c", "3-5c"], default=">5c")

cell = (d["rank_struct"] == "home_ranked") & (d["leg_home_away"] == "away")
s_ = d[cell]
res = {"n": int(len(s_)), "dates": int(s_["date"].nunique()), "games": int(s_["game_key"].nunique()),
       "hit": float(s_["hit"].mean()), "ask": float(s_["ask"].mean()), "mid": float(s_["mid"].mean()),
       "edge": float(s_["hit"].mean() - s_["ask"].mean()),
       "edge_mid": float(s_["hit"].mean() - s_["mid"].mean()),
       "side": s_["side"].value_counts().to_dict(),
       "stat_family": s_["stat_family"].value_counts().to_dict(),
       "top_dates": s_["date"].value_counts().head(5).to_dict(),
       "top_games": s_["game_key"].value_counts().head(8).to_dict(),
       "top_teams": s_["team_tok"].value_counts().head(10).to_dict(),
       "splits": {}, "loo": {}}
for col in ["side", "stat_family", "ask_band", "width_bin", "week_bin", "attend_bin"]:
    for val in sorted(s_[col].unique()):
        ss = s_[s_[col] == val]
        res["splits"][f"{col}={val}"] = {"n": int(len(ss)), "hit": float(ss["hit"].mean()),
                                          "ask": float(ss["ask"].mean()), "edge": float(ss["hit"].mean() - ss["ask"].mean()),
                                          "edge_mid": float(ss["hit"].mean() - ss["mid"].mean()),
                                          "dates": int(ss["date"].nunique())}
lodo = []
for dt in s_["date"].unique():
    rest = s_[s_["date"] != dt]
    if len(rest) >= 30:
        lodo.append(float(rest["hit"].mean() - rest["ask"].mean()))
loto = []
for tm in s_["team_tok"].unique():
    rest = s_[s_["team_tok"] != tm]
    if len(rest) >= 30:
        loto.append(float(rest["hit"].mean() - rest["ask"].mean()))
logo = []
for gm in s_["game_key"].unique():
    rest = s_[s_["game_key"] != gm]
    if len(rest) >= 30:
        logo.append(float(rest["hit"].mean() - rest["ask"].mean()))
res["loo"] = {"lodo_tested": len(lodo), "lodo_min": min(lodo), "lodo_max": max(lodo),
              "loto_tested": len(loto), "loto_min": min(loto) if loto else None,
              "logo_tested": len(logo), "logo_min": min(logo) if logo else None}

# match coverage
cov = d["leg_home_away"].value_counts().to_dict()
un = d[d["leg_home_away"] == "unmatched"]["team_tok"].value_counts().head(15).to_dict()
res["home_away_coverage"] = cov
res["unmatched_tokens_top"] = un
with open(os.path.join(OUT, "deepdive_038R2b.json"), "w") as f:
    json.dump(res, f, indent=2, default=str)
print(json.dumps({kk: vv for kk, vv in res.items() if kk not in ("splits",)}, indent=1, default=str))
print("== splits ==")
for kk, vv in res["splits"].items():
    print(f"{kk:28s} n={vv['n']:4d} hit={vv['hit']:.4f} ask={vv['ask']:.4f} edge={vv['edge']:+.4f} mid={vv['edge_mid']:+.4f} dates={vv['dates']}")
