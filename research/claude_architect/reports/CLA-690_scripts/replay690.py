#!/usr/bin/env python3
"""CLA-690: walk-forward replay of the CLA-661 X-news hold gate with a proxy news-tier channel.

Proxy channel: ESPN NBA status events (CLA-114 ev.jsonl, stamp d = ESPN item time, true UTC).
A hypothetical news-tier X channel captures each event at d + L minutes. Legs: CLA-645 e645.jsonl
graded Kalshi tracker legs (Dec 3-26 2026, last pre-tip quote t1, mid m1). e645 clock + 28,800 s
= true UTC (CLA-653 README). Read-only on inputs; writes JSON outputs to this folder only.
No result for any game on or after 2026-12-27 is read (e645 ends Dec 26; filter re-applied).
"""
import json, math, collections, re, sys

R = "/workspace/master-betting/research/claude_architect/reports/"
OUT = R + "CLA-690_scripts/"
SHIFT = 28800
TM = {"UTAH": "UTA", "GS": "GSW", "NY": "NYK", "SA": "SAS", "NO": "NOP", "WSH": "WAS"}
SUFFIX = {"JR", "SR", "II", "III", "IV"}


def letters(s):
    return re.sub(r"[^A-Z]", "", s.upper())


def name_keys(nm):
    toks = [t for t in nm.replace(".", " ").split() if letters(t) not in SUFFIX]
    if len(toks) < 2:
        return set()
    ini = letters(toks[0])[:1]
    return {ini + letters(toks[-1]), ini + letters("".join(toks[1:]))}


def seg_key(ticker):
    seg = ticker.split(":")[0].split("-")[2]
    return seg[:3], re.sub(r"[0-9]+$", "", seg[3:])


def load():
    legs = []
    for l in open(R + "CLA-645_scripts/e645.jsonl"):
        r = json.loads(l)
        if r["d"] > "2026-12-26":
            continue
        r["sd"] = r["l"].split(":")[1]
        r["m0"] = (r["a0"] + r["b0"]) / 2
        r["m1"] = (r["a1"] + r["b1"]) / 2
        r["u0"], r["u1"], r["utip"] = r["t0"] + SHIFT, r["t1"] + SHIFT, r["tip"] + SHIFT
        r["clean1"] = (r["a1"] - r["b1"]) <= 0.0501 and r["b1"] >= 0.30 and r["a1"] <= 0.99
        r["clean0"] = (r["a0"] - r["b0"]) <= 0.0501 and r["b0"] >= 0.30 and r["a0"] <= 0.99
        if r["s"] == "nba":
            r["team"], r["pkey"] = seg_key(r["l"])
        legs.append(r)
    ev = []
    for l in open(R + "CLA-114_scripts/ev.jsonl"):
        r = json.loads(l)
        if r.get("d") is None:
            continue
        to, fr = r.get("to") or "", r.get("fr") or ""
        r["out"] = ("Out" in to) and ("Out" not in fr)
        r["q"] = ("GTD" in to or "Day-To-Day" in to) and ("Out" not in to) and fr == "NL"
        r["tk"] = TM.get(r["t"], r["t"])
        r["keys"] = name_keys(r.get("nm") or "")
        ev.append(r)
    return legs, ev


def cse(res, games):
    """mean and game-clustered SE of residuals."""
    n = len(res)
    if n == 0:
        return None, None
    mu = sum(res) / n
    g = collections.defaultdict(float)
    for x, gg in zip(res, games):
        g[gg] += x - mu
    G = len(g)
    if G < 2:
        return mu, None
    v = sum(s * s for s in g.values()) * G / (G - 1)
    return mu, math.sqrt(v) / n


