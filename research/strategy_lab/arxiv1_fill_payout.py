#!/usr/bin/env python3
"""ARXIV-1 fill-payout (RFQ cut) model. Prereg: research/strategy_lab/arxiv1_fill_payout_spec.md
SHA-256 772b2323c330723a48f8933a981d39abc42e2cb743716a4900cf448c5e445b8d
Read-only on data/real_kalshi_combos.jsonl and referenced legs/receipt JSON. Paper only.
Writes research/strategy_lab/arxiv1_fill_payout.json and .md only.
"""
import json, math, os, re, hashlib
from collections import Counter, defaultdict
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import numpy as np
from sklearn.linear_model import Ridge
from sklearn.isotonic import IsotonicRegression

ROOT = "/workspace/master-betting"
os.chdir(ROOT)
SPEC = "research/strategy_lab/arxiv1_fill_payout_spec.md"
SPEC_SHA = "772b2323c330723a48f8933a981d39abc42e2cb743716a4900cf448c5e445b8d"
assert hashlib.sha256(open(SPEC, "rb").read()).hexdigest() == SPEC_SHA, "spec changed after lock"
ET = ZoneInfo("America/New_York"); PT = ZoneInfo("America/Los_Angeles"); UTC = timezone.utc
SEED = 20261230; B = 2000
rng = np.random.default_rng(SEED)
EXCL_EVENTS = {"settlement","missed_legs_final_regrade","leg_grades_update","close","ev_correction","fill_reconciliation","correction","ticket_dead_unsettled","combo_group"}
MONTHS = {"JAN":1,"FEB":2,"MAR":3,"APR":4,"MAY":5,"JUN":6,"JUL":7,"AUG":8,"SEP":9,"OCT":10,"NOV":11,"DEC":12}

def parse_ts(v, tz):
    if v is None: return None
    s = str(v).strip()
    if not s: return None
    if s.endswith(" PT") or s.endswith(" PDT") or s.endswith(" PST"):
        s = s.rsplit(" ", 1)[0].strip(); tz = PT
    if s.endswith("Z"): s = s[:-1] + "+00:00"
    try: dt = datetime.fromisoformat(s)
    except Exception: return None
    if dt.tzinfo is None: dt = dt.replace(tzinfo=tz)
    return dt

def fill_ts(r):
    for k, tz in (("placed_at", PT), ("ts_pt", PT), ("fill_time_utc", UTC), ("fill_pt", PT), ("placed_pt", PT), ("ts_rfq", PT), ("ts", UTC)):
        if r.get(k):
            dt = parse_ts(r[k], tz)
            if dt: return dt, k
    return None, None

