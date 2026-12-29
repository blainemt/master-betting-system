#!/usr/bin/env python3
"""Sweep 22 / H29: E2 Combo RFQ Maker Cut OOS Confirmation & Structural Drivers (Dec 9-23, 2026).

Prereg: research/market_scout/prereg_2026-12-23_H29_E2_combo_maker_cut_oos.md (commit a03fa9f9b).
READ-ONLY on data/real_kalshi_combos.jsonl and research/execution_audit/*.json.
Writes only research/market_scout/sweep22_H29_E2_oos_results_2026-12-23.json.
"""
import glob
import json
import math
import os
import re
from collections import Counter, defaultdict

import numpy as np

SEED = 20261223
N_BOOT = 10000
N_PERM = 2000

AUDIT_DIR = "research/execution_audit"
COMBOS_PATH = "data/real_kalshi_combos.jsonl"
OUT_JSON = "research/market_scout/sweep22_H29_E2_oos_results_2026-12-23.json"

GAMELINE_RE = re.compile(r"(GAME|SPREAD|TOTAL|TEAMTOTAL|ML|WIN|SERIES)", re.I)
PROP_RE = re.compile(
    r"(PTS|REB|AST|3PT|BLK|STL|STOCK|PRA|GOAL|SOG|NHLPTS|TD|REC|RUSH|RSHYDS|PASS|YDS|PROT|ASSISTS|POINTS|REBOUNDS|THREES|STRIKEOUT)",
    re.I,
)
LIVE_TAG_RE = re.compile(r"(LIVE|INGAME)", re.I)


def classify_sport(ticker: str) -> str:
    t = (ticker or "").upper()
    if "NBA" in t:
        return "NBA"
    if "NCAAMB" in t or "NCAAB" in t or "CBB" in t or "NCAAW" in t:
        return "NCAAB"
    if "NFL" in t or "NCAAF" in t:
        return "NFL"
    if "NHL" in t:
        return "NHL"
    if "MLB" in t:
        return "MLB"
    if "TENNIS" in t or "ATP" in t or "WTA" in t:
        return "TENNIS"
    if "UFC" in t or "MMA" in t:
        return "MMA"
    if "EPL" in t or "UCL" in t or "SOCCER" in t or "MLS" in t or "LALIGA" in t:
        return "SOCCER"
    return "OTHER"


def classify_market(ticker: str) -> str:
    prefix = (ticker or "").split("-")[0].upper()
    if GAMELINE_RE.search(prefix):
        return "gameline"
    if PROP_RE.search(prefix):
        return "prop"
    return "other"


def game_key(ticker: str) -> str:
    parts = (ticker or "").split("-")
    if len(parts) >= 2:
        return f"{classify_sport(ticker)}:{parts[1]}"
    return ticker or ""


def load_combos_and_settlements(path: str):
    by_line = {}
    settlements_by_order = {}
    settlements_by_ticker = {}
    with open(path) as f:
        for idx, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
            except Exception:
                continue
            by_line[idx] = d
            if d.get("event") == "settlement":
                won = d.get("won")
                if won is None and d.get("result") in ("yes", "no"):
                    won = (d.get("result") == "yes")
                if won is None and d.get("payout_dollars") is not None:
                    won = float(d.get("payout_dollars")) > 0
                rec = {"won": won, "pnl": d.get("pnl"), "payout": d.get("payout_dollars")}
                if d.get("order_id"):
                    settlements_by_order[d["order_id"]] = rec
                if d.get("ticker") or d.get("market_ticker"):
                    settlements_by_ticker[d.get("ticker") or d.get("market_ticker")] = rec
    return by_line, settlements_by_order, settlements_by_ticker


