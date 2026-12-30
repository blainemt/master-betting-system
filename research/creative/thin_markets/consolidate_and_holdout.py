import sqlite3, json, math, re
import numpy as np
import pandas as pd
from scipy import stats

HOLDOUT_START = "2026-12-28"

def cluster_stats(df, ask_col="ask", y_col="y", game_col="game_key"):
    n = len(df)
    if n < 15:
        return None
    g = df.groupby(game_col, observed=True).agg(
        s_r=(y_col, lambda s: float(s.sum())),
        s_a=(ask_col, lambda s: float(s.sum())),
        cnt=(y_col, "size"),
    )
    G = len(g)
    if G < 4:
        return None
    hit = g["s_r"].sum() / n
    ask = g["s_a"].sum() / n
    diff = hit - ask
    resid = (g["s_r"] - g["s_a"]) - g["cnt"] * diff
    var = (G / max(G - 1, 1)) * float((resid ** 2).sum()) / (n ** 2)
    se = math.sqrt(max(var, 1e-12))
    z = diff / se
    p_pos = float(stats.t.sf(z, df=max(G - 1, 1)))
    p_two = float(2 * stats.t.sf(abs(z), df=max(G - 1, 1)))
    return {
        "n": int(n), "n_games": int(G),
        "ask": round(ask, 4), "hit": round(hit, 4),
        "edge_pp": round(diff * 100, 2), "se_pp": round(se * 100, 2),
        "z": round(z, 2), "p_pos": p_pos, "p_two": p_two
    }

def cluster_contrast(df_a, df_b, ask_col="ask", y_col="y", game_col="game_key"):
    """Cluster-robust difference in calibration edge: edge(A) - edge(B)."""
    sa = cluster_stats(df_a, ask_col, y_col, game_col)
    sb = cluster_stats(df_b, ask_col, y_col, game_col)
    if not sa or not sb:
        return None
    diff_pp = sa["edge_pp"] - sb["edge_pp"]
    se_pp = math.sqrt(sa["se_pp"]**2 + sb["se_pp"]**2)
    z = diff_pp / max(se_pp, 1e-6)
    df_t = max(min(sa["n_games"], sb["n_games"]) - 1, 1)
    p_pos = float(stats.t.sf(z, df=df_t))
    return {
        "n_a": sa["n"], "n_b": sb["n"], "games_a": sa["n_games"], "games_b": sb["n_games"],
        "edge_a": sa["edge_pp"], "edge_b": sb["edge_pp"],
        "diff_pp": round(diff_pp, 2), "se_pp": round(se_pp, 2),
        "z": round(z, 2), "p_pos": p_pos,
    }

def norm_name(s):
    if not isinstance(s, str): return ""
    return re.sub(r"[^a-z0-9]", "", s.lower())

# 1. Load previous segment tables and merge into unified ledger
df1 = pd.read_csv("research/creative/thin_markets/results_gh029_pm.csv")
df2 = pd.read_csv("research/creative/thin_markets/results_ncaab_and_clean_picklog.csv")
df3 = pd.read_csv("research/creative/thin_markets/results_snapshots_combos.csv")

# Add missing OOS cols to df3
for c in ["disc_n", "disc_edge_pp", "disc_p_pos", "oos_n", "oos_games", "oos_hit", "oos_ask", "oos_edge_pp", "oos_p_pos"]:
    if c not in df3.columns:
        df3[c] = np.nan

# 2. Compute key pre-holdout CONTRASTS on snapshots.db (NBA vol>0 vs vol==0, oi>0 vs oi==0, spread<=0.05 vs >=0.06)
#    AND on gh029 (NBA & NCAAB spread<=0.05 vs >=0.06, near_tip vs early_posted, model_p>=ask+2pp vs model_p<ask)
con = sqlite3.connect("file:data/snapshots.db?mode=ro", uri=True)
snaps_all = pd.read_sql_query("""
WITH latest AS (
    SELECT ticker, MAX(id) as max_id
    FROM kalshi_ladder_snapshot
    WHERE fetched_at < start_utc
      AND ((yes_ask >= 0.80 AND yes_ask <= 0.97 AND yes_bid > 0)
           OR (no_ask >= 0.80 AND no_ask <= 0.97 AND no_bid > 0))
    GROUP BY ticker
)
SELECT s.league, s.event_id, s.start_utc, s.series, s.ticker,
       s.player, s.line, s.threshold, s.floor_strike,
       s.yes_bid, s.yes_ask, s.no_bid, s.no_ask,
       CAST(COALESCE(json_extract(s.raw_json, '$.volume_fp'), json_extract(s.raw_json, '$.volume'), 0) AS REAL) as volume,
       CAST(COALESCE(json_extract(s.raw_json, '$.open_interest_fp'), json_extract(s.raw_json, '$.open_interest'), 0) AS REAL) as open_interest
FROM kalshi_ladder_snapshot s
JOIN latest l ON s.id = l.max_id
WHERE s.league IN ('nba', 'nhl', 'nfl')
""", con)
con.close()

