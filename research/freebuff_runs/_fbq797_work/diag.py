import json, os, sys, glob
import numpy as np
import pandas as pd

BUNDLE = os.path.join(os.environ["AGENT37_INPUT_DIR"], "bundle") if os.environ.get("AGENT37_INPUT_DIR") else "/workspace/master-betting/research/freebuff_runs/_fbq797_work/bundle"
OUT = os.environ.get("AGENT37_OUTPUT_DIR", "/workspace/master-betting/research/freebuff_runs/_fbq797_work/diag_out")
os.makedirs(OUT, exist_ok=True)

NAMES = {
    "Anaheim Ducks": "ANA", "Boston Bruins": "BOS", "Buffalo Sabres": "BUF",
    "Carolina Hurricanes": "CAR", "Columbus Blue Jackets": "CBJ", "Calgary Flames": "CGY",
    "Chicago Blackhawks": "CHI", "Colorado Avalanche": "COL", "Dallas Stars": "DAL",
    "Detroit Red Wings": "DET", "Edmonton Oilers": "EDM", "Florida Panthers": "FLA",
    "Los Angeles Kings": "LAK", "Minnesota Wild": "MIN", "Montréal Canadiens": "MTL",
    "Montreal Canadiens": "MTL", "New Jersey Devils": "NJD", "Nashville Predators": "NSH",
    "New York Islanders": "NYI", "New York Rangers": "NYR", "Ottawa Senators": "OTT",
    "Philadelphia Flyers": "PHI", "Pittsburgh Penguins": "PIT", "Seattle Kraken": "SEA",
    "San Jose Sharks": "SJS", "St Louis Blues": "STL", "St. Louis Blues": "STL",
    "Tampa Bay Lightning": "TBL", "Toronto Maple Leafs": "TOR", "Utah Hockey Club": "UTA",
    "Utah Mammoth": "UTA", "Arizona Coyotes": "ARI", "Vancouver Canucks": "VAN",
    "Vegas Golden Knights": "VGK", "Winnipeg Jets": "WPG", "Washington Capitals": "WSH",
}
ALIAS = {"WIN": "WPG", "WAS": "WSH", "TB": "TBL", "LA": "LAK", "SJ": "SJS",
         "NJ": "NJD", "ARI": "UTA", "PHX": "ARI"}


def norm(x):
    s = str(x).strip().upper()
    return ALIAS.get(s, s)


def imp(price):
    p = pd.to_numeric(price, errors="coerce").values.astype(float)
    return np.where(p > 0, 100.0 / (p + 100.0), -p / (-p + 100.0))


ga = pd.read_parquet(os.path.join(BUNDLE, "games_analysis.parquet"))
box = pd.read_parquet(os.path.join(BUNDLE, "nhl_box.parquet"))
od = pd.read_parquet(os.path.join(BUNDLE, "odds_alts.parquet"))
qtl = pd.read_parquet(os.path.join(BUNDLE, "qtl_nhl.parquet"))
cov = json.load(open(os.path.join(BUNDLE, "coverage.json")))

ga["season_lbl"] = ga["season"].map({2023: "2023-24", 2024: "2024-25", 2025: "2025-26", 2026: "2026-27"})
print("GA season/date:", ga.groupby("season_lbl")["slate_date"].agg(["count", "min", "max"]).to_string())
print("GA date vs slate_date mismatch:", int((ga["date"].astype(str) != ga["slate_date"].astype(str)).sum()), flush=True)

od["team_h"] = od["home_team"].map(NAMES)
od["team_a"] = od["away_team"].map(NAMES)
print("odds name unmapped:", int(od["team_h"].isna().sum() + od["team_a"].isna().sum()))
od["slate_date"] = od["slate_date"].astype(str)
hist_key = ga[["gid", "slate_date", "team_h", "team_a", "season_lbl", "total", "margin",
               "close_tot", "close_p_over", "close_p_ml", "close_p_pl_fav", "close_pl_fav_home"]].copy()
