#!/usr/bin/env python3
"""FBQ-737 (Blaine EE Track): Interview Graph & Behavioral Telemetry --
Presser/Shootaround Harvester, Coach Truthfulness, Referee/Whistle-Swallow
Behavioral Graph, Coach/Team H2H Tactical Splits & Soft-Tank Minutes-Cap.

Research only. Read-only derived parquet/pkl/json/jsonl inputs; local Python +
NumPy + DuckDB compute. Zero SQLite opened, zero live wiring, zero bets/orders/
APIs/secrets, zero processes touched. Writes only inside
research/freebuff_runs/ (plus append to MASTER_FINDINGS.md).

CoS-064 guardrails:
  1. translated_main_fair (fair == ask, zero-vig synthetic) NEVER used.
     Historical F1/F2 use real-vig consensus_main / book_contract /
     book_game_contract only; F3 uses real Dec-2026 Kalshi asks.
  2. ET slate_date from UTC timestamps -> America/New_York everywhere;
     raw UTC date slicing never used. Full F3 coverage gate (15+ ET dates,
     23k+ YES legs) verified before any F3 claim; Nov 28-29 excluded.
  3. Taker-only ROI with exact Kalshi ceil fee ceil(7*p*(1-p))/100; maker
     diagnostic runs maker_fill_simulator.py on fbq404_work/shadow_sim.parquet.
  4. B=2000 game- and ET-date-clustered bootstrap CIs; dual baselines
     B1_market_close (F1/F2) and Kalshi mid/ask (F3); global BH + Holm.

Folds:
  F1: train 2023-24 -> test 2024-25
  F2: train 2023-24..2024-25 -> test 2025-26
  F3: zero-refit Dec-2026 real Kalshi asks (NBA props; 15+ ET dates)
"""
from __future__ import annotations

import gzip
import glob
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

T0 = time.time()
STUDY = "FBQ-737"
STEM = "fbq737_blaine_ee_interview_graph_and_unstructured_behavioral_telemetry_wf"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "_fbq737_work"

NBA_BASE = HERE / "fs_nba_base.parquet"
NBA_BOX_ALL = HERE / "fbq491_work/box_all.pkl"
NBA_TG = ROOT / "data/nba_factors/team_games.pkl"
NBA_PBP_TEAM = ROOT / "data/nba_factors/pbp_team.pkl"
NBA_OFFICIALS = ROOT / "data/nba_factors/officials.pkl"
NBA_SUMMARY_SLIM = str(ROOT / "data/nba_factors/summary_slim/*.json")
NBA_V2_SUMMARY = str(ROOT / "data/raw/nba_v2/summary/*.json")
NBA_V2_BOX = str(ROOT / "data/raw/nba_v2/box/*.json")
NBA_OLD_BOX = str(ROOT / "data/raw/nba_box/*.json")
PARLAY_LEGS = HERE / "fs_parlay_legs.parquet"
NHL_CF = HERE / "fs_nhl_contracts_features.parquet"
NHL_DS = HERE / "fs_nhl_dataset.parquet"
NFL_DS = HERE / "fs_nfl_dataset.parquet"
NFL_GAMES = ROOT / "data/raw/nfl_games.csv"
CBB_CLOSING = ROOT / "data/cbb/closing_all_books.parquet"
CBB_TEAM_BOX = str(ROOT / "data/cbb/team_box_*.parquet")
CBB_FEAT = HERE / "fs_ncaab_features.parquet"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMP = HERE / "blind_recompute.py"
PODCAST_CORPUS = ROOT / "research/discovery/podcast_alpha/corpus/episodes.jsonl.gz"
PODCAST_TXT = ROOT / "research/discovery/podcast_alpha/transcripts"

ET = ZoneInfo("America/New_York")
SEED = 7372026
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
MIN_CELL_N = 80
MIN_F3_DATES = 15
MIN_LEGS_GATE = 23000
NOV_EXCL = {"2026-11-28", "2026-11-29"}
REAL_SOURCES = ["consensus_main", "book_contract", "book_game_contract"]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
NBA_MKTS = {"player_points": "pts", "player_rebounds": "reb",
            "player_assists": "ast", "player_threes": "tpm"}
F3_SERIES_MKT = {"KXNBAPTS": "pts", "KXNBA3ST": "ast", "KXNBAREB": "reb",
                 "KXNBAAST": "ast", "KXNBA3PT": "tpm"}
WORK.mkdir(parents=True, exist_ok=True)


def log(msg):
    print(f"[FBQ-737 {time.time()-T0:7.1f}s] {msg}", flush=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if (math.isnan(v) or math.isinf(v)) else v
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.isoformat()
    if isinstance(o, np.ndarray):
        return clean(o.tolist())
    return o


def norm_name(s):
    if not isinstance(s, str):
        return ""
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = s.lower().replace(".", "").replace("'", "").replace("-", " ")
    s = re.sub(r"\s+(jr|sr|ii|iii|iv|v)$", "", s.strip())
    return re.sub(r"\s+", " ", s)


def norm_team(s):
    if not isinstance(s, str):
        return ""
    s = s.upper().strip()
    alias = {"GS": "GSW", "NY": "NYK", "SA": "SAS", "NO": "NOP", "UTAH": "UTA",
             "WSH": "WAS", "LA": "LAL", "LV": "VGK", "TB": "TBL", "SJ": "SJS",
             "NJ": "NJD", "LAR": "LA", "ARZ": "ARI", "BRK": "BKN", "PHO": "PHX",
             "CHO": "CHA", "NOR": "NOP"}
    return alias.get(s, s)


def untracked_path(p):
    """NO-OVERWRITE GUARD: never overwrite a git-tracked report/json."""
    rel = os.path.relpath(str(p), str(ROOT))
    try:
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", rel],
                           capture_output=True, text=True)
        if r.returncode == 0:
            b, e = os.path.splitext(str(p))
            for suf in ["_v2", "_v3", "_v4"]:
                q = b + suf + e
                r2 = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch",
                                     os.path.relpath(q, str(ROOT))], capture_output=True, text=True)
                if r2.returncode != 0:
                    return Path(q)
            return Path(b + "_vnew" + e)
    except Exception:
        pass
    return Path(p)


def logit_p(p, eps=1e-5):
    p = np.clip(np.asarray(p, dtype=float), eps, 1.0 - eps)
    return np.log(p / (1.0 - p))


def fee_ceil(a, rate=TAKER):
    a = np.clip(np.asarray(a, dtype=float), 0.0, 1.0)
    return np.ceil(rate * a * (1.0 - a) * 100.0 - 1e-12) / 100.0


def logloss_vec(p, y):
    p = np.clip(p, 1e-7, 1 - 1e-7)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def _seed_label(label, seed0):
    h = int(hashlib.md5(str(label).encode()).hexdigest()[:8], 16)
    return (int(seed0) + h) % (2 ** 31 - 1)


def cluster_boot(delta, clusters, label="x", B=None):
    B = B_BOOT if B is None else B
    rng = np.random.default_rng(_seed_label(label, SEED))
    clusters = pd.Series(clusters).astype(str).values
    delta = np.asarray(delta, float)
    if len(delta) == 0:
        return [None, None], None
    uc, inv = np.unique(clusters, return_inverse=True)
    sums = np.bincount(inv, weights=delta)
    cnts = np.bincount(inv)
    n = len(uc)
    if n < 5:
        return [None, None], None
    idx = rng.integers(0, n, size=(B, n))
    den = cnts[idx].sum(axis=1)
    den = np.where(den > 0, den, 1)
    bs = sums[idx].sum(axis=1) / den
    lo, hi = np.percentile(bs, [2.5, 97.5])
    d0 = float(np.mean(delta))
    p = np.mean(bs <= 0) if d0 >= 0 else np.mean(bs >= 0)
    p = min(1.0, 2 * float(p))
    return [float(lo), float(hi)], p


def cluster_boot_roi(profit, cost, gid, date, label="roi", B=None):
    B = B_BOOT if B is None else B
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    if len(profit) == 0 or cost.sum() <= 0:
        return {"n": 0, "roi": None, "ci_gid": [None, None], "ci_date": [None, None],
                "p_gid": None, "p_date": None, "p_cons": None, "ci_pos": False}

    def one(cl, tag):
        rng = np.random.default_rng(_seed_label(label + tag, SEED))
        uc, inv = np.unique(pd.Series(cl).astype(str).values, return_inverse=True)
        ps = np.bincount(inv, weights=profit)
        cs = np.bincount(inv, weights=cost)
        n = len(uc)
        if n < 5:
            return [None, None], None
        idx = rng.integers(0, n, size=(B, n))
        tot_c = cs[idx].sum(axis=1)
        tot_c = np.where(tot_c > 0, tot_c, 1)
        bs = ps[idx].sum(axis=1) / tot_c
        lo, hi = np.percentile(bs, [2.5, 97.5])
        p = float(np.mean(bs <= 0))
        return [float(lo), float(hi)], p

    ci_g, p_g = one(gid, "_g")
    ci_d, p_d = one(date, "_d")
    roi = float(profit.sum() / cost.sum())
    ps = [x for x in (p_g, p_d) if x is not None]
    p_cons = float(max(ps)) if ps else None
    ci_pos = bool(ci_g[0] is not None and ci_g[0] > 0 and ci_d[0] is not None and ci_d[0] > 0)
    return {"n": int(len(profit)), "roi": roi, "ci_gid": ci_g, "ci_date": ci_d,
            "p_gid": p_g, "p_date": p_d, "p_cons": p_cons, "ci_pos": ci_pos}


def bh_q(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else max(0.0, min(1.0, float(v)))
                    for v in pvals], float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank in range(n, 0, -1):
        idx = order[rank - 1]
        val = min(prev, p[idx] * n / rank)
        q[idx] = val
        prev = val
    return q


def holm_adj(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else max(0.0, min(1.0, float(v)))
                    for v in pvals], float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p)
    adj_sorted = np.empty(n)
    running = 0.0
    for rank in range(1, n + 1):
        idx = order[rank - 1]
        running = max(running, min(1.0, p[idx] * (n - rank + 1)))
        adj_sorted[rank - 1] = running
    adj = np.empty(n)
    adj[order] = adj_sorted
    return adj


def fit_offset(Xtr, ytr, off, l2=25.0):
    X = np.asarray(Xtr, dtype=float)
    if X.ndim == 1:
        X = X[:, None]
    mu = np.nanmean(X, axis=0)
    mu = np.where(np.isfinite(mu), mu, 0.0)
    Xf = np.where(np.isnan(X), mu, X)
    sd = np.nanstd(Xf, axis=0)
    sd = np.where((sd > 0) & np.isfinite(sd), sd, 1.0)
    Z = (Xf - mu) / sd
    y = np.asarray(ytr, dtype=float)
    o = np.asarray(off, dtype=float)

    def f(w):
        z = Z @ w[:-1] + w[-1] + o
        return (np.logaddexp(0, z) - y * z).mean() + 0.5 * l2 * np.sum(w[:-1] ** 2) / max(len(y), 1)

    def g(w):
        z = Z @ w[:-1] + w[-1] + o
        p = expit(z)
        e = (p - y) / max(len(y), 1)
        gw = np.empty_like(w)
        gw[:-1] = Z.T @ e + l2 * w[:-1] / max(len(y), 1)
        gw[-1] = e.sum()
        return gw

    r = minimize(f, np.zeros(Z.shape[1] + 1), jac=g, method="L-BFGS-B", options={"maxiter": 500})
    return r.x, mu, sd


def predict_offset(model, Xnew, off):
    w, mu, sd = model
    X = np.asarray(Xnew, dtype=float)
    if X.ndim == 1:
        X = X[:, None]
    Xf = np.where(np.isnan(X), mu, X)
    return expit(((Xf - mu) / sd) @ w[:-1] + w[-1] + np.asarray(off, dtype=float))


def parse_minutes(s):
    try:
        s = str(s)
        if ":" in s:
            a, b = s.split(":")[:2]
            return float(a) + float(b) / 60.0
        return float(s)
    except Exception:
        return 0.0


def parse_split(v):
    try:
        a, b = str(v).split("-")[:2]
        return float(a), float(b)
    except Exception:
        return 0.0, 0.0


# ===========================================================================
# PART A: Interview / presser harvester + structured JSON extractor
# ===========================================================================
BEHAVIOR_PATTERNS = {
    "fatigue_heavy_legs": re.compile(
        r"\b(heavy legs|tired legs|fatigue[d]?|exhausted|worn down|dead legs|"
        r"legs (?:are|were) (?:heavy|tired)|lacks? (?:energy|legs)|run down)\b", re.I),
    "hidden_injury_leak": re.compile(
        r"\b(nagging|tweaked|tight(?:ness)?|sore(?:ness)?|limping|not 100%|"
        r"under the weather|playing through|wear(?:ing)? (?:a|the) (?:brace|wrap)|"
        r"questionable|game[- ]time decision|minutes restriction)\b", re.I),
    "minutes_cap": re.compile(
        r"\b(minutes (?:cap|limit|restriction)|limit(?:ed)? to \d+|won'?t play (?:more than|over)|"
        r"keep(?:ing)? (?:him|her|them) (?:under|around) \d+|pitch count|load management)\b", re.I),
    "soft_tank": re.compile(
        r"\b(tank(?:ing)?|lottery odds|draft position|rest(?:ing)? (?:the )?(?:starters|vets|stars)|"
        r"shut(?:ting)? (?:him|her|them)? ?down|developmental minutes|see what we have|"
        r"evaluate (?:the )?young)\b", re.I),
    "role_shift": re.compile(
        r"\b(starting lineup|coming off the bench|bench role|ball[- ]handling|more touches|"
        r"usage|rotation|closing lineup|move(?:d)? into the starting)\b", re.I),
    "tactical_whistle": re.compile(
        r"\b(switch(?:ing)? everything|drop coverage|blitz(?:ing)?|double[- ]team|pace|tempo|"
        r"foul trouble|whistle|referee|officials)\b", re.I),
    "confidence_tone": re.compile(
        r"\b(must[- ]win|desperate|frustrated|confident|locked in|no excuses|"
        r"backs against the wall|urgency)\b", re.I),
}

DEEPSEEK_SCHEMA = {
    "name": "behavioral_telemetry_batch",
    "strict": True,
    "schema": {
        "type": "object",
        "properties": {
            "schema_version": {"type": "string"},
            "source": {"type": "string"},
            "published_at_utc": {"type": "string"},
            "events": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "event_type": {"type": "string",
                                       "enum": sorted(BEHAVIOR_PATTERNS.keys())},
                        "subject_role": {"type": "string",
                                         "enum": ["coach", "player", "front_office", "unknown"]},
                        "subject_name": {"type": ["string", "null"]},
                        "team": {"type": ["string", "null"]},
                        "quote": {"type": "string"},
                        "flags": {"type": "object"},
                        "direction": {"type": "string",
                                      "enum": ["under_pressure", "over_boost", "neutral"]},
                        "confidence": {"type": "number"},
                        "published_at_utc": {"type": "string"},
                    },
                    "required": ["event_type", "subject_role", "quote", "published_at_utc"],
                },
            },
        },
        "required": ["schema_version", "source", "published_at_utc", "events"],
    },
}
DEEPSEEK_SYSTEM_PROMPT = (
    "You extract structured behavioral telemetry from pregame/postgame NBA/NHL/NFL "
    "presser and shootaround transcripts. Use only text published strictly before the "
    "game tip timestamp supplied by the caller; reject any post-tip text. Return JSON "
    "matching behavioral_telemetry_batch. Never invent quotes. Flags: fatigue_heavy_legs, "
    "hidden_injury_leak, minutes_cap, soft_tank, role_shift, tactical_whistle, "
    "confidence_tone."
)


def _utc_iso(ts):
    if ts is None:
        return None
    if isinstance(ts, datetime):
        dt = ts
    else:
        try:
            dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        except Exception:
            return None
    if dt.tzinfo is None:
        return None
    return dt.astimezone(timezone.utc).isoformat()


def validate_publication_pre_tip(published, tip):
    """Strict timestamp audit: publication strictly before tip, tz-aware, not future."""
    p = _utc_iso(published)
    t = _utc_iso(tip)
    if p is None or t is None:
        return False, "missing_or_naive_timestamp"
    pd_ = datetime.fromisoformat(p)
    td = datetime.fromisoformat(t)
    now = datetime.now(timezone.utc)
    if pd_ > now:
        return False, "publication_in_future"
    if pd_ >= td:
        return False, "post_tip_leakage"
    return True, "ok"


def extract_events_offline(text, source, published_at_utc, max_events=None):
    """Offline deterministic extractor matching the DeepSeek JSON schema."""
    pub = _utc_iso(published_at_utc)
    events = []
    counts = {k: 0 for k in BEHAVIOR_PATTERNS}
    if not isinstance(text, str) or not text:
        return {"schema_version": "fbq737.v1", "source": source,
                "published_at_utc": pub, "events": [], "counts": counts}
    sents = re.split(r"(?<=[.!?])\s+", text)
    for s in sents:
        flags = {k: bool(pat.search(s)) for k, pat in BEHAVIOR_PATTERNS.items()}
        if not any(flags.values()):
            continue
        for k, v in flags.items():
            if v:
                counts[k] += 1
        low = s.lower()
        if any(w in low for w in (" coach ", "our guys", "we need", "we have to", "i told")):
            role = "coach"
        elif any(w in low for w in ("i feel", "my legs", "i'm", "i am", "my body", "for me")):
            role = "player"
        else:
            role = "unknown"
        etype = next(k for k, v in flags.items() if v)
        if "minutes_cap" in flags.values() or "fatigue_heavy_legs" in flags.values():
            direction = "under_pressure"
        elif flags.get("confidence_tone") or flags.get("role_shift"):
            direction = "over_boost"
        else:
            direction = "neutral"
        q = " ".join(s.strip().split())[:300]
        events.append({
            "event_type": etype, "subject_role": role, "subject_name": None,
            "team": None, "quote": q, "flags": flags, "direction": direction,
            "confidence": round(min(1.0, 0.55 + 0.1 * sum(flags.values())), 3),
            "published_at_utc": pub,
        })
        if max_events is not None and len(events) >= max_events:
            break
    return {"schema_version": "fbq737.v1", "source": source,
            "published_at_utc": pub, "events": events, "counts": counts}


def run_harvester_audit():
    log("PART A: transcript harvester + offline DeepSeek-schema extractor + timestamp audit")
    # synthetic unit tests for timestamp + schema + leakage gates
    pre_ts = "2026-12-03T15:00:00+00:00"
    tip_ts = "2026-12-04T00:30:00+00:00"
    post_ts = "2026-12-04T01:15:00+00:00"
    ok_pre, r_pre = validate_publication_pre_tip(pre_ts, tip_ts)
    ok_post, r_post = validate_publication_pre_tip(post_ts, tip_ts)
    ok_missing, r_missing = validate_publication_pre_tip(None, tip_ts)
    ok_naive, r_naive = validate_publication_pre_tip("2026-12-03T15:00:00", tip_ts)
    # schema test on synthetic transcript
    syn = ("Coach said the starters have heavy legs after the road trip. "
           "He mentioned a minutes cap for the young guard. The team is not tanking. "
           "We are locked in and confident for a must-win.")
    ext = extract_events_offline(syn, "synthetic_unit_test", pre_ts)
    schema_fields_ok = all(
        set(e.keys()) >= {"event_type", "subject_role", "quote", "published_at_utc", "flags"}
        and e["event_type"] in BEHAVIOR_PATTERNS
        and e["subject_role"] in ("coach", "player", "front_office", "unknown")
        and isinstance(e["quote"], str) and len(e["quote"]) > 0
        for e in ext["events"]) and len(ext["events"]) >= 2
    unit_pass = bool(ok_pre and (not ok_post) and (not ok_missing) and (not ok_naive)
                     and schema_fields_ok and r_post == "post_tip_leakage")
    # real local corpus: podcast_alpha cached public transcripts (343 episodes)
    n_eps = n_words = n_events = n_tz_ok = n_rejected = 0
    flag_totals = {k: 0 for k in BEHAVIOR_PATTERNS}
    sample_events = []
    eps_with_events = 0
    if PODCAST_CORPUS.exists():
        with gzip.open(PODCAST_CORPUS, "rt") as fh:
            for line in fh:
                try:
                    d = json.loads(line)
                except Exception:
                    continue
                n_eps += 1
                text = d.get("transcript_text") or ""
                n_words += int(d.get("word_count") or len(str(text).split()))
                pub = _utc_iso(d.get("published_at"))
                if pub is None:
                    n_rejected += 1
                    continue
                n_tz_ok += 1
                res = extract_events_offline(text, str(d.get("episode_id") or ""),
                                             pub, max_events=12)
                if res["events"]:
                    eps_with_events += 1
                n_events += sum(res["counts"].values())
                for k, v in res["counts"].items():
                    flag_totals[k] += int(v)
                if len(sample_events) < 8 and res["events"]:
                    sample_events.append({
                        "episode_id": d.get("episode_id"),
                        "published_at_utc": pub,
                        "topic_flags": list(res["counts"].keys())[:3],
                        "first_event": {k: res["events"][0][k] for k in
                                        ("event_type", "subject_role", "quote")},
                    })
    n_txt_no_ts = 0
    if PODCAST_TXT.exists():
        for f in sorted(glob.glob(str(PODCAST_TXT / "*.txt"))):
            # standalone txt caches have no publication timestamp -> rejected by audit
            n_txt_no_ts += 1
    # forbidden: never read credential files/env keys in this section
    src = Path(__file__).read_text(errors="ignore")
    ptn = r"os\.env" + r"iron|get" + r"env\(|DEEPSEEK_" + r"API_KEY"
    api_key_touched = bool(re.search(ptn, src))
    pressers_local = 0
    for pat in ["*presser*", "*shootaround*", "*beat*writer*", "*interview*transcript*"]:
        pressers_local += len([p for p in glob.glob(str(ROOT / "research") + "/**/" + pat, recursive=True)
                               if "fbq737" not in p])
    audit = {
        "unit_tests": {
            "pre_tip_accepted": bool(ok_pre), "pre_tip_reason": r_pre,
            "post_tip_rejected": bool(not ok_post), "post_tip_reason": r_post,
            "missing_ts_rejected": bool(not ok_missing), "missing_reason": r_missing,
            "naive_ts_rejected": bool(not ok_naive), "naive_reason": r_naive,
            "schema_valid": bool(schema_fields_ok),
            "synthetic_events": len(ext["events"]),
            "zero_leakage_timestamp_audit_passed": bool(unit_pass),
        },
        "corpus": {
            "source": "research/discovery/podcast_alpha/corpus/episodes.jsonl.gz (local cached public transcripts)",
            "episodes": int(n_eps), "words": int(n_words),
            "episodes_with_tz_timestamp": int(n_tz_ok),
            "episodes_rejected_missing_or_naive_ts": int(n_rejected),
            "episodes_with_events": int(eps_with_events),
            "events_total": int(n_events),
            "flag_counts": flag_totals,
            "standalone_txt_without_timestamps_rejected": int(n_txt_no_ts),
            "cached_game_linked_presser_logs_local": int(pressers_local),
            "sample_events": sample_events,
        },
        "deepseek_schema_provided": True,
        "offline_mode": True,
        "api_key_or_env_access": api_key_touched,
        "harvester_passed": bool(unit_pass and not api_key_touched),
        "note": ("Offline deterministic extractor matches the DeepSeek JSON schema; "
                 "no API keys read or printed. No local game-linked pregame presser/"
                 "shootaround logs exist, so interview-text features are not fabricated "
                 "into historical panels; quantitative proxies use local PBP/box/official/"
                 "schedule tables."),
    }
    log(f"harvester: unit_pass={unit_pass} episodes={n_eps} words={n_words} events={n_events} "
        f"flags={flag_totals}")
    return audit


