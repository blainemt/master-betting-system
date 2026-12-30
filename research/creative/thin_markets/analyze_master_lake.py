import sqlite3, json, math, glob, re, os
import numpy as np
import pandas as pd
from scipy import stats

HOLDOUT_START = "2026-12-28"
CACHE_PATH = "research/creative/thin_markets/cache_kalshi_picklog_pre.parquet"

def cluster_stats(df, ask_col="ask", y_col="y", game_col="event_id"):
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

def norm_name(s):
    if not isinstance(s, str): return ""
    return re.sub(r"[^a-z0-9]", "", s.lower())

if os.path.exists(CACHE_PATH):
    df = pd.read_parquet(CACHE_PATH)
else:
    con = sqlite3.connect("file:data/master.db?mode=ro", uri=True)
    q = """
    SELECT leg_key, league, event_id, player, market, selection, line,
           venue_implied as ask, n_books, fair_prob, model_prob, cal_p,
           result, start_utc, shown_at,
           substr(COALESCE(start_utc, shown_at), 1, 10) as game_date
    FROM pick_log
    WHERE venue = 'Kalshi'
      AND result IN ('win', 'loss')
      AND venue_implied >= 0.80
      AND venue_implied < 0.995
      AND substr(COALESCE(start_utc, shown_at), 1, 10) < ?
    """
    df = pd.read_sql_query(q, con, params=(HOLDOUT_START,))
    events = pd.read_sql_query("SELECT event_id, league as ev_league, start_utc as ev_start, home_abbr, away_abbr FROM events", con)
    con.close()
    df["event_id"] = df["event_id"].astype(str)
    events["event_id"] = events["event_id"].astype(str)
    df = df.merge(events[["event_id", "home_abbr", "away_abbr"]], on="event_id", how="left")
    df.to_parquet(CACHE_PATH, index=False)

print(f"Loaded {len(df):,} raw Kalshi pick_log rows >=0.80 (pre-holdout)")

# Deduplicate to LAST pre-tip snapshot per leg_key
df = df.sort_values("shown_at").drop_duplicates("leg_key", keep="last").copy()
df["y"] = (df["result"] == "win").astype(float)

ts = pd.to_datetime(df["start_utc"], utc=True, errors="coerce")
df["tip_hour_utc"] = ts.dt.hour
df["tod_bucket"] = np.where(df["tip_hour_utc"].isin([2, 3, 4, 5]), "late_night_wc",
                   np.where(df["tip_hour_utc"].between(15, 22), "early_afternoon", "prime_evening"))

# Compute B2B for NBA and NHL from data/lake schedules AND master.events fallback
b2b_date_team = set() # (sport, date_str, team_abbr)
for sp in ["nba", "nhl"]:
    sfiles = sorted(glob.glob(f"data/lake/sport={sp}/table=schedule/season=2027/part.parquet"))
    if not sfiles: continue
    sc = pd.read_parquet(sfiles[-1])
    hc = "home_abbreviation" if "home_abbreviation" in sc.columns else "home_team_abbr"
    ac = "away_abbreviation" if "away_abbreviation" in sc.columns else "away_team_abbr"
    sc["gd"] = pd.to_datetime(sc["game_date"])
    sc = sc.sort_values("gd")
    team_dates = {}
    for _, r in sc.iterrows():
        gd = r["gd"]
        ds = gd.strftime("%Y-%m-%d")
        for t in (r[hc], r[ac]):
            if not isinstance(t, str): continue
            prev = team_dates.get(t)
            if prev is not None and (gd - prev).days == 1:
                b2b_date_team.add((sp, ds, t.upper()))
            team_dates[t] = gd

def check_b2b(row):
    sp = row["league"]
    ds = str(row["game_date"])
    h = str(row["home_abbr"] or "").upper()
    a = str(row["away_abbr"] or "").upper()
    return (sp, ds, h) in b2b_date_team or (sp, ds, a) in b2b_date_team

df["is_b2b"] = [check_b2b(r) for _, r in df[["league", "game_date", "home_abbr", "away_abbr"]].iterrows()]

