import sqlite3, json, math, glob
import numpy as np
import pandas as pd
from scipy import stats

HOLDOUT_START = "2026-12-28"

def cluster_stats(df, ask_col="ask", y_col="y", game_col="game_id"):
    n = len(df)
    if n < 20:
        return None
    g = df.groupby(game_col, observed=True).agg(
        s_r=(y_col, lambda s: float(s.sum())),
        s_a=(ask_col, lambda s: float(s.sum())),
        cnt=(y_col, "size"),
    )
    G = len(g)
    if G < 5:
        return None
    hit = g["s_r"].sum() / n
    ask = g["s_a"].sum() / n
    diff = hit - ask
    resid = (g["s_r"] - g["s_a"]) - g["cnt"] * diff
    var = (G / max(G - 1, 1)) * float((resid ** 2).sum()) / (n ** 2)
    se = math.sqrt(max(var, 1e-12))
    z = diff / se
    p_two = float(2 * stats.t.sf(abs(z), df=max(G - 1, 1)))
    p_pos = float(stats.t.sf(z, df=max(G - 1, 1)))
    return {
        "n": int(n), "n_games": int(G),
        "mean_ask": round(ask, 4), "hit": round(hit, 4),
        "edge_pp": round(diff * 100, 2), "se_pp": round(se * 100, 2),
        "z": round(z, 2), "p_two": p_two, "p_pos": p_pos
    }

def add_bh(df):
    df = df.sort_values("p_pos").reset_index(drop=True)
    m = len(df)
    if m == 0: return df
    df["q_bh_pos"] = np.minimum.accumulate((df["p_pos"] * m / (np.arange(m) + 1))[::-1])[::-1].clip(0, 1)
    return df

records = []

# ==============================================================================
# PART A: NCAAB settled_last_pretip.parquet + data/lake NCAAB schedule (conferences!)
# ==============================================================================
ncaab = pd.read_parquet("research/ncaab/capture/settled_last_pretip.parquet")
ncaab["game_id_str"] = ncaab["game_id"].astype(str)
ncaab["obs_date"] = ncaab["observed_at"].astype(str).str.slice(0, 10)
ncaab = ncaab[ncaab["obs_date"] < HOLDOUT_START].copy()

# Load NCAAB schedule for conference IDs & tip time
sched = pd.read_parquet("data/lake/sport=ncaab/table=schedule/season=2027/part.parquet",
                        columns=["game_id", "date", "home_conference_id", "away_conference_id",
                                 "groups_short_name", "groups_name", "conference_competition", "neutral_site"])
sched["game_id_str"] = sched["game_id"].astype(str)

# ESPN Men's Basketball Conference IDs:
# Power/High-Major: ACC(2), Big 12(8), Big East(4), Big Ten(7), SEC(23), Pac-12(21)
# Upper Mid-Major: A-10(3), AAC(62), Mountain West(44), WCC(29), MVC(18)
POWER_CONFS = {2, 4, 7, 8, 21, 23}
UPPER_MID_CONFS = {3, 18, 29, 44, 62}

def conf_tier(h, a):
    hs = set()
    for c in (h, a):
        if pd.notna(c):
            hs.add(int(c))
    if not hs:
        return "unknown"
    if hs.issubset(POWER_CONFS):
        return "power_vs_power"
    if hs & POWER_CONFS:
        return "power_vs_nonpower"
    if hs & UPPER_MID_CONFS:
        return "mid_major"
    return "small_low_major"

sched["conf_tier"] = [conf_tier(h, a) for h, a in zip(sched["home_conference_id"], sched["away_conference_id"])]
ncaab = ncaab.merge(sched[["game_id_str", "date", "conf_tier", "neutral_site", "conference_competition"]],
                    on="game_id_str", how="left")
ncaab["conf_tier"] = ncaab["conf_tier"].fillna("unknown")
ncaab["tip_hour_utc"] = pd.to_datetime(ncaab["date"], utc=True, errors="coerce").dt.hour
ncaab["tod"] = np.where(ncaab["tip_hour_utc"].isin([2, 3, 4, 5]), "late_night_wc",
               np.where(ncaab["tip_hour_utc"].between(15, 22), "early_afternoon", "prime_evening"))

