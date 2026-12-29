#!/usr/bin/env python3
"""Build compact panels for goalie_fatigue_alt_totals study (local, lightweight)."""
import importlib.util, json, glob, os, re, time
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
WORK = os.path.join(HERE, "fbq_gfat_alt_totals_work")
os.makedirs(WORK, exist_ok=True)
T0 = time.time()
def log(m): print(f"[{time.time()-T0:6.1f}s] {m}", flush=True)

# import fbq690 builders (read-only reuse)
p690 = os.path.join(HERE, "fbq690_nhl_f3_goalie_workload_back_to_back_save_pct_decay.py")
spec = importlib.util.spec_from_file_location("m690", p690)
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)

log("building causal goalie workload + hist games")
wl = m.build_goalie_workload()
hd_maps, prior = m.load_hd_prior()
hg = m.build_hist_games(wl, hd_maps, prior)
hg = hg[hg["date"].astype(str) <= "2026-12-26"].copy()
hg.to_parquet(os.path.join(WORK, "hist_games.parquet"), index=False)
log(f"hist_games {hg.shape} seasons={hg['season'].value_counts().to_dict()}")

log("building F3 games + quote panel (Dec-2026, <=2026-12-26)")
tb = m.build_f3_team_table()
gm_f3 = m.build_f3_games(tb, wl, hd_maps, prior)
qdf, cov = m.build_f3_quote_panel()
qdf = qdf[qdf["sd"].astype(str) <= "2026-12-26"].copy()
f3, conf, feat_cov = m.build_f3_panel(qdf, gm_f3, wl)
f3["date"] = f3["date"].astype(str)
f3 = f3[f3["date"] <= "2026-12-26"].copy()
f3.to_parquet(os.path.join(WORK, "f3_panel.parquet"), index=False)
log(f"f3_panel {f3.shape} market={f3['market'].value_counts().to_dict()} dates={f3['sd'].nunique()} games={f3['gid'].nunique()}")

# Historical real sportsbook alternate total odds (fbq797 raw, real prices)
log("aggregating historical real alt-total odds")
NAME_TO_ABBREV = {
 'Anaheim Ducks':'ANA','Arizona Coyotes':'ARI','Boston Bruins':'BOS','Buffalo Sabres':'BUF',
 'Calgary Flames':'CGY','Carolina Hurricanes':'CAR','Chicago Blackhawks':'CHI','Colorado Avalanche':'COL',
 'Columbus Blue Jackets':'CBJ','Dallas Stars':'DAL','Detroit Red Wings':'DET','Edmonton Oilers':'EDM',
 'Florida Panthers':'FLA','Los Angeles Kings':'LAK','Minnesota Wild':'MIN','Montréal Canadiens':'MTL',
 'Montreal Canadiens':'MTL','Nashville Predators':'NSH','New Jersey Devils':'NJD','New York Islanders':'NYI',
 'New York Rangers':'NYR','Ottawa Senators':'OTT','Philadelphia Flyers':'PHI','Pittsburgh Penguins':'PIT',
 'San Jose Sharks':'SJS','Seattle Kraken':'SEA','St Louis Blues':'STL','St. Louis Blues':'STL',
 'Tampa Bay Lightning':'TBL','Toronto Maple Leafs':'TOR','Utah Hockey Club':'UTA','Utah Mammoth':'UTA',
 'Vancouver Canucks':'VAN','Vegas Golden Knights':'VGK','Washington Capitals':'WSH','Winnipeg Jets':'WPG',
}
d = pd.read_parquet(os.path.join(HERE, "fbq797_nhl_alts_raw.parquet"))
t = d[d["market"] == "alternate_totals"].copy()
t["home"] = t["home_team"].map(NAME_TO_ABBREV)
t["away"] = t["away_team"].map(NAME_TO_ABBREV)
t["ct"] = pd.to_datetime(t["commence_time"], utc=True)
t["et_date"] = t["ct"].dt.tz_convert("America/New_York").dt.date.astype(str)
t["snap"] = pd.to_datetime(t["snapshot_ts"], utc=True)
t = t[t["snap"] < t["ct"]]
t = t[t["et_date"] <= "2026-12-26"]
t["point"] = pd.to_numeric(t["point"], errors="coerce")
# half-integer lines only (no pushes)
t = t[np.isfinite(t["point"]) & ((t["point"] % 1).abs() > 0.1)].copy()
t = t[t["price"].notna() & (t["price"] != 0)].copy()
t["side"] = t["outcome"].str.lower()
t = t[t["side"].isin(["over", "under"])].copy()
price = t["price"].astype(float)
t["decimal"] = np.where(price > 0, 1.0 + price / 100.0, 1.0 + 100.0 / (-price))
t["imp"] = 1.0 / t["decimal"]
# latest snapshot per event/book/line/side
t = t.sort_values("snap").drop_duplicates(["event_id", "bookmaker", "point", "side"], keep="last")
# pivot to get both sides per book/line
w = t.pivot_table(index=["event_id", "bookmaker", "point", "home", "away", "et_date"],
                  columns="side", values=["imp", "decimal", "snap"], aggfunc="first").reset_index()
