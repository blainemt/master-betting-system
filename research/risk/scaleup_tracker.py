#!/usr/bin/env python3
"""Scale-up tracker (Risk & Bankroll). READ-ONLY: Kalshi GET calls only; places/cancels/moves nothing.

Counts tickets from --since (default 2026-12-09) using the jsonl row date (slate_date, else ts_pt,
else the live fill date in PT), joins the LIVE fills and settlements, and prints progress toward the
scale-up tiers in research/risk/SIZING_AND_SCALEUP.md (section 2).

Per ticket: implied p_i = 1 / all-in multiple = (cost+fee)/contracts, hit = settlement revenue > 0.
  mu = sum p_i; W = hits. rho = true hit rate / implied rate; rho > 1 means positive EV after fee+vig.
  Exact Poisson-binomial one-sided bounds on rho (tickets weighted by their own implied p).
Per leg (from jsonl legs of those tickets, graded by GET /markets/{ticker}): hit/ask with a game-cluster
  bootstrap bound, compared with r_req = the per-leg ratio the paid prices require (ticket EV = 1.0).

Usage:  python3 research/risk/scaleup_tracker.py [--since YYYY-MM-DD] [--offline] [--no-legs] [--no-write]
  default: live GET refresh of balance/fills/settlements (+ unresolved leg markets); --offline reads
  the last research/risk/raw_live pull and the leg cache.
"""
import argparse, collections, datetime as dt, json, math, os, re, sys, time
from zoneinfo import ZoneInfo
import numpy as np
from scipy.stats import gamma

ROOT = "/workspace/master-betting"
RISK = os.path.join(ROOT, "research/risk")
LIVE = os.path.join(RISK, "raw_live")
JSONL = os.path.join(ROOT, "data/real_kalshi_combos.jsonl")
LEG_CACHE = os.path.join(RISK, "leg_results_cache.json")
OUT = os.path.join(RISK, "scaleup_tracker_latest.json")
PT = ZoneInfo("America/Los_Angeles")

# ---- tier thresholds (keep in sync with SIZING_AND_SCALEUP.md) ----
TIERS = {
    "tier1": dict(label="Tier 1: stake $1 -> $2 per ticket (round cap 15% of bankroll)",
                  min_tickets=60, min_hits=5, alpha=0.10, min_legs=600, min_games=50, leg_conf=0.90, need_pnl_pos=False),
    "tier2": dict(label="Tier 2: raise multiples 10-30x -> 30-100x (and stake to quarter-Kelly of the lower bound)",
                  min_tickets=200, min_hits=12, alpha=0.05, min_legs=1500, min_games=100, leg_conf=0.95, need_pnl_pos=True),
}
DESCALE_WINDOW = 60       # last N graded tickets
DESCALE_ALPHA = 0.10      # P(X<=W | rho=1) <= this over the window -> drop one tier
DD_FRAC = 0.35            # peak-to-now drawdown (fraction of peak bankroll) -> drop one tier
STOP_MIN_TICKETS = 100
STOP_ALPHA = 0.05         # P(X<=W | rho=1) <= this over all graded tickets -> STOP (information minimum only)
BOOT = 2000


# ---------------- live GET helpers ----------------
def load_kq():
    sys.path.insert(0, os.path.join(ROOT, "research/live_snipe/nov21_50x"))
    for line in open(os.path.join(ROOT, "config.env")):
        m = re.match(r"\s*(?:export\s+)?([A-Z_0-9]+)=(.*)", line)
        if m and m.group(1).startswith("KALSHI") and m.group(1) not in os.environ:
            v = m.group(2).strip()
            if len(v) > 1 and v[0] == v[-1] and v[0] in "\"'":
                v = v[1:-1]
            os.environ[m.group(1)] = v
    argv = sys.argv
    sys.argv = ["x"]
    import kq  # noqa
    sys.argv = argv
    return kq


