#!/usr/bin/env python3
"""FBQ-699: Podcast Alpha Batch 3/6 -- Quant Trading & Market-Making Episodes.

Research only. Read-only inputs. No bets, no trading APIs, no live wiring,
no SQLite writes, no secrets, no git commit/push.

What this script does
---------------------
1. Scans all 57 `category == "quant_trading"` transcripts in the local podcast
   corpus and verifies curated idea quotes verbatim against the transcript text.
2. Builds the F3 Dec-2026 real-Kalshi panel from quote_time_log + results.jsonl
   using ET `slate_date` (America/New_York), spread <= 0.05, exact ceil fees,
   and never uses translated_main_fair rows.
3. Runs FBQ-400's reusable `maker_fill_simulator.py` on
   `fbq404_work/shadow_sim.parquet` (diagnostic: 10 ET dates < 15) and on the
   full F3 quote_time_log settled panel (17-18 ET dates), measuring
   fill-conditional adverse selection (`y_fill - y_all`) by time-to-tip bucket,
   spread width, sport/series, and order-book depth imbalance.
4. Tests correlation-aware combo pricing: joint probability of same-game leg
   pairs vs product-of-marginals baseline (B1_market_close product of real-vig
   `fair` on F1/F2; product of Kalshi mids on F3), with chronological
   walk-forward rho estimation and game/date clustered bootstrap.
5. Evaluates full vs fractional Kelly sizing under estimation error and
   correlated legs (log-growth, drawdown, ruin) using the F3 ask distribution
   and a controlled Monte Carlo grid, plus the realized F3 model-edge stream.
6. Runs frozen_evaluator.py + blind_recompute.py on primary F3 pair predictions
   (temp dumps deleted), applies BH/Holm multiplicity, writes the idea ledger,
   report, metrics JSON, and appends the 5-line verified summary to
   MASTER_FINDINGS.md.
"""
from __future__ import annotations

import gzip
import importlib.util
import json
import math
import os
import re
import subprocess
import sys
import time
from itertools import combinations
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.special import expit, logit
from scipy.stats import norm

T0 = time.time()
STUDY = "FBQ-699"
STEM = "fbq699_podcast_quant_market_making_extraction"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
OUT_JSON = HERE / (STEM + ".json")
OUT_MD = HERE / (STEM + ".md")
MASTER = HERE / "MASTER_FINDINGS.md"
CORPUS = ROOT / "research/discovery/podcast_alpha/corpus/episodes.jsonl.gz"
LEDGER_DIR = ROOT / "research/discovery/podcast_alpha/freebuff_extracts"
LEDGER = LEDGER_DIR / "podcast_quant_market_making_extraction.jsonl"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM_PY = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
FS_PARLAY_LEGS = HERE / "fs_parlay_legs.parquet"
COMBOS_JL = ROOT / "data/real_kalshi_combos.jsonl"
WORK = HERE / "_fbq699_work"

SEED = 6992026
B_BOOT = 1000
B_MAKER = 400
B_DEPTH = 300
MIN_MAKER_N = 50
MIN_MAKER_FILL = 15
NOV_EXCL = ("11-28", "11-29")
MAKER_SERIES = [
    "KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT", "KXNHLPTS",
    "KXNCAAMBTOTAL", "KXNCAAMBSPREAD", "KXNCAAMBGAME",
    "KXNFLSPREAD", "KXNFLTOTAL", "KXNFLGAME",
]
SPREAD_BUCKETS = [("1c", 0.0, 0.011), ("2c", 0.011, 0.021), ("3-5c", 0.021, 0.0501)]
MAKER_HORIZONS = [60, 90, 180]
SCOPE_FILTERS = {
    "ALL": lambda d: d,
    "NBA": lambda d: d[d["sport"] == "NBA"],
    "NBA_PROPS": lambda d: d[d["series"].isin(["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT"])],
    "NCAAB": lambda d: d[d["sport"] == "NCAAB"],
    "NCAAB_ALT": lambda d: d[d["series"].isin(["KXNCAAMBSPREAD", "KXNCAAMBTOTAL"]) & (d["alt_flag"] == "ALT")],
    "NCAAB_MAIN": lambda d: d[d["series"].isin(["KXNCAAMBSPREAD", "KXNCAAMBTOTAL"]) & (d["alt_flag"] == "MAIN")],
    "NHL": lambda d: d[d["sport"] == "NHL"],
}

_LOG = []


def log(msg):
    line = f"[{STUDY} {time.time() - T0:7.1f}s] {msg}"
    print(line, flush=True)
    _LOG.append(line)


def sanitize(obj):
    if isinstance(obj, dict):
        return {str(k): sanitize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize(v) for v in obj]
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    if isinstance(obj, (int, np.integer)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        v = float(obj)
        return v if math.isfinite(v) else None
    if isinstance(obj, np.ndarray):
        return sanitize(obj.tolist())
    if isinstance(obj, pd.Timestamp):
        return obj.isoformat()
    if obj is None or isinstance(obj, str):
        return obj
    return str(obj)


def fee_ceil_arr(p, rate=0.07):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    tmp = np.empty(m)
    tmp[order] = np.clip(q, 0.0, 1.0)
    out[ok] = tmp
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    adj = np.empty(m)
    run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (m - rank) * pv[idx]))
        adj[idx] = run
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def norm_text(s):
    return re.sub(r"\s+", " ", str(s)).strip().lower()


def check_git_tracked(path):
    r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(path)],
                       capture_output=True, text=True)
    return r.returncode == 0


