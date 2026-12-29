"""CLA-776 a4: (1) teammate-news join rebuilt on the true placement epoch, (2) chronological
concentration-cap replay (CLA-732 fix 1) with a live re-certification variant, (3) one-miss blast radius.
Inputs: p776.jsonl (a1), CLA-646_scripts/nba_out_events.jsonl. Output: a4_out.json, a4_copies.jsonl
"""
import json, sys, os, collections, math
sys.path.insert(0, os.path.dirname(__file__))
import common as C

rows = C.load()
E = [json.loads(x) for x in open(f"{C.R}/CLA-646_scripts/nba_out_events.jsonl")]
EV = collections.defaultdict(list)
for e in E:
    EV[e["team"]].append(e)
out = {}

# ---------- 1. teammate news on the true epoch (same window rules as CLA-708 j708n)
def news(o):
    p = o["ticker"].split("-")
    if len(p) < 3 or o.get("t") is None:
        return None
    tm = p[2][0:3]
    self = p[2][3:].rstrip("0123456789")
    T = o["t"]
    tev = [x for x in EV.get(tm, []) if x["e"] <= T and x["e"] >= T - 86400 and x["run_end"] >= T - 21600
           and not self.startswith(x["key"])]
    if not tev:
        return {"tmN2": 0, "tmA2": None, "tmK2": None}
    nw = max(tev, key=lambda x: x["e"])
    return {"tmN2": len(tev), "tmA2": round((T - nw["e"]) / 60), "tmK2": nw["snap"] <= T}

nba = [o for o in rows if o["s"] == "nba" and C.leg_type(o) in ("pn", "pyP", "pyS")]
for o in nba:
    n = news(o)
    if n:
        o.update(n)
cmp = collections.Counter()
for o in nba:
    if "tmN2" in o and "tmN" in o:
        old = (o.get("tmN") or 0) > 0
        cmp[(o["d"] >= "2026-12-25", old, o["tmN2"] > 0)] += 1
out["news_join_old_vs_true"] = {f"late={k[0]}|old_news={k[1]}|true_news={k[2]}": v for k, v in sorted(cmp.items())}

U = [o for o in C.uniq([o for o in nba if "tmN2" in o]) if C.priced(o)]
def grp(o):
    lt = C.leg_type(o)
    if lt == "pyP":
        lt = "pyP96" if o["a"] >= 0.96 else "pyP<96"
    return lt
cells = collections.defaultdict(list)
for o in U:
    st = "none" if o["tmN2"] == 0 else ("unseen" if o["tmK2"] is False else ("seen<=60m" if o["tmA2"] <= 60 else "seen>60m"))
    cells[(grp(o), st)].append(o)
    cells[(grp(o), "any_news" if o["tmN2"] else "none_")].append(o)
out["news_true_by_type"] = {f"{k[0]}|{k[1]}": C.gap_stats(v) for k, v in sorted(cells.items())}
late = [o for o in U if o["d"] >= "2026-12-25"]
out["news_true_dec25_26"] = {f"{g}|{'news' if n else 'none'}": C.gap_stats([o for o in late if grp(o) == g and (o["tmN2"] > 0) == n])
                             for g in ("pn", "pyP<96", "pyP96", "pyS") for n in (True, False)}

# ---------- 2. chronological copy-cap replay
timed = [o for o in rows if o.get("t") is not None]
by_slate = collections.defaultdict(list)
for o in timed:
    by_slate[o["d"]].append(o)