w.columns = ["_".join([str(c) for c in col if str(c) != ""]) if isinstance(col, tuple) else str(col) for col in w.columns]
# handle columns produced by pivot
w = w.rename(columns={c: c.replace("imp_", "imp_").replace("decimal_", "dec_") for c in w.columns})
req = ["imp_over", "imp_under", "dec_over", "dec_under"]
for r in req:
    if r not in w.columns:
        w[r] = np.nan
w = w.dropna(subset=req).copy()
w["p_over_nv"] = w["imp_over"] / (w["imp_over"] + w["imp_under"])
# map to gid
mh = hg[["gid", "date", "season", "team_h", "team_a", "total", "close_tot", "close_p_over"]].copy()
mh["date"] = mh["date"].astype(str)
w = w.merge(mh, left_on=["et_date", "home", "away"], right_on=["date", "team_h", "team_a"], how="inner")
log(f"alt odds matched rows={len(w):,} games={w['gid'].nunique():,} seasons={w['season'].value_counts().to_dict()}")
agg = w.groupby(["gid", "point"]).agg(
    best_dec_over=("dec_over", "max"), best_dec_under=("dec_under", "max"),
    fair_p_over=("p_over_nv", "mean"), fair_p_over_median=("p_over_nv", "median"),
    n_books=("bookmaker", "nunique"),
).reset_index().rename(columns={"point": "line"})
agg = agg.merge(mh[["gid", "date", "season", "team_h", "team_a", "total", "close_tot", "close_p_over"]],
                on="gid", how="left")
agg.to_parquet(os.path.join(WORK, "hist_alt_totals.parquet"), index=False)
log(f"hist_alt_totals {agg.shape} games={agg['gid'].nunique()} lines/game={agg.groupby('gid').size().mean():.2f} "
    f"rows_by_season={agg['season'].value_counts().to_dict()}")

