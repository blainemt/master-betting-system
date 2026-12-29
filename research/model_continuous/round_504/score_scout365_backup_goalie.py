#!/usr/bin/env python3
"""Round 504: score Scout #365 NHL player-points NO legs vs opposing backup goalie.

Exposed diagnostic on already-settled real-Kalshi legs. Read-only on forward tracker,
results and cached goalie flags. Writes only under round_504/ and appends to the look ledger.
"""
import datetime
import json
import math
import sys
from collections import defaultdict
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
ROUND = Path(__file__).resolve().parent
PT = ZoneInfo("America/Los_Angeles")
SAMPLE_ID = "scout365_nhl_points_backup_dec3_16_2026"
SEED = 504365
BOOT = 2000
EPS = 1e-9
CLIP = 0.001

EXCLUSION_FILES = [
    ("research/model_continuous/round_494/scout233_result.json", "rows"),
    ("research/model_continuous/round_496/scout243_tip_buckets_result.json", "rows"),
    ("research/model_continuous/round_498/cbb_shadow_mid_cal_result.json", "rows"),
    ("research/model_continuous/round_500/scout243_tip_time_dec16_result.json", "rows"),
    ("research/model_continuous/round_502/scout349_log_pool_dec17_result.json", "rows"),
    ("research/model_continuous/round_503/scout357_early_vs_late_result.json", "rows"),
]


def sha256(path):
    import hashlib
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def load_exclusions():
    excl = set()
    for rel, key in EXCLUSION_FILES:
        d = json.loads((ROOT / rel).read_text())
        rows = d.get(key) or []
        if isinstance(rows, dict):
            rows = list(rows.values())
        for r in rows:
            s = r.get("side")
            if not s and isinstance(r.get("leg"), str):
                s = r["leg"].split(":")[-1]
            t = r.get("ticker") or r.get("event") or r.get("game_id")
            if t and s in ("yes", "no"):
                excl.add((t, s))
    return excl


def load_results():
    res = {}
    conflicts = set()
    with open(ROOT / "research/forward_tracker/results.jsonl") as f:
        for line in f:
            line = line.strip()
            if not line or not line.startswith("{"):
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            if r.get("status") in ("finalized", "settled") and r.get("result") in ("yes", "no"):
                tk = r.get("ticker")
                if tk in res and res[tk] != r["result"]:
                    conflicts.add(tk)
                res[tk] = r["result"]
    for tk in conflicts:
        res.pop(tk, None)
    return res


