#!/usr/bin/env python3
"""Round 498: score Scout #354/#355 CBB cal_p vs Kalshi mid on the Dec 14-16 shadow near-tip cohort.

Read-only on-disk inputs; writes only under round_498/ and the shared look ledger.
"""
import csv
import hashlib
import json
import math
import re
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
ROUND = Path(__file__).resolve().parent
SHADOW = ROOT / "research/cbb_track_2026-11-30/shadow"
FORECASTS = SHADOW / "forecasts.jsonl"
QUOTES = SHADOW / "quotes.jsonl"
SCOREBOARDS = [SHADOW / "scoreboards" / f"scoreboard_cbb_2026{d}.json" for d in ("1214", "1215", "1216")]
RELIABILITY = ROOT / "research/cbb/reliability.csv"
FT_RESULTS = ROOT / "research/forward_tracker/results.jsonl"
FT_LOG = ROOT / "research/forward_tracker/log.jsonl"

SAMPLE_ID_MIDFAV = "cbb_shadow_near_tip_dec14_16_midfav_2026"
SAMPLE_ID_MODELFAV = "cbb_shadow_near_tip_dec14_16_modelfav_2026"
DATES = {"2026-12-14", "2026-12-15", "2026-12-16"}
N_BOOT = 2000
SEED = 498354
PT = ZoneInfo("America/Los_Angeles")

def parse_ts(value):
    if not isinstance(value, str) or not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo is not None else None

def clamp(x, lo=0.005, hi=0.995):
    return min(max(float(x), lo), hi)

def norm_name(x):
    return re.sub(r"[^a-z0-9]", "", str(x or "").lower())

# --- Look ledger preflight before opening outcomes ---
sys.path.insert(0, str(ROOT / "research/model_continuous"))
import look_ledger  # noqa: E402

preflight = look_ledger.check_planned_looks({SAMPLE_ID_MIDFAV: 2, SAMPLE_ID_MODELFAV: 2})
(ROUND / "look_preflight.json").write_text(json.dumps(preflight, indent=2, sort_keys=True) + "\n")

# --- Reliability mapping (same as forward_tracker/logger.py cbb()) ---
rel = defaultdict(list)
for r in csv.DictReader(RELIABILITY.open()):
    if r["cohort"] != "all":
        continue
    lo, hi = [float(x.strip("%")) / 100 for x in r["bucket"].split("-")]
    rel[r["kind"]].append((lo, hi, float(r["observed"]), int(r["n"])))

def cal_obs(kind, p):
    q = p if p >= 0.5 else 1 - p
    for lo, hi, o, n in rel[kind]:
        if lo >= 0.5 - 1e-9 and (lo <= q < hi or (hi >= 1 and lo <= q <= 1)):
            return (o if p >= 0.5 else 1 - o), n
    return None, 0

# --- Settlement-rule validation on already-exposed Dec 14 Kalshi results ---
def load_finals(paths):
    finals = {}
    for path in paths:
        obj = json.loads(path.read_text())
        for e in obj.get("events", []):
            c = e["competitions"][0]
            if c.get("status", {}).get("type", {}).get("name") != "STATUS_FINAL":
                continue
            sc = {}
            for comp in c["competitors"]:
                sc[comp["homeAway"]] = (int(comp["score"]), comp["team"].get("displayName", ""))
            if len(sc) == 2:
                finals[str(e["id"])] = {
                    "home_score": sc["home"][0], "away_score": sc["away"][0],
                    "home_name": sc["home"][1], "away_name": sc["away"][1],
                }
    return finals

finals = load_finals(SCOREBOARDS)

def team_direction(ticker, sub, abbrs, home_name, away_name):
    t = norm_name(re.sub(r"\s+wins by.*$", "", sub or "", flags=re.I))
    h = norm_name(home_name)
    a = norm_name(away_name)
    hm = bool(t and h and (t == h or t in h or h in t))
    am = bool(t and a and (t == a or t in a or a in t))
    if hm and not am:
        return 1
    if am and not hm:
        return -1
    ha, aa = abbrs
    suff = str(ticker).split("-")[-1]
    if ha and re.fullmatch(re.escape(ha) + r"\d*", suff):
        return 1
    if aa and re.fullmatch(re.escape(aa) + r"\d*", suff):
        return -1
    return None

