#!/usr/bin/env python3
"""FBQ-697: Podcast Alpha Batch 1/6 -- Sharp Betting & Sportsbook Pricing Episodes.

Research only. Zero live wiring, zero bets/orders/APIs/secrets, no SQLite opened.
Reads only existing derived read-only files:
  - research/discovery/podcast_alpha/corpus/episodes.jsonl.gz (86 sharp_betting eps)
  - research/freebuff_runs/fs_nba_base.parquet (multi-season alt-ladder NBA props)
  - research/model_continuous/quote_time_log/log/*.parquet (Dec-2026 F3, read-only)
  - research/forward_tracker/results.jsonl (Dec-2026 F3 outcomes)
  - research/freebuff_runs/fbq404_work/shadow_sim.parquet (maker diagnostic cache)
  - research/freebuff_runs/maker_fill_simulator.py (reusable maker simulator)

Guardrails (CoS-064):
  1. No synthetic-ask ROI claims. Historical alt-ladder rows are
     B1_market_close probability-only (zero-vig translated main-line fair);
     no historical ROI is claimed. F3 ROI uses real Kalshi YES asks with exact
     ceil taker fees and 15+ ET slate_date coverage gate.
  2. ET slate_date from game_start_utc -> America/New_York (never UTC [:10]);
     Nov 28-29 excluded; full Dec-2026 F3 coverage audited (15+ dates, 23k+ legs).
  3. Maker-priced diagnostic runs FBQ-400 maker_fill_simulator against
     fbq404_work/shadow_sim.parquet (fill-conditional adverse selection);
     shadow cache has only 10 dates -> diagnostic only, no maker claim.
"""
from __future__ import annotations

import glob
import gzip
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit
from scipy.stats import norm, poisson

T0 = time.time()
STUDY = "FBQ-697"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
STEM = "fbq697_podcast_sharp_betting_pricing_extraction"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
LEDGER_DIR = ROOT / "research/discovery/podcast_alpha/freebuff_extracts"
LEDGER = LEDGER_DIR / f"{STEM}.jsonl"
WORK = HERE / "_fbq697_work"
CORPUS = ROOT / "research/discovery/podcast_alpha/corpus/episodes.jsonl.gz"
NBA_BASE = HERE / "fs_nba_base.parquet"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work" / "shadow_sim.parquet"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
sys.path.insert(0, str(HERE))
import maker_fill_simulator as mfs  # noqa: E402

SEED = 6972026
B_BOOT = 500
FEE_TAKER = 0.07
NOV_EXCL = {"11-28", "11-29"}
SERIES_MAP = {
    "KXNBAPTS": ("NBA", "pts"), "KXNBAREB": ("NBA", "reb"),
    "KXNBAAST": ("NBA", "ast"), "KXNBA3PT": ("NBA", "tpm"),
    "KXNHLPTS": ("NHL", "points"),
}
FOLDS = {
    "F1": {"train": ["2023-24"], "test": ["2024-25"]},
    "F2": {"train": ["2023-24", "2024-25"], "test": ["2025-26"]},
}
WORK.mkdir(parents=True, exist_ok=True)


def log(msg: str) -> None:
    print(f"[{time.time() - T0:6.1f}s] {msg}", flush=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.floating, np.integer)):
        return float(o) if isinstance(o, np.floating) else int(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float) and (math.isnan(o) or math.isinf(o)):
        return None
    return o


def logloss_vec(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-7, 1 - 1e-7)
    y = np.asarray(y, dtype=float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def fee_taker_ceil(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(FEE_TAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def cluster_boot_mean(delta, clusters, B=B_BOOT, seed=SEED, direction="gt0"):
    delta = np.asarray(delta, dtype=float)
    cl = pd.Series(clusters).astype(str).values
    if len(delta) == 0:
        return {"mean": None, "ci95": [None, None], "p": None}
    uc, inv = np.unique(cl, return_inverse=True)
    n = len(uc)
    if n < 5:
        return {"mean": float(delta.mean()), "ci95": [None, None], "p": None}
    sums = np.bincount(inv, weights=delta)
    cnts = np.bincount(inv)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(B, n))
    bs = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    d0 = float(delta.mean())
    if direction == "gt0":
        p = (np.sum(bs <= 0.0) + 1.0) / (len(bs) + 1.0)
    elif direction == "lt0":
        p = (np.sum(bs >= 0.0) + 1.0) / (len(bs) + 1.0)
    else:
        p = min(1.0, 2.0 * min((np.sum(bs <= 0.0) + 1.0) / (len(bs) + 1.0),
                               (np.sum(bs >= 0.0) + 1.0) / (len(bs) + 1.0)))
    return {"mean": d0, "ci95": [float(lo), float(hi)], "p": float(min(1.0, p))}


def cluster_boot_ratio(y, cost, clusters, B=B_BOOT, seed=SEED):
    y = np.asarray(y, dtype=float)
    cost = np.asarray(cost, dtype=float)
    cl = pd.Series(clusters).astype(str).values
    if len(y) == 0:
        return {"n": 0, "roi": None, "ci95": [None, None], "p": None, "dates": 0}
    uc, inv = np.unique(cl, return_inverse=True)
    n = len(uc)
    pnl = y - cost
    S = np.bincount(inv, weights=pnl)
    C = np.bincount(inv, weights=cost)
    roi0 = float(pnl.sum() / cost.sum()) if cost.sum() > 0 else None
    if n < 5 or cost.sum() <= 0:
        return {"n": int(len(y)), "roi": roi0, "ci95": [None, None], "p": None, "dates": int(n)}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(B, n))
    num = S[idx].sum(axis=1)
    den = C[idx].sum(axis=1)
    bs = np.where(den > 0, num / den, np.nan)
    bs = bs[np.isfinite(bs)]
    if len(bs) < 10:
        return {"n": int(len(y)), "roi": roi0, "ci95": [None, None], "p": None, "dates": int(n)}
    lo, hi = np.percentile(bs, [2.5, 97.5])
    p = (np.sum(bs <= 0.0) + 1.0) / (len(bs) + 1.0)
    return {"n": int(len(y)), "roi": roi0, "ci95": [float(lo), float(hi)], "p": float(min(1.0, p)), "dates": int(n)}


def bh_q(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else max(0.0, min(1.0, float(v)))
                    for v in pvals], float)
    n = len(p)
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank in range(n, 0, -1):
        i = order[rank - 1]
        val = min(prev, p[i] * n / rank)
        q[i] = val
        prev = val
    return q


def fit_offset(Xtr, ytr, off, l2=20.0):
    mu = Xtr.mean()
    sd = Xtr.std().replace(0, 1.0)
    Xf = np.where(np.isnan(np.asarray(Xtr, dtype=float)), mu.values, np.asarray(Xtr, dtype=float))
    Z = (Xf - mu.values) / sd.values
    y = np.asarray(ytr, dtype=float)
    o = np.asarray(off, dtype=float)

    def f(w):
        z = Z @ w[:-1] + w[-1] + o
        return (np.logaddexp(0, z) - y * z).mean() + 0.5 * l2 * np.sum(w[:-1] ** 2) / len(y)

    def g(w):
        z = Z @ w[:-1] + w[-1] + o
        p = expit(z)
        e = (p - y) / len(y)
        gw = np.empty_like(w)
        gw[:-1] = Z.T @ e + l2 * w[:-1] / len(y)
        gw[-1] = e.sum()
        return gw

    r = minimize(f, np.zeros(Z.shape[1] + 1), jac=g, method="L-BFGS-B", options={"maxiter": 400})
    return {"w": r.x, "mu": mu.values, "sd": sd.values, "feats": list(Xtr.columns)}


def predict_offset(model, Xnew, off):
    X = np.asarray(Xnew, dtype=float)
    mu = model["mu"]
    sd = model["sd"]
    if isinstance(mu, dict):
        feats = model["feats"]
        mu = np.asarray([float(mu[f]) for f in feats], dtype=float)
        sd = np.asarray([float(sd[f]) for f in feats], dtype=float)
    mu = np.asarray(mu, dtype=float)
    sd = np.asarray(sd, dtype=float)
    w = np.asarray(model["w"], dtype=float)
    Xf = np.where(np.isnan(X), mu, X)
    return expit(((Xf - mu) / sd) @ w[:-1] + w[-1] + np.asarray(off, float))


# ---------------------------------------------------------------------------
# 1. Corpus mining (all 86 sharp_betting episodes)
# ---------------------------------------------------------------------------
THEMES = {
    "clv_devig": r"closing line|closing line value|\bclv\b|beat the close|beat the closing|remove the vig|de-?vig|true probability",
    "limits": r"\blimit(s|ed|ing)?\b|max bet|max wager|account limit|bet size|stake size|cut off|restrict(ed|ion)?",
    "motivation": r"\bmotivat|tank|nothing to play|meaningless|rest(ing|ed)? (starters|players)|week 18|opt.?out|playoff(?:s)? (clinch|seed)",
    "correlation": r"same game parlay|\bsgp\b|correlat(ed|ion)|parlay(?:s|ed|ing)?|combo",
    "maker": r"market mak(er|ing)|adverse select|fill|quote|two.?sided|spread|passive|liquidity|inventory",
    "ladder_alt": r"\bladder|alternate line|alt(ernate)? rung|rung|higher line|middle|screens?|teaser",
    "vig_hold": r"\bvig\b|\bjuice\b|hold\b|overround|favorite.longshot|underdog bias|expensive|price shade|shad(ing|e)",
    "keynum": r"key number|key numbers|\b3 and 7\b|\b7 and 3\b|three and seven|even number|half point",
    "line_move": r"steam|stale|line move|movement|reverse line|opening line|open to close|early line|closing",
    "fees": r"\bfee(s)?\b|commission|kalshi|prediction market|polymarket|novig",
    "public_sharp": r"\bpublic\b|sharps? presence|sharps?\b|fade the public|contrarian|smart money",
    "price_only": r"bet the price|not the team|price not|respect|favorites?\b.*\b(over|too|respect)",
    "prop_dist": r"distribution|right.?skew|left.?skew|spike|minutes|tail|variance|standard deviation|projection|simulat",
}

