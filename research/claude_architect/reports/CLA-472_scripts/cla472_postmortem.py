#!/usr/bin/env python3
"""CLA-472 failure-mode and post-mortem review: D. Picks-site features.

Research only. Reads JSONL extracts written by earlier CLA briefs (no database,
no parquet, no network, no Dec 27+ results). Writes result JSON files beside
this script. Run from anywhere:

    python3 cla472_postmortem.py

Inputs (all read-only):
  CLA-453_scripts/legs453.jsonl      placed ticket-legs Dec 3-26 with placement bid/ask
  CLA-441_scripts/tk441.jsonl        ticket headers (stake, contracts = payout if won)
  CLA-193_scripts/placed_lights*.jsonl  as-of L5/L10/L20 hits for placed NBA props
  CLA-283_scripts/cards_v2.jsonl     tracked (offered) legs as pick cards, Dec 3-27
  CLA-088_scripts/legs_all.jsonl     graded Dabble slip legs
  CLA-283_scripts/in_dabble.jsonl    Dabble NBA legs with as-of lights
"""
from __future__ import annotations

import json
import math
import os
import re
from collections import defaultdict

R = "/workspace/master-betting/research/claude_architect/reports"
OUT = os.path.join(R, "CLA-472_scripts")
SEAL = "2026-12-27"  # results for games on/after this date are sealed (holdout)
MONTH = {"NOV": 11, "DEC": 12}

# NBA/NFL prop families with a *PROT twin series (CLA-450 E2 list)
TWIN = {
    "nba": {"PTS", "REB", "AST", "3PT", "PRA", "STL", "BLK", "STOCK", "2D", "3D"},
    "nfl": {"PASSYDS", "PASSTDS", "PASSINT", "REC", "RECYDS", "RSHYDS", "RRYDS", "TD"},
}
CORE6 = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb", "cbb"}


def rj(path):
    with open(path) as fh:
        return [json.loads(x) for x in fh if x.strip()]


def tok_date(tok):
    """'26DEC21' -> '2026-12-21' (None if unparseable)."""
    m = re.match(r"^(\d\d)([A-Z]{3})(\d\d)", tok or "")
    if not m or m.group(2) not in MONTH:
        return None
    return "20%s-%02d-%s" % (m.group(1), MONTH[m.group(2)], m.group(3))


def fee(p):
    return 0.07 * p * (1 - p)


def max_ask_c(card_p):
    """Worst acceptable taker price in cents: largest P with P/100 + fee <= card_p."""
    best = None
    for c in range(1, 100):
        p = c / 100
        if p + fee(p) <= card_p + 1e-12:
            best = c
    return best


def family(series, sport):
    f = re.sub(r"^KX(NBA|NFL|NHL|NCAAF|NCAAMB|NCAAB|MLB)", "", series)
    return f.replace("PROT", "")