def get(kq, path, tries=6):
    for i in range(tries):
        st, body = kq.req("GET", path)
        if st == 200:
            return body
        if st in (429, 500, 502, 503, 504):
            time.sleep(min(10, 1.5 * (i + 1)))
            continue
        return None
    return None


def pages(kq, path, key):
    out, cur = [], None
    for _ in range(60):
        p = path + ("&" if "?" in path else "?") + "limit=200" + (("&cursor=" + cur) if cur else "")
        j = get(kq, p)
        if j is None:
            raise SystemExit("GET failed: " + path)
        out += j.get(key, []) or []
        cur = j.get("cursor") or None
        if not cur:
            break
    return out


# ---------------- Poisson-binomial ----------------
def pb_pmf(p):
    pmf = np.array([1.0])
    for x in p:
        pmf = np.convolve(pmf, [1 - x, x])
    return pmf


def pb_sf(p, w):  # P(X >= w)
    if w <= 0:
        return 1.0
    pmf = pb_pmf(p)
    return float(pmf[w:].sum()) if w < len(pmf) else 0.0


def pb_cdf(p, w):  # P(X <= w)
    pmf = pb_pmf(p)
    return float(pmf[: w + 1].sum())


def rho_lcb(p, w, alpha):
    """largest rho with P(X >= w | rho*p) <= alpha (one-sided lower confidence bound on rho)."""
    if w <= 0:
        return 0.0
    p = np.asarray(p)
    hi = 1.0 / p.max()
    lo = 0.0
    for _ in range(40):
        mid = (lo + hi) / 2
        if pb_sf(np.minimum(1, mid * p), w) <= alpha:
            lo = mid
        else:
            hi = mid
    return lo


def rho_ucb(p, w, alpha):
    """smallest rho with P(X <= w | rho*p) <= alpha (one-sided upper bound)."""
    p = np.asarray(p)
    hi = 1.0 / p.max()
    if pb_cdf(np.minimum(1, hi * p), w) > alpha:
        return float("inf")
    lo = 0.0
    for _ in range(40):
        mid = (lo + hi) / 2
        if pb_cdf(np.minimum(1, mid * p), w) <= alpha:
            hi = mid
        else:
            lo = mid
    return hi


# ---------------- data ----------------
def ptdate(ts):
    return dt.datetime.fromtimestamp(ts, PT).strftime("%Y-%m-%d")


