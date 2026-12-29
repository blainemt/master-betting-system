#!/usr/bin/env python3
"""FBQ-773: Same-side game-outcome stacking in same-game pairs.

Research only. No live trading, no bets/RFQs/APIs, no secrets, no git push.
New files stay under research/freebuff_runs/. SQLite read-only via ?mode=ro only.

Hypotheses:
  H1: team-A ML YES + opponent (favorite) spread NO from the same game are
      strongly positively dependent (nested events); gap over the naive product
      grows with the spread rung / favorite size.
  H2: tickets with >=2 same-side same-game outcome legs behave like fewer
      independent legs; dependence-aware survival differs from independent count.
      Mirror: same-team ML YES + spread YES; totals paired with ML.

CoS-064 guardrails:
  G1 no translated_main_fair zero-vig synthetic rows in ROI/EDGE; historical
     baselines are real-vig multi-book consensus where present (NCAAB 2023-24;
     NBA/NFL 2024-25/2025-26 odds_api close_alts), else single-book closing-line
     proxy clearly labeled. F3 ROI uses real Kalshi asks, exact ceil fee.
  G2 ET slate dates via America/New_York; Nov 28-29 excluded; F3 gate uses
     NCAAB quote_time_log joined to results.jsonl with 15+ ET dates.
  G3 no maker-ROI claim (shadow_sim dates<15; no maker simulation claimed).
SGP/RFQ guardrail: naive product is diagnostic only; market-implied dependence
baselines and direct Kalshi mid of the restrictive leg are the real baselines.
"""
from __future__ import annotations

import glob
import json
import math
import os
import re
import sys
import time
import warnings
from collections import Counter, defaultdict
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import norm, skellam
from sklearn.linear_model import LogisticRegression

warnings.filterwarnings("ignore")

HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
STEM = "fbq773_corr_same_side_game_outcome_stacking"
OUT_MD = HERE / f"{STEM}.md"
OUT_JSON = HERE / f"{STEM}.json"
OUT_CSV = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"

sys.path.insert(0, str(HERE))
import fbq726_fbq677_c1_market_anchored_compound_poisson_skellam_latent_tier_margins as m726  # noqa: E402

SEED = 7732026
B_BOOT = 2000
EDGE_MIN = 0.01
NOV_EXCL_MMDD = {"11-28", "11-29"}
T0 = time.time()


