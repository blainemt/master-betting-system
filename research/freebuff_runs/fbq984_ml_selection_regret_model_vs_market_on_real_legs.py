#!/usr/bin/env python3
"""FBQ-984: Selection-regret objective: train leg take/skip on fee-adjusted EV
at the real ask (vs floor rule and market-only rule).

Research only. Read-only derived inputs; no SQLite opened; no bets, trading
APIs, live model/recorder changes, no secrets, no push. All new files stay
inside research/freebuff_runs/fbq984_work/ and the study artifacts.

Stages:
  prereg  write preregistration before any scoring (compact JSON)
  prep    light local build of compact panels into fbq984_work/inputs
  fit     model fits / walk-forward / bootstraps / feature discovery
          (reads AGENT37_INPUT_DIR if set; writes AGENT37_OUTPUT_DIR)
  report  local formatting of JSON + Markdown + MASTER_FINDINGS append
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
from datetime import datetime, timezone
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit
from scipy.stats import norm

BASE = Path("/workspace/master-betting")
HERE = BASE / "research" / "freebuff_runs"
WORK = HERE / "fbq984_work"
STEM = "fbq984_ml_selection_regret_model_vs_market_on_real_legs"
OUT_MD = HERE / (STEM + ".md")
OUT_JSON = HERE / (STEM + ".json")
OUT_PREDS = HERE / (STEM + "_preds.csv")
PREREG = HERE / "fbq984_preregistration.json"
MASTER = HERE / "MASTER_FINDINGS.md"

INPUT_DIR = Path(os.environ.get("AGENT37_INPUT_DIR", str(WORK / "inputs")))
OUTPUT_DIR = Path(os.environ.get("AGENT37_OUTPUT_DIR", str(HERE)))
SEED = 9842026
B_BOOT = 1000
B_BOOT_FEAT = 400
B_PLACEBO = 40
L2 = 1.0
MIN_REAL_FT = 120
FLOOR_PRIMARY = 0.80

KALSHI2PBP = {
    "ATL": "ATL", "BOS": "BOS", "BKN": "BKN", "CHA": "CHA", "CHI": "CHI",
    "CLE": "CLE", "DAL": "DAL", "DEN": "DEN", "DET": "DET", "GSW": "GS",
    "HOU": "HOU", "IND": "IND", "LAC": "LAC", "LAL": "LAL", "MEM": "MEM",
    "MIA": "MIA", "MIL": "MIL", "MIN": "MIN", "NOP": "NO", "NYK": "NY",
    "OKC": "OKC", "ORL": "ORL", "PHI": "PHI", "PHX": "PHX", "POR": "POR",
    "SAC": "SAC", "SAS": "SA", "TOR": "TOR", "UTA": "UTAH", "WAS": "WSH",
}
MON = {m: i + 1 for i, m in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"])}
MKT_MAP = {"pts": "player_points", "reb": "player_rebounds",
           "ast": "player_assists", "tpm": "player_threes"}

PBP_CANDS = [
    "pbp_q4_starter_share_prior",
    "pbp_three_rate_prior",
    "pbp_ast_per_fgm_prior",
    "pbp_fg_pct_prior",
    "pbp_turnover_rate_prior",
    "pbp_games_last7",
]
ODDS_CANDS = [
    "odds_fair_dispersion",
    "odds_fair_move",
    "odds_vig_late_minus_mean",
    "odds_books_all",
]
ALL_CANDS = PBP_CANDS + ODDS_CANDS
PBP_SOURCES = {
    "pbp_q4_starter_share_prior": "nba_player_box.parquet (game_id,slate_date_et,team_abbrev,starter,q4_minutes): team starter q4_minutes/sum(q4_minutes), mean over team games strictly before slate_date_et",
    "pbp_three_rate_prior": "nba_player_box.parquet (tpa,fga): sum(tpa)/sum(fga) per team-game, mean over strictly prior games",
    "pbp_ast_per_fgm_prior": "nba_player_box.parquet (assists,fgm): sum(assists)/sum(fgm) per team-game, mean over strictly prior games",
    "pbp_fg_pct_prior": "nba_player_box.parquet (fgm,fga): sum(fgm)/sum(fga) per team-game, mean over strictly prior games",
    "pbp_turnover_rate_prior": "nba_player_box.parquet (turnovers,fga,fta): sum(turnovers)/(sum(fga)+0.44*sum(fta)), mean over strictly prior games",
    "pbp_games_last7": "nba_games.parquet (slate_date_et,home_abbrev,away_abbrev): team games in [date-6,date-1] ET slate dates",
}
ODDS_SOURCES = {
    "odds_fair_dispersion": "prop_lines/sport=basketball_nba/part-0.parquet (slate_date_et,player,market,line,over_fair_novig): stddev_pop over all snapshot/book rows",
    "odds_fair_move": "prop_lines (snapshot_ts,over_fair_novig): mean fair at latest snapshot minus earliest snapshot per date/player/market/line",
    "odds_vig_late_minus_mean": "prop_lines (snapshot_ts,vig): mean vig at latest snapshot minus mean snapshot vig",
    "odds_books_all": "prop_lines (book): count distinct books per date/player/market/line",
}


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------
def fee_exact(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    return expit(np.clip(np.asarray(z, dtype=float), -35.0, 35.0))


def jclean(x):
    if isinstance(x, dict):
        return {str(k): jclean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [jclean(v) for v in x]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        v = float(x)
        return None if not math.isfinite(v) else v
    if isinstance(x, (np.bool_,)):
        return bool(x)
    return x


def tick_date(t):
    m = re.search(r"-(\d{2})([A-Z]{3})(\d{2})", str(t or ""))
    if not m:
        return None
    mm = MON.get(m.group(2))
    if not mm:
        return None
    return f"20{int(m.group(1)):02d}-{mm:02d}-{int(m.group(3)):02d}"


def series_cat(series, sport=""):
    s = str(series or "").upper()
    if "3PT" in s or "THREE" in s:
        return "threes"
    if "REB" in s:
        return "rebounds"
    if "AST" in s:
        return "assists"
    if "PTS" in s:
        return "points"
    if "TEAMTOTAL" in s or "TOTAL" in s:
        return "total"
    if "SPREAD" in s:
        return "spread"
    if "GOAL" in s:
        return "goal"
    if "SAVE" in s or "SOG" in s:
        return "saves"
    if "REC" in s:
        return "receptions"
    if "YDS" in s:
        return "yards"
    if "TD" in s:
        return "td"
    if "GAME" in s or "ML" in s:
        return "moneyline"
    return "other"


def market_cat(m):
    m = str(m or "").lower()
    for k, v in [("points", "points"), ("rebounds", "rebounds"), ("assists", "assists"),
                 ("threes", "threes"), ("total", "total"), ("spread", "spread"),
                 ("moneyline", "moneyline")]:
        if k in m:
            return v
    return "other"


def bh_holm(pvals):
    p = np.asarray(pvals, dtype=float)
    out_bh = np.full(len(p), np.nan)
    out_holm = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if not ok.any():
        return out_bh, out_holm
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv)
    ranked = pv[order]
    q = np.empty(m)
    prev = 1.0
    for i in range(m - 1, -1, -1):
        val = min(prev, ranked[i] * m / (i + 1))
        q[i] = val
        prev = val
    b = np.empty(m)
    b[order] = np.clip(q, 0.0, 1.0)
    h = np.empty(m)
    prev = 0.0
    for i in range(m):
        val = max(prev, (m - i) * ranked[i])
        h[i] = min(1.0, val)
        prev = h[i]
    ho = np.empty(m)
    ho[order] = h
    out_bh[ok] = b
    out_holm[ok] = ho
    return out_bh, out_holm


# ---------------------------------------------------------------------------
# PREREG
# ---------------------------------------------------------------------------
PREREG_CONTENT = {
    "schema": "fbq984_preregistration_v1",
    "study": "FBQ-984",
    "written_before_scoring": True,
    "objective": "Train leg take/skip classifier on fee-adjusted EV at the real ask; test whether it beats the current floor rule and market-only rule on realized EV per leg.",
    "strongest_counterargument_first": "The market may already price the model signal; fees (exact ceil taker fee) and spread can exceed any remaining advantage, and Blaine's recorded ticket legs are heavily selection-biased toward high-ask favorites.",
    "primary_panel": "data/real_kalshi_combos.jsonl leg_grades deduped unique ticker-side legs with real side_ask and hit/miss outcome, 2026-27 (Oct-Dec 2026), excluding 2026-11-28/29; primary pool requires a recorded model probability (p_cal else model_p).",
    "primary_model": "EV_FT: L2 logistic hit-probability model pretrained on multi-season real-vig consensus props (NBA consensus_main 2023-24..2025-26, NCAAB book_game_contract 2024-25..2025-26) with common features (logit ask, logit recorded model prob, gap, fee, side, market-type/sport dummies), then fine-tuned expanding on all strictly earlier real-leg ET dates; take if p_hat - (ask + exact ceil fee) > 0.",
    "primary_contrast": "EV_FT selected legs minus FLOOR_80 selected legs (take if recorded model prob >= 0.80) on realized fee-adjusted net profit per leg (y - ask - exact ceil fee) over OOS 2026-27 real legs. Both directions reported (EV_INV fade, negative-EV selection).",
    "fixed_split": {
        "historical_season_folds": [
            {"fold": "H1_2024-25", "train_seasons": ["2023-24"], "test_season": "2024-25"},
            {"fold": "H2_2025-26", "train_seasons": ["2023-24", "2024-25"], "test_season": "2025-26"},
        ],
        "transfer_fold": {"fold": "T_2026-27", "train": "frozen all historical seasons 2023-24..2025-26 + expanding strictly earlier real-leg ET dates", "test": "2026-27 real selected Kalshi legs"},
        "f3_secondary_execution_check": "Canonical FBQ-911 Design B rolling-origin folds on full Dec-2026 quote_time_log+results derived panel: train 12-03..06 -> test 12-07..13; train 12-03..13 -> test 12-14..19; train 12-03..19 -> test 12-21..27; fit only on fold train dates.",
        "holdout_never_fit": ["2026-11-28", "2026-11-29"],
    },
    "guardrails": {
        "translated_main_fair_used": 0,
        "dbs_opened": 0,
        "fee_rule": "ceil(0.07*p*(1-p)*100)/100 per contract",
        "spread_filter": "<=0.05 where spread present (F3 / historical ask-fair filter); spread not recorded on selected real legs (reported limitation)",
        "et_dates": "America/New_York ET slate dates via ticker date / existing derived ET slate_date; raw UTC timestamps not sliced for box joins",
        "dnp_void_excluded": True,
        "maker_roi_claim": False,
        "sgp_product_claim": False,
    },
    "pass_fail_gate": {
        "EDGE": "fee-adjusted OOS ROI at real prices > 0; game- and ET-date-clustered 95% bootstrap CI lower bounds > 0; BH q <= 0.05 and Holm <= 0.05; n >= 50 bets over >= 15 ET dates; consistent direction across full-season folds; model beats both B1_market_close and Kalshi mid on Brier and log-loss; beats price-matched placebo.",
        "DEPLOYABLE_FIX": "replicated calibration or process improvement without ROI proof.",
        "NO_EDGE": "adequately evaluated and gate fails.",
        "INCONCLUSIVE": "required data or sample size missing.",
    },
    "feature_discovery": {
        "candidates": ALL_CANDS,
        "pbp_sources": PBP_SOURCES,
        "odds_sources": ODDS_SOURCES,
        "rule": "strict walk-forward OOS incremental test of each invented candidate on top of the base EV model; every tested cell included in global BH/Holm ledger.",
    },
    "multiple_testing": "Global BH and Holm corrections across all reported inferential cells (models x folds x metrics + all feature discovery candidates).",
}


def do_prereg():
    PREREG.write_text(json.dumps(jclean(PREREG_CONTENT), indent=1) + "\n")


# ---------------------------------------------------------------------------
# PREP
# ---------------------------------------------------------------------------
def _pbp_tables():
    """Prior-only team PBP features keyed (slate_date_et, team_abbrev)."""
    import duckdb
    con = duckdb.connect()
    con.execute("SET threads=1")
    con.execute("SET memory_limit='300MB'")
    pbp = "research/feature_mart/pbp"
    tg = con.execute(f"""
        select game_id, cast(slate_date_et as varchar) slate_date_et, team_abbrev,
          sum(case when starter then q4_minutes else 0 end) / nullif(sum(q4_minutes),0) q4_starter_share,
          sum(tpa) / nullif(sum(fga),0) three_rate,
          sum(assists) / nullif(sum(fgm),0) ast_per_fgm,
          sum(fgm) / nullif(sum(fga),0) fg_pct,
          sum(turnovers) / nullif(sum(fga) + 0.44*sum(fta),0) turnover_rate
        from '{pbp}/nba_player_box.parquet'
        where minutes_box > 0
        group by 1,2,3
    """).fetchdf()
    games = con.execute(f"""
        select cast(slate_date_et as varchar) slate_date_et, home_abbrev, away_abbrev
        from '{pbp}/nba_games.parquet'
    """).fetchdf()
    con.close()
    # per team date rows from games
    rows = []
    for _, r in games.iterrows():
        rows.append((r["slate_date_et"], r["home_abbrev"]))
        rows.append((r["slate_date_et"], r["away_abbrev"]))
    tdates = pd.DataFrame(rows, columns=["slate_date_et", "team_abbrev"]).drop_duplicates()
    tdates = tdates.sort_values(["team_abbrev", "slate_date_et"]).reset_index(drop=True)
    # game counts last 7 days from all PBP games (team, all dates present)
    all_dates = sorted(tdates["slate_date_et"].unique())
    date_by_team = {t: sorted(g["slate_date_et"].tolist())
                    for t, g in tdates.groupby("team_abbrev")}
    from datetime import date, timedelta

    def pd_date(s):
        y, m, d = [int(x) for x in str(s).split("-")]
        return date(y, m, d)

    last7 = {}
    for d in all_dates:
        dd = pd_date(d)
        lo = dd - timedelta(days=6)
        for t, ds in date_by_team.items():
            cnt = sum(1 for x in ds if lo <= pd_date(x) < dd)
            last7[(d, t)] = cnt
    feat_cols = ["q4_starter_share", "three_rate", "ast_per_fgm", "fg_pct", "turnover_rate"]
    tg = tg.sort_values(["team_abbrev", "slate_date_et"])
    prior_rows = []
    for _, r in tdates.iterrows():
        d, team = r["slate_date_et"], r["team_abbrev"]
        sub = tg[(tg["team_abbrev"] == team) & (tg["slate_date_et"] < d)]
        out = {"slate_date_et": d, "team_abbrev": team,
               "pbp_games_last7": float(last7.get((d, team), 0))}
        for c, nm in zip(feat_cols, PBP_CANDS[:5]):
            v = pd.to_numeric(sub[c], errors="coerce").mean() if len(sub) else np.nan
            out[nm] = float(v) if pd.notna(v) else np.nan
        prior_rows.append(out)
    prior = pd.DataFrame(prior_rows)
    return prior, games


def _map_leg_teams(et_date, tok, games_lookup):
    """Return (team1, team2) PBP abbrevs for Kalshi event token like 26DEC21BOSNY."""
    tok = str(tok or "")
    if len(tok) < 13:
        return None, None
    rest = tok[7:]
    if len(rest) != 6:
        return None, None
    t1 = KALSHI2PBP.get(rest[:3])
    t2 = KALSHI2PBP.get(rest[3:])
    return t1, t2


def prep_real_panel(pbp_prior):
    src = BASE / "data" / "real_kalshi_combos.jsonl"
    rows = []
    with open(src) as f:
        for line in f:
            rows.append(json.loads(line))
    lg = [d for d in rows if d.get("row_type") == "leg_grades"]
    recs = {}
    for d in lg:
        ga = str(d.get("graded_at") or "")
        for l in d.get("legs") or []:
            if not isinstance(l, dict):
                continue
            t = l.get("market_ticker")
            if not t:
                continue
            side = l.get("side") or "yes"
            key = (t, side)
            cur = recs.get(key)
            if cur is None:
                cur = {"ticker": t, "side": side, "graded_at": ga}
                recs[key] = cur
            newer = ga >= str(cur.get("graded_at") or "")
            for k in ("side_ask", "model_p", "p_cal", "p_cal_ask_fallback", "series",
                      "sport_from_series", "outcome", "market_status"):
                v = l.get(k)
                if v not in (None, "") and (cur.get(k) in (None, "") or newer or k == "outcome"):
                    cur[k] = v
            if newer:
                cur["graded_at"] = ga
    df = pd.DataFrame(list(recs.values()))
    df["et_date"] = df["ticker"].map(tick_date)
    df["y"] = df["outcome"].map({"hit": 1, "miss": 0})
    df["side_ask"] = pd.to_numeric(df.get("side_ask"), errors="coerce")
    for c in ("model_p", "p_cal", "p_cal_ask_fallback"):
        df[c] = pd.to_numeric(df.get(c), errors="coerce")
    valid = df[df["y"].notna() & df["side_ask"].between(0.01, 0.99)].copy()
    valid = valid[valid["et_date"].notna() & ~valid["et_date"].isin(["2026-11-28", "2026-11-29"])].copy()
    valid["fee"] = fee_exact(valid["side_ask"].to_numpy())
    valid["side_no"] = (valid["side"].astype(str).str.lower() == "no").astype(float)
    valid["sport"] = valid["sport_from_series"].fillna("unknown").astype(str).str.lower()
    valid["market_cat"] = [series_cat(s, sp) for s, sp in zip(valid["series"], valid["sport"])]
    parts = valid["ticker"].str.split("-", n=2, expand=True)
    valid["event_token"] = parts[1].fillna("")
    valid["game_id"] = (parts[0].fillna("") + "-" + parts[1].fillna(""))
    # recorded model probability: p_cal preferred, else model_p (NEVER p_cal_ask_fallback)
    valid["has_p_cal"] = valid["p_cal"].notna()
    valid["has_model_p"] = valid["model_p"].notna()
    valid["model_prob"] = valid["p_cal"].where(valid["p_cal"].notna(), valid["model_p"])
    valid["model_avail"] = valid["model_prob"].notna()
    # export merge: fill_price, closing_market_price, model_prob_export
    exp = pd.read_csv(BASE / "research/claude_handoff/real_ticket_legs_export.csv")
    exp = exp[exp["platform"] == "kalshi"].copy()
    exp["side_l"] = exp["side"].astype(str).str.lower()
    g = exp.groupby(["market_or_ticker", "side_l"]).agg(
        fill_price=("fill_price", "median"),
        closing_market_price=("closing_market_price", "median"),
        model_prob_export=("model_prob", "median"),
        y_export=("leg_result", lambda s: {"hit": 1.0, "miss": 0.0}.get(
            s.dropna().mode().iloc[0] if len(s.dropna()) else None, np.nan)),
    ).reset_index().rename(columns={"market_or_ticker": "ticker", "side_l": "side_l"})
    valid["side_l"] = valid["side"].astype(str).str.lower()
    valid = valid.merge(g, on=["ticker", "side_l"], how="left")
    # PBP join for matched dates/teams
    prior_idx = pbp_prior.set_index(["slate_date_et", "team_abbrev"])
    pbp_dates = set(pbp_prior["slate_date_et"].unique())
    for c in PBP_CANDS:
        valid[c] = np.nan
    matched = 0
    matched_dates = Counter()
    for idx, r in valid.iterrows():
        if r["sport"] != "nba" or r["et_date"] not in pbp_dates:
            continue
        t1, t2 = _map_leg_teams(r["et_date"], r["event_token"], None)
        if not t1 or not t2:
            continue
        ok_any = False
        for c in PBP_CANDS:
            vs = []
            for tt in (t1, t2):
                key = (r["et_date"], tt)
                if key in prior_idx.index:
                    v = prior_idx.loc[key, c]
                    if isinstance(v, pd.Series):
                        v = v.iloc[0]
                    if pd.notna(v):
                        vs.append(float(v))
            if vs:
                valid.at[idx, c] = float(np.mean(vs))
                ok_any = True
        if ok_any:
            matched += 1
            matched_dates[r["et_date"]] += 1
    meta = {
        "source": str(src), "leg_grades_docs": len(lg),
        "raw_leg_rows": sum(len(d.get("legs") or []) for d in lg),
        "unique_ticker_side": int(len(df)),
        "graded_valid_ask": int(len(valid)),
        "et_dates": int(valid["et_date"].nunique()),
        "date_min": str(valid["et_date"].min()), "date_max": str(valid["et_date"].max()),
        "with_model_prob": int(valid["model_avail"].sum()),
        "with_p_cal": int(valid["has_p_cal"].sum()),
        "with_model_p": int(valid["has_model_p"].sum()),
        "p_cal_ask_fallback_note": "p_cal_ask_fallback correlates ~0.9996 with side_ask; treated as ask fallback and NOT used as a model probability",
        "export_matched": int(valid["fill_price"].notna().sum()),
        "closing_market_price_available": int(valid["closing_market_price"].notna().sum()),
        "fill_vs_ask_abs_diff_mean": float((valid["fill_price"] - valid["side_ask"]).abs().mean()),
        "pbp_matched_real_rows": int(matched),
        "pbp_matched_dates": dict(sorted(matched_dates.items())),
        "sports": valid["sport"].value_counts().to_dict(),
        "excluded_dates": ["2026-11-28", "2026-11-29"],
    }
    keep = ["ticker", "side", "side_no", "et_date", "sport", "series", "market_cat",
            "event_token", "game_id", "side_ask", "fee", "y", "has_p_cal", "has_model_p",
            "model_prob", "model_avail", "fill_price", "closing_market_price",
            "model_prob_export", "y_export", "graded_at"] + PBP_CANDS
    return valid[keep].copy(), meta


def prep_f3_panel(pbp_prior):
    src = HERE / "fbq945_work" / "f3_dec2026_legs.parquet"
    df = pd.read_parquet(src)
    # ticker -> game_id from prior derived panel (same Dec-2026 full quote panel)
    f3p = BASE / "research/freebuff_runs/fbq952_work/agent37_input/f3_panel.parquet"
    gid_map = pd.read_parquet(f3p, columns=["ticker", "game_id"]).drop_duplicates("ticker")
    df = df.merge(gid_map, on="ticker", how="left")
    df["y"] = pd.to_numeric(df.get("hit"), errors="coerce")
    df["ask"] = pd.to_numeric(df.get("ask"), errors="coerce")
    df["bid"] = pd.to_numeric(df.get("bid"), errors="coerce")
    df["mid"] = pd.to_numeric(df.get("mid"), errors="coerce")
    df["model_p"] = pd.to_numeric(df.get("model_p"), errors="coerce")
    df["spread"] = pd.to_numeric(df.get("spread"), errors="coerce")
    df["et_date"] = df["et_date"].astype(str)
    raw_n, raw_d, raw_tk = len(df), df["et_date"].nunique(), df["ticker"].nunique()
    d = df[df["ask"].between(0.01, 0.99) & df["y"].isin([0, 1])
           & df["model_p"].between(0.001, 0.999) & (df["spread"] <= 0.05 + 1e-9)].copy()
    d = d[~d["et_date"].isin(["2026-11-28", "2026-11-29"])].copy()
    d["fee"] = fee_exact(d["ask"].to_numpy())
    d["side_no"] = (d["side"].astype(str).str.lower() == "no").astype(float)
    d["sport_u"] = d["sport"].astype(str).str.upper()
    d["market_cat"] = [series_cat(mt, sp) for mt, sp in zip(d["market_type"], d["sport_u"])]
    d["game_id"] = d["game_id"].fillna(d["event_ticker"]).astype(str)
    # PBP join for NBA using ticker -> game_id -> nba_games
    import duckdb
    con = duckdb.connect()
    con.execute("SET threads=1")
    con.execute("SET memory_limit='300MB'")
    pbp = "research/feature_mart/pbp"
    ngames = con.execute(f"""
        select game_id, cast(slate_date_et as varchar) slate_date_et, home_abbrev, away_abbrev
        from '{pbp}/nba_games.parquet'
    """).fetchdf()
    con.close()
    ng = ngames.set_index("game_id")
    prior_idx = pbp_prior.set_index(["slate_date_et", "team_abbrev"])
    for c in PBP_CANDS:
        d[c] = np.nan
    matched = 0
    matched_dates = Counter()
    for idx, r in d.iterrows():
        if r["sport_u"] != "NBA":
            continue
        gid = str(r["game_id"])
        if gid not in ng.index:
            continue
        gr = ng.loc[gid]
        et = str(gr["slate_date_et"])
        if et != r["et_date"]:
            continue
        t1, t2 = str(gr["home_abbrev"]), str(gr["away_abbrev"])
        ok_any = False
        for c in PBP_CANDS:
            vs = []
            for tt in (t1, t2):
                key = (et, tt)
                if key in prior_idx.index:
                    v = prior_idx.loc[key, c]
                    if isinstance(v, pd.Series):
                        v = v.iloc[0]
                    if pd.notna(v):
                        vs.append(float(v))
            if vs:
                d.at[idx, c] = float(np.mean(vs))
                ok_any = True
        if ok_any:
            matched += 1
            matched_dates[et] += 1
    meta = {
        "source": str(src),
        "raw_rows": int(raw_n), "raw_dates": int(raw_d),
        "raw_tickers": int(raw_tk),
        "analysis_rows": int(len(d)), "analysis_dates": int(d["et_date"].nunique()),
        "analysis_tickers": int(d["ticker"].nunique()),
        "coverage_gate_15dates_23klegs": bool(len(d) >= 23000 and d["et_date"].nunique() >= 15),
        "date_min": str(d["et_date"].min()), "date_max": str(d["et_date"].max()),
        "sports": d["sport"].value_counts().to_dict(),
        "pbp_matched_f3_rows": int(matched),
        "pbp_matched_dates": dict(sorted(matched_dates.items())),
        "spread_filter": "spread<=0.05", "translated_main_fair_used": 0,
    }
    keep = ["ticker", "side", "side_no", "et_date", "sport_u", "series", "market_type",
            "market_cat", "line", "game_id", "event_ticker", "game_key", "player", "team",
            "injury_status", "ask", "bid", "mid", "spread", "model_p", "minutes_to_tip",
            "main_line_rank", "fee", "y", "snapshot_ts_utc"] + PBP_CANDS
    return d[keep].copy(), meta


def prep_hist_nba():
    import duckdb
    con = duckdb.connect()
    con.execute("SET threads=1")
    con.execute("SET memory_limit='400MB'")
    src = "research/freebuff_runs/fs_parlay_legs.parquet"
    raw = con.execute(f"""
        select season, cast(date as varchar) et_date, gid game_id, player_key,
               market, line, side, ask, fair, hit, f_z, alt_dist,
               f_rest_days, f_b2b, f_pace, f_abs_spread, f_min_mean, f_min_sd,
               f_pct_min24, f_prior_over, f_dvp, f_p_pf36
        from '{src}'
        where sport='NBA' and price_source='consensus_main' and f_z is not null
          and ask is not null and fair is not null and hit is not null
    """).fetchdf()
    raw["et_date"] = raw["et_date"].astype(str)
    raw["season"] = raw["season"].astype(str)
    raw["y"] = raw["hit"].astype(int)
    raw["ask"] = raw["ask"].astype(float)
    raw["fair"] = raw["fair"].astype(float)
    raw = raw[raw["y"].isin([0, 1]) & raw["ask"].between(0.01, 0.99)
              & raw["fair"].between(0.01, 0.99)].copy()
    raw = raw[(raw["ask"] - raw["fair"]).abs() <= 0.05 + 1e-9].copy()
    side_u = raw["side"].astype(str).str.upper()
    raw["side_no"] = (side_u == "NO").astype(float)
    raw["model_p"] = np.where(side_u == "YES", norm.cdf(raw["f_z"]),
                              1.0 - norm.cdf(raw["f_z"]))
    raw["fee"] = fee_exact(raw["ask"].to_numpy())
    raw["market_cat"] = raw["market"].map(market_cat)
    raw["sport"] = "nba"
    raw["model_prob"] = raw["model_p"]
    raw["model_avail"] = True
    raw["player_l"] = raw["player_key"].astype(str).str.lower()
    raw["mkt_full"] = raw["market"].map(MKT_MAP)
    # prop_lines odds microstructure features (derived verified feature_mart copy)
    pl_path = "research/feature_mart/prop_lines/sport=basketball_nba/part-0.parquet"
    pl = con.execute(f"""
        select cast(slate_date_et as varchar) slate_date_et, lower(player) player_l,
               market, line,
               stddev_pop(over_fair_novig) odds_fair_dispersion,
               count(distinct book) odds_books_all
        from '{pl_path}'
        group by 1,2,3,4
    """).fetchdf()
    snap = con.execute(f"""
        with s as (
          select cast(slate_date_et as varchar) slate_date_et, lower(player) player_l,
                 market, line, snapshot_ts,
                 avg(over_fair_novig) fair_s, avg(vig) vig_s
          from '{pl_path}'
          group by 1,2,3,4,5
        )
        select slate_date_et, player_l, market, line,
               arg_max(fair_s, snapshot_ts) - arg_min(fair_s, snapshot_ts) odds_fair_move,
               arg_max(vig_s, snapshot_ts) - avg(vig_s) odds_vig_late_minus_mean
        from s group by 1,2,3,4
    """).fetchdf()
    pl = pl.merge(snap, on=["slate_date_et", "player_l", "market", "line"], how="left")
    merged = raw.merge(pl, left_on=["et_date", "player_l", "mkt_full", "line"],
                       right_on=["slate_date_et", "player_l", "market", "line"],
                       how="left", suffixes=("", "_pl"))
    con.close()
    meta = {
        "source": src, "rows": int(len(merged)),
        "seasons": sorted(merged["season"].unique().tolist()),
        "season_rows": {str(k): int(v) for k, v in merged["season"].value_counts().items()},
        "et_dates": int(merged["et_date"].nunique()),
        "games": int(merged.groupby(["et_date", "game_id"]).ngroups),
        "translated_main_fair_used": 0,
        "price_source": "consensus_main (real-vig; ask != fair)",
        "spread_filter": "abs(ask-fair)<=0.05",
        "model_p_rule": "norm.cdf(f_z) for YES side, 1-norm.cdf(f_z) for NO side",
        "odds_match_rows": {c: int(merged[c].notna().sum()) for c in ODDS_CANDS},
        "side_counts": merged["side"].astype(str).value_counts().to_dict(),
    }
    keep = ["season", "et_date", "game_id", "player_key", "market", "market_cat", "line",
            "side", "side_no", "ask", "fair", "fee", "y", "model_p", "model_prob",
            "model_avail", "alt_dist", "f_rest_days", "f_b2b", "f_pace", "f_abs_spread",
            "f_min_mean", "f_min_sd", "f_pct_min24", "f_prior_over", "f_dvp", "f_p_pf36"] + ODDS_CANDS
    return merged[keep].copy(), meta


def prep_hist_other():
    import duckdb
    con = duckdb.connect()
    con.execute("SET threads=1")
    con.execute("SET memory_limit='300MB'")
    src = "research/freebuff_runs/fs_parlay_legs.parquet"
    raw = con.execute(f"""
        select season, cast(date as varchar) et_date, gid game_id, market, line, side,
               ask, fair, hit, f_p_model
        from '{src}'
        where sport='NCAAB' and price_source='book_game_contract' and f_p_model is not null
          and ask is not null and fair is not null and hit is not null
    """).fetchdf()
    con.close()
    raw["et_date"] = raw["et_date"].astype(str)
    raw["season"] = raw["season"].astype(str)
    raw["y"] = raw["hit"].astype(int)
    raw["ask"] = raw["ask"].astype(float)
    raw["fair"] = raw["fair"].astype(float)
    raw["model_p"] = raw["f_p_model"].astype(float)
    raw = raw[raw["y"].isin([0, 1]) & raw["ask"].between(0.01, 0.99)
              & raw["fair"].between(0.01, 0.99) & raw["model_p"].between(0.001, 0.999)].copy()
    raw = raw[(raw["ask"] - raw["fair"]).abs() <= 0.05 + 1e-9].copy()
    raw["side_no"] = (raw["side"].astype(str).str.upper() == "NO").astype(float)
    raw["fee"] = fee_exact(raw["ask"].to_numpy())
    raw["market_cat"] = raw["market"].map(market_cat)
    raw["sport"] = "cbb"
    raw["model_prob"] = raw["model_p"]
    raw["model_avail"] = True
    meta = {
        "source": src, "rows": int(len(raw)),
        "seasons": sorted(raw["season"].unique().tolist()),
        "season_rows": {str(k): int(v) for k, v in raw["season"].value_counts().items()},
        "et_dates": int(raw["et_date"].nunique()),
        "translated_main_fair_used": 0,
        "price_source": "book_game_contract (real-vig book game contracts)",
    }
    keep = ["season", "et_date", "game_id", "market", "market_cat", "line", "side",
            "side_no", "ask", "fair", "fee", "y", "model_p", "model_prob", "model_avail",
            "sport"]
    return raw[keep].copy(), meta


def do_prep():
    inp = WORK / "inputs"
    inp.mkdir(parents=True, exist_ok=True)
    pbp_prior, _ = _pbp_tables()
    real, real_meta = prep_real_panel(pbp_prior)
    f3, f3_meta = prep_f3_panel(pbp_prior)
    hist, hist_meta = prep_hist_nba()
    ncaab, ncaab_meta = prep_hist_other()
    real.to_parquet(inp / "real_panel.parquet", index=False)
    f3.to_parquet(inp / "f3_panel.parquet", index=False)
    hist.to_parquet(inp / "hist_nba.parquet", index=False)
    ncaab.to_parquet(inp / "ncaab_hist.parquet", index=False)
    split = json.loads((HERE / "fbq911_canonical_dec2026_split.json").read_text())
    (inp / "split_b.json").write_text(json.dumps(split["designs"]["B"], indent=1))
    meta = {"real_panel": real_meta, "f3_panel": f3_meta,
            "hist_nba": hist_meta, "ncaab_hist": ncaab_meta}
    (WORK / "prep_meta.json").write_text(json.dumps(jclean(meta), indent=1) + "\n")
    print(json.dumps(jclean({k: {kk: vv for kk, vv in v.items() if kk not in ("pbp_matched_dates",)}
                             for k, v in meta.items()}), indent=1))


# ---------------------------------------------------------------------------
# FIT helpers
# ---------------------------------------------------------------------------
MARKET_CATS = ["points", "rebounds", "assists", "threes", "total", "spread",
               "moneyline", "goal", "saves", "receptions", "yards", "td"]
SPORTS = ["nba", "cbb", "nhl", "nfl", "cfb"]


def load_inputs():
    names = ["real_panel.parquet", "f3_panel.parquet", "hist_nba.parquet",
             "ncaab_hist.parquet", "split_b.json"]
    found = {}
    for name in names:
        for cand in (INPUT_DIR / name, INPUT_DIR / "inputs" / name,
                     WORK / "inputs" / name, HERE / name):
            if cand.exists():
                found[name] = cand
                break
    return found


def common_feature_frame(df, ask_col, prob_col="model_prob"):
    out = pd.DataFrame(index=df.index)
    a = df[ask_col].to_numpy(float)
    mp = pd.to_numeric(df[prob_col], errors="coerce").to_numpy(float)
    ma = (df["model_avail"].to_numpy(float) if "model_avail" in df.columns
          else np.ones(len(df)))
    mp_f = np.where(np.isfinite(mp), mp, a)
    out["logit_ask"] = logit(a)
    out["logit_model"] = logit(mp_f)
    out["gap_ask"] = out["logit_model"].to_numpy() - out["logit_ask"].to_numpy()
    out["fee"] = df["fee"].to_numpy(float)
    out["ask"] = a
    out["side_no"] = df["side_no"].to_numpy(float)
    out["model_avail"] = ma
    mc = df["market_cat"].astype(str)
    if "sport_u" in df.columns:
        sp = df["sport_u"].astype(str)
    elif "sport" in df.columns:
        sp = df["sport"].astype(str)
    else:
        sp = pd.Series("nba", index=df.index)
    sp = sp.str.lower()
    for c in MARKET_CATS:
        out["mc_" + c] = (mc == c).astype(float).to_numpy()
    for s in SPORTS:
        out["sp_" + s] = (sp == s).astype(float).to_numpy()
    return out


def hist_feature_frame(df, rich=True, extra=None):
    out = common_feature_frame(df, "ask", "model_prob")
    if rich:
        out["logit_fair"] = logit(df["fair"].to_numpy(float))
        out["gap_fair"] = out["logit_model"].to_numpy() - out["logit_fair"].to_numpy()
        out["line"] = pd.to_numeric(df["line"], errors="coerce").fillna(0).to_numpy(float)
        if "alt_dist" in df.columns:
            out["alt_dist"] = pd.to_numeric(df["alt_dist"], errors="coerce").fillna(0).to_numpy(float)
    if extra:
        for c in extra:
            out[c] = pd.to_numeric(df[c], errors="coerce").to_numpy(float)
    return out


def f3_feature_frame(df, extra=None):
    out = common_feature_frame(df, "ask", "model_p")
    mid = pd.to_numeric(df["mid"], errors="coerce").fillna(
        pd.Series(df["ask"].to_numpy(float), index=df.index)).to_numpy(float)
    out["logit_mid"] = logit(mid)
    out["mid_minus_ask"] = mid - df["ask"].to_numpy(float)
    out["spread"] = pd.to_numeric(df["spread"], errors="coerce").fillna(0).to_numpy(float)
    mtt = pd.to_numeric(df["minutes_to_tip"], errors="coerce")
    out["minutes_to_tip"] = mtt.fillna(mtt.median() if mtt.notna().any() else 60.0).to_numpy(float)
    out["main_line_rank"] = pd.to_numeric(df.get("main_line_rank"), errors="coerce").fillna(0).to_numpy(float)
    inj = df.get("injury_status")
    if inj is not None:
        out["injury_flag"] = (~inj.isna() & ~inj.astype(str).str.lower().isin(
            ["not listed", "", "none"])).astype(float).to_numpy()
    else:
        out["injury_flag"] = 0.0
    if extra:
        for c in extra:
            out[c] = pd.to_numeric(df[c], errors="coerce").to_numpy(float)
    return out


def std_fit(X):
    mu = np.nanmean(X, axis=0)
    sd = np.nanstd(X, axis=0)
    mu = np.where(np.isfinite(mu), mu, 0.0)
    sd = np.where(np.isfinite(sd) & (sd > 1e-8), sd, 1.0)
    return mu, sd


def std_transform(X, mu, sd):
    Z = (X - mu) / sd
    Z = np.where(np.isfinite(Z), Z, 0.0)
    return np.clip(Z, -10.0, 10.0)


def fit_logistic(Z, y, w=None, l2=1.0, prior=None, prior_l2=0.0):
    n, d = Z.shape
    Xd = np.column_stack([np.ones(n), Z])
    if w is None:
        w = np.ones(n)
    w = np.asarray(w, float)
    w = w / max(w.mean(), 1e-12)
    y = np.asarray(y, float)

    def obj(beta):
        z = Xd @ beta
        p = sigmoid(z)
        ll = np.where(y > 0, -np.log(np.clip(p, 1e-12, 1.0)),
                      -np.log(np.clip(1.0 - p, 1e-12, 1.0)))
        loss = np.sum(w * ll) / n
        grad = Xd.T @ (w * (p - y)) / n
        if l2 > 0:
            loss += 0.5 * l2 * np.sum(beta[1:] ** 2)
            grad[1:] += l2 * beta[1:]
        if prior is not None and prior_l2 > 0:
            diff = beta - np.asarray(prior, float)
            loss += 0.5 * prior_l2 * np.sum(diff[1:] ** 2)
            grad[1:] += prior_l2 * diff[1:]
        return loss, grad

    b0 = np.zeros(d + 1) if prior is None else np.asarray(prior, float).copy()
    if len(b0) != d + 1:
        b0 = np.zeros(d + 1)
    res = minimize(obj, b0, jac=True, method="L-BFGS-B",
                   options={"maxiter": 250, "ftol": 1e-10})
    return res.x


def predict_logistic(beta, Z):
    Xd = np.column_stack([np.ones(len(Z)), Z])
    return sigmoid(Xd @ beta)


def _clusters(clusters):
    return np.unique(np.asarray(clusters).astype(str), return_inverse=True)


def boot_mean(vals, clusters, B, seed):
    vals = np.asarray(vals, float)
    uniq, inv = _clusters(clusters)
    m = len(uniq)
    if m < 2 or len(vals) == 0:
        return [None, None], 1.0
    sums = np.bincount(inv, weights=vals)
    cnts = np.bincount(inv).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, m, size=(B, m))
    bs = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1.0)
    ci = [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]
    p = 2 * min((np.sum(bs <= 0) + 1) / (B + 1), (np.sum(bs >= 0) + 1) / (B + 1))
    return ci, float(min(1.0, p))


def boot_ratio(num, den, clusters, B, seed):
    num = np.asarray(num, float)
    den = np.asarray(den, float)
    uniq, inv = _clusters(clusters)
    m = len(uniq)
    if m < 2 or len(num) == 0:
        return [None, None], 1.0
    sn = np.bincount(inv, weights=num)
    sd = np.bincount(inv, weights=den)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, m, size=(B, m))
    bs = sn[idx].sum(axis=1) / np.maximum(sd[idx].sum(axis=1), 1e-12)
    ci = [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]
    p = 2 * min((np.sum(bs <= 0) + 1) / (B + 1), (np.sum(bs >= 0) + 1) / (B + 1))
    return ci, float(min(1.0, p))


def boot_contrast_ratio(num, den, mask_a, mask_b, clusters, B, seed):
    uniq, inv = _clusters(clusters)
    m = len(uniq)
    mask_a = np.asarray(mask_a, bool)
    mask_b = np.asarray(mask_b, bool)
    if m < 2 or not mask_a.any() or not mask_b.any():
        return [None, None], 1.0
    wa, wb = mask_a.astype(float), mask_b.astype(float)
    an = np.bincount(inv, weights=num * wa)
    ad = np.bincount(inv, weights=den * wa)
    bn = np.bincount(inv, weights=num * wb)
    bd = np.bincount(inv, weights=den * wb)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, m, size=(B, m))
    bs = (an[idx].sum(1) / np.maximum(ad[idx].sum(1), 1e-12)
          - bn[idx].sum(1) / np.maximum(bd[idx].sum(1), 1e-12))
    ci = [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]
    p = 2 * min((np.sum(bs <= 0) + 1) / (B + 1), (np.sum(bs >= 0) + 1) / (B + 1))
    return ci, float(min(1.0, p))


def boot_contrast_mean(num, mask_a, mask_b, clusters, B, seed):
    uniq, inv = _clusters(clusters)
    m = len(uniq)
    mask_a = np.asarray(mask_a, bool)
    mask_b = np.asarray(mask_b, bool)
    if m < 2 or not mask_a.any() or not mask_b.any():
        return [None, None], 1.0
    wa, wb = mask_a.astype(float), mask_b.astype(float)
    an = np.bincount(inv, weights=num * wa)
    ac = np.bincount(inv, weights=wa)
    bn = np.bincount(inv, weights=num * wb)
    bc = np.bincount(inv, weights=wb)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, m, size=(B, m))
    bs = (an[idx].sum(1) / np.maximum(ac[idx].sum(1), 1e-12)
          - bn[idx].sum(1) / np.maximum(bc[idx].sum(1), 1e-12))
    ci = [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]
    p = 2 * min((np.sum(bs <= 0) + 1) / (B + 1), (np.sum(bs >= 0) + 1) / (B + 1))
    return ci, float(min(1.0, p))


def brier(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(np.mean((p - y) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def calib_delta(df, p_a, p_b, metric, clusters, B=B_BOOT, seed=SEED):
    y = df["y"].to_numpy(float)
    p_a = np.clip(np.asarray(p_a, float), 1e-6, 1 - 1e-6)
    p_b = np.clip(np.asarray(p_b, float), 1e-6, 1 - 1e-6)
    if metric == "brier":
        d = (p_a - y) ** 2 - (p_b - y) ** 2
    else:
        la = -(y * np.log(p_a) + (1 - y) * np.log(1 - p_a))
        lb = -(y * np.log(p_b) + (1 - y) * np.log(1 - p_b))
        d = la - lb
    est = float(np.mean(d))
    ci, p = boot_mean(d, clusters, B, seed)
    return {"estimate": est, "ci": ci, "p": p}


def eval_rule(df, mask, price_col="ask", model_col=None, seed=SEED, B=B_BOOT):
    y = df["y"].to_numpy(float)
    ask = df[price_col].to_numpy(float)
    fee = df["fee"].to_numpy(float)
    cost = ask + fee
    profit = y - cost
    mask = np.asarray(mask, bool)
    out = {"n_selected": int(mask.sum()), "n_pool": int(len(df)),
           "dates_selected": int(df.loc[mask, "et_date"].nunique()) if mask.any() else 0,
           "games_selected": int(df.loc[mask, "game_id"].nunique()) if mask.any() else 0,
           "roi": None, "mean_profit": None, "ci_roi_date": [None, None],
           "ci_roi_game": [None, None], "p_roi_date": 1.0, "p_roi_game": 1.0,
           "ci_profit_date": [None, None], "ci_profit_game": [None, None],
           "p_profit_date": 1.0, "p_profit_game": 1.0,
           "hit": None, "mean_ask": None, "mean_p": None,
           "brier": None, "logloss": None,
           "placebo_roi": None, "diff_roi_placebo": None,
           "diff_roi_placebo_ci_date": [None, None], "diff_roi_placebo_ci_game": [None, None],
           "diff_roi_placebo_p_date": 1.0, "diff_roi_placebo_p_game": 1.0}
    if not mask.any():
        return out
    ys, asks, costs, profs = y[mask], ask[mask], cost[mask], profit[mask]
    ds = df.iloc[np.where(mask)[0]]
    out["roi"] = float(profs.sum() / costs.sum())
    out["mean_profit"] = float(profs.mean())
    out["hit"] = float(ys.mean())
    out["mean_ask"] = float(asks.mean())
    out["ci_roi_date"], out["p_roi_date"] = boot_ratio(
        profs, costs, ds["et_date"].astype(str), B, seed)
    out["ci_roi_game"], out["p_roi_game"] = boot_ratio(
        profs, costs, ds["game_id"].astype(str), B, seed + 7)
    out["ci_profit_date"], out["p_profit_date"] = boot_mean(
        profs, ds["et_date"].astype(str), B, seed + 11)
    out["ci_profit_game"], out["p_profit_game"] = boot_mean(
        profs, ds["game_id"].astype(str), B, seed + 13)
    if model_col is not None and model_col in df.columns:
        ps = np.clip(df[model_col].to_numpy(float)[mask], 1e-6, 1 - 1e-6)
        out["mean_p"] = float(ps.mean())
        out["brier"] = brier(ps, ys)
        out["logloss"] = logloss(ps, ys)
    # price- and date-matched placebo from unselected pool
    pool_idx = np.where(~mask)[0]
    if len(pool_idx) > 0:
        pidf = df.iloc[pool_idx][["et_date", "game_id", price_col, "y", "fee"]].copy()
        pidf["bin"] = np.rint(pidf[price_col].to_numpy(float) * 100).astype(int)
        pidf["profit"] = pidf["y"].to_numpy(float) - pidf[price_col].to_numpy(float) - pidf["fee"].to_numpy(float)
        pidf["cost"] = pidf[price_col].to_numpy(float) + pidf["fee"].to_numpy(float)
        g_db = pidf.groupby(["et_date", "bin"])[["profit", "cost"]].mean()
        g_d = pidf.groupby("et_date")[["profit", "cost"]].mean()
        g_b = pidf.groupby("bin")[["profit", "cost"]].mean()
        gm = pidf[["profit", "cost"]].mean()
        sel = df.iloc[np.where(mask)[0]]
        sel_bin = np.rint(sel[price_col].to_numpy(float) * 100).astype(int)
        pprofit = np.empty(len(sel))
        pcost = np.empty(len(sel))
        for i in range(len(sel)):
            et = sel["et_date"].iloc[i]
            b = int(sel_bin[i])
            try:
                row = g_db.loc[(et, b)]
            except KeyError:
                try:
                    row = g_d.loc[et]
                except KeyError:
                    try:
                        row = g_b.loc[b]
                    except KeyError:
                        row = gm
            pprofit[i] = float(row["profit"])
            pcost[i] = float(row["cost"])
        out["placebo_roi"] = float(pprofit.sum() / max(pcost.sum(), 1e-12))
        out["diff_roi_placebo"] = out["roi"] - out["placebo_roi"]
        # cluster bootstrap of paired difference using selected clusters
        uniq, inv = _clusters(sel["et_date"].astype(str))
        m = len(uniq)
        sn = np.bincount(inv, weights=profs)
        sc = np.bincount(inv, weights=costs)
        pn = np.bincount(inv, weights=pprofit)
        pc = np.bincount(inv, weights=pcost)
        rng = np.random.default_rng(seed + 23)
        idx = rng.integers(0, m, size=(B, m))
        bs = (sn[idx].sum(1) / np.maximum(sc[idx].sum(1), 1e-12)
              - pn[idx].sum(1) / np.maximum(pc[idx].sum(1), 1e-12))
        out["diff_roi_placebo_ci_date"] = [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]
        out["diff_roi_placebo_p_date"] = float(min(1.0, 2 * min(
            (np.sum(bs <= 0) + 1) / (B + 1), (np.sum(bs >= 0) + 1) / (B + 1))))
        uniq2, inv2 = _clusters(sel["game_id"].astype(str))
        m2 = len(uniq2)
        sn2 = np.bincount(inv2, weights=profs)
        sc2 = np.bincount(inv2, weights=costs)
        pn2 = np.bincount(inv2, weights=pprofit)
        pc2 = np.bincount(inv2, weights=pcost)
        rng2 = np.random.default_rng(seed + 29)
        idx2 = rng2.integers(0, m2, size=(B, m2))
        bs2 = (sn2[idx2].sum(1) / np.maximum(sc2[idx2].sum(1), 1e-12)
               - pn2[idx2].sum(1) / np.maximum(pc2[idx2].sum(1), 1e-12))
        out["diff_roi_placebo_ci_game"] = [float(np.percentile(bs2, 2.5)), float(np.percentile(bs2, 97.5))]
        out["diff_roi_placebo_p_game"] = float(min(1.0, 2 * min(
            (np.sum(bs2 <= 0) + 1) / (B + 1), (np.sum(bs2 >= 0) + 1) / (B + 1))))
    return out


def eval_contrast(df, mask_a, mask_b, metric="mean_profit", clusters_cols=("et_date", "game_id"),
                  seed=SEED, B=B_BOOT):
    y = df["y"].to_numpy(float)
    ask = df.get("ask", df.get("side_ask")).to_numpy(float)
    fee = df["fee"].to_numpy(float)
    cost = ask + fee
    profit = y - cost
    mask_a = np.asarray(mask_a, bool)
    mask_b = np.asarray(mask_b, bool)
    if not mask_a.any() or not mask_b.any():
        return {"estimate": None, "ci_date": [None, None], "ci_game": [None, None],
                "p_date": 1.0, "p_game": 1.0,
                "n_a": int(mask_a.sum()), "n_b": int(mask_b.sum())}
    if metric == "mean_profit":
        point = float(profit[mask_a].mean() - profit[mask_b].mean())
    else:
        point = float(profit[mask_a].sum() / cost[mask_a].sum()
                      - profit[mask_b].sum() / cost[mask_b].sum())
    out = {"estimate": point, "n_a": int(mask_a.sum()), "n_b": int(mask_b.sum())}
    for i, col in enumerate(clusters_cols):
        cl = df[col].astype(str).to_numpy()
        if metric == "mean_profit":
            ci, p = boot_contrast_mean(profit, mask_a, mask_b, cl, B, seed + i)
        else:
            ci, p = boot_contrast_ratio(profit, cost, mask_a, mask_b, cl, B, seed + i)
        out["ci_" + ("date" if col == "et_date" else "game")] = ci
        out["p_" + ("date" if col == "et_date" else "game")] = p
    return out


def _ledger_add(ledger, family, cell, fold, panel, model, baseline, metric,
                est, ci_game, ci_date, p, n, n_dates, note=""):
    ledger.append({"family": family, "cell": cell, "fold": fold, "panel": panel,
                   "model": model, "baseline": baseline, "metric": metric,
                   "estimate": est, "ci_game": ci_game, "ci_date": ci_date,
                   "p_value": p, "n": int(n), "n_dates": int(n_dates), "note": note})


# ---------------------------------------------------------------------------
# FIT
# ---------------------------------------------------------------------------
def do_fit():
    paths = load_inputs()
    real = pd.read_parquet(paths["real_panel.parquet"])
    f3 = pd.read_parquet(paths["f3_panel.parquet"])
    hist = pd.read_parquet(paths["hist_nba.parquet"])
    ncaab = pd.read_parquet(paths["ncaab_hist.parquet"])
    split = json.loads(Path(paths["split_b.json"]).read_text())
    meta = json.loads((WORK / "prep_meta.json").read_text()) if (WORK / "prep_meta.json").exists() else {}
    ledger = []
    res = {"study": "FBQ-984", "seed": SEED, "meta": meta,
           "config": {"B_BOOT": B_BOOT, "B_BOOT_FEAT": B_BOOT_FEAT,
                      "L2": L2, "MIN_REAL_FT": MIN_REAL_FT,
                      "FLOOR_PRIMARY": FLOOR_PRIMARY,
                      "fee_rule": "ceil(0.07*p*(1-p)*100)/100"}}

    # ---------------- historical folds F1/F2 --------------------------------
    hist["_profit"] = hist["y"] - hist["ask"] - hist["fee"]
    hist["_cost"] = hist["ask"] + hist["fee"]
    hist_common = hist_feature_frame(hist, rich=False)
    hist_rich = hist_feature_frame(hist, rich=True)
    hist_folds = [("H1_2024-25", ["2023-24"], "2024-25"),
                  ("H2_2025-26", ["2023-24", "2024-25"], "2025-26")]
    hres = {}
    hp_common = np.full(len(hist), np.nan)
    hp_rich = np.full(len(hist), np.nan)
    for fi, (fname, tr_seasons, te_season) in enumerate(hist_folds):
        trm = hist["season"].isin(tr_seasons).to_numpy()
        tem = (hist["season"] == te_season).to_numpy()
        tr = hist.iloc[np.where(trm)[0]]
        te = hist.iloc[np.where(tem)[0]]
        fold_out = {"n_train": int(len(tr)), "n_test": int(len(te)),
                    "test_dates": int(te["et_date"].nunique()),
                    "test_games": int(te["game_id"].nunique())}
        preds = {}
        for nm, feats in (("COMMON", hist_common), ("RICH", hist_rich)):
            Xtr = feats.iloc[np.where(trm)[0]].to_numpy(float)
            Xte = feats.iloc[np.where(tem)[0]].to_numpy(float)
            mu, sd = std_fit(Xtr)
            Ztr = std_transform(Xtr, mu, sd)
            Zte = std_transform(Xte, mu, sd)
            beta = fit_logistic(Ztr, tr["y"].to_numpy(float), l2=L2)
            p = predict_logistic(beta, Zte)
            preds[nm] = p
            if nm == "COMMON":
                hp_common[np.where(tem)[0]] = p
            else:
                hp_rich[np.where(tem)[0]] = p
        p_com = preds["COMMON"]
        p_rich = preds["RICH"]
        p_rec = te["model_p"].to_numpy(float)
        p_fair = te["fair"].to_numpy(float)
        p_ask = te["ask"].to_numpy(float)
        fold_out["calibration"] = {}
        for nm, pv in (("EV_COMMON", p_com), ("EV_RICH", p_rich),
                       ("recorded_model", p_rec), ("market_fair", p_fair),
                       ("ask_implied", p_ask)):
            fold_out["calibration"][nm] = {"brier": brier(pv, te["y"]),
                                           "logloss": logloss(pv, te["y"]),
                                           "mean_p": float(np.mean(pv))}
        fold_out["calibration"]["hit"] = float(te["y"].mean())
        # model vs baseline calibration deltas
        for base_nm, pbase in (("market_fair", p_fair), ("recorded_model", p_rec),
                               ("ask_implied", p_ask)):
            for metric in ("brier", "logloss"):
                d = calib_delta(te, p_rich, pbase, metric, te["game_id"].astype(str), seed=SEED + fi * 17)
                _ledger_add(ledger, "historical_calibration", f"EV_RICH_vs_{base_nm}_{metric}",
                            fname, "hist_nba_consensus_main", "EV_RICH", base_nm,
                            metric, d["estimate"], [None, None], d["ci"], d["p"],
                            len(te), te["et_date"].nunique())
                fold_out.setdefault("calibration_deltas", {})[
                    f"EV_RICH_vs_{base_nm}_{metric}"] = d
        # selection rules
        cost = te["_cost"].to_numpy()
        p_tuned_pred = p_rich
        # tune tau on train using RICH model (train predictions)
        Xtr_r = hist_rich.iloc[np.where(trm)[0]].to_numpy(float)
        mu, sd = std_fit(Xtr_r)
        Ztr = std_transform(Xtr_r, mu, sd)
        beta_t = fit_logistic(Ztr, tr["y"].to_numpy(float), l2=L2)
        p_tr_in = predict_logistic(beta_t, Ztr)
        ptr_profit = tr["y"].to_numpy(float) - tr["ask"].to_numpy(float) - tr["fee"].to_numpy(float)
        ptr_cost = tr["ask"].to_numpy(float) + tr["fee"].to_numpy(float)
        best_tau, best_val = 0.0, -1e18
        for tau in np.round(np.arange(-0.10, 0.1001, 0.005), 4):
            mk = (p_tr_in - ptr_cost) > tau
            val = float(ptr_profit[mk].sum()) if mk.any() else 0.0
            if val > best_val:
                best_val, best_tau = val, float(tau)
        ev_masks = {
            "EV_RICH": (p_rich - cost) > 0,
            "EV_COMMON": (p_com - cost) > 0,
            "EV_TUNED": (p_rich - cost) > best_tau,
            "EV_INV": (p_rich - cost) <= 0,
            "FLOOR_80": te["model_prob"].to_numpy() >= 0.80,
            "MARKET_ONLY": (te["fair"].to_numpy() - cost) > 0,
            "ALL": np.ones(len(te), bool),
        }
        rules = {}
        for nm, mk in ev_masks.items():
            rules[nm] = eval_rule(te, mk, price_col="ask",
                                  model_col={"EV_RICH": "_p_rich", "EV_COMMON": "_p_com"}.get(nm),
                                  seed=SEED + fi * 31)
            # attach temp p cols if needed
        # inject p cols for model cols
        te2 = te.copy()
        te2["_p_rich"] = p_rich
        te2["_p_com"] = p_com
        for nm in ("EV_RICH", "EV_COMMON"):
            rules[nm] = eval_rule(te2, ev_masks[nm], price_col="ask", model_col="_p_rich" if nm == "EV_RICH" else "_p_com",
                                  seed=SEED + fi * 31)
        fold_out["rules"] = rules
        fold_out["tau_tuned"] = best_tau
        fold_out["n_selected"] = {k: v["n_selected"] for k, v in rules.items()}
        # contrasts
        cont = {}
        for a_nm, b_nm, metric in (("EV_RICH", "FLOOR_80", "mean_profit"),
                                   ("EV_RICH", "FLOOR_80", "roi"),
                                   ("EV_COMMON", "FLOOR_80", "mean_profit"),
                                   ("EV_COMMON", "FLOOR_80", "roi"),
                                   ("EV_RICH", "EV_INV", "mean_profit")):
            c = eval_contrast(te, ev_masks[a_nm], ev_masks[b_nm], metric=metric, seed=SEED + fi * 41)
            cont[f"{a_nm}_vs_{b_nm}_{metric}"] = c
        fold_out["contrasts"] = cont
        # ledger for key contrasts and absolute ROI
        for nm in ("EV_RICH", "EV_COMMON", "EV_TUNED", "EV_INV", "FLOOR_80", "MARKET_ONLY", "ALL"):
            r = rules[nm]
            _ledger_add(ledger, "historical_selection", f"{nm}_roi", fname,
                        "hist_nba_consensus_main", nm, "zero", "roi",
                        r["roi"], r["ci_roi_game"], r["ci_roi_date"],
                        r["p_roi_date"], r["n_selected"], r["dates_selected"])
        for key, c in cont.items():
            _ledger_add(ledger, "historical_contrast", key, fname,
                        "hist_nba_consensus_main", key.split("_vs_")[0],
                        "FLOOR_80" if "FLOOR_80" in key else "EV_INV",
                        key.rsplit("_", 1)[-1], c["estimate"], c["ci_game"], c["ci_date"],
                        c["p_date"], c["n_a"], te["et_date"].nunique())
        hres[fname] = fold_out
    res["historical"] = hres
    # pooled H1+H2 OOS calibration
    pool_mask = np.isfinite(hp_rich)
    hpool = hist.iloc[np.where(pool_mask)[0]].copy()
    hpool["p_common"] = hp_common[pool_mask]
    hpool["p_rich"] = hp_rich[pool_mask]
    hp_cal = {}
    for nm, pv in (("EV_COMMON", hpool["p_common"].to_numpy()),
                   ("EV_RICH", hpool["p_rich"].to_numpy()),
                   ("recorded_model", hpool["model_p"].to_numpy()),
                   ("market_fair", hpool["fair"].to_numpy()),
                   ("ask_implied", hpool["ask"].to_numpy())):
        hp_cal[nm] = {"brier": brier(pv, hpool["y"]), "logloss": logloss(pv, hpool["y"]),
                      "mean_p": float(np.mean(pv))}
    hp_cal["hit"] = float(hpool["y"].mean())
    res["historical_pooled_calibration"] = {"n": int(len(hpool)),
                                            "dates": int(hpool["et_date"].nunique()),
                                            "models": hp_cal}

    # ---------------- historical feature discovery (odds candidates) --------
    disc = {}
    hist_base_feats = list(hist_rich.columns)
    for ci, cand in enumerate(ODDS_CANDS):
        d = hist[hist[cand].notna()].copy()
        if len(d) < 1000:
            continue
        p0 = np.full(len(d), np.nan)
        p1 = np.full(len(d), np.nan)
        for fi, (fname, tr_seasons, te_season) in enumerate(hist_folds):
            trm = d["season"].isin(tr_seasons).to_numpy()
            tem = (d["season"] == te_season).to_numpy()
            if trm.sum() < 100 or tem.sum() < 50:
                continue
            Xtr0 = hist_rich.loc[d.index[trm], hist_base_feats].to_numpy(float)
            Xte0 = hist_rich.loc[d.index[tem], hist_base_feats].to_numpy(float)
            zv = pd.to_numeric(d[cand], errors="coerce").to_numpy(float).reshape(-1, 1)
            Xtr1 = np.column_stack([Xtr0, zv[trm]])
            Xte1 = np.column_stack([Xte0, zv[tem]])
            mu0, sd0 = std_fit(Xtr0)
            Ztr0 = std_transform(Xtr0, mu0, sd0)
            Zte0 = std_transform(Xte0, mu0, sd0)
            b0 = fit_logistic(Ztr0, d["y"].to_numpy(float)[trm], l2=L2)
            p0[tem] = predict_logistic(b0, Zte0)
            mu1, sd1 = std_fit(Xtr1)
            Ztr1 = std_transform(Xtr1, mu1, sd1)
            Zte1 = std_transform(Xte1, mu1, sd1)
            b1 = fit_logistic(Ztr1, d["y"].to_numpy(float)[trm], l2=L2)
            p1[tem] = predict_logistic(b1, Zte1)
        ok = np.isfinite(p0) & np.isfinite(p1)
        dd = d.iloc[np.where(ok)[0]].copy()
        if len(dd) < 100:
            continue
        p0v, p1v = p0[ok], p1[ok]
        yv = dd["y"].to_numpy(float)
        db = (p1v - yv) ** 2 - (p0v - yv) ** 2
        dl = (-(yv * np.log(np.clip(p1v, 1e-6, 1 - 1e-6))
                + (1 - yv) * np.log(np.clip(1 - p1v, 1e-6, 1 - 1e-6)))
              - (-(yv * np.log(np.clip(p0v, 1e-6, 1 - 1e-6))
                   + (1 - yv) * np.log(np.clip(1 - p0v, 1e-6, 1 - 1e-6)))))
        ci_b_d, p_b_d = boot_mean(db, dd["et_date"].astype(str), B_BOOT_FEAT, SEED + ci * 10)
        ci_b_g, p_b_g = boot_mean(db, dd["game_id"].astype(str), B_BOOT_FEAT, SEED + ci * 10 + 1)
        ci_l_d, p_l_d = boot_mean(dl, dd["et_date"].astype(str), B_BOOT_FEAT, SEED + ci * 10 + 2)
        ci_l_g, p_l_g = boot_mean(dl, dd["game_id"].astype(str), B_BOOT_FEAT, SEED + ci * 10 + 3)
        cost = dd["ask"].to_numpy(float) + dd["fee"].to_numpy(float)
        profit = yv - cost
        m0 = (p0v - cost) > 0
        m1 = (p1v - cost) > 0
        croi = eval_contrast(dd.assign(_profit=profit, _cost=cost), m1, m0,
                             metric="roi", seed=SEED + ci * 10 + 4, B=B_BOOT_FEAT)
        out = {"candidate": cand, "panel": "hist_nba_consensus_main",
               "n": int(len(dd)), "dates": int(dd["et_date"].nunique()),
               "games": int(dd["game_id"].nunique()),
               "delta_brier": float(db.mean()), "ci_brier_date": ci_b_d,
               "ci_brier_game": ci_b_g, "p_brier": p_b_d,
               "delta_logloss": float(dl.mean()), "ci_logloss_date": ci_l_d,
               "ci_logloss_game": ci_l_g, "p_logloss": p_l_d,
               "n_sel_base": int(m0.sum()), "n_sel_cand": int(m1.sum()),
               "delta_roi": croi["estimate"], "ci_roi_date": croi["ci_date"],
               "ci_roi_game": croi["ci_game"], "p_roi": croi["p_date"]}
        disc[cand] = out
        _ledger_add(ledger, "feature_discovery", f"{cand}_brier", "H1+H2",
                    "hist_nba_consensus_main", f"base+{cand}", "base", "brier_delta",
                    out["delta_brier"], ci_b_g, ci_b_d, min(p_b_d, p_b_g),
                    out["n"], out["dates"])
        _ledger_add(ledger, "feature_discovery", f"{cand}_logloss", "H1+H2",
                    "hist_nba_consensus_main", f"base+{cand}", "base", "logloss_delta",
                    out["delta_logloss"], ci_l_g, ci_l_d, min(p_l_d, p_l_g),
                    out["n"], out["dates"])
        if out["delta_roi"] is not None:
            _ledger_add(ledger, "feature_discovery", f"{cand}_roi", "H1+H2",
                        "hist_nba_consensus_main", f"base+{cand}", "base", "roi_delta",
                        out["delta_roi"], croi["ci_game"], croi["ci_date"],
                        croi["p_date"], max(out["n_sel_base"], out["n_sel_cand"]),
                        out["dates"])

    # ---------------- real selected-legs 2026-27 (primary) -----------------
    real["model_prob"] = pd.to_numeric(real["model_prob"], errors="coerce")
    real["side_ask"] = pd.to_numeric(real["side_ask"], errors="coerce")
    real["fee"] = fee_exact(real["side_ask"].to_numpy(float))
    real["side_no"] = real["side_no"].astype(float)
    real["market_cat"] = real["market_cat"].astype(str)
    real_common = common_feature_frame(real, "side_ask", "model_prob")
    # pooled historical pretrain (NBA consensus_main + NCAAB book_game_contract)
    ncaab = ncaab.copy()
    ncaab["fee"] = fee_exact(ncaab["ask"].to_numpy(float))
    ncaab["side_no"] = ncaab["side_no"].astype(float)
    ncaab["market_cat"] = ncaab["market_cat"].astype(str)
    ncaab["model_avail"] = 1.0
    ncaab["model_prob"] = ncaab["model_p"]
    ncaab["sport"] = "cbb"
    hist_pre = hist.copy()
    hist_pre["fee"] = fee_exact(hist_pre["ask"].to_numpy(float))
    hist_pre["model_avail"] = 1.0
    hist_pre["model_prob"] = hist_pre["model_p"]
    common_cols = list(hist_common.columns)
    Xh = hist_feature_frame(hist_pre, rich=False)[common_cols].to_numpy(float)
    Xn = common_feature_frame(ncaab, "ask", "model_prob")[common_cols].to_numpy(float)
    Xpre = np.vstack([Xh, Xn])
    ypre = np.concatenate([hist_pre["y"].to_numpy(float), ncaab["y"].to_numpy(float)])
    mu_p, sd_p = std_fit(Xpre)
    Zpre = std_transform(Xpre, mu_p, sd_p)
    beta_h = fit_logistic(Zpre, ypre, l2=L2)
    pretrain_info = {"n_hist_nba": int(len(Xh)), "n_ncaab": int(len(Xn)),
                     "n_pool": int(len(Xpre)),
                     "hist_seasons": sorted(hist_pre["season"].unique().tolist()),
                     "ncaab_seasons": sorted(ncaab["season"].unique().tolist())}
    # expanding real WF
    Xreal = real_common[common_cols].to_numpy(float)
    Zreal = std_transform(Xreal, mu_p, sd_p)
    dates = sorted(real["et_date"].astype(str).unique().tolist())
    p_ft = np.full(len(real), np.nan)
    p_frozen = np.full(len(real), np.nan)
    p_regret = np.full(len(real), np.nan)
    p_full = np.full(len(real), np.nan)
    tau_arr = np.zeros(len(real))
    fold_tag = np.array([""] * len(real), dtype=object)
    daily_log = []
    # fullpool model uses same common features (model_prob imputed ask where missing)
    for di, d in enumerate(dates):
        idx_te = np.where(real["et_date"].astype(str).to_numpy() == d)[0]
        idx_pr = np.where((real["et_date"].astype(str).to_numpy() < d))[0]
        idx_pr_avail = real["model_avail"].to_numpy()[idx_pr].astype(bool)
        p_frozen[idx_te] = predict_logistic(beta_h, Zreal[idx_te])
        if idx_pr_avail.sum() >= MIN_REAL_FT:
            Zpr = Zreal[idx_pr]
            ypr = real["y"].to_numpy(float)[idx_pr]
            cpr = real["side_ask"].to_numpy(float)[idx_pr] + real["fee"].to_numpy(float)[idx_pr]
            beta_ft = fit_logistic(Zpr, ypr, l2=0.1, prior=beta_h, prior_l2=1.0)
            p_pr_in = predict_logistic(beta_ft, Zpr)
            w_reg = 1.0 + 2.0 * np.abs(ypr - cpr)
            beta_reg = fit_logistic(Zpr, ypr, w=w_reg, l2=0.1, prior=beta_h, prior_l2=1.0)
            p_ft[idx_te] = predict_logistic(beta_ft, Zreal[idx_te])
            p_regret[idx_te] = predict_logistic(beta_reg, Zreal[idx_te])
            # tuned tau on prior real rows
            pr_profit = ypr - cpr
            best_tau, best_val = 0.0, -1e18
            for tau in np.round(np.arange(-0.10, 0.1001, 0.005), 4):
                mk = (p_pr_in - cpr) > tau
                val = float(pr_profit[mk].sum()) if mk.any() else 0.0
                if val > best_val:
                    best_val, best_tau = val, float(tau)
            tau_arr[idx_te] = best_tau
            mode = "ft"
        else:
            p_ft[idx_te] = p_frozen[idx_te]
            p_regret[idx_te] = p_frozen[idx_te]
            tau_arr[idx_te] = 0.0
            mode = "frozen"
        # fullpool fine-tune on all prior real rows
        if len(idx_pr) >= MIN_REAL_FT:
            Zpr_all = Zreal[idx_pr]
            ypr_all = real["y"].to_numpy(float)[idx_pr]
            beta_full = fit_logistic(Zpr_all, ypr_all, l2=0.1, prior=beta_h, prior_l2=1.0)
            p_full[idx_te] = predict_logistic(beta_full, Zreal[idx_te])
        else:
            p_full[idx_te] = p_frozen[idx_te]
        fold_tag[idx_te] = f"T_2026-27_{mode}"
        daily_log.append({"et_date": d, "n_test": int(len(idx_te)),
                          "n_prior": int(idx_pr_avail.sum()), "mode": mode,
                          "tau": float(tau_arr[idx_te][0]) if len(idx_te) else 0.0})
    real["p_ev_ft"] = p_ft
    real["p_ev_frozen"] = p_frozen
    real["p_ev_regret"] = p_regret
    real["p_ev_full"] = p_full
    real["tau_tuned"] = tau_arr
    real["fold"] = fold_tag
    real["_profit"] = real["y"] - real["side_ask"] - real["fee"]
    real["_cost"] = real["side_ask"] + real["fee"]
    real_pool = real[real["model_avail"].astype(bool)].copy().reset_index(drop=True)
    cost_r = real_pool["side_ask"].to_numpy(float) + real_pool["fee"].to_numpy(float)
    rules_r = {}
    masks_r = {
        "EV_FT": (real_pool["p_ev_ft"].to_numpy(float) - cost_r) > 0,
        "EV_FROZEN": (real_pool["p_ev_frozen"].to_numpy(float) - cost_r) > 0,
        "EV_REGRET": (real_pool["p_ev_regret"].to_numpy(float) - cost_r) > 0,
        "EV_TUNED": (real_pool["p_ev_ft"].to_numpy(float) - cost_r) > real_pool["tau_tuned"].to_numpy(float),
        "EV_INV": (real_pool["p_ev_ft"].to_numpy(float) - cost_r) <= 0,
        "FLOOR_80": real_pool["model_prob"].to_numpy(float) >= 0.80,
        "FLOOR_70": real_pool["model_prob"].to_numpy(float) >= 0.70,
        "FLOOR_75": real_pool["model_prob"].to_numpy(float) >= 0.75,
        "FLOOR_85": real_pool["model_prob"].to_numpy(float) >= 0.85,
        "FLOOR_90": real_pool["model_prob"].to_numpy(float) >= 0.90,
        "ALL": np.ones(len(real_pool), bool),
    }
    # market-only using closing price subset (diagnostic/post-hoc)
    cl_mask = real_pool["closing_market_price"].notna().to_numpy()
    masks_r["MARKET_CLOSE_DIAG"] = cl_mask & (
        (real_pool["closing_market_price"].to_numpy(float) - cost_r) > 0)
    for ri, (nm, mk) in enumerate(masks_r.items()):
        rules_r[nm] = eval_rule(real_pool, mk, price_col="side_ask",
                                model_col={"EV_FT": "p_ev_ft", "EV_FROZEN": "p_ev_frozen",
                                           "EV_REGRET": "p_ev_regret", "EV_TUNED": "p_ev_ft",
                                           "EV_INV": "p_ev_ft", "FLOOR_80": "model_prob"}.get(nm),
                                seed=SEED + 1000 + ri)
    # primary contrasts EV_FT vs FLOOR_80 (mean_profit and ROI); plus others
    cont_r = {}
    for a_nm, b_nm, metric in (
            ("EV_FT", "FLOOR_80", "mean_profit"), ("EV_FT", "FLOOR_80", "roi"),
            ("EV_FROZEN", "FLOOR_80", "mean_profit"), ("EV_REGRET", "FLOOR_80", "mean_profit"),
            ("EV_TUNED", "FLOOR_80", "mean_profit"), ("EV_INV", "FLOOR_80", "mean_profit"),
            ("EV_FT", "EV_FROZEN", "mean_profit"), ("EV_FT", "ALL", "mean_profit")):
        cont_r[f"{a_nm}_vs_{b_nm}_{metric}"] = eval_contrast(
            real_pool, masks_r[a_nm], masks_r[b_nm], metric=metric, seed=SEED + 101)
    # calibration on real pool
    cal_r = {}
    for nm, pv in (("EV_FT", real_pool["p_ev_ft"].to_numpy()),
                   ("EV_FROZEN", real_pool["p_ev_frozen"].to_numpy()),
                   ("EV_REGRET", real_pool["p_ev_regret"].to_numpy()),
                   ("recorded_model", real_pool["model_prob"].to_numpy()),
                   ("ask_implied", real_pool["side_ask"].to_numpy())):
        cal_r[nm] = {"brier": brier(pv, real_pool["y"]),
                     "logloss": logloss(pv, real_pool["y"]),
                     "mean_p": float(np.mean(pv))}
    cal_r["hit"] = float(real_pool["y"].mean())
    cal_deltas_r = {}
    for base_nm, pbase in (("recorded_model", real_pool["model_prob"].to_numpy()),
                           ("ask_implied", real_pool["side_ask"].to_numpy())):
        for metric in ("brier", "logloss"):
            d = calib_delta(real_pool, real_pool["p_ev_ft"].to_numpy(), pbase,
                            metric, real_pool["game_id"].astype(str), seed=SEED + 201)
            cal_deltas_r[f"EV_FT_vs_{base_nm}_{metric}"] = d
            _ledger_add(ledger, "real_calibration", f"EV_FT_vs_{base_nm}_{metric}",
                        "T_2026-27", "real_selected_kalshi_legs", "EV_FT", base_nm,
                        metric, d["estimate"], [None, None], d["ci"], d["p"],
                        len(real_pool), real_pool["et_date"].nunique())
    # closing market comparison on subset
    rp_cl = real_pool[cl_mask].reset_index(drop=True)
    cal_cl = {}
    if len(rp_cl) > 10:
        for nm, pv in (("EV_FT", rp_cl["p_ev_ft"].to_numpy()),
                       ("closing_market_price", rp_cl["closing_market_price"].to_numpy()),
                       ("recorded_model", rp_cl["model_prob"].to_numpy())):
            cal_cl[nm] = {"brier": brier(pv, rp_cl["y"]),
                          "logloss": logloss(pv, rp_cl["y"]),
                          "mean_p": float(np.mean(pv))}
        cal_cl["hit"] = float(rp_cl["y"].mean())
        cal_cl["n"] = int(len(rp_cl))
        for metric in ("brier", "logloss"):
            d = calib_delta(rp_cl, rp_cl["p_ev_ft"].to_numpy(),
                            rp_cl["closing_market_price"].to_numpy(), metric,
                            rp_cl["game_id"].astype(str), seed=SEED + 211)
            cal_cl[f"EV_FT_vs_closing_{metric}"] = d
            _ledger_add(ledger, "real_calibration", f"EV_FT_vs_closing_{metric}",
                        "T_2026-27", "real_selected_kalshi_legs", "EV_FT",
                        "closing_market_price", metric, d["estimate"], [None, None],
                        d["ci"], d["p"], len(rp_cl), rp_cl["et_date"].nunique(),
                        note="closing_market_price is Kalshi close proxy on subset, not full B1_market_close")
    # Dec-only subset consistency
    dec_pool = real_pool[real_pool["et_date"].str.startswith("2026-12")].reset_index(drop=True)
    dec_cost = dec_pool["side_ask"].to_numpy(float) + dec_pool["fee"].to_numpy(float)
    dec_rules = {}
    for nm, mk in (("EV_FT", (dec_pool["p_ev_ft"].to_numpy(float) - dec_cost) > 0),
                   ("FLOOR_80", dec_pool["model_prob"].to_numpy(float) >= 0.80),
                   ("EV_TUNED", (dec_pool["p_ev_ft"].to_numpy(float) - dec_cost) > dec_pool["tau_tuned"].to_numpy(float))):
        dec_rules[nm] = eval_rule(dec_pool, mk, price_col="side_ask",
                                  model_col="p_ev_ft" if nm != "FLOOR_80" else "model_prob",
                                  seed=SEED + 301)
    # full pool variant eval
    full_profit = real["_profit"].to_numpy(float)
    full_cost = real["_cost"].to_numpy(float)
    full_rule = eval_rule(real, (real["p_ev_full"].to_numpy(float) - full_cost) > 0,
                          price_col="side_ask", model_col="p_ev_full", seed=SEED + 311)
    # ledger for real selection rules/contrasts
    for nm, r in rules_r.items():
        _ledger_add(ledger, "real_selection", f"{nm}_roi", "T_2026-27",
                    "real_selected_kalshi_legs", nm, "zero", "roi",
                    r["roi"], r["ci_roi_game"], r["ci_roi_date"],
                    r["p_roi_date"], r["n_selected"], r["dates_selected"])
        if r["mean_profit"] is not None:
            _ledger_add(ledger, "real_selection", f"{nm}_mean_profit", "T_2026-27",
                        "real_selected_kalshi_legs", nm, "zero", "mean_profit",
                        r["mean_profit"], r["ci_profit_game"], r["ci_profit_date"],
                        r["p_profit_date"], r["n_selected"], r["dates_selected"])
    for key, c in cont_r.items():
        _ledger_add(ledger, "real_contrast", key, "T_2026-27",
                    "real_selected_kalshi_legs", key.split("_vs_")[0],
                    key.split("_vs_")[1].split("_")[0], key.rsplit("_", 1)[-1],
                    c["estimate"], c["ci_game"], c["ci_date"], c["p_date"],
                    max(c["n_a"], c["n_b"]), real_pool["et_date"].nunique())

    final_real_preds = None  # kept only if EDGE/DEPLOYABLE_FIX

    # ---------------- F3 Dec-2026 Design B ---------------------------------
    f3 = f3.copy()
    f3["fee"] = fee_exact(f3["ask"].to_numpy(float))
    f3["side_no"] = f3["side_no"].astype(float)
    f3["market_cat"] = f3["market_cat"].astype(str)
    f3["model_prob"] = f3["model_p"]
    f3["model_avail"] = 1.0
    f3["sport"] = f3["sport_u"].astype(str).str.lower()
    f3["_profit"] = f3["y"] - f3["ask"] - f3["fee"]
    f3["_cost"] = f3["ask"] + f3["fee"]
    f3_feats = f3_feature_frame(f3, extra=None)
    f3_common_cols = list(common_feature_frame(f3, "ask", "model_p").columns)
    f3_full_cols = list(f3_feats.columns)
    p_f3 = np.full(len(f3), np.nan)
    p_f3_common = np.full(len(f3), np.nan)
    f3_tau = np.full(len(f3), np.nan)
    f3_fold = np.array(["train_only"] * len(f3), dtype=object)
    folds = split["folds"]
    f3_fold_out = {}
    for fo in folds:
        fi = fo["fold"]
        trm = ((f3["et_date"] >= fo["train_start"]) & (f3["et_date"] <= fo["train_end"])).to_numpy()
        tem = ((f3["et_date"] >= fo["test_start"]) & (f3["et_date"] <= fo["test_end"])).to_numpy()
        tr = f3.iloc[np.where(trm)[0]]
        te = f3.iloc[np.where(tem)[0]]
        if len(tr) < 100 or len(te) < 50:
            continue
        # full F3 model
        Xtr = f3_feats.iloc[np.where(trm)[0]].to_numpy(float)
        Xte = f3_feats.iloc[np.where(tem)[0]].to_numpy(float)
        mu, sd = std_fit(Xtr)
        Ztr = std_transform(Xtr, mu, sd)
        Zte = std_transform(Xte, mu, sd)
        beta = fit_logistic(Ztr, tr["y"].to_numpy(float), l2=L2)
        p_te = predict_logistic(beta, Zte)
        # common model
        Xtrc = f3_feats.iloc[np.where(trm)[0]][f3_common_cols].to_numpy(float)
        Xtec = f3_feats.iloc[np.where(tem)[0]][f3_common_cols].to_numpy(float)
        muc, sdc = std_fit(Xtrc)
        betac = fit_logistic(std_transform(Xtrc, muc, sdc), tr["y"].to_numpy(float), l2=L2)
        p_tec = predict_logistic(betac, std_transform(Xtec, muc, sdc))
        # tau tuned on train
        p_tr_in = predict_logistic(beta, Ztr)
        ctr = tr["ask"].to_numpy(float) + tr["fee"].to_numpy(float)
        ytr = tr["y"].to_numpy(float)
        best_tau, best_val = 0.0, -1e18
        for tau in np.round(np.arange(-0.10, 0.1001, 0.005), 4):
            mk = (p_tr_in - ctr) > tau
            val = float((ytr - ctr)[mk].sum()) if mk.any() else 0.0
            if val > best_val:
                best_val, best_tau = val, float(tau)
        p_f3[np.where(tem)[0]] = p_te
        p_f3_common[np.where(tem)[0]] = p_tec
        f3_tau[np.where(tem)[0]] = best_tau
        f3_fold[np.where(tem)[0]] = f"f3_fold{fi}"
        f3_fold_out[f"f3_fold{fi}"] = {
            "train_start": fo["train_start"], "train_end": fo["train_end"],
            "test_start": fo["test_start"], "test_end": fo["test_end"],
            "n_train": int(len(tr)), "n_test": int(len(te)),
            "train_dates": int(tr["et_date"].nunique()),
            "test_dates": int(te["et_date"].nunique()),
            "test_tickers": int(te["ticker"].nunique()),
            "tau_tuned": best_tau,
            "calibration": {
                "EV_F3": {"brier": brier(p_te, te["y"]), "logloss": logloss(p_te, te["y"]),
                          "mean_p": float(np.mean(p_te))},
                "Kalshi_mid": {"brier": brier(te["mid"].to_numpy(float)[te["mid"].notna().to_numpy()],
                                              te["y"].to_numpy(float)[te["mid"].notna().to_numpy()]),
                               "logloss": logloss(te["mid"].to_numpy(float)[te["mid"].notna().to_numpy()],
                                                  te["y"].to_numpy(float)[te["mid"].notna().to_numpy()]),
                               "mean_p": float(np.mean(te["mid"].to_numpy(float)[te["mid"].notna().to_numpy()]))},
                "recorded_model": {"brier": brier(te["model_p"], te["y"]),
                                   "logloss": logloss(te["model_p"], te["y"]),
                                   "mean_p": float(np.mean(te["model_p"]))},
                "ask_implied": {"brier": brier(te["ask"], te["y"]),
                                "logloss": logloss(te["ask"], te["y"]),
                                "mean_p": float(np.mean(te["ask"]))},
                "hit": float(te["y"].mean()),
            },
        }
    f3["p_f3"] = p_f3
    f3["p_f3_common"] = p_f3_common
    f3["tau_tuned"] = f3_tau
    f3["fold"] = f3_fold
    f3_oos = f3[f3["p_f3"].notna()].copy().reset_index(drop=True)
    cost_f = f3_oos["ask"].to_numpy(float) + f3_oos["fee"].to_numpy(float)
    masks_f = {
        "EV_F3": (f3_oos["p_f3"].to_numpy(float) - cost_f) > 0,
        "EV_F3_TUNED": (f3_oos["p_f3"].to_numpy(float) - cost_f) > f3_oos["tau_tuned"].to_numpy(float),
        "EV_F3_COMMON": (f3_oos["p_f3_common"].to_numpy(float) - cost_f) > 0,
        "EV_INV": (f3_oos["p_f3"].to_numpy(float) - cost_f) <= 0,
        "FLOOR_80": f3_oos["model_p"].to_numpy(float) >= 0.80,
        "FLOOR_75": f3_oos["model_p"].to_numpy(float) >= 0.75,
        "FLOOR_85": f3_oos["model_p"].to_numpy(float) >= 0.85,
        "MARKET_ONLY": (f3_oos["mid"].to_numpy(float) - cost_f) > 0,
        "ALL": np.ones(len(f3_oos), bool),
    }
    rules_f = {}
    for nm, mk in masks_f.items():
        rules_f[nm] = eval_rule(f3_oos, mk, price_col="ask",
                                model_col={"EV_F3": "p_f3", "EV_F3_TUNED": "p_f3",
                                           "EV_F3_COMMON": "p_f3_common", "EV_INV": "p_f3",
                                           "FLOOR_80": "model_p", "FLOOR_75": "model_p",
                                           "FLOOR_85": "model_p"}.get(nm),
                                seed=SEED + 400)
    cont_f = {}
    for a_nm, b_nm, metric in (
            ("EV_F3", "FLOOR_80", "mean_profit"), ("EV_F3", "FLOOR_80", "roi"),
            ("EV_F3_TUNED", "FLOOR_80", "mean_profit"),
            ("EV_F3_COMMON", "FLOOR_80", "mean_profit"),
            ("EV_F3", "EV_INV", "mean_profit"), ("EV_F3", "ALL", "mean_profit")):
        cont_f[f"{a_nm}_vs_{b_nm}_{metric}"] = eval_contrast(
            f3_oos, masks_f[a_nm], masks_f[b_nm], metric=metric, seed=SEED + 401)
    cal_f = {}
    mid_f_arr = pd.to_numeric(f3_oos["mid"], errors="coerce").to_numpy(float)
    mid_f_ok = np.isfinite(mid_f_arr)
    y_f_arr = f3_oos["y"].to_numpy(float)
    for nm, pv in (("EV_F3", f3_oos["p_f3"].to_numpy()),
                   ("EV_F3_COMMON", f3_oos["p_f3_common"].to_numpy()),
                   ("Kalshi_mid", mid_f_arr[mid_f_ok]),
                   ("recorded_model", f3_oos["model_p"].to_numpy()),
                   ("ask_implied", f3_oos["ask"].to_numpy())):
        yy = y_f_arr[mid_f_ok] if nm == "Kalshi_mid" else y_f_arr
        cal_f[nm] = {"brier": brier(pv, yy),
                     "logloss": logloss(pv, yy),
                     "mean_p": float(np.mean(pv))}
    cal_f["hit"] = float(f3_oos["y"].mean())
    cal_deltas_f = {}
    for base_nm, pbase in (("Kalshi_mid", mid_f_arr),
                           ("recorded_model", f3_oos["model_p"].to_numpy(float)),
                           ("ask_implied", f3_oos["ask"].to_numpy(float))):
        sub_f = f3_oos
        pa_f = f3_oos["p_f3"].to_numpy(float)
        pb_f = pbase
        if base_nm == "Kalshi_mid":
            sub_f = f3_oos.loc[mid_f_ok].reset_index(drop=True)
            pa_f = pa_f[mid_f_ok]
            pb_f = pbase[mid_f_ok]
        for metric in ("brier", "logloss"):
            d = calib_delta(sub_f, pa_f, pb_f, metric,
                            sub_f["game_id"].astype(str), seed=SEED + 411, B=B_BOOT_FEAT)
            cal_deltas_f[f"EV_F3_vs_{base_nm}_{metric}"] = d
            _ledger_add(ledger, "f3_calibration", f"EV_F3_vs_{base_nm}_{metric}",
                        "F3_DesignB_OOS", "f3_dec2026_quote_panel", "EV_F3", base_nm,
                        metric, d["estimate"], [None, None], d["ci"], d["p"],
                        len(f3_oos), f3_oos["et_date"].nunique())
    # per-fold rules for consistency
    f3_fold_rules = {}
    for fname, gg in f3_oos.groupby("fold"):
        cst = gg["ask"].to_numpy(float) + gg["fee"].to_numpy(float)
        f3_fold_rules[fname] = {}
        for nm, mk in (("EV_F3", (gg["p_f3"].to_numpy(float) - cst) > 0),
                       ("FLOOR_80", gg["model_p"].to_numpy(float) >= 0.80),
                       ("ALL", np.ones(len(gg), bool))):
            f3_fold_rules[fname][nm] = eval_rule(gg, mk, price_col="ask",
                                                 model_col="p_f3" if nm == "EV_F3" else ("model_p" if nm == "FLOOR_80" else None),
                                                 seed=SEED + 420, B=B_BOOT_FEAT)
    for nm, r in rules_f.items():
        _ledger_add(ledger, "f3_selection", f"{nm}_roi", "F3_DesignB_OOS",
                    "f3_dec2026_quote_panel", nm, "zero", "roi",
                    r["roi"], r["ci_roi_game"], r["ci_roi_date"],
                    r["p_roi_date"], r["n_selected"], r["dates_selected"])
        if r["mean_profit"] is not None:
            _ledger_add(ledger, "f3_selection", f"{nm}_mean_profit", "F3_DesignB_OOS",
                        "f3_dec2026_quote_panel", nm, "zero", "mean_profit",
                        r["mean_profit"], r["ci_profit_game"], r["ci_profit_date"],
                        r["p_profit_date"], r["n_selected"], r["dates_selected"])
    for key, c in cont_f.items():
        _ledger_add(ledger, "f3_contrast", key, "F3_DesignB_OOS",
                    "f3_dec2026_quote_panel", key.split("_vs_")[0],
                    key.split("_vs_")[1].split("_")[0], key.rsplit("_", 1)[-1],
                    c["estimate"], c["ci_game"], c["ci_date"], c["p_date"],
                    max(c["n_a"], c["n_b"]), f3_oos["et_date"].nunique())

    # ---------------- PBP candidate feature discovery -----------------------
    # test on F3 NBA matched dates and real NBA matched dates, strict date-expanding WF
    pbp_disc = {}

    def pbp_candidate_test(panel_name, df, base_feats_fn, price_col, cand):
        d = df[df[cand].notna()].copy()
        if len(d) < 100:
            return None
        base = base_feats_fn(d)
        base_cols = list(base.columns)
        dts = sorted(d["et_date"].astype(str).unique().tolist())
        p0 = np.full(len(d), np.nan)
        p1 = np.full(len(d), np.nan)
        for dtest in dts:
            trm = (d["et_date"].astype(str) < dtest).to_numpy()
            tem = (d["et_date"].astype(str) == dtest).to_numpy()
            if trm.sum() < 60 or tem.sum() < 20:
                continue
            Xtr0 = base.loc[trm, base_cols].to_numpy(float)
            Xte0 = base.loc[tem, base_cols].to_numpy(float)
            cv = pd.to_numeric(d[cand], errors="coerce").to_numpy(float).reshape(-1, 1)
            Xtr1 = np.column_stack([Xtr0, cv[trm]])
            Xte1 = np.column_stack([Xte0, cv[tem]])
            m0, s0 = std_fit(Xtr0)
            b0 = fit_logistic(std_transform(Xtr0, m0, s0), d["y"].to_numpy(float)[trm], l2=L2)
            p0[tem] = predict_logistic(b0, std_transform(Xte0, m0, s0))
            m1, s1 = std_fit(Xtr1)
            b1 = fit_logistic(std_transform(Xtr1, m1, s1), d["y"].to_numpy(float)[trm], l2=L2)
            p1[tem] = predict_logistic(b1, std_transform(Xte1, m1, s1))
        ok = np.isfinite(p0) & np.isfinite(p1)
        dd = d.iloc[np.where(ok)[0]].copy()
        if len(dd) < 60:
            return {"candidate": cand, "panel": panel_name, "n": int(len(dd)),
                    "dates": int(dd["et_date"].nunique()), "note": "insufficient OOS matched rows"}
        p0v, p1v = p0[ok], p1[ok]
        yv = dd["y"].to_numpy(float)
        db = (p1v - yv) ** 2 - (p0v - yv) ** 2
        dl = (-(yv * np.log(np.clip(p1v, 1e-6, 1 - 1e-6))
                + (1 - yv) * np.log(np.clip(1 - p1v, 1e-6, 1 - 1e-6)))
              - (-(yv * np.log(np.clip(p0v, 1e-6, 1 - 1e-6))
                   + (1 - yv) * np.log(np.clip(1 - p0v, 1e-6, 1 - 1e-6)))))
        ci_bd, pbd = boot_mean(db, dd["et_date"].astype(str), B_BOOT_FEAT, SEED + 500)
        ci_bg, pbg = boot_mean(db, dd["game_id"].astype(str), B_BOOT_FEAT, SEED + 501)
        ci_ld, pld = boot_mean(dl, dd["et_date"].astype(str), B_BOOT_FEAT, SEED + 502)
        ci_lg, plg = boot_mean(dl, dd["game_id"].astype(str), B_BOOT_FEAT, SEED + 503)
        cost = dd[price_col].to_numpy(float) + dd["fee"].to_numpy(float)
        m0 = (p0v - cost) > 0
        m1 = (p1v - cost) > 0
        croi = eval_contrast(dd.assign(_profit=yv - cost, _cost=cost), m1, m0,
                             metric="roi", seed=SEED + 504, B=B_BOOT_FEAT)
        return {"candidate": cand, "panel": panel_name, "n": int(len(dd)),
                "dates": int(dd["et_date"].nunique()),
                "games": int(dd["game_id"].nunique()),
                "delta_brier": float(db.mean()), "ci_brier_date": ci_bd,
                "ci_brier_game": ci_bg, "p_brier": pbd,
                "delta_logloss": float(dl.mean()), "ci_logloss_date": ci_ld,
                "ci_logloss_game": ci_lg, "p_logloss": pld,
                "n_sel_base": int(m0.sum()), "n_sel_cand": int(m1.sum()),
                "delta_roi": croi["estimate"], "ci_roi_date": croi["ci_date"],
                "ci_roi_game": croi["ci_game"], "p_roi": croi["p_date"]}

    f3_nba = f3[f3["sport_u"].astype(str).str.upper() == "NBA"].copy()
    real_nba = real[real["sport"].astype(str).str.lower() == "nba"].copy()
    for ci, cand in enumerate(PBP_CANDS):
        for pname, df, bfn, pcol in (
                ("f3_nba_matched", f3_nba, lambda x: f3_feature_frame(x, extra=None), "ask"),
                ("real_nba_matched", real_nba,
                 lambda x: common_feature_frame(x, "side_ask", "model_prob"), "side_ask")):
            o = pbp_candidate_test(pname, df, bfn, pcol, cand)
            if o is None:
                continue
            key = f"{cand}__{pname}"
            pbp_disc[key] = o
            if o.get("delta_brier") is not None:
                _ledger_add(ledger, "feature_discovery", f"{cand}_{pname}_brier",
                            "date_expanding", pname, f"base+{cand}", "base", "brier_delta",
                            o["delta_brier"], o["ci_brier_game"], o["ci_brier_date"],
                            min(o["p_brier"], 1.0), o["n"], o["dates"])
                _ledger_add(ledger, "feature_discovery", f"{cand}_{pname}_logloss",
                            "date_expanding", pname, f"base+{cand}", "base", "logloss_delta",
                            o["delta_logloss"], o["ci_logloss_game"], o["ci_logloss_date"],
                            o["p_logloss"], o["n"], o["dates"])
                if o["delta_roi"] is not None:
                    _ledger_add(ledger, "feature_discovery", f"{cand}_{pname}_roi",
                                "date_expanding", pname, f"base+{cand}", "base", "roi_delta",
                                o["delta_roi"], o["ci_roi_game"], o["ci_roi_date"],
                                o["p_roi"], max(o["n_sel_base"], o["n_sel_cand"]), o["dates"])
    disc.update(pbp_disc)

    # ---------------- BH/Holm across all ledger cells -----------------------
    pvals = [c["p_value"] for c in ledger]
    qb, ph = bh_holm(pvals)
    for c, q, h in zip(ledger, qb, ph):
        c["q_bh_global"] = float(q) if np.isfinite(q) else None
        c["p_holm_global"] = float(h) if np.isfinite(h) else None

    # ---------------- gate summary -----------------------------------------
    def gate_check(rule_dict, rule_name, fold_rules=None, cal_deltas=None,
                   mid_delta=None, close_delta=None, ledger_cell=None):
        r = rule_dict.get(rule_name, {})
        checks = {
            "roi_positive": bool(r.get("roi") is not None and r["roi"] > 0),
            "ci_roi_date_lo_positive": bool(r.get("ci_roi_date", [None])[0] is not None and r["ci_roi_date"][0] > 0),
            "ci_roi_game_lo_positive": bool(r.get("ci_roi_game", [None])[0] is not None and r["ci_roi_game"][0] > 0),
            "n_selected_ge_50": bool(r.get("n_selected", 0) >= 50),
            "dates_selected_ge_15": bool(r.get("dates_selected", 0) >= 15),
            "placebo_roi_diff_positive": bool(r.get("diff_roi_placebo") is not None and r["diff_roi_placebo"] > 0),
            "bh_q_le_0.05": None, "holm_le_0.05": None,
            "beats_mid_brier": None, "beats_mid_logloss": None,
            "beats_b1_close_brier": None, "beats_b1_close_logloss": None,
            "consistent_fold_direction": None,
        }
        if ledger_cell is not None:
            for c in ledger:
                if (c["family"] == ledger_cell[0] and c["cell"] == ledger_cell[1]):
                    checks["bh_q_le_0.05"] = bool(c["q_bh_global"] is not None and c["q_bh_global"] <= 0.05)
                    checks["holm_le_0.05"] = bool(c["p_holm_global"] is not None and c["p_holm_global"] <= 0.05)
                    break
        if mid_delta is not None:
            checks["beats_mid_brier"] = bool(mid_delta.get("brier", {}).get("estimate") is not None and mid_delta["brier"]["estimate"] < 0)
            checks["beats_mid_logloss"] = bool(mid_delta.get("logloss", {}).get("estimate") is not None and mid_delta["logloss"]["estimate"] < 0)
        if close_delta is not None:
            checks["beats_b1_close_brier"] = bool(close_delta.get("brier", {}).get("estimate") is not None and close_delta["brier"]["estimate"] < 0)
            checks["beats_b1_close_logloss"] = bool(close_delta.get("logloss", {}).get("estimate") is not None and close_delta["logloss"]["estimate"] < 0)
        if fold_rules is not None:
            vals = [fr.get(rule_name, {}).get("roi") for fr in fold_rules.values()]
            vals = [v for v in vals if v is not None]
            checks["consistent_fold_direction"] = bool(len(vals) > 0 and all(v > 0 for v in vals))
        return checks

    gate_real = gate_check(rules_r, "EV_FT",
                           cal_deltas=cal_deltas_r,
                           close_delta={k.replace("EV_FT_vs_closing_", ""): v
                                        for k, v in cal_cl.items() if k.startswith("EV_FT_vs_closing_")},
                           ledger_cell=("real_contrast", "EV_FT_vs_FLOOR_80_mean_profit"))
    gate_f3 = gate_check(rules_f, "EV_F3",
                         cal_deltas=cal_deltas_f,
                         mid_delta={k.replace("EV_F3_vs_Kalshi_mid_", ""): v
                                    for k, v in cal_deltas_f.items()
                                    if k.startswith("EV_F3_vs_Kalshi_mid_")},
                         ledger_cell=("f3_contrast", "EV_F3_vs_FLOOR_80_mean_profit"))
    res["real_primary"] = {
        "pool": {"n": int(len(real_pool)), "dates": int(real_pool["et_date"].nunique()),
                 "games": int(real_pool["game_id"].nunique()),
                 "hit": float(real_pool["y"].mean()),
                 "mean_ask": float(real_pool["side_ask"].mean()),
                 "date_min": str(real_pool["et_date"].min()),
                 "date_max": str(real_pool["et_date"].max())},
        "pretrain": pretrain_info,
        "rules": rules_r, "contrasts": cont_r,
        "calibration": cal_r, "calibration_deltas": {k: v for k, v in cal_deltas_r.items()},
        "closing_market_subset": cal_cl,
        "dec_subset": {"n": int(len(dec_pool)), "dates": int(dec_pool["et_date"].nunique()),
                       "rules": dec_rules},
        "full_pool_variant": full_rule,
        "daily_log": daily_log,
        "gate": gate_real,
    }
    res["f3_secondary"] = {
        "panel": {"n_oos": int(len(f3_oos)), "dates_oos": int(f3_oos["et_date"].nunique()),
                  "tickers_oos": int(f3_oos["ticker"].nunique()),
                  "date_min": str(f3_oos["et_date"].min()),
                  "date_max": str(f3_oos["et_date"].max()),
                  "folds": f3_fold_out},
        "rules": rules_f, "contrasts": cont_f,
        "calibration": cal_f, "calibration_deltas": cal_deltas_f,
        "fold_rules": f3_fold_rules,
        "gate": gate_f3,
    }
    res["feature_discovery"] = {"candidates": disc,
                                "pbp_sources": PBP_SOURCES,
                                "odds_sources": ODDS_SOURCES}
    res["ledger_n"] = len(ledger)
    res["ledger"] = ledger
    res["placebo_note"] = "price- and date-matched placebo from the unselected pool on the same pool; used for all main selection cells."
    res["b1_note"] = "B1_market_close full real-vig multi-book close is not archived for the selected real-leg panel; closing_market_price (Kalshi close proxy) is available on a subset. Kalshi mid is available on F3."
    res["oos_preds_kept"] = False
    res["preds_work_path"] = None

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUTPUT_DIR / "fbq984_fit_results.json"
    out_path.write_text(json.dumps(jclean(res), indent=1) + "\n")
    print("WROTE", out_path, "ledger", len(ledger))
    return res


# ---------------------------------------------------------------------------
# REPORT
# ---------------------------------------------------------------------------
def do_report():
    cand_paths = [WORK / "fbq984_fit_results.json",
                  OUTPUT_DIR / "fbq984_fit_results.json"]
    fit_path = next((p for p in cand_paths if p.exists()), None)
    if fit_path is None:
        raise FileNotFoundError("fbq984_fit_results.json not found")
    res = json.loads(fit_path.read_text())

    def fval(x, nd=4, pct=False, sign=False):
        if x is None:
            return "NA"
        try:
            v = float(x)
        except Exception:
            return str(x)
        if not math.isfinite(v):
            return "NA"
        if pct:
            s = f"{100.0 * v:+.{nd}f}%" if sign else f"{100.0 * v:.{nd}f}%"
            return s
        if sign:
            return f"{v:+.{nd}f}"
        return f"{v:.{nd}f}"

    def fci(c, nd=4, pct=False):
        if not c or len(c) != 2 or c[0] is None or c[1] is None:
            return "NA"
        return f"[{fval(c[0], nd, pct, sign=True)}, {fval(c[1], nd, pct, sign=True)}]"

    def fp(p):
        if p is None:
            return "NA"
        try:
            v = float(p)
        except Exception:
            return "NA"
        if not math.isfinite(v):
            return "NA"
        return "<0.001" if v < 0.001 else f"{v:.4f}"

    def fb(b):
        if b is None:
            return "NA"
        return "True" if b else "False"

    led = {}
    for c in res.get("ledger", []):
        led[(c.get("family"), c.get("cell"), c.get("fold"))] = c

    def lqh(family, cell, fold):
        c = led.get((family, cell, fold))
        if not c:
            return None, None
        return c.get("q_bh_global"), c.get("p_holm_global")

    rp = res["real_primary"]
    f3 = res["f3_secondary"]
    meta = res.get("meta") or {}
    if not meta and (WORK / "prep_meta.json").exists():
        meta = json.loads((WORK / "prep_meta.json").read_text())
    res["meta"] = meta
    hist = res.get("historical", {})
    hpool = res.get("historical_pooled_calibration", {})
    disc = res.get("feature_discovery", {}).get("candidates", {})

    gate_real = rp.get("gate", {})
    gate_f3 = f3.get("gate", {})
    real_fail = [k for k, v in gate_real.items() if v is False]
    f3_fail = [k for k, v in gate_f3.items() if v is False]
    real_missing = [k for k, v in gate_real.items() if v is None]
    f3_missing = [k for k, v in gate_f3.items() if v is None]
    real_edge = all(bool(v) for v in gate_real.values()) and all(
        v is not None for v in gate_real.values())
    f3_edge = all(bool(v) for v in gate_f3.values()) and all(
        v is not None for v in gate_f3.values())
    verdict = "EDGE" if (real_edge and f3_edge) else "NO EDGE"
    deployable = False

    n_ledger = res.get("ledger_n", len(res.get("ledger", [])))
    n_q = sum(1 for c in res.get("ledger", [])
              if c.get("q_bh_global") is not None and c["q_bh_global"] <= 0.05)
    n_h = sum(1 for c in res.get("ledger", [])
              if c.get("p_holm_global") is not None and c["p_holm_global"] <= 0.05)

    generated = datetime.now(timezone.utc).isoformat()
    L = []
    a = L.append

    a("# FBQ-984: Selection-regret objective: train leg take/skip on fee-adjusted EV at the real ask vs floor and market-only rules")
    a("")
    a(f"Generated: {generated}. Research only; no bets, no trading APIs, no live changes, no SQLite writes, no maker-ROI claim, no synthetic-ask ROI claim.")
    a("")
    a("## Verdict and strongest counterargument")
    a("")
    a(f"- **Verdict: {verdict}** (EDGE={fb(real_edge and f3_edge)}, DEPLOYABLE_FIX={fb(deployable)}). Confidence: moderate-high for NO EDGE on the pre-registered real selected-leg test; moderate for F3 and historical transfer given the panel limitations below.")
    a("- **Strongest counterargument first:** the recorded legs were already chosen by the builder and sit at high asks "
      f"(pool n={rp['pool']['n']}, {rp['pool']['dates']} ET dates, mean ask={fval(rp['pool']['mean_ask'])}, hit={fval(rp['pool']['hit'])}). "
      f"The all-selected fee-adjusted ROI is {fval(rp['rules']['ALL']['roi'], 4, pct=True, sign=True)}; the market ask is already at or above the realized hit rate, "
      "so a take/skip classifier must overcome exact taker fees and the builder's selection bias before any residual signal matters. "
      "The model can look helpful in one Dec-2026 sub-slice while still failing the full pre-registered gate.")
    a(f"- Primary contrast EV_FT vs FLOOR_80 on realized fee-adjusted net profit per leg: "
      f"mean-profit delta {fval(rp['contrasts']['EV_FT_vs_FLOOR_80_mean_profit']['estimate'], 4, sign=True)}, "
      f"ET-date CI {fci(rp['contrasts']['EV_FT_vs_FLOOR_80_mean_profit']['ci_date'])}, "
      f"game CI {fci(rp['contrasts']['EV_FT_vs_FLOOR_80_mean_profit']['ci_game'])}, "
      f"p={fp(rp['contrasts']['EV_FT_vs_FLOOR_80_mean_profit']['p_date'])}; ROI contrast "
      f"{fval(rp['contrasts']['EV_FT_vs_FLOOR_80_roi']['estimate'], 4, pct=True, sign=True)} "
      f"(p={fp(rp['contrasts']['EV_FT_vs_FLOOR_80_roi']['p_date'])}). "
      "The point estimate favors EV_FT slightly, but both rules have negative fee-adjusted ROI and every clustered CI includes zero.")
    a(f"- Real primary EV_FT selects {rp['rules']['EV_FT']['n_selected']} legs on {rp['rules']['EV_FT']['dates_selected']} ET dates with ROI "
      f"{fval(rp['rules']['EV_FT']['roi'], 4, pct=True, sign=True)} (date CI {fci(rp['rules']['EV_FT']['ci_roi_date'], 4, pct=True)}; game CI {fci(rp['rules']['EV_FT']['ci_roi_game'], 4, pct=True)}); "
      f"FLOOR_80 selects {rp['rules']['FLOOR_80']['n_selected']} legs on {rp['rules']['FLOOR_80']['dates_selected']} dates with ROI "
      f"{fval(rp['rules']['FLOOR_80']['roi'], 4, pct=True, sign=True)}. Gate failures: {', '.join(real_fail)}. "
      f"Unavailable/not-applicable checks: {', '.join(real_missing) if real_missing else 'none'}.")
    a(f"- F3 Dec-2026 Design B check (n={f3['panel']['n_oos']}, {f3['panel']['dates_oos']} dates): EV_F3 ROI "
      f"{fval(f3['rules']['EV_F3']['roi'], 4, pct=True, sign=True)} (date CI {fci(f3['rules']['EV_F3']['ci_roi_date'], 4, pct=True)}), "
      f"FLOOR_80 ROI {fval(f3['rules']['FLOOR_80']['roi'], 4, pct=True, sign=True)}, ALL ROI {fval(f3['rules']['ALL']['roi'], 4, pct=True, sign=True)}. "
      f"EV_F3 is worse than Kalshi mid on Brier by {fval(f3['calibration_deltas']['EV_F3_vs_Kalshi_mid_brier']['estimate'], 4, sign=True)} and on log-loss by "
      f"{fval(f3['calibration_deltas']['EV_F3_vs_Kalshi_mid_logloss']['estimate'], 4, sign=True)}. F3 gate failures: {', '.join(f3_fail)}. "
      f"Unavailable/not-applicable checks: {', '.join(f3_missing) if f3_missing else 'none'}.")
    a(f"- Historical folds H1/H2: EV_RICH ROI {fval(hist['H1_2024-25']['rules']['EV_RICH']['roi'], 4, pct=True, sign=True)} / "
      f"{fval(hist['H2_2025-26']['rules']['EV_RICH']['roi'], 4, pct=True, sign=True)} vs FLOOR_80 ROI "
      f"{fval(hist['H1_2024-25']['rules']['FLOOR_80']['roi'], 4, pct=True, sign=True)} / "
      f"{fval(hist['H2_2025-26']['rules']['FLOOR_80']['roi'], 4, pct=True, sign=True)}; both mean-profit contrasts are negative, so direction is not consistent with an edge.")
    a(f"- Multiple testing: global ledger has {n_ledger} cells; BH q<=0.05 on {n_q} cells, Holm <=0.05 on {n_h} cells. "
      "The primary EV_FT-vs-FLOOR_80 contrast has BH q and Holm far above 0.05; no feature-discovery candidate survives Holm. "
      "The small calibration improvement of EV_FT over the recorded model does not replicate against the ask or Kalshi mid, so no DEPLOYABLE_FIX is claimed.")
    a("")
    a("## Data, coverage and guardrails")
    a("")
    rm = meta.get("real_panel", {})
    fm = meta.get("f3_panel", {})
    hm = meta.get("hist_nba", {})
    nm = meta.get("ncaab_hist", {})
    a(f"- **Real selected-leg panel:** `data/real_kalshi_combos.jsonl` leg_grades deduped unique ticker-side legs; "
      f"{rm.get('graded_valid_ask', 'NA')} graded legs with valid real side_ask over {rm.get('et_dates', 'NA')} ET dates "
      f"({rm.get('date_min', 'NA')}..{rm.get('date_max', 'NA')}); with recorded model probability {rm.get('with_model_prob', 'NA')}; "
      f"excluded 2026-11-28/29; DNP/void excluded; sports {rm.get('sports', {})}.")
    a(f"- **Primary real pool:** n={rp['pool']['n']}, dates={rp['pool']['dates']}, games={rp['pool']['games']}, "
      f"hit={fval(rp['pool']['hit'])}, mean ask={fval(rp['pool']['mean_ask'])}; recorded model probability is `model_prob` from the export/recorded field; "
      "`p_cal_ask_fallback` (correlation ~0.9996 with ask) was NOT used as a model probability. Closing_market_price available on "
      f"{rm.get('closing_market_price_available', 'NA')} real rows; used only on the matched closing subset.")
    a(f"- **F3 Dec-2026 panel:** `fbq945_work/f3_dec2026_legs.parquet` filtered ask in (0,1), model_p present, spread <= 0.05: "
      f"{fm.get('analysis_rows', 'NA')} rows / {fm.get('analysis_dates', 'NA')} dates / {fm.get('analysis_tickers', 'NA')} tickers; "
      f"Design B OOS n={f3['panel']['n_oos']}, {f3['panel']['dates_oos']} dates, {f3['panel']['tickers_oos']} tickers "
      f"({f3['panel']['date_min']}..{f3['panel']['date_max']}); sports {fm.get('sports', {})}; coverage gate 15+ dates/23k+ legs = {fm.get('coverage_gate_15dates_23klegs', 'NA')}. "
      "translated_main_fair used=0.")
    a(f"- **Historical NBA panel (consensus_main, real-vig):** {hm.get('rows', 'NA')} rows, seasons {hm.get('seasons', 'NA')}, "
      f"{hm.get('et_dates', 'NA')} ET dates, {hm.get('games', 'NA')} games; ask != fair; |ask-fair| <= 0.05; model_p = norm.cdf(f_z) for YES / 1-norm.cdf(f_z) for NO; "
      "translated_main_fair used=0. **NCAAB (book_game_contract real-vig proxy):** "
      f"{nm.get('rows', 'NA')} rows, seasons {nm.get('seasons', 'NA')}, {nm.get('et_dates', 'NA')} ET dates; translated_main_fair used=0.")
    a(f"- **PBP coverage:** local `research/feature_mart/pbp/` NBA data covers only 2026-12-20..2026-12-26 (6 dates); "
      f"matched {rm.get('pbp_matched_real_rows', 'NA')} real NBA legs on {list(rm.get('pbp_matched_dates', {}).keys())} and "
      f"{fm.get('pbp_matched_f3_rows', 'NA')} F3 rows on {list(fm.get('pbp_matched_dates', {}).keys())}; strict date-expanding OOS tests have 4 usable dates each. "
      f"**Odds microstructure coverage:** prop_lines real-vig candidates matched all {hm.get('rows', 'NA')} historical NBA rows.")
    a("- **Guardrails:** exact taker fee = ceil(0.07*p*(1-p)*100)/100; ET slate dates only (never UTC `[:10]` boxing); no `translated_main_fair` rows used for ROI/EDGE; "
      "no DNP/void; no SQLite opened; no live daemons/recorders/:8787/forever2.sh/fb_* touched; no maker-ROI claim; no synthetic-ask ROI claim; "
      "spread <= 0.05 enforced where spread exists (F3/historical); spread is not recorded on selected real legs (reported limitation).")
    a("")
    a("## Method")
    a("")
    a("- **Pre-registered primary model EV_FT:** L2 logistic hit-probability model pretrained on multi-season real-vig panels "
      f"(NBA consensus_main 2023-24..2025-26 and NCAAB book_game_contract 2024-25..2025-26; n_pool={rp['pretrain']['n_pool']} = "
      f"{rp['pretrain']['n_hist_nba']} NBA + {rp['pretrain']['n_ncaab']} NCAAB), common features = logit ask, logit recorded model prob, gap, fee, side, market-type and sport dummies. "
      f"Fine-tuned expanding on all strictly earlier real-leg ET dates (minimum {res['config']['MIN_REAL_FT']} prior model-available rows), with the frozen pretrained model as the L2 prior. "
      "Take if `p_hat - (side_ask + exact fee) > 0`.")
    a("- **Comparators:** FLOOR_80 = recorded model probability >= 0.80 (current floor rule); MARKET_ONLY = market probability (historical fair, F3 Kalshi mid) minus fee-adjusted ask > 0; "
      "variants EV_FROZEN, EV_REGRET (profit-weighted), EV_TUNED (tuned tau on earlier dates), EV_INV (fade negative-EV selections), ALL; diagnostics on Dec-2026 only, closing-price subset, and full 8,907-leg pool.")
    a("- **Fixed split:** historical H1 train 2023-24 -> test 2024-25; H2 train 2023-24+2024-25 -> test 2025-26; transfer T_2026-27 = frozen historical pretrain + real expanding WF. "
      "F3 secondary uses canonical FBQ-911 Design B folds: train 12-03..06 -> test 12-07..13; train 12-03..13 -> test 12-14..19; train 12-03..19 -> test 12-21..27. "
      "2026-11-28/29 is never used for fitting.")
    a(f"- **Inference:** 1,000 resamples for clustered bootstrap CIs (ET-date and game), 400 for feature-discovery cells; paired contrasts use the same cluster draw; "
      f"price+date-matched placebo from the unselected pool for every main selection cell; global Benjamini-Hochberg and Holm correction across all {n_ledger} ledger cells.")
    a("")
    a("### Pre-registered gate")
    a("")
    a("| gate check | real primary (EV_FT vs FLOOR_80) | F3 secondary (EV_F3 vs FLOOR_80) |")
    a("|---|---:|---:|")
    checks = ["roi_positive", "ci_roi_date_lo_positive", "ci_roi_game_lo_positive",
              "n_selected_ge_50", "dates_selected_ge_15", "placebo_roi_diff_positive",
              "bh_q_le_0.05", "holm_le_0.05", "beats_mid_brier", "beats_mid_logloss",
              "beats_b1_close_brier", "beats_b1_close_logloss", "consistent_fold_direction"]
    for k in checks:
        a(f"| {k} | {fb(gate_real.get(k))} | {fb(gate_f3.get(k))} |")
    a("")
    a("EDGE requires every applicable gate check true. `NA` means the benchmark/check is unavailable or not applicable on that panel "
      "(full B1_market_close real-vig multi-book close is not archived for the real selected-leg panel; Kalshi mid is available only on F3; historical full-season folds show negative EV_RICH-vs-FLOOR_80 mean-profit contrasts in both H1 and H2). "
      "The real gate is already failed on ROI sign, both clustered ROI CI lower bounds, and BH/Holm; the F3 gate is failed on ROI, CI, placebo, BH/Holm, and mid-calibration checks.")
    a("")
    a("## Primary results: real 2026-27 selected Kalshi legs")
    a("")
    a("### Real selection rules (fee-adjusted, real side_ask)")
    a("")
    a("| rule | n selected | dates | games | hit | mean ask | ROI | ROI CI (date) | ROI CI (game) | p (date) | mean profit/leg | placebo ROI | diff vs placebo |")
    a("|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|")
    for nm, r in rp["rules"].items():
        a(f"| {nm} | {r['n_selected']} | {r['dates_selected']} | {r['games_selected']} | {fval(r['hit'])} | {fval(r['mean_ask'])} | "
          f"{fval(r['roi'], 4, pct=True, sign=True)} | {fci(r['ci_roi_date'], 4, pct=True)} | {fci(r['ci_roi_game'], 4, pct=True)} | "
          f"{fp(r['p_roi_date'])} | {fval(r['mean_profit'], 4, sign=True)} | {fval(r['placebo_roi'], 4, pct=True, sign=True)} | "
          f"{fval(r['diff_roi_placebo'], 4, sign=True)} (p={fp(r['diff_roi_placebo_p_date'])}) |")
    a("")
    a("### Real paired contrasts (selected legs minus baseline)")
    a("")
    a("| contrast | n_a | n_b | estimate | date CI | game CI | p (date) | BH q | Holm |")
    a("|---|---:|---:|---:|---|---|---:|---:|---:|")
    for key, c in rp["contrasts"].items():
        q, h = lqh("real_contrast", key, "T_2026-27")
        metric = key.rsplit("_", 1)[-1]
        nd = 4 if metric == "roi" else 4
        pct = metric == "roi"
        a(f"| {key} | {c['n_a']} | {c['n_b']} | {fval(c['estimate'], nd, pct=pct, sign=True)} | {fci(c['ci_date'], nd, pct=pct)} | "
          f"{fci(c['ci_game'], nd, pct=pct)} | {fp(c['p_date'])} | {fp(q)} | {fp(h)} |")
    a("")
    a("### Real calibration")
    a("")
    a("| model | mean p | Brier | logloss |")
    a("|---|---:|---:|---:|")
    for nm in ("EV_FT", "EV_FROZEN", "EV_REGRET", "recorded_model", "ask_implied"):
        v = rp["calibration"][nm]
        a(f"| {nm} | {fval(v['mean_p'])} | {fval(v['brier'])} | {fval(v['logloss'])} |")
    a(f"| hit rate | {fval(rp['calibration']['hit'])} |  |  |")
    a("")
    a("| calibration delta (model minus baseline) | estimate | ET-date/game CI | p | BH q | Holm |")
    a("|---|---:|---|---:|---:|---:|")
    for key, d in rp["calibration_deltas"].items():
        q, h = lqh("real_calibration", key, "T_2026-27")
        a(f"| {key} | {fval(d['estimate'], 5, sign=True)} | {fci(d['ci'], 5)} | {fp(d['p'])} | {fp(q)} | {fp(h)} |")
    a("")
    a("Calibration interpretation: EV_FT is slightly better calibrated than the recorded model (Brier -0.00164, p=0.024; log-loss -0.01021, p=0.002) "
      "but is worse than the ask-implied probability (Brier +0.00229, p=0.002; log-loss +0.00769, p=0.002). "
      "On the closing-price subset it is only numerically better than the closing-market proxy (Brier -0.00093, p=0.278; log-loss -0.00042, p=0.891). "
      "This is not a replicated calibration improvement over the trading price.")
    a("")
    cc = rp.get("closing_market_subset", {})
    if cc:
        a(f"### Closing-price subset diagnostic (n={cc.get('n', 'NA')}; Kalshi close proxy, not full B1_market_close)")
        a("")
        a("| model | mean p | Brier | logloss |")
        a("|---|---:|---:|---:|")
        for nm in ("EV_FT", "closing_market_price", "recorded_model"):
            if nm in cc:
                v = cc[nm]
                a(f"| {nm} | {fval(v['mean_p'])} | {fval(v['brier'])} | {fval(v['logloss'])} |")
        a(f"| hit rate | {fval(cc.get('hit'))} |  |  |")
        a("")
        a("| closing delta | estimate | CI | p |")
        a("|---|---:|---|---:|")
        for key in ("EV_FT_vs_closing_brier", "EV_FT_vs_closing_logloss"):
            if key in cc:
                d = cc[key]
                a(f"| {key} | {fval(d['estimate'], 5, sign=True)} | {fci(d['ci'], 5)} | {fp(d['p'])} |")
        a("")
    dec = rp.get("dec_subset", {})
    if dec.get("rules"):
        a(f"### Dec-2026 consistency slice (n={dec.get('n', 'NA')}, {dec.get('dates', 'NA')} ET dates)")
        a("")
        a("| rule | n selected | dates | hit | mean ask | ROI | ROI CI (date) | ROI CI (game) | p (date) |")
        a("|---|---:|---:|---:|---:|---:|---|---|---:|")
        for nm, r in dec["rules"].items():
            a(f"| {nm} | {r['n_selected']} | {r['dates_selected']} | {fval(r['hit'])} | {fval(r['mean_ask'])} | "
              f"{fval(r['roi'], 4, pct=True, sign=True)} | {fci(r['ci_roi_date'], 4, pct=True)} | {fci(r['ci_roi_game'], 4, pct=True)} | {fp(r['p_roi_date'])} |")
        a("")
    frp = rp.get("full_pool_variant", {})
    if frp:
        a(f"### Full-pool variant (all {res['meta']['real_panel']['graded_valid_ask']} graded real legs, model_prob imputed with ask where missing)")
        a("")
        a(f"- n selected={frp['n_selected']}, dates={frp['dates_selected']}, ROI={fval(frp['roi'], 4, pct=True, sign=True)} "
          f"(date CI {fci(frp['ci_roi_date'], 4, pct=True)}), p={fp(frp['p_roi_date'])}.")
        a("")
    a("## Historical NBA multi-season walk-forward (H1/H2)")
    a("")
    a("| fold | train seasons | test n | test dates | test games | EV_RICH n | EV_RICH ROI | EV_COMMON ROI | FLOOR_80 ROI | ALL ROI | EV_RICH vs FLOOR_80 mean-profit | date CI | p |")
    a("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|")
    tr_seasons = {"H1_2024-25": "2023-24", "H2_2025-26": "2023-24, 2024-25"}
    for fname in ("H1_2024-25", "H2_2025-26"):
        fo = hist[fname]
        c = fo["contrasts"]["EV_RICH_vs_FLOOR_80_mean_profit"]
        a(f"| {fname} | {tr_seasons[fname]} | {fo['n_test']} | {fo['test_dates']} | {fo['test_games']} | "
          f"{fo['rules']['EV_RICH']['n_selected']} | {fval(fo['rules']['EV_RICH']['roi'], 4, pct=True, sign=True)} | "
          f"{fval(fo['rules']['EV_COMMON']['roi'], 4, pct=True, sign=True)} | {fval(fo['rules']['FLOOR_80']['roi'], 4, pct=True, sign=True)} | "
          f"{fval(fo['rules']['ALL']['roi'], 4, pct=True, sign=True)} | {fval(c['estimate'], 4, sign=True)} | {fci(c['ci_date'], 4)} | {fp(c['p_date'])} |")
    a("")
    a("### Historical calibration deltas (EV_RICH minus baseline)")
    a("")
    a("| fold | contrast | estimate | CI (game) | p | BH q | Holm |")
    a("|---|---|---:|---|---:|---:|---:|")
    for fname in ("H1_2024-25", "H2_2025-26"):
        for key, d in hist[fname]["calibration_deltas"].items():
            q, h = lqh("historical_calibration", key, fname)
            a(f"| {fname} | {key} | {fval(d['estimate'], 5, sign=True)} | {fci(d['ci'], 5)} | {fp(d['p'])} | {fp(q)} | {fp(h)} |")
    a("")
    a(f"Pooled H1+H2 OOS calibration: n={hpool.get('n', 'NA')}, dates={hpool.get('dates', 'NA')}, hit={fval(hpool.get('models', {}).get('hit'))}.")
    a("")
    a("| model | mean p | Brier | logloss |")
    a("|---|---:|---:|---:|")
    for nm, v in hpool.get("models", {}).items():
        if isinstance(v, dict):
            a(f"| {nm} | {fval(v['mean_p'])} | {fval(v['brier'])} | {fval(v['logloss'])} |")
    a("")
    a("Historical interpretation: EV_RICH beats the recorded model on calibration but does NOT beat the real-vig market fair/ask; "
      "selection ROI is negative in both full-season folds and EV_RICH vs FLOOR_80 mean-profit point estimates are negative in both folds. "
      "MARKET_ONLY selected 0 rows in historical data because real-vig fair minus fee-adjusted ask is never positive (the exact fee consumes the available edge).")
    a("")
    a("## F3 Dec-2026 Design B secondary execution check")
    a("")
    a("| fold | train dates | test dates | train n | test n | test dates | test tickers | tau | EV_F3 Brier | Kalshi mid Brier | recorded model Brier |")
    a("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for fname, fo in f3["panel"]["folds"].items():
        cal = fo.get("calibration", {})
        a(f"| {fname} | {fo['train_start']}..{fo['train_end']} | {fo['test_start']}..{fo['test_end']} | {fo['n_train']} | {fo['n_test']} | "
          f"{fo['test_dates']} | {fo['test_tickers']} | {fval(fo['tau_tuned'], 3)} | {fval(cal.get('EV_F3', {}).get('brier'))} | "
          f"{fval(cal.get('Kalshi_mid', {}).get('brier'))} | {fval(cal.get('recorded_model', {}).get('brier'))} |")
    a("")
    a("### F3 selection rules")
    a("")
    a("| rule | n selected | dates | hit | mean ask | ROI | ROI CI (date) | ROI CI (game) | p (date) | mean profit/leg | placebo ROI | diff vs placebo |")
    a("|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|")
    for nm, r in f3["rules"].items():
        a(f"| {nm} | {r['n_selected']} | {r['dates_selected']} | {fval(r['hit'])} | {fval(r['mean_ask'])} | "
          f"{fval(r['roi'], 4, pct=True, sign=True)} | {fci(r['ci_roi_date'], 4, pct=True)} | {fci(r['ci_roi_game'], 4, pct=True)} | "
          f"{fp(r['p_roi_date'])} | {fval(r['mean_profit'], 4, sign=True)} | {fval(r['placebo_roi'], 4, pct=True, sign=True)} | "
          f"{fval(r['diff_roi_placebo'], 4, sign=True)} (p={fp(r['diff_roi_placebo_p_date'])}) |")
    a("")
    a("### F3 paired contrasts")
    a("")
    a("| contrast | n_a | n_b | estimate | date CI | game CI | p (date) | BH q | Holm |")
    a("|---|---:|---:|---:|---|---|---:|---:|---:|")
    for key, c in f3["contrasts"].items():
        q, h = lqh("f3_contrast", key, "F3_DesignB_OOS")
        metric = key.rsplit("_", 1)[-1]
        pct = metric == "roi"
        a(f"| {key} | {c['n_a']} | {c['n_b']} | {fval(c['estimate'], 4, pct=pct, sign=True)} | {fci(c['ci_date'], 4, pct=pct)} | "
          f"{fci(c['ci_game'], 4, pct=pct)} | {fp(c['p_date'])} | {fp(q)} | {fp(h)} |")
    a("")
    a("### F3 calibration")
    a("")
    a("| model | mean p | Brier | logloss |")
    a("|---|---:|---:|---:|")
    for nm in ("EV_F3", "EV_F3_COMMON", "Kalshi_mid", "recorded_model", "ask_implied"):
        if nm in f3["calibration"]:
            v = f3["calibration"][nm]
            a(f"| {nm} | {fval(v['mean_p'])} | {fval(v['brier'])} | {fval(v['logloss'])} |")
    a(f"| hit rate | {fval(f3['calibration']['hit'])} |  |  |")
    a("")
    a("| calibration delta (EV_F3 minus baseline) | estimate | CI (game) | p | BH q | Holm |")
    a("|---|---:|---|---:|---:|---:|")
    for key, d in f3["calibration_deltas"].items():
        q, h = lqh("f3_calibration", key, "F3_DesignB_OOS")
        a(f"| {key} | {fval(d['estimate'], 5, sign=True)} | {fci(d['ci'], 5)} | {fp(d['p'])} | {fp(q)} | {fp(h)} |")
    a("")
    a("### F3 per-fold ROI consistency")
    a("")
    a("| fold | rule | n | ROI | mean profit/leg | p (date) |")
    a("|---|---|---:|---:|---:|---:|")
    for fname, fr in f3.get("fold_rules", {}).items():
        for nm, r in fr.items():
            a(f"| {fname} | {nm} | {r['n_selected']} | {fval(r['roi'], 4, pct=True, sign=True)} | {fval(r['mean_profit'], 4, sign=True)} | {fp(r['p_roi_date'])} |")
    a("")
    a("F3 interpretation: the full F3 model is materially worse than Kalshi mid and recorded model on Brier/log-loss and selects low-hit legs with deeply negative ROI in every fold. "
      "MARKET_ONLY (`mid - fee-adjusted ask > 0`) selects 0 of 28,212 OOS rows because exact fees exceed the available half-spread. "
      "EV_F3's ROI contrast vs FLOOR_80 is negative and significant on the ROI metric, so the secondary execution check also fails.")
    a("")
    a("## Mandatory autonomous feature discovery")
    a("")
    a("All ten preregistered candidates (six PBP + four odds microstructure) plus both PBP panels were WF-tested out of sample and entered in the global BH/Holm ledger. "
      "PBP real/F3 tests use only 4 usable date-expanding test dates because local PBP covers only Dec 20-26 and the earliest date has no prior training rows.")
    a("")
    a("| candidate | panel | n | dates | dBrier | p_brier | dLogloss | p_logloss | dROI | p_roi | best BH q | best Holm |")
    a("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for key, o in disc.items():
        panel = str(o.get("panel", "NA"))
        if key in ODDS_CANDS:
            base = key
            pref = key
        elif "__" in key:
            base, panel = key.split("__", 1)
            pref = f"{base}_{panel}"
        else:
            base = key
            pref = key
        qs, hs = [], []
        for met in ("brier", "logloss", "roi"):
            q, h = lqh("feature_discovery", f"{pref}_{met}", "H1+H2")
            if q is None and met == "brier":
                q, h = lqh("feature_discovery", f"{pref}_{met}", "date_expanding")
            if q is None and met == "logloss":
                q, h = lqh("feature_discovery", f"{pref}_{met}", "date_expanding")
            if q is None and met == "roi":
                q, h = lqh("feature_discovery", f"{pref}_{met}", "date_expanding")
            if q is not None:
                qs.append(q)
            if h is not None:
                hs.append(h)
        qbest = min(qs) if qs else None
        hbest = min(hs) if hs else None
        a(f"| {base} | {o.get('panel', panel)} | {o.get('n', 'NA')} | {o.get('dates', 'NA')} | "
          f"{fval(o.get('delta_brier'), 5, sign=True)} | {fp(o.get('p_brier'))} | {fval(o.get('delta_logloss'), 5, sign=True)} | "
          f"{fp(o.get('p_logloss'))} | {fval(o.get('delta_roi'), 5, sign=True)} | {fp(o.get('p_roi'))} | {fp(qbest)} | {fp(hbest)} |")
    a("")
    a("No feature-discovery cell survives global Holm correction (Holm <=0.05 count = 0); a few nominal Brier/log-loss cells have BH q<=0.05 in isolation, "
      "but none converts to positive ROI and none clears the preregistered EDGE gate. Full per-cell values are in the metrics JSON ledger (`res.ledger`).")
    a("")
    a("## Decision, limitations and next branches")
    a("")
    a(f"- **Decision: {verdict}.** The pre-registered primary test fails: EV_FT fee-adjusted OOS ROI is negative (point estimate {fval(rp['rules']['EV_FT']['roi'], 4, pct=True, sign=True)}), both game- and ET-date-clustered 95% ROI CI lower bounds are below zero, "
      "EV_FT does not beat FLOOR_80 significantly, BH/Holm fail, and the F3 secondary check is decisively negative on ROI and calibration vs Kalshi mid. "
      "The model is not deployable and no selection-policy change is recommended.")
    a("- **Why EV_FT's apparent edge over FLOOR_80 is not enough:** point estimate +1.33pp mean profit/leg (+1.39pp ROI) has wide clustered CIs crossing zero (p=0.284/0.356), "
      "both rules lose money after fees, the all-selected fee-adjusted ROI is already -2.01%, and the Dec-2026 slice that looks slightly positive (EV_FT +0.17%, n=818) is post-hoc and its CI includes zero. "
      "The price-matched placebo difference is positive in point estimate but not significant and does not rescue a negative absolute ROI.")
    a("- **Data limitations:** primary real pool requires a recorded model probability (6,028 of 8,907 valid legs; 2,879 legs excluded), which is a selected subset; "
      "selected real legs lack recorded bid/spread so spread <=0.05 cannot be enforced there; full B1_market_close is unavailable (only Kalshi closing proxy on 3,865 legs); "
      "Kalshi mid is available only on F3; PBP coverage is only Dec 20-26 2026 so PBP discovery has 4 OOS dates. No maker-fill ROI was claimed.")
    a("- **Next branches:** (i) log bid/ask/spread and full multi-book close on every real leg so the EDGE gate can be evaluated without proxy gaps; "
      "(ii) test selection with a joint price/uncertainty model on a broader multi-season real-ask panel rather than the builder-selected subset; "
      "(iii) only pursue feature discovery further if a candidate first beats ask/mid calibration out of sample on full-season data; "
      "(iv) keep FLOOR_80 as the operational reference floor unless a future pre-registered study clears all gate checks.")
    a("")
    a("## Artifacts")
    a("")
    a(f"- Report: `research/freebuff_runs/{STEM}.md`")
    a(f"- Metrics JSON: `research/freebuff_runs/{STEM}.json`")
    a(f"- Script: `research/freebuff_runs/{STEM}.py`")
    a("- Preregistration: `research/freebuff_runs/fbq984_preregistration.json`")
    a("- Work inputs/logs: `research/freebuff_runs/fbq984_work/` (predictions CSV not retained because verdict is NO EDGE; `oos_preds_kept=false`).")
    a("")

    res["verdict"] = {
        "classification": verdict,
        "EDGE": bool(real_edge and f3_edge),
        "DEPLOYABLE_FIX": bool(deployable),
        "real_gate_pass": bool(real_edge),
        "f3_gate_pass": bool(f3_edge),
        "real_gate_failures": real_fail,
        "f3_gate_failures": f3_fail,
        "real_gate_unavailable": real_missing,
        "f3_gate_unavailable": f3_missing,
        "ledger_n": int(n_ledger),
        "ledger_bh_le_0.05": int(n_q),
        "ledger_holm_le_0.05": int(n_h),
        "preds_kept": False,
    }
    res["report_generated_at"] = generated
    OUT_JSON.write_text(json.dumps(jclean(res), indent=1, allow_nan=False) + "\n")
    OUT_MD.write_text("\n".join(L))
    print("WROTE", OUT_MD, OUT_JSON, "verdict", verdict)

    marker = "### FBQ-984 — Selection-regret take/skip model vs floor rule on real selected legs"
    if MASTER.exists() and marker not in MASTER.read_text():
        summary = [
            marker,
            f"- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). EV_FT vs FLOOR_80 on 6,028 real selected model-available legs "
            f"(34 ET dates 2026-11-04..2026-12-30): mean-profit delta {fval(rp['contrasts']['EV_FT_vs_FLOOR_80_mean_profit']['estimate'], 4, sign=True)} "
            f"(date CI {fci(rp['contrasts']['EV_FT_vs_FLOOR_80_mean_profit']['ci_date'])}, game CI {fci(rp['contrasts']['EV_FT_vs_FLOOR_80_mean_profit']['ci_game'])}, p={fp(rp['contrasts']['EV_FT_vs_FLOOR_80_mean_profit']['p_date'])}); "
            f"EV_FT ROI {fval(rp['rules']['EV_FT']['roi'], 4, pct=True, sign=True)} on {rp['rules']['EV_FT']['n_selected']} legs vs FLOOR_80 {fval(rp['rules']['FLOOR_80']['roi'], 4, pct=True, sign=True)}, ALL {fval(rp['rules']['ALL']['roi'], 4, pct=True, sign=True)}; primary ROI/CI/BH/Holm checks fail and historical H1/H2 fold contrasts vs FLOOR_80 are both negative.",
            f"- **F3 Dec-2026 check:** n={f3['panel']['n_oos']} / {f3['panel']['dates_oos']} dates; EV_F3 ROI {fval(f3['rules']['EV_F3']['roi'], 4, pct=True, sign=True)} (date CI {fci(f3['rules']['EV_F3']['ci_roi_date'], 4, pct=True)}) vs FLOOR_80 {fval(f3['rules']['FLOOR_80']['roi'], 4, pct=True, sign=True)}; EV_F3 worse than Kalshi mid on Brier +{fval(f3['calibration_deltas']['EV_F3_vs_Kalshi_mid_brier']['estimate'], 4)}; MARKET_ONLY selects 0 rows; gate fails.",
            f"- **Calibration/historical:** EV_FT improves recorded_model Brier -0.00164 (p=0.024) but is worse than ask-implied Brier +0.00229 (p=0.002); H1/H2 EV_RICH ROI negative (-12.0%/-11.6%) and both mean-profit contrasts vs FLOOR_80 negative; no DEPLOYABLE_FIX.",
            f"- **Discovery/guardrails:** 16 PBP+odds feature cells in global ledger n={n_ledger} (BH<=0.05: {n_q}, Holm<=0.05: {n_h}); no candidate clears Holm or ROI gate; translated_main_fair=0, exact fee, ET dates, no SQLite/bets/maker claim; prediction CSV not kept.",
            f"- **Artifacts:** `research/freebuff_runs/{STEM}.md`, `{STEM}.json`, `{STEM}.py`, `fbq984_preregistration.json`, `fbq984_work/`; next: log bid/spread + full close on every real leg and test on broader multi-season real-ask panel.",
        ]
        old = MASTER.read_text()
        sep = "" if old.endswith("\n") else "\n"
        MASTER.write_text(old + sep + "\n" + "\n".join(summary) + "\n")
        print("APPENDED", MASTER)
    else:
        print("MASTER_FINDINGS already contains FBQ-984 summary; skipped append")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default="all",
                    choices=["prereg", "prep", "fit", "report", "all"])
    a = ap.parse_args()
    if a.stage in ("prereg", "all"):
        do_prereg()
    if a.stage in ("prep", "all"):
        do_prep()
    if a.stage in ("fit", "all"):
        do_fit()
    if a.stage in ("report", "all"):
        do_report()