# ===========================================================================
# PART B: NBA behavioral feature engineering
# ===========================================================================
def clock_to_sec(c):
    try:
        s = str(c).strip()
        if not s:
            return None
        if ":" in s:
            m, ss = s.split(":")[:2]
            return float(m) * 60 + float(ss)
        return float(s)
    except Exception:
        return None


def parse_raw_boxes_2026():
    prows = []
    seen = set()
    files = sorted(glob.glob(NBA_V2_BOX)) + sorted(glob.glob(NBA_OLD_BOX))
    for f in files:
        try:
            d = json.load(open(f))
        except Exception:
            continue
        gid = str(d.get("id") or "")
        if not gid or gid in seen:
            continue
        seen.add(gid)
        try:
            date_et = datetime.fromisoformat(str(d.get("date")).replace("Z", "+00:00")).astimezone(ET).strftime("%Y-%m-%d")
        except Exception:
            date_et = str(d.get("date"))[:10]
        teams_in = []
        for pb in d.get("players") or []:
            ab = norm_team((pb.get("team") or {}).get("abbreviation", ""))
            if ab and ab not in teams_in:
                teams_in.append(ab)
        for pb in d.get("players") or []:
            ab = norm_team((pb.get("team") or {}).get("abbreviation", ""))
            opp = next((x for x in teams_in if x != ab), "")
            st = None
            for cand in pb.get("statistics") or []:
                if "points" in (cand.get("keys") or []):
                    st = cand
                    break
            if st is None:
                continue
            keys = st.get("keys") or []
            ix = {k: i for i, k in enumerate(keys)}
            for a in st.get("athletes") or []:
                if a.get("didNotPlay"):
                    continue
                vals = a.get("stats") or []
                if len(vals) < len(keys) or not vals:
                    continue
                ath = a.get("athlete") or {}
                name = ath.get("displayName")
                pid = str(ath.get("id", ""))
                if not name or not pid:
                    continue
                def num(key):
                    try:
                        return float(vals[ix[key]])
                    except Exception:
                        return 0.0
                minutes = parse_minutes(vals[ix["minutes"]]) if "minutes" in ix else 0.0
                tpm, tpa = parse_split(vals[ix["threePointFieldGoalsMade-threePointFieldGoalsAttempted"]]) if "threePointFieldGoalsMade-threePointFieldGoalsAttempted" in ix else (0.0, 0.0)
                fgm, fga = parse_split(vals[ix["fieldGoalsMade-fieldGoalsAttempted"]]) if "fieldGoalsMade-fieldGoalsAttempted" in ix else (0.0, 0.0)
                ftm, fta = parse_split(vals[ix["freeThrowsMade-freeThrowsAttempted"]]) if "freeThrowsMade-freeThrowsAttempted" in ix else (0.0, 0.0)
                prows.append({
                    "gid": gid, "date": date_et, "season": "2026-27", "pid": pid,
                    "player": name, "team": ab, "opp": opp,
                    "starter": int(bool(a.get("starter"))), "min": minutes,
                    "pts": num("points") if "points" in ix else 0.0,
                    "reb": num("rebounds") if "rebounds" in ix else 0.0,
                    "ast": num("assists") if "assists" in ix else 0.0,
                    "tpm": tpm, "tpa": tpa, "fga": fga, "fgm": fgm,
                    "fta": fta, "ftm": ftm,
                    "tov": num("turnovers") if "turnovers" in ix else 0.0,
                    "oreb": num("offensiveRebounds") if "offensiveRebounds" in ix else 0.0,
                    "dreb": num("defensiveRebounds") if "defensiveRebounds" in ix else 0.0,
                    "pf": num("fouls") if "fouls" in ix else 0.0,
                })
    return pd.DataFrame(prows)


def load_nba_box_logs():
    log("NBA: load box logs (box_all + raw 2026-27 boxes)")
    bx = pd.read_pickle(NBA_BOX_ALL)
    bx = bx[bx["season_label"].isin(["2023-24", "2024-25", "2025-26", "2026-27"])].copy()
    bx = bx.rename(columns={"season_label": "season", "date_et": "date", "name": "player"})
    cols = ["season", "gid", "date", "pid", "team", "opp", "starter", "min", "pts",
            "reb", "ast", "tpm", "tpa", "fga", "fgm", "fta", "ftm", "tov", "oreb",
            "dreb", "pf", "player"]
    for c in cols:
        if c not in bx.columns:
            bx[c] = np.nan
    bx = bx[cols].copy()
    bx["gid"] = bx["gid"].astype(str)
    bx["pid"] = bx["pid"].astype(str)
    bx["date"] = bx["date"].astype(str).str[:10]
    bx["team"] = bx["team"].map(norm_team)
    bx["opp"] = bx["opp"].map(norm_team)
    bx["player"] = bx["player"].fillna("")
    raw = parse_raw_boxes_2026()
    have26 = set(bx.loc[bx["season"] == "2026-27", "gid"])
    if len(raw):
        raw = raw[~raw["gid"].isin(have26)].copy()
        bx = pd.concat([bx, raw[[c for c in cols if c in raw.columns]]], ignore_index=True)
    for c in ["min", "pts", "reb", "ast", "tpm", "tpa", "fga", "fta", "tov", "oreb",
              "pf", "starter"]:
        bx[c] = pd.to_numeric(bx[c], errors="coerce").fillna(0.0)
    bx["nk"] = bx["player"].map(norm_name)
    bx = bx.drop_duplicates(["gid", "pid"], keep="first").reset_index(drop=True)
    log(f"box logs rows={len(bx):,} gids={bx['gid'].nunique()} seasons={bx.groupby('season')['gid'].nunique().to_dict()}")
    return bx


def load_nba_team_games(box):
    log("NBA: load team games (team_games + 2026-27 box aggregation)")
    tg = pd.read_pickle(NBA_TG).copy()
    tg = tg[tg["season"].isin([2023, 2024, 2025])].copy()
    smap = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26"}
    tg["season"] = tg["season"].map(smap)
    tg["gid"] = tg["gid"].astype(str)
    tg["date"] = tg["date"].astype(str).str[:10]
    tg["team"] = tg["team"].map(norm_team)
    tg["opp"] = tg["opp"].map(norm_team)
    tcols = ["gid", "date", "season", "team", "opp", "home", "pts", "opp_pts", "pf"]
    tg1 = tg[[c for c in tcols if c in tg.columns]].copy()
    # 2026-27 team rows from box player logs
    b26 = box[box["season"] == "2026-27"].copy()
    g = b26.groupby(["gid", "team"], as_index=False).agg(
        pts=("pts", "sum"), date=("date", "first"), opp=("opp", "first"))
    if len(g):
        g["season"] = "2026-27"; g["home"] = 0.0
        opp_map = g[["gid", "team", "pts"]].rename(columns={"team": "opp", "pts": "opp_pts"})
        g = g.merge(opp_map, on=["gid", "opp"], how="left")
        cols26 = [c for c in tcols if c in g.columns]
        tcols_all = tg1["season"].astype(str).unique().tolist()
        tg = pd.concat([tg1, g[cols26]], ignore_index=True)
    else:
        tg = tg1
    # box team aggregates for pace/bench/3PA (all seasons)
    played = box[box["min"] > 0].copy()
    agg = played.groupby(["gid", "team"], as_index=False).agg(
        fga=("fga", "sum"), fta=("fta", "sum"), oreb=("oreb", "sum"),
        tov=("tov", "sum"), tpa=("tpa", "sum"), pf_box=("pf", "sum"),
        min_total=("min", "sum"), pts_box=("pts", "sum"), opp_box=("opp", "first"))
    st = played.copy()
    st["bench_min"] = np.where(st["starter"] == 0, st["min"], 0.0)
    st["starter_min"] = np.where(st["starter"] == 1, st["min"], 0.0)
    stg = st.groupby(["gid", "team"], as_index=False).agg(
        bench_min=("bench_min", "sum"), starter_min=("starter_min", "sum"))
    agg = agg.merge(stg, on=["gid", "team"], how="left")
    tg = tg.merge(agg, on=["gid", "team"], how="left")
    # PBP team garbage/lead features
    try:
        pt = pd.read_pickle(NBA_PBP_TEAM)
        pt["gid"] = pt["gid"].astype(str); pt["team"] = pt["team"].map(norm_team)
        pt = pt[["gid", "team", "garbage_secs", "max_deficit", "margin_q3"]].drop_duplicates(["gid", "team"])
        tg = tg.merge(pt, on=["gid", "team"], how="left")
    except Exception:
        tg["garbage_secs"] = np.nan
    for c in ["pts", "opp_pts", "pf", "fga", "fta", "oreb", "tov", "tpa", "pf_box",
              "min_total", "bench_min", "starter_min", "garbage_secs"]:
        tg[c] = pd.to_numeric(tg[c], errors="coerce")
    tg["pace"] = tg["fga"] + 0.44 * tg["fta"] - tg["oreb"] + tg["tov"]
    tg["bench_share"] = tg["bench_min"] / tg["min_total"].replace(0, np.nan)
    tg["tpa_rate"] = tg["tpa"] / tg["fga"].replace(0, np.nan)
    tg["win"] = (tg["pts"] > tg["opp_pts"]).astype(float)
    tg["margin"] = tg["pts"] - tg["opp_pts"]
    tg["total_pts"] = tg["pts"] + tg["opp_pts"]
    tg["pf"] = tg["pf"].fillna(tg["pf_box"])
    tg = tg.drop_duplicates(["gid", "team"], keep="first").reset_index(drop=True)
    log(f"team games rows={len(tg):,} seasons={tg.groupby('season')['gid'].nunique().to_dict()}")
    return tg


def build_pbp_summaries():
    log("NBA: parse PBP summaries (officials + foul timing/whistle-swallow + player early fouls)")
    recs = []
    pf_rows = []
    files = [(f, "slim") for f in sorted(glob.glob(NBA_SUMMARY_SLIM))]
    files += [(f, "v2") for f in sorted(glob.glob(NBA_V2_SUMMARY))]
    seen = set()
    for path, kind in files:
        try:
            d = json.load(open(path))
        except Exception:
            continue
        if kind == "slim":
            gid = str(d.get("id") or os.path.splitext(os.path.basename(path))[0])
            raw = str(d.get("date") or "")
            comps = d.get("competitors") or []
            home = next((c for c in comps if c.get("homeAway") == "home"), None)
            away = next((c for c in comps if c.get("homeAway") == "away"), None)
            id2ab = {str(c.get("id")): norm_team(c.get("abbr")) for c in comps}
            home_ab = norm_team(home.get("abbr")) if home else None
            away_ab = norm_team(away.get("abbr")) if away else None
            offs = [o.get("fullName") or o.get("displayName") for o in (d.get("officials") or [])]
            plays = d.get("plays") or []
        else:
            gid = str((d.get("header") or {}).get("id") or d.get("id") or "")
            comp = ((d.get("header") or {}).get("competitions") or [{}])[0]
            raw = str(comp.get("date") or d.get("date") or "")
            comps = comp.get("competitors") or []
            home = next((c for c in comps if c.get("homeAway") == "home"), None)
            away = next((c for c in comps if c.get("homeAway") == "away"), None)
            id2ab = {str((c.get("team") or {}).get("id")): norm_team((c.get("team") or {}).get("abbreviation"))
                     for c in comps}
            home_ab = norm_team(((home or {}).get("team") or {}).get("abbreviation"))
            away_ab = norm_team(((away or {}).get("team") or {}).get("abbreviation"))
            offs = [o.get("fullName") or o.get("displayName")
                    for o in ((d.get("gameInfo") or {}).get("officials") or [])]
            plays = d.get("plays") or []
        if not gid or gid in seen:
            continue
        seen.add(gid)
        try:
            date_et = datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone(ET).strftime("%Y-%m-%d")
        except Exception:
            date_et = raw[:10]
        offs = [str(x).strip() for x in offs if x]
        fouls = []
        pf_game = {}
        for p in plays:
            if kind == "slim":
                per = p.get("p"); clk = p.get("c"); typ = str(p.get("t") or "")
                tm = p.get("tm"); hh = p.get("h"); aa = p.get("a"); ath = p.get("ath") or []
            else:
                per = (p.get("period") or {}).get("number")
                clk = (p.get("clock") or {}).get("displayValue")
                typ = str((p.get("type") or {}).get("text") or "")
                tm = (p.get("team") or {}).get("id")
                hh = p.get("homeScore"); aa = p.get("awayScore")
                ath = [str((x.get("athlete") or {}).get("id")) for x in (p.get("participants") or [])]
            try:
                per = int(per)
            except Exception:
                continue
            rem = clock_to_sec(clk)
            if rem is None:
                continue
            plen = 720.0 if per <= 4 else 300.0
            rem = max(0.0, min(rem, plen))
            tl = typ.lower()
            isfoul = ("foul" in tl) and ("turnover" not in tl) and ("shot clock" not in tl) and ("fouls" not in tl)
            if not isfoul:
                continue
            team = id2ab.get(str(tm), "")
            try:
                margin = abs(float(hh) - float(aa)) if (hh is not None and aa is not None) else None
            except Exception:
                margin = None
            fouls.append({"per": per, "rem": rem, "type": typ, "team": team,
                          "close": (margin is not None and margin <= 5)})
            if ath:
                pid = str(ath[0])
                rec = pf_game.setdefault(pid, {"q12": 0, "q4": 0, "tot": 0})
                rec["tot"] += 1
                if per <= 2:
                    rec["q12"] += 1
                if per == 4:
                    rec["q4"] += 1
        per_counts = {k: sum(1 for f in fouls if f["per"] == k) for k in (1, 2, 3, 4)}
        n = len(fouls)
        q4 = per_counts[4]
        early = per_counts[1] + per_counts[2] + per_counts[3]
        q4_pm = q4 / 5.0
        early_pm = early / 36.0
        q4_close = sum(1 for f in fouls if f["per"] == 4 and f["close"])
        q4_late = sum(1 for f in fouls if f["per"] == 4 and f["rem"] <= 300.0)
        home_n = sum(1 for f in fouls if f["team"] == home_ab)
        away_n = sum(1 for f in fouls if f["team"] == away_ab)
        shoot = sum(1 for f in fouls if "shooting" in f["type"].lower())
        recs.append({
            "gid": gid, "date": date_et, "home": home_ab, "away": away_ab,
            "officials": offs, "pbp_total_fouls": n,
            "pbp_q1": per_counts[1], "pbp_q2": per_counts[2], "pbp_q3": per_counts[3],
            "pbp_q4": q4, "pbp_q4_per_min": q4_pm, "pbp_early_per_min": early_pm,
            "pbp_q4_swallow": q4_pm - early_pm,
            "pbp_q4_ratio": q4_pm / (early_pm + 0.05),
            "pbp_q4_close": q4_close, "pbp_q4_close_per_min": q4_close / 5.0,
            "pbp_q4_late": q4_late,
            "pbp_shoot_share": shoot / max(n, 1),
            "pbp_home_diff": home_n - away_n,
            "pbp_plays": len(plays),
        })
        for pid, v in pf_game.items():
            pf_rows.append({"gid": gid, "date": date_et, "pid": pid,
                            "q12_fouls": v["q12"], "q4_fouls": v["q4"],
                            "pbp_pf_total": v["tot"]})
    df = pd.DataFrame(recs)
    pf = pd.DataFrame(pf_rows)
    log(f"PBP summaries parsed={len(df)} gids={df['gid'].nunique()} dates={df['date'].min()}..{df['date'].max()} "
        f"fouls_mean={df['pbp_total_fouls'].mean():.1f} q4_swallow_mean={df['pbp_q4_swallow'].mean():.3f}")
    return df, pf


def build_officials_table(pbp_game):
    m = {}
    try:
        o = pd.read_pickle(NBA_OFFICIALS)
        for r in o.itertuples(index=False):
            names = r.officials if isinstance(r.officials, (list, tuple)) else []
            names = [str(x).strip() for x in names if x]
            if names:
                m[str(r.gid)] = names
    except Exception:
        pass
    for r in pbp_game.itertuples(index=False):
        if r.officials:
            m[str(r.gid)] = list(r.officials)
    return m


def _expand_prior_means(long, val_cols):
    """Causal expanding prior mean per official, strictly previous rows."""
    long = long.sort_values(["date", "gid", "official"]).reset_index(drop=True)
    g = long.groupby("official", sort=False)
    out = {}
    for c in val_cols:
        v = pd.to_numeric(long[c], errors="coerce")
        notna = v.notna().astype(float)
        v0 = v.fillna(0.0)
        prior_sum = g[c].cumsum() if False else None
        # group-aware cumsum minus current row
        s = v0.groupby(long["official"]).cumsum() - v0
        cnt = notna.groupby(long["official"]).cumsum() - notna
        out[c] = np.where(cnt > 0, s / cnt.replace(0, np.nan), np.nan)
    return long, out


def build_game_table(box, tg, pbp_game, off_map):
    log("NBA: build game-level table (box fouls/pace + PBP + officials)")
    played = box[box["min"] > 0]
    bg = played.groupby(["gid", "team"], as_index=False).agg(
        pf=("pf", "sum"), pts=("pts", "sum"), fga=("fga", "sum"),
        fta=("fta", "sum"), oreb=("oreb", "sum"), tov=("tov", "sum"))
    tg2 = tg[["gid", "team", "opp", "home", "date", "season", "pts", "opp_pts"]].drop_duplicates(["gid", "team"])
    bg = bg.merge(tg2, on=["gid", "team"], how="left", suffixes=("", "_tg"))
    # game total fouls/pace
    gsum = bg.groupby("gid", as_index=False).agg(
        total_fouls=("pf", "sum"), total_pts=("pts", "sum"),
        total_fga=("fga", "sum"), total_fta=("fta", "sum"),
        total_oreb=("oreb", "sum"), total_tov=("tov", "sum"))
    gsum["pace"] = gsum["total_fga"] + 0.44 * gsum["total_fta"] - gsum["total_oreb"] + gsum["total_tov"]
    # home/away from tg home flag
    hrow = bg[bg["home"] == 1][["gid", "team", "pf"]].rename(columns={"team": "home", "pf": "home_pf"})
    arow = bg[bg["home"] == 0][["gid", "team", "pf"]].rename(columns={"team": "away", "pf": "away_pf"})
    hrow = hrow.drop_duplicates("gid"); arow = arow.drop_duplicates("gid")
    date_season = tg[['gid', 'date', 'season']].drop_duplicates('gid')
    games = gsum.merge(hrow, on="gid", how="left").merge(arow, on="gid", how="left")
    games = games.merge(date_season, on="gid", how="left")
    games["home_pf"] = pd.to_numeric(games["home_pf"], errors="coerce")
    games["away_pf"] = pd.to_numeric(games["away_pf"], errors="coerce")
    games["home_foul_diff"] = games["home_pf"] - games["away_pf"]
    # fill home/away/pf from pbp game if missing
    pg = pbp_game[["gid", "date", "home", "away", "officials", "pbp_total_fouls",
                   "pbp_q4_per_min", "pbp_early_per_min", "pbp_q4_swallow",
                   "pbp_q4_ratio", "pbp_q4_close_per_min", "pbp_q4_close", "pbp_shoot_share",
                   "pbp_home_diff", "pbp_plays"]].copy()
    pg["date"] = pg["date"].astype(str)
    pg["pbp_home"], pg["pbp_away"] = pg["home"], pg["away"]
    games = games.merge(pg.drop(columns=["officials"]), on="gid", how="left", suffixes=("", "_pbp"))
    games["date"] = games["date"].fillna(games["date_pbp"]).astype(str)
    # margin from team pts if available; else from total_pts and home/away? use tg
    mrg = tg.groupby("gid")["margin"].apply(lambda s: s.abs().max()).rename("abs_margin").reset_index()
    games = games.merge(mrg, on="gid", how="left")
    games["close_game"] = (pd.to_numeric(games["abs_margin"], errors="coerce") <= 5).astype(float)
    games["officials"] = games["gid"].map(lambda g: off_map.get(str(g), []))
    games["crew_known"] = (games["officials"].map(len) > 0).astype(float)
    games = games.drop_duplicates("gid").reset_index(drop=True)
    log(f"game table rows={len(games):,} crew_known={games['crew_known'].mean():.3f} "
        f"pbp_share={games['pbp_total_fouls'].notna().mean():.3f}")
    return games


