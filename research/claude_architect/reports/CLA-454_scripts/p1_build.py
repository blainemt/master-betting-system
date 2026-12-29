"""P1: build the CLA-454 ticket table and ticket-leg table from data/real_kalshi_combos.jsonl.

Read-only. Holdout: any ticket with a leg whose ticker date token is 26DEC27 or later
(or any 2027 token) is dropped entirely, so no Dec 27+ result is opened for research.

Outputs (beside this script):
  tickets454.jsonl  one row per fully graded core-sport combo ticket
  legs454.jsonl     one row per ticket-leg (hit/miss/void) with ticket fields
"""
import json, re, math, collections, os

SRC = "/workspace/master-betting/data/real_kalshi_combos.jsonl"
OUT = os.path.dirname(os.path.abspath(__file__))
MM = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
TOK = re.compile(r"-(\d\d)([A-Z]{3})(\d\d)")
CORE = {"nba", "nfl", "nhl", "cbb", "ncaab", "cfb", "ncaaf", "mlb"}
SEAL = "2026-12-27"


def game_date(tk):
    m = TOK.search(tk or "")
    if not m or m.group(2) not in MM:
        return None
    return "20%s-%02d-%s" % (m.group(1), MM[m.group(2)], m.group(3))


def game_key(tk):
    p = (tk or "").split("-")
    return p[1] if len(p) > 1 else None


def series(tk):
    return (tk or "").split("-")[0]


def sport_of(ser, sp):
    s = (sp or "").lower()
    if s:
        return s
    for k, v in (("NBA", "nba"), ("NFL", "nfl"), ("NHL", "nhl"), ("NCAAMB", "cbb"), ("NCAAB", "cbb"),
                 ("NCAAF", "cfb"), ("MLB", "mlb"), ("WNBA", "wnba")):
        if k in ser:
            return v
    return "other"


def cls_of(ser, side):
    prot = "PROT" in ser
    if prot and side == "yes":
        return "PROT_YES"
    if prot:
        return "PROT_NO"
    if re.search("TOTAL|SPREAD|WINMARGIN", ser):
        return "TAIL"
    if re.search("GAME|1H|1Q|1P", ser):
        return "ML"
    if side == "no":
        return "NO_CEIL"
    return "YES_PROP"


def f(x):
    try:
        if x is None:
            return None
        return float(x)
    except Exception:
        return None


grades = {}          # ticker -> best leg_grades row
meta = collections.defaultdict(list)
for line in open(SRC):
    r = json.loads(line)
    tk = r.get("ticker") or r.get("market_ticker")
    if isinstance(r.get("mve"), str):
        tk = tk or r["mve"]
    if isinstance(tk, dict):
        tk = tk.get("market_ticker")
    if not tk:
        continue
    if r.get("row_type") == "leg_grades":
        if r.get("ticket_type") != "combo":
            continue
        old = grades.get(tk)
        key = (bool(r.get("graded_complete")), str(r.get("graded_at")))
        if old is None or key > (bool(old.get("graded_complete")), str(old.get("graded_at"))):
            grades[tk] = r
    else:
        meta[tk].append(r)
        if isinstance(r.get("mve"), str) and r["mve"] != tk:
            meta[r["mve"]].append(r)


def price_from_rows(rows):
    """Buyer YES price per contract (pre-fee) from the fill rows; source label."""
    for r in rows:
        cq = r.get("chosen_quote")
        if isinstance(cq, dict) and f(cq.get("no_bid_dollars")) is not None:
            return 1 - f(cq["no_bid_dollars"]), "chosen_quote"
    for r in rows:
        o = r.get("order")
        if isinstance(o, dict) and f(o.get("yes_price_dollars")):
            return f(o["yes_price_dollars"]), "order"
    for k in ("fill_yes_price", "yes_price"):
        for r in rows:
            v = f(r.get(k))
            if v and 0 < v < 1 and r.get("event") != "close":
                return v, k
    # invert all-in cost per contract c = P*(1+0.07*(1-P))
    for r in rows:
        st = f(r.get("stake_allin") or r.get("allin") or r.get("all_in") or r.get("stake"))
        ct = f(r.get("contracts"))
        if st and ct and ct > 0 and r.get("event") not in ("close",):
            c = st / ct
            disc = 1.1449 - 0.28 * c
            if disc > 0:
                return (1.07 - math.sqrt(disc)) / 0.14, "stake_over_contracts"
    return None, None


def first(rows, *keys):
    for k in keys:
        for r in rows:
            v = r.get(k)
            if v not in (None, "", []):
                return v
    return None


