#!/usr/bin/env python3
"""Target 2: Kalshi RFQ correlation-haircut model from real fills/receipts.

Extracts real multi-leg RFQ fills from data/real_bets/*.json receipts (all reads
read-only), computes fill price vs product of real leg side asks, and regresses
log(fill / product) on leg count, same-game/cross-sport correlation structure,
sport mix, prop mix, mean leg ask and *PROT flag. Also compares with realized
settled outcomes where available.

No bets, no APIs, no ROI/EDGE claim. Real asks/fills only.
"""
from __future__ import annotations

import glob
import json
import math
import time
import warnings
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from fbq_pe_common import FR, REAL_BETS, REAL_COMBOS, dump_json, norm_game, parse_bool, summary_table

warnings.filterwarnings("ignore")
T0 = time.time()
STEM = "fbq_pe_target2_rfq_haircut"
OUT_JSON = FR / f"{STEM}.json"
OUT_MD = FR / f"{STEM}.md"
EXCL_DATES = {"2026-11-28", "2026-11-29"}


def log(msg):
    print(f"[T2 {time.time()-T0:6.1f}s] {msg}", flush=True)


def get_fill_price(d):
    yp = d.get("yes_price")
    if isinstance(yp, (int, float)) and 0 < yp < 1:
        return float(yp), "yes_price"
    fs = d.get("fills")
    if isinstance(fs, list) and fs:
        ps, ws = [], []
        for x in fs:
            if not isinstance(x, dict):
                continue
            p = None
            for k in ("yes_price_dollars", "yes_price"):
                if x.get(k) not in (None, ""):
                    try:
                        p = float(x[k]); break
                    except Exception:
                        pass
            if p is None and x.get("no_price_dollars") not in (None, ""):
                try:
                    p = 1.0 - float(x["no_price_dollars"])
                except Exception:
                    pass
            if p is not None and 0 < p < 1:
                w = float(x.get("count_fp") or x.get("contracts") or 1.0)
                if not math.isfinite(w) or w <= 0:
                    w = 1.0
                ps.append(p); ws.append(w)
        if ps:
            return float(np.average(ps, weights=ws)), "fills"
    for k in ("fill_yes_price", "fill_price", "price", "avg_price"):
        v = d.get(k)
        if isinstance(v, (int, float)) and 0 < v < 1:
            return float(v), k
    return None, None


def leg_ask(l):
    for k in ("side_ask", "ask", "yes_ask", "live_ask"):
        v = l.get(k)
        if isinstance(v, (int, float)) and 0 < v <= 1:
            return float(v)
    return None


def leg_series(l):
    s = l.get("series") or l.get("market") or ""
    if not s:
        t = str(l.get("ticker") or l.get("market_ticker") or "")
        s = t.split("-")[0]
    return str(s).upper()


def is_prop_series(s, l):
    if l.get("player"):
        return True
    s = s.upper()
    return any(x in s for x in ("PTS", "REB", "AST", "3PT", "SOG", "REC", "RUSH", "PASS", "TD", "GOAL", "SHOT", "PROP", "RSH", "YDS"))


def prop_family(s, l):
    s = s.upper()
    if "3PT" in s: return "threes"
    if "REB" in s: return "rebounds"
    if "AST" in s: return "assists"
    if "PTS" in s and "1Q" not in s: return "points"
    if "SOG" in s or "SHOT" in s: return "sog"
    if "REC" in s: return "receiving"
    if "RUSH" in s or "RSH" in s: return "rushing"
    if "PASS" in s: return "passing"
    if "TD" in s: return "td"
    if any(x in s for x in ("GAME", "SPREAD", "TOTAL")): return "game_line"
    return "other_prop" if is_prop_series(s, l) else "other"


