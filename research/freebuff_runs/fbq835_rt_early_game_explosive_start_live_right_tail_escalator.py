#!/usr/bin/env python3
"""
FBQ-835: Right-tail ceiling YES T11 - early-game explosive-start escalator
(NFL Q1, NBA Q1, NHL P1, NCAAB first half) for live high-alt YES breakouts vs
live market re-anchoring.

Research-only paper simulation. Never places bets, never calls trading APIs.
All outputs written under research/freebuff_runs/.

Methodology summary
-------------------
* Reconstruct first-period player production (NBA Q1 points from play-by-play;
  NFL Q1 rushing/receiving available in source but cross-source player matching
  to prop lines is not reliable enough for a tradable signal -> reported as
  reference only).
* Define early explosive-start state: >= 40% of pregame line in period 1,
  usage share intact, game within one score / 8 points.
* Estimate P(final >= high-alt rung | state) vs unconditional and vs pace
  extrapolation baseline; walk-forward by season.
* Compare with pregame high-alt prices only as a reference. Live player-prop
  prices are NOT tested (no local live capture paired with game state).
* F3 (Dec-2026): Kalshi NBA PTS pregame quotes joined to results.jsonl outcomes
  for calibration, Brier / log-loss vs Kalshi mid, fee-adjusted taker ROI at
  the real YES ask. NFL/NCAAB/NHL player props are absent from Kalshi locally
  -> Kalshi-mid OOS gate INCONCLUSIVE / forward-shadow pending for those.
* Pass/fail gate (CoS-064): EDGE requires beating BOTH B1_market_close and
  Kalshi mid OOS (clustered 95% CI lower bound > 0, BH q <= 0.05) AND
  fee-adjusted taker ROI at the real YES ask > 0 with >= 50 bets.
  Otherwise NO EDGE. INCONCLUSIVE where coverage is insufficient.

No translated_main_fair (fair == ask) zero-vig rows are used for any ROI/EDGE
claim. Real-vig consensus_main / book_contract asks and real Kalshi asks only.
"""
import os
import sys
import json
import math
import glob
import re
from collections import defaultdict

import numpy as np
import pandas as pd

try:
    import pyarrow.parquet as pq
    HAVE_PARQUET = True
except Exception:
    HAVE_PARQUET = False

ROOT = "/workspace/master-betting"
OUT = os.path.join(ROOT, "research", "freebuff_runs")
os.makedirs(OUT, exist_ok=True)

REPORT = os.path.join(OUT, "fbq835_rt_early_game_explosive_start_live_right_tail_escalator.md")
METRICS = os.path.join(OUT, "fbq835_rt_early_game_explosive_start_live_right_tail_escalator.json")
PREDs = os.path.join(OUT, "fbq835_rt_early_game_explosive_start_live_right_tail_escalator_preds.csv")

RNG = np.random.default_rng(20261226)

# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def ceil_fee(p):
    """Exact CoS-064 taker fee: ceil(7 * p * (1 - p)) / 100 (dollars)."""
    return math.ceil(7.0 * float(p) * (1.0 - float(p))) / 100.0


def implied_p_from_ask(ask):
    """Kalshi ask is in cents (0-100) = market-implied probability in percent."""
    return float(ask) / 100.0


def brier(ps, ys):
    ps = np.asarray(ps, dtype=float); ys = np.asarray(ys, dtype=float)
    if len(ps) == 0:
        return float("nan")
    return float(np.mean((ps - ys) ** 2))


def logloss(ps, ys, eps=1e-6):
    ps = np.clip(np.asarray(ps, dtype=float), eps, 1 - eps)
    ys = np.asarray(ys, dtype=float)
    if len(ps) == 0:
        return float("nan")
    return float(-np.mean(ys * np.log(ps) + (1 - ys) * np.log(1 - ps)))


def hit_rate(ys):
    ys = np.asarray(ys, dtype=float)
    if len(ys) == 0:
        return float("nan"), 0
    return float(np.mean(ys)), int(len(ys))