def load_post_rule_fills(audit_dir: str, combos_by_line: dict, sett_order: dict, sett_ticker: dict):
    fills = []
    unclassified_prefixes = Counter()
    for p in sorted(glob.glob(os.path.join(audit_dir, "2026-12-*.json"))):
        base = os.path.basename(p)
        if "leg_grades" in base:
            continue
        with open(p) as f:
            doc = json.load(f)
        for row in doc.get("fills", []):
            if row.get("rule") != "post":
                continue
            if not row.get("credible", True):
                continue
            ff = row.get("fill_fair_a")
            if ff is None or ff <= 0:
                continue
            cut = 1.0 / ff
            ff_pre = row.get("fill_fair_a_prefee")
            cut_prefee = (1.0 / ff_pre) if (ff_pre and ff_pre > 0) else None
            n_legs = row.get("n_legs")
            per_leg_drag = (cut ** (1.0 / n_legs) - 1.0) if (n_legs and n_legs >= 1) else None

            raw = combos_by_line.get(row.get("line"), {})
            legs = raw.get("legs") or []
            has_legs = len(legs) > 0

            tag = row.get("tag") or ""
            src = row.get("source") or ""
            src_stripped = src.replace("research/live_snipe/", "")
            live_legs = raw.get("live_legs") or 0
            pregame_legs = raw.get("pregame_legs") or 0
            is_live = bool(
                LIVE_TAG_RE.search(tag)
                or LIVE_TAG_RE.search(src_stripped)
                or (live_legs > 0 and live_legs >= pregame_legs)
            )

            prop_share = no_share = prot_share = sg_share = None
            sport_mix = "legs_missing"
            if has_legs:
                n_l = len(legs)
                n_prop = 0
                n_no = 0
                n_prot_yes = 0
                sports = Counter()
                gks = Counter()
                for lg in legs:
                    tk = lg.get("ticker") or lg.get("market_ticker") or ""
                    side = (lg.get("side") or "").lower()
                    mk = classify_market(tk)
                    if mk == "prop":
                        n_prop += 1
                    elif mk == "other":
                        unclassified_prefixes[tk.split("-")[0]] += 1
                    if side == "no":
                        n_no += 1
                    if "PROT" in tk.upper() and side == "yes":
                        n_prot_yes += 1
                    sports[classify_sport(tk)] += 1
                    gks[game_key(tk)] += 1
                prop_share = n_prop / n_l
                no_share = n_no / n_l
                prot_share = n_prot_yes / n_l
                sg_legs = sum(cnt for cnt in gks.values() if cnt >= 2)
                sg_share = sg_legs / n_l
                top_sport, top_cnt = sports.most_common(1)[0]
                sport_mix = top_sport if (top_cnt / n_l >= 0.80) else "mixed"

            won = row.get("won")
            pnl = row.get("pnl")
            if won is None:
                srec = sett_order.get(row.get("order_id")) or sett_ticker.get(row.get("ticker"))
                if srec and srec["won"] is not None:
                    won = srec["won"]
                    if pnl is None:
                        if srec["pnl"] is not None:
                            pnl = srec["pnl"]
                        elif won:
                            pnl = (row.get("contracts") or 0.0) - (row.get("stake_allin") or 0.0)
                        else:
                            pnl = -(row.get("stake_allin") or 0.0)

            fills.append({
                "slate_date": row.get("slate_date"),
                "wave": row.get("wave"),
                "source": src,
                "tag": tag,
                "ts_pt": row.get("ts_pt"),
                "line": row.get("line"),
                "n_legs": n_legs,
                "n_legs_logged": len(legs),
                "has_legs": has_legs,
                "posted_mult": row.get("posted_mult"),
                "allin_mult": row.get("allin_mult"),
                "allin_price_pc": row.get("allin_price_pc"),
                "stake_allin": row.get("stake_allin") or 0.0,
                "fee": row.get("fee") or 0.0,
                "fill_fair_a": ff,
                "cut": cut,
                "cut_prefee": cut_prefee,
                "per_leg_drag": per_leg_drag,
                "ev_at_ask": ff - 1.0,
                "is_live": is_live,
                "prop_share": prop_share,
                "no_share": no_share,
                "prot_share": prot_share,
                "sg_share": sg_share,
                "sport_mix": sport_mix,
                "won": won,
                "pnl": pnl,
            })
    return fills, dict(unclassified_prefixes)