def compute_features(d):
    legs = d["legs"]
    K = len(legs)
    asks = [leg_ask(l) for l in legs]
    if any(a is None for a in asks):
        return None
    prod = float(np.prod(asks))
    p_fill, src = get_fill_price(d)
    if p_fill is None or not (0 < p_fill < 1) or prod <= 0:
        return None
    ts = d.get("ts_pt") or d.get("placed_at") or d.get("logged_at_pt") or d.get("fill_ts_pt") or ""
    day = str(ts)[:10]
    tickets_t_for = str(d.get("ticker") or d.get("market_ticker") or "")
    # if ts missing, try fills created_time
    if not day or day == "":
        for x in d.get("fills") or []:
            if isinstance(x, dict) and x.get("created_time"):
                day = str(x["created_time"])[:10]; break
    # games
    games = []
    for l in legs:
        g = l.get("game") or l.get("game_key") or l.get("event_ticker") or ""
        if not g:
            t = str(l.get("ticker") or l.get("market_ticker") or "")
            parts = t.split("-")
            if len(parts) >= 2:
                g = parts[1]
        games.append(norm_game(g))
    n_games = len(set(g for g in games if g))
    pair_tot = K * (K - 1) / 2.0
    if pair_tot > 0:
        cnt = Counter(g for g in games if g)
        same_game_pairs = sum(c * (c - 1) / 2.0 for c in cnt.values())
        same_game_pair_share = same_game_pairs / pair_tot
        modal_game_share = max(cnt.values()) / K if cnt else 0.0
        max_game_legs = max(cnt.values()) if cnt else 0
    else:
        same_game_pair_share = modal_game_share = 0.0
        max_game_legs = 0
    # sports
    sports = []
    for l in legs:
        sp = str(l.get("sport") or l.get("league") or "").upper()
        if not sp:
            s = leg_series(l)
            if s.startswith("KXNBA"): sp = "NBA"
            elif s.startswith("KXNHL"): sp = "NHL"
            elif s.startswith("KXNFL"): sp = "NFL"
            elif s.startswith("KXNCAAB"): sp = "NCAAB"
            elif s.startswith("KXNCAAF"): sp = "NCAAF"
        sports.append(sp or "UNK")
    cnts = Counter(sports)
    cross_sport_pairs = pair_tot - sum(c * (c - 1) / 2.0 for c in cnts.values())
    cross_sport_pair_share = cross_sport_pairs / pair_tot if pair_tot > 0 else 0.0
    majority_sport = cnts.most_common(1)[0][0] if cnts else "UNK"
    # teams (same-team share)
    teams = [str(l.get("team") or l.get("player") or "") for l in legs]
    team_cnt = Counter(t for t in teams if t)
    same_team_pair_share = sum(c * (c - 1) / 2.0 for c in team_cnt.values()) / pair_tot if pair_tot > 0 else 0.0
    # series / prop mix
    series = [leg_series(l) for l in legs]
    props = [is_prop_series(s, l) for s, l in zip(series, legs)]
    prop_share = float(np.mean(props)) if K else 0.0
    fams = [prop_family(s, l) for s, l in zip(series, legs)]
    fam_cnt = Counter(fams)
    dom_prop_family = fam_cnt.most_common(1)[0][0] if fam_cnt else "unknown"
    # PROT flag
    prot_legs = sum(1 for s, l in zip(series, legs)
                    if bool(l.get("protected_picks")) or "PROT" in s or "PROT" in str(l.get("ticker", "")))
    prot_any = bool(d.get("protected_picks")) or (prot_legs > 0)
    prot_share = prot_legs / K if K else 0.0
    asks_arr = np.asarray(asks, float)
    y = float(math.log(p_fill / prod))
    return {
        "file": "",
        "ticker": tickets_t_for,
        "day": day,
        "K": K,
        "prod_ask": prod,
        "p_fill": p_fill,
        "price_source": src,
        "y_log_p_fill_over_prod": y,
        "retention": p_fill / prod,
        "fill_multiple": 1.0 / p_fill,
        "prod_multiple": 1.0 / prod,
        "per_leg_ratio": math.exp(y / K),
        "mean_leg_ask": float(asks_arr.mean()),
        "min_leg_ask": float(asks_arr.min()),
        "log_mean_ask": float(math.log(max(asks_arr.mean(), 1e-6))),
        "n_games": n_games,
        "same_game_pair_share": float(same_game_pair_share),
        "modal_game_share": float(modal_game_share),
        "max_game_legs": int(max_game_legs),
        "cross_sport_pair_share": float(cross_sport_pair_share),
        "same_team_pair_share": float(same_team_pair_share),
        "majority_sport": majority_sport,
        "n_sports": len(cnts),
        "prop_share": prop_share,
        "dom_prop_family": dom_prop_family,
        "prot_any": prot_any,
        "prot_leg_share": float(prot_share),
        "paper": parse_bool(d.get("paper")),
        "placed": parse_bool(d.get("placed")),
        "event": d.get("event"),
        "raw_prot_flag": bool(d.get("protected_picks")),
    }