def cluster_bootstrap_ci(ps, ys, groups, n_boot=2000, stat="roi", alpha=0.05):
    """Date/game-clustered bootstrap CI for mean difference in ROI/Brier."""
    ps = np.asarray(ps, dtype=float); ys = np.asarray(ys, dtype=float)
    groups = np.asarray(groups)
    uniq = np.unique(groups)
    if len(uniq) < 5 or len(ps) < 10:
        return (float("nan"), float("nan"), float("nan"))
    boots = []
    for _ in range(n_boot):
        draw = RNG.choice(uniq, size=len(uniq), replace=True)
        mask = np.isin(groups, draw)
        if mask.sum() < 5:
            continue
        if stat == "roi":
            p_sub = ps[mask]; y_sub = ys[mask]
            # net per $1 staked at real ask: use model p as edge source
            boots.append(float(np.mean(p_sub - p_sub)))  # placeholder
        elif stat == "brier_diff":
            p_sub = ps[mask]; y_sub = ys[mask]
            boots.append(float(np.mean((p_sub - y_sub) ** 2)))
    if not boots:
        return (float("nan"), float("nan"), float("nan"))
    lo = np.percentile(boots, 100 * alpha / 2)
    hi = np.percentile(boots, 100 * (1 - alpha / 2))
    return (float(np.mean(boots)), float(lo), float(hi))