for c in ("ya", "yb", "na", "nb", "outcome"):
    ncaab[c] = pd.to_numeric(ncaab[c], errors="coerce")
if ncaab["ya"].max() > 1.5:
    for c in ("ya", "yb", "na", "nb"):
        ncaab[c] = ncaab[c] / 100.0

# Build YES and NO favorite sides in [0.80, 0.97] with valid bid > 0
ny = ncaab[(ncaab["ya"] >= 0.80) & (ncaab["ya"] <= 0.97) & (ncaab["yb"] > 0)].copy()
ny["pick_side"] = "yes"; ny["ask"] = ny["ya"]; ny["bid"] = ny["yb"]
ny["spread"] = ny["ya"] - ny["yb"]; ny["y"] = ncaab.loc[ny.index, "outcome"].astype(float)

nn = ncaab[(ncaab["na"] >= 0.80) & (ncaab["na"] <= 0.97) & (ncaab["nb"] > 0)].copy()
nn["pick_side"] = "no"; nn["ask"] = nn["na"]; nn["bid"] = nn["nb"]
nn["spread"] = nn["na"] - nn["nb"]; nn["y"] = 1.0 - ncaab.loc[nn.index, "outcome"].astype(float)

nboth = pd.concat([ny, nn], ignore_index=True)
dates = sorted(nboth["obs_date"].dropna().unique())
split_idx = int(len(dates) * 0.65)
oos_dates = set(dates[split_idx:])
nboth["is_oos"] = nboth["obs_date"].isin(oos_dates)

print(f"=== NCAAB settled_last_pretip (>=0.80, bid>0, ask<=0.97): n={len(nboth):,}, games={nboth['game_id_str'].nunique()} ===")
print("  conf_tier counts:", nboth["conf_tier"].value_counts().to_dict())
print(f"  split: disc=..{dates[split_idx-1]}, oos={dates[split_idx]}..")

nsegs = [
    ("baseline", "all_80_97", nboth),
    ("baseline", "all_85_97", nboth[nboth["ask"] >= 0.85]),
    ("spread_width", "spread_tight_<=0.02", nboth[nboth["spread"] <= 0.02 + 1e-9]),
    ("spread_width", "spread_tight_<=0.03_85+", nboth[(nboth["spread"] <= 0.03 + 1e-9) & (nboth["ask"] >= 0.85)]),
    ("spread_width", "spread_med_0.03_0.05", nboth[(nboth["spread"] > 0.02 + 1e-9) & (nboth["spread"] <= 0.05 + 1e-9)]),
    ("spread_width", "spread_wide_>=0.06", nboth[nboth["spread"] > 0.05 + 1e-9]),
    ("side", "side_yes_80+", nboth[nboth["pick_side"] == "yes"]),
    ("side", "side_no_80+", nboth[nboth["pick_side"] == "no"]),
    ("side", "side_yes_tight", nboth[(nboth["pick_side"] == "yes") & (nboth["spread"] <= 0.03 + 1e-9)]),
    ("side", "side_no_tight", nboth[(nboth["pick_side"] == "no") & (nboth["spread"] <= 0.03 + 1e-9)]),
]
for ct in ["power_vs_power", "power_vs_nonpower", "mid_major", "small_low_major"]:
    g = nboth[nboth["conf_tier"] == ct]
    nsegs.append(("conference", f"conf_{ct}_all", g))
    nsegs.append(("conference", f"conf_{ct}_tight<=0.03", g[g["spread"] <= 0.03 + 1e-9]))
    nsegs.append(("conference", f"conf_{ct}_85+_tight", g[(g["ask"] >= 0.85) & (g["spread"] <= 0.03 + 1e-9)]))
for ser in ["KXNCAAMBGAME", "KXNCAAMB1H", "KXNCAAMBTEAMTOTAL", "KXNCAAMB1HSPREAD", "KXNCAAMB1HTOTAL", "KXNCAAMBSPREAD", "KXNCAAMBTOTAL"]:
    g = nboth[nboth["series"] == ser]
    if len(g) >= 30:
        nsegs.append(("series", f"{ser}_all", g))
        nsegs.append(("series", f"{ser}_tight<=0.03", g[g["spread"] <= 0.03 + 1e-9]))
        nsegs.append(("series", f"{ser}_85+_tight", g[(g["ask"] >= 0.85) & (g["spread"] <= 0.03 + 1e-9)]))