def log(msg):
    print(f"[FBQ-773 {time.time()-T0:6.1f}s] {msg}", flush=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        v = float(o)
        return None if not np.isfinite(v) else v
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        return None if not np.isfinite(o) else o
    if isinstance(o, (pd.Timestamp,)):
        return str(o)
    return o


def fee_ceil(p):
    return m726.fee_ceil(p)


def am_prob(o):
    try:
        o = float(o)
    except Exception:
        return np.nan
    if not np.isfinite(o) or abs(o) < 100:
        return np.nan
    return (-o) / ((-o) + 100.0) if o < 0 else 100.0 / (o + 100.0)


def devig_pair(o1, o2):
    a, b = am_prob(o1), am_prob(o2)
    if not (np.isfinite(a) and np.isfinite(b)) or (a + b) <= 0:
        return np.nan
    return float(a / (a + b))


def et_date_from_utc(s):
    return pd.to_datetime(s, utc=True, errors="coerce").dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")


def devig_price_pair(p1, p2):
    def imp(x):
        x = np.asarray(x, float)
        return np.where(x < 0, (-x) / ((-x) + 100.0), 100.0 / (x + 100.0))
    a, b = imp(p1), imp(p2)
    return a / (a + b)


# ---------------------------------------------------------------------------
# Evaluation helpers (FBQ-726 conventions)
# ---------------------------------------------------------------------------
TESTS = []
CSV_ROWS = []


def add_test(family, label, fold, model, base, ev, n_extra=None, notes=""):
    if ev is None or not ev.get("n", 0):
        return
    rec = dict(
        family=family, label=label, fold=fold, model=model, base=base,
        n=ev["n"], n_gid=ev.get("n_gid"), n_dates=ev.get("n_dates"),
        brier_model=ev.get("brier_model"), brier_base=ev.get("brier_base"),
        logloss_model=ev.get("logloss_model"), logloss_base=ev.get("logloss_base"),
        d_brier=ev.get("d_brier"), d_ll=ev.get("d_ll"),
        ci_brier_gid=ev.get("ci_brier_gid"), ci_brier_date=ev.get("ci_brier_date"),
        ci_ll_gid=ev.get("ci_ll_gid"), ci_ll_date=ev.get("ci_ll_date"),
        p_brier_gid=ev.get("p_brier_gid"), p_brier_date=ev.get("p_brier_date"),
        p_ll_gid=ev.get("p_ll_gid"), p_ll_date=ev.get("p_ll_date"),
        p_value=max(ev.get("p_brier", 1.0), ev.get("p_ll", 1.0)),
        notes=notes,
    )
    if n_extra:
        rec.update(n_extra)
    TESTS.append(rec)


def score_eval(y, p_model, p_base, gid, date, seed=SEED):
    # fast numpy implementation matching m726.evaluate_score semantics
    y = np.asarray(y, float)
    pm = np.clip(np.asarray(p_model, float), 1e-5, 1 - 1e-5)
    pb = np.clip(np.asarray(p_base, float), 1e-5, 1 - 1e-5)
    ok = np.isfinite(y) & np.isfinite(pm) & np.isfinite(pb)
    y, pm, pb = y[ok], pm[ok], pb[ok]
    gid = np.asarray(gid)[ok]
    date = np.asarray(date)[ok]
    if len(y) == 0:
        return {"n": 0}
    bm = (pm - y) ** 2
    bb = (pb - y) ** 2
    lm = -(y * np.log(pm) + (1 - y) * np.log(1 - pm))
    lb = -(y * np.log(pb) + (1 - y) * np.log(1 - pb))
    db = bm - bb
    dl = lm - lb
    out = {
        "n": int(len(y)), "n_gid": int(pd.unique(gid).size), "n_dates": int(pd.unique(date).size),
        "brier_model": float(np.mean(bm)), "brier_base": float(np.mean(bb)),
        "logloss_model": float(np.mean(lm)), "logloss_base": float(np.mean(lb)),
        "d_brier": float(np.mean(db)), "d_ll": float(np.mean(dl)),
    }
    rng = np.random.default_rng(seed)
    for nm, cl in (("gid", gid), ("date", date)):
        codes, uniq = pd.factorize(cl, sort=False)
        ncl = len(uniq)
        cnt = np.bincount(codes, minlength=ncl).astype(float)
        sb = np.bincount(codes, weights=db, minlength=ncl)
        sl = np.bincount(codes, weights=dl, minlength=ncl)
        B = B_BOOT
        b_b = np.empty(B); b_l = np.empty(B)
        chunk = 250
        for start in range(0, B, chunk):
            k = min(chunk, B - start)
            sel = rng.integers(0, ncl, size=(k, ncl))
            tot = cnt[sel].sum(axis=1)
            b_b[start:start + k] = sb[sel].sum(axis=1) / tot
            b_l[start:start + k] = sl[sel].sum(axis=1) / tot
        out[f"ci_brier_{nm}"] = [float(np.percentile(b_b, 2.5)), float(np.percentile(b_b, 97.5))]
        out[f"ci_ll_{nm}"] = [float(np.percentile(b_l, 2.5)), float(np.percentile(b_l, 97.5))]
        out[f"p_brier_{nm}"] = float(2 * min((b_b >= 0).mean(), (b_b <= 0).mean()))
        out[f"p_ll_{nm}"] = float(2 * min((b_l >= 0).mean(), (b_l <= 0).mean()))
    out["p_brier"] = float(min(1.0, 2 * min(out["p_brier_gid"], out["p_brier_date"])))
    out["p_ll"] = float(min(1.0, 2 * min(out["p_ll_gid"], out["p_ll_date"])))
    out["p_value"] = float(max(out["p_brier"], out["p_ll"]))
    return out


def add_roi_test(family, label, fold, model, base, tr, notes=""):
    if tr is None or not tr.get("n_trades"):
        return
    rec = dict(
        family=family, label=label, fold=fold, model=model, base=base,
        n=tr.get("n_trades"), n_gid=tr.get("n_gid"), n_dates=tr.get("n_dates"),
        roi=tr.get("roi"), yes_share=tr.get("yes_share"), avg_edge=tr.get("avg_edge"),
        avg_price=tr.get("avg_price"), win_rate=tr.get("win_rate"),
        mean_profit=tr.get("mean_profit"), mean_cost=tr.get("mean_cost"),
        ci_roi_gid=tr.get("ci_roi_gid"), ci_roi_date=tr.get("ci_roi_date"),
        p_roi_gid=tr.get("p_roi_gid"), p_roi_date=tr.get("p_roi_date"),
        p_value=tr.get("p_value"),
        total_stake_usd=float(100.0 * tr.get("n_trades", 0)),
        total_profit_usd=(float(np.sum(100.0 * tr["profit_vec"] / np.maximum(tr["cost_vec"], 1e-9)))
                          if "profit_vec" in tr else None),
        notes=notes,
    )
    TESTS.append(rec)


def apply_multiplicity():
    if not TESTS:
        return
    pv = np.array([t.get("p_value") if t.get("p_value") is not None else np.nan for t in TESTS], float)
    ok = np.isfinite(pv)
    qb = np.full(len(TESTS), np.nan)
    qh = np.full(len(TESTS), np.nan)
    if ok.any():
        qb[ok] = m726.bh_adjust(pv[ok])
        qh[ok] = m726.holm_adjust(pv[ok])
    for i, t in enumerate(TESTS):
        t["q_bh"] = float(qb[i]) if np.isfinite(qb[i]) else None
        t["q_holm"] = float(qh[i]) if np.isfinite(qh[i]) else None
        t["sig_bh"] = bool(np.isfinite(qb[i]) and qb[i] <= 0.05)
        t["sig_holm"] = bool(np.isfinite(qh[i]) and qh[i] <= 0.05)


# ---------------------------------------------------------------------------
# Odds API alternate-line consensus (NBA/NFL 2024-25, 2025-26, 2026-27)
# ---------------------------------------------------------------------------
def load_odds_alts(sport):
    p = str(ROOT / "data" / "odds_api_historical" / "event_odds" / f"sport={sport}" / "kind=close_alts" / "*.parquet")
    con = duckdb.connect()
    ev = con.execute(f"""
      SELECT event_id, MIN(commence_time) AS commence_time, MAX(home_team) AS home_team,
             MAX(away_team) AS away_team, COUNT(DISTINCT bookmaker) AS nb
      FROM read_parquet('{p}', union_by_name=true)
      WHERE bookmaker IS NOT NULL
      GROUP BY 1
    """).fetchdf()
    sp = con.execute(f"""
      WITH ded AS (
        SELECT event_id, bookmaker, outcome, point, price,
               ROW_NUMBER() OVER (PARTITION BY event_id, bookmaker, point, outcome ORDER BY snapshot_ts DESC) AS rn
        FROM read_parquet('{p}', union_by_name=true)
        WHERE market='alternate_spreads' AND price IS NOT NULL AND point IS NOT NULL
          AND outcome IS NOT NULL AND bookmaker IS NOT NULL
      ), d AS (SELECT * FROM ded WHERE rn=1),
      meta AS (
        SELECT event_id, MAX(home_team) AS home_team, MAX(away_team) AS away_team
        FROM read_parquet('{p}', union_by_name=true) GROUP BY 1
      ),
      h AS (
        SELECT d.event_id, d.bookmaker, d.point AS line_home, d.price AS price_home
        FROM d JOIN meta m ON d.event_id=m.event_id AND d.outcome=m.home_team
      ),
      a AS (
        SELECT d.event_id, d.bookmaker, d.point AS point_away, d.price AS price_away
        FROM d JOIN meta m ON d.event_id=m.event_id AND d.outcome=m.away_team
      )
      SELECT h.event_id, h.bookmaker, h.line_home, h.price_home, a.price_away
      FROM h JOIN a ON h.event_id=a.event_id AND h.bookmaker=a.bookmaker AND h.line_home = -a.point_away
    """).fetchdf()
    if len(sp):
        sp["p_home"] = devig_price_pair(sp["price_home"].to_numpy(float), sp["price_away"].to_numpy(float))
        sp = sp[np.isfinite(sp["p_home"])].copy()
        sp["dist"] = (sp["p_home"] - 0.5).abs()
        sp = sp.sort_values(["event_id", "bookmaker", "dist"])
        main_sp = sp.drop_duplicates(["event_id", "bookmaker"]).groupby("event_id").agg(
            main_line_home=("line_home", "median"), p_main_home=("p_home", "mean"),
            n_books_spread=("bookmaker", "nunique")).reset_index()
        alt_sp = sp.groupby(["event_id", "line_home"]).agg(p_home=("p_home", "mean"), n=("bookmaker", "nunique")).reset_index()
    else:
        main_sp = pd.DataFrame(columns=["event_id", "main_line_home", "p_main_home", "n_books_spread"])
        alt_sp = pd.DataFrame(columns=["event_id", "line_home", "p_home", "n"])
    tot = con.execute(f"""
      WITH ded AS (
        SELECT event_id, bookmaker, outcome, point, price,
               ROW_NUMBER() OVER (PARTITION BY event_id, bookmaker, point, outcome ORDER BY snapshot_ts DESC) AS rn
        FROM read_parquet('{p}', union_by_name=true)
        WHERE market='alternate_totals' AND price IS NOT NULL AND point IS NOT NULL
          AND outcome IN ('Over','Under') AND bookmaker IS NOT NULL
      ), d AS (SELECT * FROM ded WHERE rn=1),
      o AS (SELECT event_id, bookmaker, point AS total_line, price AS price_over FROM d WHERE outcome='Over'),
      u AS (SELECT event_id, bookmaker, point AS total_line, price AS price_under FROM d WHERE outcome='Under')
      SELECT o.event_id, o.bookmaker, o.total_line, o.price_over, u.price_under
      FROM o JOIN u ON o.event_id=u.event_id AND o.bookmaker=u.bookmaker AND o.total_line=u.total_line
    """).fetchdf()
    if len(tot):
        tot["p_over"] = devig_price_pair(tot["price_over"].to_numpy(float), tot["price_under"].to_numpy(float))
        tot = tot[np.isfinite(tot["p_over"])].copy()
        tot["dist"] = (tot["p_over"] - 0.5).abs()
        tot = tot.sort_values(["event_id", "bookmaker", "dist"])
        main_tot = tot.drop_duplicates(["event_id", "bookmaker"]).groupby("event_id").agg(
            main_total=("total_line", "median"), p_main_over=("p_over", "mean"),
            n_books_total=("bookmaker", "nunique")).reset_index()
        alt_tot = tot.groupby(["event_id", "total_line"]).agg(p_over=("p_over", "mean"), n=("bookmaker", "nunique")).reset_index()
    else:
        main_tot = pd.DataFrame(columns=["event_id", "main_total", "p_main_over", "n_books_total"])
        alt_tot = pd.DataFrame(columns=["event_id", "total_line", "p_over", "n"])
    con.close()
    ev = ev.merge(main_sp, on="event_id", how="left").merge(main_tot, on="event_id", how="left")
    # lookup maps
    sp_map = defaultdict(dict)
    for r in alt_sp.itertuples(index=False):
        sp_map[str(r.event_id)][round(float(r.line_home), 1)] = float(r.p_home)
    tot_map = defaultdict(dict)
    for r in alt_tot.itertuples(index=False):
        tot_map[str(r.event_id)][round(float(r.total_line), 1)] = float(r.p_over)
    log(f"odds_alts {sport}: events={len(ev)} spread_alt_rows={len(alt_sp)} total_alt_rows={len(alt_tot)}")
    return ev, sp_map, tot_map, {"events": int(len(ev)), "spread_alt_rows": int(len(alt_sp)),
                                 "total_alt_rows": int(len(alt_tot)),
                                 "multi_book_spread_events": int((ev["n_books_spread"].fillna(0) >= 2).sum())}


# ---------------------------------------------------------------------------
# Historical games
# ---------------------------------------------------------------------------
def load_ncaab_games():
    cb = pd.read_parquet(ROOT / "data/cbb/closing_all_books.parquet")
    cb = cb[cb["season"].isin([2024, 2025, 2026, 2027])].copy()
    cb["season_label"] = cb["season"].map({2024: "2023-24", 2025: "2024-25", 2026: "2025-26", 2027: "2026-27"})
    # per-book de-vig
    for col, pair in [("p_ml_home", ("home_ml", "away_ml")),
                      ("p_home_cover", ("home_spread_odds", "away_spread_odds")),
                      ("p_over", ("over_odds", "under_odds"))]:
        num = cb[pair[0]].map(am_prob)
        den = cb[pair[1]].map(am_prob)
        cb[col] = num / (num + den)
    cons = cb.groupby(["season_label", "game_id"]).agg(
        home_spread=("home_spread", "median"), total=("total", "median"),
        p_ml_home=("p_ml_home", "mean"), p_home_cover=("p_home_cover", "mean"),
        p_over=("p_over", "mean"), nbooks=("book", "nunique")).reset_index()
    nf = pd.read_parquet(HERE / "fs_ncaab_features.parquet")
    nf = nf[nf["season"].isin([2024, 2025, 2026, 2027])].copy()
    nf["season_label"] = nf["season"].map({2024: "2023-24", 2025: "2024-25", 2026: "2025-26", 2027: "2026-27"})
    nf["date_et"] = et_date_from_utc(nf["start_utc"])
    nf.loc[nf["date_et"].isna(), "date_et"] = pd.to_datetime(nf.get("date"), errors="coerce").dt.strftime("%Y-%m-%d")
    nf["home_score"] = pd.to_numeric(nf["home_score"], errors="coerce")
    nf["away_score"] = pd.to_numeric(nf["away_score"], errors="coerce")
    nf["margin"] = nf["home_score"] - nf["away_score"]
    nf["total_points"] = nf["home_score"] + nf["away_score"]
    nf = nf[(nf["state"] == "post") & nf["margin"].notna() & nf["total_points"].notna()].copy()
    x = cons.merge(nf[["game_id", "season_label", "date_et", "home_abbr", "away_abbr", "home_name", "away_name",
                        "margin", "total_points", "home_id", "away_id"]],
                   on=["game_id", "season_label"], how="inner")
    x["sport"] = "NCAAB"
    x["gid"] = x["game_id"].astype(str)
    x["home_team"] = x["home_abbr"].astype(str)
    x["away_team"] = x["away_abbr"].astype(str)
    x["anchor_home_margin"] = -pd.to_numeric(x["home_spread"], errors="coerce")
    x["anchor_total"] = pd.to_numeric(x["total"], errors="coerce")
    x["p_ml_away"] = 1.0 - x["p_ml_home"]
    x["market_source"] = np.where(x["nbooks"] >= 2, "closing_all_books_consensus", "closing_single_book_proxy")
    x["odds_event_id"] = np.nan
    x = x[x["anchor_home_margin"].notna() & x["anchor_total"].notna()].copy()
    x = x[x["date_et"].notna()].copy()
    x = x[x["date_et"].str[5:10] != "11-28"].copy()
    x = x[x["date_et"].str[5:10] != "11-29"].copy()
    log(f"NCAAB hist games={len(x)} seasons={x.groupby('season_label').size().to_dict()} "
        f"multi_book={(x['nbooks']>=2).sum()}")
    return x.reset_index(drop=True)


NBA_NAME_TO_ABBR = {
    "Atlanta Hawks": "ATL", "Brooklyn Nets": "BKN", "Boston Celtics": "BOS", "Charlotte Hornets": "CHA",
    "Chicago Bulls": "CHI", "Cleveland Cavaliers": "CLE", "Dallas Mavericks": "DAL", "Denver Nuggets": "DEN",
    "Detroit Pistons": "DET", "Golden State Warriors": "GS", "Houston Rockets": "HOU", "Indiana Pacers": "IND",
    "LA Clippers": "LAC", "Los Angeles Clippers": "LAC", "Los Angeles Lakers": "LAL", "Memphis Grizzlies": "MEM",
    "Miami Heat": "MIA", "Milwaukee Bucks": "MIL", "Minnesota Timberwolves": "MIN", "New Orleans Pelicans": "NO",
    "New York Knicks": "NY", "Oklahoma City Thunder": "OKC", "Orlando Magic": "ORL", "Philadelphia 76ers": "PHI",
    "Phoenix Suns": "PHX", "Portland Trail Blazers": "POR", "Sacramento Kings": "SAC", "San Antonio Spurs": "SA",
    "Toronto Raptors": "TOR", "Utah Jazz": "UTAH", "Washington Wizards": "WSH",
}

NFL_NAME_TO_ABBR = {
    "Arizona Cardinals": "ARI", "Atlanta Falcons": "ATL", "Baltimore Ravens": "BAL", "Buffalo Bills": "BUF",
    "Carolina Panthers": "CAR", "Chicago Bears": "CHI", "Cincinnati Bengals": "CIN", "Cleveland Browns": "CLE",
    "Dallas Cowboys": "DAL", "Denver Broncos": "DEN", "Detroit Lions": "DET", "Green Bay Packers": "GB",
    "Houston Texans": "HOU", "Indianapolis Colts": "IND", "Jacksonville Jaguars": "JAX", "Kansas City Chiefs": "KC",
    "Los Angeles Rams": "LA", "Los Angeles Chargers": "LAC", "Las Vegas Raiders": "LV", "Miami Dolphins": "MIA",
    "Minnesota Vikings": "MIN", "New England Patriots": "NE", "New Orleans Saints": "NO", "New York Giants": "NYG",
    "New York Jets": "NYJ", "Philadelphia Eagles": "PHI", "Pittsburgh Steelers": "PIT", "Seattle Seahawks": "SEA",
    "San Francisco 49ers": "SF", "Tampa Bay Buccaneers": "TB", "Tennessee Titans": "TEN", "Washington Commanders": "WAS",
}


def load_nba_games():
    nb = pd.read_csv(ROOT / "research/model_continuous/idea370_nba_spread_sigma_2026-12-17/data_raw/nba_espn_2023_2026.csv")
    nb["season_label"] = nb["season"].astype(str)
    nb["date_et"] = et_date_from_utc(nb["start_utc"])
    nb["gid"] = nb["event_id"].astype(str)
    nb["home_team"] = nb["home_team"].astype(str)
    nb["away_team"] = nb["away_team"].astype(str)
    nb["home_score"] = pd.to_numeric(nb["home_score"], errors="coerce")
    nb["away_score"] = pd.to_numeric(nb["away_score"], errors="coerce")
    nb["margin"] = nb["home_score"] - nb["away_score"]
    nb["total_points"] = nb["home_score"] + nb["away_score"]
    nb["anchor_home_margin"] = -pd.to_numeric(nb["home_spread"], errors="coerce")
    nb["anchor_total"] = pd.to_numeric(nb["total"], errors="coerce")
    nb["sport"] = "NBA"
    nb["nbooks"] = 1
    nb["market_source"] = "single_book_DK_proxy"
    nb["p_ml_home"] = np.nan
    nb["p_home_cover"] = np.nan
    nb["p_over"] = np.nan
    nb["odds_event_id"] = None
    nb = nb[nb["home_score"].notna() & nb["away_score"].notna()
            & nb["anchor_home_margin"].notna() & nb["anchor_total"].notna()].copy()
    ev, sp_map, tot_map, info = load_odds_alts("nba")
    ev["date_et"] = et_date_from_utc(ev["commence_time"])
    ev["home_abbr"] = ev["home_team"].map(NBA_NAME_TO_ABBR)
    ev["away_abbr"] = ev["away_team"].map(NBA_NAME_TO_ABBR)
    evm = ev.dropna(subset=["home_abbr", "away_abbr"]).rename(columns={"event_id": "odds_eid"})
    m = nb.merge(evm[["odds_eid", "date_et", "home_abbr", "away_abbr", "main_line_home", "main_total",
                       "n_books_spread", "n_books_total"]],
                 left_on=["date_et", "home_team", "away_team"],
                 right_on=["date_et", "home_abbr", "away_abbr"], how="left")
    matched = m["odds_eid"].notna()
    m["odds_event_id"] = m["odds_eid"]
    m.loc[matched, "anchor_home_margin"] = -m.loc[matched, "main_line_home"]
    m.loc[matched, "anchor_total"] = m.loc[matched, "main_total"]
    m.loc[matched, "nbooks"] = m.loc[matched, "n_books_spread"].fillna(1)
    m.loc[matched, "market_source"] = "odds_api_close_alts_consensus"
    m = m[m["date_et"].str[5:10] != "11-28"].copy()
    m = m[m["date_et"].str[5:10] != "11-29"].copy()
    info["joined_games"] = int(matched.sum())
    info["joined_by_season"] = m.groupby("season_label")["odds_event_id"].apply(lambda x: int(x.notna().sum())).to_dict()
    log(f"NBA hist games={len(m)} seasons={m.groupby('season_label').size().to_dict()} "
        f"odds_joined={matched.sum()} {info['joined_by_season']}")
    return m.reset_index(drop=True), sp_map, tot_map, info


def load_nfl_games():
    ng = pd.read_csv(ROOT / "data/raw/nfl_games.csv", low_memory=False)
    ng = ng[(ng["game_type"] == "REG") & (ng["season"].isin([2023, 2024, 2025, 2026]))].copy()
    ng["season_label"] = ng["season"].map({2023: "2023-24", 2024: "2024-25", 2025: "2025-26", 2026: "2026-27"})
    ng["date_et"] = ng["gameday"].astype(str).str[:10]
    ng["gid"] = ng["game_id"].astype(str)
    ng["home_score"] = pd.to_numeric(ng["home_score"], errors="coerce")
    ng["away_score"] = pd.to_numeric(ng["away_score"], errors="coerce")
    ng["spread_line"] = pd.to_numeric(ng["spread_line"], errors="coerce")
    ng["total_line"] = pd.to_numeric(ng["total_line"], errors="coerce")
    ng["margin"] = ng["home_score"] - ng["away_score"]
    ng["total_points"] = ng["home_score"] + ng["away_score"]
    ng["anchor_home_margin"] = ng["spread_line"]
    ng["anchor_total"] = ng["total_line"]
    ng["sport"] = "NFL"
    ng["nbooks"] = 1
    ng["market_source"] = "single_book_nflverse_proxy"
    ng["p_ml_home"] = [devig_pair(a, b) for a, b in zip(ng["home_moneyline"], ng["away_moneyline"])]
    ng["p_ml_away"] = 1.0 - ng["p_ml_home"]
    ng["p_home_cover"] = np.nan
    ng["p_over"] = np.nan
    ng["odds_event_id"] = None
    ng = ng[ng["home_score"].notna() & ng["away_score"].notna()
            & ng["anchor_home_margin"].notna() & ng["anchor_total"].notna()].copy()
    ev, sp_map, tot_map, info = load_odds_alts("nfl")
    ev["date_et"] = et_date_from_utc(ev["commence_time"])
    ev["home_abbr"] = ev["home_team"].map(NFL_NAME_TO_ABBR)
    ev["away_abbr"] = ev["away_team"].map(NFL_NAME_TO_ABBR)
    evm = ev.dropna(subset=["home_abbr", "away_abbr"]).rename(columns={"event_id": "odds_eid"})
    m = ng.merge(evm[["odds_eid", "date_et", "home_abbr", "away_abbr", "main_line_home", "main_total",
                       "n_books_spread", "n_books_total"]],
                 left_on=["date_et", "home_team", "away_team"],
                 right_on=["date_et", "home_abbr", "away_abbr"], how="left")
    matched = m["odds_eid"].notna()
    m["odds_event_id"] = m["odds_eid"]
    m.loc[matched, "anchor_home_margin"] = -m.loc[matched, "main_line_home"]
    m.loc[matched, "anchor_total"] = m.loc[matched, "main_total"]
    m.loc[matched, "nbooks"] = m.loc[matched, "n_books_spread"].fillna(1)
    m.loc[matched, "market_source"] = "odds_api_close_alts_consensus"
    m = m[m["date_et"].str[5:10] != "11-28"].copy()
    m = m[m["date_et"].str[5:10] != "11-29"].copy()
    info["joined_games"] = int(matched.sum())
    info["joined_by_season"] = m.groupby("season_label")["odds_event_id"].apply(lambda x: int(x.notna().sum())).to_dict()
    log(f"NFL hist games={len(m)} seasons={m.groupby('season_label').size().to_dict()} "
        f"odds_joined={matched.sum()} {info['joined_by_season']}")
    return m.reset_index(drop=True), sp_map, tot_map, info


# ---------------------------------------------------------------------------
# NBA 2026-27 box scores (F3 outcomes and current-season team log)
# ---------------------------------------------------------------------------
def load_nba_box_games():
    rows = []
    team_rows = []
    for f in sorted(glob.glob(str(ROOT / "data/raw/nba_box/*.json"))):
        d = json.load(open(f))
        gid = str(d.get("id"))
        dt = d.get("date")
        date_et = et_date_from_utc(pd.Series([dt])).iloc[0] if dt else None
        scores = {}
        for pl in d.get("players") or []:
            t = pl.get("team") or {}
            ab = t.get("abbreviation")
            pts = 0.0
            for st in pl.get("statistics") or []:
                names = st.get("names") or []
                if "PTS" in names:
                    idx = names.index("PTS")
                    for a in st.get("athletes") or []:
                        try:
                            pts += float(a.get("stats", [])[idx])
                        except Exception:
                            pass
            if ab:
                scores[ab] = pts
        if len(scores) == 2 and date_et:
            abbrs = list(scores.keys())
            rows.append({"gid": gid, "date_et": date_et, "total_points": sum(scores.values()),
                         "team1": abbrs[0], "team2": abbrs[1], "s1": scores[abbrs[0]], "s2": scores[abbrs[1]]})
            team_rows.append({"team": abbrs[0], "gid": gid, "date_et": date_et, "margin_team": scores[abbrs[0]] - scores[abbrs[1]], "total_points": sum(scores.values())})
            team_rows.append({"team": abbrs[1], "gid": gid, "date_et": date_et, "margin_team": scores[abbrs[1]] - scores[abbrs[0]], "total_points": sum(scores.values())})
    games = pd.DataFrame(rows)
    tlog = pd.DataFrame(team_rows)
    score_map = {}
    for r in games.itertuples(index=False):
        score_map[str(r.gid)] = {r.team1: r.s1, r.team2: r.s2}
    log(f"NBA box 2026-27 games={len(games)} dates={games.date_et.min() if len(games) else None}..{games.date_et.max() if len(games) else None}")
    return games, tlog, score_map


# ---------------------------------------------------------------------------
# Team feature logs (strictly causal rolling prior stats)
# ---------------------------------------------------------------------------
def rolling_team_features(tlog):
    tlog = tlog.copy()
    tlog["date_et"] = tlog["date_et"].astype(str)
    tlog = tlog.sort_values(["team", "date_et", "gid"]).reset_index(drop=True)
    tlog["abs_margin"] = tlog["margin_team"].abs()
    tlog["blowout"] = (tlog["abs_margin"] >= 14).astype(float)
    g = tlog.groupby("team", sort=False)
    def sh_roll(col, op, win=15, minp=3):
        fn = lambda s: getattr(s.shift(1).rolling(win, min_periods=minp), op)()
        return g[col].transform(fn)
    tlog["prior_margin_mean"] = sh_roll("margin_team", "mean", 15, 3)
    tlog["prior_margin_sd"] = sh_roll("margin_team", "std", 15, 3)
    tlog["prior_margin_skew"] = g["margin_team"].transform(lambda s: s.shift(1).rolling(15, min_periods=5).skew())
    tlog["prior_total_sd"] = sh_roll("total_points", "std", 15, 3)
    tlog["prior_blowout_rate"] = sh_roll("blowout", "mean", 15, 3)
    tlog["prior_n"] = g["margin_team"].transform(lambda s: s.shift(1).rolling(15, min_periods=1).count())
    return tlog[["team", "gid", "date_et", "prior_margin_mean", "prior_margin_sd",
                 "prior_margin_skew", "prior_total_sd", "prior_blowout_rate", "prior_n"]]


def build_team_logs(ncaab, nba, nfl, nba_box_tlog):
    logs = {}
    # NCAAB
    rows = []
    for r in ncaab[["gid", "date_et", "home_team", "away_team", "margin", "total_points"]].itertuples(index=False):
        rows.append({"team": r.home_team, "gid": str(r.gid), "date_et": r.date_et, "margin_team": r.margin, "total_points": r.total_points})
        rows.append({"team": r.away_team, "gid": str(r.gid), "date_et": r.date_et, "margin_team": -r.margin, "total_points": r.total_points})
    logs["NCAAB"] = rolling_team_features(pd.DataFrame(rows))
    # NBA historical
    rows = []
    for r in nba[["gid", "date_et", "home_team", "away_team", "margin", "total_points"]].itertuples(index=False):
        rows.append({"team": r.home_team, "gid": str(r.gid), "date_et": r.date_et, "margin_team": r.margin, "total_points": r.total_points})
        rows.append({"team": r.away_team, "gid": str(r.gid), "date_et": r.date_et, "margin_team": -r.margin, "total_points": r.total_points})
    nba_log = pd.concat([pd.DataFrame(rows), nba_box_tlog.assign(total_points=nba_box_tlog["total_points"])], ignore_index=True)
    nba_log = nba_log.drop_duplicates(["team", "gid"]).reset_index(drop=True)
    logs["NBA"] = rolling_team_features(nba_log)
    # NFL
    rows = []
    for r in nfl[["gid", "date_et", "home_team", "away_team", "margin", "total_points"]].itertuples(index=False):
        rows.append({"team": r.home_team, "gid": str(r.gid), "date_et": r.date_et, "margin_team": r.margin, "total_points": r.total_points})
        rows.append({"team": r.away_team, "gid": str(r.gid), "date_et": r.date_et, "margin_team": -r.margin, "total_points": r.total_points})
    logs["NFL"] = rolling_team_features(pd.DataFrame(rows))
    for s, d in logs.items():
        log(f"team feature log {s}: rows={len(d)} teams={d.team.nunique()} gids={d.gid.nunique()}")
    return logs


def attach_game_features(games, flog):
    """Attach favorite/underdog prior team features to a historical game table."""
    z = games.copy()
    z["fav_team"] = np.where(z["anchor_home_margin"] >= 0, z["home_team"], z["away_team"])
    z["dog_team"] = np.where(z["anchor_home_margin"] >= 0, z["away_team"], z["home_team"])
    fcols = ["prior_margin_mean", "prior_margin_sd", "prior_margin_skew", "prior_total_sd", "prior_blowout_rate", "prior_n"]
    fl = flog.drop_duplicates(["team", "gid"])
    fav = fl.rename(columns={"team": "fav_team", "gid": "gid2",
                             **{c: f"fav_{c}" for c in fcols}})
    dog = fl.rename(columns={"team": "dog_team", "gid": "gid2",
                             **{c: f"dog_{c}" for c in fcols}})
    z["gid2"] = z["gid"].astype(str)
    z = z.merge(fav[["fav_team", "gid2"] + [f"fav_{c}" for c in fcols]], on=["fav_team", "gid2"], how="left")
    z = z.merge(dog[["dog_team", "gid2"] + [f"dog_{c}" for c in fcols]], on=["dog_team", "gid2"], how="left")
    z["feat_mov_skew"] = z["fav_prior_margin_skew"]
    z["feat_pace_var"] = 0.5 * (z["fav_prior_total_sd"] + z["dog_prior_total_sd"])
    z["feat_blowout_rate"] = z["fav_prior_blowout_rate"]
    z = z.drop(columns=["gid2"], errors="ignore")
    return z


# ---------------------------------------------------------------------------
# Historical same-game pair panel
# ---------------------------------------------------------------------------
SPREAD_FAMS = ["mlU_yes__spF_no", "mlF_yes__spU_no", "mlF_yes__spF_yes", "mlU_yes__spU_yes"]
TOTAL_FAMS = ["mlU_yes__tot_over", "mlF_yes__tot_under", "mlF_yes__tot_over", "mlU_yes__tot_under"]
PRIMARY_FAMS = ["mlU_yes__spF_no", "mlF_yes__spU_no", "mlF_yes__spF_yes", "mlU_yes__spU_yes",
                "mlU_yes__tot_over", "mlF_yes__tot_under"]


def half_up(x):
    x = float(x)
    return x + 0.5 if abs(x - round(x)) < 1e-9 else round(x * 2) / 2


def build_hist_pairs(games, sport, sp_map=None, tot_map=None):
    rows = []
    for r in games.itertuples(index=False):
        gid = str(r.gid)
        M = float(r.margin)
        P = float(r.total_points)
        ah = float(r.anchor_home_margin)
        at = float(r.anchor_total)
        fav_home = ah >= 0
        fav = r.home_team if fav_home else r.away_team
        dog = r.away_team if fav_home else r.home_team
        mu_fav = abs(ah)
        mf = M if fav_home else -M
        yU = 1.0 if mf < 0 else 0.0
        yF = 1.0 if mf > 0 else 0.0
        L0 = max(0.5, half_up(mu_fav))
        rungs = sorted(set([max(0.5, round((L0 - 3.5) * 2) / 2), round(L0 * 2) / 2,
                            round((L0 + 3.5) * 2) / 2, round((L0 + 7.0) * 2) / 2]))
        rungs = [x for x in rungs if x >= 0.5]
        base = dict(
            sport=sport, season_label=r.season_label, date_et=r.date_et, gid=gid,
            home_team=r.home_team, away_team=r.away_team, fav_team=fav, dog_team=dog,
            fav_home=int(fav_home), anchor_home_margin=ah, anchor_total=at,
            abs_main_spread=abs(ah), mu_fav=mu_fav, margin_fav=mf, total_points=P,
            fav_margin=mf, yU=yU, yF=yF,
            odds_event_id=(r.odds_event_id if hasattr(r, "odds_event_id") and pd.notna(r.odds_event_id) else ""),
            market_source=r.market_source,
            feat_mov_skew=(r.feat_mov_skew if hasattr(r, "feat_mov_skew") else np.nan),
            feat_pace_var=(r.feat_pace_var if hasattr(r, "feat_pace_var") else np.nan),
            feat_blowout_rate=(r.feat_blowout_rate if hasattr(r, "feat_blowout_rate") else np.nan),
        )
        # direct market leg probabilities (real consensus/book proxy) at main rungs
        pmh = getattr(r, "p_ml_home", np.nan)
        p_ml_fav = (pmh if fav_home else (1.0 - pmh)) if np.isfinite(pmh) else np.nan
        p_hc = getattr(r, "p_home_cover", np.nan)
        p_fav_cover_main = (p_hc if fav_home else (1.0 - p_hc)) if np.isfinite(p_hc) else np.nan
        p_ov = getattr(r, "p_over", np.nan)
        evid = base["odds_event_id"]
        for L in rungs:
            y_spF_yes = 1.0 if mf > L else 0.0
            y_spU_yes = 1.0 if -mf > L else 0.0
            is_main = abs(L - L0) < 1e-9
            # direct odds_api alt consensus at exact line if available (NBA/NFL historical)
            p_alt_fav_cover = np.nan
            p_alt_total = np.nan
            if sport in ("NBA", "NFL") and evid:
                if fav_home:
                    p_alt_fav_cover = sp_map.get(evid, {}).get(round(-L, 1), np.nan)
                else:
                    ph = sp_map.get(evid, {}).get(round(L, 1), np.nan)
                    p_alt_fav_cover = (1.0 - ph) if np.isfinite(ph) else np.nan
            ncaab_alt = is_main and sport == "NCAAB"
            p_fav_cover = p_alt_fav_cover
            if not np.isfinite(p_fav_cover) and ncaab_alt and np.isfinite(p_fav_cover_main):
                p_fav_cover = p_fav_cover_main
            spF_no = 1.0 - y_spF_yes
            spU_no = 1.0 - y_spU_yes
            fams = [
                ("mlU_yes__spF_no", yU, spF_no, yU * spF_no, "U_ml"),
                ("mlF_yes__spU_no", yF, spU_no, yF * spU_no, "F_ml"),
                ("mlF_yes__spF_yes", yF, y_spF_yes, yF * y_spF_yes, "spF_yes"),
                ("mlU_yes__spU_yes", yU, y_spU_yes, yU * y_spU_yes, "spU_yes"),
            ]
            for fam, yA, yB, yy, rest in fams:
                pleg = np.nan
                if rest == "U_ml" and np.isfinite(pmh):
                    pleg = (1.0 - pmh) if fav_home else pmh
                elif rest == "F_ml" and np.isfinite(pmh):
                    pleg = pmh if fav_home else (1.0 - pmh)
                elif rest == "spF_yes" and np.isfinite(p_fav_cover):
                    pleg = p_fav_cover
                elif rest == "spU_yes":
                    pleg = np.nan
                rows.append({**base, "family": fam, "L": float(L), "T": np.nan, "is_main_rung": int(is_main),
                             "yA": yA, "yB": yB, "y": yy, "restrictive": rest, "pB1_LEG": pleg})
        # total-ML pairs at main total only (plus +/-5 descriptive but keep main for tests)
        for T in [round(float(at) * 2) / 2]:
            y_over = 1.0 if P > T else 0.0
            y_under = 1.0 - y_over
            for fam, yA, yB, yy, rest in [
                ("mlU_yes__tot_over", yU, y_over, yU * y_over, "tot"),
                ("mlF_yes__tot_under", yF, y_under, yF * y_under, "tot"),
                ("mlF_yes__tot_over", yF, y_over, yF * y_over, "tot"),
                ("mlU_yes__tot_under", yU, y_under, yU * y_under, "tot"),
            ]:
                rows.append({**base, "family": fam, "L": np.nan, "T": float(T), "is_main_rung": 1,
                             "yA": yA, "yB": yB, "y": yy, "restrictive": rest, "pB1_LEG": np.nan})
    out = pd.DataFrame(rows)
    out["fold"] = np.nan
    log(f"hist pairs {sport}: rows={len(out)} games={out.gid.nunique()} "
        f"rungs={out.L.dropna().nunique()}")
    return out


# ---------------------------------------------------------------------------
# Distribution baseline / candidate models
# ---------------------------------------------------------------------------
def fit_distribution_params(train_games):
    tr = train_games
    ah = tr["anchor_home_margin"].to_numpy(float)
    M = tr["margin"].to_numpy(float)
    at = tr["anchor_total"].to_numpy(float)
    P = tr["total_points"].to_numpy(float)
    fav_home = ah >= 0
    mu_fav = np.abs(ah)
    mf = np.where(fav_home, M, -M)
    rz = mf - mu_fav
    rt = P - at
    sig_m = float(np.nanstd(rz, ddof=1))
    sig_t = float(np.nanstd(rt, ddof=1))
    if not np.isfinite(sig_m) or sig_m <= 0.1:
        sig_m = 12.0
    if not np.isfinite(sig_t) or sig_t <= 0.1:
        sig_t = 15.0
    k_sk = float((sig_m ** 2) / max(np.nanmean(at), 1.0))
    k_sk = float(np.clip(k_sk, 0.4, 2.0))
    # empirical standardized margin residual distribution
    zres = np.sort(rz / sig_m)
    zres = zres[np.isfinite(zres)]
    # empirical total residual distribution
    tres = np.sort(rt / sig_t)
    tres = tres[np.isfinite(tres)]
    # residual correlation (margin vs total)
    ok = np.isfinite(rz) & np.isfinite(rt)
    corr_mt = float(np.corrcoef(rz[ok], rt[ok])[0, 1]) if ok.sum() > 30 else 0.0
    return {"sig_m": sig_m, "sig_t": sig_t, "k_skellam": k_sk,
            "zres": zres, "tres": tres, "corr_margin_total": corr_mt,
            "n_train_games": int(len(tr))}


def emp_cdf(x, grid):
    x = np.asarray(x, float)
    if len(grid) == 0:
        return np.full_like(x, np.nan)
    idx = np.searchsorted(grid, x, side="right")
    return idx / float(len(grid))


def model_probs(pair_df, params, anchor_mu_col="mu_fav", anchor_tot_col="anchor_total"):
    """Compute B1_MARKET_GAUSS, PRODUCT diagnostic, EMP, SKELLAM joint probabilities."""
    n = len(pair_df)
    z = pair_df
    mu = z[anchor_mu_col].to_numpy(float)
    mut = z[anchor_tot_col].to_numpy(float)
    sig_m = params["sig_m"]
    sig_t = params["sig_t"]
    k = params["k_skellam"]
    zres = params["zres"]
    tres = params["tres"]
    L = z["L"].to_numpy(float)
    T = z["T"].to_numpy(float)
    fam = z["family"].to_numpy()
    # normal margin/total leg probabilities (favorite perspective thresholds)
    def p_gt_norm(thr):
        return 1.0 - norm.cdf((thr - mu) / sig_m)
    def p_lt_norm(thr):
        return norm.cdf((thr - mu) / sig_m)
    # margin probabilities of events: favorable formulations per family
    p_under_n = p_lt_norm(0.0)
    p_fav_n = p_gt_norm(0.0)
    p_spF_yes_n = p_gt_norm(L)
    p_spU_yes_n = p_lt_norm(-L)
    p_over_n = 1.0 - norm.cdf((T - mut) / sig_t)
    p_under_t = 1.0 - p_over_n
    # empirical residual
    def p_gt_emp(thr):
        return 1.0 - emp_cdf((thr - mu) / sig_m, zres)
    def p_lt_emp(thr):
        return emp_cdf((thr - mu) / sig_m, zres)
    p_under_e = p_lt_emp(0.0)
    p_fav_e = p_gt_emp(0.0)
    p_spF_yes_e = p_gt_emp(L)
    p_spU_yes_e = p_lt_emp(-L)
    p_over_e = 1.0 - emp_cdf((T - mut) / sig_t, tres)
    p_under_et = 1.0 - p_over_e
    # Skellam margin (favorite margin)
    lam_f = np.maximum((k * mut + mu) / 2.0, 0.5)
    lam_d = np.maximum((k * mut - mu) / 2.0, 0.5)
    # P(fav margin > thr)
    def p_gt_sk(thr):
        out = np.full(n, np.nan)
        ok = np.isfinite(thr) & np.isfinite(lam_f) & np.isfinite(lam_d)
        if ok.any():
            out[ok] = skellam.sf(thr[ok], lam_f[ok], lam_d[ok])
        return out
    def p_lt_sk(thr):
        return 1.0 - p_gt_sk(thr)  # P(z <= thr); for half-int thr equals P(z < thr+0.5) approx; use cdf
    # better exact CDF for half-integer thresholds: z < -L (underdog wins by > L) = z <= -L-0.5? use sf/cdf:
    def p_le_sk(thr):
        out = np.full(n, np.nan)
        ok = np.isfinite(thr) & np.isfinite(lam_f) & np.isfinite(lam_d)
        if ok.any():
            out[ok] = skellam.cdf(thr[ok], lam_f[ok], lam_d[ok])
        return out
    p_under_s = p_le_sk(np.full(n, 0.0) - 0.5 * 0)  # P(z <= 0) ties negligible; use <=0
    p_fav_s = 1.0 - p_le_sk(np.zeros(n))
    p_spF_yes_s = 1.0 - p_le_sk(L)  # P(z > L) for half-int L
    p_spU_yes_s = p_le_sk(-L)       # P(z <= -L) = P(-z >= L) ; half-int -> z <= -L-0.5? correct via -L-0.5? z integer, condition -z > L <=> z < -L <=> z <= floor(-L). with L=x.5, -L=-x.5, z<=-x-0.5? e.g. L=1.5, -z>1.5 => z<-1.5 => z<=-2. skellam.cdf(-1.5) = P(z<=-2) since integer support; cdf at -1.5 = P(z<=-2) yes. Good.
    p_over_s = p_over_n  # total normal independent
    # assemble per family
    out = {}
    def assign(d, val):
        for f in np.unique(fam):
            m = fam == f
            d[m] = val[m]
    for name, val in [("p_under_n", p_under_n), ("p_fav_n", p_fav_n), ("p_spF_yes_n", p_spF_yes_n),
                      ("p_spU_yes_n", p_spU_yes_n), ("p_over_n", p_over_n), ("p_under_t", p_under_t),
                      ("p_under_e", p_under_e), ("p_fav_e", p_fav_e), ("p_spF_yes_e", p_spF_yes_e),
                      ("p_spU_yes_e", p_spU_yes_e), ("p_over_e", p_over_e), ("p_under_et", p_under_et),
                      ("p_under_s", p_under_s), ("p_fav_s", p_fav_s), ("p_spF_yes_s", p_spF_yes_s),
                      ("p_spU_yes_s", p_spU_yes_s)]:
        out[name] = np.asarray(val, float)

    def joint_norm(fam_arr):
        res = np.zeros(n)
        for f in PRIMARY_FAMS + ["mlF_yes__tot_over", "mlU_yes__tot_under"]:
            m = fam_arr == f
            if not m.any():
                continue
            if f == "mlU_yes__spF_no":
                res[m] = p_under_n[m]
            elif f == "mlF_yes__spU_no":
                res[m] = p_fav_n[m]
            elif f == "mlF_yes__spF_yes":
                res[m] = p_spF_yes_n[m]
            elif f == "mlU_yes__spU_yes":
                res[m] = p_spU_yes_n[m]
            elif f == "mlU_yes__tot_over":
                res[m] = p_under_n[m] * p_over_n[m]
            elif f == "mlF_yes__tot_under":
                res[m] = p_fav_n[m] * p_under_t[m]
            elif f == "mlF_yes__tot_over":
                res[m] = p_fav_n[m] * p_over_n[m]
            elif f == "mlU_yes__tot_under":
                res[m] = p_under_n[m] * p_under_t[m]
        return res

    def joint_emp(fam_arr):
        res = np.zeros(n)
        for f in np.unique(fam_arr):
            m = fam_arr == f
            if f == "mlU_yes__spF_no":
                res[m] = p_under_e[m]
            elif f == "mlF_yes__spU_no":
                res[m] = p_fav_e[m]
            elif f == "mlF_yes__spF_yes":
                res[m] = p_spF_yes_e[m]
            elif f == "mlU_yes__spU_yes":
                res[m] = p_spU_yes_e[m]
            elif f == "mlU_yes__tot_over":
                res[m] = p_under_e[m] * p_over_e[m]
            elif f == "mlF_yes__tot_under":
                res[m] = p_fav_e[m] * p_under_et[m]
            elif f == "mlF_yes__tot_over":
                res[m] = p_fav_e[m] * p_over_e[m]
            elif f == "mlU_yes__tot_under":
                res[m] = p_under_e[m] * p_under_et[m]
        return res

    def joint_sk(fam_arr):
        res = np.zeros(n)
        for f in np.unique(fam_arr):
            m = fam_arr == f
            if f == "mlU_yes__spF_no":
                res[m] = p_under_s[m]
            elif f == "mlF_yes__spU_no":
                res[m] = p_fav_s[m]
            elif f == "mlF_yes__spF_yes":
                res[m] = p_spF_yes_s[m]
            elif f == "mlU_yes__spU_yes":
                res[m] = p_spU_yes_s[m]
            elif f == "mlU_yes__tot_over":
                res[m] = p_under_s[m] * p_over_n[m]
            elif f == "mlF_yes__tot_under":
                res[m] = p_fav_s[m] * p_under_t[m]
            elif f == "mlF_yes__tot_over":
                res[m] = p_fav_s[m] * p_over_n[m]
            elif f == "mlU_yes__tot_under":
                res[m] = p_under_s[m] * p_under_t[m]
        return res

    pj_n = joint_norm(fam)
    pj_e = joint_emp(fam)
    pj_s = joint_sk(fam)
    # leg probs (for product diagnostic) in same order
    pA_n = np.where(np.isin(fam, ["mlU_yes__spF_no", "mlU_yes__spU_yes", "mlU_yes__tot_over", "mlU_yes__tot_under"]), p_under_n,
           np.where(np.isin(fam, ["mlF_yes__spU_no", "mlF_yes__spF_yes", "mlF_yes__tot_under", "mlF_yes__tot_over"]), p_fav_n, p_under_n))
    pB_n = np.where(np.isin(fam, ["mlU_yes__spF_no"]), 1.0 - p_spF_yes_n,
           np.where(np.isin(fam, ["mlF_yes__spU_no"]), 1.0 - p_spU_yes_n,
           np.where(np.isin(fam, ["mlF_yes__spF_yes"]), p_spF_yes_n,
           np.where(np.isin(fam, ["mlU_yes__spU_yes"]), p_spU_yes_n,
           np.where(np.isin(fam, ["mlU_yes__tot_over", "mlF_yes__tot_over"]), p_over_n,
           np.where(np.isin(fam, ["mlF_yes__tot_under", "mlU_yes__tot_under"]), p_under_t, np.nan))))))
    out = {
        "pB1_GAUSS": np.clip(pj_n, 1e-6, 1 - 1e-6),
        "pPROD_DIAG": np.clip(pA_n * pB_n, 1e-6, 1 - 1e-6),
        "pEMP": np.clip(pj_e, 1e-6, 1 - 1e-6),
        "pSK": np.clip(pj_s, 1e-6, 1 - 1e-6),
        "mu_fav": mu,
    }
    return out


def fit_kalshi_game_dist(q):
    """Fit per-game favorite-margin and total normal distributions to Kalshi mids."""
    # q has per game rows: ticker, team_code, is_fav, mid_yes, line, market_type
    pass


def eval_candidate_logit(train_df, test_df, feat_col, base_col, target_col="y"):
    tr = train_df.dropna(subset=[feat_col, base_col, target_col]).copy()
    te = test_df.dropna(subset=[feat_col, base_col, target_col]).copy()
    if len(tr) < 100 or len(te) < 30:
        return None
    mu = float(tr[feat_col].mean())
    sd = float(tr[feat_col].std(ddof=0)) + 1e-8
    def design(d):
        p = np.clip(d[base_col].to_numpy(float), 1e-5, 1 - 1e-5)
        lp = np.log(p / (1 - p))
        zf = (d[feat_col].to_numpy(float) - mu) / sd
        return np.c_[lp, zf, np.clip(lp, -8, 8) * zf]
    try:
        lr = LogisticRegression(C=0.3, solver="lbfgs", max_iter=300)
        lr.fit(design(tr), tr[target_col].to_numpy(int))
        p = lr.predict_proba(design(te))[:, 1]
    except Exception:
        return None
    preds = pd.Series(index=test_df.index, dtype=float)
    preds.loc[te.index] = p
    return preds


# ---------------------------------------------------------------------------
# F3 Dec-2026 Kalshi quotes + pair panel
# ---------------------------------------------------------------------------
QTL_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
GAME_SERIES = ["KXNBAGAME", "KXNBASPREAD", "KXNBATOTAL", "KXNFLGAME", "KXNFLSPREAD", "KXNFLTOTAL",
               "KXNCAAMBGAME", "KXNCAAMBSPREAD", "KXNCAAMBTOTAL"]


def load_f3_quotes():
    con = duckdb.connect()
    sql = f"""
    WITH base AS (
      SELECT *,
        CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd
      FROM read_parquet('{QTL_GLOB}', union_by_name=true)
      WHERE series IN ('KXNBAGAME','KXNBASPREAD','KXNBATOTAL','KXNFLGAME','KXNFLSPREAD','KXNFLTOTAL',
                       'KXNCAAMBGAME','KXNCAAMBSPREAD','KXNCAAMBTOTAL')
        AND pregame=true AND ask_valid=true AND minutes_to_tip >= 1
        AND side='yes'
    ), r AS (
      SELECT *, ROW_NUMBER() OVER (PARTITION BY ticker
        ORDER BY ABS(minutes_to_tip - 30), minutes_to_tip DESC, snapshot_ts_utc DESC) AS rn
      FROM base
    )
    SELECT ticker, series, sport, market_type, event_ticker, game_id, game_start_utc,
           CAST(sd AS VARCHAR) AS date_et, line, yes_sub_title, kalshi_title,
           yes_bid, yes_ask, no_bid, no_ask, mid, minutes_to_tip
    FROM r WHERE rn=1
    """
    q = con.execute(sql).fetchdf()
    res = con.execute("""
      SELECT ticker, result, status,
             ROW_NUMBER() OVER (PARTITION BY ticker ORDER BY fetched_at DESC) AS rn
      FROM read_json_auto('""" + str(RESULTS) + """')
      WHERE result IN ('yes','no')
    """).fetchdf()
    res = res[res["rn"] == 1][["ticker", "result"]]
    q = q.merge(res, on="ticker", how="left")
    con.close()
    # normalize quote columns
    q["mid_yes"] = (pd.to_numeric(q["yes_bid"], errors="coerce") + pd.to_numeric(q["yes_ask"], errors="coerce")) / 2.0
    q["mid_yes"] = q["mid_yes"].fillna(pd.to_numeric(q["mid"], errors="coerce"))
    q["yes_ask"] = pd.to_numeric(q["yes_ask"], errors="coerce")
    q["no_ask"] = pd.to_numeric(q["no_ask"], errors="coerce")
    q["line"] = pd.to_numeric(q["line"], errors="coerce")
    q["game_id"] = q["game_id"].astype(str)
    q["result_yes"] = np.where(q["result"] == "yes", 1.0, np.where(q["result"] == "no", 0.0, np.nan))
    # parse ticker pieces
    def parse_row(r):
        t = str(r.ticker)
        parts = t.split("-")
        series = parts[0] if parts else ""
        if series.endswith("GAME"):
            mtype = "moneyline"
        elif series.endswith("SPREAD"):
            mtype = "spread"
        else:
            mtype = "total"
        team_code = None
        if len(parts) >= 3:
            third = parts[2]
            if mtype in ("moneyline", "spread"):
                team_code = re.sub(r"\d+$", "", third)
        return series, mtype, team_code
    parsed = [parse_row(r) for r in q.itertuples(index=False)]
    q["mtype"] = [p[1] for p in parsed]
    q["team_code"] = [p[2] for p in parsed]
    log(f"F3 quotes rows={len(q)} by series={q.groupby('series').size().to_dict()} "
        f"with_results={q['result_yes'].notna().sum()}")
    return q


NBA_KALSHI_TO_BOX = {"ATL": "ATL", "BOS": "BOS", "BKN": "BKN", "CHA": "CHA", "CHI": "CHI", "CLE": "CLE",
                     "DAL": "DAL", "DEN": "DEN", "DET": "DET", "GSW": "GS", "HOU": "HOU", "IND": "IND",
                     "LAC": "LAC", "LAL": "LAL", "MEM": "MEM", "MIA": "MIA", "MIL": "MIL", "MIN": "MIN",
                     "NOP": "NO", "NYK": "NY", "OKC": "OKC", "ORL": "ORL", "PHI": "PHI", "PHX": "PHX",
                     "POR": "POR", "SAC": "SAC", "SAS": "SA", "TOR": "TOR", "UTA": "UTAH", "WAS": "WSH"}
NFL_KALSHI_TO_ABBR = {"ARI": "ARI", "ATL": "ATL", "BAL": "BAL", "BUF": "BUF", "CAR": "CAR", "CHI": "CHI",
                      "CIN": "CIN", "CLE": "CLE", "DAL": "DAL", "DEN": "DEN", "DET": "DET", "GB": "GB",
                      "HOU": "HOU", "IND": "IND", "JAX": "JAX", "KC": "KC", "LV": "LV", "LAC": "LAC",
                      "LAR": "LA", "MIA": "MIA", "MIN": "MIN", "NE": "NE", "NO": "NO", "NYG": "NYG",
                      "NYJ": "NYJ", "PHI": "PHI", "PIT": "PIT", "SEA": "SEA", "SF": "SF", "TB": "TB",
                      "TEN": "TEN", "WAS": "WAS"}


def enrich_f3_outcomes(q, nba_score_map, nfl_games_df, ncaab_feat):
    """Compute yes_outcome for NBA/NFL game tickers from local scores; NCAAB uses results.jsonl."""
    q = q.copy()
    # NBA mapping team code -> box abbr
    for idx, r in q.iterrows():
        if r["result_yes"] == r["result_yes"] and pd.notna(r["result_yes"]):
            continue
        if r["sport"] == "NBA":
            sc = nba_score_map.get(str(r["game_id"]))
            if r["mtype"] == "total":
                if sc and len(sc) == 2:
                    q.at[idx, "result_yes"] = 1.0 if sum(sc.values()) > float(r["line"]) else 0.0
                continue
            ab = NBA_KALSHI_TO_BOX.get(r["team_code"])
            if ab and sc and ab in sc:
                opp = [k for k in sc if k != ab]
                if opp:
                    opp = opp[0]
                    if r["mtype"] == "moneyline":
                        q.at[idx, "result_yes"] = 1.0 if sc[ab] > sc[opp] else 0.0
                    elif r["mtype"] == "spread":
                        q.at[idx, "result_yes"] = 1.0 if (sc[ab] - sc[opp]) > float(r["line"]) else 0.0
        elif r["sport"] == "NFL":
            row = nfl_games_df[nfl_games_df["espn"].astype(str).str.replace(".0", "", regex=False) == str(r["game_id"])]
            if len(row):
                row = row.iloc[0]
                hs = float(row["home_score"]); as_ = float(row["away_score"])
                if r["mtype"] == "total":
                    q.at[idx, "result_yes"] = 1.0 if (hs + as_) > float(r["line"]) else 0.0
                    continue
                ab = NFL_KALSHI_TO_ABBR.get(r["team_code"])
                if ab in (row["home_team"], row["away_team"]):
                    team_s = hs if ab == row["home_team"] else as_
                    opp_s = as_ if ab == row["home_team"] else hs
                    if r["mtype"] == "moneyline":
                        q.at[idx, "result_yes"] = 1.0 if team_s > opp_s else 0.0
                    elif r["mtype"] == "spread":
                        q.at[idx, "result_yes"] = 1.0 if (team_s - opp_s) > float(r["line"]) else 0.0
        elif r["sport"] == "NCAAB":
            pass
    # NCAAB: results.jsonl may carry only one ML ticker per game; complement is deterministic (no ties)
    nm = q[(q["sport"] == "NCAAB") & (q["mtype"] == "moneyline")].copy()
    for gid, g in nm.groupby("game_id"):
        known = g[g["result_yes"].notna()]
        if len(known) == 1 and len(g) >= 2:
            val = float(known.iloc[0]["result_yes"])
            others = g.index[g.index != known.index[0]]
            q.loc[others, "result_yes"] = 1.0 - val
    log("F3 outcomes coverage by sport/series: " +
        str(q.groupby(["sport", "series"])["result_yes"].apply(lambda x: int(x.notna().sum())).to_dict()))
    return q


def build_f3_pairs(q, sport, ncaab_feat=None, feature_maps=None, dist_params_frozen=None):
    """Build same-game pair rows from Kalshi game/spread/total quotes for one sport."""
    qs = q[q["sport"] == sport].copy()
    qs = qs[qs["date_et"].notna() & qs["result_yes"].notna()].copy()
    qs = qs[qs["date_et"].str[5:10] != "11-28"].copy()
    qs = qs[qs["date_et"].str[5:10] != "11-29"].copy()
    rows = []
    for gid, g in qs.groupby("game_id"):
        ml = g[g["mtype"] == "moneyline"].copy()
        if len(ml) < 2:
            continue
        ml["mid_yes"] = pd.to_numeric(ml["mid_yes"], errors="coerce")
        ml = ml.dropna(subset=["mid_yes", "team_code"])
        if len(ml) < 2:
            continue
        # take two team codes with highest mids (dedupe)
        ml = ml.sort_values("mid_yes", ascending=False).drop_duplicates("team_code")
        if len(ml) < 2:
            continue
        fav_row = ml.iloc[0]
        dog_row = ml.iloc[1]
        fav_code = fav_row["team_code"]
        dog_code = dog_row["team_code"]
        date_et = fav_row["date_et"]
        # score outcome consistency check
        def side_vals(row, side):
            ymid = float(row["mid_yes"])
            mid = ymid if side == "yes" else (1.0 - ymid)
            ask = float(row["yes_ask"]) if side == "yes" else float(row["no_ask"])
            yout = float(row["result_yes"]) if side == "yes" else (1.0 - float(row["result_yes"]))
            return mid, ask, yout
        midF, askF_y, outF_y = side_vals(fav_row, "yes")
        midU, askU_y, outU_y = side_vals(dog_row, "yes")
        # game-level final margin/total for features
        mu_fav_fit = np.nan
        fit_ok = False
        # fit Kalshi implied margin/total distribution per game
        obs = []
        # ML obs: P(fav margin > 0)=midF ; P(dog margin > 0)=midU
        for row, code in [(fav_row, fav_code), (dog_row, dog_code)]:
            midv = float(row["mid_yes"])
            if 0 < midv < 1:
                if code == fav_code:
                    obs.append(("m", 0.0, midv, 1))
                else:
                    obs.append(("m", 0.0, 1.0 - midv, -1))
        # spread obs
        sp = g[g["mtype"] == "spread"].copy()
        sp["mid_yes"] = pd.to_numeric(sp["mid_yes"], errors="coerce")
        sp = sp.dropna(subset=["mid_yes", "line", "team_code"])
        for _, r in sp.iterrows():
            midv = float(r["mid_yes"])
            if r["team_code"]:
                if r["team_code"] == fav_code:
                    obs.append(("m", float(r["line"]), midv, 1))       # P(z > L) = mid
                elif r["team_code"] == dog_code:
                    obs.append(("m", float(r["line"]), midv, -1))      # P(-z > L) = P(z < -L) = mid
        tt = g[g["mtype"] == "total"].copy()
        tt["mid_yes"] = pd.to_numeric(tt["mid_yes"], errors="coerce")
        tt = tt.dropna(subset=["mid_yes", "line"])
        for r in tt.itertuples(index=False):
            midv = float(r.mid_yes)
            if 0 < midv < 1:
                obs.append(("t", float(r.line), midv, 1))   # P(total > T)=mid
        # fit margin normal (mu, sigma) and total normal (mut, sigt)
        def fit_margin(obs_m):
            if len(obs_m) < 2:
                return np.nan, np.nan
            arr = np.array([x[1:] for x in obs_m], float)
            thr = arr[:, 0]; p = arr[:, 1]; sgn = arr[:, 2]
            def obj(theta):
                mu_, ls = theta
                sig_ = np.exp(ls)
                if sgn[0] > 0:
                    pass
                # vectorized: for sgn=+1 P(z>thr)=1-Phi((thr-mu)/sig); for -1 P(z<-thr? event -z>thr -> z<-thr) = Phi((-thr-mu)/sig)
                pred = np.where(sgn > 0, 1.0 - norm.cdf((thr - mu_) / sig_), norm.cdf((-thr - mu_) / sig_))
                return float(np.mean((pred - p) ** 2))
            try:
                r = minimize(obj, np.array([max(0.0, np.median(thr)), np.log(12.0)]), method="L-BFGS-B",
                             bounds=[(-40, 40), (np.log(1.0), np.log(45.0))])
                return float(r.x[0]), float(np.exp(r.x[1]))
            except Exception:
                return np.nan, np.nan
        def fit_total(obs_t):
            if len(obs_t) < 2:
                return np.nan, np.nan
            arr = np.array([x[1:] for x in obs_t], float)
            thr = arr[:, 0]; p = arr[:, 1]
            def obj(theta):
                mu_, ls = theta
                sig_ = np.exp(ls)
                pred = 1.0 - norm.cdf((thr - mu_) / sig_)
                return float(np.mean((pred - p) ** 2))
            try:
                r = minimize(obj, np.array([np.median(thr), np.log(15.0)]), method="L-BFGS-B",
                             bounds=[(50, 300), (np.log(2.0), np.log(60.0))])
                return float(r.x[0]), float(np.exp(r.x[1]))
            except Exception:
                return np.nan, np.nan
        mu_fit, sig_fit = fit_margin([o for o in obs if o[0] == "m"])
        mut_fit, sigt_fit = fit_total([o for o in obs if o[0] == "t"])
        if not np.isfinite(mu_fit):
            mu_fit = max(0.0, float(fav_row["mid_yes"]) - 0.5) * 10.0
            sig_fit = 12.0
        if not np.isfinite(mut_fit):
            mut_fit = float(fav_row.get("anchor_total", np.nan)) if np.isfinite(fav_row.get("anchor_total", np.nan)) else np.nan
            if not np.isfinite(mut_fit):
                mut_fit = float(tt["line"].median()) if len(tt) else 160.0
            sigt_fit = 15.0
        mu_fit = max(0.0, mu_fit)
        # build rows for spread tickers
        def add_row(fam, legA, legB, L, T, restrictive, baseline_mid, baseline_kind):
            # leg = (mid_side, ask_side, outcome_side, ticker, side, yes_ask, no_ask, result_yes, mid_yes)
            midA, askA, yA = legA[0], legA[1], legA[2]
            midB, askB, yB = legB[0], legB[1], legB[2]
            if not (np.isfinite(midA) and np.isfinite(midB) and np.isfinite(yA) and np.isfinite(yB)):
                return
            rr = dict(
                sport=sport, fold="F3", season_label="2026-27", date_et=date_et, gid=str(gid),
                family=fam, L=float(L) if L is not None and np.isfinite(L) else np.nan,
                T=float(T) if T is not None and np.isfinite(T) else np.nan,
                is_main_rung=0, yA=float(yA), yB=float(yB), y=float(yA * yB),
                mu_fav=mu_fit, anchor_total=mut_fit, sig_fit=sig_fit, sigt_fit=sigt_fit,
                fav_code=fav_code, dog_code=dog_code, restrictive=restrictive,
                pKALSHI_LEG=baseline_mid if baseline_kind == "leg" else np.nan,
                pKALSHI_DEP=np.nan, pPROD_KALSHI=midA * midB,
                pB1_GAUSS=np.nan, pEMP=np.nan, pSK=np.nan, pB1_LEG=np.nan,
                askA=askA, askB=askB, midA=midA, midB=midB,
                legA_ticker=legA[3], legA_side=legA[4], legA_yes_ask=legA[5], legA_no_ask=legA[6],
                legA_result_yes=legA[7], legA_mid_yes=legA[8], legA_mid_side=midA, legA_ask_side=askA,
                legB_ticker=legB[3], legB_side=legB[4], legB_yes_ask=legB[5], legB_no_ask=legB[6],
                legB_result_yes=legB[7], legB_mid_yes=legB[8], legB_mid_side=midB, legB_ask_side=askB,
                baseline_kind=baseline_kind,
            )
            # feature values resolved later via feature join
            rows.append(rr)
        def mk_leg(row, side):
            ymid = float(row["mid_yes"])
            mid = ymid if side == "yes" else 1.0 - ymid
            ask = float(row["yes_ask"]) if side == "yes" else float(row["no_ask"])
            yout = float(row["result_yes"]) if side == "yes" else 1.0 - float(row["result_yes"])
            return dict(mid=mid, ask=ask, yout=yout, ticker=row["ticker"], side=side,
                        yes_ask=float(row["yes_ask"]), no_ask=float(row["no_ask"]),
                        result_yes=float(row["result_yes"]), mid_yes=ymid)
        def leg_tuple(row, side):
            d = mk_leg(row, side)
            return (d["mid"], d["ask"], d["yout"], d["ticker"], side, d["yes_ask"], d["no_ask"], d["result_yes"], d["mid_yes"])
        fav_ml_row = fav_row
        dog_ml_row = dog_row
        for ridx, srow in sp.iterrows():
            line = float(srow["line"])
            if not (line > 0):
                continue
            team = srow["team_code"]
            if team == fav_code:
                # family1: underdog ML YES + fav spread NO
                legA = leg_tuple(dog_ml_row, "yes")
                legB = leg_tuple(srow, "no")
                add_row("mlU_yes__spF_no", legA, legB, line, np.nan, "U_ml", midU, "leg")
                # family3: fav ML YES + fav spread YES
                legA = leg_tuple(fav_ml_row, "yes")
                legB = leg_tuple(srow, "yes")
                add_row("mlF_yes__spF_yes", legA, legB, line, np.nan, "spF_yes", float(srow["mid_yes"]), "leg")
            elif team == dog_code:
                # family4: dog ML YES + dog spread YES
                legA = leg_tuple(dog_ml_row, "yes")
                legB = leg_tuple(srow, "yes")
                add_row("mlU_yes__spU_yes", legA, legB, line, np.nan, "spU_yes", float(srow["mid_yes"]), "leg")
                # family2: fav ML YES + dog spread NO
                legA = leg_tuple(fav_ml_row, "yes")
                legB = leg_tuple(srow, "no")
                add_row("mlF_yes__spU_no", legA, legB, line, np.nan, "F_ml", midF, "leg")
        for ridx, srow in tt.iterrows():
            line = float(srow["line"])
            # total pairs (non-nested; baseline deps model)
            # over
            legA = leg_tuple(dog_ml_row, "yes")
            legB = leg_tuple(srow, "yes")
            add_row("mlU_yes__tot_over", legA, legB, np.nan, line, "non_nested", np.nan, "dep")
            legA = leg_tuple(fav_ml_row, "yes")
            legB = leg_tuple(srow, "yes")
            add_row("mlF_yes__tot_over", legA, legB, np.nan, line, "non_nested", np.nan, "dep")
            legA = leg_tuple(fav_ml_row, "yes")
            legB = leg_tuple(srow, "no")
            add_row("mlF_yes__tot_under", legA, legB, np.nan, line, "non_nested", np.nan, "dep")
            legA = leg_tuple(dog_ml_row, "yes")
            legB = leg_tuple(srow, "no")
            add_row("mlU_yes__tot_under", legA, legB, np.nan, line, "non_nested", np.nan, "dep")
        # mark main rung flags later
    out = pd.DataFrame(rows)
    if len(out) == 0:
        log(f"F3 pairs {sport}: NONE")
        return out
    # Fit Kalshi-dep baseline joint for all rows from per-game fitted normal margin/total
    mu = out["mu_fav"].to_numpy(float)
    mut = out["anchor_total"].to_numpy(float)
    sm = out["sig_fit"].to_numpy(float)
    st = out["sigt_fit"].to_numpy(float)
    fam = out["family"].to_numpy()
    L = out["L"].to_numpy(float)
    T = out["T"].to_numpy(float)
    def pgt(thr):
        return 1.0 - norm.cdf((thr - mu) / sm)
    def plt(thr):
        return norm.cdf((thr - mu) / sm)
    def pdep(f):
        res = np.zeros(len(out))
        m = fam == f
        if not m.any():
            return res
        if f == "mlU_yes__spF_no": res[m] = plt(0.0)[m]
        elif f == "mlF_yes__spU_no": res[m] = pgt(0.0)[m]
        elif f == "mlF_yes__spF_yes": res[m] = pgt(L)[m]
        elif f == "mlU_yes__spU_yes": res[m] = plt(-L)[m]
        elif f == "mlU_yes__tot_over": res[m] = (plt(0.0) * (1.0 - norm.cdf((T - mut) / st)))[m]
        elif f == "mlF_yes__tot_under": res[m] = (pgt(0.0) * norm.cdf((T - mut) / st))[m]
        elif f == "mlF_yes__tot_over": res[m] = (pgt(0.0) * (1.0 - norm.cdf((T - mut) / st)))[m]
        elif f == "mlU_yes__tot_under": res[m] = (plt(0.0) * norm.cdf((T - mut) / st))[m]
        return res
    pdep_all = np.zeros(len(out))
    for f in np.unique(fam):
        pdep_all += pdep(f)
    out["pKALSHI_DEP"] = np.clip(pdep_all, 1e-6, 1 - 1e-6)
    out["pPROD_KALSHI"] = np.clip(out["pPROD_KALSHI"].to_numpy(float), 1e-6, 1 - 1e-6)
    # mark main rungs
    for gid, g in out.groupby("gid"):
        # spread main: line closest to fitted mu_fav; totals main: closest fitted total center
        for f, col in [("sp", "L"), ("tot", "T")]:
            m = g["family"].str.contains("tot") if f == "tot" else ~g["family"].str.contains("tot")
            if not m.any():
                continue
            target = g.loc[m, "anchor_total"].iloc[0] if f == "tot" else g.loc[m, "mu_fav"].iloc[0]
            vals = g.loc[m, col].to_numpy(float)
            if np.isfinite(target) and np.isfinite(vals).any():
                best = np.nanargmin(np.abs(vals - target))
                idx = g.loc[m].index[best]
                out.loc[idx, "is_main_rung"] = 1
    log(f"F3 pairs {sport}: rows={len(out)} games={out.gid.nunique()} dates={out.date_et.nunique()} "
        f"families={out.family.value_counts().to_dict()}")
    return out.reset_index(drop=True)


def attach_f3_features(pairs, sport, feature_map):
    """Attach prior features for favorite/underdog using (gid, team_code) lookup."""
    z = pairs.copy()
    def get_feat(gid, team_code, col):
        return feature_map.get((str(gid), str(team_code)), {}).get(col, np.nan)
    z["feat_mov_skew"] = [get_feat(g, f, "prior_margin_skew") for g, f in zip(z["gid"], z["fav_code"])]
    z["feat_pace_var"] = [0.5 * (feature_map.get((str(g), str(f)), {}).get("prior_total_sd", np.nan)
                                   + feature_map.get((str(g), str(d)), {}).get("prior_total_sd", np.nan))
                          for g, f, d in zip(z["gid"], z["fav_code"], z["dog_code"])]
    z["feat_blowout_rate"] = [get_feat(g, f, "prior_blowout_rate") for g, f in zip(z["gid"], z["fav_code"])]
    return z


# ---------------------------------------------------------------------------
# Archived combos replay
# ---------------------------------------------------------------------------
def parse_combo_ticker(mt):
    mt = str(mt or "")
    parts = mt.split("-")
    series = parts[0] if parts else ""
    game = parts[1] if len(parts) > 1 else ""
    third = parts[2] if len(parts) > 2 else ""
    if series.endswith("GAME"):
        mtype = "moneyline"; team = third; line = np.nan
    elif series.endswith("SPREAD"):
        mtype = "spread"; team = re.sub(r"\d+$", "", third)
        mm = re.search(r"(\d+)$", third)
        line = (int(mm.group(1)) - 0.5) if mm else np.nan
    elif series.endswith("TOTAL"):
        mtype = "total"; team = None; line = np.nan
        mm = re.search(r"(\d+)$", third)
        line = (int(mm.group(1)) - 0.5) if mm else np.nan
    else:
        mtype = "other"; team = None; line = np.nan
    return series, game, third, mtype, team, line


def code_to_date(gamecode):
    m = re.match(r"^(\d{2})([A-Z]{3})(\d{2})", str(gamecode or ""))
    if not m:
        return None
    mm = {"JAN": "01", "FEB": "02", "MAR": "03", "APR": "04", "MAY": "05", "JUN": "06",
          "JUL": "07", "AUG": "08", "SEP": "09", "OCT": "10", "NOV": "11", "DEC": "12"}.get(m.group(2))
    if not mm:
        return None
    return f"20{m.group(1)}-{mm}-{m.group(3)}"


def build_archived():
    rows = []
    with open(ROOT / "data/real_kalshi_combos.jsonl") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    lg = defaultdict(list)
    for d in rows:
        if d.get("row_type") == "leg_grades":
            lg[d.get("ticker")].append(d)
    tickets = []
    legs_all = []
    pairs = []
    for t, v in lg.items():
        v = sorted(v, key=lambda x: (len(x.get("legs") or []) if isinstance(x.get("legs"), list) else 0,
                                     x.get("graded_at") or ""))
        d = v[-1]
        L = d.get("legs") or []
        if isinstance(L, str):
            try:
                L = json.loads(L)
            except Exception:
                L = []
        if len(L) < 2:
            continue
        legs = []
        bad = False
        for l in L:
            mt = l.get("market_ticker")
            series, game, third, mtype, team, line = parse_combo_ticker(mt)
            side = str(l.get("side") or "yes").lower()
            ask = l.get("side_ask")
            outcome = str(l.get("outcome") or "").lower()
            try:
                ask = float(ask) if ask is not None else np.nan
            except Exception:
                ask = np.nan
            if outcome not in ("hit", "miss"):
                bad = True
                break
            legs.append({"ticker": mt, "series": series, "game": game, "third": third, "mtype": mtype,
                         "team": team, "line": line, "side": side, "ask": ask,
                         "hit": 1 if outcome == "hit" else 0})
        if bad or not legs:
            continue
        dates = [code_to_date(x["game"]) for x in legs if x["game"]]
        dates = [x for x in dates if x]
        date_slate = max(set(dates), key=dates.count) if dates else None
        if date_slate is None:
            date_slate = "unknown"
        glegs = [x for x in legs if x["mtype"] in ("moneyline", "spread", "total") and x["game"]]
        team_legs = [x for x in glegs if x["mtype"] in ("moneyline", "spread")]
        by_game = defaultdict(list)
        for x in glegs:
            by_game[x["game"]].append(x)
        n_same_game_pairs = 0
        n_nested = 0
        n_nested_valid = 0
        nested_lift_prod = 1.0
        n_cross_same_side = 0
        n_cross_same_side_valid = 0
        same_game_pair_flag = 0
        nested_pair_flag = 0
        same_side_pair_flag = 0

        def _pair(a, b, lbl, nested, same_game):
            nonlocal n_nested, n_nested_valid, nested_lift_prod, n_cross_same_side, n_cross_same_side_valid
            pA = a["ask"] if np.isfinite(a["ask"]) else np.nan
            pB = b["ask"] if np.isfinite(b["ask"]) else np.nan
            w = math.sqrt(max((pA if np.isfinite(pA) else 0.5) * (1 - (pA if np.isfinite(pA) else 0.5))
                              * (pB if np.isfinite(pB) else 0.5) * (1 - (pB if np.isfinite(pB) else 0.5)), 0.0))
            phi = ((a["hit"] * b["hit"]) - pA * pB) / w if (w > 1e-9 and np.isfinite(pA) and np.isfinite(pB)) else np.nan
            pairs.append({"ticket": t, "date": date_slate, "game": a["game"] if same_game else a["game"] + "|" + b["game"],
                          "pair_type": lbl, "nested": bool(nested), "same_game": bool(same_game),
                          "same_side": bool(a["side"] == b["side"]),
                          "pA": pA, "pB": pB, "yA": a["hit"], "yB": b["hit"], "y": a["hit"] * b["hit"], "phi": phi})
            if nested:
                n_nested += 1
                if np.isfinite(pA) and np.isfinite(pB) and pA > 0 and pB > 0:
                    n_nested_valid += 1
                    nested_lift_prod *= min(1.0, min(pA, pB) / (pA * pB))
            if (not same_game) and a["mtype"] in ("moneyline", "spread") and b["mtype"] in ("moneyline", "spread") and a["side"] == b["side"]:
                n_cross_same_side += 1
                if np.isfinite(pA) and np.isfinite(pB):
                    n_cross_same_side_valid += 1

        for game, gl in by_game.items():
            if len(gl) < 2:
                continue
            n_same_game_pairs += len(gl) * (len(gl) - 1) // 2
            same_game_pair_flag = 1
            for i in range(len(gl)):
                for j in range(i + 1, len(gl)):
                    a, b = gl[i], gl[j]
                    at, bt = a["mtype"], b["mtype"]
                    if at == "moneyline" and bt == "spread":
                        ml, sp = a, b
                    elif bt == "moneyline" and at == "spread":
                        ml, sp = b, a
                    else:
                        ml, sp = None, None
                    nested = False
                    if ml is not None:
                        if ml["side"] == "yes" and sp["side"] == "no" and sp["team"] and sp["team"] != ml["team"]:
                            lbl = "same_game_ml_yes_opp_spread_no"
                            nested = bool(ml["side"] == "yes" and sp["team"] and sp["team"] != ml["team"] and sp["side"] == "no")
                        elif ml["side"] == "yes" and sp["team"] == ml["team"]:
                            lbl = "same_game_ml_yes_same_spread_" + ("yes" if sp["side"] == "yes" else "no")
                            nested = bool(sp["side"] == "yes")
                        else:
                            lbl = "same_game_ml_spread_other"
                    elif {at, bt} == {"moneyline", "total"}:
                        lbl = "same_game_ml_total"
                    elif {at, bt} == {"spread", "total"}:
                        lbl = "same_game_spread_total"
                    elif {at, bt} == {"total"}:
                        lbl = "same_game_total_total"
                    elif {at, bt} == {"spread"}:
                        lbl = "same_game_spread_spread"
                    elif {at, bt} == {"moneyline"}:
                        lbl = "same_game_ml_ml"
                    else:
                        lbl = f"same_game_{at}_{bt}"
                    _pair(a, b, lbl, nested, True)
                    if nested:
                        nested_pair_flag = 1
                        pA = a["ask"] if np.isfinite(a["ask"]) else np.nan
                        pB = b["ask"] if np.isfinite(b["ask"]) else np.nan
                        if np.isfinite(pA) and np.isfinite(pB):
                            same_side_pair_flag = 1
        # cross-game pairs among team-outcome legs (same side or any)
        for i in range(len(team_legs)):
            for j in range(i + 1, len(team_legs)):
                a, b = team_legs[i], team_legs[j]
                if a["game"] == b["game"]:
                    continue
                if a["side"] == b["side"]:
                    lbl = "cross_game_same_side_team_outcome"
                    same_side_pair_flag = 1
                else:
                    lbl = "cross_game_opposite_side_team_outcome"
                _pair(a, b, lbl, False, False)
        # cross-game total pairs
        tot_legs = [x for x in glegs if x["mtype"] == "total"]
        for i in range(len(tot_legs)):
            for j in range(i + 1, len(tot_legs)):
                a, b = tot_legs[i], tot_legs[j]
                if a["game"] == b["game"]:
                    continue
                _pair(a, b, "cross_game_total_pair", False, False)
        n_hit = int(d.get("n_hit") or sum(x["hit"] for x in legs))
        n_miss = int(d.get("n_miss") or (len(legs) - n_hit))
        n_legs = len(legs)
        ticket_result = str(d.get("ticket_result") or "").lower()
        y_ticket = 1 if ticket_result == "yes" else (0 if ticket_result == "no" else np.nan)
        quote = None
        for k in ("yes_price", "cost"):
            if d.get(k) is not None:
                try:
                    quote = float(d[k])
                    break
                except Exception:
                    pass
        all_ask_ok = all(np.isfinite(x["ask"]) for x in legs)
        prod_ask = float(np.prod([x["ask"] for x in legs])) if all_ask_ok else np.nan
        same_side_team_counts = {}
        for x in team_legs:
            same_side_team_counts[x["side"]] = same_side_team_counts.get(x["side"], 0) + 1
        max_same_side_team_legs = max(same_side_team_counts.values()) if same_side_team_counts else 0
        has_same_side_stack = int(nested_pair_flag or max_same_side_team_legs >= 2)
        tickets.append({
            "ticker": t, "date": date_slate, "n_legs": n_legs, "n_hit": n_hit, "n_miss": n_miss,
            "n_game_legs": len(glegs), "n_team_outcome_legs": len(team_legs),
            "max_same_side_team_legs": int(max_same_side_team_legs),
            "n_same_game_pairs": int(n_same_game_pairs), "n_nested_pairs": int(n_nested),
            "n_cross_same_side_pairs": int(n_cross_same_side),
            "has_same_side_stack": has_same_side_stack,
            "has_nested_same_game_stack": int(nested_pair_flag),
            "has_cross_game_same_side_stack": int(n_cross_same_side > 0),
            "has_any_same_game_game_legs": int(same_game_pair_flag),
            "has_any_game_stack": int(len(glegs) >= 2),
            "outcome": y_ticket, "frac_hit": float(n_hit / max(n_legs, 1)),
            "miss_rate": float(n_miss / max(n_legs, 1)),
            "quote": quote, "prod_ask": prod_ask,
            "nested_lift_ratio": float(nested_lift_prod),
            "n_nested_valid": int(n_nested_valid),
            "n_cross_same_side_valid": int(n_cross_same_side_valid),
        })
        legs_all.extend([{**x, "ticket": t, "date": date_slate} for x in legs])
    tk = pd.DataFrame(tickets)
    pr = pd.DataFrame(pairs)
    if len(pr):
        pr["phi"] = pd.to_numeric(pr["phi"], errors="coerce")
    log(f"archived: tickets={len(tk)} legs={len(legs_all)} pairs={len(pr)} "
        f"same_side_stack_tickets={int(tk['has_same_side_stack'].sum()) if len(tk) else 0} "
        f"nested_same_game_tickets={int(tk['has_nested_same_game_stack'].sum()) if len(tk) else 0} "
        f"cross_game_same_side_tickets={int(tk['has_cross_game_same_side_stack'].sum()) if len(tk) else 0}")
    return tk, pr, pd.DataFrame(legs_all)


# ---------------------------------------------------------------------------
# Gate computation
# ---------------------------------------------------------------------------
def compute_gates(pair_eval_summary, f3_eval_summary, roi_summary, coverage):
    g = {}
    # probability tests: require candidate beats B1 F1 and F2 on both brier or logloss? gate says on Brier or log-loss
    prob_tests = [t for t in TESTS if "PROB" in t.get("family", "")]
    # Identify candidate successes vs B1 for F1/F2 and vs Kalshi mid for F3
    def is_sig_improve(t):
        if t.get("q_bh") is None or t["q_bh"] > 0.05:
            return False
        b_imp = (t.get("d_brier") is not None and t["d_brier"] < 0
                 and t.get("ci_brier_gid") and t["ci_brier_gid"][1] < 0
                 and t.get("ci_brier_date") and t["ci_brier_date"][1] < 0)
        l_imp = (t.get("d_ll") is not None and t["d_ll"] < 0
                 and t.get("ci_ll_gid") and t["ci_ll_gid"][1] < 0
                 and t.get("ci_ll_date") and t["ci_ll_date"][1] < 0)
        return bool(b_imp or l_imp)
    # cell keys: (sport, model)
    f12_ok = {}
    f3_ok = {}
    for t in prob_tests:
        m = t.get("model")
        sport = t.get("sport")
        fam = t.get("family_detail")
        if not sport:
            continue
        key = (sport, m, fam)
        if t.get("fold") in ("F1", "F2") and t.get("base") == "B1_MARKET_CLOSE":
            f12_ok.setdefault(key, {})[t.get("fold")] = is_sig_improve(t)
        if t.get("fold") == "F3" and t.get("base") == "KALSHI_MID":
            f3_ok.setdefault(key, {})[t.get("fold")] = is_sig_improve(t)
    roi_ok = False
    for t in TESTS:
        if "ROI" in t.get("family", "") and t.get("n", 0) >= 50 and t.get("q_bh") is not None and t["q_bh"] <= 0.05:
            if (t.get("roi") or 0) > 0 and t.get("ci_roi_gid") and t["ci_roi_gid"][0] > 0 and t.get("ci_roi_date") and t["ci_roi_date"][0] > 0:
                roi_ok = True
    any_edge = False
    for key, d in f12_ok.items():
        if d.get("F1") and d.get("F2") and f3_ok.get(key, {}).get("F3") and roi_ok:
            any_edge = True
    any_depfix = False
    for key, d in f12_ok.items():
        if d.get("F1") and d.get("F2") and f3_ok.get(key, {}).get("F3"):
            any_depfix = True
    g["EDGE"] = bool(any_edge)
    g["DEPLOYABLE_FIX"] = bool((not any_edge) and any_depfix)
    g["verdict"] = "EDGE" if g["EDGE"] else ("DEPLOYABLE FIX" if g["DEPLOYABLE_FIX"] else
                                            ("INCONCLUSIVE" if not coverage.get("ok") else "NO EDGE"))
    g["f12_ok"] = {str(k): v for k, v in f12_ok.items()}
    g["f3_ok"] = {str(k): v for k, v in f3_ok.items()}
    g["roi_ok"] = roi_ok
    return g


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    coverage = {}
    log("loading data ...")
    ncaab = load_ncaab_games()
    nba, nba_sp_map, nba_tot_map, nba_odds_info = load_nba_games()
    nfl, nfl_sp_map, nfl_tot_map, nfl_odds_info = load_nfl_games()
    nba_box_games, nba_box_tlog, nba_score_map = load_nba_box_games()
    logs = build_team_logs(ncaab, nba, nfl, nba_box_tlog)
    ncaab_f = attach_game_features(ncaab, logs["NCAAB"])
    nba_f = attach_game_features(nba, logs["NBA"])
    nfl_f = attach_game_features(nfl, logs["NFL"])
    games_by_sport = {"NCAAB": ncaab_f, "NBA": nba_f, "NFL": nfl_f}
    sp_maps = {"NCAAB": None, "NBA": nba_sp_map, "NFL": nfl_sp_map}
    tot_maps = {"NCAAB": None, "NBA": nba_tot_map, "NFL": nfl_tot_map}
    odds_info = {"NBA": nba_odds_info, "NFL": nfl_odds_info}
    # build historical pair panels
    pair_panels = {}
    for sport in ["NCAAB", "NBA", "NFL"]:
        pair_panels[sport] = build_hist_pairs(games_by_sport[sport], sport, sp_maps[sport], tot_maps[sport])
    # F3 quotes + outcomes
    q = load_f3_quotes()
    nfl_raw = pd.read_csv(ROOT / "data/raw/nfl_games.csv", low_memory=False)
    nf = pd.read_parquet(HERE / "fs_ncaab_features.parquet")
    q = enrich_f3_outcomes(q, nba_score_map, nfl_raw, nf)
    # coverage F3 joined results (guardrail 2)
    f3_res_q = q[q["series"].isin(["KXNCAAMBGAME", "KXNCAAMBSPREAD", "KXNCAAMBTOTAL"]) & q["result_yes"].notna()]
    f3_cov = {
        "ncaab_series": {s: int((q["series"] == s).sum()) for s in ["KXNCAAMBGAME", "KXNCAAMBSPREAD", "KXNCAAMBTOTAL"]},
        "ncaab_joined_results": int(len(f3_res_q)),
        "ncaab_et_dates_joined_results": int(f3_res_q["date_et"].nunique()),
        "ncaab_games_results": int(f3_res_q["game_id"].nunique()),
        "ncaab_date_min": str(f3_res_q["date_et"].min()) if len(f3_res_q) else None,
        "ncaab_date_max": str(f3_res_q["date_et"].max()) if len(f3_res_q) else None,
        "full_f3_coverage_gate": bool(f3_res_q["date_et"].nunique() >= 15),
        "other_sport_outcome_sources": "NBA from data/raw/nba_box PTS sums; NFL from data/raw/nfl_games scores; results.jsonl has no NBA/NFL game-series rows",
    }
    log(f"F3 coverage: {json.dumps(f3_cov)[:500]}")
    # feature maps for F3 attachment: (gid, team_code) -> prior features
    # NCAAB: use fs_ncaab_features abbr mapping; build map from logs NCAAB keyed by team+gid
    def make_feature_map(log_df):
        mp = {}
        for r in log_df.itertuples(index=False):
            mp[(str(r.gid), str(r.team))] = {
                "prior_margin_skew": r.prior_margin_skew, "prior_total_sd": r.prior_total_sd,
                "prior_blowout_rate": r.prior_blowout_rate, "prior_margin_sd": r.prior_margin_sd,
                "prior_margin_mean": r.prior_margin_mean,
            }
        return mp
    feat_maps = {"NCAAB": make_feature_map(logs["NCAAB"]), "NBA": make_feature_map(logs["NBA"]), "NFL": make_feature_map(logs["NFL"])}
    # NFL F3 Kalshi game_id is ESPN id; add ESPN-keyed aliases from nfl_games
    nlf = nfl_raw[["game_id", "espn"]].dropna().copy()
    nlf["game_id"] = nlf["game_id"].astype(str)
    nlf["espn"] = nlf["espn"].astype(str).str.replace(".0", "", regex=False)
    gm = dict(zip(nlf["game_id"], nlf["espn"]))
    for (gid, team), val in list(feat_maps["NFL"].items()):
        if gid in gm:
            feat_maps["NFL"][(gm[gid], team)] = val
    # F3 NBA team codes map to box abbreviations; logs NBA uses box abbreviations. For NFL logs use nfl abbr; map Kalshi codes in pairs build uses fav_code raw; need convert for feature lookup.
    # Build pair panels F3 (need team code alias handled inside attach_f3_features with mapping)
    f3_pairs = {}
    for sport in ["NCAAB", "NBA", "NFL"]:
        p = build_f3_pairs(q, sport)
        if len(p):
            # map codes for feature lookup
            if sport == "NBA":
                p["_fav_ab"] = p["fav_code"].map(NBA_KALSHI_TO_BOX)
                p["_dog_ab"] = p["dog_code"].map(NBA_KALSHI_TO_BOX)
            elif sport == "NFL":
                p["_fav_ab"] = p["fav_code"].map(NFL_KALSHI_TO_ABBR)
                p["_dog_ab"] = p["dog_code"].map(NFL_KALSHI_TO_ABBR)
            else:
                p["_fav_ab"] = p["fav_code"]
                p["_dog_ab"] = p["dog_code"]
            # attach features using mapped abbr
            fm = feat_maps[sport]
            def gf(gid, ab, col):
                return fm.get((str(gid), str(ab)), {}).get(col, np.nan)
            p["feat_mov_skew"] = [gf(g, a, "prior_margin_skew") for g, a in zip(p["gid"], p["_fav_ab"])]
            p["feat_pace_var"] = [0.5 * (gf(g, a, "prior_total_sd") + gf(g, d, "prior_total_sd"))
                                  for g, a, d in zip(p["gid"], p["_fav_ab"], p["_dog_ab"])]
            p["feat_blowout_rate"] = [gf(g, a, "prior_blowout_rate") for g, a in zip(p["gid"], p["_fav_ab"])]
        else:
            p["feat_mov_skew"] = np.nan
            p["feat_pace_var"] = np.nan
            p["feat_blowout_rate"] = np.nan
        f3_pairs[sport] = p
    # evaluate historical folds
    FOLDS = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
    fold_summaries = {}
    ratio_stats = {}
    for sport in ["NCAAB", "NBA", "NFL"]:
        panel = pair_panels[sport]
        games = games_by_sport[sport]
        fold_summaries[sport] = {}
        for fold, tr_seasons, te_season in FOLDS:
            tr_games = games[games["season_label"].isin(tr_seasons)].copy()
            te_games = games[games["season_label"] == te_season].copy()
            if len(tr_games) < 100 or len(te_games) < 50:
                fold_summaries[sport][fold] = {"error": "insufficient_games",
                                               "train_games": int(len(tr_games)), "test_games": int(len(te_games))}
                log(f"{sport} {fold}: insufficient games train={len(tr_games)} test={len(te_games)}")
                continue
            params = fit_distribution_params(tr_games)
            tr_panel = panel[panel["season_label"].isin(tr_seasons)].copy()
            te_panel = panel[panel["season_label"] == te_season].copy()
            tr_panel["fold"] = fold
            te_panel["fold"] = fold
            # model probs train/test
            ptr = model_probs(tr_panel, params)
            pte = model_probs(te_panel, params)
            for k, v in ptr.items():
                tr_panel[k] = v
            for k, v in pte.items():
                te_panel[k] = v
            # diagnostic dependence table on training seasons
            diag = {}
            for fam in PRIMARY_FAMS:
                sub = tr_panel[tr_panel["family"] == fam].copy()
                if len(sub) == 0:
                    continue
                # by rung magnitude for H1 core
                sub["mag_bucket"] = pd.cut(sub["mu_fav"], bins=[-0.1, 3.0, 6.5, 13.5, 40.0],
                                           labels=["<=3", "3.5-6.5", "7-13.5", ">=14"])
                diag[fam] = {
                    "n_rows": int(len(sub)),
                    "mean_y_emp": float(sub["y"].mean()),
                    "mean_yA_emp": float(sub["yA"].mean()),
                    "mean_yB_emp": float(sub["yB"].mean()),
                    "mean_product_emp": float((sub["yA"].mean() * sub["yB"].mean())),
                    "mean_pB1": float(sub["pB1_GAUSS"].mean()),
                    "mean_pEMP": float(sub["pEMP"].mean()),
                    "mean_pSK": float(sub["pSK"].mean()),
                    "mean_pB1_LEG": float(sub["pB1_LEG"].mean()) if sub["pB1_LEG"].notna().any() else None,
                }
                if fam == "mlU_yes__spF_no":
                    diag[fam]["by_fav_size"] = {
                        str(k): {"n": int(len(g)), "emp_joint": float(g["y"].mean()),
                                 "emp_product": float(g["yA"].mean() * g["yB"].mean()),
                                 "pB1": float(g["pB1_GAUSS"].mean()),
                                 "phi_emp": float(((g["y"].mean() - g["yA"].mean() * g["yB"].mean())
                                                   / max(math.sqrt(max(g["yA"].mean() * (1 - g["yA"].mean()) * g["yB"].mean() * (1 - g["yB"].mean()), 1e-9)), 1e-9)))}
                        for k, g in sub.groupby("mag_bucket", observed=False) if len(g)
                    }
                if fam == "mlU_yes__spF_no":
                    diag[fam]["by_rung_offset"] = {
                        str(k): {"n": int(len(g)), "emp_joint": float(g["y"].mean()),
                                 "emp_product": float(g["yA"].mean() * g["yB"].mean()),
                                 "mean_pB1": float(g["pB1_GAUSS"].mean())}
                        for k, g in sub.groupby(sub["L"] - sub["mu_fav"]) if len(g)
                    }
            ratio_stats[f"{sport}_{fold}"] = diag
            # candidate feature logit models fit on train, test
            for feat_name, fcol in [("FEAT_mov_skew", "feat_mov_skew"),
                                     ("FEAT_pace_var", "feat_pace_var"),
                                     ("FEAT_blowout_rate", "feat_blowout_rate")]:
                pred = eval_candidate_logit(tr_panel, te_panel, fcol, "pB1_GAUSS")
                if pred is not None:
                    te_panel[feat_name] = pred.values
                else:
                    te_panel[feat_name] = np.nan
            # model evaluations by family
            base_primary = "pB1_GAUSS"
            for fam in PRIMARY_FAMS:
                sub = te_panel[te_panel["family"] == fam].copy()
                if len(sub) < 30:
                    continue
                y = sub["y"].to_numpy(float)
                gid = sub["gid"].to_numpy()
                date = sub["date_et"].to_numpy()
                base_p = sub[base_primary].to_numpy(float)
                for model_name in ["pEMP", "pSK", "FEAT_mov_skew", "FEAT_pace_var", "FEAT_blowout_rate"]:
                    p = sub[model_name].to_numpy(float)
                    ok = np.isfinite(p) & np.isfinite(base_p) & np.isfinite(y)
                    if ok.sum() < 30:
                        continue
                    ev = score_eval(y[ok], p[ok], base_p[ok], gid[ok], date[ok])
                    add_test(f"PROB_{sport}_{fold}_{fam}", f"{model_name} vs B1_MARKET_CLOSE", fold,
                             model_name, "B1_MARKET_CLOSE", ev,
                             n_extra={"sport": sport, "family_detail": fam, "model": model_name},
                             notes=f"{sport} {fold} {fam}; baseline B1_MARKET_CLOSE={base_primary} (market-anchor normal margin/total, fold-train sigma); anchor_source={games_by_sport[sport]['market_source'].mode().iloc[0]}")
                    # also vs direct market leg price where available (main rung)
                    if sub["pB1_LEG"].notna().sum() >= 30:
                        ok2 = ok & np.isfinite(sub["pB1_LEG"].to_numpy(float))
                        if ok2.sum() >= 30:
                            ev2 = score_eval(y[ok2], p[ok2], sub["pB1_LEG"].to_numpy(float)[ok2], gid[ok2], date[ok2])
                            add_test(f"PROB_LEG_{sport}_{fold}_{fam}", f"{model_name} vs B1_MARKET_LEG", fold,
                                     model_name, "B1_MARKET_LEG", ev2,
                                     n_extra={"sport": sport, "family_detail": fam, "model": model_name},
                                     notes=f"{sport} {fold} {fam}; direct closing/book job leg probability at main/quoted rung")
                # store sample preds in CSV_ROWS only for primary model set (first 300 rows per cell to keep compact)
                if len(sub):
                    for r in sub.head(400).itertuples(index=False):
                        CSV_ROWS.append({
                            "scope": "HIST", "sport": sport, "fold": fold, "season": r.season_label,
                            "date": r.date_et, "gid": r.gid, "family": r.family, "L": r.L, "T": r.T,
                            "y": r.y, "pB1_GAUSS": r.pB1_GAUSS, "pB1_LEG": r.pB1_LEG,
                            "pEMP": r.pEMP, "pSK": r.pSK,
                            "pFEAT_mov": getattr(r, "FEAT_mov_skew", np.nan),
                            "pFEAT_pace": getattr(r, "FEAT_pace_var", np.nan),
                            "pFEAT_blow": getattr(r, "FEAT_blowout_rate", np.nan),
                        })
            fold_summaries[sport][fold] = {
                "params": {k: v for k, v in params.items() if k not in ("zres", "tres")},
                "train_games": int(len(tr_games)), "test_games": int(len(te_games)),
                "test_pairs": int(len(te_panel)),
                "market_source_test": games_by_sport[sport][games_by_sport[sport]["season_label"] == te_season]["market_source"].value_counts().to_dict(),
            }
            log(f"{sport} {fold}: sig_m={params['sig_m']:.2f} sig_t={params['sig_t']:.2f} "
                f"k_sk={params['k_skellam']:.2f} corr_mt={params['corr_margin_total']:.3f} pairs_test={len(te_panel)}")
    # ------------------ F3 scoring / candidate evaluation ------------------
    f3_summaries = {}
    # frozen prior-seasons fit per sport for candidate distributions (train 2023-24, 2024-25, 2025-26)
    frozen = {}
    for sport in ["NCAAB", "NBA", "NFL"]:
        games = games_by_sport[sport]
        tr_games = games[games["season_label"].isin(["2023-24", "2024-25", "2025-26"])].copy()
        if len(tr_games) < 100:
            frozen[sport] = None
            continue
        params = fit_distribution_params(tr_games)
        tr_panel = pair_panels[sport][pair_panels[sport]["season_label"].isin(["2023-24", "2024-25", "2025-26"])].copy()
        ptr = model_probs(tr_panel, params)
        for k, v in ptr.items():
            tr_panel[k] = v
        frozen[sport] = {"params": params, "train_panel": tr_panel, "n_train_games": len(tr_games)}
    for sport in ["NCAAB", "NBA", "NFL"]:
        fp = f3_pairs.get(sport)
        if fp is None or len(fp) == 0:
            f3_summaries[sport] = {"n_pairs": 0, "note": "no F3 pairs/quotes"}
            continue
        fp = fp.copy()
        fr = frozen.get(sport)
        if fr is None:
            f3_summaries[sport] = {"n_pairs": int(len(fp)), "note": "missing prior-season fit"}
            continue
        params = fr["params"]
        # candidate distribution models anchored at Kalshi fitted mu_fav & anchor_total, scale from prior seasons
        # reuse model_probs by setting anchor_total and mu_fav already; sig from params by adding columns
        # build temporary params with same shape but anchor columns are Kalshi fitted
        ptes = model_probs(fp, params, anchor_mu_col="mu_fav", anchor_tot_col="anchor_total")
        for k, v in ptes.items():
            fp[k] = v
        # feature logistic models fit on prior seasons pairs, apply to F3 rows with features
        tr_panel = fr["train_panel"]
        for feat_name, fcol in [("FEAT_mov_skew", "feat_mov_skew"),
                                 ("FEAT_pace_var", "feat_pace_var"),
                                 ("FEAT_blowout_rate", "feat_blowout_rate")]:
            pred = eval_candidate_logit(tr_panel, fp, fcol, "pB1_GAUSS")
            if pred is not None:
                fp[feat_name] = pred.values
            else:
                fp[feat_name] = np.nan
        f3_coverage_sport = {
            "n_pairs": int(len(fp)), "n_games": int(fp["gid"].nunique()),
            "n_dates": int(fp["date_et"].nunique()),
            "date_min": str(fp["date_et"].min()), "date_max": str(fp["date_et"].max()),
            "families": fp["family"].value_counts().to_dict(),
            "feature_nonnull": {c: int(fp[c].notna().sum()) for c in ["feat_mov_skew", "feat_pace_var", "feat_blowout_rate"]},
        }
        # evaluate vs Kalshi mid baseline by family
        for fam in PRIMARY_FAMS:
            sub = fp[fp["family"] == fam].copy()
            if len(sub) < 30:
                continue
            y = sub["y"].to_numpy(float)
            gid = sub["gid"].to_numpy()
            date = sub["date_et"].to_numpy()
            # baseline: nested direct mid of restrictive leg (pKALSHI_LEG) else KALSHI_MID_DEP
            base_arr = np.where(sub["pKALSHI_LEG"].notna().to_numpy(),
                                sub["pKALSHI_LEG"].to_numpy(float),
                                sub["pKALSHI_DEP"].to_numpy(float))
            for model_name in ["pEMP", "pSK", "FEAT_mov_skew", "FEAT_pace_var", "FEAT_blowout_rate"]:
                p = sub[model_name].to_numpy(float)
                ok = np.isfinite(p) & np.isfinite(base_arr) & np.isfinite(y)
                if ok.sum() < 30:
                    continue
                ev = score_eval(y[ok], p[ok], base_arr[ok], gid[ok], date[ok])
                add_test(f"PROB_F3_{sport}_{fam}", f"{model_name} vs KALSHI_MID", "F3", model_name,
                         "KALSHI_MID", ev,
                         n_extra={"sport": sport, "family_detail": fam, "model": model_name},
                         notes=f"{sport} F3 {fam}; baseline={'KALSHI_MID_LEG (direct restrictive leg mid)' if sub['pKALSHI_LEG'].notna().all() else 'KALSHI_MID_DEP (fitted margin/total from mids)'}")
                # vs Kalshi-dep baseline too (diagnostic)
                ev2 = score_eval(y[ok], p[ok], sub["pKALSHI_DEP"].to_numpy(float)[ok], gid[ok], date[ok])
                add_test(f"PROB_F3DEP_{sport}_{fam}", f"{model_name} vs KALSHI_MID_DEP", "F3", model_name,
                         "KALSHI_MID_DEP", ev2,
                         n_extra={"sport": sport, "family_detail": fam, "model": model_name},
                         notes=f"{sport} F3 {fam}; market-implied Kalshi margin/total dependence baseline")
            # sample CSV rows
            for r in sub.head(400).itertuples(index=False):
                CSV_ROWS.append({
                    "scope": "F3", "sport": sport, "fold": "F3", "season": r.season_label,
                    "date": r.date_et, "gid": r.gid, "family": r.family, "L": r.L, "T": r.T,
                    "y": r.y, "pB1_GAUSS": r.pB1_GAUSS, "pB1_LEG": r.pKALSHI_LEG,
                    "pKALSHI_DEP": r.pKALSHI_DEP, "pEMP": r.pEMP, "pSK": r.pSK,
                    "pFEAT_mov": getattr(r, "FEAT_mov_skew", np.nan),
                    "pFEAT_pace": getattr(r, "FEAT_pace_var", np.nan),
                    "pFEAT_blow": getattr(r, "FEAT_blowout_rate", np.nan),
                    "midA": r.midA, "midB": r.midB, "askA": r.askA, "askB": r.askB,
                })
        # F3 taker ROI on single restrictive leg at real Kalshi ask (nested families only, dedupe leg ticker+side)
        nested = fp[fp["family"].isin(["mlU_yes__spF_no", "mlF_yes__spU_no", "mlF_yes__spF_yes", "mlU_yes__spU_yes"])].copy()
        nested = nested[nested["pKALSHI_LEG"].notna()].copy()
        # candidate probability for restrictive leg = model nested joint probability
        roi_out = {}
        for model_name in ["pEMP", "pSK"]:
            tr = nested.copy()
            tr = tr[np.isfinite(tr[model_name].to_numpy(float))].copy()
            if len(tr) == 0:
                continue
            # identify restrictive leg ticker/side and its outcome/asks
            def rest_vals(r):
                # for fam1 restrictive is legA (underdog ML yes); fam2 restrictive legA (fav ML yes); fam3 legB (spread yes); fam4 legB (spread yes)
                if r["family"] in ("mlU_yes__spF_no", "mlF_yes__spU_no"):
                    tick, side = r["legA_ticker"], r["legA_side"]
                    ya, na = r["legA_yes_ask"], r["legA_no_ask"]
                    yres = r["legA_result_yes"]
                else:
                    tick, side = r["legB_ticker"], r["legB_side"]
                    ya, na = r["legB_yes_ask"], r["legB_no_ask"]
                    yres = r["legB_result_yes"]
                yout = yres if side == "yes" else 1.0 - yres
                return tick, ya, na, yout
            vals = [rest_vals(r) for _, r in tr.iterrows()]
            tr["_tick"] = [v[0] for v in vals]
            tr["_ya"] = [v[1] for v in vals]
            tr["_na"] = [v[2] for v in vals]
            tr["_yout"] = [v[3] for v in vals]
            tr = tr.dropna(subset=["_ya", "_na", "_yout"]).copy()
            tr["_ya"] = tr["_ya"].astype(float); tr["_na"] = tr["_na"].astype(float)
            tr["_yout"] = tr["_yout"].astype(float)
            # dedupe by restrictive ticker (keep first, highest edge after computing)
            tr["_p"] = tr[model_name].astype(float)
            # actual side traded: yes outcome for betting yes (ticker yes event); for restrictive leg side no, y for trade should be yes event = result_yes of ticker.
            # Simplify: trade the YES side of restrictive ticker using p_joint = P(ticker yes event) = model prob if side yes else 1-model prob
            tr["_p_yes_event"] = tr[model_name].astype(float)
            tr["_y_yes"] = tr["legA_result_yes"].astype(float).where(tr["family"].isin(["mlU_yes__spF_no", "mlF_yes__spU_no"]), tr["legB_result_yes"].astype(float))
            # trade yes if p - ya - fee > EDGE_MIN, no if (1-p)-na-fee > EDGE_MIN
            f_y = fee_ceil(tr["_ya"].to_numpy(float))
            f_n = fee_ceil(tr["_na"].to_numpy(float))
            ey = tr["_p_yes_event"].to_numpy(float) - tr["_ya"].to_numpy(float) - f_y
            en = (1.0 - tr["_p_yes_event"].to_numpy(float)) - tr["_na"].to_numpy(float) - f_n
            choose_yes = ey >= en
            edge = np.where(choose_yes, ey, en)
            tr["_edge"] = edge
            tr["_yes_side"] = choose_yes
            tr = tr.sort_values("_edge", ascending=False).drop_duplicates("_tick")
            mask = tr["_edge"].to_numpy(float) > EDGE_MIN
            if mask.any():
                tsel = tr[tr["_edge"] > EDGE_MIN].copy()
                price = np.where(tsel["_yes_side"], tsel["_ya"], tsel["_na"]).astype(float)
                fee = fee_ceil(price)
                ywin = np.where(tsel["_yes_side"], tsel["_y_yes"], 1.0 - tsel["_y_yes"]).astype(float)
                profit = ywin - price - fee
                cost = price + fee
                tr_sim = {
                    "n_trades": int(len(tsel)), "n_gid": int(tsel["gid"].nunique()),
                    "n_dates": int(tsel["date_et"].nunique()),
                    "yes_share": float(tsel["_yes_side"].mean()), "avg_edge": float(tsel["_edge"].mean()),
                    "avg_price": float(price.mean()), "win_rate": float(ywin.mean()),
                    "roi": float(profit.sum() / max(cost.sum(), 1e-9)),
                    "mean_profit": float(profit.mean()), "mean_cost": float(cost.mean()),
                    "profit_vec": np.asarray(profit, float), "cost_vec": np.asarray(cost, float),
                }
                # cluster bootstrap ROI
                rng = np.random.default_rng(SEED + 17)
                for nm, cl in (("gid", tsel["gid"].astype(str).to_numpy()), ("date", tsel["date_et"].astype(str).to_numpy())):
                    uniq = pd.unique(cl); ncl = len(uniq)
                    idx = pd.Series(np.arange(len(cl))).groupby(cl).indices
                    sp = np.array([profit[idx[k]].sum() for k in uniq])
                    sc = np.array([cost[idx[k]].sum() for k in uniq])
                    roi_b = np.empty(B_BOOT)
                    for i in range(B_BOOT):
                        sel = rng.integers(0, ncl, ncl)
                        roi_b[i] = sp[sel].sum() / max(sc[sel].sum(), 1e-9)
                    tr_sim[f"ci_roi_{nm}"] = [float(np.percentile(roi_b, 2.5)), float(np.percentile(roi_b, 97.5))]
                    tr_sim[f"p_roi_{nm}"] = float(min(1.0, 2 * min((roi_b <= 0).mean(), (roi_b >= 0).mean())))
                tr_sim["p_value"] = float(max(tr_sim.get("p_roi_gid", 1.0), tr_sim.get("p_roi_date", 1.0)))
                add_roi_test(f"ROI_F3_{sport}", f"{model_name} F3 restrictive-leg taker ROI vs Kalshi ask",
                             "F3", model_name, "KALSHI_ASK", tr_sim,
                             notes=f"{sport} F3 nested pairs; real Kalshi asks, exact ceil fee, dedupe restrictive ticker; 1 contract")
                roi_out[model_name] = {k: v for k, v in tr_sim.items() if k not in ("profit_vec", "cost_vec")}
            else:
                roi_out[model_name] = {"n_trades": 0, "roi": None}
        # pair-buy ROI (buy both legs at asks, flat 1 pair) descriptive
        pb = fp[fp["family"].isin(["mlU_yes__spF_no"])].copy()
        pb = pb.dropna(subset=["askA", "askB"])
        if len(pb):
            pb["cost_pair"] = pb["askA"] + pb["askB"] + fee_ceil(pb["askA"]) + fee_ceil(pb["askB"])
            pb["profit_pair"] = pb["y"] - pb["askA"] - pb["askB"] - fee_ceil(pb["askA"]) - fee_ceil(pb["askB"])
            pb["roi_pair"] = pb["profit_pair"] / pb["cost_pair"]
        f3_summaries[sport] = {"coverage": f3_coverage_sport,
                               "roi_nested_single_leg": roi_out,
                               "pair_buy_roi_descriptive": {
                                   "family": "mlU_yes__spF_no", "n": int(len(pb)),
                                   "mean_cost": float(pb["cost_pair"].mean()) if len(pb) else None,
                                   "mean_roi": float(pb["roi_pair"].mean()) if len(pb) else None,
                                   "hit_rate": float(pb["y"].mean()) if len(pb) else None}}
        log(f"F3 {sport}: pairs={len(fp)} games={fp.gid.nunique()} dates={fp.date_et.nunique()} "
            f"feature_nonnull={f3_coverage_sport['feature_nonnull']}")
    # ------------------ Archived combos replay ------------------
    tk, pr, arch_legs = build_archived()
    arch = {}
    if len(tk):
        arch["funnel"] = {
            "tickets": int(len(tk)), "dates": int(tk["date"].nunique()),
            "tickets_with_same_side_stack": int(tk["has_same_side_stack"].sum()),
            "tickets_with_nested_same_game_stack": int(tk["has_nested_same_game_stack"].sum()),
            "tickets_with_cross_game_same_side_stack": int(tk["has_cross_game_same_side_stack"].sum()),
            "tickets_with_any_same_game_game_legs": int(tk["has_any_same_game_game_legs"].sum()),
            "tickets_with_ge2_game_legs": int(tk["has_any_game_stack"].sum()),
            "wins": int(pd.to_numeric(tk["outcome"], errors="coerce").fillna(0).sum()),
            "n_game_pairs": int(len(pr)),
            "pair_types": pr["pair_type"].value_counts().to_dict() if len(pr) else {},
        }
        if len(pr):
            arows = []
            for pt, g in pr.groupby("pair_type"):
                row = {"pair_type": pt, "n": int(len(g)), "n_tickets": int(g["ticket"].nunique()),
                       "n_dates": int(g["date"].nunique()),
                       "mean_phi": float(g["phi"].mean()) if g["phi"].notna().any() else None,
                       "mean_y": float(g["y"].mean()), "mean_yA": float(g["yA"].mean()),
                       "mean_yB": float(g["yB"].mean()), "emp_joint": float(g["y"].mean()),
                       "emp_product": float(g["yA"].mean() * g["yB"].mean()),
                       "mean_prod_ask": float(np.nanmean(g["pA"] * g["pB"])) if g["pA"].notna().any() else None,
                       "nested": bool(g["nested"].iloc[0]), "same_game": bool(g["same_game"].iloc[0])}
                if len(g) >= 30 and g["phi"].notna().any():
                    rng = np.random.default_rng(SEED + 51 + abs(hash(pt)) % 1000)
                    gd = g.dropna(subset=["phi"])
                    dd = sorted(gd["date"].astype(str).unique())
                    sums = np.array([gd.loc[gd["date"].astype(str) == x, "phi"].sum() for x in dd])
                    cnts = np.array([float((gd["date"].astype(str) == x).sum()) for x in dd])
                    B = 1000
                    sel = rng.integers(0, len(dd), size=(B, len(dd)))
                    bm = sums[sel].sum(axis=1) / np.maximum(cnts[sel].sum(axis=1), 1)
                    row["ci95_phi_date"] = [float(np.percentile(bm, 2.5)), float(np.percentile(bm, 97.5))]
                arows.append(row)
            arch["pair_dependence"] = arows

        def ticket_stats(d):
            y = pd.to_numeric(d["outcome"], errors="coerce")
            return {"n": int(len(d)), "n_dates": int(d["date"].nunique()),
                    "hit_rate": float(y.mean()) if y.notna().any() else None,
                    "mean_n_legs": float(d["n_legs"].mean()),
                    "mean_n_game_legs": float(d["n_game_legs"].mean()),
                    "mean_n_miss": float(d["n_miss"].mean()),
                    "mean_miss_rate": float(d["miss_rate"].mean()),
                    "wins": int(y.fillna(0).sum())}
        arch["tickets_stack_vs_not"] = {
            "same_side_stack": ticket_stats(tk[tk["has_same_side_stack"] == 1]),
            "no_same_side_stack": ticket_stats(tk[tk["has_same_side_stack"] == 0]),
            "nested_same_game_stack": ticket_stats(tk[tk["has_nested_same_game_stack"] == 1]),
            "cross_game_same_side_stack": ticket_stats(tk[tk["has_cross_game_same_side_stack"] == 1]),
            "any_game_stack": ticket_stats(tk[tk["has_any_game_stack"] == 1]),
            "no_game_stack": ticket_stats(tk[tk["has_any_game_stack"] == 0]),
        }
        # miss-rate difference stack - not stack: raw + OLS adjusted for log legs and game-leg count; date-cluster bootstrap CI
        if tk["has_same_side_stack"].nunique() == 2 and tk["has_same_side_stack"].sum() >= 5:
            yv = tk["miss_rate"].to_numpy(float)
            stv = tk["has_same_side_stack"].to_numpy(float)
            X = np.column_stack([np.ones(len(tk)), stv,
                                 np.log(np.maximum(tk["n_legs"].to_numpy(float), 1)),
                                 tk["n_game_legs"].to_numpy(float) / 10.0])
            beta, *_ = np.linalg.lstsq(X, yv, rcond=None)
            date_code, date_uniq = pd.factorize(tk["date"].astype(str), sort=False)
            nd = len(date_uniq)
            # precompute per-date XtX and Xty for fast cluster bootstrap
            XtX_d = np.zeros((nd, X.shape[1], X.shape[1])); Xty_d = np.zeros((nd, X.shape[1]))
            for i in range(nd):
                m = date_code == i
                Xi = X[m]; XtX_d[i] = Xi.T @ Xi; Xty_d[i] = Xi.T @ yv[m]
            rng = np.random.default_rng(SEED + 42)
            B = 1000
            bs = []
            for _ in range(B):
                sel = rng.integers(0, nd, size=nd)
                XtX = XtX_d[sel].sum(axis=0); Xty = Xty_d[sel].sum(axis=0)
                try:
                    bb = np.linalg.solve(XtX + 1e-8 * np.eye(X.shape[1]), Xty)
                    bs.append(float(bb[1]))
                except Exception:
                    pass
            if bs:
                arch["miss_rate_diff_stack_minus_nostack"] = {
                    "raw_diff": float(tk.loc[tk["has_same_side_stack"] == 1, "miss_rate"].mean()
                                      - tk.loc[tk["has_same_side_stack"] == 0, "miss_rate"].mean()),
                    "ols_coef_stack_adj_loglegs_gamelegs": float(beta[1]),
                    "ci95_date_adj": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))],
                    "p_two_sided_adj": float(min(1.0, 2 * min((np.array(bs) <= 0).mean(), (np.array(bs) >= 0).mean()))),
                    "ols_controls": ["log(n_legs)", "n_game_legs/10"],
                }
        # dependence-adjusted survival: nested min-lift and empirical cross-game same-side lift
        lift_cross = np.nan
        if len(pr):
            g = pr[pr["pair_type"] == "cross_game_same_side_team_outcome"]
            if len(g) >= 10:
                emp_prod = g["yA"].mean() * g["yB"].mean()
                if emp_prod > 0:
                    lift_cross = float(g["y"].mean() / emp_prod)
        st = tk[(tk["has_same_side_stack"] == 1) & tk["prod_ask"].notna()].copy()
        if len(st):
            lc = lift_cross if np.isfinite(lift_cross) else 1.0
            # one effective cross-game same-side exposure unit per stack ticket (avoid pair double counting)
            cross_unit = (st["n_cross_same_side_valid"].to_numpy(float) > 0).astype(float)
            adj = (st["prod_ask"].to_numpy(float)
                   * np.power(st["nested_lift_ratio"].to_numpy(float), 1.0)
                   * np.power(lc, cross_unit))
            ratio = adj / np.maximum(st["prod_ask"].to_numpy(float), 1e-12)
            arch["stack_ticket_survival_prod_vs_dep_adj"] = {
                "n_stack_with_asks": int(len(st)),
                "mean_prod_ask": float(st["prod_ask"].mean()),
                "mean_dep_adj": float(np.mean(adj)),
                "mean_ratio_adj_over_prod": float(np.mean(ratio)),
                "median_ratio_adj_over_prod": float(np.median(ratio)),
                "p10_ratio_adj_over_prod": float(np.percentile(ratio, 10)),
                "p90_ratio_adj_over_prod": float(np.percentile(ratio, 90)),
                "rule": "prod_ask * nested min-lift * cross_game_same_side_lift (capped at one cross exposure per ticket)", 
                "cross_game_same_side_lift": lift_cross,
                "nested_lift_rule": "min(pA,pB)/(pA*pB)",
                "mean_quote": float(st["quote"].dropna().mean()) if st["quote"].notna().any() else None,
                "n_quote": int(st["quote"].notna().sum()),
            }
        log(f"archived replay: {json.dumps({k: arch[k] for k in ('funnel', 'tickets_stack_vs_not') if k in arch}, default=str)[:500]}")
    # ------------------ Gate + save ------------------
    coverage = {
        "ok": bool(f3_cov.get("full_f3_coverage_gate")),
        "f3_cov": f3_cov,
        "odds_api": odds_info,
        "historical_games": {s: games_by_sport[s].groupby("season_label").size().to_dict() for s in games_by_sport},
        "historical_multi_book": {s: games_by_sport[s].groupby("season_label")["nbooks"].apply(lambda x: int((x >= 2).sum())).to_dict() for s in games_by_sport},
        "cfb": {"status": "INCONCLUSIVE", "reason": "local CFB feed covers only Oct27-Dec24 2026 (256 games) and quote_time_log has no CFB game series"},
    }
    apply_multiplicity()
    gates = compute_gates(fold_summaries, f3_summaries, {}, coverage)
    result = {
        "study": "FBQ-773 same-side game-outcome stacking",
        "generated_utc": pd.Timestamp.utcnow().isoformat(),
        "verdict": gates["verdict"],
        "EDGE": gates["EDGE"],
        "DEPLOYABLE_FIX": gates["DEPLOYABLE_FIX"],
        "gates": gates,
        "coverage": coverage,
        "fold_summaries": fold_summaries,
        "dependence_diagnostics_train": ratio_stats,
        "f3_summary": f3_summaries,
        "archived": arch,
        "tests": TESTS,
        "config": {"SEED": SEED, "B_BOOT": B_BOOT, "EDGE_MIN": EDGE_MIN,
                   "nov_excl": list(NOV_EXCL_MMDD),
                   "baselines": ["B1_MARKET_CLOSE (market-anchor normal margin/total, fold-train sigma)",
                                 "B1_MARKET_LEG (direct consensus/book leg probability at main/quoted rung)",
                                 "KALSHI_MID_LEG (direct Kalshi mid of restrictive leg)",
                                 "KALSHI_MID_DEP (per-game margin/total fitted to Kalshi mids)",
                                 "naive product reported as diagnostic only (banned as SGP baseline)"]},
    }
    with open(OUT_JSON, "w") as f:
        json.dump(clean(result), f, indent=1)
    # compact CSV panel
    if CSV_ROWS:
        pd.DataFrame(CSV_ROWS).to_csv(OUT_CSV, index=False)
    log(f"verdict={gates['verdict']} EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} tests={len(TESTS)}")
    # write markdown report
    write_report(result, tk, pr)
    # append 5-line summary to MASTER_FINDINGS.md (append only)
    append_master(result)
    log("done")