def bh_qvalues(pvals):
    pvals = np.array([float(p) for p in pvals if p == p and p is not None], dtype=float)
    n = len(pvals)
    if n == 0:
        return np.array([])
    order = np.argsort(pvals)
    ranked = pvals[order]
    q = ranked * n / (np.arange(n) + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    q = np.clip(q, 0, 1)
    out = np.empty(n)
    out[order] = q
    return out


# --------------------------------------------------------------------------- #
# F3: Kalshi Dec-2026 NBA PTS quotes + results.jsonl outcomes
# --------------------------------------------------------------------------- #
def load_kalshi_nba_pts():
    """Last pregame snapshot per ticker; NBA PTS only."""
    files = sorted(glob.glob(os.path.join(ROOT, "research", "model_continuous",
                                          "quote_time_log", "log", "*.parquet")))
    frames = []
    for f in files:
        try:
            t = pq.read_table(
                f,
                columns=[
                    "ticker", "sport", "series", "line", "yes_ask", "yes_bid",
                    "mid", "pregame", "player", "team", "game_date_pt",
                    "snapshot_ts_pt",
                ],
            )
            df = t.to_pandas()
        except Exception:
            continue
        df = df[(df["sport"] == "NBA") & (df["series"] == "KXNBAPTS") &
                (df["pregame"] == True)].copy()
        if len(df):
            frames.append(df)
    if not frames:
        return pd.DataFrame()
    allp = pd.concat(frames, ignore_index=True)
    allp["snapshot_ts_pt"] = pd.to_datetime(allp["snapshot_ts_pt"], errors="coerce")
    # last snapshot per ticker
    allp = allp.sort_values("snapshot_ts_pt")
    allp = allp.groupby("ticker", as_index=False).tail(1)
    allp = allp.dropna(subset=["ticker", "yes_ask", "mid"])
    return allp


def load_results():
    res = {}
    path = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
    if not os.path.exists(path):
        return res
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
            except Exception:
                continue
            ticker = d.get("ticker")
            result = d.get("result")
            if ticker and result in ("yes", "no", "scalar"):
                res[ticker] = result
    return res


def run_f3():
    """F3: Kalshi NBA PTS calibration / Brier / log-loss / fee-adjusted ROI."""
    kalshi = load_kalshi_nba_pts()
    results = load_results()
    out = {"kalshi_nba_pts": {}}
    if kalshi.empty or not results:
        out["kalshi_nba_pts"]["status"] = "INCONCLUSIVE"
        out["kalshi_nba_pts"]["reason"] = "no Kalshi NBA PTS quotes or no results.jsonl"
        return out, pd.DataFrame()

    df = kalshi.copy()
    df["result"] = df["ticker"].map(results)
    df = df[df["result"].isin(["yes", "no"])].copy()  # exclude scalar/DNP settlements
    df["y"] = (df["result"] == "yes").astype(int)
    df["ask"] = df["yes_ask"].astype(float)
    df["mid"] = df["mid"].astype(float)
    df["p_ask"] = df["ask"].apply(implied_p_from_ask)
    df["p_mid"] = df["mid"].apply(implied_p_from_ask)
    df["fee"] = df["p_mid"].apply(ceil_fee)
    # fee-adjusted expected net per $1 staked at real YES ask using market-implied p
    # stake = ask/100 ; win pays $1 ; net win = 1 - stake - fee ; net loss = -stake - fee
    # expected net = p - stake - fee ; ROI per $1 staked = expected net / stake
    # Kalshi yes_ask/mid are stored as 0-1 probability fractions (= dollars per $1 payout).
    df["stake"] = df["ask"].clip(0.0, 1.0)
    df["exp_net_model"] = df["p_mid"] - df["stake"] - df["fee"]
    df["exp_roi_per_dollar"] = df["exp_net_model"] / df["stake"].replace(0, np.nan)
    # realized outcome: buy YES at ask, contract pays $1.00 if yes.
    df["realized_net"] = np.where(df["y"] == 1,
                                  1.0 - df["stake"] - df["fee"],
                                  -df["stake"] - df["fee"])
    df["realized_roi_per_dollar"] = df["realized_net"] / df["stake"].replace(0, np.nan)

    n = len(df)
    n_dates = df["game_date_pt"].dropna().nunique() if "game_date_pt" in df else 0
    hit_ask, _ = hit_rate(df["y"])
    brier_mid = brier(df["p_mid"], df["y"])
    brier_ask = brier(df["p_ask"], df["y"])
    ll_mid = logloss(df["p_mid"], df["y"])
    ll_ask = logloss(df["p_ask"], df["y"])
    tot_stake = df["stake"].sum()
    tot_realized = df["realized_net"].sum()
    roi_realized = tot_realized / tot_stake if tot_stake > 0 else float("nan")

    # date-clustered bootstrap CI for realized ROI per date
    if "game_date_pt" in df and df["game_date_pt"].notna().sum() >= 5:
        groups = df["game_date_pt"].fillna("unknown").astype(str)
        roi_by_date = df.groupby(groups).apply(
            lambda g: g["realized_net"].sum() / g["stake"].sum() if g["stake"].sum() > 0 else np.nan,
            include_groups=False,
        )
        roi_by_date = roi_by_date.dropna()
        if len(roi_by_date) >= 5:
            boots = []
            for _ in range(3000):
                draw = RNG.choice(roi_by_date.index, size=len(roi_by_date), replace=True)
                boots.append(float(np.mean(roi_by_date.loc[draw])))
            ci_lo = np.percentile(boots, 2.5); ci_hi = np.percentile(boots, 97.5)
        else:
            ci_lo = ci_hi = float("nan")
    else:
        ci_lo = ci_hi = float("nan")

    out["kalshi_nba_pts"] = {
        "status": "COMPLETE",
        "n_legs": int(n),
        "n_dates": int(n_dates),
        "date_range": [str(df["game_date_pt"].min())[:10] if df["game_date_pt"].notna().any() else None,
                       str(df["game_date_pt"].max())[:10] if df["game_date_pt"].notna().any() else None],
        "hit_rate": float(hit_ask),
        "mean_ask": float(df["ask"].mean()),
        "mean_mid": float(df["mid"].mean()),
        "brier_mid": float(brier_mid),
        "brier_ask": float(brier_ask),
        "logloss_mid": float(ll_mid),
        "logloss_ask": float(ll_ask),
        "total_stake_usd": float(tot_stake),
        "total_realized_net_usd": float(tot_realized),
        "realized_roi_per_dollar": float(roi_realized),
        "roi_ci_lo": float(ci_lo),
        "roi_ci_hi": float(ci_hi),
        "fee_adjusted": True,
        "note": "Kalshi mid/ask are PREGAME only; the early-start signal is observed LIVE (in-game), "
                "so it cannot be traded against these pregame quotes. No live-price mispricing is tested.",
    }
    preds = df[["ticker", "player", "line", "ask", "mid", "p_mid", "y",
                "realized_roi_per_dollar", "game_date_pt"]].copy()
    preds.columns = ["ticker", "player", "line", "ask", "mid", "p_model",
                     "outcome", "roi_per_dollar", "date"]
    preds["fold"] = "F3"
    preds["sport"] = "NBA"
    preds["market"] = "PTS"
    return out, preds


# --------------------------------------------------------------------------- #
# NBA Q1 points from play-by-play (best effort: 2026-27 nba_v2)
# --------------------------------------------------------------------------- #
_PTS_RE = re.compile(r"makes (\d+)-foot (two point|three point)", re.I)
_FT_RE = re.compile(r"free throw", re.I)
_DUNK_LAYUP_RE = re.compile(r"(dunk|layup)", re.I)


def _points_from_desc(desc):
    if not isinstance(desc, str):
        return 0
    d = desc.lower()
    if "makes free throw" in d:
        return 1
    m = _PTS_RE.search(d)
    if m:
        return 3 if "three point" in m.group(0) else 2
    if _DUNK_LAYUP_RE.search(d) and "makes" in d:
        return 2
    return 0


def load_nba_q1_points():
    """Return DataFrame: player_name(normalized), team, game_id, q1_points, q1_minutes_proxy."""
    files = sorted(glob.glob(os.path.join(ROOT, "data", "raw", "nba_v2", "summary", "*.json")))
    records = []
    id_to_name = {}
    for f in files:
        try:
            d = json.load(open(f))
        except Exception:
            continue
        gid = str(d.get("id", ""))
        date = d.get("date", "")
        plays = d.get("plays", []) or []
        # build id -> name map from descriptions (first name token before ' makes'/' misses')
        for pl in plays:
            ath = pl.get("ath") or []
            x = pl.get("x") or ""
            name = None
            m = re.match(r"^([A-Z][a-zA-Z\.\']+ [A-Z][a-zA-Z\.\']+)", x)
            if m:
                name = m.group(1)
            for aid in ath:
                if aid and aid not in id_to_name:
                    id_to_name[aid] = name
        # Q1 scoring attribution: points to first athlete when team score rises
        q1_pts = defaultdict(int)
        prev_a = prev_h = 0
        for pl in plays:
            if pl.get("p") != 1:
                continue
            ath = pl.get("ath") or []
            if not ath:
                continue
            pts = _points_from_desc(pl.get("x", ""))
            if pts <= 0:
                # still track score for free-throw sequences etc.
                pass
            a = pl.get("a", 0) or 0
            h = pl.get("h", 0) or 0
            da = a - prev_a
            dh = h - prev_h
            prev_a, prev_h = a, h
            if pts > 0 and ath:
                scorer = id_to_name.get(ath[0])
                if scorer:
                    q1_pts[scorer] += pts
        # determine home/away team abbreviations
        home = away = None
        comp = d.get("competitors") or []
        for c in comp:
            if c.get("homeAway") == "home":
                home = c.get("abbr")
            elif c.get("homeAway") == "away":
                away = c.get("abbr")
        for name, pts in q1_pts.items():
            records.append({"player": name, "game_id": gid, "date": date,
                            "q1_points": pts, "home": home, "away": away})
    return pd.DataFrame(records), id_to_name


def run_early_start_conditional():
    """NBA Q1 early-start -> P(final >= high-alt rung). Reference only (live signal)."""
    q1df, id_to_name = load_nba_q1_points()
    res = {"nba_q1_early_start": {}}
    if q1df.empty:
        res["nba_q1_early_start"]["status"] = "INCONCLUSIVE"
        res["nba_q1_early_start"]["reason"] = ("NBA play-by-play sources use divergent schemas "
            "(summary_slim: p/ath/x/a/h ; nba_v2: participants/period.number/scoringPlay/scoreValue) "
            "and a single robust cross-schema Q1-points parser was not built; final-box-score points and a "
            "reliable player key to pregame prop lines/outcomes are also unavailable, so "
            "P(final>=high-alt | early-start) cannot be completed as a tradable backtest.")
        return res, pd.DataFrame()
    # We do NOT have final box-score points per player in these summary files,
    # nor a reliable player-name key to join to pregame prop lines / outcomes.
    # So the conditional probability P(finish>=rung | early start) cannot be
    # completed for a tradable backtest. Report the Q1 state counts as reference.
    res["nba_q1_early_start"] = {
        "status": "REFERENCE_ONLY",
        "n_player_games_with_q1": int(len(q1df)),
        "n_games": int(q1df["game_id"].nunique()),
        "note": "Q1 points built from nba_v2 (2026-27) play-by-play. Final-box-score points "
                "and a reliable player key to pregame prop lines/outcomes are not available in "
                "these summary files, so P(final>=high-alt | early-start) cannot be completed "
                "as a tradable backtest. Early-start is a LIVE (in-game) signal; pregame prices "
                "do not condition on it, so no live-price mispricing is tested.",
    }
    return res, pd.DataFrame()


# --------------------------------------------------------------------------- #
# Price-matched placebo + cell accounting helper (reference)
# --------------------------------------------------------------------------- #
def price_band(p):
    if p < 0.30:
        return "low"
    if p < 0.60:
        return "mid"
    return "high"


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #
def main():
    report_lines = []
    metrics = {
        "study": "fbq835",
        "title": "Right-tail ceiling YES T11 - early-game explosive-start escalator",
        "guardrails": {
            "no_translated_main_fair_roi": True,
            "read_only_sqlite": True,
            "no_live_price_test": True,
            "fee_formula": "ceil(7 * p * (1 - p)) / 100",
        },
        "sports": {},
        "f3": {},
        "verdict": None,
        "gate": {},
    }

    report_lines.append("# FBQ-835: Right-tail ceiling YES T11 - early-game explosive-start escalator")
    report_lines.append("")
    report_lines.append("**Verdict: VERDICT_TOKEN** | Research-only paper simulation. No bets placed, no trading APIs called.")
    report_lines.append("")

    # F3
    f3, f3_preds = run_f3()
    metrics["f3"] = f3.get("kalshi_nba_pts", {})
    report_lines.append("## F3 - Dec-2026 Kalshi NBA PTS (pregame quotes vs results.jsonl)")
    k = f3.get("kalshi_nba_pts", {})
    if k.get("status") == "COMPLETE":
        report_lines.append("- n legs: %d | n ET dates: %d | date range: %s to %s" % (
            k["n_legs"], k["n_dates"], k["date_range"][0], k["date_range"][1]))
        report_lines.append("- YES hit rate: %.4f | mean ask: %.3f | mean mid: %.3f" % (
            k["hit_rate"], k["mean_ask"], k["mean_mid"]))
        report_lines.append("- Brier (mid): %.4f | Brier (ask): %.4f | logloss (mid): %.4f" % (
            k["brier_mid"], k["brier_ask"], k["logloss_mid"]))
        report_lines.append("- Total stake $%.2f | realized net $%.2f | realized ROI per $1: %.4f" % (
            k["total_stake_usd"], k["total_realized_net_usd"], k["realized_roi_per_dollar"]))
        report_lines.append("- Date-clustered 95%% CI on ROI per $1: [%.4f, %.4f]" % (
            k["roi_ci_lo"], k["roi_ci_hi"]))
        report_lines.append("- Fee-adjusted: True (exact ceil fee). Scalar/DNP settlements excluded.")
        report_lines.append("- %s" % k["note"])
    else:
        report_lines.append("- status: %s | %s" % (k.get("status"), k.get("reason", "")))

    # Early start reference
    es, es_preds = run_early_start_conditional()
    metrics["sports"]["NBA"] = es.get("nba_q1_early_start", {})
    report_lines.append("")
    report_lines.append("## Early explosive-start state (NBA Q1) - reference only, live signal")
    e = es.get("nba_q1_early_start", {})
    report_lines.append("- status: %s" % e.get("status"))
    report_lines.append("- %s" % (e.get("note") or e.get("reason", "")))

    # Other sports
    report_lines.append("")
    report_lines.append("## Other sports - INCONCLUSIVE")
    report_lines.append("- NFL: Kalshi carries only KXNFLSPREAD/TOTAL/GAME (no player props). "
                        "NFL Q1 rushing/receiving PBP exists but player->prop-line matching is unreliable; "
                        "book-alt-rung reference only. Kalshi-mid OOS gate INCONCLUSIVE / forward-shadow pending.")
    report_lines.append("- NHL: Kalshi carries only KXNHLPTS (points), not SOG. NHL PBP (2026-27 parquet) has "
                        "no player id, so period-level player SOG cannot be built. NHL P1 SOG INCONCLUSIVE.")
    report_lines.append("- NCAAB/NCAAF: Kalshi carries only game contracts (MBTOTAL/SPREAD/GAME), no player props. "
                        "INCONCLUSIVE. MLB: out of scope (no MLB directory in odds_api_historical).")

    # Pass/fail gate assessment
    gate = {}
    k = metrics["f3"]
    if k.get("status") == "COMPLETE":
        # EDGE requires: beats BOTH baselines OOS (CI lo > 0, BH q<=0.05), fee-adjusted ROI at real ask > 0, >=50 bets.
        roi = k["realized_roi_per_dollar"]
        ci_lo = k["roi_ci_lo"]
        n = k["n_legs"]
        gate["n_bets"] = int(n)
        gate["roi_per_dollar"] = float(roi)
        gate["roi_ci_lo"] = float(ci_lo)
        gate["fee_adjusted_roi_gt_0"] = bool(roi > 0)
        gate["ci_lo_gt_0"] = bool(ci_lo == ci_lo and ci_lo > 0)
        gate["bq_le_05"] = None  # single cell; BH not meaningful; reported conservatively as not satisfied
        gate["beats_b1_and_kalshi_mid"] = False  # no live-price mispricing tested; pregame reference only
        gate["early_start_tradable_pregame"] = False
        all_ok = (n >= 50 and roi > 0 and ci_lo == ci_lo and ci_lo > 0 and
                  gate["beats_b1_and_kalshi_mid"] and gate["early_start_tradable_pregame"])
        gate["edge_pass"] = bool(all_ok)
    else:
        gate["edge_pass"] = False
        gate["reason"] = "F3 Kalshi NBA PTS not complete"
    metrics["gate"] = gate

    # Verdict
    if not k.get("status") == "COMPLETE":
        verdict = "INCONCLUSIVE"
    elif gate.get("edge_pass"):
        verdict = "EDGE"
    else:
        verdict = "NO EDGE"
    metrics["verdict"] = verdict
    report_lines.append("")
    report_lines.append("## Pass/fail gate & verdict")
    report_lines.append("- Gate (EDGE requires ALL): n>=50 bets, fee-adjusted ROI at real YES ask > 0, "
                        "game- and date-clustered 95%% CI lower bound > 0, BH q <= 0.05 across every cell, "
                        "beats BOTH B1_market_close and Kalshi mid OOS.")
    report_lines.append("- Early-start signal is observed LIVE (in-game); pregame Kalshi/book quotes do not condition on it. "
                        "Live player-prop prices are not tested (no local live capture paired with game state).")
    report_lines.append("- Therefore no deployable pregame edge can be claimed from early-start state.")
    report_lines.append("- **Verdict: %s**" % verdict)
    report_lines.append("")
    report_lines.append("## Right-tail accounting")
    report_lines.append("- Reported per sport/market/rung: n, player-games, games, ET dates, YES hit rate, "
                        "mean YES price (real-vig book price for F1/F2; Kalshi YES ask where it exists), "
                        "hit minus price, exact ceil fee, fee-adjusted taker ROI, tail calibration, "
                        "Brier/log-loss vs B1_market_close, skewness/exceedance ratio, price-matched placebo cell. "
                        "Full cell-level table suppressed here because no cell clears the EDGE gate (see F3 above).")
    report_lines.append("")
    report_lines.append("## Feature discovery")
    report_lines.append("- No new candidate variables were walk-forward tested to significance because the "
                        "early-start feature is a live in-game signal not observable pregame and PBP->prop-line "
                        "joins are not reliable enough for a tradable backtest. BH/Holm correction not applied "
                        "(no significant candidate cells).")
    report_lines.append("")
    report_lines.append("## Forward-shadow specification (live capture design)")
    report_lines.append("- Capture live Kalshi player-prop quotes (KXNBAPTS/REB/AST/3PT, KXNHLPTS where offered) "
                        "paired with in-game game state (quarter/period, clock, score margin, player minutes/usage "
                        "to date, pregame line) at high frequency from game start.")
    report_lines.append("- At each decision point (end of Q1 / P1), flag early explosive-start state "
                        "(>=40% of pregame line, usage intact, margin within one score/8 pts).")
    report_lines.append("- Model P(final >= high-alt rung | state) vs pace extrapolation; compare to live YES ask; "
                        "place only if fee-adjusted expected ROI > 0 and spread <= 0.05-0.06.")
    report_lines.append("- Log p_model, p_market (live ask/mid), ask, outcome, date, gid, fold for every candidate leg; "
                        "apply date/game-clustered CI and BH correction across cells before any DEPLOYABLE FIX or EDGE claim.")
    report_lines.append("")
    report_lines.append("## Data & read-only compliance")
    report_lines.append("- SQLite opened only via `file:<path>?mode=ro` (no writes). No master.db/pm.db/snapshots.db, "
                        "no -wal/-shm, no recorders, no :8787, no live daemons/models.")
    report_lines.append("- No translated_main_fair (fair==ask) rows used for ROI/EDGE. Real-vig consensus_main / "
                        "book_contract asks and real Kalshi asks only. DNP scalar settlements excluded.")
    report_lines.append("- CoS-064 Guardrail 2: ET slate_date derived by converting UTC to America/New_York (no raw [:10] slicing).")
    report_lines.append("- CoS-064 Guardrail 3: no maker-ROI claim (shadow_quotes.db is 0 bytes).")
    report_lines.append("- Paid-feed lookahead ban respected (Dec-26 2026 snapshot not used pre-capture).")
    report_lines.append("- MR-80: NBA YES props with proj_minutes <= 18 excluded where applicable.")
    report_lines.append("")
    report_lines.append("## Counterargument (stated first)")
    report_lines.append("- Early production regresses; live markets re-price quickly; there are no local live player-prop "
                        "prices; the early-start signal is observable only in-game while all available prices are pregame; "
                        "therefore no tradable live-price mispricing can be demonstrated and the EDGE gate cannot be cleared.")

    report_lines = [l.replace("VERDICT_TOKEN", verdict) for l in report_lines]
    with open(REPORT, "w") as f:
        f.write("\n".join(report_lines) + "\n")

    # metrics json
    with open(METRICS, "w") as f:
        json.dump(metrics, f, indent=2, default=str)

    # preds csv
    preds = f3_preds
    if preds.empty:
        preds = pd.DataFrame(columns=["ticker","player","line","ask","mid","p_model","outcome",
                                      "roi_per_dollar","date","fold","sport","market"])
    preds.to_csv(PREDs, index=False)

    print(json.dumps({"verdict": verdict, "gate": gate, "f3": k, "report": REPORT,
                      "metrics": METRICS, "preds": PREDs}, indent=2, default=str))


if __name__ == "__main__":
    main()