def build_rows():
    excl = load_exclusions()
    res = load_results()
    tf = pd.read_pickle(ROOT / "research/nhl/goalie_features_cache/team_goalie_flags.pkl")
    tf["date_s"] = pd.to_datetime(tf["date"]).dt.strftime("%Y-%m-%d")
    idx = {}
    for rec in tf.to_dict("records"):
        idx[(rec["date_s"], rec["team"])] = rec

    best = {}
    with open(ROOT / "research/forward_tracker/log.jsonl") as f:
        for line in f:
            if '"ticker"' not in line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            tk = r.get("ticker")
            if tk not in res:
                continue
            if r.get("sport") != "nhl" or r.get("market") != "player_points":
                continue
            a, b = r.get("ask"), r.get("bid")
            if a is None or b is None or not b or not r.get("tip") or not r.get("logged_at"):
                continue
            if r.get("side") not in ("yes", "no"):
                continue
            try:
                if not (0 < a < 1 and a > b > 0):
                    continue
                tip = datetime.datetime.fromisoformat(r["tip"])
                la = datetime.datetime.fromisoformat(r["logged_at"])
                lead = (tip - la).total_seconds() / 3600.0
            except Exception:
                continue
            if lead <= 0 or lead > 3 or (a - b) > 0.06:
                continue
            k = (tk, r["side"])
            if k in excl:
                continue
            date_pt = tip.astimezone(PT).date().isoformat()
            if not ("2026-12-03" <= date_pt <= "2026-12-16"):
                continue
            if k not in best or lead < best[k][0]:
                best[k] = (lead, r, date_pt)

    # Forward tracker uses NHL.com codes (LAK/SJS/NJD/TBL); the teams string uses
    # ESPN-style codes (LA/SJ/NJ/TB). Map both to canonical goalie-flag codes.
    alias = {"LA": "LAK", "SJ": "SJS", "NJ": "NJD", "TB": "TBL"}
    rows = []
    for k, (lead, r, date_pt) in best.items():
        team_raw = r.get("team")
        teams = r.get("teams", "") or ""
        if "@" not in teams or not team_raw:
            continue
        away_raw, home_raw = teams.split("@", 1)
        team = alias.get(team_raw, team_raw)
        away = alias.get(away_raw, away_raw)
        home = alias.get(home_raw, home_raw)
        opp = home if team == away else (away if team == home else None)
        if not opp:
            continue
        hit = idx.get((date_pt, team))
        if hit is None:
            d1 = (datetime.date.fromisoformat(date_pt) + datetime.timedelta(days=1)).isoformat()
            hit = idx.get((d1, team))
        if hit is None:
            continue
        if hit.get("opp_backup") is None:
            continue
        ob = int(hit["opp_backup"])
        a, b = r["ask"], r["bid"]
        mid = (a + b) / 2.0
        y = 1 if res[r["ticker"]] == r["side"] else 0
        fee = r.get("fee")
        if fee is None:
            fee = 0.07 * a * (1.0 - a)
        cp = r.get("cal_p")
        p = lambda v: v
        if cp is not None:
            cp_c = min(max(cp, CLIP), 1 - CLIP)
        else:
            cp_c = None
        row = {
            "ticker": r["ticker"],
            "side": r["side"],
            "sport": "nhl",
            "market": "player_points",
            "player": r.get("player"),
            "threshold": r.get("threshold"),
            "team": team,
            "opp": opp,
            "teams": teams,
            "tip": r["tip"],
            "date_pt": date_pt,
            "logged_at": r["logged_at"],
            "lead_hours": round(lead, 4),
            "ask": a,
            "bid": b,
            "mid": mid,
            "fee": fee,
            "cal_p": cp,
            "outcome": y,
            "cluster": str(hit.get("gameId")),
            "opp_backup": ob,
            "opp_start_share": float(hit["opp_start_share"]) if hit.get("opp_start_share") is not None and not pd.isna(hit.get("opp_start_share")) else None,
            "y_minus_mid": y - mid,
            "y_minus_ask_fee": y - a - fee,
            "brier_ask": (a - y) ** 2,
            "brier_mid": (mid - y) ** 2,
            "brier_cal": (cp - y) ** 2 if cp is not None else None,
            "logloss_ask": -(y * math.log(min(max(a, CLIP), 1 - CLIP)) + (1 - y) * math.log(1 - min(max(a, CLIP), 1 - CLIP))),
            "logloss_mid": -(y * math.log(min(max(mid, CLIP), 1 - CLIP)) + (1 - y) * math.log(1 - min(max(mid, CLIP), 1 - CLIP))),
            "logloss_cal": (-(y * math.log(cp_c) + (1 - y) * math.log(1 - cp_c))) if cp_c is not None else None,
        }
        rows.append(row)
    rows.sort(key=lambda x: (x["date_pt"], x["ticker"], x["side"]))
    return rows


def cluster_boot(vals, clusters, rng, n_boot=BOOT, weights=None):
    vals = np.asarray(vals, dtype=float)
    if weights is not None:
        vals = vals * np.asarray(weights, dtype=float)
    by = defaultdict(list)
    for i, c in enumerate(clusters):
        by[c].append(i)
    keys = sorted(by.keys())
    arrs = [np.asarray(by[k]) for k in keys]
    n = len(vals)
    draws = np.empty(n_boot)
    for d in range(n_boot):
        pick = rng.integers(0, len(keys), size=len(keys))
        idxs = np.concatenate([arrs[j] for j in pick])
        draws[d] = vals[idxs].mean() if n else np.nan
    return draws


def summarize(vals, clusters, seed):
    m = float(np.mean(vals))
    rng = np.random.default_rng(seed)
    draws = cluster_boot(vals, clusters, rng)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {"n": int(len(vals)), "games": int(len(set(clusters))), "effect": m,
            "ci95_game_bootstrap": [float(lo), float(hi)]}


def desc(rows):
    if not rows:
        return None
    y = np.array([r["outcome"] for r in rows], float)
    a = np.array([r["ask"] for r in rows])
    m = np.array([r["mid"] for r in rows])
    f = np.array([r["fee"] for r in rows])
    cal = [r["cal_p"] for r in rows if r["cal_p"] is not None]
    out = {
        "n": len(rows), "games": len(set(r["cluster"] for r in rows)),
        "dates": len(set(r["date_pt"] for r in rows)),
        "hit_rate": float(y.mean()), "mean_ask": float(a.mean()), "mean_mid": float(m.mean()),
        "mean_fee": float(f.mean()),
        "hit_minus_ask": float((y - a).mean()),
        "hit_minus_mid": float((y - m).mean()),
        "hit_minus_ask_fee": float((y - a - f).mean()),
        "brier_ask": float(np.mean((a - y) ** 2)),
        "brier_mid": float(np.mean((m - y) ** 2)),
        "logloss_ask": float(np.mean([r["logloss_ask"] for r in rows])),
        "logloss_mid": float(np.mean([r["logloss_mid"] for r in rows])),
    }
    if len(cal) == len(rows):
        out["mean_cal_p"] = float(np.mean(cal))
        out["hit_minus_cal"] = float(y.mean() - np.mean(cal))
        out["brier_cal"] = float(np.mean([r["brier_cal"] for r in rows]))
        out["logloss_cal"] = float(np.mean([r["logloss_cal"] for r in rows]))
    return out