# ---------------------------------------------------------------- leg prep
def prep_legs():
    L = rj(os.path.join(R, "CLA-453_scripts/legs453.jsonl"))
    lights = {}
    for f in ("placed_lights.jsonl", "placed_lights_dec26.jsonl"):
        for r in rj(os.path.join(R, "CLA-193_scripts", f)):
            lights[(r["k"], r["d"])] = r
    out = []
    for r in L:
        gd = tok_date(r.get("dt"))
        if gd is None or gd >= SEAL or r["d"] >= SEAL:
            continue  # sealed holdout guard
        if r["sport"] not in CORE6:
            continue
        a, b = r.get("a"), r.get("b")
        w = r.get("w")
        tight = a is not None and b is not None and b > 0 and w is not None and w <= 4
        anchor = None
        src = None
        if tight:
            anchor, src = (a + b) / 2, "mid"
        elif a is not None:
            anchor, src = a - 0.01, "ask_minus_1c"
        card = None
        if anchor is not None:
            card = anchor - 0.06 if (r["cls"] == "PROT_FLOOR_YES" and anchor < 0.96) else anchor
        model = r.get("mp") if r.get("mp") is not None else (r.get("cp") if r.get("cp") is not None else r.get("p_engine"))
        se = r["tk"].split("-")[0]
        fam = family(se, r["sport"])
        lt = lights.get((r["tk"] + "|" + r["sd"], r["d"]))
        light = None
        if lt and lt.get("n10", 0) == 10 and lt.get("n20", 0) >= 10:
            if lt["h5"] == 5 and lt["h10"] == 10 and lt["h20"] / lt["n20"] >= 0.95:
                light = "green"
            elif lt["h10"] <= 8 or lt["h5"] <= 3:
                light = "red"
            else:
                light = "yellow"
        mx = max_ask_c(card) if card is not None else None
        ask_c = round(a * 100) if a is not None else None
        grade = None
        if model is not None and anchor is not None:
            e = model - anchor
            grade = "A" if e >= 0.05 else "B" if e >= 0.02 else "C" if e >= 0 else "D" if e >= -0.02 else "F"
        sport = "ncaab" if r["sport"] == "cbb" else r["sport"]
        out.append({
            "ticket": r["ticket"], "tag": r["tag"], "d": r["d"], "gd": gd, "sport": sport,
            "cls": r["cls"], "tk": r["tk"], "sd": r["sd"], "se": se, "fam": fam,
            "game": r["game"], "y": r["y"], "a": a, "b": b, "w": w, "qc": r.get("qc"),
            "anchor": anchor, "src": src, "card": card, "model": model, "grade": grade,
            "light": light, "max_ask_c": mx, "ask_c": ask_c,
            "over_worst_c": (ask_c - mx) if (ask_c is not None and mx is not None) else None,
            "twin": r["cls"] == "STD_PROP_YES" and fam in TWIN.get(sport, set()),
            "stake": r.get("stake"), "contracts": r.get("contracts"),
        })
    return out


# ---------------------------------------------------------------- helpers
def cell(rows, ref="a"):
    rows = [x for x in rows if x.get(ref) is not None and x["y"] is not None]
    n = len(rows)
    if n == 0:
        return {"n": 0}
    res = [x["y"] - x[ref] for x in rows]
    d = sum(res) / n
    G = defaultdict(float)
    for x, e in zip(rows, res):
        G[x["game"]] += e
    s = math.sqrt(sum(v * v for v in G.values()))
    z = d / (s / n) if s > 0 else None
    return {
        "n": n, "games": len(G), "hit": round(sum(x["y"] for x in rows) / n, 4),
        "ref": round(sum(x[ref] for x in rows) / n, 4), "d_pp": round(100 * d, 2),
        "z": round(z, 2) if z is not None else None,
        "brier": round(sum((x["y"] - x[ref]) ** 2 for x in rows) / n, 5),
        "misses": sum(1 for x in rows if x["y"] == 0),
    }


def uniq(rows):
    g = defaultdict(list)
    for x in rows:
        g[(x["tk"], x["sd"])].append(x)
    out = []
    for k, v in g.items():
        u = dict(v[0])
        asks = [x["a"] for x in v if x["a"] is not None]
        u["a"] = sum(asks) / len(asks) if asks else None
        u["reuse"] = len(v)
        out.append(u)
    return out


def logC(n, k):
    if k < 0 or k > n:
        return float("-inf")
    return math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)


def periods(rows):
    return {
        "early_le_dec15": [x for x in rows if x["gd"] <= "2026-12-15"],
        "late_dec16_25": [x for x in rows if "2026-12-16" <= x["gd"] <= "2026-12-25"],
        "dec26_holdout": [x for x in rows if x["gd"] == "2026-12-26"],
    }


# ---------------------------------------------------------------- rules
def base_fixed(x):
    """Rules already adopted (CLA-450/452/457): PROT YES <96c, NCAAB, unprotected YES with twin."""
    return (x["cls"] == "PROT_FLOOR_YES" and x["a"] is not None and x["a"] < 0.96) or x["sport"] == "ncaab" or x["twin"]


