#!/usr/bin/env python3
"""CLA-713: follow-through tests on CLA-667 (research only, pass 2).

Inputs (read-only derived JSONL; every graded start on or before 2026-12-26):
  CLA-638_scripts/q_slim.jsonl     pre-tip forward-tracker quotes (local PT strings)
  CLA-667_scripts/legs667.jsonl    24,761 graded tracker legs with screen/placement mids
  CLA-638_scripts/dk_join.jsonl    DraftKings open/close total joined to legs
  CLA-453_scripts/legs453.jsonl    10,953 placed ticket-legs (277 tickets) with fill book
No database, no network, no order/RFQ, no Dec 27+ outcome.

Passes
  A  Placed-ticket replay of the v2 gate with real placement timestamps:
     honest 90-min pre-placement steam, tracker quote age, phase, news.
  B  Ticket level: expected vs realised wins by gate status; screen overstatement.
  C  S667-1 look-ahead decay: NBA BOTH_FOR by last-quote lead bucket + chronological halves.
  D  Leg-family calibration at the tight last mid, 85c+, with walk-forward offsets.
  E  Quote-age test for G3 (tracker): is a 30-60+ min old tight mid still calibrated?
  F  Dabble 16 with up to 2 legs per game (distinct players), NBA+NHL only.
"""
import json, math, os, sys
from collections import defaultdict
from datetime import datetime

R = "/workspace/master-betting/research/claude_architect/reports"
OUT = os.path.join(R, "CLA-713_scripts")
sys.path.insert(0, OUT)
from cla713_live_gate_v2 import leg_gate, ticket_gate, leg_family  # noqa: E402

HOLDOUT_START = "2026-12-27"
SPLIT = "2026-12-15"   # chronological halves: <= SPLIT vs > SPLIT


def ts(s):
    return datetime.strptime(s[:19].replace(" ", "T"), "%Y-%m-%dT%H:%M:%S").timestamp()


def tight(a, b):
    return a is not None and b is not None and b >= 0.30 and (a - b) <= 0.0501 and 0.0 < a < 1.0


def st(rows, pk="p", yk="y", gk="g"):
    """n, games, hit%, mean p, gap pp, game-clustered z, Brier."""
    n = len(rows)
    if n == 0:
        return {"n": 0}
    e = [r[yk] - r[pk] for r in rows]
    cl = defaultdict(float)
    for r, x in zip(rows, e):
        cl[r[gk]] += x
    v = sum(x * x for x in cl.values())
    z = (sum(e) / math.sqrt(v)) if v > 0 else None
    return {"n": n, "g": len(cl), "hit": round(100 * sum(r[yk] for r in rows) / n, 2),
            "p": round(100 * sum(r[pk] for r in rows) / n, 2), "gap": round(100 * sum(e) / n, 2),
            "z": (round(z, 2) if z is not None else None),
            "brier": round(sum(x * x for x in e) / n, 4)}


def date_t(vals):
    """t over per-date mean values."""
    k = len(vals)
    if k < 2:
        return None
    m = sum(vals) / k
    sd = math.sqrt(sum((x - m) ** 2 for x in vals) / (k - 1))
    return round(m / sd * math.sqrt(k), 2) if sd > 0 else None


res = {}

# ---------------- load tracker quotes ----------------
quotes = defaultdict(list)
with open(os.path.join(R, "CLA-638_scripts/q_slim.jsonl")) as f:
    for line in f:
        q = json.loads(line)
        if q.get("a") is None or q.get("tip") is None:
            continue
        if q["tip"][:10] >= HOLDOUT_START:
            continue
        q["_t"] = ts(q["t"])
        quotes[q["l"]].append(q)
for qs in quotes.values():
    qs.sort(key=lambda q: q["_t"])


def last_before(qs, cutoff, need_tight=False):
    best = None
    for q in qs:
        if q["_t"] <= cutoff:
            if (not need_tight) or tight(q["a"], q.get("b")):
                best = q
        else:
            break
    return best


# ---------------- A: placed-ticket replay ----------------
placed = []
with open(os.path.join(R, "CLA-453_scripts/legs453.jsonl")) as f:
    for line in f:
        r = json.loads(line)
        if r["d"] >= HOLDOUT_START or not r.get("ts") or len(r["ts"]) < 19:
            continue
        placed.append(r)

