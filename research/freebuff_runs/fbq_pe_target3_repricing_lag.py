#!/usr/bin/env python3
"""Target 3: Originator-to-follower repricing lag (book snapshots + Kalshi, Dec-2026).

Detects pregame moneyline shocks in the sharp-originator consensus (Pinnacle,
Circa, lowvig, matchbook, Betfair exchange), then measures when each follower
book and Kalshi reprices at least 50% of the shock. Reports lags in minutes by
book, group, sport and a news-linked subsample (NBA injury snapshots).

Research only. Read-only inputs. No bets/APIs.
"""
from __future__ import annotations

import json
import math
import time
import warnings
from collections import Counter

import numpy as np
import pandas as pd

from fbq_pe_common import FR, INPUTS, ROOT, american_to_prob, devig_pair, dump_json, summary_table

warnings.filterwarnings("ignore")
T0 = time.time()
STEM = "fbq_pe_target3_repricing_lag"
OUT_JSON = FR / f"{STEM}.json"
OUT_MD = FR / f"{STEM}.md"
INJ_PATH = ROOT / "research/runpod_gpu/batch18_build/data/nba_injury_snapshots.parquet"
ORIGINATORS = {"pinnacle", "circasports", "lowvig", "matchbook", "betfair_ex_eu"}
SHARP_FOLLOWERS = {"betonlineag", "betanysports", "gtbets", "bookmaker", "betus", "everygame"}
US_RETAIL = {"draftkings", "fanduel", "betmgm", "williamhill_us", "caesars", "betrivers",
             "fanatics", "bovada", "mybookieag"}
SHOCK_THRESH = 0.02
HORIZON_MIN = 360.0
MIN_MOVE_FRAC = 0.5
MIN_MOVE_ABS = 0.005


def log(msg):
    print(f"[T3 {time.time()-T0:6.1f}s] {msg}", flush=True)


def book_group(b):
    if b in ORIGINATORS:
        return "originator"
    if b in SHARP_FOLLOWERS:
        return "sharp_follower"
    if b in US_RETAIL:
        return "us_retail"
    if b == "kalshi_mid":
        return "kalshi"
    if b == "dabble":
        return "dabble"
    return "intl_retail"