def settle(ticker, family, sub, floor, abbrs, fin):
    """Return (yes_result 1/0 or None for push/unresolved)."""
    margin = fin["home_score"] - fin["away_score"]
    if family == "total":
        if floor is None:
            return None
        total = fin["home_score"] + fin["away_score"]
        if total == float(floor):
            return None
        return 1 if total > float(floor) else 0
    dr = team_direction(ticker, sub, abbrs, fin["home_name"], fin["away_name"])
    if dr is None:
        return None
    if family == "winner":
        return 1 if dr * margin > 0 else 0
    if floor is None:
        return None
    m = dr * margin
    if m == float(floor):
        return None
    return 1 if m > float(floor) else 0

# Dec 14 validation (exposed Kalshi results only; not part of the scored cohort)
def validate_dec14(forecasts_all):
    prev = PT_REVAL = None
    validated = {"tickers": 0, "agree": 0, "disagree": 0}
    results = {}
    for line in FT_RESULTS.open():
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("status") != "finalized" or r.get("result") not in ("yes", "no"):
            continue
        dt = parse_ts(r.get("settled"))
        if dt and dt.astimezone(PT).date().isoformat() == "2026-12-14":
            results[r["ticker"]] = r["result"]
    meta = {}
    quotes_needed = set(results)
    for line in QUOTES.open():
        try:
            q = json.loads(line)
        except Exception:
            continue
        t = q.get("ticker")
        if t in quotes_needed and t not in meta:
            meta[t] = (str(q.get("game_id")), q.get("family"), q.get("yes_sub_title"), q.get("floor_strike"))
    # forecast metadata by game for Dec 14
    dec14 = {}
    for r in forecasts_all:
        if parse_ts(r["start_utc"]).astimezone(PT).date().isoformat() == "2026-12-14":
            dec14[str(r["game_id"])] = r
    for t, out in results.items():
        validated["tickers"] += 1
        if t not in meta:
            continue
        gid, fam, sub, fl = meta[t]
        if gid not in finals or gid not in dec14:
            continue
        fr = dec14[gid]
        yes = settle(t, fam, sub, fl, (fr.get("home_abbr"), fr.get("away_abbr")), finals[gid])
        if yes is None:
            continue
        derived = "yes" if yes == 1 else "no"
        if derived == out:
            validated["agree"] += 1
        else:
            validated["disagree"] += 1
    return validated

# --- Load forecasts for target dates ---
forecasts = {}  # (game, run) -> row
abbr_by_game = {}
all_forecasts = []
bad_fc = 0
for line in FORECASTS.open():
    try:
        r = json.loads(line)
    except Exception:
        bad_fc += 1
        continue
    if r.get("record_type") != "forecast" or r.get("dry_run"):
        continue
    all_forecasts.append(r)
    start = parse_ts(r.get("start_utc"))
    if start is None:
        continue
    d = start.astimezone(PT).date().isoformat()
    if d in DATES:
        forecasts[(str(r.get("game_id")), r.get("run_id"))] = r
        abbr_by_game[str(r.get("game_id"))] = (r.get("home_abbr"), r.get("away_abbr"))
validation = validate_dec14(all_forecasts)
del all_forecasts

# --- Load quotes for candidate game-runs ---
q_by_run = defaultdict(list)
for line in QUOTES.open():
    try:
        q = json.loads(line)
    except Exception:
        continue
    if q.get("dry_run"):
        continue
    key = (str(q.get("game_id")), q.get("run_id"))
    if key not in forecasts:
        continue
    q_by_run[key].append(q)

# --- Pick the last near-tip pre-start run per game ---
best = {}
for key, rows in q_by_run.items():
    game, run = key
    fc = forecasts[key]
    start = parse_ts(fc["start_utc"])
    fc_obs = parse_ts(fc.get("observed_at"))
    if start is None or fc_obs is None:
        continue
    obs_list = []
    ok = True
    for q in rows:
        obs = parse_ts(q.get("observed_at"))
        if obs is None or obs >= start:
            ok = False
            break
        if fc_obs > obs:
            ok = False
            break
        if q.get("frozen_model_sha256") != fc.get("frozen_model_sha256"):
            ok = False
            break
        obs_list.append(obs)
    if not ok or not obs_list:
        continue
    latest = max(obs_list)
    lead = (start - latest).total_seconds() / 3600.0
    if not (0.0 < lead <= 3.0):
        continue
    prev = best.get(game)
    if prev is None or latest > prev[0] or (latest == prev[0] and run > prev[1]):
        best[game] = (latest, run, key, lead)