def cell(rows, pk="m1"):
    if not rows:
        return {"n": 0}
    y = [r["y"] for r in rows]; m = [r[pk] for r in rows]; g = [r["g"] for r in rows]
    mu, se = cse([a - b for a, b in zip(y, m)], g)
    return {"n": len(rows), "games": len(set(g)), "dates": len(set(r["d"] for r in rows)),
            "hit": round(100 * sum(y) / len(y), 2), "mid": round(100 * sum(m) / len(m), 2),
            "res_pp": round(100 * mu, 2), "se_pp": None if se is None else round(100 * se, 2),
            "t": None if not se else round(mu / se, 2),
            "brier": round(sum((b - a) ** 2 for a, b in zip(y, m)) / len(y), 5)}


def attach_events(legs, ev):
    by_g = collections.defaultdict(list)
    for e in ev:
        by_g[e["g"]].append(e)
    covered = set(by_g)
    for r in legs:
        r["covered"] = r["s"] == "nba" and r["g"] in covered
        r["rel"] = []
        if r["s"] != "nba":
            continue
        for e in by_g.get(r["g"], []):
            if not (e["out"] or e["q"]):
                continue
            own = r["pkey"] in e["keys"]
            if own:
                rel = "own"
            elif e["tk"] == r["team"]:
                if (e.get("b10") or 0) < 20:
                    continue
                rel = "teammate"
            else:
                if (e.get("b10") or 0) < 20:
                    continue
                rel = "opp"
            r["rel"].append({"rel": rel, "kind": "out" if e["out"] else "q", "d": e["d"],
                             "conf": (e.get("tseen") is not None and e["tseen"] - e["d"] <= 1800),
                             "age1": (r["u1"] - e["d"]) / 60.0, "age0": (r["u0"] - e["d"]) / 60.0,
                             "pre_tip": e["d"] <= r["utip"]})


def gate(r, L, W=20.0, kinds=("out",), rels=("own", "teammate"), stale=360.0, confirm=30.0, use_confirm=True):
    """CLA-661 9.3 rule evaluated at the leg's last pre-tip quote (placement proxy). Returns decision."""
    dec = "PASS"
    for e in r["rel"]:
        if e["rel"] not in rels or e["kind"] not in kinds:
            continue
        a = e["age1"]
        if a < 0 or a < L:          # news after the quote, or not yet captured by the channel
            continue
        if a > stale:
            continue
        if use_confirm and a > confirm and not e["conf"]:
            continue
        if a < W:
            return "HOLD"
    return dec


def panel(legs, lo=0.90, hi=1.0, sport="nba", side=None, covered=True, market=None):
    out = []
    for r in legs:
        if r["s"] != sport or not r["clean1"] or not (lo <= r["m1"] < hi):
            continue
        if side and r["sd"] != side:
            continue
        if market and r["mk"] != market:
            continue
        if covered and sport == "nba" and not r["covered"]:
            continue
        out.append(r)
    return out