def build(since, offline, no_legs):
    kq = None if offline else load_kq()
    if offline:
        fills = json.load(open(os.path.join(LIVE, "fills.json")))
        setts = json.load(open(os.path.join(LIVE, "settlements.json")))
        bal = json.load(open(os.path.join(LIVE, "balance.json")))
        src = "offline cache %s" % dt.datetime.fromtimestamp(os.path.getmtime(os.path.join(LIVE, "fills.json")), PT).strftime("%Y-%m-%d %H:%M PT")
    else:
        bal = get(kq, "/trade-api/v2/portfolio/balance")
        fills = pages(kq, "/trade-api/v2/portfolio/fills", "fills")
        setts = pages(kq, "/trade-api/v2/portfolio/settlements", "settlements")
        src = "live GET %s" % dt.datetime.now(PT).strftime("%Y-%m-%d %H:%M PT")
    sett = {s["ticker"]: s for s in setts}
    byt = collections.defaultdict(list)
    for f in fills:
        if f["action"] == "buy" and f["side"] == "yes":
            byt[f["market_ticker"]].append(f)
    rows = {}
    for line in open(JSONL):
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("row_type") == "leg_grades":
            continue  # Bugs Dec 9: grading rows (no slate_date/tag, legs keyed market_ticker) replaced the placement row
        tk = r.get("ticker") or r.get("market_ticker")
        if tk and isinstance(r.get("legs"), list) and r["legs"] and isinstance(r["legs"][0], dict):
            rows[tk] = r
    tickets = []
    for tk, fl in byt.items():
        n = sum(float(x["count_fp"]) for x in fl)
        cost = sum(float(x["count_fp"]) * float(x["yes_price_dollars"]) for x in fl)
        fee = sum(float(x["fee_cost"]) for x in fl)
        ts = min(x["ts"] for x in fl)
        r = rows.get(tk)
        date = None
        if r:
            date = r.get("slate_date") or (r.get("ts_pt") or "")[:10] or None
        date = date or ptdate(ts)
        if date < since:
            continue
        s = sett.get(tk)
        rev = float(s["revenue_dollars"]) if s else None
        allin = cost + fee
        hit = bool(rev and rev > 0)
        sold_early = False
        if s:
            # BUG-049: a YES position sold before settlement is booked by Kalshi as NO contracts; the settlement then shows
            # revenue 0 even when the sale returned more than the stake. Realized revenue = sale proceeds after sell fees,
            # and the ticket counts as a hit when the combo itself settled YES.
            y_ct, n_ct = float(s.get("yes_count_fp") or 0), float(s.get("no_count_fp") or 0)
            off = min(y_ct, n_ct)
            if off > 0:
                sold_early = True
                pnl_s = rev + off - float(s["yes_total_cost_dollars"]) - float(s["no_total_cost_dollars"]) - float(s.get("fee_cost") or 0)
                rev = allin + pnl_s
                hit = s.get("market_result") == "yes"
        t = dict(ticker=tk, date=date, ts=ts, contracts=n, allin=allin, mult=n / allin, p=allin / n,
                 settled=bool(s), revenue=rev, hit=hit, sold_early=sold_early,
                 settled_time=(s or {}).get("settled_time"), legs=None, tag=(r or {}).get("tag"))
        if r:
            L = []
            for l in r["legs"]:
                if not isinstance(l, dict) or not l.get("ticker") or l.get("side") not in ("yes", "no"):
                    continue
                a = None
                for k in ("side_ask", "ask", "ask_at_place"):
                    v = l.get(k)
                    if isinstance(v, (int, float)) and 0 < v < 1:
                        a = v
                        break
                L.append((l["ticker"], l["side"], a))
            t["legs"] = L
        tickets.append(t)
    tickets.sort(key=lambda x: x["ts"])
    # legs
    legres = json.load(open(LEG_CACHE)) if os.path.exists(LEG_CACHE) else {}
    if not no_legs and not offline:
        need = {lt for t in tickets for (lt, _, _) in (t["legs"] or []) if legres.get(lt, {}).get("status") not in ("finalized", "determined", "settled")}
        n = 0
        for lt in sorted(need):
            j = get(kq, "/trade-api/v2/markets/" + lt)
            if j:
                m = j.get("market", {})
                legres[lt] = dict(status=m.get("status"), result=m.get("result"))
            n += 1
            if n % 100 == 0:
                json.dump(legres, open(LEG_CACHE, "w"))
            time.sleep(0.04)
        json.dump(legres, open(LEG_CACHE, "w"))
    return tickets, legres, bal, src


# ---------------- analysis ----------------
def leg_stats(tickets, legres, conf):
    seen, X = set(), []
    for t in tickets:
        for (lt, side, a) in (t["legs"] or []):
            if (lt, side) in seen or a is None:
                continue
            seen.add((lt, side))
            r = legres.get(lt, {})
            if r.get("status") in ("finalized", "determined", "settled") and r.get("result") in ("yes", "no"):
                game = lt.split("-")[1] if "-" in lt else lt
                X.append((game, 1 if r["result"] == side else 0, a))
    if not X:
        return dict(n=0)
    games = collections.defaultdict(lambda: [0, 0, 0.0])
    for g, o, a in X:
        games[g][0] += 1
        games[g][1] += o
        games[g][2] += a
    G = np.array(list(games.values()), float)
    n, h, a = G[:, 0].sum(), G[:, 1].sum(), G[:, 2].sum()
    rng = np.random.default_rng(5)
    idx = rng.integers(0, len(G), size=(BOOT, len(G)))
    rs = G[idx][:, :, 1].sum(1) / G[idx][:, :, 2].sum(1)
    return dict(n=int(n), games=len(G), hit=h / n, ask=a / n, ratio=h / a, ratio_lcb=float(np.quantile(rs, 1 - conf)),
                ratio_ucb=float(np.quantile(rs, conf)), misses=int(n - h), exp_misses=float(n - a))