# --- Build legs and outcomes ---
rows = []
skips = defaultdict(int)
for game, (latest, run, key, lead) in sorted(best.items()):
    fc = forecasts[key]
    start = parse_ts(fc["start_utc"])
    date_pt = start.astimezone(PT).date().isoformat()
    if game not in finals:
        skips["no_final_score"] += 1
        continue
    fin = finals[game]
    abbrs = abbr_by_game.get(game, (fc.get("home_abbr"), fc.get("away_abbr")))
    seen_ticker = set()
    for q in q_by_run[key]:
        family = q.get("family")
        if family not in ("winner", "spread", "total"):
            skips["family"] += 1
            continue
        ticker = q.get("ticker")
        if ticker in seen_ticker:
            skips["duplicate_ticker"] += 1
            continue
        seen_ticker.add(ticker)
        p_yes = q.get("model_p")
        if not isinstance(p_yes, (int, float)) or not (0.0 <= float(p_yes) <= 1.0):
            skips["invalid_model_p"] += 1
            continue
        yes_res = settle(ticker, family, q.get("yes_sub_title"), q.get("floor_strike"), abbrs, fin)
        if yes_res is None:
            skips["push_or_unresolved"] += 1
            continue
        kind = {"winner": "moneyline", "spread": "synthetic_alt_spread", "total": "synthetic_alt_total"}[family]
        side_specs = [("yes", float(p_yes), q.get("yes_ask"), q.get("yes_bid"), yes_res)]
        if family != "winner":
            side_specs.append(("no", 1.0 - float(p_yes), q.get("no_ask"), q.get("no_bid"), 1 - yes_res))
        for side, p_model, ask_raw, bid_raw, y in side_specs:
            try:
                ask = float(ask_raw)
                bid = float(bid_raw)
            except (TypeError, ValueError):
                skips["missing_price"] += 1
                continue
            if not (math.isfinite(ask) and math.isfinite(bid) and 0.0 < bid < ask < 1.0):
                skips["invalid_price"] += 1
                continue
            cal_p, cal_n = cal_obs(kind, p_model)
            if cal_p is None:
                skips["missing_cal"] += 1
                continue
            if max(p_model, cal_p) < 0.70:
                skips["below_min_p"] += 1
                continue
            rows.append({
                "ticker": ticker,
                "game_id": game,
                "side": side,
                "family": family,
                "date_pt": date_pt,
                "start_utc": fc["start_utc"],
                "observed_at": latest.isoformat(),
                "lead_hours": round(lead, 4),
                "ask": ask,
                "bid": bid,
                "mid": clamp((ask + bid) / 2.0),
                "model_p": round(p_model, 6),
                "cal_p": clamp(cal_p),
                "cal_n": cal_n,
                "outcome": int(y),
                "yes_sub_title": q.get("yes_sub_title"),
                "floor_strike": q.get("floor_strike"),
            })

for r in rows:
    # Scout-style fixed subsets (clamped cal_p and mid as stored)
    r["mid_favored"] = bool(r["mid"] >= 0.80 and r["mid"] - r["cal_p"] >= 0.03)
    r["model_favored"] = bool(r["cal_p"] >= 0.80 and r["cal_p"] - r["mid"] >= 0.03)
    r["agree_high"] = bool(r["mid"] >= 0.80 and abs(r["mid"] - r["cal_p"]) < 0.03)

def loss_metrics(row, prob, kind):
    y = row["outcome"]
    p = prob
    if kind == "brier":
        return (p - y) ** 2
    p = min(max(p, 0.001), 0.999)
    return -(y * math.log(p) + (1 - y) * math.log(1 - p))

def cl_se(group, prob_key):
    by_game = defaultdict(list)
    for r in group:
        p = r[prob_key]
        by_game[r["game_id"]].append(r["outcome"] - p)
    gv = np.array([sum(v) for v in by_game.values()], dtype=float)
    if len(group) == 0:
        return None
    return float(math.sqrt(len(gv) * np.var(gv)) / len(group))