copies = []
for d, L in by_slate.items():
    # waves: ticket placement times clustered with a 20-minute gap
    tt = sorted({(min(x["t"] for x in L if x["tk"] == tk), tk) for tk in {x["tk"] for x in L}})
    wave, w, last = {}, 0, None
    for t, tk in tt:
        if last is not None and t - last > 1200:
            w += 1
        wave[tk] = w; last = t
    seen_leg = collections.defaultdict(list)
    seen_leg_wave = collections.Counter()
    seen_player_no = collections.Counter()
    for o in sorted(L, key=lambda x: (x["t"], x["tk"])):
        lt = C.leg_type(o)
        pk = o["ticker"].split("-")[2] if lt == "pn" and len(o["ticker"].split("-")) > 2 else None
        prev = seen_leg[o["l"]]
        r = len(prev) + 1
        rw = seen_leg_wave[(o["l"], wave[o["tk"]])] + 1
        rp = (seen_player_no[(pk, o["ticker"].split("-")[1])] + 1) if pk else 0
        first = prev[0] if prev else None
        c = {"d": d, "tk": o["tk"], "l": o["l"], "s": o["s"], "lt": lt, "a": o["a"], "y": o["y"], "t": o["t"],
             "lead": o.get("lead"), "wave": wave[o["tk"]], "r": r, "rw": rw, "rp": rp,
             "a_first": first["a"] if first else o["a"], "dt_first_min": round((o["t"] - first["t"]) / 60) if first else 0,
             "news_new": (o.get("tmN2") or 0) > (first.get("tmN2") or 0) if first else False,
             "hand": C.hand_rule(o)}
        # CLA-732 cap: leg <= 3 per slate, <= 2 per wave, player NO <= 2 per slate (one player, any NO series)
        reasons = []
        if r > 3: reasons.append("LEG_SLATE_3")
        if rw > 2: reasons.append("LEG_WAVE_2")
        if pk and rp > 2: reasons.append("PLAYER_NO_2")
        c["cap732"] = reasons
        # live re-certification for any re-use (r >= 2): price chase, new teammate news, inside 20 min / in play
        rc = []
        if r >= 2 and o["a"] is not None and c["a_first"] is not None and o["a"] - c["a_first"] >= 0.02: rc.append("CHASE_RISE_2C")
        if r >= 2 and c["news_new"]: rc.append("NEW_TEAM_NEWS")
        if r >= 2 and o.get("lead") is not None and o["lead"] < 20: rc.append("LATE_OR_LIVE")
        c["recert"] = rc
        copies.append(c)
        prev.append(o); seen_leg_wave[(o["l"], wave[o["tk"]])] += 1
        if pk: seen_player_no[(pk, o["ticker"].split("-")[1])] += 1

with open(f"{C.R}/CLA-776_scripts/a4_copies.jsonl", "w") as f:
    for c in copies:
        f.write(json.dumps(c) + "\n")

def cstats(cs):
    cs = [c for c in cs if c["a"] is not None]
    if not cs:
        return {"n": 0}
    n = len(cs); h = sum(c["y"] for c in cs) / n; a = sum(c["a"] for c in cs) / n
    uc = {c["l"] + c["d"]: c for c in cs}
    nu = len(uc); hu = sum(c["y"] for c in uc.values()) / nu; au = sum(c["a_first"] for c in uc.values() if c["a_first"] is not None) / nu
    return {"copies": n, "hit": round(h, 4), "ask": round(a, 4), "gap_pp": round(100 * (h - a), 2),
            "unique": nu, "uniq_hit": round(hu, 4), "uniq_first_ask": round(au, 4), "uniq_gap_pp": round(100 * (hu - au), 2),
            "dates": len({c["d"] for c in cs}), "tickets": len({c["tk"] for c in cs})}

nonhand = [c for c in copies if not c["hand"]]
out["copies_total"] = {"all": cstats(copies), "non_hand": cstats(nonhand)}
out["by_rank_non_hand"] = {k: cstats([c for c in nonhand if (c["r"] == 1 if k == "1" else (2 <= c["r"] <= 3 if k == "2-3" else c["r"] >= 4))])
                           for k in ("1", "2-3", "4+")}
out["cap732_blocked_non_hand"] = cstats([c for c in nonhand if c["cap732"]])
out["cap732_kept_non_hand"] = cstats([c for c in nonhand if not c["cap732"]])
for reason in ("LEG_SLATE_3", "LEG_WAVE_2", "PLAYER_NO_2"):
    out[f"cap732_{reason}"] = cstats([c for c in nonhand if reason in c["cap732"]])
out["recert_blocked_non_hand"] = cstats([c for c in nonhand if c["recert"]])
for reason in ("CHASE_RISE_2C", "NEW_TEAM_NEWS", "LATE_OR_LIVE"):
    out[f"recert_{reason}"] = cstats([c for c in nonhand if reason in c["recert"]])
out["reuse_passing_recert"] = cstats([c for c in nonhand if c["r"] >= 2 and not c["recert"]])

# ---------- 3. one-miss blast radius: tickets killed by a single missed leg, before / after the cap
def blast(cs, keep):
    miss = collections.defaultdict(set)
    for c in cs:
        if keep(c) and c["y"] == 0:
            miss[(c["d"], c["l"])].add(c["tk"])
    top = sorted(((len(v), k) for k, v in miss.items()), reverse=True)[:8]
    per_slate = collections.defaultdict(int)
    for k, v in miss.items():
        per_slate[k[0]] = max(per_slate[k[0]], len(v))
    return {"max_tickets_one_miss_by_slate": dict(sorted(per_slate.items())),
            "top": [{"n_tickets": n, "d": k[0], "leg": k[1]} for n, k in top]}
out["blast_before"] = blast(copies, lambda c: True)
out["blast_after_hand_cap"] = blast(copies, lambda c: not c["hand"] and not c["cap732"])
json.dump(out, open(f"{C.R}/CLA-776_scripts/a4_out.json", "w"), indent=1)
print(json.dumps(out, indent=0))