# Player role (bench vs star) for NBA & NHL from data/lake player_box (season 2026 + 2027 pre-holdout)
player_role = {}
for sp in ["nba", "nhl"]:
    bfiles = sorted(glob.glob(f"data/lake/sport={sp}/table=player_box/season=202[67]/part.parquet"))
    if not bfiles: continue
    dfs = []
    for bf in bfiles:
        b0 = pd.read_parquet(bf)
        cols = b0.columns.tolist()
        name_c = next((c for c in ["athlete_display_name", "player_name", "player"] if c in cols), None)
        min_c = next((c for c in ["minutes", "time_on_ice", "toi", "toi_sec"] if c in cols), None)
        if not name_c or not min_c: continue
        if "game_date" in cols:
            b0 = b0[b0["game_date"].astype(str) < HOLDOUT_START]
        vals = b0[min_c]
        if vals.dtype == object:
            def pmin(v):
                if not isinstance(v, str): return np.nan
                if ":" in v:
                    parts = v.split(":")
                    try: return float(parts[0]) + float(parts[1]) / 60.0
                    except: return np.nan
                try: return float(v)
                except: return np.nan
            mins = vals.map(pmin)
        else:
            mins = pd.to_numeric(vals, errors="coerce")
            if min_c == "toi_sec":
                mins = mins / 60.0
        dfs.append(pd.DataFrame({"pname": b0[name_c], "mins": mins}))
    if dfs:
        allb = pd.concat(dfs, ignore_index=True)
        allb["pnorm"] = allb["pname"].map(norm_name)
        agg = allb.groupby("pnorm")["mins"].agg(["mean", "count"]).reset_index()
        agg = agg[agg["count"] >= 5]
        for _, r in agg.iterrows():
            if sp == "nba":
                tier = "star_30m+" if r["mean"] >= 30 else ("starter_22_30m" if r["mean"] >= 22 else "bench_<22m")
            else:
                tier = "top_line_18m+" if r["mean"] >= 18 else ("mid_14_18m" if r["mean"] >= 14 else "bottom_<14m")
            player_role[(sp, r["pnorm"])] = tier

df["pnorm"] = df["player"].fillna("").map(norm_name)
df["role_tier"] = [player_role.get((sp, pn), "unknown") for sp, pn in zip(df["league"], df["pnorm"])]

df["mkt_group"] = df["market"].fillna("").map(lambda m: m if m.startswith("PROP:") else m.upper())
df["is_prop"] = df["mkt_group"].str.startswith("PROP:")
df["side_dir"] = df["selection"].fillna("").str.lower().map(lambda s: "under_no" if s in ("under", "no") else ("over_yes" if s in ("over", "yes") else "other"))
df["ask_bucket"] = pd.cut(df["ask"], bins=[0.799, 0.85, 0.90, 0.95, 1.0], labels=["80-85", "85-90", "90-95", "95+"])

print("\n=== DEDUPED PRE-HOLDOUT COUNTS BY LEAGUE (>=0.80) ===")
for sp, g in df.groupby("league"):
    st = cluster_stats(g)
    print(f"  {sp:5s}: n={len(g):6,d}, games={g['event_id'].nunique():4d}, dates={g['game_date'].min()}..{g['game_date'].max()}, stats={st}")

