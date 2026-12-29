#!/usr/bin/env python3
"""CoS-094: OOS hit-rate and tail-risk audit of low-count Poisson NO props. Paper only.
Reads dataset_a_tickets.json (built by build_dataset_a.py) and forward tracker logs. Writes results.json."""
import json, os, math, collections, gc
import numpy as np
from datetime import datetime
from zoneinfo import ZoneInfo

ROOT = "/workspace/master-betting"
OUT = os.path.join(ROOT, "research/model_researcher/cos094_lowcount_no_audit_2026-12-25")
os.chdir(ROOT)
ET = ZoneInfo("America/New_York")
B = 2000
SEED = 94
rng = np.random.default_rng(SEED)

LOW = {
    "KXNBASTL": ("nba", "steals"), "KXNBABLK": ("nba", "blocks"), "KXNBASTOCK": ("nba", "steals+blocks"),
    "KXNBA3PT": ("nba", "3PM"), "KXNBA3PTPROT": ("nba", "3PM protected"),
    "KXNFLTD": ("nfl", "touchdowns"), "KXNFLTDPROT": ("nfl", "TD protected"), "KXNFLREC": ("nfl", "receptions"),
    "KXNFLRECPROT": ("nfl", "receptions protected"), "KXNFLPASSTDS": ("nfl", "passing TDs"),
    "KXNFLPASSTDSPROT": ("nfl", "passing TDs protected"), "KXNFLPASSINT": ("nfl", "interceptions"),
    "KXNHLGOAL": ("nhl", "goals"), "KXNHLPTS": ("nhl", "points"), "KXNHLAST": ("nhl", "assists"), "KXNHLSOG": ("nhl", "shots"),
}
ANCHOR = {
    "KXNBAPTS": ("nba", "points"), "KXNBAPTS PROT": None, "KXNBAPTSPROT": ("nba", "points protected"),
    "KXNBAREB": ("nba", "rebounds"), "KXNBAREBPROT": ("nba", "rebounds protected"),
    "KXNBAAST": ("nba", "assists"), "KXNBAASTPROT": ("nba", "assists protected"),
    "KXNBAPRA": ("nba", "PRA"), "KXNBAPRAPROT": ("nba", "PRA protected"),
    "KXNFLRECYDS": ("nfl", "receiving yards"), "KXNFLRECYDSPROT": ("nfl", "rec yards protected"),
    "KXNFLRSHYDS": ("nfl", "rushing yards"), "KXNFLRSHYDSPROT": ("nfl", "rush yards protected"),
    "KXNFLPASSYDS": ("nfl", "passing yards"), "KXNFLPASSYDSPROT": ("nfl", "pass yards protected"),
}
ANCHOR.pop("KXNBAPTS PROT")
SINGLE_PLAY = {"KXNBASTL", "KXNBABLK", "KXNBASTOCK", "KXNFLTD", "KXNFLTDPROT", "KXNHLGOAL", "KXNHLAST", "KXNFLPASSTDS", "KXNFLPASSINT"}
MON = {m: i for i, m in enumerate(["JAN","FEB","MAR","APR","MAY","JUN","JUL","AUG","SEP","OCT","NOV","DEC"], 1)}

def parts(tk):
    p = tk.split("-")
    series = p[0]
    ev = p[1] if len(p) > 1 else ""
    date = None
    game = None
    if len(ev) >= 7:
        try:
            yy = int(ev[:2]); mon = MON[ev[2:5]]; dd = int(ev[5:7])
            date = f"20{yy:02d}-{mon:02d}-{dd:02d}"
            game = ev[7:]
        except Exception:
            pass
    thr = None
    if len(p) >= 3:
        try:
            thr = float(p[-1])
        except Exception:
            thr = None
    return series, date, (date or "") + ":" + (game or ev), thr

def fee_ceil(a):
    return math.ceil(round(7.0 * a * (1.0 - a), 9)) / 100.0 if a is not None else None
# Kalshi fee is ceil(0.07*C*P*(1-P)) dollars for C contracts; per contract at C=1 it is ceil(7*P*(1-P))/100.

def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (None, None)
    ph = k / n
    d = 1 + z * z / n
    c = (ph + z * z / (2 * n)) / d
    h = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)