leg_rows = []
miss_tracker = 0
for r in placed:
    tk, sd = r["tk"], r["sd"]
    series = tk.split("-")[0]
    proxy = "PROT" in series
    key = (tk.replace(series, series.replace("PROT", ""), 1) if proxy else tk) + ":" + sd
    qs = quotes.get(key)
    tp = ts(r["ts"])
    tip = ts(qs[0]["tip"]) if qs else None
    lead = round((tip - tp) / 60) if tip else None
    qP = last_before(qs, tp, need_tight=True) if qs else None
    qS = last_before(qs, tp - 90 * 60, need_tight=True) if qs else None
    qPa = last_before(qs, tp) if qs else None        # any quote, for label/age
    qSa = last_before(qs, tp - 90 * 60) if qs else None
    if not qs:
        miss_tracker += 1
    mid_trk_P = (qP["a"] + qP["b"]) / 2 if qP else None
    mid_trk_S = (qS["a"] + qS["b"]) / 2 if qS else None
    steam_trk = (round(100 * (mid_trk_P - mid_trk_S)) if (mid_trk_P is not None and mid_trk_S is not None) else None)
    age = round((tp - qPa["_t"]) / 60) if qPa else None
    # screen mid for the gate: tracker tight mid 90 min before placement; submit book = fill row
    leg = dict(ticker=tk, side=sd, ask=r.get("a"), bid=r.get("b"), mid_screen=mid_trk_S,
               inj_screen=(qSa or {}).get("inj"), inj_submit=(qPa or {}).get("inj"))
    if r.get("sport") == "ncaab":
        leg["sport"] = "ncaab"
    g = leg_gate(leg, floor=0.80, now_minus_tip_min=(-lead if lead is not None else None),
                 quote_age_min=None, apply_standing=False)
    g.update({"y": r["y"], "d": r["d"], "ticket": r["ticket"], "tag": r.get("tag"), "cls": r["cls"],
              "sport_raw": r.get("sport"), "lead_min": lead, "tracker_proxy": proxy,
              "tracker_found": bool(qs), "steam_trk_c": steam_trk, "trk_age_min": age,
              "stake": r.get("stake"), "qc": r.get("qc"), "ts": r["ts"][:19]})
    leg_rows.append(g)

res["A_counts"] = {"ticket_legs": len(leg_rows), "tickets": len({x["ticket"] for x in leg_rows}),
                   "tracker_missing": miss_tracker,
                   "with_steam": sum(1 for x in leg_rows if x["steam_c"] is not None)}


def uniq_wave(rows):
    seen, out = set(), []
    for x in rows:
        k = (x["leg"], x["ts"][:16])
        if k in seen:
            continue
        seen.add(k)
        out.append(x)
    return out


ul = [dict(x, p=x["p_use"], g=x["game"]) for x in uniq_wave(leg_rows) if x["p_use"] is not None]
res["A_unique_wave_legs"] = len(ul)


def steam_class(c):
    if c is None:
        return "NO_SCREEN"
    if c <= -4:
        return "DN4"
    if c <= -2:
        return "DN2_3"
    if c >= 2:
        return "UP2"
    return "FLAT"


A = {}
for key, fn in [
    ("steam", lambda x: steam_class(x["steam_c"])),
    ("phase", lambda x: "IN_PLAY" if (x["lead_min"] is not None and x["lead_min"] <= 0) else ("UNKNOWN" if x["lead_min"] is None else "PREGAME")),
    ("news", lambda x: "CHANGED" if "G5_NEWS_CHANGED" in x["flags"] else ("NO_LABEL" if "G5" not in x["gates_evaluated"] else "SAME")),
    ("width", lambda x: ("HIGH_BAND_WIDE" if "G3_HIGH_BAND_WIDE" in x["flags"] else
                         "WIDE_5_8" if "G3_WIDE_5_8C_PRICE_AT_MID" in x["flags"] else
                         "OVER_8_OR_EMPTY" if ("G3_WIDE_OVER_8C" in x["flags"] or "G3_EMPTY_BOOK" in x["flags"]) else "TIGHT")),
    ("floor", lambda x: "FLOOR_FAIL" if "FLOOR_FAIL_AT_SUBMIT_MID" in x["flags"] else "FLOOR_OK"),
    ("cls", lambda x: x["cls"]),
]:
    cells = defaultdict(list)
    for x in ul:
        cells[fn(x)].append(x)
    A[key] = {k: {"all": st(v), "h1": st([x for x in v if x["d"] <= SPLIT]),
                  "h2": st([x for x in v if x["d"] > SPLIT])} for k, v in sorted(cells.items())}
