"""Paper-only Alexandria-methods tests. No bets, no DB writes. promotion=false.

Train: Nov 5 only. Evaluate: Nov 9 only. Never fit on the scored slate.
"""
from __future__ import annotations
import gzip, json, math
from collections import defaultdict, Counter
from itertools import combinations
from pathlib import Path

ROOT = Path("/workspace/master-betting")
OUT = Path("/workspace/master-betting/research/alexandria_methods_2026-11-10")
OUT.mkdir(parents=True, exist_ok=True)
EPS = 1e-6


def clip(p, lo=EPS, hi=1 - EPS):
    return min(hi, max(lo, float(p)))


def brier(ps, ys):
    return sum((p - y) ** 2 for p, y in zip(ps, ys)) / len(ps)


def logloss(ps, ys):
    return -sum(
        y * math.log(clip(p)) + (1 - y) * math.log(clip(1 - p))
        for p, y in zip(ps, ys)
    ) / len(ps)


def wilson(w, n, z=1.96):
    if n == 0:
        return None
    p = w / n
    den = 1 + z * z / n
    center = (p + z * z / (2 * n)) / den
    marg = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return {"hit_rate": p, "lo": center - marg, "hi": center + marg, "n": n, "wins": w}


def load_jsonl(path):
    with gzip.open(path, "rt") as f:
        return [json.loads(l) for l in f]


def y_of(r):
    if r.get("conditional_stat_y") is not None:
        return r["conditional_stat_y"]
    return (r.get("appearance") or {}).get("y")


def novig_yes(yes_ask, no_ask, yes_bid=None, no_bid=None):
    if yes_ask is not None and no_ask is not None and yes_ask > 0 and no_ask > 0:
        return yes_ask / (yes_ask + no_ask)
    if yes_bid is not None and yes_ask is not None:
        return (yes_bid + yes_ask) / 2
    return yes_ask


def form_C(p_model, p_mkt, c=0.10):
    gap = abs(p_model - p_mkt)
    a = 1.0 if c <= 0 else min(1.0, gap / c)
    return (1 - a) * p_model + a * p_mkt


def blend50(p_model, p_mkt):
    return 0.5 * p_model + 0.5 * p_mkt


# -------------------- load --------------------
nov5_grades = load_jsonl(ROOT / "research/overnight_nov3/props_round_20/evidence/resolved_v1/cohort/grades.jsonl.gz")
nov9_grades = load_jsonl(ROOT / "research/overnight_nov3/props_round_28/evidence/evaluation/grades.jsonl.gz")
nov5_panel = load_jsonl(ROOT / "research/overnight_nov3/props_round_4/evidence/complete/forward_offered_panel.jsonl.gz")
nov9_panel = load_jsonl(ROOT / "research/overnight_nov3/props_round_21/evidence/nov9_capture/offered_panel.jsonl.gz")
nov9_snaps = load_jsonl(ROOT / "research/overnight_nov3/props_round_21/evidence/nov9_capture/latest_native_snapshots.jsonl.gz")
nov9_paired = load_jsonl(ROOT / "research/overnight_nov3/props_round_32/evidence/nov9_evaluation/paired_rows.jsonl.gz")
nov9_min_ath = load_jsonl(ROOT / "research/overnight_nov3/props_round_32/evidence/nov9_evaluation/minutes_athletes.jsonl.gz")

q5 = {(r.get("quote") or {}).get("ticker"): r for r in nov5_panel if (r.get("quote") or {}).get("ticker")}
q9 = {r["ticker"]: r for r in nov9_snaps if r.get("ticker")}
p9 = {}
for r in nov9_panel:
    t = (r.get("quote") or {}).get("ticker")
    if t:
        p9[t] = r
paired_by_ticker_side = {(r["ticker"], r["side"]): r for r in nov9_paired}


def opportunity_from_panel(panel_row):
    if not panel_row:
        return None
    rev = panel_row.get("review") or {}
    return rev.get("raw_opportunity")


def enrich(grades, panel_map, snap_map, date):
    out = []
    for r in grades:
        y = y_of(r)
        ticker = r["ticker"]
        panel = panel_map.get(ticker) or {}
        snap = snap_map.get(ticker) or (panel.get("quote") or {})
        yes_ask = snap.get("yes_ask")
        no_ask = snap.get("no_ask")
        p_yes = novig_yes(yes_ask, no_ask, snap.get("yes_bid"), snap.get("no_bid"))
        p_mkt = None if p_yes is None else (p_yes if r["side"] == "yes" else 1 - p_yes)
        ask = yes_ask if r["side"] == "yes" else no_ask
        app = r.get("appearance") or {}
        paired = paired_by_ticker_side.get((ticker, r["side"])) if date == "2026-11-09" else None
        proj = opportunity_from_panel(panel)
        if proj is None and paired is not None:
            proj = paired.get("projected_minutes")
        if p_mkt is None and paired is not None:
            p_mkt = paired.get("market_p")
        out.append({
            "date": date,
            "ticker": ticker,
            "event_id": r.get("event_id") or (panel.get("event") or {}).get("event_id"),
            "team": r.get("team"),
            "side": r["side"],
            "market": r.get("side_market"),
            "selected": bool(r.get("incumbent_selected")),
            "p_model": r.get("original_p"),
            "p_mkt": p_mkt,
            "y": y,
            "ask": ask,
            "mean": r.get("original_mean"),
            "sd": r.get("original_predictive_sd"),
            "stat": app.get("value"),
            "minutes": app.get("minutes"),
            "projected_minutes": proj,
            "minutes_band": r.get("minutes_band"),
        })
    return out