def r_required(tickets):
    num, den = 0.0, 0
    for t in tickets:
        if not t["legs"] or any(a is None for _, _, a in t["legs"]):
            continue
        fr = math.prod(a for _, _, a in t["legs"]) * t["contracts"] / t["allin"]
        num += -math.log(fr)
        den += len(t["legs"])
    if den == 0:
        return None, 0
    return math.exp(num / den), den


def analyze(since, offline, no_legs):
    tickets, legres, bal, src = build(since, offline, no_legs)
    S = [t for t in tickets if t["settled"]]
    out = dict(since=since, source=src, run_at=dt.datetime.now(PT).isoformat(timespec="seconds"))
    cash = float(bal.get("balance_dollars", 0))
    pv = float(bal.get("portfolio_value_dollars", bal.get("portfolio_value", 0) / 100))
    out["bankroll"] = dict(cash=cash, open_mark=pv, total=cash + pv)
    out["tickets"] = dict(placed=len(tickets), graded=len(S), open=len(tickets) - len(S),
                          allin_total=sum(t["allin"] for t in tickets),
                          graded_stake=sum(t["allin"] for t in S), graded_revenue=sum(t["revenue"] for t in S),
                          hits=sum(t["hit"] for t in S))
    out["tickets"]["graded_pnl"] = out["tickets"]["graded_revenue"] - out["tickets"]["graded_stake"]
    out["tickets"]["mean_mult"] = float(np.mean([t["mult"] for t in tickets])) if tickets else None
    p = np.array([t["p"] for t in S])
    W = int(sum(t["hit"] for t in S))
    mu = float(p.sum()) if len(p) else 0.0
    tk = dict(n=len(S), hits=W, mu=mu, rho_hat=(W / mu if mu else None))
    if len(S):
        tk["p_ge_W_at_rho1"] = pb_sf(p, W)
        tk["p_le_W_at_rho1"] = pb_cdf(p, W)
        tk["rho_lcb90"] = rho_lcb(p, W, 0.10)
        tk["rho_lcb95"] = rho_lcb(p, W, 0.05)
        tk["rho_ucb95"] = rho_ucb(p, W, 0.05)
        tk["post_P_rho_gt_1"] = float(gamma.sf(1.0, 1 + W, scale=1 / (1 + mu)))  # Gamma(1,1) prior on rho
        win = S[-DESCALE_WINDOW:]
        pw = np.array([t["p"] for t in win])
        Ww = int(sum(t["hit"] for t in win))
        tk["window"] = dict(n=len(win), hits=Ww, mu=float(pw.sum()), p_le_W_at_rho1=pb_cdf(pw, Ww))
    out["ticket_level"] = tk
    # legs
    # legs of ALL placed tickets (open or graded): a lost parlay settles early on its first miss, so using
    # only graded tickets would over-sample misses. Only legs whose own market has finalized count.
    leg90 = leg_stats(tickets, legres, 0.90)
    leg95 = leg_stats(tickets, legres, 0.95)
    rreq, nlegs_pr = r_required(tickets)
    out["leg_level"] = dict(r_req=rreq, legs_with_prices=nlegs_pr, conf90=leg90, conf95=leg95)
    # drawdown proxy on graded cumulative P&L (by settle time)
    cum, peak, dd = 0.0, 0.0, 0.0
    for t in sorted(S, key=lambda x: x["settled_time"] or ""):
        cum += (t["revenue"] - t["allin"])
        peak = max(peak, cum)
        dd = max(dd, peak - cum)
    cur_dd = peak - cum
    peak_bank = out["bankroll"]["total"] + cur_dd
    out["drawdown"] = dict(cum_pnl=cum, peak_cum_pnl=peak, current_dd=cur_dd, dd_frac_of_peak_bankroll=(cur_dd / peak_bank if peak_bank > 0 else 0))
    # tiers
    prog = {}
    for name, c in TIERS.items():
        legs_ok = leg90 if c["leg_conf"] == 0.90 else leg95
        conds = []
        conds.append(("graded tickets >= %d" % c["min_tickets"], len(S), c["min_tickets"], len(S) >= c["min_tickets"]))
        conds.append(("hits >= %d" % c["min_hits"], W, c["min_hits"], W >= c["min_hits"]))
        lb = tk.get("rho_lcb90" if c["alpha"] == 0.10 else "rho_lcb95")
        conds.append(("ticket-level %d%% lower bound on rho >= 1.00 (hits beat sum of implied p)" % round((1 - c["alpha"]) * 100),
                      lb, 1.0, bool(lb is not None and len(S) > 0 and lb >= 1.0)))
        conds.append(("graded legs >= %d" % c["min_legs"], legs_ok.get("n", 0), c["min_legs"], legs_ok.get("n", 0) >= c["min_legs"]))
        conds.append(("distinct games >= %d" % c["min_games"], legs_ok.get("games", 0), c["min_games"], legs_ok.get("games", 0) >= c["min_games"]))
        lcb = legs_ok.get("ratio_lcb")
        conds.append(("leg hit/ask %d%% lower bound >= r_req (price-required per-leg ratio)" % round(c["leg_conf"] * 100),
                      lcb, rreq, bool(lcb is not None and rreq is not None and lcb >= rreq)))
        if c["need_pnl_pos"]:
            conds.append(("graded all-in P&L > $0", out["tickets"]["graded_pnl"], 0.0, out["tickets"]["graded_pnl"] > 0))
        prog[name] = dict(label=c["label"], met=all(x[3] for x in conds), conds=conds)
    out["tiers"] = prog
    cur = 0
    if prog["tier1"]["met"]:
        cur = 1
    if prog["tier1"]["met"] and prog["tier2"]["met"]:
        cur = 2
    # de-scale / stop flags
    flags = []
    w = tk.get("window")
    if w and w["n"] >= DESCALE_WINDOW and w["p_le_W_at_rho1"] <= DESCALE_ALPHA:
        flags.append("DE-SCALE: last %d graded tickets hit %d vs %.2f expected at break-even (P=%.3f <= %.2f)" % (w["n"], w["hits"], w["mu"], w["p_le_W_at_rho1"], DESCALE_ALPHA))
    if out["drawdown"]["dd_frac_of_peak_bankroll"] >= DD_FRAC:
        flags.append("DE-SCALE: drawdown %.0f%% of peak bankroll proxy (>= %.0f%%)" % (100 * out["drawdown"]["dd_frac_of_peak_bankroll"], 100 * DD_FRAC))
    if len(S) >= STOP_MIN_TICKETS and tk.get("p_le_W_at_rho1", 1) <= STOP_ALPHA:
        flags.append("STOP: %d graded tickets, %d hits vs %.2f expected at break-even (P=%.3f <= %.2f); information-minimum only" % (len(S), W, mu, tk["p_le_W_at_rho1"], STOP_ALPHA))
    if out["bankroll"]["total"] < 1.0:
        flags.append("STOP: bankroll under $1 (ruin)")
    out["flags"] = flags
    out["current_tier"] = 0 if any(f.startswith("STOP") for f in flags) else max(0, cur - (1 if any(f.startswith("DE-SCALE") for f in flags) else 0))
    return out


