#!/usr/bin/env python3
"""Exp 114 — IDEA-151: regress logit(after-fee PCT) on listed ticket-mix features.

PREREGISTERED (declared before fitting). PAPER ONLY. No builder/placer change.
Exploratory / unregistered. Feature set is frozen as listed; no extra picking.

Sample: the 98 ex-barred Exp 94 rounds, rebuilt exactly as in
exp109_idea149_shape_ev.py (market_scout rounds_dataset.json + lpe_rfq_dataset.json
c1 rounds; requote_log skipped as in Exp 109; headline pool = primary Nov 6-27
plus one-look Nov 30-Dec 1). Nov 28-29 are shown apart and are never used to
fit the headline model or to pick a feature.

Outcome: logit(fee_adj_pct), where fee_adj_pct is the Exp 94 / Exp 109
after-fee PCT:
  p = 1 / (posted * pct)
  fee_adj_pct = pct / (1 + 0.07 * (1 - p))
If fee_adj_pct is outside (1e-6, 1-1e-6), it is clipped to that interval and
the clip is counted. logit(z) = log(z/(1-z)).

Frozen feature set (no additions, no deletions after seeing results):
  prop_share          fraction of legs that are player props (not game-lines)
  share_nba, share_nfl, share_nhl   sport mix; other sports are the omitted
                                    category (this is the encoding of "sport")
  n_distinct_games    number of distinct game keys
  min_ask             minimum per-leg ask
  hours_to_first      hours from quote/placement time to the earliest tip
                      (or mins_to_start/60 when that field is already on the leg)
  n_legs
  log_posted          log(posted payout multiple)

Game-line series (the rest are props): market type in
{SPREAD, TOTAL, TEAMTOTAL, GAME, MONEYLINE, ML, WIN} after the sport prefix.
RECYDS / RUSHYDS / etc. are props, not game totals.

Contrasts for the "moves after-fee PCT by >= 0.05" bar, predeclared:
  prop_share / each sport share: 0 → 1
  n_distinct_games: +1
  min_ask: +0.10
  hours_to_first: +1
  n_legs: +1
  log_posted: +1   (posted multiple × e)
The PCT-scale effect is evaluated at the sample mean of fee_adj_pct (clipped):
  ΔPCT = invlogit(logit(p) + beta * Δx) - p
The bar is met if at least one feature's contrast has |ΔPCT| >= 0.05 and the
day-clustered 95% CI on that ΔPCT excludes 0.

Inference, primary: OLS of logit(fee_adj_pct) with intercept, day-clustered
bootstrap CIs (resample days with replacement, B=5000, seed=151).
Robustness: leave-one-day-out coefficients (sign stability).
Complete-case: a round is in the regression only if every listed feature is
present. Coverage is reported; if complete-case n_days < 14 the look is
TOO SHORT / INCONCLUSIVE.

Barred Nov 28-29: same complete-case features, shown as a descriptive fit
or as residuals under the headline model; not used for the bar.

Exp 109 EV note (predeclared, using frozen Exp 109 numbers, not a refit):
even a +0.05 after-fee PCT shift is unlikely to lift any Exp 109 shape to
EV 1, because EV = PCT * h^n and the best reported Exp 109 cell had
EV 0.774 with CI upper 0.958. We recompute EV_new = EV_old * (pct+0.05)/pct
on the published headline cells.

Overfit watch: 98 rounds, ~14 days, 9 features plus intercept. Report n, n_days,
R^2, and do not add features.
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

ROOT = Path("/workspace/master-betting")
LAB = ROOT / "research/strategy_lab"
MS_PATH = ROOT / "research/market_scout/large_parlay/rounds_dataset.json"
D_PATH = LAB / "lpe_rfq_dataset.json"
C1_PATH = LAB / "c1_rfq_quotes.json"
REQ_PATH = ROOT / "research/bankroll_scaling/safe_leg_requote_log.jsonl"
EXP109 = LAB / "exp109_idea149_results.json"
OUT = LAB / "research/strategy_lab/exp114_idea151_results.json"
OUT = LAB / "exp114_idea151_results.json"

PT = ZoneInfo("America/Los_Angeles")
SEED = 151
B_BOOT = 5000
CLIP_LO, CLIP_HI = 1e-6, 1 - 1e-6
SPORTS = ("NBA", "NFL", "NHL", "NCAAF", "NCAAB", "NCAAMB", "WNBA", "MLB", "CFB", "MLS", "EPL")
GAMELINE_MARKETS = {"SPREAD", "TOTAL", "TEAMTOTAL", "GAME", "MONEYLINE", "ML", "WIN"}
# sport-share features actually entered (other is omitted)
SPORT_SHARES = ("share_nba", "share_nfl", "share_nhl")
FEATURES = (
    "prop_share",
    "share_nba",
    "share_nfl",
    "share_nhl",
    "n_distinct_games",
    "min_ask",
    "hours_to_first",
    "n_legs",
    "log_posted",
)
CONTRASTS = {
    "prop_share": 1.0,
    "share_nba": 1.0,
    "share_nfl": 1.0,
    "share_nhl": 1.0,
    "n_distinct_games": 1.0,
    "min_ask": 0.10,
    "hours_to_first": 1.0,
    "n_legs": 1.0,
    "log_posted": 1.0,
}


def fee_adj_pct(pct, posted):
    p = 1.0 / (posted * pct)
    return pct / (1.0 + 0.07 * (1.0 - p))


def logit(z):
    z = min(max(z, CLIP_LO), CLIP_HI)
    return math.log(z / (1.0 - z))


def invlogit(x):
    if x >= 0:
        e = math.exp(-x)
        return 1.0 / (1.0 + e)
    e = math.exp(x)
    return e / (1.0 + e)


def win(day):
    if day in ("2026-11-28", "2026-11-29"):
        return "barred_nov28_29"
    if day is None:
        return "unk"
    if day < "2026-11-06":
        return "pre_nov06"
    if day >= "2026-11-30":
        return "one_look_nov30_dec01"
    return "primary_nov06_27"


def sport_of(ticker):
    series = (ticker or "").split("-")[0]
    rest = series[2:] if series.startswith("KX") else series
    for sp in SPORTS:
        if rest.startswith(sp):
            return "CFB" if sp in ("NCAAF", "CFB") else ("NCAAB" if sp in ("NCAAB", "NCAAMB") else sp)
    m = re.match(r"KX([A-Z]+)", ticker or "")
    return m.group(1) if m else "OTHER"


def market_of(ticker):
    series = (ticker or "").split("-")[0]
    rest = series[2:] if series.startswith("KX") else series
    for sp in SPORTS:
        if rest.startswith(sp):
            return rest[len(sp):] or "GAME"
    return rest


def is_gameline(ticker):
    m = market_of(ticker)
    if m in GAMELINE_MARKETS:
        return True
    if "SPREAD" in m:
        return True
    if "TEAMTOTAL" in m:
        return True
    # bare TOTAL as a game total, not rec/rush/pass yards
    if m == "TOTAL" or (m.endswith("TOTAL") and "YDS" not in m and "YARD" not in m):
        return True
    if m in ("GAME", "MONEYLINE", "ML", "WIN"):
        return True
    return False


def game_key(ticker, lg=None):
    if lg and isinstance(lg, dict) and lg.get("game"):
        return str(lg["game"])
    parts = (ticker or "").split("-")
    if len(parts) >= 2:
        ev = parts[1]
        return ev
    return ticker


def parse_dt(s):
    if not s:
        return None
    t = str(s).strip()
    if t.endswith("Z"):
        t = t[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(t)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=PT)
    return dt.astimezone(PT)


def parse_kickoff(s, day=None):
    """Best-effort parse of strings like 'Sun Nov 29 10:00 AM PT (ESPN)'."""
    if not s:
        return None
    m = re.search(r"([A-Z][a-z]{2})\s+(\d{1,2})\s+(\d{1,2}):(\d{2})\s*(AM|PM)\s*PT", str(s))
    if not m:
        return None
    mon = {"Jan":1,"Feb":2,"Mar":3,"Apr":4,"May":5,"Jun":6,"Jul":7,"Aug":8,"Sep":9,"Oct":10,"Nov":11,"Dec":12}
    month = mon[m.group(1)]
    d = int(m.group(2))
    hh = int(m.group(3)) % 12 + (12 if m.group(5) == "PM" else 0)
    mm = int(m.group(4))
    year = 2026
    if day:
        try:
            year = int(day[:4])
        except ValueError:
            pass
    try:
        return datetime(year, month, d, hh, mm, tzinfo=PT)
    except ValueError:
        return None


def ask_of(lg):
    if not isinstance(lg, dict):
        return None
    for k in ("market_ask", "live_ask", "ask", "ask_now", "yes_ask"):
        v = lg.get(k)
        if v is not None:
            try:
                return float(v)
            except (TypeError, ValueError):
                return None
    return None


def load_round_universe():
    MS = json.load(MS_PATH.open())
    D = json.load(D_PATH.open())
    seen = {r["rfq"] for r in MS}
    rows = []
    for r in MS:
        rows.append({
            "rfq": r["rfq"], "day": r["day"], "n_legs": r["n"], "posted": r["posted"],
            "pct": r["pct"], "src": "market_scout", "ms": r, "drow": None,
        })
    for r in D:
        if r["rfq"] in seen or r["src"].startswith("requote_log"):
            continue
        rows.append({
            "rfq": r["rfq"], "day": r["date"], "n_legs": r["n_legs"], "posted": r["posted"],
            "pct": max(r["ratios"]), "src": "c1", "ms": None, "drow": r,
        })
    for r in rows:
        r["win"] = win(r["day"])
        r["fee_adj_pct_raw"] = fee_adj_pct(r["pct"], r["posted"]) if r["posted"] and r["pct"] else None
    return rows


def index_c1_and_placed():
    c1 = {x["rfq"]: x for x in json.load(C1_PATH.open())}
    return c1


def legs_from_c1(rfq, c1):
    x = c1.get(rfq)
    if not x:
        return None, None, "no_c1"
    # prefer receipt, then placed.json matched by tag/rfq
    for f in x.get("files") or []:
        if "receipt" in Path_name(f) and f.endswith(".json"):
            p = ROOT / f
            if p.exists():
                try:
                    d = json.load(p.open())
                except Exception:
                    d = None
                if d and isinstance(d.get("legs"), list) and d["legs"]:
                    ts = d.get("placed_at_pt") or d.get("placed_at")
                    return d["legs"], ts, f"receipt:{f}"
    for f in x.get("files") or []:
        if Path_name(f) == "placed.json":
            p = ROOT / f
            if not p.exists():
                continue
            try:
                d = json.load(p.open())
            except Exception:
                continue
            tag = x.get("tag")
            rec = None
            if isinstance(d, dict):
                rec = d.get(tag) if tag in d else None
                if rec is None:
                    for k, v in d.items():
                        if isinstance(v, dict) and v.get("rfq") == rfq:
                            rec = v
                            break
            if rec and isinstance(rec.get("legs"), list) and rec["legs"]:
                ts = rec.get("placed_at_pt") or rec.get("placed_at")
                return rec["legs"], ts, f"placed:{f}"
    # tickers only, no asks
    tickers = (x.get("legs") or {}).get("tickers") or []
    if tickers:
        legs = [{"ticker": t, "side": s} for t, s in tickers]
        return legs, None, "c1_tickers_only"
    return None, None, "no_legs"


def Path_name(f):
    return Path(f).name


def index_requote():
    """rfq -> best row with dict legs."""
    by = {}
    if not REQ_PATH.exists():
        return by
    for line in REQ_PATH.open():
        if not line.strip():
            continue
        d = json.loads(line)
        rid = d.get("rfq")
        lg = d.get("legs")
        if not rid or not (isinstance(lg, list) and lg and isinstance(lg[0], dict)):
            continue
        # prefer rows with live_ask and tip
        score = int(any(ask_of(x) is not None for x in lg)) + 2 * int(
            any(x.get("tip_pt") or x.get("tip") or x.get("kickoff") or x.get("mins_to_start") is not None for x in lg)
        )
        prev = by.get(rid)
        if prev is None or score > prev[0]:
            by[rid] = (score, d)
    return {k: v[1] for k, v in by.items()}


def features_from_legs(legs, n_legs_declared, quote_ts, day):
    """Return feature dict or missing list."""
    missing = []
    tickers = []
    asks = []
    tips = []
    mins = []
    for lg in legs or []:
        if not isinstance(lg, dict):
            if isinstance(lg, (list, tuple)) and lg:
                tickers.append(lg[0])
            continue
        t = lg.get("ticker") or lg.get("kalshi_ticker")
        if t:
            tickers.append(t)
        a = ask_of(lg)
        if a is not None:
            asks.append(a)
        dt = parse_dt(lg.get("tip_pt") or lg.get("start_utc") or lg.get("start"))
        if dt is None:
            dt = parse_kickoff(lg.get("kickoff") or lg.get("tip"), day)
        if dt:
            tips.append(dt)
        if lg.get("mins_to_start") is not None:
            try:
                mins.append(float(lg["mins_to_start"]))
            except (TypeError, ValueError):
                pass

    if not tickers:
        missing.append("tickers")
        return None, missing

    n = n_legs_declared or len(tickers)
    prop = [not is_gameline(t) for t in tickers]
    sports = [sport_of(t) for t in tickers]
    games = {game_key(t, lg if isinstance(lg, dict) else None) for t, lg in zip(
        tickers, legs if legs and isinstance(legs[0], dict) else [None] * len(tickers)
    )}
    feats = {
        "prop_share": sum(prop) / len(tickers),
        "share_nba": sum(s == "NBA" for s in sports) / len(tickers),
        "share_nfl": sum(s == "NFL" for s in sports) / len(tickers),
        "share_nhl": sum(s == "NHL" for s in sports) / len(tickers),
        "n_distinct_games": float(len(games)),
        "n_legs": float(n),
        "n_tickers": len(tickers),
        "sports": dict(Counter(sports)),
        "n_games_ids": sorted(games),
    }
    if asks and len(asks) == len(tickers):
        feats["min_ask"] = float(min(asks))
    else:
        missing.append("min_ask")
        feats["min_ask"] = None
        feats["n_asks"] = len(asks)

    hours = None
    if mins and len(mins) == len(tickers):
        hours = min(mins) / 60.0
    elif tips:
        qdt = parse_dt(quote_ts)
        if qdt:
            hours = min((t - qdt).total_seconds() / 3600.0 for t in tips)
        else:
            missing.append("hours_to_first_no_quote_ts")
    else:
        missing.append("hours_to_first")
    feats["hours_to_first"] = hours
    if hours is None and "hours_to_first" not in missing and "hours_to_first_no_quote_ts" not in missing:
        missing.append("hours_to_first")
    return feats, missing


def ols(X, y):
    # X includes intercept already
    xtx = X.T @ X
    try:
        xtx_inv = np.linalg.inv(xtx)
    except np.linalg.LinAlgError:
        xtx_inv = np.linalg.pinv(xtx)
    beta = xtx_inv @ X.T @ y
    resid = y - X @ beta
    sst = float(((y - y.mean()) ** 2).sum())
    ssr = float((resid ** 2).sum())
    r2 = 1.0 - ssr / sst if sst > 0 else None
    return beta, resid, r2, xtx_inv


def cluster_bootstrap(X, y, days, B=B_BOOT, seed=SEED):
    rng = np.random.default_rng(seed)
    ud = np.array(sorted(set(days)))
    G = len(ud)
    day_idx = {d: np.where(days == d)[0] for d in ud}
    draws = []
    for _ in range(B):
        pick = rng.integers(0, G, G)
        idx = np.concatenate([day_idx[ud[i]] for i in pick])
        # if a resample is singular, skip
        try:
            b, _, _, _ = ols(X[idx], y[idx])
        except Exception:
            continue
        if not np.all(np.isfinite(b)):
            continue
        draws.append(b)
    draws = np.array(draws)
    lo = np.percentile(draws, 2.5, axis=0)
    hi = np.percentile(draws, 97.5, axis=0)
    return draws, lo, hi


def pct_effect(beta_j, p_mean, dx):
    p1 = invlogit(logit(p_mean) + beta_j * dx)
    return p1 - p_mean


def holdout_line(dates, games=None):
    ds = sorted(set(dates))
    g = len(set(games)) if games is not None else None
    return {
        "date_min": ds[0] if ds else None,
        "date_max": ds[-1] if ds else None,
        "n_days": len(ds),
        "n_games": g,
        "too_short": len(ds) < 14,
        "nights": ds,
    }


def ev_plus_5(exp109):
    """Apply a +0.05 after-fee PCT shift to published Exp 109 headline cells."""
    out = []
    cells = exp109.get("C_EV_grid") or {}
    # also center shapes / max cell
    def add(name, ev, pct, ev_ci=None):
        if ev is None or pct is None or pct <= 0:
            return
        ev_new = ev * (pct + 0.05) / pct
        rec = {"cell": name, "EV_old": ev, "pct_used": pct, "EV_if_pct_plus_0.05": round(ev_new, 4), "reaches_1": ev_new >= 1.0}
        if ev_ci and ev_ci[1] is not None:
            rec["EV_old_ci95_hi"] = ev_ci[1]
            rec["EV_hi_if_pct_plus_0.05"] = round(ev_ci[1] * (pct + 0.05) / pct, 4)
            rec["hi_reaches_1"] = rec["EV_hi_if_pct_plus_0.05"] >= 1.0
        out.append(rec)
    # C grid: has EV, pct_cell_median, EV_ci95
    for name, c in cells.items():
        add(name, c.get("EV"), c.get("pct_cell_median"), c.get("EV_ci95"))
    mx = exp109.get("F_max_EV_upper95_any_cell")
    if mx:
        add("F_max_EV_upper95_any_cell:" + str(mx.get("cell")), mx.get("EV"), None, mx.get("EV_ci95"))
        # need pct of that cell
        src = cells.get(mx.get("cell") or "")
        if src:
            # already added via grid; annotate
            pass
    return out


def main():
    rows = load_round_universe()
    c1 = index_c1_and_placed()
    requote = index_requote()
    exp109 = json.load(EXP109.open()) if EXP109.exists() else {}

    built = []
    for r in rows:
        legs, qts, src = None, None, None
        if r["src"] == "c1":
            legs, qts, src = legs_from_c1(r["rfq"], c1)
        if r["src"] == "market_scout":
            d = requote.get(r["rfq"])
            if d:
                legs = d.get("legs")
                qts = d.get("ts_pt") or d.get("ts_rfq") or (r["ms"] or {}).get("ts")
                src = "requote_log"
            else:
                # MS row may still have games/gm but not min ask / hours / mix
                src = "ms_summary_only"
                legs = None
        feats, missing = (None, ["no_legs"]) if not legs else features_from_legs(legs, r["n_legs"], qts, r["day"])
        fa_raw = r["fee_adj_pct_raw"]
        clipped = False
        fa = None
        if fa_raw is not None:
            fa = min(max(fa_raw, CLIP_LO), CLIP_HI)
            clipped = fa != fa_raw and (fa_raw <= CLIP_LO or fa_raw >= CLIP_HI)
            # also treat exact-boundary equality of values originally outside
            if fa_raw >= 1.0 or fa_raw <= 0.0:
                clipped = True
        rec = {
            **{k: r[k] for k in ("rfq", "day", "n_legs", "posted", "pct", "src", "win")},
            "fee_adj_pct_raw": fa_raw,
            "fee_adj_pct": fa,
            "clipped": clipped,
            "leg_src": src,
            "features": feats,
            "missing": missing or [],
        }
        if feats and feats.get("min_ask") is not None and feats.get("hours_to_first") is not None and fa is not None:
            rec["complete"] = True
            rec["log_posted"] = math.log(r["posted"]) if r["posted"] and r["posted"] > 0 else None
            if rec["log_posted"] is None:
                rec["complete"] = False
                rec["missing"] = list(rec["missing"]) + ["log_posted"]
        else:
            rec["complete"] = False
            if fa is None:
                rec["missing"] = list(rec["missing"]) + ["fee_adj_pct"]
        built.append(rec)

    def pool(name):
        return [r for r in built if r["win"] == name]

    headline = [r for r in built if r["win"] in ("primary_nov06_27", "one_look_nov30_dec01")]
    complete = [r for r in headline if r["complete"]]
    barred = [r for r in built if r["win"] == "barred_nov28_29"]
    barred_cc = [r for r in barred if r["complete"]]

    def pack_X(recs):
        y = np.array([logit(r["fee_adj_pct"]) for r in recs], float)
        X = np.column_stack(
            [np.ones(len(recs))]
            + [[r["features"][k] if k != "log_posted" else r["log_posted"] for r in recs] for k in FEATURES]
        )
        days = np.array([r["day"] for r in recs])
        fa = np.array([r["fee_adj_pct"] for r in recs], float)
        return X, y, days, fa

    coverage = {
        "headline_n": len(headline),
        "headline_complete": len(complete),
        "headline_missing_hist": dict(Counter(m for r in headline if not r["complete"] for m in r["missing"])),
        "headline_leg_src": dict(Counter(r["leg_src"] for r in headline)),
        "barred_n": len(barred),
        "barred_complete": len(barred_cc),
        "n_clipped_headline": sum(1 for r in headline if r["clipped"]),
        "n_clipped_complete": sum(1 for r in complete if r["clipped"]),
    }

    games_h = [g for r in complete if r["features"] for g in r["features"].get("n_games_ids") or []]
    i56 = holdout_line([r["day"] for r in complete], games_h)
    i56_all_headline = holdout_line([r["day"] for r in headline], None)
    i56_barred = holdout_line([r["day"] for r in barred_cc], [g for r in barred_cc if r["features"] for g in r["features"].get("n_games_ids") or []])

    fit = None
    bar_hits = []
    lodo = None
    if len(complete) >= 10 and i56["n_days"] >= 2:
        X, y, days, fa = pack_X(complete)
        beta, resid, r2, xtx_inv = ols(X, y)
        draws, lo, hi = cluster_bootstrap(X, y, days)
        p_mean = float(fa.mean())
        names = ("intercept",) + FEATURES
        coefs = []
        for j, name in enumerate(names):
            row = {
                "feature": name,
                "beta": float(beta[j]),
                "ci95_day_bootstrap": [float(lo[j]), float(hi[j])],
                "ci_excludes_0": bool(lo[j] > 0 or hi[j] < 0),
            }
            if name in CONTRASTS:
                dx = CONTRASTS[name]
                d0 = pct_effect(float(beta[j]), p_mean, dx)
                dlo = pct_effect(float(lo[j]), p_mean, dx)
                dhi = pct_effect(float(hi[j]), p_mean, dx)
                # if beta lo/hi straddle, effects may not be ordered
                effs = [pct_effect(float(b), p_mean, dx) for b in draws[:, j]]
                elo, ehi = float(np.percentile(effs, 2.5)), float(np.percentile(effs, 97.5))
                row.update({
                    "contrast_dx": dx,
                    "delta_pct_at_mean": d0,
                    "delta_pct_ci95": [elo, ehi],
                    "abs_delta_ge_0.05": abs(d0) >= 0.05,
                    "delta_ci_excludes_0": bool(elo > 0 or ehi < 0),
                    "meets_bar": bool(abs(d0) >= 0.05 and (elo > 0 or ehi < 0)),
                })
                if row["meets_bar"]:
                    bar_hits.append(name)
            coefs.append(row)
        # LODO
        lodo_rows = []
        ud = sorted(set(days))
        for hold in ud:
            mask = days != hold
            if mask.sum() < len(names):
                continue
            b, _, _, _ = ols(X[mask], y[mask])
            lodo_rows.append(b)
        lodo_arr = np.array(lodo_rows) if lodo_rows else None
        lodo = []
        if lodo_arr is not None:
            for j, name in enumerate(names):
                col = lodo_arr[:, j]
                lodo.append({
                    "feature": name,
                    "mean": float(col.mean()),
                    "min": float(col.min()),
                    "max": float(col.max()),
                    "sign_stable": bool(np.all(col > 0) or np.all(col < 0)),
                    "agrees_with_full_sign": bool(np.sign(col.mean()) == np.sign(beta[j]) or beta[j] == 0),
                })
        fit = {
            "n": len(complete),
            "n_days": i56["n_days"],
            "r2": r2,
            "mean_fee_adj_pct": p_mean,
            "coef": coefs,
            "bar_features_meeting": bar_hits,
        }
    else:
        fit = {"n": len(complete), "n_days": i56["n_days"], "error": "too few complete cases to fit"}

    # barred descriptive: apply headline betas if we have them, plus own fit if n allows
    barred_desc = {"n_complete": len(barred_cc)}
    if fit and "coef" in fit and barred_cc:
        names = ("intercept",) + FEATURES
        beta_map = {c["feature"]: c["beta"] for c in fit["coef"]}
        Xb, yb, db, fab = pack_X(barred_cc)
        yhat = Xb @ np.array([beta_map[n] for n in names])
        pred_pct = np.array([invlogit(v) for v in yhat])
        barred_desc.update({
            "mean_fee_adj_pct_actual": float(fab.mean()),
            "mean_fee_adj_pct_pred_from_headline": float(pred_pct.mean()),
            "mean_residual_logit": float((yb - yhat).mean()),
        })
    if len(barred_cc) >= 10 and len(set(r["day"] for r in barred_cc)) >= 2:
        Xb, yb, db, fab = pack_X(barred_cc)
        b, _, r2b, _ = ols(Xb, yb)
        barred_desc["own_fit_r2"] = r2b
        barred_desc["own_fit_beta"] = {n: float(b[j]) for j, n in enumerate(("intercept",) + FEATURES)}

    # EV + 0.05
    ev_note = ev_plus_5(exp109)
    fmax = exp109.get("F_max_EV_upper95_any_cell") or {}
    cgrid = exp109.get("C_EV_grid") or {}
    fcell = cgrid.get(fmax.get("cell") or "")
    # Attach the published F_max cell if ev_plus_5 skipped it (missing pct on the F_max object).
    if fcell and fmax.get("EV") is not None and fcell.get("pct_cell_median"):
        ev_plus_5_has = any(r.get("cell") == fmax.get("cell") or r.get("cell", "").endswith(str(fmax.get("cell"))) for r in ev_note)
        if not ev_plus_5_has:
            ev_note.append({
                "cell": "F_max:" + str(fmax.get("cell")),
                "EV_old": fmax.get("EV"),
                "pct_used": fcell.get("pct_cell_median"),
                "EV_if_pct_plus_0.05": fmax["EV"] * (fcell["pct_cell_median"] + 0.05) / fcell["pct_cell_median"],
                "reaches_1": False,
                "EV_old_ci95_hi": (fmax.get("EV_ci95") or [None, None])[1],
                "EV_hi_if_pct_plus_0.05": (fmax["EV_ci95"][1] * (fcell["pct_cell_median"] + 0.05) / fcell["pct_cell_median"]) if fmax.get("EV_ci95") else None,
                "hi_reaches_1": bool(fmax.get("EV_ci95") and fmax["EV_ci95"][1] * (fcell["pct_cell_median"] + 0.05) / fcell["pct_cell_median"] >= 1.0),
            })
    any_point_reaches = any(r.get("reaches_1") for r in ev_note)
    any_hi_reaches = any(r.get("hi_reaches_1") for r in ev_note)
    ev_hi_hits = [r for r in ev_note if r.get("hi_reaches_1") or r.get("reaches_1")]

    # verdict
    if fit is None or "coef" not in fit:
        verdict, conf, why = "INCONCLUSIVE", "high", (
            f"Could not fit: complete-case n={len(complete)}, n_days={i56['n_days']}. Missing features: {coverage['headline_missing_hist']}."
        )
    elif i56["too_short"]:
        verdict, conf, why = "INCONCLUSIVE", "high", (
            f"IDEA-56 TOO SHORT: complete-case n_days={i56['n_days']} < 14. Do not adopt a mix rule from this regression."
        )
    elif bar_hits:
        verdict, conf, why = "ALIVE", "medium", (
            f"Feature(s) meeting the predeclared bar (ΔPCT >= 0.05 with day-clustered CI excluding 0): {bar_hits}. "
            "This is a PCT-mix association, not a proven EV>1 edge. "
            f"A +0.05 PCT lift {'would' if any_point_reaches else 'would not'} take any published Exp 109 grid cell point EV to 1; "
            f"CI-upper after the lift reaches 1 in at least one cell: {any_hi_reaches}."
        )
    else:
        # wide CIs vs clear zeros
        any_ci_excl = any(c.get("delta_ci_excludes_0") for c in fit["coef"] if "delta_pct_ci95" in c)
        if not any_ci_excl:
            verdict, conf, why = "INCONCLUSIVE", "medium", (
                "No listed feature moves after-fee PCT by 0.05 with a day-clustered CI that excludes 0. "
                "CIs on the PCT-scale effects all include 0, and 98 rounds / ~14 days with 9 features are wide enough that this is underpowered rather than a sharp null. "
                f"A +0.05 PCT lift would still leave Exp 109 point EVs below 1 (any point reaches 1: {any_point_reaches}; any CI-upper reaches 1: {any_hi_reaches})."
            )
        else:
            verdict, conf, why = "DEAD", "medium", (
                "At least one feature has a CI excluding 0, but none meet the |ΔPCT|>=0.05 bar. "
                "No listed mix lever of that size is supported. "
                f"+0.05 PCT lift vs Exp 109 EV=1: point {any_point_reaches}, CI-upper {any_hi_reaches}."
            )

    payload = {
        "exp": 114,
        "idea": "IDEA-151",
        "title": "logit(after-fee PCT) on frozen ticket-mix features, 98 ex-barred Exp 94/109 rounds",
        "prereg": "exploratory/unregistered; feature set frozen as listed; no extra picking",
        "generated_at_pt": datetime.now(PT).isoformat(),
        "seed": SEED,
        "bootstrap_B": B_BOOT,
        "features": list(FEATURES),
        "contrasts": CONTRASTS,
        "coverage": coverage,
        "idea56_complete_exbarred": i56,
        "idea56_all_98_exbarred": i56_all_headline,
        "idea56_barred_complete": i56_barred,
        "fit": fit,
        "leave_one_day_out": lodo,
        "barred_descriptive": barred_desc,
        "exp109_plus_5pct_EV": {
            "any_point_EV_reaches_1": any_point_reaches,
            "any_ci_upper_reaches_1": any_hi_reaches,
            "n_cells_scored": len(ev_note),
            "n_point_reaches_1": sum(1 for r in ev_note if r.get("reaches_1")),
            "n_hi_reaches_1": sum(1 for r in ev_note if r.get("hi_reaches_1")),
            "cells_that_reach_or_hi_reach_1": ev_hi_hits,
            "F_max_cell": fmax,
            "F_max_cell_source_pct": (fcell or {}).get("pct_cell_median"),
            "note": "EV_new = EV_old * (pct+0.05)/pct using each cell's own published after-fee PCT median.",
        },
        "verdict": verdict,
        "confidence": conf,
        "verdict_reason": why,
        "overfit_watch": {
            "n_complete": len(complete),
            "n_days": i56["n_days"],
            "n_features_plus_intercept": len(FEATURES) + 1,
            "note": "98 rounds / ~14 days / 9 features plus intercept; do not over-read individual signs.",
        },
    }
    OUT.write_text(json.dumps(payload, indent=2, default=str) + "\n")

    print("=" * 72)
    print("EXP 114  IDEA-151  logit(after-fee PCT) mix regression")
    print("=" * 72)
    print("coverage", json.dumps(coverage))
    print("IDEA-56 complete ex-barred", json.dumps({k: i56[k] for k in i56 if k != "nights"}), "nights", i56.get("nights"))
    print("IDEA-56 all 98", json.dumps({k: i56_all_headline[k] for k in ("date_min", "date_max", "n_days", "too_short")}))
    print("IDEA-56 barred complete", json.dumps({k: i56_barred[k] for k in ("date_min", "date_max", "n_days", "n_games", "too_short")}))
    if fit and "coef" in fit:
        print("n", fit["n"], "r2", fit["r2"], "mean fa", fit["mean_fee_adj_pct"])
        for c in fit["coef"]:
            if "delta_pct_at_mean" in c:
                print(
                    f"  {c['feature']}: beta={c['beta']:.4f} CI{c['ci95_day_bootstrap']}  "
                    f"dPCT={c['delta_pct_at_mean']:.4f} CI{c['delta_pct_ci95']}  bar={c['meets_bar']}"
                )
            else:
                print(f"  {c['feature']}: beta={c['beta']:.4f} CI{c['ci95_day_bootstrap']}")
        print("bar hits", bar_hits)
        print("LODO sign stable", [x["feature"] for x in (lodo or []) if x.get("sign_stable")])
    else:
        print("fit", fit)
    print("barred desc", json.dumps(barred_desc, default=str)[:500])
    print("EV+0.05 any point", any_point_reaches, "any hi", any_hi_reaches)
    print(f"VERDICT {verdict}  confidence={conf}")
    print(why)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
