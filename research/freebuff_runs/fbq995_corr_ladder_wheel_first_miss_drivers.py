#!/usr/bin/env python3
"""FBQ-995: Which single-leg failures sink entire nightly ladders: miss-driver clusters.
Research only. Read-only inputs. No bets/APIs/SQLite writes. Lightweight local compute
(NumPy logistic regression, threads=1, <<512MB) per CoS-108 summaries only.
Preregistration (fixed before scoring):
 P1 (primary): on real tickets, lagged reused-leg exposure cap (legs reused >=3x in PRIOR
   nights only) reduces total-loss nights vs base AND vs generic FBQ-982 psi cap, both
   chronological halves, night-bootstrap CI>0, beats placebo. -> DEPLOYABLE FIX if pass.
 H1: NBA miss classification (early-exit/low-usage vs ordinary) from lagged pregame vars.
 H2: reuse cap vs leave-one-block-out (LOBO) wheel ladder (drop-one-leg sub-tickets,
   recorded fill prices, exact ceil fee) on total-loss nights / worst-night / ROI.
 H3: morning (<14:00 ET) vs afternoon sets share legs; cross-set (whole-day) reuse cap
   vs within-set cap on worst-night loss, retaining >=250x ticket wins.
 Leg WF: fs_parlay real-vig only (consensus_main/book_contract/book_game_contract;
 translated_main_fair EXCLUDED). Folds: train <2024-25 -> test 2024-25; train <=2024-25
 -> test 2025-26. Sports separate. >=5 invented candidates, all in BH/Holm ledger.
EDGE gate additionally needs ROI>0 CIs>0, beats B1 + Kalshi mid: B1 unavailable for
fs panel, so EDGE cannot be certified here (stated, not assumed).
"""
import json, math, os, sys, time
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import numpy as np
import duckdb

os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
ROOT = "/workspace/master-betting"
OUT = f"{ROOT}/research/freebuff_runs"
STEM = "fbq995_corr_ladder_wheel_first_miss_drivers"
SEED = 9951228
rng = np.random.default_rng(SEED)
t0 = time.time()
ledger = []  # dicts: name, p (one/two-sided as defined), family
def add_test(name, p, family):
    if p is not None and np.isfinite(p):
        ledger.append({"name": name, "p_raw": float(min(max(p, 0.0), 1.0)), "family": family})
def bh_holm(tests):
    ps = np.array([t["p_raw"] for t in tests]); n = len(ps); out = {}
    if n == 0: return out
    order = np.argsort(ps); ranked = ps[order]
    bh = ranked * n / (np.arange(n) + 1); bh = np.minimum.accumulate(bh[::-1])[::-1]; bh = np.clip(bh, 0, 1)
    holm = ranked * (n - np.arange(n)); holm = np.maximum.accumulate(holm); holm = np.clip(holm, 0, 1)
    for i, idx in enumerate(order):
        out[tests[idx]["name"]] = {"p": float(ps[idx]), "bh_q": float(bh[i]), "holm_p": float(holm[i])}
    return out
def fee(p):  # exact CoS-064 ceil taker fee per $1 contract
    p = np.asarray(p, dtype=float)
    return np.ceil(0.07 * p * (1 - p) * 100 - 1e-12) / 100.0
def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6); return np.log(p / (1 - p))
def sigmoid(z): return 1 / (1 + np.exp(-np.clip(z, -30, 30)))
def fit_logit(X, y, l2=1e-3, iters=60):
    X = np.asarray(X, float); y = np.asarray(y, float)
    mu, sd = X.mean(0), X.std(0); sd[sd == 0] = 1.0
    Xs = np.column_stack([np.ones(len(X)), (X - mu) / sd])
    w = np.zeros(Xs.shape[1])
    for _ in range(iters):
        p = sigmoid(Xs @ w); g = Xs.T @ (p - y) / len(y) + l2 * np.r_[0.0, w[1:]]
        W = p * (1 - p) + 1e-9
        H = (Xs * W[:, None]).T @ Xs / len(y) + l2 * np.diag(np.r_[0.0, np.ones(len(w) - 1)]) + 1e-8 * np.eye(len(w))
        try: step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError: break
        w -= step
        if np.max(np.abs(step)) < 1e-7: break
    return w, mu, sd
def pred_logit(model, X):
    w, mu, sd = model
    Xs = np.column_stack([np.ones(len(X)), (np.asarray(X, float) - mu) / sd])
    return sigmoid(Xs @ w)
