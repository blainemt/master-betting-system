#!/usr/bin/env python3
"""FBQ-998: Overlap-aware fractional Kelly bankroll sizing from $10 to $1M.

Research only. Read-only derived inputs; no SQLite, no bets, no APIs, no live
model/recorder changes, no secrets, no push. All new files stay under
research/freebuff_runs/. Exact taker fee ceil(0.07*p*(1-p)*100)/100; ET dates;
zero translated_main_fair rows; no maker-ROI claim.

Stages:
  prep    local light build of compact inputs into fbq998_work/inputs and
          agent37_input staging (<=100MB)
  fit     model fits / walk-forward OOS / feature tests / ticket simulation
          (Agent37: reads AGENT37_INPUT_DIR, writes AGENT37_OUTPUT_DIR)
  report  local formatting of MD + JSON + preds CSV (no-overwrite guard)
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import warnings
import zlib
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

BASE = Path("/workspace/master-betting")
RUNS = BASE / "research" / "freebuff_runs"
WORK = RUNS / "fbq998_work"
INP = WORK / "inputs"
STAGE = WORK / "agent37_input"
AGENT_OUT = WORK / "agent37_out"
STEM = "fbq998_strat_fractional_kelly_overlap_10_to_1m"
OUT_MD = RUNS / (STEM + ".md")
OUT_JSON = RUNS / (STEM + ".json")
OUT_PREDS = RUNS / (STEM + "_preds.csv")
PREREG = RUNS / "fbq998_preregistration.json"

INPUT_DIR = Path(os.environ.get("AGENT37_INPUT_DIR", str(INP)))
OUTPUT_DIR = Path(os.environ.get("AGENT37_OUTPUT_DIR", str(WORK)))
SEED = 9982026
CUTOFF = "2026-12-27"
EXCL_DATES = {"2026-11-28", "2026-11-29"}
B_BOOT = 1000
B_SIM = 2000
T_SIM = 365
K_SCEN = 64
MIN_FT = 60
Z_LCB = 1.2816

MARKET_KINDS = ["points", "rebounds", "assists", "threes", "total", "spread",
                "moneyline", "goal", "saves", "sog", "receptions", "yards",
                "td", "other"]
SPORTS = ["nba", "nfl", "nhl", "cbb", "cfb"]


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def log(msg):
    print(msg, flush=True)


def fee_exact(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    z = np.clip(np.asarray(z, float), -35.0, 35.0)
    return 1.0 / (1.0 + np.exp(-z))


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


def parse_ticker_date(t):
    m = re.search(r"-(\d{2})([A-Z]{3})(\d{2})", str(t or ""))
    if not m:
        return None
    mon = {"JAN": "01", "FEB": "02", "MAR": "03", "APR": "04", "MAY": "05",
           "JUN": "06", "JUL": "07", "AUG": "08", "SEP": "09", "OCT": "10",
           "NOV": "11", "DEC": "12"}.get(m.group(2))
    if not mon:
        return None
    return f"20{int(m.group(1)):02d}-{mon}-{int(m.group(3)):02d}"


def norm_market_kind(*vals):
    s = " ".join(str(v or "") for v in vals).lower()
    if "3pt" in s or "three" in s:
        return "threes"
    if "reb" in s:
        return "rebounds"
    if "ast" in s or "assist" in s:
        return "assists"
    if "sog" in s or "shots_on_goal" in s or "shots on goal" in s:
        return "sog"
    if "save" in s:
        return "saves"
    if "reception" in s or "recept" in s:
        return "receptions"
    if "rush_yd" in s or "reception_yd" in s or "yard" in s or "yds" in s:
        return "yards"
    if "touchdown" in s or "_td" in s or " td" in s:
        return "td"
    if "goal" in s:
        return "goal"
    if "total" in s:
        return "total"
    if "spread" in s:
        return "spread"
    if "moneyline" in s or "game" in s or "ml" in s:
        return "moneyline"
    if "point" in s or "pts" in s:
        return "points"
    return "other"


def norm_sport(s):
    s = str(s or "").lower()
    if s in ("nba", "basketball_nba"):
        return "nba"
    if s in ("nfl", "americanfootball_nfl"):
        return "nfl"
    if s in ("nhl", "icehockey_nhl"):
        return "nhl"
    if s in ("cbb", "ncaab", "ncaamb", "basketball_ncaab"):
        return "cbb"
    if s in ("cfb", "ncaaf", "ncaafb", "americanfootball_ncaaf"):
        return "cfb"
    return s or "other"


def build_feature_frame(df, ask_col, prob_col, sport_col, mcols):
    out = pd.DataFrame(index=df.index)
    a = pd.to_numeric(df[ask_col], errors="coerce").to_numpy(float)
    mp = pd.to_numeric(df[prob_col], errors="coerce").to_numpy(float)
    ma = (pd.to_numeric(df["model_avail"], errors="coerce").fillna(0).to_numpy(float)
          if "model_avail" in df.columns else np.ones(len(df)))
    mp_f = np.where(np.isfinite(mp), mp, a)
    mp_f = np.clip(mp_f, 0.005, 0.995)
    out["logit_ask"] = logit(a)
    out["logit_model"] = logit(mp_f)
    out["gap_ask"] = out["logit_model"].to_numpy() - out["logit_ask"].to_numpy()
    out["fee"] = fee_exact(a)
    out["ask"] = a
    out["side_no"] = pd.to_numeric(df["side_no"], errors="coerce").fillna(0).to_numpy(float)
    out["model_avail"] = ma
    mk = pd.Series([norm_market_kind(*[row.get(c) for c in mcols]) for _, row in df.iterrows()],
                   index=df.index)
    for c in MARKET_KINDS:
        out["mc_" + c] = (mk == c).astype(float).to_numpy()
    sp = df[sport_col].map(norm_sport)
    for c in SPORTS:
        out["sp_" + c] = (sp == c).astype(float).to_numpy()
    return out


def std_fit(X):
    X = np.asarray(X, float)
    mu = np.nanmean(X, axis=0)
    sd = np.nanstd(X, axis=0)
    mu = np.where(np.isfinite(mu), mu, 0.0)
    sd = np.where(np.isfinite(sd) & (sd > 1e-8), sd, 1.0)
    return mu, sd


def std_transform(X, mu, sd):
    Z = (np.asarray(X, float) - mu) / sd
    Z = np.where(np.isfinite(Z), Z, 0.0)
    return np.clip(Z, -10.0, 10.0)


def fit_logistic(Z, y, l2=1.0, prior=None, prior_l2=0.0, max_iter=40):
    Z = np.asarray(Z, float)
    y = np.asarray(y, float)
    n, d = Z.shape
    X = np.column_stack([np.ones(n), Z])
    beta = np.zeros(d + 1) if prior is None else np.asarray(prior, float).copy()
    if len(beta) != d + 1:
        beta = np.zeros(d + 1)
    pen_diag = np.zeros(d + 1)
    pen_diag[1:] = l2
    for _ in range(max_iter):
        eta = np.clip(X @ beta, -30, 30)
        p = sigmoid(eta)
        w = np.clip(p * (1.0 - p), 1e-6, None)
        g = X.T @ (y - p) / n - pen_diag * beta
        H = (X.T * (w / n)) @ X + np.diag(pen_diag)
        if prior is not None and prior_l2 > 0:
            diff = beta - np.asarray(prior, float)
            g[1:] -= prior_l2 * diff[1:]
            H[1:, 1:] += prior_l2 * np.eye(d)
        try:
            step = np.linalg.solve(H, g)
        except Exception:
            step = np.linalg.lstsq(H, g, rcond=None)[0]
        beta = beta + step
        if np.max(np.abs(step)) < 1e-8:
            break
    eta = np.clip(X @ beta, -30, 30)
    p = sigmoid(eta)
    w = np.clip(p * (1.0 - p), 1e-6, None)
    H = (X.T * (w / n)) @ X + np.diag(pen_diag)
    if prior is not None and prior_l2 > 0:
        H[1:, 1:] += prior_l2 * np.eye(d)
    try:
        cov = np.linalg.inv(H) / n
    except Exception:
        cov = np.linalg.pinv(H) / n
    return beta, cov


def predict_logistic(Z, beta, cov=None):
    X = np.column_stack([np.ones(len(Z)), np.asarray(Z, float)])
    eta = X @ np.asarray(beta, float)
    p = sigmoid(eta)
    if cov is None:
        return p, None
    var = np.einsum("ij,jk,ik->i", X, cov, X)
    se = np.sqrt(np.clip(var, 1e-8, None))
    return p, se


def brier(p, y):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def safe_json(path, obj):
    Path(path).write_text(json.dumps(jclean(obj), indent=1))


def guard_no_overwrite(path):
    if Path(path).exists():
        raise RuntimeError(f"refusing to overwrite existing artifact: {path}")


# ---------------------------------------------------------------------------
# PREP (local)
# ---------------------------------------------------------------------------
def do_prep():
    INP.mkdir(parents=True, exist_ok=True)
    STAGE.mkdir(parents=True, exist_ok=True)
    AGENT_OUT.mkdir(parents=True, exist_ok=True)
    src = {
        "real_ticket_legs_export.csv": BASE / "research/claude_handoff/real_ticket_legs_export.csv",
        "real_kalshi_combos.jsonl": BASE / "data/real_kalshi_combos.jsonl",
        "real_panel.parquet": RUNS / "fbq984_work/inputs/real_panel.parquet",
        "f3_panel.parquet": RUNS / "fbq984_work/inputs/f3_panel.parquet",
        "hist_nba.parquet": RUNS / "fbq984_work/inputs/hist_nba.parquet",
        "ncaab_hist.parquet": RUNS / "fbq984_work/inputs/ncaab_hist.parquet",
        "nba_player_box.parquet": BASE / "research/feature_mart/pbp/nba_player_box.parquet",
    }
    for name, p in src.items():
        if not p.exists():
            raise FileNotFoundError(p)
        shutil.copy2(p, INP / name)
    import duckdb
    con = duckdb.connect()
    con.execute("SET threads=1")
    con.execute("SET memory_limit='300MB'")
    fs = str(BASE / "research/gb200_zero_miss/inputs/fs_parlay_legs.parquet")
    nfl_nhl = con.execute(f"""
        select sport, cast(season as varchar) season, cast(date as varchar) et_date,
               cast(gid as varchar) game_id, cast(player_key as varchar) player_key,
               market, side, line, ask, fair, hit, price_source
        from '{fs}'
        where sport in ('NFL','NHL') and price_source='book_contract'
          and ask is not null and fair is not null and hit in (0,1)
          and ask between 0.01 and 0.99 and fair between 0.01 and 0.99
    """).fetchdf()
    con.close()
    nfl_nhl["y"] = nfl_nhl["hit"].astype(int)
    nfl_nhl["ask"] = nfl_nhl["ask"].astype(float)
    nfl_nhl["fair"] = nfl_nhl["fair"].astype(float)
    nfl_nhl = nfl_nhl[(nfl_nhl["ask"] - nfl_nhl["fair"]).abs() <= 0.05 + 1e-9].copy()
    nfl_nhl["sport_l"] = nfl_nhl["sport"].map(norm_sport)
    nfl_nhl["market_cat"] = [norm_market_kind(m) for m in nfl_nhl["market"]]
    nfl_nhl["side_no"] = (nfl_nhl["side"].astype(str).str.upper() == "NO").astype(float)
    nfl_nhl["fee"] = fee_exact(nfl_nhl["ask"])
    nfl_nhl["model_p"] = nfl_nhl["fair"]
    nfl_nhl["model_prob"] = nfl_nhl["fair"]
    nfl_nhl["model_avail"] = False
    keep = ["sport_l", "season", "et_date", "game_id", "player_key", "market",
            "market_cat", "side", "line", "side_no", "ask", "fair", "fee",
            "y", "model_p", "model_prob", "model_avail"]
    nfl_nhl[keep].to_parquet(INP / "nfl_nhl_hist.parquet", index=False)
    meta = {
        "prepared_utc": datetime.now(timezone.utc).isoformat(),
        "cutoff": CUTOFF, "excluded_dates": sorted(EXCL_DATES),
        "files": {p.name: int(p.stat().st_size) for p in INP.iterdir()},
        "nfl_nhl_rows": int(len(nfl_nhl)),
        "nfl_nhl_sports": nfl_nhl["sport_l"].value_counts().to_dict(),
        "nfl_nhl_seasons": nfl_nhl["season"].value_counts().sort_index().to_dict(),
        "price_source_used": {
            "NBA": "consensus_main (hist_nba.parquet)",
            "NCAAB": "book_game_contract (ncaab_hist.parquet)",
            "NFL/NHL": "book_contract (nfl_nhl_hist.parquet)",
            "translated_main_fair": 0,
        },
    }
    safe_json(INP / "prep_meta.json", meta)
    total = 0
    for p in INP.iterdir():
        if p.is_file():
            shutil.copy2(p, STAGE / p.name)
            total += p.stat().st_size
    log(f"prep done: staged {total/1e6:.1f} MB into {STAGE}")
    log(json.dumps(meta, indent=1))


# ---------------------------------------------------------------------------
# FIT (Agent37)
# ---------------------------------------------------------------------------
def _find_input(name):
    for cand in (INPUT_DIR / name, INPUT_DIR / "inputs" / name,
                 INPUT_DIR / "agent37_input" / name, INP / name):
        if cand.exists():
            return cand
    for cand in sorted(INPUT_DIR.rglob(name)):
        if cand.exists():
            return cand
    raise FileNotFoundError(name)


def build_ticket_panel():
    legs = pd.read_csv(_find_input("real_ticket_legs_export.csv"))
    k = legs[legs["platform"] == "kalshi"].copy()
    k["ticker"] = k["market_or_ticker"].astype(str).str.strip()
    k["side_l"] = k["side"].astype(str).str.lower().str.strip()
    k["key"] = k["ticker"] + "|" + k["side_l"]
    k["ticker_date"] = k["market_or_ticker"].map(parse_ticker_date)
    k["ts"] = pd.to_datetime(k["time_placed_utc"], utc=True, errors="coerce")
    k["et_placed"] = k["ts"].dt.tz_convert("America/New_York").dt.date.astype(str)

    info = {}
    lines = 0
    with open(_find_input("real_kalshi_combos.jsonl")) as f:
        for line in f:
            lines += 1
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
            except Exception:
                continue
            tid = None
            for fld in ("ticker", "market_ticker"):
                v = d.get(fld)
                if isinstance(v, str) and v.startswith("KX"):
                    tid = v
                    break
            if tid is None:
                continue
            cur = info.setdefault(tid, {})
            for fld in ("stake", "max_payout", "contracts", "cost", "fees", "fee",
                        "posted_mult", "fill_multiple", "fill_multiple_gross",
                        "fill_multiple_net", "filled_allin_mult", "filled_mult",
                        "target_multiple", "stake_cap", "overlap_thresh",
                        "max_tickets_per_game", "pct_of_posted", "fill_pct_of_posted",
                        "fill_yes_price", "yes_price", "side_ask", "allin_mult",
                        "combined_allin_mult", "posted_mid_mult", "actual_allin_cost"):
                if fld in d and d[fld] is not None and fld not in cur:
                    cur[fld] = d[fld]

    rows = []
    for tid, sub in k.groupby("ticket_id"):
        res = sub["leg_result"].astype(str)
        complete = bool(res.isin(["hit", "miss"]).all() and len(sub) > 0)
        dates = sub["ticker_date"].dropna()
        if len(dates):
            night = str(dates.mode().iloc[0])
        elif sub["et_placed"].notna().any():
            night = str(sub["et_placed"].mode().iloc[0])
        else:
            night = None
        rows.append({
            "ticket_id": tid,
            "n_legs": int(len(sub)),
            "complete": complete,
            "won": bool(complete and (res == "miss").sum() == 0),
            "night": night,
            "sport": str(sub["sport"].mode().iloc[0]) if sub["sport"].notna().any() else "unknown",
            "legs": tuple(sorted(set(sub["key"].astype(str)))),
            "games": tuple(sorted(set(sub["game_or_event"].dropna().astype(str)))),
        })
    t = pd.DataFrame(rows)
    num_fields = ("stake", "max_payout", "contracts", "cost", "fees", "fee", "posted_mult",
                  "fill_multiple", "fill_multiple_gross", "fill_multiple_net",
                  "filled_allin_mult", "filled_mult", "target_multiple", "stake_cap",
                  "overlap_thresh", "max_tickets_per_game", "pct_of_posted",
                  "fill_pct_of_posted", "fill_yes_price", "yes_price", "side_ask",
                  "allin_mult", "combined_allin_mult", "posted_mid_mult", "actual_allin_cost")
    for fld in num_fields:
        t[fld] = pd.to_numeric([info.get(x, {}).get(fld) for x in t["ticket_id"]], errors="coerce")
    t["night"] = t["night"].astype(str)
    tf = t[(t["complete"]) & (t["night"] <= CUTOFF) &
           (~t["night"].isin(EXCL_DATES))].copy().reset_index(drop=True)
    tf["gross_over_stake"] = np.where(
        (tf["max_payout"] > 0) & (tf["stake"] > 0), tf["max_payout"] / tf["stake"], np.nan)
    direct = tf["fill_multiple"].where(tf["fill_multiple"] > 0)
    direct = direct.where(direct.notna(), tf["filled_allin_mult"].where(tf["filled_allin_mult"] > 0))
    direct = direct.where(direct.notna(), tf["gross_over_stake"])
    direct = direct.where(direct.notna(), tf["filled_mult"].where(tf["filled_mult"] > 0))
    direct = direct.where(direct.notna(), tf["fill_multiple_net"].where(tf["fill_multiple_net"] > 0))
    direct = direct.where(direct.notna(), tf["fill_multiple_gross"].where(tf["fill_multiple_gross"] > 0))
    tf["direct_mult"] = direct
    hair_rows = tf[(tf["posted_mult"] > 0) & tf["direct_mult"].notna()].copy()
    haircut = float((hair_rows["direct_mult"] / hair_rows["posted_mult"]).median()) if len(hair_rows) else 1.0
    haircut = float(np.clip(haircut, 0.01, 2.0))
    mult = tf["direct_mult"].copy()
    src_tag = pd.Series(["direct"] * len(tf), index=tf.index)
    use = mult.isna() & (tf["posted_mult"] > 0)
    mult = mult.where(~use, tf["posted_mult"] * haircut)
    src_tag = src_tag.where(~use, "posted_x_haircut")
    use = mult.isna() & (tf["target_multiple"] > 0)
    mult = mult.where(~use, tf["target_multiple"])
    src_tag = src_tag.where(~use, "target_multiple")
    med = float(mult.median()) if mult.notna().any() else 100.0
    use = mult.isna()
    mult = mult.where(~use, med)
    src_tag = src_tag.where(~use, "global_median")
    tf["fill_multiple_net_est"] = pd.to_numeric(mult, errors="coerce").clip(lower=1.0001)
    tf["multiple_source"] = src_tag
    return tf, {
        "combos_lines": int(lines),
        "kalshi_leg_rows": int(len(k)),
        "kalshi_tickets_total": int(k["ticket_id"].nunique()),
        "tickets_complete_in_window": int(len(tf)),
        "nights": int(tf["night"].nunique()),
        "winners": int(tf["won"].sum()),
        "date_min": str(tf["night"].min()),
        "date_max": str(tf["night"].max()),
        "posted_to_direct_median_haircut": haircut,
        "haircut_rows": int(len(hair_rows)),
        "multiple_source_counts": src_tag.value_counts().to_dict(),
        "fill_multiple_describe": {
            "median": float(tf["fill_multiple_net_est"].median()),
            "p90": float(tf["fill_multiple_net_est"].quantile(0.9)),
            "max": float(tf["fill_multiple_net_est"].max()),
            "frac_ge_100": float((tf["fill_multiple_net_est"] >= 100).mean()),
            "frac_ge_250": float((tf["fill_multiple_net_est"] >= 250).mean()),
        },
        "stake_cap_median": float(tf["stake_cap"].median()) if tf["stake_cap"].notna().any() else None,
        "max_tickets_per_game_median": float(tf["max_tickets_per_game"].median()) if tf["max_tickets_per_game"].notna().any() else None,
    }


def compute_night_structure(tf):
    nights = sorted(tf["night"].unique().tolist())
    night_info = {}
    for night in nights:
        sub = tf[tf["night"] == night].reset_index(drop=True)
        n = len(sub)
        leg_sets = [set(x) for x in sub["legs"]]
        uniq = sorted(set().union(*leg_sets)) if leg_sets else []
        idx = {l: j for j, l in enumerate(uniq)}
        M = np.zeros((n, len(uniq)))
        for i, s in enumerate(leg_sets):
            for l in s:
                M[i, idx[l]] = 1.0
        norms = np.sqrt(np.clip(M.sum(1), 1e-12, None))
        S = (M @ M.T) / norms[:, None] / norms[None, :]
        n_eff = float(n * n / max((S ** 2).sum(), 1e-12))
        psi = float(np.clip(n_eff / max(n, 1), 0.05, 1.0))
        night_info[night] = {
            "ticket_ids": sub["ticket_id"].tolist(),
            "legs": leg_sets,
            "games": [set(x) for x in sub["games"]],
            "n": n,
            "n_eff": n_eff,
            "psi": psi,
        }
    return nights, night_info


def attach_leg_predictions(tf, rp, oos_rp):
    rp = rp.copy()
    rp["key"] = rp["ticker"].astype(str).str.strip() + "|" + rp["side"].astype(str).str.lower().str.strip()
    rp = rp.drop_duplicates("key").set_index("key")
    fill_map = {}
    legs = pd.read_csv(_find_input("real_ticket_legs_export.csv"))
    k = legs[legs["platform"] == "kalshi"].copy()
    k["key"] = k["market_or_ticker"].astype(str).str.strip() + "|" + k["side"].astype(str).str.lower().str.strip()
    fill_map = k.groupby("key")["fill_price"].median().to_dict()
    exp_model = k.groupby("key")["model_prob"].median().to_dict()
    leg_map = {}
    for key in rp.index:
        r = rp.loc[key]
        oo = oos_rp.get(key, {})
        ask = float(r["side_ask"]) if pd.notna(r["side_ask"]) else np.nan
        fill = float(r["fill_price"]) if "fill_price" in r and pd.notna(r["fill_price"]) else np.nan
        leg_ask = ask if np.isfinite(ask) and 0.01 <= ask <= 0.99 else (fill if 0.01 <= fill <= 0.99 else np.nan)
        leg_map[key] = {"ask": leg_ask, "p_hat": oo.get("p_model", np.nan),
                        "p_lcb": oo.get("p_lcb", np.nan)}
    ticket_attrs = []
    for _, row in tf.iterrows():
        legs_k = list(row["legs"])
        asks = []
        for key in legs_k:
            lm = leg_map.get(key, {})
            a = lm.get("ask", np.nan)
            if not np.isfinite(a) or not (0.01 <= a <= 0.99):
                a = fill_map.get(key, np.nan)
            asks.append(a)
        impl = float(row["fill_multiple_net_est"]) ** (-1.0 / max(len(legs_k), 1))
        impl = float(np.clip(impl, 0.01, 0.99))
        asks = [a if (np.isfinite(a) and 0.01 <= a <= 0.99) else impl for a in asks]
        asks_arr = np.clip(np.asarray(asks, float), 0.01, 0.99)
        ph, pl, matched = [], [], 0
        for key, a in zip(legs_k, asks_arr):
            lm = leg_map.get(key, {})
            ph_ = lm.get("p_hat", np.nan)
            pl_ = lm.get("p_lcb", np.nan)
            if not np.isfinite(ph_):
                em = exp_model.get(key, np.nan)
                ph_ = float(np.clip(em, 0.01, 0.99)) if (np.isfinite(em) and 0.01 <= em <= 0.99) else a
            if not np.isfinite(pl_):
                pl_ = float(np.clip(ph_ * 0.95, 0.001, 0.999))
            if lm.get("ask") is not None and np.isfinite(lm.get("ask", np.nan)):
                matched += 1
            ph.append(float(np.clip(ph_, 0.001, 0.999)))
            pl.append(float(np.clip(pl_, 0.001, 0.999)))
        ticket_attrs.append({
            "ticket_id": row["ticket_id"],
            "n_legs": int(len(legs_k)),
            "asks": asks_arr,
            "p_hat": float(np.prod(ph)),
            "p_lcb": float(np.prod(pl)),
            "ask_prod": float(np.prod(asks_arr)),
            "won": int(row["won"]),
            "M": float(row["fill_multiple_net_est"]),
            "matched_legs": int(matched),
        })
    return pd.DataFrame(ticket_attrs)


def load_hist_pretrain():
    frames = []
    h = pd.read_parquet(_find_input("hist_nba.parquet"))
    h["sport_l"] = "nba"
    h["et_date"] = h["et_date"].astype(str)
    h["side_no"] = pd.to_numeric(h["side_no"], errors="coerce").fillna(
        (h["side"].astype(str).str.upper() == "NO").astype(float))
    h["market_cat"] = h["market_cat"].astype(str)
    h["y"] = pd.to_numeric(h["y"], errors="coerce")
    h["ask"] = pd.to_numeric(h["ask"], errors="coerce")
    h["model_prob"] = pd.to_numeric(h["model_prob"], errors="coerce")
    h["model_avail"] = h["model_prob"].notna().astype(float)
    h["fee"] = fee_exact(h["ask"])
    frames.append(h[["sport_l", "et_date", "game_id", "market", "market_cat", "line",
                     "side", "side_no", "ask", "fee", "y", "model_prob", "model_avail"]])
    n = pd.read_parquet(_find_input("ncaab_hist.parquet"))
    n["sport_l"] = "cbb"
    n["et_date"] = n["et_date"].astype(str)
    n["side_no"] = pd.to_numeric(n["side_no"], errors="coerce").fillna(
        (n["side"].astype(str).str.upper() == "NO").astype(float))
    n["market_cat"] = n["market_cat"].astype(str)
    n["y"] = pd.to_numeric(n["y"], errors="coerce")
    n["ask"] = pd.to_numeric(n["ask"], errors="coerce")
    n["model_prob"] = pd.to_numeric(n["model_prob"], errors="coerce")
    n["model_avail"] = n["model_prob"].notna().astype(float)
    n["fee"] = fee_exact(n["ask"])
    frames.append(n[["sport_l", "et_date", "game_id", "market", "market_cat", "line",
                     "side", "side_no", "ask", "fee", "y", "model_prob", "model_avail"]])
    o = pd.read_parquet(_find_input("nfl_nhl_hist.parquet"))
    o["sport_l"] = o["sport_l"].map(norm_sport)
    o["et_date"] = o["et_date"].astype(str)
    o["market_cat"] = o["market_cat"].astype(str)
    o["model_prob"] = pd.to_numeric(o["model_prob"], errors="coerce")
    o["model_avail"] = 0.0
    frames.append(o[["sport_l", "et_date", "game_id", "market", "market_cat", "line",
                     "side", "side_no", "ask", "fee", "y", "model_prob", "model_avail"]])
    d = pd.concat(frames, ignore_index=True)
    d = d[(d["ask"].between(0.01, 0.99)) & d["y"].isin([0, 1])].copy()
    d["y"] = d["y"].astype(int)
    d["fee"] = fee_exact(d["ask"])
    d["side_no"] = pd.to_numeric(d["side_no"], errors="coerce").fillna(0.0)
    d["model_prob"] = pd.to_numeric(d["model_prob"], errors="coerce")
    d["model_avail"] = pd.to_numeric(d["model_avail"], errors="coerce").fillna(0.0)
    return d


def prepare_panels():
    rp = pd.read_parquet(_find_input("real_panel.parquet"))
    rp["et_date"] = rp["et_date"].astype(str)
    rp = rp[(rp["et_date"] <= CUTOFF) & (~rp["et_date"].isin(EXCL_DATES))].copy()
    rp["side_no"] = pd.to_numeric(rp["side_no"], errors="coerce").fillna(
        (rp["side"].astype(str).str.lower() == "no").astype(float))
    rp["ask"] = pd.to_numeric(rp["side_ask"], errors="coerce")
    rp["fee"] = fee_exact(rp["ask"])
    rp["y"] = pd.to_numeric(rp["y"], errors="coerce")
    rp["model_prob"] = pd.to_numeric(rp["model_prob"], errors="coerce")
    rp["model_avail"] = rp["model_avail"].fillna(False).astype(float)
    rp["sport_l"] = rp["sport"].map(norm_sport)
    rp["market_cat"] = [norm_market_kind(s, m, sp) for s, m, sp in
                        zip(rp.get("series", ""), rp["market_cat"], rp["sport"])]
    rp = rp[rp["ask"].between(0.01, 0.99) & rp["y"].isin([0, 1])].copy().reset_index(drop=True)
    rp["y"] = rp["y"].astype(int)
    rp["fee"] = fee_exact(rp["ask"])
    rp["side_l"] = rp["side"].astype(str).str.lower().str.strip()
    rp["ticker"] = rp["ticker"].astype(str).str.strip()

    f3 = pd.read_parquet(_find_input("f3_panel.parquet"))
    f3["et_date"] = f3["et_date"].astype(str)
    f3 = f3[(f3["et_date"] <= CUTOFF) & (~f3["et_date"].isin(EXCL_DATES))].copy()
    f3["side_no"] = pd.to_numeric(f3["side_no"], errors="coerce").fillna(
        (f3["side"].astype(str).str.lower() == "no").astype(float))
    f3["ask"] = pd.to_numeric(f3["ask"], errors="coerce")
    f3["y"] = pd.to_numeric(f3["y"], errors="coerce")
    f3["mid"] = pd.to_numeric(f3["mid"], errors="coerce")
    f3["model_p"] = pd.to_numeric(f3["model_p"], errors="coerce")
    f3["model_prob"] = f3["model_p"]
    f3["model_avail"] = f3["model_p"].notna().astype(float)
    f3["sport_l"] = f3["sport_u"].map(norm_sport)
    f3["market_cat"] = [norm_market_kind(s, m, sp) for s, m, sp in
                        zip(f3.get("series", ""), f3.get("market_type", ""), f3["sport_u"])]
    f3 = f3[f3["ask"].between(0.01, 0.99) & f3["y"].isin([0, 1])].copy().reset_index(drop=True)
    f3["y"] = f3["y"].astype(int)
    f3["fee"] = fee_exact(f3["ask"])
    return rp, f3


def make_design(df):
    return build_feature_frame(df, "ask", "model_prob", "sport_l",
                               ["series", "market", "market_cat", "market_type"])


def cluster_boot_p(x, clusters, B=B_BOOT, seed=SEED):
    x = np.asarray(x, float)
    if len(x) == 0:
        return None
    codes, _ = pd.factorize(pd.Series(list(clusters)).astype(str))
    C = int(codes.max()) + 1
    if C < 2:
        return None
    s = np.bincount(codes, weights=x, minlength=C)
    n = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    means = s[idx].sum(axis=1) / np.maximum(n[idx].sum(axis=1), 1)
    obs = float(x.mean())
    return float((1 + np.sum(np.abs(means) >= abs(obs))) / (B + 1))


def boot_ratio_p_ci(profit, capital, clusters, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, float)
    capital = np.asarray(capital, float)
    if len(profit) == 0:
        return {"p_le0": None, "ci": [None, None], "roi": None}
    codes, _ = pd.factorize(pd.Series(list(clusters)).astype(str))
    C = int(codes.max()) + 1
    if C < 2:
        return {"p_le0": None, "ci": [None, None],
                "roi": float(profit.sum() / max(capital.sum(), 1e-12))}
    num = np.bincount(codes, weights=profit, minlength=C)
    den = np.bincount(codes, weights=capital, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    ns = num[idx].sum(axis=1)
    ds = den[idx].sum(axis=1)
    st = np.where(ds > 0, ns / ds, np.nan)
    st = st[np.isfinite(st)]
    if len(st) == 0:
        return {"p_le0": None, "ci": [None, None],
                "roi": float(profit.sum() / max(capital.sum(), 1e-12))}
    return {"p_le0": float((1 + np.sum(st <= 0)) / (len(st) + 1)),
            "ci": [float(np.percentile(st, 2.5)), float(np.percentile(st, 97.5))],
            "roi": float(profit.sum() / max(capital.sum(), 1e-12))}


def bh_holm(pvals):
    p = np.asarray([np.nan if v is None else v for v in pvals], float)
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
    hh = np.empty(m)
    hh[order] = h
    out_bh[ok] = b
    out_holm[ok] = hh
    return out_bh, out_holm


def eval_candidate_add(df, cand, folds):
    out = []
    for fold_name, train_mask, test_mask in folds:
        tr = df[train_mask & df[cand].notna()].copy()
        te = df[test_mask & df[cand].notna()].copy()
        if len(tr) < 80 or len(te) < 30:
            out.append({"fold": fold_name, "n_train": int(len(tr)), "n_test": int(len(te)),
                        "skipped": True})
            continue
        med = float(pd.to_numeric(tr[cand], errors="coerce").median())
        mu = float(pd.to_numeric(tr[cand], errors="coerce").mean())
        sd = float(pd.to_numeric(tr[cand], errors="coerce").std())
        if not np.isfinite(sd) or sd < 1e-9:
            sd = 1.0
        Xtr_raw = make_design(tr).to_numpy(float)
        Xte_raw = make_design(te).to_numpy(float)
        mu_b, sd_b = std_fit(Xtr_raw)
        Xtr_b = std_transform(Xtr_raw, mu_b, sd_b)
        Xte_b = std_transform(Xte_raw, mu_b, sd_b)
        b0, _ = fit_logistic(Xtr_b, tr["y"].to_numpy(float), l2=1.0)
        p0 = predict_logistic(Xte_b, b0)[0]
        c_tr = (pd.to_numeric(tr[cand], errors="coerce").fillna(med).to_numpy(float) - mu) / sd
        c_te = (pd.to_numeric(te[cand], errors="coerce").fillna(med).to_numpy(float) - mu) / sd
        b1, _ = fit_logistic(np.column_stack([Xtr_b, c_tr]), tr["y"].to_numpy(float), l2=1.0)
        p1 = predict_logistic(np.column_stack([Xte_b, c_te]), b1)[0]
        y = te["y"].to_numpy(float)
        db = brier(p1, y) - brier(p0, y)
        dl = logloss(p1, y) - logloss(p0, y)
        pval_b = cluster_boot_p((p1 - y) ** 2 - (p0 - y) ** 2, te["et_date"].to_numpy(), seed=SEED + 101)
        pval_l = cluster_boot_p(
            -(y * np.log(np.clip(p1, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - p1, 1e-6, 1))) +
            (y * np.log(np.clip(p0, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - p0, 1e-6, 1))),
            te["et_date"].to_numpy(), seed=SEED + 102)
        out.append({"fold": fold_name, "n_train": int(len(tr)), "n_test": int(len(te)),
                    "base_brier": brier(p0, y), "cand_brier": brier(p1, y),
                    "brier_delta": db, "brier_p": pval_b,
                    "base_logloss": logloss(p0, y), "cand_logloss": logloss(p1, y),
                    "logloss_delta": dl, "logloss_p": pval_l,
                    "n_test_dates": int(te["et_date"].nunique())})
    return out


def build_pbp_f3_features(f3):
    box = pd.read_parquet(_find_input("nba_player_box.parquet"))
    box["pn"] = box["player_name"].astype(str).str.lower().str.strip()
    box["team_min"] = box.groupby(["game_id", "team_abbrev"])["minutes_box"].transform("sum")
    box["q4_share"] = np.where(box["minutes_box"] > 0, box["q4_minutes"] / box["minutes_box"], np.nan)
    box["min_share"] = np.where(box["team_min"] > 0, box["minutes_box"] / box["team_min"], np.nan)
    feats = {}
    for pn, sub in box.groupby("pn"):
        g = sub.groupby("slate_date_et").agg(
            minutes=("minutes_box", "mean"), q4=("q4_share", "mean"),
            starter=("starter", "mean"), mshare=("min_share", "mean")).reset_index()
        g = g.sort_values("slate_date_et").reset_index(drop=True)
        for i in range(len(g)):
            prev = g.iloc[max(0, i - 5):i]
            d = str(g.at[i, "slate_date_et"])
            feats[(pn, d)] = {
                "pbp_minutes_cv_prior5": float(prev["minutes"].std(ddof=0) / max(prev["minutes"].mean(), 1e-6)) if len(prev) >= 2 else np.nan,
                "pbp_q4_share_prior5": float(prev["q4"].mean()) if len(prev) else np.nan,
                "pbp_starter_rate_prior5": float(prev["starter"].mean()) if len(prev) else np.nan,
                "pbp_team_minute_share_prior5": float(prev["mshare"].mean()) if len(prev) else np.nan,
            }
    f = f3.copy()
    f["pn"] = f["player"].astype(str).str.lower().str.strip()
    for c in ["pbp_minutes_cv_prior5", "pbp_q4_share_prior5", "pbp_starter_rate_prior5",
              "pbp_team_minute_share_prior5"]:
        f[c] = np.nan
    for idx, r in f[f["sport_l"] == "nba"].iterrows():
        rec = feats.get((r["pn"], str(r["et_date"])))
        if rec:
            for c, v in rec.items():
                f.at[idx, c] = v
    return f


# ---------------------------------------------------------------------------
# simulation
# ---------------------------------------------------------------------------
def build_sim_tensors(tf, nights, night_info, ticket_attr, regimes, rng_seed=SEED):
    D = len(nights)
    Tmax = max(int(night_info[n]["n"]) for n in nights)
    nidx = {n: i for i, n in enumerate(nights)}
    attr = ticket_attr.set_index("ticket_id")
    M_pad = np.ones((D, Tmax), float)
    phat_pad = np.full((D, Tmax), 0.5)
    plcb_pad = np.full((D, Tmax), 0.5)
    ask_pad = np.full((D, Tmax), 0.5)
    psi_pad = np.ones((D, Tmax), float)
    valid_pad = np.zeros((D, Tmax), bool)
    night_games = []
    night_neff = []
    night_leg_asks = {}
    for n in nights:
        d = nidx[n]
        sub = tf[tf["night"] == n].reset_index(drop=True)
        info = night_info[n]
        r_attr = [attr.loc[t] for t in sub["ticket_id"]]
        for r, rec in enumerate(r_attr):
            M_pad[d, r] = rec["M"]
            phat_pad[d, r] = rec["p_hat"]
            plcb_pad[d, r] = rec["p_lcb"]
            ask_pad[d, r] = rec["ask_prod"]
            psi_pad[d, r] = info["psi"]
            valid_pad[d, r] = True
        night_games.append([set(g) for g in info["games"]])
        night_neff.append(info["n_eff"])
        leg_sets = info["legs"]
        uniq = sorted(set().union(*leg_sets)) if leg_sets else []
        lidx = {l: j for j, l in enumerate(uniq)}
        leg_ask = np.full(len(uniq), 0.95)
        sub_attr = ticket_attr[ticket_attr["ticket_id"].isin(sub["ticket_id"])].set_index("ticket_id")
        for i, tid in enumerate(sub["ticket_id"]):
            rec = sub_attr.loc[tid]
            legs_sorted = list(sub.iloc[i]["legs"])
            arr = np.asarray(rec["asks"], float)
            for j, key in enumerate(legs_sorted):
                if j < len(arr):
                    leg_ask[lidx[key]] = float(arr[j])
        night_leg_asks[n] = (uniq, lidx, leg_ask, sub["ticket_id"].tolist())
    out_tensors = {}
    oracle_pad = {}
    scene_rng = np.random.default_rng(rng_seed + 7)
    for reg_name, edge in regimes.items():
        O_pad = np.zeros((D, K_SCEN, Tmax), float)
        for n in nights:
            d = nidx[n]
            sub = tf[tf["night"] == n].reset_index(drop=True)
            n_r = len(sub)
            if reg_name == "measured":
                O_pad[d, :, :n_r] = sub["won"].to_numpy(float)[None, :]
            else:
                uniq, lidx, leg_ask, tids = night_leg_asks[n]
                L = len(uniq)
                if L == 0:
                    continue
                p_leg = np.clip(leg_ask + edge, 0.001, 0.999)
                draws = scene_rng.random((K_SCEN, L)) < p_leg[None, :]
                for i, tid in enumerate(tids):
                    legs_sorted = list(sub.iloc[i]["legs"])
                    if len(legs_sorted) == 0:
                        continue
                    ix = [lidx[k] for k in legs_sorted]
                    O_pad[d, :, i] = draws[:, ix].all(axis=1).astype(float)
        out_tensors[reg_name] = O_pad
    for reg_name, edge in regimes.items():
        sig = np.ones((D, Tmax), float)
        for n in nights:
            d = nidx[n]
            sub = tf[tf["night"] == n].reset_index(drop=True)
            uniq, lidx, leg_ask, tids = night_leg_asks[n]
            for i, tid in enumerate(tids):
                legs_sorted = list(sub.iloc[i]["legs"])
                ix = [lidx[k] for k in legs_sorted]
                if ix:
                    ps = np.clip(leg_ask[ix] + 0.5 * edge, 0.001, 0.999)
                    sig[d, i] = float(np.prod(ps))
        oracle_pad[reg_name] = sig
    return {
        "D": D, "Tmax": Tmax, "nights": nights, "M": M_pad,
        "p_hat": phat_pad, "p_lcb": plcb_pad, "ask_prod": ask_pad,
        "psi": psi_pad, "valid": valid_pad, "outcomes": out_tensors,
        "oracle": oracle_pad, "night_info": night_info,
        "night_games": night_games, "night_neff": night_neff,
    }


def _game_cap_scale(games, base, n_eff):
    n = len(games)
    if n == 0:
        return np.ones(0)
    base = np.asarray(base, float).copy()
    all_g = sorted(set().union(*games)) if games else []
    if not all_g:
        return np.ones(n)
    gidx = {g: i for i, g in enumerate(all_g)}
    G = np.zeros((n, len(all_g)), float)
    for i, gs in enumerate(games):
        for g in gs:
            G[i, gidx[g]] = 1.0
    c = np.ones(n)
    for _ in range(15):
        s = base * c
        total = float(s.sum())
        if total <= 0:
            break
        cap = total / max(n_eff, 1e-6)
        E = G.T @ s
        over = E > cap * (1 + 1e-9)
        if not over.any():
            break
        mult_g = np.where(over, cap / np.maximum(E, 1e-12), 1.0)
        for i, gs in enumerate(games):
            mg = 1.0
            for g in gs:
                mg = min(mg, mult_g[gidx[g]])
            c[i] *= mg
    return c


def _policy_base(policy, M, p_lcb, p_hat, ask_prod, oracle, psi, tier_base):
    eps = 1e-9
    if policy == "flat_1":
        return np.where(M > 1.0, 1.0, 0.0), False, False
    if policy == "tiered_dollar":
        return tier_base * psi, False, False
    if policy == "kelly_1_16_lcb_overlap":
        f = np.where(M > 1.0, np.maximum(0.0, (p_lcb * M - 1.0) / np.maximum(M - 1.0, eps)), 0.0)
        return (1.0 / 16.0) * f * psi, True, False
    if policy == "kelly_1_8_lcb_overlap":
        f = np.where(M > 1.0, np.maximum(0.0, (p_lcb * M - 1.0) / np.maximum(M - 1.0, eps)), 0.0)
        return (1.0 / 8.0) * f * psi, True, False
    if policy == "kelly_1_4_lcb_overlap":
        f = np.where(M > 1.0, np.maximum(0.0, (p_lcb * M - 1.0) / np.maximum(M - 1.0, eps)), 0.0)
        return (1.0 / 4.0) * f * psi, True, False
    if policy == "kelly_1_8_lcb_no_overlap":
        f = np.where(M > 1.0, np.maximum(0.0, (p_lcb * M - 1.0) / np.maximum(M - 1.0, eps)), 0.0)
        return (1.0 / 8.0) * f, True, False
    if policy in ("kelly_1_16_oracle_lcb_overlap", "kelly_1_8_oracle_lcb_overlap",
                  "kelly_1_4_oracle_lcb_overlap"):
        alpha = {"kelly_1_16_oracle_lcb_overlap": 1.0 / 16.0,
                 "kelly_1_8_oracle_lcb_overlap": 1.0 / 8.0,
                 "kelly_1_4_oracle_lcb_overlap": 1.0 / 4.0}[policy]
        f = np.where(M > 1.0, np.maximum(0.0, (oracle * M - 1.0) / np.maximum(M - 1.0, eps)), 0.0)
        return alpha * f * psi, True, False
    if policy == "reserve_core_5_kelly_1_8":
        elig = ((M >= 100.0) & (M <= 1000.0)).astype(float)
        f = np.where(M > 1.0, np.maximum(0.0, (p_lcb * M - 1.0) / np.maximum(M - 1.0, eps)), 0.0)
        return (1.0 / 8.0) * f * psi * elig, True, True
    if policy == "reserve_core_5_rollover":
        elig = (M >= 250.0).astype(float)
        n_el = elig.sum(axis=1, keepdims=True)
        w = np.where((n_el > 0) & (elig > 0), 1.0 / np.maximum(n_el, 1.0), 0.0)
        return w, True, True
    raise KeyError(policy)


def simulate(tensor, policy, regime, B=B_SIM, T=T_SIM, seed=SEED, nights_subset=None):
    M = tensor["M"]
    p_lcb = tensor["p_lcb"]
    p_hat = tensor["p_hat"]
    ask_prod = tensor["ask_prod"]
    psi = tensor["psi"]
    valid = tensor["valid"]
    tier_base = tensor["tier_base"]
    oracle = tensor["oracle"][regime]
    O_all = tensor["outcomes"][regime]
    night_games = tensor["night_games"]
    night_neff = tensor["night_neff"]
    if nights_subset is not None:
        idxs = np.array([i for i, n in enumerate(tensor["nights"]) if n in set(nights_subset)])
        M = M[idxs]; p_lcb = p_lcb[idxs]; p_hat = p_hat[idxs]
        ask_prod = ask_prod[idxs]; psi = psi[idxs]; valid = valid[idxs]
        tier_base = tier_base[idxs]; oracle = oracle[idxs]; O_all = O_all[idxs]
        night_games = [night_games[i] for i in idxs]
        night_neff = [night_neff[i] for i in idxs]
    D, Tmax = M.shape
    K = 1 if regime == "measured" else K_SCEN
    O_pad = O_all[:, :K, :]
    base, scales_w, reserve_core = _policy_base(
        policy, M, p_lcb, p_hat, ask_prod, oracle, psi, tier_base)
    cscale = np.ones_like(base)
    for d in range(D):
        n = int(valid[d].sum())
        if n == 0:
            continue
        if policy == "tiered_dollar":
            b = base[d, :n]
        else:
            b = base[d, :n]
        cscale[d, :n] = _game_cap_scale(night_games[d][:n], b, night_neff[d])
    base = base * cscale
    rng = np.random.default_rng(seed + zlib.crc32(regime.encode()) % 10000)
    night_idx = rng.integers(0, D, size=(B, T), dtype=np.int32)
    scen_idx = (rng.integers(0, K, size=(B, T), dtype=np.int32) if K > 1
                else np.zeros((B, T), dtype=np.int32))
    W = np.full(B, 10.0)
    peak = W.copy()
    maxdd = np.zeros(B)
    ruined = np.zeros(B, bool)
    attempts = np.zeros(B)
    core = 5.0 if reserve_core else 0.0
    for t in range(T):
        if not np.any(~ruined):
            break
        d = night_idx[:, t]
        sc = scen_idx[:, t]
        base_step = np.where(valid[d], base[d], 0.0)
        M_step = M[d]
        won = O_pad[d, sc] if K > 1 else O_pad[d, 0]
        avail = np.where(reserve_core, np.maximum(W - core, 0.0), W)
        if scales_w:
            stake = base_step * avail[:, None]
        else:
            stake = np.where(reserve_core, np.minimum(base_step, avail[:, None]), base_step)
        stake = np.minimum(stake, 10000.0)
        stake = np.minimum(stake, 100000.0 / np.maximum(M_step, 1e-9))
        stake = np.where((stake > 1e-12) & (stake < 1.0), 1.0, stake)
        tot = stake.sum(axis=1)
        scale = np.where(tot > avail, avail / np.maximum(tot, 1e-12), 1.0)
        stake = stake * scale[:, None]
        stake = np.where((stake > 0) & (stake < 1.0), 0.0, stake)
        S = stake.sum(axis=1)
        pay = (stake * M_step * won).sum(axis=1)
        W_new = W - S + pay
        if reserve_core:
            W_new = np.maximum(W_new, core)
        active = ~ruined
        attempts += active * (stake > 0).sum(axis=1)
        new_ruin = active & (W_new < 1.0)
        if reserve_core:
            new_ruin = np.zeros(B, bool)
        ruined |= new_ruin
        W = np.where(new_ruin, 0.0, W_new)
        peak = np.maximum(peak, W)
        dd = np.where(peak > 0, 1.0 - W / np.maximum(peak, 1e-12), 0.0)
        maxdd = np.maximum(maxdd, dd)
    return {
        "policy": policy, "regime": regime, "B": int(B), "T": int(T),
        "p_ge_100": float((W >= 100).mean()),
        "p_ge_1000": float((W >= 1000).mean()),
        "p_ge_2500": float((W >= 2500).mean()),
        "p_ge_1m": float((W >= 1_000_000).mean()),
        "p_ruin": float(ruined.mean()),
        "p95_maxdd": float(np.percentile(maxdd, 95)),
        "median_final": float(np.median(W)),
        "mean_final": float(np.mean(W)),
        "mean_attempts": float(attempts.mean()),
        "p_any_bet": float((attempts > 0).mean()),
    }


def deterministic_replay(tensor, policy, regime):
    M = tensor["M"]; D = tensor["D"]
    base, scales_w, reserve_core = _policy_base(
        policy, M, tensor["p_lcb"], tensor["p_hat"], tensor["ask_prod"],
        tensor["oracle"][regime], tensor["psi"], tensor["tier_base"])
    O = tensor["outcomes"][regime][:, 0, :]
    W = 10.0; peak = W; maxdd = 0.0; attempts = 0; ruined = False
    core = 5.0 if reserve_core else 0.0
    for t in range(D):
        if ruined:
            break
        base_step = np.where(tensor["valid"][t], base[t], 0.0)
        M_step = M[t]
        won = O[t]
        avail = max(W - core, 0.0) if reserve_core else W
        if scales_w:
            stake = base_step * avail
        else:
            stake = np.minimum(base_step, avail) if reserve_core else base_step
        stake = np.minimum(stake, 10000.0)
        stake = np.minimum(stake, 100000.0 / np.maximum(M_step, 1e-9))
        stake = np.where((stake > 1e-12) & (stake < 1.0), 1.0, stake)
        tot = stake.sum()
        if tot > avail:
            stake = stake * (avail / max(tot, 1e-12))
        stake = np.where((stake > 0) & (stake < 1.0), 0.0, stake)
        S = stake.sum()
        pay = (stake * M_step * won).sum()
        attempts += int((stake > 0).sum())
        W_new = W - S + pay
        if reserve_core:
            W_new = max(W_new, core)
        if (not reserve_core) and W_new < 1.0:
            ruined = True
            W = 0.0
        else:
            W = W_new
        peak = max(peak, W)
        maxdd = max(maxdd, 1.0 - W / max(peak, 1e-12))
    return {"final": float(W), "maxdd": float(maxdd), "attempts": int(attempts),
            "ruined": bool(ruined)}


def do_fit():
    log("fit stage starting ...")
    prep_meta = json.load(open(_find_input("prep_meta.json")))
    rp, f3 = prepare_panels()
    ticket_panel, ticket_audit = build_ticket_panel()
    nights, night_info = compute_night_structure(ticket_panel)

    hist = load_hist_pretrain()
    Xh = make_design(hist)
    yh = hist["y"].to_numpy(float)
    mu_h, sd_h = std_fit(Xh.to_numpy(float))
    Zh = std_transform(Xh.to_numpy(float), mu_h, sd_h)
    log(f"pretrain hist rows={len(hist)} features={Xh.shape[1]}")
    beta_h, cov_h = fit_logistic(Zh, yh, l2=1.0)

    hist_nba = pd.read_parquet(_find_input("hist_nba.parquet"))
    hist_nba["et_date"] = hist_nba["et_date"].astype(str)
    hist_nba["side_no"] = pd.to_numeric(hist_nba["side_no"], errors="coerce").fillna(0)
    hist_nba["y"] = pd.to_numeric(hist_nba["y"], errors="coerce")
    hist_nba["ask"] = pd.to_numeric(hist_nba["ask"], errors="coerce")
    hist_nba["model_prob"] = pd.to_numeric(hist_nba["model_prob"], errors="coerce")
    hist_nba["model_avail"] = hist_nba["model_prob"].notna().astype(float)
    hist_nba["fee"] = fee_exact(hist_nba["ask"])
    hist_nba["sport_l"] = "nba"
    hist_nba["market_cat"] = hist_nba["market_cat"].astype(str)
    hist_nba = hist_nba[hist_nba["ask"].between(0.01, 0.99) & hist_nba["y"].isin([0, 1])].copy()
    hist_nba["y"] = hist_nba["y"].astype(int)
    hist_nba["season"] = hist_nba["season"].astype(str)

    f3p = build_pbp_f3_features(f3)
    log("walk-forward OOS leg model ...")
    rp["key"] = rp["ticker"] + "|" + rp["side_l"]
    f3p["key"] = f3p["ticker"].astype(str) + "|" + f3p["side"].astype(str).str.lower().str.strip()
    rp_feat = pd.DataFrame(std_transform(make_design(rp).to_numpy(float), mu_h, sd_h),
                           index=rp.index, columns=make_design(rp).columns)
    f3_feat = pd.DataFrame(std_transform(make_design(f3p).to_numpy(float), mu_h, sd_h),
                           index=f3p.index, columns=make_design(f3p).columns)
    all_dates = sorted(set(rp["et_date"].unique()) | set(f3p["et_date"].unique()))
    all_dates = [d for d in all_dates if d <= CUTOFF]
    oos_preds = []
    for d in all_dates:
        tr_rp = rp[rp["et_date"] < d]
        tr_f3 = f3p[f3p["et_date"] < d]
        if len(tr_rp) + len(tr_f3) >= MIN_FT:
            Xtr = np.vstack([rp_feat.loc[tr_rp.index].to_numpy(float),
                             f3_feat.loc[tr_f3.index].to_numpy(float)])
            ytr = np.concatenate([tr_rp["y"].to_numpy(float), tr_f3["y"].to_numpy(float)])
            beta, cov = fit_logistic(Xtr, ytr, l2=0.1, prior=beta_h, prior_l2=1.0)
        else:
            beta, cov = beta_h, cov_h
        for src_name, panel, feat, mask in [
            ("real", rp, rp_feat, rp["et_date"] == d),
            ("f3", f3p, f3_feat, f3p["et_date"] == d),
        ]:
            idx = panel.index[mask]
            if len(idx) == 0:
                continue
            X = feat.loc[idx].to_numpy(float)
            p, se = predict_logistic(X, beta, cov)
            se = np.clip(se, 0.005, 2.0)
            p_lcb = sigmoid(logit(p) - Z_LCB * se)
            tmp = panel.loc[idx, ["ticker", "side", "et_date", "sport_l", "market_cat",
                                  "ask", "y", "key"]].copy()
            if src_name == "real":
                tmp["mid"] = panel.loc[idx, "side_ask"].to_numpy(float)
            else:
                tmp["mid"] = panel.loc[idx, "mid"].to_numpy(float)
            tmp["source"] = src_name
            tmp["p_model"] = p
            tmp["p_lcb"] = p_lcb
            tmp["se_logit"] = se
            tmp["fold"] = "transfer_2026_27"
            oos_preds.append(tmp)
    oos = pd.concat(oos_preds, ignore_index=True)
    oos_rp = oos[oos["source"] == "real"].drop_duplicates("key").set_index("key")
    oos_rp_dict = {k: {"p_model": float(r["p_model"]), "p_lcb": float(r["p_lcb"])}
                   for k, r in oos_rp.iterrows()}

    ticket_attr = attach_leg_predictions(ticket_panel, rp, oos_rp_dict)
    ticket_audit["leg_model_match_coverage"] = {
        "tickets_matched_frac": float((ticket_attr["matched_legs"] >= ticket_attr["n_legs"]).mean()),
        "legs_matched_total": int(ticket_attr["matched_legs"].sum()),
        "legs_total": int(ticket_attr["n_legs"].sum()),
    }
    edge_all = (ticket_attr["p_lcb"] * ticket_attr["M"] - 1.0).to_numpy(float)
    tier_vals = np.quantile(edge_all, [1 / 3, 2 / 3])
    tier_base_ticket = np.where(edge_all <= tier_vals[0], 0.5,
                                np.where(edge_all <= tier_vals[1], 1.0, 2.0))
    tmap = dict(zip(ticket_attr["ticket_id"], tier_base_ticket))

    ledger = []
    def add_test(tid, family, desc, n, p, extra=None):
        row = {"test_id": tid, "family": family, "description": desc,
               "n": int(n) if n is not None else None, "p_raw": p}
        if extra:
            row.update(extra)
        ledger.append(row)
        return row

    roi_cells = {}
    for src_name, src_df, market_col in [
        ("real_2026_27", oos[oos["source"] == "real"].copy(), "ask"),
        ("f3_2026_27", oos[oos["source"] == "f3"].copy(), "mid"),
    ]:
        df = src_df.copy()
        df["fee"] = fee_exact(df["ask"])
        df["cost"] = df["ask"] + df["fee"]
        df["profit"] = df["y"] - df["cost"]
        df["roi"] = df["profit"] / df["cost"]
        df["edge"] = df["p_model"] - df["cost"]
        df["edge_lcb"] = df["p_lcb"] - df["cost"]
        df["mid"] = pd.to_numeric(df["mid"], errors="coerce").fillna(df["ask"])
        cl = df["et_date"].astype(str).to_numpy()
        cells = {"all": np.ones(len(df), bool)}
        cells["model_ev_pos"] = (df["edge"] > 0).to_numpy()
        cells["lcb_ev_pos"] = (df["edge_lcb"] > 0).to_numpy()
        thr = df["edge"].quantile(0.9)
        cells["top_decile_edge"] = (df["edge"] >= thr).to_numpy()
        cells["ask_ge_085"] = (df["ask"] >= 0.85).to_numpy()
        out = {}
        for cname, m in cells.items():
            sub = df[m]
            if len(sub) == 0:
                out[cname] = {"n": 0}
                continue
            br = boot_ratio_p_ci(sub["profit"], sub["cost"],
                                 sub["et_date"].astype(str).to_numpy(), B=B_BOOT, seed=SEED + 31)
            out[cname] = {
                "n": int(len(sub)), "ask_mean": float(sub["ask"].mean()),
                "hit_rate": float(sub["y"].mean()),
                "p_model_mean": float(sub["p_model"].mean()),
                "p_lcb_mean": float(sub["p_lcb"].mean()),
                "edge_mean": float(sub["edge"].mean()),
                "roi": br["roi"], "roi_ci95": br["ci"], "p_roi_le0": br["p_le0"],
            }
            add_test(f"ROI_{src_name}_{cname}", "roi", f"{src_name} ROI cell {cname}",
                     len(sub), br["p_le0"], {"roi": br["roi"], "cell": cname, "panel": src_name})
        y = df["y"].to_numpy(float)
        p = df["p_model"].to_numpy(float)
        mid = np.clip(df["mid"].to_numpy(float), 0.005, 0.995)
        b_model = brier(p, y); b_mid = brier(mid, y)
        l_model = logloss(p, y); l_mid = logloss(mid, y)
        p_b = cluster_boot_p((p - y) ** 2 - (mid - y) ** 2, cl, seed=SEED + 41)
        p_l = cluster_boot_p(
            -(y * np.log(np.clip(p, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-6, 1))) +
            (y * np.log(np.clip(mid, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - mid, 1e-6, 1))),
            cl, seed=SEED + 42)
        out["calibration"] = {
            "n": int(len(df)), "brier_model": b_model, "brier_market": b_mid,
            "brier_delta_model_minus_market": b_model - b_mid, "brier_p": p_b,
            "logloss_model": l_model, "logloss_market": l_mid,
            "logloss_delta": l_model - l_mid, "logloss_p": p_l,
            "market_col": market_col,
        }
        add_test(f"CAL_BRIER_{src_name}", "calibration",
                 f"{src_name} Brier model - market ({market_col})", len(df), p_b,
                 {"delta": b_model - b_mid, "panel": src_name})
        add_test(f"CAL_LOGLOSS_{src_name}", "calibration",
                 f"{src_name} logloss model - market ({market_col})", len(df), p_l,
                 {"delta": l_model - l_mid, "panel": src_name})
        roi_cells[src_name] = out

    def price_matched_placebo(df, sel_mask, label, seed):
        sel = df[sel_mask].copy()
        pool = df[~sel_mask].copy()
        if len(sel) == 0 or len(pool) == 0:
            return {"n": 0}
        prof, cap, cl = [], [], []
        rngp = np.random.default_rng(seed)
        for _, r in sel.iterrows():
            cand = pool[(pool["et_date"] == r["et_date"]) & (pool["sport_l"] == r["sport_l"]) &
                        ((pool["ask"] - r["ask"]).abs() <= 0.02)]
            if len(cand) == 0:
                continue
            q = cand.iloc[int(rngp.integers(0, len(cand)))]
            prof.append(float(q["y"] - (q["ask"] + fee_exact(q["ask"]))))
            cap.append(float(q["ask"] + fee_exact(q["ask"])))
            cl.append(str(q["et_date"]))
        if not prof:
            return {"n": 0}
        br = boot_ratio_p_ci(prof, cap, cl, B=B_BOOT, seed=seed + 7)
        out = {"n": len(prof), "roi": br["roi"], "ci": br["ci"], "p_le0": br["p_le0"]}
        add_test(f"PLACEBO_{label}", "placebo", f"price-matched placebo for {label}",
                 len(prof), br["p_le0"], {"roi": br["roi"]})
        return out

    real_eval = oos[oos["source"] == "real"].copy()
    real_eval["cost"] = real_eval["ask"] + fee_exact(real_eval["ask"])
    real_eval["edge"] = real_eval["p_model"] - real_eval["cost"]
    real_eval["edge_lcb"] = real_eval["p_lcb"] - real_eval["cost"]
    real_eval["sport_l"] = real_eval["sport_l"].astype(str)
    placebo_cells = {
        "model_ev_pos": price_matched_placebo(real_eval, real_eval["edge"] > 0, "model_ev_pos", SEED + 61),
        "lcb_ev_pos": price_matched_placebo(real_eval, real_eval["edge_lcb"] > 0, "lcb_ev_pos", SEED + 62),
    }

    feat_results = {}
    cands_pbp = ["pbp_minutes_cv_prior5", "pbp_q4_share_prior5",
                 "pbp_starter_rate_prior5", "pbp_team_minute_share_prior5"]
    f3_nba = f3p[f3p["sport_l"] == "nba"].copy()
    f3_nba_dates = sorted(f3_nba["et_date"].unique())
    for cand in cands_pbp:
        res_c = []
        for d in f3_nba_dates:
            tr = f3_nba[(f3_nba["et_date"] < d) & f3_nba[cand].notna()]
            te = f3_nba[(f3_nba["et_date"] == d) & f3_nba[cand].notna()]
            if len(tr) < 80 or len(te) < 30:
                continue
            mu = float(tr[cand].mean()); sd = float(tr[cand].std())
            if not np.isfinite(sd) or sd < 1e-9:
                sd = 1.0
            Xtr_raw = make_design(tr).to_numpy(float)
            Xte_raw = make_design(te).to_numpy(float)
            mu_b, sd_b = std_fit(Xtr_raw)
            Xtr_b = std_transform(Xtr_raw, mu_b, sd_b)
            Xte_b = std_transform(Xte_raw, mu_b, sd_b)
            ctr = (tr[cand].to_numpy(float) - mu) / sd
            cte = (te[cand].to_numpy(float) - mu) / sd
            b0, _ = fit_logistic(Xtr_b, tr["y"].to_numpy(float), l2=1.0)
            p0 = predict_logistic(Xte_b, b0)[0]
            b1, _ = fit_logistic(np.column_stack([Xtr_b, ctr]), tr["y"].to_numpy(float), l2=1.0)
            p1 = predict_logistic(np.column_stack([Xte_b, cte]), b1)[0]
            for i, (_, rr) in enumerate(te.iterrows()):
                res_c.append({"et_date": d, "y": float(rr["y"]),
                              "p0": float(p0[i]), "p1": float(p1[i])})
        if len(res_c) >= 30:
            rc = pd.DataFrame(res_c)
            y = rc["y"].to_numpy(float)
            db = brier(rc["p1"], y) - brier(rc["p0"], y)
            dl = logloss(rc["p1"], y) - logloss(rc["p0"], y)
            p_b = cluster_boot_p((rc["p1"] - y) ** 2 - (rc["p0"] - y) ** 2,
                                 rc["et_date"].to_numpy(), seed=SEED + 111)
            p_l = cluster_boot_p(
                -(y * np.log(np.clip(rc["p1"], 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - rc["p1"], 1e-6, 1))) +
                (y * np.log(np.clip(rc["p0"], 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - rc["p0"], 1e-6, 1))),
                rc["et_date"].to_numpy(), seed=SEED + 112)
            feat_results[cand] = {
                "panel": "f3_nba_pbp", "n": int(len(rc)),
                "n_dates": int(rc["et_date"].nunique()),
                "base_brier": brier(rc["p0"], y), "cand_brier": brier(rc["p1"], y),
                "brier_delta": db, "brier_p": p_b,
                "base_logloss": logloss(rc["p0"], y), "cand_logloss": logloss(rc["p1"], y),
                "logloss_delta": dl, "logloss_p": p_l,
            }
            add_test(f"FEAT_{cand}_brier", "feature_discovery",
                     f"F3 NBA expanding OOS base+{cand} vs base Brier", len(rc), p_b,
                     {"delta": db, "candidate": cand})
            add_test(f"FEAT_{cand}_logloss", "feature_discovery",
                     f"F3 NBA expanding OOS base+{cand} vs base logloss", len(rc), p_l,
                     {"delta": dl, "candidate": cand})
        else:
            feat_results[cand] = {"panel": "f3_nba_pbp", "n": int(len(res_c)), "skipped": True}

    odds_cands = ["odds_fair_dispersion", "odds_fair_move", "odds_vig_late_minus_mean"]
    folds = [
        ("H1", hist_nba["season"] == "2023-24", hist_nba["season"] == "2024-25"),
        ("H2", hist_nba["season"].isin(["2023-24", "2024-25"]), hist_nba["season"] == "2025-26"),
    ]
    for cand in odds_cands:
        rc = eval_candidate_add(hist_nba, cand, folds)
        feat_results[cand] = {"panel": "hist_nba_odds", "folds": rc}
        for rr in rc:
            if rr.get("skipped"):
                continue
            add_test(f"FEAT_{cand}_{rr['fold']}_brier", "feature_discovery",
                     f"hist_nba {rr['fold']} base+{cand} vs base Brier", rr["n_test"],
                     rr.get("brier_p"), {"delta": rr.get("brier_delta"), "candidate": cand,
                                         "fold": rr["fold"]})
            add_test(f"FEAT_{cand}_{rr['fold']}_logloss", "feature_discovery",
                     f"hist_nba {rr['fold']} base+{cand} vs base logloss", rr["n_test"],
                     rr.get("logloss_p"), {"delta": rr.get("logloss_delta"), "candidate": cand,
                                           "fold": rr["fold"]})

    pvals = [r["p_raw"] for r in ledger]
    qbh, qh = bh_holm(pvals)
    for r, a, b in zip(ledger, qbh, qh):
        r["p_bh"] = None if not np.isfinite(a) else float(a)
        r["p_holm"] = None if not np.isfinite(b) else float(b)

    log("building simulation tensors ...")
    regimes = {"measured": 0.0, "placebo": 0.0, "+2pp": 0.02, "-2pp": -0.02, "+5pp": 0.05}
    tensor = build_sim_tensors(ticket_panel, nights, night_info, ticket_attr, regimes, rng_seed=SEED)
    tier_pad = np.zeros((tensor["D"], tensor["Tmax"]), float)
    for d, n in enumerate(nights):
        sub = ticket_panel[ticket_panel["night"] == n].reset_index(drop=True)
        for i, tid in enumerate(sub["ticket_id"]):
            tier_pad[d, i] = tmap.get(tid, 1.0)
    tensor["tier_base"] = tier_pad

    policies = [
        "flat_1", "tiered_dollar",
        "kelly_1_16_lcb_overlap", "kelly_1_8_lcb_overlap", "kelly_1_4_lcb_overlap",
        "kelly_1_8_lcb_no_overlap",
        "reserve_core_5_kelly_1_8", "reserve_core_5_rollover",
    ]
    log("simulations ...")
    sim_results = {}
    for reg in regimes:
        sim_results[reg] = {}
        seed_r = SEED + zlib.crc32(reg.encode()) % 1000
        for pol in policies + ["kelly_1_8_oracle_lcb_overlap"]:
            if "oracle" in pol and reg not in ("+2pp", "+5pp"):
                continue
            sim_results[reg][pol] = simulate(tensor, pol, reg, B=B_SIM, T=T_SIM, seed=seed_r)
        for pol in ["flat_1", "kelly_1_8_lcb_overlap", "reserve_core_5_kelly_1_8",
                    "reserve_core_5_rollover"]:
            sim_results[reg][pol]["chronological"] = deterministic_replay(tensor, pol, reg)
        log(f"done regime {reg}")

    paired = {}
    for reg in regimes:
        paired[reg] = {}
        for base_pol in ["flat_1", "tiered_dollar"]:
            a = sim_results[reg][base_pol]
            for kpol in ["kelly_1_16_lcb_overlap", "kelly_1_8_lcb_overlap",
                         "kelly_1_4_lcb_overlap", "kelly_1_8_lcb_no_overlap"]:
                b = sim_results[reg][kpol]
                paired[reg][f"{kpol}_vs_{base_pol}"] = {
                    "delta_p_ge_1m": b["p_ge_1m"] - a["p_ge_1m"],
                    "delta_p_ruin": b["p_ruin"] - a["p_ruin"],
                    "delta_p95_maxdd": b["p95_maxdd"] - a["p95_maxdd"],
                    "delta_p_ge_2500": b["p_ge_2500"] - a["p_ge_2500"],
                }
        a = sim_results[reg]["flat_1"]
        for rp_pol in ["reserve_core_5_kelly_1_8", "reserve_core_5_rollover"]:
            b = sim_results[reg][rp_pol]
            paired[reg][f"{rp_pol}_vs_flat_1"] = {
                "delta_p_ge_1m": b["p_ge_1m"] - a["p_ge_1m"],
                "delta_p_ruin": b["p_ruin"] - a["p_ruin"],
                "delta_p95_maxdd": b["p95_maxdd"] - a["p95_maxdd"],
                "delta_p_ge_2500": b["p_ge_2500"] - a["p_ge_2500"],
            }

    log("chronological halves replication ...")
    half = len(nights) // 2
    halves = {}
    for hname, hset in [("first_half", set(nights[:half])),
                        ("second_half", set(nights[half:]))]:
        halves[hname] = {}
        for reg in ["measured", "placebo", "+2pp", "+5pp"]:
            halves[hname][reg] = {}
            for pol in ["flat_1", "tiered_dollar", "kelly_1_8_lcb_overlap"]:
                halves[hname][reg][pol] = simulate(
                    tensor, pol, reg, B=B_SIM, T=T_SIM, seed=SEED + 777, nights_subset=hset)

    real_all = roi_cells["real_2026_27"]["all"]
    real_cal = roi_cells["real_2026_27"]["calibration"]
    is_edge = bool(real_all.get("roi") is not None and real_all["roi"] > 0 and
                   real_all.get("roi_ci95", [None])[0] is not None and
                   real_all["roi_ci95"][0] > 0 and
                   real_cal["brier_delta_model_minus_market"] < 0)
    edge_gate = {
        "B1_market_close_available_F3": False,
        "B1_gate_verdict": "INCONCLUSIVE (closing-market B1 unavailable in local Dec-2026 F3 logs)",
        "model_vs_market_real_brier_delta": real_cal["brier_delta_model_minus_market"],
        "real_all_roi": real_all.get("roi"),
        "f3_all_roi": roi_cells["f3_2026_27"]["all"].get("roi"),
        "verdict": "EDGE" if is_edge else "NO EDGE",
    }

    res = {
        "study": "FBQ-998",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "preregistration": str(PREREG.name),
        "config": {
            "seed": SEED, "cutoff": CUTOFF, "excluded_dates": sorted(EXCL_DATES),
            "B_boot": B_BOOT, "B_sim": B_SIM, "T_sim": T_SIM, "K_scen": K_SCEN,
            "z_lcb": Z_LCB, "min_ft": MIN_FT,
            "fee": "ceil(0.07*p*(1-p)*100)/100",
            "translated_main_fair_used": 0,
        },
        "data_audit": {
            "prep_meta": prep_meta,
            "ticket_panel": ticket_audit,
            "real_panel": {"rows": int(len(rp)), "dates": int(rp["et_date"].nunique()),
                           "date_min": str(rp["et_date"].min()),
                           "date_max": str(rp["et_date"].max()),
                           "sports": rp["sport_l"].value_counts().to_dict()},
            "f3_panel": {"rows": int(len(f3)), "dates": int(f3["et_date"].nunique()),
                         "date_min": str(f3["et_date"].min()),
                         "date_max": str(f3["et_date"].max()),
                         "sports": f3["sport_l"].value_counts().to_dict(),
                         "coverage_gate_15dates_23klegs": bool(
                             len(f3) >= 23000 and f3["et_date"].nunique() >= 15)},
            "pretrain": {"rows": int(len(hist)),
                         "sports": hist["sport_l"].value_counts().to_dict(),
                         "years": hist["et_date"].str.slice(0, 4).value_counts().sort_index().to_dict()},
        },
        "model": {
            "feature_names": list(Xh.columns),
            "beta_prior": list(map(float, beta_h)),
            "oos_leg_rows": int(len(oos)),
            "oos_real_rows": int((oos["source"] == "real").sum()),
            "oos_f3_rows": int((oos["source"] == "f3").sum()),
        },
        "roi_cells": roi_cells,
        "placebo_cells": placebo_cells,
        "feature_candidates": feat_results,
        "ledger": ledger,
        "night_overlap": {
            "nights": int(len(nights)),
            "psi_mean": float(np.mean([night_info[n]["psi"] for n in nights])),
            "psi_median": float(np.median([night_info[n]["psi"] for n in nights])),
            "psi_min": float(np.min([night_info[n]["psi"] for n in nights])),
            "tickets_per_night_max": int(max(night_info[n]["n"] for n in nights)),
            "neff_per_night_median": float(np.median([night_info[n]["n_eff"] for n in nights])),
        },
        "simulation": {"regimes": sim_results, "paired_contrasts": paired,
                       "halves_replication": halves},
        "edge_gate": edge_gate,
    }
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    safe_json(OUTPUT_DIR / "fit_results.json", res)
    oos[["ticker", "side", "et_date", "sport_l", "market_cat", "source", "p_model",
         "p_lcb", "se_logit", "ask", "mid", "y", "fold"]].to_csv(
        OUTPUT_DIR / "oos_leg_preds.csv", index=False)
    log("fit stage done: " + str(OUTPUT_DIR / "fit_results.json"))


# ---------------------------------------------------------------------------
# REPORT (local)
# ---------------------------------------------------------------------------
def _find_fit_results():
    cands = [WORK / "fit_results.json", AGENT_OUT / "fit_results.json"]
    if AGENT_OUT.exists():
        for p in sorted(AGENT_OUT.rglob("fit_results.json")):
            cands.append(p)
    for p in cands:
        if p.exists():
            return p
    raise FileNotFoundError("fit_results.json not found")


def do_report():
    for p in (OUT_MD, OUT_JSON, OUT_PREDS):
        guard_no_overwrite(p)
    fit_path = _find_fit_results()
    res = json.load(open(fit_path))
    preds_path = fit_path.parent / "oos_leg_preds.csv"
    preds = pd.read_csv(preds_path)

    def pf(x, nd=2):
        if x is None or (isinstance(x, float) and not math.isfinite(x)):
            return "NA"
        return f"{100*x:.{nd}f}%"

    def ff(x, nd=4):
        if x is None or (isinstance(x, float) and not math.isfinite(x)):
            return "NA"
        return f"{x:.{nd}f}"

    def roi_str(c):
        if not c or c.get("n", 0) == 0:
            return "n=0"
        ci = c.get("roi_ci95") or [None, None]
        return (f"n={c['n']}, hit={pf(c.get('hit_rate'))}, p_model={pf(c.get('p_model_mean'))}, "
                f"ROI={pf(c.get('roi'))} CI[{pf(ci[0])},{pf(ci[1])}], p<=0={ff(c.get('p_roi_le0'),3)}")

    lines = []
    a = lines.append
    a("# FBQ-998 — Overlap-aware fractional Kelly from $10 to $1M (research only)")
    a("")
    a(f"Generated: {res['generated_utc']}  |  Preregistration: `{res['preregistration']}`  |  "
      f"Cutoff ET slate_date <= {res['config']['cutoff']}  |  Research only; no live changes, no bets.")
    a("")
    a("## Verdict")
    eg = res["edge_gate"]
    a(f"- **EDGE gate: {eg['verdict']}** (real all-leg ROI {pf(eg.get('real_all_roi'))}; "
      f"model-minus-market Brier {ff(eg.get('model_vs_market_real_brier_delta'),4)}; "
      f"B1 close gate: {eg['B1_gate_verdict']}).")
    a("- **No synthetic-ask ROI claim. No translated_main_fair rows. Exact ceil taker fee embedded.**")
    a("")
    a("## Data audit")
    ta = res["data_audit"]["ticket_panel"]
    a(f"- Complete Kalshi tickets window: {ta['tickets_complete_in_window']} tickets, "
      f"{ta['nights']} ET nights, {ta['winners']} winners, {ta['date_min']}..{ta['date_max']}. "
      f"Combo ledger lines read: {ta['combos_lines']}. Multiple source counts: {ta['multiple_source_counts']}. "
      f"Posted/direct median haircut: {ff(ta['posted_to_direct_median_haircut'],3)} "
      f"(rows={ta['haircut_rows']}). Fill multiple median={ff(ta['fill_multiple_describe']['median'],1)}x, "
      f"p90={ff(ta['fill_multiple_describe']['p90'],1)}x, frac>=100x={pf(ta['fill_multiple_describe']['frac_ge_100'])}, "
      f"frac>=250x={pf(ta['fill_multiple_describe']['frac_ge_250'])}.")
    lc = ta.get("leg_model_match_coverage", {})
    a(f"- Ticket leg model coverage: tickets fully matched {pf(lc.get('tickets_matched_frac'))}; "
      f"legs matched {lc.get('legs_matched_total')}/{lc.get('legs_total')}. "
      f"Stake_cap median={ta.get('stake_cap_median')}, max_tickets_per_game median={ta.get('max_tickets_per_game_median')}.")
    rpau = res["data_audit"]["real_panel"]; f3au = res["data_audit"]["f3_panel"]
    a(f"- Real OOS leg panel: {rpau['rows']} graded legs, {rpau['dates']} ET dates "
      f"({rpau['date_min']}..{rpau['date_max']}), sports={rpau['sports']}.")
    a(f"- F3 OOS leg panel: {f3au['rows']} legs, {f3au['dates']} ET dates "
      f"({f3au['date_min']}..{f3au['date_max']}), sports={f3au['sports']}, "
      f"coverage gate (>=15 dates & >=23k legs)={f3au['coverage_gate_15dates_23klegs']}.")
    pr = res["data_audit"]["pretrain"]
    a(f"- Historical pretrain: {pr['rows']} rows; sports={pr['sports']}; years={pr['years']}. "
      f"Sources: {json.dumps(res['data_audit']['prep_meta'].get('price_source_used', {}))}.")
    a("")
    a("## OOS leg model, ROI cells, calibration, placebo")
    a(f"- Model features: {', '.join(res['model']['feature_names'])}. "
      f"Walk-forward strictly earlier ET dates with historical L2 prior; p_lcb = sigmoid(logit(p_hat)-{res['config']['z_lcb']}*se).")
    for pname, cells in res["roi_cells"].items():
        a(f"### {pname}")
        for cname in ["all", "model_ev_pos", "lcb_ev_pos", "top_decile_edge", "ask_ge_085"]:
            if cname in cells:
                a(f"- `{cname}`: {roi_str(cells[cname])}.")
        cal = cells.get("calibration", {})
        a(f"- Calibration: Brier model={ff(cal.get('brier_model'),5)} vs market={ff(cal.get('brier_market'),5)} "
          f"(delta={ff(cal.get('brier_delta_model_minus_market'),5)}, p={ff(cal.get('brier_p'),3)}); "
          f"logloss model={ff(cal.get('logloss_model'),5)} vs market={ff(cal.get('logloss_market'),5)} "
          f"(delta={ff(cal.get('logloss_delta'),5)}, p={ff(cal.get('logloss_p'),3)}); market_col={cal.get('market_col')}.")
    a(f"- Placebo price-matched cells: {json.dumps(res.get('placebo_cells', {}))}.")
    a("")
    a("## Feature discovery (7 candidates; all in BH/Holm ledger)")
    for cand, fr in res["feature_candidates"].items():
        if fr.get("skipped"):
            a(f"- `{cand}`: skipped (n={fr.get('n')}).")
        elif "folds" in fr:
            for rr in fr["folds"]:
                if rr.get("skipped"):
                    a(f"- `{cand}` {rr['fold']}: skipped n_train={rr['n_train']} n_test={rr['n_test']}.")
                else:
                    a(f"- `{cand}` {rr['fold']}: n_test={rr['n_test']}, dates={rr['n_test_dates']}, "
                      f"Brier delta={ff(rr['brier_delta'],5)} (p={ff(rr['brier_p'],3)}), "
                      f"logloss delta={ff(rr['logloss_delta'],5)} (p={ff(rr['logloss_p'],3)}).")
        else:
            a(f"- `{cand}` ({fr.get('panel')}): n={fr.get('n')}, dates={fr.get('n_dates')}, "
              f"Brier delta={ff(fr.get('brier_delta'),5)} (p={ff(fr.get('brier_p'),3)}), "
              f"logloss delta={ff(fr.get('logloss_delta'),5)} (p={ff(fr.get('logloss_p'),3)}).")
    a("")
    a("## Overlap / effective-bets structure")
    ov = res["night_overlap"]
    a(f"- Nights={ov['nights']}, tickets/night max={ov['tickets_per_night_max']}, "
      f"psi=N_eff/N mean={ff(ov['psi_mean'],3)}, median={ff(ov['psi_median'],3)}, min={ff(ov['psi_min'],3)}; "
      f"median N_eff/night={ff(ov['neff_per_night_median'],2)}.")
    a("")
    a("## Bankroll simulation ($10 -> $1M, B=2000 paths x 365 nights, block bootstrap ET nights)")
    a("Policies: flat_1, tiered_dollar, kelly_1_16/1_8/1_4 LCB overlap-scaled, kelly_1_8 no-overlap ablation, "
      "reserve_core_5_kelly_1_8, reserve_core_5_rollover. Measured = actual ticket outcomes; placebo = shared-leg "
      "Bernoulli(ask); +2pp/-2pp/+5pp are hypothetical per-leg edge stress (not ROI claims).")
    sims = res["simulation"]["regimes"]
    for reg in ["measured", "placebo", "+2pp", "+5pp", "-2pp"]:
        if reg not in sims:
            continue
        a(f"### Regime: {reg}")
        a("| policy | P($100) | P($1000) | P($2500) | P($1M) | ruin | p95 maxDD | median | mean attempts |")
        a("|---|---|---|---|---|---|---|---|---|")
        for pol, m in sims[reg].items():
            a(f"| {pol} | {pf(m['p_ge_100'])} | {pf(m['p_ge_1000'])} | {pf(m['p_ge_2500'])} | "
              f"{pf(m['p_ge_1m'])} | {pf(m['p_ruin'])} | {pf(m['p95_maxdd'])} | "
              f"${ff(m['median_final'],2)} | {ff(m['mean_attempts'],2)} |")
        a("")
    a("### Paired contrasts (same simulation seed)")
    for reg, prr in res["simulation"]["paired_contrasts"].items():
        a(f"- **{reg}**: " + "; ".join(
            f"{k}: dP1M={pf(v['delta_p_ge_1m'])}, druin={pf(v['delta_p_ruin'])}, "
            f"ddraw={pf(v['delta_p95_maxdd'])}, dP2500={pf(v['delta_p_ge_2500'])}"
            for k, v in prr.items() if "kelly_1_8_lcb_overlap_vs_flat_1" in k
            or "reserve_core_5" in k or "kelly_1_8_lcb_no_overlap_vs_flat_1" in k))
    a("")
    a("### Chronological halves replication")
    for hname, hh in res["simulation"]["halves_replication"].items():
        for reg, rr in hh.items():
            if "kelly_1_8_lcb_overlap" in rr and "flat_1" in rr:
                f1 = rr["flat_1"]; k8 = rr["kelly_1_8_lcb_overlap"]
                a(f"- {hname} / {reg}: flat ruin={pf(f1['p_ruin'])}, P1M={pf(f1['p_ge_1m'])}, "
                  f"draw={pf(f1['p95_maxdd'])}; kelly_1_8 ruin={pf(k8['p_ruin'])}, "
                  f"P1M={pf(k8['p_ge_1m'])}, draw={pf(k8['p95_maxdd'])}.")
    a("")
    a("## Multiplicity ledger (BH / Holm)")
    a(f"- Total tests: {len(res['ledger'])}. "
      f"Min raw p={ff(min([r['p_raw'] for r in res['ledger'] if r['p_raw'] is not None], default=None),4)}, "
      f"min BH={ff(min([r['p_bh'] for r in res['ledger'] if r['p_bh'] is not None], default=None),4)}, "
      f"min Holm={ff(min([r['p_holm'] for r in res['ledger'] if r['p_holm'] is not None], default=None),4)}.")
    a("- Full ledger is in the JSON artifact.")
    a("")
    a("## Limitations and guardrails")
    a("- F3 closing market B1 is unavailable locally, so the EDGE comparison uses real-leg ask and F3 mid; "
      "the formal B1 gate is INCONCLUSIVE.")
    a("- +2pp/+5pp per-leg edge scenarios are hypothetical stress tests, not empirical ROI claims; "
      "multi-leg products amplify per-leg edge changes.")
    a("- The real ticket panel is selected history (Blaine's selected combos, 64 nights, 465 complete tickets); "
      "block bootstrap sampling nights with replacement is a mechanics/risk illustration.")
    a("- Reserve core policies cannot go below $5 total bankroll by construction; compare reach/working-capital risk "
      "as well as total ruin.")
    a("- No maker-ROI claim; no translated_main_fair rows; no SQLite; no live betting/model changes.")
    a("")
    a("## Verified summary (5 lines)")
    a(f"1. Ticket panel rebuilt: {ta['tickets_complete_in_window']} complete tickets / {ta['nights']} nights / {ta['winners']} winners; fill multiple median {ff(ta['fill_multiple_describe']['median'],1)}x.")
    a(f"2. OOS real leg all-ROI {pf(eg.get('real_all_roi'))}; F3 all-ROI {pf(eg.get('f3_all_roi'))}; model-minus-ask Brier {ff(eg.get('model_vs_market_real_brier_delta'),4)}.")
    a(f"3. EDGE verdict {eg['verdict']}; B1 close gate {eg['B1_gate_verdict']}.")
    a(f"4. Feature candidates tested={len(res['feature_candidates'])}; BH/Holm min q={ff(min([r['p_bh'] for r in res['ledger'] if r['p_bh'] is not None], default=None),4)}.")
    a(f"5. Simulation regimes={len(sims)}; policies per regime={min(len(v) for v in sims.values())}-{max(len(v) for v in sims.values())} (+oracle extra in +2pp/+5pp); artifacts written under research/freebuff_runs/.")

    OUT_MD.write_text("\n".join(lines) + "\n")
    OUT_JSON.write_text(json.dumps(jclean(res), indent=1))
    preds.to_csv(OUT_PREDS, index=False)
    log(f"report written: {OUT_MD} ({OUT_MD.stat().st_size} bytes), {OUT_JSON}, {OUT_PREDS}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["prep", "fit", "report"])
    args = ap.parse_args()
    if args.stage == "prep":
        do_prep()
    elif args.stage == "fit":
        do_fit()
    else:
        do_report()


if __name__ == "__main__":
    main()