a5 = enrich(nov5_grades, q5, {t: (q5[t].get("quote") or {}) for t in q5}, "2026-11-05")
a9 = enrich(nov9_grades, p9, q9, "2026-11-09")


def resolved(rows, need_mkt=False):
    out = []
    for r in rows:
        if r["y"] not in (0, 1):
            continue
        if r.get("p_model") is None:
            continue
        if need_mkt and r.get("p_mkt") is None:
            continue
        out.append(r)
    return out


def metrics(rows, pget, label):
    use = [r for r in rows if pget(r) is not None]
    if not use:
        return {"label": label, "n": 0}
    ps = [clip(pget(r)) for r in use]
    ys = [int(r["y"]) for r in use]
    n = len(ys)
    w = sum(ys)
    ev = sum(ps) / n
    return {
        "label": label,
        "n": n,
        "wins": w,
        "hit_rate": w / n,
        "mean_p": ev,
        "overconf_pt": (ev - w / n) * 100,
        "brier": brier(ps, ys),
        "logloss": logloss(ps, ys),
        "wilson": wilson(w, n),
        "n_games": len({r["event_id"] for r in use}),
        "n_unders": sum(1 for r in use if r["side"] == "no" or (r.get("market") or "").lower().endswith("under") or r["side"] == "no"),
    }


# -------------------- Test 1: ECAP-lite (James, Radchenko, Rava 2020) --------------------
# Fit g and gamma on Nov 5 OFFERED resolved menu only. Apply to Nov 9.
# g is an odd polynomial about 0.5, estimated from the marginal of p_tilde
# via the paper's risk (eq 13 / 16) without using outcomes.
# gamma is then chosen by Bernoulli log-likelihood of Nov 5 outcomes (eq 19).

train_menu = resolved(a5, need_mkt=False)
test_menu = resolved(a9, need_mkt=False)
train_sel = [r for r in train_menu if r["selected"]]
test_sel = [r for r in test_menu if r["selected"]]


def ecap_apply(p_tilde, gamma, coeffs):
    """p0 from eqs (8)-(10)/(17)-(18) with polynomial g."""
    p = clip(p_tilde)
    g, gp = g_and_deriv(p, coeffs)
    mu = p + gamma * (g + 1 - 2 * p)
    sig2 = gamma * p * (1 - p) + (gamma ** 2) * p * (1 - p) * (gp - 2)
    sig2 = max(0.0, sig2)
    mu = clip(mu)
    # extra shift toward 0.5 (Theorem 1 / eq 6)
    if mu <= 0.5:
        p0 = min(mu + (sig2 / mu if mu > 0 else 0.0), 0.5)
    else:
        p0 = max(0.5, mu - (sig2 / (1 - mu) if mu < 1 else 0.0))
    return clip(p0), clip(mu), sig2


def g_and_deriv(p, coeffs):
    # g(p) = c1 u + c3 u^3 + c5 u^5, u = p-0.5  (odd, so g(0.5)=0, g(p)=-g(1-p))
    u = p - 0.5
    c1, c3, c5 = coeffs
    g = c1 * u + c3 * (u ** 3) + c5 * (u ** 5)
    gp = c1 + 3 * c3 * (u ** 2) + 5 * c5 * (u ** 4)
    return g, gp