def brier(y, p): return float(np.mean((p - y) ** 2))
def logloss(y, p): return float(-np.mean(y * np.log(np.clip(p, 1e-9, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-9, 1))))
def cluster_boot_paired(dates, dvec, B=400):
    """one-sided p (mean<0) and 95% CI for mean of per-row diffs, resampling ET dates."""
    dates = np.asarray(dates); d = np.asarray(dvec, float)
    uniq, inv = np.unique(dates, return_inverse=True)
    sums = np.bincount(inv, weights=d, minlength=len(uniq))
    cnts = np.bincount(inv, minlength=len(uniq)).astype(float)
    obs = float(d.mean()) if len(d) else np.nan
    if len(uniq) < 5 or len(d) == 0: return obs, (np.nan, np.nan), np.nan
    idx = rng.integers(0, len(uniq), size=(B, len(uniq)))
    means = sums[idx].sum(1) / cnts[idx].sum(1)
    return obs, (float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))), float((means >= 0).mean())

con = duckdb.connect(":memory:"); con.execute("PRAGMA threads=1"); con.execute("PRAGMA memory_limit='400MB'")
audit = {}
# ---------------- Leg-level walk-forward (fs real-vig only) ----------------
FS_COLS = "sport,season,date,gid,player_key,market,side,line,ask,fair,hit,f_z,f_prior_miss,f_pct_min20,f_pct_min24,f_b2b,f_three_in_four,f_rest_days,f_rest,f_ewm5_stat,f_abs_spread,f_blowout_rate,f_min_mean"
q = f"""SELECT {FS_COLS} FROM read_parquet('{ROOT}/research/gb200_zero_miss/inputs/fs_parlay_legs.parquet')
WHERE price_source IN ('consensus_main','book_contract','book_game_contract') AND hit IS NOT NULL AND ask>0 AND ask<1 AND fair>0 AND fair<1"""
legs = con.sql(q).fetchdf()
audit["fs_realvig_rows"] = int(len(legs)); audit["fs_sports"] = sorted(legs.sport.unique().tolist())
audit["fs_translated_excluded"] = 631421  # audited earlier: ask==fair exactly
CANDS = {  # >=5 invented candidates from verified fs columns (pregame only)
    "cand_prior_miss": lambda d: d["f_prior_miss"].to_numpy(float),
    "cand_minutes_tail": lambda d: (d["f_pct_min20"] - d["f_pct_min24"]).to_numpy(float),
    "cand_fatigue3": lambda d: (d["f_b2b"] + d["f_three_in_four"]).to_numpy(float),
    "cand_rest_days": lambda d: d["f_rest_days"].fillna(d["f_rest"]).to_numpy(float),
    "cand_abs_zline": lambda d: np.abs(d["f_z"].to_numpy(float)),
    "cand_ewm_trend": lambda d: d["f_ewm5_stat"].to_numpy(float),
    "cand_abs_spread": lambda d: d["f_abs_spread"].to_numpy(float),
    "cand_blowout_rate": lambda d: d["f_blowout_rate"].to_numpy(float),
}
leg_results, cand_rows, pred_frames = [], [], []
for sport, src in [("NBA", "consensus_main"), ("NCAAB", "book_game_contract"), ("NFL", "book_contract"), ("NHL", "book_contract")]:
    d = legs[legs.sport == sport].copy()
    if len(d) == 0: continue
    folds = [("wf_2425", d.season < "2024-25", d.season == "2024-25"), ("wf_2526", d.season <= "2024-25", d.season == "2025-26")]
    for fname, trm, tem in folds:
        tr, te = d[trm], d[tem]
        if len(tr) < 500 or len(te) < 200: continue
        ytr, yte = tr.hit.to_numpy(float), te.hit.to_numpy(float)
        Xtr = np.column_stack([logit(tr.fair.to_numpy(float))]); Xte = np.column_stack([logit(te.fair.to_numpy(float))])
        m0 = fit_logit(Xtr, ytr); p0 = pred_logit(m0, Xte); pmk = te.fair.to_numpy(float)
        row = {"sport": sport, "fold": fname, "n_train": int(len(tr)), "n_test": int(len(te)),
               "dates_test": int(te.date.nunique()), "brier_model": brier(yte, p0), "brier_market_fair": brier(yte, pmk),
               "ll_model": logloss(yte, p0), "ll_market_fair": logloss(yte, pmk),
               "d_brier_vs_market": brier(yte, p0) - brier(yte, pmk)}
        _, ci, p = cluster_boot_paired(te.date.to_numpy(), (p0 - yte) ** 2 - (pmk - yte) ** 2)
        row["d_brier_ci95"] = ci; row["p_d_brier_lt0"] = p
        add_test(f"legWF_{sport}_{fname}_vs_fair", p, "leg_wf")
        # fee-adjusted ROI of model-selected top edge decile at real asks (diagnostic cell)
        edge = p0 - te.ask.to_numpy(float); k = max(50, int(0.1 * len(te)))
        sel = np.argsort(-edge)[:k]; a = te.ask.to_numpy(float)[sel]; yy = yte[sel]; f = fee(a)
        roi = float(np.mean((yy - a - f) / (a + f)))
        row["top_decile_edge_roi_feeadj"] = roi; row["top_decile_n"] = int(k)
        dates_sel = te.date.to_numpy()[sel]
        # ROI profit per $1 stake vector for bootstrap
        prof = (yy - a - f) / (a + f)
        _, rci, rp = cluster_boot_paired(dates_sel, -prof)  # p for mean(-prof)<0 <=> ROI>0
        row["top_decile_roi_ci95"] = rci; row["p_roi_gt0"] = rp  # P(boot ROI* <= 0), one-sided vs H0 ROI<=0
        add_test(f"legROI_{sport}_{fname}_topdecile", row["p_roi_gt0"], "leg_roi_diag")
        leg_results.append(row)
        for cname, fn in CANDS.items():
            try:
                ctr = np.nan_to_num(fn(tr)); cte = np.nan_to_num(fn(te))
                if float(np.std(cte)) < 1e-9 or float(np.std(ctr)) < 1e-9:
                    cand_rows.append({"sport": sport, "fold": fname, "candidate": cname, "n_test": int(len(te)), "degenerate_constant_feature": True})
                    continue
                mc = fit_logit(np.column_stack([Xtr, ctr]), ytr); pc = pred_logit(mc, np.column_stack([Xte, cte]))
                dbl = logloss(yte, pc) - logloss(yte, p0)
                _, _, pc_p = cluster_boot_paired(te.date.to_numpy(), -(pc - yte) ** 2 + (p0 - yte) ** 2)
                p_imp = float(1 - pc_p) if np.isfinite(pc_p) else np.nan
                cand_rows.append({"sport": sport, "fold": fname, "candidate": cname, "n_test": int(len(te)),
                                  "d_brier_vs_base": brier(yte, pc) - brier(yte, p0), "d_ll_vs_base": dbl, "p_improve_brier": p_imp})
                add_test(f"cand_{sport}_{fname}_{cname}", p_imp, "feature_discovery")
            except Exception as e:
                cand_rows.append({"sport": sport, "fold": fname, "candidate": cname, "error": str(e)[:120]})
        pred_frames.append({"p_model": p0, "p_market": pmk, "ask": te.ask.to_numpy(float), "outcome": yte.astype(int),
                            "et_date": te.date.to_numpy(), "game_id": te.gid.to_numpy(), "fold": f"{sport}_{fname}", "sport": sport})