# pregame, standing-rule-legal families only (what the gate would see today)
legal = [x for x in ul if x["cls"] in ("PROT_FLOOR_YES", "MONEYLINE_YES", "ALT_SPREAD_NO", "TAIL_TOTAL_NO")
         and x["sport_raw"] != "ncaab" and x["lead_min"] is not None and x["lead_min"] > 0]
cells = defaultdict(list)
for x in legal:
    cells[(x["cls"], steam_class(x["steam_c"]))].append(x)
A["legal_pregame_by_cls_steam"] = {"|".join(k): st(v) for k, v in sorted(cells.items())}
cells = defaultdict(list)
for x in legal:
    cells[x["action"]].append(x)
A["legal_pregame_by_action"] = {k: st(v) for k, v in sorted(cells.items())}
A["legal_pregame_all"] = st(legal)
res["A"] = A

# ---------------- B: ticket level ----------------
tickets = defaultdict(list)
for x in leg_rows:
    tickets[x["ticket"]].append(x)
B_rows = []
for tid, legs in tickets.items():
    ok = all(l["p_use"] is not None and l["ask"] for l in legs)
    t = ticket_gate(legs, stake_dollars=sum(l["stake"] or 0 for l in legs[:1]), label=legs[0]["tag"],
                    max_legs_per_game=None)
    won = int(all(l["y"] == 1 for l in legs))
    mkt_flags = set()
    for l in legs:
        for fl in l["flags"]:
            if fl.startswith(("G2_STEAM_AGAINST", "G4_", "G5_NEWS", "G3_HIGH", "G3_WIDE_OVER", "G3_EMPTY", "G3_NO_TWO", "FLOOR_FAIL")):
                mkt_flags.add(fl.split("_UNSETTLED")[0])
    st7 = []
    for l in legs:
        from cla713_live_gate_v2 import standing_flags
        st7 += standing_flags(l["family"], "excluded" if l["sport_raw"] == "ncaab" else l["sport"],
                              tail_cert=True, line=1e9, series=l["series"])
    B_rows.append({"ticket": tid, "d": legs[0]["d"], "tag": legs[0]["tag"], "n_legs": len(legs), "won": won,
                   "p_honest": t["p_honest"], "p_screen": t["p_screen"], "posted": t["posted_multiplier"],
                   "action_mkt": t["action"], "mkt_flags": sorted(mkt_flags),
                   "standing_now": sorted(set(st7)), "n_miss": sum(1 for l in legs if l["y"] == 0)})


def tsum(rows):
    rows = [r for r in rows if r["p_honest"] is not None]
    if not rows:
        return {"n": 0}
    ew = sum(r["p_honest"] for r in rows)
    w = sum(r["won"] for r in rows)
    var = sum(r["p_honest"] * (1 - r["p_honest"]) for r in rows)
    return {"n": len(rows), "wins": w, "exp_wins": round(ew, 2),
            "z": (round((w - ew) / math.sqrt(var), 2) if var > 0 else None),
            "mean_legs": round(sum(r["n_legs"] for r in rows) / len(rows), 1),
            "mean_miss": round(sum(r["n_miss"] for r in rows) / len(rows), 2)}


B = {"all": tsum(B_rows),
     "mkt_clean": tsum([r for r in B_rows if not r["mkt_flags"]]),
     "mkt_flagged": tsum([r for r in B_rows if r["mkt_flags"]]),
     "standing_legal_now": tsum([r for r in B_rows if not r["standing_now"]]),
     "standing_illegal_now": tsum([r for r in B_rows if r["standing_now"]])}
flagc = defaultdict(int)
for r in B_rows:
    for fl in r["mkt_flags"]:
        flagc[fl] += 1
B["flag_ticket_counts"] = dict(sorted(flagc.items()))
stc = defaultdict(int)
for r in B_rows:
    for fl in r["standing_now"]:
        stc[fl] += 1
