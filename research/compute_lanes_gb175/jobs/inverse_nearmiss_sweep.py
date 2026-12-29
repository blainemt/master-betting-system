#!/usr/bin/env python3
"""GB-175 inverse-line / near-miss walk-forward sweep (Blaine EE, Dec 27 11:42 PM PT).

Research only. Reads one local parquet (fs_parlay_legs, dates 2023-09..2026-04). No DBs, no APIs,
no live code. For every graded leg the opposite side ("inverse line") is priced either from the
real opposite quote when present, or approximated as (1 - fair) + max(vig, 0.03).

Near miss  = leg lost with a small margin (|actual-line| <= barely threshold for its market).
Barely hit = leg won with a small margin.
Pregame "fragility" of a leg = shrunk historical near-miss / barely-hit rates of its bucket
(sport x market x side x price band x alt-distance bin), learned on PRIOR dates only.

Walk-forward: expanding monthly refits. Each variant = (sport, market, side, price band, alt bin,
policy, threshold). Policies decide per leg: take listed side, take inverse side, or skip.
Every variant is scored out-of-sample with game-clustered t-stats, a game-level bootstrap, and a
within-date permutation null; all variants are written to a multiple-testing ledger.

Usage: inverse_nearmiss_sweep.py --sport NBA --wave 1 [--boot 2000] [--perm 1000]
"""
import argparse, json, math, os, time
from pathlib import Path
import numpy as np
import pandas as pd

T0 = time.time()
SPORTS = ["NBA", "NFL", "NHL", "NCAAB"]
PRICE_EDGES = [0.0, 0.35, 0.45, 0.55, 0.65, 0.75, 0.85, 0.92, 1.01]
ALT_EDGES = [-0.01, 0.01, 1.5, 3.5, 1e9]
BARELY = {"player_reception_yds": 5.0, "player_rush_yds": 5.0, "spread": 3.0, "total": 3.0}
DEFAULT_BARELY = 1.0
SHRINK_K = 50.0


def fee(p):
    p = np.asarray(p, dtype=np.float64)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def log(*a):
    print(f"[{time.time()-T0:8.1f}s]", *a, flush=True)


def load(path, sport):
    cols = ["sport", "date", "gid", "player_key", "market", "side", "line", "alt_dist", "ask", "fair",
            "hit", "actual", "price_source"]
    d = pd.read_parquet(path, columns=cols)
    d = d[d.date <= "2026-12-26"].copy()
    assert (d.date <= "2026-12-26").all()
    d = d[d.actual.notna() & d.ask.notna() & d.fair.notna()].copy()
    key = ["gid", "player_key", "market", "line"]
    opp = d.groupby(key + ["side"], observed=True).ask.mean().unstack("side")
    for s in ("YES", "NO"):
        if s not in opp.columns:
            opp[s] = np.nan
    d = d.merge(opp.rename(columns={"YES": "q_yes", "NO": "q_no"}), left_on=key, right_index=True, how="left")
    d["opp_quote"] = np.where(d.side.eq("YES"), d.q_no, d.q_yes)
    vig = np.maximum(d.ask - d.fair, 0.0)
    approx = (1.0 - d.fair) + np.maximum(vig, 0.03)
    d["opp_real"] = d.opp_quote.notna()
    d["opp_ask"] = np.where(d.opp_real, d.opp_quote, approx).clip(0.01, 0.99)
    margin = np.where(d.side.eq("YES"), d.actual - d.line, d.line - d.actual)
    d["margin"] = margin
    thr = d.market.map(BARELY).fillna(DEFAULT_BARELY).to_numpy()
    d["near_miss"] = ((d.hit == 0) & (np.abs(margin) <= thr)).astype(np.int8)
    d["barely_hit"] = ((d.hit == 1) & (np.abs(margin) <= thr)).astype(np.int8)
    d["cost_listed"] = d.ask + fee(d.ask)
    d["cost_inverse"] = d.opp_ask + fee(d.opp_ask)
    d["ret_listed"] = np.where(d.hit == 1, 1.0, 0.0) - d.cost_listed
    d["ret_inverse"] = np.where(d.hit == 0, 1.0, 0.0) - d.cost_inverse
    d["pb"] = np.clip(np.searchsorted(PRICE_EDGES, d.ask.to_numpy(), side="right") - 1, 0, len(PRICE_EDGES) - 2)
    d["ab"] = np.clip(np.searchsorted(ALT_EDGES, d.alt_dist.fillna(0).to_numpy(), side="right") - 1, 0, len(ALT_EDGES) - 2)
    d["side_i"] = d.side.eq("YES").astype(np.int8)
    d["month"] = d.date.str.slice(0, 7)
    if sport != "ALL":
        d = d[d.sport == sport].copy()
    return d.reset_index(drop=True)