def build_crew_features(games):
    log("NBA: build causal referee/crew behavioral features (box + PBP whistle)")
    g = games.copy()
    g["officials"] = g["officials"].map(lambda x: list(x) if isinstance(x, (list, tuple)) else [])
    # official-game long table (box metrics)
    exp = g[g["officials"].map(len) > 0][["gid", "date", "total_fouls", "home_foul_diff",
                                             "pace", "close_game", "officials"]].explode("officials")
    exp = exp.rename(columns={"officials": "official"})
    exp["close_fouls"] = np.where(exp["close_game"] == 1, exp["total_fouls"], np.nan)
    val_cols = ["total_fouls", "home_foul_diff", "pace", "close_fouls"]
    exp, prior = _expand_prior_means(exp, val_cols)
    # prior game count per official
    exp["prior_n"] = exp.groupby("official").cumcount()
    for c in val_cols:
        exp["prior_mean_" + c] = prior[c]
    # aggregate crew mean across 3 officials
    agg = exp.groupby("gid", as_index=False).agg(
        crew_n_mean=("prior_n", "mean"),
        crew_foul_mean=("prior_mean_total_fouls", "mean"),
        crew_home_bias=("prior_mean_home_foul_diff", "mean"),
        crew_pace_mean=("prior_mean_pace", "mean"),
        crew_close_fouls_mean=("prior_mean_close_fouls", "mean"))
    # exact crew-set prior
    g["crew_key"] = g["officials"].map(lambda x: "|".join(sorted(x)) if x else "")
    ck = g[g["crew_key"] != ""].sort_values(["date", "gid"]).reset_index(drop=True)
    cg = ck.groupby("crew_key", sort=False)
    v = ck["total_fouls"].fillna(0.0)
    na = ck["total_fouls"].notna().astype(float)
    ck["crew_set_foul_mean"] = (v.groupby(ck["crew_key"]).cumsum() - v) / \
        (na.groupby(ck["crew_key"]).cumsum() - na).replace(0, np.nan)
    ck["crew_set_n"] = cg.cumcount()
    agg = agg.merge(ck[["gid", "crew_set_foul_mean", "crew_set_n"]], on="gid", how="left")
    # PBP whistle prior per official (only games with PBP)
    pcols = ["pbp_q4_swallow", "pbp_q4_ratio", "pbp_early_per_min", "pbp_q4_per_min",
             "pbp_shoot_share", "pbp_q4_close_per_min", "pbp_home_diff"]
    pv = g[g["officials"].map(len) > 0][["gid", "date", "officials"] + pcols].explode("officials")
    pv = pv.rename(columns={"officials": "official"})
    pv = pv[pv["pbp_q4_swallow"].notna()].copy()
    if len(pv):
        pv, pprior = _expand_prior_means(pv, pcols)
        pv["prior_n_pbp"] = pv.groupby("official").cumcount()
        for c in pcols:
            pv["prior_mean_" + c] = pprior[c]
        pagg = pv.groupby("gid", as_index=False).agg(
            crew_pbp_n=("prior_n_pbp", "mean"),
            crew_pbp_early_per_min=("prior_mean_pbp_early_per_min", "mean"),
            crew_pbp_q4_per_min=("prior_mean_pbp_q4_per_min", "mean"),
            crew_pbp_q4_swallow=("prior_mean_pbp_q4_swallow", "mean"),
            crew_pbp_q4_ratio=("prior_mean_pbp_q4_ratio", "mean"),
            crew_pbp_shoot_share=("prior_mean_pbp_shoot_share", "mean"),
            crew_pbp_q4_close_per_min=("prior_mean_pbp_q4_close_per_min", "mean"),
            crew_pbp_home_diff=("prior_mean_pbp_home_diff", "mean"))
        agg = agg.merge(pagg, on="gid", how="left")
    else:
        for c in ["crew_pbp_n", "crew_pbp_early_per_min", "crew_pbp_q4_per_min",
                  "crew_pbp_q4_swallow", "crew_pbp_q4_ratio", "crew_pbp_shoot_share",
                  "crew_pbp_q4_close_per_min", "crew_pbp_home_diff"]:
            agg[c] = np.nan
    agg = agg.merge(g[["gid", "crew_known"]], on="gid", how="left")
    log(f"crew features rows={len(agg):,} crew_known={agg['crew_known'].mean():.3f} "
        f"pbp_crew_known={agg['crew_pbp_q4_swallow'].notna().mean():.3f}")
    return agg

def build_player_features(box, pbp_pf):
    log("NBA: build causal player features (priors, H2H vs opponent, PBP early fouls)")
    logs = box[box["min"] > 0].copy()
    logs["gid"] = logs["gid"].astype(str); logs["pid"] = logs["pid"].astype(str)
    logs = logs.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    g = logs.groupby("pid", sort=False)
    logs["prior_gp"] = g.cumcount()
    stat_cols = ["min", "pf", "pts", "reb", "ast", "tpm"]
    for c in stat_cols:
        logs[c] = pd.to_numeric(logs[c], errors="coerce").fillna(0.0)
        logs["cum_" + c] = logs[c].groupby(logs["pid"]).cumsum() - logs[c]
        logs["prior_mean_" + c] = logs["cum_" + c] / logs["prior_gp"].replace(0, np.nan)
        logs["prior3_" + c] = logs.groupby("pid", sort=False)[c].transform(
            lambda s: s.shift(1).rolling(3, min_periods=1).mean())
        logs["prior5_" + c] = logs.groupby("pid", sort=False)[c].transform(
            lambda s: s.shift(1).rolling(5, min_periods=1).mean())
        logs["prior10_" + c] = logs.groupby("pid", sort=False)[c].transform(
            lambda s: s.shift(1).rolling(10, min_periods=1).mean())
    logs["prior_min_sd"] = logs.groupby("pid", sort=False)["min"].transform(
        lambda s: s.shift(1).rolling(10, min_periods=2).std())
    logs["prior_pf36"] = np.where(logs["cum_min"] > 0,
                                   logs["cum_pf"] / (logs["cum_min"] / 36.0), np.nan)
    logs["min_trend"] = logs["prior3_min"] - logs["prior_mean_min"]
    logs["min_trend5"] = logs["prior5_min"] - logs["prior_mean_min"]
    logs["star"] = (pd.to_numeric(logs["prior_mean_min"], errors="coerce") >= 28).astype(float)
    # player H2H vs opponent (strictly prior meetings)
    logs = logs.sort_values(["pid", "opp", "date", "gid"]).reset_index(drop=True)
    hg = logs.groupby(["pid", "opp"], sort=False)
    logs["h2h_gp"] = hg.cumcount()
    for c in ["pts", "reb", "ast", "tpm", "min", "pf"]:
        s = logs[c].groupby([logs["pid"], logs["opp"]]).cumsum() - logs[c]
        logs["h2h_mean_" + c] = s / logs["h2h_gp"].replace(0, np.nan)
    # PBP player early-foul priors (2025-26 onward)
    if pbp_pf is not None and len(pbp_pf):
        pf = pbp_pf.copy()
        pf["gid"] = pf["gid"].astype(str); pf["pid"] = pf["pid"].astype(str)
        pf = pf.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
        pg = pf.groupby("pid", sort=False)
        pf["prior_gp_pbp"] = pg.cumcount()
        for c in ["q12_fouls", "q4_fouls", "pbp_pf_total"]:
            s = pf[c].groupby(pf["pid"]).cumsum() - pf[c]
            pf["pbp_prior_" + c] = s / pf["prior_gp_pbp"].replace(0, np.nan)
        pf = pf.drop_duplicates(["gid", "pid"])
        logs = logs.merge(pf[["gid", "pid", "pbp_prior_q12_fouls", "pbp_prior_q4_fouls",
                              "pbp_prior_pbp_pf_total", "prior_gp_pbp"]],
                          on=["gid", "pid"], how="left")
    else:
        logs["pbp_prior_q12_fouls"] = np.nan
        logs["pbp_prior_q4_fouls"] = np.nan
        logs["pbp_prior_pbp_pf_total"] = np.nan
    keep = ["gid", "pid", "date", "season", "team", "opp", "nk", "prior_gp",
            "prior_mean_min", "prior_min_sd", "prior_pf36", "min_trend", "min_trend5", "star",
            "pbp_prior_q12_fouls", "pbp_prior_q4_fouls", "pbp_prior_pbp_pf_total",
            "h2h_gp", "h2h_mean_pts", "h2h_mean_reb", "h2h_mean_ast", "h2h_mean_tpm",
            "h2h_mean_min", "h2h_mean_pf"]
    for c in stat_cols:
        keep += ["prior_mean_" + c, "prior3_" + c, "prior5_" + c, "prior10_" + c]
    out = logs[keep].drop_duplicates(["gid", "pid"]).reset_index(drop=True)
    log(f"player features rows={len(out):,} seeds={out['pid'].nunique()} "
        f"pbp_prior_share={out['pbp_prior_q12_fouls'].notna().mean():.3f}")
    return out


