#!/usr/bin/env python3
"""XRES-038 ML secondary panel: Dec-2026 real Kalshi moneylines vs DraftKings
(single-book consensus, flagged n_books=1; multi-book sportsbook consensus for
NBA/NFL/NHL ML is absent from Dec-2026 master.db quotes except 3 days in
snapshots.line_snapshot). Settlement derived from master.db events final scores
(read-only URI mode=ro)."""
import json, sqlite3, time, unicodedata
from pathlib import Path
import duckdb, numpy as np, pandas as pd

ROOT = Path("/workspace/master-betting")
WORK = ROOT / "research/freebuff_runs/xres038_work"
QTL_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
SB = WORK / "sb_quotes_dec2026.parquet"
T0 = time.time()
def log(*a): print(f"[{time.time()-T0:6.1f}s]", *a, flush=True)

def norm(s):
    if s is None: return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return " ".join(s.replace(".", "").replace("'", "").split())

def am_to_prob(p):
    p = pd.to_numeric(p, errors="coerce")
    out = np.where(p > 0, 100.0 / (p + 100.0), (-p) / ((-p) + 100.0))
    return np.where((p == 0) | ~np.isfinite(p), np.nan, out)

def shin_devig(p1, p2):
    p1 = np.asarray(p1, float); p2 = np.asarray(p2, float); s = p1 + p2
    with np.errstate(divide="ignore", invalid="ignore"):
        z = s - 1.0; denom = 2.0 * (1.0 - z)
        pi1 = (np.sqrt(np.maximum(z * z + 4.0 * (1.0 - z) * (p1 * p1) / s, 0.0)) - z) / denom
    return np.clip(pi1, 0.0, 1.0)

# events mapping + scores (read-only)
log("loading events scores (read-only)")
scon = sqlite3.connect("file:/workspace/master-betting/data/master.db?mode=ro", uri=True)
ev = pd.read_sql_query("SELECT event_id, league, home, away, home_abbr, away_abbr, completed, home_score, away_score FROM events WHERE league IN ('nba','nfl','nhl')", scon)
scon.close()
ev["h_norm"] = ev["home"].map(norm).fillna("")
ev["a_norm"] = ev["away"].map(norm).fillna("")

con = duckdb.connect()
con.execute("PRAGMA threads=4")
log("loading QTL ML quotes")
q = f"""
SELECT t.snapshot_id, CAST(t.snapshot_ts_utc AS TIMESTAMPTZ) AS ts, t.sport, t.series,
       t.event_ticker, t.game_key AS gid, t.ticker, t.yes_sub_title,
       t.game_id, CAST(t.game_start_utc AS TIMESTAMPTZ) AS game_start_utc,
       (CAST(t.game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York')::DATE AS slate_date,
       t.minutes_to_tip, t.pregame, t.side, t.bid, t.ask
FROM read_parquet('{QTL_GLOB}', union_by_name=true) t
WHERE t.sport IN ('NBA','NFL','NHL') AND t.market_type='moneyline'
  AND t.pregame AND t.side IN ('yes','no') AND t.minutes_to_tip > 0
  AND t.bid > 0 AND t.ask > 0 AND t.ask < 1
  AND (t.ask - t.bid) >= 0 AND (t.ask - t.bid) <= 0.05
  AND t.game_start_utc IS NOT NULL
"""
ml = con.execute(q).fetchdf()
ml["slate_date"] = ml["slate_date"].astype(str)
ml["yn"] = ml["yes_sub_title"].map(norm).fillna("")
ml = ml.merge(ev, left_on="game_id", right_on="event_id", how="left")
ml["h_norm"] = ml["h_norm"].fillna(""); ml["a_norm"] = ml["a_norm"].fillna("")
ml["team_side"] = [("home" if (r["yn"] and (r["h_norm"].startswith(r["yn"]) or r["yn"] in r["h_norm"])) else
                    "away" if (r["yn"] and (r["a_norm"].startswith(r["yn"]) or r["yn"] in r["a_norm"])) else None)
                   for _, r in ml.iterrows()]
ml = ml[ml["team_side"].notna() & ml["completed"].fillna(0).eq(1) & ml["home_score"].notna() & ml["away_score"].notna()].copy()
ml = ml[ml["home_score"] != ml["away_score"]].copy()
ml["home_win"] = (ml["home_score"] > ml["away_score"]).astype(int)
# Kalshi ticker is team yes=team wins; side yes -> team wins, no -> team loses
ml["team_won"] = np.where(ml["team_side"] == "home", ml["home_win"], 1 - ml["home_win"])
ml["hit"] = ((ml["side"] == "yes") & (ml["team_won"] == 1) | (ml["side"] == "no") & (ml["team_won"] == 0)).astype(int)
ml["spread"] = ml["ask"] - ml["bid"]
ml["mid"] = 0.5 * (ml["ask"] + ml["bid"])
ml = ml.sort_values(["ticker", "side", "ts"]).reset_index(drop=True)
g = ml.groupby(["ticker", "side"], sort=False)
revmin = g["ask"].transform(lambda s: s.iloc[::-1].cummin().iloc[::-1])
ml["future_min_ask"] = revmin.groupby([ml["ticker"], ml["side"]]).shift(-1)
ml["next_ask"] = g["ask"].shift(-1)
ml["next_dt_s"] = g["ts"].shift(-1).sub(ml["ts"]).dt.total_seconds()
ml["next_drift_c"] = 100.0 * (ml["next_ask"] - ml["ask"])
ml["min_future_drift_c"] = 100.0 * (ml["future_min_ask"] - ml["ask"])
log("settled QTL ML rows:", len(ml), "tickers:", ml["ticker"].nunique(), "dates:", ml["slate_date"].nunique())

