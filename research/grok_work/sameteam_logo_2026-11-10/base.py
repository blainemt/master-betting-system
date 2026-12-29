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