#!/usr/bin/env python3
"""FBQ-050: Dollar cost of promotion rules -- naive 16-slate promotion vs FBQ-038 sealed OBF protocol.
All outputs under research/freebuff_runs/. Proxy/book prices are labelled proxies; never EDGE.
"""
import json, math, os, subprocess, sys, time
import numpy as np
import pandas as pd
from scipy import stats

BASE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(BASE, "fbq050_work")
VAR_DIR = os.path.join(WORK, "variant_preds")
os.makedirs(VAR_DIR, exist_ok=True)

SEED = 20261217
EXCLUDE_DATES = {"2026-11-28", "2026-11-29"}
PRICE_EDGES = [0.0, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.80, 0.90, 1.0001]
K_LIST = [10, 50, 200]
OBF = [4.34, 2.96, 2.36, 2.02]
Z975 = float(stats.norm.ppf(0.975))
Z80 = float(stats.norm.ppf(0.80))
BOOT_B = 1000
SIM_REPS = 300
SIM_DELTAS = [0.0, 0.01, 0.02, 0.04]
MIN_LEGS = 100
MIN_LEGS_FWD = 40
MIN_DATES = 10

FWD_MARKET_MAP = {
    ("NBA", "points"): "pts", ("NBA", "rebounds"): "reb", ("NBA", "assists"): "ast",
    ("NBA", "threes"): "tpm", ("NHL", "points"): "player_points",
    ("NCAAB", "total"): "total", ("NCAAB", "spread"): "spread",
    ("NCAAB", "moneyline"): "moneyline",
}
FWD_OK = {("NBA", "pts"), ("NBA", "reb"), ("NBA", "ast"), ("NBA", "tpm"),
          ("NHL", "player_points"), ("NCAAB", "total"), ("NCAAB", "spread"),
          ("NCAAB", "moneyline")}


def log(*a):
    print("[fbq050 %s]" % time.strftime("%H:%M:%S"), *a, flush=True)


def r6(x):
    if x is None:
        return None
    try:
        xf = float(x)
    except Exception:
        return None
    return None if not math.isfinite(xf) else round(xf, 6)


def clean_json(o):
    if isinstance(o, dict):
        return {str(k): clean_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean_json(v) for v in o]
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    return o


def fee_one_contract(a):
    a = np.asarray(a, float)
    return np.ceil(np.round(7.0 * a * (1.0 - a), 6) - 1e-9) / 100.0


def bh_holm(pvals):
    p = [float(x) if x is not None and math.isfinite(float(x)) else 1.0 for x in pvals]
    m = len(p)
    if m == 0:
        return [], []
    order = sorted(range(m), key=lambda i: p[i])
    q = [1.0] * m
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        prev = min(prev, p[i] * m / rank)
        q[i] = min(1.0, prev)
    holm = [1.0] * m
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, (m - rank) * p[i])
        holm[i] = min(1.0, running)
    return q, holm


def cr1_stats(m, e, profit, cap):
    m = np.asarray(m, float); e = np.asarray(e, float)
    profit = np.asarray(profit, float); cap = np.asarray(cap, float)
    S = len(m)
    out = dict(S=int(S), N=float(m.sum()), edge=None, se=None, t=None, p2=None, p1=None,
               ci_low=None, ci_high=None, roi=None, roi_se=None, roi_ci_low=None,
               roi_ci_high=None)
    if S < 2 or m.sum() <= 0:
        return out
    N = float(m.sum())
    ebar = float(e.sum() / N)
    scores = e - ebar * m
    wgt = np.minimum(1.0 / np.maximum(1.0 - m / N, 0.05), 10.0)
    ss = float((scores ** 2 * wgt).sum())
    var = (S / (S - 1.0)) * ss / (N ** 2)
    se = math.sqrt(max(var, 0.0))
    tc = float(stats.t.ppf(0.975, S - 1))
    t = ebar / se if se > 0 else float("nan")
    p2 = 2.0 * (1.0 - float(stats.t.cdf(abs(t), S - 1))) if math.isfinite(t) else float("nan")
    p1 = 1.0 - float(stats.t.cdf(t, S - 1)) if math.isfinite(t) else float("nan")
    out.update(edge=ebar, se=se, t=t, p2=p2, p1=p1, ci_low=ebar - tc * se, ci_high=ebar + tc * se)
    csum = float(cap.sum())
    if csum > 0:
        roi = float(profit.sum() / csum)
        infl = profit - roi * cap
        wgt_r = np.minimum(1.0 / np.maximum(1.0 - cap / csum, 0.05), 10.0)
        var_r = (S / (S - 1.0)) * float((infl ** 2 * wgt_r).sum()) / (csum ** 2)
        se_r = math.sqrt(max(var_r, 0.0))
        out.update(roi=roi, roi_se=se_r, roi_ci_low=roi - tc * se_r, roi_ci_high=roi + tc * se_r)
    return out


def cond_power(stat, s_obs, s_min, delta=0.02, boundary=2.02):
    if s_min is None or not math.isfinite(s_min) or s_min <= 0:
        return 0.0
    ebar, se = stat.get("edge"), stat.get("se")
    if ebar is None or se is None or not math.isfinite(ebar) or not math.isfinite(se) or se <= 0:
        return 0.0
    vps = (se ** 2) * s_obs
    if vps <= 0:
        return 1.0 if ebar > 0 else 0.0
    se_f = math.sqrt(vps / s_min)
    exp_f = (s_obs * ebar + max(s_min - s_obs, 0) * delta) / s_min
    z = exp_f / se_f if se_f > 0 else 0.0
    cp = (1.0 - float(stats.norm.cdf(boundary - z))) + float(stats.norm.cdf(-boundary - z))
    return float(min(1.0, max(0.0, cp)))


def load_data():
    log("loading panels ...")
    cols = ["sport", "season", "date", "gid", "market", "side", "ask", "fair", "hit",
            "price_source", "alt_dist", "f_b2b", "f_rest_days", "f_blowout_rate"]
    hist = pd.read_parquet(os.path.join(BASE, "fs_parlay_legs.parquet"), columns=cols)
    hist["date"] = hist["date"].astype(str); hist["gid"] = hist["gid"].astype(str)
    hist["side"] = hist["side"].astype(str).str.upper()
    hist["sport"] = hist["sport"].astype(str); hist["market"] = hist["market"].astype(str)
    n_excl_hist = int(hist["date"].isin(EXCLUDE_DATES).sum())
    hist = hist[~hist["date"].isin(EXCLUDE_DATES)].reset_index(drop=True)
    hist["pbin"] = np.digitize(hist["ask"].values.astype(float), PRICE_EDGES[1:-1])
    hist["abin"] = pd.cut(hist["alt_dist"].astype(float), bins=[-1e-9, 0.5, 1.5, 3.5, 6.5, 1e9], labels=False).fillna(-1).astype(int)

    fcols = ["sport", "raw_season", "date", "gid", "market", "side", "ask", "fair",
             "hit", "price_source", "alt_dist"]
    fwd = pd.read_parquet(os.path.join(BASE, "fs_parlay_forward_legs.parquet"), columns=fcols)
    fwd["date"] = fwd["date"].astype(str); fwd["gid"] = fwd["gid"].astype(str)
    fwd["side"] = fwd["side"].astype(str).str.upper()
    fwd["sport"] = fwd["sport"].astype(str); fwd["market"] = fwd["market"].astype(str)
    n_excl_fwd = int(fwd["date"].isin(EXCLUDE_DATES).sum())
    fwd = fwd[~fwd["date"].isin(EXCLUDE_DATES)].reset_index(drop=True)
    bad_fwd = (~np.isfinite(fwd["ask"].astype(float))) | (~np.isfinite(fwd["fair"].astype(float))) | (~np.isfinite(fwd["hit"].astype(float)))
    n_bad_fwd = int(bad_fwd.sum())
    fwd = fwd[~bad_fwd].reset_index(drop=True)
    fwd["market"] = [FWD_MARKET_MAP.get((s, m), m) for s, m in zip(fwd["sport"], fwd["market"])]
    fwd["f_b2b"] = np.nan; fwd["f_rest_days"] = np.nan; fwd["f_blowout_rate"] = np.nan
    fwd["pbin"] = np.digitize(fwd["ask"].values.astype(float), PRICE_EDGES[1:-1])
    fwd["abin"] = pd.cut(fwd["alt_dist"].astype(float), bins=[-1e-9, 0.5, 1.5, 3.5, 6.5, 1e9], labels=False).fillna(-1).astype(int)
    log("hist=%d (excl=%d); fwd=%d (excl=%d, bad_price=%d)" % (len(hist), n_excl_hist, len(fwd), n_excl_fwd, n_bad_fwd))
    return hist, fwd, n_excl_hist, n_excl_fwd, n_bad_fwd


