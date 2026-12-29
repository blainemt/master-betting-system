"""CLA-079 build_tables.py

Builds one unified table of Kalshi combo price observations (accepted fills and
non-accepted best quotes) from JSON/JSONL/CSV files only. No database is opened.

Inputs (all read-only):
  data/real_kalshi_combos.jsonl                               fills, receipts, grading rows
  research/bankroll_scaling/safe_leg_requote_log.jsonl        RFQ quote rounds (Nov 28 - Dec 16)
  research/claude_architect/reports/CLA-076_scripts/rfq_flat.jsonl   GB-145 RFQs (Dec 26)
  research/market_scout/RFQ_LADDER_2026-12-01.csv             controlled ladder (summary rows)

Outputs (beside this script):
  obs.jsonl        one row per unique combo market (leg set): fill if filled, else best quote
  ladder.jsonl     the 41 controlled ladder rounds (no leg lists)
  outcomes.jsonl   settlement / leg-grade summary per combo ticker

Usage: python3 -I build_tables.py /workspace/master-betting
"""
import csv
import json
import math
import os
import sys
import collections

BASE = sys.argv[1]
OUT = os.path.dirname(os.path.abspath(__file__))

CORE = {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"}


def sport_of(series):
    s = (series or "").upper()
    if s.startswith("KXNBA"):
        return "NBA"
    if s.startswith("KXNFL"):
        return "NFL"
    if s.startswith("KXNHL"):
        return "NHL"
    if s.startswith("KXNCAAMB") or s.startswith("KXNCAAB"):
        return "NCAAB"
    if s.startswith("KXNCAAF"):
        return "NCAAF"
    if s.startswith("KXMLB"):
        return "MLB"
    if s.startswith("KXNCAAWB"):
        return "WCBB"
    return "OTHER"


def band_of(a):
    if a is None:
        return "na"
    if a < 0.80:
        return "lt80"
    if a < 0.85:
        return "b80_85"
    if a < 0.90:
        return "b85_90"
    if a < 0.95:
        return "b90_95"
    if a <= 0.98 + 1e-9:
        return "b95_98"
    return "gt98"


def num(v):
    try:
        f = float(v)
    except Exception:
        return None
    if math.isnan(f):
        return None
    return f


def leg_ticker(leg):
    if isinstance(leg, str):
        return leg
    if isinstance(leg, dict):
        return leg.get("market_ticker") or leg.get("ticker") or leg.get("tk")
    return None


def leg_side(leg):
    if isinstance(leg, dict):
        s = leg.get("side")
        if isinstance(s, str):
            return s.lower()
    return "yes"


def leg_ask(leg):
    """Side ask by the KMS-14 precedence; never ask_at_place."""
    if not isinstance(leg, dict):
        return None
    for k in ("side_ask", "live_ask"):
        v = num(leg.get(k))
        if v is not None and 0 < v <= 1:
            return v
    side = leg_side(leg)
    v = num(leg.get("no_ask" if side == "no" else "yes_ask"))
    if v is not None and 0 < v <= 1:
        return v
    v = num(leg.get("ask"))
    if v is not None and 0 < v <= 1:
        return v
    return None


def as_list(v):
    if isinstance(v, str):
        try:
            v = json.loads(v)
        except Exception:
            return []
    return v if isinstance(v, list) else []


def as_dict(v):
    if isinstance(v, str):
        try:
            v = json.loads(v)
        except Exception:
            return {}
    return v if isinstance(v, dict) else {}


def quote_yes(q):
    if not isinstance(q, dict):
        return None
    v = num(q.get("yes_price"))
    if v is not None:
        return v
    nb = num(q.get("no_bid_dollars"))
    if nb is not None:
        return round(1 - nb, 6)
    return None


def summarize_legs(legs, asks):
    """legs: list of (ticker, side); asks: parallel list (None allowed)."""
    out = {}
    n = len(legs)
    out["n"] = n
    series = [(t or "").split("-")[0] for t, _ in legs]
    sports = collections.Counter(sport_of(s) for s in series)
    out["sports"] = dict(sports)
    out["n_core"] = sum(v for k, v in sports.items() if k in CORE)
    out["all_core"] = out["n_core"] == n and n > 0
    games = collections.Counter()
    for t, _ in legs:
        parts = (t or "").split("-")
        games[parts[1] if len(parts) > 1 else t] += 1
    out["n_games"] = len(games)
    out["max_per_game"] = max(games.values()) if games else 0
    out["n_prot"] = sum(1 for s in series if s.endswith("PROT"))
    out["n_yes"] = sum(1 for _, sd in legs if sd == "yes")
    priced = [a for a in asks if a is not None]
    out["n_priced"] = len(priced)
    if priced and len(priced) == n:
        lnA = sum(math.log(a) for a in priced)
        out["lnA"] = lnA
        bands = collections.Counter(band_of(a) for a in priced)
        out["bands"] = dict(bands)
        bs = collections.defaultdict(float)
        for a in priced:
            bs[band_of(a)] += -math.log(a)
        out["band_ln"] = {k: round(v, 6) for k, v in bs.items()}
        sp = collections.defaultdict(float)
        for (t, _), a in zip(legs, priced):
            sp[sport_of((t or "").split("-")[0])] += -math.log(a)
        out["sport_ln"] = {k: round(v, 6) for k, v in sp.items()}
        out["prot_ln"] = round(sum(-math.log(a) for (t, _), a in zip(legs, priced) if (t or "").split("-")[0].endswith("PROT")), 6)
        out["yes_ln"] = round(sum(-math.log(a) for (t, sd), a in zip(legs, priced) if sd == "yes"), 6)
        gkey = lambda t: ((t or "").split("-")[1] if len((t or "").split("-")) > 1 else t)
        yes_games = collections.Counter(gkey(t) for t, sd in legs if sd == "yes")
        out["stack_ln"] = round(sum(-math.log(a) for (t, sd), a in zip(legs, priced) if games[gkey(t)] >= 2), 6)
        out["stack_yes_ln"] = round(sum(-math.log(a) for (t, sd), a in zip(legs, priced) if sd == "yes" and yes_games[gkey(t)] >= 2), 6)
        out["min_ask"] = min(priced)
        out["mean_ask"] = sum(priced) / n
        out["gm_ask"] = math.exp(lnA / n)
    return out


def day_of(ts):
    if isinstance(ts, str) and len(ts) >= 10:
        return ts[:10]
    return None


# ------------------------------------------------------------------ fills
rows = [json.loads(l) for l in open(os.path.join(BASE, "data/real_kalshi_combos.jsonl")) if l.strip()]

outcomes = {}
for i, r in enumerate(rows):
    t = r.get("ticker") or r.get("market_ticker")
    if not isinstance(t, str) or not t.startswith("KXMVE"):
        continue
    o = outcomes.setdefault(t, {"ticker": t})
    if r.get("row_type") == "leg_grades":
        o["lg_n_legs"] = r.get("n_legs")
        o["lg_n_hit"] = r.get("n_hit")
        o["lg_n_miss"] = r.get("n_miss")
        o["lg_n_void"] = r.get("n_void")
        o["lg_complete"] = r.get("graded_complete")
        o["lg_result"] = r.get("ticket_result")
    if "graded_at" in r or r.get("event") == "settlement":
        if r.get("result") in ("yes", "no"):
            o["result"] = r.get("result")
        if isinstance(r.get("won"), bool):
            o["won"] = r.get("won")
        if num(r.get("revenue")) is not None:
            o["revenue"] = num(r.get("revenue"))
        if r.get("n_missed_final") is not None:
            o["n_missed_final"] = r.get("n_missed_final")
        elif r.get("n_missed") is not None and "n_missed_final" not in o:
            o["n_missed"] = r.get("n_missed")
    if r.get("cashed_out_before_settlement") or r.get("action") == "sell" or r.get("close_order_id"):
        o["cashed_out"] = True

fills = {}
n_fill_rows = 0
for i, r in enumerate(rows):
    t = r.get("market_ticker") or r.get("ticker")
    if isinstance(r.get("mve"), str):
        t = t or r.get("mve")
    if not isinstance(t, str) or not t.startswith("KXMVE"):
        continue
    if "graded_at" in r or r.get("row_type") or r.get("event") in ("settlement", "missed_legs_final_regrade"):
        continue
    if r.get("placed") is False or r.get("paper") is True:
        continue
    P = num(r.get("yes_price"))
    if P is None:
        P = num(r.get("fill_yes_price"))
    contracts = num(r.get("contracts"))
    cost = num(r.get("cost"))
    if cost is None:
        cost = num(r.get("gross_cost"))
    if P is None and contracts and cost:
        P = cost / contracts
    if P is None or P <= 0:
        continue
    n_fill_rows += 1
    legs_raw = r.get("legs") if isinstance(r.get("legs"), list) else []
    legs = [(leg_ticker(l), leg_side(l)) for l in legs_raw if leg_ticker(l)]
    asks = [leg_ask(l) for l in legs_raw if leg_ticker(l)]
    top_asks = r.get("side_ask")
    if isinstance(top_asks, list) and len(top_asks) == len(legs) and any(a is None for a in asks):
        asks = [num(a) for a in top_asks]
    rec = {"src": "fill", "line": i + 1, "ticker": t, "P": P}
    rec.update(summarize_legs(legs, asks))
    if not legs:
        rec["n"] = r.get("n_legs") or r.get("size") or r.get("leg_count")
    ts = r.get("ts_pt") or r.get("placed_at") or r.get("fill_pt") or r.get("fill_ts_utc") or r.get("ts_rfq")
    rec["ts"] = ts
    rec["day"] = r.get("slate_date") or day_of(ts) or r.get("date")
    rec["posted_logged"] = num(r.get("posted_mult"))
    if rec["posted_logged"] is None and num(r.get("prod_ask")):
        rec["posted_logged"] = 1.0 / num(r.get("prod_ask"))
    rec["target"] = r.get("target_multiple")
    rec["tag"] = r.get("tag") or r.get("ticket_id")
    rec["order_id"] = r.get("order_id")
    rec["contracts"] = contracts
    fee = num(r.get("fee"))
    if fee is None:
        fee = num(r.get("fees"))
    rec["fee"] = fee
    rec["cost"] = cost if cost is not None else (P * contracts if contracts else None)
    rec["in_game"] = bool(r.get("in_game") or r.get("live_ingame") or r.get("live_in_game") or r.get("n_live_legs"))
    rec["prot_flag"] = r.get("protected_picks")
    cq = as_dict(r.get("chosen_quote"))
    rec["Pq"] = quote_yes(cq) if cq else None
    rec["maker"] = (cq.get("creator_id") or "")[:8] or None
    rec["tc"] = num(cq.get("rfq_target_cost_dollars")) if cq else None
    qs = []
    for att in as_list(r.get("rfq_attempts")):
        for q in as_list(att.get("quotes") if isinstance(att, dict) else None):
            v = quote_yes(q)
            if v is not None:
                qs.append(v)
    for key in ("all_quotes", "quotes", "skipped_quotes"):
        for q in as_list(r.get(key)):
            v = quote_yes(q)
            if v is not None:
                qs.append(v)
    if rec["Pq"] is not None:
        qs.append(rec["Pq"])
    qs = sorted(set(round(q, 6) for q in qs))
    rec["quotes"] = qs
    rec["nq"] = r.get("quotes_seen") or (len(qs) if len(qs) > 1 else None)
    key = t
    old = fills.get(key)
    score = (rec.get("lnA") is not None, rec.get("n_priced", 0), rec["Pq"] is not None, len(qs))
    if old is None or score > old["_score"]:
        rec["_score"] = score
        fills[key] = rec

# ------------------------------------------------------------------ requote log
L = [json.loads(l) for l in open(os.path.join(BASE, "research/bankroll_scaling/safe_leg_requote_log.jsonl")) if l.strip()]
askmap = collections.defaultdict(dict)  # day -> ticker -> ask
for r in L:
    d = day_of(r.get("ts_pt") or r.get("ts_rfq"))
    for l in (r.get("legs") if isinstance(r.get("legs"), list) else []):
        a = leg_ask(l)
        tk = leg_ticker(l)
        if a is not None and tk:
            askmap[d][tk] = a
variants = {}
for r in L:
    if r.get("event") == "rfq_variant" and r.get("rfq"):
        variants[r["rfq"]] = r
quotes = {}
for i, r in enumerate(L):
    by = num(r.get("best_yes"))
    if by is None or by <= 0:
        continue
    src = r
    if r.get("event") == "quotes" and r.get("rfq") in variants:
        src = dict(variants[r["rfq"]])
        src.update({k: v for k, v in r.items() if k not in ("legs",)})
    t = src.get("mve") or src.get("ticker")
    if not isinstance(t, str):
        continue
    d = day_of(src.get("ts_pt") or src.get("ts_rfq"))
    legs_raw = src.get("legs") if isinstance(src.get("legs"), list) else []
    legs = [(leg_ticker(l), leg_side(l)) for l in legs_raw if leg_ticker(l)]
    asks = []
    inferred = False
    for l in legs_raw:
        if not leg_ticker(l):
            continue
        a = leg_ask(l)
        if a is None:
            a = askmap[d].get(leg_ticker(l))
            inferred = inferred or a is not None
        asks.append(a)
    rec = {"src": "quote", "line": i + 1, "ticker": t, "P": round(by, 6)}
    rec.update(summarize_legs(legs, asks))
    if not legs:
        rec["n"] = src.get("n_legs")
    rec["asks_inferred"] = inferred
    rec["ts"] = src.get("ts_rfq") or src.get("ts_pt")
    rec["day"] = d
    rec["posted_logged"] = num(src.get("posted_mult"))
    rec["tag"] = src.get("tag")
    rec["source"] = src.get("source")
    yq = src.get("yes_quotes") if isinstance(src.get("yes_quotes"), list) else []
    qs = [quote_yes(q) for q in as_list(src.get("quotes"))]
    qs = sorted(set(round(q, 6) for q in list(yq) + qs if q is not None))
    rec["quotes"] = qs
    rec["nq"] = src.get("n_quotes") or (len(qs) if qs else None)
    rec["tc"] = (num(src.get("tc")) or 0) / 10000.0 or None
    old = quotes.get(t)
    if old is None or rec["P"] < old["P"] or (rec.get("lnA") is not None and old.get("lnA") is None):
        if old is not None and old.get("lnA") is not None and rec.get("lnA") is None:
            continue
        quotes[t] = rec

# ------------------------------------------------------------------ GB-145
G = [json.loads(l) for l in open(os.path.join(BASE, "research/claude_architect/reports/CLA-076_scripts/rfq_flat.jsonl")) if l.strip()]
gb = []
for i, r in enumerate(G):
    legs = [(l["tk"], l["side"]) for l in r["legs"]]
    asks = [num(l.get("ask")) for l in r["legs"]]
    mk = {m: p for m, p in r["mk"].items() if p < 0.93}
    if not mk:
        mk = r["mk"]
    best = min(mk.values())
    rec = {"src": "gb145", "line": i + 1, "ticker": "GB145-%02d-%s" % (i, r["name"]), "P": best}
    rec.update(summarize_legs(legs, asks))
    rec["ts"] = "2026-12-26T" + r["hms"] + "-08:00"
    rec["day"] = "2026-12-26"
    rec["tag"] = r["name"]
    rec["maker"] = min(mk, key=mk.get)
    rec["quotes"] = sorted(r["mk"].values())
    rec["nq"] = len(r["mk"])
    rec["makers"] = r["mk"]
    rec["tc"] = 5.0
    rec["in_game"] = True
    gb.append(rec)

# ------------------------------------------------------------------ merge
obs = {}
for t, rec in quotes.items():
    obs[t] = rec
for t, rec in fills.items():
    q = obs.get(t)
    rec = {k: v for k, v in rec.items() if k != "_score"}
    if q is not None:
        rec["P_best_quote_logged"] = q["P"]
        if rec.get("lnA") is None and q.get("lnA") is not None:
            for k in ("lnA", "bands", "band_ln", "sport_ln", "prot_ln", "yes_ln", "stack_ln", "stack_yes_ln", "min_ask", "mean_ask", "gm_ask", "n_priced", "sports", "n_core", "all_core", "n_games", "max_per_game", "n_prot", "n_yes", "n"):
                if k in q:
                    rec[k] = q[k]
            rec["asks_inferred"] = q.get("asks_inferred")
        if not rec.get("quotes") or len(rec["quotes"]) < len(q.get("quotes") or []):
            rec["quotes"] = q.get("quotes")
            rec["nq"] = rec.get("nq") or q.get("nq")
        rec["posted_logged"] = rec.get("posted_logged") or q.get("posted_logged")
    obs[t] = rec
allobs = list(obs.values()) + gb
for rec in allobs:
    o = outcomes.get(rec["ticker"])
    if o:
        rec["outcome"] = {k: v for k, v in o.items() if k != "ticker"}
    if rec.get("lnA") is not None:
        rec["A"] = math.exp(rec["lnA"])
        rec["A_basis"] = "legs"
    elif rec.get("posted_logged"):
        rec["A"] = 1.0 / rec["posted_logged"]
        rec["lnA"] = math.log(rec["A"])
        rec["A_basis"] = "posted_logged"
allobs.sort(key=lambda r: (r.get("day") or "", r.get("ts") or ""))
with open(os.path.join(OUT, "obs.jsonl"), "w") as f:
    for rec in allobs:
        f.write(json.dumps(rec) + "\n")
with open(os.path.join(OUT, "outcomes.jsonl"), "w") as f:
    for o in outcomes.values():
        f.write(json.dumps(o) + "\n")

lad = []
for r in csv.DictReader(open(os.path.join(BASE, "research/market_scout/RFQ_LADDER_2026-12-01.csv"))):
    if not r["quote_best_yes_price"]:
        continue
    v = r["variant"]
    band = "high" if "high" in v else ("mid" if "mid" in v else "mixed")
    lad.append({"test": r["test"], "variant": v, "band": band, "n": int(r["n_legs"]), "games": int(r["n_games"]),
                "max_per_game": int(r["legs_per_game_max"]), "P": float(r["quote_best_yes_price"]),
                "A": float(r["product_leg_asks"]), "nq": int(r["n_quotes"]), "ask_min": float(r["leg_ask_min"]),
                "ask_med": float(r["leg_ask_median"]), "ask_max": float(r["leg_ask_max"]), "ts": r["ts"]})
with open(os.path.join(OUT, "ladder.jsonl"), "w") as f:
    for rec in lad:
        f.write(json.dumps(rec) + "\n")

c = collections.Counter()
for rec in allobs:
    c[(rec["src"], rec.get("A_basis"), bool(rec.get("all_core")))] += 1
print("fill rows seen", n_fill_rows, "unique fills", len(fills), "quote-only", sum(1 for r in allobs if r["src"] == "quote"), "gb145", len(gb))
for k, v in sorted(c.items(), key=lambda x: -x[1]):
    print(v, k)
print("outcome tickers", len(outcomes), "ladder rows", len(lad))
print("days", collections.Counter(r.get("day") for r in allobs if r.get("A")).most_common(40))