def cluster_boot_median(rows, key, rng, n_boot=N_BOOT):
    vals = [r[key] for r in rows if r[key] is not None]
    if not vals:
        return None
    med = float(np.median(vals))
    by_wave = defaultdict(list)
    for r in rows:
        if r[key] is not None:
            by_wave[r["wave"]].append(r[key])
    waves = list(by_wave.keys())
    n_waves = len(waves)
    if n_waves < 3:
        return {"median": med, "ci_lo": None, "ci_hi": None, "n": len(vals), "n_waves": n_waves}
    wave_arrays = [np.array(by_wave[w], dtype=float) for w in waves]
    idx = rng.integers(0, n_waves, size=(n_boot, n_waves))
    boot_meds = np.empty(n_boot, dtype=float)
    for b in range(n_boot):
        sample = np.concatenate([wave_arrays[i] for i in idx[b]])
        boot_meds[b] = np.median(sample)
    lo, hi = np.percentile(boot_meds, [2.5, 97.5])
    return {"median": med, "ci_lo": float(lo), "ci_hi": float(hi), "n": len(vals), "n_waves": n_waves}


def summarize_stratum(rows, rng):
    n = len(rows)
    waves = len(set(r["wave"] for r in rows))
    if n == 0:
        return {"n": 0, "n_waves": 0}
    cut_st = cluster_boot_median(rows, "cut", rng)
    ff_st = cluster_boot_median(rows, "fill_fair_a", rng)
    drag_st = cluster_boot_median(rows, "per_leg_drag", rng)
    share_85 = sum(1 for r in rows if r["fill_fair_a"] >= 0.85) / n
    staked = sum(r["stake_allin"] for r in rows)
    ev_lost = sum(r["stake_allin"] * (1.0 - r["fill_fair_a"]) for r in rows)
    ev_at_ask_med = (1.0 / cut_st["median"] - 1.0) if cut_st else None
    return {
        "n": n,
        "n_waves": waves,
        "underpowered": (n < 8 or waves < 3),
        "cut_median": round(cut_st["median"], 4),
        "cut_ci95": [round(cut_st["ci_lo"], 4), round(cut_st["ci_hi"], 4)] if cut_st["ci_lo"] is not None else None,
        "fill_fair_median": round(ff_st["median"], 4),
        "fill_fair_ci95": [round(ff_st["ci_lo"], 4), round(ff_st["ci_hi"], 4)] if ff_st["ci_lo"] is not None else None,
        "ev_at_ask_median": round(ev_at_ask_med, 4) if ev_at_ask_med is not None else None,
        "per_leg_drag_median": round(drag_st["median"], 5) if drag_st else None,
        "share_ge_085": round(share_85, 4),
        "staked_usd": round(staked, 2),
        "ev_given_up_usd": round(ev_lost, 2),
        "ev_given_up_pct": round(ev_lost / staked, 4) if staked > 0 else None,
    }


def ols_fit(X, y):
    beta, _, _, _ = np.linalg.lstsq(X, y, rcond=None)
    return beta


def cluster_boot_ols(rows, feature_fns, feature_names, rng, n_boot=N_BOOT):
    by_wave = defaultdict(list)
    for r in rows:
        feats = [fn(r) for fn in feature_fns]
        if any(v is None or not math.isfinite(v) for v in feats):
            continue
        by_wave[r["wave"]].append((feats, math.log(r["cut"])))
    waves = list(by_wave.keys())
    n_waves = len(waves)
    all_pts = [pt for w in waves for pt in by_wave[w]]
    n = len(all_pts)
    X = np.array([[1.0] + pt[0] for pt in all_pts], dtype=float)
    y = np.array([pt[1] for pt in all_pts], dtype=float)
    beta_obs = ols_fit(X, y)
    yhat = X @ beta_obs
    ss_res = float(np.sum((y - yhat) ** 2))
    ss_tot = float(np.sum((y - np.mean(y)) ** 2))
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else 0.0

    wave_X = [np.array([[1.0] + pt[0] for pt in by_wave[w]], dtype=float) for w in waves]
    wave_y = [np.array([pt[1] for pt in by_wave[w]], dtype=float) for w in waves]
    k = X.shape[1]
    boots = np.empty((n_boot, k), dtype=float)
    idx = rng.integers(0, n_waves, size=(n_boot, n_waves))
    for b in range(n_boot):
        Xb = np.vstack([wave_X[i] for i in idx[b]])
        yb = np.concatenate([wave_y[i] for i in idx[b]])
        boots[b] = ols_fit(Xb, yb)

    names = ["intercept"] + feature_names
    coefs = {}
    for j, nm in enumerate(names):
        lo, hi = np.percentile(boots[:, j], [2.5, 97.5])
        p_pos = float(np.mean(boots[:, j] <= 0))
        p_neg = float(np.mean(boots[:, j] >= 0))
        p_two = min(1.0, 2.0 * min(p_pos, p_neg))
        coefs[nm] = {
            "coef": round(float(beta_obs[j]), 4),
            "ci95": [round(float(lo), 4), round(float(hi), 4)],
            "excl_zero": bool(lo > 0 or hi < 0),
            "boot_p": round(p_two, 4),
        }
    return {"n": n, "n_waves": n_waves, "r2": round(r2, 4), "coefs": coefs}