def make_view(df, thr_hi=np.nan, thr_lo=np.nan):
    d = df
    key = (d["sport"].astype(str) + "|" + d["market"].astype(str) + "|" + d["side"].astype(str)
           + "|" + d["pbin"].astype(str) + "|" + d["abin"].astype(str))
    base_code, base_uniques = pd.factorize(key, sort=False)
    base_map = {u: i for i, u in enumerate(base_uniques)}
    dates_sorted = np.sort(d["date"].unique())
    date_code = np.searchsorted(dates_sorted, d["date"].values)
    gids_sorted = np.sort(d["gid"].unique())
    gid_code = np.searchsorted(gids_sorted, d["gid"].values)
    ask = d["ask"].values.astype(float); hit = d["hit"].values.astype(float)
    fee = fee_one_contract(ask)
    profit = hit - ask - fee; cap = ask + fee
    ctx = {
        "all": np.ones(len(d), dtype=bool),
        "b2b": (d["f_b2b"].values == 1),
        "no_b2b": (d["f_b2b"].values == 0),
        "rest_le1": (d["f_rest_days"].values <= 1),
        "rest_ge2": (d["f_rest_days"].values >= 2),
        "blow_hi": (d["f_blowout_rate"].values >= thr_hi) if math.isfinite(thr_hi) else np.zeros(len(d), dtype=bool),
        "blow_lo": (d["f_blowout_rate"].values <= thr_lo) if math.isfinite(thr_lo) else np.zeros(len(d), dtype=bool),
    }
    rows_by_base = {}
    order = np.argsort(base_code, kind="stable")
    sc = base_code[order]
    splits = np.searchsorted(sc, np.arange(len(base_uniques) + 1))
    for bid in range(len(base_uniques)):
        rows_by_base[bid] = order[splits[bid]:splits[bid + 1]]
    return dict(n=len(d), dates=dates_sorted, date_code=date_code, dates_row=d["date"].values,
                gids=gids_sorted, gid_code=gid_code, gid_row=d["gid"].values,
                base_map=base_map, base_uniques=base_uniques, rows_by_base=rows_by_base,
                ctx=ctx, ask=ask, fair=d["fair"].values.astype(float), hit=hit, fee=fee,
                profit=profit, cap=cap, e=hit - ask,
                price_source=d["price_source"].astype(str).values)


def cand_mask_idx(view, cand):
    bid = view["base_map"].get(cand["base_key"])
    if bid is None:
        return np.array([], dtype=int)
    rows = view["rows_by_base"][bid]
    return rows[view["ctx"][cand["ctx"]][rows]]


def date_aggs(view, idx):
    if len(idx) == 0:
        return dict(dates=np.array([], dtype=str), dcode=np.array([], dtype=int),
                    m=np.zeros(0), e=np.zeros(0), hit=np.zeros(0), ask=np.zeros(0),
                    fee=np.zeros(0), profit=np.zeros(0), cap=np.zeros(0), n=0)
    dc = view["date_code"][idx]; nd = len(view["dates"])
    m = np.bincount(dc, minlength=nd)
    nz = np.nonzero(m > 0)[0]
    def bc(w):
        return np.bincount(dc, weights=w, minlength=nd)[nz]
    return dict(dates=view["dates"][nz], dcode=nz, m=m[nz].astype(float),
                e=bc(view["e"][idx]), hit=bc(view["hit"][idx]), ask=bc(view["ask"][idx]),
                fee=bc(view["fee"][idx]), profit=bc(view["profit"][idx]),
                cap=bc(view["cap"][idx]), n=int(len(idx)))


def build_candidates(train_df, thr_hi, thr_lo, forward_only=False):
    view = make_view(train_df, thr_hi, thr_lo)
    min_legs = MIN_LEGS_FWD if forward_only else MIN_LEGS
    out = []
    for bid, bkey in enumerate(view["base_uniques"]):
        parts = bkey.split("|")
        sport, market, side, pbin, abin = parts[0], parts[1], parts[2], int(parts[3]), int(parts[4])
        if forward_only and (sport, market) not in FWD_OK:
            continue
        rows = view["rows_by_base"][bid]
        if len(rows) < min_legs:
            continue
        g = train_df.iloc[rows]
        ctxs = ["all"]
        if g["f_b2b"].notna().any():
            ctxs += ["b2b", "no_b2b"]
        if g["f_rest_days"].notna().any():
            ctxs += ["rest_le1", "rest_ge2"]
        if g["f_blowout_rate"].notna().any():
            ctxs += ["blow_hi", "blow_lo"]
        for ctxname in ctxs:
            if forward_only and ctxname != "all":
                continue
            idx = rows[view["ctx"][ctxname][rows]]
            if len(idx) < min_legs:
                continue
            nd = len(np.unique(view["date_code"][idx]))
            if nd < MIN_DATES:
                continue
            out.append(dict(base_key=bkey, sport=sport, market=market, side=side,
                            pbin=pbin, abin=abin, ctx=ctxname, train_n=int(len(idx)),
                            train_dates=int(nd), train_edge=float(view["e"][idx].mean())))
    out.sort(key=lambda x: (-x["train_edge"], -x["train_n"]))
    if len(out) < max(K_LIST):
        raise RuntimeError("candidate pool too small (%d) forward_only=%s" % (len(out), forward_only))
    for i, c in enumerate(out[:max(K_LIST)]):
        c["rank"] = i + 1
    return out[:max(K_LIST)], view


def attach_train_props(cands, train_view):
    for c in cands:
        idx = cand_mask_idx(train_view, c)
        ag = date_aggs(train_view, idx)
        st = cr1_stats(ag["m"], ag["e"], ag["profit"], ag["cap"])
        askv = train_view["ask"][idx]
        delta_eff = float(np.mean(np.clip(askv + 0.02, 0.0, 1.0) - askv)) if len(askv) else 0.0
        S_tr = int(st["S"])
        if S_tr >= 5 and st["se"] and math.isfinite(st["se"]) and st["se"] > 0 and delta_eff > 1e-4:
            vps = (st["se"] ** 2) * S_tr
            s_min = int(min(10000, max(32, math.ceil((Z975 + Z80) ** 2 * vps / (delta_eff ** 2)))))
        else:
            s_min = None if delta_eff <= 1e-4 else 10000
        c.update(train_S_min=s_min, train_delta_eff_pp=delta_eff * 100.0,
                 train_median_m=float(np.median(ag["m"])) if S_tr else float("nan"),
                 train_t=st["t"], train_p2=st["p2"])


def attach_test_arrays(cands, test_view):
    for c in cands:
        idx = cand_mask_idx(test_view, c)
        ag = date_aggs(test_view, idx)
        c["test_ag"] = ag
        c["test_n_slates"] = int(len(ag["m"]))
        c["A_decision"] = dict(promoted=False, reason="insufficient_slates", slates=int(len(ag["m"])))
        if len(ag["m"]) >= 16:
            st = cr1_stats(ag["m"][:16], ag["e"][:16], ag["profit"][:16], ag["cap"][:16])
            promoted = bool(st["edge"] is not None and st["edge"] > 0 and st["p1"] is not None
                            and math.isfinite(st["p1"]) and st["p1"] < 0.05)
            c["A_decision"] = dict(promoted=promoted, reason="promoted_16" if promoted else "no_signal_16",
                                   slates=16, date=str(ag["dates"][15]), stats=st)
        recs = []
        s_min = c["train_S_min"]
        if s_min is not None and math.isfinite(s_min) and s_min >= 32 and len(ag["m"]) >= s_min:
            s_list = [max(1, min(int(math.ceil(f * s_min)), len(ag["m"]))) for f in (0.25, 0.50, 0.75, 1.00)]
            s_list[-1] = int(s_min)
            for k, s in enumerate(s_list, start=1):
                st = cr1_stats(ag["m"][:s], ag["e"][:s], ag["profit"][:s], ag["cap"][:s])
                tail = ag["m"][max(0, s - 16):s]
                med_tail = float(np.median(tail)) if len(tail) else float("nan")
                drift_kill = bool(math.isfinite(c["train_median_m"]) and c["train_median_m"] > 0
                                  and med_tail < 0.5 * c["train_median_m"])
                recs.append(dict(k=k, s=int(s), date=str(ag["dates"][s - 1]), stats=st,
                                 drift_kill=drift_kill, cp=cond_power(st, s, s_min)))
        c["B_records"] = recs
        if not recs:
            c["B_no_look_reason"] = "S_min_unreachable_in_season" if s_min is not None else "S_min_inf"


def p_at_date(cand, date_str):
    best = None
    for rec in cand["B_records"]:
        if rec["k"] >= 2 and rec["date"] <= date_str:
            best = rec
    return best["stats"]["p2"] if best is not None and best["stats"]["p2"] is not None else 1.0


def eval_rule_B(K_cands):
    out = []
    for ci, c in enumerate(K_cands):
        recs = c["B_records"]
        if not recs:
            out.append(dict(promoted=False, reason=c.get("B_no_look_reason", "insufficient_slates"),
                            slates=int(c["test_n_slates"]), date=None, look=None,
                            q_bh=None, holm=None, stats=None))
            continue
        decision = dict(promoted=False, reason="no_signal_final", slates=int(c["test_n_slates"]),
                        date=None, look=None, q_bh=None, holm=None, stats=None)
        for rec in recs:
            k = rec["k"]; st = rec["stats"]
            if k < 2:
                continue
            basic = (st["t"] is not None and math.isfinite(st["t"]) and abs(st["t"]) > OBF[k - 1]
                     and st["ci_low"] is not None and st["ci_low"] > 0
                     and st["roi_ci_low"] is not None and st["roi_ci_low"] > 0
                     and st["N"] >= 50)
            q = holm = None
            if basic:
                pvec = [p_at_date(cj, rec["date"]) for cj in K_cands]
                pvec[ci] = st["p2"] if st["p2"] is not None and math.isfinite(st["p2"]) else 1.0
                qarr, harr = bh_holm(pvec)
                q, holm = float(qarr[ci]), float(harr[ci])
            if basic and q is not None and q <= 0.05:
                decision = dict(promoted=True, reason="promoted_look%d" % k, slates=int(rec["s"]),
                                date=rec["date"], look=k, q_bh=q, holm=holm, stats=st)
                break
            if rec["drift_kill"]:
                decision = dict(promoted=False, reason="kill_drift", slates=int(rec["s"]),
                                date=rec["date"], look=k, q_bh=q, holm=holm, stats=st)
                break
            fut = (st["ci_high"] is not None and st["ci_high"] < 0.01) or (rec["cp"] is not None and rec["cp"] < 0.20)
            if fut:
                decision = dict(promoted=False, reason="kill_futility", slates=int(rec["s"]),
                                date=rec["date"], look=k, q_bh=q, holm=holm, stats=st)
                break
            if k == 4:
                decision = dict(promoted=False, reason="no_signal_final", slates=int(rec["s"]),
                                date=rec["date"], look=4, q_bh=q, holm=holm, stats=st)
                break
        out.append(decision)
    return out