def fit_g_polynomial(ps, ridge=1e-6):
    """Minimize empirical risk (13) with a 3-coeff odd polynomial; tiny ridge."""
    # Q(c) = mean(g^2) + 2 mean(g(1-2p) + p(1-p)g') + ridge ||c||^2
    # Linear in the coefficients once we build the normal equations from the
    # quadratic form in c.
    n = len(ps)
    # basis for g: [u, u^3, u^5]; for g': [1, 3u^2, 5u^4]
    GTG = [[0.0] * 3 for _ in range(3)]
    lin = [0.0, 0.0, 0.0]
    for p in ps:
        p = clip(p)
        u = p - 0.5
        b = [u, u ** 3, u ** 5]
        bp = [1.0, 3 * u ** 2, 5 * u ** 4]
        # g^2 term
        for i in range(3):
            for j in range(3):
                GTG[i][j] += b[i] * b[j]
            # 2 g (1-2p) + 2 p(1-p) g'
            lin[i] += 2 * ((1 - 2 * p) * b[i] + p * (1 - p) * bp[i])
    # (2/n) GTG c + (1/n) lin + 2 ridge c = 0
    # (2 GTG + 2 n ridge I) c = -lin
    A = [[2 * GTG[i][j] for j in range(3)] for i in range(3)]
    for i in range(3):
        A[i][i] += 2 * n * ridge
    rhs = [-lin[i] for i in range(3)]
    # 3x3 solve
    def solve3(A, b):
        M = [A[i][:] + [b[i]] for i in range(3)]
        for i in range(3):
            piv = max(range(i, 3), key=lambda r: abs(M[r][i]))
            M[i], M[piv] = M[piv], M[i]
            if abs(M[i][i]) < 1e-12:
                return [0.0, 0.0, 0.0]
            fac = M[i][i]
            for j in range(i, 4):
                M[i][j] /= fac
            for r in range(3):
                if r == i:
                    continue
                f = M[r][i]
                for j in range(i, 4):
                    M[r][j] -= f * M[i][j]
        return [M[i][3] for i in range(3)]

    return tuple(solve3(A, rhs))


g_coeffs = fit_g_polynomial([r["p_model"] for r in train_menu])


def nll_gamma(gamma, rows, coeffs, use_p0=True):
    ll = 0.0
    for r in rows:
        p0, mu, _ = ecap_apply(r["p_model"], gamma, coeffs)
        p = p0 if use_p0 else mu
        y = int(r["y"])
        ll += y * math.log(clip(p)) + (1 - y) * math.log(clip(1 - p))
    return -ll / len(rows)


def grid_min_gamma(rows, coeffs, use_p0=True, grid=None):
    if grid is None:
        # gamma* near 0 = very accurate p_tilde; larger = noisier
        grid = [1e-5, 3e-5, 1e-4, 3e-4, 1e-3, 3e-3, 0.01, 0.02, 0.03, 0.05, 0.08, 0.12, 0.18, 0.25, 0.35, 0.5]
    best = None
    traces = []
    for g in grid:
        nll = nll_gamma(g, rows, coeffs, use_p0=use_p0)
        traces.append({"gamma": g, "nll": nll})
        if best is None or nll < best[0]:
            best = (nll, g)
    # refine around best
    g0 = best[1]
    lo, hi = g0 / 3, g0 * 3
    for i in range(21):
        g = lo + (hi - lo) * i / 20
        nll = nll_gamma(g, rows, coeffs, use_p0=use_p0)
        traces.append({"gamma": g, "nll": nll})
        if nll < best[0]:
            best = (nll, g)
    return best[1], best[0], traces


gamma_p0, nll_p0, traces_p0 = grid_min_gamma(train_menu, g_coeffs, use_p0=True)
gamma_mu, nll_mu, traces_mu = grid_min_gamma(train_menu, g_coeffs, use_p0=False)

# Also a simple logit-Gaussian Tweedie / James-Stein toward the menu mean of logit(p),
# with noise variance fit on Nov 5 outcomes (method of moments + a loglik refine).


def logit(p):
    p = clip(p)
    return math.log(p / (1 - p))


def invlogit(z):
    if z >= 0:
        e = math.exp(-z)
        return 1 / (1 + e)
    e = math.exp(z)
    return e / (1 + e)


logits_train = [logit(r["p_model"]) for r in train_menu]
m_logit = sum(logits_train) / len(logits_train)
v_logit = sum((z - m_logit) ** 2 for z in logits_train) / max(1, len(logits_train) - 1)


def residual_noise_var(rows):
    # E[(y-p)^2] = E[p(1-p)] + E[(p_tilde - p)^2]  (approx if p_tilde near p)
    # so estimated Var(p_tilde - p) = max(0, mse - mean p(1-p))
    mse = sum((r["p_model"] - r["y"]) ** 2 for r in rows) / len(rows)
    bern = sum(r["p_model"] * (1 - r["p_model"]) for r in rows) / len(rows)
    return max(0.0, mse - bern), mse, bern


noise_var, mse5, bern5 = residual_noise_var(train_menu)
# map to a logit-scale noise via delta method average: var(logit) ≈ var(p) / [p(1-p)]^2
if noise_var > 0:
    s2_logit = sum(
        noise_var / ((clip(r["p_model"]) * (1 - clip(r["p_model"]))) ** 2)
        for r in train_menu
    ) / len(train_menu)
else:
    s2_logit = 0.0
shrink_js = 0.0 if v_logit <= 0 else min(1.0, s2_logit / v_logit)


def js_logit(p, shrink=shrink_js, m=m_logit):
    z = logit(p)
    z2 = (1 - shrink) * z + shrink * m
    return invlogit(z2)


# Fine-tune shrink on Nov 5 logloss (still train only)
def nll_js(shrink, rows):
    return logloss([js_logit(r["p_model"], shrink=shrink) for r in rows], [int(r["y"]) for r in rows])