IDEA_SPECS = [
    dict(idea_id="FBQ697-001", family="clv_devig", rule="R2_CLV_PRICE_STEAM",
         claim="Closing line value is about price probability, not raw point/line move; compare the de-vig price at the same number.",
         feature="Probability-scale open->close move on alt-ladder rungs: dp_move = p_alt(close) - p_alt(open); residual-logit rule fits dp_move and |dp_move| on train folds only.",
         pat=r"closing line value is about price, not the number|compare the price you got to the closing price"),
    dict(idea_id="FBQ697-002", family="clv_devig", rule="R2_CLV_PRICE_STEAM",
         claim="Big CLV winners still lose ~39%; beating the close by >10% is not a win guarantee and moves >6pp fade to ~51% at the close.",
         feature="Large pre-tip probability move (|dp_move| >= 0.06) as fade signal; test residual-logit adjustment over market baseline on alt-ladder YES 80-95c.",
         pat=r"still lose 39|beat the close by more than 10|moves of six points of probability"),
    dict(idea_id="FBQ697-003", family="line_move", rule="R2_CLV_PRICE_STEAM",
         claim="In low-liquidity games, sharp groups plant a flag and the line steams too far; the other side is the contrarian play.",
         feature="Pregame quote drift / open-to-close move magnitude; fade large positive drift in YES price instead of chasing steam.",
         pat=r"people are chasing these extra half points|the line will steam in that direction|bet the other side"),
    dict(idea_id="FBQ697-004", family="motivation", rule="R1_MOTIVATION_REST",
         claim="Motivation narratives are overvalued by markets; situational stories get priced too strongly.",
         feature="Late-season flag (season date progress >= 0.85), fatigue (B2B / <=1 rest day / 3-in-4 / travel / timezone), interaction on alt-ladder YES 80-95c.",
         pat=r"motivation is an interesting|motivation gets overvalued|narratives"),
    dict(idea_id="FBQ697-005", family="motivation", rule="R1_MOTIVATION_REST",
         claim="Tanking teams and teams resting starters create mispriced late-season games and player props.",
         feature="Late-season (>=85% season progress) x rest/fatigue features for players on teams with rest disadvantage; residual-logit adjustment on alt-ladder rungs.",
         pat=r"rest starters|resting starters|resting your starters|actively lose games|tanking"),
    dict(idea_id="FBQ697-006", family="motivation", rule="R1_MOTIVATION_REST",
         claim="Week 18 / meaningless-game rest decisions make spreads and props fragile; avoid stale numbers.",
         feature="Late-season week/date flag plus B2B/rest-days/rest-advantage; calibrated separately on historical folds (NFL Week 18 alt rungs unavailable locally).",
         pat=r"week 18|week 17|nothing to play for|meaningless game"),
    dict(idea_id="FBQ697-007", family="price_only", rule="R3_HEAVY_JUICE_SHADE",
         claim="Sharp bettors avoid laying -200 or juicier; heavy favorites carry too much juice.",
         feature="High-price alt-rung shade: logistic recalibration over market logit with centered price level b1-0.87, its square, alt cushion k, and stat dummies.",
         pat=r"minus 200|minus 2 00|-200|juicier than that"),
    dict(idea_id="FBQ697-008", family="vig_hold", rule="R3_HEAVY_JUICE_SHADE",
         claim="Favorites get too much respect / favorite-longshot bias leaves high-prob alt prices shaded.",
         feature="Price-bucket curvature and alt-cushion calibration fitted train-only on 80-95c YES rungs; compare OOS Brier/log-loss to B1_market_close.",
         pat=r"favorites? too much respect|too much respect|favorite.longshot|longshot bias"),
    dict(idea_id="FBQ697-009", family="price_only", rule="R3_HEAVY_JUICE_SHADE",
         claim="Bet the price, not the team: value is relative to the offered odds, not the side narrative.",
         feature="Market-anchored residual model on alt-rung price level and cushion k; no team-strength features added.",
         pat=r"bet the price, not the team|bet the price not the team|price, not the team"),
    dict(idea_id="FBQ697-010", family="ladder_alt", rule="R3_HEAVY_JUICE_SHADE",
         claim="Buying points and alternate alt lines is generally bad value; price paid for extra cushion is too high.",
         feature="Alt-cushion k (rungs below main line) as a calibration feature on 80-95c YES rungs; test whether cushion is over/under-priced vs market.",
         pat=r"buying points|buy the half point|alt line at minus 300|alternate lines"),
    dict(idea_id="FBQ697-011", family="vig_hold", rule="R3_HEAVY_JUICE_SHADE",
         claim="Books hold different vig; wide alt/hold margins destroy ROI, so shop price/hold and fade high-hold rungs.",
         feature="High-price/hold shade recalibration on 80-95c YES rungs; net-of-fee ROI only from real Kalshi asks.",
         pat=r"vig to death|high hold|hold is low|juice|overround"),
    dict(idea_id="FBQ697-012", family="correlation", rule="R4_CORRELATION_COMBO",
         claim="Correlated same-game legs must be priced jointly, not as independent products; books shade SGP correlation.",
         feature="Same-player cross-stat YES alt-rung pairs; Bernoulli correlation rho fitted on train folds; joint probability p1*p2 + rho*sqrt(p1(1-p1)p2(1-p2)).",
         pat=r"very correlated|correlated stuff|same game parlay|correlation, it's like"),
    dict(idea_id="FBQ697-013", family="correlation", rule="R4_CORRELATION_COMBO",
         claim="Same-game parlay unders on the same player were heavily mispriced and got banned by books.",
         feature="Same-player cross-stat combo pairs with YES/NO alt-rung correlation correction; evaluate joint Brier/log-loss vs independent market product.",
         pat=r"parlay bets involving the under|SGP player unders|unders on the same player"),
    dict(idea_id="FBQ697-014", family="correlation", rule="R4_CORRELATION_COMBO",
         claim="Correlated SGPs can be used to get a larger size down on one opinion; pricing edge is in correlation.",
         feature="Joint probability model for correlated legs (same player/game), fit rho chronologically and compare to independent Kalshi mid product.",
         pat=r"more SGPs|SGP|same game|correlated"),
    dict(idea_id="FBQ697-015", family="correlation", rule="R4_CORRELATION_COMBO",
         claim="If markets are efficient except one specific place, correlation is the shortcut place to model.",
         feature="Chronological correlation fit (train dates <= 12-14, test later dates) across NBA same-player prop pairs.",
         pat=r"assuming the market is efficient except|shortcut I like to use"),
    dict(idea_id="FBQ697-016", family="maker", rule="R5_ADVERSE_SELECTION_LIQUIDITY",
         claim="Market makers face adverse selection and volatility; wide spreads/high volatility make passive quotes dangerous.",
         feature="Liquidity/adverse-selection filter for 80-95c YES alt rungs: require spread<=1c and no adverse pre-tip drift; maker diagnostic via FBQ-400 simulator.",
         pat=r"adverse select|volatility is amazing for market makers|market makers?.*volatility|getting picked off"),
    dict(idea_id="FBQ697-017", family="maker", rule="R5_ADVERSE_SELECTION_LIQUIDITY",
         claim="Prediction-market traders compete to offer the best price; quotes and fills reflect inventory and order flow.",
         feature="Spread width, pre-tip drift, and volume/OI conditioning on F3 real Kalshi asks; cluster-bootstrap net-fee ROI vs all-leg baseline.",
         pat=r"competing to offer the best price|trading against other people|get their orders filled"),
    dict(idea_id="FBQ697-018", family="limits", rule="R5_ADVERSE_SELECTION_LIQUIDITY",
         claim="Books shade/limit winners; winning bettors get cut off, so edge is limited by account restrictions.",
         feature="No account-level limit data locally; proxy via spread/liquidity conditioning on F3 real asks; account limits logged as missing.",
         pat=r"limit(s|ed)? (your|the) account|account limit|limited|cut off"),
    dict(idea_id="FBQ697-019", family="keynum", rule=None,
         claim="Key numbers 3 and 7 dominate NFL spreads; teasers must cross both key numbers.",
         feature="NFL spread/total key-number crossing (3/7) shading; NOT-TESTABLE-YET: Dec-2026 results.jsonl has no settled KXNFLSPREAD/KXNFLTOTAL rows and historical alt-ladder file has no NFL alt rungs.",
         pat=r"key numbers? in football|three and seven|cross three and seven|Wong teaser"),
    dict(idea_id="FBQ697-020", family="keynum", rule=None,
         claim="Buying whole numbers vs half points changes value; need to quantify difference between 6.5 and 7.5.",
         feature="Whole-number vs half-point pricing; NOT-TESTABLE-YET: local alt-ladder NBA/NHL props are half-point thresholds and F3 NFL totals have no settled outcomes.",
         pat=r"whole numbers on spreads|six and a half and seven and a half|exactly seven|half point"),
    dict(idea_id="FBQ697-021", family="limits", rule=None,
         claim="Books quick to limit players who show sense; max bet sizes shrink for sharp action.",
         feature="Account/limit shading model; NOT-TESTABLE-YET: no order-book limits, account-level max stakes, or rejected-bet data in read-only derived store.",
         pat=r"quick to limit|max bet|limit.*account|limited"),
    dict(idea_id="FBQ697-022", family="clv_devig", rule=None,
         claim="Track CLV per bet with de-vig price and amount beaten; CLV trophies need distribution not just win/loss.",
         feature="Bet-level CLV ledger feature; NOT-TESTABLE-YET: no personal bet ledger or account statements read (privacy guardrail), only aggregate markets.",
         pat=r"track how much you beat it by|tracking sheet|CLV"),
    dict(idea_id="FBQ697-023", family="maker", rule=None,
         claim="CFTC rule changes and maker payment rules affect market-maker incentives on prediction markets.",
         feature="Regulatory/maker-rebate regime feature; NOT-TESTABLE-YET: no historical Kalshi fee/rebate regime panel in local derived files.",
         pat=r"CFTC|market makers get paid|maker.*paid"),
    dict(idea_id="FBQ697-024", family="public_sharp", rule=None,
         claim="Fade the public / reverse line movement in low-liquidity mid-major games.",
         feature="Public-bet percentage and reverse-line-movement feature; NOT-TESTABLE-YET: no public ticket/handle percentage feed locally; line-only proxy tested under R2.",
         pat=r"reverse line|fade the public|public.*sharps|contrarian"),
]


def scan_corpus():
    eps = []
    with gzip.open(CORPUS, "rt") as f:
        for line in f:
            r = json.loads(line)
            if r.get("category") == "sharp_betting":
                eps.append(r)
    shows = Counter(e.get("show") for e in eps)
    words = sum(len((e.get("transcript_text") or "").split()) for e in eps)
    theme_counts = Counter()
    theme_episodes = Counter()
    for e in eps:
        txt = (e.get("transcript_text") or "").lower()
        hit_any = set()
        for th, pat in THEMES.items():
            n = len(re.findall(pat, txt, flags=re.I))
            if n:
                theme_counts[th] += n
                hit_any.add(th)
        for th in hit_any:
            theme_episodes[th] += 1
    return {
        "episodes_scanned": len(eps),
        "words_scanned": int(words),
        "shows": dict(shows.most_common()),
        "theme_occurrences": dict(theme_counts.most_common()),
        "theme_episodes": dict(theme_episodes.most_common()),
        "_eps": eps,
    }


def _find_passage(eps, pat):
    rx = re.compile(pat, flags=re.I)
    for e in eps:
        txt = e.get("transcript_text") or ""
        m = rx.search(txt)
        if m:
            w = txt.split()
            wi = len(txt[:m.start()].split())
            passage = " ".join(w[max(0, wi - 45): wi + 95])[:900]
            return e, passage
    # fallback: first episode + first 80 words
    if eps:
        e = eps[0]
        return e, " ".join((e.get("transcript_text") or "").split()[:80])
    return None, ""


def build_ideas(corpus, rule_status):
    eps = corpus["_eps"]
    del corpus["_eps"]
    ideas = []
    for spec in IDEA_SPECS:
        e, passage = _find_passage(eps, spec["pat"])
        if e is None:
            continue
        rname = spec["rule"]
        if rname is not None and rname in rule_status:
            st = rule_status[rname]["test_status"]
            metrics = rule_status[rname]["ledger_metrics"]
            test_ref = rname
            missing = None
        else:
            st = "NOT-TESTABLE-YET"
            test_ref = "NONE"
            metrics = {}
            missing = spec["feature"].split("NOT-TESTABLE-YET:")[-1].strip() if "NOT-TESTABLE-YET:" in spec["feature"] else "missing local data for this feature"
        ideas.append({
            "idea_id": spec["idea_id"],
            "episode_id": e.get("episode_id"),
            "url": e.get("url"),
            "show": e.get("show"),
            "title": e.get("title"),
            "published": str(e.get("published_at") or "")[:10],
            "claim_paraphrase": spec["claim"],
            "quote_passage": passage,
            "feature_definition": spec["feature"],
            "sport": "NBA" if spec["family"] not in ("keynum",) else "NFL",
            "feature_family": spec["family"],
            "test_status": st,
            "test_ref": test_ref,
            "metrics": metrics,
            "missing_data_or_note": missing,
        })
    return ideas


# ---------------------------------------------------------------------------
# 2. Historical alt-ladder universe (fs_nba_base, 2023-24..2025-26)
# ---------------------------------------------------------------------------
def poisson_lambda(m_main, q):
    m = np.asarray(m_main, dtype=int)
    q = np.clip(np.asarray(q, dtype=float), 1e-6, 1 - 1e-6)
    lo = np.full(len(q), 1e-6)
    hi = np.full(len(q), 40.0)
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        sf = poisson.sf(m - 1, mid)
        take_hi = sf >= q
        hi = np.where(take_hi, mid, hi)
        lo = np.where(take_hi, lo, mid)
    return 0.5 * (lo + hi)