def perm_null_log_nlegs(rows, rng, n_perm=N_PERM):
    valid = [r for r in rows if r["n_legs"] and r["n_legs"] >= 1 and r["posted_mult"] and r["allin_mult"]]
    x = np.array([math.log(r["n_legs"]) for r in valid], dtype=float)
    posted = np.array([r["posted_mult"] for r in valid], dtype=float)
    q = np.array([r["allin_mult"] for r in valid], dtype=float)
    X = np.column_stack([np.ones(len(valid)), x])
    obs_y = np.log(posted / q)
    obs_slope = float(ols_fit(X, obs_y)[1])
    slopes = np.empty(n_perm, dtype=float)
    for b in range(n_perm):
        qp = rng.permutation(q)
        yp = np.log(posted / qp)
        slopes[b] = ols_fit(X, yp)[1]
    lo, hi = np.percentile(slopes, [2.5, 97.5])
    return {
        "n": len(valid),
        "obs_slope": round(obs_slope, 4),
        "null_median": round(float(np.median(slopes)), 4),
        "null_ci95": [round(float(lo), 4), round(float(hi), 4)],
        "outside_null": bool(obs_slope < lo or obs_slope > hi),
    }


def bin_nlegs(n):
    if n is None:
        return "missing"
    if n <= 9:
        return "1-9"
    if n <= 19:
        return "10-19"
    if n <= 34:
        return "20-34"
    return "35+"


def bin_mult(m):
    if m < 25:
        return "<25x"
    if m < 100:
        return "25-100x"
    if m < 300:
        return "100-300x"
    if m < 1000:
        return "300-1000x"
    return ">=1000x"


def bin_share3(v):
    if v is None:
        return "legs_missing"
    if v < 0.25:
        return "<0.25"
    if v <= 0.75:
        return "0.25-0.75"
    return ">0.75"


def bin_prot(v):
    if v is None:
        return "legs_missing"
    if v == 0:
        return "0"
    if v <= 0.50:
        return "(0,0.50]"
    return ">0.50"


def bin_sg(v):
    if v is None:
        return "legs_missing"
    if v == 0:
        return "0"
    if v <= 0.30:
        return "(0,0.30]"
    return ">0.30"