best_js = (nll_js(shrink_js, train_menu), shrink_js)
for s in [i / 20 for i in range(0, 21)]:
    nll = nll_js(s, train_menu)
    if nll < best_js[0]:
        best_js = (nll, s)
shrink_js_ll = best_js[1]


def p_ecap(r, gamma=gamma_p0, use_p0=True):
    p0, mu, _ = ecap_apply(r["p_model"], gamma, g_coeffs)
    return p0 if use_p0 else mu


# Baselines that need market
train_mkt = resolved(a5, need_mkt=True)
test_mkt = resolved(a9, need_mkt=True)
train_sel_mkt = [r for r in train_mkt if r["selected"]]
test_sel_mkt = [r for r in test_mkt if r["selected"]]


def collect_metrics():
    out = {}
    sets = {
        "nov5_offered": train_menu,
        "nov5_selected": train_sel,
        "nov9_offered": test_menu,
        "nov9_selected": test_sel,
    }
    mkt_sets = {
        "nov5_offered_mkt": train_mkt,
        "nov5_selected_mkt": train_sel_mkt,
        "nov9_offered_mkt": test_mkt,
        "nov9_selected_mkt": test_sel_mkt,
    }
    specs = {
        "model": lambda r: r["p_model"],
        "ecap_p0": lambda r: p_ecap(r, gamma_p0, True),
        "ecap_mu": lambda r: p_ecap(r, gamma_mu, False),
        "js_logit_mom": lambda r: js_logit(r["p_model"], shrink=shrink_js),
        "js_logit_ll": lambda r: js_logit(r["p_model"], shrink=shrink_js_ll),
    }
    mkt_specs = {
        "market": lambda r: r["p_mkt"],
        "form_C_c0.10": lambda r: form_C(r["p_model"], r["p_mkt"], 0.10),
        "blend_50_50": lambda r: blend50(r["p_model"], r["p_mkt"]),
    }
    for name, rows in sets.items():
        out[name] = {k: metrics(rows, fn, k) for k, fn in specs.items()}
    for name, rows in mkt_sets.items():
        out[name] = {k: metrics(rows, fn, k) for k, fn in list(specs.items()) + list(mkt_specs.items())}
    # over/under split on Nov 9 selected
    unders = [r for r in test_sel if r["side"] == "no"]
    overs = [r for r in test_sel if r["side"] == "yes"]
    out["nov9_selected_unders"] = {k: metrics(unders, fn, k) for k, fn in specs.items()}
    out["nov9_selected_overs"] = {k: metrics(overs, fn, k) for k, fn in specs.items()}
    if test_sel_mkt:
        u = [r for r in test_sel_mkt if r["side"] == "no"]
        o = [r for r in test_sel_mkt if r["side"] == "yes"]
        out["nov9_selected_unders_mkt"] = {k: metrics(u, fn, k) for k, fn in list(specs.items()) + list(mkt_specs.items())}
        out["nov9_selected_overs_mkt"] = {k: metrics(o, fn, k) for k, fn in list(specs.items()) + list(mkt_specs.items())}
    return out


ecap_metrics = collect_metrics()

# How much does ECAP move selected p?
def move_stats(rows, fn, tag):
    diffs = [fn(r) - r["p_model"] for r in rows]
    return {
        "tag": tag,
        "n": len(diffs),
        "mean_delta": sum(diffs) / len(diffs) if diffs else None,
        "mean_abs_delta": sum(abs(d) for d in diffs) / len(diffs) if diffs else None,
        "mean_p_before": sum(r["p_model"] for r in rows) / len(rows) if rows else None,
        "mean_p_after": sum(fn(r) for r in rows) / len(rows) if rows else None,
    }


# -------------------- Test 2: Gaussian copula / shared-game factor on same-team residuals --------------------
# Fit Pearson residual correlation on Nov 5 same-team (and same-event) resolved pairs.
# Evaluate pairwise joint log loss on Nov 9 vs independence, using the frozen rho
# and a Gaussian copula on the binary (or latent-normal) scale.


def residual(r):
    return r["y"] - r["p_model"]


def pair_corr(rows, keyfn):
    groups = defaultdict(list)
    for r in rows:
        k = keyfn(r)
        if k is None:
            continue
        groups[k].append(r)
    xs, ys = [], []
    n_groups = 0
    n_pairs = 0
    for k, items in groups.items():
        if len(items) < 2:
            continue
        n_groups += 1
        for a, b in combinations(items, 2):
            xs.append(residual(a))
            ys.append(residual(b))
            n_pairs += 1
    if len(xs) < 3:
        return {"n_pairs": n_pairs, "n_groups": n_groups, "rho": None}
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    vx = sum((x - mx) ** 2 for x in xs)
    vy = sum((y - my) ** 2 for y in ys)
    rho = num / math.sqrt(vx * vy) if vx > 0 and vy > 0 else 0.0
    return {"n_pairs": n_pairs, "n_groups": n_groups, "rho": rho, "mean_x": mx, "mean_y": my}