def build_kalshi_nba_map(hmeta):
    """Map book NBA event_id -> (kalshi_code, home_ab)."""
    tm = {
        "ATLANTA HAWKS": "ATL", "BOSTON CELTICS": "BOS", "BROOKLYN NETS": "BKN",
        "CHARLOTTE HORNETS": "CHA", "CHICAGO BULLS": "CHI", "CLEVELAND CAVALIERS": "CLE",
        "DALLAS MAVERICKS": "DAL", "DENVER NUGGETS": "DEN", "DETROIT PISTONS": "DET",
        "GOLDEN STATE WARRIORS": "GSW", "HOUSTON ROCKETS": "HOU", "INDIANA PACERS": "IND",
        "LA CLIPPERS": "LAC", "LOS ANGELES CLIPPERS": "LAC", "LOS ANGELES LAKERS": "LAL",
        "MEMPHIS GRIZZLIES": "MEM", "MIAMI HEAT": "MIA", "MILWAUKEE BUCKS": "MIL",
        "MINNESOTA TIMBERWOLVES": "MIN", "NEW ORLEANS PELICANS": "NOP", "NEW YORK KNICKS": "NYK",
        "OKLAHOMA CITY THUNDER": "OKC", "ORLANDO MAGIC": "ORL", "PHILADELPHIA 76ERS": "PHI",
        "PHOENIX SUNS": "PHX", "PORTLAND TRAIL BLAZERS": "POR", "SACRAMENTO KINGS": "SAC",
        "SAN ANTONIO SPURS": "SAS", "TORONTO RAPTORS": "TOR", "UTAH JAZZ": "UTA",
        "WASHINGTON WIZARDS": "WAS",
    }
    hmeta = hmeta.copy()
    hmeta["home_ab"] = hmeta["home_team"].str.upper().map(tm)
    hmeta["away_ab"] = hmeta["away_team"].str.upper().map(tm)
    k = pd.read_parquet(INPUTS / "kalshi_pregame_snapshots.parquet",
                        columns=["snapshot_id", "sport", "series", "ticker", "game_start_utc",
                                 "minutes_to_tip", "pregame", "side", "bid", "ask"])
    kg = k[k["series"] == "KXNBAGAME"].copy()
    kg["code"] = kg["ticker"].str.split("-").str[1]
    ke = kg.drop_duplicates("code")[["code", "game_start_utc"]].copy()
    ke["k_dt"] = pd.to_datetime(ke["game_start_utc"], utc=True)
    ke["teamcode"] = ke["code"].str[7:]
    hmeta["comm_dt"] = pd.to_datetime(hmeta["commence_time"], utc=True)
    e2k = {}
    for _, r in hmeta.iterrows():
        if not r["home_ab"] or not r["away_ab"]:
            continue
        cand = ke[(ke["k_dt"] - r["comm_dt"]).abs() <= pd.Timedelta(minutes=25)]
        for _, kr in cand.iterrows():
            tc = str(kr["teamcode"])
            hc, ac = str(r["home_ab"]), str(r["away_ab"])
            if tc == ac + hc or tc == hc + ac or (tc.endswith(hc) and tc.startswith(ac)):
                e2k[r["event_id"]] = (kr["code"], hc, ac)
                break
    # Kalshi home win prob series for matched events
    rows = []
    for eid, (code, hc, ac) in e2k.items():
        sub = kg[(kg["code"] == code) & (kg["ticker"].str.endswith("-" + hc))].copy()
        if len(sub) == 0:
            continue
        sub["side"] = sub["side"].astype(str).str.lower()
        sub = sub[(sub["side"] == "yes") & (sub["pregame"].fillna(False).astype(bool)) &
                  (pd.to_numeric(sub["minutes_to_tip"], errors="coerce") > 0)]
        sub["bid"] = pd.to_numeric(sub["bid"], errors="coerce")
        sub["ask"] = pd.to_numeric(sub["ask"], errors="coerce")
        sub = sub[(sub["bid"] > 0) & (sub["ask"] < 1) & (sub["ask"] >= sub["bid"])]
        sub["q"] = (sub["bid"] + sub["ask"]) / 2.0
        sub["dt"] = pd.to_datetime(sub["snapshot_id"], format="%Y%m%dT%H%MZ", utc=True, errors="coerce")
        sub = sub.dropna(subset=["dt"]).sort_values("dt")
        # collapse duplicate snapshot ids
        sub = sub.groupby("dt", as_index=False)["q"].mean()
        for _, rr in sub.iterrows():
            rows.append({"event_id": eid, "snapshot_ts": rr["dt"], "bookmaker": "kalshi_mid",
                         "q_home": float(rr["q"])})
    return pd.DataFrame(rows), len(e2k)


