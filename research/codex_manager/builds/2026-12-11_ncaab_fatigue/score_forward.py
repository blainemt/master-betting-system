#!/usr/bin/env python3
"""Forward scorer for ncaab_alt_rest_fatigue_fwd_dec12.

Paper only. Implements PREREG_FORWARD.md strictly:
- --status: counts only (NO hit rates, log loss, Brier, ROI, or outcome values).
- --register: writes look_ledger registration + manifest frozen from settled status only.
- --score: refuses unless registered in look_ledger with matching hashes and gate met.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import re
from collections import Counter
from pathlib import Path
from statistics import NormalDist

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
CAND_PATH = HERE / "frozen_candidate.json"
PREREG_PATH = HERE / "PREREG_FORWARD.md"
EXPECTED_CAND_SHA = "5d0b38f0ed4fec53ff8da57440e9f2ae752967e5b90029145920223d09084060"

GAMES_PATH = REPO / "data/cbb/games.parquet"
LOG_PATH = REPO / "research/forward_tracker/log.jsonl"
RESULTS_PATH = REPO / "research/forward_tracker/results.jsonl"

LEDGER_DIR = REPO / "research/codex_manager/look_ledger"
SAMPLE_ID = "ncaab_alt_rest_fatigue_fwd_dec12"
FAMILY_ID = "ncaab|alt_line|rest_fatigue"
LEDGER_PATH = LEDGER_DIR / f"{SAMPLE_ID}.jsonl"
MANIFEST_PATH = LEDGER_DIR / f"{SAMPLE_ID}.manifest.json"
OUT_JSON = HERE / "forward_score.json"

PT = "America/Los_Angeles"
CUTOFF_TIP_PT = pd.Timestamp("2026-12-12 00:00:00", tz=PT)
GATE_MIN_SIGNAL_LEGS = 150
GATE_MIN_GAMES = 30
GATE_MIN_DATES = 3
BOOT_B = 4000
BOOT_SEED = 20261212
ND = NormalDist()


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_candidate() -> dict:
    actual = sha256_file(CAND_PATH)
    if actual != EXPECTED_CAND_SHA:
        raise SystemExit(f"REFUSED: frozen_candidate.json sha256 mismatch: {actual} != {EXPECTED_CAND_SHA}")
    return json.loads(CAND_PATH.read_text())


def parse_ts_utc(val: str | None) -> pd.Timestamp | None:
    if not val:
        return None
    ts = pd.Timestamp(val)
    if ts.tzinfo is None:
        return ts.tz_localize("UTC")
    return ts.tz_convert("UTC")


def build_schedule_rest() -> dict[str, dict]:
    """Read ONLY schedule columns of data/cbb/games.parquet (no scores)."""
    cols = ["game_id", "season", "start_utc", "home_id", "away_id"]
    g = pd.read_parquet(GAMES_PATH, columns=cols)
    g["pt_date"] = g["start_utc"].dt.tz_convert(PT).dt.normalize().dt.tz_localize(None)
    rows = []
    for side in ("home", "away"):
        rows.append(
            pd.DataFrame(
                {
                    "game_id": g["game_id"],
                    "season": g["season"],
                    "start_utc": g["start_utc"],
                    "pt_date": g["pt_date"],
                    "team_id": g[f"{side}_id"],
                    "side": side,
                }
            )
        )
    t = pd.concat(rows).sort_values(["season", "team_id", "start_utc", "game_id"]).reset_index(drop=True)
    prev = t.groupby(["season", "team_id"])["pt_date"].shift(1)
    t["days_rest"] = (t["pt_date"] - prev).dt.days.astype("float")
    t["rest_c"] = t["days_rest"].clip(1, 4)
    t["short"] = (t["days_rest"] <= 1).astype(float).where(t["days_rest"].notna())

    out: dict[str, dict] = {}
    h = t[t["side"] == "home"].set_index("game_id")
    a = t[t["side"] == "away"].set_index("game_id")
    common = h.index.intersection(a.index)
    for gid in common:
        hr = h.loc[gid]
        ar = a.loc[gid]
        if pd.isna(hr["days_rest"]) or pd.isna(ar["days_rest"]):
            continue
        out[str(int(gid))] = {
            "rest_c_home": float(hr["rest_c"]),
            "rest_c_away": float(ar["rest_c"]),
            "short_home": float(hr["short"]),
            "short_away": float(ar["short"]),
            "days_rest_home": float(hr["days_rest"]),
            "days_rest_away": float(ar["days_rest"]),
        }
    return out


def match_spread_side(ticker: str, event: str) -> str | None:
    """Match ticker suffix letters as prefix (away) or suffix (home) of event team code."""
    ep = event.split("-")
    tp = ticker.split("-")
    if len(ep) < 2 or len(tp) < 3:
        return None
    # e.g. 26DEC12GONZCREI -> strip leading ddMONdd (7 chars: YYMMMDD)
    ev_tail = ep[-1]
    m_ev = re.match(r"^\d{2}[A-Z]{3}\d{2}([A-Z]+)$", ev_tail)
    if not m_ev:
        return None
    teams_code = m_ev.group(1)
    m_leg = re.match(r"^([A-Z]+)\d", tp[-1])
    if not m_leg:
        return None
    leg_code = m_leg.group(1)
    is_away = teams_code.startswith(leg_code)
    is_home = teams_code.endswith(leg_code)
    if is_away and not is_home:
        return "away"
    if is_home and not is_away:
        return "home"
    return None


def load_settled_map(read_values: bool) -> tuple[dict[str, str | bool], dict[str, int]]:
    stats = Counter()
    res: dict[str, str | bool] = {}
    with RESULTS_PATH.open() as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                stats["bad_json_results"] += 1
                continue
            tk = o.get("ticker")
            val = o.get("result")
            if not tk:
                continue
            if val in ("yes", "no"):
                res[tk] = val if read_values else True
                stats["binary_tickers"] += 1
            elif val is not None:
                stats["non_binary_results"] += 1
    stats["unique_binary_tickers"] = len(res)
    return res, dict(stats)


def prob_map(model_p: float, side: str, market: str, shift_x: float, coef: dict) -> tuple[float, float]:
    p_yes_raw = model_p if side == "yes" else (1.0 - model_p)
    p_yes_model = min(0.999, max(0.001, p_yes_raw))
    if market == "spread":
        delta = coef["beta_margin_per_rest_day_diff"] * shift_x
        sigma = coef["sigma_margin_vs_close"]
    else:
        delta = coef["beta_total_per_short_rest_team"] * shift_x
        sigma = coef["sigma_total_vs_close"]
    p_yes_cand = ND.cdf(ND.inv_cdf(p_yes_model) + delta / sigma)
    p_cand = p_yes_cand if side == "yes" else (1.0 - p_yes_cand)
    p_iso = p_yes_model if side == "yes" else (1.0 - p_yes_model)
    return p_cand, p_iso


def collect_legs(cand: dict, read_outcomes: bool) -> tuple[list[dict], dict]:
    sched = build_schedule_rest()
    settled, rstats = load_settled_map(read_values=read_outcomes)
    inel = Counter()
    cutoff_utc = CUTOFF_TIP_PT.tz_convert("UTC")
    coef = cand["coefficients"]

    # Keep LAST pre-tip snapshot per (ticker, side)
    last_snap: dict[tuple[str, str], tuple[pd.Timestamp, dict]] = {}
    bad_json_log = 0
    with LOG_PATH.open() as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                bad_json_log += 1
                continue
            tk = o.get("ticker", "")
            if not (tk.startswith("KXNCAAMBSPREAD") or tk.startswith("KXNCAAMBTOTAL")):
                continue
            side = o.get("side")
            if side not in ("yes", "no"):
                inel["bad_side"] += 1
                continue
            tip_ts = parse_ts_utc(o.get("tip"))
            log_ts = parse_ts_utc(o.get("logged_at"))
            if tip_ts is None or log_ts is None:
                inel["missing_ts"] += 1
                continue
            if tip_ts < cutoff_utc:
                continue
            if log_ts >= tip_ts:
                inel["post_tip_snapshot"] += 1
                continue
            ask = o.get("ask")
            mp = o.get("model_p")
            if ask is None or not (0.0 < float(ask) < 1.0):
                inel["bad_ask"] += 1
                continue
            if mp is None or not (0.0 < float(mp) < 1.0):
                inel["bad_model_p"] += 1
                continue
            key = (tk, side)
            prev = last_snap.get(key)
            if prev is None or log_ts >= prev[0]:
                last_snap[key] = (log_ts, o)

    rows: list[dict] = []
    for (tk, side), (log_ts, o) in sorted(last_snap.items()):
        if tk not in settled:
            inel["unsettled_or_nonbinary"] += 1
            continue
        gid = str(o.get("game_id") or "")
        if gid not in sched:
            inel["missing_rest_feature"] += 1
            continue
        rf = sched[gid]
        market = "spread" if tk.startswith("KXNCAAMBSPREAD") else "total"
        if market == "spread":
            named = match_spread_side(tk, str(o.get("event") or ""))
            if named is None:
                inel["ambiguous_spread_team"] += 1
                continue
            shift_x = (rf["rest_c_away"] - rf["rest_c_home"]) if named == "away" else (rf["rest_c_home"] - rf["rest_c_away"])
            is_signal = (shift_x != 0.0)
        else:
            named = None
            shift_x = rf["short_home"] + rf["short_away"]
            is_signal = (shift_x > 0.0)

        tip_ts = parse_ts_utc(o["tip"])
        pt_date = tip_ts.tz_convert(PT).strftime("%Y-%m-%d")
        mp = float(o["model_p"])
        ask = float(o["ask"])
        fee = float(o["fee"]) if o.get("fee") is not None else 0.0
        p_cand, p_iso = prob_map(mp, side, market, shift_x, coef)
        row = {
            "id": f"{tk}:{side}",
            "ticker": tk,
            "side": side,
            "market": market,
            "named_side": named,
            "game_id": gid,
            "tip_pt_date": pt_date,
            "ask": ask,
            "fee": fee,
            "model_p": mp,
            "shift_x": shift_x,
            "is_signal": is_signal,
            "p_cand": p_cand,
            "p_iso": p_iso,
        }
        if read_outcomes:
            res_str = settled[tk]
            row["y"] = 1.0 if res_str == side else 0.0
        rows.append(row)

    meta = {
        "bad_json_log": bad_json_log,
        "results_stats": rstats,
        "ineligible_reasons": dict(inel),
        "total_eligible_legs": len(rows),
        "signal_legs": sum(1 for r in rows if r["is_signal"]),
        "zero_shift_legs": sum(1 for r in rows if not r["is_signal"]),
    }
    sig = [r for r in rows if r["is_signal"]]
    meta["signal_games"] = len({r["game_id"] for r in sig})
    meta["signal_dates"] = sorted({r["tip_pt_date"] for r in sig})
    meta["signal_by_market"] = dict(Counter(r["market"] for r in sig))
    meta["eligible_by_market"] = dict(Counter(r["market"] for r in rows))
    meta["gate_met"] = (
        meta["signal_legs"] >= GATE_MIN_SIGNAL_LEGS
        and meta["signal_games"] >= GATE_MIN_GAMES
        and len(meta["signal_dates"]) >= GATE_MIN_DATES
    )
    return rows, meta


def logloss_vec(y: np.ndarray, p: np.ndarray) -> np.ndarray:
    pc = np.clip(p, 1e-12, 1.0 - 1e-12)
    return -(y * np.log(pc) + (1.0 - y) * np.log(1.0 - pc))


def brier_vec(y: np.ndarray, p: np.ndarray) -> np.ndarray:
    return (y - p) ** 2


def cluster_boot_diff(diff: np.ndarray, games: np.ndarray, seed: int = BOOT_SEED, B: int = BOOT_B) -> dict:
    uniq = np.unique(games)
    # Map game -> sum and count for fast vectorized cluster bootstrap
    g_map = {g: i for i, g in enumerate(uniq)}
    gi = np.array([g_map[g] for g in games], dtype=np.int64)
    k = len(uniq)
    g_sum = np.bincount(gi, weights=diff, minlength=k)
    g_cnt = np.bincount(gi, minlength=k).astype(np.float64)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(B, k))
    draws = g_sum[idx].sum(axis=1) / g_cnt[idx].sum(axis=1)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_two = min(1.0, 2.0 * min(float((draws <= 0.0).mean()), float((draws >= 0.0).mean())))
    return {
        "mean": float(diff.mean()),
        "ci95": [float(lo), float(hi)],
        "boot_se": float(draws.std(ddof=1)),
        "p_two_sided": float(p_two),
        "n_legs": int(len(diff)),
        "n_games": int(k),
    }


def summarize_subset(rows: list[dict], seed: int) -> dict:
    y = np.array([r["y"] for r in rows], dtype=np.float64)
    pc = np.array([r["p_cand"] for r in rows], dtype=np.float64)
    pi = np.array([r["p_iso"] for r in rows], dtype=np.float64)
    a = np.array([r["ask"] for r in rows], dtype=np.float64)
    fee = np.array([r["fee"] for r in rows], dtype=np.float64)
    g = np.array([r["game_id"] for r in rows])

    ll_c = logloss_vec(y, pc)
    ll_i = logloss_vec(y, pi)
    ll_a = logloss_vec(y, a)
    br_c = brier_vec(y, pc)
    br_a = brier_vec(y, a)

    prim = cluster_boot_diff(ll_c - ll_i, g, seed=seed)
    vs_ask_ll = cluster_boot_diff(ll_c - ll_a, g, seed=seed + 1)
    vs_ask_br = cluster_boot_diff(br_c - br_a, g, seed=seed + 2)

    fav_mask = pc > pi
    roi_fav = None
    if fav_mask.any():
        cost = a[fav_mask] + fee[fav_mask]
        pnl = y[fav_mask] * (1.0 - cost) + (1.0 - y[fav_mask]) * (-cost)
        roi_fav = {
            "n_legs": int(fav_mask.sum()),
            "n_games": int(len(np.unique(g[fav_mask]))),
            "sum_cost": float(cost.sum()),
            "sum_pnl": float(pnl.sum()),
            "roi_per_dollar": float(pnl.sum() / cost.sum()),
        }

    return {
        "n_legs": int(len(rows)),
        "n_games": int(len(np.unique(g))),
        "n_dates": int(len({r["tip_pt_date"] for r in rows})),
        "hit_rate": float(y.mean()),
        "mean_ask": float(a.mean()),
        "hit_minus_ask": float(y.mean() - a.mean()),
        "mean_p_iso": float(pi.mean()),
        "mean_p_cand": float(pc.mean()),
        "mean_ll_cand": float(ll_c.mean()),
        "mean_ll_iso": float(ll_i.mean()),
        "mean_ll_ask": float(ll_a.mean()),
        "mean_brier_cand": float(br_c.mean()),
        "mean_brier_ask": float(br_a.mean()),
        "primary_ll_cand_minus_iso": prim,
        "secondary_ll_cand_minus_ask": vs_ask_ll,
        "secondary_brier_cand_minus_ask": vs_ask_br,
        "roi_shift_favored": roi_fav,
    }


def cmd_status(cand: dict) -> None:
    _, meta = collect_legs(cand, read_outcomes=False)
    print(("GATE_MET" if meta["gate_met"] else "NEEDS_FORWARD_DATA"), SAMPLE_ID)
    print(json.dumps(meta, indent=2, sort_keys=True))


def cmd_register(cand: dict) -> None:
    if LEDGER_PATH.exists():
        raise SystemExit(f"REFUSED: already exists: {LEDGER_PATH}")
    rows, meta = collect_legs(cand, read_outcomes=False)
    if not meta["gate_met"]:
        raise SystemExit(f"REFUSED: gate not met: {meta}")
    sig_ids = sorted(r["id"] for r in rows if r["is_signal"])
    manifest = {
        "sample_id": SAMPLE_ID,
        "family_id": FAMILY_ID,
        "candidate_sha256": EXPECTED_CAND_SHA,
        "prereg_sha256": sha256_file(PREREG_PATH),
        "through_tip_date_pt": max(meta["signal_dates"]),
        "n_signal_legs": len(sig_ids),
        "n_signal_games": meta["signal_games"],
        "n_zero_shift_legs": meta["zero_shift_legs"],
        "signal_by_market": meta["signal_by_market"],
        "ids": sig_ids,
    }
    LEDGER_DIR.mkdir(parents=True, exist_ok=True)
    m_bytes = (json.dumps(manifest, sort_keys=True) + "\n").encode()
    MANIFEST_PATH.write_bytes(m_bytes)
    m_sha = hashlib.sha256(m_bytes).hexdigest()
    reg = {
        "status": "REGISTERED",
        "sample_id": SAMPLE_ID,
        "family_id": FAMILY_ID,
        "look_index": 1,
        "family_look_cap": 3,
        "registered_at": dt.datetime.now(dt.timezone.utc).astimezone().isoformat(),
        "candidate_sha256": EXPECTED_CAND_SHA,
        "prereg_sha256": manifest["prereg_sha256"],
        "manifest_sha256": m_sha,
        "through_tip_date_pt": manifest["through_tip_date_pt"],
        "n_signal_legs": manifest["n_signal_legs"],
        "n_signal_games": manifest["n_signal_games"],
        "n_dates": len(meta["signal_dates"]),
        "results_values_read": False,
        "note": "manifest frozen from settled status only; outcome values not read at registration",
    }
    LEDGER_PATH.write_text(json.dumps(reg) + "\n")
    print("REGISTERED", SAMPLE_ID, "manifest_sha256=", m_sha, "signal_legs=", len(sig_ids), "games=", meta["signal_games"])


def cmd_score(cand: dict) -> None:
    if not LEDGER_PATH.exists() or not MANIFEST_PATH.exists():
        raise SystemExit("REFUSED: not registered in look_ledger")
    ledger_lines = [json.loads(l) for l in LEDGER_PATH.read_text().splitlines() if l.strip()]
    if any(r.get("status") == "SCORED" for r in ledger_lines):
        raise SystemExit("REFUSED: already scored (one look only)")
    reg = next((r for r in ledger_lines if r.get("status") == "REGISTERED"), None)
    if reg is None:
        raise SystemExit("REFUSED: no REGISTERED entry")
    m_bytes = MANIFEST_PATH.read_bytes()
    m_sha = hashlib.sha256(m_bytes).hexdigest()
    if m_sha != reg["manifest_sha256"]:
        raise SystemExit(f"REFUSED: manifest sha mismatch: {m_sha}")
    manifest = json.loads(m_bytes.decode())
    frozen_ids = set(manifest["ids"])

    rows, meta = collect_legs(cand, read_outcomes=True)
    sig_rows = [r for r in rows if r["is_signal"] and r["id"] in frozen_ids]
    missing = frozen_ids - {r["id"] for r in sig_rows}
    if missing:
        raise SystemExit(f"REFUSED: {len(missing)} frozen manifest legs missing from scored set")

    pooled = summarize_subset(sig_rows, seed=BOOT_SEED)
    spread = summarize_subset([r for r in sig_rows if r["market"] == "spread"], seed=BOOT_SEED + 100)
    total = summarize_subset([r for r in sig_rows if r["market"] == "total"], seed=BOOT_SEED + 200)

    p_ci = pooled["primary_ll_cand_minus_iso"]["ci95"]
    p_val = pooled["primary_ll_cand_minus_iso"]["p_two_sided"]
    a_ci = pooled["secondary_ll_cand_minus_ask"]["ci95"]
    if p_ci[1] < 0.0 and p_val < 0.05 and a_ci[1] < 0.0:
        verdict = "PASS"
    elif p_ci[0] > 0.0:
        verdict = "FAIL"
    else:
        verdict = "INCONCLUSIVE"

    out = {
        "sample_id": SAMPLE_ID,
        "family_id": FAMILY_ID,
        "scored_at": dt.datetime.now(dt.timezone.utc).astimezone().isoformat(),
        "candidate_sha256": EXPECTED_CAND_SHA,
        "prereg_sha256": manifest["prereg_sha256"],
        "manifest_sha256": m_sha,
        "through_tip_date_pt": manifest["through_tip_date_pt"],
        "verdict": verdict,
        "meta": meta,
        "pooled_signal": pooled,
        "spread_signal": spread,
        "total_signal": total,
    }
    OUT_JSON.write_text(json.dumps(out, indent=2) + "\n")
    with LEDGER_PATH.open("a") as f:
        f.write(
            json.dumps(
                {
                    "status": "SCORED",
                    "sample_id": SAMPLE_ID,
                    "family_id": FAMILY_ID,
                    "scored_at": out["scored_at"],
                    "verdict": verdict,
                    "n_signal_legs": pooled["n_legs"],
                    "n_signal_games": pooled["n_games"],
                    "primary_ll_delta": pooled["primary_ll_cand_minus_iso"]["mean"],
                    "primary_ci95": p_ci,
                    "primary_p": p_val,
                }
            )
            + "\n"
        )
    print(f"SCORED {SAMPLE_ID} VERDICT={verdict}")
    print(json.dumps({"verdict": verdict, "pooled": pooled, "spread": spread, "total": total}, indent=2))


def main() -> None:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--status", action="store_true")
    g.add_argument("--register", action="store_true")
    g.add_argument("--score", action="store_true")
    args = ap.parse_args()
    cand = load_candidate()
    if args.status:
        cmd_status(cand)
    elif args.register:
        cmd_register(cand)
    else:
        cmd_score(cand)


if __name__ == "__main__":
    main()