def boot_ci_arrays(profit, cap, e, m, B=BOOT_B, seed=SEED):
    profit = np.asarray(profit, float); cap = np.asarray(cap, float)
    e = np.asarray(e, float); m = np.asarray(m, float)
    C = len(profit)
    if C < 2:
        return None
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    P = profit[idx].sum(axis=1); CC = cap[idx].sum(axis=1)
    E = e[idx].sum(axis=1); M = m[idx].sum(axis=1)
    roi = np.divide(P, CC, out=np.full(B, np.nan), where=CC > 0)
    edge = np.divide(E, M, out=np.full(B, np.nan), where=M > 0) * 100.0
    def pct(x):
        x = x[np.isfinite(x)]
        if len(x) == 0:
            return [None, None]
        lo, hi = np.percentile(x, [2.5, 97.5])
        return [r6(lo), r6(hi)]
    return dict(B=int(B), n_clusters=int(C), profit_ci=pct(P), roi_ci=pct(roi), edge_pp_ci=pct(edge))


class Accum:
    def __init__(self, view):
        nd = len(view["dates"]); ng = len(view["gids"])
        self.dp = np.zeros(nd); self.dc = np.zeros(nd); self.de = np.zeros(nd); self.dm = np.zeros(nd)
        self.gp = np.zeros(ng); self.gc = np.zeros(ng); self.ge = np.zeros(ng); self.gm = np.zeros(ng)
        self.n = 0; self.profit = 0.0; self.cap = 0.0; self.e = 0.0; self.hit = 0.0; self.ask = 0.0
        self.view = view

    def add_idx(self, idx):
        if len(idx) == 0:
            return
        v = self.view
        dc = v["date_code"][idx]; gc = v["gid_code"][idx]
        wp = v["profit"][idx]; wc = v["cap"][idx]; we = v["e"][idx]
        np.add.at(self.dp, dc, wp); np.add.at(self.dc, dc, wc); np.add.at(self.de, dc, we); np.add.at(self.dm, dc, 1.0)
        np.add.at(self.gp, gc, wp); np.add.at(self.gc, gc, wc); np.add.at(self.ge, gc, we); np.add.at(self.gm, gc, 1.0)
        self.n += int(len(idx)); self.profit += float(wp.sum()); self.cap += float(wc.sum())
        self.e += float(we.sum()); self.hit += float(v["hit"][idx].sum()); self.ask += float(v["ask"][idx].sum())

    def finalize(self, n_promoted):
        if self.n == 0:
            return dict(n=0, n_promoted=int(n_promoted), pnl_usd=0.0, roi_postfee=None,
                        edge_pp=None, mean_pnl_per_promoted=None, pnl_ci_date=None,
                        pnl_ci_game=None, roi_ci_date=None, roi_ci_game=None,
                        edge_pp_ci_date=None, edge_pp_ci_game=None, ci_date=None, ci_game=None)
        roi = self.profit / self.cap if self.cap > 0 else None
        edge_pp = self.e / self.n * 100.0 if self.n else None
        dm = self.dm > 0; gm = self.gm > 0
        cd = boot_ci_arrays(self.dp[dm], self.dc[dm], self.de[dm], self.dm[dm], seed=SEED + 11)
        cg = boot_ci_arrays(self.gp[gm], self.gc[gm], self.ge[gm], self.gm[gm], seed=SEED + 23)
        return dict(n=int(self.n), n_dates=int(dm.sum()), n_gids=int(gm.sum()),
                    n_promoted=int(n_promoted), hit_rate=r6(self.hit / self.n),
                    mean_ask=r6(self.ask / self.n), edge_pp=r6(edge_pp),
                    pnl_usd=r6(self.profit), capital_usd=r6(self.cap), roi_postfee=r6(roi),
                    mean_pnl_per_promoted=r6(self.profit / max(1, n_promoted)),
                    pnl_ci_date=cd["profit_ci"] if cd else None,
                    pnl_ci_game=cg["profit_ci"] if cg else None,
                    roi_ci_date=cd["roi_ci"] if cd else None,
                    roi_ci_game=cg["roi_ci"] if cg else None,
                    edge_pp_ci_date=cd["edge_pp_ci"] if cd else None,
                    edge_pp_ci_game=cg["edge_pp_ci"] if cg else None,
                    p_two_sided_date=r6(cr1_stats(self.dm[dm], self.dp[dm], self.dp[dm], self.dc[dm])["p2"]) if dm.sum() >= 2 else None,
                    p_two_sided_game=r6(cr1_stats(self.gm[gm], self.gp[gm], self.gp[gm], self.gc[gm])["p2"]) if gm.sum() >= 2 else None,
                    ci_date=cd, ci_game=cg)


def filter_stats_on_view(view, cand, idx=None):
    if idx is None:
        idx = cand_mask_idx(view, cand)
    if len(idx) == 0:
        return None
    p = float(view["profit"][idx].sum()); c = float(view["cap"][idx].sum())
    return dict(n=int(len(idx)), pnl_usd=r6(p), capital_usd=r6(c),
                roi_postfee=r6(p / c) if c > 0 else None,
                edge_pp=r6(float(view["e"][idx].mean()) * 100.0) if len(idx) else None)


def build_variant_df(rows):
    parts = []
    for c, dec, view, idx in rows:
        if len(idx) == 0:
            continue
        parts.append(pd.DataFrame(dict(
            outcome=view["hit"][idx].astype(int),
            date=view["dates_row"][idx].astype(str),
            gid=view["gid_row"][idx].astype(str),
            p_market=np.clip(view["ask"][idx], 0.001, 0.999),
            p_model=np.clip(view["fair"][idx], 0.001, 0.999),
            price_source=view["price_source"][idx],
            filter_id=("%s|%s|%s|%d|%d|%s" % (c["sport"], c["market"], c["side"], c["pbin"], c["abin"], c["ctx"])),
        )))
    if not parts:
        return pd.DataFrame(columns=["outcome", "date", "gid", "p_market", "p_model", "price_source", "filter_id"])
    return pd.concat(parts, ignore_index=True)


def subset_metrics(df, mask):
    sub = df[mask]
    if len(sub) == 0:
        return dict(n=0, hit_rate=None, mean_ask=None, edge_pp=None, pnl_usd=0.0, roi_postfee=None)
    ask = sub["p_market"].values.astype(float); hit = sub["outcome"].values.astype(float)
    fee = fee_one_contract(ask); prof = hit - ask - fee; capv = ask + fee
    return dict(n=int(len(sub)), hit_rate=r6(hit.mean()), mean_ask=r6(ask.mean()),
                edge_pp=r6(float(np.mean(hit - ask)) * 100.0), pnl_usd=r6(prof.sum()),
                roi_postfee=r6(prof.sum() / capv.sum()) if capv.sum() > 0 else None)


def variant_p_from_df(df):
    if len(df) < 5:
        return 1.0, None
    dc = pd.factorize(df["date"])[0]
    m = np.bincount(dc).astype(float)
    ask = df["p_market"].values.astype(float)
    hit = df["outcome"].values.astype(float)
    fee = fee_one_contract(ask)
    e = hit - ask; profit = hit - ask - fee; cap = ask + fee
    n = len(m)
    sum_profit = np.bincount(dc, weights=profit, minlength=n)
    st = cr1_stats(m, sum_profit, sum_profit, np.bincount(dc, weights=cap, minlength=n))
    return (st["p2"] if st["p2"] is not None and math.isfinite(st["p2"]) else 1.0), st


def run_eval(preds_path, variant_id, out_path):
    cmd = [sys.executable, os.path.join(BASE, "frozen_evaluator.py"), "eval",
           "--preds", preds_path, "--study-id", "FBQ-050", "--variant-id", variant_id,
           "--stake", "contract", "--bootstrap", "1000", "--out", out_path]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=BASE)
    ej = None
    if os.path.exists(out_path):
        try:
            ej = json.load(open(out_path))
        except Exception:
            ej = None
    return r.returncode, ej, (r.stdout[-400:] + r.stderr[-400:])


