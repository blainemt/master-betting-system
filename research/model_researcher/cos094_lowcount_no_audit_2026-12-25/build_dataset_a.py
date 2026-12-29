#!/usr/bin/env python3
"""CoS-094 step 1: assemble Dataset A ticket legs with settled outcomes. Read-only on inputs.
Public Kalshi market GETs only (read-only) for legs whose outcome is not recorded locally."""
import json, os, collections, urllib.request, urllib.parse, time, sys

ROOT = "/workspace/master-betting"
OUT = os.path.join(ROOT, "research/model_researcher/cos094_lowcount_no_audit_2026-12-25")
os.chdir(ROOT)

rows = [json.loads(l) for l in open("data/real_kalshi_combos.jsonl") if l.strip()]

def tkey(r):
    t = r.get("ticker") or r.get("market_ticker")
    return t if t and str(t).startswith("KXMVE") else None

latest_lg = {}
for i, r in enumerate(rows):
    if r.get("row_type") == "leg_grades" and r.get("ticker"):
        latest_lg[r["ticker"]] = i

tickets = collections.OrderedDict()
for i, r in enumerate(rows):
    t = tkey(r)
    if t:
        tickets.setdefault(t, []).append(i)

def load_legs_file(f):
    try:
        d = json.load(open(f))
    except Exception:
        return []
    if isinstance(d, dict):
        d = d.get("legs") or []
    return [x for x in d if isinstance(x, dict)]

def norm_leg(x):
    tk = x.get("market_ticker") or x.get("ticker") or x.get("kalshi_ticker")
    if not tk:
        return None
    side = x.get("side")
    if side is None:
        side = "yes"
    side = str(side).lower()
    ask = x.get("side_ask")
    if ask is None:
        ask = x.get("ask")
    if ask is None and side == "yes":
        ask = x.get("market_ask")
    bid = x.get("side_bid")
    if bid is None:
        bid = x.get("bid")
    def f(v):
        try:
            v = float(v)
        except Exception:
            return None
        if v > 1.0:
            v = v / 100.0
        return v
    pcal = x.get("p_cal")
    if pcal is None:
        pcal = x.get("cal_p")
    return {
        "market_ticker": tk, "side": side, "side_ask": f(ask), "side_bid": f(bid),
        "model_p": x.get("model_p"), "p_cal": f(pcal) if pcal is not None else None,
        "model_source": x.get("model_source") or x.get("probability_source"),
        "has_model": x.get("has_model"),
        "live": bool(x.get("live") or x.get("in_game")),
        "title": x.get("title") or x.get("leg"),
    }

assembled = {}
prov = collections.Counter()
for t, ix in tickets.items():
    tag = None
    for i in ix:
        if rows[i].get("tag"):
            tag = rows[i]["tag"]; break
    if t in latest_lg:
        r = rows[latest_lg[t]]
        legs = []
        for x in r["legs"]:
            if not isinstance(x, dict):
                continue
            L = norm_leg(x)
            L["outcome"] = x.get("outcome")
            L["result"] = x.get("result")
            L["expiration_value"] = x.get("expiration_value")
            L["p_cal_ask_fallback"] = x.get("p_cal_ask_fallback")
            legs.append(L)
        assembled[t] = {"tag": r.get("tag") or tag, "legs": legs, "src": "leg_grades", "ticket_result": r.get("ticket_result")}
        prov["leg_grades"] += 1
        continue
    legs = []
    for i in ix:
        r = rows[i]
        cand = []
        if isinstance(r.get("legs"), list) and r["legs"] and isinstance(r["legs"][0], dict):
            cand = r["legs"]
        elif r.get("legs_file") and os.path.exists(r["legs_file"]):
            cand = load_legs_file(r["legs_file"])
        if cand:
            legs = [norm_leg(x) for x in cand]
            legs = [x for x in legs if x]
            break
    assembled[t] = {"tag": tag, "legs": legs, "src": "placement" if legs else "none", "ticket_result": None}
    prov["placement" if legs else "none"] += 1

# tickets with no legs: fetch combo legs from public API
def get(url):
    for a in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "research-readonly"}), timeout=30) as resp:
                return json.load(resp)
        except Exception as e:
            time.sleep(1.5 * (a + 1))
            err = e
    print("GET failed", url, err, file=sys.stderr)
    return None

for t, a in assembled.items():
    if not a["legs"]:
        d = get("https://api.elections.kalshi.com/trade-api/v2/markets/" + t)
        m = (d or {}).get("market") or {}
        sel = m.get("mve_selected_legs") or []
        if not sel:
            d = get("https://api.elections.kalshi.com/trade-api/v2/historical/markets/" + t)
            m = (d or {}).get("market") or {}
            sel = m.get("mve_selected_legs") or []
        a["legs"] = [{"market_ticker": s["market_ticker"], "side": s.get("side", "yes"), "side_ask": None, "side_bid": None,
                      "model_p": None, "p_cal": None, "model_source": None, "has_model": None, "live": False, "title": None} for s in sel]
        a["src"] = "kalshi_combo_api"
        a["ticket_result"] = m.get("result")
        prov["kalshi_combo_api"] += 1

