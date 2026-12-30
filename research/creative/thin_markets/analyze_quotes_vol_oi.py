import sqlite3, json, math
import numpy as np
import pandas as pd
from scipy import stats

HOLDOUT_START = "2026-12-28"

def cluster_stats(df, ask_col="ask", y_col="y", game_col="game_key"):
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
    if m == 0:
        return df
    df["q_bh_pos"] = np.minimum.accumulate((df["p_pos"] * m / (np.arange(m) + 1))[::-1])[::-1].clip(0, 1)
    return df

records = []

# ==============================================================================
# PART A: gh029_work/kalshi_settled_with_quotes.parquet (NBA, NHL, NCAAB)
# Real bid/ask, spread, minutes_to_tip (early-posted vs near-tip), model_p!
# ==============================================================================
gh = pd.read_parquet("research/freebuff_runs/gh029_work/kalshi_settled_with_quotes.parquet")
gh = gh[gh["date_et"].astype(str) < HOLDOUT_START].copy()

# Construct BOTH YES and NO candidate sides where ask in [0.80, 0.97] and bid > 0
yes_df = gh[(gh["yes_ask"] >= 0.80) & (gh["yes_ask"] <= 0.97) & (gh["yes_bid"] > 0)].copy()
yes_df["side"] = "yes"
yes_df["ask"] = yes_df["yes_ask"]
yes_df["bid"] = yes_df["yes_bid"]
yes_df["side_spread"] = yes_df["yes_ask"] - yes_df["yes_bid"]
yes_df["side_y"] = yes_df["y"].astype(float)
yes_df["side_model_p"] = yes_df["model_p"]

no_df = gh[(gh["no_ask"] >= 0.80) & (gh["no_ask"] <= 0.97) & (gh["no_bid"] > 0)].copy()
no_df["side"] = "no"
no_df["ask"] = no_df["no_ask"]
no_df["bid"] = no_df["no_bid"]
no_df["side_spread"] = no_df["no_ask"] - no_df["no_bid"]
no_df["side_y"] = 1.0 - no_df["y"].astype(float)
no_df["side_model_p"] = 1.0 - no_df["model_p"]

both = pd.concat([yes_df, no_df], ignore_index=True)
both["contract_id"] = both["ticker"] + "|" + both["side"]
both["tip_hour_utc"] = pd.to_datetime(both["game_start_utc_ts"], unit="s", utc=True).dt.hour
both["tod"] = np.where(both["tip_hour_utc"].isin([2, 3, 4, 5]), "late_night_wc",
              np.where(both["tip_hour_utc"].between(15, 22), "early_afternoon", "prime_evening"))

# Last pre-tip snapshot per contract (for cross-sectional segments)
last_pre = both.sort_values("snapshot_ts").drop_duplicates("contract_id", keep="last").copy()
# Early-posted snapshot (>6h before tip) vs near-tip (<2h before tip)
early_6h = both[both["minutes_to_tip"] >= 360].sort_values("snapshot_ts").drop_duplicates("contract_id", keep="first").copy()
early_12h = both[both["minutes_to_tip"] >= 720].sort_values("snapshot_ts").drop_duplicates("contract_id", keep="first").copy()
near_2h = both[(both["minutes_to_tip"] >= 5) & (both["minutes_to_tip"] <= 120)].sort_values("snapshot_ts").drop_duplicates("contract_id", keep="last").copy()

print("=== GH029 DEDUPED LAST-PRETIP (>=0.80, valid bid>0, ask<=0.97) ===")
for sp, g in last_pre.groupby("sport"):
    st = cluster_stats(g, "ask", "side_y", "game_key")
    print(f"  {sp:6s}: n={len(g):6,d}, games={g['game_key'].nunique():4d}, dates={g['date_et'].min()}..{g['date_et'].max()}, st={st}")