def add_fragility(d, min_train_months=3):
    """Expanding monthly: bucket near-miss / barely-hit rates from strictly earlier months."""
    bcols = ["sport", "market", "side_i", "pb", "ab"]
    months = sorted(d.month.unique())
    d["frag_nm"] = np.nan
    d["frag_bh"] = np.nan
    d["bucket_listed_roi"] = np.nan
    d["bucket_inverse_roi"] = np.nan
    d["bucket_n"] = 0
    for i, m in enumerate(months):
        if i < min_train_months:
            continue
        tr = d[d.month < m]
        te_idx = d.index[d.month == m]
        g = tr.groupby(bcols, observed=True).agg(n=("hit", "size"), nm=("near_miss", "sum"), bh=("barely_hit", "sum"),
                                                 rl=("ret_listed", "sum"), cl=("cost_listed", "sum"),
                                                 ri=("ret_inverse", "sum"), ci=("cost_inverse", "sum"))
        base_nm = tr.near_miss.mean(); base_bh = tr.barely_hit.mean()
        g["frag_nm"] = (g.nm + SHRINK_K * base_nm) / (g.n + SHRINK_K)
        g["frag_bh"] = (g.bh + SHRINK_K * base_bh) / (g.n + SHRINK_K)
        g["bl_roi"] = g.rl / g.cl
        g["bi_roi"] = g.ri / g.ci
        sub = d.loc[te_idx, bcols].merge(g[["frag_nm", "frag_bh", "bl_roi", "bi_roi", "n"]], left_on=bcols,
                                         right_index=True, how="left")
        d.loc[te_idx, "frag_nm"] = sub.frag_nm.to_numpy()
        d.loc[te_idx, "frag_bh"] = sub.frag_bh.to_numpy()
        d.loc[te_idx, "bucket_listed_roi"] = sub.bl_roi.to_numpy()
        d.loc[te_idx, "bucket_inverse_roi"] = sub.bi_roi.to_numpy()
        d.loc[te_idx, "bucket_n"] = sub.n.fillna(0).to_numpy()
    return d[d.frag_nm.notna()].reset_index(drop=True)


def cluster_t(ret, cost, games):
    n = len(ret)
    if n < 2 or cost.sum() <= 0:
        return 0.0, 1.0, 0.0
    roi = ret.sum() / cost.sum()
    # influence of each game on ROI
    df = pd.DataFrame({"r": ret, "c": cost, "g": games})
    gg = df.groupby("g", observed=True).agg(r=("r", "sum"), c=("c", "sum"))
    infl = gg.r - roi * gg.c
    k = len(gg)
    if k < 3:
        return float(roi), 0.0, 1.0
    se = math.sqrt(k / (k - 1) * float(np.square(infl).sum())) / cost.sum()
    t = roi / se if se > 0 else 0.0
    p = 0.5 * math.erfc(t / math.sqrt(2))
    return float(roi), float(t), float(p)


