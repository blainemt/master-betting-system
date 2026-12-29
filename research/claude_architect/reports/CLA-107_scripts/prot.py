"""CLA-107: Protected Picks tickets from JSON receipts (data/real_bets/*.json) plus long-ticket quote counts.
Read-only. Run: python3 -I prot.py <receipts|long>
"""
import json, glob, math, sys, collections, statistics as st

ROOT = "/workspace/master-betting/"
REP = ROOT + "research/claude_architect/reports/"
CORE = ("KXNBA", "KXNFL", "KXNHL", "KXNCAAMB", "KXNCAAF", "KXMLB")


def allin(p):
    return 1.0 / (p * (1 + 0.07 * (1 - p)))


def side_ask(l):
    for k in ("side_ask", "live_ask"):
        if l.get(k) is not None:
            return float(l[k])
    s = (l.get("side") or "").lower()
    k = "no_ask" if s == "no" else "yes_ask"
    if l.get(k) is not None:
        return float(l[k])
    if l.get("ask") is not None:
        return float(l["ask"])
    return None


def receipts():
    out = []
    for f in sorted(glob.glob(ROOT + "data/real_bets/2026-12-2[56]_*.json")):
        try:
            d = json.load(open(f))
        except Exception:
            continue
        if not isinstance(d, dict):
            continue
        legs = d.get("legs") or []
        if not legs or not isinstance(legs, list) or not isinstance(legs[0], dict):
            continue
        tick = [l.get("ticker") or l.get("market_ticker") or "" for l in legs]
        if not all(any(t.startswith(c) for c in CORE) for t in tick):
            continue
        asks = [side_ask(l) for l in legs]
        if any(a is None or a <= 0 for a in asks):
            continue
        P = d.get("yes_price") or d.get("fill_yes_price")
        if not P:
            continue
        P = float(P)
        n = len(legs)
        nprot = sum(1 for t in tick if "PROT-" in t or t.split("-")[0].endswith("PROT"))
        nyes = sum(1 for l in legs if (l.get("side") or "").lower() == "yes")
        A = 1.0
        for a in asks:
            A *= a
        games = collections.Counter((l.get("game") or (l.get("event_ticker") or "").split("-")[-1]) for l in legs)
        cq = d.get("chosen_quote") or {}
        att = d.get("rfq_attempts") or []
        ql = []
        for a in att:
            for x in a.get("quotes") or []:
                if x.get("yes_price"):
                    ql.append(round(float(x["yes_price"]), 4))
        bands = collections.Counter()
        for a in asks:
            bands["<80" if a < 0.8 else "80-85" if a < 0.85 else "85-90" if a < 0.9 else "90-95" if a < 0.95 else "95-98" if a <= 0.98 else ">98"] += 1
        out.append({"tag": d.get("tag"), "ts": d.get("ts_pt"), "n": n, "n_prot": nprot, "n_yes": nyes, "posted": 1 / A, "P": P, "allin": allin(P), "keep": A / P,
                    "maker": (cq.get("creator_id") or "")[:8], "n_games": len(games), "max_pg": max(games.values()), "live_legs": d.get("live_legs"), "quotes": sorted(ql),
                    "bands": dict(bands), "gm_ask": A ** (1.0 / n), "target": d.get("target_multiple"), "stake": d.get("requested_stake") or d.get("stake_target")})
    out.sort(key=lambda r: (r["ts"] or ""))
    print("Dec 25-26 core-sport receipts with full asks and a fill price:", len(out))
    for cls, f in (("ALL-*PROT YES tickets", lambda r: r["n_prot"] == r["n"]), ("other tickets", lambda r: r["n_prot"] != r["n"])):
        print("==", cls)
        for r in out:
            if not f(r):
                continue
            live = r["live_legs"]
            if isinstance(live, list):
                live = len(live)
            print("%-22s %s n %3d prot %3d yes %3d games %2d max/game %2d gm_ask %.3f posted %7.0f P %.4f allin %6.0f keep %.2f mk %-8s live %s quotes %s bands %s" % (
                r["tag"], (r["ts"] or "")[5:16], r["n"], r["n_prot"], r["n_yes"], r["n_games"], r["max_pg"], r["gm_ask"], r["posted"], r["P"], r["allin"], r["keep"], r["maker"] or "-", live, r["quotes"][:6], r["bands"]))
    json.dump(out, open(REP + "CLA-107_scripts/dec25_26_receipts.json", "w"), indent=1)