box_key = box[["gid", "slate_date", "home_team", "away_team", "total", "margin", "home_score", "away_score"]].copy()
box_key["team_h"] = box_key["home_team"].map(norm)
box_key["team_a"] = box_key["away_team"].map(norm)
all_games = pd.concat([
    hist_key[["gid", "slate_date", "team_h", "team_a", "season_lbl", "total", "margin"]],
    box_key[["gid", "slate_date", "team_h", "team_a", "total", "margin"]].assign(season_lbl="2026-27")
], ignore_index=True).drop_duplicates(["slate_date", "team_h", "team_a"])
print("all_games", len(all_games), all_games.season_lbl.value_counts().to_dict())
om = od.merge(all_games, on=["slate_date", "team_h", "team_a"], how="left")
print("odds merged:", len(om), "matched:", int(om["gid"].notna().sum()),
      om.groupby("kind")["gid"].apply(lambda s: float(s.notna().mean())).to_dict())
om = om[om["gid"].notna()].copy()
om["p"] = imp(om["price"])

# Totals ladder
tot = om[om["market"] == "alternate_totals"].copy()
tot = tot[tot["outcome"].isin(["Over", "Under"])]
tot = tot.groupby(["event_id", "slate_date", "gid", "season_lbl", "point", "bookmaker", "outcome"], as_index=False)["p"].median()
tp = tot.pivot_table(index=["event_id", "slate_date", "gid", "season_lbl", "point", "bookmaker"],
                     columns="outcome", values="p").dropna().reset_index()
tp["fair_under"] = tp["Under"] / (tp["Under"] + tp["Over"])
tp["ask_under"] = tp["Under"]
agg = tp.groupby(["gid", "slate_date", "season_lbl", "point"], as_index=False).agg(
    ask_under=("ask_under", "median"), fair_under=("fair_under", "median"),
    n_books=("ask_under", "size"))
agg = agg.merge(ga[["gid", "total"]], on="gid", how="left")
agg["hit"] = (agg["total"] <= agg["point"]).astype(float)
print("\n=== TOTALS real-vig book ladder: NO Over L (Under L) ===")
for L in [7.5, 8.5, 9.5, 10.5, 11.5]:
    z = agg[(agg["point"] == L) & (agg["ask_under"] >= 0.85) & (agg["ask_under"] <= 0.98)]
    for band, lo, hi in [("85_90", 0.85, 0.90), ("90_95", 0.90, 0.95), ("95_98", 0.95, 0.980001), ("ALL", 0.85, 0.980001)]:
        zz = z[(z["ask_under"] >= lo) & (z["ask_under"] < hi)] if band != "ALL" else z
        if len(zz) == 0:
            continue
        print(f"L={L} band={band:5s} n={len(zz):5d} games={zz.gid.nunique():4d} dates={zz.slate_date.nunique():3d} "
              f"hit={zz.hit.mean():.4f} ask={zz.ask_under.mean():.4f} fair={zz.fair_under.mean():.4f} "
              f"hit-ask={(zz.hit.mean()-zz.ask_under.mean())*100:+.2f}pp "
              f"seasons={zz.season_lbl.value_counts().to_dict()}")

# Spreads: directly quoted high-prob team +L YES = opponent NO -L
sp = om[(om["market"] == "alternate_spreads")].copy()
sp[" handicap"] = pd.to_numeric(sp["point"], errors="coerce")
sp = sp.rename(columns={" handicap": "handicap"})
sp = sp[sp["handicap"].isin([1.5, 2.5, 3.5, 4.5, 5.5])]
sp = sp.groupby(["event_id", "slate_date", "gid", "season_lbl", "handicap", "bookmaker", "outcome"], as_index=False)["p"].median()
sp["team"] = sp["outcome"].map(norm)
sp["abs_line"] = sp["handicap"].abs()
sp["side"] = np.where(sp["handicap"] > 0, "DOG_PLUS", "FAV_MINUS")
# high-prob side: DOG_PLUS (p directly); its event: team_margin > -L  <=>  opp does NOT win by > L
hp = sp[sp["side"] == "DOG_PLUS"][["event_id", "slate_date", "gid", "season_lbl", "abs_line", "bookmaker", "team", "p"]].rename(
    columns={"team": "dog_team", "p": "ask_dog"})
fm = sp[sp["side"] == "FAV_MINUS"][["event_id", "slate_date", "gid", "season_lbl", "abs_line", "bookmaker", "team", "p"]].rename(
    columns={"team": "fav_team", "p": "p_fav"})