def cluster_boot(vals, dates, stat="mean"):
    """vals: list of per-contract values; dates: cluster labels. Returns percentile 95% CI of the mean."""
    vals = np.asarray(vals, dtype=float)
    if len(vals) == 0:
        return (None, None)
    groups = collections.defaultdict(list)
    for v, d in zip(vals, dates):
        groups[d].append(v)
    keys = list(groups)
    sums = np.array([np.sum(groups[k]) for k in keys])
    cnts = np.array([len(groups[k]) for k in keys], dtype=float)
    g = len(keys)
    if g < 2:
        return (None, None)
    idx = rng.integers(0, g, size=(B, g))
    bs = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    return (float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5)))

BANDS = [("0.80-0.85", 0.80, 0.85), ("0.85-0.90", 0.85, 0.90), ("0.90-0.95", 0.90, 0.95), ("0.95-0.99", 0.95, 0.9900001),
         (">=0.85", 0.85, 1.0), (">=0.90", 0.90, 1.0), (">=0.80", 0.80, 1.0)]

def in_band(a, lo, hi):
    return a is not None and a >= lo - 1e-12 and a < hi - 1e-12

def summarize(uniq, inst_count):
    """uniq: list of dicts with ask, mid, p_cal, hit(0/1), date, game. inst_count: instances represented."""
    n = len(uniq)
    if n == 0:
        return None
    hits = np.array([u["hit"] for u in uniq], dtype=float)
    asks = np.array([u["ask"] for u in uniq], dtype=float)
    dates = [u["date"] for u in uniq]
    k = int(hits.sum())
    wlo, whi = wilson(k, n)
    blo, bhi = cluster_boot(hits, dates)
    d_ask = hits - asks
    dalo, dahi = cluster_boot(d_ask, dates)
    mids = [u["mid"] for u in uniq if u.get("mid") is not None]
    pc = [u["p_cal"] for u in uniq if u.get("p_cal") is not None]
    hit_mid = [u["hit"] for u in uniq if u.get("mid") is not None]
    hit_pc = [u["hit"] for u in uniq if u.get("p_cal") is not None]
    fees = np.array([fee_ceil(a) for a in asks])
    roi = (hits - asks - fees) / (asks + fees)
    rlo, rhi = cluster_boot(roi, dates)
    return {
        "n_unique": n, "n_instances": inst_count, "n_dates": len(set(dates)), "n_games": len(set(u["game"] for u in uniq)),
        "hits": k, "mean_ask": round(float(asks.mean()), 4),
        "mean_mid": round(float(np.mean(mids)), 4) if mids else None, "n_mid": len(mids),
        "mean_p_cal": round(float(np.mean(pc)), 4) if pc else None, "n_p_cal": len(pc),
        "empirical_hit_rate": round(float(hits.mean()), 4),
        "cal_err_vs_ask": round(float(d_ask.mean()), 4),
        "cal_err_vs_ask_cluster95": [None if dalo is None else round(dalo, 4), None if dahi is None else round(dahi, 4)],
        "cal_err_vs_mid": round(float(np.mean(hit_mid) - np.mean(mids)), 4) if mids else None,
        "cal_err_vs_pcal": round(float(np.mean(hit_pc) - np.mean(pc)), 4) if pc else None,
        "wilson_95_lo": round(wlo, 4), "wilson_95_hi": round(whi, 4),
        "cluster_boot_95_lo": None if blo is None else round(blo, 4), "cluster_boot_95_hi": None if bhi is None else round(bhi, 4),
        "net_taker_roi_ceil": round(float(roi.mean()), 4),
        "net_taker_roi_cluster95": [None if rlo is None else round(rlo, 4), None if rhi is None else round(rhi, 4)],
    }

# ---------------- Dataset A ----------------
A = json.load(open(os.path.join(OUT, "dataset_a_tickets.json")))
inst = []  # instances
for t, a in A.items():
    legs = a["legs"]
    n_legs = len(legs)
    misses = [L for L in legs if L["outcome"] == "miss"]
    for L in legs:
        s, date, game, thr = parts(L["market_ticker"])
        inst.append({
            "ticket": t, "tag": a.get("tag"), "n_legs": n_legs, "n_miss_ticket": len(misses),
            "series": s, "date": date, "game": game, "thr": thr, "side": L["side"],
            "ask": L.get("side_ask"), "bid": L.get("side_bid"), "p_cal": L.get("p_cal"), "model_p": L.get("model_p"),
            "p_cal_ask_fallback": L.get("p_cal_ask_fallback"), "model_source": L.get("model_source"),
            "outcome": L["outcome"], "exp": L.get("expiration_value"), "tk": L["market_ticker"], "live": L.get("live"),
        })