def main():
    rng = np.random.default_rng(SEED)
    combos_by_line, sett_order, sett_ticker = load_combos_and_settlements(COMBOS_PATH)
    fills, unclassified = load_post_rule_fills(AUDIT_DIR, combos_by_line, sett_order, sett_ticker)

    overall = summarize_stratum(fills, rng)
    cut_prefee_st = cluster_boot_median(fills, "cut_prefee", rng)

    strata = {}
    def group_by(fn, order=None):
        g = defaultdict(list)
        for r in fills:
            g[fn(r)].append(r)
        keys = order if order else sorted(g.keys())
        return {k: summarize_stratum(g[k], rng) for k in keys if k in g}

    strata["n_legs"] = group_by(lambda r: bin_nlegs(r["n_legs"]), ["1-9", "10-19", "20-34", "35+", "missing"])
    strata["posted_mult"] = group_by(lambda r: bin_mult(r["posted_mult"]), ["<25x", "25-100x", "100-300x", "300-1000x", ">=1000x"])
    strata["timing"] = group_by(lambda r: "live" if r["is_live"] else "pregame", ["pregame", "live"])
    strata["prop_share"] = group_by(lambda r: bin_share3(r["prop_share"]), ["<0.25", "0.25-0.75", ">0.75", "legs_missing"])
    strata["no_share"] = group_by(lambda r: bin_share3(r["no_share"]), ["<0.25", "0.25-0.75", ">0.75", "legs_missing"])
    strata["prot_share"] = group_by(lambda r: bin_prot(r["prot_share"]), ["0", "(0,0.50]", ">0.50", "legs_missing"])
    strata["sport_mix"] = group_by(lambda r: r["sport_mix"])
    strata["sg_share"] = group_by(lambda r: bin_sg(r["sg_share"]), ["0", "(0,0.30]", ">0.30", "legs_missing"])

    grid_legs_mult = group_by(lambda r: bin_nlegs(r["n_legs"]) + " | " + bin_mult(r["posted_mult"]))
    grid_timing_mult = group_by(lambda r: ("live" if r["is_live"] else "pregame") + " | " + bin_mult(r["posted_mult"]))

    reg_uni = {}
    uni_specs = [
        ("log_n_legs", lambda r: math.log(r["n_legs"]) if r["n_legs"] and r["n_legs"] >= 1 else None),
        ("log_posted_mult", lambda r: math.log(r["posted_mult"]) if r["posted_mult"] and r["posted_mult"] > 0 else None),
        ("is_live", lambda r: 1.0 if r["is_live"] else 0.0),
        ("prop_share", lambda r: r["prop_share"]),
        ("no_share", lambda r: r["no_share"]),
        ("prot_share", lambda r: r["prot_share"]),
        ("sg_share", lambda r: r["sg_share"]),
    ]
    for nm, fn in uni_specs:
        reg_uni[nm] = cluster_boot_ols(fills, [fn], [nm], rng)

    reg_multi_all = cluster_boot_ols(
        fills,
        [
            lambda r: math.log(r["n_legs"]) if r["n_legs"] and r["n_legs"] >= 1 else None,
            lambda r: math.log(r["posted_mult"]) if r["posted_mult"] and r["posted_mult"] > 0 else None,
            lambda r: 1.0 if r["is_live"] else 0.0,
        ],
        ["log_n_legs", "log_posted_mult", "is_live"],
        rng,
    )

    reg_multi_legs = cluster_boot_ols(
        fills,
        [
            lambda r: math.log(r["n_legs"]) if r["n_legs"] and r["n_legs"] >= 1 else None,
            lambda r: math.log(r["posted_mult"]) if r["posted_mult"] and r["posted_mult"] > 0 else None,
            lambda r: 1.0 if r["is_live"] else 0.0,
            lambda r: r["prop_share"],
            lambda r: r["no_share"],
            lambda r: r["prot_share"],
            lambda r: r["sg_share"],
        ],
        ["log_n_legs", "log_posted_mult", "is_live", "prop_share", "no_share", "prot_share", "sg_share"],
        rng,
    )

    perm_nlegs = perm_null_log_nlegs(fills, rng)

    settled = [r for r in fills if r["won"] is not None]
    wins = sum(1 for r in settled if r["won"])
    exp_wins_ask = sum(1.0 / r["posted_mult"] for r in settled if r["posted_mult"])
    exp_wins_allin = sum(r["allin_price_pc"] for r in settled if r["allin_price_pc"])
    staked_settled = sum(r["stake_allin"] for r in settled)
    pnl_settled = sum(r["pnl"] or 0.0 for r in settled)
    ev_lost_settled = sum(r["stake_allin"] * (1.0 - r["fill_fair_a"]) for r in settled)

    ge85 = [
        {
            "slate_date": r["slate_date"],
            "tag": r["tag"],
            "n_legs": r["n_legs"],
            "posted_mult": round(r["posted_mult"], 1),
            "fill_fair_a": round(r["fill_fair_a"], 3),
            "cut": round(r["cut"], 3),
            "is_live": r["is_live"],
            "sport_mix": r["sport_mix"],
            "prop_share": round(r["prop_share"], 2) if r["prop_share"] is not None else None,
            "no_share": round(r["no_share"], 2) if r["no_share"] is not None else None,
        }
        for r in fills
        if r["fill_fair_a"] >= 0.85
    ]

    out = {
        "prereg": "research/market_scout/prereg_2026-12-23_H29_E2_combo_maker_cut_oos.md",
        "seed": SEED,
        "n_boot": N_BOOT,
        "n_perm": N_PERM,
        "n_fills": len(fills),
        "n_waves": len(set(r["wave"] for r in fills)),
        "n_with_legs": sum(1 for r in fills if r["has_legs"]),
        "unclassified_prefixes": unclassified,
        "overall": overall,
        "overall_prefee_cut": {
            "median": round(cut_prefee_st["median"], 4),
            "ci95": [round(cut_prefee_st["ci_lo"], 4), round(cut_prefee_st["ci_hi"], 4)],
        },
        "h29_1_confirmed_oos": bool(overall["cut_ci95"][0] > 1.0),
        "strata": strata,
        "grid_legs_mult": grid_legs_mult,
        "grid_timing_mult": grid_timing_mult,
        "regressions": {
            "univariate": reg_uni,
            "multivariate_all": reg_multi_all,
            "multivariate_with_legs": reg_multi_legs,
        },
        "perm_null_log_nlegs": perm_nlegs,
        "settlement": {
            "n_settled": len(settled),
            "wins": wins,
            "exp_wins_at_ask": round(exp_wins_ask, 3),
            "exp_wins_at_allin": round(exp_wins_allin, 3),
            "staked_usd": round(staked_settled, 2),
            "pnl_usd": round(pnl_settled, 2),
            "roi_pct": round(100.0 * pnl_settled / staked_settled, 2) if staked_settled > 0 else None,
            "ev_given_up_vs_ask_usd": round(ev_lost_settled, 2),
        },
        "fills_ge_085": ge85,
    }

    with open(OUT_JSON, "w") as f:
        json.dump(out, f, indent=2)

    print("=== OVERALL OOS (Dec 9-23) ===")
    print("n=%d waves=%d cut=%.4f CI=%s ff=%.4f CI=%s prefee_cut=%.4f %s confirmed=%s" % (
        overall["n"], overall["n_waves"], overall["cut_median"], overall["cut_ci95"],
        overall["fill_fair_median"], overall["fill_fair_ci95"],
        out["overall_prefee_cut"]["median"], out["overall_prefee_cut"]["ci95"],
        out["h29_1_confirmed_oos"]
    ))
    print("unclassified_prefixes:", unclassified)
    print("\n=== STRATA ===")
    for k, v in strata.items():
        print(f"-- {k} --")
        for bk, bv in v.items():
            print("  %-14s: n=%3d (w=%2d) cut=%.3f %s ff=%.3f drag=%s >=.85=%.1f%% ev_lost=USD%.2f/USD%.2f" % (
                bk, bv["n"], bv["n_waves"], bv["cut_median"], bv["cut_ci95"],
                bv["fill_fair_median"], bv["per_leg_drag_median"], 100*bv["share_ge_085"],
                bv["ev_given_up_usd"], bv["staked_usd"]
            ))
    print("\n=== REGRESSIONS (UNIVARIATE) ===")
    for nm, r in reg_uni.items():
        c = r["coefs"][nm]
        print("  %-16s: n=%3d coef=%+.4f CI=%s p=%.4f R2=%.3f" % (nm, r["n"], c["coef"], c["ci95"], c["boot_p"], r["r2"]))
    print("\n=== MULTIVARIATE (ALL) ===")
    for nm, c in reg_multi_all["coefs"].items():
        print("  %-16s: coef=%+.4f CI=%s p=%.4f" % (nm, c["coef"], c["ci95"], c["boot_p"]))
    print("  R2 =", reg_multi_all["r2"])
    print("\n=== MULTIVARIATE (WITH LEGS) ===")
    for nm, c in reg_multi_legs["coefs"].items():
        print("  %-16s: coef=%+.4f CI=%s p=%.4f" % (nm, c["coef"], c["ci95"], c["boot_p"]))
    print("  R2 =", reg_multi_legs["r2"])
    print("\n=== PERMUTATION NULL log(n_legs) ===")
    print(json.dumps(perm_nlegs))
    print("\n=== SETTLEMENT ===")
    print(json.dumps(out["settlement"]))
    print("\n=== GRID: timing x posted_mult ===")
    for bk, bv in sorted(grid_timing_mult.items()):
        print("  %-24s: n=%2d (w=%2d) cut=%.3f ff=%.3f >=.85=%.1f%%" % (bk, bv["n"], bv["n_waves"], bv["cut_median"], bv["fill_fair_median"], 100*bv["share_ge_085"]))


if __name__ == "__main__":
    main()
