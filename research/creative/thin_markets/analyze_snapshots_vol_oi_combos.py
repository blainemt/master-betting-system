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

records = []

# ==============================================================================
# PART A: data/snapshots.db — Deduplicate to last pre-tip row per ticker IN SQLITE!
# ==============================================================================
con = sqlite3.connect("file:data/snapshots.db?mode=ro", uri=True)
snaps = pd.read_sql_query("""
WITH latest AS (
    SELECT ticker, MAX(id) as max_id
    FROM kalshi_ladder_snapshot
    WHERE substr(start_utc, 1, 10) < ?
      AND fetched_at < start_utc
      AND ((yes_ask >= 0.80 AND yes_ask <= 0.97 AND yes_bid > 0)
           OR (no_ask >= 0.80 AND no_ask <= 0.97 AND no_bid > 0))
    GROUP BY ticker
)
SELECT s.league, s.event_id, s.start_utc, s.series, s.ticker, s.market,
       s.player, s.line, s.threshold, s.floor_strike,
       s.yes_bid, s.yes_ask, s.no_bid, s.no_ask, s.yes_bid_size, s.yes_ask_size,
       CAST(COALESCE(json_extract(s.raw_json, '$.volume_fp'), json_extract(s.raw_json, '$.volume'), 0) AS REAL) as volume,
       CAST(COALESCE(json_extract(s.raw_json, '$.open_interest_fp'), json_extract(s.raw_json, '$.open_interest'), 0) AS REAL) as open_interest,
       COALESCE(json_extract(s.raw_json, '$.open_time'), json_extract(s.raw_json, '$.created_time')) as open_time,
       s.fetched_at
FROM kalshi_ladder_snapshot s
JOIN latest l ON s.id = l.max_id
""", con, params=(HOLDOUT_START,))
con.close()

print(f"Loaded {len(snaps):,} deduped pre-tip kalshi_ladder_snapshot tickers:", snaps["league"].value_counts().to_dict())
start_ts = pd.to_datetime(snaps["start_utc"], utc=True, errors="coerce")
open_ts = pd.to_datetime(snaps["open_time"], utc=True, errors="coerce")
snaps["posted_hours_before_tip"] = (start_ts - open_ts).dt.total_seconds() / 3600.0

# Grade via master.events + data/lake player_box (NBA, NHL, NFL)
mcon = sqlite3.connect("file:data/master.db?mode=ro", uri=True)
evs = pd.read_sql_query("SELECT event_id, league, home_abbr, away_abbr, home_score, away_score FROM events WHERE completed = 1", mcon)
mcon.close()
evs["event_id"] = evs["event_id"].astype(str)
ev_map = evs.set_index("event_id").to_dict("index")

nba_box = pd.read_parquet("data/lake/sport=nba/table=player_box/season=2027/part.parquet")
nba_box["gid"] = nba_box["game_id"].astype(str)
nba_box["pnorm"] = nba_box["athlete_display_name"].fillna("").map(norm_name)
nba_box["pts"] = pd.to_numeric(nba_box.get("points", np.nan), errors="coerce")
nba_box["reb"] = pd.to_numeric(nba_box.get("rebounds", np.nan), errors="coerce")
nba_box["ast"] = pd.to_numeric(nba_box.get("assists", np.nan), errors="coerce")
nba_box["fg3"] = pd.to_numeric(nba_box.get("three_point_field_goals_made", np.nan), errors="coerce")
nba_box["pra"] = nba_box["pts"] + nba_box["reb"] + nba_box["ast"]
nba_box["mins"] = pd.to_numeric(nba_box.get("minutes", np.nan), errors="coerce")
nba_lookup = {(r["gid"], r["pnorm"]): (r["pts"], r["reb"], r["ast"], r["fg3"], r["pra"], r["mins"]) for _, r in nba_box.iterrows()}

nhl_box = pd.read_parquet("data/lake/sport=nhl/table=player_box/season=2027/part.parquet")
nhl_cols = nhl_box.columns.tolist()
nhl_name_c = next((c for c in ["player_name", "athlete_display_name", "player"] if c in nhl_cols), None)
nhl_g_c = next((c for c in ["goals", "g"] if c in nhl_cols), None)
nhl_p_c = next((c for c in ["points", "pts", "p"] if c in nhl_cols), None)
nhl_lookup = {}
if nhl_name_c and nhl_g_c and nhl_p_c:
    for _, r in nhl_box.iterrows():
        nhl_lookup[(str(r["game_id"]), norm_name(str(r[nhl_name_c])))] = (float(r[nhl_g_c] or 0), float(r[nhl_p_c] or 0))