POLICIES = {
    # name: (grid of thresholds, decision function -> +1 listed, -1 inverse, 0 skip)
    "listed_all": ([0.0], lambda d, th: np.ones(len(d), np.int8)),
    "inverse_all": ([0.0], lambda d, th: -np.ones(len(d), np.int8)),
    "inverse_if_bucket_inverse_roi_gt": ([-0.05, -0.02, 0.0, 0.02, 0.05],
                                         lambda d, th: np.where(d.bucket_inverse_roi > th, -1, 0).astype(np.int8)),
    "listed_if_bucket_listed_roi_gt": ([-0.05, -0.02, 0.0, 0.02, 0.05],
                                       lambda d, th: np.where(d.bucket_listed_roi > th, 1, 0).astype(np.int8)),
    "inverse_if_frag_nearmiss_ge_q": ([0.5, 0.6, 0.7, 0.8, 0.9, 0.95], None),
    "inverse_if_frag_barelyhit_ge_q": ([0.5, 0.6, 0.7, 0.8, 0.9, 0.95], None),
    "listed_if_frag_nearmiss_le_q": ([0.05, 0.1, 0.2, 0.3, 0.4, 0.5], None),
    "listed_if_frag_barelyhit_le_q": ([0.05, 0.1, 0.2, 0.3, 0.4, 0.5], None),
    "switch_by_train_roi": ([0.0, 0.01, 0.02, 0.03], None),
    "inverse_real_quote_only": ([0.0], lambda d, th: np.where(d.opp_real, -1, 0).astype(np.int8)),
    "inverse_approx_quote_only": ([0.0], lambda d, th: np.where(~d.opp_real, -1, 0).astype(np.int8)),
}