parts = []
for label in [180, 90, 60, 30]:
    x = ml[(ml["minutes_to_tip"] > label - 15) & (ml["minutes_to_tip"] <= label + 15)].copy()
    if len(x):
        x["dist"] = (x["minutes_to_tip"] - label).abs()
        x = x.sort_values(["ticker", "side", "dist", "ts"]).drop_duplicates(["ticker", "side"], keep="first")
        x["horizon"] = label
        parts.append(x)
ent = pd.concat(parts, ignore_index=True)
ent["L_bid"] = ent["bid"]
ent["L_1c"] = np.minimum(ent["bid"] + 0.01, ent["ask"] - 0.01)
ent["fill_bid"] = (ent["future_min_ask"].to_numpy(float) <= ent["L_bid"].to_numpy(float) + 1e-9).astype(int)
ent["fill_1c"] = (ent["future_min_ask"].to_numpy(float) <= ent["L_1c"].to_numpy(float) + 1e-9).astype(int)
log("ML entries:", len(ent), ent.groupby(["sport", "horizon"]).size().to_dict())

# DraftKings ML single-book consensus
log("loading DraftKings ML quotes")
sb = con.execute(f"""
SELECT event_id, league, book, selection, price, CAST(fetched_at AS TIMESTAMPTZ) AS ts
FROM read_parquet('{SB}')
WHERE market='ML' AND selection IN ('home','away') AND price IS NOT NULL
""").fetchdf()
sb["imp"] = am_to_prob(sb["price"])
sb = sb[np.isfinite(sb["imp"])].copy()
pair = sb.pivot_table(index=["event_id", "book", "ts"], columns="selection", values="imp", aggfunc="mean").reset_index()
pair = pair.dropna(subset=["home", "away"]).copy()
pair["fair_home"] = shin_devig(pair["home"], pair["away"])
pair.to_parquet(WORK / "sb_ml_pairs.parquet", index=False)
log("DK ML pairs:", len(pair))

# match entries to latest DK pair within 12h
ent["event_id_str"] = ent["game_id"].astype(str)
con.register("ment", ent)
con.execute("CREATE TABLE mlp AS SELECT * FROM read_parquet('%s')" % (WORK / "sb_ml_pairs.parquet"))
con.execute("""
CREATE TABLE matched AS
SELECT e.ticker, e.side, e.horizon, e.snapshot_id, e.sport, e.gid,
       e.event_id_str AS event_id, e.team_side, e.slate_date, e.minutes_to_tip,
       e.bid, e.ask, e.spread, e.mid, e.hit, e.future_min_ask,
       e.L_bid, e.L_1c, e.fill_bid, e.fill_1c,
       e.next_dt_s, e.next_drift_c, e.min_future_drift_c,
       p.fair_home, p.ts AS sb_ts, p.book
FROM ment e
ASOF JOIN mlp p
  ON e.event_id_str = p.event_id AND e.ts >= p.ts
WHERE p.ts IS NOT NULL AND e.ts - p.ts <= INTERVAL 12 HOUR
""")
out = con.execute("SELECT * FROM matched").fetchdf()
out["fair_side"] = np.where(
    (out["side"] == "yes") & (out["team_side"] == "home") | (out["side"] == "no") & (out["team_side"] == "away"),
    out["fair_home"], 1.0 - out["fair_home"])
out["cons_shin"] = out["fair_side"]
out["n_books"] = 1
out["cons_power"] = np.nan
out["cons_simple"] = np.nan
out["edge_vs_ask_shin"] = out["cons_shin"] - out["ask"]
out["edge_vs_bid_shin"] = out["cons_shin"] - out["bid"]
out["edge_vs_L1c_shin"] = out["cons_shin"] - out["L_1c"]
out["edge_vs_mid_shin"] = out["cons_shin"] - out["mid"]
out["multi_book"] = 0
out["market_type"] = "moneyline"
out["player_norm"] = ""
out["line"] = np.nan
out["model_p"] = np.nan
out.to_parquet(WORK / "f3_ml_entries.parquet", index=False)
log("saved f3_ml_entries.parquet rows:", len(out))
by = {}
for (sp, h), sub in out.groupby(["sport", "horizon"]):
    by[f"{sp}|{h}"] = {"n": int(len(sub)), "dates": int(sub["slate_date"].nunique()), "gids": int(sub["gid"].nunique()),
                        "state": f"{sub['slate_date'].min()}..{sub['slate_date'].max()}",
                        "mean_edge_ask": float(sub["edge_vs_ask_shin"].mean()),
                        "mean_edge_bid": float(sub["edge_vs_bid_shin"].mean()),
                        "fill_bid": float(sub["fill_bid"].mean()), "fill_1c": float(sub["fill_1c"].mean())}
with open(WORK / "f3_ml_summary.json", "w") as fh:
    json.dump({"total_entries": int(len(ent)), "matched_entries": int(len(out)), "by_sport_horizon": by}, fh, indent=2)
log(json.dumps(by, indent=2)[:2500])
