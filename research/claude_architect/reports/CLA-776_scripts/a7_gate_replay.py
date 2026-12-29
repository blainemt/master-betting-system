"""CLA-776 a7: replay the hard rules of cla776_reuse_recert_gate on every timed historical copy
(a4_copies.jsonl). STALE_BOOK cannot be replayed (no submit-time book age on disk). Output: a7_out.json"""
import json, math, collections, os, sys
sys.path.insert(0, os.path.dirname(__file__))
import common as C

cs = [json.loads(x) for x in open(f"{C.R}/CLA-776_scripts/a4_copies.jsonl")]
cs = [c for c in cs if c["a"] is not None]
for c in cs:
    p = c["l"].split("-"); c["game"] = p[1] if len(p) > 1 else "?"
    h = []
    if c["hand"]: h.append(c["hand"])
    if c["lead"] is not None and c["lead"] < 20: h.append("IN_PLAY_OR_T20")
    if c["r"] > 3: h.append("LEG_SLATE_3")
    if c["r"] >= 2 and c["a_first"] is not None and abs(c["a"] - c["a_first"]) >= 0.02 - 1e-9: h.append("REPRICE_2C")
    c["H"] = h


def cl(rows):
    rows = [r for r in rows if r["a"] is not None]
    n = len(rows)
    if not n:
        return {"n": 0}
    g = sum(r["y"] - r["a"] for r in rows) / n
    by = collections.defaultdict(float)
    for r in rows:
        by[r["game"]] += (r["y"] - r["a"]) - g
    se = math.sqrt(sum(v * v for v in by.values())) / n
    return {"n": n, "games": len(by), "tickets": len({r["tk"] for r in rows}), "hit": round(sum(r["y"] for r in rows) / n, 4),
            "ask": round(sum(r["a"] for r in rows) / n, 4), "gap_pp": round(100 * g, 2), "se_pp": round(100 * se, 2),
            "z": round(g / se, 2) if se else None}


out = {"timed_copies": len(cs)}
out["kept_all_rules"] = cl([c for c in cs if not c["H"]])
out["blocked_any"] = cl([c for c in cs if c["H"]])
for r in ("PROT_LT_96", "NCAAB", "IN_PLAY_OR_T20", "LEG_SLATE_3", "REPRICE_2C"):
    out[f"blocked_{r}"] = cl([c for c in cs if r in c["H"]])
    out[f"blocked_only_{r}"] = cl([c for c in cs if c["H"] == [r]])
nh = [c for c in cs if not c["hand"]]
out["incremental_after_hand"] = {"blocked": cl([c for c in nh if c["H"]]), "kept": cl([c for c in nh if not c["H"]]),
                                 "halves_blocked": {h: cl([c for c in nh if c["H"] and (c["d"] <= "2026-12-16") == (h == "Dec1-16")])
                                                    for h in ("Dec1-16", "Dec17-26")}}
# ticket view: tickets with every timed leg kept vs tickets touched
T = collections.defaultdict(list)
for c in cs:
    T[c["tk"]].append(c)
clean = [L for L in T.values() if all(not c["H"] for c in L)]
touched = [L for L in T.values() if any(c["H"] for c in L)]
def tw(Ls):
    n = len(Ls); w = sum(1 for L in Ls if all(c["y"] == 1 for c in L)); e = sum(math.prod(c["a"] for c in L) for L in Ls)
    return {"tickets": n, "held_wins_timed_legs": w, "expected_from_asks": round(e, 2)}
out["tickets_clean"] = tw(clean)
out["tickets_touched"] = tw(touched)
out["share_of_copies_blocked"] = round(sum(1 for c in cs if c["H"]) / len(cs), 3)
json.dump(out, open(f"{C.R}/CLA-776_scripts/a7_out.json", "w"), indent=1)
print(json.dumps(out, indent=0))