def summarize(group):
    if not group:
        return None
    n = len(group)
    hit = float(np.mean([r["outcome"] for r in group]))
    mean_cal = float(np.mean([r["cal_p"] for r in group]))
    mean_mid = float(np.mean([r["mid"] for r in group]))
    mean_ask = float(np.mean([r["ask"] for r in group]))
    out = {
        "n": n,
        "games": len({r["game_id"] for r in group}),
        "dates": sorted({r["date_pt"] for r in group}),
        "hit_rate": hit,
        "mean_cal_p": mean_cal,
        "mean_mid": mean_mid,
        "mean_ask": mean_ask,
        "mean_width": float(np.mean([r["ask"] - r["bid"] for r in group])),
        "hit_minus_cal": hit - mean_cal,
        "hit_minus_mid": hit - mean_mid,
        "hit_minus_ask": hit - mean_ask,
        "hit_minus_cal_se_game": cl_se(group, "cal_p"),
        "hit_minus_mid_se_game": cl_se(group, "mid"),
        "hit_minus_ask_se_game": cl_se(group, "ask"),
        "brier_cal_p": float(np.mean([loss_metrics(r, r["cal_p"], "brier") for r in group])),
        "brier_mid": float(np.mean([loss_metrics(r, r["mid"], "brier") for r in group])),
        "brier_ask": float(np.mean([loss_metrics(r, r["ask"], "brier") for r in group])),
        "log_loss_cal_p": float(np.mean([loss_metrics(r, r["cal_p"], "ll") for r in group])),
        "log_loss_mid": float(np.mean([loss_metrics(r, r["mid"], "ll") for r in group])),
        "log_loss_ask": float(np.mean([loss_metrics(r, r["ask"], "ll") for r in group])),
        "brier_delta_cal_minus_mid": float(np.mean([
            loss_metrics(r, r["cal_p"], "brier") - loss_metrics(r, r["mid"], "brier") for r in group
        ])),
        "brier_delta_cal_minus_ask": float(np.mean([
            loss_metrics(r, r["cal_p"], "brier") - loss_metrics(r, r["ask"], "brier") for r in group
        ])),
        "brier_delta_mid_minus_ask": float(np.mean([
            loss_metrics(r, r["mid"], "brier") - loss_metrics(r, r["ask"], "brier") for r in group
        ])),
        "log_loss_delta_cal_minus_mid": float(np.mean([
            loss_metrics(r, r["cal_p"], "ll") - loss_metrics(r, r["mid"], "ll") for r in group
        ])),
        "log_loss_delta_cal_minus_ask": float(np.mean([
            loss_metrics(r, r["cal_p"], "ll") - loss_metrics(r, r["ask"], "ll") for r in group
        ])),
        "log_loss_delta_mid_minus_ask": float(np.mean([
            loss_metrics(r, r["mid"], "ll") - loss_metrics(r, r["ask"], "ll") for r in group
        ])),
    }
    return out

def game_bootstrap_ci(group, kind):
    by_game = defaultdict(list)
    for r in group:
        by_game[r["game_id"]].append(
            loss_metrics(r, r["cal_p"], kind) - loss_metrics(r, r["mid"], kind)
        )
    keys = sorted(by_game)
    if len(keys) < 10:
        return None
    sums = np.array([sum(by_game[k]) for k in keys], dtype=float)
    counts = np.array([len(by_game[k]) for k in keys], dtype=float)
    rng = np.random.default_rng(SEED)
    draws = np.empty(N_BOOT)
    for i in range(N_BOOT):
        pick = rng.integers(0, len(keys), size=len(keys))
        draws[i] = sums[pick].sum() / counts[pick].sum()
    return np.quantile(draws, [0.025, 0.975]).tolist()

mid_fav_all = [r for r in rows if r["mid_favored"]]
mid_fav_low = [r for r in rows if r["mid_favored"] and r["cal_p"] < 0.80]
model_fav = [r for r in rows if r["model_favored"]]
agree = [r for r in rows if r["agree_high"]]

result = {
    "status": "scored_exposed_diagnostic",
    "sample_id_midfav": SAMPLE_ID_MIDFAV,
    "sample_id_modelfav": SAMPLE_ID_MODELFAV,
    "hypothesis": "Scout #354/#355: CBB cal_p vs Kalshi mid sorting; model-favored and mid-favored legs",
    "cohort": {
        "pt_dates": sorted(DATES),
        "games_with_near_tip_run": len(best),
        "eligible_legs": len(rows),
        "eligible_games": len({r["game_id"] for r in rows}),
        "dates_present": sorted({r["date_pt"] for r in rows}),
        "by_family": dict(sorted(
            ((k, sum(1 for r in rows if r["family"] == k)) for k in {r["family"] for r in rows}),
            key=lambda kv: kv[0],
        )),
        "skips": dict(skips),
    },
    "selection": "last complete pre-start shadow quote run with 0 < lead <= 3h; quote observed strictly before start; exact side 0 < bid < ask < 1; max(model_p, cal_p) >= 0.70; pushes/unresolved excluded",
    "settlement_validation_dec14": validation,
    "subsets": {
        "mid_favored_all": summarize(mid_fav_all),
        "mid_favored_cal_below_80": summarize(mid_fav_low),
        "model_favored": summarize(model_fav),
        "agree_high": summarize(agree),
    },
    "by_family_mid_favored_cal_below_80": {
        fam: summarize([r for r in mid_fav_low if r["family"] == fam])
        for fam in sorted({r["family"] for r in mid_fav_low})
    },
    "by_family_model_favored": {
        fam: summarize([r for r in model_fav if r["family"] == fam])
        for fam in sorted({r["family"] for r in model_fav})
    },
    "mid_bands_mid_favored_cal_below_80": {
        label: summarize([r for r in mid_fav_low if lo <= r["mid"] < hi])
        for label, lo, hi in (("0.80-0.85", 0.80, 0.85), ("0.85-0.90", 0.85, 0.90),
                              ("0.90-0.95", 0.90, 0.95), ("0.95-1.00", 0.95, 1.001))
    },
    "bootstrap": {"unit": "game_id", "draws": N_BOOT, "seed": SEED},
    "exposed_n": len(rows),
    "prospective_real_kalshi_n": 0,
    "held_out_oos_n": 0,
    "promoted": False,
}