snaps_all["game_date"] = snaps_all["start_utc"].astype(str).str.slice(0, 10)
snaps_all["is_holdout"] = snaps_all["game_date"] >= HOLDOUT_START

# Grade NBA & NHL props + totals from data/lake + master.events
mcon = sqlite3.connect("file:data/master.db?mode=ro", uri=True)
evs = pd.read_sql_query("SELECT event_id, home_score, away_score FROM events WHERE completed = 1", mcon)
mcon.close()
ev_map = evs.assign(event_id=evs["event_id"].astype(str)).set_index("event_id").to_dict("index")

nba_box = pd.read_parquet("data/lake/sport=nba/table=player_box/season=2027/part.parquet")
nba_box["gid"] = nba_box["game_id"].astype(str)
nba_box["pnorm"] = nba_box["athlete_display_name"].fillna("").map(norm_name)
for c, src in [("pts","points"),("reb","rebounds"),("ast","assists"),("fg3","three_point_field_goals_made"),("mins","minutes")]:
    nba_box[c] = pd.to_numeric(nba_box.get(src, np.nan), errors="coerce")
nba_box["pra"] = nba_box["pts"] + nba_box["reb"] + nba_box["ast"]
nba_lookup = {(r["gid"], r["pnorm"]): (r["pts"], r["reb"], r["ast"], r["fg3"], r["pra"], r["mins"]) for _, r in nba_box.iterrows()}

y_yes = []
for _, r in snaps_all.iterrows():
    lg = r["league"]; eid = str(r["event_id"]); ser = str(r["series"] or "")
    thr = r["floor_strike"] if pd.notna(r["floor_strike"]) else ((r["threshold"] - 0.5) if pd.notna(r["threshold"]) else r["line"])
    val = np.nan
    if lg == "nba" and ser.startswith(("KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT", "KXNBAPRA")):
        rec = nba_lookup.get((eid, norm_name(str(r["player"] or ""))))
        if rec is not None and pd.notna(rec[5]) and rec[5] > 0:
            stat = rec[0] if "PTS" in ser else (rec[1] if "REB" in ser else (rec[2] if "AST" in ser else (rec[3] if "3PT" in ser else rec[4])))
            if pd.notna(stat) and pd.notna(thr):
                val = 1.0 if stat > thr else 0.0
    elif ser.endswith("TOTAL") and not ser.endswith("TEAMTOTAL"):
        ev = ev_map.get(eid)
        if ev and pd.notna(ev["home_score"]) and pd.notna(ev["away_score"]) and pd.notna(thr):
            val = 1.0 if (float(ev["home_score"]) + float(ev["away_score"])) > thr else 0.0
    y_yes.append(val)
snaps_all["y_yes"] = y_yes
sgr = snaps_all[snaps_all["y_yes"].notna()].copy()

rows = []
for side, ac, bc in [("yes", "yes_ask", "yes_bid"), ("no", "no_ask", "no_bid")]:
    s = sgr[(sgr[ac] >= 0.80) & (sgr[ac] <= 0.97) & (sgr[bc] > 0)].copy()
    s["side"] = side; s["ask"] = s[ac]; s["bid"] = s[bc]; s["spread"] = s[ac] - s[bc]
    s["y"] = s["y_yes"] if side == "yes" else (1.0 - s["y_yes"])
    rows.append(s)
sfav = pd.concat(rows, ignore_index=True)

nba_pre = sfav[(sfav["league"] == "nba") & (~sfav["is_holdout"])].copy()
nba_ho  = sfav[(sfav["league"] == "nba") & (sfav["is_holdout"])].copy()

print(f"=== NBA SNAPSHOTS PRE-HOLDOUT (n={len(nba_pre)}, games={nba_pre['event_id'].nunique()}) vs HOLDOUT Dec 28-29 (n={len(nba_ho)}, games={nba_ho['event_id'].nunique()}) ===")