def main():
    rows = build_rows()
    no_high = [r for r in rows if r["side"] == "no" and r["ask"] >= 0.70]
    arm_b = [r for r in no_high if r["opp_backup"] == 1]
    arm_s = [r for r in no_high if r["opp_backup"] == 0]

    prim_vals = [r["y_minus_mid"] for r in arm_b]
    prim_cl = [r["cluster"] for r in arm_b]
    primary = summarize(prim_vals, prim_cl, SEED)
    se_g = None
    if len(arm_b) > 0:
        gs = defaultdict(float)
        for r in arm_b:
            gs[r["cluster"]] += r["y_minus_mid"]
        se_g = math.sqrt(sum(v * v for v in gs.values())) / len(arm_b)
    primary["game_clustered_se"] = float(se_g)
    primary["scout_adoption_bar_met"] = bool(
        primary["effect"] >= 0.015 and se_g is not None and se_g <= 0.010 and primary["games"] >= 60
    )

    sv = [r["y_minus_mid"] for r in arm_s]
    sc = [r["cluster"] for r in arm_s]
    d_vals = prim_vals + [-v for v in sv]
    d_cl = prim_cl + sc
    secondary = summarize(d_vals, d_cl, SEED + 1)
    # Note: secondary effect = mean(backup) - mean(starter) only when both arms are equal weight;
    # compute the difference of arm means explicitly and bootstrap resampled clusters for the difference.
    diff = float(np.mean(prim_vals) - np.mean(sv)) if prim_vals and sv else None
    rng = np.random.default_rng(SEED + 1)
    byb = defaultdict(list)
    for r in arm_b:
        byb[r["cluster"]].append(r["y_minus_mid"])
    bys = defaultdict(list)
    for r in arm_s:
        bys[r["cluster"]].append(r["y_minus_mid"])
    kb = sorted(byb.keys())
    ks = sorted(bys.keys())
    draws = []
    for _ in range(BOOT):
        pb = rng.integers(0, len(kb), size=len(kb))
        ps = rng.integers(0, len(ks), size=len(ks))
        vb = np.concatenate([np.asarray(byb[kb[j]], float) for j in pb])
        vs = np.concatenate([np.asarray(bys[ks[j]], float) for j in ps])
        draws.append(vb.mean() - vs.mean())
    lo, hi = np.percentile(draws, [2.5, 97.5])
    secondary = {"n": len(arm_b) + len(arm_s), "backup_n": len(arm_b), "starter_n": len(arm_s),
                 "backup_games": len(kb), "starter_games": len(ks),
                 "effect_backup_minus_starter": diff,
                 "ci95_game_bootstrap": [float(lo), float(hi)],
                 "backup_mean": float(np.mean(prim_vals)) if prim_vals else None,
                 "starter_mean": float(np.mean(sv)) if sv else None}

    # Register looks
    sys.path.insert(0, str(ROOT / "research/model_continuous"))
    import look_ledger
    look_ledger.register_look(SAMPLE_ID, "504", "no_high_vs_backup_hit_minus_mid",
                              primary["effect"], primary["ci95_game_bootstrap"], primary["n"])
    look_ledger.register_look(SAMPLE_ID, "504", "no_high_backup_minus_starter_hit_minus_mid",
                              secondary["effect_backup_minus_starter"], secondary["ci95_game_bootstrap"], secondary["n"])

    # Holm over the two registered looks (normal approximation from CI, same helper style as prior rounds)
    Z = 1.959963984540054
    def p_from(e, ci):
        se = (e - ci[0] if 0 <= e else ci[1] - e) / Z
        if se <= 0:
            return 1.0
        return math.erfc(abs(e) / se / math.sqrt(2))
    ps = [p_from(primary["effect"], primary["ci95_game_bootstrap"]),
          p_from(secondary["effect_backup_minus_starter"], secondary["ci95_game_bootstrap"])]
    order = sorted(range(2), key=lambda i: ps[i])
    holm = [None, None]
    running = 0.0
    for rank, i in enumerate(order):
        adj = min(1.0, max(running, ps[i] * (2 - rank)))
        running = adj
        holm[i] = adj

    bands = [("ask 0.70-0.80", 0.70, 0.80), ("ask 0.80-0.90", 0.80, 0.90),
             ("ask 0.90-0.95", 0.90, 0.95), ("ask 0.95-1.00", 0.95, 1.00)]
    descriptive = {
        "all_eligible": desc(rows),
        "no_side_all_asks": desc([r for r in rows if r["side"] == "no"]),
        "no_ask_ge_070_backup": desc(arm_b),
        "no_ask_ge_070_starter": desc(arm_s),
        "yes_ask_ge_070_backup": desc([r for r in rows if r["side"] == "yes" and r["ask"] >= 0.70 and r["opp_backup"] == 1]),
        "yes_ask_ge_070_starter": desc([r for r in rows if r["side"] == "yes" and r["ask"] >= 0.70 and r["opp_backup"] == 0]),
        "no_ask_ge_070_backup_by_band": {},
        "no_ask_ge_070_by_side_and_goalie": {},
        "dates": sorted(set(r["date_pt"] for r in rows)),
        "opp_start_share_lt_035_check": {
            "backup_arm_mean_y_minus_mid": float(np.mean([r["y_minus_mid"] for r in arm_b if r["opp_start_share"] is not None and r["opp_start_share"] < 0.35])) if any(r["opp_start_share"] is not None and r["opp_start_share"] < 0.35 for r in arm_b) else None,
        },
    }
    for lab, lo_, hi_ in bands:
        descriptive["no_ask_ge_070_backup_by_band"][lab] = desc([r for r in arm_b if lo_ <= r["ask"] < hi_])
        descriptive["no_ask_ge_070_by_side_and_goalie"][f"{lab}_starter"] = desc([r for r in arm_s if lo_ <= r["ask"] < hi_])

    result = {
        "round": "504",
        "hypothesis": "Scout #365: NHL player-points NO legs vs opposing backup goalie beat the Kalshi mid (primary), and beat the mid more than vs an opposing starter (secondary).",
        "sample_id": SAMPLE_ID,
        "status": "scored_exposed_diagnostic",
        "exposed_n": len(rows),
        "prospective_n": 0,
        "held_out_oos_n": 0,
        "promoted": False,
        "round450_opened": False,
        "cohort": {
            "eligible_legs": len(rows),
            "games": len(set(r["cluster"] for r in rows)),
            "dates": len(set(r["date_pt"] for r in rows)),
            "no_high_backup_n": len(arm_b),
            "no_high_backup_games": len(set(r["cluster"] for r in arm_b)),
            "no_high_starter_n": len(arm_s),
            "no_high_starter_games": len(set(r["cluster"] for r in arm_s)),
        },
        "selection": "settled yes/no; sport nhl, market player_points; 0<lead<=3h; ask-bid<=0.06; 0<ask<1, ask>bid>0; smallest positive lead per (ticker,side); tip PT date 2026-12-03..2026-12-16; exclude ticker-sides scored in rounds 494/496/498/500/502/503; join cached team_goalie_flags opp_backup by PT date/next date and player team",
        "primary_no_high_vs_backup_hit_minus_mid": primary,
        "secondary_no_high_backup_minus_starter_hit_minus_mid": secondary,
        "holm": {"p_raw_primary": ps[0], "p_raw_secondary": ps[1],
                 "p_holm_primary": holm[0], "p_holm_secondary": holm[1]},
        "descriptive": descriptive,
        "rows": rows,
        "source_sha256": {
            "research/forward_tracker/log.jsonl": sha256(ROOT / "research/forward_tracker/log.jsonl"),
            "research/forward_tracker/results.jsonl": sha256(ROOT / "research/forward_tracker/results.jsonl"),
            "research/nhl/goalie_features_cache/team_goalie_flags.pkl": sha256(ROOT / "research/nhl/goalie_features_cache/team_goalie_flags.pkl"),
        },
    }
    (ROUND / "scout365_backup_goalie_result.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({
        "cohort": result["cohort"],
        "primary": primary,
        "secondary": secondary,
        "holm": result["holm"],
        "desc_backup": descriptive["no_ask_ge_070_backup"],
        "desc_starter": descriptive["no_ask_ge_070_starter"],
    }, indent=2))


if __name__ == "__main__":
    main()