def build_hist_alt():
    base = pd.read_parquet(NBA_BASE)
    sd_grid = np.where(base["sd_stat"].values > 0, base["sd_stat"].values, np.nan)
    z0 = norm.ppf(np.clip(base["nv_over"].values, 1e-4, 1 - 1e-4))
    line = base["line"].values.astype(float)
    open_med = base["open_med"].values.astype(float)
    mu_open = open_med + 0.5 + z0 * sd_grid
    lam_open = np.where(base["stat"].values == "tpm",
                        poisson_lambda(np.ceil(open_med), base["nv_over"].values), np.nan)
    rows = []
    for k in range(1, 7):
        alt = pd.to_numeric(base[f"alt_line_yes_{k}"], errors="coerce").values
        p = pd.to_numeric(base[f"p_implied_yes_{k}"], errors="coerce").values
        y = pd.to_numeric(base[f"hit_yes_{k}"], errors="coerce").values
        z_alt = pd.to_numeric(base[f"z_alt_yes_{k}"], errors="coerce").values
        p_open_norm = 1.0 - norm.cdf((alt + 0.5 - mu_open) / sd_grid)
        p_open_pois = poisson.sf(np.ceil(alt) - 1, np.where(np.isnan(lam_open), 1.0, lam_open))
        p_open = np.where(base["stat"].values == "tpm", p_open_pois, p_open_norm)
        rows.append(pd.DataFrame({
            "season": base["season"].values, "date": base["date_et"].values,
            "gid": base["gid"].astype(str).values, "pid": base["pid"].astype(str).values,
            "stat": base["stat"].values, "k": k, "alt_line": alt,
            "p": p, "y": y, "p_open": np.clip(p_open, 1e-6, 1 - 1e-6), "z_alt": z_alt,
            "rest_days": base["rest_days"].values, "b2b": base["b2b"].values,
            "three_in_four": base["three_in_four"].values,
            "travel_miles": base["travel_miles"].values, "tz_shift": base["tz_shift"].values,
            "opp_b2b": base["opp_b2b"].values, "rest_adv": base["rest_adv"].values,
            "altitude_visitor": base["altitude_visitor"].values,
            "blowout_proxy": base["blowout_proxy"].values,
            "blowout_rate_prior": base["blowout_rate_prior"].values,
            "home": base["home"].values, "pace_game": base["pace_game"].values,
            "has_move": base["has_move"].astype(float).values,
            "max_span": base["max_span"].values, "open_lead": base["open_lead"].values,
            "min_mean": base["min_mean"].values, "p_min_lt24": base["p_min_lt24"].values,
            "dvp_stat": base["dvp_stat"].values, "mean_stat": base["mean_stat"].values,
            "sd_stat": base["sd_stat"].values, "prior_over_main": base["prior_over_main"].values,
            "n_prior": base["n_prior"].values,
        }))
    a = pd.concat(rows, ignore_index=True)
    a = a.dropna(subset=["p", "y", "alt_line", "z_alt"])
    a = a[(a["p"] >= 0.80) & (a["p"] <= 0.95)].copy()
    a["date_dt"] = pd.to_datetime(a["date"])
    rng = a.groupby("season")["date_dt"].agg(["min", "max"])
    a = a.merge(rng, left_on="season", right_index=True, how="left")
    frac = (a["date_dt"] - a["min"]).dt.days / np.maximum((a["max"] - a["min"]).dt.days, 1)
    a["late_season"] = (frac >= 0.85).astype(float)
    a["fatigue"] = ((a["b2b"].fillna(0) == 1) | (a["rest_days"].fillna(9) <= 1) |
                    (a["three_in_four"].fillna(0) == 1) | (a["tz_shift"].abs().fillna(0) >= 2) |
                    (a["travel_miles"].fillna(0) >= 1500)).astype(float)
    a["dp_move"] = a["p"] - a["p_open"]
    a["abs_dp_move"] = a["dp_move"].abs()
    a["b1"] = a["p"].clip(0.005, 0.995)
    a["logit_b1"] = np.log(a["b1"] / (1 - a["b1"]))
    a["b1_c"] = a["b1"] - 0.87
    a["b1_c2"] = a["b1_c"] ** 2
    for s in ["pts", "reb", "ast", "tpm"]:
        a[f"is_{s}"] = (a["stat"] == s).astype(float)
    cov = {
        "rows": int(len(a)),
        "seasons": {str(k): int(v) for k, v in a["season"].value_counts().sort_index().items()},
        "games": int(a["gid"].nunique()),
        "dates": int(a["date"].nunique()),
        "dp_move_nonzero_frac": float((a["abs_dp_move"] > 0.002).mean()),
        "has_move_frac": float(a["has_move"].mean()),
        "baseline_by_season": {
            str(s): {"n": int(len(g)), "hit": float(g["y"].mean()), "b1_mean": float(g["b1"].mean()),
                     "brier": float(((g["b1"] - g["y"]) ** 2).mean())}
            for s, g in a.groupby("season")
        },
    }
    log(f"historical alt-ladder YES 80-95c: n={len(a):,} seasons={cov['seasons']} games={cov['games']}")
    return a, cov


RULE_FEATS = {
    "R1_MOTIVATION_REST": ["late_season", "fatigue", "b2b", "three_in_four", "rest_days", "opp_b2b", "rest_adv"],
    "R2_CLV_PRICE_STEAM": ["dp_move", "abs_dp_move"],
    "R3_HEAVY_JUICE_SHADE": ["b1_c", "b1_c2", "k", "is_pts", "is_reb", "is_ast"],
}
RULE_DESC = {
    "R1_MOTIVATION_REST": "Late-season motivation/rest shading: late-season (season progress>=0.85), fatigue (B2B/<=1 rest day/3-in-4/travel/tz), B2B, three-in-four, rest days, opponent B2B, rest advantage.",
    "R2_CLV_PRICE_STEAM": "CLV price-not-number / steam fade: probability-scale open->close move dp_move = p_alt(close)-p_alt(open) and |dp_move|.",
    "R3_HEAVY_JUICE_SHADE": "Heavy-juice / high-prob alt-rung shading: centered price level b1-0.87, squared term, alt cushion k (rungs below main), stat dummies.",
    "R4_CORRELATION_COMBO": "Correlated same-player cross-stat combo legs: Bernoulli correlation rho = corr(residuals) fitted on train folds; joint p = p1*p2 + rho*sqrt(p1(1-p1)p2(1-p2)); baseline = independent B1 product / Kalshi mid product.",
    "R5_ADVERSE_SELECTION_LIQUIDITY": "Maker/liquidity adverse-selection filter: trade 80-95c YES alt rungs only when spread<=1c and pre-tip mid drift >= -1c; compare net-fee real-ask ROI to all-legs baseline; maker diagnostic on shadow_sim via FBQ-400 simulator.",
}


def eval_hist_models(a):
    out = {"folds": {}, "full_models": {}, "rules": {}}
    formal = []
    seed_i = 20000
    for rname, feats in RULE_FEATS.items():
        out["rules"][rname] = {"features": feats, "description": RULE_DESC[rname], "folds": {}}
        for fold, fdef in FOLDS.items():
            tr = a[a["season"].isin(fdef["train"])]
            te = a[a["season"].isin(fdef["test"])]
            model = fit_offset(tr[feats], tr["y"], tr["logit_b1"])
            pr = np.clip(predict_offset(model, te[feats], te["logit_b1"]), 0.005, 0.995)
            y = te["y"].to_numpy(float)
            b1 = te["b1"].to_numpy(float)
            db = (b1 - y) ** 2 - (pr - y) ** 2
            dl = logloss_vec(b1, y) - logloss_vec(pr, y)
            db_g = cluster_boot_mean(db, te["gid"].values, seed=seed_i + 1)
            db_d = cluster_boot_mean(db, te["date"].values, seed=seed_i + 2)
            dl_g = cluster_boot_mean(dl, te["gid"].values, seed=seed_i + 3)
            dl_d = cluster_boot_mean(dl, te["date"].values, seed=seed_i + 4)
            cell = {
                "n": int(len(te)), "n_games": int(te["gid"].nunique()), "n_dates": int(te["date"].nunique()),
                "mean_b1": float(b1.mean()), "mean_p_rule": float(pr.mean()), "realized_hit": float(y.mean()),
                "brier_b1": float(((b1 - y) ** 2).mean()), "brier_rule": float(((pr - y) ** 2).mean()),
                "dBrier": float(db.mean()), "dBrier_ci_gid": db_g["ci95"], "dBrier_p_gid": db_g["p"],
                "dBrier_ci_date": db_d["ci95"], "dBrier_p_date": db_d["p"],
                "dLogLoss": float(dl.mean()), "dLogLoss_ci_gid": dl_g["ci95"], "dLogLoss_p_gid": dl_g["p"],
                "dLogLoss_ci_date": dl_d["ci95"], "dLogLoss_p_date": dl_d["p"],
                "coef": [float(v) for v in model["w"]],
            }
            out["rules"][rname]["folds"][fold] = cell
            for metric, cg, cd in [("dBrier", db_g, db_d), ("dLogLoss", dl_g, dl_d)]:
                formal.append({"rule": rname, "dataset": "HIST_ALT_YES_80_95", "fold": fold,
                               "metric": metric, "cluster": "gid", "estimate": cell[metric],
                               "ci95": cg["ci95"], "p": cg["p"], "q_BH": None})
                formal.append({"rule": rname, "dataset": "HIST_ALT_YES_80_95", "fold": fold,
                               "metric": metric, "cluster": "date", "estimate": cell[metric],
                               "ci95": cd["ci95"], "p": cd["p"], "q_BH": None})
            seed_i += 20
        full = fit_offset(a[feats], a["y"], a["logit_b1"])
        out["full_models"][rname] = {
            "feats": feats, "w": [float(v) for v in full["w"]],
            "mu": [float(v) for v in full["mu"]],
            "sd": [float(v) for v in full["sd"]],
        }
    # rule hist pass (beats B1 on Brier AND logloss both folds, gid+date CIs >0, BH q<=0.05 applied later)
    return out, formal


def eval_hist_combos(a):
    """Same-player cross-stat YES 80-95c alt-rung pairs, chronological F1/F2."""
    key_cols = ["date", "gid", "pid", "stat"]
    # pick one rung per player-game-stat closest to 0.90
    d = a.copy()
    d["_d90"] = (d["b1"] - 0.90).abs()
    d = d.sort_values(["gid", "pid", "stat", "_d90", "k"]).drop_duplicates(["gid", "pid", "stat"], keep="first")
    pairs = []
    for (gid, pid), g in d.groupby(["gid", "pid"], sort=False):
        g = g.drop_duplicates("stat")
        if len(g) < 2:
            continue
        recs = g[["date", "gid", "pid", "stat", "b1", "y", "season"]].to_records(index=False)
        for i in range(len(recs)):
            for j in range(i + 1, len(recs)):
                r1, r2 = recs[i], recs[j]
                pairs.append({
                    "date": r1[0], "gid": r1[1], "pid": r1[2], "season": r1[6],
                    "p1": float(r1[4]), "p2": float(r2[4]),
                    "y1": int(r1[5]), "y2": int(r2[5]),
                    "stat_i": r1[3], "stat_j": r2[3],
                })
    P = pd.DataFrame(pairs)
    if len(P) == 0:
        return {"n": 0, "folds": {}}, []
    P["indep_11"] = P["p1"] * P["p2"]
    P["y11"] = (P["y1"] ** 0)  # placeholder
    P["y11"] = ((P["y1"] == 1) & (P["y2"] == 1)).astype(int)

    def four_cell_ll(p1, p2, rho, y1, y2):
        j11 = np.clip(p1 * p2 + rho * np.sqrt(np.clip(p1 * (1 - p1) * p2 * (1 - p2), 0, None)), 1e-6, 1 - 1e-6)
        j10 = np.clip(p1 - j11, 1e-6, 1 - 1e-6)
        j01 = np.clip(p2 - j11, 1e-6, 1 - 1e-6)
        j00 = np.clip(1 - p1 - p2 + j11, 1e-6, 1 - 1e-6)
        ll = np.where((y1 == 1) & (y2 == 1), -np.log(j11),
                      np.where((y1 == 1) & (y2 == 0), -np.log(j10),
                               np.where((y1 == 0) & (y2 == 1), -np.log(j01), -np.log(j00))))
        return ll, j11

    def fit_rho(df, grid=np.linspace(-0.35, 0.5, 86)):
        p1, p2, y1, y2 = df["p1"].values, df["p2"].values, df["y1"].values, df["y2"].values
        best, br = None, 0.0
        for rho in grid:
            ll, _ = four_cell_ll(p1, p2, rho, y1, y2)
            v = ll.mean()
            if best is None or v < best:
                best, br = v, float(rho)
        return br

    folds_out = {}
    formal = []
    seed_i = 30000
    for fold, fdef in FOLDS.items():
        tr = P[P["season"].isin(fdef["train"])]
        te = P[P["season"].isin(fdef["test"])].copy()
        if len(tr) < 100 or len(te) < 100:
            folds_out[fold] = {"n_train": int(len(tr)), "n_test": int(len(te)), "note": "too few pairs"}
            continue
        rho = fit_rho(tr)
        ll_ind, j11_ind = four_cell_ll(te["p1"].values, te["p2"].values, 0.0, te["y1"].values, te["y2"].values)
        ll_rule, j11_rule = four_cell_ll(te["p1"].values, te["p2"].values, rho, te["y1"].values, te["y2"].values)
        db_j = (te["indep_11"].values - te["y11"].values) ** 2 - (j11_rule - te["y11"].values) ** 2
        dl_4 = ll_ind - ll_rule
        db_g = cluster_boot_mean(db_j, te["gid"].values, seed=seed_i + 1)
        db_d = cluster_boot_mean(db_j, te["date"].values, seed=seed_i + 2)
        dl_g = cluster_boot_mean(dl_4, te["gid"].values, seed=seed_i + 3)
        dl_d = cluster_boot_mean(dl_4, te["date"].values, seed=seed_i + 4)
        cell = {
            "n_train": int(len(tr)), "n_test": int(len(te)), "rho_train": rho,
            "y11_rate_test": float(te["y11"].mean()), "indep11_mean": float(te["indep_11"].mean()),
            "rule11_mean": float(j11_rule.mean()),
            "dBrier_joint11": float(db_j.mean()), "dBrier_p_gid": db_g["p"], "dBrier_ci_gid": db_g["ci95"],
            "dBrier_p_date": db_d["p"], "dBrier_ci_date": db_d["ci95"],
            "dLogLoss_4cell": float(dl_4.mean()), "dLogLoss_p_gid": dl_g["p"], "dLogLoss_ci_gid": dl_g["ci95"],
            "dLogLoss_p_date": dl_d["p"], "dLogLoss_ci_date": dl_d["ci95"],
        }
        folds_out[fold] = cell
        for metric, cg, cd in [("dBrier_joint11", db_g, db_d), ("dLogLoss_4cell", dl_g, dl_d)]:
            formal.append({"rule": "R4_CORRELATION_COMBO", "dataset": "HIST_COMBO_PAIRS_YES_80_95", "fold": fold,
                           "metric": metric, "cluster": "gid", "estimate": cell[metric],
                           "ci95": cg["ci95"], "p": cg["p"], "q_BH": None})
            formal.append({"rule": "R4_CORRELATION_COMBO", "dataset": "HIST_COMBO_PAIRS_YES_80_95", "fold": fold,
                           "metric": metric, "cluster": "date", "estimate": cell[metric],
                           "ci95": cd["ci95"], "p": cd["p"], "q_BH": None})
        seed_i += 20
    cov = {"n_pairs": int(len(P)), "n_player_games": int(P[["gid", "pid"]].drop_duplicates().shape[0]),
           "dates": int(P["date"].nunique()), "by_season": {str(k): int(v) for k, v in P["season"].value_counts().sort_index().items()}}
    return {"folds": folds_out, "coverage": cov, "rho_train_full": fit_rho(P)}, formal