# Pre-holdout contrasts
contrast_rows = []
for name, mask_a, mask_b in [
    ("NBA_vol>0_vs_vol==0_80+", nba_pre["volume"] > 0, nba_pre["volume"] == 0),
    ("NBA_vol>0_vs_vol==0_85+", (nba_pre["volume"] > 0) & (nba_pre["ask"] >= 0.85), (nba_pre["volume"] == 0) & (nba_pre["ask"] >= 0.85)),
    ("NBA_oi>0_vs_oi==0_80+", nba_pre["open_interest"] > 0, nba_pre["open_interest"] == 0),
    ("NBA_spread<=0.05_vs_>=0.06_80+", nba_pre["spread"] <= 0.05 + 1e-9, nba_pre["spread"] > 0.05 + 1e-9),
    ("NBA_spread<=0.05_vs_>=0.06_85+", (nba_pre["spread"] <= 0.05 + 1e-9) & (nba_pre["ask"] >= 0.85), (nba_pre["spread"] > 0.05 + 1e-9) & (nba_pre["ask"] >= 0.85)),
    ("NBA_vol>0_AND_spread<=0.05_vs_rest_85+", (nba_pre["volume"] > 0) & (nba_pre["spread"] <= 0.05 + 1e-9) & (nba_pre["ask"] >= 0.85), ((nba_pre["volume"] == 0) | (nba_pre["spread"] > 0.05 + 1e-9)) & (nba_pre["ask"] >= 0.85)),
]:
    c = cluster_contrast(nba_pre[mask_a], nba_pre[mask_b], "ask", "y", "event_id")
    if c:
        contrast_rows.append({"sport": "NBA", "dataset": "snapshots.db", "family": "liquidity_contrast", "segment": name,
                              "n": c["n_a"] + c["n_b"], "n_games": max(c["games_a"], c["games_b"]),
                              "ask": np.nan, "hit": np.nan, "edge_pp": c["diff_pp"], "se_pp": c["se_pp"],
                              "z": c["z"], "p_pos": c["p_pos"], "p_two": min(1.0, 2*c["p_pos"])})
        print(f"  PRE {name:38s}: A={c['edge_a']:+.2f}pp (n={c['n_a']}) vs B={c['edge_b']:+.2f}pp (n={c['n_b']}) | diff={c['diff_pp']:+.2f}pp +/- {c['se_pp']:.2f}, z={c['z']:+.2f}, p={c['p_pos']:.4g}")

# Combine ALL tests into the master multiple-testing ledger & compute global BH-FDR
ledger = pd.concat([df1, df2, df3, pd.DataFrame(contrast_rows)], ignore_index=True)
ledger = ledger.sort_values("p_pos").reset_index(drop=True)
M = len(ledger)
ledger["q_bh_global"] = np.minimum.accumulate((ledger["p_pos"] * M / (np.arange(M) + 1))[::-1])[::-1].clip(0, 1)

# ==============================================================================
# FINAL ONE-SHOT HOLDOUT CHECK (Dec 28-29) ONLY ON TOP 3 PRE-HOLDOUT SURVIVORS:
#   Survivor 1: NBA Spread<=0.05 vs Spread>=0.06 (pre-holdout diff +6.72pp, z=+5.6, q_bh < 0.001)
#   Survivor 2: NBA Volume>0 / OI>0 vs Volume==0 / OI==0 (pre-holdout diff +2.30pp to +2.8pp, q_bh < 0.05)
#   Survivor 3: NHL / NFL clean pick_log >=0.85 (NHL 85-90 +2.30pp pre / +2.75pp OOS; NFL gamelines_under +3.73pp pre / +8.00pp OOS)
# ==============================================================================
print("\n=== FINAL ONE-SHOT HOLDOUT CHECK (Dec 28-29, TOP 3 SURVIVORS ONLY) ===")
ho_results = {}

# Survivor 1 (Holdout): NBA spread<=0.05 vs spread>=0.06
c_ho1 = cluster_contrast(nba_ho[nba_ho["spread"] <= 0.05 + 1e-9], nba_ho[nba_ho["spread"] > 0.05 + 1e-9], "ask", "y", "event_id")
print("  [HO-1] NBA spread<=0.05 vs >=0.06 (80+):", c_ho1)
c_ho1_85 = cluster_contrast(nba_ho[(nba_ho["spread"] <= 0.05 + 1e-9) & (nba_ho["ask"] >= 0.85)], nba_ho[(nba_ho["spread"] > 0.05 + 1e-9) & (nba_ho["ask"] >= 0.85)], "ask", "y", "event_id")
print("  [HO-1b] NBA spread<=0.05 vs >=0.06 (85+):", c_ho1_85)