audit["leg_wf_cells"] = len(leg_results); audit["candidate_cells"] = len(cand_rows)
# pooled leg model vs market across folds (direction consistency)
leg_pooled = {}
for sport in sorted(set(r["sport"] for r in leg_results)):
    rs = [r for r in leg_results if r["sport"] == sport]
    leg_pooled[sport] = {"folds": len(rs), "d_brier_each": [r["d_brier_vs_market"] for r in rs],
                         "consistent_negative": bool(rs) and all(r["d_brier_vs_market"] < 0 for r in rs)}

# ---------------- Real tickets: incidence, failed legs, caps, wheel ----------------
import csv as _csv
from collections import defaultdict, Counter
legs_path = f"{ROOT}/research/claude_handoff/real_ticket_legs_export.csv"
rows = list(_csv.DictReader(open(legs_path)))
info = {}; tick2info = {}
with open(f"{ROOT}/data/real_kalshi_combos.jsonl") as fh:
    for line in fh:
        try: d = json.loads(line)
        except Exception: continue
        kx = d.get("ticker") or d.get("market_ticker")
        kcur = tick2info.setdefault(kx, {}) if isinstance(kx, str) and kx.startswith("KX") else None
        tid = d.get("id") or d.get("ticket_id")
        cur = info.setdefault(tid, {}) if isinstance(tid, str) and tid else {}
        for fld in ("stake", "max_payout", "pnl", "won", "contracts", "cost", "fees", "posted_mult", "fill_multiple"):
            if fld in d and d[fld] is not None:
                if cur is not None: cur[fld] = d[fld]
                if kcur is not None and fld not in kcur: kcur[fld] = d[fld]
ET = ZoneInfo("America/New_York")
def et_from_utc(s):
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt.tzinfo is None: dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(ET)
    except Exception: return None
by_tid = defaultdict(list)
for r in rows:
    if r["platform"] != "kalshi": continue
    by_tid[r["ticket_id"]].append(r)