def main():
    legs, ev = load()
    attach_events(legs, ev)
    res = {}
    # coverage
    res["coverage"] = {
        "legs_total": len(legs),
        "by_sport": dict(collections.Counter(r["s"] for r in legs)),
        "nba_covered_games": len(set(r["g"] for r in legs if r.get("covered"))),
        "nba_games": len(set(r["g"] for r in legs if r["s"] == "nba")),
        "events_out": sum(e["out"] for e in ev), "events_q": sum(e["q"] for e in ev),
        "own_matched_legs": sum(1 for r in legs if any(e["rel"] == "own" for e in r["rel"])),
    }
    classes = {
        "nba90_all": dict(lo=0.90),
        "nba90_yes_floor": dict(lo=0.90, side="yes"),
        "nba96_yes_floor": dict(lo=0.96, side="yes"),
        "nba90_no_ceiling": dict(lo=0.90, side="no"),
        "nba85_90": dict(lo=0.85, hi=0.90),
    }
    # A. accuracy by news age at the placement-proxy quote (lag-free; the gate's raw material)
    def age_bucket(r, rels, kinds=("out",)):
        ages = [e["age1"] for e in r["rel"] if e["rel"] in rels and e["kind"] in kinds and e["pre_tip"]]
        if not ages:
            return "none"
        pos = [a for a in ages if a >= 0]
        if not pos:
            return "after_quote"
        a = min(pos)
        for lo_, hi_, nm in ((0, 5, "0-5"), (5, 10, "5-10"), (10, 20, "10-20"), (20, 60, "20-60"), (60, 360, "60-360")):
            if lo_ <= a < hi_:
                return nm
        return "360+"
    A = {}
    for cn, kw in classes.items():
        P = panel(legs, **kw)
        for rels, tag in ((("own", "teammate"), "own_tm"), (("teammate",), "tm"), (("own",), "own"), (("opp",), "opp")):
            b = collections.defaultdict(list)
            for r in P:
                b[age_bucket(r, rels)].append(r)
            A[cn + ":" + tag] = {k: cell(v) for k, v in sorted(b.items())}
    res["A_age_buckets"] = A
    # A2 chronological halves for 0-20 news on 90%+
    P = panel(legs, lo=0.90)
    halves = {}
    for h, f in (("H1_dec03_13", lambda d: d <= "2026-12-13"), ("H2_dec14_26", lambda d: d > "2026-12-13")):
        rows = [r for r in P if f(r["d"])]
        b = collections.defaultdict(list)
        for r in rows:
            b[age_bucket(r, ("own", "teammate"))].append(r)
        halves[h] = {k: cell(v) for k, v in sorted(b.items())}
    res["A2_halves_90"] = halves
    # B. gate replay by channel lag
    lags = [0, 1, 5, 8, 15, 20, 30, 60, 180, 360, 4848]
    B = {}
    for cn, kw in classes.items():
        P = panel(legs, **kw)
        base = cell(P)
        rowsB = {"baseline": base}
        for L in lags:
            held = [r for r in P if gate(r, L) == "HOLD"]
            kept = [r for r in P if gate(r, L) != "HOLD"]
            rowsB["L%d" % L] = {"held": cell(held), "kept": cell(kept),
                                "d_hit_kept_pp": None if not kept else round(cell(kept)["hit"] - base["hit"], 3),
                                "d_brier_kept": None if not kept else round(cell(kept)["brier"] - base["brier"], 6)}
        # variant: also hold on questionable (GTD) news, no confirm requirement, 60-min window
        for L in (0, 8, 15):
            held = [r for r in P if gate(r, L, W=60, kinds=("out", "q"), use_confirm=False) == "HOLD"]
            rowsB["wide_L%d_W60_q" % L] = {"held": cell(held)}
        B[cn] = rowsB
    res["B_gate_by_lag"] = B
    # C. walk-forward choice of hold window W at a perfect channel (L=0)
    Ws = [0, 5, 10, 20, 30, 60, 120, 360]
    P = panel(legs, lo=0.90)
    dates = sorted(set(r["d"] for r in P))
    wf = []
    for t in dates:
        if t < "2026-12-10":
            continue
        tr = [r for r in P if r["d"] < t]; te = [r for r in P if r["d"] == t]
        best_W, best_t = 0, None
        for W in Ws[1:]:
            held = [r for r in tr if gate(r, 0, W=W) == "HOLD"]
            c = cell(held)
            if c["n"] >= 20 and c.get("t") is not None and c["t"] <= -2.0:
                if best_t is None or c["t"] < best_t:
                    best_W, best_t = W, c["t"]
        kept = [r for r in te if best_W == 0 or gate(r, 0, W=best_W) != "HOLD"]
        bm = sum((r["m1"] - r["y"]) ** 2 for r in te)
        bk = sum((r["m1"] - r["y"]) ** 2 for r in kept)
        wf.append({"date": t, "W": best_W, "train_t": best_t, "n_test": len(te), "n_kept": len(kept),
                   "hit_all": round(sum(r["y"] for r in te) / len(te), 4),
                   "hit_kept": round(sum(r["y"] for r in kept) / len(kept), 4) if kept else None,
                   "brier_all": round(bm / len(te), 5), "brier_kept": round(bk / len(kept), 5) if kept else None})
    res["C_wf_window"] = wf
    # train-side table of W at full sample (for reporting what WF could pick from)
    res["C_full_sample_W"] = {str(W): cell([r for r in P if gate(r, 0, W=W) == "HOLD"]) for W in Ws[1:]}
    # D. re-quote diff-in-diff: Brier(m0) vs Brier(m1) on legs with own/teammate Out between t0 and t1
    D = {}
    for cn, side in (("nba90_all", None), ("nba90_yes", "yes"), ("nba90_no", "no")):
        rows = [r for r in legs if r["s"] == "nba" and r["covered"] and r["clean0"] and r["clean1"] and r["m0"] >= 0.90
                and (side is None or r["sd"] == side)]
        def between(r):
            return any(e["rel"] in ("own", "teammate") and e["kind"] == "out" and e["age0"] < 0 <= e["age1"] for e in r["rel"])
        nb = [r for r in rows if between(r)]; nn = [r for r in rows if not between(r)]
        def bb(rs, k):
            return round(sum((r[k] - r["y"]) ** 2 for r in rs) / len(rs), 5) if rs else None
        D[cn] = {"news_between": {"n": len(nb), "games": len(set(r["g"] for r in nb)), "hit": round(100 * sum(r["y"] for r in nb) / max(1, len(nb)), 2),
                                  "m0": round(100 * sum(r["m0"] for r in nb) / max(1, len(nb)), 2), "m1": round(100 * sum(r["m1"] for r in nb) / max(1, len(nb)), 2),
                                  "brier_m0": bb(nb, "m0"), "brier_m1": bb(nb, "m1")},
                 "no_news": {"n": len(nn), "hit": round(100 * sum(r["y"] for r in nn) / max(1, len(nn)), 2),
                             "m0": round(100 * sum(r["m0"] for r in nn) / max(1, len(nn)), 2), "m1": round(100 * sum(r["m1"] for r in nn) / max(1, len(nn)), 2),
                             "brier_m0": bb(nn, "m0"), "brier_m1": bb(nn, "m1")}}
    res["D_requote_did"] = D
    # E. Dabble 16 replay: per NBA date, top 16 clean 90%+ legs by m1, one per player, two per game
    def pick16(rows, excl):
        rows = sorted(rows, key=lambda r: (-r["m1"], r["l"]))
        seenp, seeng, out = set(), collections.Counter(), []
        for r in rows:
            if r["l"] in excl:
                continue
            pk = r["team"] + r["pkey"]
            if pk in seenp or seeng[r["g"]] >= 2:
                continue
            out.append(r); seenp.add(pk); seeng[r["g"]] += 1
            if len(out) == 16:
                break
        return out
    E = []
    Pd = panel(legs, lo=0.90, covered=False)
    for t in sorted(set(r["d"] for r in Pd)):
        rows = [r for r in Pd if r["d"] == t]
        s0 = pick16(rows, set())
        excl = {r["l"] for r in rows if gate(r, 1) == "HOLD"}
        s1 = pick16(rows, excl)
        if len(s0) < 16:
            continue
        E.append({"date": t, "held_in_pool": len(excl), "swapped": len({r["l"] for r in s0} - {r["l"] for r in s1}),
                  "hits_base": sum(r["y"] for r in s0), "hits_gate": sum(r["y"] for r in s1),
                  "exp_base": round(sum(r["m1"] for r in s0), 2), "exp_gate": round(sum(r["m1"] for r in s1), 2),
                  "n_gate": len(s1)})
    res["E_dabble16"] = E
    # F. non-NBA booster/NHL coverage: the proxy channel has no events, so the gate is NOT_EVALUATED
    F = {}
    for sp, mk, side in (("ncaab", "total", "no"), ("ncaab", "spread", "no"), ("ncaab", "total", "yes"), ("nhl", "player_points", "no")):
        F["%s_%s_%s_90" % (sp, mk, side)] = cell(panel(legs, lo=0.90, sport=sp, side=side, market=mk, covered=False))
    res["F_non_nba_baseline"] = F
    json.dump(res, open(OUT + "replay690_out.json", "w"), indent=1)
    print(json.dumps(res["coverage"]))


if __name__ == "__main__":
    main()