RULES = {
    # 9. pick card: edge/grade and risk flags
    "F9a_grade_A_model5pp_over": lambda x: x["grade"] == "A",
    "F9b_grade_DF_model_under": lambda x: x["grade"] in ("D", "F"),
    "F9c_flag_ask_only_no_bid": lambda x: x["a"] is not None and (x["b"] is None or x["b"] <= 0),
    "F9d_flag_wide_5c_plus": lambda x: x["w"] is not None and x["w"] >= 5,
    # 10. fair / worst acceptable price
    "F10a_ask_over_worst_4c": lambda x: x["over_worst_c"] is not None and x["over_worst_c"] >= 4,
    "F10b_ask_over_worst_2c": lambda x: x["over_worst_c"] is not None and x["over_worst_c"] >= 2,
    # 11. traffic light (NBA props only)
    "F11a_light_red": lambda x: x["light"] == "red",
    "F11b_light_not_green": lambda x: x["light"] in ("red", "yellow"),
    # 12. deep link / copy-bet: placement ticker should be the *PROT twin
    "F12_unprot_yes_with_twin": lambda x: x["twin"],
    # reference rules
    "REF_prot_yes_sub96": lambda x: x["cls"] == "PROT_FLOOR_YES" and x["a"] is not None and x["a"] < 0.96,
    "REF_ncaab": lambda x: x["sport"] == "ncaab",
    "REF_fixed_bundle": base_fixed,
}


def ticket_cf(legs, tickets_hdr, rule, incremental=False):
    """Drop flagged legs per ticket; count rescues vs hypergeometric null."""
    byt = defaultdict(list)
    for x in legs:
        byt[x["ticket"]].append(x)
    resc = 0
    null = 0.0
    emptied = 0
    hurt_win = 0
    flagged_tl = 0
    flagged_miss = 0
    flagged_hit = 0
    one_miss_to_clean = 0
    resc_list = []
    for t, v in byt.items():
        if incremental:
            v = [x for x in v if not base_fixed(x)]
        if not v:
            continue
        n = len(v)
        k = sum(1 for x in v if x["y"] == 0)
        f = [x for x in v if rule(x)]
        m = len(f)
        fm = sum(1 for x in f if x["y"] == 0)
        flagged_tl += m
        flagged_miss += fm
        flagged_hit += m - fm
        if k == 0:
            if m > 0:
                hurt_win += 1  # winner whose multiple would have shrunk
            continue
        if k >= 1 and fm == k:
            resc += 1
            rem = n - m
            if rem < 4:
                emptied += 1
            if k == 1:
                one_miss_to_clean += 1
            resc_list.append({"ticket": t, "n": n, "k": k, "m": m, "rem": rem, "d": v[0]["d"], "tag": v[0]["tag"]})
        if m >= k:
            null += math.exp(logC(m, k) - logC(n, k))
    return {
        "tickets": len(byt), "rescued": resc, "null_expected": round(null, 2),
        "ratio": round(resc / null, 2) if null > 0 else None,
        "rescued_emptied_lt4_legs": emptied, "winners_with_flagged_legs": hurt_win,
        "flagged_ticket_legs": flagged_tl, "flagged_misses": flagged_miss, "flagged_hits_passed": flagged_hit,
        "rescued_list": resc_list[:40],
    }