for sp in ["NBA", "NHL", "NCAAB"]:
    sub = last_pre[last_pre["sport"] == sp].copy()
    dates = sorted(sub["date_et"].astype(str).unique())
    if len(dates) < 6: continue
    split_idx = int(len(dates) * 0.65)
    oos_dates = set(dates[split_idx:])
    sub["is_oos"] = sub["date_et"].astype(str).isin(oos_dates)

    e6 = early_6h[early_6h["sport"] == sp].copy()
    e6["is_oos"] = e6["date_et"].astype(str).isin(oos_dates)
    e12 = early_12h[early_12h["sport"] == sp].copy()
    e12["is_oos"] = e12["date_et"].astype(str).isin(oos_dates)
    n2 = near_2h[near_2h["sport"] == sp].copy()
    n2["is_oos"] = n2["date_et"].astype(str).isin(oos_dates)

    segs = [
        ("baseline", "all_80_97", sub),
        ("baseline", "all_85_97", sub[sub["ask"] >= 0.85]),
        ("ask_band", "ask_80_85", sub[(sub["ask"] >= 0.80) & (sub["ask"] < 0.85)]),
        ("ask_band", "ask_85_90", sub[(sub["ask"] >= 0.85) & (sub["ask"] < 0.90)]),
        ("ask_band", "ask_90_95", sub[(sub["ask"] >= 0.90) & (sub["ask"] < 0.95)]),
        ("ask_band", "ask_95_97", sub[(sub["ask"] >= 0.95) & (sub["ask"] <= 0.97)]),
        ("side", "side_yes_80+", sub[sub["side"] == "yes"]),
        ("side", "side_no_80+", sub[sub["side"] == "no"]),
        ("side", "side_yes_85+", sub[(sub["side"] == "yes") & (sub["ask"] >= 0.85)]),
        ("side", "side_no_85+", sub[(sub["side"] == "no") & (sub["ask"] >= 0.85)]),
        ("spread_width", "spread_tight_<=0.02", sub[sub["side_spread"] <= 0.02 + 1e-9]),
        ("spread_width", "spread_med_0.03_0.05", sub[(sub["side_spread"] > 0.02 + 1e-9) & (sub["side_spread"] <= 0.05 + 1e-9)]),
        ("spread_width", "spread_wide_>=0.06", sub[sub["side_spread"] > 0.05 + 1e-9]),
        ("spread_width", "spread_tight_85+", sub[(sub["side_spread"] <= 0.02 + 1e-9) & (sub["ask"] >= 0.85)]),
        ("spread_width", "spread_wide_85+", sub[(sub["side_spread"] > 0.05 + 1e-9) & (sub["ask"] >= 0.85)]),
        ("timing", "early_posted_>=6h", e6),
        ("timing", "early_posted_>=12h", e12),
        ("timing", "near_tip_<=2h", n2),
        ("timing", "early_>=6h_85+", e6[e6["ask"] >= 0.85]),
        ("timing", "stale_quote_age>=60m", sub[sub["quote_age_min"] >= 60]),
        ("time_of_day", "late_night_wc", sub[sub["tod"] == "late_night_wc"]),
        ("time_of_day", "early_afternoon", sub[sub["tod"] == "early_afternoon"]),
        ("time_of_day", "prime_evening", sub[sub["tod"] == "prime_evening"]),
        ("model_edge", "model_p>=ask", sub[sub["side_model_p"].notna() & (sub["side_model_p"] >= sub["ask"])]),
        ("model_edge", "model_p>=ask+2pp", sub[sub["side_model_p"].notna() & (sub["side_model_p"] >= sub["ask"] + 0.02)]),
        ("model_edge", "model_p>=ask_85+", sub[sub["side_model_p"].notna() & (sub["side_model_p"] >= sub["ask"]) & (sub["ask"] >= 0.85)]),
    ]
    for ser, grp in sub.groupby("series"):
        if len(grp) >= 50:
            segs.append(("series", f"{ser}_80+", grp))
            segs.append(("series", f"{ser}_no_85+", grp[(grp["side"] == "no") & (grp["ask"] >= 0.85)]))
            segs.append(("series", f"{ser}_yes_85+", grp[(grp["side"] == "yes") & (grp["ask"] >= 0.85)]))

    for fam, name, sdf in segs:
        full_st = cluster_stats(sdf, "ask", "side_y", "game_key")
        if not full_st: continue
        disc_st = cluster_stats(sdf[~sdf["is_oos"]], "ask", "side_y", "game_key")
        oos_st = cluster_stats(sdf[sdf["is_oos"]], "ask", "side_y", "game_key")
        records.append({
            "sport": sp, "dataset": "gh029_kalshi",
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
# PART B: data/pm.db (Kalshi settled outcome markets Apr-Nov 2026: volume & OI!)
# ==============================================================================
con = sqlite3.connect("file:data/pm.db?mode=ro", uri=True)
pm = pd.read_sql_query("""
SELECT m.market_id, m.event_id, m.sport, m.kind, m.game_start, m.result,
       p.ts, p.yes_bid, p.yes_ask, p.volume, p.open_interest
FROM pm_markets m
JOIN pm_prices p ON m.venue = p.venue AND m.market_id = p.market_id
WHERE m.venue = 'kalshi' AND m.result IN ('yes', 'no', 'YES', 'NO')
  AND p.yes_bid IS NOT NULL AND p.yes_ask IS NOT NULL
""", con)
con.close()

# Normalize prices if in cents (0-100) vs dollars (0-1)
if pm["yes_ask"].max() > 1.5:
    pm["yes_ask"] = pm["yes_ask"] / 100.0
    pm["yes_bid"] = pm["yes_bid"] / 100.0
pm["no_ask"] = 1.0 - pm["yes_bid"]
pm["no_bid"] = 1.0 - pm["yes_ask"]
pm["y"] = pm["result"].str.lower().map({"yes": 1.0, "no": 0.0})
# Take last snapshot per market_id
pm_last = pm.sort_values("ts").drop_duplicates("market_id", keep="last").copy()
pm_last["spread"] = pm_last["yes_ask"] - pm_last["yes_bid"]

# Pick whichever side is in [0.80, 0.97]
py = pm_last[(pm_last["yes_ask"] >= 0.80) & (pm_last["yes_ask"] <= 0.97) & (pm_last["yes_bid"] > 0)].copy()
py["side"] = "yes"; py["ask"] = py["yes_ask"]; py["side_y"] = py["y"]
pn = pm_last[(pm_last["no_ask"] >= 0.80) & (pm_last["no_ask"] <= 0.97) & (pm_last["no_bid"] > 0)].copy()
pn["side"] = "no"; pn["ask"] = pn["no_ask"]; pn["side_y"] = 1.0 - pn["y"]
pm_fav = pd.concat([py, pn], ignore_index=True)

print("\n=== PM.DB KALSHI OUTCOMES (>=0.80, valid bid/ask) ===")
for sp, g in pm_fav.groupby("sport"):
    st = cluster_stats(g, "ask", "side_y", "event_id")
    print(f"  {sp:6s}: n={len(g):4d}, events={g['event_id'].nunique():4d}, vol_med={g['volume'].median():.0f}, oi_med={g['open_interest'].median():.0f}, st={st}")
    if len(g) >= 40:
        g = g.sort_values("ts").reset_index(drop=True)
        cut = int(len(g) * 0.65)
        g["is_oos"] = g.index >= cut
        v_q33, v_q66 = g["volume"].quantile([0.33, 0.66])
        oi_q33, oi_q66 = g["open_interest"].quantile([0.33, 0.66])
        for fam, name, sdf in [
            ("volume", "vol_low_tertile", g[g["volume"] <= v_q33]),
            ("volume", "vol_high_tertile", g[g["volume"] >= v_q66]),
            ("open_interest", "oi_low_tertile", g[g["open_interest"] <= oi_q33]),
            ("open_interest", "oi_high_tertile", g[g["open_interest"] >= oi_q66]),
            ("spread_width", "spread_tight_<=0.02", g[g["spread"] <= 0.02 + 1e-9]),
            ("spread_width", "spread_wide_>=0.04", g[g["spread"] >= 0.04 - 1e-9]),
        ]:
            full_st = cluster_stats(sdf, "ask", "side_y", "event_id")
            if not full_st: continue
            disc_st = cluster_stats(sdf[~sdf["is_oos"]], "ask", "side_y", "event_id")
            oos_st = cluster_stats(sdf[sdf["is_oos"]], "ask", "side_y", "event_id")
            records.append({
                "sport": sp.upper(), "dataset": "pm.db_kalshi",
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
res_df.to_csv("research/creative/thin_markets/results_gh029_pm.csv", index=False)

print(f"\n=== TOP POSITIVE SEGMENTS (gh029 + pm.db, {len(res_df)} tests) ===")
pos = res_df[res_df["edge_pp"] > 0].sort_values("z", ascending=False).head(30)
cols = ["sport", "dataset", "family", "segment", "n", "n_games", "ask", "hit", "edge_pp", "z", "q_bh_pos", "disc_edge_pp", "oos_n", "oos_edge_pp", "oos_p_pos"]
print(pos[cols].to_string(index=False))

print("\n=== MOST NEGATIVE SEGMENTS (gh029 + pm.db) ===")
neg = res_df.sort_values("z", ascending=True).head(15)
print(neg[cols].to_string(index=False))