tickets = []
legs_out = []
drop = collections.Counter()
for tk, g in grades.items():
    L = g.get("legs") or []
    if not L:
        drop["no_legs"] += 1
        continue
    dates = [game_date(l.get("market_ticker")) for l in L]
    if any(d is None for d in dates):
        drop["undated_leg"] += 1
        continue
    if max(dates) >= SEAL:
        drop["sealed_holdout"] += 1
        continue
    if not g.get("graded_complete"):
        drop["not_complete"] += 1
        continue
    rows = meta.get(tk, [])
    if any(r.get("event") == "close" for r in rows):
        drop["cashed_out"] += 1
        cashed = True
    else:
        cashed = False
    sports = set(sport_of(series(l.get("market_ticker")), l.get("sport_from_series")) for l in L)
    if not sports <= CORE:
        drop["non_core_sport"] += 1
        continue
    P, psrc = price_from_rows(rows)
    stake = f(first(rows, "stake_allin", "allin", "all_in", "actual_allin_cost", "stake"))
    contracts = f(first(rows, "contracts"))
    posted_logged = f(first(rows, "posted_mult"))
    tag = g.get("tag") or first(rows, "tag", "ticket_id")
    ts = first(rows, "ts_rfq", "placed_at", "ts_pt")
    won_rows = [r for r in rows if r.get("event") == "settlement"]
    revenue = f(won_rows[-1].get("revenue")) if won_rows else None
    asks = [f(l.get("side_ask")) for l in L]
    gk = [game_key(l.get("market_ticker")) for l in L]
    kc = collections.Counter(gk)
    outs = [l.get("outcome") for l in L]
    n_miss = sum(1 for o in outs if o == "miss")
    n_void = sum(1 for o in outs if o not in ("hit", "miss"))
    A = None
    if all(a is not None and a > 0 for a in asks):
        A = 1.0
        for a, o in zip(asks, outs):
            A *= a
    quotes = []
    for r in rows:
        if isinstance(r.get("quotes"), list):
            quotes = [1 - f(q.get("no_bid_dollars")) for q in r["quotes"] if f(q.get("no_bid_dollars")) is not None]
            break
    live_flag = first(rows, "in_game", "live")
    T = {
        "tk": tk, "tag": tag, "ts": ts,  # full combo ticker (short ids collide on refills)
        "ld": collections.Counter(dates).most_common(1)[0][0], "dmin": min(dates), "dmax": max(dates),
        "n": len(L), "ng": len(kc), "n_miss": n_miss, "n_void": n_void,
        "won_legs": n_miss == 0, "P": P, "psrc": psrc, "A": A,
        "posted": (1 / A) if A else None, "posted_logged": posted_logged,
        "fillmult": (1 / P) if P else None, "stake": stake, "contracts": contracts,
        "revenue": revenue, "cashed": cashed, "nq": len(quotes),
        "q_best": min(quotes) if quotes else None, "q_sorted": sorted(quotes)[:5] if quotes else None,
        "sports": sorted(sports), "live": live_flag,
    }
    tickets.append(T)
    for i, l in enumerate(L):
        m = l.get("market_ticker")
        ser = l.get("series") or series(m)
        side = l.get("side")
        a = asks[i]
        # rank of this leg inside its game block by ask (1 = highest ask)
        same = sorted([asks[j] or 0 for j in range(len(L)) if gk[j] == gk[i]], reverse=True)
        legs_out.append({
            "tk": T["tk"], "tag": tag, "ld": T["ld"], "n": T["n"], "ng": T["ng"], "tn_miss": n_miss,
            "posted": T["posted"], "fillmult": T["fillmult"], "stake": stake,
            "i": i, "m": m, "s": side, "a": a, "o": l.get("outcome"),
            "y": 1 if l.get("outcome") == "hit" else (0 if l.get("outcome") == "miss" else None),
            "p": f(l.get("p_cal") or l.get("cal_use") or l.get("model_p")),
            "sp": sport_of(ser, l.get("sport_from_series")), "ser": ser, "g": gk[i], "d": dates[i],
            "k": kc[gk[i]], "rg": (same.index(a or 0) + 1), "cls": cls_of(ser, side),
        })

with open(os.path.join(OUT, "tickets454.jsonl"), "w") as fh:
    for t in sorted(tickets, key=lambda t: (t["ld"], str(t["ts"]))):
        fh.write(json.dumps(t) + "\n")
with open(os.path.join(OUT, "legs454.jsonl"), "w") as fh:
    for r in legs_out:
        fh.write(json.dumps(r) + "\n")
print("graded tickers", len(grades), "kept", len(tickets), "legs", len(legs_out))
print("dropped", dict(drop))
print("price source", collections.Counter(t["psrc"] for t in tickets))
print("dates", min(t["ld"] for t in tickets), max(t["ld"] for t in tickets))
print("cashed kept", sum(t["cashed"] for t in tickets), "won_legs", sum(t["won_legs"] for t in tickets))