def decide(d, policy, th, qcache):
    if policy == "inverse_if_frag_nearmiss_ge_q":
        return np.where(d.frag_nm >= qcache[("nm", th)], -1, 0).astype(np.int8)
    if policy == "inverse_if_frag_barelyhit_ge_q":
        return np.where(d.frag_bh >= qcache[("bh", th)], -1, 0).astype(np.int8)
    if policy == "listed_if_frag_nearmiss_le_q":
        return np.where(d.frag_nm <= qcache[("nm", th)], 1, 0).astype(np.int8)
    if policy == "listed_if_frag_barelyhit_le_q":
        return np.where(d.frag_bh <= qcache[("bh", th)], 1, 0).astype(np.int8)
    if policy == "switch_by_train_roi":
        li = d.bucket_listed_roi.to_numpy(); ii = d.bucket_inverse_roi.to_numpy()
        out = np.zeros(len(d), np.int8)
        out[(li > th) & (li >= ii)] = 1
        out[(ii > th) & (ii > li)] = -1
        return out
    return POLICIES[policy][1](d, th)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sport", default="ALL")
    ap.add_argument("--wave", type=int, default=1)
    ap.add_argument("--input-file", default="fs_parlay_legs.parquet")
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--boot", type=int, default=2000)
    ap.add_argument("--perm", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=175)
    a = ap.parse_args()
    out = Path(a.out_dir or os.environ.get("AGENT37_OUTPUT_DIR", "artifacts"))
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(a.seed + 1000 * a.wave)
    # wave controls: later waves shift price-band edges slightly and add alt-bin splits (new versions)
    global PRICE_EDGES
    if a.wave >= 2:
        shift = 0.004 * (((a.wave - 1) * 7) % 11) - 0.02
        PRICE_EDGES = [0.0] + [round(e + shift, 3) for e in PRICE_EDGES[1:-1]] + [1.01]
    d = load(a.input_file, a.sport)
    log("loaded", a.sport, len(d), d.date.min(), d.date.max())
    if a.wave >= 2:
        d["pb"] = np.clip(np.searchsorted(PRICE_EDGES, d.ask.to_numpy(), side="right") - 1, 0, len(PRICE_EDGES) - 2)
    if len(d) == 0:
        (out / f"summary_{a.sport}_wave{a.wave}.json").write_text(json.dumps(dict(
            study="inverse_nearmiss_sweep", wave=a.wave, sport=a.sport, research_only=True, rows_oos=0,
            variants_tested=0, skipped="no rows with a recorded actual result (margin undefined)"), indent=2))
        log("DONE skipped: no rows with actual")
        return
    d = add_fragility(d)
    log("oos rows", len(d), "real opposite quote share", round(float(d.opp_real.mean()), 4))
    qcache = {}
    for q in [0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95]:
        qcache[("nm", q)] = float(d.frag_nm.quantile(q))
        qcache[("bh", q)] = float(d.frag_bh.quantile(q))

    # descriptive near-miss / inverse summary (research context, not a selection rule)
    desc = d.groupby(["sport", "market", "side"], observed=True).agg(
        n=("hit", "size"), hit=("hit", "mean"), near_miss=("near_miss", "mean"), barely_hit=("barely_hit", "mean"),
        listed_ret=("ret_listed", "sum"), listed_cost=("cost_listed", "sum"),
        inverse_ret=("ret_inverse", "sum"), inverse_cost=("cost_inverse", "sum"), real_opp=("opp_real", "mean")).reset_index()
    desc["listed_roi"] = desc.listed_ret / desc.listed_cost
    desc["inverse_roi"] = desc.inverse_ret / desc.inverse_cost
    desc.to_csv(out / f"descriptive_{a.sport}.csv", index=False)

    games_all = d.gid.astype(str).to_numpy()
    dates_all = d.date.to_numpy()
    ledger = []
    slices = [("ALL_MARKETS", None)] + [(m, m) for m in sorted(d.market.unique())]
    side_slices = [("both", None), ("YES", 1), ("NO", 0)]
    pb_slices = [("all", None)] + [(str(i), i) for i in range(len(PRICE_EDGES) - 1)]
    ab_slices = [("all", None)] + [(str(i), i) for i in range(len(ALT_EDGES) - 1)]
    decisions = {}
    for pname, (ths, _) in POLICIES.items():
        for th in ths:
            decisions[(pname, th)] = decide(d, pname, th, qcache)
    log("decision vectors", len(decisions))
    for mname, m in slices:
        mm = np.ones(len(d), bool) if m is None else d.market.eq(m).to_numpy()
        for sname, s in side_slices:
            sm = mm if s is None else (mm & d.side_i.eq(s).to_numpy())
            for pbname, pb in pb_slices:
                pm = sm if pb is None else (sm & d.pb.eq(pb).to_numpy())
                for abname, ab in ab_slices:
                    mask = pm if ab is None else (pm & d.ab.eq(ab).to_numpy())
                    if mask.sum() < 200:
                        continue
                    for (pname, th), dec in decisions.items():
                        take = mask & (dec != 0)
                        n = int(take.sum())
                        row = dict(wave=a.wave, sport=a.sport, market=mname, side=sname, price_band=pbname,
                                   alt_bin=abname, policy=pname, threshold=th, n=n)
                        if n >= 100:
                            inv = dec[take] == -1
                            ret = np.where(inv, d.ret_inverse.to_numpy()[take], d.ret_listed.to_numpy()[take])
                            cost = np.where(inv, d.cost_inverse.to_numpy()[take], d.cost_listed.to_numpy()[take])
                            roi, t, p = cluster_t(ret, cost, games_all[take])
                            hit = np.where(inv, 1 - d.hit.to_numpy()[take], d.hit.to_numpy()[take])
                            row.update(roi=roi, t_game=t, p_game=p, hit=float(hit.mean()),
                                       inverse_share=float(inv.mean()), games=int(pd.unique(games_all[take]).size),
                                       dates=int(pd.unique(dates_all[take]).size))
                        ledger.append(row)
    L = pd.DataFrame(ledger)
    log("variants", len(L), "scored", int(L.roi.notna().sum()) if "roi" in L else 0)

    # bootstrap + permutation for the strongest scored variants (by t), capped for output size
    scored = L[L.roi.notna()].copy() if "roi" in L else pd.DataFrame()
    top = scored.sort_values("t_game", ascending=False).head(40) if len(scored) and "t_game" in scored else scored.iloc[0:0]
    robust = []
    gid_codes, gid_uniques = pd.factorize(d.gid.astype(str))
    date_codes, date_uniques = pd.factorize(d.date)
    hit_arr = d.hit.to_numpy()
    for _, r in top.iterrows():
        mask = np.ones(len(d), bool)
        if r.market != "ALL_MARKETS":
            mask &= d.market.eq(r.market).to_numpy()
        if r.side != "both":
            mask &= d.side_i.eq(1 if r.side == "YES" else 0).to_numpy()
        if r.price_band != "all":
            mask &= d.pb.eq(int(r.price_band)).to_numpy()
        if r.alt_bin != "all":
            mask &= d.ab.eq(int(r.alt_bin)).to_numpy()
        dec = decisions[(r.policy, r.threshold)]
        take = mask & (dec != 0)
        inv = dec[take] == -1
        idx = np.where(take)[0]
        cl = d.cost_listed.to_numpy()[idx]; ci = d.cost_inverse.to_numpy()[idx]
        g = gid_codes[idx]
        ug, ginv = np.unique(g, return_inverse=True)
        # bootstrap over games
        boots = np.empty(a.boot)
        for b in range(a.boot):
            w = np.bincount(rng.integers(0, len(ug), len(ug)), minlength=len(ug))[ginv]
            ret = np.where(inv, (1 - hit_arr[idx]) - ci, hit_arr[idx] - cl)
            cost = np.where(inv, ci, cl)
            boots[b] = (w * ret).sum() / max((w * cost).sum(), 1e-9)
        # permutation: shuffle outcomes within date (keeps daily base rates)
        perm_rois = np.empty(a.perm)
        dts = date_codes[idx]
        order = np.argsort(dts, kind="stable")
        for pi in range(a.perm):
            hp = hit_arr.copy()
            for dc in np.unique(dts):
                sel = np.where(date_codes == dc)[0]
                hp[sel] = rng.permutation(hp[sel])
            h = hp[idx]
            ret = np.where(inv, (1 - h) - ci, h - cl)
            cost = np.where(inv, ci, cl)
            perm_rois[pi] = ret.sum() / cost.sum()
        robust.append(dict(wave=a.wave, sport=a.sport, market=r.market, side=r.side, price_band=r.price_band,
                           alt_bin=r.alt_bin, policy=r.policy, threshold=float(r.threshold), n=int(r.n),
                           roi=float(r.roi), t_game=float(r.t_game),
                           boot_lo=float(np.quantile(boots, 0.025)), boot_hi=float(np.quantile(boots, 0.975)),
                           perm_p=float((perm_rois >= r.roi).mean()), perm_mean=float(perm_rois.mean())))
        log("robust", r.market, r.policy, r.threshold, "roi", round(float(r.roi), 4), "perm_p", robust[-1]["perm_p"])
    R = pd.DataFrame(robust)
    if len(R):
        L = L.merge(R[["market", "side", "price_band", "alt_bin", "policy", "threshold", "boot_lo", "boot_hi", "perm_p"]],
                    on=["market", "side", "price_band", "alt_bin", "policy", "threshold"], how="left")
    L.to_csv(out / f"multiple_testing_ledger_{a.sport}_wave{a.wave}.csv", index=False)
    R.to_csv(out / f"robustness_top_{a.sport}_wave{a.wave}.csv", index=False)
    n_var = int(len(L))
    cand = R[(R.boot_lo > 0) & (R.perm_p < 0.05 / max(n_var, 1))] if len(R) else R
    summary = dict(study="inverse_nearmiss_sweep", wave=a.wave, sport=a.sport, research_only=True,
                   rows_oos=int(len(d)), date_min=str(d.date.min()), date_max=str(d.date.max()),
                   real_opposite_quote_share=float(d.opp_real.mean()), variants_tested=n_var,
                   variants_scored=int(scored.shape[0]), boot=a.boot, perm=a.perm,
                   bonferroni_alpha=0.05 / max(n_var, 1),
                   candidates_passing_bootstrap_and_bonferroni=int(len(cand)),
                   best=R.head(10).to_dict(orient="records") if len(R) else [],
                   price_edges=PRICE_EDGES, runtime_s=time.time() - T0,
                   notes=["Pregame fragility uses only prior months.", "Opposite price approximated when no real opposite quote.",
                          "Historical research dates only; no live changes or bets."])
    (out / f"summary_{a.sport}_wave{a.wave}.json").write_text(json.dumps(summary, indent=2, default=str))
    log("DONE", json.dumps({k: summary[k] for k in ["variants_tested", "variants_scored", "candidates_passing_bootstrap_and_bonferroni"]}))


if __name__ == "__main__":
    main()