# --- Register the 4 planned looks and get Holm adjustment ---
looks = []
for sample_id, label, group, kind, variant in (
    (SAMPLE_ID_MIDFAV, "mid_favored_cal_below_80", mid_fav_low, "brier", "midfav_brier_cal_minus_mid"),
    (SAMPLE_ID_MIDFAV, "mid_favored_cal_below_80", mid_fav_low, "ll", "midfav_logloss_cal_minus_mid"),
    (SAMPLE_ID_MODELFAV, "model_favored", model_fav, "brier", "modelfav_brier_cal_minus_mid"),
    (SAMPLE_ID_MODELFAV, "model_favored", model_fav, "ll", "modelfav_logloss_cal_minus_mid"),
):
    key = ("brier" if kind == "brier" else "log_loss") + "_delta_cal_minus_mid"
    metric = result["subsets"][label]
    effect = metric[key] if metric else None
    ci = game_bootstrap_ci(group, kind) if group else None
    if effect is not None and ci is not None and ci[0] < effect < ci[1]:
        looks.append(look_ledger.register_look(sample_id, "498", variant, effect, ci, len(group)))
    else:
        looks.append({"sample_id": sample_id, "variant": variant, "unavailable": True,
                      "n": len(group), "effect": effect, "ci": ci})
result["look_ledger"] = {"sample_id_midfav": SAMPLE_ID_MIDFAV, "sample_id_modelfav": SAMPLE_ID_MODELFAV,
                         "preflight": preflight, "registered": looks}

# Holm over the 4 planned looks (split-normal approximation, same as look_ledger._p/_holm)
def _approx_p(effect, ci, null=0.0):
    if effect is None:
        return 1.0
    z = 1.959963984540054
    se = ((effect - ci[0]) if null <= effect else (ci[1] - effect)) / z
    if se <= 0:
        return 0.0
    return math.erfc(abs(effect - null) / se / math.sqrt(2))

def _holm(ps):
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    out = [0.0] * len(ps)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(ps) - rank) * ps[i]))
        out[i] = running
    return out

_pvals = [_approx_p(l.get("effect"), l.get("ci")) if not l.get("unavailable") else 1.0 for l in looks]
_qvals = _holm(_pvals)
result["family_holm_p"] = {
    l.get("variant"): {"p_approx": _pvals[i], "holm_p": _qvals[i]}
    for i, l in enumerate(looks)
}
result["holm_midfav"] = look_ledger.holm_adjust(SAMPLE_ID_MIDFAV)
result["holm_modelfav"] = look_ledger.holm_adjust(SAMPLE_ID_MODELFAV)

# Per-look bootstrap CIs also stored in the subset summaries
for label, group, kind in (
    ("mid_favored_cal_below_80", mid_fav_low, "brier"),
    ("model_favored", model_fav, "brier"),
):
    if result["subsets"][label] is not None:
        result["subsets"][label]["brier_delta_ci95_game_bootstrap"] = game_bootstrap_ci(group, kind)
for label, group, kind in (
    ("mid_favored_cal_below_80", mid_fav_low, "ll"),
    ("model_favored", model_fav, "ll"),
):
    if result["subsets"][label] is not None:
        result["subsets"][label]["log_loss_delta_ci95_game_bootstrap"] = game_bootstrap_ci(group, kind)

def sha256_file(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()

result["source_sha256"] = {
    str(p.relative_to(ROOT)): sha256_file(p)
    for p in [FORECASTS, QUOTES, RELIABILITY, FT_RESULTS, FT_LOG] + SCOREBOARDS
}
result["rows"] = sorted(rows, key=lambda r: (r["game_id"], r["ticker"], r["side"]))

(ROUND / "cbb_shadow_mid_cal_result.json").write_text(
    json.dumps(result, indent=2, sort_keys=True) + "\n"
)
print(json.dumps({k: v for k, v in result.items() if k != "rows"}, indent=2, sort_keys=True))