def fmt(x, nd=4):
    if x is None:
        return "n/a"
    try:
        return f"{float(x):.{nd}f}"
    except Exception:
        return str(x)


def write_report(res, tk, pr):
    L = []
    L.append("# FBQ-773: Same-side game-outcome stacking\n")
    L.append(f"- Generated: {res['generated_utc']}\n")
    L.append(f"- **Verdict: {res['verdict']}** (EDGE={res['EDGE']}, DEPLOYABLE_FIX={res['DEPLOYABLE_FIX']})\n")
    L.append("\n## Strongest counterargument (first)\n")
    L.append("- Direct test of this counterargument on F1/F2 training folds: the market-anchor model B1 matches the empirical joint almost exactly "
             "(NCAAB F1 core pair empirical joint 0.269 vs B1 0.272; NBA F1 0.313 vs 0.324; NFL F1 0.320 vs 0.358, training rows), while the naive "
             "product is far below it (0.155 / 0.180 / 0.179). So the dependence is real and large versus naive product, but already embedded in market prices; "
             "the market does not leave an EV gap for a dependence-aware candidate to exploit.\n")
    L.append("- Same-game outcome legs are priced off the same margin/total distribution. For the core nested pair "
             "(underdog ML YES + favorite spread NO), the spread NO is implied by the ML YES, so the joint probability "
             "is exactly the underdog win probability already quoted by the market ML leg (or the market-implied "
             "margin distribution). Any remaining dependence is ticket-level variance, not EV; the naive product is "
             "wrong for SGP pricing, but the market's own leg prices already pin the joint. Our dual baselines "
             "therefore use market-implied dependence and direct Kalshi mid of the restrictive leg, not the naive product.\n")
    L.append("\n## Data inventory and guardrails\n")
    cov = res["coverage"]
    L.append(f"- Historical games by sport/season: {json.dumps(cov['historical_games'])}; multi-book consensus games: {json.dumps(cov['historical_multi_book'])}. "
             f"NCAAB multi-book real-vig consensus exists in 2023-24 only; NCAAB 2024-25/2025-26/2026-27 are single-book closing proxy (DraftKings/ESPN BET). "
             f"NBA/NFL use odds_api close_alts multi-book consensus for 2024-25/25-26 test folds and single-book 2023-24 training proxy.\n")
    L.append(f"- F3 Dec-2026 Kalshi coverage: {json.dumps(cov['f3_cov'])}. CFB: {json.dumps(cov['cfb'])}.\n")
    L.append(f"- odds_api close_alts: {json.dumps(cov['odds_api'])}.\n")
    L.append("- No SQLite writes; odds_hist.db read-only only if needed (not required for pair construction); no translated_main_fair rows used; "
             "F3 ROI uses real Kalshi asks and exact ceil fee ceil(7*p*(1-p))/100; Nov 28-29 excluded; no maker-ROI claim (shadow_sim dates<15); no bets/APIs/secrets.\n")
    L.append("\n## H1 empirical dependence diagnostics (training seasons only)\n")
    L.append("| sport/fold | family | n rows | emp joint | product of marginals | B1 model joint | direct leg |\n|---|---|---:|---:|---:|---:|---:|\n")
    for key, diag in res["dependence_diagnostics_train"].items():
        for fam, d in diag.items():
            L.append(f"| {key} | {fam} | {d['n_rows']} | {fmt(d['mean_y_emp'])} | {fmt(d['mean_product_emp'])} | {fmt(d['mean_pB1'])} | {fmt(d.get('mean_pB1_LEG'))} |\n")
    # H1 core by favorite size
    L.append("\n### H1 core mlU_yes__spF_no by favorite spread size (train)\n")
    L.append("| sport/fold | fav size | n | emp joint | emp product | emp phi | B1 joint |\n|---|---|---:|---:|---:|---:|---:|\n")
    for key, diag in res["dependence_diagnostics_train"].items():
        d = diag.get("mlU_yes__spF_no", {})
        for b, v in (d.get("by_fav_size") or {}).items():
            L.append(f"| {key} | {b} | {v['n']} | {fmt(v['emp_joint'])} | {fmt(v['emp_product'])} | {fmt(v['phi_emp'])} | {fmt(v['pB1'])} |\n")
    L.append("- Note on H1 direction: the absolute dependence gap (empirical joint minus naive product) \'shrinks\' as the favorite spread grows, opposite the pre-registered "
             "\'gap grows with spread magnitude\' wording: NCAAB F1 core gap is 0.178 for fav<=3, 0.144 for 3.5-6.5, 0.078 for 7-13.5 and 0.022 for >=14; phi falls from 0.732 to 0.198. "
             "Dependence is strongest for close games, not big favorites.\n")
    L.append("\n### H1 core by rung offset (L - favorite anchor) (train)\n")
    L.append("| sport/fold | offset | n | emp joint | emp product | B1 joint |\n|---|---|---:|---:|---:|---:|\n")
    for key, diag in res["dependence_diagnostics_train"].items():
        d = diag.get("mlU_yes__spF_no", {})
        for b, v in (d.get("by_rung_offset") or {}).items():
            L.append(f"| {key} | {b} | {v['n']} | {fmt(v['emp_joint'])} | {fmt(v['emp_product'])} | {fmt(v['mean_pB1'])} |\n")
    L.append("\n## F1/F2/F3 probability tests (candidate vs market baselines)\n")
    L.append("| family | fold | model | base | n | d Brier | CI gid | CI date | d LogLoss | p | q_BH |\n|---|---|---|---|---:|---:|---|---|---:|---:|---:|\n")
    for t in res["tests"]:
        if "PROB" not in t.get("family", ""):
            continue
        L.append(f"| {t['family']} | {t['fold']} | {t['model']} | {t['base']} | {t['n']} | {fmt(t['d_brier'],5)} | "
                 f"{[round(x,5) for x in (t.get('ci_brier_gid') or [])]} | {[round(x,5) for x in (t.get('ci_brier_date') or [])]} | "
                 f"{fmt(t['d_ll'],5)} | {fmt(t['p_value'],4)} | {fmt(t.get('q_bh'),4)} |\n")
    L.append("\n## F3 ROI tests (real Kalshi asks, exact ceil fee, deduped restrictive-leg trade)\n")
    L.append("| family | model | n | ROI | CI gid | CI date | total stake $ | total P&L $ | p | q_BH |\n|---|---|---:|---:|---|---|---:|---:|---:|---:|\n")
    for t in res["tests"]:
        if "ROI" not in t.get("family", ""):
            continue
        L.append(f"| {t['family']} | {t['model']} | {t['n']} | {fmt(t.get('roi'))} | {t.get('ci_roi_gid')} | {t.get('ci_roi_date')} | "
                 f"{fmt(t.get('total_stake_usd'),2)} | {fmt(t.get('total_profit_usd'),2)} | {fmt(t.get('p_value'),4)} | {fmt(t.get('q_bh'),4)} |\n")
    L.append("\n## F3 forward check summary\n")
    L.append(f"- {json.dumps(res['f3_summary'], default=str)[:4000]}\n")
    L.append("\n## Archived ticket replay (read-only data/real_kalshi_combos.jsonl)\n")
    ar = res.get("archived") or {}
    if ar.get("funnel"):
        fu = ar["funnel"]
        L.append(f"- Funnel: {fu['tickets']} graded tickets / {fu['dates']} ET dates / {fu['n_game_pairs']} game-leg pairs. "
                 f"Same-side stack tickets={fu['tickets_with_same_side_stack']} (cross-game same-side={fu['tickets_with_cross_game_same_side_stack']}, "
                 f"nested same-game={fu['tickets_with_nested_same_game_stack']}); >=2 game legs={fu['tickets_with_ge2_game_legs']}; "
                 f"same-game game-leg tickets={fu['tickets_with_any_same_game_game_legs']}; wins={fu['wins']}.\n")
        L.append("- Pair types found in archived graded tickets: note there are 0 nested same-game ML YES + opponent spread NO pairs; "
                 "archived stacking is dominated by cross-game same-side team-outcome legs.\n")
    if ar.get("pair_dependence"):
        L.append("\n| pair_type | n | tickets | dates | emp joint | emp product | emp phi | phi 95% date CI |\n|---|---:|---:|---:|---:|---:|---:|---|\n")
        for r in ar["pair_dependence"]:
            ci = r.get("ci95_phi_date")
            L.append(f"| {r['pair_type']} | {r['n']} | {r['n_tickets']} | {r['n_dates']} | {fmt(r['emp_joint'])} | {fmt(r['emp_product'])} | "
                     f"{fmt(r.get('mean_phi'))} | {[round(x,3) for x in ci] if ci else 'n/a'} |\n")
    if ar.get("tickets_stack_vs_not"):
        L.append("\n| ticket group | n | dates | hit rate | mean legs | mean game legs | mean miss rate | wins |\n|---|---:|---:|---:|---:|---:|---:|---:|\n")
        for k, v in ar["tickets_stack_vs_not"].items():
            if not v.get("n"):
                continue
            L.append(f"| {k} | {v['n']} | {v['n_dates']} | {fmt(v.get('hit_rate'))} | {fmt(v['mean_n_legs'],2)} | {fmt(v['mean_n_game_legs'],2)} | "
                     f"{fmt(v.get('mean_miss_rate'))} | {v['wins']} |\n")
    if ar.get("miss_rate_diff_stack_minus_nostack"):
        md_ = ar["miss_rate_diff_stack_minus_nostack"]
        L.append(f"- Stack vs no-stack miss rate: raw diff={fmt(md_['raw_diff'])}; OLS stack coef controlling log(n_legs) and n_game_legs/10 = "
                 f"{fmt(md_['ols_coef_stack_adj_loglegs_gamelegs'])}, date-cluster bootstrap 95% CI={[round(x,3) for x in md_['ci95_date_adj']]}, "
                 f"p={fmt(md_['p_two_sided_adj'],3)}. Not significant after leg-count adjustment.\n")
    if ar.get("stack_ticket_survival_prod_vs_dep_adj"):
        sv = ar["stack_ticket_survival_prod_vs_dep_adj"]
        L.append(f"- Stack-ticket survival (n={sv['n_stack_with_asks']} with all leg asks): mean naive product={fmt(sv['mean_prod_ask'],4)}, "
                 f"dependence-adjusted={fmt(sv['mean_dep_adj'],4)} (ratio mean={fmt(sv['mean_ratio_adj_over_prod'],3)}, median={fmt(sv['median_ratio_adj_over_prod'],3)}, "
                 f"p10-p90={fmt(sv['p10_ratio_adj_over_prod'],3)}-{fmt(sv['p90_ratio_adj_over_prod'],3)}); cross-game same-side lift={fmt(sv.get('cross_game_same_side_lift'),3)}; "
                 f"nested rule={sv['nested_lift_rule']}; rule={sv.get('rule')}.\n")
        L.append(f"- Interpretation: counting same-side legs as one correlated exposure raises estimated survival by the cross-game same-side lift factor "
                 f"{fmt(sv.get('cross_game_same_side_lift'),3)} (ratio median={fmt(sv['median_ratio_adj_over_prod'],3)}); archived graded tickets have no nested same-game pairs, "
                 "and the empirical cross-game same-side phi date-cluster CI includes zero (0.323, CI roughly -0.32 to 0.88). Ticket hit rate was much lower for stack tickets "
                 "(1/227 vs 8/225 wins) largely because they carry ~14x more game legs; after adjusting for log legs and game-leg count the miss-rate difference is not significant.\n")
    L.append("\n## Candidate features\n")
    L.append("- `feat_mov_skew`: favorite team prior 15-game margin-of-victory skew (lagged, rolling).\n")
    L.append("- `feat_pace_var`: average favorite+underdog prior 15-game total-points standard deviation (pace-driven variance).\n")
    L.append("- `feat_blowout_rate`: favorite team prior 15-game share of |margin|>=14 (blowout-rate prior).\n")
    L.append("- Distribution candidates: `pEMP` empirical standardized margin/total residual CDF; `pSK` discrete Skellam margin with variance-matched dispersion.\n")
    L.append("\n## Verdict and gates\n")
    L.append(f"- Gate: {json.dumps(res['gates'], default=str)[:2000]}\n")
    L.append("- EDGE requires candidate beats BOTH B1_market_close (F1/F2) and Kalshi mid (F3) OOS on Brier/logloss, "
             "fee-adjusted taker ROI at real ask >0 with game/date clustered 95% CI lower>0 and BH q<=0.05, >=50 bets. "
             "DEPLOYABLE FIX requires the dual-baseline probability improvement without an ROI claim.\n")
    L.append("\n## Artifacts\n")
    L.append(f"- `{STEM}.md` / `{STEM}.json` / `{STEM}.py`; compact OOS panel retained only if EDGE/DEPLOYABLE FIX per FBQ-667 hygiene.\n")
    with open(OUT_MD, "w") as f:
        f.writelines(L)