def ols_robust(X, y, clusters=None):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    n, p = X.shape
    XtX_inv = np.linalg.pinv(X.T @ X)
    beta = XtX_inv @ (X.T @ y)
    u = y - X @ beta
    # HC1
    meat = (X * (u ** 2)[:, None]).T @ X
    cov_hc1 = XtX_inv @ meat @ XtX_inv * (n / max(n - p, 1))
    se_hc1 = np.sqrt(np.maximum(np.diag(cov_hc1), 0))
    out = {"beta": beta, "se_hc1": se_hc1, "t_hc1": beta / np.where(se_hc1 > 0, se_hc1, np.nan),
           "p_hc1": 2 * stats.t.sf(np.abs(beta / np.where(se_hc1 > 0, se_hc1, np.nan)), df=max(n - p, 1))}
    if clusters is not None:
        cl = pd.Series(clusters).astype(str).to_numpy()
        uniq = np.unique(cl)
        G = len(uniq)
        meat_g = np.zeros((p, p))
        for g in uniq:
            m = cl == g
            Xg = X[m]; ug = u[m]
            s = Xg.T @ ug
            meat_g += np.outer(s, s)
        adj = G / max(G - 1, 1) * (n - 1) / max(n - p, 1)
        cov_cl = XtX_inv @ meat_g @ XtX_inv * adj
        se_cl = np.sqrt(np.maximum(np.diag(cov_cl), 0))
        out["se_cluster"] = se_cl
        out["t_cluster"] = beta / np.where(se_cl > 0, se_cl, np.nan)
        out["p_cluster"] = 2 * stats.t.sf(np.abs(out["t_cluster"]), df=max(G - 1, 1))
        out["n_clusters"] = G
    ss_res = float(np.sum(u ** 2)); ss_tot = float(np.sum((y - y.mean()) ** 2))
    out["r2"] = 1 - ss_res / ss_tot if ss_tot > 0 else np.nan
    out["n"] = n
    return out