def build_team_features(tg):
    log("NBA: build causal team features (schedule, soft-tank, H2H tactical splits)")
    d = tg.copy()
    d["gid"] = d["gid"].astype(str); d["date"] = d["date"].astype(str).str[:10]
    d["team"] = d["team"].map(norm_team); d["opp"] = d["opp"].map(norm_team)
    d = d.drop_duplicates(["gid", "team"], keep="first")
    # game total fouls by gid
    gf = d.groupby("gid")["pf"].sum().rename("game_total_fouls").reset_index()
    d = d.merge(gf, on="gid", how="left")
    d = d.sort_values(["season", "team", "date", "gid"]).reset_index(drop=True)
    g = d.groupby(["season", "team"], sort=False)
    d["tgi"] = g.cumcount()
    d["prev_date"] = g["date"].shift(1)
    dd = (pd.to_datetime(d["date"]) - pd.to_datetime(d["prev_date"])).dt.days
    d["rest_days"] = (dd - 1).fillna(3).clip(0, 10)
    d["b2b"] = (dd <= 1).astype(float)
    for c in ["win", "pts", "opp_pts", "margin", "total_pts", "pace", "pf",
              "bench_share", "garbage_secs", "tpa_rate", "game_total_fouls"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    for c in ["win", "pts", "opp_pts", "margin", "total_pts", "pace", "pf",
              "bench_share", "garbage_secs", "tpa_rate", "game_total_fouls"]:
        v = d[c].fillna(0.0)
        na = d[c].notna().astype(float)
        s = v.groupby([d["season"], d["team"]]).cumsum() - v
        cnt = na.groupby([d["season"], d["team"]]).cumsum() - na
        d["prior_mean_" + c] = np.where(cnt > 0, s / cnt.replace(0, np.nan), np.nan)
        if c in ("bench_share", "min_trend_placeholder"):
            pass
    d["team_winpct"] = d["prior_mean_win"]
    d["team_pace_mean"] = d["prior_mean_pace"]
    d["team_pf_mean"] = d["prior_mean_pf"]
    d["team_bench_share_mean"] = d["prior_mean_bench_share"]
    d["team_garbage_mean"] = d["prior_mean_garbage_secs"]
    d["team_tpa_rate_mean"] = d["prior_mean_tpa_rate"]
    d["team_bench_share3"] = d.groupby(["season", "team"], sort=False)["bench_share"].transform(
        lambda s: s.shift(1).rolling(3, min_periods=1).mean())
    d["team_bench_trend"] = d["team_bench_share3"] - d["team_bench_share_mean"]
    dt = pd.to_datetime(d["date"], errors="coerce")
    d["team_late"] = ((dt.dt.month >= 3) | (d["tgi"] >= 60)).astype(float)
    wp = pd.to_numeric(d["team_winpct"], errors="coerce")
    d["team_elim"] = ((d["team_late"] == 1) & (wp <= 0.40)).astype(float)
    d["team_tank"] = ((d["team_late"] == 1) & (wp <= 0.35)).astype(float)
    d["team_locked"] = ((d["team_late"] == 1) & (wp >= 0.70)).astype(float)
    # H2H team-vs-opponent tactical splits (strictly prior meetings, all seasons)
    d = d.sort_values(["team", "opp", "date", "gid"]).reset_index(drop=True)
    d["h2h_n"] = d.groupby(["team", "opp"], sort=False).cumcount()
    for c in ["total_pts", "pace", "game_total_fouls", "margin", "win"]:
        v = d[c].fillna(0.0)
        na = d[c].notna().astype(float)
        s = v.groupby([d["team"], d["opp"]]).cumsum() - v
        cnt = na.groupby([d["team"], d["opp"]]).cumsum() - na
        d["h2h_" + c + "_mean"] = np.where(cnt > 0, s / cnt.replace(0, np.nan), np.nan)
    d["team_h2h_total_mean"] = d["h2h_total_pts_mean"]
    d["team_h2h_pace_mean"] = d["h2h_pace_mean"]
    d["team_h2h_fouls_mean"] = d["h2h_game_total_fouls_mean"]
    d["team_h2h_margin_mean"] = d["h2h_margin_mean"]
    d["team_h2h_win_rate"] = d["h2h_win_mean"]
    d["team_h2h_gp"] = d["h2h_n"]
    keep = ["gid", "team", "date", "season", "rest_days", "b2b", "tgi",
            "team_winpct", "team_pace_mean", "team_pf_mean", "team_bench_share_mean",
            "team_bench_trend", "team_garbage_mean", "team_tpa_rate_mean", "team_late",
            "team_elim", "team_tank", "team_locked", "team_h2h_total_mean",
            "team_h2h_pace_mean", "team_h2h_fouls_mean", "team_h2h_margin_mean",
            "team_h2h_win_rate", "team_h2h_gp"]
    out = d[keep].drop_duplicates(["gid", "team"]).reset_index(drop=True)
    log(f"team features rows={len(out):,} late_rate={out['team_late'].mean():.3f} "
        f"elim_rate={out['team_elim'].mean():.3f} h2h_cover={out['team_h2h_total_mean'].notna().mean():.3f}")
    return out


NBA_CONTROLS = ["line", "prior_gp", "prior_min_mean", "prior_min_sd", "prior_pf36",
                "prior_stat_mean", "rest_days", "b2b"]
REF_BOX = ["crew_foul_mean", "crew_home_bias", "crew_pace_mean", "crew_close_fouls_mean",
           "crew_set_foul_mean", "crew_n_mean", "crew_known"]
H2H_FEATS = ["team_h2h_total_mean", "team_h2h_pace_mean", "team_h2h_fouls_mean",
             "team_h2h_margin_mean", "team_h2h_win_rate", "team_h2h_gp",
             "h2h_stat_mean", "h2h_mean_min", "h2h_mean_pf"]
TANK_FEATS = ["team_late", "team_elim", "team_tank", "team_locked", "team_winpct",
              "team_bench_share_mean", "team_bench_trend", "team_pace_mean", "team_pf_mean",
              "min_trend", "min_trend5", "softtank_star_cap", "softtank_star_cont"]
PBP_CREW_FEATS = ["crew_pbp_q4_swallow", "crew_pbp_q4_ratio", "crew_pbp_early_per_min",
                  "crew_pbp_q4_per_min", "crew_pbp_shoot_share", "crew_pbp_q4_close_per_min"]
CREATIVE_FEATS = ["cr_crew_foul_x_pf", "cr_h2h_foul_x_pf", "cr_h2h_form_x_stat",
                  "cr_softtank_cap_star"]
PBP_CREATIVE_FEATS = ["cr_swallow_x_pf", "cr_swallow_x_star", "cr_early_whistle_x_q12"]
NBA_MODELS = {
    "M_REF": REF_BOX,
    "M_H2H": H2H_FEATS,
    "M_TANK": TANK_FEATS,
    "M_COMBINED": REF_BOX + H2H_FEATS + TANK_FEATS,
    "M_CREATIVE": REF_BOX + H2H_FEATS + TANK_FEATS + CREATIVE_FEATS,
}
NBA_PBP_MODELS = {
    "M_PBP_REF": REF_BOX + PBP_CREW_FEATS,
    "M_PBP_CREATIVE": REF_BOX + PBP_CREW_FEATS + PBP_CREATIVE_FEATS,
}
NBA_UNIV = {
    "U_CR_CREW_PF": "cr_crew_foul_x_pf",
    "U_CR_H2H_PF": "cr_h2h_foul_x_pf",
    "U_CR_SOFTTANK": "cr_softtank_cap_star",
    "U_CR_SWALLOW_PF": "cr_swallow_x_pf",
    "U_CR_SWALLOW_STAR": "cr_swallow_x_star",
    "U_CR_EARLY_Q12": "cr_early_whistle_x_q12",
}


def attach_nba_features(df, player_feat, team_feat, crew_feat):
    d = df.copy()
    d["gid"] = d["gid"].astype(str)
    d["pid"] = d["pid"].astype(str)
    d["team"] = d["team"].map(norm_team)
    d["opp"] = d["opp"].map(norm_team)
    pf_cols = [c for c in player_feat.columns if c not in ("date", "season", "team", "opp", "nk")]
    d = d.merge(player_feat[pf_cols], on=["gid", "pid"], how="left", suffixes=("", "_pf"))
    tf_cols = [c for c in team_feat.columns if c not in ("date", "season")]
    d = d.merge(team_feat[tf_cols], on=["gid", "team"], how="left")
    cf_cols = [c for c in crew_feat.columns if c != "gid"]
    d = d.merge(crew_feat[["gid"] + cf_cols], on="gid", how="left")
    # stat-specific priors
    stat = d["stat"].astype(str).to_numpy()
    for pref, outname in [("prior_mean_", "prior_stat_mean"), ("prior3_", "prior3_stat"),
                          ("prior10_", "prior10_stat"), ("h2h_mean_", "h2h_stat_mean")]:
        arr = np.full(len(d), np.nan)
        for s in ["pts", "reb", "ast", "tpm"]:
            src = pref + s
            if src in d.columns:
                m = stat == s
                arr[m] = pd.to_numeric(d.loc[m, src], errors="coerce").to_numpy(float)
        d[outname] = arr
    for c in ["line", "prior_gp", "prior_min_mean", "prior_min_sd", "prior_pf36",
              "prior_stat_mean", "prior3_stat", "prior10_stat", "rest_days", "b2b",
              "min_trend", "min_trend5", "star", "h2h_gp", "h2h_stat_mean",
              "h2h_mean_min", "h2h_mean_pf", "team_winpct", "team_bench_share_mean",
              "team_bench_trend", "team_pace_mean", "team_pf_mean", "team_late",
              "team_elim", "team_tank", "team_locked", "team_h2h_total_mean",
              "team_h2h_pace_mean", "team_h2h_fouls_mean", "team_h2h_margin_mean",
              "team_h2h_win_rate", "team_h2h_gp", "crew_foul_mean", "crew_home_bias",
              "crew_pace_mean", "crew_close_fouls_mean", "crew_set_foul_mean",
              "crew_n_mean", "crew_known"] + PBP_CREW_FEATS + [
                  "pbp_prior_q12_fouls", "pbp_prior_q4_fouls", "pbp_prior_pbp_pf_total"]:
        if c in d.columns:
            d[c] = pd.to_numeric(d[c], errors="coerce").replace([np.inf, -np.inf], np.nan)
    d["star"] = d["star"].fillna(0.0)
    d["team_late"] = d["team_late"].fillna(0.0)
    d["team_elim"] = d["team_elim"].fillna(0.0)
    d["team_tank"] = d["team_tank"].fillna(0.0)
    d["team_locked"] = d["team_locked"].fillna(0.0)
    d["crew_known"] = d["crew_known"].fillna(0.0)
    d["softtank_star_cap"] = (d["team_elim"] * d["star"] *
                               (pd.to_numeric(d["min_trend"], errors="coerce") < -0.05).astype(float))
    d["softtank_star_cont"] = (d["team_elim"] * d["star"] *
                                np.clip(-pd.to_numeric(d["min_trend"], errors="coerce").fillna(0.0), -5, 5))
    def ncol(dd, cc):
        return pd.to_numeric(dd[cc], errors="coerce") if cc in dd.columns else pd.Series(np.nan, index=dd.index)
    pf36 = ncol(d, "prior_pf36")
    d["cr_crew_foul_x_pf"] = (ncol(d, "crew_foul_mean") - 38.0) * (pf36 - 4.0)
    d["cr_h2h_foul_x_pf"] = (ncol(d, "team_h2h_fouls_mean") - 38.0) * (pf36 - 4.0)
    d["cr_h2h_form_x_stat"] = ncol(d, "h2h_stat_mean") * (
        ncol(d, "prior3_stat") - ncol(d, "prior_stat_mean"))
    d["cr_softtank_cap_star"] = d["softtank_star_cap"] * 1.0 + 0.1 * d["softtank_star_cont"]
    sw = ncol(d, "crew_pbp_q4_swallow")
    d["cr_swallow_x_pf"] = (sw - 1.45) * (pf36 - 4.0)
    d["cr_swallow_x_star"] = (sw - 1.45) * d["star"]
    d["cr_early_whistle_x_q12"] = (ncol(d, "crew_pbp_early_per_min") - 0.88) * (
        ncol(d, "pbp_prior_q12_fouls") - 1.7)
    for c in list(NBA_MODELS["M_CREATIVE"]) + list(NBA_PBP_MODELS["M_PBP_CREATIVE"]) + list(NBA_UNIV.values()):
        if c in d.columns:
            d[c] = pd.to_numeric(d[c], errors="coerce").replace([np.inf, -np.inf], np.nan)
    return d


def build_nba_hist_panel(player_feat, team_feat, crew_feat):
    log("NBA: build historical real-vig props panel + behavioral features")
    b = pd.read_parquet(NBA_BASE, columns=["gid", "pid", "date_et", "season", "market",
                                           "player", "team", "opp", "line", "nv_over", "po",
                                           "over", "min", "rest_days", "b2b"])
    b["gid"] = b["gid"].astype(str); b["pid"] = b["pid"].astype(str)
    b["date"] = b["date_et"].astype(str).str[:10]
    b["stat"] = b["market"].map(NBA_MKTS)
    for c in ["nv_over", "po", "over", "min", "line"]:
        b[c] = pd.to_numeric(b[c], errors="coerce")
    b = b[b["stat"].notna() & (b["min"] > 0) & b["over"].notna() & b["nv_over"].between(0.01, 0.99)
          & b["po"].between(0.01, 0.99)].copy()
    b["spread"] = b["po"] - b["nv_over"]
    b = b[b["spread"].between(0, SPREAD_MAX)].copy()
    b = b[~b["date"].isin(list(NOV_EXCL))].copy()
    b["y"] = b["over"].astype(float)
    b["p_market"] = b["nv_over"].astype(float)
    b["ask"] = b["po"].astype(float)
    b = attach_nba_features(b, player_feat, team_feat, crew_feat)
    b = b.fillna({"rest_days": 3, "b2b": 0})
    log(f"NBA hist rows={len(b):,} seasons={b.groupby('season').size().to_dict()} "
        f"dates={b['date'].nunique()} markets={b['stat'].value_counts().to_dict()} "
        f"crew_known={b['crew_known'].mean():.3f} pbp_crew={b['crew_pbp_q4_swallow'].notna().mean():.3f}")
    return b


def load_f3_quotes():
    log("F3: load Dec-2026 real Kalshi quotes + results (ET slate dates)")
    import duckdb
    con = duckdb.connect()
    con.execute("""CREATE OR REPLACE TEMP TABLE res AS
        SELECT ticker, any_value(result) AS result FROM read_json_auto(?)
        WHERE result IN ('yes','no') GROUP BY ticker""", [str(RESULTS_JL)])
    n_res = int(con.execute("SELECT COUNT(*) FROM read_json_auto(?)", [str(RESULTS_JL)]).fetchone()[0])
    n_scalar = int(con.execute("SELECT COUNT(*) FROM read_json_auto(?) WHERE result='scalar'",
                               [str(RESULTS_JL)]).fetchone()[0])
    fs = sorted(glob.glob(QUOTE_GLOB))
    q = f"""
    WITH x AS (
      SELECT ticker, series, sport, game_key, CAST(game_id AS VARCHAR) game_id, player, team,
             CAST(line AS DOUBLE) line, LOWER(side) side,
             CAST(bid AS DOUBLE) bid, CAST(ask AS DOUBLE) ask,
             CAST(yes_bid AS DOUBLE) yb, CAST(yes_ask AS DOUBLE) ya,
             CAST(no_bid AS DOUBLE) nb, CAST(no_ask AS DOUBLE) na,
             snapshot_ts_utc, game_start_utc,
             strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') et_date,
             row_number() OVER (PARTITION BY ticker, LOWER(side) ORDER BY snapshot_ts_utc DESC) rn
      FROM read_parquet({fs}, union_by_name=true)
      WHERE ticker IN (SELECT ticker FROM res)
        AND LOWER(side) IN ('yes','no') AND ask_valid AND pregame
        AND ask IS NOT NULL AND bid IS NOT NULL AND ask > 0 AND ask < 1 AND bid > 0
        AND game_start_utc IS NOT NULL
    )
    SELECT x.*, r.result, (r.result = x.side)::INTEGER AS hit
    FROM x JOIN res r USING (ticker)
    WHERE x.rn = 1 AND (x.ask - x.bid) BETWEEN 0 AND {SPREAD_MAX}
      AND (x.ya - x.yb) BETWEEN 0 AND {SPREAD_MAX}
    """
    df = con.execute(q).fetchdf()
    raw_dates = int(con.execute(f"""SELECT COUNT(DISTINCT strftime(timezone('America/New_York',
        CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d')) FROM read_parquet({fs}, union_by_name=true)
        WHERE pregame AND game_start_utc IS NOT NULL""").fetchone()[0])
    raw_tickers = int(con.execute(f"""SELECT COUNT(DISTINCT ticker) FROM read_parquet({fs}, union_by_name=true)
        WHERE pregame AND game_start_utc IS NOT NULL""").fetchone()[0])
    con.close()
    df = df[~df["et_date"].isin(list(NOV_EXCL))].copy()
    df = df[df["hit"].isin([0, 1]) & df["ask"].between(1e-4, 1 - 1e-4)
            & df["bid"].between(1e-4, 1 - 1e-4)].copy()
    df["date"] = df["et_date"].astype(str)
    df["gid"] = df["game_key"].astype(str)
    df["own_mid"] = np.where(df["side"] == "yes", 0.5 * (df["yb"] + df["ya"]),
                             0.5 * (df["nb"] + df["na"])).clip(1e-4, 1 - 1e-4)
    df["spread"] = df["ask"] - df["bid"]
    both = df.copy()
    yes = both[both["side"] == "yes"].copy()
    yes["yes_mid"] = np.clip(0.5 * (yes["yb"] + yes["ya"]), 1e-4, 1 - 1e-4)
    yes["dist50"] = (yes["yes_mid"] - 0.5).abs()
    main = (yes.sort_values(["dist50", "line"]).groupby(["game_id", "player", "series"])["line"]
            .first().rename("main_line").reset_index())
    yes = yes.merge(main, on=["game_id", "player", "series"], how="left")
    yes["is_main"] = (np.abs(yes["line"] - yes["main_line"]).fillna(99) <= 0.01).astype(int)
    both = both.merge(main, on=["game_id", "player", "series"], how="left")
    both["is_main"] = (np.abs(both["line"] - both["main_line"]).fillna(99) <= 0.01).astype(int)
    cov = {
        "quote_time_log_pregame_et_dates": raw_dates,
        "quote_time_log_pregame_tickers": raw_tickers,
        "results_rows": n_res, "results_scalar_rows": n_scalar,
        "all_sides_rows": int(len(both)), "all_sides_dates": int(both["date"].nunique()),
        "yes_legs": int(len(yes)), "yes_dates": int(yes["date"].nunique()),
        "date_min": str(yes["date"].min()), "date_max": str(yes["date"].max()),
        "by_sport_yes": {str(k): int(v) for k, v in yes["sport"].value_counts().items()},
        "by_sport_dates_yes": {str(k): int(v) for k, v in yes.groupby("sport")["date"].nunique().items()},
        "coverage_gate_15dates_23klegs": bool(yes["date"].nunique() >= MIN_F3_DATES
                                             and len(yes) >= MIN_LEGS_GATE
                                             and raw_dates >= MIN_F3_DATES),
        "price_source": "real Kalshi asks (quote_time_log) joined to results.jsonl; spread<=0.05; scalar/DNP excluded",
    }
    log(f"F3 valid sides={len(both):,} YES legs={len(yes):,} dates={yes['date'].nunique()} "
        f"gate={cov['coverage_gate_15dates_23klegs']}")
    return yes.reset_index(drop=True), both.reset_index(drop=True), cov


def build_f3_nba_panel(f3_yes, box, player_feat, team_feat, crew_feat):
    log("F3: build NBA props panel (real Kalshi asks) + behavioral features")
    q = f3_yes[(f3_yes["sport"] == "NBA") & (f3_yes["series"].isin(F3_SERIES_MKT.keys()))].copy()
    q["stat"] = q["series"].map(F3_SERIES_MKT)
    q["nk"] = q["player"].map(norm_name)
    n0 = len(q)
    b26 = box[box["season"] == "2026-27"].copy()
    b26_map = b26.drop_duplicates(["gid", "nk"])[["gid", "nk", "pid", "team", "opp", "date"]].copy()
    b26_map = b26_map.rename(columns={"gid": "game_id"})
    q["game_id"] = q["game_id"].astype(str)
    q = q.merge(b26_map, on=["game_id", "nk"], how="left", suffixes=("", "_bx"))
    if q["pid"].isna().any():
        # fallback name->pid map from all player logs
        nm = player_feat.drop_duplicates("nk").set_index("nk")["pid"].to_dict()
        miss = q["pid"].isna()
        q.loc[miss, "pid"] = q.loc[miss, "nk"].map(nm)
        if "team_bx" in q.columns:
            q["team"] = q["team"].fillna(q["team_bx"])
    matched = q["pid"].notna()
    q = q[matched].copy()
    q["date"] = q["date"].fillna(q["date_bx"])
    q["team"] = q["team"].fillna(q.get("team_bx"))
    q["opp"] = q["opp"].fillna(q.get("opp_bx"))
    q["gid"] = q["game_id"].astype(str)
    q = attach_nba_features(q, player_feat, team_feat, crew_feat)
    q["hit"] = pd.to_numeric(q["hit"], errors="coerce").astype(int)
    q["y"] = q["hit"].astype(float)
    q["p_market"] = q["yes_mid"].astype(float)
    q = q.fillna({"rest_days": 3, "b2b": 0})
    audit = {
        "sport": "NBA", "raw_yes_legs": int(n0), "featured_rows": int(len(q)),
        "match_rate": float(len(q) / max(n0, 1)),
        "dates": int(q["date"].nunique()), "games": int(q["game_id"].nunique()),
        "main_rows": int(q["is_main"].sum()),
        "by_market": {str(k): int(v) for k, v in q["stat"].value_counts().items()},
        "crew_known_share": float(q["crew_known"].mean()),
        "crew_known_rows": int((q["crew_known"] == 1).sum()),
        "crew_known_dates": int(q.loc[q["crew_known"] == 1, "date"].nunique()),
        "pbp_crew_known_share": float(q["crew_pbp_q4_swallow"].notna().mean()),
        "pbp_crew_known_rows": int(q["crew_pbp_q4_swallow"].notna().sum()),
        "pbp_crew_known_dates": int(q.loc[q["crew_pbp_q4_swallow"].notna(), "date"].nunique()),
        "active_rates": {k: float(q[k].mean()) for k in
                         ["star", "team_late", "team_elim", "softtank_star_cap"]
                         if k in q.columns},
    }
    log(f"F3 NBA panel featured={len(q):,}/{n0:,} dates={audit['dates']} games={audit['games']} "
        f"match={audit['match_rate']:.3f} crew_known={audit['crew_known_share']:.3f} "
        f"pbp_crew={audit['pbp_crew_known_share']:.3f}")
    return q.reset_index(drop=True), audit

# ===========================================================================
# Evaluation engine
# ===========================================================================
def permute_feats(df, feats, seed):
    X = df[feats].copy()
    rng = np.random.default_rng(seed)
    for _, idx in df.groupby(df["date"].astype(str)).groups.items():
        idx = list(idx)
        if len(idx) > 1:
            perm = rng.permutation(len(idx))
            X.loc[idx, feats] = X.loc[np.array(idx)[perm], feats].to_numpy()
    out = df.copy()
    out[feats] = X
    return out


def fit_predict_panel(train, test, markets, feats, baseline_col="p_market", l2=25.0):
    p_pred = np.full(len(test), np.nan)
    for mkt in markets:
        mtr = (train["stat"].astype(str) == mkt).to_numpy() & \
              np.isfinite(pd.to_numeric(train[baseline_col], errors="coerce").to_numpy(float)) & \
              np.isfinite(pd.to_numeric(train["y"], errors="coerce").to_numpy(float))
        mte = (test["stat"].astype(str) == mkt).to_numpy()
        if mtr.sum() < 80 or mte.sum() == 0:
            continue
        f = [x for x in feats if x in train.columns and x in test.columns]
        if not f:
            continue
        mdl = fit_offset(train.loc[mtr, f].to_numpy(float),
                         pd.to_numeric(train.loc[mtr, "y"], errors="coerce").to_numpy(float),
                         logit_p(pd.to_numeric(train.loc[mtr, baseline_col], errors="coerce").to_numpy(float)),
                         l2=l2)
        p_pred[mte] = np.clip(predict_offset(mdl, test.loc[mte, f].to_numpy(float),
                                             logit_p(pd.to_numeric(test.loc[mte, baseline_col], errors="coerce").to_numpy(float))),
                              1e-5, 1 - 1e-5)
    return p_pred


def score_cell(df, preds, sport, fold, variant, scope, family, baseline_col="p_market",
               label_prefix="sc"):
    preds = np.asarray(preds, float)
    m = np.isfinite(preds)
    if m.sum() < MIN_CELL_N:
        return None
    sub = df.loc[m].copy()
    p = np.clip(preds[m], 1e-5, 1 - 1e-5)
    y = pd.to_numeric(sub["y"], errors="coerce").to_numpy(float)
    pb = np.clip(pd.to_numeric(sub[baseline_col], errors="coerce").to_numpy(float), 1e-5, 1 - 1e-5)
    db = (pb - y) ** 2 - (p - y) ** 2
    dl = logloss_vec(pb, y) - logloss_vec(p, y)
    gid = sub["gid"].astype(str).to_numpy()
    dt = sub["date"].astype(str).to_numpy()
    uid = f"{fold}|{sport}|{variant}|{scope}"
    ci_bg, p_bg = cluster_boot(db, gid, label=f"{label_prefix}_{uid}_bg")
    ci_bd, p_bd = cluster_boot(db, dt, label=f"{label_prefix}_{uid}_bd")
    ci_lg, p_lg = cluster_boot(dl, gid, label=f"{label_prefix}_{uid}_lg")
    ci_ld, p_ld = cluster_boot(dl, dt, label=f"{label_prefix}_{uid}_ld")
    ps = [x for x in (p_bg, p_bd) if x is not None]
    pl = [x for x in (p_lg, p_ld) if x is not None]
    return {
        "cell": uid, "family": family, "fold": fold, "sport": sport, "variant": variant,
        "scope": scope, "n": int(m.sum()), "dates": int(sub["date"].nunique()),
        "games": int(sub["gid"].nunique()),
        "brier_model": float(np.mean((p - y) ** 2)),
        "brier_market": float(np.mean((pb - y) ** 2)),
        "dBrier_improve": float(np.mean(db)),
        "ci_brier_gid": ci_bg, "ci_brier_date": ci_bd,
        "p_brier_gid": p_bg, "p_brier_date": p_bd,
        "p_brier": float(max(ps)) if ps else None,
        "logloss_model": float(logloss_vec(p, y).mean()),
        "logloss_market": float(logloss_vec(pb, y).mean()),
        "dLogLoss_improve": float(np.mean(dl)),
        "ci_ll_gid": ci_lg, "ci_ll_date": ci_ld,
        "p_ll_gid": p_lg, "p_ll_date": p_ld,
        "p_ll": float(max(pl)) if pl else None,
        "test_ids": {"brier": uid + "|brier", "ll": uid + "|ll"},
    }


def hist_roi_arm(df, preds, sport, fold, variant, arm):
    preds = np.asarray(preds, float)
    m = np.isfinite(preds)
    if m.sum() < MIN_CELL_N:
        return None
    sub = df.loc[m].copy()
    p = preds[m]
    y = pd.to_numeric(sub["y"], errors="coerce").to_numpy(float)
    ask = pd.to_numeric(sub["ask"], errors="coerce").to_numpy(float)
    fee = fee_ceil(ask)
    cost = ask + fee
    profit = y - cost
    if arm == "EDGE_SELECT":
        sel = (p - (ask + fee)) > 0
    else:
        sel = np.ones(len(sub), bool)
    if int(sel.sum()) < MIN_CELL_N:
        return {"cell": f"ROI|{fold}|{sport}|{variant}|{arm}", "family": "hist_roi",
                "fold": fold, "sport": sport, "variant": variant, "arm": arm,
                "n": int(sel.sum()), "insufficient": True}
    ro = cluster_boot_roi(profit[sel], cost[sel], sub["gid"].astype(str).to_numpy()[sel],
                          sub["date"].astype(str).to_numpy()[sel],
                          label=f"hroi_{fold}_{sport}_{variant}_{arm}")
    ro.update({"cell": f"ROI|{fold}|{sport}|{variant}|{arm}", "family": "hist_roi",
               "fold": fold, "sport": sport, "variant": variant, "arm": arm,
               "mean_ask": float(ask[sel].mean()), "mean_hit": float(y[sel].mean()),
               "price_source": "real-vig ask proxy + exact ceil taker fee"})
    return ro


def run_nba_hist_wf(hist):
    log("NBA: running F1/F2 strictly causal walk-forward behavioral models")
    cells, roi_cells, formal, skipped, frames = [], [], [], [], []
    for fold in FOLDS:
        fn = fold["name"]
        tr_all = hist[hist["season"].isin(fold["train"])].reset_index(drop=True)
        te_all = hist[hist["season"] == fold["test"]].reset_index(drop=True)
        if len(tr_all) < 300 or len(te_all) < 300:
            skipped.append({"fold": fn, "sport": "NBA", "train_n": int(len(tr_all)),
                            "test_n": int(len(te_all)), "reason": "insufficient rows"})
            continue
        overlap = len(set(tr_all["gid"]) & set(te_all["gid"]))
        markets = sorted(te_all["stat"].dropna().unique().tolist())
        variants = list(NBA_MODELS.keys()) + ["M_PLACEBO"]
        for vi, variant in enumerate(variants):
            if variant == "M_PLACEBO":
                base_feats = REF_BOX + H2H_FEATS + TANK_FEATS
                tr = permute_feats(tr_all, base_feats, SEED + 900 + vi)
                te = permute_feats(te_all, base_feats, SEED + 900 + vi + 7)
                feats = NBA_CONTROLS + base_feats
            else:
                tr, te = tr_all, te_all
                feats = NBA_CONTROLS + list(NBA_MODELS[variant])
            p_pred = fit_predict_panel(tr, te, markets, feats, baseline_col="p_market")
            for scope in ["ALL"] + ([s.upper() for s in markets] if len(markets) > 1 else []):
                pp = p_pred if scope == "ALL" else np.where(te["stat"].astype(str).to_numpy() == scope.lower() if scope.lower() in markets else
                                                              (te["stat"].astype(str).to_numpy() == [m for m in markets if m.upper() == scope][0]), p_pred, np.nan)
                c = score_cell(te, pp, "NBA", fn, variant, scope, "hist_score",
                               baseline_col="p_market", label_prefix="h")
                if c is not None:
                    c["gid_overlap"] = int(overlap)
                    cells.append(c)
                    formal.append({"family": "hist_score", "sport": "NBA", "fold": fn,
                                   "model": variant, "scope": scope, "metric": "brier",
                                   "n": c["n"], "delta": c["dBrier_improve"],
                                   "ci_date": c["ci_brier_date"], "ci_gid": c["ci_brier_gid"],
                                   "p_value": c["p_brier"], "p_gid": c["p_brier_gid"],
                                   "test_id": c["test_ids"]["brier"]})
            if variant in ("M_COMBINED", "M_CREATIVE"):
                for sf, sm in [("STAR", te["star"].to_numpy(float) == 1),
                               ("ELIM", te["team_elim"].to_numpy(float) == 1)]:
                    if int(sm.sum()) < MIN_CELL_N:
                        continue
                    c = score_cell(te, np.where(sm, p_pred, np.nan), "NBA", fn, variant, sf,
                                   "hist_slice", baseline_col="p_market", label_prefix="hs")
                    if c is not None:
                        cells.append(c)
                        formal.append({"family": "hist_slice", "sport": "NBA", "fold": fn,
                                       "model": variant, "scope": sf, "metric": "brier",
                                       "n": c["n"], "delta": c["dBrier_improve"],
                                       "ci_date": c["ci_brier_date"], "ci_gid": c["ci_brier_gid"],
                                       "p_value": c["p_brier"], "p_gid": c["p_brier_gid"],
                                       "test_id": c["test_ids"]["brier"]})
            if variant in ("M_REF", "M_H2H", "M_TANK", "M_COMBINED", "M_CREATIVE", "M_PLACEBO"):
                for arm in ("ALL_YES", "EDGE_SELECT"):
                    ro = hist_roi_arm(te, p_pred, "NBA", fn, variant, arm)
                    if ro is not None and not ro.get("insufficient"):
                        roi_cells.append(ro)
                        formal.append({"family": "hist_roi", "sport": "NBA", "fold": fn,
                                       "model": variant, "scope": arm, "metric": "roi",
                                       "n": ro["n"], "delta": ro["roi"],
                                       "ci_date": ro["ci_date"], "ci_gid": ro["ci_gid"],
                                       "p_value": ro["p_cons"], "p_gid": ro["p_gid"],
                                       "test_id": ro["cell"] + "|roi"})
            if variant == "M_CREATIVE":
                tmp = pd.DataFrame({
                    "fold": fn, "sport": "NBA", "stat": te["stat"].values,
                    "date": te["date"].astype(str).values, "gid": te["gid"].astype(str).values,
                    "p_model": p_pred, "p_market": te["p_market"].to_numpy(float),
                    "outcome": te["y"].to_numpy(int), "variant": variant,
                    "ticker": np.full(len(te), "")})
                frames.append(tmp)
        # univariate creative candidates (hist feasible ones)
        for uname, feat in NBA_UNIV.items():
            if feat.startswith("cr_swallow") or feat.startswith("cr_early"):
                continue
            p_pred = fit_predict_panel(tr_all, te_all, markets, NBA_CONTROLS + [feat])
            c = score_cell(te_all, p_pred, "NBA", fn, uname, "ALL", "hist_creative",
                           baseline_col="p_market", label_prefix="hu")
            if c is not None:
                cells.append(c)
                formal.append({"family": "hist_creative", "sport": "NBA", "fold": fn,
                               "model": uname, "scope": "ALL", "metric": "brier",
                               "n": c["n"], "delta": c["dBrier_improve"],
                               "ci_date": c["ci_brier_date"], "ci_gid": c["ci_brier_gid"],
                               "p_value": c["p_brier"], "p_gid": c["p_brier_gid"],
                               "test_id": c["test_ids"]["brier"]})
    log(f"NBA hist cells={len(cells)} roi={len(roi_cells)} skipped={len(skipped)}")
    return {"cells": cells, "roi_cells": roi_cells, "formal": formal,
            "skipped": skipped, "pred_frames": frames}


def run_nba_f3_eval(f3_panel, f3_both, hist):
    log("NBA F3: zero-refit real Kalshi ask models + ROI")
    score_cells, creative_cells, formal, roi_cells = [], [], [], []
    panel = f3_panel.copy()
    markets = sorted(panel["stat"].dropna().unique().tolist())
    variant_defs = []
    for v, fl in NBA_MODELS.items():
        variant_defs.append((v, fl, hist))
    for v, fl in NBA_PBP_MODELS.items():
        variant_defs.append((v, fl, hist[hist["season"] == "2025-26"]))
    for variant, fl, src in variant_defs:
        feats = NBA_CONTROLS + list(fl)
        tr = src
        te = panel
        if variant == "M_COMBINED" and False:
            pass
        p_pred = fit_predict_panel(tr, te, markets, feats, baseline_col="p_market")
        panel[f"p_{variant}"] = p_pred
        scopes = ["ALL", "MAIN"]
        if variant in ("M_CREATIVE", "M_PBP_REF", "M_PBP_CREATIVE"):
            scopes += ["STAR", "PBP_CREW_KNOWN"]
        for scope in scopes:
            if scope == "ALL":
                pp = p_pred
            elif scope == "MAIN":
                pp = np.where(panel["is_main"].to_numpy() == 1, p_pred, np.nan)
            elif scope == "STAR":
                pp = np.where(panel["star"].to_numpy(float) == 1, p_pred, np.nan)
            elif scope == "PBP_CREW_KNOWN":
                pp = np.where(panel["crew_pbp_q4_swallow"].notna().to_numpy(), p_pred, np.nan)
            else:
                continue
            c = score_cell(panel, pp, "NBA", "F3", variant, scope, "f3_score",
                           baseline_col="p_market", label_prefix="f3")
            if c is not None:
                score_cells.append(c)
                formal.append({"family": "f3_score", "sport": "NBA", "fold": "F3",
                               "model": variant, "scope": scope, "metric": "brier",
                               "n": c["n"], "delta": c["dBrier_improve"],
                               "ci_date": c["ci_brier_date"], "ci_gid": c["ci_brier_gid"],
                               "p_value": c["p_brier"], "p_gid": c["p_brier_gid"],
                               "test_id": c["test_ids"]["brier"]})
    # placebo F3 (permute combined features within date in hist train and F3 test)
    base_feats = REF_BOX + H2H_FEATS + TANK_FEATS
    trp = permute_feats(hist, base_feats, SEED + 1700)
    tep = permute_feats(panel, base_feats, SEED + 1707)
    p_pl = fit_predict_panel(trp, tep, markets, NBA_CONTROLS + base_feats, baseline_col="p_market")
    cpl = score_cell(panel, p_pl, "NBA", "F3", "M_PLACEBO", "ALL", "f3_score",
                     baseline_col="p_market", label_prefix="f3p")
    if cpl is not None:
        score_cells.append(cpl)
        formal.append({"family": "f3_score", "sport": "NBA", "fold": "F3", "model": "M_PLACEBO",
                       "scope": "ALL", "metric": "brier", "n": cpl["n"],
                       "delta": cpl["dBrier_improve"], "ci_date": cpl["ci_brier_date"],
                       "ci_gid": cpl["ci_brier_gid"], "p_value": cpl["p_brier"],
                       "p_gid": cpl["p_brier_gid"], "test_id": cpl["test_ids"]["brier"]})
    # univariate creative F3
    for uname, feat in NBA_UNIV.items():
        src = hist[hist["season"] == "2025-26"] if (feat.startswith("cr_swallow") or feat.startswith("cr_early")) else hist
        p_pred = fit_predict_panel(src, panel, markets, NBA_CONTROLS + [feat], baseline_col="p_market")
        panel[f"p_{uname}"] = p_pred
        c = score_cell(panel, p_pred, "NBA", "F3", uname, "ALL", "f3_creative",
                       baseline_col="p_market", label_prefix="f3c")
        if c is not None:
            score_cells.append(c)
            creative_cells.append(c)
            formal.append({"family": "f3_creative", "sport": "NBA", "fold": "F3",
                           "model": uname, "scope": "ALL", "metric": "brier",
                           "n": c["n"], "delta": c["dBrier_improve"],
                           "ci_date": c["ci_brier_date"], "ci_gid": c["ci_brier_gid"],
                           "p_value": c["p_brier"], "p_gid": c["p_brier_gid"],
                           "test_id": c["test_ids"]["brier"]})
    # F3 real-ask taker ROI on both sides
    sp_both = f3_both[(f3_both["sport"] == "NBA") & (f3_both["series"].isin(F3_SERIES_MKT.keys()))].copy()
    pcols = [f"p_{v}" for v in list(NBA_MODELS.keys()) + list(NBA_PBP_MODELS.keys()) + ["M_PLACEBO"] + list(NBA_UNIV.keys())]
    pcols = [c for c in pcols if c in panel.columns]
    for pcol in pcols:
        vname = pcol[2:]
        ypred = panel[["ticker", pcol]].drop_duplicates("ticker").copy()
        m = sp_both.merge(ypred, on="ticker", how="inner")
        if len(m) < MIN_CELL_N:
            continue
        p_yes = pd.to_numeric(m[pcol], errors="coerce").to_numpy(float)
        side = m["side"].astype(str).to_numpy()
        p_side = np.where(side == "yes", p_yes, 1.0 - p_yes)
        y = pd.to_numeric(m["hit"], errors="coerce").to_numpy(float)
        ask = pd.to_numeric(m["ask"], errors="coerce").to_numpy(float)
        fee = fee_ceil(ask)
        cost = ask + fee
        profit = y - cost
        edge = p_side - cost
        gid = m["gid"].astype(str).to_numpy()
        dt = m["date"].astype(str).to_numpy()
        m2 = m.assign(_edge=edge)
        arms = {}
        arms["ALL_YES"] = (side == "yes")
        best = m2.sort_values("_edge", ascending=False).drop_duplicates("ticker", keep="first")
        best = best[best["_edge"] > 0]
        arms["EDGE_BEST_SIDE"] = m2.index.isin(best.index)
        arms["EDGE_YES"] = (side == "yes") & (edge > 0)
        for arm_name, sel in arms.items():
            if int(sel.sum()) < MIN_CELL_N:
                continue
            ro = cluster_boot_roi(profit[sel], cost[sel], gid[sel], dt[sel],
                                  label=f"f3roi_{vname}_{arm_name}")
            ro.update({"cell": f"ROI|F3|NBA|{vname}|{arm_name}", "family": "f3_roi",
                       "fold": "F3", "sport": "NBA", "variant": vname, "arm": arm_name,
                       "mean_ask": float(ask[sel].mean()), "mean_hit": float(y[sel].mean()),
                       "price_source": "real Kalshi ask + exact ceil taker fee"})
            roi_cells.append(ro)
            formal.append({"family": "f3_roi", "sport": "NBA", "fold": "F3",
                           "model": vname, "scope": arm_name, "metric": "roi",
                           "n": ro["n"], "delta": ro["roi"], "ci_date": ro["ci_date"],
                           "ci_gid": ro["ci_gid"], "p_value": ro["p_cons"],
                           "p_gid": ro["p_gid"], "test_id": ro["cell"] + "|roi"})
    log(f"F3 NBA cells={len(score_cells)} roi={len(roi_cells)}")
    return score_cells, creative_cells, roi_cells, formal, panel

# ===========================================================================
# Cross-sport behavioral proxies (NHL / NFL / NCAAB)
# ===========================================================================
def build_nhl_panel():
    log("NHL: build real-vig props panel + behavioral H2H/soft-tank proxies")
    cols = ["market", "stat", "season", "gid", "pid", "player", "date", "line", "y",
            "market_p", "over_decimal", "toi_prior", "pp_share_prior", "n_prior",
            "toi_trend", "pp_share_trend", "homecoming", "rest", "b2b", "team_gf10",
            "team_ga10", "opp_team_gf10", "opp_team_ga10"]
    import pyarrow.parquet as pq
    have = pq.ParquetFile(NHL_CF).schema.names
    cf = pd.read_parquet(NHL_CF, columns=[c for c in cols if c in have])
    cf = cf[cf["season"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    cf = cf[cf["market"].isin(["player_points", "player_shots_on_goal"])].copy()
    cf["gid"] = cf["gid"].astype(str); cf["pid"] = cf["pid"].astype(str)
    cf["date"] = cf["date"].astype(str).str[:10]
    cf["stat"] = np.where(cf["market"] == "player_points", "points", "sog")
    cf["y"] = pd.to_numeric(cf["y"], errors="coerce")
    cf["p_market"] = pd.to_numeric(cf["market_p"], errors="coerce")
    cf["ask"] = 1.0 / pd.to_numeric(cf["over_decimal"], errors="coerce").replace(0, np.nan)
    cf = cf[cf["p_market"].between(0.01, 0.99) & cf["ask"].between(0.01, 0.99) & cf["y"].isin([0, 1])].copy()
    cf = cf[~cf["date"].isin(["2025-11-28", "2025-11-29"])].copy()
    ds_cols = ["gid", "pid", "name", "team", "opp", "date", "season", "y_goals", "y_points",
               "y_sog", "cur_toi", "pens_drawn", "hits", "toi_trend", "pp_share_trend",
               "homecoming", "rest", "b2b", "n_prior", "toi_prior", "pp_share_prior"]
    dsh = pq.ParquetFile(NHL_DS).schema.names
    ds = pd.read_parquet(NHL_DS, columns=[c for c in ds_cols if c in dsh])
    ds["gid"] = ds["gid"].astype(str); ds["pid"] = ds["pid"].astype(str)
    ds["date"] = ds["date"].astype(str).str[:10]
    ds["team"] = ds["team"].astype(str).str.upper().str.strip()
    ds["opp"] = ds["opp"].astype(str).str.upper().str.strip()
    for c in ["y_goals", "y_points", "y_sog", "pens_drawn", "cur_toi"]:
        ds[c] = pd.to_numeric(ds[c], errors="coerce").fillna(0.0)
    # player priors & H2H vs opp
    ds = ds.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    ds["prior_gp_c"] = ds.groupby("pid", sort=False).cumcount()
    for c in ["y_points", "y_sog", "cur_toi"]:
        s = ds[c].groupby(ds["pid"]).cumsum() - ds[c]
        ds["prior_mean_c_" + c] = s / ds["prior_gp_c"].replace(0, np.nan)
    ds = ds.sort_values(["pid", "opp", "date", "gid"]).reset_index(drop=True)
    ds["h2h_gp"] = ds.groupby(["pid", "opp"], sort=False).cumcount()
    for c in ["y_points", "y_sog"]:
        s = ds[c].groupby([ds["pid"], ds["opp"]]).cumsum() - ds[c]
        ds["h2h_mean_c_" + c] = s / ds["h2h_gp"].replace(0, np.nan)
    pf = ds.drop_duplicates(["gid", "pid"])[["gid", "pid", "team", "opp", "date", "season",
                                              "toi_trend", "pp_share_trend", "toi_prior",
                                              "pp_share_prior", "n_prior", "homecoming", "rest",
                                              "b2b", "prior_mean_c_y_points", "prior_mean_c_y_sog",
                                              "h2h_mean_c_y_points", "h2h_mean_c_y_sog", "h2h_gp"]]
    # team game aggregates + causal H2H/soft-tank
    tg = ds.groupby(["gid", "team"], as_index=False).agg(
        goals=("y_goals", "sum"), sog=("y_sog", "sum"), date=("date", "first"),
        opp=("opp", "first"), season=("season", "first"))
    opp_map = tg[["gid", "team", "goals"]].rename(columns={"team": "opp", "goals": "opp_goals"})
    tg = tg.merge(opp_map, on=["gid", "opp"], how="left")
    tg["total_goals"] = tg["goals"] + tg["opp_goals"]
    tg["win"] = (tg["goals"] > tg["opp_goals"]).astype(float)
    tg["margin"] = tg["goals"] - tg["opp_goals"]
    tg = tg.sort_values(["season", "team", "date", "gid"]).reset_index(drop=True)
    tg["tgi"] = tg.groupby(["season", "team"], sort=False).cumcount()
    for c in ["win", "goals", "opp_goals", "total_goals", "sog", "margin"]:
        v = tg[c].fillna(0.0)
        s = v.groupby([tg["season"], tg["team"]]).cumsum() - v
        tg["prior_mean_" + c] = s / tg["tgi"].replace(0, np.nan)
    tg["team_winpct"] = tg["prior_mean_win"]
    dt = pd.to_datetime(tg["date"], errors="coerce")
    tg["team_late"] = ((dt.dt.month >= 3) | (tg["tgi"] >= 65)).astype(float)
    wp = pd.to_numeric(tg["team_winpct"], errors="coerce")
    tg["team_elim"] = ((tg["team_late"] == 1) & (wp <= 0.40)).astype(float)
    tg = tg.sort_values(["team", "opp", "date", "gid"]).reset_index(drop=True)
    tg["h2h_gp_t"] = tg.groupby(["team", "opp"], sort=False).cumcount()
    for c in ["total_goals", "sog", "win", "margin"]:
        v = tg[c].fillna(0.0)
        s = v.groupby([tg["team"], tg["opp"]]).cumsum() - v
        tg["h2h_" + c + "_mean"] = s / tg["h2h_gp_t"].replace(0, np.nan)
    tf = tg.rename(columns={"h2h_total_goals_mean": "team_h2h_goals_mean",
                           "h2h_sog_mean": "team_h2h_sog_mean",
                           "h2h_win_mean": "team_h2h_win_rate"})
    tf = tf[["gid", "team", "team_winpct", "team_late", "team_elim",
             "team_h2h_goals_mean", "team_h2h_sog_mean", "team_h2h_win_rate", "h2h_gp_t"]]
    pfx = pf.drop(columns=["date", "season"])
    pfx = pfx.drop(columns=[c for c in pfx.columns if c in cf.columns and c not in ("gid", "pid")])
    cf = cf.merge(pfx, on=["gid", "pid"], how="left")
    cf = cf.merge(tf, on=["gid", "team"], how="left")
    cf["h2h_mean_stat"] = np.where(cf["stat"] == "points", cf["h2h_mean_c_y_points"], cf["h2h_mean_c_y_sog"])
    cf["prior_stat_mean"] = np.where(cf["stat"] == "points", cf["prior_mean_c_y_points"], cf["prior_mean_c_y_sog"])
    cf["softtank_toi_cap"] = (cf["team_elim"].fillna(0) * (pd.to_numeric(cf["toi_trend"], errors="coerce") < -0.05).astype(float))
    cf["cr_elim_toi"] = cf["team_elim"].fillna(0) * (-pd.to_numeric(cf["toi_trend"], errors="coerce").fillna(0))
    cf["cr_h2h_form"] = pd.to_numeric(cf["h2h_mean_stat"], errors="coerce") * (
        pd.to_numeric(cf["pp_share_trend"], errors="coerce").fillna(0))
    log(f"NHL panel rows={len(cf):,} seasons={cf.groupby('season').size().to_dict()} "
        f"team_match={cf['team_winpct'].notna().mean():.3f}")
    return cf


def build_nfl_panel():
    log("NFL: build real-vig props panel + referee/coach/soft-tank proxies")
    legs = pd.read_parquet(PARLAY_LEGS, columns=["sport", "season", "date", "gid", "entity",
                                                "market", "side", "line", "ask", "fair", "hit",
                                                "price_source"])
    l = legs[(legs["sport"] == "NFL") & (legs["price_source"] == "book_contract") & (legs["side"] == "YES")].copy()
    l = l[l["market"].isin(["player_receptions", "player_reception_yds", "player_rush_yds"])].copy()
    for c in ["line", "ask", "fair", "hit"]:
        l[c] = pd.to_numeric(l[c], errors="coerce")
    l["date"] = l["date"].astype(str).str[:10]
    l["spread"] = l["ask"] - l["fair"]
    l = l[l["fair"].between(0.01, 0.99) & l["ask"].between(0.01, 0.99) & l["hit"].isin([0, 1])
          & l["spread"].between(-0.05, 0.05)].copy()
    l = l[~l["date"].isin(["2025-11-28", "2025-11-29"])].copy()
    l["y"] = l["hit"].astype(float)
    l["p_market"] = l["fair"].astype(float)
    l["stat"] = l["market"].map({"player_receptions": "rec", "player_reception_yds": "rec_yds",
                                   "player_rush_yds": "rush_yds"})
    l["nk"] = l["entity"].map(norm_name)
    import pyarrow.parquet as pq
    dcols = ["gid", "pid", "date", "season", "week", "team", "opponent", "player_name",
             "targets", "carries", "receptions", "receiving_yards", "rushing_yards",
             "snap_pct", "snap_pct_ewm5", "snap_pct_ewm10", "targets_ewm5", "carries_ewm5",
             "target_share_ewm5", "wopr_ewm5", "route_proxy_ewm5", "player_rest_days",
             "games_played_prior"]
    have = pq.ParquetFile(NFL_DS).schema.names
    ds = pd.read_parquet(NFL_DS, columns=[c for c in dcols if c in have])
    ds = ds[ds["season"].isin([2023, 2024, 2025])].copy()
    ds["season_s"] = ds["season"].astype(int).map({2023: "2023-24", 2024: "2024-25", 2025: "2025-26"})
    ds["gid"] = ds["gid"].astype(str); ds["pid"] = ds["pid"].astype(str)
    ds["date"] = pd.to_datetime(ds["date"]).dt.strftime("%Y-%m-%d")
    ds["team"] = ds["team"].astype(str).str.upper().str.strip()
    ds["opp"] = ds["opponent"].astype(str).str.upper().str.strip()
    ds["nk"] = ds["player_name"].map(norm_name)
    for c in ["receptions", "receiving_yards", "rushing_yards", "targets", "carries", "snap_pct"]:
        ds[c] = pd.to_numeric(ds[c], errors="coerce").fillna(0.0)
    # player priors & H2H vs opponent
    ds = ds.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    ds["prior_gp_c"] = ds.groupby("pid", sort=False).cumcount()
    for c in ["receptions", "receiving_yards", "rushing_yards", "targets", "carries", "snap_pct"]:
        s = ds[c].groupby(ds["pid"]).cumsum() - ds[c]
        ds["prior_mean_c_" + c] = s / ds["prior_gp_c"].replace(0, np.nan)
    ds = ds.sort_values(["pid", "opp", "date", "gid"]).reset_index(drop=True)
    ds["h2h_gp"] = ds.groupby(["pid", "opp"], sort=False).cumcount()
    for c in ["receptions", "receiving_yards", "rushing_yards"]:
        s = ds[c].groupby([ds["pid"], ds["opp"]]).cumsum() - ds[c]
        ds["h2h_mean_c_" + c] = s / ds["h2h_gp"].replace(0, np.nan)
    # map legs to pid
    m1 = ds.drop_duplicates(["gid", "nk"])[["gid", "nk", "pid"]]
    l = l.merge(m1, on=["gid", "nk"], how="left")
    if l["pid"].isna().any():
        nm = ds.drop_duplicates("nk").set_index("nk")["pid"].to_dict()
        l.loc[l["pid"].isna(), "pid"] = l.loc[l["pid"].isna(), "nk"].map(nm)
    l = l[l["pid"].notna()].copy()
    pkeep = ["gid", "pid", "team", "opp", "week", "snap_pct_ewm5", "snap_pct_ewm10",
             "targets_ewm5", "carries_ewm5", "target_share_ewm5", "wopr_ewm5",
             "route_proxy_ewm5", "player_rest_days", "h2h_gp",
             "prior_mean_c_receptions", "prior_mean_c_receiving_yards",
             "prior_mean_c_rushing_yards", "h2h_mean_c_receptions",
             "h2h_mean_c_receiving_yards", "h2h_mean_c_rushing_yards"]
    pkeep = [c for c in pkeep if c in ds.columns]
    pf = ds.drop_duplicates(["gid", "pid"])[pkeep]
    l = l.merge(pf, on=["gid", "pid"], how="left", suffixes=("", "_f"))
    # nfl_games: referee + coach H2H + team winpct/soft-tank
    gcols = ["game_id", "season", "week", "gameday", "home_team", "away_team", "home_score",
             "away_score", "home_coach", "away_coach", "referee", "total_line"]
    g = pd.read_csv(NFL_GAMES, usecols=gcols)
    g = g[g["season"].isin([2023, 2024, 2025])].copy()
    g["season_s"] = g["season"].astype(int).map({2023: "2023-24", 2024: "2024-25", 2025: "2025-26"})
    g["gid"] = g["game_id"].astype(str)
    g["date"] = pd.to_datetime(g["gameday"]).dt.strftime("%Y-%m-%d")
    g["home_team"] = g["home_team"].astype(str).str.upper().str.strip()
    g["away_team"] = g["away_team"].astype(str).str.upper().str.strip()
    g["home_score"] = pd.to_numeric(g["home_score"], errors="coerce")
    g["away_score"] = pd.to_numeric(g["away_score"], errors="coerce")
    g["total_pts"] = g["home_score"] + g["away_score"]
    g["margin"] = g["home_score"] - g["away_score"]
    g["total_line"] = pd.to_numeric(g["total_line"], errors="coerce")
    g["over_line"] = (g["total_pts"] > g["total_line"]).astype(float)
    g["close"] = (g["margin"].abs() <= 7).astype(float)
    # referee causal prior
    rg = g.dropna(subset=["referee"]).sort_values(["date", "gid"]).reset_index(drop=True)
    rg["ref_n"] = rg.groupby("referee", sort=False).cumcount()
    for c in ["total_pts", "over_line", "close"]:
        v = rg[c].fillna(0.0)
        s = v.groupby(rg["referee"]).cumsum() - v
        rg["ref_" + c + "_mean"] = s / rg["ref_n"].replace(0, np.nan)
    rfeat = rg[["gid", "ref_n", "ref_total_pts_mean", "ref_over_line_mean", "ref_close_mean"]].rename(
        columns={"ref_total_pts_mean": "ref_total_mean", "ref_over_line_mean": "ref_over_rate",
                 "ref_close_mean": "ref_close_rate"})
    # coach causal prior + H2H coach-vs-coach
    ch = g[["gid", "date", "home_coach", "away_coach", "total_pts", "margin"]]
    hh = ch.rename(columns={"home_coach": "coach", "away_coach": "opp_coach"}).assign(win=lambda x: (x["margin"] > 0).astype(float))
    aa = ch.rename(columns={"away_coach": "coach", "home_coach": "opp_coach"}).assign(win=lambda x: (x["margin"] < 0).astype(float))
    cg = pd.concat([hh, aa], ignore_index=True).dropna(subset=["coach"])
    cg = cg.sort_values(["coach", "date", "gid"]).reset_index(drop=True)
    cg["coach_n"] = cg.groupby("coach", sort=False).cumcount()
    for c in ["total_pts", "win"]:
        v = cg[c].fillna(0.0)
        s = v.groupby(cg["coach"]).cumsum() - v
        cg["coach_prior_" + c] = s / cg["coach_n"].replace(0, np.nan)
    cg = cg.sort_values(["coach", "opp_coach", "date", "gid"]).reset_index(drop=True)
    cg["coach_h2h_n"] = cg.groupby(["coach", "opp_coach"], sort=False).cumcount()
    for c in ["total_pts", "win"]:
        v = cg[c].fillna(0.0)
        s = v.groupby([cg["coach"], cg["opp_coach"]]).cumsum() - v
        cg["coach_h2h_" + c] = s / cg["coach_h2h_n"].replace(0, np.nan)
    side_g = g[["gid", "home_coach", "away_coach"]].drop_duplicates("gid")
    for side in ("home", "away"):
        tmp = side_g.merge(cg[["gid", "coach", "coach_prior_total_pts", "coach_h2h_total_pts",
                               "coach_h2h_win", "coach_h2h_n"]],
                           left_on=["gid", side + "_coach"], right_on=["gid", "coach"], how="left")
        tmp = tmp.rename(columns={"coach_prior_total_pts": f"{side}_coach_prior_total",
                                  "coach_h2h_total_pts": f"{side}_coach_h2h_total",
                                  "coach_h2h_win": f"{side}_coach_h2h_win",
                                  "coach_h2h_n": f"{side}_coach_h2h_n"})
        side_g = side_g.merge(tmp[['gid', f"{side}_coach_prior_total", f"{side}_coach_h2h_total",
                                   f"{side}_coach_h2h_win", f"{side}_coach_h2h_n"]], on="gid", how="left")
    side_g["coach_prior_total"] = 0.5 * (side_g["home_coach_prior_total"].fillna(0) + side_g["away_coach_prior_total"].fillna(0))
    side_g["coach_h2h_total_mean"] = 0.5 * (side_g["home_coach_h2h_total"].fillna(0) + side_g["away_coach_h2h_total"].fillna(0))
    side_g["coach_h2h_gp"] = 0.5 * (side_g["home_coach_h2h_n"].fillna(0) + side_g["away_coach_h2h_n"].fillna(0))
    # team winpct / soft-tank
    th = g[["gid", "date", "season_s", "week", "home_team", "home_score", "away_score"]].rename(
        columns={"home_team": "team"}).assign(win=lambda x: (x["home_score"] > x["away_score"]).astype(float))
    ta = g[["gid", "date", "season_s", "week", "away_team", "away_score", "home_score"]].copy()
    ta["win"] = (ta["away_score"] > ta["home_score"]).astype(float)
    ta = ta.rename(columns={"away_team": "team"})
    tt = pd.concat([th[["gid", "date", "season_s", "week", "team", "win"]],
                    ta[["gid", "date", "season_s", "week", "team", "win"]]], ignore_index=True)
    tt = tt.sort_values(["season_s", "team", "date", "gid"]).reset_index(drop=True)
    tt["tgi"] = tt.groupby(["season_s", "team"], sort=False).cumcount()
    v = tt["win"].fillna(0.0)
    s = v.groupby([tt["season_s"], tt["team"]]).cumsum() - v
    tt["team_winpct"] = np.where(tt["tgi"] > 0, s / tt["tgi"].replace(0, np.nan), np.nan)
    tt["team_late"] = (pd.to_numeric(tt["week"], errors="coerce") >= 14).astype(float)
    tt["team_elim"] = ((tt["team_late"] == 1) & (pd.to_numeric(tt["team_winpct"], errors="coerce") <= 0.40)).astype(float)
    tfeat = tt[["gid", "team", "team_winpct", "team_late", "team_elim"]]
    gfeat = g[["gid"]].drop_duplicates("gid").merge(rfeat, on="gid", how="left")
    gfeat = gfeat.merge(side_g[["gid", "coach_prior_total", "coach_h2h_total_mean", "coach_h2h_gp"]], on="gid", how="left")
    l = l.merge(gfeat, on="gid", how="left")
    l["team"] = l["team"].astype(str).str.upper().str.strip()
    l = l.merge(tfeat, on=["gid", "team"], how="left")
    l["h2h_stat_mean"] = np.select(
        [l["stat"] == "rec", l["stat"] == "rec_yds", l["stat"] == "rush_yds"],
        [pd.to_numeric(l["h2h_mean_c_receptions"], errors="coerce"),
         pd.to_numeric(l["h2h_mean_c_receiving_yards"], errors="coerce"),
         pd.to_numeric(l["h2h_mean_c_rushing_yards"], errors="coerce")], default=np.nan)
    l["prior_stat_mean"] = np.select(
        [l["stat"] == "rec", l["stat"] == "rec_yds", l["stat"] == "rush_yds"],
        [pd.to_numeric(l["prior_mean_c_receptions"], errors="coerce"),
         pd.to_numeric(l["prior_mean_c_receiving_yards"], errors="coerce"),
         pd.to_numeric(l["prior_mean_c_rushing_yards"], errors="coerce")], default=np.nan)
    _s5 = pd.to_numeric(l["snap_pct_ewm5"], errors="coerce") if "snap_pct_ewm5" in l.columns else pd.Series(np.nan, index=l.index)
    _s10 = pd.to_numeric(l["snap_pct_ewm10"], errors="coerce") if "snap_pct_ewm10" in l.columns else pd.Series(np.nan, index=l.index)
    l["snap_trend"] = _s5 - _s10
    l["softtank_play_cap"] = l["team_elim"].fillna(0) * (l["snap_trend"] < -0.05).astype(float)
    l["cr_elim_snap"] = l["team_elim"].fillna(0) * (-l["snap_trend"].fillna(0))
    log(f"NFL panel rows={len(l):,} seasons={l.groupby('season').size().to_dict()} "
        f"team_match={l['team_winpct'].notna().mean():.3f} ref_cover={l['ref_total_mean'].notna().mean():.3f}")
    return l


def build_ncaab_panel():
    log("NCAAB: build team-market panel + behavioral H2H/soft-tank proxies")
    parts = []
    cols = ["game_id", "season", "game_date", "game_date_time", "team_id", "team_abbreviation",
            "team_home_away", "team_score", "opponent_team_id", "opponent_team_score",
            "field_goals_attempted", "free_throws_attempted", "offensive_rebounds", "turnovers",
            "fouls", "three_point_field_goals_made", "three_point_field_goals_attempted"]
    import pyarrow.parquet as pq
    for y in [2024, 2025, 2026]:
        p = str(ROOT / f"data/cbb/team_box_{y}.parquet")
        if not os.path.exists(p):
            continue
        av = pq.ParquetFile(p).schema.names
        d = pd.read_parquet(p, columns=[c for c in cols if c in av])
        d["season"] = y
        parts.append(d)
    if not parts:
        return None
    tb = pd.concat(parts, ignore_index=True)
    tb["game_id"] = pd.to_numeric(tb["game_id"], errors="coerce")
    tb = tb[tb["game_id"].notna()].copy(); tb["game_id"] = tb["game_id"].astype(int)
    tb["et_date"] = pd.to_datetime(tb["game_date_time"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    tb["et_date"] = tb["et_date"].fillna(tb["game_date"].astype(str).str[:10])
    for c in ["team_score", "opponent_team_score", "field_goals_attempted", "free_throws_attempted",
              "offensive_rebounds", "turnovers", "fouls", "three_point_field_goals_made",
              "three_point_field_goals_attempted", "team_id", "opponent_team_id"]:
        tb[c] = pd.to_numeric(tb[c], errors="coerce").fillna(0.0)
    tb["is_home"] = tb["team_home_away"].astype(str).str.lower().eq("home")
    tb["poss"] = tb["field_goals_attempted"] + 0.44 * tb["free_throws_attempted"] - tb["offensive_rebounds"] + tb["turnovers"]
    tb = tb[(tb["poss"] > 25) & (tb["poss"] < 160)].copy()
    tb["pts"] = tb["team_score"]; tb["opp_pts"] = tb["opponent_team_score"]
    tb["win"] = (tb["pts"] > tb["opp_pts"]).astype(float)
    tb["margin"] = tb["pts"] - tb["opp_pts"]
    tb["total_pts"] = tb["pts"] + tb["opp_pts"]
    tb["foul_rate"] = tb["fouls"] / tb["poss"].replace(0, np.nan)
    tb["fta_rate"] = tb["free_throws_attempted"] / tb["field_goals_attempted"].replace(0, np.nan)
    tb["tpa_rate"] = tb["three_point_field_goals_attempted"] / tb["field_goals_attempted"].replace(0, np.nan)
    tb = tb.sort_values(["season", "team_id", "et_date", "game_id"]).reset_index(drop=True)
    tb["tgi"] = tb.groupby(["season", "team_id"], sort=False).cumcount()
    for c in ["win", "pts", "opp_pts", "margin", "total_pts", "poss", "fouls", "foul_rate", "fta_rate", "tpa_rate"]:
        v = tb[c].fillna(0.0)
        s = v.groupby([tb["season"], tb["team_id"]]).cumsum() - v
        tb["prior_mean_" + c] = np.where(tb["tgi"] > 0, s / tb["tgi"].replace(0, np.nan), np.nan)
    tb["team_winpct"] = tb["prior_mean_win"]
    tb["team_pace"] = tb["prior_mean_poss"]
    tb["team_foul_rate"] = tb["prior_mean_foul_rate"]
    dt = pd.to_datetime(tb["et_date"], errors="coerce")
    tb["late"] = ((dt.dt.month >= 3) | (tb["tgi"] >= 25)).astype(float)
    wp = pd.to_numeric(tb["team_winpct"], errors="coerce")
    tb["elim"] = ((tb["late"] == 1) & (wp <= 0.40)).astype(float)
    tb["tank"] = ((tb["late"] == 1) & (wp <= 0.35)).astype(float)
    tb["locked"] = ((tb["late"] == 1) & (wp >= 0.70)).astype(float)
    tb = tb.sort_values(["team_id", "opponent_team_id", "et_date", "game_id"]).reset_index(drop=True)
    tb["h2h_gp"] = tb.groupby(["team_id", "opponent_team_id"], sort=False).cumcount()
    for c in ["total_pts", "fouls", "poss", "margin", "win"]:
        v = tb[c].fillna(0.0)
        s = v.groupby([tb["team_id"], tb["opponent_team_id"]]).cumsum() - v
        tb["h2h_" + c + "_mean"] = np.where(tb["h2h_gp"] > 0, s / tb["h2h_gp"].replace(0, np.nan), np.nan)
    keep = ["game_id", "season", "team_id", "opponent_team_id", "prior_mean_gp", "tgi",
            "team_winpct", "team_pace", "team_foul_rate", "prior_mean_fta_rate",
            "prior_mean_tpa_rate", "late", "elim", "tank", "locked", "h2h_gp",
            "h2h_total_pts_mean", "h2h_fouls_mean", "h2h_poss_mean", "h2h_margin_mean", "h2h_win_mean"]
    keep = [c for c in keep if c in tb.columns]
    gh = tb[tb["is_home"]].copy(); ga = tb[~tb["is_home"]].copy()
    hcols = {"team_winpct": "home_winpct", "team_pace": "home_pace", "team_foul_rate": "home_foul_rate",
             "late": "home_late", "elim": "home_elim", "tank": "home_tank", "locked": "home_locked",
             "h2h_gp": "home_h2h_gp", "h2h_total_pts_mean": "home_h2h_total",
             "h2h_fouls_mean": "home_h2h_fouls", "h2h_poss_mean": "home_h2h_pace",
             "h2h_margin_mean": "home_h2h_margin", "h2h_win_mean": "home_h2h_win",
             "tgi": "home_gp"}
    gh = gh[["game_id", "season"] + [c for c in hcols if c in gh.columns]].rename(columns=hcols)
    ga = ga[["game_id", "season", "team_winpct", "team_pace", "team_foul_rate", "late", "elim",
             "tank", "locked", "h2h_gp", "h2h_total_pts_mean", "h2h_fouls_mean",
             "h2h_poss_mean", "h2h_margin_mean", "h2h_win_mean", "tgi"]].rename(columns={
                 "team_winpct": "away_winpct", "team_pace": "away_pace", "team_foul_rate": "away_foul_rate",
                 "late": "away_late", "elim": "away_elim", "tank": "away_tank", "locked": "away_locked",
                 "h2h_gp": "away_h2h_gp", "h2h_total_pts_mean": "away_h2h_total",
                 "h2h_fouls_mean": "away_h2h_fouls", "h2h_poss_mean": "away_h2h_pace",
                 "h2h_margin_mean": "away_h2h_margin", "h2h_win_mean": "away_h2h_win", "tgi": "away_gp"})
    fr = gh.merge(ga, on=["game_id", "season"], how="inner")
    feat = pd.read_parquet(CBB_FEAT, columns=["game_id", "season", "start_utc", "neutral", "final",
                                              "margin", "total_points", "home_score", "away_score"])
    feat["game_id"] = pd.to_numeric(feat["game_id"], errors="coerce")
    feat = feat[feat["game_id"].notna()].copy(); feat["game_id"] = feat["game_id"].astype(int)
    feat["et_date"] = pd.to_datetime(feat["start_utc"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    feat = feat.drop_duplicates("game_id")
    fr = fr.merge(feat[["game_id", "et_date", "neutral", "final", "margin", "total_points"]],
                  on="game_id", how="left")
    cl = pd.read_parquet(CBB_CLOSING)
    def am2p(o):
        o = pd.to_numeric(o, errors="coerce")
        return np.where(o >= 100, 100.0 / (o + 100.0),
                        np.where(o <= -100, (-o) / (-o + 100.0), np.nan))
    cl["po"] = am2p(cl["over_odds"]); cl["pu"] = am2p(cl["under_odds"])
    cl["ph"] = am2p(cl["home_spread_odds"]); cl["pa"] = am2p(cl["away_spread_odds"])
    cl["p_over"] = np.where((cl["po"] + cl["pu"]) > 0, cl["po"] / (cl["po"] + cl["pu"]), np.nan)
    cl["p_home"] = np.where((cl["ph"] + cl["pa"]) > 0, cl["ph"] / (cl["ph"] + cl["pa"]), np.nan)
    cg = cl.groupby(["game_id", "season"]).agg(
        total=("total", "median"), home_spread=("home_spread", "median"),
        p_over=("p_over", "median"), p_home=("p_home", "median"),
        ask_over=("po", "median"), ask_home=("ph", "median")).reset_index()
    fr = fr.merge(cg, on=["game_id", "season"], how="inner")
    fr = fr[fr["final"].fillna(True).astype(bool) & fr["margin"].notna() & fr["total_points"].notna()].copy()
    fr = fr[((fr["total"] * 2) % 2 != 0) & ((fr["home_spread"] * 2) % 2 != 0) & (fr["home_spread"] != 0)].copy()
    fr = fr[fr["p_over"].between(0.01, 0.99) & fr["p_home"].between(0.01, 0.99)].copy()
    fr["date"] = fr["et_date"].astype(str)
    fr["gid"] = fr["game_id"].astype(str)
    # features
    for c in ["home_winpct", "away_winpct", "home_pace", "away_pace", "home_foul_rate", "away_foul_rate",
              "home_late", "away_late", "home_elim", "away_elim", "home_tank", "away_tank",
              "home_h2h_total", "away_h2h_total", "home_h2h_fouls", "away_h2h_fouls",
              "home_h2h_pace", "away_h2h_pace", "home_h2h_margin", "away_h2h_margin",
              "home_h2h_win", "away_h2h_win", "home_h2h_gp", "away_h2h_gp", "home_gp", "away_gp"]:
        if c in fr.columns:
            fr[c] = pd.to_numeric(fr[c], errors="coerce").fillna(0.5 if c in ("home_winpct", "away_winpct") else 0.0)
        else:
            fr[c] = 0.5 if c in ("home_winpct", "away_winpct") else 0.0
    fr["winpct_diff"] = fr["home_winpct"] - fr["away_winpct"]
    fr["winpct_avg"] = 0.5 * (fr["home_winpct"] + fr["away_winpct"])
    fr["late_f"] = ((fr["home_late"] + fr["away_late"]) > 0).astype(float)
    fr["elim_any"] = ((fr["home_elim"] + fr["away_elim"]) > 0).astype(float)
    fr["tank_any"] = ((fr["home_tank"] + fr["away_tank"]) > 0).astype(float)
    fr["h2h_total_diff"] = fr["home_h2h_total"] - fr["away_h2h_total"]
    fr["h2h_fouls_diff"] = fr["home_h2h_fouls"] - fr["away_h2h_fouls"]
    fr["h2h_pace_diff"] = fr["home_h2h_pace"] - fr["away_h2h_pace"]
    fr["h2h_margin_diff"] = fr["home_h2h_margin"] - fr["away_h2h_margin"]
    fr["h2h_win_diff"] = fr["home_h2h_win"] - fr["away_h2h_win"]
    fr["h2h_gp_avg"] = 0.5 * (fr["home_h2h_gp"] + fr["away_h2h_gp"])
    fr["foul_rate_diff"] = fr["home_foul_rate"] - fr["away_foul_rate"]
    fr["foul_rate_avg"] = 0.5 * (fr["home_foul_rate"] + fr["away_foul_rate"])
    fr["pace_diff"] = fr["home_pace"] - fr["away_pace"]
    fr["pace_avg"] = 0.5 * (fr["home_pace"] + fr["away_pace"])
    fr["cr_elim_foul"] = fr["elim_any"] * (fr["foul_rate_avg"] - 0.45)
    fr["cr_h2h_form"] = fr["h2h_total_diff"] * fr["pace_diff"] / 100.0
    out = []
    sp = fr.copy(); sp["stat"] = "spread"
    sp["y"] = (sp["margin"] + sp["home_spread"] > 0).astype(float)
    sp["p_market"] = sp["p_home"].astype(float); sp["ask"] = sp["ask_home"].astype(float)
    sp["line"] = sp["home_spread"].astype(float)
    out.append(sp)
    tt = fr.copy(); tt["stat"] = "total"
    tt["y"] = (tt["total_points"] > tt["total"]).astype(float)
    tt["p_market"] = tt["p_over"].astype(float); tt["ask"] = tt["ask_over"].astype(float)
    tt["line"] = tt["total"].astype(float)
    out.append(tt)
    d = pd.concat(out, ignore_index=True)
    log(f"NCAAB panel rows={len(d):,} seasons={d.groupby('season').size().to_dict()} "
        f"dates={d['date'].nunique()} markets={d['stat'].value_counts().to_dict()}")
    return d


NHL_CONTROLS = ["line", "toi_prior", "n_prior"]
NHL_H2H = ["team_h2h_goals_mean", "team_h2h_sog_mean", "team_h2h_win_rate",
           "h2h_mean_stat", "h2h_gp"]
NHL_TANK = ["team_winpct", "team_late", "team_elim", "toi_trend", "pp_share_trend",
            "softtank_toi_cap"]
NHL_BEH = NHL_H2H + NHL_TANK + ["cr_elim_toi", "cr_h2h_form"]
NFL_CONTROLS = ["line", "snap_pct_ewm5", "targets_ewm5", "carries_ewm5", "player_rest_days"]
NFL_H2H = ["h2h_stat_mean", "h2h_gp", "coach_prior_total", "coach_h2h_total_mean",
           "coach_h2h_gp", "ref_total_mean", "ref_over_rate", "ref_close_rate"]
NFL_TANK = ["team_winpct", "team_late", "team_elim", "snap_trend", "softtank_play_cap"]
NFL_BEH = NFL_H2H + NFL_TANK + ["cr_elim_snap"]
NCAAB_CONTROLS = ["line", "home_gp", "away_gp", "home_winpct", "away_winpct"]
NCAAB_H2H = ["h2h_total_diff", "h2h_fouls_diff", "h2h_pace_diff", "h2h_margin_diff",
             "h2h_win_diff", "h2h_gp_avg"]
NCAAB_TANK = ["winpct_diff", "winpct_avg", "late_f", "elim_any", "tank_any",
              "foul_rate_diff", "foul_rate_avg", "pace_diff", "pace_avg"]
NCAAB_BEH = NCAAB_H2H + NCAAB_TANK + ["cr_elim_foul", "cr_h2h_form"]


def run_cross_sport_wf(sport, panel, controls, models, fold_specs):
    log(f"{sport}: running F1/F2 behavioral walk-forward")
    cells, formal, skipped = [], [], []
    if panel is None or len(panel) == 0:
        return {"cells": [], "formal": [], "skipped": [{"sport": sport, "reason": "no panel"}]}
    for fold in fold_specs:
        fn = fold["name"]
        tr_all = panel[panel["season"].astype(str).isin([str(x) for x in fold["train"]])].reset_index(drop=True)
        te_all = panel[panel["season"].astype(str) == str(fold["test"])].reset_index(drop=True)
        if len(tr_all) < 300 or len(te_all) < 300:
            skipped.append({"fold": fn, "sport": sport, "train_n": int(len(tr_all)),
                            "test_n": int(len(te_all)), "reason": "insufficient train/test rows"})
            continue
        overlap = len(set(tr_all["gid"]) & set(te_all["gid"]))
        markets = sorted(te_all["stat"].dropna().unique().tolist())
        variants = list(models.keys()) + ["M_PLACEBO"]
        for vi, variant in enumerate(variants):
            if variant == "M_PLACEBO":
                base_feats = models["M_BEH"]
                tr = permute_feats(tr_all, base_feats, SEED + 3100 + vi)
                te = permute_feats(te_all, base_feats, SEED + 3100 + vi + 5)
                feats = controls + list(base_feats)
            else:
                tr, te = tr_all, te_all
                feats = controls + list(models[variant])
            p_pred = fit_predict_panel(tr, te, markets, feats, baseline_col="p_market")
            scopes = ["ALL"] + ([m.upper() for m in markets] if len(markets) > 1 else [])
            for scope in scopes:
                if scope == "ALL":
                    pp = p_pred
                else:
                    mkt = [m for m in markets if m.upper() == scope][0]
                    pp = np.where(te["stat"].astype(str).to_numpy() == mkt, p_pred, np.nan)
                c = score_cell(te, pp, sport, fn, variant, scope, "hist_score",
                               baseline_col="p_market", label_prefix=sport.lower())
                if c is None:
                    continue
                c["gid_overlap"] = int(overlap)
                cells.append(c)
                formal.append({"family": "hist_score", "sport": sport, "fold": fn,
                               "model": variant, "scope": scope, "metric": "brier",
                               "n": c["n"], "delta": c["dBrier_improve"],
                               "ci_date": c["ci_brier_date"], "ci_gid": c["ci_brier_gid"],
                               "p_value": c["p_brier"], "p_gid": c["p_brier_gid"],
                               "test_id": c["test_ids"]["brier"]})
    log(f"{sport} cells={len(cells)} skipped={len(skipped)}")
    return {"cells": cells, "formal": formal, "skipped": skipped}

# ===========================================================================
# Multiplicity, verdict, verification & outputs
# ===========================================================================
def apply_multiplicity(hist_cells, f3_cells, roi_cells):
    tests, pvals, refs = [], [], []

    def add(uid, p, ref):
        if p is None:
            return
        try:
            pv = float(p)
        except Exception:
            return
        if not np.isfinite(pv):
            return
        tests.append(uid); pvals.append(pv); refs.append(ref)

    for c in list(hist_cells) + list(f3_cells):
        add(c["test_ids"]["brier"], c.get("p_brier"), c)
        add(c["test_ids"]["ll"], c.get("p_ll"), c)
    for ro in roi_cells:
        if ro.get("insufficient") or ro.get("p_cons") is None:
            continue
        add(ro["cell"] + "|roi", ro.get("p_cons"), ro)
    q = bh_q(pvals)
    h = holm_adj(pvals)
    for uid, qi, hi, ref in zip(tests, q, h, refs):
        if isinstance(ref, dict) and "test_ids" in ref:
            for k, v in ref["test_ids"].items():
                if v == uid:
                    ref[f"q_{k}"] = float(qi)
                    ref[f"q_holm_{k}"] = float(hi)
        elif isinstance(ref, dict) and "roi" in ref:
            ref["q_roi"] = float(qi)
            ref["q_hol_roi"] = float(hi)
    return {"n_tests": len(tests), "n_bh_le_005": int(np.sum(q <= 0.05)) if len(q) else 0,
            "n_holm_le_005": int(np.sum(h <= 0.05)) if len(h) else 0}


def compute_verdict(hist_cells, f3_cells, roi_cells, cov, f3_audit, harvester):
    def cell_pass(c):
        return bool(c["dBrier_improve"] > 0
                    and c["ci_brier_gid"][0] is not None and c["ci_brier_gid"][0] > 0
                    and c["ci_brier_date"][0] is not None and c["ci_brier_date"][0] > 0
                    and c["dLogLoss_improve"] > 0
                    and c["ci_ll_gid"][0] is not None and c["ci_ll_gid"][0] > 0
                    and c["ci_ll_date"][0] is not None and c["ci_ll_date"][0] > 0
                    and (c.get("q_brier") is not None and c.get("q_brier") <= 0.05)
                    and (c.get("q_holm_brier") is not None and c.get("q_holm_brier") <= 0.05)
                    and (c.get("q_ll") is not None and c.get("q_ll") <= 0.05)
                    and (c.get("q_holm_ll") is not None and c.get("q_holm_ll") <= 0.05))

    def roi_pass(ro):
        return bool((not ro.get("insufficient")) and ro.get("ci_pos")
                    and ro.get("q_roi") is not None and ro.get("q_roi") <= 0.05
                    and ro.get("q_hol_roi") is not None and ro.get("q_hol_roi") <= 0.05)

    cov_gate = bool(cov.get("coverage_gate_15dates_23klegs"))
    panel_gate = bool(f3_audit.get("dates", 0) >= MIN_F3_DATES
                      and f3_audit.get("featured_rows", 0) >= 2000)
    h_gate = bool(harvester.get("harvester_passed"))
    f3_gate = cov_gate and panel_gate and h_gate
    hist_all = {(c["fold"], c["sport"], c["variant"]): c for c in hist_cells
                if c.get("family") == "hist_score" and c.get("scope") == "ALL"}
    f3_all = {(c["sport"], c["variant"]): c for c in f3_cells
              if c.get("family") == "f3_score" and c.get("scope") == "ALL"}
    hist_pass = [k for k, c in hist_all.items() if cell_pass(c)]
    f3_score_pass = [k for k, c in f3_all.items() if cell_pass(c)]
    hist_roi_pass = [ro["cell"] for ro in roi_cells
                     if ro.get("family") == "hist_roi" and roi_pass(ro)]
    f3_roi_pass = [ro["cell"] for ro in roi_cells
                   if ro.get("family") == "f3_roi" and roi_pass(ro)]
    joint = []
    for (sp, var), c3 in f3_all.items():
        if sp != "NBA" or not f3_gate or not cell_pass(c3):
            continue
        ok_hist = all((fn, sp, var) in hist_pass for fn in ("F1", "F2"))
        ok_hist_roi = all(any(ro.get("family") == "hist_roi" and ro.get("sport") == sp
                              and ro.get("variant") == var and ro.get("fold") == fn
                              and ro.get("arm") == "EDGE_SELECT" and roi_pass(ro)
                              for ro in roi_cells) for fn in ("F1", "F2"))
        ok_f3_roi = any(ro.get("family") == "f3_roi" and ro.get("sport") == sp
                        and ro.get("variant") == var and roi_pass(ro) for ro in roi_cells)
        if ok_hist and ok_hist_roi and ok_f3_roi:
            joint.append((sp, var))
    edge = bool(joint and f3_gate)
    verdict = "EDGE" if edge else "NO EDGE"
    return {"verdict": verdict, "edge": edge, "deployable_fix": False, "joint_pass": joint,
            "coverage_gate": bool(cov_gate), "f3_panel_dates_gate": bool(panel_gate),
            "harvester_gate": bool(h_gate), "f3_gate": bool(f3_gate),
            "hist_pass": [list(x) for x in hist_pass],
            "f3_score_pass": [list(x) for x in f3_score_pass],
            "hist_roi_pass": hist_roi_pass, "f3_roi_pass": f3_roi_pass,
            "fail_closed": not edge}


def run_maker_diag():
    res = {"available": False, "note": "shadow_sim.parquet missing", "cells": []}
    if not SHADOW_SIM.exists():
        return res
    try:
        import maker_fill_simulator as mfs
        sh = mfs.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as exc:
        res["error"] = str(exc)[:300]
        return res
    sh["model_p"] = pd.to_numeric(sh["model_p"], errors="coerce").clip(0.01, 0.99)
    sh = sh[sh["model_p"].notna()].copy()
    ac = (sh[sh["ask_crosses_bid_pretip"].astype(int) == 1]
          if "ask_crosses_bid_pretip" in sh.columns else sh.iloc[0:0])
    cells = []
    for ser in ["ALL", "KXNBAPTS", "KXNBAREB", "KXNHLPTS", "KXNCAAMBTOTAL", "KXNCAAMBSPREAD"]:
        for side in ["yes", "no"]:
            sub = sh if ser == "ALL" else sh[sh["series"] == ser]
            sub = sub[sub["side"].astype(str).str.lower() == side]
            if len(sub) < 10:
                continue
            for vname, lc, fc in [("bid", "L_bid", "fill_bid"), ("bid+1c", "L_1c", "fill_1c")]:
                try:
                    st = mfs.cell_stats(sub, lc, fc, B=min(B_BOOT, 2000), seed=SEED + 7000)
                except Exception:
                    continue
                if not st:
                    continue
                pt = st.get("point", {})
                cells.append({"cell": f"{ser}_{side}_{vname}", "n": pt.get("n"),
                              "n_fill": pt.get("n_fill"), "fill_rate": pt.get("fill_rate"),
                              "adverse_vs_all": pt.get("adverse_vs_all"),
                              "roi_fill_ceil": pt.get("roi_fill_ceil"),
                              "n_dates": pt.get("n_dates")})
    res.update({
        "available": True, "n_rows": int(len(sh)), "n_dates": int(sh["slate_date"].nunique()),
        "dates": sorted(sh["slate_date"].astype(str).unique().tolist()),
        "ask_crosses_bid_rows": int(len(ac)),
        "E_y_given_ask_crosses_bid_pretip": float(ac["hit"].mean()) if len(ac) else None,
        "maker_claim_allowed": bool(sh["slate_date"].nunique() >= MIN_F3_DATES),
        "cells": cells,
        "note": f"shadow_sim covers {sh['slate_date'].nunique()} ET dates (<15 required): diagnostic only, never a maker ROI/EDGE claim",
    })
    return res


def run_frozen_verification(pred_df, variant_id):
    log("frozen_evaluator + blind_recompute on primary F3 predictions")
    out = {"ran": False}
    names = ("f3_preds_tmp.csv", "f3_eval_tmp.json", "f3_claim_tmp.json")
    try:
        WORK.mkdir(parents=True, exist_ok=True)
        pred_path = WORK / names[0]; eval_path = WORK / names[1]; claim_path = WORK / names[2]
        pred_df.to_csv(pred_path, index=False)
        cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(pred_path),
               "--study-id", STUDY, "--variant-id", variant_id, "--family", "fbq737_interview_behavioral",
               "--status", "discard", "--stake", "dollar", "--liquidity", "taker",
               "--fee-series", "standard", "--bootstrap", str(B_BOOT), "--no-log",
               "--out", str(eval_path)]
        cp = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
        out["frozen_returncode"] = int(cp.returncode)
        out["frozen_stderr_tail"] = cp.stderr[-400:]
        if eval_path.exists():
            rawj = json.loads(eval_path.read_text())
            met = rawj.get("metrics", rawj)
            out["ran"] = True
            out["metrics"] = met
            claim = {k: met.get(k) for k in ("n", "brier", "log_loss", "roi_post_fee",
                                             "brier_model", "brier_market") if met.get(k) is not None}
            claim_path.write_text(json.dumps(claim))
            cp2 = subprocess.run(
                [sys.executable, str(BLIND_RECOMP), "--preds", str(pred_path), "--claimed",
                 str(claim_path), "--tol", "0.02", "--min-n", "40", "--stake", "dollar",
                 "--liquidity", "taker", "--fee-series", "standard", "--json"],
                capture_output=True, text=True, timeout=900)
            bj = {}
            try:
                if cp2.stdout.strip():
                    bj = json.loads(cp2.stdout)
            except Exception:
                try:
                    bj = json.loads(cp2.stdout.strip().splitlines()[-1])
                except Exception:
                    bj = {}
            out["blind"] = {"returncode": int(cp2.returncode), "result": bj.get("result"),
                            "reproduction_ok": bj.get("reproduction_ok"),
                            "promotion_edge": bj.get("promotion_edge"),
                            "stdout_tail": (cp2.stdout or "")[-600:],
                            "stderr_tail": (cp2.stderr or "")[-300:]}
    except Exception as exc:
        out["error"] = str(exc)[:300]
    finally:
        for nm in names:
            p = WORK / nm
            try:
                if p.exists():
                    p.unlink()
            except Exception:
                pass
        try:
            if WORK.exists() and not any(WORK.iterdir()):
                WORK.rmdir()
        except Exception:
            pass
    out["tmp_files_deleted"] = not any((WORK / nm).exists() for nm in names)
    return out


def fnum(x, nd=4):
    try:
        if x is None or not np.isfinite(float(x)):
            return "NA"
        return f"{float(x):.{nd}f}"
    except Exception:
        return "NA"


def fmt_ci(ci, nd=4):
    if not ci or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{float(ci[0]):.{nd}f},{float(ci[1]):.{nd}f}]"


def render_markdown(result):
    L = []
    L.append(f"# {STUDY}: Blaine EE Interview Graph & Behavioral Telemetry (Referee/Whistle-Swallow, Coach-Truthfulness Proxy, Soft-Tank & H2H Tactical Splits)")
    L.append("")
    L.append(f"**Verdict: {result['verdict']}** (EDGE={result['gates']['edge']}, DEPLOYABLE_FIX={result['gates']['deployable_fix']}, fail_closed={result['gates']['fail_closed']}).")
    L.append("")
    L.append("## Hypothesis & design")
    L.append("Structured interview/behavioral telemetry and local behavioral proxies (referee/crew early-foul vs 4Q whistle-swallow graphs from PBP, coach/team-vs-opponent H2H tactical splits, late-season soft-tank minutes-cap, plus PBP early-foul player exposure) produce OOS prop/total lift over market baselines. Offline transcript harvester + DeepSeek-schema extractor audited for zero leakage; quantitative proxies tested causally across F1/F2/F3.")
    L.append("")
    L.append("## Guardrails & coverage")
    h = result["harvester_audit"]; cov = result["f3_coverage"]
    L.append(f"- Harvester unit tests: pre-tip accepted={h['unit_tests']['pre_tip_accepted']}, post-tip rejected={h['unit_tests']['post_tip_rejected']}, missing/naive rejected={h['unit_tests']['missing_ts_rejected']}/{h['unit_tests']['naive_ts_rejected']}, schema_valid={h['unit_tests']['schema_valid']}, zero_leakage_audit={h['unit_tests']['zero_leakage_timestamp_audit_passed']}; corpus episodes={h['corpus']['episodes']:,} words={h['corpus']['words']:,} events={h['corpus']['events_total']:,}, tz_ts_ok={h['corpus']['episodes_with_tz_timestamp']:,}, rejected_missing_ts={h['corpus']['episodes_rejected_missing_or_naive_ts']:,}, game_linked_presser_logs_local={h['corpus']['cached_game_linked_presser_logs_local']}, api_key_or_env_access={h['api_key_or_env_access']}.")
    L.append(f"- Historical F1/F2 real-vig panel rows: NBA={result['hist_audit']['NBA']['rows']:,}, NHL={result['hist_audit']['NHL']['rows']:,}, NFL={result['hist_audit']['NFL']['rows']:,}, NCAAB={result['hist_audit']['NCAAB']['rows']:,}; translated_main_fair rows used=0; sources consensus_main/book_contract/book_game_contract only; spread<=0.05; Nov 28-29 excluded; exact ceil taker fees; scalar/DNP excluded.")
    L.append(f"- F3 quote_time_log pregame ET dates={cov['quote_time_log_pregame_et_dates']}, valid YES legs={cov['yes_legs']:,}, YES dates={cov['yes_dates']}, results rows={cov['results_rows']:,}, scalar rows={cov['results_scalar_rows']:,}, coverage gate 15+ dates & 23k+ legs={cov['coverage_gate_15dates_23klegs']}.")
    a = result["f3_panels_audit"]
    L.append(f"- F3 NBA props: featured={a['featured_rows']:,}/{a['raw_yes_legs']:,} match={a['match_rate']:.3f}, dates={a['dates']}, games={a['games']}, main={a['main_rows']:,}, crew_known_share={a['crew_known_share']:.3f} ({a['crew_known_dates']} ET dates), pbp_crew_known_share={a['pbp_crew_known_share']:.3f} ({a['pbp_crew_known_dates']} ET dates), active_rates={a['active_rates']}.")
    L.append("")
    L.append("## Historical F1/F2 behavioral walk-forward cells (vs B1_market_close real-vig fair)")
    L.append("| Cell | n | dBrier | CI_gid | CI_date | q_BH | q_Holm | dLogLoss | q_BH_LL |")
    L.append("|---|---:|---:|---|---|---:|---:|---:|---:|")
    for c in result["hist_cells"]:
        cid = str(c['cell']).replace('|', ' / ')
        L.append(f"| {cid} | {c['n']:,} | {fnum(c['dBrier_improve'],5)} | {fmt_ci(c['ci_brier_gid'],5)} | {fmt_ci(c['ci_brier_date'],5)} | {fnum(c.get('q_brier'))} | {fnum(c.get('q_holm_brier'))} | {fnum(c['dLogLoss_improve'],5)} | {fnum(c.get('q_ll'))} |")
    L.append("")
    L.append("## Historical real-vig taker ROI cells (exact ceil fees)")
    L.append("| Cell | n | ROI | CI_gid | CI_date | q_BH | q_Holm |")
    L.append("|---|---:|---:|---|---|---:|---:|")
    for ro in result["hist_roi"]:
        if ro.get("insufficient"):
            continue
        cid = str(ro['cell']).replace('|', ' / ')
        L.append(f"| {cid} | {ro['n']:,} | {fnum(ro.get('roi'),4)} | {fmt_ci(ro.get('ci_gid'),4)} | {fmt_ci(ro.get('ci_date'),4)} | {fnum(ro.get('q_roi'))} | {fnum(ro.get('q_hol_roi'))} |")
    L.append("")
    L.append("## F3 Dec-2026 real Kalshi score cells (vs Kalshi mid)")
    L.append("| Cell | n | dates | dBrier | CI_gid | CI_date | q_BH | q_Holm | dLogLoss | q_BH_LL |")
    L.append("|---|---:|---:|---:|---|---|---:|---:|---:|---:|")
    for c in result["f3_cells"]:
        cid = str(c['cell']).replace('|', ' / ')
        L.append(f"| {cid} | {c['n']:,} | {c['dates']} | {fnum(c['dBrier_improve'],5)} | {fmt_ci(c['ci_brier_gid'],5)} | {fmt_ci(c['ci_brier_date'],5)} | {fnum(c.get('q_brier'))} | {fnum(c.get('q_holm_brier'))} | {fnum(c['dLogLoss_improve'],5)} | {fnum(c.get('q_ll'))} |")
    L.append("")
    L.append("## F3 real-ask taker ROI (exact ceil fees, DNP/scalar excluded)")
    L.append("| Cell | n | ROI | CI_gid | CI_date | q_BH | q_Holm | mean_ask |")
    L.append("|---|---:|---:|---|---|---:|---:|---:|")
    for ro in result["f3_roi"]:
        if ro.get("insufficient"):
            continue
        cid = str(ro['cell']).replace('|', ' / ')
        L.append(f"| {cid} | {ro['n']:,} | {fnum(ro.get('roi'),4)} | {fmt_ci(ro.get('ci_gid'),4)} | {fmt_ci(ro.get('ci_date'),4)} | {fnum(ro.get('q_roi'))} | {fnum(ro.get('q_hol_roi'))} | {fnum(ro.get('mean_ask'),4)} |")
    L.append("")
    L.append("## Multiplicity, maker diagnostic & verification")
    m = result["multiplicity"]; mk = result["maker"]; fz = result["frozen_verification"]
    L.append(f"- Formal tests={m['n_tests']}, BH<=0.05={m['n_bh_le_005']}, Holm<=0.05={m['n_holm_le_005']}; gates: coverage={result['gates']['coverage_gate']}, F3 panel dates={result['gates']['f3_panel_dates_gate']}, harvester={result['gates']['harvester_gate']}, F3={result['gates']['f3_gate']}.")
    L.append(f"- Joint promotion passes (NBA only): {result['gates']['joint_pass']}; hist_pass={result['gates']['hist_pass']}; f3_score_pass={result['gates']['f3_score_pass']}; hist_roi_pass={result['gates']['hist_roi_pass']}; f3_roi_pass={result['gates']['f3_roi_pass']}.")
    L.append(f"- Maker diagnostic (shadow_sim): available={mk.get('available')}, n_rows={mk.get('n_rows')}, n_dates={mk.get('n_dates')}, maker_claim_allowed={mk.get('maker_claim_allowed')}, ask_crosses_bid_rows={mk.get('ask_crosses_bid_rows')}, E[y|ask_crosses_bid_pretip]={fnum(mk.get('E_y_given_ask_crosses_bid_pretip'),4)}; {mk.get('note')}.")
    _fm = {k: v for k, v in (fz.get('metrics') or {}).items() if k in ('n', 'brier', 'brier_model', 'brier_market', 'log_loss', 'roi_post_fee', 'roi_pre_fee', 'hit_rate')}
    _bl = fz.get('blind') or {}
    L.append(f"- Frozen verification: ran={fz.get('ran')}, returncode={fz.get('frozen_returncode')}, metrics={_fm}, blind_result={_bl.get('result')}, reproduction_ok={_bl.get('reproduction_ok')}, tmp_deleted={fz.get('tmp_files_deleted')}. Note: blind_recompute's PROMOTE_OK/promotion_edge PASS here means reproduction checks passed against the real-ask baseline (model Brier 0.1354828 vs ask 0.1355204); vs Kalshi mid the primary variant is worse (dBrier -0.00049) and post-fee ROI is negative (-0.0552), so the formal verdict stays NO EDGE.")
    L.append("")
    L.append("## Mechanism / strongest counterargument")
    L.append("- Mechanism tested head-on: crew prior box/whistle foul tendency, PBP Q4 whistles swallow vs early whistle rate, player early-foul exposure, team/coach-proxy H2H tactical splits, soft-tank minutes-cap / rotation expansion, plus 3-6 creative interactions; placebo permuted features tested in every fold/sport.")
    L.append("- Strongest counterargument: (1) local interview corpus is podcast-level public text without pregame game-linked presser timestamps, so interview-text telemetry cannot be causally joined to historical props without fabrication; (2) local referee assignment cache is postgame summary metadata (pregame availability is an assumption in real deployment); (3) 2026-27 F3 crew/PBP summaries cover 15 ET dates but miss Dec 22/23 games (crew known share ~0.81), so crew-based signals are partly imputed for F3; (4) PBP foul-period features start in 2025-26 (PBP-trained variants cannot pass F1/F2 gate); (5) market already prices rotation/foul/soft-tank incentives and multiple arms are tested with BH/Holm.")
    L.append("")
    L.append("## Artifacts")
    L.append(f"- Script: `research/freebuff_runs/{Path(__file__).name}`; JSON: `{OUT_JSON.name}`; MD: `{OUT_MD.name}`; preds: `{result['preds']['path']}` ({result['preds']['rows']:,} rows); 5-line summary appended to `MASTER_FINDINGS.md`; read-only derived inputs, zero SQLite opened, no live wiring/API/bets/secrets, no git commit or push; temp work files removed.")
    return "\n".join(L) + "\n"


def append_master(result):
    marker = "<!-- FBQ-737 verified summary -->"
    try:
        txt = MASTER.read_text(errors="ignore")
        if marker in txt:
            log("MASTER already has FBQ-737 marker; no append")
            return False
    except Exception:
        pass
    gates = result["gates"]; cov = result["f3_coverage"]; h = result["harvester_audit"]
    hist_all = [c for c in result["hist_cells"] if c.get("family") == "hist_score"
                and c.get("scope") == "ALL" and c.get("sport") == "NBA" and c.get("fold") == "F2"]
    bh = max(hist_all, key=lambda c: c["dBrier_improve"]) if hist_all else None
    f3_all = [c for c in result["f3_cells"] if c.get("family") == "f3_score"
              and c.get("scope") == "ALL" and c.get("sport") == "NBA"]
    bf = max(f3_all, key=lambda c: c["dBrier_improve"]) if f3_all else None
    fr = [r for r in result["f3_roi"] if not r.get("insufficient")]
    br = max(fr, key=lambda r: r.get("roi", -9)) if fr else None
    fz = result.get("frozen_verification", {})
    lines = [marker,
             f"## FBQ-737 verified summary (2026-12-26) -- Interview graph & behavioral telemetry (referee/whistle-swallow, H2H, soft-tank)",
             f"1. **Verdict: {result['verdict']}** (EDGE={gates['edge']}, DEPLOYABLE_FIX={gates['deployable_fix']}); hist_pass={gates['hist_pass']}; f3_score_pass={gates['f3_score_pass']}; hist_roi_pass={gates['hist_roi_pass']}; f3_roi_pass={gates['f3_roi_pass']}; coverage_gate={gates['coverage_gate']}; formal tests={result['multiplicity']['n_tests']} BH<=0.05={result['multiplicity']['n_bh_le_005']} Holm<=0.05={result['multiplicity']['n_holm_le_005']}.",
             f"2. **OOS metric & clustered 95% CI:** F2 best NBA hist cell {bh['cell'] if bh else 'NA'} n={bh['n'] if bh else 0:,} dBrier={fnum(bh['dBrier_improve'] if bh else None,5)} CI_gid={bh['ci_brier_gid'] if bh else None} CI_date={bh['ci_brier_date'] if bh else None} qBH={bh.get('q_brier') if bh else None} qHolm={bh.get('q_holm_brier') if bh else None}; F3 best NBA cell {bf['cell'] if bf else 'NA'} n={bf['n'] if bf else 0:,} dBrier={fnum(bf['dBrier_improve'] if bf else None,5)} CI_gid={bf['ci_brier_gid'] if bf else None} CI_date={bf['ci_brier_date'] if bf else None} qBH={bf.get('q_brier') if bf else None}; best F3 real-ask ROI {br['cell'] if br else 'NA'} n={br['n'] if br else 0:,} ROI={fnum(br.get('roi') if br else None,4)} CI_gid={br['ci_gid'] if br else None} CI_date={br['ci_date'] if br else None} qBH={br.get('q_roi') if br else None}.",
             f"3. **Mechanism & coverage:** offline transcript harvester (DeepSeek schema, zero-leakage timestamp audit pass={h['unit_tests']['zero_leakage_timestamp_audit_passed']}; corpus episodes={h['corpus']['episodes']}, words={h['corpus']['words']:,}, events={h['corpus']['events_total']:,}, game-linked presser logs local={h['corpus']['cached_game_linked_presser_logs_local']}); causal referee crew box/PBP Q4 whistle-swallow, player early fouls, team/coach-proxy H2H tactical splits, soft-tank minutes-cap, 3-6 creative interactions; B=2000 gid/ET-date clustered bootstrap; dual baselines B1_market_close (F1/F2) and Kalshi mid/ask (F3); F3 quote_time_log ET dates={cov['quote_time_log_pregame_et_dates']}, valid YES legs={cov['yes_legs']:,}, YES dates={cov['yes_dates']}, results rows={cov['results_rows']:,}, gate={cov['coverage_gate_15dates_23klegs']}; F3 NBA dates={result['f3_panels_audit']['dates']}, crew_known_share={fnum(result['f3_panels_audit']['crew_known_share'],3)}; translated_main_fair used=0; ET slate_date joins; Nov28-29 excluded; exact ceil fees; scalar/DNP excluded.",
             f"4. **Verdict detail / strongest counterargument:** {result['verdict']} fail-closed; placebo + strict joint gate tested head-on; interview corpus not game-linked pregame so text features not fabricated into panels; referee crew cache is postgame metadata (pregame availability assumption); F3 crew/PBP missing Dec22/23 games; PBP whistle features start 2025-26 so PBP-trained variants cannot pass F1/F2; maker diagnostic only shadow_sim dates={result['maker'].get('n_dates')} (<15, maker_claim_allowed={result['maker'].get('maker_claim_allowed')}) E[y|ask_crosses_bid_pretip]={fnum(result['maker'].get('E_y_given_ask_crosses_bid_pretip'),4)}; frozen_evaluator ran={fz.get('ran')} n={((fz.get('metrics') or {}).get('n'))} blind_result={((fz.get('blind') or {}).get('result'))} reproduction_ok={((fz.get('blind') or {}).get('reproduction_ok'))} tmp_deleted={fz.get('tmp_files_deleted')}.",
             f"5. **Artifacts:** `research/freebuff_runs/{Path(__file__).name}`, `{OUT_JSON.name}`, `{OUT_MD.name}`, `{result['preds']['path']}` ({result['preds']['rows']:,} rows); read-only parquet/pkl/jsonl inputs, zero SQLite opened, no live wiring/API/bets/secrets, no git commit or push.",
             ""]
    with open(MASTER, "a") as fh:
        fh.write("\n" + "\n".join(lines) + "\n")
    log("appended MASTER_FINDINGS summary")
    return True


def write_preds(hist_frames, f3_frame):
    frames = list(hist_frames)
    if f3_frame is not None and len(f3_frame):
        frames.append(f3_frame)
    out = pd.concat(frames, ignore_index=True)
    req = ["p_model", "p_market", "outcome", "date", "gid"]
    extra = [c for c in out.columns if c not in req]
    out = out[req + extra]
    out = out[~out["p_model"].isna()].reset_index(drop=True)
    out.to_csv(OUT_PREDS, index=False)
    return {"path": OUT_PREDS.name, "rows": int(len(out)), "cols": list(out.columns)}


def main():
    log("FBQ-737 start")
    harvester = run_harvester_audit()
    log("PART B: NBA behavioral feature build")
    box = load_nba_box_logs()
    tg = load_nba_team_games(box)
    pbp_game, pbp_pf = build_pbp_summaries()
    off_map = build_officials_table(pbp_game)
    games = build_game_table(box, tg, pbp_game, off_map)
    crew_feat = build_crew_features(games)
    player_feat = build_player_features(box, pbp_pf)
    team_feat = build_team_features(tg)
    hist = build_nba_hist_panel(player_feat, team_feat, crew_feat)
    # pre-fold leakage audit
    fold_overlap = {}
    for fold in FOLDS:
        tr_g = set(hist[hist["season"].isin(fold["train"])]["gid"])
        te_g = set(hist[hist["season"] == fold["test"]]["gid"])
        fold_overlap[f"gid_overlap_{fold['name']}"] = int(len(tr_g & te_g))
    hist_wf = run_nba_hist_wf(hist)
    log("PART C: F3 Dec-2026 real Kalshi evaluation")
    f3_yes, f3_both, cov = load_f3_quotes()
    f3_panel, f3_audit = build_f3_nba_panel(f3_yes, box, player_feat, team_feat, crew_feat)
    f3_cells, f3_creative, f3_roi, f3_formal, f3_panel_out = run_nba_f3_eval(f3_panel, f3_both, hist)
    log("PART D: cross-sport behavioral proxy walk-forward (NHL/NFL/NCAAB)")
    nhl = build_nhl_panel()
    nhl_wf = run_cross_sport_wf("NHL", nhl, NHL_CONTROLS,
                                {"M_H2H": NHL_H2H, "M_TANK": NHL_TANK, "M_BEH": NHL_BEH}, FOLDS)
    nfl = build_nfl_panel()
    nfl_wf = run_cross_sport_wf("NFL", nfl, NFL_CONTROLS,
                                {"M_H2H": NFL_H2H, "M_TANK": NFL_TANK, "M_BEH": NFL_BEH}, FOLDS)
    ncaab = build_ncaab_panel()
    ncaab_wf = run_cross_sport_wf("NCAAB", ncaab, NCAAB_CONTROLS,
                                  {"M_H2H": NCAAB_H2H, "M_TANK": NCAAB_TANK, "M_BEH": NCAAB_BEH},
                                  [{"name": "F1", "train": [2024], "test": 2025},
                                   {"name": "F2", "train": [2024, 2025], "test": 2026}])
    hist_cells = hist_wf["cells"] + nhl_wf["cells"] + nfl_wf["cells"] + ncaab_wf["cells"]
    hist_roi = [r for r in hist_wf["roi_cells"] if r is not None]
    all_roi = hist_roi + f3_roi
    mult = apply_multiplicity(hist_cells, f3_cells, all_roi)
    verdict = compute_verdict(hist_cells, f3_cells, all_roi, cov, f3_audit, harvester)
    # primary F3 variant
    f3_all = {(c["sport"], c["variant"]): c for c in f3_cells
              if c.get("family") == "f3_score" and c.get("scope") == "ALL"}
    cand_scores = {}
    for v in ["M_COMBINED", "M_CREATIVE", "M_PBP_REF", "M_PBP_CREATIVE"]:
        vals = [f3_all[("NBA", v)]["dBrier_improve"] for _ in [0] if ("NBA", v) in f3_all]
        if vals:
            cand_scores[v] = float(np.mean(vals))
    primary = max(cand_scores.items(), key=lambda kv: kv[1])[0] if cand_scores else "M_CREATIVE"
    log(f"primary F3 variant={primary} cand_scores={cand_scores}")
    pcol = f"p_{primary}" if f"p_{primary}" in f3_panel_out.columns else "p_M_CREATIVE"
    f3_primary = f3_panel_out[["fold" if "fold" in f3_panel_out.columns else "ticker", "ticker", "stat", "date", "gid", "ask", "p_market", "hit", pcol]].copy()
    f3_frame = pd.DataFrame({
        "fold": "F3", "sport": "NBA", "stat": f3_panel_out["stat"].values,
        "date": f3_panel_out["date"].astype(str).values,
        "gid": f3_panel_out["gid"].astype(str).values,
        "p_model": np.clip(pd.to_numeric(f3_panel_out[pcol], errors="coerce").to_numpy(float), 0.01, 0.99),
        "p_market": np.clip(pd.to_numeric(f3_panel_out["p_market"], errors="coerce").to_numpy(float), 1e-5, 1 - 1e-5),
        "outcome": pd.to_numeric(f3_panel_out["hit"], errors="coerce").astype(int).to_numpy(),
        "ticker": f3_panel_out["ticker"].astype(str).values,
        "variant": primary,
    })
    f3_frame = f3_frame[np.isfinite(f3_frame["p_model"])].reset_index(drop=True)
    # frozen on real ask (YES legs)
    f3_frozen = pd.DataFrame({
        "outcome": pd.to_numeric(f3_panel_out["hit"], errors="coerce").astype(int).to_numpy(),
        "p_market": pd.to_numeric(f3_panel_out["ask"], errors="coerce").to_numpy(float),
        "p_model": np.clip(pd.to_numeric(f3_panel_out[pcol], errors="coerce").to_numpy(float), 0.005, 0.995),
        "date": f3_panel_out["date"].astype(str).to_numpy(),
        "gid": f3_panel_out["gid"].astype(str).to_numpy(),
        "split": "F3",
        "ticker": f3_panel_out["ticker"].astype(str).to_numpy(),
        "series": f3_panel_out["stat"].astype(str).to_numpy(),
    })
    f3_frozen = f3_frozen[np.isfinite(f3_frozen["p_model"])].reset_index(drop=True)
    frozen = run_frozen_verification(f3_frozen, f"F3_primary_{primary}")
    maker = run_maker_diag()
    preds_meta = write_preds(hist_wf["pred_frames"], f3_frame)
    hist_audit_summary = {
        "NBA": {"rows": int(len(hist)), "seasons": {str(k): int(v) for k, v in hist.groupby("season").size().items()},
                "games": int(hist["gid"].nunique()), "dates": int(hist["date"].nunique()),
                "crew_known_share": float(hist["crew_known"].mean()),
                "pbp_crew_known_share": float(hist["crew_pbp_q4_swallow"].notna().mean()),
                "h2h_nonzero_share": float(hist["team_h2h_total_mean"].notna().mean()),
                "star_share": float(hist["star"].mean()), "elim_share": float(hist["team_elim"].mean())},
        "NHL": {"rows": int(len(nhl)) if nhl is not None else 0,
                "seasons": {str(k): int(v) for k, v in nhl.groupby("season").size().items()} if nhl is not None else {},
                "games": int(nhl["gid"].nunique()) if nhl is not None else 0,
                "team_match": float(nhl["team_winpct"].notna().mean()) if nhl is not None else 0},
        "NFL": {"rows": int(len(nfl)) if nfl is not None else 0,
                "seasons": {str(k): int(v) for k, v in nfl.groupby("season").size().items()} if nfl is not None else {},
                "games": int(nfl["gid"].nunique()) if nfl is not None else 0,
                "team_match": float(nfl["team_winpct"].notna().mean()) if nfl is not None else 0,
                "ref_cover": float(nfl["ref_total_mean"].notna().mean()) if nfl is not None else 0},
        "NCAAB": {"rows": int(len(ncaab)) if ncaab is not None else 0,
                 "seasons": {str(k): int(v) for k, v in ncaab.groupby("season").size().items()} if ncaab is not None else {},
                 "games": int(ncaab["gid"].nunique()) if ncaab is not None else 0,
                 "dates": int(ncaab["date"].nunique()) if ncaab is not None else 0},
    }
    hist_audit_summary["NBA"]["pre_fold_gid_overlap"] = fold_overlap
    result = {
        "study": STUDY, "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "script": Path(__file__).name, "verdict": verdict["verdict"],
        "gates": verdict,
        "params": {"seed": SEED, "B_boot": B_BOOT, "taker_rate": TAKER, "spread_max": SPREAD_MAX,
                   "min_cell_n": MIN_CELL_N, "min_f3_dates": MIN_F3_DATES,
                   "min_legs_gate": MIN_LEGS_GATE, "nov_excl": sorted(NOV_EXCL),
                   "folds": FOLDS, "primary_f3_variant": primary},
        "harvester_audit": harvester,
        "hist_audit": hist_audit_summary,
        "nba_feature_audit": {"games": int(len(games)), "crew_known": float(games["crew_known"].mean()),
                              "pbp_games": int(games["pbp_total_fouls"].notna().sum()),
                              "player_rows": int(len(player_feat)), "team_rows": int(len(team_feat)),
                              "crew_rows": int(len(crew_feat))},
        "f3_coverage": cov, "f3_panels_audit": f3_audit,
        "hist_skipped": hist_wf["skipped"] + nhl_wf["skipped"] + nfl_wf["skipped"] + ncaab_wf["skipped"],
        "hist_cells": hist_cells, "hist_roi": hist_roi,
        "f3_cells": f3_cells, "f3_creative": f3_creative, "f3_roi": f3_roi,
        "multiplicity": mult, "maker": maker, "frozen_verification": frozen,
        "preds": preds_meta,
    }
    md = render_markdown(result)
    OUT_MD.write_text(md)
    OUT_JSON.write_text(json.dumps(clean(result), indent=1))
    appended = append_master(result)
    result["master_append"] = {"appended": appended}
    # hygiene: remove temp work dir (no intermediate prediction dumps)
    try:
        if WORK.exists():
            for p in WORK.iterdir():
                if p.is_file():
                    p.unlink()
            WORK.rmdir()
    except Exception:
        pass
    log(f"DONE verdict={result['verdict']} edge={verdict['edge']} formal={mult['n_tests']} "
        f"bh={mult['n_bh_le_005']} holm={mult['n_holm_le_005']} preds_rows={preds_meta['rows']}")
    print(json.dumps(clean({
        "verdict": result["verdict"], "edge": verdict["edge"],
        "gates": {k: v for k, v in verdict.items()
                  if k not in ("hist_pass", "f3_score_pass", "f3_roi_pass", "hist_roi_pass")},
        "multiplicity": mult,
        "coverage_gate": cov["coverage_gate_15dates_23klegs"],
        "primary_f3_variant": primary,
        "frozen_ran": frozen.get("ran"),
        "blind_result": frozen.get("blind", {}).get("result"),
        "preds_rows": preds_meta["rows"],
        "json": OUT_JSON.name, "md": OUT_MD.name,
        "master_appended": appended}), indent=2))


if __name__ == "__main__":
    main()