records = []
for sp in ["nba", "nhl", "nfl"]:
    sub = df[df["league"] == sp].copy()
    dates = sorted(sub["game_date"].dropna().unique())
    if len(dates) < 6: continue
    split_idx = int(len(dates) * 0.65)
    disc_dates = set(dates[:split_idx])
    oos_dates = set(dates[split_idx:])
    sub["is_oos"] = sub["game_date"].isin(oos_dates)
    print(f"\n--- {sp.upper()} split: disc={len(disc_dates)} dates (..{dates[split_idx-1]}), oos={len(oos_dates)} dates ({dates[split_idx]}..) ---")

    segs = []
    segs.append(("ask_bucket", "all_80+", sub))
    segs.append(("ask_bucket", "all_85+", sub[sub["ask"] >= 0.85]))
    for b in ["80-85", "85-90", "90-95", "95+"]:
        segs.append(("ask_bucket", f"ask_{b}", sub[sub["ask_bucket"] == b]))
    segs.append(("book_coverage", "n_books==0", sub[sub["n_books"].fillna(0) == 0]))
    segs.append(("book_coverage", "n_books>=1", sub[sub["n_books"].fillna(0) >= 1]))
    segs.append(("book_coverage", "n_books==0_85+", sub[(sub["n_books"].fillna(0) == 0) & (sub["ask"] >= 0.85)]))
    for sd in ["over_yes", "under_no"]:
        segs.append(("side", f"side_{sd}_80+", sub[sub["side_dir"] == sd]))
        segs.append(("side", f"side_{sd}_85+", sub[(sub["side_dir"] == sd) & (sub["ask"] >= 0.85)]))
    segs.append(("market_class", "props_all", sub[sub["is_prop"]]))
    segs.append(("market_class", "game_lines_all", sub[~sub["is_prop"]]))
    segs.append(("market_class", "props_under_no", sub[sub["is_prop"] & (sub["side_dir"] == "under_no")]))
    segs.append(("market_class", "props_over_yes", sub[sub["is_prop"] & (sub["side_dir"] == "over_yes")]))
    for mk, grp in sub.groupby("mkt_group"):
        if len(grp) >= 80:
            segs.append(("market", mk, grp))
    if sp in ("nba", "nhl"):
        psub = sub[sub["is_prop"]]
        for rt, grp in psub.groupby("role_tier"):
            if rt != "unknown" and len(grp) >= 60:
                segs.append(("player_role", f"prop_{rt}", grp))
                segs.append(("player_role", f"prop_{rt}_under_no", grp[grp["side_dir"] == "under_no"]))
                segs.append(("player_role", f"prop_{rt}_over_yes", grp[grp["side_dir"] == "over_yes"]))
        segs.append(("schedule", "b2b_game", sub[sub["is_b2b"]]))
        segs.append(("schedule", "rested_game", sub[~sub["is_b2b"]]))
    for tb in ["late_night_wc", "early_afternoon", "prime_evening"]:
        segs.append(("time_of_day", tb, sub[sub["tod_bucket"] == tb]))
    m_sub = sub[sub["model_prob"].notna() & (sub["model_prob"] >= sub["ask"])]
    if len(m_sub) >= 30:
        segs.append(("model_edge", "model_p>=ask", m_sub))
    f_sub = sub[sub["fair_prob"].notna() & (sub["fair_prob"] >= sub["ask"])]
    if len(f_sub) >= 30:
        segs.append(("model_edge", "fair_p>=ask", f_sub))
    f_sub2 = sub[sub["fair_prob"].notna() & (sub["fair_prob"] >= sub["ask"] + 0.02)]
    if len(f_sub2) >= 30:
        segs.append(("model_edge", "fair_p>=ask+2pp", f_sub2))

    for fam, name, sdf in segs:
        full_st = cluster_stats(sdf)
        if not full_st: continue
        disc_st = cluster_stats(sdf[~sdf["is_oos"]])
        oos_st = cluster_stats(sdf[sdf["is_oos"]])
        records.append({
            "sport": sp.upper(), "dataset": "master.pick_log",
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

res_df = pd.DataFrame(records)
res_df = res_df.sort_values("p_pos").reset_index(drop=True)
m = len(res_df)
res_df["q_bh_pos"] = np.minimum.accumulate((res_df["p_pos"] * m / (np.arange(m) + 1))[::-1])[::-1].clip(0, 1)
res_df.to_csv("research/creative/thin_markets/results_master_picklog.csv", index=False)

print(f"\n=== TOP POSITIVE SEGMENTS (master.pick_log, {m} tests) ===")
pos = res_df[res_df["edge_pp"] > 0].sort_values("z", ascending=False).head(25)
cols = ["sport", "family", "segment", "n", "n_games", "ask", "hit", "edge_pp", "z", "q_bh_pos", "disc_edge_pp", "oos_n", "oos_edge_pp", "oos_p_pos"]
print(pos[cols].to_string(index=False))

print("\n=== MOST NEGATIVE (WORST OVERPRICED) SEGMENTS ===")
neg = res_df.sort_values("z", ascending=True).head(12)
print(neg[cols].to_string(index=False))