def norm_cdf(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def norm_ppf(p):
    # Acklam approximation
    p = clip(p, 1e-12, 1 - 1e-12)
    a = [0, -3.969683028665376e01, 2.209460984245205e02, -2.759285104469687e02, 1.383577509590705e02, -3.066479806614716e01, 2.506628277459239e00]
    b = [0, -5.447609879822406e01, 1.615858368580409e02, -1.556989798598866e02, 6.680131188771972e01, -1.328068155288572e01]
    c = [0, -7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e00, -2.549732539343734e00, 4.374664141464968e00, 2.938163469594380e00]
    d = [0, 7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e00, 3.754408661907416e00]
    plow = 0.02425
    phigh = 1 - plow
    if p < plow:
        q = math.sqrt(-2 * math.log(p))
        return (((((c[1] * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) * q + c[6]) / (
            ((((d[1] * q + d[2]) * q + d[3]) * q + d[4]) * q + 1)
        )
    if p > phigh:
        q = math.sqrt(-2 * math.log(1 - p))
        return -(((((c[1] * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) * q + c[6]) / (
            ((((d[1] * q + d[2]) * q + d[3]) * q + d[4]) * q + 1)
        )
    q = p - 0.5
    r = q * q
    return (
        (((((a[1] * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * r + a[6]) * q
        / (((((b[1] * r + b[2]) * r + b[3]) * r + b[4]) * r + b[5]) * r + 1)
    )


def bivariate_norm_p11(p1, p2, rho, n_grid=256):
    """P(U>z1, V>z2) for standard bivariate normal with corr rho, via Gaussian copula
    C(p1,p2) = P(both 'success') if success is the modeled binary with margins p1,p2.
    We want P(Y1=1, Y2=1) = C_rho(p1, p2).
    Use a simple 1-D Gauss-Hermite / numerical integral over a truncated normal.
    """
    p1, p2 = clip(p1), clip(p2)
    if abs(rho) < 1e-9:
        return p1 * p2
    rho = max(-0.999, min(0.999, rho))
    # P(Z1 <= z1, Z2 <= z2) for z = ppf(p)
    # We need the Gaussian copula CDF C(p1,p2) = Phi_rho(ppf(p1), ppf(p2))
    z1, z2 = norm_ppf(p1), norm_ppf(p2)
    # Integrate phi(x) * Phi((z2 - rho x)/sqrt(1-rho^2)) from -inf to z1
    s = math.sqrt(1 - rho * rho)
    # trapezoid on a wide grid
    lo, hi = -8.0, z1
    n = n_grid
    dx = (hi - lo) / n
    acc = 0.0
    for i in range(n + 1):
        x = lo + i * dx
        w = 0.5 if i == 0 or i == n else 1.0
        phi = math.exp(-0.5 * x * x) / math.sqrt(2 * math.pi)
        acc += w * phi * norm_cdf((z2 - rho * x) / s)
    return max(1e-12, min(1 - 1e-12, acc * dx))


def pair_joint_scores(rows, rho, keyfn):
    groups = defaultdict(list)
    for r in rows:
        k = keyfn(r)
        if k is not None:
            groups[k].append(r)
    recs = []
    for k, items in groups.items():
        if len(items) < 2:
            continue
        # cap pairs per group to avoid O(n^2) explosion dominating: use all, but Nov 9 menu is large
        # same-team in one game can be hundreds of contracts. Sample all unique pairs would be huge
        # and many are the same player different lines / both sides. Restrict to unique (ticker prefix / player-line side)
        # Use all pairs but if > 200 items, skip the combinatorial blowup by pairing only distinct tickers' first side.
        # Better: unique (event, team, ticker) already; many tickers are yes/no of same contract.
        # Keep one row per ticker (the 'yes' side if present else the row).
        by_t = {}
        for r in items:
            by_t.setdefault(r["ticker"], r)
        items = list(by_t.values())
        if len(items) < 2:
            continue
        # To keep this cheap and less dominated by highly dependent line ladders,
        # pair only contracts with different tickers; still can be many. Cap at 80 random-ish by sorting.
        items = sorted(items, key=lambda r: r["ticker"])
        if len(items) > 40:
            # take equally spaced subset to represent the group without 40^2=1600 being too heavy... 40c2=780 ok
            step = max(1, len(items) // 40)
            items = items[::step][:40]
        for a, b in combinations(items, 2):
            p1, p2 = clip(a["p_model"]), clip(b["p_model"])
            yboth = int(a["y"] == 1 and b["y"] == 1)
            p_ind = clip(p1 * p2)
            p_cop = clip(bivariate_norm_p11(p1, p2, rho))
            recs.append({"y": yboth, "p_ind": p_ind, "p_cop": p_cop, "p1": p1, "p2": p2})
    if not recs:
        return {"n_pairs": 0}
    ys = [r["y"] for r in recs]
    return {
        "n_pairs": len(recs),
        "both_hit_rate": sum(ys) / len(ys),
        "mean_p_ind": sum(r["p_ind"] for r in recs) / len(recs),
        "mean_p_cop": sum(r["p_cop"] for r in recs) / len(recs),
        "logloss_ind": logloss([r["p_ind"] for r in recs], ys),
        "logloss_cop": logloss([r["p_cop"] for r in recs], ys),
        "brier_ind": brier([r["p_ind"] for r in recs], ys),
        "brier_cop": brier([r["p_cop"] for r in recs], ys),
        "delta_logloss_cop_minus_ind": logloss([r["p_cop"] for r in recs], ys) - logloss([r["p_ind"] for r in recs], ys),
    }


same_team = lambda r: (r["event_id"], r["team"])
same_event = lambda r: r["event_id"]
cross_team = None  # handled below

rho_team_5 = pair_corr(train_menu, same_team)
rho_event_5 = pair_corr(train_menu, same_event)

# opposing-team pairs: same event, different team
def opp_key_pairs_corr(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[r["event_id"]].append(r)
    xs, ys = [], []
    n_pairs = 0
    n_games = 0
    for eid, items in groups.items():
        teams = defaultdict(list)
        for r in items:
            teams[r["team"]].append(r)
        if len(teams) < 2:
            continue
        n_games += 1
        tlist = list(teams.values())
        # only first two teams
        A, B = tlist[0], tlist[1]
        # subsample
        A = sorted(A, key=lambda r: r["ticker"])[:: max(1, len(A) // 30)][:30]
        B = sorted(B, key=lambda r: r["ticker"])[:: max(1, len(B) // 30)][:30]
        for a in A:
            for b in B:
                xs.append(residual(a))
                ys.append(residual(b))
                n_pairs += 1
    if len(xs) < 3:
        return {"n_pairs": n_pairs, "n_groups": n_games, "rho": None}
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    vx = sum((x - mx) ** 2 for x in xs)
    vy = sum((y - my) ** 2 for y in ys)
    rho = num / math.sqrt(vx * vy) if vx > 0 and vy > 0 else 0.0
    return {"n_pairs": n_pairs, "n_groups": n_games, "rho": rho}


rho_opp_5 = opp_key_pairs_corr(train_menu)
rho_team_9_diagnostic = pair_corr(test_menu, same_team)  # diagnostic only, not used to fit
rho_opp_9_diagnostic = opp_key_pairs_corr(test_menu)

cop_team_9 = pair_joint_scores(test_menu, rho_team_5["rho"] or 0.0, same_team)
# sanity: independence rho=0 should match ind; also evaluate a frozen 0.08 from the already-known Nov 9 diagnostic? NO that's leak. Only Nov 5 rho.

# -------------------- Test 3: minutes residual model transfer --------------------
# Unique (event, team, ticker-player) minutes: use projected_minutes vs actual minutes.
# Fit SD on Nov 5 unique athlete-games; score coverage / RMSE on Nov 9. No p re-fit.


def unique_minutes(rows):
    # one row per (event_id, team, player-ish). We don't always have player; use projected+actual pair
    # appearance minutes is at contract level but same for a player-game. Use (event_id, team, projected, minutes)
    seen = {}
    for r in rows:
        if r.get("projected_minutes") is None or r.get("minutes") is None:
            continue
        # identity: event + team + rounded proj as a proxy is weak; use event+team+minutes+proj as player-game
        # Better: ticker contains player. Use ticker stem before last hyphen threshold? Use event_id + team + int(minutes already same)
        # Extract player token from ticker after event: KXNBAPTS-26NOV09CLECHA-CHAGALLEN8-10 -> CHAGALLEN
        parts = (r["ticker"] or "").split("-")
        player = parts[2] if len(parts) >= 3 else r["ticker"]
        # strip trailing digits
        i = len(player)
        while i > 0 and player[i - 1].isdigit():
            i -= 1
        player = player[:i]
        key = (r["event_id"], r["team"], player)
        if key not in seen:
            seen[key] = {
                "event_id": r["event_id"],
                "team": r["team"],
                "player": player,
                "projected": float(r["projected_minutes"]),
                "actual": float(r["minutes"]),
            }
    return list(seen.values())


min5 = unique_minutes(a5)
min9 = unique_minutes(a9)
# also join minutes_athletes for nov9 if missing
if len(min9) < 10 and nov9_min_ath:
    # already should be populated from appearance.minutes
    pass


def minutes_stats(rows, sd=None, bias=0.0):
    if not rows:
        return {"n": 0}
    errs = [r["actual"] - (r["projected"] + bias) for r in rows]
    n = len(errs)
    mse = sum(e * e for e in errs) / n
    mae = sum(abs(e) for e in errs) / n
    mean = sum(errs) / n
    var = sum((e - mean) ** 2 for e in errs) / max(1, n - 1)
    out = {"n": n, "rmse": math.sqrt(mse), "mae": mae, "mean_error": mean, "sd_error": math.sqrt(var), "n_games": len({r["event_id"] for r in rows})}
    if sd is not None and sd > 0:
        z = [(r["actual"] - r["projected"] - bias) / sd for r in rows]
        out["coverage_50"] = sum(abs(zi) <= 0.67449 for zi in z) / n
        out["coverage_80"] = sum(abs(zi) <= 1.28155 for zi in z) / n
        out["coverage_95"] = sum(abs(zi) <= 1.95996 for zi in z) / n
        out["mean_z"] = sum(z) / n
        out["sd_z"] = math.sqrt(sum((zi - sum(z) / n) ** 2 for zi in z) / max(1, n - 1))
        out["frozen_sd"] = sd
        out["frozen_bias"] = bias
    return out


# Fit mean bias + SD on Nov 5, freeze, score Nov 9
if min5:
    bias5 = sum(r["actual"] - r["projected"] for r in min5) / len(min5)
    sd5_raw = math.sqrt(
        sum((r["actual"] - r["projected"] - bias5) ** 2 for r in min5) / max(1, len(min5) - 1)
    )
    sd5_uncentered = math.sqrt(
        sum((r["actual"] - r["projected"]) ** 2 for r in min5) / max(1, len(min5) - 1)
    )
else:
    bias5 = 0.0
    sd5_raw = None
    sd5_uncentered = None

min_train = minutes_stats(min5)
min_test_centered = minutes_stats(min9, sd=sd5_raw, bias=bias5)
min_test_uncentered = minutes_stats(min9, sd=sd5_uncentered, bias=0.0)
# naive: ignore bias, use uncentered SD

# Did large minutes misses concentrate in selected-leg losses? Diagnostic only (uses actual minutes).
sel9 = test_sel
misses = [r for r in sel9 if r["y"] == 0 and r.get("minutes") is not None and r.get("projected_minutes") is not None]
hits = [r for r in sel9 if r["y"] == 1 and r.get("minutes") is not None and r.get("projected_minutes") is not None]


def mean_abs_min_err(rows):
    if not rows:
        return None
    return sum(abs(r["minutes"] - r["projected_minutes"]) for r in rows) / len(rows)


# Signed error: actual - projected (positive = played more than projected)
def mean_signed_min_err(rows):
    if not rows:
        return None
    return sum(r["minutes"] - r["projected_minutes"] for r in rows) / len(rows)


# -------------------- assemble report --------------------
report = {
    "promotion": False,
    "split": {
        "train": "2026-11-05 offered NBA prop menu, resolved only; 2 games",
        "test": "2026-11-09 offered / selected NBA prop menu, resolved only; 8 games",
        "fit_on_eval_slate": False,
    },
    "sample_sizes": {
        "nov5_offered_resolved": len(train_menu),
        "nov5_selected_resolved": len(train_sel),
        "nov5_offered_with_market": len(train_mkt),
        "nov5_selected_with_market": len(train_sel_mkt),
        "nov5_games": len({r["event_id"] for r in train_menu}),
        "nov9_offered_resolved": len(test_menu),
        "nov9_selected_resolved": len(test_sel),
        "nov9_offered_with_market": len(test_mkt),
        "nov9_selected_with_market": len(test_sel_mkt),
        "nov9_games": len({r["event_id"] for r in test_menu}),
        "nov9_selected_unresolved_excluded": sum(1 for r in a9 if r["selected"] and r["y"] not in (0, 1)),
    },
    "test1_ecap": {
        "g_coeffs_c1_c3_c5": list(g_coeffs),
        "gamma_p0_fit_nov5_offered_loglik": gamma_p0,
        "nll_p0_nov5": nll_p0,
        "gamma_mu_fit_nov5_offered_loglik": gamma_mu,
        "nll_mu_nov5": nll_mu,
        "js_logit": {
            "menu_logit_mean": m_logit,
            "menu_logit_var": v_logit,
            "moment_noise_var_p": noise_var,
            "nov5_mse": mse5,
            "nov5_mean_p1mp": bern5,
            "s2_logit_delta": s2_logit,
            "shrink_moment": shrink_js,
            "shrink_loglik": shrink_js_ll,
            "nll_shrink_ll_nov5": best_js[0],
        },
        "movement_nov9_selected_ecap_p0": move_stats(test_sel, lambda r: p_ecap(r, gamma_p0, True), "ecap_p0"),
        "movement_nov9_selected_ecap_mu": move_stats(test_sel, lambda r: p_ecap(r, gamma_mu, False), "ecap_mu"),
        "movement_nov9_selected_js_ll": move_stats(test_sel, lambda r: js_logit(r["p_model"], shrink=shrink_js_ll), "js_ll"),
        "metrics": ecap_metrics,
        "note": "ECAP g is fit from the Nov 5 marginal of model probabilities only (no outcomes). gamma and the logit shrink are fit from Nov 5 outcomes. Form C and 50/50 are frozen baselines, not refit.",
    },
    "test2_copula": {
        "rho_same_team_nov5": rho_team_5,
        "rho_same_event_nov5": rho_event_5,
        "rho_opp_team_nov5": rho_opp_5,
        "rho_same_team_nov9_diagnostic_not_used_for_fit": rho_team_9_diagnostic,
        "rho_opp_team_nov9_diagnostic_not_used_for_fit": rho_opp_9_diagnostic,
        "nov9_same_team_pairs_scored_with_frozen_nov5_rho": cop_team_9,
        "note": "Gaussian copula C_rho(p1,p2) with rho frozen from Nov 5 same-team residual correlation. Pair subsample within each team-game is equally spaced, max 40 contracts, unique tickers, to avoid line-ladder explosion. Nov 9 rhos are diagnostics only.",
    },
    "test3_minutes": {
        "nov5_fit": min_train,
        "nov5_bias": bias5,
        "nov5_sd_centered": sd5_raw,
        "nov5_sd_uncentered": sd5_uncentered,
        "nov9_with_frozen_centered": min_test_centered,
        "nov9_with_frozen_uncentered": min_test_uncentered,
        "nov9_selected_abs_minutes_error_hits": {"n": len(hits), "mae": mean_abs_min_err(hits), "mean_signed": mean_signed_min_err(hits)},
        "nov9_selected_abs_minutes_error_misses": {"n": len(misses), "mae": mean_abs_min_err(misses), "mean_signed": mean_signed_min_err(misses)},
        "note": "Minutes residual mean and SD fit on unique Nov 5 player-games (projected opportunity vs actual minutes). Frozen and scored on unique Nov 9 player-games. Cannot recompute over/under probabilities on Nov 9 because original_mean / original_predictive_sd are not on the Nov 9 grade file. Selected hit/miss minutes errors are a diagnostic that uses realized minutes.",
    },
}

(OUT / "paper_tests.json").write_text(json.dumps(report, indent=2, default=str))

# printable summary
def fmt(m):
    if not m or not m.get("n"):
        return "n=0"
    return (
        f"n={m['n']} games={m.get('n_games')}  hit={m['wins']}/{m['n']}={m['hit_rate']:.3f}  "
        f"mean_p={m['mean_p']:.3f}  overconf={m['overconf_pt']:+.2f}pt  "
        f"logloss={m['logloss']:.4f}  brier={m['brier']:.4f}"
    )

print("=" * 80)
print("SAMPLE SIZES", json.dumps(report["sample_sizes"], indent=2))
print("\nECAP gamma_p0=%.5f  gamma_mu=%.5f  g=%s" % (gamma_p0, gamma_mu, g_coeffs))
print("JS shrink moment=%.3f  loglik=%.3f  noise_var_p=%.5f  mse5=%.5f bern5=%.5f" % (shrink_js, shrink_js_ll, noise_var, mse5, bern5))
print("\n--- Nov 5 offered (train, in-sample) ---")
for k, m in ecap_metrics["nov5_offered"].items():
    print(f"  {k:18s} {fmt(m)}")
print("--- Nov 5 selected (train, in-sample) ---")
for k, m in ecap_metrics["nov5_selected"].items():
    print(f"  {k:18s} {fmt(m)}")
print("\n--- Nov 9 offered (TEST) ---")
for k, m in ecap_metrics["nov9_offered"].items():
    print(f"  {k:18s} {fmt(m)}")
print("--- Nov 9 selected (TEST) ---")
for k, m in ecap_metrics["nov9_selected"].items():
    print(f"  {k:18s} {fmt(m)}")
print("--- Nov 9 selected + market baselines ---")
for k, m in ecap_metrics["nov9_selected_mkt"].items():
    print(f"  {k:18s} {fmt(m)}")
print("--- Nov 9 selected unders ---")
for k, m in ecap_metrics["nov9_selected_unders"].items():
    print(f"  {k:18s} {fmt(m)}")
print("--- Nov 9 selected overs ---")
for k, m in ecap_metrics["nov9_selected_overs"].items():
    print(f"  {k:18s} {fmt(m)}")
print("\nMOVEMENT", json.dumps(report["test1_ecap"]["movement_nov9_selected_ecap_p0"], indent=2))
print("JS MOVEMENT", json.dumps(report["test1_ecap"]["movement_nov9_selected_js_ll"], indent=2))
print("\nCOPULA rho_team_5", rho_team_5)
print("COPULA rho_opp_5", rho_opp_5)
print("COPULA nov9 diagnostic rho_team", rho_team_9_diagnostic)
print("COPULA scored", json.dumps(cop_team_9, indent=2))
print("\nMINUTES train", min_train, "bias", bias5, "sd", sd5_raw)
print("MINUTES test centered", min_test_centered)
print("MINUTES test uncentered", min_test_uncentered)
print("MINUTES selected hits", report["test3_minutes"]["nov9_selected_abs_minutes_error_hits"])
print("MINUTES selected misses", report["test3_minutes"]["nov9_selected_abs_minutes_error_misses"])
print("\nWrote", OUT / "paper_tests.json")