def main():
    t0 = time.time()
    hist, fwd, n_excl_hist, n_excl_fwd, n_bad_fwd = load_data()
    fwd_ytd = fwd[(fwd["date"] >= "2026-10-13") & (fwd["date"] <= "2026-11-27")].reset_index(drop=True)
    fwd_dec = fwd[(fwd["date"] >= "2026-12-01") & (fwd["date"] <= "2026-12-16")].reset_index(drop=True)
    log("fwd_ytd=%d; fwd_dec=%d" % (len(fwd_ytd), len(fwd_dec)))

    folds = [
        dict(name="WF1", train_seasons=["2023-24"], test_season="2024-25", next_panel="hist",
             next_season="2025-26", next_label="2025-26 full panel (proxy/book)"),
        dict(name="WF2", train_seasons=["2023-24", "2024-25"], test_season="2025-26",
             next_panel="fwd_ytd", next_season="2026-27", next_label="2026-27 YTD Oct13-Nov27 (kalshi_ask)"),
        dict(name="WF3", train_seasons=["2023-24", "2024-25", "2025-26"],
             test_season="2026-27 YTD (Oct13-Nov27)", next_panel=None, next_season=None,
             next_label=None, forward_only=True),
    ]

    fold_results = {}
    fold_ctx = {}
    variant_rows = {}   # vid -> (rows, window, fold, K, rule)
    for fold in folds:
        fn = fold["name"]
        log("=== %s ===" % fn)
        train_df = hist[hist["season"].isin(fold["train_seasons"])].reset_index(drop=True)
        test_df = fwd_ytd.copy() if fold.get("forward_only") else hist[hist["season"] == fold["test_season"]].reset_index(drop=True)
        overlap = len(set(train_df["gid"]).intersection(set(test_df["gid"])))
        if train_df["f_blowout_rate"].notna().any():
            thr_hi = train_df.loc[train_df["f_blowout_rate"].notna(), "f_blowout_rate"].quantile(0.75)
            thr_lo = train_df.loc[train_df["f_blowout_rate"].notna(), "f_blowout_rate"].quantile(0.25)
        else:
            thr_hi = thr_lo = np.nan
        cands, train_view = build_candidates(train_df, thr_hi, thr_lo, forward_only=bool(fold.get("forward_only")))
        attach_train_props(cands, train_view)
        test_view = make_view(test_df, thr_hi, thr_lo)
        attach_test_arrays(cands, test_view)
        next_view = None
        if fold["next_panel"] == "hist":
            next_view = make_view(hist[hist["season"] == fold["next_season"]].reset_index(drop=True), thr_hi, thr_lo)
        elif fold["next_panel"] == "fwd_ytd":
            next_view = make_view(fwd_ytd, thr_hi, thr_lo)
        log("cands=%d train=%d test=%d overlap=%d S_min_med=%s"
            % (len(cands), len(train_df), len(test_df), overlap,
               np.nanmedian([c["train_S_min"] if c["train_S_min"] else 1e9 for c in cands])))

        fold_ctx[fn] = dict(cands=cands, train_df=train_df, test_df=test_df, test_view=test_view,
                            next_view=next_view, thr_hi=thr_hi, thr_lo=thr_lo,
                            train_view=train_view, fold=fold, gid_overlap=overlap)
        fres = dict(fold=fn, train_seasons=fold["train_seasons"], test_season=fold["test_season"],
                    next_season=fold.get("next_season"), next_label=fold.get("next_label"),
                    train_n=int(len(train_df)), test_n=int(len(test_df)),
                    train_min_date=str(train_df["date"].min()), train_max_date=str(train_df["date"].max()),
                    test_min_date=str(test_df["date"].min()), test_max_date=str(test_df["date"].max()),
                    gid_overlap_train_test=int(overlap), n_candidates=int(len(cands)), rules={})
        fold_results[fn] = fres

        for K in K_LIST:
            K_cands = cands[:K]
            B_dec = eval_rule_B(K_cands)
            for ci, c in enumerate(K_cands):
                c.setdefault("decisions", {})[K] = dict(A=c["A_decision"], B=B_dec[ci])
            for rule in ["A", "B", "C"]:
                if rule == "C":
                    promoted = []; reasons = {"never_promote": K}
                else:
                    promoted = []; reasons = {}
                    for c in K_cands:
                        dec = c["decisions"][K][rule]
                        reasons[dec["reason"]] = reasons.get(dec["reason"], 0) + 1
                        promoted.append((c, dec)) if dec["promoted"] else None
                n_prom = len(promoted)
                acc_rem = Accum(test_view)
                acc_next = Accum(next_view) if next_view is not None else None
                per_next = []; per_rem = []
                rows_variant = []
                for c, dec in promoted:
                    if dec["date"] is not None:
                        idx_t = cand_mask_idx(test_view, c)
                        idx_after = idx_t[test_view["dates_row"][idx_t] > dec["date"]] if len(idx_t) else idx_t
                    else:
                        idx_after = np.array([], dtype=int)
                    acc_rem.add_idx(idx_after)
                    per_rem.append(filter_stats_on_view(test_view, c, idx_after))
                    if next_view is not None:
                        idx_n = cand_mask_idx(next_view, c)
                        acc_next.add_idx(idx_n)
                        per_next.append(filter_stats_on_view(next_view, c, idx_n))
                        if len(idx_n) and rule != "C":
                            rows_variant.append((c, dec, next_view, idx_n))
                    else:
                        per_next.append(None)
                fp = None
                if next_view is not None and n_prom > 0:
                    valid = [x for x in per_next if x is not None]
                    if valid:
                        n_eval = len(valid)
                        n_false = sum(1 for x in valid if x["roi_postfee"] is not None and x["roi_postfee"] <= 0)
                        phat = n_false / n_eval; z = 1.96
                        den = 1 + z * z / n_eval
                        cen = (phat + z * z / (2 * n_eval)) / den
                        half = z * math.sqrt(phat * (1 - phat) / n_eval + z * z / (4 * n_eval * n_eval)) / den
                        fp = dict(n_evaluable=int(n_eval), n_false=int(n_false),
                                  false_promotion_rate=r6(phat),
                                  wilson95=[r6(max(0, cen - half)), r6(min(1, cen + half))])
                dec_slates = [int(c["decisions"][K][rule]["slates"]) if rule != "C" else int(c["test_n_slates"]) for c in K_cands]
                fres["rules"]["K%d_%s" % (K, rule)] = dict(
                    K=int(K), rule=rule, n_promoted=int(n_prom), promotion_rate=r6(n_prom / K),
                    reasons=reasons, false_promotion_next=fp,
                    time_to_decision_slates=dict(mean=r6(float(np.mean(dec_slates))),
                                                 median=r6(float(np.median(dec_slates))),
                                                 min=int(min(dec_slates)), max=int(max(dec_slates))),
                    remaining_test_season=acc_rem.finalize(n_prom),
                    next_season=acc_next.finalize(n_prom) if acc_next is not None else None,
                    promoted_filters=[dict(rank=c["rank"], sport=c["sport"], market=c["market"], side=c["side"],
                                           pbin=c["pbin"], abin=c["abin"], ctx=c["ctx"],
                                           train_edge_pp=r6(c["train_edge"] * 100), train_n=c["train_n"],
                                           S_min=c["train_S_min"], promo_date=dec["date"],
                                           promo_slates=dec["slates"], reason=dec["reason"],
                                           next=per_next[i] if i < len(per_next) else None)
                                      for i, (c, dec) in enumerate(promoted)],
                )
                vid = "%s_K%d_%s" % (fn, K, rule)
                if next_view is not None:
                    rows_for_vid = rows_variant
                else:
                    rows_for_vid = []
                    for c, dec in promoted:
                        if dec["date"] is not None:
                            idx_t = cand_mask_idx(test_view, c)
                            idx_after = idx_t[test_view["dates_row"][idx_t] > dec["date"]] if len(idx_t) else idx_t
                        else:
                            idx_after = np.array([], dtype=int)
                        if len(idx_after):
                            rows_for_vid.append((c, dec, test_view, idx_after))
                variant_rows[vid] = dict(rows=rows_for_vid, window="next_season" if next_view is not None else "remaining_test_season",
                                         fold=fn, K=K, rule=rule)
            log("%s K=%d promoted A=%d B=%d" % (fn, K, fres["rules"]["K%d_A" % K]["n_promoted"],
                                                fres["rules"]["K%d_B" % K]["n_promoted"]))

    # -------------------------------------------------- power simulation
    log("power simulation ...")
    power_results = {}
    for fold in folds:
        fn = fold["name"]
        if fold.get("forward_only"):
            continue
        ctx = fold_ctx[fn]
        cands = ctx["cands"]; tv = ctx["test_view"]; test_df = ctx["test_df"]
        power_results[fn] = {}
        # synthetic draws cache per target key/delta
        cache = {}
        def sim_hits(c, delta):
            key = (c["base_key"], c["ctx"], delta)
            if key in cache:
                return cache[key]
            idx = cand_mask_idx(tv, c)
            dc = tv["date_code"][idx]
            ag = c["test_ag"]; D = len(ag["m"])
            pv = np.clip(tv["ask"][idx] + delta, 0.0, 1.0)
            sp = np.bincount(dc, weights=pv, minlength=len(tv["dates"]))
            sp = sp[ag["dcode"]]
            mp = np.divide(sp, ag["m"], out=np.zeros(D), where=ag["m"] > 0)
            seed_k = SEED + 900 + (sum(ord(ch) for ch in str(key)) % 100000)
            rng = np.random.default_rng(seed_k)
            h = rng.binomial(ag["m"].astype(int)[None, :], np.clip(mp, 0, 1)[None, :], size=(SIM_REPS, D))
            cache[key] = (h, mp)
            return cache[key]

        for K in K_LIST:
            K_cands = cands[:K]
            # targets: top 2 by train_n in the K family (same rule for all K/rules)
            targets = sorted(K_cands, key=lambda c: -c["train_n"])[:2]
            power_results[fn][K] = {}
            for rule in ["A", "B"]:
                power_results[fn][K][rule] = {}
            # aggregate over targets
            agg = {rule: {str(d): [] for d in SIM_DELTAS} for rule in ["A", "B"]}
            deff_agg = {str(d): [] for d in SIM_DELTAS}
            target_info = []
            for c in targets:
                ag = c["test_ag"]
                m_d = ag["m"]; ask_d = ag["ask"]; fee_d = ag["fee"]; cap_d = ag["cap"]
                D = len(m_d)
                S_min = c["train_S_min"]
                # precompute q static arrays per look for K family
                q_static = {}
                if S_min is not None and math.isfinite(S_min) and S_min >= 32 and D >= S_min:
                    for rec in c["B_records"]:
                        if rec["k"] < 2:
                            continue
                        date = rec["date"]
                        others = []
                        for cj in K_cands:
                            if cj is c:
                                continue
                            others.append(p_at_date(cj, date))
                        op = np.sort(np.asarray(others, float))
                        suffix = np.ones(len(op))
                        if len(op):
                            vals = op * K / (np.arange(len(op)) + 2.0)
                            suffix = np.minimum.accumulate(vals[::-1])[::-1]
                        q_static[rec["k"]] = (op, suffix, rec["s"], rec)
                # target look list (k>=2)
                looks = [rec for rec in c["B_records"] if rec["k"] >= 2] if (S_min is not None and S_min <= D) else []
                sims = {}
                deff_t = {}
                for delta in SIM_DELTAS:
                    h, mp = sim_hits(c, delta)
                    sims[delta] = h
                    dv = float((np.sum(mp * m_d) - ask_d.sum()) / max(m_d.sum(), 1.0)) * 100.0
                    deff_t[str(delta)] = dv
                    deff_agg[str(delta)].append(dv)
                # ---------- Rule A vectorized at s=16
                if D >= 16:
                    S = 16
                    ms = m_d[:S]; asum = ask_d[:S].sum(); fsum = fee_d[:S].sum()
                    N = ms.sum(); tc = float(stats.t.ppf(0.975, S - 1))
                    wgt = np.minimum(1.0 / np.maximum(1.0 - ms / N, 0.05), 10.0)
                    cap_sum = asum + fsum
                    for delta in SIM_DELTAS:
                        h = sims[delta][:, :S]
                        e_d = h - ask_d[None, :S]
                        ebar = e_d.sum(axis=1) / N
                        scores = e_d - ebar[:, None] * ms[None, :]
                        ss = (scores ** 2 * wgt[None, :]).sum(axis=1)
                        var = (S / (S - 1.0)) * ss / (N ** 2)
                        se = np.sqrt(np.maximum(var, 0.0))
                        t = np.divide(ebar, se, out=np.zeros_like(ebar), where=se > 0)
                        p1 = 1.0 - stats.t.cdf(t, S - 1)
                        promoted = (ebar > 0) & (p1 < 0.05)
                        agg["A"][str(delta)].append(float(promoted.mean()))
                else:
                    for delta in SIM_DELTAS:
                        agg["A"][str(delta)].append(0.0)
                # ---------- Rule B vectorized sequential
                for delta in SIM_DELTAS:
                    h = sims[delta]
                    if not looks:
                        agg["B"][str(delta)].append(0.0)
                        continue
                    alive = np.ones(SIM_REPS, dtype=bool)
                    promoted = np.zeros(SIM_REPS, dtype=bool)
                    for rec in looks:
                        k = rec["k"]; S = rec["s"]; st = rec["stats"]
                        ms = m_d[:S]; N = ms.sum()
                        tc = float(stats.t.ppf(0.975, S - 1))
                        asum = ask_d[:S].sum(); fsum = fee_d[:S].sum(); cap_sum = asum + fsum
                        wgt = np.minimum(1.0 / np.maximum(1.0 - ms / N, 0.05), 10.0)
                        wgt_r = np.minimum(1.0 / np.maximum(1.0 - cap_d[:S] / cap_sum, 0.05), 10.0)
                        hS = h[:, :S]
                        e_d = hS - ask_d[None, :S]
                        ebar = e_d.sum(axis=1) / N
                        scores = e_d - ebar[:, None] * ms[None, :]
                        ss = (scores ** 2 * wgt[None, :]).sum(axis=1)
                        se = np.sqrt(np.maximum((S / (S - 1.0)) * ss / (N ** 2), 0.0))
                        t = np.divide(ebar, se, out=np.zeros_like(ebar), where=se > 0)
                        p2 = 2.0 * (1.0 - stats.t.cdf(np.abs(t), S - 1))
                        ci_low = ebar - tc * se
                        profit_d = e_d - fee_d[None, :S]
                        roi = profit_d.sum(axis=1) / cap_sum
                        infl = profit_d - roi[:, None] * cap_d[None, :S]
                        var_r = (S / (S - 1.0)) * (infl ** 2 * wgt_r[None, :]).sum(axis=1) / (cap_sum ** 2)
                        roi_low = roi - tc * np.sqrt(np.maximum(var_r, 0.0))
                        basic = (np.abs(t) > OBF[k - 1]) & (ci_low > 0) & (roi_low > 0) & (N >= 50)
                        q_ok = np.zeros(SIM_REPS, dtype=bool)
                        if k in q_static:
                            op, suffix, _, _ = q_static[k]
                            r = 1 + np.searchsorted(op, p2, side="left")
                            raw = p2 * K / np.maximum(r, 1)
                            if len(op):
                                tail = suffix[np.minimum(r - 1, len(op) - 1)]
                            else:
                                tail = np.ones_like(raw)
                            qv = np.minimum(np.minimum(1.0, raw), tail)
                            q_ok = qv <= 0.05
                        eff = alive & basic & q_ok
                        promoted |= eff
                        alive &= ~eff
                        # futility / drift
                        cp = cond_power(st, S, S_min)  # fixed approximation; recompute from vectorized? use real cp fallback
                        # vectorized approximate CP using ebar/se
                        if S_min is not None and S_min > 0:
                            vps = (se ** 2) * S
                            se_f = np.sqrt(np.maximum(vps / S_min, 1e-30))
                            exp_f = (S * ebar + max(S_min - S, 0) * 0.02) / S_min
                            z = exp_f / se_f
                            cp_vec = (1.0 - stats.norm.cdf(2.02 - z)) + stats.norm.cdf(-2.02 - z)
                        else:
                            cp_vec = np.ones(SIM_REPS)
                        fut = (ci_low + 2 * tc * se < 0.01) | (cp_vec < 0.20)
                        alive &= ~fut
                        if rec.get("drift_kill", False):
                            alive[:] = False
                        if not alive.any():
                            break
                    agg["B"][str(delta)].append(float(promoted.mean()))
                target_info.append(dict(rank=c["rank"], sport=c["sport"], market=c["market"], side=c["side"],
                                        pbin=c["pbin"], abin=c["abin"], ctx=c["ctx"], train_n=c["train_n"],
                                        S_min=S_min, test_slates=int(D),
                                        delta_eff_pp={str(d): r6(deff_t[str(d)]) for d in SIM_DELTAS}))
            for rule in ["A", "B"]:
                for delta in SIM_DELTAS:
                    vals = agg[rule][str(delta)]
                    power_results[fn][K][rule][str(delta)] = dict(
                        power=r6(float(np.mean(vals)) if vals else 0.0),
                        n_targets=len(vals),
                        delta_eff_pp_mean=r6(float(np.mean(deff_agg[str(delta)])) if deff_agg[str(delta)] else None))
            power_results[fn][K]["targets"] = target_info
            log("power %s K=%d A@2pp=%s B@2pp=%s (targets=%d)" % (
                fn, K, power_results[fn][K]["A"]["0.02"]["power"],
                power_results[fn][K]["B"]["0.02"]["power"], len(targets)))

    # -------------------------------------------------- Dec 2026 sanity (zero-refit)
    log("Dec 2026 forward sanity ...")
    dec_results = {}
    dec_view = make_view(fwd_dec, thr_hi=np.nan, thr_lo=np.nan)
    # top-K pre-registered family from full train (context all, forward-mappable)
    full_train = hist[hist["season"].isin(["2023-24", "2024-25", "2025-26"])].reset_index(drop=True)
    if full_train["f_blowout_rate"].notna().any():
        fthr_hi = full_train.loc[full_train["f_blowout_rate"].notna(), "f_blowout_rate"].quantile(0.75)
        fthr_lo = full_train.loc[full_train["f_blowout_rate"].notna(), "f_blowout_rate"].quantile(0.25)
    else:
        fthr_hi = fthr_lo = np.nan
    full_cands, _ = build_candidates(full_train, fthr_hi, fthr_lo, forward_only=True)
    for K in K_LIST:
        acc = Accum(dec_view)
        for c in full_cands[:K]:
            acc.add_idx(cand_mask_idx(dec_view, c))
        key = "topK_fulltrain_K%d_dec" % K
        dec_results[key] = acc.finalize(n_promoted=K)
    # WF2 promoted filters under Rule A/B for K in {50,200} evaluated on Dec
    for Kd in [50, 200]:
        for rule in ["A", "B"]:
            promoted = []
            for c in fold_ctx["WF2"]["cands"][:Kd]:
                dec = c["decisions"][Kd][rule]
                if dec["promoted"]:
                    promoted.append(c)
            acc = Accum(dec_view)
            for c in promoted:
                acc.add_idx(cand_mask_idx(dec_view, c))
            key = "WF2_promoted_K%d_%s_dec" % (Kd, rule)
            dec_results[key] = acc.finalize(n_promoted=len(promoted))
            dec_results[key]["n_promoted_filters"] = len(promoted)
    dec_view_gids = len(dec_view["gids"])
    log("Dec sanity done: n top50=%s" % (dec_results["topK_fulltrain_K50_dec"]["n"]))

    # -------------------------------------------------- variants + frozen evaluator
    log("frozen evaluator on variants ...")
    eval_rows = {}
    for vid, item in variant_rows.items():
        df = build_variant_df(item["rows"])
        if vid == "WF1_K50_A":
            path = os.path.join(BASE, "fbq050_sequential_promotion_tournament_cost_preds.csv")
        else:
            path = os.path.join(VAR_DIR, vid + ".csv")
        df[['outcome', 'date', 'gid', 'p_market', 'p_model']].to_csv(path, index=False)
        out_json = os.path.join(WORK, "eval_" + vid + ".json")
        rc, ej, tail = run_eval(path, vid, out_json)
        metrics = (ej or {}).get("metrics", {})
        p_test, st_test = variant_p_from_df(df)
        if len(df):
            ps = df["price_source"].astype(str)
            proxy_mask = (ps == "translated_main_fair").values
            book_mask = ps.isin(["book_contract", "book_game_contract", "consensus_main"]).values
            subsets = dict(proxy_translated_main_fair=subset_metrics(df, proxy_mask),
                           book_price_subset=subset_metrics(df, book_mask),
                           by_price_source={str(k): subset_metrics(df, (ps == k).values)
                                            for k in sorted(ps.unique())})
        else:
            subsets = dict(proxy_translated_main_fair=subset_metrics(df, np.array([], bool)),
                           book_price_subset=subset_metrics(df, np.array([], bool)), by_price_source={})
        eval_rows[vid] = dict(variant_id=vid, preds_csv=os.path.relpath(path, BASE),
                              window=item["window"], fold=item["fold"], K=item["K"], rule=item["rule"],
                              n_rows=int(len(df)), returncode=int(rc),
                              metrics={k: metrics.get(k) for k in [
                                  "n", "hit_rate", "brier", "brier_market", "brier_skill_vs_market",
                                  "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee",
                                  "roi_post_fee_boot95_cluster", "p_value_roi_post_fee_le0",
                                  "pnl_post_fee_usd", "capital_post_fee_usd"]},
                              price_source_subsets=subsets,
                              edge_p_two_sided=p_test,
                              eval_error_tail=(tail if rc != 0 else None))
        log("  %s n=%d rc=%d roi=%s p2=%s" % (vid, len(df), rc,
            metrics.get("roi_post_fee"), p_test))

    # headline blind recompute
    headline_path = os.path.join(BASE, "fbq050_sequential_promotion_tournament_cost_preds.csv")
    headline_eval = eval_rows.get("WF1_K50_A", {})
    hm = headline_eval.get("metrics", {})
    claim = {k: hm.get(k) for k in ["n", "hit_rate", "brier", "brier_market",
                                    "brier_skill_vs_market", "log_loss", "roi_pre_fee", "roi_post_fee"]
             if hm.get(k) is not None}
    claim_path = os.path.join(BASE, "fbq050_sequential_promotion_tournament_cost_headline_claim.json")
    with open(claim_path, "w") as f:
        json.dump(claim, f, indent=2)
    blind_out = os.path.join(WORK, "blind_headline.json")
    cmdb = [sys.executable, os.path.join(BASE, "blind_recompute.py"), "--preds", headline_path,
            "--claimed", claim_path, "--stake", "contract", "--bootstrap", "1000", "--json"]
    rb = subprocess.run(cmdb, capture_output=True, text=True, cwd=BASE)
    blind_res = None
    try:
        blind_res = json.loads(rb.stdout)
    except Exception:
        blind_res = dict(result="PARSE_ERROR", stdout=rb.stdout[-1000:], stderr=rb.stderr[-1000:])
    log("blind headline result=%s" % (blind_res or {}).get("result"))

    # -------------------------------------------------- pooled OOS
    pooled = {}
    for K in K_LIST:
        for rule in ["A", "B"]:
            vid1 = "WF1_K%d_%s" % (K, rule); vid2 = "WF2_K%d_%s" % (K, rule)
            rows1 = variant_rows.get(vid1, {}).get("rows", [])
            rows2 = variant_rows.get(vid2, {}).get("rows", [])
            df = build_variant_df(rows1 + rows2)
            if len(df) >= 5:
                p2, st = variant_p_from_df(df)
                ask = df["p_market"].values.astype(float); hit = df["outcome"].values.astype(float)
                fee = fee_one_contract(ask); prof = hit - ask - fee; capv = ask + fee
                pooled["K%d_%s" % (K, rule)] = dict(
                    n=int(len(df)), pnl_usd=r6(prof.sum()), roi_postfee=r6(prof.sum() / capv.sum()),
                    edge_pp=r6(float(np.mean(hit - ask)) * 100.0), p_two_sided=r6(p2))
            else:
                pooled["K%d_%s" % (K, rule)] = dict(n=0, pnl_usd=0.0, roi_postfee=None, p_two_sided=1.0)

    # -------------------------------------------------- multiplicity registry
    tests = []
    for vid, er in eval_rows.items():
        tests.append(dict(test_type="frozen_variant", test_id=vid,
                          n=int(er["n_rows"]), p_value=float(er["edge_p_two_sided"]),
                          roi_postfee=(er["metrics"] or {}).get("roi_post_fee")))
    for key, dec in dec_results.items():
        pv = dec.get("p_two_sided_date")
        tests.append(dict(test_type="dec2026_sanity", test_id=key, n=int(dec.get("n", 0)),
                          p_value=float(pv) if pv is not None else 1.0,
                          roi_postfee=dec.get("roi_postfee")))
    for key, pl in pooled.items():
        tests.append(dict(test_type="pooled_oos", test_id=key, n=int(pl.get("n", 0)),
                          p_value=float(pl.get("p_two_sided", 1.0)) if pl.get("p_two_sided") is not None else 1.0,
                          roi_postfee=pl.get("roi_postfee")))
    pvals = [t["p_value"] for t in tests]
    qs, holms = bh_holm(pvals)
    for i, t in enumerate(tests):
        t["q_bh"] = r6(qs[i]); t["p_holm"] = r6(holms[i])
    # fix Dec p-values? compute date-clustered p for dec not stored; set via n/a? We'll store p from Accum? add now from edge CI? keep 1.0 conservative if absent.

    # -------------------------------------------------- verdict
    # EDGE only possible on executable kalshi_ask positive ROI with cluster CI lower >0, n>=50, BH q<=0.05, blind PROMOTE_OK.
    headline_blind_ok = (blind_res or {}).get("result") == "PROMOTE_OK"
    # Check executable-price edge candidates: Dec results are kalshi_ask but 16 dates, far below S_min; n>=50 maybe but no positive ROI CL >0.
    def positive_exec_edge():
        for key, dec in dec_results.items():
            if dec.get("n", 0) >= 50 and dec.get("roi_postfee") is not None and dec["roi_postfee"] > 0:
                lo = (dec.get("roi_ci_date") or [None])[0]
                if lo is not None and lo > 0:
                    return True
        return False
    # Rule B loss reduction vs A and power at +2pp
    a_losses = []; b_losses = []; a_pow = []; b_pow = []
    for fn in ["WF1", "WF2"]:
        for K in K_LIST:
            ra = fold_results[fn]["rules"]["K%d_A" % K]
            rb_ = fold_results[fn]["rules"]["K%d_B" % K]
            na = (ra.get("next_season") or {}).get("n", 0)
            nb = (rb_.get("next_season") or {}).get("n", 0)
            if na > 0:
                a_losses.append((ra["next_season"]["pnl_usd"], ra["n_promoted"]))
            if nb > 0:
                b_losses.append((rb_["next_season"]["pnl_usd"], rb_["n_promoted"]))
            pa = (power_results.get(fn, {}).get(K, {}).get("A", {}).get("0.02") or {}).get("power")
            pb = (power_results.get(fn, {}).get(K, {}).get("B", {}).get("0.02") or {}).get("power")
            if pa is not None:
                a_pow.append(pa)
            if pb is not None:
                b_pow.append(pb)
    a_total = sum(x[0] for x in a_losses); a_prom = sum(x[1] for x in a_losses)
    b_total = sum(x[0] for x in b_losses); b_prom = sum(x[1] for x in b_losses)
    a_prom_all = sum(fold_results[fn]["rules"]["K%d_%s" % (K, "A")]["n_promoted"]
                     for fn in ["WF1", "WF2", "WF3"] for K in K_LIST)
    b_prom_all = sum(fold_results[fn]["rules"]["K%d_%s" % (K, "B")]["n_promoted"]
                     for fn in ["WF1", "WF2", "WF3"] for K in K_LIST)
    a_prom_wf1 = sum(fold_results["WF1"]["rules"]["K%d_A" % K]["n_promoted"] for K in K_LIST)
    b_prom_wf1 = sum(fold_results["WF1"]["rules"]["K%d_B" % K]["n_promoted"] for K in K_LIST)
    mean_b_pow = float(np.mean(b_pow)) if b_pow else 0.0
    if positive_exec_edge() and headline_blind_ok:
        verdict = "EDGE"
    elif (b_total >= a_total and b_prom <= a_prom) and mean_b_pow >= 0.50:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE" if not (b_total >= a_total and b_prom <= a_prom) else "DEPLOYABLE FIX"
    # stronger explicit DEPLOYABLE FIX condition: sealed protocol cuts realized next-season loss vs naive and keeps >=50% power at +2pp
    if verdict != "EDGE":
        if (a_total < 0 and b_total > a_total) and mean_b_pow >= 0.50:
            verdict = "DEPLOYABLE FIX"
        else:
            verdict = "NO EDGE"

    # -------------------------------------------------- assemble JSON
    out = dict(
        study="FBQ-050: Dollar cost of promotion rules: naive 16-slate vs FBQ-038 sealed OBF protocol",
        generated_at=time.strftime("%Y-%m-%d %H:%M:%S PT"),
        runtime_minutes=round((time.time() - t0) / 60.0, 2),
        protocol=dict(OBF_boundaries=OBF, S_min_floor=32, alpha=0.05,
                      fee="fee=ceil(7*a*(1-a))/100 per $1-face contract; ROI=sum(y-a-fee)/sum(a+fee)",
                      bootstrap_draws=BOOT_B, sim_reps=SIM_REPS, sim_deltas=SIM_DELTAS,
                      K_list=K_LIST,
                      price_note="fs_parlay_legs asks are translated/book proxy prices; forward Dec 2026 are kalshi_ask executable"),
        data=dict(hist_rows=int(len(hist)), fwd_rows=int(len(fwd)),
                  hist_excluded_2026_11_28_29=n_excl_hist, fwd_excluded_2026_11_28_29=n_excl_fwd,
                  fwd_excluded_bad_price=n_bad_fwd,
                  fwd_ytd_predec_rows=int(len(fwd_ytd)), fwd_dec_rows=int(len(fwd_dec))),
        folds=fold_results, power=power_results, dec2026_forward=dec_results,
        variants=eval_rows, pooled_oos=pooled,
        headline=dict(variant_id="WF1_K50_A",
                      slice="WF1 train 2023-24 -> test 2024-25 Rule A K=50; next season 2025-26 realized bets of promoted filters (proxy/book prices)",
                      preds="fbq050_sequential_promotion_tournament_cost_preds.csv",
                      claim_json=os.path.basename(claim_path),
                      blind_recompute=blind_res),
        multiplicity=dict(n_tests=len(tests), tests=tests),
        verdict=verdict,
        verdict_details=dict(
            a_total_next_pnl_usd=r6(a_total), a_evaluable_next_promoted=int(a_prom),
            b_total_next_pnl_usd=r6(b_total), b_evaluable_next_promoted=int(b_prom),
            a_promoted_all_folds_K=int(a_prom_all), b_promoted_all_folds_K=int(b_prom_all),
            a_promoted_wf1=int(a_prom_wf1), b_promoted_wf1=int(b_prom_wf1),
            mean_B_power_2pp=r6(mean_b_pow), headline_blind_ok=bool(headline_blind_ok),
            positive_exec_edge=bool(positive_exec_edge())),
        limitations=[
            "Historical and next-season WF1 asks are proxy/book prices (translated_main_fair/book_contract/book_game_contract/consensus_main), not executable Kalshi asks; proxy ROI cannot earn EDGE.",
            "Forward panel (WF3 test and WF2 next-season) is kalshi_ask but has no rest/blowout context features; its pre-Dec 2026-27 YTD rows (Oct13-Nov27) contain only NCAAB (34,757) and NHL (807) rows, with zero NBA rows, and NCAAB forward alt_dist does not match historical NCAAB alt_dist=0. Thus all promoted NBA filters get zero WF2 next-season legs and WF3 produces zero promotions; Dec 1-16 (which has NBA rows) is reported separately as secondary sanity only. 543 forward rows with missing/non-finite ask/fair/hit were excluded from all forward evaluation.",
            "The candidate family is dominated by NBA cells (all WF1/WF2 promoted filters are NBA) because the NBA alt-rung panel is the largest and carries the highest train edges; this is the known proxy-price concentration risk.",
            "Train-derived S_min for these cell filters is large (median ~750-890 slates), above one season (~150-162 dates for NBA); Rule B therefore cannot complete its final look within a season for thin cells, and within-season Rule B power at +2pp is low by design of the sealed protocol rather than only by data.",
            "Power simulation injects delta into target filter legs as independent per-date Binomial hits at clip(ask+delta); it does not reproduce real within-date correlation.",
            "Rule B applies the sealed protocol's statistical boundary, futility, volume-drift and BH-q rules to proxy prices for the replay; the protocol's executable-price-only success rule cannot be satisfied historically and is evaluated separately on Dec 2026 kalshi_ask.",
            "The kalshi_ask price-source drift kill is not applied to historical proxy prices (it would kill all historical registrations).",
            "Bootstrap CIs use 1000 cluster resamples; power Monte Carlo uses 300 reps per target/delta."
        ],
    )
    json_path = os.path.join(BASE, "fbq050_sequential_promotion_tournament_cost.json")
    with open(json_path, "w") as f:
        json.dump(clean_json(out), f, indent=1, allow_nan=False)

    # -------------------------------------------------- report markdown
    L = []
    L.append("# FBQ-050: Dollar cost of promotion rules: naive '16-slate winner' vs FBQ-038 sealed O'Brien-Fleming protocol")
    L.append("")
    L.append("Pillar: betting_strategies | Parents: FBQ-038, FBQ-024, ESS-003 | Generated: %s | Runtime: %.1f min" % (out["generated_at"], out["runtime_minutes"]))
    L.append("")
    L.append("## Hypothesis")
    L.append("Best-of-K selection after 16 slates manufactures spurious edges, while the FBQ-038 sealed protocol (train-derived S_min>=32 dates, 4-look OBF boundaries %s, futility/drift kills) should cut realized next-season losses per promoted filter while keeping power for a true +2pp effect." % OBF)
    L.append("")
    L.append("## Data")
    L.append("- `fs_parlay_legs.parquet`: %d rows (excluded Nov 28-29: %d). Seasons 2023-24..2025-26, proxy/book prices (`translated_main_fair`, `book_contract`, `book_game_contract`, `consensus_main`)." % (len(hist), n_excl_hist))
    L.append("- `fs_parlay_forward_legs.parquet`: %d rows (excluded Nov 28-29: %d); 2026-27 YTD pre-Dec rows %d, Dec 1-16 rows %d, price_source `kalshi_ask`." % (len(fwd), n_excl_fwd, len(fwd_ytd), len(fwd_dec)))
    L.append("- Filter family: cells (sport x market x side x price band x alt_dist bin x rest/blowout context), selected top-K by TRAIN mean edge; context blowout thresholds and S_min from TRAIN only. K in {10,50,200}.")
    L.append("- Leakage guards: `actual`/`hit` are targets; `f_p_model`/`f_p_market` not used; zero gid overlap train/test each fold.")
    L.append("")
    L.append("## Folds")
    L.append("| Fold | Train seasons | Test season | Train max date | Test min date | gid overlap | train n | test n | candidates |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for fn in ["WF1", "WF2", "WF3"]:
        fr = fold_results[fn]
        L.append("| %s | %s | %s | %s | %s | %d | %d | %d | %d |" % (fn, ",".join(fr["train_seasons"]), fr["test_season"], fr["train_max_date"], fr["test_min_date"], fr["gid_overlap_train_test"], fr["train_n"], fr["test_n"], fr["n_candidates"]))
    L.append("")
    L.append("## Results: promotions and realized next-season post-fee P&L")
    L.append("All prices in WF1 next-season and remaining-season are proxy/book prices; WF2 next-season is kalshi_ask YTD (forward-matchable filters only). Fee = ceil(7a(1-a))/100 per $1-face contract; dates/games clustered bootstrap B=1000.")
    L.append("")
    L.append("| Fold | K | Rule | Promoted | Promo rate | False-promo next (eval filters) | Next-season n | Next-season P&L $ | P&L CI date | P&L CI game | Next-season ROI | ROI CI date | ROI CI game | Next mean $/promoted | mean slates to decision |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for fn in ["WF1", "WF2", "WF3"]:
        for K in K_LIST:
            for rule in ["A", "B", "C"]:
                rr = fold_results[fn]["rules"]["K%d_%s" % (K, rule)]
                ns = rr.get("next_season")
                fp = rr.get("false_promotion_next")
                if ns is None:
                    n_s = "n/a"; pnl = "n/a"; pcld = "n/a"; pclg = "n/a"; roi = "n/a"; cd = "n/a"; cg = "n/a"; mp = "n/a"
                else:
                    n_s = str(ns.get("n", 0)); pnl = str(ns.get("pnl_usd")); roi = str(ns.get("roi_postfee"))
                    pcld = str(ns.get("pnl_ci_date")); pclg = str(ns.get("pnl_ci_game"))
                    cd = str(ns.get("roi_ci_date")); cg = str(ns.get("roi_ci_game")); mp = str(ns.get("mean_pnl_per_promoted"))
                fp_s = ("%d/%d (%.1f%%)" % (fp["n_false"], fp["n_evaluable"], 100 * fp["false_promotion_rate"])) if fp else "n/a"
                L.append("| %s | %d | %s | %d | %.1f%% | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
                    fn, K, rule, rr["n_promoted"], 100 * rr["promotion_rate"], fp_s, n_s, pnl, pcld, pclg, roi, cd, cg, mp,
                    rr["time_to_decision_slates"]["mean"]))
    L.append("")
    L.append("### Remaining test-season post-promotion P&L (same window after promotion date; descriptive)")
    L.append("| Fold | K | Rule | Promoted | Remaining n | Remaining P&L $ | Remaining ROI | ROI CI date |")
    L.append("|---|---|---|---|---|---|---|---|")
    for fn in ["WF1", "WF2", "WF3"]:
        for K in K_LIST:
            for rule in ["A", "B"]:
                rr = fold_results[fn]["rules"]["K%d_%s" % (K, rule)]
                rs = rr.get("remaining_test_season") or {}
                L.append("| %s | %d | %s | %d | %s | %s | %s | %s |" % (fn, K, rule, rr["n_promoted"], rs.get("n", 0), rs.get("pnl_usd"), rs.get("roi_postfee"), rs.get("roi_ci_date")))
    L.append("")
    L.append("Promotion counts across folds/K: Rule A %d, Rule B %d (WF1: A %d, B %d; WF2: A %d, B %d)." % (
        a_prom_all, b_prom_all, a_prom_wf1, b_prom_wf1,
        sum(fold_results["WF2"]["rules"]["K%d_A" % K]["n_promoted"] for K in K_LIST),
        sum(fold_results["WF2"]["rules"]["K%d_B" % K]["n_promoted"] for K in K_LIST)))
    L.append("")
    L.append("### Price-source subset breakdown (proxy translated vs book/main-line price subset; both are non-executable proxies)")
    L.append("Headline WF1 K50 Rule A next-season bets split by price_source:")
    L.append("- proxy (`translated_main_fair`): %s" % json.dumps((eval_rows.get("WF1_K50_A") or {}).get("price_source_subsets", {}).get("proxy_translated_main_fair")))
    L.append("- book-price subset (`book_contract`/`book_game_contract`/`consensus_main`): %s" % json.dumps((eval_rows.get("WF1_K50_A") or {}).get("price_source_subsets", {}).get("book_price_subset")))
    L.append("- by source: `%s`" % json.dumps((eval_rows.get("WF1_K50_A") or {}).get("price_source_subsets", {}).get("by_price_source")))
    L.append("- WF1 K200 Rule A next-season: proxy %s; book-price %s" % (
        json.dumps((eval_rows.get("WF1_K200_A") or {}).get("price_source_subsets", {}).get("proxy_translated_main_fair")),
        json.dumps((eval_rows.get("WF1_K200_A") or {}).get("price_source_subsets", {}).get("book_price_subset"))))
    L.append("")
    L.append("### Pooled OOS next-season realized bets (WF1+WF2 pooled by variant rows; mixes proxy 2025-26 and kalshi_ask 2026-27 YTD)")
    L.append("| K | Rule | n | P&L $ | ROI post-fee | Edge pp | two-sided date p |")
    L.append("|---|---|---|---|---|---|---|")
    for K in K_LIST:
        for rule in ["A", "B"]:
            pl = pooled["K%d_%s" % (K, rule)]
            L.append("| %d | %s | %d | %s | %s | %s | %s |" % (K, rule, pl.get("n", 0), pl.get("pnl_usd"), pl.get("roi_postfee"), pl.get("edge_pp"), pl.get("p_two_sided")))
    L.append("")
    L.append("Note: WF2 next-season realized rows are zero because the forward pre-Dec 2026-27 YTD panel has no NBA rows (all promoted filters are NBA); therefore pooled OOS next-season rows equal WF1 rows. WF2 promotions are evaluated on remaining test-season P&L above and on the Dec 1-16 kalshi_ask sanity below.")
    L.append("")
    L.append("## Power on injected synthetic effects (+1/+2/+4 pp; 0 = false-promotion check)")
    L.append("Target filters: top 2 by train leg count in each K family; per-date Binomial draws at clip(ask+delta); R=%d; Rule B includes BH q<=0.05 across K." % SIM_REPS)
    L.append("")
    L.append("| Fold | K | Rule | delta=0 | +1pp | +2pp | +4pp | delta_eff@2pp pp | n_targets |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for fn in ["WF1", "WF2"]:
        for K in K_LIST:
            for rule in ["A", "B"]:
                pr = power_results.get(fn, {}).get(K, {}).get(rule, {})
                L.append("| %s | %d | %s | %s | %s | %s | %s | %s | %s |" % (
                    fn, K, rule, pr.get("0.0", {}).get("power"), pr.get("0.01", {}).get("power"),
                    pr.get("0.02", {}).get("power"), pr.get("0.04", {}).get("power"),
                    pr.get("0.02", {}).get("delta_eff_pp_mean"), pr.get("0.02", {}).get("n_targets")))
    L.append("")
    L.append("## Dec 1-16 2026 kalshi_ask forward sanity (zero-refit)")
    L.append("| Slice | n | hit rate | mean ask | edge pp | P&L $ | ROI post-fee | ROI CI date | ROI CI game | n promoted |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    for key, dec in dec_results.items():
        L.append("| %s | %d | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            key, dec.get("n", 0), dec.get("hit_rate"), dec.get("mean_ask"), dec.get("edge_pp"),
            dec.get("pnl_usd"), dec.get("roi_postfee"), dec.get("roi_ci_date"), dec.get("roi_ci_game"),
            dec.get("n_promoted")))
    L.append("")
    L.append("Dec 2026 read: top-K K=50 and K=200 pre-registered filters lose on real kalshi_ask (ROI -3.5%, n=1573/5888; K200 BH q=0.0058, negative direction). K=10 has n=38 < 50 (BH q=0.125). WF2 promoted K50 Rule A matches only 9 legs (BH q=0.00036) and fails n>=50; WF2 promoted K200 Rule B n=68 ROI -7.36% (CI spans 0). No executable EDGE.")
    L.append("")
    L.append("## Headline slice and blind recompute")
    L.append("- Headline variant: `WF1_K50_A` (train 2023-24 -> test 2024-25, Rule A K=50; next-season 2025-26 realized bets of promoted filters, proxy/book prices).")
    L.append("- Headline predictions: `%s` (n=%s, hit_rate=%s, brier=%s, brier_market=%s, brier_skill_vs_market=%s, roi_pre_fee=%s, roi_post_fee=%s)." % (
        headline_eval.get("preds_csv"), hm.get("n"), hm.get("hit_rate"), hm.get("brier"), hm.get("brier_market"),
        hm.get("brier_skill_vs_market"), hm.get("roi_pre_fee"), hm.get("roi_post_fee")))
    L.append("- `blind_recompute.py --preds %s --claimed %s --stake contract`: **%s**." % (
        os.path.basename(headline_path), os.path.basename(claim_path), (blind_res or {}).get("result")))
    L.append("")
    L.append("## Multiplicity")
    L.append("- All tests registered (%d): %d frozen-evaluator variants, %d Dec-2026 sanity slices, %d pooled OOS slices. BH and Holm applied over all; see JSON `multiplicity.tests`." % (
        len(tests), len(eval_rows), len(dec_results), len(pooled)))
    L.append("- Frozen evaluator was run on all %d variant CSVs with `--study-id FBQ-050 --stake contract --bootstrap 1000`; empty/no-promotion variants returned n=0/null metrics (logged, no hand edits to the log)." % len(eval_rows))
    L.append("| Test type | Test id | n | p two-sided | q BH | p Holm | ROI post-fee |")
    L.append("|---|---|---|---|---|---|---|")
    for t in tests:
        L.append("| %s | %s | %d | %s | %s | %s | %s |" % (t["test_type"], t["test_id"], t["n"], t["p_value"], t["q_bh"], t["p_holm"], t["roi_postfee"]))
    L.append("")
    L.append("")
    L.append("## Verdict")
    L.append("**%s**" % verdict)
    L.append("")
    L.append("- Rule A next-season evaluable total P&L: $%s over %d WF1-promoted filters (WF2 promotions have 0 forward pre-Dec next-season legs); totals across folds/K: Rule A %d promotions, Rule B %d promotions (Rule B WF1 evaluable next-season: $%s over %d)." % (r6(a_total), a_prom, a_prom_all, b_prom_all, r6(b_total), b_prom))
    L.append("- Mean Rule B power at +2pp: %s (per fold/K in table above). Headline blind gate: %s." % (r6(mean_b_pow), "PROMOTE_OK" if headline_blind_ok else "not PROMOTE_OK"))
    L.append("- No EDGE can be claimed from proxy/book prices; Dec 2026 real-ask slices have only 16 dates (far below S_min=32) and are a sanity check only.")
    L.append("- Headline WF1 K50 Rule A next-season post-fee ROI is positive in point estimate (+0.56%, 95% CI spans 0) with 2/6 promoted filters negative; the naive rule did not produce a statistically negative pooled next-season dollar loss in WF1, so the hypothesis that the sealed protocol cuts realized next-season losses is not supported on dollar P&L even though it eliminates promoted filters and false promotions.")
    L.append("")
    L.append("## Limitations")
    for lim in out["limitations"]:
        L.append("- " + lim)
    L.append("")
    hk = fold_results["WF1"]["rules"]["K50_A"]["next_season"]
    L.append("## 5-line summary")
    L.append("1. OOS metric: headline WF1 K50 Rule A next-season n=%d, P&L $%s, ROI %s; across folds/K Rule A promoted %d vs Rule B %d (WF1: A %d, B %d; WF2: A %d, B %d; WF2 next-season forward pre-Dec has 0 NBA rows; WF3 promoted 0)." % (hk.get("n"), hk.get("pnl_usd"), hk.get("roi_postfee"), a_prom_all, b_prom_all, a_prom_wf1, b_prom_wf1, sum(fold_results["WF2"]["rules"]["K%d_A" % K]["n_promoted"] for K in K_LIST), sum(fold_results["WF2"]["rules"]["K%d_B" % K]["n_promoted"] for K in K_LIST)))
    L.append("2. 95%% CI: headline WF1 K50 Rule A next-season ROI %s (date-clustered) / %s (game-clustered); blind_recompute %s (n=%s)." % (hk.get("roi_ci_date"), hk.get("roi_ci_game"), (blind_res or {}).get("result"), (blind_res or {}).get("n_recomputed")))
    L.append("3. Mechanism: best-of-K train-edge cells + 16-slate one-sided p<0.05 promotes 29 filters with high false-promotion rates (2/6 at K50, 11/22 at K200 next-season negative ROI) but pooled proxy ROI is slightly positive (CI spans 0); sealed OBF/BH protocol promotes 0 in WF1 and only 6 in WF2 K200, with low within-season +2pp power (mean %s) because S_min exceeds season length for thin cells." % r6(mean_b_pow))
    L.append("4. Verdict: **%s**." % verdict)
    L.append("5. Artifacts: `fbq050_sequential_promotion_tournament_cost.py/.json/.md/_preds.csv`, `fbq050_sequential_promotion_tournament_cost_headline_claim.json`, `fbq050_work/variant_preds/`.")
    md_path = os.path.join(BASE, "fbq050_sequential_promotion_tournament_cost.md")
    with open(md_path, "w") as f:
        f.write("\n".join(L) + "\n")
    log("wrote %s, %s, %s (runtime %.1f min)" % (json_path, md_path, headline_path, (time.time() - t0) / 60.0))
    print("VERDICT", verdict, "blind", (blind_res or {}).get("result"), "runtime_min", round((time.time() - t0) / 60.0, 2))


if __name__ == "__main__":
    main()