for tb in ["late_night_wc", "early_afternoon", "prime_evening"]:
    g = nboth[nboth["tod"] == tb]
    nsegs.append(("time_of_day", f"tod_{tb}_tight<=0.03", g[g["spread"] <= 0.03 + 1e-9]))

for fam, name, sdf in nsegs:
    full_st = cluster_stats(sdf, "ask", "y", "game_id_str")
    if not full_st: continue
    disc_st = cluster_stats(sdf[~sdf["is_oos"]], "ask", "y", "game_id_str")
    oos_st = cluster_stats(sdf[sdf["is_oos"]], "ask", "y", "game_id_str")
    records.append({
        "sport": "NCAAB", "dataset": "ncaab_pretip",
        "family": fam, "segment": name,
        "n": full_st["n"], "n_games": full_st["n_games"],
        "ask": full_st["mean_ask"], "hit": full_st["hit"],
        "edge_pp": full_st["edge_pp"], "se_pp": full_st["se_pp"],
        "z": full_st["z"], "p_pos": full_st["p_pos"], "p_two": full_st["p_two"],
        "disc_n": disc_st["n"] if disc_st else 0,
        "disc_edge_pp": disc_st["edge_pp"] if disc_st else np.nan,
        "disc_p_pos": disc_st["p_pos"] if disc_st else np.nan,
        "oos_n": oos_st["n"] if oos_st else 0,
        "oos_games": oos_st["n_games"] if oos_st else 0,
        "oos_hit": oos_st["hit"] if oos_st else np.nan,
        "oos_ask": oos_st["mean_ask"] if oos_st else np.nan,
        "oos_edge_pp": oos_st["edge_pp"] if oos_st else np.nan,
        "oos_p_pos": oos_st["p_pos"] if oos_st else np.nan,
    })

# ==============================================================================
# PART B: Clean master.pick_log re-run with 0.80 <= ask <= 0.97 (stripping 0.99 empty-book!)
# ==============================================================================
df = pd.read_parquet("research/creative/thin_markets/cache_kalshi_picklog_pre.parquet")
df = df.sort_values("shown_at").drop_duplicates("leg_key", keep="last").copy()
df = df[(df["ask"] >= 0.80) & (df["ask"] <= 0.97)].copy()
df["y"] = (df["result"] == "win").astype(float)
df["mkt_group"] = df["market"].fillna("").map(lambda m: m if m.startswith("PROP:") else m.upper())
df["is_prop"] = df["mkt_group"].str.startswith("PROP:")
df["side_dir"] = df["selection"].fillna("").str.lower().map(lambda s: "under_no" if s in ("under", "no") else ("over_yes" if s in ("over", "yes") else "other"))
ts = pd.to_datetime(df["start_utc"], utc=True, errors="coerce")
df["tip_hour_utc"] = ts.dt.hour
df["tod"] = np.where(df["tip_hour_utc"].isin([2, 3, 4, 5]), "late_night_wc",
            np.where(df["tip_hour_utc"].between(15, 22), "early_afternoon", "prime_evening"))