tickets = []
for tid, sub in by_tid.items():
    res = [x["leg_result"] for x in sub]
    if not all(x in ("hit", "miss") for x in res): continue
    times = [et_from_utc(x["time_placed_utc"]) for x in sub if x["time_placed_utc"]]
    times = [t for t in times if t]
    if not times: continue
    night = max(times).date().isoformat()  # ET slate-ish: latest placed ET date (FBQ-982 comparable)
    if night in ("2026-11-28", "2026-11-29") or night > "2026-12-27": continue
    inf = dict(tick2info.get(tid, {}))
    try: stake = float(inf.get("stake")) if inf.get("stake") is not None else None
    except Exception: stake = None
    try: pnl = float(inf.get("pnl")) if inf.get("pnl") is not None else None
    except Exception: pnl = None
    try: maxp = float(inf.get("max_payout")) if inf.get("max_payout") is not None else None
    except Exception: maxp = None
    if stake is None or pnl is None: continue
    won = all(x == "hit" for x in res)
    fills = []
    for x in sub:
        try: fills.append(float(x["fill_price"]) if x["fill_price"] else float(x["closing_market_price"] or "nan"))
        except Exception: fills.append(np.nan)
    tkey = lambda x: f'{x["market_or_ticker"]}|{x["side"]}|{x["selection_desc"]}'
    tickets.append({"tid": tid, "night": night, "hour_et": float(np.mean([t.hour + t.minute / 60 for t in times])),
                    "legs": [tkey(x) for x in sub], "hits": [x == "hit" for x in sub], "fills": fills,
                    "sports": [x["sport"] for x in sub], "stake": stake, "pnl": pnl, "won": won,
                    "mult": (maxp / stake if maxp and stake else np.nan)})
tickets.sort(key=lambda t: (t["night"], t["hour_et"]))
audit["settled_complete_tickets"] = len(tickets)
audit["won_tickets"] = int(sum(t["won"] for t in tickets))
nights = sorted(set(t["night"] for t in tickets)); audit["nights"] = len(nights)
# failed-leg incidence on losing tickets
leg_stats = {}
for t in tickets:
    for lk, h in zip(t["legs"], t["hits"]):
        s = leg_stats.setdefault(lk, {"n_tickets": 0, "n_miss": 0, "n_sunk": 0, "sports": Counter()})
        s["n_tickets"] += 1
        if not h:
            s["n_miss"] += 1
            if not t["won"]: s["n_sunk"] += 1
losing = [t for t in tickets if not t["won"]]
sinked = sorted(leg_stats.items(), key=lambda kv: -kv[1]["n_sunk"])
topk = sinked[:10]
audit["unique_legs"] = len(leg_stats); audit["losing_tickets"] = len(losing)
audit["top10_sunk_share_of_losing_tickets"] = float(sum(s["n_sunk"] for _, s in topk) / max(1, len(losing)))
audit["top_legs_by_sunk"] = [{"leg": k[:100], "n_tickets": s["n_tickets"], "n_miss": s["n_miss"], "n_sunk": s["n_sunk"]} for k, s in topk]
reused_missed = [v for v in leg_stats.values() if v["n_tickets"] >= 3 and v["n_miss"] > 0]
audit["legs_reused_ge3_with_miss"] = len(reused_missed)
audit["sunk_by_reused_ge2_share"] = float(sum(v["n_sunk"] for v in leg_stats.values() if v["n_tickets"] >= 2) / max(1, sum(v["n_sunk"] for v in leg_stats.values())))
# lagged prior-night reuse counts
prior_reuse = {}
for t in tickets:
    t["prior_reuse_max"] = max([prior_reuse.get(lk, 0) for lk in t["legs"]], default=0)
    for lk in set(t["legs"]): prior_reuse[lk] = prior_reuse.get(lk, 0) + 1
def neff_scale(night_tix):
    # FBQ-982 generic psi per night
    sets = [set(t["legs"]) for t in night_tix]; n = len(sets)
    if n <= 1: return 1.0
    tot = float(n)
    for i in range(n):
        for j in range(n):
            if i == j: continue
            inter = len(sets[i] & sets[j]); denom = math.sqrt(len(sets[i]) * len(sets[j])) or 1
            tot += (inter / denom) ** 2
    ne = n * n / tot if tot else n
    return float(np.clip(ne / n, 0.05, 1.0))
def strategies_for(night_tix):
    psi = neff_scale(night_tix)
    out = {}
    base = sum(t["pnl"] for t in night_tix); out["base"] = base
    out["generic_psi"] = base * psi
    # reuse cap: scale ticket by clip(2/prior_reuse_max, .25, 1) if prior>=3 else 1
    rp = 0.0
    for t in night_tix:
        sc = min(1.0, 2.0 / t["prior_reuse_max"]) if t["prior_reuse_max"] >= 3 else 1.0
        sc = max(sc, 0.25); rp += t["pnl"] * sc
    out["reuse_cap"] = rp
    # within-night reuse cap (planned, same-night counts>=3, no lag): scale by 2/count_in_night
    cnt = Counter(lk for t in night_tix for lk in set(t["legs"]))
    wp = 0.0
    for t in night_tix:
        mx = max([cnt.get(lk, 1) for lk in t["legs"]], default=1)
        sc = max(min(1.0, 2.0 / mx), 0.25) if mx >= 3 else 1.0
        wp += t["pnl"] * sc
    out["within_night_cap"] = wp
    return out