# Global F3 coverage audit (quote_time_log + results.jsonl), full and <=2026-12-26
log("F3 global coverage audit")
import duckdb
files = sorted(glob.glob(os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")))
farr = "['" + "','".join(files) + "']"
con = duckdb.connect()
q_all = con.execute(f"""
 SELECT count(*) rows, count(distinct ticker) legs, count(distinct game_key) gids,
   count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
   min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
   max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
 FROM read_parquet({farr}, union_by_name=True)""").df().iloc[0].to_dict()
q_cut = con.execute(f"""
 SELECT count(*) rows, count(distinct ticker) legs, count(distinct game_key) gids,
   count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
   min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
   max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
 FROM read_parquet({farr}, union_by_name=True)
 WHERE CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) <= DATE '2026-12-26'""").df().iloc[0].to_dict()
con.close()
n_res = 0; res_dates_all = set(); res_dates_cut = set()
for line in open(os.path.join(ROOT, "research", "forward_tracker", "results.jsonl"), encoding="utf-8"):
    line = line.strip()
    if not line: continue
    try: o = json.loads(line)
    except Exception: continue
    n_res += 1
    ts = o.get("settled") or o.get("fetched_at")
    if ts:
        try:
            dt = pd.Timestamp(ts).tz_convert("America/New_York").date()
            res_dates_all.add(str(dt))
            if str(dt) <= "2026-12-26": res_dates_cut.add(str(dt))
        except Exception: pass
def _clean(d):
    return {k: (str(v) if str(type(v)).startswith("<class 'pandas") else (int(v) if hasattr(v, 'item') and not isinstance(v,str) else v)) for k,v in d.items()}
coverage = {
 "quote_time_log_all": _clean(q_all),
 "quote_time_log_le_2026_12_26": _clean(q_cut),
 "results_jsonl_all": {"n_rows": n_res, "unique_settled_dates": len(res_dates_all),
                       "date_min": min(res_dates_all) if res_dates_all else None,
                       "date_max": max(res_dates_all) if res_dates_all else None},
 "results_jsonl_le_2026_12_26": {"n_rows": n_res, "unique_settled_dates": len(res_dates_cut),
                       "date_min": min(res_dates_cut) if res_dates_cut else None,
                       "date_max": max(res_dates_cut) if res_dates_cut else None},
 "full_f3_coverage_gate": bool(int(q_cut["et_dates"]) >= 15 and int(q_cut["legs"]) >= 23000 and n_res >= 23000 and len(res_dates_cut) >= 15),
 "f3_panel_coverage": {
   "rows": int(len(f3)), "tickers": int(f3["ticker"].nunique()),
   "games": int(f3["gid"].nunique()), "dates": int(f3["sd"].nunique()),
   "date_min": str(f3["sd"].min()), "date_max": str(f3["sd"].max()),
   "market_counts": {str(k): int(v) for k, v in f3["market"].value_counts().items()},
   "feature_coverage": feat_cov,
   "note": "f3_raw dates > 2026-12-26 excluded; all files/settlements audited both full and <=2026-12-26"
 },
 "hist_coverage": {
   "rows": int(len(hg)), "games": int(hg["gid"].nunique()),
   "seasons": {str(k): int(v) for k, v in hg["season"].value_counts().items()},
   "date_min": str(hg["date"].min()), "date_max": str(hg["date"].max()),
   "fatigue_any_share": float(np.maximum(hg["gw_fatigue_h"].fillna(0), hg["gw_fatigue_a"].fillna(0)).mean()),
   "alt_odds_rows": int(len(agg)), "alt_odds_games": int(agg["gid"].nunique()),
   "alt_odds_seasons": {str(k): int(v) for k, v in agg["season"].value_counts().items()},
 },
}
json.dump(coverage, open(os.path.join(WORK, "coverage_audit.json"), "w"), indent=2, default=str)
log(f"coverage gate={coverage['full_f3_coverage_gate']} qcut={coverage['quote_time_log_le_2026_12_26']}")

# Maker fill simulator standardized check on shadow_sim.parquet
log("maker_fill_simulator standardization on shadow_sim.parquet")
try:
    mspec = importlib.util.spec_from_file_location("mfs", os.path.join(HERE, "fbq732_work", "maker_fill_simulator.py"))
    ms = importlib.util.module_from_spec(mspec); mspec.loader.exec_module(ms)
    sdf = ms.standardize_shadow_cache(os.path.join(HERE, "fbq404_work", "shadow_sim.parquet"))
    sdf["series"] = sdf["series"].astype(str)
    sdf["ticker"] = sdf["ticker"].astype(str)
    nhl = sdf[sdf["sport"].astype(str).str.upper() == "NHL"].copy()
    f3_tot_tickers = set(f3.loc[f3["market"] == "total", "ticker"].astype(str))
    overlap = int(nhl["ticker"].isin(f3_tot_tickers).sum())
    maker = {
      "source": "research/freebuff_runs/fbq404_work/shadow_sim.parquet",
      "simulator": "research/freebuff_runs/fbq732_work/maker_fill_simulator.py (sha256 same as fbq667_work copy)",
      "n_rows_total": int(len(sdf)),
      "n_rows_nhl": int(len(nhl)),
      "nhl_series_counts": {str(k): int(v) for k, v in nhl["series"].value_counts().items()},
      "f3_total_tickers": int(len(f3_tot_tickers)),
      "overlap_rows_nhl_total_panel": overlap,
      "target_series": ["KXNHLTOTAL"],
      "maker_claim_allowed": bool(overlap > 0),
      "note": "shadow_sim.parquet has zero KXNHLTOTAL rows; fill-conditional maker simulation cannot be run on the target alt-total panel. Diagnostic on available NHL KXNHLPTS shadow legs only; no maker ROI/EDGE claim."
    }
    if len(nhl) > 0:
        try:
            st = ms.cell_stats(nhl, "L_bid", "fill_bid", B=300, seed=20261228, include_date=True)
            pt = (st or {}).get("point", {}) or {}
            maker["nhl_pts_fill_diagnostic_bid"] = {k: (float(v) if isinstance(v, (int, float, np.number)) and np.isfinite(v) else None)
                for k, v in pt.items() if k in ["n","n_games","n_dates","fill_rate","y_all","y_fill","adverse_vs_all","adverse_vs_unfilled","realized_minus_ask","roi_uncond_ceil","roi_fill_ceil"]}
        except Exception as e:
            maker["diagnostic_error"] = str(e)
except Exception as e:
    maker = {"available": False, "error": str(e)}
json.dump(maker, open(os.path.join(WORK, "maker_sim.json"), "w"), indent=2, default=str)
log(f"maker overlap={maker.get('overlap_rows_nhl_total_panel')} claim_allowed={maker.get('maker_claim_allowed')}")
log("DONE build_panels")