def main():
    log("scanning receipts")
    files = sorted(set(glob.glob(str(REAL_BETS / "*.json")) + glob.glob(str(REAL_BETS / "*/*.json"))))
    rows = []
    drops = Counter()
    all_docs = 0
    seen = set()
    for f in files:
        try:
            d = json.load(open(f))
        except Exception:
            continue
        if not isinstance(d, dict) or not isinstance(d.get("legs"), list) or len(d["legs"]) < 2:
            continue
        all_docs += 1
        r = compute_features(d)
        if r is None:
            drops["missing_price_or_ask"] += 1
            continue
        r["file"] = str(Path(f).relative_to(REAL_BETS))
        # real fill filters: not paper, placed True if present, exclude Nov 28-29
        if r["paper"] is True:
            drops["paper_excluded"] += 1
            continue
        if r["placed"] is False:
            drops["not_placed_excluded"] += 1
            continue
        if r["day"] in EXCL_DATES:
            drops["nov2829_excluded"] += 1
            continue
        if r["day"] < "2026-10-01":
            drops["bad_day"] += 1
            continue
        # dedupe by (ticker, day, round(prod), round(p_fill)) if ticker exists
        sig = (r["ticker"], r["day"], round(r["prod_ask"], 8), round(r["p_fill"], 8), r["K"])
        if r["ticker"] and sig in seen:
            drops["duplicate_fill"] += 1
            continue
        seen.add(sig)
        rows.append(r)
    df = pd.DataFrame(rows)
    log(f"combo docs={all_docs} kept={len(df)} drops={dict(drops)}")
    df = df.sort_values("day").reset_index(drop=True)

    # Outcome map from real_kalshi_combos ticket_result (settled) by ticker
    result_map = {}
    with open(REAL_COMBOS) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            t = r.get("ticker") or r.get("market_ticker")
            tr = r.get("ticket_result")
            if t and tr in ("yes", "no"):
                result_map[str(t)] = 1 if tr == "yes" else 0
    df["settled_result"] = df["ticker"].map(result_map)

    # Features for regression
    df["logK"] = np.log(df["K"])
    df["is_prot"] = df["prot_any"].astype(float)
    df["is_same_game_full"] = (df["modal_game_share"] >= 0.999).astype(float)
    df["is_cross_sport"] = (df["cross_sport_pair_share"] > 0).astype(float)
    df["prop_share"] = df["prop_share"].astype(float)
    # clusters: day (ET date from ts_pt; ts is PT local actually, label day)
    # filter main analysis to real fills through 2026-12-27 (all kept)
    feat_names = ["logK", "same_game_pair_share", "cross_sport_pair_share", "prot_leg_share",
                  "prop_share", "log_mean_ask"]
    # variants: M1 base + PROT boolean
    models = {}
    model_specs = {
        "M1_core": ["logK", "same_game_pair_share", "cross_sport_pair_share", "log_mean_ask"],
        "M2_prot": ["logK", "same_game_pair_share", "cross_sport_pair_share", "log_mean_ask", "is_prot"],
        "M3_full": ["logK", "same_game_pair_share", "cross_sport_pair_share", "log_mean_ask",
                    "is_prot", "prop_share", "same_team_pair_share"],
        "M4_full_modal": ["logK", "modal_game_share", "cross_sport_pair_share", "log_mean_ask",
                          "is_prot", "prop_share", "same_team_pair_share"],
    }
    for name, cols in model_specs.items():
        X = np.column_stack([np.ones(len(df))] + [df[c].to_numpy(float) for c in cols])
        res = ols_robust(X, df["y_log_p_fill_over_prod"].to_numpy(float), clusters=df["day"].to_numpy())
        models[name] = {
            "cols": ["intercept"] + cols,
            "table": [
                {"term": term, "beta": float(res["beta"][i]),
                 "se_hc1": float(res["se_hc1"][i]), "t_hc1": float(res["t_hc1"][i]),
                 "p_hc1": float(res["p_hc1"][i]),
                 "se_cluster_day": float(res["se_cluster"][i]) if "se_cluster" in res else None,
                 "t_cluster_day": float(res["t_cluster"][i]) if "t_cluster" in res else None,
                 "p_cluster_day": float(res["p_cluster"][i]) if "p_cluster" in res else None}
                for i, term in enumerate(["intercept"] + cols)
            ],
            "n": int(res["n"]), "r2": float(res["r2"]),
            "n_clusters_day": int(res.get("n_clusters", 0)),
        }

    # Also regression excluding extreme K>60 or on per-leg ratio to check robustness
    sub_mid = df[df["K"] <= 60].copy()
    Xm = np.column_stack([np.ones(len(sub_mid))] + [sub_mid[c].to_numpy(float) for c in
               ["logK", "same_game_pair_share", "cross_sport_pair_share", "log_mean_ask", "is_prot", "prop_share", "same_team_pair_share"]])
    res_mid = ols_robust(Xm, sub_mid["y_log_p_fill_over_prod"].to_numpy(float), clusters=sub_mid["day"].to_numpy())
    models["M3_sensitivity_Kle60"] = {
        "cols": ["intercept", "logK", "same_game_pair_share", "cross_sport_pair_share",
                 "log_mean_ask", "is_prot", "prop_share", "same_team_pair_share"],
        "table": [
            {"term": term, "beta": float(res_mid["beta"][i]), "se_hc1": float(res_mid["se_hc1"][i]),
             "t_hc1": float(res_mid["t_hc1"][i]), "p_hc1": float(res_mid["p_hc1"][i]),
             "se_cluster_day": float(res_mid["se_cluster"][i]), "p_cluster_day": float(res_mid["p_cluster"][i])}
            for i, term in enumerate(["intercept", "logK", "same_game_pair_share", "cross_sport_pair_share",
                                      "log_mean_ask", "is_prot", "prop_share", "same_team_pair_share"])
        ],
        "n": int(res_mid["n"]), "r2": float(res_mid["r2"]), "n_clusters_day": int(res_mid.get("n_clusters", 0)),
    }

    # stratifications
    def strat(by, col="y_log_p_fill_over_prod"):
        out = []
        if by == "K_bucket":
            bins = [1, 10, 25, 50, 80, 1000]
            labels = ["2-10", "11-25", "26-50", "51-80", "81+"]
            df["_g"] = pd.cut(df["K"], bins=bins, labels=labels)
        elif by == "prot":
            df["_g"] = np.where(df["prot_any"], "PROT", "non-PROT")
        elif by == "same_game":
            df["_g"] = np.where(df["modal_game_share"] >= 0.999, "all_same_game",
                                np.where(df["same_game_pair_share"] >= 0.5, "mostly_same_game", "cross_game"))
        elif by == "sport":
            df["_g"] = df["majority_sport"]
        elif by == "prop_family":
            df["_g"] = df["dom_prop_family"]
        elif by == "prop_share":
            df["_g"] = np.where(df["prop_share"] >= 0.999, "all_props",
                                np.where(df["prop_share"] <= 0.001, "all_game_lines", "mixed"))
        else:
            df["_g"] = "all"
        for g, s in df.groupby("_g", observed=True):
            if len(s) < 5:
                continue
            t = stats.ttest_1samp(s[col], 0.0) if len(s) > 2 else None
            out.append({
                "group": str(g), "n": int(len(s)),
                "mean_K": float(s["K"].mean()), "median_K": float(s["K"].median()),
                "mean_logK": float(s["logK"].mean()),
                "mean_y": float(s[col].mean()), "median_y": float(s[col].median()),
                "mean_retention": float(s["retention"].mean()),
                "median_retention": float(s["retention"].median()),
                "median_per_leg_ratio": float(s["per_leg_ratio"].median()),
                "mean_same_game_pair_share": float(s["same_game_pair_share"].mean()),
                "mean_mean_leg_ask": float(s["mean_leg_ask"].mean()),
                "t_vs_zero": float(t.statistic) if t is not None else None,
                "p_vs_zero": float(t.pvalue) if t is not None else None,
            })
        return out

    strat_tables = {k: strat(k) for k in ["K_bucket", "prot", "same_game", "sport", "prop_family", "prop_share"]}

    # settled outcomes
    s = df[df["settled_result"].notna()].copy()
    settled = {
        "n_settled_matched": int(len(s)),
        "n_hits": int(s["settled_result"].sum()) if len(s) else 0,
        "hit_rate": float(s["settled_result"].mean()) if len(s) else None,
        "mean_p_fill": float(s["p_fill"].mean()) if len(s) else None,
        "median_p_fill": float(s["p_fill"].median()) if len(s) else None,
        "mean_prod_ask": float(s["prod_ask"].mean()) if len(s) else None,
        "mean_y": float(s["y_log_p_fill_over_prod"].mean()) if len(s) else None,
        "note": "Settled result matched from real_kalshi_combos ticket_result; fills are selected long-shot combos so hit rates are 0/low.",
    }

    # by day rolling-ish table
    day_tbl = []
    for d, s0 in df.groupby("day"):
        if len(s0) < 3:
            continue
        day_tbl.append({"day": d, "n": int(len(s0)), "median_K": float(s0["K"].median()),
                        "median_y": float(s0["y_log_p_fill_over_prod"].median()),
                        "mean_prot": float(s0["prot_any"].mean()),
                        "median_retention": float(s0["retention"].median())})

    # Prior FBQ-853 quote-matched panel comparison (from its committed JSON if present)
    prior = {}
    p853 = FR / "fbq853_corr_rfq_haircut_regression_correlation_class.json"
    try:
        pj = json.load(open(p853))
        prior["fbq853_keys"] = list(pj.keys())[:20]
        # try to pull headline regression rows if present
        for k in ["regression", "regression_models", "pooled_regression", "models"]:
            if k in pj:
                prior["fbq853_%s" % k] = pj[k]
                break
    except Exception as e:
        prior["note"] = f"could not parse fbq853 json: {e}"

    out = {
        "study": STEM,
        "generated_utc": pd.Timestamp.utcnow().isoformat(),
        "inputs": {
            "receipt_json_files": len(files),
            "combo_docs": all_docs,
            "fills_kept": int(len(df)),
            "drops": dict(drops),
            "days": int(df["day"].nunique()),
            "day_min": str(df["day"].min()), "day_max": str(df["day"].max()),
            "K_min": int(df["K"].min()), "K_max": int(df["K"].max()),
            "n_prot": int(df["prot_any"].sum()),
        },
        "definitions": {
            "y": "log(p_fill / product(real leg side asks)); >0 means fill price above the product of single-leg real asks (correlation drag paid by the bettor)",
            "retention": "p_fill / product(real leg asks) = exp(y); <1 means payout multiple is below the independent product multiple",
            "per_leg_ratio": "exp(y / K): geometric mean per-leg correlation multiplier",
            "prot": "receipt protected_picks or any leg protected_picks / series containing PROT",
            "same_game_pair_share": "share of all leg pairs from the same normalized game",
        },
        "regressions": models,
        "stratifications": strat_tables,
        "by_day": day_tbl,
        "settled_outcomes": settled,
        "prior_fbq853_probe": prior,
        "caveats": [
            "Fills come from real receipts / real_kalshi_combos; not random RFQ requests (selected by strategy/target multiple), so coefficients describe the booked fill mix, not a causal pricing rule.",
            "Leg asks are recorded side-specific real asks at quote time from receipts; synthetic translated_main_fair rows are not used.",
            "p_fill is the real fill or ticket yes-price; fees are excluded from the numerator (use all-in fee separately for ROI work).",
            "Very high-K tickets (K>60) dominate raw log ratios; K<=60 sensitivity is reported.",
            "Descriptive research only; no EDGE/ROI claim, no maker-ROI claim.",
        ],
    }
    dump_json(out, OUT_JSON)

    md = [f"# Target 2 — Kalshi RFQ Correlation-Haircut Model\n",
          f"Generated {out['generated_utc']}. Research only; read-only inputs (receipts + real_kalshi_combos).\n",
          "**Definition:** `y = log(p_fill / product(real leg side asks))`. Positive y = the fill price is above the product of real single-leg asks (the RFQ buyer pays a correlation drag / payout haircut relative to independent legs). `retention = exp(y)`; `<1` means the booked payout multiple is below the independent product multiple.\n",
          "## Sample\n",
          summary_table([out["inputs"]]),
          "## Pooled regressions (robust SE; day-cluster SE where dates cluster)\n"]
    for mname, m in models.items():
        md.append(f"### {mname} (n={m['n']}, R²={m['r2']:.3f}, day clusters={m['n_clusters_day']})\n")
        md.append(summary_table(m["table"]))
    md.append("## Stratified haircut by leg count, correlation type, PROT, sport and prop mix\n")
    for k2, tbl in strat_tables.items():
        md.append(f"### By {k2}\n")
        md.append(summary_table(tbl))
    md.append("## By day\n")
    md.append(summary_table(day_tbl))
    md.append("## Settled outcomes\n")
    md.append(summary_table([settled]))
    md.append("## Caveats\n")
    md.append("\n".join(f"- {c}" for c in out["caveats"]) + "\n")
    OUT_MD.write_text("\n".join(md))
    log(f"wrote {OUT_JSON.name}, {OUT_MD.name}")


if __name__ == "__main__":
    main()