print("\n=== CLEAN master.pick_log (0.80 <= ask <= 0.97, NO 0.99 placeholder!) ===")
for sp in ["nba", "nhl", "nfl"]:
    sub = df[df["league"] == sp].copy()
    dates = sorted(sub["game_date"].dropna().unique())
    split_idx = int(len(dates) * 0.65)
    oos_dates = set(dates[split_idx:])
    sub["is_oos"] = sub["game_date"].isin(oos_dates)
    st = cluster_stats(sub, "ask", "y", "event_id")
    print(f"  {sp.upper():4s}: n={len(sub):5,d}, games={sub['event_id'].nunique():3d}, st={st}")

    csegs = [
        ("baseline", "clean_80_97", sub),
        ("baseline", "clean_85_97", sub[sub["ask"] >= 0.85]),
        ("ask_band", "clean_80_85", sub[sub["ask"] < 0.85]),
        ("ask_band", "clean_85_90", sub[(sub["ask"] >= 0.85) & (sub["ask"] < 0.90)]),
        ("ask_band", "clean_90_95", sub[(sub["ask"] >= 0.90) & (sub["ask"] < 0.95)]),
        ("ask_band", "clean_95_97", sub[sub["ask"] >= 0.95]),
        ("book_coverage", "n_books==0", sub[sub["n_books"].fillna(0) == 0]),
        ("book_coverage", "n_books>=1", sub[sub["n_books"].fillna(0) >= 1]),
        ("market_class", "props_all", sub[sub["is_prop"]]),
        ("market_class", "game_lines_all", sub[~sub["is_prop"]]),
        ("market_class", "props_over_yes", sub[sub["is_prop"] & (sub["side_dir"] == "over_yes")]),
        ("market_class", "props_under_no", sub[sub["is_prop"] & (sub["side_dir"] == "under_no")]),
        ("market_class", "gamelines_under", sub[(~sub["is_prop"]) & (sub["side_dir"] == "under_no")]),
        ("market_class", "gamelines_over", sub[(~sub["is_prop"]) & (sub["side_dir"] == "over_yes")]),
        ("time_of_day", "late_night_wc", sub[sub["tod"] == "late_night_wc"]),
        ("time_of_day", "early_afternoon", sub[sub["tod"] == "early_afternoon"]),
        ("time_of_day", "prime_evening", sub[sub["tod"] == "prime_evening"]),
        ("model_edge", "fair_p>=ask", sub[sub["fair_prob"].notna() & (sub["fair_prob"] >= sub["ask"])]),
        ("model_edge", "model_p>=ask", sub[sub["model_prob"].notna() & (sub["model_prob"] >= sub["ask"])]),
    ]
    for mk, grp in sub.groupby("mkt_group"):
        if len(grp) >= 50:
            csegs.append(("market", mk, grp))

    for fam, name, sdf in csegs:
        full_st = cluster_stats(sdf, "ask", "y", "event_id")
        if not full_st: continue
        disc_st = cluster_stats(sdf[~sdf["is_oos"]], "ask", "y", "event_id")
        oos_st = cluster_stats(sdf[sdf["is_oos"]], "ask", "y", "event_id")
        records.append({
            "sport": sp.upper(), "dataset": "pick_log_clean",
            "family": fam, "segment": name,
            "n": full_st["n"], "n_games": full_st["n_games"],
            "ask": full_st["mean_ask"], "hit": full_st["hit"],
            "edge_pp": full_st["edge_pp"], "se_pp": full_st["se_pp"],
            "z": full_st["z"], "p_pos": full_st["p_pos"], "p_two": full_st["p_two"],
            "disc_n": disc_st["n"] if disc_st else 0,
            "disc_edge_pp": disc_st["edge_pp"] if disc_st else np.nan,
            "disc_p_pos": disc_st["p_pos"] if disc_st else np.nan,
            "oos_n": oos_st["n"] if oos_st else 0,
            "oos_games": oos_st["n_games"] if oos_st else 0,
            "oos_hit": oos_st["hit"] if oos_st else np.nan,
            "oos_ask": oos_st["mean_ask"] if oos_st else np.nan,
            "oos_edge_pp": oos_st["edge_pp"] if oos_st else np.nan,
            "oos_p_pos": oos_st["p_pos"] if oos_st else np.nan,
        })

res_df = add_bh(pd.DataFrame(records))
res_df.to_csv("research/creative/thin_markets/results_ncaab_and_clean_picklog.csv", index=False)

print(f"\n=== TOP POSITIVE SEGMENTS (NCAAB pretip + clean pick_log, {len(res_df)} tests) ===")
pos = res_df[res_df["edge_pp"] > 0].sort_values("z", ascending=False).head(30)
cols = ["sport", "dataset", "family", "segment", "n", "n_games", "ask", "hit", "edge_pp", "z", "q_bh_pos", "disc_edge_pp", "oos_n", "oos_edge_pp", "oos_p_pos"]
print(pos[cols].to_string(index=False))

print("\n=== NCAAB CONFERENCE TIERS SUMMARY ===")
ct_df = res_df[(res_df["sport"] == "NCAAB") & (res_df["family"] == "conference")].sort_values("segment")
print(ct_df[cols].to_string(index=False))