def pcal_of(x):
    # p_cal recorded; if absent and p_cal_ask_fallback present, that fallback equals the ask (market fallback) -> not a model estimate; excluded
    v = x.get("p_cal")
    return float(v) if v is not None else None

def build_unique(rows):
    by = collections.OrderedDict()
    for x in rows:
        by.setdefault((x["tk"], x["side"]), []).append(x)
    uniq = []
    conflict = 0
    for (tk, side), xs in by.items():
        outs = set(x["outcome"] for x in xs)
        if len(outs) > 1:
            conflict += 1
        asks = sorted(x["ask"] for x in xs if x["ask"] is not None)
        ask = asks[len(asks) // 2] if asks else None
        if asks and len(asks) % 2 == 0:
            ask = (asks[len(asks) // 2 - 1] + asks[len(asks) // 2]) / 2
        mids = []
        for x in xs:
            if x["ask"] is not None and x.get("bid") is not None:
                mids.append((x["ask"] + x["bid"]) / 2)
        pcs = [pcal_of(x) for x in xs if pcal_of(x) is not None]
        x0 = xs[0]
        uniq.append({"tk": tk, "side": side, "series": x0["series"], "date": x0["date"], "game": x0["game"], "thr": x0["thr"],
                     "ask": ask, "mid": float(np.median(mids)) if mids else None, "p_cal": float(np.median(pcs)) if pcs else None,
                     "outcome": x0["outcome"], "hit": 1 if x0["outcome"] == "hit" else 0, "n_inst": len(xs),
                     "exp": x0.get("exp"), "tickets": sorted(set(x["ticket"] for x in xs))})
    return uniq, conflict

series_present_A = collections.Counter(x["series"] for x in inst)
no_rows = [x for x in inst if x["side"] == "no" and x["outcome"] in ("hit", "miss")]
uniqA, conflictA = build_unique(no_rows)

fam = {}
for s in list(LOW) + list(ANCHOR):
    fam[s] = "low_count" if s in LOW else "anchor"

resA = {}
for s in sorted(set(u["series"] for u in uniqA)):
    if s not in fam:
        continue
    us = [u for u in uniqA if u["series"] == s]
    priced = [u for u in us if u["ask"] is not None]
    cell = {"family": fam[s], "sport": (LOW.get(s) or ANCHOR.get(s))[0], "stat": (LOW.get(s) or ANCHOR.get(s))[1],
            "n_unique_settled_all_prices": len(us), "n_unique_no_ask": len(us) - len(priced), "bands": {}}
    for name, lo, hi in BANDS:
        sel = [u for u in priced if in_band(u["ask"], lo, hi)]
        cell["bands"][name] = summarize(sel, sum(u["n_inst"] for u in sel))
    # thresholds
    th = collections.defaultdict(list)
    for u in priced:
        if u["ask"] >= 0.85:
            th[str(int(u["thr"])) if u["thr"] is not None else "?"].append(u)
    cell["by_threshold_ask_ge_085"] = {k: {"n_unique": len(v), "hit": round(float(np.mean([u["hit"] for u in v])), 4),
                                           "mean_ask": round(float(np.mean([u["ask"] for u in v])), 4)} for k, v in sorted(th.items())}
    resA[s] = cell

# pooled groups
def pooled(series_list, lo=0.85):
    sel = [u for u in uniqA if u["series"] in series_list and u["ask"] is not None and u["ask"] >= lo]
    return summarize(sel, sum(u["n_inst"] for u in sel))

low_present = [s for s in LOW if s in resA]
anchor_present = [s for s in ANCHOR if s in resA]
pooledA = {
    "low_count_all_ge085": pooled(low_present, 0.85), "anchor_all_ge085": pooled(anchor_present, 0.85),
    "low_count_all_ge090": pooled(low_present, 0.90), "anchor_all_ge090": pooled(anchor_present, 0.90),
}
for sport in ("nba", "nfl", "nhl"):
    pooledA[f"low_count_{sport}_ge085"] = pooled([s for s in low_present if LOW[s][0] == sport], 0.85)
    pooledA[f"anchor_{sport}_ge085"] = pooled([s for s in anchor_present if ANCHOR[s][0] == sport], 0.85)

# difference low-count vs anchor, clustered by date
def diff_boot(sa, sb):
    ga = collections.defaultdict(lambda: [0.0, 0.0]); gb = collections.defaultdict(lambda: [0.0, 0.0])
    for u in sa:
        ga[u["date"]][0] += u["hit"] - u["ask"]; ga[u["date"]][1] += 1
    for u in sb:
        gb[u["date"]][0] += u["hit"] - u["ask"]; gb[u["date"]][1] += 1
    keys = sorted(set(ga) | set(gb))
    if len(keys) < 2 or not sa or not sb:
        return None
    A1 = np.array([ga[k] for k in keys]); B1 = np.array([gb[k] for k in keys])
    point = A1[:, 0].sum() / A1[:, 1].sum() - B1[:, 0].sum() / B1[:, 1].sum()
    idx = rng.integers(0, len(keys), size=(B, len(keys)))
    out = []
    for row in idx:
        a_ = A1[row]; b_ = B1[row]
        if a_[:, 1].sum() == 0 or b_[:, 1].sum() == 0:
            continue
        out.append(a_[:, 0].sum() / a_[:, 1].sum() - b_[:, 0].sum() / b_[:, 1].sum())
    return {"diff_hit_minus_ask_low_minus_anchor": round(float(point), 4),
            "cluster95": [round(float(np.percentile(out, 2.5)), 4), round(float(np.percentile(out, 97.5)), 4)], "n_dates": len(keys)}

cmpA = {}
for lo in (0.85, 0.90):
    la = [u for u in uniqA if u["series"] in low_present and u["ask"] is not None and u["ask"] >= lo]
    an = [u for u in uniqA if u["series"] in anchor_present and u["ask"] is not None and u["ask"] >= lo]
    cmpA[f"ge{int(lo*100)}"] = diff_boot(la, an)
    for sport in ("nba", "nfl", "nhl"):
        la = [u for u in uniqA if u["series"] in low_present and LOW[u["series"]][0] == sport and u["ask"] is not None and u["ask"] >= lo]
        an = [u for u in uniqA if u["series"] in anchor_present and ANCHOR[u["series"]][0] == sport and u["ask"] is not None and u["ask"] >= lo]
        cmpA[f"{sport}_ge{int(lo*100)}"] = diff_boot(la, an)

# ---------------- Parlay killer / tail risk (instance level, Dataset A) ----------------
tickets = {}
for x in inst:
    tickets.setdefault(x["ticket"], []).append(x)
hi_tickets = {t: xs for t, xs in tickets.items() if xs[0]["n_legs"] >= 8}
tail = {"n_tickets_all": len(tickets), "n_tickets_ge8": len(hi_tickets),
        "n_tickets_ge8_with_any_miss": sum(1 for xs in hi_tickets.values() if any(x["outcome"] == "miss" for x in xs))}
miss_inst_hi = [x for xs in hi_tickets.values() for x in xs if x["outcome"] == "miss"]
tail["miss_instances_in_ge8_tickets"] = len(miss_inst_hi)
tail["miss_instances_in_ge8_by_group"] = dict(collections.Counter(
    ("low_count_NO" if (x["series"] in LOW and x["side"] == "no") else "anchor_NO" if (x["series"] in ANCHOR and x["side"] == "no") else "other")
    for x in miss_inst_hi))
legs_inst_hi = [x for xs in hi_tickets.values() for x in xs]
tail["leg_instances_in_ge8_by_group"] = dict(collections.Counter(
    ("low_count_NO" if (x["series"] in LOW and x["side"] == "no") else "anchor_NO" if (x["series"] in ANCHOR and x["side"] == "no") else "other")
    for x in legs_inst_hi))

per_series_tail = {}
for s in sorted(set(low_present + anchor_present)):
    xs = [x for x in legs_inst_hi if x["series"] == s and x["side"] == "no"]
    xs85 = [x for x in xs if x["ask"] is not None and x["ask"] >= 0.85]
    miss = [x for x in xs if x["outcome"] == "miss"]
    sole = [x for x in miss if x["n_miss_ticket"] == 1]
    tickets_with = set(x["ticket"] for x in xs)
    tickets_busted_by = set(x["ticket"] for x in miss)
    # sole killer among tickets that contained this series NO
    per_series_tail[s] = {
        "instances_no_in_ge8": len(xs), "instances_no_ge085_in_ge8": len(xs85),
        "miss_instances": len(miss), "miss_instances_ask_ge085": sum(1 for x in miss if x["ask"] is not None and x["ask"] >= 0.85),
        "tickets_containing": len(tickets_with), "tickets_busted_by_this_series_no": len(tickets_busted_by),
        "sole_killer_instances": len(sole), "sole_killer_tickets": len(set(x["ticket"] for x in sole)),
        "sole_killer_share_of_containing_tickets": round(len(set(x["ticket"] for x in sole)) / len(tickets_with), 4) if tickets_with else None,
        "share_of_all_ge8_miss_instances": round(len(miss) / len(miss_inst_hi), 4) if miss_inst_hi else None,
    }

# repeat exposure: same NO contract on multiple tickets
repeat = {}
for s in sorted(low_present):
    us = [u for u in uniqA if u["series"] == s]
    multi = [u for u in us if len(u["tickets"]) >= 2]
    multi_miss = [u for u in multi if u["hit"] == 0]
    repeat[s] = {"unique_contracts": len(us), "contracts_on_2plus_tickets": len(multi),
                 "missed_contracts_on_2plus_tickets": len(multi_miss),
                 "ticket_kills_from_repeated_contracts": sum(len(u["tickets"]) for u in multi_miss),
                 "max_tickets_one_contract": max([len(u["tickets"]) for u in us], default=0),
                 "max_tickets_one_missed_contract": max([len(u["tickets"]) for u in multi_miss], default=0)}

# discrete jump: expiration_value vs threshold on misses
def fnum(v):
    try:
        return float(v)
    except Exception:
        return None
jump = {}
for s in sorted(low_present + anchor_present):
    us = [u for u in uniqA if u["series"] == s and u["ask"] is not None and u["ask"] >= 0.85]
    miss = [u for u in us if u["hit"] == 0]
    exact = over1 = over2p = noexp = 0
    for u in miss:
        e = fnum(u["exp"])
        if e is None or u["thr"] is None:
            noexp += 1; continue
        d = e - u["thr"]
        if abs(d) < 1e-9:
            exact += 1
        elif d <= 1 + 1e-9:
            over1 += 1
        else:
            over2p += 1
    jump[s] = {"unique_ask_ge085": len(us), "misses": len(miss), "miss_exact_on_line": exact, "miss_one_over": over1,
               "miss_two_plus_over": over2p, "miss_no_expiration_value": noexp,
               "exact_share_of_misses_known": round(exact / (exact + over1 + over2p), 4) if (exact + over1 + over2p) else None}

# DJJ incident
djj = []
for x in inst:
    if x["tk"] == "KXNBASTL-26DEC25DENGSW-DENDJONES5-3":
        djj.append({k: x[k] for k in ("tag", "ticket", "n_legs", "n_miss_ticket", "side", "ask", "bid", "model_p", "p_cal", "outcome")})

# ---------------- Dataset B ----------------
def parse_ts(s):
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except Exception:
        return None

res_map = {}
for l in open("research/forward_tracker/results.jsonl"):
    if l.strip():
        r = json.loads(l)
        res_map[r["ticker"]] = r.get("result")

last = {}
nb = 0; nb_pre = 0
for l in open("research/forward_tracker/log.jsonl"):
    if not l.strip():
        continue
    r = json.loads(l); nb += 1
    la, tip, mg = parse_ts(r.get("logged_at")), parse_ts(r.get("tip")), parse_ts(r.get("model_generated"))
    if la is None or tip is None or not (la < tip) or (mg is not None and not (mg < tip)):
        continue
    nb_pre += 1
    key = (r["ticker"], r["side"])
    prev = last.get(key)
    if prev is None or la > prev[0]:
        last[key] = (la, r)
seriesB = collections.Counter(k[0].split("-")[0] for k in last)
uniqB = []
for (tk, side), (la, r) in last.items():
    if side != "no":
        continue
    s, date, game, thr = parts(tk)
    if s not in fam:
        continue
    rs = res_map.get(tk)
    if rs not in ("yes", "no"):
        continue
    ask = r.get("ask"); bid = r.get("bid")
    # ET slate date from tip if available
    tip = parse_ts(r.get("tip"))
    d_et = tip.astimezone(ET).date().isoformat() if tip else date
    uniqB.append({"tk": tk, "side": side, "series": s, "date": d_et, "game": game, "thr": thr,
                  "ask": float(ask) if ask is not None else None, "bid": float(bid) if bid is not None else None,
                  "mid": (float(ask) + float(bid)) / 2 if ask is not None and bid is not None else None,
                  "p_cal": float(r["cal_p"]) if r.get("cal_p") is not None else None,
                  "model_p": r.get("model_p"),
                  "outcome": "miss" if rs == "yes" else "hit", "hit": 0 if rs == "yes" else 1, "n_inst": 1})
del last; gc.collect()

resB = {}
for s in sorted(set(u["series"] for u in uniqB)):
    us = [u for u in uniqB if u["series"] == s and u["ask"] is not None]
    cell = {"family": fam[s], "bands": {}}
    for name, lo, hi in BANDS:
        sel = [u for u in us if in_band(u["ask"], lo, hi)]
        cell["bands"][name] = summarize(sel, len(sel))
    resB[s] = cell
lowB = [s for s in LOW if s in resB]; ancB = [s for s in ANCHOR if s in resB]
pooledB = {}
for lo in (0.85, 0.90):
    la = [u for u in uniqB if u["series"] in lowB and u["ask"] is not None and u["ask"] >= lo]
    an = [u for u in uniqB if u["series"] in ancB and u["ask"] is not None and u["ask"] >= lo]
    pooledB[f"low_count_ge{int(lo*100)}"] = summarize(la, len(la))
    pooledB[f"anchor_ge{int(lo*100)}"] = summarize(an, len(an))
    pooledB[f"diff_ge{int(lo*100)}"] = diff_boot(la, an)

# ---------------- classification (prereg rules) ----------------
def classify(s, cellB=None):
    cell = resA.get(s)
    if cell is None:
        return {"class": "QUARANTINE", "reason": "no settled NO contracts in Dataset A", "basis": None}
    b = cell["bands"][">=0.85"]
    if b is None:
        return {"class": "QUARANTINE", "reason": "no priced NO contracts at ask >= 0.85", "basis": None}
    n, d = b["n_unique"], b["n_dates"]
    if n < 30 or d < 7:
        return {"class": "QUARANTINE", "reason": f"sparse: n_unique={n} (<30) or n_dates={d} (<7)", "basis": b}
    err = b["cal_err_vs_ask"]; hi = b["cal_err_vs_ask_cluster95"][1]
    if err <= -0.03 and hi is not None and hi < 0:
        return {"class": "QUARANTINE", "reason": f"hit - ask = {err} with clustered upper {hi} < 0", "basis": b}
    reasons = []
    if err < 0:
        reasons.append(f"point hit - ask {err} < 0")
    if b["cluster_boot_95_lo"] is not None and b["cluster_boot_95_lo"] < 0.85:
        reasons.append(f"clustered lower bound of hit {b['cluster_boot_95_lo']} < 0.85")
    if s in SINGLE_PLAY:
        reasons.append("discrete single-play family")
    if reasons:
        return {"class": "CAPPED", "reason": "; ".join(reasons), "basis": b}
    return {"class": "ALLOWED_STD", "reason": "passes hit bar", "basis": b}

classes = {}
for s in sorted(low_present):
    c = classify(s)
    cb = resB.get(s, {}).get("bands", {}).get(">=0.85") if s in resB else None
    classes[s] = {"class": c["class"], "reason": c["reason"], "datasetB_ge085": cb}
anchor_classes = {}
for s in sorted(anchor_present):
    c = classify(s)
    anchor_classes[s] = {"class_if_same_rules": c["class"], "reason": c["reason"]}

out = {
    "generated_note": "CoS-094 paper audit, 0 live wiring",
    "dataset_a": {"tickets": len(A), "leg_instances": len(inst), "unique_no_contracts_settled": len(uniqA),
                  "outcome_conflicts_within_contract": conflictA,
                  "series_present_instances": dict(series_present_A.most_common()),
                  "unresolved_instances": sum(1 for x in inst if x["outcome"] not in ("hit", "miss", "void")),
                  "void_instances": sum(1 for x in inst if x["outcome"] == "void"),
                  "per_series": resA, "pooled": pooledA, "low_vs_anchor": cmpA},
    "tail": tail, "per_series_tail_ge8": per_series_tail, "repeat_exposure": repeat, "discrete_jump": jump,
    "djj_incident": djj,
    "dataset_b": {"log_rows": nb, "pretip_rows": nb_pre, "series_present_last_pretip": dict(seriesB.most_common()),
                  "per_series": resB, "pooled": pooledB},
    "classification_low_count": classes, "anchor_reference": anchor_classes,
    "absent_series_checked": [s for s in ["KXNHLSOG", "KXNFLANYTD", "KXNFL2TD", "KXNHLATGS"] if s not in series_present_A and s not in seriesB],
}
json.dump(out, open(os.path.join(OUT, "results.json"), "w"), indent=1, default=str)
print("done")