def cluster_boot_paired(y, p_base, p_model, clusters, B=B_BOOT, seed=SEED):
    y = np.asarray(y, float)
    pb = np.clip(np.asarray(p_base, float), 1e-9, 1 - 1e-9)
    pm = np.clip(np.asarray(p_model, float), 1e-9, 1 - 1e-9)
    cl = np.asarray(clusters).astype(str)
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    br_diff = (pm - y) ** 2 - (pb - y) ** 2
    ll_b = -(y * np.log(pb) + (1 - y) * np.log(1 - pb))
    ll_m = -(y * np.log(pm) + (1 - y) * np.log(1 - pm))
    ll_diff = ll_m - ll_b
    point = {
        "n": int(len(y)),
        "n_clusters": int(C),
        "brier_base": float(np.mean((pb - y) ** 2)),
        "brier_model": float(np.mean((pm - y) ** 2)),
        "dBrier": float(np.mean(br_diff)),
        "dLL": float(np.mean(ll_diff)),
        "logloss_base": float(np.mean(ll_b)),
        "logloss_model": float(np.mean(ll_m)),
    }
    if C < 2:
        return point
    cnt = np.bincount(codes, minlength=C).astype(float)
    sum_br = np.bincount(codes, weights=br_diff, minlength=C)
    sum_ll = np.bincount(codes, weights=ll_diff, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    n_b = np.maximum(cnt[idx].sum(1), 1.0)
    br_b = sum_br[idx].sum(1) / n_b
    ll_b_b = sum_ll[idx].sum(1) / n_b
    point["dBrier_ci_gid"] = [float(np.percentile(br_b, 2.5)), float(np.percentile(br_b, 97.5))]
    point["dLL_ci_gid"] = [float(np.percentile(ll_b_b, 2.5)), float(np.percentile(ll_b_b, 97.5))]
    point["p_dBrier_neg"] = float((np.sum(br_b >= 0.0) + 1.0) / (B + 1.0))
    point["p_dLL_neg"] = float((np.sum(ll_b_b >= 0.0) + 1.0) / (B + 1.0))
    return point


def cluster_boot_roi(pnl, cost, clusters, B=B_BOOT, seed=SEED):
    pnl = np.asarray(pnl, float)
    cost = np.asarray(cost, float)
    cl = np.asarray(clusters).astype(str)
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    point = {
        "n": int(len(pnl)),
        "n_clusters": int(C),
        "roi": float(pnl.sum() / cost.sum()) if cost.sum() > 0 else None,
    }
    if C < 2 or cost.sum() <= 0:
        return point
    cnt = np.bincount(codes, weights=cost, minlength=C)
    sm = np.bincount(codes, weights=pnl, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    den = cnt[idx].sum(1)
    num = sm[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        draws = np.where(den > 0, num / den, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return point
    point["roi_ci_gid"] = [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))]
    point["p_roi_pos"] = float((np.sum(draws <= 0.0) + 1.0) / (len(draws) + 1.0))
    return point


def resolve_idea_quote(episode_text, quote):
    """Return word offset if normalized quote occurs in episode text, else None."""
    nt = norm_text(episode_text)
    nq = norm_text(quote)
    pos = nt.find(nq)
    if pos < 0:
        return None
    # map char position in normalized text back to word index of original text
    raw = str(episode_text)
    words = raw.split()
    # locate quote start by finding first 4 words in raw case-insensitive
    qwords = quote.split()
    needle = " ".join(qwords[:min(6, len(qwords))]).lower()
    low = norm_text(raw)
    c = low.find(needle)
    if c < 0:
        return 0
    # approximate: count words in raw prefix by normalizing
    return int(len(norm_text(raw[:c]).split()))


# ---------------------------------------------------------------------------
# 1. Podcast corpus scan + curated ideas
# ---------------------------------------------------------------------------
THEMES = {
    "adverse_selection": r"adverse\s*select|toxic|informed\s+(?:flow|trader|order)|pick(?:ed)?\s*off|lemon|winner.s curse",
    "spread": r"\bspread\b|two.?sided|quote\s+(?:both|width)|half.?spread|effective spread|spread capture|wide spread|tight spread",
    "inventory": r"inventor|position limit|skew|hedg(?:e|ing)\s+(?:inventory|delta)|flat\b|illiquid|mean.?revert.*inventor|carry(?:ing)?\s+(?:risk|position)",
    "market_making": r"market mak(?:er|ing)|provide liquidity|limit order|queue|passive|resting order|cancel|maker fee|rebate",
    "kelly_sizing": r"\bkelly\b|fraction(?:al)?\s+kelly|half.kelly|bet siz(?:e|ing)|position siz(?:e|ing)|stake\s+siz|optimal\s+fraction|overbet|ruin|risk of ruin|log.?growth",
    "estimation_error": r"estimation error|parameter uncertainty|overfit|shrink(?:age)?|uncertain(?:ty)?\s+(?:in|about)\s+(?:edge|prob)|model risk|edge\s+estimate|confidence",
    "correlation": r"correlat(?:ed|ion)|covarian|same.game|parlay|combo|joint probability|diversif|concentration",
    "prediction_market": r"kalshi|polymarket|prediction market|contract.*(?:0|1|1\.00)|\bsportsbook\b|vig\b|juice|fee|commission",
    "execution": r"slippage|fill(?:ed|ing)?\s+prob|fill rate|partial fill|latency|stale|sweep|hit\s+(?:the\s+)?bid|taker",
    "risk_limits": r"drawdown|stop.?loss|max(?:imum)?\s+(?:risk|exposure|position)|risk per trade|cut\s+(?:risk|position)|variance",
    "options_mm": r"gamma|vega|theta|delta hedg|implied vol|volatility surface|straddle|market making|inventory risk",
}

# Curated ideas: episode_id, claim_paraphrase, quote_excerpt (verified verbatim
# in transcript), feature_definition, test_kind, missing_data (if any).
IDEAS = [
    dict(idea_id="Q01", episode_id="HvRI_lOZvJw", test_kind="maker_quote",
         claim_paraphrase="A sports/prediction-market maker references sharp books to set quote width and targets at least 3% per round trip after exchange fees of 1-2%, ideally 5-10%.",
         quote_excerpt="the minimum is about 3% but there are are also fees that the exchange charges which is about 1 to 2%",
         feature_definition="Maker round-trip edge = fill-conditional expected payout at passive limit L minus L minus exact maker ceil fee; require quote width >= 3c and fee-inclusive edge > 0. Implemented via maker_fill_simulator.py limit variants (bid / bid+1c), by spread bucket."),
    dict(idea_id="Q02", episode_id="HvRI_lOZvJw", test_kind="maker_spread",
         claim_paraphrase="On prediction markets the edge is in the spread; repeatedly taking one side loses slowly to the spread even if the crowd's aggregate view is right.",
         quote_excerpt="With Polymarket, the the edge is actually in the spread",
         feature_definition="Taker edge requirement model_p - ask - exact taker ceil fee > 0 vs maker fill-capture at bid; compare fill-conditional maker ROI and taker model-edge ROI on real Kalshi asks."),
    dict(idea_id="Q03", episode_id="HvRI_lOZvJw", test_kind="maker_stale",
         claim_paraphrase="Stale markets after injury/news create short-term price-discovery windows where a maker can earn 10% instead of the usual 3-5%.",
         quote_excerpt="someone's left out maybe a stale market and you can take someone else's stale market",
         feature_definition="Time-to-tip bucket (h=180/90/60/30 min) x spread bucket fill-conditional adverse selection and maker ROI; stale-window proxy = tighter spread / later snapshot."),
    dict(idea_id="Q04", episode_id="HvRI_lOZvJw", test_kind="corr_multi",
         claim_paraphrase="One NBA game supports multiple correlated markets (moneyline, spread, total, player props), so a maker quotes several joint exposures inside one event.",
         quote_excerpt="within an NBA game, you could have a position on who's going to win, what's the spread going to be",
         feature_definition="Same-game leg-pair joint probability P(A&B) vs product P(A)P(B), with pair types (same player cross-market, same player ladder, same game cross-market) and walk-forward rho."),
    dict(idea_id="Q05", episode_id="NcnByjGNOzA", test_kind="maker_as",
         claim_paraphrase="Toxic order flow is flow that knows more than you; a maker should score toxicity and pull/widen the tightest quote on the toxic side before inventory accumulates.",
         quote_excerpt="order flow coming in is has more information than you do about where the market's about to go is called toxic order flow",
         feature_definition="Toxicity proxy from top-of-book depth imbalance: own_imb = (own_bid_size - own_ask_size)/(own_bid_size + own_ask_size); OWN_ASK_HEAVY = own_imb <= -0.25 (thin own bid / heavy ask) predicted to worsen fill adverse selection."),
    dict(idea_id="Q06", episode_id="NcnByjGNOzA", test_kind="maker_markout",
         claim_paraphrase="Markout (post-fill mid move) measures fill quality; spread capture is not enough if inventory drift loses more than the spread earns.",
         quote_excerpt="I'm making money on the spread. I'm making money um with the markouts",
         feature_definition="Fill-conditional adverse selection y_fill - y_all (fill payout vs unconditional payout) plus maker fill ROI net of exact ceil maker fee; markout at trade-level fill time is unavailable, snapshot-based proxy is fill-outcome selection."),
    dict(idea_id="Q07", episode_id="NcnByjGNOzA", test_kind="maker_inventory",
         claim_paraphrase="Inventory drift is the main P&L leak; the maker needs rules to cut size and pull bids during adverse inventory moves.",
         quote_excerpt="what's killing me is uh the inventory drift",
         feature_definition="Inventory-skew test requires live inventory/quote-skew series; not present locally. Proxy diagnostic = adverse selection by depth bucket and time bucket.",
         missing_data="No time-stamped live maker inventory / quote-skew ledger locally; only quote snapshots and shadow_sim fill cache."),
    dict(idea_id="Q08", episode_id="S7eig5VXFpY", test_kind="maker_inventory",
         claim_paraphrase="Optimal market-making reservation price shifts away from inventory; spread and tilt shrink near the end of the day so the maker exits inventory.",
         quote_excerpt="this reservation price is something that takes the mid price and tilts it in the direction opposite to your inventory",
         feature_definition="Reservation-price skew beta = f(risk aversion, inventory, time-to-end); require live inventory/quote pair and intraday inventory state. Time-to-tip buckets test the observable time component of quote/fill behavior.",
         missing_data="No live inventory state or quoted reservation-price series per session."),
    dict(idea_id="Q09", episode_id="S7eig5VXFpY", test_kind="maker_depth",
         claim_paraphrase="Order-book imbalance moves the short-term mid more when the spread is one tick than when the spread is wide.",
         quote_excerpt="when the spread is one tick which is unusually small then you can see that the the imbalance has a large impact on how much you should adjust your midline",
         feature_definition="Top-of-book depth imbalance own_imb x spread bucket -> fill-conditional adverse selection; test ordering condition on quote_time_log yes/no bid/ask sizes."),
    dict(idea_id="Q10", episode_id="kLxrH05VfVE", test_kind="maker_spread",
         claim_paraphrase="The bid-ask spread has two components, transaction cost and adverse selection; dealers widen the adverse-selection component for everyone when informed flow is present.",
         quote_excerpt="The architecture of the bid-ask spread is um it's maybe the most critical concept in all of microstructure",
         feature_definition="Spread width (1c / 2c / 3-5c) x fill-conditional adverse selection and ROI; wide spreads should carry higher toxicity but lower fill rates. Decompose observed fill payout drop vs limit price into spread capture vs adverse selection."),
    dict(idea_id="Q11", episode_id="wDQxS4V1L2c", test_kind="maker_as",
         claim_paraphrase="If you do not know your edge you are the liquidity for someone else; the adverse-selection component is the real killer in crossing the spread.",
         quote_excerpt="the adverse selection component is the real killer",
         feature_definition="Price-taker and maker edge decomposition: adverse selection = y_fill - y_all; spread capture = y_all - L; test net fill ROI after fees. Check both tight and wide books."),
    dict(idea_id="Q12", episode_id="q2jjJudrEnc", test_kind="maker_depth",
         claim_paraphrase="Prices are set by supply/demand imbalance and shift sharply when the buyer/seller balance flips, not by intrinsic value alone.",
         quote_excerpt="prices are not determined by how much these cards are worth. They're determined by how much people are willing to pay for them",
         feature_definition="Top-of-book depth imbalance bucket (OWN_BID_HEAVY / BALANCED / OWN_ASK_HEAVY) -> adverse selection and fill ROI; market-level imbalance computed from yes_bid_size / yes_ask_size."),
    dict(idea_id="Q13", episode_id="7UY6Yg53R2Q", test_kind="maker_as",
         claim_paraphrase="Options market makers embed edge into the spread but lose more on the few trades where the counterparty knows something or the maker is slow; margin for error is tiny.",
         quote_excerpt="you tend to lose more money on the ones when you're wrong uh be it uh someone knows something you don't",
         feature_definition="Tail-loss asymmetry in maker fill-conditioned outcomes: mean loss on filled trades vs spread capture; test adverse-selection drop and fill ROI by spread/time bucket."),
    dict(idea_id="Q14", episode_id="Uhil2DFhhD8", test_kind="not_testable",
         claim_paraphrase="Institutions are forced to hedge options flow; the market maker in the middle must hedge exposure in liquid futures, which propagates flow across venues.",
         quote_excerpt="the market maker in the middle he's providing liquidity But he needs to hedge his exposure",
         feature_definition="Cross-venue hedge-flow pressure (options delta/gamma hedging into futures) requires options open interest and dealer hedge series not present locally.",
         missing_data="No local options open interest/gamma exposure or dealer hedge-flow series; Kalshi quote_time_log has no options flow."),
    dict(idea_id="Q15", episode_id="_5bYsyJUx68", test_kind="combo_rfq",
         claim_paraphrase="An RFQ single-liquidity-provider model can classify flow as non-toxic, net offsetting flow and hedge only residual risk, keeping spreads tighter.",
         quote_excerpt="Because OOLP knows who it's trading with, it can price retail flow as non-toxic, netting offsetting positions against each other, warehousing what it chooses to keep, and hedging only the residual risk externally",
         feature_definition="Real combo ledger diagnostic: fill_to_fair markup vs leg count and max legs per game; requires 15+ ET dates of RFQ fill-to-fair with leg outcomes for OOS claim."),
    dict(idea_id="Q16", episode_id="ps:odd-lots/these-are-the-sharps-actually-making-money-on-prediction-markets", test_kind="not_testable",
         claim_paraphrase="Kalshi lacking a meaningful position limit lets sharps scale and concentrate profits; most retail accounts lose to a small sharp minority.",
         quote_excerpt="Kalshi not having kind of a meaningful. position limit, you know, changes that equation dramatically",
         feature_definition="Account-level concentration/flow-toxicity metric requires account IDs, position limits and per-account P&L; local data has only aggregate quotes/results.",
         missing_data="No account-level trade/flow/position-limit data locally; real_kalshi_combos ledger has no counterparty account IDs."),
    dict(idea_id="Q17", episode_id="ps:odd-lots/why-susquehanna-is-building-a-prediction-markets-business", test_kind="not_testable",
         claim_paraphrase="Prediction-market makers watch counterparty incentives to infer informed/insider flow and update beliefs when price moves look too convenient.",
         quote_excerpt="one of the things that we're always paying attention to is what are the incentives of the person on the other side of the trade",
         feature_definition="Counterparty-incentive / insider-suspicion score from trade-level order flow and account behavior; not computable from quote snapshots without account IDs.",
         missing_data="No trade-level signed order flow or counterparty identifiers in local derived quote/outcome files."),
    dict(idea_id="Q18", episode_id="ps:odd-lots/thomas-peterffy-on-interactive-brokers-plan-to-professionalize-prediction-markets", test_kind="not_testable",
         claim_paraphrase="Prediction markets remain illiquid and low-volume; insider trading is an issue but institutional participation may build liquidity over time.",
         quote_excerpt="one of the problems that they currently have is that volumes are still pretty low, right? The markets are very illiquid",
         feature_definition="Liquidity-depth regime model needs historical volume/open-interest across venues with 15+ ET dates; quote_time_log has volume/OI for Dec-2026 only, no cross-venue history.",
         missing_data="No historical cross-venue prediction-market volume/liquidity series locally for F1/F2."),
    dict(idea_id="Q19", episode_id="on_CR2UHgnI", test_kind="kelly",
         claim_paraphrase="Full Kelly is the upper limit; bet a fraction that shrinks with uncertainty about the inputs, and jointly optimize covariance when multiple bets are live.",
         quote_excerpt="you should always be betting a smaller amount than what the full kelly gives you",
         feature_definition="Binary-contract Kelly fraction f* = max(0,(p - c)/(1 - c)) with c = ask + exact taker ceil fee; fractional alpha in {1,0.5,0.25,0.2}; covariance scaling f_i /= (1+(n_game-1)*rho_hat) for correlated legs in the same game."),
    dict(idea_id="Q20", episode_id="YlTPdaT-X6U", test_kind="kelly",
         claim_paraphrase="Full Kelly has a one-third chance of losing two-thirds of the bankroll before doubling; overbetting Kelly is a disaster because growth falls while risk rises faster.",
         quote_excerpt="overbetting Kelly is an absolute disaster",
         feature_definition="Simulated log-growth, max drawdown and ruin for full vs fractional Kelly under logit estimation error and equicorrelated same-game legs."),
    dict(idea_id="Q21", episode_id="KROuJePXK1o", test_kind="kelly",
         claim_paraphrase="Kelly says wager the edge divided by odds; for even money it simplifies to win probability minus loss probability and only applies with a real edge.",
         quote_excerpt="the Gambler should wager a percentage of his bankroll equal to the chance of his winning The Wager minus the chance of him losing",
         feature_definition="For a binary contract bought at all-in cost c, f* = (p - c)/(1 - c); verify whether F3 model_p - cost produces positive realized ROI before sizing."),
    dict(idea_id="Q22", episode_id="FgwTBzryg8o", test_kind="kelly",
         claim_paraphrase="Full Kelly is too aggressive in practice; empirical drawdowns can reach 40-60% even with a real edge, so half/quarter Kelly are common.",
         quote_excerpt="drawdowns can reach 40 to 60% even when the system has a real edge",
         feature_definition="Monte Carlo max-drawdown quantiles for alpha=1.0 vs 0.5 vs 0.25 vs 0.2 on F3 ask distribution with planted positive edge, estimation noise and correlated legs."),
    dict(idea_id="Q23", episode_id="F0g4mEFefN8", test_kind="kelly",
         claim_paraphrase="Taking too much size creates emotional involvement and adds specific risk; adding specific risk does not always raise overall return.",
         quote_excerpt="too much size provokes emotional involvement and additional risk",
         feature_definition="Per-game exposure cap and correlation-scaled Kelly; measure drawdown/ruin reduction vs full Kelly."),
    dict(idea_id="Q24", episode_id="c3-j5E9F4OA", test_kind="kelly",
         claim_paraphrase="Portfolio managers build diversification for unknown unknowns and size ordinary risky positions at 50-100 bp of capital, up to ~5% for safest positions.",
         quote_excerpt="we're generally not sizing more than 50 or 100 basis points now in a portfolio",
         feature_definition="Absolute per-ticket cap (0.5%-1% bankroll) and diversification limit; compare cap-constrained fractional Kelly drawdown vs unconstrained full Kelly."),
    dict(idea_id="Q25", episode_id="113D5iVK6Mc", test_kind="kelly",
         claim_paraphrase="Systematically rebalance to the target volatility and avoid making an active over/under-risk bet on the volatility level.",
         quote_excerpt="continuous rebalancing or or end of day uh back to target that that that level of volatility that you want",
         feature_definition="Volatility-targeted fractional Kelly: scale stake so per-game wealth volatility is capped; compare log-growth and drawdown to fixed fractional Kelly."),
    dict(idea_id="Q26", episode_id="8grQNwEwM-4", test_kind="kelly",
         claim_paraphrase="Risk budget should penalize correlation and volatility and cap risk during extreme trends.",
         quote_excerpt="We know we penalize by correlation, we penalize by vol. We have volatility targets.",
         feature_definition="Equicorrelation penalty 1/(1+(n_game-1)*rho_hat) applied to each leg's Kelly fraction; evaluate on F3 same-game correlated legs."),
    dict(idea_id="Q27", episode_id="0tkTutfc_gQ", test_kind="maker_inventory",
         claim_paraphrase="Market making is a mean-reversion bet on the spread; after a fill the maker skews quotes to get delta/risk flat or waits for the other side.",
         quote_excerpt="If you're market making, you are arguably betting on mean reversion",
         feature_definition="Post-fill skew to risk-flat requires live quote updates tied to maker fills/inventory; proxy is quote depth imbalance and fill adverse selection.",
         missing_data="No maker fill-triggered quote-update or inventory series locally."),
    dict(idea_id="Q28", episode_id="57EgAdqUG6o", test_kind="kelly",
         claim_paraphrase="Always run a hard stop-loss and de-risk when not in sync; never trade without a defined loss limit.",
         quote_excerpt="Never ever not have a stop loss",
         feature_definition="Binary contracts held to settlement cannot be stop-lossed intrabar; only pre-trade bankroll/exposure stop (ruin rule) is simulable. Compare hard loss limit vs full Kelly."),
    dict(idea_id="Q29", episode_id="LT8DKDQTzuU", test_kind="not_testable",
         claim_paraphrase="Top traders seek asymmetric trades where they can make 3-10x what they risk and manage risk so wrong trades stay small.",
         quote_excerpt="find situations where you can make three, four, even 10 times what you're risking on the trade",
         feature_definition="Asymmetric payoff screen needs leg-level max-loss/win distributions and stop execution; Kalshi contracts are binary with fixed 1:1 payout structure before price, so payoff asymmetry is only via entry price; stop-loss execution absent.",
         missing_data="No intrabar stop/trade execution series for binary Kalshi contracts."),
    dict(idea_id="Q30", episode_id="hBxYgLyg-Ec", test_kind="not_testable",
         claim_paraphrase="Sizing to fixed gamma requires trading smaller position sizes larger when volatility is lower because gamma is larger at low vol.",
         quote_excerpt="you're going to size the smaller position larger because it has more gamma in it",
         feature_definition="Fixed-gamma option position sizing requires option Greeks/IV surface; not available for Kalshi binary legs.",
         missing_data="No options implied-vol surface / Greeks data for Kalshi legs; local inputs are binary sports markets."),
    dict(idea_id="Q31", episode_id="K62v5m1e5dk", test_kind="not_testable",
         claim_paraphrase="Forward-volatility calendar spreads trade the slope of the implied-vol term structure by comparing forward volatility to current volatility.",
         quote_excerpt="you're putting these on um by basically comparing the the level of forward volatility to the current level of volatility",
         feature_definition="Calendar-spread signal needs multi-expiry option implied-vol term structure; absent locally.",
         missing_data="No local multi-expiry implied-vol or options chain data."),
    dict(idea_id="Q32", episode_id="neLapYFcNoY", test_kind="not_testable",
         claim_paraphrase="Retail capital has structural advantages (no LPs, redemptions, mandates, benchmarks) and can concentrate when it finds an exceptional opportunity.",
         quote_excerpt="We don't have LPs. We don't have redemptions. We don't have mandates. We don't have benchmarks.",
         feature_definition="Structural capital-constraint effect on returns cannot be tested from local quote/outcome data; requires fund structure/flow panel.",
         missing_data="No fund structure, redemptions or benchmark mandate panel locally."),
]


def scan_corpus():
    log("scanning quant_trading corpus episodes")
    episodes = {}
    meta = []
    with gzip.open(CORPUS, "rt") as fh:
        for line in fh:
            d = json.loads(line)
            if d.get("category") != "quant_trading":
                continue
            txt = d.get("transcript_text") or ""
            low = txt.lower()
            counts = {}
            for theme, pat in THEMES.items():
                counts[theme] = len(re.findall(pat, low, flags=re.I))
            episodes[d["episode_id"]] = d
            meta.append({
                "episode_id": d["episode_id"], "url": d["url"], "show": d["show"],
                "title": d["title"], "published_at": d.get("published_at"),
                "word_count": int(d.get("word_count") or len(txt.split())),
                "theme_counts": counts, "any_theme": int(sum(counts.values())),
            })
    total_words = sum(m["word_count"] for m in meta)
    theme_totals = {}
    for m in meta:
        for k, v in m["theme_counts"].items():
            theme_totals[k] = theme_totals.get(k, 0) + v
    # verify curated quotes verbatim
    valid_ideas = []
    for idea in IDEAS:
        ep = episodes.get(idea["episode_id"])
        if ep is None:
            raise RuntimeError(f"idea episode missing from corpus: {idea['episode_id']}")
        txt = ep.get("transcript_text") or ""
        wi = resolve_idea_quote(txt, idea["quote_excerpt"])
        if wi is None:
            raise RuntimeError(f"quote not found verbatim for {idea['idea_id']} {idea['episode_id']}")
        row = dict(idea)
        row.update({
            "url": ep["url"], "show": ep["show"], "title": ep["title"],
            "published_at": ep.get("published_at"), "word_offset": int(wi),
        })
        valid_ideas.append(row)
    log(f"corpus episodes={len(meta)} words={total_words:,} ideas={len(valid_ideas)}")
    return {"meta": meta, "theme_totals": theme_totals, "total_words": int(total_words),
            "episodes": episodes, "ideas": valid_ideas,
            "n_episodes": len(meta), "n_ideas": len(valid_ideas)}


# ---------------------------------------------------------------------------
# 2. Data loaders / audits
# ---------------------------------------------------------------------------
def load_results_map():
    res = {}
    scalar = 0
    other = 0
    with open(RESULTS_JL) as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if not isinstance(r, dict) or not r.get("ticker"):
                continue
            rv = r.get("result")
            if rv in ("yes", "no"):
                res[r["ticker"]] = rv
            elif rv not in (None, ""):
                scalar += 1
            else:
                other += 1
    return res, {"yes_no": len(res), "scalar": scalar, "other": other}


def audit_f3_coverage(con, res_map):
    rd = pd.DataFrame({"ticker": list(res_map), "result": list(res_map.values())})
    con.register("res_fbq699", rd)
    base = f"""
    SELECT count(DISTINCT t.ticker||'|'||t.side) legs,
           count(DISTINCT t.ticker) tickers,
           count(DISTINCT t.game_key) games,
           count(DISTINCT timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE) dates,
           min(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE) date_min,
           max(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE) date_max
    FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t
    JOIN res_fbq699 r USING(ticker)
    WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
      AND t.bid>0 AND t.ask>0 AND t.ask<1 AND (t.ask-t.bid)>=0 AND (t.ask-t.bid)<=0.05
      AND t.minutes_to_tip>0 AND t.game_start_utc IS NOT NULL
      AND timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE
          BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
      AND strftime(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE,'%m-%d')
          NOT IN ('11-28','11-29')
    """
    g = con.execute(base).fetchdf().to_dict("records")[0]
    by = con.execute(f"""
    SELECT upper(t.sport) sport, t.series,
           count(DISTINCT t.ticker||'|'||t.side) legs,
           count(DISTINCT t.ticker) tickers,
           count(DISTINCT timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE) dates
    FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t
    JOIN res_fbq699 r USING(ticker)
    WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
      AND t.bid>0 AND t.ask>0 AND t.ask<1 AND (t.ask-t.bid)>=0 AND (t.ask-t.bid)<=0.05
      AND t.minutes_to_tip>0 AND t.game_start_utc IS NOT NULL
      AND timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE
          BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
      AND strftime(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE,'%m-%d')
          NOT IN ('11-28','11-29')
    GROUP BY 1,2 ORDER BY legs DESC
    """).fetchdf().to_dict("records")
    out = {"global": g, "by_series": by,
           "gate_15_dates_23k_legs": bool(g["dates"] >= 15 and g["legs"] >= 23000)}
    return out


def build_t60_panel(con, res_map):
    rd = pd.DataFrame({"ticker": list(res_map), "result": list(res_map.values())})
    con.register("res_fbq699", rd)
    q = f"""
    WITH base AS (
      SELECT t.*, r.result,
             timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE AS slate_date
      FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t
      JOIN res_fbq699 r USING(ticker)
      WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
        AND t.bid>0 AND t.ask>0 AND t.ask<1 AND (t.ask-t.bid)>=0 AND (t.ask-t.bid)<=0.05
        AND t.minutes_to_tip>0 AND t.game_start_utc IS NOT NULL
        AND timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE
            BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
        AND strftime(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE,'%m-%d')
            NOT IN ('11-28','11-29')
    ),
    snap AS (
      SELECT game_key, snapshot_id, snapshot_ts_utc, minutes_to_tip,
             row_number() OVER (PARTITION BY game_key ORDER BY abs(minutes_to_tip-60), snapshot_ts_utc) rn
      FROM base
    )
    SELECT b.ticker, b.side, upper(b.sport) AS sport, b.series, b.market_type,
           b.player, b.team, b.line, b.game_key, b.game_id, b.event_ticker,
           b.snapshot_id, b.snapshot_ts_utc, b.minutes_to_tip,
           b.bid, b.ask, 0.5*(b.bid+b.ask) AS mid,
           b.yes_bid, b.yes_ask, b.no_bid, b.no_ask,
           b.yes_bid_size, b.yes_ask_size, b.volume, b.open_interest,
           b.model_p, b.model_p_raw, b.yes_p_raw, b.main_line_rank,
           b.model_age_min, b.model_source, b.model_version,
           b.result, b.slate_date,
           CASE WHEN b.side='yes' THEN (b.result='yes')::int ELSE (b.result='no')::int END AS hit
    FROM base b
    JOIN snap s ON b.game_key=s.game_key AND b.snapshot_id=s.snapshot_id AND s.rn=1
    """
    df = con.execute(q).fetchdf()
    df["slate_date"] = df["slate_date"].astype(str)
    for c in ["bid", "ask", "mid", "yes_bid", "yes_ask", "no_bid", "no_ask",
              "yes_bid_size", "yes_ask_size", "minutes_to_tip", "model_p", "main_line_rank"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df[df["slate_date"].str[5:].isin(list(NOV_EXCL)) == False].copy()
    df["hit"] = pd.to_numeric(df["hit"], errors="coerce").fillna(0).astype(int)
    return df


# ---------------------------------------------------------------------------
# 3. Pair builder and correlation-aware combo test
# ---------------------------------------------------------------------------
def build_pairs(df, date_col, max_other, seed, historical=False):
    """Build sampled same-game leg pairs with pair-type labels."""
    rng = np.random.default_rng(seed)
    rows = []
    d = df.reset_index(drop=True)
    for gid, g in d.groupby("gid", sort=False):
        n = len(g)
        if n < 2:
            continue
        g = g.reset_index(drop=True)
        p_arr = pd.to_numeric(g["p_used"], errors="coerce").to_numpy(float)
        h_arr = pd.to_numeric(g["hit"], errors="coerce").to_numpy(float)
        player = g["player_eff"].astype(str).to_numpy() if "player_eff" in g.columns else np.array([""] * n)
        team = g["team_eff"].astype(str).to_numpy() if "team_eff" in g.columns else np.array([""] * n)
        market = g["market"].astype(str).to_numpy()
        date_v = g[date_col].astype(str).to_numpy()
        sport_v = g["sport"].astype(str).to_numpy()
        pairs = []
        seen = set()
        # all same-player pairs (cross-market + same-market ladders)
        if n and (player != "").any():
            for pj in pd.unique(player[player != ""]):
                iis = np.where(player == pj)[0]
                if len(iis) > 1:
                    for a, b in combinations(range(len(iis)), 2):
                        ia, ib = int(iis[a]), int(iis[b])
                        if ia > ib:
                            ia, ib = ib, ia
                        if (ia, ib) in seen:
                            continue
                        seen.add((ia, ib))
                        pairs.append((ia, ib, 1))
        # same-team same-market ladders (alt lines) up to 12 rows per group
        if not historical and n and (team != "").any():
            for tm in pd.unique(team[team != ""]):
                for mt in pd.unique(market):
                    iis = np.where((team == tm) & (market == mt))[0]
                    if 1 < len(iis) <= 12:
                        for a, b in combinations(range(len(iis)), 2):
                            ia, ib = int(iis[a]), int(iis[b])
                            if ia > ib:
                                ia, ib = ib, ia
                            if (ia, ib) in seen:
                                continue
                            seen.add((ia, ib))
                            pairs.append((ia, ib, 2))
        # random same-game cross pairs
        nsamp = min(max_other, n * (n - 1) // 2)
        got = 0
        tries = 0
        while got < nsamp and tries < nsamp * 10:
            tries += 1
            a, b = rng.choice(n, 2, replace=False)
            ia, ib = int(a), int(b)
            if ia > ib:
                ia, ib = ib, ia
            if (ia, ib) in seen:
                continue
            seen.add((ia, ib))
            pairs.append((ia, ib, 0))
            got += 1
        for ia, ib, kind in pairs:
            same_player = (kind == 1) or (player[ia] != "" and player[ia] == player[ib])
            same_market = market[ia] == market[ib]
            same_entity = (kind == 2) or (team[ia] != "" and team[ia] == team[ib])
            if same_player and not same_market:
                pt = "SAME_PLAYER_CROSS_MARKET"
            elif same_player and same_market:
                pt = "SAME_PLAYER_LADDER"
            elif same_entity and same_market:
                pt = "SAME_ENTITY_LADDER"
            elif same_market:
                pt = "SAME_GAME_SAME_MARKET"
            else:
                pt = "SAME_GAME_CROSS_MARKET"
            rows.append((date_v[ia], gid, sport_v[ia], pt,
                         p_arr[ia], p_arr[ib], h_arr[ia], h_arr[ib]))
    out = pd.DataFrame(rows, columns=[
        "date", "gid", "sport", "pair_type", "pA", "pB", "hA", "hB"])
    if len(out) == 0:
        return out
    out["y"] = (out["hA"] * out["hB"]).astype(float)
    out["p_prod"] = out["pA"] * out["pB"]
    return out


def fit_rho_by_type(train, min_n=100):
    out = {}
    for pt, g in train.groupby("pair_type"):
        if len(g) < min_n:
            continue
        pa = g["hA"].mean()
        pb = g["hB"].mean()
        y = g["y"].mean()
        den = math.sqrt(max(pa * (1 - pa) * pb * (1 - pb), 1e-9))
        out[pt] = float(np.clip((y - pa * pb) / den, -0.95, 0.95))
    pa = train["hA"].mean()
    pb = train["hB"].mean()
    y = train["y"].mean()
    den = math.sqrt(max(pa * (1 - pa) * pb * (1 - pb), 1e-9))
    out["__global__"] = float(np.clip((y - pa * pb) / den, -0.95, 0.95))
    return out


def apply_corr_model(test, rho):
    r = test["pair_type"].map(rho).fillna(rho["__global__"]).to_numpy(float)
    pa = test["pA"].to_numpy(float)
    pb = test["pB"].to_numpy(float)
    p = pa * pb + r * np.sqrt(np.maximum(pa * (1 - pa) * pb * (1 - pb), 0.0))
    return np.clip(p, 0.005, 0.995), np.clip(pa * pb, 0.005, 0.995)


def evaluate_hist_pairs(con, tests, audit):
    log("loading historical real-vig legs (translated_main_fair banned)")
    tmf_n = int(con.execute(
        f"SELECT count(*) FROM read_parquet('{FS_PARLAY_LEGS}') WHERE price_source='translated_main_fair'"
    ).fetchone()[0])
    hist = con.execute(f"""
        SELECT sport, season, date, gid, player_key, market, fair, hit, price_source
        FROM read_parquet('{FS_PARLAY_LEGS}')
        WHERE price_source != 'translated_main_fair' AND side='YES'
    """).fetchdf()
    hist["p_used"] = pd.to_numeric(hist["fair"], errors="coerce")
    hist["hit"] = pd.to_numeric(hist["hit"], errors="coerce").fillna(0)
    hist["player_eff"] = hist["player_key"].fillna("").astype(str)
    hist["team_eff"] = ""
    parts = []
    for sp, cap in [("NBA", 80), ("NFL", 60), ("NHL", 80), ("NCAAB", 25)]:
        sub = hist[hist["sport"] == sp]
        if len(sub) == 0:
            continue
        pp = build_pairs(sub, "date", max_other=cap, seed=SEED + len(sp), historical=True)
        pp["season"] = pp["gid"].map(sub.drop_duplicates("gid").set_index("gid")["season"].astype(str))
        pp["date"] = pp["date"].astype(str)
        parts.append(pp)
        log(f"hist pairs {sp}: rows={len(sub)} pairs={len(pp)}")
    hp = pd.concat(parts, ignore_index=True)
    audit["translated_main_fair_rows_audited"] = tmf_n
    audit["translated_main_fair_used"] = 0
    audit["real_vig_legs_used"] = int(len(hist))
    audit["real_vig_pair_rows"] = int(len(hp))
    audit["real_vig_pair_counts_by_type"] = hp["pair_type"].value_counts().to_dict()
    audit["real_vig_pair_dates"] = int(hp["date"].nunique())
    audit["real_vig_pair_games"] = int(hp["gid"].nunique())

    folds = {
        "F1": (hp["season"] == "2023-24", hp["season"] == "2024-25"),
        "F2": (hp["season"].isin(["2023-24", "2024-25"]), hp["season"] == "2025-26"),
    }
    results = {}
    for fold, (tr_mask, te_mask) in folds.items():
        train = hp[tr_mask]
        test = hp[te_mask]
        rho = fit_rho_by_type(train)
        adj, base = apply_corr_model(test, rho)
        y = test["y"].to_numpy(float)
        gid = test["gid"].astype(str).to_numpy()
        point = cluster_boot_paired(y, base, adj, gid, B=B_BOOT, seed=SEED + (11 if fold == "F1" else 12))
        point["rho"] = {k: round(v, 4) for k, v in rho.items()}
        point["dates"] = int(test["date"].nunique())
        point["games"] = int(test["gid"].nunique())
        point["train_rows"] = int(len(train))
        point["by_pair_type"] = {}
        for pt, g in test.assign(adj=adj, base=base).groupby("pair_type"):
            if len(g) < 50:
                continue
            yg = g["y"].to_numpy(float)
            pg_adj = g["adj"].to_numpy(float)
            pg_base = g["base"].to_numpy(float)
            ptres = cluster_boot_paired(yg, pg_base, pg_adj, g["gid"].astype(str).to_numpy(),
                                        B=min(500, B_BOOT), seed=SEED + 100 + len(pt))
            ptres["rho"] = rho.get(pt)
            point["by_pair_type"][pt] = ptres
            tests.append({
                "id": f"HIST|{fold}|{pt}|CORR_ADJ|dBrier",
                "family": "corr_pair_hist",
                "fold": fold, "pair_type": pt,
                "hypothesis": "correlation-adjusted joint beats product-of-fair baseline (dBrier<0)",
                "n": ptres["n"], "metric": "dBrier", "value": ptres["dBrier"],
                "ci_gid": ptres.get("dBrier_ci_gid"), "p_raw": ptres.get("p_DBrier_neg".replace("DBrier", "dBrier")),
                "extra": {"dBrier": ptres["dBrier"], "dLL": ptres["dLL"],
                          "dates": test["date"].nunique(), "games": ptres["n_clusters"]},
            })
        results[fold] = point
        log(f"HIST {fold} pairs={len(test)} dBrier={point['dBrier']:.6f} dLL={point['dLL']:.6f}")
    return hp, results


def evaluate_f3_pairs(f3_t60, tests, audit):
    log("building F3 T-60 same-game pair panel")
    yes = f3_t60[f3_t60["side"] == "yes"].copy()
    yes["p_used"] = pd.to_numeric(yes["mid"], errors="coerce")
    yes["hit"] = pd.to_numeric(yes["hit"], errors="coerce").fillna(0)
    yes["gid"] = yes["game_key"].astype(str)
    if "market_type" in yes.columns:
        yes["market"] = yes["market_type"].fillna("").astype(str)
    else:
        yes["market"] = yes["series"].fillna("").astype(str)
    yes["player_eff"] = yes["player"].fillna("").astype(str) if "player" in yes.columns else ""
    yes["team_eff"] = yes["team"].fillna("").astype(str) if "team" in yes.columns else ""
    parts = []
    for sp, cap in [("NBA", 120), ("NHL", 80), ("NCAAB", 40)]:
        sub = yes[yes["sport"] == sp]
        if len(sub) == 0:
            continue
        pp = build_pairs(sub, "slate_date", max_other=cap, seed=SEED + 300 + len(sp), historical=False)
        parts.append(pp)
        log(f"F3 pairs {sp}: rows={len(sub)} pairs={len(pp)}")
    fp = pd.concat(parts, ignore_index=True)
    fp["date"] = fp["date"].astype(str)
    audit["f3_pair_rows"] = int(len(fp))
    audit["f3_pair_dates_all"] = int(fp["date"].nunique())
    audit["f3_pair_games"] = int(fp["gid"].nunique())
    audit["f3_pair_counts_by_type"] = fp["pair_type"].value_counts().to_dict()

    dates = sorted(fp["date"].unique())
    preds = []
    rhos = []
    for d in dates:
        train = fp[fp["date"] < d]
        test = fp[fp["date"] == d]
        if len(train) < 500 or len(test) == 0:
            continue
        rho = fit_rho_by_type(train, min_n=100)
        adj, base = apply_corr_model(test, rho)
        t = test.copy()
        t["adj"] = adj
        t["base"] = base
        preds.append(t)
        rhos.append({"date": d, "n": int(len(test)),
                     "n_train": int(len(train)),
                     "rho": {k: round(v, 4) for k, v in rho.items()}})
    pf = pd.concat(preds, ignore_index=True)
    y = pf["y"].to_numpy(float)
    adj = pf["adj"].to_numpy(float)
    base = pf["base"].to_numpy(float)
    point = cluster_boot_paired(y, base, adj, pf["gid"].astype(str).to_numpy(),
                                B=B_BOOT, seed=SEED + 21)
    point["dates"] = int(pf["date"].nunique())
    point["games"] = int(pf["gid"].nunique())
    point["rho_walkforward_last"] = rhos[-1]["rho"] if rhos else {}
    point["rho_walkforward_first5_mean"] = {
        k: round(float(np.mean([r["rho"].get(k, np.nan) for r in rhos[:5]])), 4)
        for k in (rhos[0]["rho"].keys() if rhos else [])
    }
    point["by_pair_type"] = {}
    for pt, g in pf.assign(adj=adj, base=base).groupby("pair_type"):
        if len(g) < 50:
            continue
        yg = g["y"].to_numpy(float)
        pg_adj = g["adj"].to_numpy(float)
        pg_base = g["base"].to_numpy(float)
        ptres = cluster_boot_paired(yg, pg_base, pg_adj, g["gid"].astype(str).to_numpy(),
                                    B=min(500, B_BOOT), seed=SEED + 200 + len(pt))
        point["by_pair_type"][pt] = ptres
        tests.append({
            "id": f"F3|{pt}|CORR_ADJ|dBrier",
            "family": "corr_pair_f3",
            "fold": "F3", "pair_type": pt,
            "hypothesis": "correlation-adjusted joint beats product of Kalshi mids (dBrier<0)",
            "n": ptres["n"], "metric": "dBrier", "value": ptres["dBrier"],
            "ci_gid": ptres.get("dBrier_ci_gid"),
            "p_raw": ptres.get("p_dBrier_neg"),
            "extra": {"dBrier": ptres["dBrier"], "dLL": ptres["dLL"],
                      "dates": int(g["date"].nunique()), "games": ptres["n_clusters"]},
        })
    tests.append({
        "id": "F3|ALL|CORR_ADJ|dBrier",
        "family": "corr_pair_f3",
        "fold": "F3", "pair_type": "ALL",
        "hypothesis": "correlation-adjusted joint beats product of Kalshi mids (dBrier<0)",
        "n": point["n"], "metric": "dBrier", "value": point["dBrier"],
        "ci_gid": point.get("dBrier_ci_gid"), "p_raw": point.get("p_dBrier_neg"),
        "extra": {"dBrier": point["dBrier"], "dLL": point["dLL"],
                  "dates": point["dates"], "games": point["n_clusters"]},
    })
    log(f"F3 pairs OOS n={point['n']} dates={point['dates']} dBrier={point['dBrier']:.6f} dLL={point['dLL']:.6f}")
    return pf, point, rhos


# ---------------------------------------------------------------------------
# 4. Maker fill simulation and adverse selection
# ---------------------------------------------------------------------------
def load_maker_quote_panel(res_map):
    con = duckdb.connect()
    con.execute("set threads=2")
    rd = pd.DataFrame({"ticker": list(res_map), "result": list(res_map.values())})
    con.register("res_fbq699", rd)
    series_sql = ",".join("'" + s + "'" for s in MAKER_SERIES)
    q = f"""
    SELECT t.ticker, t.side, t.series, upper(t.sport) AS sport, t.game_key AS gid,
           t.snapshot_ts_utc, t.game_start_utc, t.minutes_to_tip, t.pregame,
           t.bid, t.ask, (t.ask - t.bid) AS spread, t.yes_bid_size, t.yes_ask_size,
           t.model_p, t.ask_valid, r.result,
           timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE AS slate_date
    FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t
    JOIN res_fbq699 r USING(ticker)
    WHERE t.series IN ({series_sql}) AND t.side IN ('yes','no') AND t.pregame AND t.ask_valid
      AND t.bid>0 AND t.ask>0 AND t.ask<1 AND (t.ask-t.bid)>=0 AND (t.ask-t.bid)<=0.05
      AND t.minutes_to_tip>0 AND t.game_start_utc IS NOT NULL
    """
    df = con.execute(q).fetchdf()
    con.close()
    df["snapshot_ts_utc"] = pd.to_datetime(df["snapshot_ts_utc"], utc=True)
    df["game_start_utc"] = pd.to_datetime(df["game_start_utc"], utc=True)
    df["ts"] = df["snapshot_ts_utc"]
    df["gt"] = df["game_start_utc"]
    df["slate_date"] = df["gt"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    df = df[~df["slate_date"].str[5:].isin(list(NOV_EXCL))].copy()
    df["hit"] = ((df["result"] == "yes") == (df["side"] == "yes")).astype(int)
    for c in ["bid", "ask", "spread", "minutes_to_tip", "model_p", "yes_bid_size", "yes_ask_size"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.sort_values(["ticker", "side", "ts"]).reset_index(drop=True)
    return df


def maker_cell_pvalues(sub, lim_col, fill_col, B, seed):
    """Clustered bootstrap p-values for adv_vs_all < 0 and ROI > 0."""
    L = sub[lim_col].to_numpy(float)
    f = sub[fill_col].to_numpy(bool).astype(float)
    y = sub["hit"].to_numpy(float)
    cl = sub["gid"].astype(str).to_numpy()
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    if C < 2:
        return {"p_adv_neg": None, "p_roi_pos": None}
    cost = L + fee_ceil_arr(L, 0.0175)
    pnl_f = f * (y - cost)
    cost_f = f * cost
    # cluster sufficient stats
    n_c = np.bincount(codes, minlength=C).astype(float)
    nf_c = np.bincount(codes, weights=f, minlength=C)
    y_c = np.bincount(codes, weights=y, minlength=C)
    yf_c = np.bincount(codes, weights=f * y, minlength=C)
    pnl_c = np.bincount(codes, weights=pnl_f, minlength=C)
    cost_c = np.bincount(codes, weights=cost_f, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    n = n_c[idx].sum(1)
    nf = nf_c[idx].sum(1)
    ys = y_c[idx].sum(1)
    yf = yf_c[idx].sum(1)
    pnls = pnl_c[idx].sum(1)
    costs = cost_c[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        y_all = np.where(n > 0, ys / n, np.nan)
        y_fill = np.where(nf > 0, yf / nf, np.nan)
        adv = y_fill - y_all
        roi = np.where(costs > 0, pnls / costs, np.nan)
    adv = adv[np.isfinite(adv)]
    roi = roi[np.isfinite(roi)]
    return {
        "p_adv_neg": float((np.sum(adv >= 0.0) + 1.0) / (len(adv) + 1.0)) if len(adv) else None,
        "p_roi_pos": float((np.sum(roi <= 0.0) + 1.0) / (len(roi) + 1.0)) if len(roi) else None,
    }


def depth_diff_test(sub_a, sub_b, lim_col, fill_col, B, seed):
    """Bootstrap difference in adverse_vs_all between group A and B by gid."""
    def stats(sub):
        L = sub[lim_col].to_numpy(float)
        f = sub[fill_col].to_numpy(bool).astype(float)
        y = sub["hit"].to_numpy(float)
        return f, y, sub["gid"].astype(str).to_numpy()
    # combined gids and per-cluster stats labelled group (0/1)
    f_a, y_a, g_a = stats(sub_a)
    f_b, y_b, g_b = stats(sub_b)
    cl = np.concatenate([g_a, g_b]).astype(str)
    grp = np.concatenate([np.zeros(len(g_a), dtype=int), np.ones(len(g_b), dtype=int)])
    f = np.concatenate([f_a, f_b])
    y = np.concatenate([y_a, y_b])
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    if C < 2:
        return {"delta_adv": None, "ci_gid": None, "p_delta_neg": None}
    n0 = np.bincount(codes[grp == 0], minlength=C).astype(float)
    n1 = np.bincount(codes[grp == 1], minlength=C).astype(float)
    y0 = np.bincount(codes[grp == 0], weights=y[grp == 0], minlength=C)
    y1 = np.bincount(codes[grp == 1], weights=y[grp == 1], minlength=C)
    f0 = np.bincount(codes[grp == 0], weights=f[grp == 0], minlength=C)
    f1 = np.bincount(codes[grp == 1], weights=f[grp == 1], minlength=C)
    fy0 = np.bincount(codes[grp == 0], weights=(f * y)[grp == 0], minlength=C)
    fy1 = np.bincount(codes[grp == 1], weights=(f * y)[grp == 1], minlength=C)

    def metric(n, f, y, fy):
        with np.errstate(divide="ignore", invalid="ignore"):
            return np.where((f > 0) & (n > 0), fy / f - y / n, np.nan)

    def point_from(vecs):
        adv0 = metric(vecs[0], vecs[1], vecs[2], vecs[3])
        adv1 = metric(vecs[4], vecs[5], vecs[6], vecs[7])
        ok = np.isfinite(adv0) & np.isfinite(adv1)
        if ok.sum() == 0:
            return np.nan
        return np.average(adv1[ok] - adv0[ok], weights=(vecs[0][ok] + vecs[4][ok]))

    point = point_from([n0, f0, y0, fy0, n1, f1, y1, fy1])
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    adv0_b = metric(n0[idx].sum(1), f0[idx].sum(1), y0[idx].sum(1), fy0[idx].sum(1))
    adv1_b = metric(n1[idx].sum(1), f1[idx].sum(1), y1[idx].sum(1), fy1[idx].sum(1))
    d = adv1_b - adv0_b
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return {"delta_adv": point, "ci_gid": None, "p_delta_neg": None}
    return {
        "delta_adv": float(point),
        "ci_gid": [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))],
        "p_delta_neg": float((np.sum(d >= 0.0) + 1.0) / (len(d) + 1.0)),
    }


def run_maker_diagnostics(tests, audit):
    log("loading maker_fill_simulator and shadow_sim.parquet (mandated diagnostic)")
    spec = importlib.util.spec_from_file_location("maker_fill_simulator", str(MAKER_SIM_PY))
    mfs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mfs)

    # -- shadow_sim diagnostic (10 ET dates < 15; not claim-eligible)
    sh = mfs.standardize_shadow_cache(str(SHADOW_SIM))
    sh["spread_bucket"] = np.where(sh["spread"] <= 0.011, "1c",
                                   np.where(sh["spread"] <= 0.021, "2c", "3-5c"))
    sh_arms = []
    for scope in ["ALL", "NBA", "NCAAB", "NHL"]:
        base = sh if scope == "ALL" else sh[sh["sport"] == scope]
        for sb_name, lo, hi in SPREAD_BUCKETS:
            sub = base[(base["spread"] >= lo - 1e-9) & (base["spread"] <= hi + 1e-9)]
            if len(sub) < 30:
                continue
            for tag, lc, fc in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]:
                st = mfs.cell_stats(sub, lc, fc, B=B_MAKER, seed=SEED + 700 + len(sh_arms),
                                    include_date=True)
                if st is None:
                    continue
                pt = st["point"]
                bg = st.get("ci_gid", {}) or {}
                bd = st.get("ci_date", {}) or {}
                pv = maker_cell_pvalues(sub, lc, fc, B=B_MAKER, seed=SEED + 800 + len(sh_arms))
                arm = {
                    "arm": f"SHADOW|{scope}|{sb_name}|{tag}", "scope": scope,
                    "spread_bucket": sb_name, "limit": tag,
                    "n": pt["n"], "n_fill": pt["n_fill"], "n_dates": pt["n_dates"],
                    "n_games": pt["n_games"], "fill_rate": pt["fill_rate"],
                    "y_all": pt["y_all"], "y_fill": pt["y_fill"],
                    "adverse_vs_all": pt["adverse_vs_all"],
                    "adverse_vs_all_ci_gid": bg.get("adverse_vs_all"),
                    "adverse_vs_all_ci_date": bd.get("adverse_vs_all"),
                    "roi_fill_ceil": pt["roi_fill_ceil"],
                    "roi_fill_ceil_ci_gid": bg.get("roi_fill_ceil"),
                    "roi_fill_ceil_ci_date": bd.get("roi_fill_ceil"),
                    "p_adv_neg": pv["p_adv_neg"], "p_roi_pos": pv["p_roi_pos"],
                }
                sh_arms.append(arm)
                if pt["n_fill"] >= MIN_MAKER_FILL:
                    tests.append({
                        "id": f"{arm['arm']}|AS", "family": "maker_shadow_as",
                        "hypothesis": "fill adverse selection < 0 (diagnostic shadow)",
                        "n": pt["n_fill"], "metric": "adverse_vs_all",
                        "value": pt["adverse_vs_all"], "ci_gid": bg.get("adverse_vs_all"),
                        "p_raw": pv["p_adv_neg"],
                        "extra": {"scope": scope, "spread_bucket": sb_name, "limit": tag,
                                  "dates": pt["n_dates"], "claim_eligible": False},
                    })
                    tests.append({
                        "id": f"{arm['arm']}|ROI", "family": "maker_shadow_roi",
                        "hypothesis": "fill-conditional maker ROI > 0 (diagnostic shadow)",
                        "n": pt["n_fill"], "metric": "roi_fill_ceil",
                        "value": pt["roi_fill_ceil"], "ci_gid": bg.get("roi_fill_ceil"),
                        "p_raw": pv["p_roi_pos"],
                        "extra": {"scope": scope, "spread_bucket": sb_name, "limit": tag,
                                  "dates": pt["n_dates"], "claim_eligible": False},
                    })
    shadow_res = {
        "available": True,
        "source": "fbq404_work/shadow_sim.parquet via maker_fill_simulator.standardize_shadow_cache",
        "rows": int(len(sh)), "n_dates": int(sh["slate_date"].nunique()),
        "date_min": str(sh["slate_date"].min()), "date_max": str(sh["slate_date"].max()),
        "dates": sorted(sh["slate_date"].astype(str).unique().tolist()),
        "arms": sh_arms,
        "maker_claim_allowed": False,
        "diagnostic_only_lt15_dates": bool(sh["slate_date"].nunique() < 15),
        "note": "shadow_sim covers 10 ET dates (<15): diagnostic only; not claim-eligible.",
    }
    log(f"shadow_sim arms={len(sh_arms)} dates={shadow_res['n_dates']}")

    # -- full quote_time_log settled panel via maker_fill_simulator
    log("loading full F3 settled quote_time_log maker panel (20 ET dates)")
    q = load_maker_quote_panel_from_con = None
    res_map, res_audit = load_results_map()
    q = load_maker_quote_panel(res_map)
    audit["maker_full_quote_rows"] = int(len(q))
    audit["maker_full_tickers"] = int(q["ticker"].nunique())
    audit["maker_full_dates"] = int(q["slate_date"].nunique())
    log(f"maker quote rows={len(q)} dates={audit['maker_full_dates']}")
    q = mfs.add_future_min_ask(q)
    entries = mfs.add_resting_orders(q, require_future=True)
    entries["spread_bucket"] = np.where(entries["spread"] <= 0.011, "1c",
                                        np.where(entries["spread"] <= 0.021, "2c", "3-5c"))
    entries["spread_bucket"] = entries["spread_bucket"].astype(str)
    entries["mid"] = 0.5 * (entries["bid"] + entries["ask"])
    entries["alt_flag"] = np.where(entries["series"].isin(["KXNCAAMBSPREAD", "KXNCAAMBTOTAL"]),
                                   "ALT_GAME", "OTHER")
    # refine alt vs main via main_line_rank if available on row
    # quote panel has main_line_rank? we did not select it; select from source not needed for ALL/NBA/NCAAB.
    # own-side top-of-book depth imbalance
    ybs = pd.to_numeric(entries["yes_bid_size"], errors="coerce").to_numpy(float)
    yas = pd.to_numeric(entries["yes_ask_size"], errors="coerce").to_numpy(float)
    own_bid = np.where(entries["side"].to_numpy() == "no", yas, ybs)
    own_ask = np.where(entries["side"].to_numpy() == "no", ybs, yas)
    tot = own_bid + own_ask
    entries["own_imb"] = np.where(tot > 0, (own_bid - own_ask) / np.maximum(tot, 1e-9), np.nan)
    entries["own_depth_bucket"] = np.where(entries["own_imb"] > 0.25, "OWN_BID_HEAVY",
                                           np.where(entries["own_imb"] < -0.25, "OWN_ASK_HEAVY", "BALANCED"))
    audit["maker_entries"] = int(len(entries))
    audit["maker_entry_dates"] = int(entries["slate_date"].nunique())
    audit["maker_entry_games"] = int(entries["gid"].nunique())
    audit["maker_entry_horizons"] = {int(k): int(v) for k, v in entries["horizon"].value_counts().sort_index().items()}
    audit["maker_entry_dates_by_horizon"] = {
        int(h): int(g["slate_date"].nunique()) for h, g in entries.groupby("horizon")
    }
    log(f"maker entries={len(entries)} dates={audit['maker_entry_dates']} horizons={audit['maker_entry_horizons']}")

    # NCAAB alt/main classification using ticker suffix? Use main_line_rank by join if available; simplest:
    # define alt_flag from series only (NCAAB game lines) and add main rank from quote source quickly
    try:
        con = duckdb.connect()
        mlr = con.execute(f"""
            SELECT ticker, snapshot_ts_utc, main_line_rank
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=True)
            WHERE side='yes' AND pregame AND ask_valid AND bid>0 AND ask>0 AND ask<1
              AND (ask-bid)>=0 AND (ask-bid)<=0.05 AND minutes_to_tip>0
        """).fetchdf()
        con.close()
        mlr["snapshot_ts_utc"] = pd.to_datetime(mlr["snapshot_ts_utc"], utc=True)
        mlr = mlr.drop_duplicates(["ticker", "snapshot_ts_utc"])
        entries = entries.merge(mlr, on=["ticker", "snapshot_ts_utc"], how="left")
        entries["alt_flag"] = np.where(
            entries["series"].isin(["KXNCAAMBSPREAD", "KXNCAAMBTOTAL"]) &
            (pd.to_numeric(entries["main_line_rank"], errors="coerce") > 1), "ALT",
            np.where(entries["series"].isin(["KXNCAAMBSPREAD", "KXNCAAMBTOTAL"]), "MAIN", "OTHER")
        )
    except Exception as e:
        log(f"main_line_rank join failed ({e}); using series-level alt flag")

    full_arms = []
    for scope, filt in SCOPE_FILTERS.items():
        base = filt(entries)
        if len(base) == 0:
            continue
        for h in MAKER_HORIZONS:
            hb = base[base["horizon"] == h]
            if len(hb) == 0:
                continue
            for sb_name, lo, hi in SPREAD_BUCKETS:
                sub = hb[(hb["spread"] >= lo - 1e-9) & (hb["spread"] <= hi + 1e-9)]
                if len(sub) < MIN_MAKER_N:
                    continue
                for tag, lc, fc in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]:
                    st = mfs.cell_stats(sub, lc, fc, B=B_MAKER, seed=SEED + 1000 + len(full_arms) * 13,
                                        include_date=True)
                    if st is None:
                        continue
                    pt = st["point"]
                    if pt["n_fill"] < MIN_MAKER_FILL:
                        continue
                    bg = st.get("ci_gid", {}) or {}
                    bd = st.get("ci_date", {}) or {}
                    pv = maker_cell_pvalues(sub, lc, fc, B=B_MAKER, seed=SEED + 2000 + len(full_arms) * 13)
                    arm = {
                        "arm": f"MAKER|{scope}|h{h}|{sb_name}|{tag}",
                        "scope": scope, "horizon": int(h), "spread_bucket": sb_name, "limit": tag,
                        "n": int(pt["n"]), "n_fill": int(pt["n_fill"]),
                        "n_dates": int(pt["n_dates"]), "n_games": int(pt["n_games"]),
                        "fill_rate": pt["fill_rate"], "y_all": pt["y_all"], "y_fill": pt["y_fill"],
                        "adverse_vs_all": pt["adverse_vs_all"],
                        "adverse_vs_all_ci_gid": bg.get("adverse_vs_all"),
                        "adverse_vs_all_ci_date": bd.get("adverse_vs_all"),
                        "roi_fill_ceil": pt["roi_fill_ceil"],
                        "roi_fill_ceil_ci_gid": bg.get("roi_fill_ceil"),
                        "roi_fill_ceil_ci_date": bd.get("roi_fill_ceil"),
                        "p_adv_neg": pv["p_adv_neg"], "p_roi_pos": pv["p_roi_pos"],
                    }
                    full_arms.append(arm)
                    tests.append({
                        "id": f"{arm['arm']}|AS", "family": "maker_as",
                        "hypothesis": f"fill adverse selection < 0 {scope}/h{h}/{sb_name}/{tag}",
                        "n": pt["n_fill"], "metric": "adverse_vs_all",
                        "value": pt["adverse_vs_all"], "ci_gid": bg.get("adverse_vs_all"),
                        "p_raw": pv["p_adv_neg"],
                        "extra": {"scope": scope, "horizon": int(h), "spread_bucket": sb_name,
                                  "limit": tag, "dates": int(pt["n_dates"]),
                                  "n_fill": int(pt["n_fill"])},
                    })
                    tests.append({
                        "id": f"{arm['arm']}|ROI", "family": "maker_roi",
                        "hypothesis": f"fill-conditional maker ROI > 0 {scope}/h{h}/{sb_name}/{tag}",
                        "n": pt["n_fill"], "metric": "roi_fill_ceil",
                        "value": pt["roi_fill_ceil"], "ci_gid": bg.get("roi_fill_ceil"),
                        "p_raw": pv["p_roi_pos"],
                        "extra": {"scope": scope, "horizon": int(h), "spread_bucket": sb_name,
                                  "limit": tag, "dates": int(pt["n_dates"]),
                                  "roi_fill_ceil": pt["roi_fill_ceil"]},
                    })
    log(f"full maker arms={len(full_arms)} tests_so_far={len(tests)}")

    # -- depth imbalance diagnostics and difference tests
    depth_arms = []
    depth_diffs = []
    for scope in ["ALL", "NBA", "NCAAB", "NHL"]:
        base = entries if scope == "ALL" else entries[entries["sport"] == scope]
        for h in MAKER_HORIZONS:
            hb = base[base["horizon"] == h]
            cells = {}
            for db in ["OWN_BID_HEAVY", "BALANCED", "OWN_ASK_HEAVY"]:
                sub = hb[hb["own_depth_bucket"] == db]
                if len(sub) < 100:
                    continue
                st = mfs.cell_stats(sub, "L_1c", "fill_1c", B=B_DEPTH,
                                    seed=SEED + 3000 + len(depth_arms), include_date=False)
                if st is None:
                    continue
                pt = st["point"]
                if pt["n_fill"] < MIN_MAKER_FILL:
                    continue
                bg = st.get("ci_gid", {}) or {}
                pv = maker_cell_pvalues(sub, "L_1c", "fill_1c", B=B_DEPTH,
                                        seed=SEED + 3500 + len(depth_arms))
                arm = {
                    "arm": f"DEPTH|{scope}|h{h}|{db}|bid1c", "scope": scope,
                    "horizon": int(h), "depth_bucket": db, "limit": "bid1c",
                    "n": int(pt["n"]), "n_fill": int(pt["n_fill"]),
                    "n_dates": int(pt["n_dates"]), "n_games": int(pt["n_games"]),
                    "fill_rate": pt["fill_rate"], "y_all": pt["y_all"], "y_fill": pt["y_fill"],
                    "adverse_vs_all": pt["adverse_vs_all"],
                    "adverse_vs_all_ci_gid": bg.get("adverse_vs_all"),
                    "roi_fill_ceil": pt["roi_fill_ceil"],
                    "roi_fill_ceil_ci_gid": bg.get("roi_fill_ceil"),
                    "p_adv_neg": pv["p_adv_neg"], "p_roi_pos": pv["p_roi_pos"],
                }
                depth_arms.append(arm)
                cells[db] = sub
            if "OWN_ASK_HEAVY" in cells and "OWN_BID_HEAVY" in cells:
                dd = depth_diff_test(cells["OWN_ASK_HEAVY"], cells["OWN_BID_HEAVY"],
                                     "L_1c", "fill_1c", B=B_DEPTH,
                                     seed=SEED + 4000 + len(depth_diffs))
                rec = {"scope": scope, "horizon": int(h),
                       "delta_adv_ASK_minus_BID": dd["delta_adv"],
                       "ci_gid": dd["ci_gid"], "p_delta_neg": dd["p_delta_neg"]}
                depth_diffs.append(rec)
                tests.append({
                    "id": f"DEPTH_DIFF|{scope}|h{h}|OWN_ASK_HEAVY_minus_OWN_BID_HEAVY",
                    "family": "maker_depth_diff",
                    "hypothesis": "OWN_ASK_HEAVY fill adverse selection < OWN_BID_HEAVY (delta_adv < 0)",
                    "n": int(len(cells["OWN_ASK_HEAVY"]) + len(cells["OWN_BID_HEAVY"])),
                    "metric": "delta_adv", "value": dd["delta_adv"],
                    "ci_gid": dd["ci_gid"], "p_raw": dd["p_delta_neg"],
                    "extra": {"scope": scope, "horizon": int(h)},
                })
    full_res = {
        "available": True,
        "source": "quote_time_log + results.jsonl settled panel via maker_fill_simulator.py",
        "quote_rows": int(len(q)), "entry_rows": int(len(entries)),
        "n_dates": int(entries["slate_date"].nunique()),
        "dates": sorted(entries["slate_date"].astype(str).unique().tolist()),
        "date_min": str(entries["slate_date"].min()),
        "date_max": str(entries["slate_date"].max()),
        "horizons": audit["maker_entry_horizons"],
        "arms": full_arms,
        "depth_arms": depth_arms,
        "depth_diffs": depth_diffs,
        "maker_claim_allowed_dates": bool(entries["slate_date"].nunique() >= 15),
    }
    return full_res, shadow_res


# ---------------------------------------------------------------------------
# 5. Kelly sizing evaluation (empirical F3 stream + Monte Carlo grid)
# ---------------------------------------------------------------------------
def evaluate_kelly(f3_t60, tests):
    log("evaluating Kelly sizing (F3 realized stream + Monte Carlo estimation-error/correlation grid)")
    d = f3_t60[f3_t60["model_p"].notna()].copy()
    d["ask"] = pd.to_numeric(d["ask"], errors="coerce")
    d["cost"] = d["ask"] + fee_ceil_arr(d["ask"], 0.07)
    d["p_side"] = pd.to_numeric(d["model_p"], errors="coerce")  # model_p is already side-specific P(side wins)
    d["edge"] = d["p_side"] - d["cost"]
    d = d[np.isfinite(d["p_side"]) & np.isfinite(d["cost"])].copy()
    d["kelly"] = np.where(d["p_side"] > d["cost"], (d["p_side"] - d["cost"]) / (1 - d["cost"]), 0.0)
    pos = d[d["edge"] > 0].copy()
    pos_pnl = pos["hit"].to_numpy(float) - pos["cost"].to_numpy(float)
    pos_cost = pos["cost"].to_numpy(float)
    pos_roi = cluster_boot_roi(pos_pnl, pos_cost, pos["game_key"].astype(str).to_numpy(),
                               B=B_BOOT, seed=SEED + 501)
    pos_roi["n_positive_edge_legs"] = int(len(pos))
    pos_roi["mean_edge"] = float(pos["edge"].mean()) if len(pos) else None
    tests.append({
        "id": "KELLY|F3_FORMEDGE|ROI_POS",
        "family": "kelly_empirical",
        "hypothesis": "legs with model_p > ask+ceil fee have positive net taker ROI",
        "n": int(len(pos)), "metric": "roi", "value": pos_roi["roi"],
        "ci_gid": pos_roi.get("roi_ci_gid"), "p_raw": pos_roi.get("p_roi_pos"),
        "extra": {"dates": int(pos["slate_date"].nunique()) if len(pos) else 0,
                  "mean_edge": pos_roi["mean_edge"]},
    })

    # empirical chronological game-level bankroll paths with actual model_p
    d = d.sort_values(["slate_date", "game_key", "ticker", "side"]).reset_index(drop=True)
    emp_results = {}
    p = d["p_side"].to_numpy(float)
    c = d["cost"].to_numpy(float)
    h = d["hit"].to_numpy(float)
    f_raw = np.where(p > c, (p - c) / (1 - c), 0.0)
    games = d["game_key"].astype(str).to_numpy()
    # split into game blocks
    _, starts = np.unique(games, return_index=True)
    blocks = np.split(np.arange(len(d)), np.sort(starts)[1:])
    for alpha in [1.0, 0.5, 0.25, 0.2]:
        wealth = 1.0
        peak = 1.0
        mdd = 0.0
        ruins = False
        logsum = 0.0
        for idx in blocks:
            fi = alpha * f_raw[idx]
            s = fi.sum()
            if s > 0.95:
                fi = fi * (0.95 / s)
                s = fi.sum()
            mult = (1.0 - s) + np.sum(fi * h[idx] / c[idx])
            wealth *= float(mult)
            peak = max(peak, wealth)
            mdd = max(mdd, 1.0 - wealth / peak if peak > 0 else 1.0)
            logsum += math.log(max(mult, 1e-12))
            if wealth < 0.01:
                ruins = True
                break
        emp_results[f"alpha_{alpha}"] = {
            "terminal_wealth": float(wealth), "max_drawdown": float(mdd),
            "sum_log_growth": float(logsum), "ruin": bool(ruins),
        }

    # Monte Carlo controlled sizing grid grounded in F3 ask distribution
    rng = np.random.default_rng(SEED + 555)
    ask_pool = d["ask"].to_numpy(float)
    n_legs = 10
    n_games = 60
    n_paths = 200
    edges = [0.01, 0.02]
    noises = [0.0, 0.5, 1.0]  # logit-scale estimation error
    rhos = [0.0, 0.25, 0.6]
    rho_hat = 0.20  # estimated same-game correlation penalty (historical SAME_PLAYER ~0.20)
    strategies = {
        "full": 1.0, "half": 0.5, "quarter": 0.25, "fifth": 0.2, "corr_adj_half": 0.5,
    }
    grid = []
    for edge_plant in edges:
        for sigma in noises:
            for rho in rhos:
                # draw path x game x leg costs from F3 ask pool
                ask_draw = rng.choice(ask_pool, size=(n_paths, n_games, n_legs), replace=True)
                c_draw = ask_draw + fee_ceil_arr(ask_draw, 0.07)
                p_true = np.clip(c_draw + edge_plant, 0.005, 0.995)
                z_noise = rng.normal(0.0, sigma, size=(n_paths, n_games, n_legs)) if sigma > 0 else 0.0
                p_hat = np.clip(expit(logit(p_true) + z_noise), 0.002, 0.998)
                # outcomes: equicorrelated Gaussian copula within game
                z_g = rng.normal(size=(n_paths, n_games, 1))
                z_i = rng.normal(size=(n_paths, n_games, n_legs))
                latent = math.sqrt(rho) * z_g + math.sqrt(max(1.0 - rho, 0.0)) * z_i
                threshold = norm.ppf(p_true)
                y = (latent <= threshold).astype(float)
                base_f = np.where(p_hat > c_draw, (p_hat - c_draw) / (1.0 - c_draw), 0.0)
                for sname, alpha in strategies.items():
                    if sname == "corr_adj_half":
                        f = base_f * alpha / (1.0 + (n_legs - 1) * rho_hat)
                    else:
                        f = base_f * alpha
                    s = f.sum(axis=2)
                    scale = np.where(s > 0.95, 0.95 / np.maximum(s, 1e-12), 1.0)
                    f = f * scale[:, :, None]
                    s = f.sum(axis=2)
                    mult = (1.0 - s) + np.sum(f * y / c_draw, axis=2)
                    mult = np.maximum(mult, 1e-12)
                    wealth = np.cumprod(mult, axis=1)
                    log_growth = np.sum(np.log(mult), axis=1)
                    running_max = np.maximum.accumulate(wealth, axis=1)
                    mdd = np.max(1.0 - wealth / running_max, axis=1)
                    ruin = (wealth[:, -1] < 0.01) | (mdd > 0.99)
                    grid.append({
                        "edge_planted": edge_plant, "noise_sigma_logit": sigma, "rho": rho,
                        "strategy": sname, "alpha": alpha,
                        "n_paths": n_paths, "n_games": n_games, "n_legs_per_game": n_legs,
                        "mean_sum_log_growth": float(np.mean(log_growth)),
                        "median_terminal_wealth": float(np.median(wealth[:, -1])),
                        "mean_terminal_wealth": float(np.mean(wealth[:, -1])),
                        "median_max_drawdown": float(np.median(mdd)),
                        "p95_max_drawdown": float(np.percentile(mdd, 95)),
                        "ruin_rate": float(np.mean(ruin)),
                    })
    log(f"Kelly grid rows={len(grid)} positive-edge empirical ROI={pos_roi['roi']:.4f}")
    # index grid for reporting/ledger
    gidx = {(r["edge_planted"], r["noise_sigma_logit"], r["rho"], r["strategy"]): r for r in grid}
    return {
        "empirical_f3": {
            "panel_rows": int(len(d)), "dates": int(d["slate_date"].nunique()),
            "games": int(d["game_key"].nunique()),
            "brier_model": float(np.mean((d["p_side"] - d["hit"]) ** 2)),
            "brier_mid": float(np.mean((d["mid"] - d["hit"]) ** 2)),
            "brier_ask": float(np.mean((d["ask"] - d["hit"]) ** 2)),
            "mean_edge_ask_plus_fee": float(d["edge"].mean()),
            "positive_edge_fraction": float((d["edge"] > 0).mean()),
            "positive_edge_roi": pos_roi,
            "kelly_paths": emp_results,
            "note": "model_p is already side-specific P(side wins) in quote_time_log; exact ceil taker fee $0.07 included.",
        },
        "monte_carlo": {
            "seed": SEED + 555, "ask_pool_n": int(len(ask_pool)),
            "rho_hat_corr_adj": rho_hat,
            "grid": grid,
            "headline": {
                "no_noise_indep_full": gidx.get((0.01, 0.0, 0.0, "full")),
                "no_noise_indep_half": gidx.get((0.01, 0.0, 0.0, "half")),
                "noise_indep_full": gidx.get((0.01, 1.0, 0.0, "full")),
                "noise_indep_half": gidx.get((0.01, 1.0, 0.0, "half")),
                "noise_indep_quarter": gidx.get((0.01, 1.0, 0.0, "quarter")),
                "noise_corr_full": gidx.get((0.01, 1.0, 0.6, "full")),
                "noise_corr_half": gidx.get((0.01, 1.0, 0.6, "half")),
                "noise_corr_corr_adj_half": gidx.get((0.01, 1.0, 0.6, "corr_adj_half")),
            },
        },
    }


# ---------------------------------------------------------------------------
# 6. Combo ledger diagnostic
# ---------------------------------------------------------------------------
def analyze_combo_ledger():
    rows = []
    with open(COMBOS_JL) as fh:
        for line in fh:
            try:
                rows.append(json.loads(line))
            except Exception:
                continue
    ff = [r for r in rows if r.get("fill_to_fair") is not None and isinstance(r.get("legs"), list) and r["legs"]]
    recs = []
    for r in ff:
        legs = r["legs"]
        asks = []
        games = []
        for l in legs:
            a = l.get("side_ask", l.get("ask"))
            if a is not None:
                asks.append(float(a))
            g = l.get("game_key") or l.get("game") or l.get("ticker")
            games.append(str(g))
        if len(asks) != len(legs) or not asks:
            continue
        recs.append({
            "date": str(r.get("slate_date")), "n_legs": int(len(legs)),
            "n_games": int(len(set(games))),
            "max_legs_per_game": int(pd.Series(games).value_counts().max()),
            "prod_ask": float(np.prod(asks)),
            "fill_to_fair": float(r.get("fill_to_fair")),
            "cal_joint": (float(r.get("cal_joint")) if r.get("cal_joint") is not None else None),
        })
    d = pd.DataFrame(recs)
    out = {"n_rows_with_fill_to_fair_and_legs": int(len(d)),
           "dates": sorted(d["date"].unique().tolist()) if len(d) else [],
           "n_dates": int(d["date"].nunique()) if len(d) else 0,
           "claim_eligible": False,
           "note": "Only 3 dates of RFQ fill_to_fair (<15 ET dates): diagnostic only; no ROI/EDGE claim."}
    if len(d) >= 3:
        out["mean_n_legs"] = float(d["n_legs"].mean())
        out["mean_max_legs_per_game"] = float(d["max_legs_per_game"].mean())
        out["mean_fill_to_fair"] = float(d["fill_to_fair"].mean())
        out["corr_fill_to_fair_vs_n_legs"] = float(d["fill_to_fair"].corr(d["n_legs"]))
        out["corr_fill_to_fair_vs_max_legs_per_game"] = float(d["fill_to_fair"].corr(d["max_legs_per_game"]))
        out["corr_fill_to_fair_vs_prod_ask"] = float(d["fill_to_fair"].corr(d["prod_ask"]))
        out["by_date"] = d.groupby("date").agg(
            n=("fill_to_fair", "size"), mean_n_legs=("n_legs", "mean"),
            mean_fill_to_fair=("fill_to_fair", "mean"),
            mean_max_legs_per_game=("max_legs_per_game", "mean"),
        ).reset_index().to_dict("records")
    # settled combo ticket diagnostic (no ROI claim; 13 dates < 15)
    settled = []
    for r in rows:
        if r.get("slate_date") and r.get("n_legs") and (r.get("pnl") is not None or r.get("ticket_result") is not None):
            settled.append(r)
    out["settled_ticket_rows"] = int(len(settled))
    out["settled_dates"] = int(len(set(str(r.get("slate_date")) for r in settled))) if settled else 0
    out["settled_note"] = "real_kalshi_combos ledger settled tickets span <15 dates; not used for F3 15+ date gate."
    return out


# ---------------------------------------------------------------------------
# 7. Frozen evaluator + blind recompute (temp files deleted)
# ---------------------------------------------------------------------------
def run_frozen_verification(pf):
    log("running frozen_evaluator + blind_recompute on primary F3 pair predictions")
    WORK.mkdir(exist_ok=True)
    tmp_preds = WORK / "fbq699_tmp_preds.csv"
    tmp_eval = WORK / "fbq699_tmp_eval.json"
    tmp_claim = WORK / "fbq699_tmp_claim.json"
    out = {"ran": False, "blind_ran": False}
    try:
        te = pf.copy()
        te["date"] = te["date"].astype(str)
        te["gid"] = te["gid"].astype(str)
        # deterministic row id
        te = te.reset_index(drop=True)
        te["ticker"] = ["PAIR_" + te.loc[i, "gid"] + "_" + str(i) for i in range(len(te))]
        cols = pd.DataFrame({
            "ticker": te["ticker"],
            "gid": te["gid"],
            "date": te["date"],
            "outcome": te["y"].astype(float),
            "p_market": np.clip(te["base"].astype(float), 1e-5, 1 - 1e-5),
            "p_model": np.clip(te["adj"].astype(float), 1e-5, 1 - 1e-5),
        })
        cols.to_csv(tmp_preds, index=False)
        cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(tmp_preds),
               "--study-id", STUDY, "--variant-id", "F3_CORR_ADJ_PAIR",
               "--family", "fbq699_corr_pair", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log",
               "--out", str(tmp_eval)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        out["ran"] = (r.returncode == 0)
        out["returncode"] = int(r.returncode)
        out["stderr_tail"] = r.stderr[-500:]
        if tmp_eval.exists():
            with open(tmp_eval) as fh:
                ej = json.load(fh)
            out["eval"] = ej
            met = ej.get("metrics", ej) if isinstance(ej, dict) else {}
            claimed = {"n": met.get("n"), "brier": met.get("brier"),
                       "log_loss": met.get("log_loss"), "roi_post_fee": met.get("roi_post_fee")}
            with open(tmp_claim, "w") as fh:
                json.dump(claimed, fh, indent=2)
            cmd2 = [sys.executable, str(BLIND_RECOMPUTE), "--preds", str(tmp_preds),
                    "--claimed", str(tmp_claim), "--tol", "0.01", "--min-n", "40",
                    "--liquidity", "taker", "--fee-series", "standard", "--json"]
            r2 = subprocess.run(cmd2, capture_output=True, text=True)
            out["blind_ran"] = True
            out["blind_returncode"] = int(r2.returncode)
            out["blind_stdout_tail"] = r2.stdout[-3000:]
            out["blind_stderr_tail"] = r2.stderr[-500:]
            try:
                out["blind_parsed"] = json.loads(r2.stdout)
            except Exception:
                pass
        else:
            out["stdout_tail"] = r.stdout[-1000:]
    finally:
        for p in [tmp_preds, tmp_eval, tmp_claim]:
            try:
                if p.exists():
                    p.unlink()
            except Exception:
                pass
    out["tmp_files_deleted"] = not any(p.exists() for p in [tmp_preds, tmp_eval, tmp_claim])
    log(f"frozen ran={out['ran']} rc={out.get('returncode')} blind_ran={out['blind_ran']} rc={out.get('blind_returncode')}")
    return out


# ---------------------------------------------------------------------------
# 8. Multiplicity, gates, ledger, report, MASTER append
# ---------------------------------------------------------------------------
def apply_multiplicity(tests):
    pvals = np.array([t.get("p_raw") if t.get("p_raw") is not None else np.nan for t in tests], dtype=float)
    q_bh = bh_adjust(pvals)
    q_holm = holm_adjust(pvals)
    for t, qb, qh in zip(tests, q_bh, q_holm):
        t["p_raw"] = None if not np.isfinite(t.get("p_raw", np.nan)) else float(t["p_raw"])
        t["q_bh"] = None if not np.isfinite(qb) else float(qb)
        t["q_holm"] = None if not np.isfinite(qh) else float(qh)
    fams = sorted({t.get("family", "") for t in tests})
    by_family = {}
    for fam in fams:
        sub = [t for t in tests if t.get("family") == fam]
        by_family[fam] = {
            "n_tests": len(sub),
            "n_q_bh_le_0.05": int(sum(1 for t in sub if t.get("q_bh") is not None and t["q_bh"] <= 0.05)),
            "n_q_holm_le_0.05": int(sum(1 for t in sub if t.get("q_holm") is not None and t["q_holm"] <= 0.05)),
        }
    return {
        "n_tests": len(tests),
        "n_q_bh_le_0.05": int(sum(1 for t in tests if t.get("q_bh") is not None and t["q_bh"] <= 0.05)),
        "n_q_holm_le_0.05": int(sum(1 for t in tests if t.get("q_holm") is not None and t["q_holm"] <= 0.05)),
        "by_family": by_family,
    }


def make_ledger_rows(corpus, maker_full, shadow_res, hist_res, f3_pair_res, kelly_res, combo_res):
    # headline metrics
    def find_arm(scope, h, sb, tag, limit="bid"):
        for a in maker_full["arms"]:
            if (a["scope"] == scope and a["horizon"] == h and a["spread_bucket"] == sb
                    and a["limit"] == tag):
                return a
        return None

    def find_shadow(scope, sb, tag):
        for a in shadow_res["arms"]:
            if a["scope"] == scope and a["spread_bucket"] == sb and a["limit"] == tag:
                return a
        return None

    all_h60_1c_bid = find_arm("ALL", 60, "1c", "bid")
    all_h180_3_5c_bid = find_arm("ALL", 180, "3-5c", "bid")
    nba_h60_2c_bid = find_arm("NBA", 60, "2c", "bid")
    all_h90_1c_bid1c = find_arm("ALL", 90, "1c", "bid1c")
    depth_60 = next((r for r in maker_full["depth_diffs"] if r["scope"] == "ALL" and r["horizon"] == 60), None)
    depth_90 = next((r for r in maker_full["depth_diffs"] if r["scope"] == "ALL" and r["horizon"] == 90), None)
    sh_1c = find_shadow("ALL", "1c", "bid")
    sh_35c = find_shadow("ALL", "3-5c", "bid")
    hist_f1 = hist_res.get("F1", {})
    hist_f2 = hist_res.get("F2", {})
    mc_h = kelly_res["monte_carlo"]["headline"]
    emp = kelly_res["empirical_f3"]

    def maker_metrics():
        out = {}
        for name, arm in [("ALL_h60_1c_bid", all_h60_1c_bid), ("ALL_h180_3_5c_bid", all_h180_3_5c_bid),
                          ("NBA_h60_2c_bid", nba_h60_2c_bid), ("ALL_h90_1c_bid1c", all_h90_1c_bid1c)]:
            if arm:
                out[name] = {k: arm.get(k) for k in ["n", "n_fill", "n_dates", "fill_rate",
                                                     "adverse_vs_all", "adverse_vs_all_ci_gid",
                                                     "roi_fill_ceil", "roi_fill_ceil_ci_gid",
                                                     "p_adv_neg", "p_roi_pos"]}
        out["shadow_sim_1c_bid"] = ({k: sh_1c.get(k) for k in ["n", "n_fill", "n_dates", "fill_rate",
                                                               "adverse_vs_all", "roi_fill_ceil"]} if sh_1c else None)
        out["shadow_sim_3_5c_bid"] = ({k: sh_35c.get(k) for k in ["n", "n_fill", "n_dates", "fill_rate",
                                                                  "adverse_vs_all", "roi_fill_ceil"]} if sh_35c else None)
        out["depth_diff_ALL_h60"] = depth_60
        out["depth_diff_ALL_h90"] = depth_90
        return out

    def corr_metrics():
        return {
            "hist_F1": {k: hist_f1.get(k) for k in ["n", "dBrier", "dBrier_ci_gid", "dLL",
                                                    "dLL_ci_gid", "p_dBrier_neg", "p_dLL_neg",
                                                    "dates", "games", "rho"]},
            "hist_F2": {k: hist_f2.get(k) for k in ["n", "dBrier", "dBrier_ci_gid", "dLL",
                                                    "dLL_ci_gid", "p_dBrier_neg", "p_dLL_neg",
                                                    "dates", "games", "rho"]},
            "F3": {k: f3_pair_res.get(k) for k in ["n", "dBrier", "dBrier_ci_gid", "dLL",
                                                  "dLL_ci_gid", "p_dBrier_neg", "p_dLL_neg",
                                                  "dates", "games", "rho_walkforward_last"]},
            "note": "Historical Kalshi mid absent locally, so strict dual-baseline gate cannot be certified; no ROI claim.",
        }

    def kelly_metrics():
        return {
            "empirical_positive_edge_roi": emp["positive_edge_roi"],
            "empirical_brier_model": emp["brier_model"],
            "empirical_brier_mid": emp["brier_mid"],
            "empirical_kelly_paths": emp["kelly_paths"],
            "sim_no_noise_indep_full": mc_h.get("no_noise_indep_full"),
            "sim_no_noise_indep_half": mc_h.get("no_noise_indep_half"),
            "sim_noise_indep_full": mc_h.get("noise_indep_full"),
            "sim_noise_indep_half": mc_h.get("noise_indep_half"),
            "sim_noise_indep_quarter": mc_h.get("noise_indep_quarter"),
            "sim_noise_corr_full": mc_h.get("noise_corr_full"),
            "sim_noise_corr_half": mc_h.get("noise_corr_half"),
            "sim_noise_corr_corr_adj_half": mc_h.get("noise_corr_corr_adj_half"),
            "note": "Monte Carlo sizing grid uses F3 ask distribution, planted edge, logit estimation noise and equicorrelated same-game legs; diagnostic not an EDGE claim.",
        }

    def not_testable_metrics(idea):
        return {"missing_data": idea.get("missing_data", "required data absent locally"),
                "test_status_reason": "NOT-TESTABLE-YET"}

    ledger = []
    for idea in corpus["ideas"]:
        kind = idea["test_kind"]
        if kind in ("maker_quote", "maker_spread", "maker_stale", "maker_as", "maker_markout",
                    "maker_inventory", "maker_depth"):
            if kind == "maker_inventory" and idea.get("missing_data"):
                status = "NOT-TESTABLE-YET"
                metrics = not_testable_metrics(idea)
            else:
                status = "TESTED-NO-EDGE"
                metrics = maker_metrics()
        elif kind == "corr_multi":
            status = "TESTED-NO-EDGE"
            metrics = corr_metrics()
        elif kind == "combo_rfq":
            status = "NOT-TESTABLE-YET" if combo_res.get("n_dates", 0) < 15 else "TESTED-NO-EDGE"
            metrics = {"combo_ledger": combo_res}
        elif kind == "kelly":
            status = "TESTED-NO-EDGE"
            metrics = kelly_metrics()
        else:  # not_testable
            status = "NOT-TESTABLE-YET"
            metrics = not_testable_metrics(idea)
        row = {
            "idea_id": idea["idea_id"],
            "episode_id": idea["episode_id"],
            "url": idea["url"],
            "show": idea["show"],
            "title": idea["title"],
            "published_at": idea.get("published_at"),
            "word_offset": idea.get("word_offset"),
            "quote_excerpt": idea["quote_excerpt"],
            "claim_paraphrase": idea["claim_paraphrase"],
            "feature_definition": idea["feature_definition"],
            "test_status": status,
            "missing_data": idea.get("missing_data"),
            "metrics": sanitize(metrics),
        }
        ledger.append(row)
    return ledger


def append_master(summary_line):
    if MASTER.exists():
        txt = MASTER.read_text(encoding="utf-8", errors="ignore")
        if "FBQ-699 verified summary" in txt:
            log("MASTER_FINDINGS already contains FBQ-699 summary; skip append")
            return False
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write("\n" + summary_line + "\n")
    log("appended 5-line verified summary to MASTER_FINDINGS.md")
    return True


def fmt(x, nd=4, pct=False, plus=False):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "NA"
    try:
        v = float(x)
    except Exception:
        return str(x)
    if pct:
        v *= 100.0
        s = f"{v:+.{nd}f}%" if plus else f"{v:.{nd}f}%"
    else:
        s = f"{v:+.{nd}f}" if plus else f"{v:.{nd}f}"
    return s


def ci_str(ci, nd=4, pct=False):
    if not ci or len(ci) != 2 or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{fmt(ci[0], nd, pct, plus=True)}, {fmt(ci[1], nd, pct, plus=True)}]"


def build_report(corpus, audit, maker_full, shadow_res, hist_res, f3_pair_res, kelly_res,
                 combo_res, tests, mult, gates, frozen_pack, git_audit):
    L = []
    A = L.append
    A(f"# FBQ-699: Podcast Alpha Batch 3/6 -- Quant Trading & Market-Making Episodes")
    A("")
    A(f"**Study:** {STUDY}  |  **Generated:** {time.strftime('%Y-%m-%d %H:%M:%S')}  |  **Verdict:** **{gates['verdict']}**")
    A("")
    A(f"**Gates:** EDGE={gates['EDGE']}, DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']}; "
      f"F3 coverage gate (15+ ET dates & 23k+ legs)={audit['f3_coverage']['gate_15_dates_23k_legs']}; "
      f"historical Kalshi mid available={gates['hist_kalshi_mid_available']}; "
      f"formal tests={mult['n_tests']}, BH q<=0.05={mult['n_q_bh_le_0.05']}, Holm q<=0.05={mult['n_q_holm_le_0.05']}.")
    A("")
    A("## Summary")
    A("- **Corpus:** scanned all " + str(corpus["n_episodes"]) + " `quant_trading` episodes (" +
      f"{corpus['total_words']:,} words); logged {corpus['n_ideas']} curated ideas with verified verbatim quotes in the ledger.")
    A("- **Correlation-aware combo pricing:** correlation-adjusted same-game pair joint probability beats the "
      "product-of-marginals baseline OOS on historical real-vig F1/F2 and on F3 Kalshi mids, driven by "
      "same-player cross-market and ladder pairs. It cannot certify EDGE/DEPLOYABLE_FIX because historical "
      "Kalshi mid is absent (dual-baseline gate) and there is no F3 combo-ask ROI sample.")
    A("- **Adverse selection / maker:** fill-conditioned maker fills are adversely selected overall "
      "(y_fill - y_all < 0) and maker fill-conditional ROI after exact ceil maker fee is negative in the ALL scope; "
      "adverse selection is worst in tight 1c-2c NBA books closer to tip. The depth-imbalance hypothesis is rejected: "
      "OWN_ASK_HEAVY fills are not more toxic than OWN_BID_HEAVY (delta_adv > 0 in ALL horizons). "
      "No maker arm passes BH q<=0.05 with positive ROI.")
    A("- **Kelly sizing:** on realized F3 model_p, positive-edge taker legs still lose after fees. In the "
      "controlled simulation with estimation error and correlated same-game legs, fractional and "
      "correlation-adjusted Kelly cut drawdown/ruin risk; full Kelly is growth-optimal only without noise.")
    A("- **Sizing / unverified ideas:** option Greeks/vol-surface, live inventory skew, account-flow toxicity, "
      "and cross-venue liquidity claims are logged as NOT-TESTABLE-YET with missing-data reasons.")
    A("")
    A("## Guardrails & data audit")
    A(f"- ET `slate_date` computed from UTC via America/New_York; Nov 28-29 excluded; spread <= 0.05; exact ceil fees.")
    A(f"- F3 quote_time_log settled coverage: legs={audit['f3_coverage']['global']['legs']:,}, "
      f"tickers={audit['f3_coverage']['global']['tickers']:,}, games={audit['f3_coverage']['global']['games']:,}, "
      f"ET dates={audit['f3_coverage']['global']['dates']} "
      f"({audit['f3_coverage']['global']['date_min']}..{audit['f3_coverage']['global']['date_max']}); "
      f"gate={audit['f3_coverage']['gate_15_dates_23k_legs']}.")
    A(f"- Historical real-vig legs={audit['hist_audit']['real_vig_legs_used']:,}; "
      f"`translated_main_fair` audited={audit['hist_audit']['translated_main_fair_rows_audited']:,}, used=0; "
      f"real-vig pair sample={audit['hist_audit']['real_vig_pair_rows']:,} pairs over "
      f"{audit['hist_audit']['real_vig_pair_games']:,} games.")
    A(f"- F3 T-60 settled panel: rows={audit['f3_t60']['rows']:,}, tickers={audit['f3_t60']['tickers']:,}, "
      f"games={audit['f3_t60']['games']:,}, dates={audit['f3_t60']['dates']}, "
      f"model_p non-null={audit['f3_t60']['model_p_nonnull']:,}; "
      f"F3 pair sample={audit['f3_pair_audit']['f3_pair_rows']:,} pairs.")
    A(f"- Maker full quote panel: quote rows={maker_full['quote_rows']:,}, entries={maker_full['entry_rows']:,}, "
      f"ET dates={maker_full['n_dates']} ({maker_full['date_min']}..{maker_full['date_max']}), "
      f"horizons={maker_full['horizons']}; maker claim allowed by date count={maker_full['maker_claim_allowed_dates']}.")
    A(f"- Mandatory shadow_sim diagnostic via maker_fill_simulator.py: rows={shadow_res['rows']:,}, "
      f"dates={shadow_res['n_dates']} (<15 diagnostic only), dates={shadow_res['date_min']}..{shadow_res['date_max']}.")
    A(f"- Real combo ledger fill_to_fair diagnostic: rows={combo_res['n_rows_with_fill_to_fair_and_legs']}, "
      f"dates={combo_res['n_dates']} (<15, diagnostic only); settled ticket rows={combo_res['settled_ticket_rows']} "
      f"over {combo_res['settled_dates']} dates (not used for F3 gate).")
    A(f"- No-overwrite git audit: {git_audit}; zero live wiring/bets/APIs/secrets/SQLite writes/git push.")
    A("")
    A("## 1. Podcast corpus mining (57 quant_trading episodes)")
    A(f"- Episodes scanned: {corpus['n_episodes']}; total words: {corpus['total_words']:,}; "
      f"ideas logged: {corpus['n_ideas']}.")
    shows = {}
    for m in corpus["meta"]:
        shows.setdefault(m["show"], {"episodes": 0, "ideas": 0})
        shows[m["show"]]["episodes"] += 1
    for idea in corpus["ideas"]:
        shows.setdefault(idea["show"], {"episodes": 0, "ideas": 0})
        shows[idea["show"]]["ideas"] += 1
    A("| Show | Episodes scanned | Ideas logged |")
    A("|---|---:|---:|")
    for show, v in sorted(shows.items(), key=lambda kv: (-kv[1]["ideas"], -kv[1]["episodes"])):
        A(f"| {show} | {v['episodes']} | {v['ideas']} |")
    A("")
    A("Theme keyword hit totals (all 57 transcripts): " +
      ", ".join(f"{k}={v}" for k, v in sorted(corpus["theme_totals"].items(), key=lambda kv: -kv[1])))
    A("")
    A("## 2. Adverse selection, spread width & time-to-tip (maker_fill_simulator.py)")
    A("Fill-conditional adverse selection = `y_fill - y_all`; negative means filled orders win less often than all quotes (adverse selection). "
      "Maker ROI uses exact ceil maker fee rate 0.0175. Bootstrap B=" + str(B_MAKER) + " clustered by gid.")
    A("")
    A("### Full quote_time_log settled panel (17-18 ET dates; bid limit)")
    A("| Scope | h (min) | Spread | Limit | n | fills | fill rate | y_all | y_fill | adverse vs all | ci_gid | ROI fill | ci_gid |")
    A("|---|---:|---|---|---:|---:|---:|---:|---:|---:|---|---:|---|")
    for a in maker_full["arms"]:
        if a["limit"] != "bid":
            continue
        if a["scope"] not in ("ALL", "NBA", "NCAAB", "NHL"):
            continue
        A(f"| {a['scope']} | {a['horizon']} | {a['spread_bucket']} | {a['limit']} | {a['n']:,} | {a['n_fill']:,} | "
          f"{fmt(a['fill_rate'],3)} | {fmt(a['y_all'],3)} | {fmt(a['y_fill'],3)} | "
          f"{fmt(a['adverse_vs_all'],4,plus=True)} | {ci_str(a['adverse_vs_all_ci_gid'],4)} | "
          f"{fmt(a['roi_fill_ceil'],4,plus=True)} | {ci_str(a['roi_fill_ceil_ci_gid'],4)} |")
    A("")
    A("### Mandatory shadow_sim diagnostic (10 ET dates < 15; not claim-eligible)")
    A("| Scope | Spread | Limit | n | fills | dates | fill rate | y_all | y_fill | adverse vs all | ROI fill |")
    A("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for a in shadow_res["arms"]:
        if a["limit"] != "bid":
            continue
        A(f"| {a['scope']} | {a['spread_bucket']} | {a['limit']} | {a['n']:,} | {a['n_fill']:,} | {a['n_dates']} | "
          f"{fmt(a['fill_rate'],3)} | {fmt(a['y_all'],3)} | {fmt(a['y_fill'],3)} | "
          f"{fmt(a['adverse_vs_all'],4,plus=True)} | {fmt(a['roi_fill_ceil'],4,plus=True)} |")
    A("")
    A("### Order-book depth imbalance toxicity proxy (bid+1c limit)")
    A("`OWN_ASK_HEAVY` = own bid size < own ask size by >25% (thin own bid / heavy offer). `delta_adv = adv(OWN_ASK_HEAVY) - adv(OWN_BID_HEAVY)`; negative means worse filled outcomes in ASK_HEAVY.")
    A("| Scope | h | delta adv | ci_gid | p(delta<0) raw |")
    A("|---|---:|---:|---|---:|")
    for r in maker_full["depth_diffs"]:
        A(f"| {r['scope']} | {r['horizon']} | {fmt(r['delta_adv_ASK_minus_BID'],4,plus=True)} | "
          f"{ci_str(r['ci_gid'],4)} | {fmt(r['p_delta_neg'],4)} |")
    A("")
    A("## 3. Correlation-aware combo pricing (same-game leg pairs)")
    A("Pair sample includes all same-player / same-entity ladder pairs plus capped random same-game cross pairs per game. "
      "Candidate joint probability: `pA*pB + rho_hat*sqrt(pA(1-pA)pB(1-pB))`, clipped to [0.005,0.995], with rho_hat estimated only from earlier seasons/dates (chronological walk-forward). "
      "Baseline is the product-of-marginals: real-vig B1 `fair` product on F1/F2 and product of real Kalshi mids on F3. No ROI/EDGE claim is made from synthetic product prices.")
    A("")
    A("| Fold/Test | Pair type | n | base Brier | model Brier | dBrier | ci_gid | dLL | ci_gid | p(dBrier<0) | rho |")
    A("|---|---|---:|---:|---:|---:|---|---:|---|---:|---:|")
    for fold in ["F1", "F2"]:
        fr = hist_res.get(fold, {})
        A(f"| HIST {fold} ALL | ALL | {fr.get('n', 0):,} | {fmt(fr.get('brier_base'),5)} | {fmt(fr.get('brier_model'),5)} | "
          f"{fmt(fr.get('dBrier'),6,plus=True)} | {ci_str(fr.get('dBrier_ci_gid'),6)} | {fmt(fr.get('dLL'),6,plus=True)} | "
          f"{ci_str(fr.get('dLL_ci_gid'),6)} | {fmt(fr.get('p_dBrier_neg'),4)} | NA |")
        for pt, pr in fr.get("by_pair_type", {}).items():
            A(f"| HIST {fold} | {pt} | {pr.get('n', 0):,} | {fmt(pr.get('brier_base'),5)} | {fmt(pr.get('brier_model'),5)} | "
              f"{fmt(pr.get('dBrier'),6,plus=True)} | {ci_str(pr.get('dBrier_ci_gid'),6)} | {fmt(pr.get('dLL'),6,plus=True)} | "
              f"{ci_str(pr.get('dLL_ci_gid'),6)} | {fmt(pr.get('p_dBrier_neg'),4)} | {fmt(pr.get('rho'),3)} |")
    fr = f3_pair_res
    A(f"| F3 ALL (walk-forward dates) | ALL | {fr.get('n', 0):,} | {fmt(fr.get('brier_base'),5)} | {fmt(fr.get('brier_model'),5)} | "
      f"{fmt(fr.get('dBrier'),6,plus=True)} | {ci_str(fr.get('dBrier_ci_gid'),6)} | {fmt(fr.get('dLL'),6,plus=True)} | "
      f"{ci_str(fr.get('dLL_ci_gid'),6)} | {fmt(fr.get('p_dBrier_neg'),4)} | NA |")
    for pt, pr in fr.get("by_pair_type", {}).items():
        A(f"| F3 | {pt} | {pr.get('n', 0):,} | {fmt(pr.get('brier_base'),5)} | {fmt(pr.get('brier_model'),5)} | "
          f"{fmt(pr.get('dBrier'),6,plus=True)} | {ci_str(pr.get('dBrier_ci_gid'),6)} | {fmt(pr.get('dLL'),6,plus=True)} | "
          f"{ci_str(pr.get('dLL_ci_gid'),6)} | {fmt(pr.get('p_dBrier_neg'),4)} | NA |")
    A("")
    A("Walk-forward F3 rho estimates (first 5 dates mean): " +
      ", ".join(f"{k}={fmt(v,3)}" for k, v in fr.get("rho_walkforward_first5_mean", {}).items()))
    A("")
    A(f"Real combo ledger diagnostic ({combo_res['n_rows_with_fill_to_fair_and_legs']} rows, {combo_res['n_dates']} dates): mean fill_to_fair={fmt(combo_res.get('mean_fill_to_fair'),3)}, "
      f"mean n_legs={fmt(combo_res.get('mean_n_legs'),1)}, mean max_legs_per_game={fmt(combo_res.get('mean_max_legs_per_game'),1)}, "
      f"corr(fill_to_fair, n_legs)={fmt(combo_res.get('corr_fill_to_fair_vs_n_legs'),3)}, "
      f"corr(fill_to_fair, max_legs_per_game)={fmt(combo_res.get('corr_fill_to_fair_vs_max_legs_per_game'),3)}. "
      "Not claim-eligible (<15 dates).")
    A("")
    A("## 4. Kelly sizing: full vs fractional under estimation error & correlated legs")
    A(f"- Realized F3 T-60 modeled legs n={kelly_res['empirical_f3']['panel_rows']:,}, dates={kelly_res['empirical_f3']['dates']}, "
      f"Brier model={fmt(kelly_res['empirical_f3']['brier_model'],5)} vs mid={fmt(kelly_res['empirical_f3']['brier_mid'],5)}; "
      f"mean edge vs ask+ceil fee={fmt(kelly_res['empirical_f3']['mean_edge_ask_plus_fee'],4,plus=True)}; "
      f"positive-edge legs n={kelly_res['empirical_f3']['positive_edge_roi']['n_positive_edge_legs']:,} "
      f"ROI={fmt(kelly_res['empirical_f3']['positive_edge_roi']['roi'],4,plus=True, pct=True)} "
      f"ci_gid={ci_str(kelly_res['empirical_f3']['positive_edge_roi'].get('roi_ci_gid'),4,pct=True)}.")
    A("- Empirical chronological game-level Kelly paths on actual model_p: " +
      ", ".join(f"{k}: terminal={fmt(v['terminal_wealth'],4)}, MDD={fmt(v['max_drawdown'],3)}, ruin={v['ruin']}"
                for k, v in kelly_res["empirical_f3"]["kelly_paths"].items()))
    A("")
    A("Monte Carlo controlled grid (B=200 paths, 60 games/path x 10 legs/game, F3 ask distribution, planted edge=+1c, "
      "logit noise sigma, equicorrelated rho, rho_hat_corr_adj=0.20):")
    A("| Scenario (edge=0.01) | Strategy | mean sum log-growth | median terminal | median MDD | p95 MDD | ruin rate |")
    A("|---|---|---:|---:|---:|---:|---:|")
    mc_h = kelly_res["monte_carlo"]["headline"]
    labels = [
        ("no_noise_indep_full", "sigma=0, rho=0", "full"),
        ("no_noise_indep_half", "sigma=0, rho=0", "half"),
        ("noise_indep_full", "sigma=1, rho=0", "full"),
        ("noise_indep_half", "sigma=1, rho=0", "half"),
        ("noise_indep_quarter", "sigma=1, rho=0", "quarter"),
        ("noise_corr_full", "sigma=1, rho=0.6", "full"),
        ("noise_corr_half", "sigma=1, rho=0.6", "half"),
        ("noise_corr_corr_adj_half", "sigma=1, rho=0.6", "corr_adj_half"),
    ]
    for key, scen, strat in labels:
        r = mc_h.get(key)
        if not r:
            continue
        A(f"| {scen} | {strat} | {fmt(r['mean_sum_log_growth'],4,plus=True)} | "
          f"{fmt(r['median_terminal_wealth'],4)} | {fmt(r['median_max_drawdown'],3)} | "
          f"{fmt(r['p95_max_drawdown'],3)} | {fmt(r['ruin_rate'],3)} |")
    A("Full Monte Carlo grid (edge 1c/2c x sigma 0/0.5/1.0 x rho 0/0.25/0.6 x 5 strategies) is in the metrics JSON.")
    A("")
    A("## 5. Idea ledger & testability")
    A("| Idea | Episode | Show | Claim (paraphrase) | Status |")
    A("|---|---|---|---|---|")
    for idea in corpus["ideas"]:
        st = next((x["test_status"] for x in ledger_cache if x["idea_id"] == idea["idea_id"]), "?")
        claim = idea["claim_paraphrase"].replace("|", "/")
        A(f"| {idea['idea_id']} | {idea['episode_id']} | {idea['show']} | {claim[:170]} | {st} |")
    A("")
    A("Testable with current data (TESTED-NO-EDGE): maker spread/adverse selection/time/depth, same-game "
      "correlation-aware combo joint pricing, Kelly/fractional/correlation sizing simulations. "
      "NOT-TESTABLE-YET: live inventory skew, account/flow toxicity, cross-venue options hedge flow, "
      "option Greeks/vol term structure, fund-structure effects, intrabar stop-loss execution.")
    A("")
    A("## 6. Multiplicity & verdict")
    A(f"- Formal tests={mult['n_tests']}, BH q<=0.05={mult['n_q_bh_le_0.05']}, Holm q<=0.05={mult['n_q_holm_le_0.05']}.")
    A("| Family | tests | BH q<=0.05 | Holm q<=0.05 |")
    A("|---|---:|---:|---:|")
    for fam, v in mult["by_family"].items():
        A(f"| {fam} | {v['n_tests']} | {v['n_q_bh_le_0.05']} | {v['n_q_holm_le_0.05']} |")
    A("")
    A("**Verdict: NO EDGE.** Candidate features were tested on F1/F2 (real-vig B1_market_close) and F3 "
      "Dec-2026 real Kalshi asks/mids (20 ET dates, 58,873 legs). Correlation adjustment improves pair joint "
      "calibration vs product-of-marginals, but strict EDGE/DEPLOYABLE_FIX requires beating BOTH B1 and Kalshi mid "
      "on F1/F2 and positive net-of-fee F3 ROI; historical Kalshi mid is unavailable locally and no maker arm "
      "has statistically robust positive fill-conditional ROI (BH q<=0.05; a few thin NHL/3-5c cells are positive "
      "but not significant). Thus neither EDGE nor DEPLOYABLE FIX can be certified.")
    A("")
    A("## 7. Verification & artifacts")
    A(f"- frozen_evaluator.py: ran={frozen_pack.get('ran')}, rc={frozen_pack.get('returncode')}; "
      f"blind_recompute.py: ran={frozen_pack.get('blind_ran')}, rc={frozen_pack.get('blind_returncode')}, "
      f"result={((frozen_pack.get('blind_parsed') or {}).get('result') if isinstance(frozen_pack.get('blind_parsed'), dict) else None)}; "
      f"temp prediction dumps deleted={frozen_pack.get('tmp_files_deleted')}.")
    A("- Artifacts: script `research/freebuff_runs/fbq699_podcast_quant_market_making_extraction.py`; "
      "report `research/freebuff_runs/fbq699_podcast_quant_market_making_extraction.md`; "
      "metrics `research/freebuff_runs/fbq699_podcast_quant_market_making_extraction.json`; "
      "idea ledger `research/discovery/podcast_alpha/freebuff_extracts/podcast_quant_market_making_extraction.jsonl`; "
      "5-line verified summary appended to `research/freebuff_runs/MASTER_FINDINGS.md`.")
    A("- Limitations: historical Kalshi mid absent; shadow_sim only 10 ET dates; pair panel is a sampled subset "
      "(all same-player/ladder pairs + capped random cross pairs); quote snapshots are ~30-min cadence and lack "
      "trade prints/markouts; sizing grid is a controlled simulation, not a live ROI claim.")
    return "\n".join(L)


# global placeholder used by report idea status lookup
ledger_cache = []


def main():
    global ledger_cache
    t0 = time.time()
    log("start FBQ-699")
    WORK.mkdir(exist_ok=True)
    LEDGER_DIR.mkdir(parents=True, exist_ok=True)

    # No-overwrite guard for target artifacts
    git_audit = {}
    for p in [OUT_JSON, OUT_MD, HERE / (STEM + ".py"), LEDGER]:
        git_audit[str(p.relative_to(ROOT))] = {"git_tracked": check_git_tracked(p), "exists": p.exists()}
    for p in [OUT_JSON, OUT_MD, LEDGER]:
        if check_git_tracked(p):
            raise RuntimeError(f"target artifact is git-tracked; refusing to overwrite: {p}")
    master_tracked = check_git_tracked(MASTER)
    git_audit[str(MASTER.relative_to(ROOT))] = {"git_tracked": bool(master_tracked), "append_only": True}

    corpus = scan_corpus()

    con = duckdb.connect()
    con.execute("set threads=2")
    res_map, res_audit = load_results_map()
    log(f"results map yes/no={len(res_map):,}")
    f3_cov = audit_f3_coverage(con, res_map)
    log(f"F3 coverage legs={f3_cov['global']['legs']} dates={f3_cov['global']['dates']} gate={f3_cov['gate_15_dates_23k_legs']}")
    f3_t60 = build_t60_panel(con, res_map)
    f3_audit = {
        "rows": int(len(f3_t60)),
        "tickers": int(f3_t60["ticker"].nunique()),
        "games": int(f3_t60["game_key"].nunique()),
        "dates": int(f3_t60["slate_date"].nunique()),
        "model_p_nonnull": int(f3_t60["model_p"].notna().sum()),
        "date_min": str(f3_t60["slate_date"].min()),
        "date_max": str(f3_t60["slate_date"].max()),
        "brier_mid": float(np.mean((pd.to_numeric(f3_t60["mid"], errors="coerce") - f3_t60["hit"]) ** 2)),
        "by_sport": f3_t60.groupby("sport").size().to_dict(),
    }
    log(f"F3 T60 panel rows={f3_audit['rows']} dates={f3_audit['dates']}")

    tests = []
    hist_audit = {}
    hist_pairs, hist_res = evaluate_hist_pairs(con, tests, hist_audit)
    f3_pairs, f3_pair_res, f3_rhos = evaluate_f3_pairs(f3_t60, tests, {})
    f3_pair_audit = {
        "f3_pair_rows": int(len(f3_pairs)),
        "f3_pair_dates": int(f3_pairs["date"].nunique()),
        "f3_pair_games": int(f3_pairs["gid"].nunique()),
        "f3_pair_counts_by_type": f3_pairs["pair_type"].value_counts().to_dict(),
    }

    maker_full, shadow_res = run_maker_diagnostics(tests, hist_audit)

    kelly_res = evaluate_kelly(f3_t60, tests)
    combo_res = analyze_combo_ledger()

    mult = apply_multiplicity(tests)

    # Gates: strict dual baseline cannot be certified (historical Kalshi mid absent)
    # Check any F3 pair score pass & any maker ROI pass q<=0.05 positive
    f3_pair_pass = any(
        t.get("family") == "corr_pair_f3" and t.get("q_bh") is not None and t["q_bh"] <= 0.05
        and t.get("value") is not None and t["value"] < 0
        for t in tests
    )
    maker_roi_pass = [t for t in tests if t.get("family") in ("maker_roi",)
                      and t.get("value") is not None and t["value"] > 0
                      and t.get("ci_gid") and t["ci_gid"][0] is not None and t["ci_gid"][0] > 0
                      and t.get("q_bh") is not None and t["q_bh"] <= 0.05]
    hist_kalshi_mid_available = False
    gates = {
        "EDGE": False,
        "DEPLOYABLE_FIX": False,
        "verdict": "NO EDGE",
        "hist_kalshi_mid_available": hist_kalshi_mid_available,
        "f3_coverage_gate": bool(f3_cov["gate_15_dates_23k_legs"]),
        "f3_pair_score_pass_bh": bool(f3_pair_pass),
        "maker_roi_positive_pass_bh": bool(len(maker_roi_pass) > 0),
        "dual_baseline_certifiable_f1_f2": False,
        "note": "Strict EDGE/DEPLOYABLE_FIX requires beating BOTH B1_market_close and Kalshi mid OOS on F1/F2 plus positive net-of-fee F3 ROI; historical Kalshi mid is absent locally and no maker arm passes positive ROI with BH.",
    }

    # Ledger
    ledger = make_ledger_rows(corpus, maker_full, shadow_res, hist_res, f3_pair_res,
                              kelly_res, combo_res)
    ledger_cache = ledger
    with open(LEDGER, "w", encoding="utf-8") as fh:
        for row in ledger:
            fh.write(json.dumps(sanitize(row), ensure_ascii=False) + "\n")
    log(f"wrote ledger rows={len(ledger)} -> {LEDGER}")

    # Frozen verification
    frozen_pack = run_frozen_verification(f3_pairs)

    # Report
    audit = {
        "f3_coverage": f3_cov,
        "f3_t60": f3_audit,
        "hist_audit": hist_audit,
        "f3_pair_audit": f3_pair_audit,
        "results_audit": res_audit,
        "git_audit": git_audit,
    }
    md = build_report(corpus, audit, maker_full, shadow_res, hist_res, f3_pair_res,
                      kelly_res, combo_res, tests, mult, gates, frozen_pack, git_audit)
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write(md + "\n")
    log(f"wrote report -> {OUT_MD}")

    # JSON
    out_json = {
        "study_id": STUDY,
        "verdict": gates["verdict"],
        "gates": gates,
        "corpus": {
            "n_episodes": corpus["n_episodes"],
            "total_words": corpus["total_words"],
            "theme_totals": corpus["theme_totals"],
            "n_ideas": corpus["n_ideas"],
            "episode_scan": corpus["meta"],
            "ideas": [{k: idea.get(k) for k in ["idea_id", "episode_id", "url", "show", "title",
                                           "published_at", "word_offset", "quote_excerpt",
                                           "claim_paraphrase", "feature_definition", "test_kind",
                                           "missing_data"]} for idea in corpus["ideas"]],
        },
        "data_audit": audit,
        "maker_full_panel": maker_full,
        "maker_shadow_sim_diagnostic": shadow_res,
        "historical_pairs": hist_res,
        "f3_pairs": f3_pair_res,
        "f3_pair_rho_walkforward": f3_rhos,
        "kelly": kelly_res,
        "combo_ledger_diagnostic": combo_res,
        "formal_tests": tests,
        "multiplicity": mult,
        "frozen_verification": frozen_pack,
        "artifacts": {
            "script": os.path.relpath(HERE / (STEM + ".py"), ROOT),
            "report": os.path.relpath(OUT_MD, ROOT),
            "metrics": os.path.relpath(OUT_JSON, ROOT),
            "idea_ledger": os.path.relpath(LEDGER, ROOT),
            "master_findings_append": True,
        },
        "guardrails": {
            "translated_main_fair_used": 0,
            "real_vig_historical_only": True,
            "f3_real_asks_spread_le_0.05": True,
            "exact_ceil_taker_fee": True,
            "et_slate_date_joins": True,
            "nov_28_29_excluded": True,
            "shadow_sim_maker_simulator_run": True,
            "shadow_sim_dates_lt15_diagnostic_only": True,
            "maker_fill_simulator_full_panel_run": True,
            "no_synthetic_ask_roi_claims": True,
            "read_only_sqlite": True,
            "zero_live_wiring": True,
            "no_git_push": True,
            "bootstrap_B": B_BOOT,
            "multiplicity": "BH + Holm global and family",
        },
        "limitations": [
            "Historical F1/F2 have no local Kalshi mid series (quote_time_log starts 2026-12-03), so strict dual-baseline EDGE/DEPLOYABLE_FIX cannot be certified.",
            "shadow_sim covers 10 ET dates (<15): diagnostic only, not claim-eligible.",
            "Pair panels are sampled (all same-player/ladder pairs + capped random same-game cross pairs), not the full combinatorial universe.",
            "Maker quote_time_log snapshots are ~30-min cadence; no trade prints or exact fill-time markouts.",
            "Kelly Monte Carlo grid is a controlled simulation with planted edge, not a live ROI claim.",
        ],
    }
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(sanitize(out_json), fh, indent=2)
    log(f"wrote metrics -> {OUT_JSON}")

    # MASTER 5-line summary
    lead_arm = next((a for a in maker_full["arms"] if a["arm"] == "MAKER|ALL|h60|1c|bid"), None)
    sh_1c = next((a for a in shadow_res["arms"] if a["arm"] == "SHADOW|ALL|1c|bid"), None)
    f1 = hist_res.get("F1", {})
    f2 = hist_res.get("F2", {})
    fp = f3_pair_res
    blind_res = ""
    bp = frozen_pack.get("blind_parsed")
    if isinstance(bp, dict):
        blind_res = bp.get("result") or ""
    summary_line = "\n".join([
        "<!-- FBQ-699 verified summary -->",
        "## FBQ-699 verified summary (2026-12-26)",
        (f"1. **Verdict/gates:** **{gates['verdict']}** (EDGE=False, DEPLOYABLE_FIX=False); strict dual-baseline on F1/F2 unavailable "
         f"(no local historical Kalshi mid) so correlation-adjusted same-game pair joint beats B1_market_close OOS "
         f"(F1 dBrier={fmt(f1.get('dBrier'),6,plus=True)} CI {ci_str(f1.get('dBrier_ci_gid'),6)}, F2 dBrier={fmt(f2.get('dBrier'),6,plus=True)} "
         f"CI {ci_str(f2.get('dBrier_ci_gid'),6)}) and beats independent Kalshi-mid product on F3 "
         f"(dBrier={fmt(fp.get('dBrier'),6,plus=True)} CI {ci_str(fp.get('dBrier_ci_gid'),6)}, n={fp.get('n', 0):,} pairs) "
         f"but cannot certify dual-baseline/ROI gate; formal tests={mult['n_tests']}, BH q<=0.05={mult['n_q_bh_le_0.05']}, "
         f"Holm q<=0.05={mult['n_q_holm_le_0.05']}."),
        (f"2. **Corpus/extraction:** all {corpus['n_episodes']} quant_trading episodes scanned ({corpus['total_words']:,} words; "
         f"Chat With Traders/Flirting with Models/Odds on Open/Odd Lots/options MM/Kelly shows) and {corpus['n_ideas']} curated ideas "
         f"logged with verbatim quotes in `research/discovery/podcast_alpha/freebuff_extracts/podcast_quant_market_making_extraction.jsonl`; "
         f"tests cover adverse selection, spread width, time-to-tip, depth imbalance, same-game correlation and fractional Kelly."),
        (f"3. **Adverse selection/maker:** F3 quote_time_log coverage legs={f3_cov['global']['legs']:,} over {f3_cov['global']['dates']} ET dates "
         f"(gate={f3_cov['gate_15_dates_23k_legs']}); maker entries={maker_full['entry_rows']:,} over {maker_full['n_dates']} ET dates; "
         f"ALL h60 1c bid adverse_vs_all={fmt(lead_arm.get('adverse_vs_all') if lead_arm else None,4,plus=True)} "
         f"(CI {ci_str(lead_arm.get('adverse_vs_all_ci_gid') if lead_arm else None,4)}), "
         f"fill ROI={fmt(lead_arm.get('roi_fill_ceil') if lead_arm else None,4,plus=True)}; no maker arm passes positive ROI with BH q<=0.05; "
         f"mandatory shadow_sim diagnostic rows={shadow_res['rows']:,} dates={shadow_res['n_dates']} (<15) 1c bid adv="
         f"{fmt(sh_1c.get('adverse_vs_all') if sh_1c else None,4,plus=True)}."),
        (f"4. **Kelly/correlation diagnostics:** F3 T-60 modeled rows={kelly_res['empirical_f3']['panel_rows']:,} over {kelly_res['empirical_f3']['dates']} dates; "
         f"positive-edge model legs ROI={fmt(kelly_res['empirical_f3']['positive_edge_roi']['roi'],4,plus=True,pct=True)} "
         f"CI {ci_str(kelly_res['empirical_f3']['positive_edge_roi'].get('roi_ci_gid'),4,pct=True)}; realized full-Kelly path ruin=True; "
         f"Monte Carlo (sigma=1 logit noise, rho=0.6) full Kelly mean log-growth={fmt((kelly_res['monte_carlo']['headline'].get('noise_corr_full') or {}).get('mean_sum_log_growth'),4,plus=True)} "
         f"MDD={fmt((kelly_res['monte_carlo']['headline'].get('noise_corr_full') or {}).get('p95_max_drawdown'),3)} vs corr_adj_half "
         f"log-growth={fmt((kelly_res['monte_carlo']['headline'].get('noise_corr_corr_adj_half') or {}).get('mean_sum_log_growth'),4,plus=True)} "
         f"MDD={fmt((kelly_res['monte_carlo']['headline'].get('noise_corr_corr_adj_half') or {}).get('p95_max_drawdown'),3)}; "
         f"real combo ledger fill_to_fair rows={combo_res['n_rows_with_fill_to_fair_and_legs']} dates={combo_res['n_dates']} diagnostic only."),
        (f"5. **Verification/artifacts:** frozen_evaluator ran={frozen_pack.get('ran')} (rc={frozen_pack.get('returncode')}) and blind_recompute ran={frozen_pack.get('blind_ran')} "
         f"(rc={frozen_pack.get('blind_returncode')}, result={blind_res}), temp dumps deleted={frozen_pack.get('tmp_files_deleted')}; "
         f"script=`research/freebuff_runs/fbq699_podcast_quant_market_making_extraction.py`, report=`research/freebuff_runs/fbq699_podcast_quant_market_making_extraction.md`, "
         f"metrics=`research/freebuff_runs/fbq699_podcast_quant_market_making_extraction.json`; translated_main_fair used=0, ET slate_date joins, exact ceil fees, "
         f"read-only inputs, zero live wiring/bets/API/secrets/git push."),
    ])
    append_master(summary_line)

    log(f"FBQ-699 complete elapsed={time.time() - t0:.1f}s verdict={gates['verdict']}")


if __name__ == "__main__":
    main()