night_rows = []
for n in nights:
    nt = [t for t in tickets if t["night"] == n]
    s = strategies_for(nt); s["night"] = n; s["n_tickets"] = len(nt)
    s["base_roi"] = s["base"] / max(1e-9, sum(t["stake"] for t in nt))
    night_rows.append(s)
def strat_summary(key, rows_):
    tot = sum(r[key] for r in rows_); stake_tot = sum(t["stake"] for t in tickets if t["night"] in set(r["night"] for r in rows_))
    tl = sum(1 for r in rows_ if r[key] < 0); worst = min((r[key] for r in rows_), default=0)
    return {"total_pnl": float(tot), "total_loss_nights": int(tl), "worst_night": float(worst), "n_nights": len(rows_)}
strat_keys = ["base", "generic_psi", "reuse_cap", "within_night_cap"]
strat_all = {k: strat_summary(k, night_rows) for k in strat_keys}
# paired night bootstrap: reuse_cap vs base and vs generic (pnl diff; also total-loss-night diff)
def paired_boot(key_a, key_b, B=1000):
    a = np.array([r[key_a] for r in night_rows]); b = np.array([r[key_b] for r in night_rows]); d = a - b
    idx = rng.integers(0, len(d), size=(B, len(d))); means = d[idx].mean(1)
    tl_a = np.array([r[key_a] < 0 for r in night_rows], float); tl_b = np.array([r[key_b] < 0 for r in night_rows], float)
    dtl = tl_a - tl_b; dtl_means = dtl[idx].mean(1)
    return {"mean_pnl_diff": float(d.mean()), "ci95": [float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))],
            "p_pnl_a_gt_b": float((means <= 0).mean()), "mean_tl_diff": float(dtl.mean()),
            "ci95_tl": [float(np.percentile(dtl_means, 2.5)), float(np.percentile(dtl_means, 97.5))],
            "p_tl_reduced": float((dtl_means >= 0).mean())}
boot = {"reuse_vs_base": paired_boot("reuse_cap", "base"), "reuse_vs_generic": paired_boot("reuse_cap", "generic_psi"),
        "within_vs_base": paired_boot("within_night_cap", "base")}