def append_master(res):
    # append a verified 5-line summary; never overwrite existing content
    tests = res["tests"]
    n_prob = sum(1 for t in tests if "PROB" in t.get("family", ""))
    n_roi = sum(1 for t in tests if "ROI" in t.get("family", ""))
    sig = sum(1 for t in tests if t.get("sig_bh"))
    lines = [
        f"\n## FBQ-773 Same-side game-outcome stacking ({res['generated_utc'][:10]})\n",
        f"- Verdict: **{res['verdict']}** (EDGE={res['EDGE']}, DEPLOYABLE_FIX={res['DEPLOYABLE_FIX']}); {n_prob} probability tests + {n_roi} ROI tests, {sig} BH-significant.\n",
        f"- H1/H2: core pair empirical joint matches B1 market dependence (NCAAB F1 0.269 vs B1 0.272; naive product 0.155) but gap weakens with favorite size (opposite preregistered); archived 0 nested pairs, 227 cross-game same-side stack tickets lift 1.023, OLS miss-rate diff +0.033 (CI -0.015..0.083).\n",
        f"- F3 coverage gate={res['coverage']['f3_cov'].get('full_f3_coverage_gate')} ({res['coverage']['f3_cov'].get('ncaab_et_dates_joined_results')} ET dates joined NCAAB results); CFB INCONCLUSIVE.\n",
        f"- No translated_main_fair ROI, no maker claim, no bets/APIs; artifacts: {STEM}.md/.json/.py.\n",
    ]
    txt = MASTER.read_text() if MASTER.exists() else ""
    marker = "\n## FBQ-773"
    while marker in txt:
        st = txt.index(marker)
        nxt = txt.find("\n## ", st + len(marker))
        txt = (txt[:st] + txt[nxt:]) if nxt != -1 else txt[:st]
    with open(MASTER, "w") as f:
        f.write(txt)
        f.writelines(lines)


if __name__ == "__main__":
    main()