B["standing_ticket_counts"] = dict(sorted(stc.items()))
ov = [r["p_screen"] / r["p_honest"] for r in B_rows if r["p_honest"] and r["p_screen"]]
ov.sort()
B["screen_overstatement_quantiles"] = {q: round(ov[int(q * (len(ov) - 1))], 4) for q in (0.5, 0.9, 0.99)} if ov else {}
res["B"] = B

# ---------------- legs667 + dk_join ----------------
L = []
with open(os.path.join(R, "CLA-667_scripts/legs667.jsonl")) as f:
    for line in f:
        r = json.loads(line)
        if r["d"] < HOLDOUT_START:
            L.append(r)
dk = {}
with open(os.path.join(R, "CLA-638_scripts/dk_join.jsonl")) as f:
    for line in f:
        r = json.loads(line)
        dk[r["l"]] = r["dk"]

# ---------------- C: S667-1 look-ahead decay ----------------
C = {}
cells = defaultdict(list)
for r in L:
    if r["sp"] != "nba" or r.get("mP") is None or r["l"] not in dk:
        continue
    if not (0.85 <= r["mP"] <= 0.97):
        continue
    kal = "FOR" if r["s_L"] >= 0.0199 else ("AGAINST" if r["s_L"] <= -0.0199 else "FLAT")
    d = dk[r["l"]]
    agree = ("BOTH_FOR" if (kal == "FOR" and d == "FOR") else
             "OTHER")
    ld = r["ldP"]
    lb = "ld<=30" if ld <= 30 else ("ld30-120" if ld <= 120 else "ld>120")
    row = dict(r, p=r["mP"])
    cells[(agree, lb)].append(row)
    cells[(agree, "h1" if r["d"] <= SPLIT else "h2")].append(row)
    cells[(agree, "all")].append(row)
C["cells"] = {"|".join(k): st(v) for k, v in sorted(cells.items())}
res["C"] = C

# ---------------- D: leg-family calibration + walk-forward ----------------
def fam667(r):
    se, sd = r["se"], r["sd"]
    if se.startswith("KXNBA"):
        return "NBA_PROP_" + sd.upper()
    if se.startswith("KXNHL"):
        return "NHL_PTS_" + sd.upper()
    return se.replace("KXNCAAMB", "NCAAB_") + "_" + sd.upper()


BANDS = [(0.85, 0.90), (0.90, 0.93), (0.93, 0.96), (0.96, 0.99)]


def band(p):
    for lo, hi in BANDS:
        if lo <= p < hi:
            return "%d-%d" % (round(lo * 100), round(hi * 100))
    return None


D_rows = []
for r in L:
    if r.get("mP") is None:
        continue
    b = band(r["mP"])
    if b is None:
        continue
    D_rows.append(dict(r, p=r["mP"], fam=fam667(r), band=b))
cells = defaultdict(list)
for x in D_rows:
    cells[(x["fam"], x["band"])].append(x)
D = {"cal": {"|".join(k): st(v) for k, v in sorted(cells.items())}}
# walk-forward shrunk offset per family x band, from the 6th date on, earlier dates only
dates = sorted({x["d"] for x in D_rows})
wf = defaultdict(lambda: defaultdict(list))
acc = defaultdict(lambda: [0.0, 0])
for i, d in enumerate(dates):
    day = [x for x in D_rows if x["d"] == d]
    if i >= 5:
        for x in day:
            s, n = acc[(x["fam"], x["band"])]
            off = s / (n + 200)
            p2 = min(0.995, max(0.005, x["p"] + off))
            wf[x["fam"]][d].append((x["y"] - p2) ** 2 - (x["y"] - x["p"]) ** 2)
    for x in day:
        a = acc[(x["fam"], x["band"])]
        a[0] += x["y"] - x["p"]
        a[1] += 1
D["walkforward"] = {}
for fam, byd in sorted(wf.items()):
    allv = [v for vs in byd.values() for v in vs]
    D["walkforward"][fam] = {"test_legs": len(allv), "dates": len(byd),
                             "brier_change_per_leg": round(sum(allv) / len(allv), 6) if allv else None,
                             "t_dates": date_t([sum(v) / len(v) for v in byd.values()])}
res["D"] = D