y_yes = []
for _, r in snaps.iterrows():
    lg = r["league"]
    eid = str(r["event_id"])
    ser = str(r["series"] or "")
    thr = r["floor_strike"]
    if pd.isna(thr):
        thr = (r["threshold"] - 0.5) if pd.notna(r["threshold"]) else r["line"]
    val = np.nan
    if lg == "nba" and ser.startswith(("KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT", "KXNBAPRA")):
        rec = nba_lookup.get((eid, norm_name(str(r["player"] or ""))))
        if rec is not None:
            pts, reb, ast, fg3, pra, mins = rec
            if pd.notna(mins) and mins > 0:
                stat = pts if "PTS" in ser else (reb if "REB" in ser else (ast if "AST" in ser else (fg3 if "3PT" in ser else pra)))
                if pd.notna(stat) and pd.notna(thr):
                    val = 1.0 if stat > thr else 0.0
    elif lg == "nhl" and ser.startswith(("KXNHLGOAL", "KXNHLPTS")):
        rec = nhl_lookup.get((eid, norm_name(str(r["player"] or ""))))
        if rec is not None:
            g_v, p_v = rec
            stat = g_v if "GOAL" in ser else p_v
            if pd.notna(thr):
                val = 1.0 if stat > thr else 0.0
    elif ser.endswith("TOTAL") and not ser.endswith("TEAMTOTAL"):
        ev = ev_map.get(eid)
        if ev and pd.notna(ev["home_score"]) and pd.notna(ev["away_score"]) and pd.notna(thr):
            val = 1.0 if (float(ev["home_score"]) + float(ev["away_score"])) > thr else 0.0
    y_yes.append(val)

snaps["y_yes"] = y_yes
graded = snaps[snaps["y_yes"].notna()].copy()
print(f"Graded {len(graded):,} unique kalshi_ladder_snapshot tickers:", graded["league"].value_counts().to_dict())

rows_list = []
for side, ac, bc in [("yes", "yes_ask", "yes_bid"), ("no", "no_ask", "no_bid")]:
    s = graded[(graded[ac] >= 0.80) & (graded[ac] <= 0.97) & (graded[bc] > 0)].copy()
    s["side"] = side; s["ask"] = s[ac]; s["bid"] = s[bc]
    s["spread"] = s[ac] - s[bc]
    s["y"] = s["y_yes"] if side == "yes" else (1.0 - s["y_yes"])
    s["is_prot"] = s["series"].str.endswith("PROT")
    rows_list.append(s)
sfav = pd.concat(rows_list, ignore_index=True)

for sp in ["nba", "nhl", "nfl"]:
    sub = sfav[sfav["league"] == sp].copy()
    if len(sub) < 20: continue
    print(f"\n=== SNAPSHOTS.DB {sp.upper()} (n={len(sub):,}, games={sub['event_id'].nunique()}) ===")
    print("  vol quantiles:", {round(k,2): round(v,1) for k, v in sub["volume"].quantile([0, 0.25, 0.5, 0.75, 0.9]).items()})
    print("  oi  quantiles:", {round(k,2): round(v,1) for k, v in sub["open_interest"].quantile([0, 0.25, 0.5, 0.75, 0.9]).items()})
    segs = [
        ("baseline", "all_80_97", sub),
        ("baseline", "all_85_97", sub[sub["ask"] >= 0.85]),
        ("volume", "vol==0", sub[sub["volume"] == 0]),
        ("volume", "vol_1_to_50", sub[(sub["volume"] > 0) & (sub["volume"] <= 50)]),
        ("volume", "vol_51_to_500", sub[(sub["volume"] > 50) & (sub["volume"] <= 500)]),
        ("volume", "vol_>500", sub[sub["volume"] > 500]),
        ("open_interest", "oi==0", sub[sub["open_interest"] == 0]),
        ("open_interest", "oi_1_to_25", sub[(sub["open_interest"] > 0) & (sub["open_interest"] <= 25)]),
        ("open_interest", "oi_>25", sub[sub["open_interest"] > 25]),
        ("spread_width", "spread_<=0.02", sub[sub["spread"] <= 0.02 + 1e-9]),
        ("spread_width", "spread_0.03_0.05", sub[(sub["spread"] > 0.02 + 1e-9) & (sub["spread"] <= 0.05 + 1e-9)]),
        ("spread_width", "spread_>=0.06", sub[sub["spread"] > 0.05 + 1e-9]),
        ("prot", "prot_yes", sub[sub["is_prot"]]),
        ("prot", "non_prot", sub[~sub["is_prot"]]),
        ("side", "side_yes_85+", sub[(sub["side"] == "yes") & (sub["ask"] >= 0.85)]),
        ("side", "side_no_85+", sub[(sub["side"] == "no") & (sub["ask"] >= 0.85)]),
        ("early_posted", "posted_>=24h", sub[sub["posted_hours_before_tip"] >= 24]),
        ("early_posted", "posted_<24h", sub[sub["posted_hours_before_tip"] < 24]),
    ]
    for fam, name, sdf in segs:
        st = cluster_stats(sdf, "ask", "y", "event_id")
        if not st: continue
        records.append({
            "sport": sp.upper(), "dataset": "snapshots.db",
            "family": fam, "segment": name,
            "n": st["n"], "n_games": st["n_games"],
            "ask": st["mean_ask"], "hit": st["hit"],
            "edge_pp": st["edge_pp"], "se_pp": st["se_pp"],
            "z": st["z"], "p_pos": st["p_pos"], "p_two": st["p_two"],
        })

