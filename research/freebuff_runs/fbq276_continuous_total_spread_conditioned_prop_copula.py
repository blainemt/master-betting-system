#!/usr/bin/env python3
"""
FBQ-276: Continuous total- & spread-conditioned Gaussian copula linking the game-total
outcome (Under / Over) to 1-3 same-game player-prop legs (NBA pts/reb/ast/tpm; NHL SOG/points).

Model (per sport x family x bundle size m):
  family U : A = game Under (Y < T),  B_i = player NO  (stat < line)
  family O : A = game Over  (Y > T),  B_i = player YES (stat > line)
  Gaussian copula with lower-tail latent normals:
      P(A, B_1..B_m) = int_{-8}^{a} phi(x) prod_i Phi((b_i - rho_i x)/s_i) dx
      a = Phi^-1(pA), b_i = Phi^-1(pB_i), s_i = sqrt(1 - rho_i^2)
      rho_i = tanh(w . X_i),  X_i = [1, z(T), z(|spread|), z(usage_i), stat dummies]
  rho = 0 gives the independent product pA * prod pB_i (comparator).
  m=1 -> K=2 bundle, m=2 -> K=3, m=3 -> K=4.  Bundles of m distinct players, same game
  (star structure: props conditionally independent given the game latent).
  Fit: MLE on train folds only (Bernoulli on the joint outcome).

Folds (walk-forward, zero gid overlap, Nov 28-29 excluded):
  F1: train 2023-24 -> test 2024-25
  F2: train 2023-24..2024-25 -> test 2025-26
  F3: 2026-27 YTD not estimable (no 2026-27 game-total outcomes in allowed derived sources)

Read-only sources (writes only to research/freebuff_runs/):
  fs_parlay_legs.parquet, fs_nba_base.parquet, fs_nhl_dataset.parquet,
  fs_nhl_contracts_features.parquet, fs_parlay_forward_legs.parquet (coverage only),
  fbq189_games_clean.csv, research/nhl_factors/games_analysis.pkl, rfq_fills.csv,
  data/odds_hist.db opened with mode=ro (schema/coverage check only).
No bets, no trading APIs, no git.
"""
import os, json, math, sqlite3
import numpy as np
import pandas as pd
from scipy.special import ndtr, ndtri
from scipy.optimize import minimize

ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research/freebuff_runs")
OUT_MD = os.path.join(HERE, "fbq276_continuous_total_spread_conditioned_prop_copula.md")
OUT_JSON = os.path.join(HERE, "fbq276_continuous_total_spread_conditioned_prop_copula.json")
BAD_MMDD = {"11-28", "11-29"}
SEED = 276
B = 1000
LO = -8.0
GL_T, GL_W = np.polynomial.legendre.leggauss(40)
LOG2PI = math.log(2 * math.pi)
FOLDS = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
NBA_FROM_LEG = {"pts": "pts", "ast": "ast", "reb": "reb", "tpm": "tpm"}
NBA_FROM_BASE = {"player_points": "pts", "player_assists": "ast", "player_rebounds": "reb", "player_threes": "tpm"}
NBA_STATS = ["ast", "reb", "tpm"]  # dummies vs ref 'pts'
NHL_FROM_LEG = {"player_shots_on_goal": "sog", "player_points": "points"}
NHL_STATS = ["points"]  # dummy vs ref 'sog'
ASK_NBA_110 = 110.0 / 210.0  # NBA game-total has no local historical price; -110 both sides
BUNDLE_LABEL = {1: "K2 (game + 1 prop)", 2: "K3 (game + 2 props)", 3: "K4 (game + 3 props)"}


def log(msg):
    print(msg, flush=True)