# ---------------- E: quote age at a T-60 submit ----------------
E_cells = defaultdict(list)
for r in L:
    qs = quotes.get(r["l"])
    if not qs:
        continue
    tip = ts(qs[0]["tip"])
    sub = tip - 60 * 60
    q = last_before(qs, sub, need_tight=True)
    if q is None:
        continue
    m = (q["a"] + q["b"]) / 2
    if not (0.85 <= m <= 0.99):
        continue
    age = (sub - q["_t"]) / 60
    ab = "age<=15" if age <= 15 else ("age15-30" if age <= 30 else ("age30-60" if age <= 60 else ("age60-180" if age <= 180 else "age>180")))
    sp = "ncaab" if r["sp"] == "ncaab" else "nba_nhl"
    E_cells[(sp, ab)].append(dict(r, p=m))
res["E"] = {"|".join(k): st(v) for k, v in sorted(E_cells.items())}

# ---------------- F: Dabble 16, up to 2 legs per game (distinct players) ----------------
def entity(l):
    p = l.split(":")[0].split("-")
    return p[2] if len(p) > 2 else p[1]


def build(cands, pk, cap):
    cands = sorted(cands, key=lambda x: -x[pk])
    out, gc, ents = [], defaultdict(int), set()
    for x in cands:
        e = (x["g"], entity(x["l"]))
        if gc[x["g"]] >= cap or e in ents:
            continue
        out.append(x)
        gc[x["g"]] += 1
        ents.add(e)
        if len(out) == 16:
            break
    return out if len(out) == 16 else None


F = {}
for cap in (1, 2):
    slates = []
    for d in sorted({r["d"] for r in L}):
        day = [r for r in L if r["d"] == d and r["sp"] in ("nba", "nhl")]
        stat = build([r for r in day if 0.80 <= r["mD"] <= 0.97], "mD", cap)
        gate = build([r for r in day if r.get("mP") is not None and 0.80 <= r["mP"] <= 0.97
                      and r["s_L"] > -0.015 and (r.get("injD") or "") == (r.get("injP") or "")], "mP", cap)
        if stat is None or gate is None:
            continue
        hs, hg = sum(x["y"] for x in stat), sum(x["y"] for x in gate)
        # same-game pair miss correlation inside the gate slip
        pairs = defaultdict(list)
        for x in gate:
            pairs[x["g"]].append(x["y"])
        slates.append({"d": d, "static_hits": hs, "gate_hits": hg,
                       "static_exp": round(sum(x["mD"] for x in stat), 2),
                       "gate_exp": round(sum(x["mP"] for x in gate), 2),
                       "static_perfect": int(hs == 16), "gate_perfect": int(hg == 16),
                       "same_game_pairs": sum(1 for v in pairs.values() if len(v) == 2),
                       "both_miss_pairs": sum(1 for v in pairs.values() if len(v) == 2 and sum(v) == 0),
                       "one_miss_pairs": sum(1 for v in pairs.values() if len(v) == 2 and sum(v) == 1)})
    diffs = [s["gate_hits"] - s["static_hits"] for s in slates]
    F["cap%d" % cap] = {"slates": len(slates),
                        "static_hits": round(sum(s["static_hits"] for s in slates) / max(1, len(slates)), 2),
                        "gate_hits": round(sum(s["gate_hits"] for s in slates) / max(1, len(slates)), 2),
                        "static_exp": round(sum(s["static_exp"] for s in slates) / max(1, len(slates)), 2),
                        "gate_exp": round(sum(s["gate_exp"] for s in slates) / max(1, len(slates)), 2),
                        "paired_t": date_t(diffs) if diffs and any(diffs) else None,
                        "perfect_static": sum(s["static_perfect"] for s in slates),
                        "perfect_gate": sum(s["gate_perfect"] for s in slates),
                        "slate_rows": slates}
res["F"] = F

with open(os.path.join(OUT, "results713.json"), "w") as f:
    json.dump(res, f, indent=1)
with open(os.path.join(OUT, "shadow_cla713_placed_legs.jsonl"), "w") as f:
    for x in leg_rows:
        f.write(json.dumps(x) + "\n")
with open(os.path.join(OUT, "shadow_cla713_tickets.jsonl"), "w") as f:
    for x in B_rows:
        f.write(json.dumps(x) + "\n")
print(json.dumps({"A_counts": res["A_counts"], "A_unique": res["A_unique_wave_legs"], "B_all": B["all"]}))