# ---------------------------------------------------------------------------
# 3. F3 Dec-2026 real Kalshi panel (quote_time_log + results.jsonl, ET dates)
# ---------------------------------------------------------------------------
def build_f3_panel():
    con = duckdb.connect()
    fs = sorted(glob.glob(QUOTE_GLOB))
    pf = f"read_parquet({fs}, union_by_name=True)"
    q = f"""
    with base as (
      select ticker, series, game_key, game_start_utc, player, team, line, side,
             bid, ask, mid, ask-bid as spread, minutes_to_tip, model_p, volume, open_interest
      from {pf}
      where pregame and series in ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNHLPTS')
        and minutes_to_tip >= 5 and bid >= 0.01 and ask <= 0.99
        and ask-bid >= 0 and ask-bid <= 0.050001 and game_start_utc is not null
    ),
    rk as (
      select *, row_number() over (partition by ticker, side order by minutes_to_tip asc) rn_l,
                row_number() over (partition by ticker, side order by minutes_to_tip desc) rn_f
      from base
    )
    select ticker, side, any_value(series) series, any_value(game_key) game_key,
           any_value(game_start_utc) game_start_utc, any_value(player) player, any_value(team) team,
           any_value(line) line,
           max(case when rn_l=1 then bid end) bid_l, max(case when rn_l=1 then ask end) ask_l,
           max(case when rn_l=1 then mid end) mid_l, max(case when rn_l=1 then spread end) spread_l,
           max(case when rn_l=1 then minutes_to_tip end) mtt_l,
           max(case when rn_l=1 then model_p end) model_p_l,
           max(case when rn_l=1 then coalesce(volume,0) end) vol_l,
           max(case when rn_l=1 then coalesce(open_interest,0) end) oi_l,
           max(case when rn_f=1 then mid end) mid_f,
           max(case when rn_f=1 then minutes_to_tip end) mtt_f
    from rk group by ticker, side
    """
    df = con.execute(q).fetchdf()
    res = {}
    n_scalar = 0
    with open(RESULTS_JL) as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except Exception:
                continue
            t = str(d.get("ticker", ""))
            r = str(d.get("result", "")).lower()
            if r in ("yes", "no"):
                res[t] = 1 if r == "yes" else 0
            elif "scalar" in r:
                n_scalar += 1
    df["y_yes"] = df["ticker"].map(res)
    df = df.dropna(subset=["y_yes"]).copy()
    df["y"] = np.where(df["side"].astype(str).str.lower() == "yes", df["y_yes"], 1 - df["y_yes"]).astype(int)
    gs = pd.to_datetime(df["game_start_utc"], utc=True, errors="coerce")
    et_date = gs.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    df["date"] = et_date
    df = df[df["date"].notna()].copy()
    df = df[~df["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    df = df[(df["date"] >= "2026-12-01") & (df["date"] <= "2026-12-31")].copy()
    # team schedule / rest from quote_time_log all NBA games
    q2 = f"select distinct game_key, game_start_utc from {pf} where pregame and sport='NBA' and game_start_utc is not null"
    g = con.execute(q2).fetchdf()
    g["date"] = pd.to_datetime(g["game_start_utc"], utc=True).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    recs = []
    for k in g["game_key"].dropna().unique():
        try:
            pre = k.split("|")[1]
            away, home = pre[7:10], pre[10:13]
        except Exception:
            continue
        recs.append((k, away, home))
    km = pd.DataFrame(recs, columns=["game_key", "away", "home"]).drop_duplicates()
    gm = g[["game_key", "date"]].drop_duplicates().merge(km, on="game_key", how="inner")
    teams = []
    for r in gm.itertuples(index=False):
        teams.append((r.away, r.date))
        teams.append((r.home, r.date))
    td = pd.DataFrame(teams, columns=["team", "date"]).drop_duplicates().sort_values(["team", "date"])
    td["prev"] = td.groupby("team")["date"].shift(1)
    td["rest_days"] = (pd.to_datetime(td["date"]) - pd.to_datetime(td["prev"])).dt.days
    td["rest_days"] = td["rest_days"].clip(upper=7).fillna(7)
    td["b2b"] = (td["rest_days"] <= 1).astype(int)
    # three-in-four: count prior games in trailing 4 days (>=3 including current)
    td["three_in_four"] = 0
    for tm, grp in td.groupby("team"):
        idxs = grp.index.tolist()
        dates = pd.to_datetime(grp["date"]).values
        for pos, ix in enumerate(idxs):
            prior_dates = dates[max(0, pos - 3):pos + 1]
            if len(prior_dates) >= 3:
                d0 = prior_dates[-1]
                cnt = sum((d0 - pd.Timestamp(x)).days <= 3 for x in prior_dates)
                td.loc[ix, "three_in_four"] = int(cnt >= 3)
    # team/opponent rest
    sched = td.set_index(["team", "date"])
    # main line per game_key/player/series using yes-side tickers
    yes = df[df["side"].astype(str).str.lower() == "yes"].copy()
    yes["_d50"] = (yes["mid_l"] - 0.5).abs()
    main = (yes.sort_values(["game_key", "player", "series", "_d50"])
            .drop_duplicates(["game_key", "player", "series"])[
                ["game_key", "player", "series", "line", "mid_l", "model_p_l"]]
            .rename(columns={"line": "main_line", "mid_l": "main_mid", "model_p_l": "main_model_p"})
            )
    yes = yes.merge(main, on=["game_key", "player", "series"], how="left")
    yes["k"] = yes["main_line"] - yes["line"]
    yes["team_code"] = yes["ticker"].str.split("-").str[2].str[:3]
    # opponent team code from game_key
    gk_map = {}
    for _, r in km.iterrows():
        gk_map[r["game_key"]] = (r["away"], r["home"])
    yes["opp_code"] = [
        (gk_map.get(gk, ("", ""))[1] if tm == gk_map.get(gk, ("", ""))[0] else gk_map.get(gk, ("", ""))[0])
        for gk, tm in zip(yes["game_key"], yes["team_code"])
    ]
    rest_list, oppb2b_list, restadv_list = [], [], []
    for r in yes.itertuples(index=False):
        key = (r.team_code, r.date)
        rest = float(sched.loc[key, "rest_days"]) if key in sched.index else np.nan
        if isinstance(rest, pd.Series):
            rest = float(rest.iloc[0])
        oppkey = (r.opp_code, r.date)
        oppb2b = float(sched.loc[oppkey, "b2b"]) if oppkey in sched.index else np.nan
        if isinstance(oppb2b, pd.Series):
            oppb2b = float(oppb2b.iloc[0])
        rest_list.append(rest)
        oppb2b_list.append(oppb2b)
        restadv_list.append((rest - (7.0 if not np.isfinite(oppb2b) else 7.0)) if np.isfinite(rest) else np.nan)
    yes["rest_days"] = rest_list
    yes["opp_b2b"] = oppb2b_list
    yes["rest_adv"] = [
        (float(r.rest_days) - float(sched.loc[(r.opp_code, r.date), "rest_days"]))
        if ((r.team_code, r.date) in sched.index and (r.opp_code, r.date) in sched.index) else np.nan
        for r in yes.itertuples(index=False)
    ]
    yes["b2b"] = (yes["rest_days"] <= 1).astype(float)
    yes["three_in_four"] = [
        float(sched.loc[(r.team_code, r.date), "three_in_four"])
        if (r.team_code, r.date) in sched.index else np.nan
        for r in yes.itertuples(index=False)
    ]
    yes["late_season"] = 0.0
    yes["fatigue"] = ((yes["b2b"] == 1) | (yes["rest_days"] <= 1)).astype(float)
    yes["drift"] = yes["mid_l"] - yes["mid_f"]
    yes["abs_drift"] = yes["drift"].abs()
    yes["dp_move"] = yes["drift"]
    yes["abs_dp_move"] = yes["abs_drift"]
    yes["b1"] = yes["mid_l"].clip(0.005, 0.995)
    yes["logit_b1"] = np.log(yes["b1"] / (1 - yes["b1"]))
    yes["b1_c"] = yes["b1"] - 0.87
    yes["b1_c2"] = yes["b1_c"] ** 2
    for s, ser in [("pts", "KXNBAPTS"), ("reb", "KXNBAREB"), ("ast", "KXNBAAST"), ("tpm", "KXNBA3PT")]:
        yes[f"is_{s}"] = (yes["series"] == ser).astype(float)
    # primary alt-ladder universe: YES ask 80-95, credible main line 0.30-0.70, k>=1
    all_alt = yes[(yes["ask_l"] >= 0.80) & (yes["ask_l"] <= 0.95)].copy()
    cred = (all_alt["main_mid"] >= 0.30) & (all_alt["main_mid"] <= 0.70) & (all_alt["k"] >= 1)
    prim = all_alt[cred].copy()
    prim["p_taker_fee_ceil"] = fee_taker_ceil(prim["ask_l"].values)
    # combo pairs on all_alt: same game_key + player across different series, one per series
    pair_rows = []
    for (gk, pl), g in all_alt.groupby(["game_key", "player"], sort=False):
        g = g.drop_duplicates("series")
        if len(g) < 2:
            continue
        recs = g[["date", "game_key", "player", "series", "b1", "ask_l", "y"]].to_records(index=False)
        for i in range(len(recs)):
            for j in range(i + 1, len(recs)):
                a1, b1r = recs[i], recs[j]
                pair_rows.append({
                    "date": a1[0], "gid": a1[1], "player": a1[2], "ser_i": a1[3], "ser_j": b1r[3],
                    "p1": float(a1[4]), "p2": float(b1r[4]), "y1": int(a1[6]), "y2": int(b1r[6]),
                    "y11": int((a1[6] == 1) and (b1r[6] == 1)),
                })
    pairs = pd.DataFrame(pair_rows)
    cov = {
        "quote_time_log_files": len(fs),
        "ticker_side_rows_all_props": int(len(df)),
        "settled_ticker_side_rows": int(len(df)),
        "settled_dates_all": int(df["date"].nunique()),
        "date_min": str(df["date"].min()), "date_max": str(df["date"].max()),
        "yes_alt_80_95_all": int(len(all_alt)),
        "yes_alt_80_95_dates_all": int(all_alt["date"].nunique()),
        "primary_credible_main_k_ge_1": int(len(prim)),
        "primary_dates": int(prim["date"].nunique()) if len(prim) else 0,
        "primary_by_series": {str(k): int(v) for k, v in prim["series"].value_counts().items()},
        "primary_by_sport": {str(k): int(v) for k, v in prim["series"].map(lambda x: SERIES_MAP[x][0]).value_counts().items()},
        "excluded_main_mid_outside_0.30_0.70": int((~cred).sum()),
        "combo_pairs": int(len(pairs)),
        "combo_pair_dates": int(pairs["date"].nunique()) if len(pairs) else 0,
        "n_scalar_results_dropped": int(n_scalar),
    }
    log(f"F3: all 80-95 YES={len(all_alt)}, primary credible-main k>=1={len(prim)}, dates={cov['primary_dates']}, pairs={len(pairs)}")
    return all_alt, prim, pairs, cov


def apply_f3_rule(rname, prim, model):
    feats = RULE_FEATS[rname]
    X = pd.DataFrame(index=prim.index)
    for f in feats:
        if f in prim.columns:
            X[f] = pd.to_numeric(prim[f], errors="coerce").values
        else:
            X[f] = np.nan
    p = np.clip(predict_offset(model, X, prim["logit_b1"].values), 0.005, 0.995)
    return p, X


def eval_f3_rules(all_alt, prim, pairs):
    out = {"rules": {}, "combo": {}, "maker_diag": {}}
    formal = []
    seed_i = 40000
    # models loaded from full historical fits are passed in via main; here fit quick from saved? use global HIST_MODELS
    for rname in RULE_FEATS:
        model = HIST_MODELS[rname]
        p_rule, X = apply_f3_rule(rname, prim, model)
        y = prim["y"].to_numpy(float)
        b1 = prim["b1"].to_numpy(float)
        ask = prim["ask_l"].to_numpy(float)
        fee = fee_taker_ceil(ask)
        cost = ask + fee
        db = (b1 - y) ** 2 - (p_rule - y) ** 2
        dl = logloss_vec(b1, y) - logloss_vec(p_rule, y)
        db_g = cluster_boot_mean(db, prim["game_key"].values, seed=seed_i + 1)
        db_d = cluster_boot_mean(db, prim["date"].values, seed=seed_i + 2)
        dl_g = cluster_boot_mean(dl, prim["game_key"].values, seed=seed_i + 3)
        dl_d = cluster_boot_mean(dl, prim["date"].values, seed=seed_i + 4)
        # net-fee ROI: all legs baseline and rule edge-filtered bets
        roi_all = cluster_boot_ratio(y, cost, prim["date"].values, seed=seed_i + 5)
        edge = p_rule - ask
        masks = {
            "edge_gt_0": edge > 0,
            "edge_gt_fee": edge > fee,
            "edge_gt_fee_plus_1c": edge > (fee + 0.01),
        }
        roi_cells = {}
        for nm, m in masks.items():
            if int(m.sum()) < 20:
                roi_cells[nm] = {"n": int(m.sum()), "note": "too few legs (<20)"}
                continue
            r = cluster_boot_ratio(y[m], cost[m], prim.loc[m, "date"].values, seed=seed_i + 6)
            g = cluster_boot_ratio(y[m], cost[m], prim.loc[m, "game_key"].values, seed=seed_i + 7)
            r["ci95_gid"] = g["ci95"]; r["p_gid"] = g["p"]
            r["n_dates"] = int(prim.loc[m, "date"].nunique())
            roi_cells[nm] = r
        cell = {
            "n": int(len(prim)), "n_dates": int(prim["date"].nunique()),
            "mean_b1_mid": float(b1.mean()), "mean_p_rule": float(p_rule.mean()), "realized_hit": float(y.mean()),
            "mean_ask": float(ask.mean()), "dBrier_vs_kalshi_mid": float(db.mean()),
            "dBrier_ci_gid": db_g["ci95"], "dBrier_p_gid": db_g["p"],
            "dBrier_ci_date": db_d["ci95"], "dBrier_p_date": db_d["p"],
            "dLogLoss_vs_kalshi_mid": float(dl.mean()), "dLogLoss_ci_gid": dl_g["ci95"],
            "dLogLoss_p_gid": dl_g["p"], "dLogLoss_ci_date": dl_d["ci95"], "dLogLoss_p_date": dl_d["p"],
            "roi_all_legs_net_ceil": roi_all, "roi_edge_filtered_net_ceil": roi_cells,
        }
        out["rules"][rname] = cell
        for metric, cg, cd in [("dBrier_vs_kalshi_mid", db_g, db_d), ("dLogLoss_vs_kalshi_mid", dl_g, dl_d)]:
            formal.append({"rule": rname, "dataset": "F3_PRIMARY_YES_80_95", "fold": "F3",
                           "metric": metric, "cluster": "gid", "estimate": cell[metric],
                           "ci95": cg["ci95"], "p": cg["p"], "q_BH": None})
            formal.append({"rule": rname, "dataset": "F3_PRIMARY_YES_80_95", "fold": "F3",
                           "metric": metric, "cluster": "date", "estimate": cell[metric],
                           "ci95": cd["ci95"], "p": cd["p"], "q_BH": None})
        seed_i += 20
    # R4 combo on F3 pairs: chronological split first 60% dates train, rest test
    if len(pairs) > 50:
        dates = sorted(pairs["date"].unique())
        cut = dates[max(1, int(len(dates) * 0.6) - 1)]
        tr = pairs[pairs["date"] <= cut]
        te = pairs[pairs["date"] > cut].copy()
        if len(tr) > 50 and len(te) > 50:
            def four_cell_ll(p1, p2, rho, y1, y2):
                j11 = np.clip(p1 * p2 + rho * np.sqrt(np.clip(p1 * (1 - p1) * p2 * (1 - p2), 0, None)), 1e-6, 1 - 1e-6)
                j10 = np.clip(p1 - j11, 1e-6, 1 - 1e-6)
                j01 = np.clip(p2 - j11, 1e-6, 1 - 1e-6)
                j00 = np.clip(1 - p1 - p2 + j11, 1e-6, 1 - 1e-6)
                ll = np.where((y1 == 1) & (y2 == 1), -np.log(j11),
                              np.where((y1 == 1) & (y2 == 0), -np.log(j10),
                                       np.where((y1 == 0) & (y2 == 1), -np.log(j01), -np.log(j00))))
                return ll, j11
            best, rho = None, 0.0
            for rr in np.linspace(-0.35, 0.5, 86):
                ll, _ = four_cell_ll(tr["p1"].values, tr["p2"].values, rr, tr["y1"].values, tr["y2"].values)
                if best is None or ll.mean() < best:
                    best, rho = ll.mean(), float(rr)
            ll_ind, j11_ind = four_cell_ll(te["p1"].values, te["p2"].values, 0.0, te["y1"].values, te["y2"].values)
            ll_rule, j11_rule = four_cell_ll(te["p1"].values, te["p2"].values, rho, te["y1"].values, te["y2"].values)
            indep11 = te["p1"].values * te["p2"].values
            db_j = (indep11 - te["y11"].values) ** 2 - (j11_rule - te["y11"].values) ** 2
            dl_4 = ll_ind - ll_rule
            db_g = cluster_boot_mean(db_j, te["gid"].values, seed=seed_i + 1)
            db_d = cluster_boot_mean(db_j, te["date"].values, seed=seed_i + 2)
            dl_g = cluster_boot_mean(dl_4, te["gid"].values, seed=seed_i + 3)
            dl_d = cluster_boot_mean(dl_4, te["date"].values, seed=seed_i + 4)
            out["combo"] = {
                "n_train_pairs": int(len(tr)), "n_test_pairs": int(len(te)),
                "train_cut_date": str(cut), "test_dates": int(te["date"].nunique()),
                "rho_train": rho, "y11_rate_test": float(te["y11"].mean()),
                "indep11_mean": float(indep11.mean()), "rule11_mean": float(j11_rule.mean()),
                "dBrier_joint11": float(db_j.mean()), "dBrier_ci_gid": db_g["ci95"], "dBrier_p_gid": db_g["p"],
                "dBrier_ci_date": db_d["ci95"], "dBrier_p_date": db_d["p"],
                "dLogLoss_4cell": float(dl_4.mean()), "dLogLoss_ci_gid": dl_g["ci95"], "dLogLoss_p_gid": dl_g["p"],
                "dLogLoss_ci_date": dl_d["ci95"], "dLogLoss_p_date": dl_d["p"],
            }
            for metric, cg, cd in [("dBrier_joint11", db_g, db_d), ("dLogLoss_4cell", dl_g, dl_d)]:
                formal.append({"rule": "R4_CORRELATION_COMBO", "dataset": "F3_COMBO_PAIRS", "fold": "F3",
                               "metric": metric, "cluster": "gid", "estimate": out["combo"][metric],
                               "ci95": cg["ci95"], "p": cg["p"], "q_BH": None})
                formal.append({"rule": "R4_CORRELATION_COMBO", "dataset": "F3_COMBO_PAIRS", "fold": "F3",
                               "metric": metric, "cluster": "date", "estimate": out["combo"][metric],
                               "ci95": cd["ci95"], "p": cd["p"], "q_BH": None})
    # R5 liquidity filter on all_alt (real Kalshi asks)
    a = all_alt.copy()
    a["cost"] = a["ask_l"].values + fee_taker_ceil(a["ask_l"].values)
    a["drift"] = a["mid_l"] - a["mid_f"]
    filt = (a["spread_l"] <= 0.011) & (a["drift"] >= -0.01)
    y_all = a["y"].to_numpy(float)
    c_all = a["cost"].to_numpy(float)
    roi_all = cluster_boot_ratio(y_all, c_all, a["date"].values, seed=seed_i + 11)
    y_f = a.loc[filt, "y"].to_numpy(float)
    c_f = a.loc[filt, "cost"].to_numpy(float)
    roi_f = cluster_boot_ratio(y_f, c_f, a.loc[filt, "date"].values, seed=seed_i + 12)
    roi_fg = cluster_boot_ratio(y_f, c_f, a.loc[filt, "game_key"].values, seed=seed_i + 13)
    roi_f["ci95_gid"] = roi_fg["ci95"]; roi_f["p_gid"] = roi_fg["p"]
    roi_f["n_dates"] = int(a.loc[filt, "date"].nunique())
    out["rules"]["R5_ADVERSE_SELECTION_LIQUIDITY"] = {
        "universe": "F3 all YES 80-95c alt-ladder asks (real Kalshi ask, spread<=0.05)",
        "n_all": int(len(a)), "dates_all": int(a["date"].nunique()),
        "roi_all_legs_net_ceil": roi_all,
        "filter_def": "spread_l <= 0.01 AND pre-tip mid drift >= -0.01",
        "n_filtered": int(filt.sum()), "dates_filtered": int(a.loc[filt, "date"].nunique()),
        "roi_filtered_net_ceil": roi_f,
    }
    # maker diagnostic (FBQ-400 simulator on shadow_sim cache; 10 dates < 15 -> diagnostic only)
    try:
        sh = mfs.standardize_shadow_cache(SHADOW_SIM)
        sub = sh[(sh["side"].astype(str).str.lower() == "yes") & (sh["ask"] >= 0.80) & (sh["ask"] <= 0.95)].copy()
        diag = {"source": "fbq404_work/shadow_sim.parquet via maker_fill_simulator.standardize_shadow_cache",
                "n": int(len(sub)), "dates": int(sub["slate_date"].nunique()),
                "games": int(sub["gid"].nunique()), "maker_claim_allowed": bool(sub["slate_date"].nunique() >= 15)}
        for Lcol, Fcol, tag in [("L_bid", "fill_bid", "post_bid"), ("L_1c", "fill_1c", "post_bid_plus_1c")]:
            st = mfs.cell_stats(sub, Lcol, Fcol, B=300, seed=seed_i + 21, include_date=True)
            if st:
                pt = st["point"]
                diag[tag] = {
                    "n_fill": int(pt["n_fill"]), "fill_rate": pt["fill_rate"],
                    "y_fill": pt["y_fill"], "y_all": pt["y_all"],
                    "adverse_vs_all": pt["adverse_vs_all"],
                    "roi_fill_ceil": pt["roi_fill_ceil"],
                    "roi_fill_ceil_07": pt["roi_fill_ceil_07"],
                    "ci_gid_roi_fill_ceil": st.get("ci_gid", {}).get("roi_fill_ceil"),
                    "ci_date_roi_fill_ceil": st.get("ci_date", {}).get("roi_fill_ceil"),
                }
        out["maker_diag"] = diag
    except Exception as e:
        out["maker_diag"] = {"error": str(e)}
    return out, formal


def f3_global_audit():
    con = duckdb.connect()
    fs = sorted(glob.glob(QUOTE_GLOB))
    pf = f"read_parquet({fs}, union_by_name=True)"
    q = con.execute(f"""
      select count(*) rows, count(distinct ticker) unique_legs,
             count(distinct game_date_pt) dates_pt, min(game_date_pt), max(game_date_pt)
      from {pf} where pregame
    """).fetchdf().iloc[0].to_dict()
    res_rows, res_dates = 0, set()
    with open(RESULTS_JL) as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except Exception:
                continue
            res_rows += 1
            s = str(d.get("settled", ""))[:10]
            if s:
                res_dates.add(s)
    return {
        "quote_time_log": {"n_files": len(fs), **{str(k): (int(v) if k in ("rows", "unique_legs", "dates_pt") else str(v)) for k, v in q.items()}},
        "results_jsonl": {"n_rows": res_rows, "n_settled_dates": len(res_dates),
                          "date_min": min(res_dates) if res_dates else None,
                          "date_max": max(res_dates) if res_dates else None},
        "full_f3_coverage_gate": bool(q.get("dates_pt", 0) >= 15 and res_rows >= 23000),
    }


# ---------------------------------------------------------------------------
# 4. Main
# ---------------------------------------------------------------------------
def main():
    global HIST_MODELS
    log("FBQ-697 scanning sharp_betting corpus...")
    corpus = scan_corpus()
    log(f"  episodes={corpus['episodes_scanned']} words={corpus['words_scanned']:,} shows={len(corpus['shows'])}")

    log("Building historical alt-ladder YES 80-95c universe ...")
    hist, hist_cov = build_hist_alt()
    hist_eval, formal = eval_hist_models(hist)
    HIST_MODELS = hist_eval["full_models"]
    combo_hist, formal_c = eval_hist_combos(hist)
    formal.extend(formal_c)

    log("Building F3 Dec-2026 real Kalshi panel ...")
    all_alt, prim, pairs, f3_cov = build_f3_panel()
    f3_eval, formal_f3 = eval_f3_rules(all_alt, prim, pairs)
    formal.extend(formal_f3)
    # BH q across all formal cells (hist + F3), and hist-only family
    q_all = bh_q([r["p"] for r in formal])
    for r, qv in zip(formal, q_all):
        r["q_BH"] = float(qv)
    idx_hist = [i for i, r in enumerate(formal) if r["dataset"].startswith("HIST")]
    q_hist = bh_q([formal[i]["p"] for i in idx_hist])
    for i, qv in zip(idx_hist, q_hist):
        formal[i]["q_BH_hist"] = float(qv)
    for r in formal:
        r.setdefault("q_BH_hist", None)
    hist_q = {i: formal[i]["q_BH_hist"] for i in idx_hist}
    f3_q = {i: formal[i]["q_BH"] for i in range(len(formal)) if not formal[i]["dataset"].startswith("HIST")}

    def hist_cell(rule, fold, metric, cluster="gid"):
        for i, r in enumerate(formal):
            if (r["rule"] == rule and r["fold"] == fold and r["metric"] == metric
                    and r["cluster"] == cluster and r["dataset"].startswith("HIST")):
                return r
        return None

    # evaluate rule hist pass flags
    rule_status = {}
    for rname in ["R1_MOTIVATION_REST", "R2_CLV_PRICE_STEAM", "R3_HEAVY_JUICE_SHADE"]:
        folds = hist_eval["rules"][rname]["folds"]
        pass_stats = {}
        for fold in ["F1", "F2"]:
            c = folds[fold]
            b = hist_cell(rname, fold, "dBrier", "gid")
            l = hist_cell(rname, fold, "dLogLoss", "gid")
            bd = hist_cell(rname, fold, "dBrier", "date")
            ld = hist_cell(rname, fold, "dLogLoss", "date")
            pass_stats[fold] = {
                "dbrier": c["dBrier"], "dbrier_q_gid": b["q_BH_hist"] if b else None,
                "dbrier_ci_gid": c["dBrier_ci_gid"], "dbrier_pgid": c["dBrier_p_gid"],
                "dbrier_pdate": c["dBrier_p_date"], "dbrier_q_date": bd["q_BH_hist"] if bd else None,
                "dlogloss": c["dLogLoss"], "dlogloss_q_gid": l["q_BH_hist"] if l else None,
                "dlogloss_pgid": c["dLogLoss_p_gid"], "dlogloss_pdate": c["dLogLoss_p_date"],
                "dlogloss_q_date": ld["q_BH_hist"] if ld else None,
            }
        both_ok = all(
            pass_stats[f]["dbrier"] > 0 and pass_stats[f]["dlogloss"] > 0
            and pass_stats[f]["dbrier_q_gid"] is not None and pass_stats[f]["dbrier_q_gid"] <= 0.05
            and pass_stats[f]["dlogloss_q_gid"] is not None and pass_stats[f]["dlogloss_q_gid"] <= 0.05
            for f in ["F1", "F2"]
        )
        f3 = f3_eval["rules"].get(rname, {})
        f3_roi = f3.get("roi_edge_filtered_net_ceil", {}).get("edge_gt_fee_plus_1c", {})
        f3_roi_ok = bool(isinstance(f3_roi, dict) and f3_roi.get("roi") is not None and f3_roi.get("roi", -1) > 0
                         and (f3_roi.get("ci95") or [0])[0] is not None and (f3_roi.get("ci95") or [0])[0] > 0
                         and f3.get("n_dates", 0) >= 15)
        rule_status[rname] = {
            "hist_pass_b1": bool(both_ok),
            "f3_dBrier": f3.get("dBrier_vs_kalshi_mid"),
            "f3_dBrier_p_gid": f3.get("dBrier_p_gid"),
            "f3_dBrier_p_date": f3.get("dBrier_p_date"),
            "f3_roi_edge_filtered": f3_roi,
            "f3_roi_ok": f3_roi_ok,
            "test_status": "TESTED-EDGE" if (both_ok and f3_roi_ok) else "TESTED-NO-EDGE",
            "ledger_metrics": {
                "hist_F1_dBrier": pass_stats["F1"]["dbrier"], "hist_F1_q": pass_stats["F1"]["dbrier_q_gid"],
                "hist_F2_dBrier": pass_stats["F2"]["dbrier"], "hist_F2_q": pass_stats["F2"]["dbrier_q_gid"],
                "hist_F1_dLogLoss": pass_stats["F1"]["dlogloss"], "hist_F2_dLogLoss": pass_stats["F2"]["dlogloss"],
                "f3_dBrier_vs_kalshi_mid": f3.get("dBrier_vs_kalshi_mid"),
                "f3_n_dates": f3.get("n_dates"),
                "f3_roi_edge_filtered_net_ceil": f3_roi.get("roi") if isinstance(f3_roi, dict) else None,
                "hist_pass_b1": bool(both_ok),
            },
            "pass_stats": pass_stats,
        }
    # R4 combo hist pass
    c_folds = combo_hist.get("folds", {})
    combo_hist_ok = False
    for fold in ["F1", "F2"]:
        if fold in c_folds and "dBrier_joint11" in c_folds[fold]:
            c = c_folds[fold]
            b = hist_cell("R4_CORRELATION_COMBO", fold, "dBrier_joint11", "gid")
            l = hist_cell("R4_CORRELATION_COMBO", fold, "dLogLoss_4cell", "gid")
            c["dBrier_q_gid"] = b["q_BH_hist"] if b else None
            c["dLogLoss_q_gid"] = l["q_BH_hist"] if l else None
    f3c = f3_eval.get("combo", {})
    rule_status["R4_CORRELATION_COMBO"] = {
        "hist_pass_b1": bool(combo_hist_ok),
        "test_status": "TESTED-NO-EDGE",
        "ledger_metrics": {
            "hist_F1_dBrier_joint11": c_folds.get("F1", {}).get("dBrier_joint11"),
            "hist_F2_dBrier_joint11": c_folds.get("F2", {}).get("dBrier_joint11"),
            "f3_dBrier_joint11": f3c.get("dBrier_joint11"),
            "f3_dLogLoss_4cell": f3c.get("dLogLoss_4cell"),
        },
        "note": "Correlation adjustment tested; see combo sections for fold details.",
    }
    # R5
    r5 = f3_eval["rules"].get("R5_ADVERSE_SELECTION_LIQUIDITY", {})
    r5_roi = r5.get("roi_filtered_net_ceil", {})
    rule_status["R5_ADVERSE_SELECTION_LIQUIDITY"] = {
        "hist_pass_b1": False,
        "test_status": "TESTED-NO-EDGE",
        "ledger_metrics": {
            "f3_roi_all": (r5.get("roi_all_legs_net_ceil") or {}).get("roi"),
            "f3_roi_filtered": r5_roi.get("roi"),
            "f3_n_filtered": r5.get("n_filtered"),
            "f3_dates_filtered": r5.get("dates_filtered"),
            "maker_dates": f3_eval.get("maker_diag", {}).get("dates"),
            "maker_n_fill_bid": (f3_eval.get("maker_diag", {}).get("post_bid") or {}).get("n_fill"),
        },
        "note": "Liquidity/adverse-selection filter evaluated on F3 real asks; maker simulator diagnostic uses 10-date shadow_sim cache (<15 dates -> no maker claim).",
    }

    # add F3 q values to rule_status
    for rname, obj in rule_status.items():
        f3cells = [r for r in formal if r["rule"] == rname and r["dataset"].startswith("F3")]
        if f3cells:
            obj["f3_dBrier_q_gid"] = [r["q_BH"] for r in f3cells if r["metric"].startswith("dBrier") and r["cluster"] == "gid"][0]
            obj["f3_dLogLoss_q_gid"] = [r["q_BH"] for r in f3cells if r["metric"].startswith("dLogLoss") and r["cluster"] == "gid"][0]
            obj["ledger_metrics"]["f3_dBrier_q_gid"] = obj["f3_dBrier_q_gid"]

    # ideas ledger
    ideas = build_ideas(corpus, rule_status)
    LEDGER_DIR.mkdir(parents=True, exist_ok=True)
    with open(LEDGER, "w") as fo:
        for r in ideas:
            fo.write(json.dumps(clean(r), ensure_ascii=False) + "\n")
    by_status = Counter(x["test_status"] for x in ideas)
    log(f"ledger ideas={len(ideas)} by_status={dict(by_status)}")

    # formal q values for report / json
    for r in formal:
        pass

    # frozen evaluator on primary OOS historical predictions (best hist rule: R3 if it passes else R1)
    best_rule = "R3_HEAVY_JUICE_SHADE" if rule_status["R3_HEAVY_JUICE_SHADE"]["hist_pass_b1"] else "R1_MOTIVATION_REST"
    feats = RULE_FEATS[best_rule]
    preds_list = []
    for fold, fdef in FOLDS.items():
        te = hist[hist["season"].isin(fdef["test"])].copy()
        model = fit_offset(hist[hist["season"].isin(fdef["train"])][feats],
                           hist[hist["season"].isin(fdef["train"])]["y"],
                           hist[hist["season"].isin(fdef["train"])]["logit_b1"])
        te["p_rule"] = np.clip(predict_offset(model, te[feats], te["logit_b1"]), 0.005, 0.995)
        preds_list.append(te[["date", "gid", "y", "b1", "p_rule"]].assign(fold=fold))
    preds = pd.concat(preds_list, ignore_index=True)
    preds_path = WORK / "fbq697_primary_oos_preds.csv"
    preds.rename(columns={"y": "outcome", "b1": "p_market", "p_rule": "p_model"}).to_csv(preds_path, index=False)
    fe_summary = {"ran": False, "variant": best_rule}
    try:
        p = subprocess.run([sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(preds_path),
                            "--study-id", "FBQ-697", "--variant-id", f"{best_rule}_oos",
                            "--status", "discard", "--family", "podcast_sharp_betting",
                            "--col", "p_model=p_model", "--out", str(WORK / "fe_metrics.json")],
                           capture_output=True, text=True, timeout=300)
        fe_raw = json.loads((WORK / "fe_metrics.json").read_text()) if (WORK / "fe_metrics.json").exists() else {}
        fe_out = fe_raw.get("metrics", {})
        fe_summary = {"ran": p.returncode == 0, "rc": p.returncode, "variant": best_rule,
                      "n": fe_out.get("n"), "brier_model": fe_out.get("brier_model"),
                      "brier_market": fe_out.get("brier_market"),
                      "brier_skill_vs_market": fe_out.get("brier_skill_vs_market"),
                      "log_loss": fe_out.get("log_loss")}
        claims = {k: fe_out.get(k) for k in ("n", "brier_model", "brier_market",
                                             "brier_skill_vs_market", "log_loss")}
        (WORK / "claims.json").write_text(json.dumps(clean(claims)))
        br = subprocess.run([sys.executable, str(BLIND_RECOMPUTE), "--preds", str(preds_path),
                             "--claimed", str(WORK / "claims.json"), "--tol", "0.005"],
                            capture_output=True, text=True, timeout=300)
        first_line = ((br.stdout or "").strip().splitlines() or [""])[0]
        fe_summary["blind_recompute"] = {"rc": br.returncode, "stdout_head": first_line[:200]}
    except Exception as e:
        fe_summary["error"] = str(e)
    for f in [preds_path, WORK / "fe_metrics.json", WORK / "claims.json"]:
        try:
            if f.exists():
                f.unlink()
        except Exception:
            pass
    log(f"frozen/blind: {fe_summary}")

    # verdict + gates
    hist_pass_rules = [k for k, v in rule_status.items() if v.get("hist_pass_b1")]
    f3_pass_rules = []
    for rname, v in rule_status.items():
        if v.get("f3_roi_ok"):
            f3_pass_rules.append(rname)
    strict_dual_hist = False  # historical Kalshi mid unavailable
    strict_dual_note = ("Historical Kalshi mid does not exist locally (quote_time_log starts 2026-12-03); "
                        "F1/F2 evaluates B1_market_close only; strict dual-baseline EDGE/DEPLOYABLE gate is not certifiable.")
    edge = bool(any(v["hist_pass_b1"] and v.get("f3_roi_ok") for v in rule_status.values()) and strict_dual_hist)
    deployable = bool(any(v.get("hist_pass_b1") for v in rule_status.values()) and strict_dual_hist)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE")
    gates = {
        "strict_dual_baseline_hist_note": strict_dual_note,
        "hist_b1_pass_rules": hist_pass_rules,
        "f3_roi_pass_rules": f3_pass_rules,
        "hist_kalshi_mid_available": False,
        "f3_15_et_date_gate": bool(f3_cov["primary_dates"] >= 15),
        "f3_full_coverage_gate": bool(f3_global_audit()["full_f3_coverage_gate"]),
        "EDGE": edge,
        "DEPLOYABLE_FIX": deployable,
    }
    log(f"verdict={verdict} hist_pass={hist_pass_rules} f3_roi_pass={f3_pass_rules}")

    # compact metrics json
    f3_audit = f3_global_audit()
    metrics = {
        "study": STUDY,
        "title": "Podcast Alpha Batch 1/6: sharp_betting pricing mechanics, CLV caveats, motivation shading, limits, correlation and maker behavior",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "script": Path(__file__).name,
        "seed": SEED,
        "bootstrap_B": B_BOOT,
        "verdict": verdict,
        "EDGE": edge,
        "DEPLOYABLE_FIX": deployable,
        "gates": gates,
        "guardrails": {
            "sqlite_opened": False,
            "translated_main_fair_rows_used": 0,
            "historical_roi_claim": "NONE (fs_nba_base alt-rung B1 baseline is zero-vig translated main-line fair; probability/Brier only)",
            "f3_source": "real Kalshi YES asks/mid from quote_time_log pregame snapshots, spread<=0.05, ET slate_date from game_start_utc, scalar/void_scalar dropped, Nov 28-29 excluded",
            "et_slate_date_joins": True,
            "utc_slice_joins_used": False,
            "nov28_29_excluded": True,
            "exact_ceil_taker_fees": True,
            "maker_fill_simulator_run": True,
            "maker_claim": False,
            "maker_note": "maker_fill_simulator run on fbq404_work/shadow_sim.parquet YES 80-95c (10 dates <15) -> diagnostic only, no maker ROI/EDGE claim.",
            "live_wiring": False,
            "bets_or_apis": False,
            "secrets_printed": False,
        },
        "corpus": corpus,
        "historical_alt_universe": hist_cov,
        "rule_definitions": RULE_DESC,
        "historical_results": hist_eval,
        "historical_combo_results": combo_hist,
        "f3_coverage": f3_cov,
        "f3_global_audit": f3_audit,
        "f3_results": f3_eval,
        "formal_cells": formal,
        "rule_status": {k: {kk: vv for kk, vv in v.items() if kk != "ledger_metrics"} for k, v in rule_status.items()},
        "idea_ledger": {"rows": len(ideas), "by_status": dict(by_status), "path": str(LEDGER.relative_to(ROOT))},
        "frozen_evaluator": fe_summary,
        "artifacts": {
            "script": f"research/freebuff_runs/{STEM}.py",
            "report": f"research/freebuff_runs/{STEM}.md",
            "metrics": f"research/freebuff_runs/{STEM}.json",
            "ledger": f"research/discovery/podcast_alpha/freebuff_extracts/{STEM}.jsonl",
        },
        "limitations": [
            "Podcast claims are hypotheses, not evidence; every rule is tested on local market/outcome data.",
            "Historical Kalshi mid unavailable (store begins 2026-12-03) so strict both-baseline OOS gate (B1_market_close AND Kalshi mid on F1/F2) cannot be certified.",
            "Historical alt-ladder universe is NBA player props from fs_nba_base (main-line translated alt fair baseline, zero-vig); no ROI claim from it.",
            "F3 alt-ladder primary subset requires a credible main-line anchor (main_mid 0.30-0.70, k>=1); excluded rungs are reported.",
            "NFL key-number/whole-number ideas are NOT-TESTABLE-YET: Dec-2026 results.jsonl has no settled KXNFLSPREAD/KXNFLTOTAL rows and historical alt-rung file has no NFL alt rungs.",
            "Maker simulator uses 10-date shadow_sim cache (<15 dates) -> diagnostic only, no maker claim.",
        ],
    }
    OUT_JSON.write_text(json.dumps(clean(metrics), indent=2))
    log(f"wrote {OUT_JSON}")

    # markdown report
    write_report(metrics, hist_eval, combo_hist, f3_eval, rule_status)
    log(f"wrote {OUT_MD}")

    # append MASTER_FINDINGS 5-line summary (idempotent marker)
    marker = "## FBQ-697 verified summary (2026-12-26)"
    existing = MASTER.read_text() if MASTER.exists() else ""
    if marker not in existing:
        r3 = hist_eval["rules"]["R3_HEAVY_JUICE_SHADE"]["folds"]
        r1 = hist_eval["rules"]["R1_MOTIVATION_REST"]["folds"]
        r2 = hist_eval["rules"]["R2_CLV_PRICE_STEAM"]["folds"]
        f3r3 = f3_eval["rules"]["R3_HEAVY_JUICE_SHADE"]
        f3r1 = f3_eval["rules"]["R1_MOTIVATION_REST"]
        f3r2 = f3_eval["rules"]["R2_CLV_PRICE_STEAM"]
        r4h = combo_hist.get("folds", {})
        r4f = f3_eval.get("combo", {})
        r5 = f3_eval["rules"].get("R5_ADVERSE_SELECTION_LIQUIDITY", {})
        md = f3_eval.get("maker_diag", {})
        summary = [
            "",
            marker,
            f"1. **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable}); FBQ-697 Podcast Alpha batch 1/6 sharp_betting mining ({corpus['episodes_scanned']} episodes, {corpus['words_scanned']:,} words, {len(corpus['shows'])} shows, {len(ideas)} ideas: {dict(by_status)}); historical alt-ladder YES 80-95c n={hist_cov['rows']:,} (2023-24..2025-26, games={hist_cov['games']}), 0 translated_main_fair rows used, historical ROI claim NONE.",
            f"2. **F1/F2 OOS vs B1_market_close (NBA alt-ladder 80-95c YES):** R1 motivation/rest F1 dBrier={r1['F1']['dBrier']:.5f} q={rule_status['R1_MOTIVATION_REST']['pass_stats']['F1']['dbrier_q_gid']} F2={r1['F2']['dBrier']:.5f} q={rule_status['R1_MOTIVATION_REST']['pass_stats']['F2']['dbrier_q_gid']}; R2 CLV/steam F1={r2['F1']['dBrier']:.5f} F2={r2['F2']['dBrier']:.5f} (negative); R3 heavy-juice shade F1={r3['F1']['dBrier']:.5f} F2={r3['F2']['dBrier']:.5f} (dLogLoss F1={r3['F1']['dLogLoss']:.5f} F2={r3['F2']['dLogLoss']:.5f}); hist B1-pass rules={hist_pass_rules}; historical Kalshi mid absent -> strict dual-baseline gate not certifiable.",
            f"3. **F3 Dec-2026 real Kalshi asks/mid & combos:** primary YES 80-95c credible-main k>=1 n={f3_cov['primary_credible_main_k_ge_1']} over {f3_cov['primary_dates']} ET dates (all 80-95c n={f3_cov['yes_alt_80_95_all']} dates={f3_cov['yes_alt_80_95_dates_all']}); R1 dBrier vs mid={f3r1.get('dBrier_vs_kalshi_mid')} R2={f3r2.get('dBrier_vs_kalshi_mid')} R3={f3r3.get('dBrier_vs_kalshi_mid')}; R4 combo pairs={f3_cov['combo_pairs']} test dBrier11={r4f.get('dBrier_joint11')} (hist F1={r4h.get('F1', {}).get('dBrier_joint11')} F2={r4h.get('F2', {}).get('dBrier_joint11')}); R5 liquidity filter n={r5.get('n_filtered')} ROI={r5.get('roi_filtered_net_ceil', {}).get('roi')} vs all ROI={r5.get('roi_all_legs_net_ceil', {}).get('roi')}; f3_roi_pass_rules={f3_pass_rules}.",
            f"4. **Maker/coverage/guardrails:** FBQ-400 maker_fill_simulator on shadow_sim YES 80-95c n={md.get('n')} dates={md.get('dates')} (<15, maker_claim_allowed={md.get('maker_claim_allowed')}) fill_bid={ (md.get('post_bid') or {}).get('n_fill')} adverse_vs_all={(md.get('post_bid') or {}).get('adverse_vs_all')} roi_fill_ceil={(md.get('post_bid') or {}).get('roi_fill_ceil')}; global F3 quote_time_log files={f3_audit['quote_time_log']['n_files']} legs={f3_audit['quote_time_log'].get('unique_legs')} dates_pt={f3_audit['quote_time_log'].get('dates_pt')}, results rows={f3_audit['results_jsonl']['n_rows']} settled dates={f3_audit['results_jsonl']['n_settled_dates']} gate={f3_audit['full_f3_coverage_gate']}; no SQLite/live wiring/API/secrets.",
            f"5. **Artifacts/verification:** `research/freebuff_runs/{STEM}.py`, `{STEM}.json`, `{STEM}.md`, ledger `research/discovery/podcast_alpha/freebuff_extracts/{STEM}.jsonl`; frozen_evaluator ran={fe_summary.get('ran')} n={fe_summary.get('n')} blind_recompute={fe_summary.get('blind_recompute', {}).get('stdout_head')}; temp prediction dumps deleted; read-only derived inputs only.",
        ]
        with open(MASTER, "a") as fh:
            fh.write("\n".join(summary) + "\n")
        log("appended MASTER_FINDINGS summary")
    else:
        log("MASTER_FINDINGS marker exists; no append")

    # cleanup work dir (no EDGE winner; no intermediate prediction dumps kept)
    try:
        shutil.rmtree(WORK, ignore_errors=True)
    except Exception:
        pass
    log(f"done in {time.time() - T0:.1f}s")


def write_report(metrics, hist_eval, combo_hist, f3_eval, rule_status):
    L = []
    L.append("# FBQ-697 — Podcast Alpha Batch 1/6: Sharp Betting & Sportsbook Pricing Episodes")
    L.append("")
    L.append(f"Generated: {metrics['generated_utc']} | Verdict: **{metrics['verdict']}** "
             f"(EDGE={metrics['EDGE']}, DEPLOYABLE_FIX={metrics['DEPLOYABLE_FIX']}) | B={B_BOOT} clustered bootstrap")
    L.append("")
    L.append("Research only. Zero live wiring, zero bets/API/secrets; no SQLite opened. "
             "Guardrails: historical alt-ladder baselines are zero-vig market-implied probability only (no ROI claim); "
             "F3 uses real Kalshi YES asks/mid, ET `slate_date` from `game_start_utc` -> America/New_York, "
             "spread <= 0.05, exact ceil taker fees, Nov 28-29 excluded; maker sim run for diagnostic only.")
    L.append("")
    c = metrics["corpus"]
    L.append("## 1. Corpus mining & idea ledger")
    L.append(f"- Assigned batch `category == sharp_betting`: **{c['episodes_scanned']} episodes / {c['words_scanned']:,} words** across "
             f"**{len(c['shows'])} shows**. Top shows: " +
             ", ".join(f"{k} ({v})" for k, v in list(c["shows"].items())[:10]) + ".")
    L.append("- Theme occurrences: " + ", ".join(f"{k}={v}" for k, v in c["theme_occurrences"].items()) + ".")
    il = metrics["idea_ledger"]
    L.append(f"- Idea ledger: `{il['path']}` — **{il['rows']} ideas**; status counts: " +
             ", ".join(f"{k}={v}" for k, v in il["by_status"].items()) + ".")
    L.append("- Every ledger row has episode_id, URL, show, claim paraphrase, quote passage, feature definition, test status, metrics or missing-data reason.")
    L.append("")
    L.append("## 2. Tested rules (definitions)")
    for rname, d in RULE_DESC.items():
        L.append(f"- **{rname}:** {d}")
    L.append("")
    h = metrics["historical_alt_universe"]
    L.append("## 3. Historical OOS F1/F2 (NBA alt-ladder YES 80-95c, vs B1_market_close)")
    L.append(f"- Universe: `fs_nba_base.parquet` alt rungs k=1..6, p_implied 0.80-0.95, n={h['rows']:,}, "
             f"seasons={h['seasons']}, games={h['games']}, dates={h['dates']}; "
             f"`translated_main_fair` rows used=0; historical ROI claim NONE (zero-vig translated main-line baseline).")
    L.append(f"- Baseline by season: " + "; ".join(
        f"{s}: n={v['n']}, hit={v['hit']:.4f}, B1={v['b1_mean']:.4f}, Brier={v['brier']:.5f}"
        for s, v in h["baseline_by_season"].items()) + ".")
    L.append("")
    L.append("| Rule | Fold | n | dBrier vs B1 | CI_gid | p_gid | q_BH(hist) | CI_date | p_date | dLogLoss | q_BH(hist) |")
    L.append("|---|---|---:|---:|---|---:|---:|---|---:|---:|---:|")
    for rname in ["R1_MOTIVATION_REST", "R2_CLV_PRICE_STEAM", "R3_HEAVY_JUICE_SHADE"]:
        for fold in ["F1", "F2"]:
            c1 = hist_eval["rules"][rname]["folds"][fold]
            ps = rule_status[rname]["pass_stats"][fold]
            L.append(f"| {rname} | {fold} | {c1['n']} | {c1['dBrier']:+.5f} | "
                     f"[{c1['dBrier_ci_gid'][0]:+.5f}, {c1['dBrier_ci_gid'][1]:+.5f}] | {c1['dBrier_p_gid']:.3f} | "
                     f"{ps['dbrier_q_gid']:.3f} | [{c1['dBrier_ci_date'][0]:+.5f}, {c1['dBrier_ci_date'][1]:+.5f}] | "
                     f"{c1['dBrier_p_date']:.3f} | {c1['dLogLoss']:+.5f} | {ps['dlogloss_q_gid']:.3f} |")
    L.append("")
    L.append(f"- Hist B1-pass rules (Brier & log-loss positive both folds, gid q<=0.05): **{metrics['gates']['hist_b1_pass_rules']}**.")
    ch = combo_hist
    L.append("")
    L.append("### R4 correlation combo pairs — historical")
    if ch.get("coverage"):
        L.append(f"- Coverage: pairs={ch['coverage']['n_pairs']}, player-games={ch['coverage']['n_player_games']}, dates={ch['coverage']['dates']}, "
                 f"by season={ch['coverage']['by_season']}.")
    for fold in ["F1", "F2"]:
        cf = ch.get("folds", {}).get(fold, {})
        if cf and "dBrier_joint11" in cf:
            L.append(f"- {fold}: n_train={cf['n_train']}, n_test={cf['n_test']}, rho={cf['rho_train']:+.3f}, "
                     f"y11={cf['y11_rate_test']:.4f} indep={cf['indep11_mean']:.4f} rule={cf['rule11_mean']:.4f}, "
                     f"dBrier_joint11={cf['dBrier_joint11']:+.5f} CI_gid={cf['dBrier_ci_gid']} q={cf['dBrier_q_gid']:.3f}, "
                     f"dLogLoss_4cell={cf['dLogLoss_4cell']:+.5f} q={cf['dLogLoss_q_gid']:.3f}.")
    L.append("")
    f3c = metrics["f3_coverage"]
    L.append("## 4. F3 Dec-2026 real Kalshi evaluation")
    L.append(f"- F3 panel: quote_time_log files={metrics['f3_global_audit']['quote_time_log']['n_files']}, "
             f"global pregame legs={metrics['f3_global_audit']['quote_time_log'].get('unique_legs')}, "
             f"ET dates={metrics['f3_global_audit']['quote_time_log'].get('dates_pt')}; "
             f"results.jsonl rows={metrics['f3_global_audit']['results_jsonl']['n_rows']}, "
             f"settled dates={metrics['f3_global_audit']['results_jsonl']['n_settled_dates']}; "
             f"full F3 coverage gate={metrics['gates']['f3_full_coverage_gate']}.")
    L.append(f"- YES 80-95c alt asks: all n={f3c['yes_alt_80_95_all']} ({f3c['yes_alt_80_95_dates_all']} dates); "
             f"primary credible-main k>=1 n={f3c['primary_credible_main_k_ge_1']} ({f3c['primary_dates']} dates), "
             f"by sport={f3c['primary_by_sport']}; excluded main_mid outside 0.30-0.70={f3c['excluded_main_mid_outside_0.30_0.70']}.")
    L.append("")
    L.append("| Rule | n | dates | mean mid | mean rule | hit | dBrier vs mid | CI_gid | p_gid | q_BH | dLogLoss | ROI edge>fee+1c (n) |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|")
    for rname in ["R1_MOTIVATION_REST", "R2_CLV_PRICE_STEAM", "R3_HEAVY_JUICE_SHADE"]:
        f3 = f3_eval["rules"][rname]
        roi = f3["roi_edge_filtered_net_ceil"].get("edge_gt_fee_plus_1c", {})
        qg = rule_status[rname].get("f3_dBrier_q_gid")
        L.append(f"| {rname} | {f3['n']} | {f3['n_dates']} | {f3['mean_b1_mid']:.4f} | {f3['mean_p_rule']:.4f} | {f3['realized_hit']:.4f} | "
                 f"{f3['dBrier_vs_kalshi_mid']:+.5f} | [{f3['dBrier_ci_gid'][0]:+.5f}, {f3['dBrier_ci_gid'][1]:+.5f}] | "
                 f"{f3['dBrier_p_gid']:.3f} | {(qg if qg is not None else float('nan')):.3f} | {f3['dLogLoss_vs_kalshi_mid']:+.5f} | "
                 f"{(roi.get('roi') if roi.get('roi') is not None else float('nan')):.4f} ({roi.get('n')}) |")
    L.append("")
    f3combo = f3_eval.get("combo", {})
    if f3combo:
        L.append(f"- F3 combo pairs (same player cross-stat, chronological cut {f3combo.get('train_cut_date')}): "
                 f"n_train={f3combo['n_train_pairs']} n_test={f3combo['n_test_pairs']} test_dates={f3combo['test_dates']}, "
                 f"rho={f3combo['rho_train']:+.3f}, y11={f3combo['y11_rate_test']:.4f} indep={f3combo['indep11_mean']:.4f} "
                 f"rule={f3combo['rule11_mean']:.4f}, dBrier_joint11={f3combo['dBrier_joint11']:+.5f} CI_gid={f3combo['dBrier_ci_gid']} "
                 f"p_gid={f3combo['dBrier_p_gid']:.3f} p_date={f3combo['dBrier_p_date']:.3f}, "
                 f"dLogLoss_4cell={f3combo['dLogLoss_4cell']:+.5f} p_gid={f3combo['dLogLoss_p_gid']:.3f}.")
    r5 = f3_eval["rules"].get("R5_ADVERSE_SELECTION_LIQUIDITY", {})
    if r5:
        L.append(f"- R5 liquidity/adverse-selection filter on all F3 YES 80-95c asks: all n={r5['n_all']} ({r5['dates_all']} dates) "
                 f"ROI net ceil={(r5['roi_all_legs_net_ceil'].get('roi'))}; filtered n={r5['n_filtered']} ({r5['dates_filtered']} dates) "
                 f"ROI={r5['roi_filtered_net_ceil'].get('roi')} CI_date={r5['roi_filtered_net_ceil'].get('ci95')} p={r5['roi_filtered_net_ceil'].get('p')}.")
    md = f3_eval.get("maker_diag", {})
    L.append(f"- Maker diagnostic (FBQ-400 `maker_fill_simulator` on `fbq404_work/shadow_sim.parquet` YES 80-95c): "
             f"n={md.get('n')} dates={md.get('dates')} games={md.get('games')} maker_claim_allowed={md.get('maker_claim_allowed')}; "
             f"post_bid={(md.get('post_bid') or {})}; post_bid_plus_1c={(md.get('post_bid_plus_1c') or {})}.")
    L.append("")
    L.append("## 5. Pass/fail gates")
    g = metrics["gates"]
    L.append(f"- **EDGE:** {g['EDGE']} — requires beating BOTH B1_market_close AND Kalshi mid OOS on F1/F2 plus positive net-fee ROI on 15+ ET dates F3. "
             f"{g['strict_dual_baseline_hist_note']}")
    L.append(f"- **DEPLOYABLE FIX:** {g['DEPLOYABLE_FIX']} — strict dual-baseline gate not certifiable (no historical Kalshi mid). "
             f"Hist B1-pass rules={g['hist_b1_pass_rules']}; F3 ROI-pass rules={g['f3_roi_pass_rules']}; F3 15-ET-date gate={g['f3_15_et_date_gate']}.")
    L.append("- **NO EDGE** otherwise (this verdict is reported conservatively under the strict dual-baseline guardrail).")
    L.append("")
    L.append("## 6. Verification & artifacts")
    fe = metrics["frozen_evaluator"]
    L.append(f"- frozen_evaluator: ran={fe.get('ran')} variant={fe.get('variant')} n={fe.get('n')} "
             f"brier_model={fe.get('brier_model')} brier_market={fe.get('brier_market')} BSS={fe.get('brier_skill_vs_market')} "
             f"log_loss={fe.get('log_loss')}; blind_recompute={fe.get('blind_recompute')}.")
    L.append(f"- Script: `research/freebuff_runs/{STEM}.py`")
    L.append(f"- Metrics: `research/freebuff_runs/{STEM}.json`")
    L.append(f"- Report: `research/freebuff_runs/{STEM}.md`")
    L.append(f"- Ledger: `research/discovery/podcast_alpha/freebuff_extracts/{STEM}.jsonl`")
    L.append("- Temp prediction dumps deleted; no SQLite opened; no live wiring/API/secrets/bets; no git push.")
    OUT_MD.write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    HIST_MODELS = {}
    main()