def main():
    log("loading book h2h snapshots")
    cols = ["sport", "snapshot_ts", "event_id", "commence_time", "home_team", "away_team",
            "bookmaker", "market", "outcome", "point", "price", "lead_h"]
    d = pd.read_parquet(INPUTS / "book_game_snapshots_dec.parquet", columns=cols)
    log(f"all rows {len(d)}")
    d = d[d["market"] == "h2h"].copy()
    d["price"] = pd.to_numeric(d["price"], errors="coerce")
    d["p"] = american_to_prob(d["price"])
    d["is_home"] = d["outcome"].astype(str) == d["home_team"].astype(str)
    d["is_away"] = d["outcome"].astype(str) == d["away_team"].astype(str)
    d = d[d["is_home"] | d["is_away"]]
    d["ph"] = np.where(d["is_home"], d["p"], np.nan)
    d["pa"] = np.where(d["is_away"], d["p"], np.nan)
    g = d.groupby(["sport", "event_id", "commence_time", "home_team", "away_team",
                   "bookmaker", "snapshot_ts"], observed=True).agg(
        ph=("ph", "mean"), pa=("pa", "mean")).reset_index()
    g = g.dropna(subset=["ph", "pa"])
    g["q_home"] = devig_pair(g["ph"], g["pa"])
    g = g[(g["q_home"] > 0.01) & (g["q_home"] < 0.99)].copy()
    g["dt"] = pd.to_datetime(g["snapshot_ts"], utc=True, errors="coerce")
    g["comm_dt"] = pd.to_datetime(g["commence_time"], utc=True, errors="coerce")
    g = g.dropna(subset=["dt", "comm_dt"])
    g = g[g["dt"] < g["comm_dt"]]
    log(f"h2h devigged quotes {len(g)} events={g['event_id'].nunique()} books={g['bookmaker'].nunique()}")

    hmeta = g.drop_duplicates("event_id")[["sport", "event_id", "commence_time", "home_team", "away_team"]].copy()
    hmeta["comm_dt"] = pd.to_datetime(hmeta["commence_time"], utc=True, errors="coerce")

    # Kalshi NBA map
    try:
        kdf, nmatched = build_kalshi_nba_map(hmeta[hmeta["sport"] == "nba"])
        log(f"Kalshi NBA events mapped: {nmatched}, kalshi quote rows {len(kdf)}")
    except Exception as e:
        log(f"Kalshi map failed: {e}")
        kdf = pd.DataFrame(columns=["event_id", "snapshot_ts", "bookmaker", "q_home"])
        nmatched = 0

    # Injury snapshots for news flag
    try:
        inj = pd.read_parquet(INJ_PATH)
        inj["snap_dt"] = pd.to_datetime(inj["snap_ts"], utc=True, errors="coerce")
        inj = inj.dropna(subset=["snap_dt"])
        inj["team_u"] = inj["team"].astype(str).str.upper()
    except Exception as e:
        log(f"injury load failed: {e}")
        inj = pd.DataFrame(columns=["snap_dt", "team_u"])

    # Combine book + kalshi quotes
    kq = kdf.copy()
    if len(kq):
        kq["snapshot_ts"] = kq["snapshot_ts"].astype(str)
        kq["dt"] = pd.to_datetime(kq["snapshot_ts"], utc=True)
        kq["sport"] = "nba"
        kq = kq.merge(hmeta[["event_id", "commence_time", "comm_dt"]], on="event_id", how="left")
        kq = kq[["sport", "event_id", "commence_time", "bookmaker", "snapshot_ts", "q_home", "dt", "comm_dt"]]
    allq = pd.concat([g[["sport", "event_id", "commence_time", "bookmaker", "snapshot_ts", "q_home", "dt", "comm_dt"]],
                      kq], ignore_index=True)

    log("detecting sharp-originator shocks and follower lags")
    shocks = []
    resp_rows = []
    curve_rows = []
    event_cadence = []
    for (sport, eid), grp in allq.groupby(["sport", "event_id"], observed=True):
        piv = grp.pivot_table(index="dt", columns="bookmaker", values="q_home", aggfunc="mean").sort_index()
        if piv.shape[0] < 3:
            continue
        times = piv.index
        gaps = np.diff(times.values).astype("timedelta64[s]").astype(float) / 60.0
        if len(gaps):
            event_cadence.extend(gaps.tolist())
        orig_cols = [c for c in piv.columns if c in ORIGINATORS]
        if not orig_cols:
            continue
        cons = piv[orig_cols].median(axis=1, skipna=True)
        # only times where >=1 originator present
        ctimes = cons.dropna().index
        cvals = cons.dropna().to_numpy(float)
        if len(cvals) < 3:
            continue
        comm_dt = grp["comm_dt"].iloc[0]
        home_team = None
        if len(inj):
            meta = hmeta[hmeta["event_id"] == eid].iloc[0]
            home_team = str(meta["home_team"]).upper()
            away_team = str(meta["away_team"]).upper()
        else:
            away_team = ""
        for i in range(1, len(cvals)):
            pre, post = cvals[i - 1], cvals[i]
            diff = post - pre
            if abs(diff) < SHOCK_THRESH:
                continue
            t_prev, t_now = ctimes[i - 1], ctimes[i]
            gap_min = (t_now - t_prev).total_seconds() / 60.0
            if gap_min <= 0 or gap_min > 24 * 60:
                continue
            direction = 1.0 if diff > 0 else -1.0
            shock_id = len(shocks)
            # news flag for NBA
            news_flag = False
            if sport == "nba" and len(inj):
                w0 = (t_now - pd.Timedelta(minutes=60)).tz_convert("UTC")
                w1 = (t_now + pd.Timedelta(minutes=30)).tz_convert("UTC")
                it = inj[(inj["snap_dt"] >= w0) & (inj["snap_dt"] <= w1) &
                         (inj["team_u"].isin([home_team, away_team]))]
                news_flag = len(it) > 0
            shocks.append({
                "shock_id": shock_id, "sport": sport, "event_id": eid,
                "event_home": home_team, "t_prev": t_prev.isoformat(), "t_now": t_now.isoformat(),
                "pre_cons": float(pre), "post_cons": float(post), "shock_size": float(diff),
                "abs_shock": float(abs(diff)), "gap_min": float(gap_min),
                "news_flag": bool(news_flag),
            })
            thresh = max(MIN_MOVE_FRAC * abs(diff), MIN_MOVE_ABS)
            horizon_end = t_now + pd.Timedelta(minutes=HORIZON_MIN)
            if comm_dt is not None and horizon_end > comm_dt:
                horizon_end = comm_dt
            for book in piv.columns:
                ser = piv[book].dropna()
                if len(ser) == 0:
                    continue
                pre_candidates = ser[ser.index <= t_prev]
                if len(pre_candidates) == 0:
                    # allow pre-shock quote no more than 30 min after t_prev but before t_now
                    pre_candidates = ser[ser.index <= t_now - pd.Timedelta(seconds=1)]
                    if len(pre_candidates) == 0:
                        continue
                pre_q = float(pre_candidates.iloc[-1])
                pre_t = pre_candidates.index[-1]
                if (t_prev - pre_t).total_seconds() / 60.0 > 24 * 60:
                    continue
                after = ser[(ser.index > pre_t) & (ser.index <= horizon_end)]
                if len(after) == 0:
                    lag = None; moved = False; t_move = None
                    lag90 = None; lead_flag = False; step90 = None
                    cap_first = None; resid_pp = None
                else:
                    vals = after.to_numpy(float)
                    delta = (vals - pre_q) * direction
                    captured = delta / abs(diff)
                    hit = np.where(delta >= thresh)[0]
                    if len(hit):
                        t_move = after.index[hit[0]]
                        lag = (t_move - t_now).total_seconds() / 60.0
                        moved = True
                    else:
                        lag = None; moved = False; t_move = None
                    hit90 = np.where(captured >= 0.9)[0]
                    if len(hit90):
                        t90 = after.index[hit90[0]]
                        lag90 = (t90 - t_now).total_seconds() / 60.0
                        step90 = int(max(0, np.sum((after.index > pre_t) & (after.index < t90))))
                    else:
                        lag90 = None; step90 = None
                    lead_flag = bool(moved and t_move is not None and t_move < t_now)
                    fa = after[after.index >= t_now]
                    cap_first = float(captured[after.index.get_indexer([fa.index[0]])[0]]) if len(fa) else None
                    if cap_first is not None:
                        cap_first = float(np.clip(cap_first, -1.0, 1.5))
                    sa = ser[(ser.index >= t_now) & (ser.index <= horizon_end)]
                    resid_pp = float(np.mean(np.abs(sa.to_numpy(float) - post) * 100.0)) if len(sa) else None
                    # response curve rows at lag buckets
                    for tt, vv in zip(after.index, vals):
                        lm = (tt - t_now).total_seconds() / 60.0
                        if lm > HORIZON_MIN:
                            continue
                        curve_rows.append({
                            "shock_id": shock_id, "sport": sport, "bookmaker": book,
                            "group": book_group(book), "lag_min": lm,
                            "captured": float(np.clip((vv - pre_q) * direction / abs(diff), -0.5, 1.5)),
                            "abs_resid_pp": float(abs(vv - post) * 100.0),
                        })
                resp_rows.append({
                    "shock_id": shock_id, "sport": sport, "bookmaker": book,
                    "group": book_group(book), "lag_min": lag, "moved": bool(moved),
                    "lag90_min": lag90, "full90": bool(lag90 is not None),
                    "step90": step90, "lead_flag": bool(lead_flag),
                    "cap_first": cap_first, "resid_pp_6h": resid_pp,
                    "pre_q": pre_q, "thresh": float(thresh),
                    "censored": bool((not moved) and (horizon_end < t_now + pd.Timedelta(minutes=HORIZON_MIN))),
                })
        if len(shocks) > 6000:
            break
    shocks_df = pd.DataFrame(shocks)
    resp_df = pd.DataFrame(resp_rows)
    curve_df = pd.DataFrame(curve_rows)
    log(f"shocks={len(shocks_df)} response rows={len(resp_df)} curve rows={len(curve_df)} events={shocks_df['event_id'].nunique() if len(shocks_df) else 0}")
    if len(shocks_df) == 0:
        out = {"study": STEM, "generated_utc": pd.Timestamp.utcnow().isoformat(),
               "status": "no shocks detected"}
        dump_json(out, OUT_JSON)
        OUT_MD.write_text("# Target 3 — no shocks detected\n")
        return

    # Response summary by book
    def agg_book(df):
        rows = []
        for (book, grp), s in df.groupby(["bookmaker", "group"], observed=True):
            moved = s[s["moved"] & s["lag_min"].notna()]
            lags = moved["lag_min"].to_numpy(float)
            n = len(s)
            rows.append({
                "book": book, "group": grp, "n_opportunities": int(n),
                "n_moved": int(len(moved)),
                "pct_moved": float(100.0 * len(moved) / n) if n else None,
                "median_lag_min": float(np.median(lags)) if len(lags) else None,
                "mean_lag_min": float(np.mean(lags)) if len(lags) else None,
                "p25_lag_min": float(np.percentile(lags, 25)) if len(lags) else None,
                "p75_lag_min": float(np.percentile(lags, 75)) if len(lags) else None,
                "pct_moved_at_detection": float(100.0 * (lags <= 0).mean()) if len(lags) else None,
                "pct_within_60m": float(100.0 * (lags <= 60).mean()) if len(lags) else None,
                "pct_within_120m": float(100.0 * (lags <= 120).mean()) if len(lags) else None,
                "pct_censored": float(100.0 * s["censored"].mean()),
                "pct_lead_before_detection": float(100.0 * s["lead_flag"].mean()),
                "pct_full90": float(100.0 * s["full90"].mean()),
                "median_lag90_min": float(s.loc[s["full90"], "lag90_min"].median()) if s["full90"].sum() else None,
                "mean_step90_snapshots": float(s.loc[s["full90"], "step90"].mean()) if s["full90"].sum() else None,
                "mean_cap_at_first_post_shock_snapshot": float(s["cap_first"].mean()) if s["cap_first"].notna().sum() else None,
                "mean_abs_resid_vs_post_shock_consensus_pp": float(s["resid_pp_6h"].mean()) if s["resid_pp_6h"].notna().sum() else None,
            })
        return pd.DataFrame(rows).sort_values(["group", "median_lag_min", "book"])

    # attach event meta to response rows for group/sport analyses
    resp2 = resp_df.merge(shocks_df[["shock_id", "sport", "abs_shock", "news_flag", "event_id"]],
                          on=["shock_id", "sport"], how="left")
    book_tbl = agg_book(resp2)
    group_tbl = []
    # group-level opportunity table: each shock x group, aggregate across books in group
    for grp, sub in resp2.groupby("group", observed=True):
        moved = sub[sub["moved"] & sub["lag_min"].notna()]
        lags = moved["lag_min"].to_numpy(float)
        n_shocks = sub["shock_id"].nunique()
        full = sub[sub["full90"] & sub["lag90_min"].notna()]
        group_tbl.append({
            "group": grp, "n_shocks": int(n_shocks), "n_obs": int(len(sub)),
            "n_moved": int(len(moved)),
            "pct_moved": float(100.0 * len(moved) / len(sub)) if len(sub) else None,
            "median_lag_min": float(np.median(lags)) if len(lags) else None,
            "mean_lag_min": float(np.mean(lags)) if len(lags) else None,
            "pct_lead_before_detection": float(100.0 * sub["lead_flag"].mean()),
            "pct_full90": float(100.0 * len(full) / len(sub)) if len(sub) else None,
            "median_lag90_min": float(full["lag90_min"].median()) if len(full) else None,
            "mean_step90_snapshots": float(full["step90"].mean()) if len(full) else None,
            "mean_cap_at_first_post_shock_snapshot": float(sub["cap_first"].mean()) if sub["cap_first"].notna().sum() else None,
            "mean_abs_resid_vs_post_shock_consensus_pp": float(sub["resid_pp_6h"].mean()) if sub["resid_pp_6h"].notna().sum() else None,
        })
    # median across all retail/follower books per shock (follower consensus lag)
    for label, members in [("us_retail_median", US_RETAIL),
                           ("intl_retail_median", set(resp2["bookmaker"].unique()) - ORIGINATORS - SHARP_FOLLOWERS - US_RETAIL - {"kalshi_mid"}),
                           ("sharp_follower_median", SHARP_FOLLOWERS)]:
        sub = resp2[resp2["bookmaker"].isin(members)]
        if len(sub) == 0:
            continue
        moved = sub[sub["moved"] & sub["lag_min"].notna()]
        group_tbl.append({
            "group": label, "n_shocks": int(resp2["shock_id"].nunique()), "n_obs": int(len(sub)),
            "n_moved": int(len(moved)), "pct_moved": float(100.0 * len(moved) / len(sub)),
            "median_lag_min": float(moved["lag_min"].median()) if len(moved) else None,
            "mean_lag_min": float(moved["lag_min"].mean()) if len(moved) else None,
            "pct_lead_before_detection": float(100.0 * sub["lead_flag"].mean()),
            "pct_full90": float(100.0 * sub["full90"].mean()),
            "median_lag90_min": float(sub.loc[sub["full90"], "lag90_min"].median()) if sub["full90"].sum() else None,
            "mean_step90_snapshots": float(sub.loc[sub["full90"], "step90"].mean()) if sub["full90"].sum() else None,
            "mean_cap_at_first_post_shock_snapshot": float(sub["cap_first"].mean()) if sub["cap_first"].notna().sum() else None,
            "mean_abs_resid_vs_post_shock_consensus_pp": float(sub["resid_pp_6h"].mean()) if sub["resid_pp_6h"].notna().sum() else None,
        })
    # response curve by minutes since shock (captured fraction & abs residual)
    curve_tbl = []
    if len(curve_df):
        bins = [-1e9, 0.001, 30, 60, 90, 120, 240, 360]
        labels = ["<=0m", "0-30m", "30-60m", "60-90m", "90-120m", "120-240m", "240-360m"]
        curve_df["lag_bucket"] = pd.cut(curve_df["lag_min"], bins=bins, labels=labels)
        for (grp, b), s in curve_df.groupby(["group", "lag_bucket"], observed=True):
            if len(s) < 20:
                continue
            curve_tbl.append({"group": grp, "lag_bucket": str(b), "n_obs": int(len(s)),
                              "mean_captured_frac": float(s["captured"].mean()),
                              "median_captured_frac": float(s["captured"].median()),
                              "mean_abs_resid_pp": float(s["abs_resid_pp"].mean()),
                              "pct_full90": float(100.0 * (s["captured"] >= 0.9).mean())})

    # Kalshi specific
    kalshi_tbl = book_tbl[book_tbl["book"] == "kalshi_mid"].to_dict("records")
    # Kalshi vs sharp originator lag on matched NBA shocks
    kresp = resp2[(resp2["bookmaker"] == "kalshi_mid") & resp2["moved"] & resp2["lag_min"].notna()]
    # For each shock where kalshi moved, ORIGINATOR books' median lag on that shock (should be around 0)
    oresp = resp2[(resp2["group"] == "originator") & resp2["moved"] & resp2["lag_min"].notna()]
    o_med = oresp.groupby("shock_id")["lag_min"].median()
    k_vs_o = kresp.merge(o_med.rename("orig_median_lag"), left_on="shock_id", right_index=True, how="left")
    k_vs_o["kalshi_minus_originator_min"] = k_vs_o["lag_min"] - k_vs_o["orig_median_lag"]
    kalshi_compare = {
        "n_matched_nba_shocks_kalshi_moved": int(len(k_vs_o)),
        "median_kalshi_lag_min": float(k_vs_o["lag_min"].median()) if len(k_vs_o) else None,
        "median_originator_lag_min_on_same_shocks": float(k_vs_o["orig_median_lag"].median()) if len(k_vs_o) else None,
        "median_kalshi_minus_originator_min": float(k_vs_o["kalshi_minus_originator_min"].median()) if len(k_vs_o) else None,
    }

    # By sport x book group
    by_sport = []
    for (sport, grp), sub in resp2.groupby(["sport", "group"], observed=True):
        moved = sub[sub["moved"] & sub["lag_min"].notna()]
        if len(moved) < 10:
            continue
        lags = moved["lag_min"].to_numpy(float)
        by_sport.append({"sport": sport, "group": grp, "n_moved": int(len(lags)),
                         "median_lag_min": float(np.median(lags)),
                         "p25_lag_min": float(np.percentile(lags, 25)),
                         "p75_lag_min": float(np.percentile(lags, 75)),
                         "pct_within_60m": float(100.0 * (lags <= 60).mean())})
    # news vs nonnews for US retail median
    news_tbl = []
    ret = resp2[(resp2["bookmaker"].isin(US_RETAIL)) & resp2["moved"] & resp2["lag_min"].notna()]
    if len(ret):
        med_news = ret.groupby(["shock_id", "news_flag"], observed=True)["lag_min"].median().reset_index()
        for flag, s in med_news.groupby("news_flag"):
            news_tbl.append({"news_flag": bool(flag), "n_shocks": int(len(s)),
                             "median_us_retail_lag_min": float(s["lag_min"].median()),
                             "mean_us_retail_lag_min": float(s["lag_min"].mean())})
    # shocks summary
    shock_summary = {
        "n_shocks": int(len(shocks_df)),
        "n_events": int(shocks_df["event_id"].nunique()),
        "events_matched_kalshi": int(nmatched),
        "n_sports": int(shocks_df["sport"].nunique()),
        "n_news_linked": int(shocks_df["news_flag"].sum()),
        "median_shock_size_pp": float(shocks_df["abs_shock"].median() * 100),
        "median_snapshot_gap_min": float(np.median(event_cadence)) if event_cadence else None,
        "p25_snapshot_gap_min": float(np.percentile(event_cadence, 25)) if event_cadence else None,
        "p75_snapshot_gap_min": float(np.percentile(event_cadence, 75)) if event_cadence else None,
        "n_response_opportunities": int(len(resp2)),
        "n_response_moved": int(resp2["moved"].sum()),
    }
    by_sport_shocks = shocks_df.groupby("sport").size().rename("n_shocks").reset_index().to_dict("records")

    out = {
        "study": STEM,
        "generated_utc": pd.Timestamp.utcnow().isoformat(),
        "definition": "Sharp-originator consensus = median de-vigged home win prob across available Pinnacle/Circa/lowvig/matchbook/Betfair-exchange quotes. A shock is a >=2pp change between consecutive snapshots. Follower lag = first snapshot after shock detection where book moves >=50% of shock (min 0.5pp) in the same direction; negative means the book moved between the pre-shock snapshot and shock detection.",
        "shock_summary": shock_summary,
        "shocks_by_sport": by_sport_shocks,
        "book_lag_table": book_tbl.to_dict("records"),
        "group_lag_table": group_tbl,
        "response_curve_by_minutes": curve_tbl,
        "kalshi": {"table": kalshi_tbl, "vs_originator": kalshi_compare},
        "by_sport_group": by_sport,
        "news_subsample_us_retail": news_tbl,
        "limitations": [
            "Book snapshots are taken roughly hourly (median gap reported); lag estimates are quantized to that grid and are lower-bound/step-resolution estimates, not tick-level latencies.",
            "Moneyline (h2h) only; spreads/totals and player props not included in this lag pass.",
            "Dabble is not present in the allowed read-only local snapshots, so Dabble lag is not measured (data gap).",
            "Kalshi lag comparison is NBA-only (team-code mapping available); Kalshi snapshot ids are UTC timestamps.",
            "Shock detection uses originator consensus; aggressive originator moves that do not persist can create heterogeneous shock sets.",
            "Descriptive research only; no trading signal or ROI claim.",
        ],
    }
    dump_json(out, OUT_JSON)

    md = [f"# Target 3 — Originator-to-Follower Repricing Lag\n",
          f"Generated {out['generated_utc']}. Research only; read-only inputs (Dec-2026 book_game_snapshots + Kalshi pregame snapshots).\n",
          "**Method:** sharp-originator consensus = median de-vigged home win probability across Pinnacle / Circa / lowvig / matchbook / Betfair exchange. A shock is a ≥2pp change between consecutive snapshots. Follower lag = first snapshot after detection where a book moves ≥50% of the shock (at least 0.5pp) in the same direction. Negative lag means the book moved between the pre-shock snapshot and shock detection.\n",
          "## Shock sample\n", summary_table([shock_summary]),
          "## Shocks by sport\n", summary_table(by_sport_shocks),
          "## Lag by book\n", summary_table(book_tbl.to_dict("records")),
          "## Lag by book group\n", summary_table(group_tbl),
          "## Response curve by minutes since shock (captured fraction of shock; 1.0 = fully repriced; abs residual vs post-shock originator consensus)\n", summary_table(curve_tbl),
          "## Kalshi vs sharp originators (matched NBA shocks)\n", summary_table([kalshi_compare]),
          "## Lag by sport and group\n", summary_table(by_sport),
          "## NBA injury-news subsample (US retail median lag)\n", summary_table(news_tbl),
          "## Limitations\n", "\n".join(f"- {x}" for x in out["limitations"]) + "\n"]
    OUT_MD.write_text("\n".join(md))
    log(f"wrote {OUT_JSON.name}, {OUT_MD.name}")


if __name__ == "__main__":
    main()