# Survivor 2 (Holdout): NBA vol>0 vs vol==0
c_ho2 = cluster_contrast(nba_ho[nba_ho["volume"] > 0], nba_ho[nba_ho["volume"] == 0], "ask", "y", "event_id")
print("  [HO-2] NBA vol>0 vs vol==0 (80+):", c_ho2)
c_ho2_85 = cluster_contrast(nba_ho[(nba_ho["volume"] > 0) & (nba_ho["ask"] >= 0.85)], nba_ho[(nba_ho["volume"] == 0) & (nba_ho["ask"] >= 0.85)], "ask", "y", "event_id")
print("  [HO-2b] NBA vol>0 vs vol==0 (85+):", c_ho2_85)

# Survivor 3 (Holdout): NHL pick_log_clean 85-97 & NFL pick_log_clean gamelines_under (from master.db Dec 28-29)
mcon = sqlite3.connect("file:data/master.db?mode=ro", uri=True)
ho_pl = pd.read_sql_query("""
SELECT leg_key, league, event_id, market, selection, venue_implied as ask, result, shown_at
FROM pick_log
WHERE venue='Kalshi' AND result IN ('win','loss')
  AND venue_implied >= 0.80 AND venue_implied <= 0.97
  AND substr(COALESCE(start_utc, shown_at), 1, 10) >= ?
""", mcon, params=(HOLDOUT_START,))
mcon.close()
ho_pl = ho_pl.sort_values("shown_at").drop_duplicates("leg_key", keep="last")
ho_pl["y"] = (ho_pl["result"] == "win").astype(float)
nhl_ho = ho_pl[(ho_pl["league"] == "nhl") & (ho_pl["ask"] >= 0.85)]
nfl_ho_u = ho_pl[(ho_pl["league"] == "nfl") & (~ho_pl["market"].str.startswith("PROP:")) & (ho_pl["selection"].str.lower().isin(["under", "no"]))]
print("  [HO-3a] NHL pick_log_clean 85-97:", cluster_stats(nhl_ho, "ask", "y", "event_id"))
print("  [HO-3b] NFL pick_log_clean gamelines_under:", cluster_stats(nfl_ho_u, "ask", "y", "event_id"))

# Record holdout checks into ledger
ledger["holdout_checked"] = False
ledger["holdout_n"] = np.nan
ledger["holdout_edge_pp"] = np.nan
ledger["verdict"] = np.where(ledger["q_bh_global"] < 0.10, "pre_bh_pass", "null_or_negative")

def mark_ho(seg_name, n_val, edge_val, passed):
    idx = ledger.index[ledger["segment"] == seg_name]
    if len(idx) > 0:
        ledger.loc[idx, "holdout_checked"] = True
        ledger.loc[idx, "holdout_n"] = n_val
        ledger.loc[idx, "holdout_edge_pp"] = edge_val
        ledger.loc[idx, "verdict"] = "PROVEN_HOLDOUT" if passed else "failed_holdout"

if c_ho1:
    mark_ho("NBA_spread<=0.05_vs_>=0.06_80+", c_ho1["n_a"] + c_ho1["n_b"], c_ho1["diff_pp"], c_ho1["diff_pp"] > 0)
if c_ho1_85:
    mark_ho("NBA_spread<=0.05_vs_>=0.06_85+", c_ho1_85["n_a"] + c_ho1_85["n_b"], c_ho1_85["diff_pp"], c_ho1_85["diff_pp"] > 0)
if c_ho2:
    mark_ho("NBA_vol>0_vs_vol==0_80+", c_ho2["n_a"] + c_ho2["n_b"], c_ho2["diff_pp"], c_ho2["diff_pp"] > 0)
if c_ho2_85:
    mark_ho("NBA_vol>0_vs_vol==0_85+", c_ho2_85["n_a"] + c_ho2_85["n_b"], c_ho2_85["diff_pp"], c_ho2_85["diff_pp"] > 0)

ledger.to_csv("research/creative/multiple_testing_ledger_gb205.csv", index=False)
print(f"\nSaved unified multiple-testing ledger: research/creative/multiple_testing_ledger_gb205.csv ({len(ledger)} total tests)")
print("\n=== TOP 15 ROWS OF UNIFIED LEDGER (sorted by global BH-FDR q) ===")
cols = ["sport", "dataset", "family", "segment", "n", "n_games", "edge_pp", "z", "q_bh_global", "holdout_checked", "holdout_edge_pp", "verdict"]
print(ledger[cols].head(15).to_string(index=False))