spj = hp.merge(fm, on=["event_id", "slate_date", "gid", "season_lbl", "abs_line", "bookmaker"], how="left")
spj["fair_dog"] = spj["ask_dog"] / (spj["ask_dog"] + spj["p_fav"])
spa = spj.groupby(["gid", "slate_date", "season_lbl", "abs_line", "dog_team"], as_index=False).agg(
    ask=("ask_dog", "median"), fair=("fair_dog", "median"), n_books=("ask_dog", "size"))
spa = spa.merge(ga[["gid", "team_h", "team_a", "margin", "close_p_ml"]], on="gid", how="left")
spa["dog_margin"] = np.where(spa["dog_team"] == spa["team_h"], spa["margin"], -spa["margin"])
spa["hit"] = (spa["dog_margin"] > -spa["abs_line"]).astype(float)
print("\n=== SPREADS real-vig book ladder: NO <fav> wins by over L ===")
for L in [1.5, 2.5, 3.5, 4.5, 5.5]:
    z = spa[(spa["abs_line"] == L) & (spa["ask"] >= 0.85) & (spa["ask"] <= 0.98)]
    for band, lo, hi in [("85_90", 0.85, 0.90), ("90_95", 0.90, 0.95), ("95_98", 0.95, 0.980001), ("ALL", 0.85, 0.980001)]:
        zz = z[(z["ask"] >= lo) & (z["ask"] < hi)] if band != "ALL" else z
        if len(zz) == 0:
            continue
        print(f"L={L} band={band:5s} n={len(zz):5d} games={zz.gid.nunique():4d} dates={zz.slate_date.nunique():3d} "
              f"hit={zz.hit.mean():.4f} ask={zz.ask.mean():.4f} fair={zz.fair.mean():.4f} "
              f"hit-ask={(zz.hit.mean()-zz.ask.mean())*100:+.2f}pp "
              f"seasons={zz.season_lbl.value_counts().to_dict()}")

# F3 Kalshi
q = qtl.copy()
q["sd"] = q["sd"].astype(str)
q = q.drop_duplicates(["ticker", "snapshot_ts_utc", "yes_ask", "no_ask"])
q["rn"] = q.groupby(["ticker", "side"])["minutes_to_tip"].transform(
    lambda s: s.abs().rank(method="first"))
q = q[q["rn"] == 1].drop_duplicates("ticker")
q["sp_yes"] = q["yes_ask"] - q["yes_bid"]
q["sp_no"] = q["no_ask"] - q["no_bid"]
q = q[(q["sp_yes"] <= 0.06 + 1e-9) & (q["sp_no"] <= 0.06 + 1e-9) &
      (q["yes_ask"] > 0) & (q["yes_ask"] < 1) & (q["no_ask"] > 0) & (q["no_ask"] < 1)]
q["fair_mid"] = 0.5 * ((q["yes_bid"] + q["yes_ask"]) / 2 + (1 - (q["no_bid"] + q["no_ask"]) / 2))
print("\n=== F3 Kalshi panel ===", len(q), "tickers", "dates", q.sd.nunique(), "games", q.game_key.nunique())
tot_f3 = q[q.series == "KXNHLTOTAL"]
for L in [7.5, 8.5, 9.5]:
    z = tot_f3[(tot_f3.line == L) & (tot_f3.no_ask >= 0.85) & (tot_f3.no_ask <= 0.98)]
    print(f"KXNHLTOTAL NO Over {L}: n={len(z)} dates={z.sd.nunique()} games={z.game_key.nunique()} "
          f"ask={z.no_ask.mean():.4f} mid={z.fair_mid.mean():.4f}")
sp_f3 = q[(q.series == "KXNHLSPREAD") & (q.no_ask >= 0.85) & (q.no_ask <= 0.98)]
print(f"KXNHLSPREAD NO: n={len(sp_f3)} dates={sp_f3.sd.nunique()} games={sp_f3.game_key.nunique()} "
      f"lines={sp_f3.line.value_counts().to_dict()}")
print("sample spread tickers:", sp_f3[["ticker", "kalshi_title", "line", "yes_ask", "no_ask"]].head(8).to_string())