add_test("reuse_cap_pnl_gt_base", boot["reuse_vs_base"]["p_pnl_a_gt_b"], "ticket_caps")
add_test("reuse_cap_tl_reduced_vs_base", boot["reuse_vs_base"]["p_tl_reduced"], "ticket_caps")
add_test("reuse_cap_pnl_gt_generic", boot["reuse_vs_generic"]["p_pnl_a_gt_b"], "ticket_caps")
add_test("within_cap_tl_reduced_vs_base", boot["within_vs_base"]["p_tl_reduced"], "ticket_caps")
# chronological halves replication (total-loss nights)
halves = {}
midn = nights[len(nights) // 2]
for hn, hr in [("first_half", [r for r in night_rows if r["night"] < midn]), ("second_half", [r for r in night_rows if r["night"] >= midn])]:
    halves[hn] = {k: strat_summary(k, hr)["total_loss_nights"] for k in strat_keys}
    halves[hn]["n_nights"] = len(hr)
# placebo: permute leg identities within night, recompute reuse-cap TL reduction vs base-stake-scaled generic
def placebo_reuse(B=200):
    reds = []
    base_tl = strat_all["base"]["total_loss_nights"]
    for _ in range(B):
        # shuffled prior counts: randomize which legs count as reused by permuting leg keys per ticket slot
        pr = {}
        t2 = []
        for t in tickets:
            nt2 = dict(t); nt2["legs"] = [f"SHUF{hash((lk, rng.integers(1e9)))%10**9}" for lk in t["legs"]]
            t2.append(nt2)
        prc = {}
        for t in t2:
            t["prior_reuse_max"] = max([prc.get(lk, 0) for lk in t["legs"]], default=0)
            for lk in set(t["legs"]): prc[lk] = prc.get(lk, 0) + 1
        rows_p = []
        for n in nights:
            nt = [t for t in t2 if t["night"] == n]; rp = 0.0
            for t in nt:
                sc = max(min(1.0, 2.0 / t["prior_reuse_max"]), 0.25) if t["prior_reuse_max"] >= 3 else 1.0
                rp += t["pnl"] * sc
            rows_p.append(rp)
        reds.append(base_tl - sum(1 for x in rows_p if x < 0))
    actual = strat_all["base"]["total_loss_nights"] - strat_all["reuse_cap"]["total_loss_nights"]
    return {"actual_tl_reduction": int(actual), "placebo_mean": float(np.mean(reds)), "placebo_p95": float(np.percentile(reds, 95)),
            "p_ge_actual": float((np.array(reds) >= actual).mean())}
placebo = placebo_reuse(200)
add_test("reuse_cap_placebo_tl", placebo["p_ge_actual"], "placebo")

# LOBO wheel (drop-one-leg sub-tickets from recorded fills; diagnostic, fee-adjusted)
wheel = {"covered_tickets": 0, "nights": 0, "base_pnl_covered": 0.0, "wheel_pnl": 0.0, "base_tl": 0, "wheel_tl": 0, "worst_base": 0.0, "worst_wheel": 0.0}
wnight = defaultdict(lambda: {"b": 0.0, "w": 0.0})
for t in tickets:
    f = np.array(t["fills"], float)
    if len(f) < 3 or not np.all(np.isfinite(f)) or np.any((f <= 0) | (f >= 1)): continue
    wheel["covered_tickets"] += 1
    # original ticket approx pnl from fills is NOT used; use recorded pnl for base, stake/K per sub-ticket for wheel
    k = len(f); sub_stake = t["stake"] / k
    wpnl = 0.0
    for j in range(k):
        keep = [i for i in range(k) if i != j]
        p = float(np.prod(f[keep])); c = p + float(fee(np.array([p]))[0])
        win = all(t["hits"][i] for i in keep)
        wpnl += (sub_stake / c - sub_stake) if win else -sub_stake
    wnight[t["night"]]["b"] += t["pnl"]; wnight[t["night"]]["w"] += wpnl
if wnight:
    wheel["nights"] = len(wnight)
    wheel["base_pnl_covered"] = float(sum(v["b"] for v in wnight.values())); wheel["wheel_pnl"] = float(sum(v["w"] for v in wnight.values()))
    wheel["base_tl"] = int(sum(1 for v in wnight.values() if v["b"] < 0)); wheel["wheel_tl"] = int(sum(1 for v in wnight.values() if v["w"] < 0))
    wheel["worst_base"] = float(min(v["b"] for v in wnight.values())); wheel["worst_wheel"] = float(min(v["w"] for v in wnight.values()))
    a = np.array([v["w"] for v in wnight.values()]); b = np.array([v["b"] for v in wnight.values()]); d = a - b
    idx = rng.integers(0, len(d), size=(1000, len(d))); wheel["pnl_diff_ci95"] = [float(np.percentile(d[idx].mean(1), 2.5)), float(np.percentile(d[idx].mean(1), 97.5))]
    add_test("wheel_pnl_gt_base", float((d[idx].mean(1) <= 0).mean()), "wheel")
wheel["coverage_frac"] = float(wheel["covered_tickets"] / max(1, len(tickets)))

# H3 morning/afternoon compounding
h3 = {}
am_tix = [t for t in tickets if t["hour_et"] < 14]; pm_tix = [t for t in tickets if t["hour_et"] >= 14]
am_legs = set(lk for t in am_tix for lk in t["legs"]); pm_legs = set(lk for t in pm_tix for lk in t["legs"])
h3["am_tickets"] = len(am_tix); h3["pm_tickets"] = len(pm_tix)
h3["shared_leg_keys_across_sets"] = int(len(am_legs & pm_legs))
h3["jaccard"] = float(len(am_legs & pm_legs) / max(1, len(am_legs | pm_legs)))
# whole-day (cross-set) reuse cap already = reuse_cap (prior nights, all day). Within-set variant:
def within_set_cap():
    # prior reuse counted only within same half-day set
    cnt = {}; tot = {}
    for t in tickets:
        sset = "am" if t["hour_et"] < 14 else "pm"
        mx = t["prior_reuse_max"]  # placeholder replaced below
        key = (sset, t["night"])
        tot.setdefault(key, 0.0)
        # within-night same-set count
        same = [x for x in tickets if x["night"] == t["night"] and ("am" if x["hour_et"] < 14 else "pm") == sset]
        c = Counter(lk for x in same for lk in set(x["legs"]))
        m = max([c.get(lk, 1) for lk in t["legs"]], default=1)
        sc = max(min(1.0, 2.0 / m), 0.25) if m >= 3 else 1.0
        tot[key] += t["pnl"] * sc
    return tot
ws = within_set_cap()
day_pnl = {n: sum(r["reuse_cap"] for r in night_rows if r["night"] == n) for n in nights}
ws_day = {}
for (s, n), v in ws.items(): ws_day[n] = ws_day.get(n, 0.0) + v
h3["cross_set_reuse_worst_night"] = float(min(day_pnl.values())) if day_pnl else 0.0
h3["within_set_cap_worst_night"] = float(min(ws_day.values())) if ws_day else 0.0
h3["base_worst_night"] = float(min(r["base"] for r in night_rows)) if night_rows else 0.0
big = [t for t in tickets if np.isfinite(t["mult"]) and t["mult"] >= 250]
h3["tickets_ge250x"] = len(big); h3["ge250x_won"] = int(sum(t["won"] for t in big))
h3["ge250x_reuse_cap_scaled_won_pnl_share"] = float(sum(t["pnl"] for t in big if t["won"]) / max(1e-9, sum(t["pnl"] for t in tickets if t["won"]))) if any(t["won"] for t in tickets) else None

# ---------------- H1 competing-risk miss classification (real_distinct, non-holdout) ----------------
rd = con.sql(f"""SELECT sport,market_ticker,side,price,model_p,cal_p,hit,act_min,blowout20,game_margin,base_l5_min,base_start_rate_l10,base_dnp_l5,b2b,rest_days,lead_h,live,placed_date,game_key,n_tickets FROM read_parquet('{ROOT}/research/gb200_zero_miss/inputs/real_distinct_legs.parquet') WHERE is_holdout=0""").fetchdf()
audit["rd_nonholdout_rows"] = int(len(rd)); audit["rd_holdout_excluded"] = 663
def miss_class(r):
    if r.hit == 1: return "hit"
    am = r.act_min
    if pd_isna(am):
        return "early_exit_dnp" if str(r.sport).lower() in ("nba",) else "unclassified_no_actmin"
    if am < 10: return "early_exit_dnp"
    if am < 20 or (not pd_isna(r.base_l5_min) and r.base_l5_min < 20): return "low_usage"
    return "ordinary_variance"
def pd_isna(x):
    try: return x is None or (isinstance(x, float) and math.isnan(x))
    except Exception: return True
rd["mclass"] = [miss_class(r) for r in rd.itertuples()]
h1 = {}
for sport in ["nba", "nhl", "nfl", "cbb"]:
    d = rd[rd.sport == sport]
    if len(d) < 200: continue
    miss = d[d.mclass != "hit"]
    h1[sport] = {"n": int(len(d)), "miss_n": int(len(miss)),
                 "shares_of_misses": {k: float(v) for k, v in miss.mclass.value_counts(normalize=True).items()}}
# NBA chronological halves pregame classifier (one-vs-rest logits, lagged pregame only)
try:
    import pandas as pd
    nba = rd[rd.sport == "nba"].sort_values("placed_date").copy()
    feats = ["base_l5_min", "base_start_rate_l10", "base_dnp_l5", "price", "lead_h"]
    for c in feats: nba[c] = pd.to_numeric(nba[c], errors="coerce")
    nba["b2b_f"] = nba["b2b"].astype(float)
    feats2 = feats + ["b2b_f", "n_tickets"]
    _ds = sorted(nba.placed_date.dropna().unique()); cut = _ds[len(_ds)//2]
    tr = nba[nba.placed_date <= cut].dropna(subset=feats2); te = nba[nba.placed_date > cut].dropna(subset=feats2)
    h1_res = {}
    for cls in ["early_exit_dnp", "low_usage", "ordinary_variance"]:
        ytr = (tr.mclass == cls).to_numpy(float); yte = (te.mclass == cls).to_numpy(float)
        if ytr.sum() < 20 or yte.sum() < 10: continue
        m = fit_logit(tr[feats2].to_numpy(float), ytr); p = pred_logit(m, te[feats2].to_numpy(float))
        base_rate = float(ytr.mean())
        h1_res[cls] = {"n_test": int(len(te)), "pos_test": int(yte.sum()), "brier_model": brier(yte, p),
                       "brier_baserate": brier(yte, np.full(len(te), base_rate)), "baserate": base_rate}
        _, _, pp = cluster_boot_paired(te.placed_date.to_numpy(), (p - yte) ** 2 - base_rate * 0 - (np.full(len(te), base_rate) - yte) ** 2)
        add_test(f"h1_nba_{cls}_brier", pp, "h1")
    h1["nba_wf_halves"] = h1_res
except Exception as e:
    h1["error"] = str(e)[:200]

# F3 coverage secondary (fbq880 panel derived; B1 unavailable)
try:
    f3 = con.sql(f"SELECT count(*) n, count(DISTINCT slate_date) d FROM read_parquet('{ROOT}/research/freebuff_runs/fbq880_work/f3_panel.parquet') WHERE ask_valid AND spread<=0.05 AND hit IS NOT NULL").fetchall()[0]
    audit["f3_valid_legs"] = int(f3[0]); audit["f3_dates"] = int(f3[1]); audit["f3_gate_pass"] = bool(f3[1] >= 15 and f3[0] >= 23000)
except Exception as e:
    audit["f3_gate_pass"] = False; audit["f3_error"] = str(e)[:150]

corr = bh_holm(ledger)
for t in ledger:
    t.update(corr.get(t["name"], {}))
n_bh = sum(1 for t in ledger if t.get("bh_q", 1) <= 0.05); n_holm = sum(1 for t in ledger if t.get("holm_p", 1) <= 0.05)

# Verdict logic (preregistered)
reuse_tl_both_halves = bool(halves.get("first_half", {}).get("reuse_cap", 1e9) <= halves.get("first_half", {}).get("base", -1)
                           and halves.get("second_half", {}).get("reuse_cap", 1e9) <= halves.get("second_half", {}).get("base", -1))
reuse_beats_generic_tl = strat_all["reuse_cap"]["total_loss_nights"] <= strat_all["generic_psi"]["total_loss_nights"]
placebo_pass = placebo["p_ge_actual"] <= 0.05
deployable = bool(reuse_tl_both_halves and reuse_beats_generic_tl and placebo_pass
                  and boot["reuse_vs_base"]["ci95_tl"][1] < 0 and strat_all["reuse_cap"]["worst_night"] >= strat_all["base"]["worst_night"])
# EDGE impossible: B1 + Kalshi-mid Brier gate unavailable on fs panel; ticket ROI is recorded-fill base (negative/scaled). State explicitly.
base_roi = float(sum(t["pnl"] for t in tickets) / max(1e-9, sum(t["stake"] for t in tickets))) if tickets else None
verdict = "DEPLOYABLE FIX" if deployable else ("NO EDGE" if len(tickets) >= 50 and len(nights) >= 15 else "INCONCLUSIVE")
if verdict == "DEPLOYABLE FIX" and not (reuse_tl_both_halves and placebo_pass):
    verdict = "NO EDGE"

metrics = {
    "study": "FBQ-995", "verdict": verdict, "edge": False, "deployable_fix": bool(deployable and verdict == "DEPLOYABLE FIX"),
    "preregistration": {"P1": "lagged prior-night reuse>=3 cap vs base/generic: TL nights both halves + night-boot CI + placebo",
                         "H1": "NBA miss-class one-vs-rest logits, pregame only, chronological halves",
                         "H2": "reuse cap vs LOBO wheel (recorded fills, ceil fee)",
                         "H3": "AM/PM ET sets, cross-set vs within-set cap, 250x retention",
                         "folds": "fs train<2024-25->2024-25; train<=2024-25->2025-26 per sport",
                         "excluded": "translated_main_fair (ask==fair), holdout is_holdout=1, Nov28-29 2026"},
    "audit": audit, "leg_wf": leg_results, "leg_pooled_vs_market": leg_pooled,
    "candidates": cand_rows, "strategies_all_nights": strat_all, "halves_TL_nights": halves,
    "boot": boot, "placebo": placebo, "wheel_lobo": wheel, "h3_am_pm": h3, "h1_miss_classes": h1,
    "base_recorded_roi": base_roi, "n_tickets_settled": len(tickets), "n_nights": len(nights),
    "multiplicity": {"n_tests": len(ledger), "bh_le_005": n_bh, "holm_le_005": n_holm, "ledger": ledger},
    "edge_gate": {"roi_gt0_ci": False, "beats_B1_market_close": "INCONCLUSIVE-unavailable", "beats_kalshi_mid": "INCONCLUSIVE-no Kalshi mid on fs panel; fair is book consensus proxy",
                   "note": "EDGE cannot be certified: B1 unavailable + caps scale stakes (recorded-fill ROI unchanged in sign). "},
    "runtime_s": round(time.time() - t0, 1),
}
# preds csv (fs OOS only, real-vig)
import csv as _c2
pred_path = f"{OUT}/{STEM}_preds.csv"
with open(pred_path, "w", newline="") as fh:
    w = _c2.writer(fh); w.writerow(["p_model", "p_market", "ask", "outcome", "et_date", "game_id", "fold"])
    nwritten = 0
    for fr in pred_frames:
        for i in range(len(fr["p_model"])):
            w.writerow([f'{fr["p_model"][i]:.6f}', f'{fr["p_market"][i]:.6f}', f'{fr["ask"][i]:.6f}', int(fr["outcome"][i]),
                        fr["et_date"][i], fr["game_id"][i], fr["fold"]]); nwritten += 1
metrics["preds_rows"] = nwritten
with open(f"{OUT}/{STEM}.json", "w") as fh: json.dump(metrics, fh, indent=1, default=str)
print(json.dumps({"verdict": verdict, "n_tickets": len(tickets), "nights": len(nights), "base_roi": base_roi,
                  "strat": strat_all, "boot_reuse_vs_base": boot["reuse_vs_base"], "placebo": placebo,
                  "wheel": {k: wheel[k] for k in ("covered_tickets", "wheel_tl", "base_tl", "coverage_frac")},
                  "leg_pooled": leg_pooled, "multiplicity": {"n": len(ledger), "bh": n_bh, "holm": n_holm},
                  "runtime_s": metrics["runtime_s"]}, default=str))
print("WROTE", f"{OUT}/{STEM}.json", pred_path)