def long():
    rows = []
    for l in open(REP + "CLA-079_scripts/obs.jsonl"):
        r = json.loads(l)
        if r.get("all_core") and r.get("A") and r.get("P") and (r.get("n") or 0) >= 61:
            rows.append(r)
    rows.sort(key=lambda r: (r.get("day") or "", r.get("n")))
    c = collections.Counter()
    for r in rows:
        nq = r.get("nq") if r.get("nq") else (len(r["quotes"]) if len(r.get("quotes") or []) > 1 else None)
        c[(r.get("day"), "91+" if r["n"] >= 91 else "61-90", nq)] += 1
        print(r.get("day"), (r.get("ts") or "")[11:16], r.get("src"), "%-28s" % (r.get("tag") or "")[:28], "n", r["n"], "games", r.get("n_games"), "posted %.0f" % (1 / r["A"]), "P %.4f" % r["P"], "nq", nq, "quotes", (r.get("quotes") or [])[:5], "prot", r.get("n_prot"))
    print(sorted(c.items(), key=lambda z: str(z)))


def protlegs():
    """*PROT YES legs against standard YES player props and NO legs on the same dates, and by stat family."""
    rows = []
    for l in open(REP + "CLA-057_scripts/dataset_a_dedup.jsonl"):
        r = json.loads(l)
        if r.get("ask") is None or r.get("y") is None:
            continue
        if (r.get("sport") or "") not in ("nba", "nfl", "nhl", "cbb", "cfb", "mlb"):
            continue
        a = float(r["ask"])
        if not (0.80 <= a <= 0.98):
            continue
        rows.append(r)
    pd = sorted(set(r["date"] for r in rows if "PROT" in r["series"]))
    print("dates with *PROT legs:", pd)

    def summ(name, g):
        if not g:
            return
        n = len(g); a = sum(float(r["ask"]) for r in g) / n; h = sum(int(r["y"]) for r in g) / n
        by = collections.defaultdict(lambda: [0.0, 0])
        for r in g:
            by[r["date"]][0] += int(r["y"]) - float(r["ask"]); by[r["date"]][1] += 1
        G = len(by); se = None
        if G > 1:
            m = sum(v[0] for v in by.values()) / n
            se = math.sqrt(sum((v[0] - v[1] * m) ** 2 for v in by.values()) * G / (G - 1)) / n
        k = math.log(1 / h) / math.log(1 / a) if 0 < h < 1 else None
        print("%-46s n %4d dates %2d ask %.4f hit %.4f gap %+6.2f se %s kappa %s" % (name, n, G, a, h, 100 * (h - a), ("%.2f" % (100 * se)) if se else "-", ("%.2f" % k) if k else "-"))

    team = ("GAME", "SPREAD", "TOTAL", "TEAMTOTAL")
    same = [r for r in rows if r["date"] in pd]
    summ("*PROT YES (all)", [r for r in same if "PROT" in r["series"] and r["side"] == "yes"])
    summ("standard YES player props, same dates", [r for r in same if "PROT" not in r["series"] and r["side"] == "yes" and not r["series"].endswith(team)])
    summ("NO player props, same dates", [r for r in same if "PROT" not in r["series"] and r["side"] == "no" and not r["series"].endswith(team)])
    summ("team markets, same dates", [r for r in same if r["series"].endswith(team)])
    print("-- *PROT YES by series")
    ser = collections.Counter(r["series"] for r in same if "PROT" in r["series"])
    for s, _ in ser.most_common():
        summ(s, [r for r in same if r["series"] == s and r["side"] == "yes"])
        base = s.replace("PROT", "")
        summ("   standard twin series " + base + " YES, same dates", [r for r in same if r["series"] == base and r["side"] == "yes"])
    print("-- *PROT YES by date")
    for d in pd:
        summ(d, [r for r in same if "PROT" in r["series"] and r["date"] == d])
    print("-- *PROT YES by ask band, excluding the worst date")
    worst = None; wg = 9
    for d in pd:
        g = [r for r in same if "PROT" in r["series"] and r["date"] == d]
        if len(g) >= 30:
            gap = sum(int(r["y"]) - float(r["ask"]) for r in g) / len(g)
            if gap < wg:
                wg = gap; worst = d
    print("worst date", worst)
    for lo, hi in ((0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 0.981)):
        summ("band %.2f-%.2f all dates" % (lo, hi), [r for r in same if "PROT" in r["series"] and lo <= float(r["ask"]) < hi])
        summ("band %.2f-%.2f ex worst" % (lo, hi), [r for r in same if "PROT" in r["series"] and lo <= float(r["ask"]) < hi and r["date"] != worst])


if __name__ == "__main__":
    {"receipts": receipts, "long": long, "protlegs": protlegs}[sys.argv[1]]()