def main():
    legs = prep_legs()
    hdr = {t["ticket"]: t for t in rj(os.path.join(R, "CLA-441_scripts/tk441.jsonl"))}
    res = {}

    # P0 inventory
    byt = defaultdict(list)
    for x in legs:
        byt[x["ticket"]].append(x)
    res["p0_inventory"] = {
        "ticket_legs": len(legs), "tickets": len(byt),
        "slates": sorted({x["d"] for x in legs})[:1] + sorted({x["d"] for x in legs})[-1:],
        "max_game_date": max(x["gd"] for x in legs),
        "by_sport": dict(sorted(defaultdict(int, {s: sum(1 for x in legs if x["sport"] == s) for s in {x["sport"] for x in legs}}).items())),
        "by_cls": {c: sum(1 for x in legs if x["cls"] == c) for c in sorted({x["cls"] for x in legs})},
        "light_cov": {l: sum(1 for x in legs if x["light"] == l) for l in ("green", "yellow", "red", None)},
        "grade_cov": {g: sum(1 for x in legs if x["grade"] == g) for g in ("A", "B", "C", "D", "F", None)},
        "src": {s: sum(1 for x in legs if x["src"] == s) for s in ("mid", "ask_minus_1c", None)},
        "clean_tickets": sum(1 for v in byt.values() if all(x["y"] == 1 for x in v)),
        "le1_miss_tickets": sum(1 for v in byt.values() if sum(1 for x in v if x["y"] == 0) <= 1),
        "unique_legs": len(uniq(legs)),
    }

    # P1 leg-level two-sided cells per rule (unique legs, vs ask and vs mid/card anchor)
    U = uniq(legs)
    p1 = {}
    for name, rule in RULES.items():
        fl = [x for x in U if rule(x)]
        nf = [x for x in U if not rule(x)]
        row = {"flagged_vs_ask": cell(fl, "a"), "unflagged_vs_ask": cell(nf, "a"),
               "flagged_vs_card": cell(fl, "card")}
        for pn, pr in periods(fl).items():
            row[pn] = cell(pr, "a")
        row["flagged_ticket_leg_reuse_mean"] = round(sum(x["reuse"] for x in fl) / len(fl), 2) if fl else None
        p1[name] = row
    res["p1_rule_cells_unique"] = p1

    # P1b same rules within ask bands (matched comparison)
    bands = [(0.80, 0.90), (0.90, 0.96), (0.96, 1.0)]
    p1b = {}
    for name, rule in RULES.items():
        p1b[name] = {}
        for lo, hi in bands:
            inb = [x for x in U if x["a"] is not None and lo <= x["a"] < hi]
            p1b[name]["%d_%d" % (lo * 100, hi * 100)] = {
                "flagged": cell([x for x in inb if rule(x)], "a"),
                "unflagged": cell([x for x in inb if not rule(x)], "a")}
    res["p1b_rule_cells_by_band"] = p1b

    # P2 ticket counterfactuals (raw and incremental over the fixed bundle)
    res["p2_ticket_cf"] = {n: ticket_cf(legs, hdr, r) for n, r in RULES.items()}
    res["p2b_ticket_cf_incremental"] = {n: ticket_cf(legs, hdr, r, incremental=True)
                                        for n, r in RULES.items() if not n.startswith("REF")}

    # P3 light and grade on Protected floors specifically
    prot = [x for x in U if x["cls"] == "PROT_FLOOR_YES"]
    p3 = {}
    for l in ("green", "yellow", "red", None):
        for band, f in (("lt96", lambda x: x["a"] is not None and x["a"] < 0.96), ("ge96", lambda x: x["a"] is not None and x["a"] >= 0.96)):
            p3["light_%s|%s" % (l, band)] = cell([x for x in prot if x["light"] == l and f(x)], "a")
    for g in ("A", "B", "C", "D", "F", None):
        p3["grade_%s" % g] = cell([x for x in prot if x["grade"] == g], "a")
    res["p3_prot_floor_light_grade"] = p3

    # P4 anchor comparison for a devig/anchor selector (unique legs with tight mid and model)
    both = [x for x in U if x["src"] == "mid" and x["model"] is not None]
    p4 = {}
    for x in both:
        x["mid"] = x["anchor"]
        x["minmm"] = min(x["model"], x["anchor"])
        x["askm1"] = x["a"] - 0.01
    for pn, pr in [("all", both)] + list(periods(both).items()):
        p4[pn] = {ref: cell(pr, ref) for ref in ("a", "askm1", "mid", "model", "minmm", "card")}
    # paired Brier difference mid vs ask, game clustered
    def paired(rows, r1, r2):
        diffs = defaultdict(float)
        tot = 0.0
        for x in rows:
            dd = (x["y"] - x[r1]) ** 2 - (x["y"] - x[r2]) ** 2
            diffs[x["game"]] += dd
            tot += dd
        n = len(rows)
        se = math.sqrt(sum(v * v for v in diffs.values())) / n if n else None
        return {"n": n, "mean_diff": round(tot / n, 6) if n else None, "se": round(se, 6) if se else None,
                "t": round((tot / n) / se, 2) if se else None}
    p4["paired_brier_mid_minus_ask"] = paired(both, "mid", "a")
    p4["paired_brier_model_minus_mid"] = paired(both, "model", "mid")
    p4["paired_brier_minmm_minus_mid"] = paired(both, "minmm", "mid")
    res["p4_anchor_selector"] = p4

    # P5 ticket-level fair vs posted multiple (F10 at combo level)
    p5rows = []
    for t, v in byt.items():
        h = hdr.get(t)
        if not h or not h.get("stake") or h.get("contracts") is None:
            continue
        if any(x["card"] is None for x in v):
            continue
        pm = h["contracts"] / h["stake"]
        pc = math.prod(x["card"] for x in v)
        pa = math.prod(x["a"] for x in v)
        p5rows.append({"ticket": t, "d": v[0]["d"], "n": len(v), "posted_mult": round(pm, 2),
                       "fair_mult_card": round(1 / pc, 2), "ask_mult": round(1 / pa, 2),
                       "ev_ratio_card": round(pm * pc, 3), "p_clean_card": pc,
                       "clean": all(x["y"] == 1 for x in v), "misses": sum(1 for x in v if x["y"] == 0),
                       "exp_misses_card": round(sum(1 - x["card"] for x in v), 2)})
    bins = [(0, 0.01), (0.01, 0.05), (0.05, 0.2), (0.2, 1.01)]
    p5 = {"n_tickets": len(p5rows),
          "sum_p_clean_card": round(sum(r["p_clean_card"] for r in p5rows), 3),
          "clean_realized": sum(1 for r in p5rows if r["clean"]),
          "ev_ratio_median": sorted(r["ev_ratio_card"] for r in p5rows)[len(p5rows) // 2] if p5rows else None,
          "share_ev_ratio_lt_1": round(sum(1 for r in p5rows if r["ev_ratio_card"] < 1) / len(p5rows), 3) if p5rows else None,
          "sum_exp_misses_card": round(sum(r["exp_misses_card"] for r in p5rows), 1),
          "sum_misses": sum(r["misses"] for r in p5rows),
          "bins": {}}
    for lo, hi in bins:
        rr = [r for r in p5rows if lo <= r["p_clean_card"] < hi]
        p5["bins"]["%g_%g" % (lo, hi)] = {"n": len(rr), "exp_clean": round(sum(r["p_clean_card"] for r in rr), 3),
                                          "clean": sum(1 for r in rr if r["clean"]),
                                          "median_posted_mult": sorted(r["posted_mult"] for r in rr)[len(rr) // 2] if rr else None}
    res["p5_ticket_fair_vs_posted"] = p5
    with open(os.path.join(OUT, "p5_ticket_rows.jsonl"), "w") as fh:
        for r in sorted(p5rows, key=lambda r: r["d"]):
            fh.write(json.dumps(r) + "\n")

    # P6 offered universe (tracked cards, games <= Dec 26): two-sided light / grade cells + passed winners
    CV = [c for c in rj(os.path.join(R, "CLA-283_scripts/cards_v2.jsonl"))
          if c.get("result") is not None and c["slate"] < SEAL]
    for c in CV:
        c["y"] = c["result"]
        c["gd"] = tok_date(c["ticker"].split("-")[1]) or c["slate"]
    CV = [c for c in CV if c["gd"] < SEAL]
    placed_base = set()
    for x in legs:
        base = x["tk"].split("-")
        placed_base.add((base[0].replace("PROT", "") + "-" + "-".join(base[1:]), x["sd"]))
    for c in CV:
        c["placed"] = (c["ticker"], c["side"]) in placed_base
    p6 = {}
    yes = [c for c in CV if c["cls"] == "STD_YES" and c.get("anchor_p") is not None and c["quote_state"] == "tight"]
    for lo, hi in ((0.90, 0.96), (0.96, 1.0)):
        inb = [c for c in yes if lo <= c["anchor_p"] < hi]
        for l in ("green", "yellow", "red", None):
            p6["yes_%d_%d|light_%s" % (lo * 100, hi * 100, l)] = cell([c for c in inb if c["light"] == l], "anchor_p")
        for g in ("A", "B", "C", "D", "F"):
            p6["yes_%d_%d|grade_%s" % (lo * 100, hi * 100, g)] = cell([c for c in inb if c["grade"] == g], "anchor_p")
        p6["yes_%d_%d|placed" % (lo * 100, hi * 100)] = cell([c for c in inb if c["placed"]], "anchor_p")
        p6["yes_%d_%d|passed" % (lo * 100, hi * 100)] = cell([c for c in inb if not c["placed"]], "anchor_p")
    no = [c for c in CV if c["cls"] == "NO_CEIL" and c.get("anchor_p") is not None and c["quote_state"] == "tight" and c["anchor_p"] >= 0.90]
    for l in ("green", "yellow", "red", None):
        p6["no_90plus|light_%s" % l] = cell([c for c in no if c["light"] == l], "anchor_p")
    res["p6_offered_universe"] = p6

    # P6b passed A_SLOT winners per slate vs placed PROT<96 legs
    slates = sorted({c["gd"] for c in CV})
    p6b = []
    for s in slates:
        aslot = [c for c in yes if c["gd"] == s and c["anchor_p"] >= 0.96 and c["sport"] != "ncaab"]
        aslot_passed = [c for c in aslot if not c["placed"]]
        sub96 = [x for x in U if x["gd"] == s and x["cls"] == "PROT_FLOOR_YES" and x["a"] is not None and x["a"] < 0.96]
        if not aslot and not sub96:
            continue
        p6b.append({"slate": s, "aslot": len(aslot), "aslot_passed": len(aslot_passed),
                    "aslot_passed_hits": sum(c["y"] for c in aslot_passed),
                    "aslot_passed_players": len({c["unit"] for c in aslot_passed}),
                    "placed_prot_sub96": len(sub96), "placed_prot_sub96_hits": sum(x["y"] for x in sub96)})
    res["p6b_passed_aslot_vs_placed_sub96"] = p6b

    # P7 forward test: rules chosen on <= Dec 15, applied Dec 16-26 (flagged cell hit - ask)
    p7 = {}
    for name, rule in RULES.items():
        early = [x for x in U if rule(x) and x["gd"] <= "2026-12-15"]
        late = [x for x in U if rule(x) and x["gd"] >= "2026-12-16"]
        ce, cl = cell(early, "a"), cell(late, "a")
        p7[name] = {"train_le_dec15": ce, "forward_dec16_26": cl,
                    "sign_holds": (ce.get("d_pp") is not None and cl.get("d_pp") is not None and ce["d_pp"] * cl["d_pp"] > 0)}
    res["p7_forward"] = p7

    # P8 Dabble 16-leg slips with lights
    DL = rj(os.path.join(R, "CLA-283_scripts/in_dabble.jsonl"))
    dl = {}
    for r in DL:
        dl[(r["slate"], r["unit"], r["stat"], float(r["thr"]), r["side"])] = r
    DS = rj(os.path.join(R, "CLA-088_scripts/legs_all.jsonl"))
    slips = defaultdict(list)
    for r in DS:
        if r.get("size") != 16 or r.get("hit") is None:
            continue
        if r.get("lg") not in ("nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb", "cbb"):
            continue
        slips[r["slip"]].append(r)
    p8legs = []
    for s, v in slips.items():
        for r in v:
            unit = re.sub(r"[^a-z]", "", (r.get("player") or "").lower())
            key = (r["date"], unit, r["stat"], float(r["line"]) if r.get("line") is not None else None, r["side"])
            li = dl.get(key)
            light = None
            if li and li.get("n10", 0) == 10:
                rate = li["h10"] / 10
                light = "green" if rate >= 0.8 else "red" if rate <= 0.5 else "yellow"
            p8legs.append({"slip": s, "date": r["date"], "lg": r["lg"], "hit": r["hit"], "pf": r.get("pf"), "light": light,
                           "game": r.get("ev")})
    full16 = {s for s, v in slips.items() if len(v) == 16}
    p8 = {"slips_any": len(slips), "slips_with_16_graded": len(full16),
          "legs": len(p8legs), "light_cov": {l: sum(1 for x in p8legs if x["light"] == l) for l in ("green", "yellow", "red", None)}}
    for l in ("green", "yellow", "red", None):
        rows = [dict(x, y=x["hit"], a=x["pf"]) for x in p8legs if x["light"] == l and x["pf"] is not None]
        p8["light_%s_vs_pf" % l] = cell(rows, "a")
    dist = defaultdict(int)
    for s in full16:
        dist[sum(x["hit"] for x in slips[s])] += 1
    p8["hits_per_16_slip"] = dict(sorted(dist.items()))
    p8["exp_hits_per_16_slip_pf"] = round(sum(sum(x.get("pf") or 0 for x in slips[s]) for s in full16) / max(len(full16), 1), 2)
    p8["real_hits_per_16_slip"] = round(sum(sum(x["hit"] for x in slips[s]) for s in full16) / max(len(full16), 1), 2)
    # red-light swap counterfactual: replace each red leg by a leg hitting at the green-cell rate
    g = [x for x in p8legs if x["light"] == "green"]
    rd = [x for x in p8legs if x["light"] == "red"]
    if g and rd:
        gr = sum(x["hit"] for x in g) / len(g)
        p8["red_swap_expected_hit_gain_total"] = round(sum(gr - x["hit"] for x in rd), 2)
        p8["red_swap_slips_touched"] = len({x["slip"] for x in rd})
    res["p8_dabble"] = p8

    # P9 failure attribution: every ticket-leg miss by which picks-site flag (first match order)
    order = ["REF_ncaab", "REF_prot_yes_sub96", "F12_unprot_yes_with_twin", "F9d_flag_wide_5c_plus",
             "F9c_flag_ask_only_no_bid", "F11a_light_red", "F9a_grade_A_model5pp_over"]
    att = defaultdict(int)
    exc = defaultdict(float)
    for x in legs:
        lab = "none"
        for o in order:
            if RULES[o](x):
                lab = o
                break
        if x["y"] == 0:
            att[lab] += 1
        if x["a"] is not None:
            exc[lab] += (1 - x["y"]) - (1 - x["a"])  # realized minus expected misses at ask
    res["p9_miss_attribution"] = {"misses": dict(att), "excess_misses_vs_ask": {k: round(v, 1) for k, v in exc.items()},
                                  "total_misses": sum(att.values())}

    with open(os.path.join(OUT, "results.json"), "w") as fh:
        json.dump(res, fh, indent=1, default=str)
    with open(os.path.join(OUT, "legs472.jsonl"), "w") as fh:
        for x in legs:
            fh.write(json.dumps(x) + "\n")
    print(json.dumps(res["p0_inventory"], indent=1))


if __name__ == "__main__":
    main()