# ==============================================================================
# PART B: data/real_kalshi_combos.jsonl — NCAAF Bowls + Real Executed Legs
# ==============================================================================
placed = {}
missed_by_ticket = {}
settled_tickets = set()
with open("data/real_kalshi_combos.jsonl") as f:
    for line in f:
        if not line.strip(): continue
        d = json.loads(line)
        ev = d.get("event", "")
        tk = d.get("ticker") or d.get("market_ticker") or d.get("ref_id")
        if isinstance(d.get("legs"), list) and tk:
            placed[tk] = {
                "slate_date": d.get("slate_date") or str(d.get("ts_pt") or d.get("placed_at") or "")[:10],
                "legs": d["legs"],
            }
        if ev in ("missed_legs_final_regrade", "leg_grades_update") and tk:
            ml = d.get("missed_legs_final") or d.get("new_missed_legs") or []
            mset = set()
            for item in ml:
                if isinstance(item, dict) and item.get("ticker"):
                    mset.add(item["ticker"])
                elif isinstance(item, str):
                    mset.add(item)
            missed_by_ticket[tk] = mset
            if d.get("graded_complete") or ev == "missed_legs_final_regrade":
                settled_tickets.add(tk)
        if ev == "settlement" and tk and d.get("won") is True:
            settled_tickets.add(tk)
            missed_by_ticket.setdefault(tk, set())

leg_obs = {}
for tk in settled_tickets:
    if tk not in placed: continue
    sd = placed[tk]["slate_date"]
    if sd >= HOLDOUT_START: continue
    mset = missed_by_ticket.get(tk, set())
    for lg in placed[tk]["legs"]:
        if not isinstance(lg, dict): continue
        ltk = lg.get("ticker")
        if not ltk: continue
        ask = lg.get("live_ask") or lg.get("ask") or lg.get("side_ask")
        if ask is None: continue
        try: ask = float(ask)
        except: continue
        if not (0.80 <= ask <= 0.98): continue
        hit = 0.0 if ltk in mset else 1.0
        ser = ltk.split("-")[0]
        sp = "NBA" if "NBA" in ser else ("NHL" if "NHL" in ser else ("NFL" if "NFL" in ser else ("NCAAB" if "NCAAMB" in ser else ("NCAAF" if "NCAAF" in ser else "OTHER"))))
        leg_obs[ltk] = {
            "ticker": ltk, "sport": sp, "series": ser, "game_key": lg.get("game") or ltk[:20],
            "ask": ask, "bid": lg.get("live_bid"), "model_p": lg.get("model_p"),
            "side": str(lg.get("side") or "").lower(), "y": hit, "slate_date": sd,
        }

c_df = pd.DataFrame(list(leg_obs.values()))
print(f"\n=== REAL_KALSHI_COMBOS.JSONL SETTLED UNIQUE LEGS (>=0.80, pre-holdout): n={len(c_df)} ===")
if len(c_df) > 0:
    for sp, g in c_df.groupby("sport"):
        st = cluster_stats(g, "ask", "y", "game_key")
        print(f"  {sp:6s}: n={len(g):4d}, games={g['game_key'].nunique():3d}, st={st}")
        if st:
            records.append({
                "sport": sp, "dataset": "real_combos",
                "family": "real_executed", "segment": f"real_legs_80+_{sp}",
                "n": st["n"], "n_games": st["n_games"],
                "ask": st["mean_ask"], "hit": st["hit"],
                "edge_pp": st["edge_pp"], "se_pp": st["se_pp"],
                "z": st["z"], "p_pos": st["p_pos"], "p_two": st["p_two"],
            })

res_df = pd.DataFrame(records)
res_df.to_csv("research/creative/thin_markets/results_snapshots_combos.csv", index=False)
print("\n=== SNAPSHOTS.DB & REAL COMBOS SUMMARY ===")
cols = ["sport", "dataset", "family", "segment", "n", "n_games", "ask", "hit", "edge_pp", "se_pp", "z", "p_pos"]
print(res_df.sort_values(["dataset", "sport", "z"], ascending=[True, True, False])[cols].to_string(index=False))