def fnum(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except Exception:
        return None

def load_json(path):
    full = path if os.path.isabs(path) else os.path.join(ROOT, path)
    try:
        with open(full) as f: return json.load(f)
    except Exception:
        return None

def legs_list(d):
    if isinstance(d, list): return d
    if isinstance(d, dict):
        for k in ("legs", "ticket", "items", "bets"):
            if isinstance(d.get(k), list): return d[k]
    return None

def leg_ticker(l):
    if isinstance(l, dict): return l.get("market_ticker") or l.get("ticker") or l.get("kalshi_ticker")
    if isinstance(l, list) and l: return l[0]
    if isinstance(l, str): return l
    return None

def leg_side(l):
    if isinstance(l, dict):
        s = str(l.get("side") or "").strip().lower()
        if s in ("yes", "no"): return s
        if l.get("yes_ask") is not None and l.get("no_ask") is None: return "yes"
        if l.get("no_ask") is not None and l.get("yes_ask") is None: return "no"
        return None
    if isinstance(l, list) and len(l) > 1:
        s = str(l[1]).strip().lower()
        return s if s in ("yes", "no") else None
    return None

def norm_ask(v):
    fv = fnum(v)
    if fv is None: return None
    if 1.0 < fv <= 100.0: fv /= 100.0
    return fv if 0.0 < fv < 1.0 else None

def leg_ask(l):
    if isinstance(l, list):
        return norm_ask(l[2]) if len(l) > 2 else None
    if not isinstance(l, dict): return None
    side = leg_side(l)
    for k in ("side_ask", "ask", "ask_now", "market_ask", "live_ask", "ask_at_build", "price"):
        a = norm_ask(l.get(k))
        if a is not None: return a
    if side == "no":
        a = norm_ask(l.get("no_ask"))
        if a is not None: return a
        return None
    return norm_ask(l.get("yes_ask"))

def sport_of(l):
    if isinstance(l, dict):
        s = str(l.get("sport") or l.get("league") or "").strip().lower()
        if s in ("nba","nfl","nhl","mlb","wnba"): return s
        if s in ("cbb","ncaab","ncaamb","ncaabb"): return "ncaab"
        if s in ("cfb","ncaaf","ncaafb"): return "ncaaf"
    tk = str(leg_ticker(l) or "").upper()
    for pre, sp in (("KXNBA","nba"),("KXNFL","nfl"),("KXNHL","nhl"),("KXNCAAMB","ncaab"),("KXNCAAWB","ncaab"),("KXNCAAF","ncaaf"),("KXCFB","ncaaf"),("KXMLB","mlb"),("KXWNBA","wnba")):
        if tk.startswith(pre): return sp
    return "other"

def game_of(l):
    tk = str(leg_ticker(l) or "")
    parts = tk.split("-")
    if len(parts) >= 2 and len(parts[1]) >= 7 and parts[1][0].isdigit():
        return parts[1]
    if isinstance(l, dict):
        for k in ("event_ticker", "event", "game_key", "game"):
            v = l.get(k)
            if isinstance(v, str) and len(v) > 2: return v
    return tk

def is_prot(l):
    tk = str(leg_ticker(l) or "").upper().split("-")[0]
    if "PROT" in tk: return True
    if isinstance(l, dict) and (l.get("protected") is True or l.get("protected_picks") is True): return True
    return False

def leg_live(l):
    if isinstance(l, dict):
        if l.get("in_game") is True or l.get("placed_in_game") is True: return True
        if str(l.get("phase") or "").lower() == "live": return True
    return False

def filled_mult(r):
    C = fnum(r.get("contracts"))
    if C and C > 0:
        for k in ("stake_allin", "all_in", "allin", "stake"):
            v = fnum(r.get(k))
            if v and v > 0: return C / v, "contracts/" + k
        cost = fnum(r.get("cost"))
        fee = fnum(r.get("fee") if r.get("fee") is not None else r.get("fees"))
        if cost and cost > 0 and fee is not None: return C / (cost + fee), "contracts/(cost+fee)"
        tc = fnum(r.get("total_cost"))
        if tc and tc > 0: return C / tc, "contracts/total_cost"
    pd_, cd = fnum(r.get("payout_dollars")), fnum(r.get("cost_dollars"))
    if pd_ and cd and cd > 0: return pd_ / cd, "payout_dollars/cost_dollars"
    v = fnum(r.get("filled_allin_mult"))
    if v and v > 0: return v, "filled_allin_mult"
    return None, None

def parse_target(r):
    for k in ("target_multiple", "target_mult", "requested_target"):
        v = r.get(k)
        if v is not None:
            s = str(v).strip().lower().replace("x", "")
            t = fnum(s)
            if t: return t
    return None

# ---------------- build panel ----------------
rows = [json.loads(l) for l in open("data/real_kalshi_combos.jsonl") if l.strip()]
cov = Counter()
panel = []
seen_orders = set()
for i, r in enumerate(rows):
    cov["rows_total"] += 1
    if r.get("row_type") == "leg_grades": continue
    if r.get("event") in EXCL_EVENTS: continue
    legs = legs_list(r.get("legs")) if isinstance(r.get("legs"), list) and r.get("legs") else None
    if legs is None and r.get("legs_file"):
        legs = legs_list(load_json(r["legs_file"]))
    receipt = load_json(r["receipt"]) if r.get("receipt") else None
    if legs is None and receipt is not None:
        legs = legs_list(receipt)
    if not legs: continue
    cov["candidate_fill_rows"] += 1
    dt, tkey = fill_ts(r)
    if dt is None:
        cov["excluded_no_placement_ts"] += 1; continue
    fet = dt.astimezone(ET).date().isoformat()
    if fet >= "2026-12-28":
        cov["excluded_holdout_placed_on_or_after_2026_12_28_ET"] += 1; continue
    if r.get("mode") == "mve_taker_limit_buy":
        cov["excluded_taker_limit_buy_not_rfq"] += 1; continue
    oid = r.get("order_id")
    if oid:
        if oid in seen_orders:
            cov["excluded_duplicate_order_id"] += 1; continue
        seen_orders.add(oid)
    F, fsrc = filled_mult(r)
    if F is None or F <= 0:
        cov["excluded_no_filled_multiple"] += 1; continue
    # legs from receipt if inline legs are strings without asks
    asks = [leg_ask(l) for l in legs]
    if not all(a is not None for a in asks) and receipt is not None:
        rl = legs_list(receipt)
        if rl and len(rl) == len(legs):
            ra = [leg_ask(l) for l in rl]
            if all(a is not None for a in ra):
                legs, asks = rl, ra
                cov["legs_recovered_from_receipt"] += 1
    prod = math.prod(1.0 / a for a in asks) if asks and all(a is not None for a in asks) else None
    stored = fnum(r.get("posted_mult"))
    if prod:
        P, psrc = prod, "leg_ask_product"
    elif stored and stored > 0:
        P, psrc = stored, "stored_posted_mult"
    else:
        cov["excluded_no_posted_multiple"] += 1; continue
    mismatch = None
    if prod and stored and stored > 0:
        mismatch = stored / prod - 1.0
    n = len(legs)
    sides = [leg_side(l) for l in legs]
    known = [s for s in sides if s]
    side_missing = 0 if known else 1
    no_share = (sum(1 for s in known if s == "no") / len(known)) if known else None
    sports = set(sport_of(l) for l in legs)
    games = Counter(game_of(l) for l in legs)
    label = " ".join(str(r.get(k) or "") for k in ("tag", "ticket", "label", "kind")).upper()
    ll, pl = fnum(r.get("live_legs")), fnum(r.get("pregame_legs"))
    is_live = bool(r.get("in_game") is True or r.get("live") is True
                   or (ll is not None and ll > 0 and (pl is None or ll >= pl))
                   or "LIVE" in label or "INGAME" in label
                   or any(leg_live(l) for l in legs))
    hour = dt.astimezone(ET).hour
    tick = r.get("market_ticker") or r.get("ticker") or r.get("mve") or r.get("market") or ("row%d" % i)
    panel.append(dict(
        row=i, tag=r.get("tag") or r.get("ticket"), ticket=tick, order_id=oid,
        fill_et=fet, fill_ts_et=dt.astimezone(ET).isoformat(), ts_key=tkey, slate_date=r.get("slate_date"),
        n_legs=n, P=P, P_src=psrc, stored_posted=stored, posted_mismatch=mismatch, F=F, F_src=fsrc,
        cut=P / F, logP=math.log(P), logF=math.log(F), logcut=math.log(P / F),
        prot_share=sum(1 for l in legs if is_prot(l)) / n,
        no_share=no_share, side_missing=side_missing,
        mixed_sport=1.0 if len(sports - {"other"}) > 1 else 0.0,
        is_live=1.0 if is_live else 0.0,
        sg_share=1.0 - len(games) / n,
        tod_morning=1.0 if hour < 12 else 0.0, tod_evening=1.0 if hour >= 17 else 0.0,
        hour_et=hour, target=parse_target(r),
    ))
panel.sort(key=lambda t: t["fill_ts_et"])
cov["panel_n"] = len(panel)

dates = sorted(set(t["fill_et"] for t in panel))
def span(rows_):
    ds = sorted(set(t["fill_et"] for t in rows_))
    return dict(n=len(rows_), n_days=len(ds), date_min=ds[0] if ds else None, date_max=ds[-1] if ds else None,
                n_tickets=len(set(t["ticket"] for t in rows_)))

# ---------------- models ----------------
FEATS_M1 = ["logP", "logn", "prot_share", "no_share", "mixed_sport", "is_live", "sg_share", "tod_morning", "tod_evening", "side_missing"]
FEATS_M2 = FEATS_M1 + ["logP2"]
FEATS_PN = ["logP", "logn"]

def design(rows_, feats, med_no):
    X = []
    for t in rows_:
        row = []
        for f in feats:
            if f == "logn": row.append(math.log(t["n_legs"]))
            elif f == "logP2": row.append(t["logP"] ** 2)
            elif f == "no_share": row.append(t["no_share"] if t["no_share"] is not None else med_no)
            else: row.append(float(t[f]))
        X.append(row)
    return np.array(X, dtype=float)

class Lin:
    def __init__(self, feats, alpha):
        self.feats, self.alpha = feats, alpha
    def fit(self, tr):
        nos = [t["no_share"] for t in tr if t["no_share"] is not None]
        self.med_no = float(np.median(nos)) if nos else 0.5
        X = design(tr, self.feats, self.med_no); y = np.array([t["logF"] for t in tr])
        self.mu = X.mean(0); self.sd = X.std(0); self.sd[self.sd == 0] = 1.0
        Z = (X - self.mu) / self.sd
        if self.alpha == 0:
            A = np.column_stack([np.ones(len(Z)), Z])
            beta, *_ = np.linalg.lstsq(A, y, rcond=None)
            self.b0, self.b = beta[0], beta[1:]
        else:
            m = Ridge(alpha=self.alpha).fit(Z, y)
            self.b0, self.b = float(m.intercept_), m.coef_
        return self
    def predict(self, te):
        Z = (design(te, self.feats, self.med_no) - self.mu) / self.sd
        return self.b0 + Z @ self.b
    def coefs_raw(self):
        return {f: float(b / s) for f, b, s in zip(self.feats, self.b, self.sd)}

class Flat:
    def fit(self, tr):
        self.c = float(np.median([t["logF"] - t["logP"] for t in tr])); return self
    def predict(self, te):
        return np.array([t["logP"] + self.c for t in te])

class Iso:
    def fit(self, tr):
        self.m = IsotonicRegression(increasing=True, out_of_bounds="clip").fit([t["logP"] for t in tr], [t["logF"] for t in tr]); return self
    def predict(self, te):
        return self.m.predict([t["logP"] for t in te])

MODELS = {
    "B0_flat": lambda: Flat(),
    "B1_H29_logP": lambda: Lin(["logP"], 0.0),
    "R_logP_logn": lambda: Lin(FEATS_PN, 1.0),
    "M1_ridge": lambda: Lin(FEATS_M1, 1.0),
    "M2_ridge_curv": lambda: Lin(FEATS_M2, 1.0),
    "M3_isotonic": lambda: Iso(),
}

# walk-forward
preds = {m: [] for m in MODELS}
pi = {m: [] for m in MODELS}
eval_rows = []
train_resid = {m: [] for m in MODELS}
for d in dates:
    tr = [t for t in panel if t["fill_et"] < d]
    if len(set(t["fill_et"] for t in tr)) < 7: continue
    te = [t for t in panel if t["fill_et"] == d]
    for m, mk in MODELS.items():
        mdl = mk().fit(tr)
        p = np.asarray(mdl.predict(te), dtype=float)
        res_tr = np.array([t["logF"] for t in tr]) - np.asarray(mdl.predict(tr), dtype=float)
        q10, q90 = np.quantile(res_tr, [0.10, 0.90])
        preds[m].extend(p.tolist()); pi[m].extend([(a + q10, a + q90) for a in p])
    eval_rows.extend(te)

y = np.array([t["logF"] for t in eval_rows])
ev_dates = np.array([t["fill_et"] for t in eval_rows])
ev_tix = np.array([t["ticket"] for t in eval_rows])
P_ = {m: np.array(preds[m]) for m in MODELS}
AE = {m: np.abs(y - P_[m]) for m in MODELS}

def metrics(m):
    e = y - P_[m]
    sse0 = np.sum((y - P_["B0_flat"]) ** 2)
    cov80 = np.mean([lo <= yy <= hi for (lo, hi), yy in zip(pi[m], y)])
    return dict(MAE_log=float(AE[m].mean()), RMSE_log=float(np.sqrt(np.mean(e ** 2))),
                MedAE_log=float(np.median(AE[m])), bias_log=float(np.mean(P_[m] - y)),
                R2_oos_vs_flat=float(1 - np.sum(e ** 2) / sse0), PI80_coverage=float(cov80),
                MAE_mult_factor=float(np.exp(AE[m].mean())))

def boot_diff(a, b, clusters):
    """distribution of MAE_a - MAE_b over cluster bootstrap"""
    uniq = np.unique(clusters)
    idx = {c: np.where(clusters == c)[0] for c in uniq}
    out = np.empty(B)
    for k in range(B):
        pick = rng.choice(uniq, size=len(uniq), replace=True)
        ii = np.concatenate([idx[c] for c in pick])
        out[k] = AE[a][ii].mean() - AE[b][ii].mean()
    return out

def cell(name, base, chal, desc):
    point = float(AE[base].mean() - AE[chal].mean())
    bd = boot_diff(base, chal, ev_dates)
    bt = boot_diff(base, chal, ev_tix)
    p = float((1 + np.sum(bd <= 0)) / (B + 1))
    return dict(cell=name, desc=desc, baseline=base, challenger=chal,
                MAE_baseline=float(AE[base].mean()), MAE_challenger=float(AE[chal].mean()),
                improvement=point, rel_reduction=float(point / AE[base].mean()),
                date_ci95=[float(np.quantile(bd, 0.025)), float(np.quantile(bd, 0.975))],
                ticket_ci95=[float(np.quantile(bt, 0.025)), float(np.quantile(bt, 0.975))],
                p_one_sided_date=p)

cells = [
    cell("C1", "B1_H29_logP", "M1_ridge", "primary: M1 ridge beats H29 logP-only"),
    cell("C2", "B1_H29_logP", "M2_ridge_curv", "M2 ridge+curvature beats H29"),
    cell("C3", "B1_H29_logP", "M3_isotonic", "M3 isotonic beats H29"),
    cell("C4", "B0_flat", "M1_ridge", "M1 beats flat haircut"),
    cell("C5", "B0_flat", "B1_H29_logP", "H29 beats flat haircut"),
    cell("C6", "R_logP_logn", "M1_ridge", "family features add beyond posted+legs"),
    cell("C7", "B1_H29_logP", "R_logP_logn", "leg count adds beyond posted"),
]
# C8 calibration slope
def slope_of(ii):
    x = P_["M1_ridge"][ii]; yy = y[ii]
    if np.std(x) == 0: return np.nan
    return float(np.polyfit(x, yy, 1)[0])
slope = slope_of(np.arange(len(y)))
def boot_slope(clusters):
    uniq = np.unique(clusters); idx = {c: np.where(clusters == c)[0] for c in uniq}
    out = []
    for k in range(B):
        pick = rng.choice(uniq, size=len(uniq), replace=True)
        ii = np.concatenate([idx[c] for c in pick])
        out.append(slope_of(ii))
    return np.array(out)
sd_ = boot_slope(ev_dates); st_ = boot_slope(ev_tix)
p8 = float(min(1.0, 2 * min((1 + np.sum(sd_ >= 1)) / (B + 1), (1 + np.sum(sd_ <= 1)) / (B + 1))))
icept = float(np.polyfit(P_["M1_ridge"], y, 1)[1])
cells.append(dict(cell="C8", desc="M1 calibration slope == 1", slope=slope, intercept=icept,
                  date_ci95=[float(np.nanquantile(sd_, 0.025)), float(np.nanquantile(sd_, 0.975))],
                  ticket_ci95=[float(np.nanquantile(st_, 0.025)), float(np.nanquantile(st_, 0.975))],
                  p_two_sided_date=p8))

# BH / Holm
ps = [c.get("p_one_sided_date", c.get("p_two_sided_date")) for c in cells]
m_ = len(ps); order = np.argsort(ps)
bh = [None] * m_; holm = [None] * m_
prev = 1.0
for rank in range(m_ - 1, -1, -1):
    j = order[rank]; prev = min(prev, ps[j] * m_ / (rank + 1)); bh[j] = prev
run = 0.0
for rank in range(m_):
    j = order[rank]; run = max(run, min(1.0, ps[j] * (m_ - rank))); holm[j] = run
for c, p, q, h in zip(cells, ps, bh, holm):
    c["p"] = p; c["bh_q"] = float(q); c["holm_p"] = float(h)
    c["bh_pass"] = bool(q <= 0.05); c["holm_pass"] = bool(h <= 0.05)

# ---------------- by tier ----------------
def tier_table(key, edges, labels):
    out = []
    vals = np.array([t[key] for t in eval_rows])
    for (lo, hi), lab in zip(edges, labels):
        ii = np.where((vals >= lo) & (vals < hi))[0]
        if len(ii) == 0:
            out.append(dict(tier=lab, n=0)); continue
        ds = set(ev_dates[ii])
        row = dict(tier=lab, n=int(len(ii)), n_days=len(ds),
                   median_posted=float(np.median([eval_rows[k]["P"] for k in ii])),
                   median_realized_F=float(np.median(y_mult := np.exp(y[ii]))),
                   median_cut=float(np.median([eval_rows[k]["cut"] for k in ii])))
        for m in ("B0_flat", "B1_H29_logP", "M1_ridge", "M2_ridge_curv", "M3_isotonic"):
            row["median_pred_F_" + m] = float(np.median(np.exp(P_[m][ii])))
            row["MAE_log_" + m] = float(AE[m][ii].mean())
            row["median_ratio_realized_over_pred_" + m] = float(np.median(np.exp(y[ii] - P_[m][ii])))
        out.append(row)
    return out

F_edges = [(0, 25), (25, 75), (75, 175), (175, 375), (375, 750), (750, 1e12)]
F_labels = ["F<25", "25-75 (~50x)", "75-175 (~100x)", "175-375 (~250x)", "375-750 (~500x)", ">=750 (~1000x)"]
P_edges = [(0, 25), (25, 100), (100, 250), (250, 500), (500, 1000), (1000, 1e12)]
P_labels = ["P<25", "25-100", "100-250", "250-500", "500-1000", ">=1000"]
tiers_F = tier_table("F", F_edges, F_labels)
tiers_P = tier_table("P", P_edges, P_labels)

# calibration bins by predicted F (selected later) -- use M1 deciles
def calib_bins(m, nb=5):
    pr = P_[m]; qs = np.quantile(pr, np.linspace(0, 1, nb + 1)); out = []
    for b in range(nb):
        ii = np.where((pr >= qs[b]) & (pr <= qs[b + 1] if b == nb - 1 else pr < qs[b + 1]))[0]
        out.append(dict(bin=b + 1, n=int(len(ii)), median_pred_F=float(np.median(np.exp(pr[ii]))),
                        median_realized_F=float(np.median(np.exp(y[ii]))),
                        mean_log_pred=float(pr[ii].mean()), mean_log_realized=float(y[ii].mean())))
    return out

# ---------------- ladder planner ----------------
oos_mae = {m: float(AE[m].mean()) for m in MODELS}
challengers = ["B1_H29_logP", "M1_ridge", "M2_ridge_curv", "M3_isotonic"]
selected = min(challengers, key=lambda m: oos_mae[m])
final = MODELS[selected]().fit(panel)
res_full = np.array([t["logF"] for t in panel]) - np.asarray(final.predict(panel), dtype=float)
wf_res = y - P_[selected]
q_full = np.quantile(res_full, [0.10, 0.90]); q_wf = np.quantile(wf_res, [0.10, 0.90])
infl = max(1.0, float((q_wf[1] - q_wf[0]) / (q_full[1] - q_full[0])))
qlo, qhi = float(q_full[0] * infl), float(q_full[1] * infl)

def profile(T):
    ref = [t for t in panel if T / math.sqrt(2) <= t["F"] <= T * math.sqrt(2)]
    fallback = len(ref) < 8
    if fallback: ref = panel
    nos = [t["no_share"] for t in ref if t["no_share"] is not None]
    prof = dict(n_legs=float(np.median([t["n_legs"] for t in ref])),
                logn=math.log(float(np.median([t["n_legs"] for t in ref]))),
                prot_share=float(np.median([t["prot_share"] for t in ref])),
                no_share=float(np.median(nos)) if nos else 0.5,
                mixed_sport=float(np.mean([t["mixed_sport"] for t in ref]) >= 0.5),
                is_live=0.0,
                sg_share=float(np.median([t["sg_share"] for t in ref])),
                tod_morning=0.0, tod_evening=float(np.mean([t["tod_evening"] for t in ref]) >= 0.5),
                side_missing=0.0)
    return prof, ref, fallback

grid = np.exp(np.linspace(math.log(2), math.log(50000), 4000))
def pred_logF_grid(prof):
    rows_ = []
    for p in grid:
        d = dict(prof); d["logP"] = math.log(p); d["P"] = p
        rows_.append(d)
    return np.asarray(final.predict(rows_), dtype=float)

ladder = []
for T in (50, 100, 250, 500, 1000):
    prof, ref, fb = profile(T)
    lf = pred_logF_grid(prof)
    diff = lf - math.log(T)
    roots = []
    for k in range(len(grid) - 1):
        if diff[k] == 0 or diff[k] * diff[k + 1] < 0:
            # linear interp in logP
            w = abs(diff[k]) / (abs(diff[k]) + abs(diff[k + 1])) if diff[k] != diff[k + 1] else 0
            roots.append(float(math.exp(math.log(grid[k]) + w * (math.log(grid[k + 1]) - math.log(grid[k])))))
    medP = float(np.median([t["P"] for t in ref]))
    Pstar = min(roots, key=lambda r_: abs(math.log(r_) - math.log(medP))) if roots else None
    # expected filled when posting P = T
    d = dict(prof); d["logP"] = math.log(T); d["P"] = T
    f_at_T = float(math.exp(float(final.predict([d])[0])))
    tgt = [t for t in panel if t["target"] is not None and abs(t["target"] - T) < 1e-6]
    hist_med_posted = float(np.median([t["P"] for t in tgt])) if tgt else None
    f_at_hist = None
    if hist_med_posted:
        d = dict(prof); d["logP"] = math.log(hist_med_posted); d["P"] = hist_med_posted
        f_at_hist = float(math.exp(float(final.predict([d])[0])))
    # slope d logF / d logP near Pstar (is the mapping invertible / monotone)
    ladder.append(dict(
        target_filled=T, ref_n=len(ref), ref_fallback_all=fb, profile=prof,
        expected_leg_count=prof["n_legs"], ref_median_posted=medP,
        required_posted=Pstar, n_roots=len(roots), all_roots=[round(r_, 2) for r_ in roots],
        required_posted_PI80=[Pstar, None] if Pstar else None,
        expected_filled_if_post_T=f_at_T, expected_filled_if_post_T_PI80=[f_at_T * math.exp(qlo), f_at_T * math.exp(qhi)],
        n_hist_target=len(tgt), hist_median_posted_for_target=hist_med_posted,
        hist_median_realized_F_for_target=float(np.median([t["F"] for t in tgt])) if tgt else None,
        expected_filled_at_hist_median_posted=f_at_hist,
        realized_F_PI80_at_target=[T * math.exp(qlo), T * math.exp(qhi)],
    ))

# PI on required posted: realized F at P* is T*exp(resid); to guarantee, invert using quantile shifts.
for L in ladder:
    if L["required_posted"] is None: continue
    prof = L["profile"]
    lf = pred_logF_grid(prof)
    res = []
    for shift in (qhi, qlo):  # if realized tends above prediction by qhi, need less posted
        dd = lf - shift - math.log(L["target_filled"])
        rts = []
        for k in range(len(grid) - 1):
            if dd[k] == 0 or dd[k] * dd[k + 1] < 0:
                w = abs(dd[k]) / (abs(dd[k]) + abs(dd[k + 1])) if dd[k] != dd[k + 1] else 0
                rts.append(float(math.exp(math.log(grid[k]) + w * (math.log(grid[k + 1]) - math.log(grid[k])))))
        res.append(min(rts, key=lambda r_: abs(math.log(r_) - math.log(L["required_posted"]))) if rts else None)
    L["required_posted_PI80"] = sorted([x for x in res if x is not None]) if all(x is not None for x in res) else res

# tier order check on target_multiple
tier_order = []
for T in (50, 100, 250, 500, 1000):
    tgt = [t for t in panel if t["target"] is not None and abs(t["target"] - T) < 1e-6]
    if tgt:
        tier_order.append(dict(target=T, n=len(tgt), n_days=len(set(t["fill_et"] for t in tgt)),
                               median_posted=float(np.median([t["P"] for t in tgt])),
                               median_realized_F=float(np.median([t["F"] for t in tgt])),
                               median_cut=float(np.median([t["cut"] for t in tgt])),
                               share_realized_ge_target=float(np.mean([t["F"] >= T for t in tgt]))))
inv_posted = sum(1 for a, b in zip(tier_order, tier_order[1:]) if b["median_posted"] < a["median_posted"])
inv_filled = sum(1 for a, b in zip(tier_order, tier_order[1:]) if b["median_realized_F"] < a["median_realized_F"])

# descriptive
desc = dict(
    median_cut=float(np.median([t["cut"] for t in panel])),
    median_F_over_P=float(np.median([t["F"] / t["P"] for t in panel])),
    share_cut_below_1=float(np.mean([t["cut"] < 1 for t in panel])),
    n_cut_below_1=int(sum(1 for t in panel if t["cut"] < 1)),
    posted_src=dict(Counter(t["P_src"] for t in panel)),
    filled_src=dict(Counter(t["F_src"] for t in panel)),
    n_posted_mismatch_gt5pct=int(sum(1 for t in panel if t["posted_mismatch"] is not None and abs(t["posted_mismatch"]) > 0.05)),
    n_with_stored_and_product=int(sum(1 for t in panel if t["posted_mismatch"] is not None)),
    n_side_missing=int(sum(t["side_missing"] for t in panel)),
    n_live=int(sum(t["is_live"] for t in panel)),
    n_mixed=int(sum(t["mixed_sport"] for t in panel)),
    median_n_legs=float(np.median([t["n_legs"] for t in panel])),
    median_posted=float(np.median([t["P"] for t in panel])),
    median_filled=float(np.median([t["F"] for t in panel])),
)
# full-sample coefficients (descriptive)
full_M1 = Lin(FEATS_M1, 1.0).fit(panel)
full_B1 = Lin(["logP"], 0.0).fit(panel)
desc["full_sample_M1_ridge_coefs_raw_scale_logF"] = full_M1.coefs_raw()
desc["full_sample_B1_slope_logF_on_logP"] = full_B1.coefs_raw()["logP"]
desc["full_sample_B1_cut_slope"] = 1 - full_B1.coefs_raw()["logP"]

ev_span = span(eval_rows)
result = dict(
    spec=SPEC, spec_sha256=SPEC_SHA, N_cells=8, seed=SEED, B=B,
    coverage=dict(cov), panel=span(panel), oos_eval=ev_span,
    holdout="fills placed on/after 2026-12-28 ET excluded: %d candidate rows" % cov["excluded_holdout_placed_on_or_after_2026_12_28_ET"],
    descriptive=desc,
    oos_metrics={m: metrics(m) for m in MODELS},
    cells=cells,
    tiers_by_realized_F=tiers_F, tiers_by_posted_P=tiers_P,
    calibration_bins_M1=calib_bins("M1_ridge"), calibration_bins_selected=None,
    selected_model=selected, pi_inflation=infl, resid_q10_q90_used=[qlo, qhi],
    ladder=ladder, tier_order_by_target=tier_order,
    tier_inversions=dict(posted=inv_posted, realized_filled=inv_filled),
)
result["calibration_bins_selected"] = calib_bins(selected)
json.dump(result, open("research/strategy_lab/arxiv1_fill_payout.json", "w"), indent=1, default=str)
json.dump(panel, open("/workspace/sl10_scratch/panel.json", "w"), default=str)
print(json.dumps(dict(cov=dict(cov), panel=result["panel"], oos=ev_span, desc=desc, metrics=result["oos_metrics"], cells=cells, selected=selected), indent=1, default=str))