def fmt(x, nd=3):
    if x is None:
        return "n/a"
    if isinstance(x, float):
        return ("%." + str(nd) + "f") % x
    return str(x)


def report(o):
    L = []
    b = o["bankroll"]; t = o["tickets"]; k = o["ticket_level"]; g = o["leg_level"]
    L.append("SCALE-UP TRACKER  tickets since %s   (%s)" % (o["since"], o["source"]))
    L.append("Bankroll: cash $%.2f + open mark $%.2f = $%.2f" % (b["cash"], b["open_mark"], b["total"]))
    L.append("Tickets: %d placed, %d graded, %d open | graded all-in $%.2f, revenue $%.2f, P&L $%+.2f | mean multiple %s" % (
        t["placed"], t["graded"], t["open"], t["graded_stake"], t["graded_revenue"], t["graded_pnl"], (fmt(t["mean_mult"], 1) + "x") if t["mean_mult"] else "n/a"))
    if k["n"]:
        L.append("Ticket level: hits %d vs %.2f expected at break-even (sum of implied p); rho_hat %s" % (k["hits"], k["mu"], fmt(k["rho_hat"], 2)))
        L.append("  P(X>=hits | rho=1) %s   P(X<=hits | rho=1) %s   rho 90%% LCB %s   rho 95%% LCB %s   rho 95%% UCB %s   posterior P(rho>1) %s" % (
            fmt(k["p_ge_W_at_rho1"]), fmt(k["p_le_W_at_rho1"]), fmt(k["rho_lcb90"], 2), fmt(k["rho_lcb95"], 2), fmt(k["rho_ucb95"], 2), fmt(k["post_P_rho_gt_1"])))
    else:
        L.append("Ticket level: no graded tickets yet")
    l = g["conf90"]
    if l.get("n"):
        L.append("Leg level: %d graded legs in %d games, hit %.4f vs ask %.4f, ratio %.4f (90%% LCB %.4f, 95%% LCB %.4f); price-required per-leg ratio r_req %s" % (
            l["n"], l["games"], l["hit"], l["ask"], l["ratio"], l["ratio_lcb"], g["conf95"]["ratio_lcb"], fmt(g["r_req"], 4)))
    else:
        L.append("Leg level: no graded legs yet (r_req %s)" % fmt(g["r_req"], 4))
    d = o["drawdown"]
    L.append("Sample P&L path: cum $%+.2f, peak $%+.2f, drawdown from peak $%.2f (%.0f%% of peak bankroll proxy)" % (d["cum_pnl"], d["peak_cum_pnl"], d["current_dd"], 100 * d["dd_frac_of_peak_bankroll"]))
    for name, pr in o["tiers"].items():
        L.append("")
        L.append("%s  -> %s" % (pr["label"], "MET" if pr["met"] else "not met"))
        for (lab, val, thr, ok) in pr["conds"]:
            if isinstance(val, (int, float)) and isinstance(thr, (int, float)) and thr > 0 and val is not None:
                pct = "  (%.0f%% of the way)" % min(100, max(0, 100 * val / thr)) if lab.startswith(("graded", "hits", "distinct")) else ""
            else:
                pct = ""
            L.append("  [%s] %s: %s vs %s%s" % ("x" if ok else " ", lab, fmt(val, 3), fmt(thr, 3), pct))
    L.append("")
    L.append("Current tier by this sample: %d%s" % (o["current_tier"], "" if not o["flags"] else "   FLAGS: " + " | ".join(o["flags"])))
    return "\n".join(L)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", default="2026-12-09")
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--no-legs", action="store_true")
    ap.add_argument("--no-write", action="store_true")
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args()
    o = analyze(a.since, a.offline, a.no_legs)
    print(report(o))
    if not a.no_write:
        json.dump(o, open(a.out, "w"), indent=1, default=str)