# fill missing prices from placement legs of same ticket
for t, a in assembled.items():
    if a["src"] != "leg_grades":
        continue
    need = any(L["side_ask"] is None or L["side_bid"] is None for L in a["legs"])
    if not need:
        continue
    pool = {}
    for i in tickets[t]:
        r = rows[i]
        cand = []
        if r.get("row_type") != "leg_grades" and isinstance(r.get("legs"), list) and r["legs"] and isinstance(r["legs"][0], dict):
            cand = r["legs"]
        elif r.get("legs_file") and os.path.exists(r["legs_file"]):
            cand = load_legs_file(r["legs_file"])
        for x in cand:
            L = norm_leg(x)
            if L:
                pool.setdefault((L["market_ticker"], L["side"]), L)
    for L in a["legs"]:
        p = pool.get((L["market_ticker"], L["side"]))
        if p:
            if L["side_ask"] is None and p["side_ask"] is not None:
                L["side_ask"] = p["side_ask"]; L["ask_filled_from_placement"] = True
            if L["side_bid"] is None and p["side_bid"] is not None:
                L["side_bid"] = p["side_bid"]

# also attach bid for all leg_grades legs where placement has it
for t, a in assembled.items():
    if a["src"] == "leg_grades" and any(L["side_bid"] is None for L in a["legs"]):
        pool = {}
        for i in tickets[t]:
            r = rows[i]
            cand = []
            if r.get("row_type") != "leg_grades" and isinstance(r.get("legs"), list) and r["legs"] and isinstance(r["legs"][0], dict):
                cand = r["legs"]
            for x in cand:
                L = norm_leg(x)
                if L and L["side_bid"] is not None:
                    pool[(L["market_ticker"], L["side"])] = L["side_bid"]
        for L in a["legs"]:
            if L["side_bid"] is None and (L["market_ticker"], L["side"]) in pool:
                L["side_bid"] = pool[(L["market_ticker"], L["side"])]

# outcomes needed
need = set()
for t, a in assembled.items():
    for L in a["legs"]:
        if L.get("outcome") not in ("hit", "miss", "void"):
            need.add(L["market_ticker"])
print("tickets", len(assembled), dict(prov), "legs", sum(len(a["legs"]) for a in assembled.values()), "need result", len(need))

cache_path = os.path.join(OUT, "kalshi_results_cache.json")
cache = json.load(open(cache_path)) if os.path.exists(cache_path) else {}
todo = sorted(x for x in need if x not in cache)
for base in ("https://api.elections.kalshi.com/trade-api/v2/markets", "https://api.elections.kalshi.com/trade-api/v2/historical/markets"):
    todo = sorted(x for x in need if x not in cache or cache[x].get("result") in (None, ""))
    for k in range(0, len(todo), 40):
        batch = todo[k:k + 40]
        d = get(base + "?limit=200&tickers=" + urllib.parse.quote(",".join(batch)))
        for m in (d or {}).get("markets", []):
            cache[m["ticker"]] = {"status": m.get("status"), "result": m.get("result"), "expiration_value": m.get("expiration_value"),
                                  "settlement_value_dollars": m.get("settlement_value_dollars"), "src": base.rsplit("/", 1)[-1]}
        time.sleep(0.25)
json.dump(cache, open(cache_path, "w"), indent=0, sort_keys=True)

# regrade overlay
regrade = collections.defaultdict(list)
for i, r in enumerate(rows):
    if r.get("event") == "missed_legs_final_regrade" and r.get("graded_complete"):
        regrade[r.get("ticker")].append(r)

stats = collections.Counter()
for t, a in assembled.items():
    for L in a["legs"]:
        if L.get("outcome") in ("hit", "miss", "void"):
            stats["local_" + L["outcome"]] += 1
            continue
        c = cache.get(L["market_ticker"])
        res = (c or {}).get("result")
        if res in ("yes", "no"):
            L["outcome"] = "hit" if res == L["side"] else "miss"
            L["result"] = res
            L["expiration_value"] = c.get("expiration_value")
            L["outcome_src"] = "kalshi_api"
            stats["api_" + L["outcome"]] += 1
        elif res == "scalar":
            L["outcome"] = "void"; L["result"] = res; L["outcome_src"] = "kalshi_api"
            stats["api_void"] += 1
        else:
            L["outcome"] = "unresolved"
            stats["unresolved"] += 1

# regrade check: recorded misses must be misses
mismatch = []
for t, rgs in regrade.items():
    if t not in assembled:
        continue
    for rg in rgs:
        miss = [(m.get("ticker"), m.get("side")) for m in (rg.get("missed_legs_final") or [])]
        miss += [(m.get("ticker"), m.get("side")) for m in (rg.get("newly_final_den_misses") or [])]
        for mt, sd in miss:
            for L in assembled[t]["legs"]:
                if L["market_ticker"] == mt and (sd is None or L["side"] == sd):
                    if L["outcome"] != "miss":
                        mismatch.append((t[-9:], mt, sd, L["outcome"]))
print("stats", dict(stats))
print("regrade mismatches", len(mismatch), mismatch[:10])
unres = collections.Counter(L["market_ticker"].split("-")[0] for a in assembled.values() for L in a["legs"] if L["outcome"] == "unresolved")
print("unresolved by series", dict(unres))
json.dump(assembled, open(os.path.join(OUT, "dataset_a_tickets.json"), "w"))
print("wrote dataset_a_tickets.json")