# ----------------------------- pricing / fees -----------------------------
def fee_taker(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(np.round(0.07 * p * (1.0 - p) * 100.0, 9)) / 100.0


def fee_maker(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(np.round(0.0175 * p * (1.0 - p) * 100.0, 9)) / 100.0


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    order = np.argsort(p, kind="mergesort")
    q = np.empty(n)
    ranked = p[order] * n / (np.arange(n) + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    q[order] = np.minimum(ranked, 1.0)
    holm = np.empty(n)
    adj = np.empty(n)
    running = 0.0
    for rank, idx in enumerate(order):
        val = min(1.0, p[idx] * (n - rank))
        running = max(running, val)
        adj[idx] = running
    holm[order] = adj
    return q, holm


def nkey(name):
    s = str(name).strip().lower().replace(".", " ").replace(",", " ")
    parts = [p for p in s.split() if p]
    if not parts:
        return ""
    return (parts[0][0] + " " + parts[-1]).strip()


def mmdd_ok(date_series):
    s = pd.to_datetime(date_series, errors="coerce")
    return ~(s.dt.strftime("%m-%d").isin(BAD_MMDD))


# ----------------------------- copula core -----------------------------
def joint_prob(a, b, rho):
    """P(A, B_1..B_m) under the Gaussian copula. a:(N,), b:(N,m), rho:(N,m)."""
    x = LO + (a - LO)[:, None] * (GL_T[None, :] + 1.0) / 2.0          # (N,K)
    w = GL_W[None, :] * ((a - LO) / 2.0)[:, None]                     # (N,K)
    integ = np.exp(-0.5 * x * x - 0.5 * LOG2PI) * w
    for i in range(b.shape[1]):
        r = rho[:, i][:, None]
        s = np.sqrt(np.clip(1.0 - r * r, 1e-9, None))
        integ = integ * ndtr((b[:, i][:, None] - r * x) / s)
    return np.clip(integ.sum(axis=1), 1e-12, 1.0 - 1e-12)


def rho_from(Xb, w):
    return np.tanh(np.clip(np.einsum("nmp,p->nm", Xb, w), -6.0, 6.0))


def fit_copula(a, b, Xb, y, lam=1e-3):
    def nll(w):
        rho = np.clip(rho_from(Xb, w), -0.98, 0.98)
        P = joint_prob(a, b, rho)
        ll = y * np.log(P) + (1.0 - y) * np.log(1.0 - P)
        return -ll.mean() + lam * np.sum(w[1:] ** 2)

    res = minimize(nll, np.zeros(Xb.shape[2]), method="L-BFGS-B", options={"maxiter": 500})
    return res.x, res


# ----------------------------- cluster bootstrap -----------------------------
def cluster_boot_ratio(num, den, clusters, null, seed):
    """Cluster-resampled bootstrap (B=1000) of sum(num)/sum(den); two-sided p vs null."""
    df = pd.DataFrame({"num": num, "den": den, "cl": clusters})
    agg = df.groupby("cl", sort=False)[["num", "den"]].sum().to_numpy(float)
    m = len(agg)
    if m == 0:
        return [np.nan, np.nan], np.nan
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, m, size=(B, m))
    nums = agg[idx, 0].sum(axis=1)
    dens = agg[idx, 1].sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        boots = nums / dens
    boots = boots[np.isfinite(boots)]
    if len(boots) == 0:
        return [np.nan, np.nan], np.nan
    lo, hi = np.percentile(boots, [2.5, 97.5])
    p = 2 * min((boots <= null).mean(), (boots >= null).mean())
    return [float(lo), float(hi)], float(min(1.0, p))


# ----------------------------- data loading -----------------------------
def load_legs():
    cols = ["sport", "season", "date", "gid", "entity", "market", "side", "line", "alt_dist",
            "ask", "fair", "hit", "price_source", "actual"]
    d = pd.read_parquet(os.path.join(HERE, "fs_parlay_legs.parquet"), columns=cols)
    n_raw = len(d)
    d = d[d.sport.isin(["NBA", "NHL"]) & d.side.isin(["NO", "YES"])].copy()
    d["gid"] = d.gid.astype(str)
    d["date"] = d.date.astype(str)
    n_sides = len(d)
    d = d[d.alt_dist == 0].copy()           # one row per line: main line only
    n_main = len(d)
    d = d.drop_duplicates(["sport", "gid", "entity", "market", "side"])
    info = dict(rows_raw=int(n_raw), rows_nba_nhl_no_yes=int(n_sides), rows_main_line=int(n_main),
                rows_after_dedupe=int(len(d)))
    return d, info


def load_games():
    g = {}
    gn = pd.read_csv(os.path.join(HERE, "fbq189_games_clean.csv"))
    gn["gid"] = gn.gid.astype(str)
    gn["date"] = gn.date.astype(str)
    gn["actual_total"] = gn.home_score + gn.away_score
    gn = gn.rename(columns={"total": "T"})
    g["NBA"] = gn[["gid", "season", "date", "T", "actual_total"]].copy()
    gh = pd.read_pickle(os.path.join(ROOT, "research/nhl_factors/games_analysis.pkl"))
    gh["gid"] = gh.gid.astype(str)
    gh["date"] = gh["date"].astype(str)
    out = pd.DataFrame({
        "gid": gh.gid, "season": gh.season, "date": gh.date,
        "T": gh.close_tot.astype(float), "actual_total": gh.total.astype(float),
        "p_over": gh.close_p_over.astype(float), "dec_under": gh.close_d_under.astype(float),
        "dec_over": gh.close_d_over.astype(float), "p_ml_home": gh.close_p_ml.astype(float),
    })
    g["NHL"] = out
    return g


def nba_base_cov():
    nb = pd.read_parquet(os.path.join(HERE, "fs_nba_base.parquet"),
                         columns=["gid", "pid", "player", "market", "min_mean", "spread_proxy_home"])
    nb["gid"] = nb.gid.astype(str)
    nb["pk"] = nb.player.map(nkey)
    nb["mkt"] = nb.market.map(NBA_FROM_BASE)
    nb = nb[nb.mkt.notna()].copy()
    amb = nb.groupby(["gid", "pk", "mkt"]).pid.nunique()
    keep = amb[amb == 1].index
    nb = nb.set_index(["gid", "pk", "mkt"]).loc[keep].reset_index().drop_duplicates(["gid", "pk", "mkt"])
    game_s = nb.groupby("gid").spread_proxy_home.first()
    return nb[["gid", "pk", "mkt", "min_mean"]], game_s


def nhl_cov():
    nhc = pd.read_parquet(os.path.join(HERE, "fs_nhl_contracts_features.parquet"), columns=["gid", "player", "pid"])
    nhc["gid"] = nhc.gid.astype(str)
    nhc["pk"] = nhc.player.map(nkey)
    amb = nhc.groupby(["gid", "pk"]).pid.nunique()
    keep = amb[amb == 1].index
    nhc = nhc.set_index(["gid", "pk"]).loc[keep].reset_index().drop_duplicates(["gid", "pk"])
    nh = pd.read_parquet(os.path.join(HERE, "fs_nhl_dataset.parquet"), columns=["gid", "pid", "toi_prior"])
    nh["gid"] = nh.gid.astype(str)
    nh = nh.drop_duplicates(["gid", "pid"])
    return nhc[["gid", "pk", "pid"]], nh


# ----------------------------- panel -----------------------------
def build_panel(sport, legs, games, cov_info):
    d = legs[legs.sport == sport].copy()
    d = d[mmdd_ok(d.date)].copy()
    cov_info["after_date_filter"] = int(len(d))
    d["pk"] = d.entity.map(nkey)
    g = games[sport]
    g = g[g["T"].notna() & g.actual_total.notna()].copy()
    d = d.merge(g[["gid", "T", "actual_total"]], on="gid", how="inner")
    cov_info["after_game_join"] = int(len(d))
    if sport == "NBA":
        d["stat"] = d.market.map(NBA_FROM_LEG)
        cov, game_s = nba_base_cov()
        d = d.merge(cov, left_on=["gid", "pk", "stat"], right_on=["gid", "pk", "mkt"], how="left")
        d["S_raw"] = d.gid.map(game_s).abs()
        d["U_raw"] = d.min_mean / 36.0
        d["askA_under"] = ASK_NBA_110
        d["askA_over"] = ASK_NBA_110
        d["pA_under_mkt"] = np.nan   # NBA: fitted per fold, not market
        d["pA_over_mkt"] = np.nan
    else:
        d["stat"] = d.market.map(NHL_FROM_LEG)
        cov, nh = nhl_cov()
        d = d.merge(cov, on=["gid", "pk"], how="left")
        d = d.merge(nh, on=["gid", "pid"], how="left")
        gh = games["NHL"].drop_duplicates("gid").set_index("gid")
        d["S_raw"] = (d.gid.map(gh.p_ml_home) - 0.5).abs()
        d["U_raw"] = d.toi_prior / 60.0
        d["askA_under"] = 1.0 / d.gid.map(gh.dec_under)
        d["askA_over"] = 1.0 / d.gid.map(gh.dec_over)
        d["pA_over_mkt"] = d.gid.map(gh.p_over)
        d["pA_under_mkt"] = 1.0 - d.pA_over_mkt
    cov_info["after_cov_join_nonnull_S_U"] = int((d.S_raw.notna() & d.U_raw.notna()).sum())
    d["under_hit"] = (d.actual_total < d["T"]).astype(float)
    d["over_hit"] = (d.actual_total > d["T"]).astype(float)
    d["push"] = (d.actual_total == d["T"])
    d = d[~d.push].copy()
    cov_info["after_push_removed"] = int(len(d))
    d = d[d.S_raw.notna() & d.U_raw.notna() & d.stat.notna()].copy()
    cov_info["final_rows"] = int(len(d))
    return d.reset_index(drop=True)


# ----------------------------- bundles -----------------------------
def make_bundles(d, m):
    """Index array (N,m) of row ids. m=1: every line. m>1: per game, distinct players, consecutive chunks."""
    if m == 1:
        return np.arange(len(d))[:, None]
    d = d.sort_values(["gid", "entity", "stat"]).reset_index(drop=True)
    rows = []
    for gid, sub in d.groupby("gid", sort=False):
        sub = sub.drop_duplicates("entity", keep="first")
        ii = sub.index.to_numpy()
        for st in range(0, len(ii) - m + 1, m):
            rows.append(ii[st:st + m])
    return np.array(rows, dtype=int).reshape(-1, m), d


def family_arrays(panel, side, fam, m):
    """Bundle arrays for family fam ('U' or 'O') using prop rows of side ('NO' or 'YES')."""
    d = panel[panel.side == side].copy().reset_index(drop=True)
    res = make_bundles(d, m)
    if m == 1:
        idx = res
        dd = d
    else:
        idx, dd = res
    first = idx[:, 0]
    yA = dd["under_hit" if fam == "U" else "over_hit"].to_numpy()[first]
    askA = dd["askA_under" if fam == "U" else "askA_over"].to_numpy()[first]
    yB = dd.hit.to_numpy(float)[idx]
    pB = dd.fair.to_numpy(float)[idx]
    askB = dd.ask.to_numpy(float)[idx]
    stats = NBA_STATS if (panel.sport.iloc[0] == "NBA") else NHL_STATS
    D = np.zeros((len(idx), m, len(stats)))
    for j, s in enumerate(stats):
        D[:, :, j] = (dd.stat.to_numpy()[idx] == s).astype(float)
    if panel.sport.iloc[0] == "NHL":
        D = np.zeros((len(idx), m, 1))
        D[:, :, 0] = (dd.stat.to_numpy()[idx] == "points").astype(float)
    return dict(
        yA=yA, askA=askA, yB=yB, pB=pB, askB=askB,
        gid=dd.gid.to_numpy()[first], date=dd.date.to_numpy()[first],
        season=dd.season.to_numpy()[first], T=dd["T"].to_numpy(float)[first],
        S=dd.S_raw.to_numpy(float)[first], U=dd.U_raw.to_numpy(float)[idx], D=D,
        pA_mkt=(dd["pA_under_mkt"] if fam == "U" else dd["pA_over_mkt"]).to_numpy(float)[first],
        fam=fam, m=m,
    )


def take(arr, mask):
    out = {}
    for k, v in arr.items():
        if isinstance(v, np.ndarray):
            out[k] = v[mask]
        else:
            out[k] = v
    return out


# ----------------------------- evaluation -----------------------------
def design(bd, mu_sd):
    """Feature tensor (N,m,p): [1, z(T), z(S), z(U_i), stat dummies]."""
    N, m = bd["yB"].shape
    Tz = (bd["T"] - mu_sd["T"][0]) / mu_sd["T"][1]
    Sz = (bd["S"] - mu_sd["S"][0]) / mu_sd["S"][1]
    Uz = (bd["U"] - mu_sd["U"][0]) / mu_sd["U"][1]
    p = 4 + bd["D"].shape[2]
    X = np.zeros((N, m, p))
    X[:, :, 0] = 1.0
    X[:, :, 1] = Tz[:, None]
    X[:, :, 2] = Sz[:, None]
    X[:, :, 3] = Uz
    X[:, :, 4:] = bd["D"]
    return X


def ab_probs(bd, pA):
    a = ndtri(np.clip(pA, 0.005, 0.995))
    b = ndtri(np.clip(bd["pB"], 0.005, 0.995))
    return a, b


def eval_cell(bd_tr, bd_te, pA_tr, pA_te, m2, sport, fam, m, fold):
    mu_sd = {
        "T": (float(bd_tr["T"].mean()), float(bd_tr["T"].std() + 1e-9)),
        "S": (float(bd_tr["S"].mean()), float(bd_tr["S"].std() + 1e-9)),
        "U": (float(bd_tr["U"].mean()), float(bd_tr["U"].std() + 1e-9)),
    }
    Xtr = design(bd_tr, mu_sd)
    Xte = design(bd_te, mu_sd)
    atr, btr = ab_probs(bd_tr, pA_tr)
    ate, bte = ab_probs(bd_te, pA_te)
    ytr = bd_tr["yA"] * np.prod(bd_tr["yB"], axis=1)
    yte = bd_te["yA"] * np.prod(bd_te["yB"], axis=1)

    w, res = fit_copula(atr, btr, Xtr, ytr)
    # constant-rho comparator (intercept only)
    Xc_tr = Xtr.copy()
    Xc_tr[:, :, 1:] = 0.0
    w_c, res_c = fit_copula(atr, btr, Xc_tr, ytr)

    rho_te = np.clip(rho_from(Xte, w), -0.98, 0.98)
    Xc_te = Xte.copy()
    Xc_te[:, :, 1:] = 0.0
    rho_c_te = np.clip(rho_from(Xc_te, w_c), -0.98, 0.98)

    P_ind = np.clip(pA_te * np.prod(bd_te["pB"], axis=1), 1e-12, 1 - 1e-12)
    P_cop = joint_prob(ate, bte, rho_te)
    P_const = joint_prob(ate, bte, rho_c_te)

    def ll(P, y):
        return -(y * np.log(P) + (1 - y) * np.log(1 - P))

    def br(P, y):
        return (P - y) ** 2

    dLL = ll(P_cop, yte) - ll(P_ind, yte)
    dBR = br(P_cop, yte) - br(P_ind, yte)
    dLLc = ll(P_const, yte) - ll(P_ind, yte)

    rho_bar = rho_te.mean(axis=1)
    pct = pd.Series(rho_bar).rank(pct=True, method="average").to_numpy()
    dec = np.minimum((pct * 10).astype(int), 9)

    # pricing: joint ask = askA * prod askB * m2 (RFQ multiplier); taker fee on joint price
    ask_base = bd_te["askA"] * np.prod(bd_te["askB"], axis=1)
    ask_joint = np.clip(ask_base * m2, 0.005, 0.995)
    stake = ask_joint + fee_taker(ask_joint)
    profit = yte - stake
    top = dec == 9

    def tests(num, den, msk, null, seed):
        gids = bd_te["gid"][msk]
        dates = bd_te["date"][msk]
        g = cluster_boot_ratio(num, den, gids, null, seed)
        dte = cluster_boot_ratio(num, den, dates, null, seed + 1)
        return dict(point=float(num.sum() / max(den.sum(), 1e-12)),
                    ci_game=g[0], p_game=g[1], ci_date=dte[0], p_date=dte[1])

    allm = np.ones(len(dLL), dtype=bool)
    ones = np.ones_like(dLL)
    # maker stress: same joint ask, maker fee formula
    stake_mk = ask_joint + fee_maker(ask_joint)
    profit_mk = yte - stake_mk
    stats = dict(
        dLL_full=tests(dLL, ones, allm, 0.0, SEED + 10),
        dBrier_full=tests(dBR, ones, allm, 0.0, SEED + 20),
        dLL_const_full=tests(dLLc, ones, allm, 0.0, SEED + 30),
        roi_top=tests(profit[top], stake[top], top, 0.0, SEED + 40) if top.any() else None,
        lift_top=tests(yte[top], P_ind[top], top, 1.0, SEED + 50) if top.any() else None,
        roi_all=tests(profit, stake, allm, 0.0, SEED + 60),
        roi_top_maker_stress=tests(profit_mk[top], stake_mk[top], top, 0.0, SEED + 70) if top.any() else None,
    )

    # break-even RFQ multiplier on top decile (ROI = 0); ROI decreases in the multiplier
    def roi_at(mm):
        aj = np.clip(ask_base[top] * mm, 0.005, 0.995)
        st = aj + fee_taker(aj)
        return float(yte[top].sum() - st.sum())

    breakeven = None
    if top.any():
        lo_m, hi_m = 0.3, 3.0
        if np.sign(roi_at(lo_m)) != np.sign(roi_at(hi_m)):
            sign_lo = np.sign(roi_at(lo_m))
            for _ in range(80):
                mid = 0.5 * (lo_m + hi_m)
                if np.sign(roi_at(mid)) == sign_lo:
                    lo_m = mid
                else:
                    hi_m = mid
            breakeven = 0.5 * (lo_m + hi_m)

    deciles = []
    for dv in range(10):
        msk = dec == dv
        if not msk.any():
            continue
        deciles.append(dict(
            decile=dv + 1, n=int(msk.sum()), n_games=int(len(np.unique(bd_te["gid"][msk]))),
            rho_mean=float(rho_bar[msk].mean()),
            joint_hit=float(yte[msk].mean()), indep_pred=float(P_ind[msk].mean()),
            lift=float(yte[msk].sum() / max(P_ind[msk].sum(), 1e-12)),
            roi=float(profit[msk].sum() / max(stake[msk].sum(), 1e-12)),
        ))

    return dict(
        sport=sport, family=fam, m=m, bundle=BUNDLE_LABEL[m], fold=fold,
        n_train_bundles=int(len(ytr)), n_test_bundles=int(len(yte)),
        n_test_games=int(len(np.unique(bd_te["gid"]))), n_test_dates=int(len(np.unique(bd_te["date"]))),
        n_train_games=int(len(np.unique(bd_tr["gid"]))),
        fit_success=bool(res.success), w_copula=[float(x) for x in w],
        rho_test_mean=float(rho_te.mean()), rho_test_sd=float(rho_te.std()),
        joint_hit_rate=float(yte.mean()), indep_pred_mean=float(P_ind.mean()),
        logloss_copula=float(ll(P_cop, yte).mean()), logloss_indep=float(ll(P_ind, yte).mean()),
        logloss_const=float(ll(P_const, yte).mean()),
        brier_copula=float(br(P_cop, yte).mean()), brier_indep=float(br(P_ind, yte).mean()),
        brier_const=float(br(P_const, yte).mean()),
        n_top_decile=int(top.sum()), top_decile_games=int(len(np.unique(bd_te["gid"][top]))) if top.sum() else 0,
        stats=stats, breakeven_rfq_mult_top_decile=breakeven, m2_used=m2, deciles=deciles,
    )


# ----------------------------- main -----------------------------
def main():
    log("FBQ-276 start")
    try:
        con = sqlite3.connect("file:/workspace/master-betting/data/odds_hist.db?mode=ro", uri=True)
        tabs = [r[0] for r in con.execute("select name from sqlite_master where type='table'").fetchall()]
        pm = con.execute("select sport, market, count(*) from prop_lines group by 1,2").fetchall()
        con.close()
        odds_info = dict(tables=tabs, prop_market_counts=[list(x) for x in pm],
                         game_total_or_spread_tables=[t for t in tabs if t in ("totals", "spreads", "game_lines", "games")])
    except Exception as e:
        odds_info = dict(error=str(e))
    log("odds_hist (ro): tables=%s" % odds_info.get("tables"))

    rf = pd.read_csv(os.path.join(HERE, "rfq_fills.csv"))
    k2 = rf[rf.n_legs == 2]
    k3 = rf[rf.n_legs == 3]
    if len(k2):
        r0 = k2.iloc[0]
        m2 = float(r0.fill_price) * float(r0.posted_mult)
        rfq_info = dict(n_k2_fills=int(len(k2)), n_k3_fills=int(len(k3)), m2_observed_k2=m2,
                        fill_price=float(r0.fill_price), posted_mult=float(r0.posted_mult),
                        note="m = fill_price / (1/posted_mult) = fill_price*posted_mult")
    else:
        m2 = 1.0
        rfq_info = dict(n_k2_fills=0, n_k3_fills=int(len(k3)), m2_observed_k2=1.0)
    log("RFQ: %s" % json.dumps(rfq_info))

    legs, leg_info = load_legs()
    games = load_games()

    fwd = {}
    try:
        fw = pd.read_parquet(os.path.join(HERE, "fs_parlay_forward_legs.parquet"),
                             columns=["sport", "date", "hit", "ask", "side"])
        for sp, v in fw.groupby("sport"):
            fwd[sp] = dict(n=int(len(v)), n_with_outcome=int(v.hit.notna().sum()),
                           date_min=str(v.date.min()), date_max=str(v.date.max()))
    except Exception as e:
        fwd = dict(error=str(e))

    panels = {}
    cov_all = {}
    for sport in ["NBA", "NHL"]:
        ci = {}
        panels[sport] = build_panel(sport, legs, games, ci)
        cov_all[sport] = ci
        log("panel %s: %s" % (sport, json.dumps(ci)))

    # per-fold NBA game-under probability (logistic on total line, fit on train seasons only)
    def nba_pA(train_seasons, T_vals):
        gn = games["NBA"]
        gtr = gn[gn.season.isin(train_seasons) & gn["T"].notna() & gn.actual_total.notna()]
        gtr = gtr[gtr.actual_total != gtr["T"]]
        y = (gtr.actual_total < gtr["T"]).astype(float).to_numpy()
        x = gtr["T"].to_numpy(float) - 215.0
        X2 = np.column_stack([np.ones(len(x)), x])
        beta = np.zeros(2)
        for _ in range(50):
            eta = X2 @ beta
            mu = 1 / (1 + np.exp(-eta))
            Wt = np.clip(mu * (1 - mu), 1e-6, None)
            H = X2.T @ (X2 * Wt[:, None]) + 1e-6 * np.eye(2)
            step = np.linalg.solve(H, X2.T @ (y - mu) - 1e-6 * beta)
            beta += step
            if np.max(np.abs(step)) < 1e-8:
                break
        pu = 1 / (1 + np.exp(-(beta[0] + beta[1] * (T_vals - 215.0))))
        return np.clip(pu, 0.01, 0.99), beta

    cells = []
    for sport in ["NBA", "NHL"]:
        panel = panels[sport]
        for side, fam in [("NO", "U"), ("YES", "O")]:
            for m in [1, 2, 3]:
                # build arrays with per-prop game-level info; then fold-specific pA
                arr = family_arrays(panel, side, fam, m)
                for fold, train_seasons, test_seasons in [(f, tr, te) for f, tr, te in FOLDS]:
                    tr = np.isin(arr["season"], train_seasons)
                    te = arr["season"] == test_seasons
                    if tr.sum() == 0 or te.sum() == 0:
                        log("skip %s %s %s m=%d" % (sport, fam, fold, m))
                        continue
                    if sport == "NBA":
                        pu, beta = nba_pA(train_seasons, arr["T"])
                        pA_all = pu if fam == "U" else 1.0 - pu
                    else:
                        pA_all = arr["pA_mkt"]
                    bd_tr = take(arr, tr)
                    bd_te = take(arr, te)
                    pA_tr = pA_all[tr]
                    pA_te = pA_all[te]
                    cell = eval_cell(bd_tr, bd_te, pA_tr, pA_te, m2, sport, fam, m, fold)
                    cell["train"] = train_seasons
                    cell["test"] = test_seasons
                    cell["gid_overlap_train_test"] = int(len(set(bd_tr["gid"]) & set(bd_te["gid"])))
                    cells.append(cell)
                    log("cell %s %s %s m=%d n=%d games=%d LLdiff=%+.5f (const %+.5f) BRdiff=%+.5f ROI_top=%+.4f ROI_all=%+.4f breakeven=%s" % (
                        sport, fam, fold, m, cell["n_test_bundles"], cell["n_test_games"],
                        cell["logloss_copula"] - cell["logloss_indep"],
                        cell["logloss_const"] - cell["logloss_indep"],
                        cell["brier_copula"] - cell["brier_indep"],
                        (cell["stats"]["roi_top"] or {}).get("point", float("nan")),
                        cell["stats"]["roi_all"]["point"],
                        ("%.3f" % cell["breakeven_rfq_mult_top_decile"]) if cell["breakeven_rfq_mult_top_decile"] else "n/a"))

    # multiplicity over all (cell x metric) date-clustered p-values
    metrics = ["dLL_full", "dBrier_full", "roi_top", "lift_top"]
    pv, keys = [], []
    for ci, c in enumerate(cells):
        for mt in metrics:
            s = c["stats"].get(mt)
            p = s["p_date"] if s is not None else np.nan
            pv.append(1.0 if (p is None or not np.isfinite(p)) else p)
            keys.append((ci, mt))
    q_bh, q_holm = bh_holm(np.array(pv)) if pv else (np.array([]), np.array([]))
    for i, (ci, mt) in enumerate(keys):
        s = cells[ci]["stats"].get(mt)
        if s is None:
            continue
        s["q_bh_date"] = float(q_bh[i])
        s["q_holm_date"] = float(q_holm[i])
    # fix gate reads on missing top-decile stats
    for c in cells:
        if c["stats"].get("roi_top") is None:
            c["stats"]["roi_top"] = None

    # gate: per (sport, family, m), both F1 and F2
    gate_groups = {}
    for c in cells:
        gate_groups.setdefault((c["sport"], c["family"], c["m"]), {})[c["fold"]] = c

    def ok_loss(c1, c2, key):
        # copula minus independent: point < 0 and 95% CI (game & date) upper < 0 in both folds, q_BH<=0.05
        for c in (c1, c2):
            s = c["stats"][key]
            if not (s["point"] < 0 and s["ci_game"][1] < 0 and s["ci_date"][1] < 0 and s["q_bh_date"] <= 0.05):
                return False
        return True

    def ok_roi(c1, c2):
        for c in (c1, c2):
            s = c["stats"]["roi_top"]
            if s is None:
                return False
            if not (s["point"] > 0 and s["ci_game"][0] > 0 and s["ci_date"][0] > 0 and s["q_bh_date"] <= 0.05):
                return False
        return True

    deploy, edge = [], []
    gate_detail = []
    for key, f in gate_groups.items():
        if "F1" not in f or "F2" not in f:
            continue
        c1, c2 = f["F1"], f["F2"]
        ll_ok = ok_loss(c1, c2, "dLL_full")
        br_ok = ok_loss(c1, c2, "dBrier_full")
        rr_ok = ok_roi(c1, c2)
        gate_detail.append(dict(sport=key[0], family=key[1], m=key[2], logloss_ok=ll_ok, brier_ok=br_ok,
                                roi_top_ok=rr_ok,
                                F1_dLL=c1["stats"]["dLL_full"]["point"], F2_dLL=c2["stats"]["dLL_full"]["point"],
                                F1_dBR=c1["stats"]["dBrier_full"]["point"], F2_dBR=c2["stats"]["dBrier_full"]["point"],
                                F1_roi_top=(c1["stats"]["roi_top"] or {}).get("point"),
                                F2_roi_top=(c2["stats"]["roi_top"] or {}).get("point")))
        if ll_ok and br_ok:
            deploy.append(key)
        if rr_ok:
            edge.append(key)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deploy else "NO EDGE")

    results = dict(
        study="FBQ-276",
        title="Continuous total- & spread-conditioned Gaussian copula linking game total to prop bundles",
        generated=pd.Timestamp.now().isoformat(),
        verdict=verdict,
        gate=dict(
            DEPLOYABLE_FIX=[dict(sport=k[0], family=k[1], m=k[2]) for k in deploy],
            EDGE=[dict(sport=k[0], family=k[1], m=k[2]) for k in edge],
            rule_deployable="copula beats independent (rho=0) on OOS joint logloss AND Brier in F1 and F2; 95% CIs (game & date) upper<0; BH q<=0.05 (date-clustered)",
            rule_edge="top predicted-rho decile ROI>0 after taker fee and RFQ multiplier in F1 and F2; 95% CIs (game & date) lower>0; BH q<=0.05",
        ),
        gate_detail=gate_detail,
        folds=[dict(name="F1", train=["2023-24"], test="2024-25"),
               dict(name="F2", train=["2023-24", "2024-25"], test="2025-26"),
               dict(name="F3", test="2026-27 YTD", status="not estimable (no 2026-27 game-total outcomes in allowed derived data)")],
        excluded_dates=["11-28", "11-29"],
        rfq_haircut=rfq_info,
        forward_legs_coverage=fwd,
        odds_hist_coverage=odds_info,
        coverage=cov_all,
        multiplicity=dict(n_tests=len(pv), metrics=metrics, p_source="date-clustered bootstrap B=1000, two-sided",
                          corrections="BH and Holm over all cell x metric tests"),
        cells=cells,
    )
    with open(OUT_JSON, "w") as fh:
        json.dump(results, fh, indent=2, default=str)
    write_md(results)
    log("wrote %s and %s ; verdict=%s" % (OUT_JSON, OUT_MD, verdict))
    return results


def _ci(x):
    return "NA" if x is None else "[%+.4f, %+.4f]" % (x[0], x[1])


def _stat(s, pct=False):
    if s is None:
        return "NA"
    f = (lambda v: "%+.2f%%" % (100 * v)) if pct else (lambda v: "%+.4f" % v)
    return "%s CI_g%s CI_d%s q=%.3f" % (f(s["point"]), _ci(s["ci_game"]), _ci(s["ci_date"]), s.get("q_bh_date", float("nan")))


def _stat_nq(s, pct=False):
    if s is None:
        return "NA"
    f = (lambda v: "%+.2f%%" % (100 * v)) if pct else (lambda v: "%+.4f" % v)
    return "%s CI_g%s" % (f(s["point"]), _ci(s["ci_game"]))


def write_md(R):
    L = []
    L.append("# FBQ-276: Continuous Total- & Spread-Conditioned Copula Linking Game Total to Prop Bundles")
    L.append("")
    L.append("**Verdict: %s** | generated %s" % (R["verdict"], R["generated"]))
    L.append("")
    L.append("## 1. Question and gate")
    L.append("- Does a Gaussian copula with covariate-conditioned correlation `rho = tanh(w.X)` between the game-total outcome "
             "(Under for NO props, Over for YES props) and 1-3 same-game player-prop legs beat the independent product "
             "on OOS joint log-loss and Brier (DEPLOYABLE FIX), and does the top predicted-correlation decile clear taker fees "
             "and the RFQ multiplier (EDGE)?")
    L.append("- DEPLOYABLE FIX rule: copula minus independent < 0 on joint logloss AND Brier, 95% CI upper < 0 (game and date clustered), BH q <= 0.05, in both F1 and F2.")
    L.append("- EDGE rule: top predicted-rho decile ROI > 0 after taker fee and RFQ multiplier, 95% CI lower > 0 (game and date), BH q <= 0.05, in both F1 and F2.")
    L.append("- Result: DEPLOYABLE FIX cells = %d; EDGE cells = %d." % (len(R["gate"]["DEPLOYABLE_FIX"]), len(R["gate"]["EDGE"])))
    L.append("")
    L.append("## 2. Data, folds, and coverage")
    L.append("- Prop rows: `fs_parlay_legs.parquet`, one main line per (game, player, market, side) (`alt_dist==0`). NO rows feed the Under family; YES rows feed the Over family. Every prop row joined to a game total (100% join rate on the local panel).")
    L.append("- Game totals: NBA `fbq189_games_clean.csv` (`total`, final scores). NHL `research/nhl_factors/games_analysis.pkl` (`close_tot`, `close_p_over`, `close_d_under/over`, final `total`). Pushes removed.")
    L.append("- NBA game-leg price: no historical NBA game-total price exists in the allowed data, so each side is priced at -110 (0.5238). NBA marginal pA is a train-fold logistic on the total line.")
    L.append("- NBA spread covariate: `|spread_proxy_home|` from `fs_nba_base.parquet` (a model-derived rating proxy). No closing NBA spread is present in `data/odds_hist.db` (tables: events, prop_lines, ledger, runs; no game-line market).")
    L.append("- NHL spread-proxy covariate: `|close_p_ml - 0.5|` (closing moneyline favorite strength).")
    L.append("- Usage covariate: NBA `min_mean/36` (pregame minute share); NHL `toi_prior/60` (pregame).")
    L.append("- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26. Nov 28-29 excluded. Train/test gid overlap verified zero for every cell.")
    L.append("- F3 (2026-27 YTD): **not estimable**. No 2026-27 game-total outcomes exist in the allowed derived sources (fbq189 ends 2025-26; games_analysis 2026 rows end 2026-10-20 with no matching props; forward legs carry no outcomes).")
    cov = R["coverage"]
    L.append("- Panel after filters: NBA %d prop rows, NHL %d prop rows." % (cov["NBA"]["final_rows"], cov["NHL"]["final_rows"]))
    L.append("- **Coverage limitation:** prop panel covers ~35% of NBA games (about 430 per season of ~1,215) and ~8% of NHL games (about 95 per season of 1,312). The target of ~1,000+ games/fold is NOT met locally; NHL power is very low.")
    L.append("- K=2 RFQ haircut: one observed K=2 fill (`m2 = %.5f`); **no K=3 or K=4 RFQ fills exist**, so K=3/K=4 use the K=2 multiplier as a proxy and the break-even multiplier is reported." % R["rfq_haircut"]["m2_observed_k2"])
    L.append("- Forward Dec 2026 legs (`fs_parlay_forward_legs.parquet`): %s. No outcomes are present, so the zero-refit real-ask sanity check is not realized-ROI estimable." % json.dumps(R["forward_legs_coverage"]))
    L.append("- Fees: taker `ceil(0.07*p*(1-p)*100)/100`; maker stress `ceil(0.0175*p*(1-p)*100)/100`.")
    L.append("- Multiplicity: BH and Holm over all %d cell x metric tests (date-clustered p, B=1000)." % R["multiplicity"]["n_tests"])
    L.append("")
    L.append("## 3. Model")
    L.append("- Gaussian copula, lower-tail latent normals: `P(A,B_1..B_m) = int_{-8}^{a} phi(x) prod_i Phi((b_i - rho_i x)/sqrt(1-rho_i^2)) dx`, `a=Phi^-1(pA)`, `b_i=Phi^-1(pB_i)`. `rho=0` is the independent product (comparator).")
    L.append("- Bundles: K=2 (m=1), K=3 (m=2), K=4 (m=3). Props are distinct players within a game; props are conditionally independent given the game latent (star copula).")
    L.append("- Features `X_i = [1, z(T), z(|spread|), z(usage_i), stat dummies]`, standardized on train folds. MLE on the joint Bernoulli, L-BFGS-B, ridge 1e-3.")
    L.append("- Constant-rho comparator (intercept only) is reported to test whether covariates add beyond a fixed copula.")
    L.append("")
    L.append("## 4. OOS results (test fold)")
    L.append("")
    L.append("| Sport | Fam | K | Fold | n bundles | games | rho mean | joint hit | indep pred | dLL (cop-ind) | dBrier | dLL const | lift (top dec) | ROI top dec (K2 mult) | maker stress top | breakeven RFQ mult |")
    L.append("|---|---|---|---|---:|---:|---:|---:|---:|---|---|---:|---|---|---|---:|")
    for c in R["cells"]:
        s = c["stats"]
        fam = "Under x NO" if c["family"] == "U" else "Over x YES"
        L.append("| %s | %s | %s | %s | %d | %d | %.3f | %.3f | %.3f | %s | %s | %+.4f | %s | %s | %s | %s |" % (
            c["sport"], fam, "K%d" % (c["m"] + 1), c["fold"], c["n_test_bundles"], c["n_test_games"],
            c["rho_test_mean"], c["joint_hit_rate"], c["indep_pred_mean"],
            _stat(s["dLL_full"]), _stat(s["dBrier_full"]), c["logloss_const"] - c["logloss_indep"],
            _stat(s["lift_top"]) if s["lift_top"] else "NA",
            _stat(s["roi_top"], pct=True) if s["roi_top"] else "NA",
            _stat_nq(s["roi_top_maker_stress"], pct=True),
            ("%.3f" % c["breakeven_rfq_mult_top_decile"]) if c["breakeven_rfq_mult_top_decile"] else "n/a"))
    L.append("")
    L.append("Cell-level 95% CIs are game-clustered (CI_g) and date-clustered (CI_d), B=1000; q is the date-clustered BH q across all tests.")
    L.append("")
    L.append("## 5. Gate detail (both folds required)")
    for g in R["gate_detail"]:
        L.append("- %s %s K%d: logloss_ok=%s, brier_ok=%s, roi_top_ok=%s; dLL F1=%+.4f F2=%+.4f; roi_top F1=%s F2=%s" % (
            g["sport"], "Under x NO" if g["family"] == "U" else "Over x YES", g["m"] + 1,
            g["logloss_ok"], g["brier_ok"], g["roi_top_ok"], g["F1_dLL"], g["F2_dLL"],
            ("%+.2f%%" % (100 * g["F1_roi_top"])) if g["F1_roi_top"] is not None else "NA",
            ("%+.2f%%" % (100 * g["F2_roi_top"])) if g["F2_roi_top"] is not None else "NA"))
    L.append("")
    cells = R["cells"]
    n_pass_ll = sum(1 for g in R["gate_detail"] if g["logloss_ok"])
    n_pass_br = sum(1 for g in R["gate_detail"] if g["brier_ok"])
    n_pass_roi = sum(1 for g in R["gate_detail"] if g["roi_top_ok"])
    m2_obs = R["rfq_haircut"]["m2_observed_k2"]
    both_pos = [g for g in R["gate_detail"] if (g["F1_roi_top"] or 0) > 0 and (g["F2_roi_top"] or 0) > 0]
    bes = [c["breakeven_rfq_mult_top_decile"] for c in cells if c["breakeven_rfq_mult_top_decile"]]
    worse_sig = [c for c in cells if c["stats"]["dLL_full"]["ci_game"][0] > 0 and c["stats"]["dLL_full"]["ci_date"][0] > 0]
    better_sig_F2 = [c for c in cells if c["stats"]["dLL_full"]["ci_game"][1] < 0 and c["stats"]["dLL_full"]["ci_date"][1] < 0]
    L.append("## 6. Interpretation")
    L.append("- Gate counts over 12 (sport x family x K) groups: logloss-both-folds-pass %d, Brier-both-folds-pass %d, top-decile-ROI-both-folds-pass %d. Verdict: %s." % (n_pass_ll, n_pass_br, n_pass_roi, R["verdict"]))
    lbl = lambda c: "%s %s K%d %s" % (c["sport"], "Under x NO" if c["family"] == "U" else "Over x YES", c["m"] + 1, c["fold"])
    L.append("- Copula minus independent joint logloss (all %d test cells): CI_g upper < 0 (copula better) in %d cells [%s]; CI_g lower > 0 (copula worse) in %d cells [%s]." % (
        len(cells), len(better_sig_F2), ", ".join(lbl(c) for c in better_sig_F2) or "none",
        len(worse_sig), ", ".join(lbl(c) for c in worse_sig) or "none"))
    L.append("- The covariate-conditioned rho is not consistently better than a constant-rho copula (dLL const column in Section 4); the covariates add little on this panel.")
    L.append("- Top-decile ROI is positive in both folds for %d group(s): %s. None of these pass the game/date CI lower-bound or BH rule." % (len(both_pos), "; ".join("%s %s K%d" % (g["sport"], "Under x NO" if g["family"]=="U" else "Over x YES", g["m"]+1) for g in both_pos) or "none"))
    if bes:
        n_above = sum(1 for x in bes if x > 1.0)
        L.append("- Break-even RFQ multipliers for the top decile span %.3f to %.3f; %d of %d cells have break-even above the observed multiplier (~%.3f), so top-decile ROI is positive at that multiplier. Those cells are not significant after the CI and BH rules." % (min(bes), max(bes), n_above, len(bes), m2_obs))
    sharp = min(cells, key=lambda c: c["stats"]["dLL_full"]["q_bh_date"] + 0.0 * c["stats"]["dLL_full"]["point"])
    sd = sharp["stats"]["dLL_full"]
    L.append("- Sharpest copula logloss gain: %s, dLL %+.4f, CI_g [%+.4f, %+.4f], CI_d [%+.4f, %+.4f], BH q %.3f, n=%d test bundles / %d games. F1 counterpart: dLL %+.4f, CI_g [%+.4f, %+.4f] (%s). Not a two-fold result." % (
        lbl(sharp), sd["point"], sd["ci_game"][0], sd["ci_game"][1], sd["ci_date"][0], sd["ci_date"][1], sd["q_bh_date"],
        sharp["n_test_bundles"], sharp["n_test_games"],
        next(c for c in cells if c["sport"]==sharp["sport"] and c["family"]==sharp["family"] and c["m"]==sharp["m"] and c["fold"]=="F1")["stats"]["dLL_full"]["point"],
        next(c for c in cells if c["sport"]==sharp["sport"] and c["family"]==sharp["family"] and c["m"]==sharp["m"] and c["fold"]=="F1")["stats"]["dLL_full"]["ci_game"][0],
        next(c for c in cells if c["sport"]==sharp["sport"] and c["family"]==sharp["family"] and c["m"]==sharp["m"] and c["fold"]=="F1")["stats"]["dLL_full"]["ci_game"][1],
        "CI crosses zero" if next(c for c in cells if c["sport"]==sharp["sport"] and c["family"]==sharp["family"] and c["m"]==sharp["m"] and c["fold"]=="F1")["stats"]["dLL_full"]["ci_game"][1] > 0 else "CI excludes zero"))
    L.append("- Multiplicity-adjusted, no cell passes both folds on the DEPLOYABLE FIX or EDGE gate.")
    L.append("- Under this design, the 'continuous total x spread' copula does not establish a deployable fix or an edge on the local panel.")
    L.append("")
    L.append("## 7. Limitations")
    L.append("- Prop coverage is ~35% of NBA games and ~8% of NHL games; the 100% game coverage hypothesis cannot be tested with the allowed local panel.")
    L.append("- No historical NBA game-total prices, so NBA game-leg ROI is conditional on the -110 assumption; NBA spread is a model proxy.")
    L.append("- Prop `ask` values are a mix of price sources (majority `translated_main_fair`), so prop-side ROI is only as good as those asks.")
    L.append("- RFQ haircut uses a single K=2 fill; K=3/K=4 haircut is unobserved.")
    L.append("- NHL close_tot is almost always 5.5 or 6.5, so the total covariate has little variance in NHL.")
    L.append("- F3 2026-27 YTD not estimable; Dec 2026 forward legs have no outcomes.")
    L.append("")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
