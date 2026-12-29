#!/usr/bin/env python3
"""CLA-625 P0: build the joined leg table j625.jsonl.

Research only. Reads JSONL extracts written by earlier briefs plus ESPN NBA summary JSON
(line scores only). No database is opened. No outcome dated 2026-12-27 or later is used:
every leg with slate date >= 2026-12-27 is dropped on load.

Inputs (all relative to research/claude_architect/reports/ unless noted):
  CLA-161_scripts/nba_legs161.jsonl   legs + pre-game team bench state b + player window
  CLA-346_scripts/legs346.jsonl       same rows in the same order + realised minutes/margin/start
  CLA-114_scripts/ft.jsonl            tracker quotes (bid/ask over time, own injury label, proj minutes)
  CLA-114_scripts/ev.jsonl            ESPN status events with item stamps
  CLA-113_scripts/games_nba.jsonl     DraftKings open/close total and spread
  CLA-033_scripts/pq_2026_27.jsonl    per-quarter player points + substitution times
  CLA-161_scripts/nba_bench_state.jsonl  team-game player lists (team membership, starters)
  data/raw/nba_v2/summary/<gid>.json  quarter line scores (header.competitions[0].competitors)
"""
import json, os, re, sys, collections

R = "/workspace/master-betting/research/claude_architect/reports"
S = "/workspace/master-betting/data/raw/nba_v2/summary"
OUT = R + "/CLA-625_scripts/j625.jsonl"
SEAL = "2026-12-27"


def jl(p):
    with open(p) as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)


def nk(s):
    return re.sub("[^a-z]", "", (s or "").lower())


def main():
    l161 = list(jl(R + "/CLA-161_scripts/nba_legs161.jsonl"))
    l346 = list(jl(R + "/CLA-346_scripts/legs346.jsonl"))
    assert len(l161) == len(l346)
    bad = 0
    legs = []
    for a, b in zip(l161, l346):
        if (a["sd"], a["id"], a["thr"], a["side"], a["mk"]) != (b["sd"], b["id"], b["thr"], b["side"], b["mk"]):
            bad += 1
            continue
        if a["sd"] >= SEAL:
            continue
        r = dict(a)
        for k in ("rmin", "rmar", "rst", "nsh", "nlg", "lo", "hi", "pmed", "wm", "wn"):
            r[k] = b.get(k)
        legs.append(r)
    print("alignment mismatches", bad, "legs kept", len(legs), file=sys.stderr)

    # tracker quotes: per (g, name, thr, side, market): last pre-tip and first inside T-6h, and T-90m
    Q = collections.defaultdict(list)
    for q in jl(R + "/CLA-114_scripts/ft.jsonl"):
        if q.get("s") != "nba" or q["t"] >= q["tip"] or q.get("a") is None or q.get("b") is None:
            continue
        Q[(q["g"], nk(q["pl"]), q["thr"], q["sd"], q["m"])].append(q)
    for v in Q.values():
        v.sort(key=lambda x: x["t"])

    # injury events: held Outs of rotation players (b10 >= 20), stamped before tip
    outs = collections.defaultdict(list)  # (g, team) -> list
    for e in jl(R + "/CLA-114_scripts/ev.jsonl"):
        if e.get("g") is None or e.get("d") is None or e.get("tip") is None:
            continue
        if not (e.get("to") or "").startswith("Out"):
            continue
        if (e.get("b10") or 0) < 20 or e.get("min") != 0 or e["d"] >= e["tip"]:
            continue
        outs[(e["g"], e["t"])].append(e)
    for k, v in outs.items():
        best = {}
        for e in v:
            if e["id"] not in best or e["d"] < best[e["id"]]["d"]:
                best[e["id"]] = e
        outs[k] = list(best.values())

    G = {g["g"]: g for g in jl(R + "/CLA-113_scripts/games_nba.jsonl") if g.get("sp") == "nba"}

    # team membership and starters per game
    TM = {}
    for s in jl(R + "/CLA-161_scripts/nba_bench_state.jsonl"):
        for pid, st, mn in s["pl"]:
            TM[(s["g"], pid)] = (s["t"], st, mn)

    # line scores (home/away per quarter)
    LS = {}
    for fn in os.listdir(S):
        if not fn.endswith(".json") or "receipt" in fn:
            continue
        try:
            d = json.load(open(os.path.join(S, fn)))
            c = d["header"]["competitions"][0]
            row = {}
            for t in c["competitors"]:
                row[t["team"]["abbreviation"]] = [float(x.get("displayValue") or 0) for x in t.get("linescores", [])]
            LS[fn[:-5]] = row
        except Exception:
            continue

    # per-player in-game state from substitutions: on-court seconds in H1 and full game
    PQ = {}
    for p in jl(R + "/CLA-033_scripts/pq_2026_27.jsonl"):
        tm = TM.get((p["g"], p["id"]))
        started = tm[1] if tm else None
        ev = [(t, 1) for t in p.get("si", [])] + [(x[0], 0) for x in p.get("so", [])]
        ev.sort()
        on = started == 1
        last = 0.0
        sec_h1 = 0.0
        sec_all = 0.0
        end = max(2880.0, p.get("la") or 2880.0)
        for t, kind in ev + [(end, None)]:
            if on:
                sec_all += t - last
                sec_h1 += max(0.0, min(t, 1440.0) - min(last, 1440.0))
            if kind is not None:
                on = kind == 1
            last = t
        PQ[(p["g"], p["id"])] = {"h1pts": sum(p["pts"][0:2]), "pts": sum(p["pts"]), "h1min": sec_h1 / 60, "recmin": sec_all / 60,
                                  "pf_h1": sum(p.get("pf", [0, 0])[0:2])}

    n_q = n_e = 0
    with open(OUT, "w") as f:
        for r in legs:
            key = (r["g"], nk(r["nm"]), r["thr"], r["side"], r["mk"])
            q = Q.get(key)
            if q:
                n_q += 1
                last = q[-1]
                tip = last["tip"]
                early = next((x for x in q if x["t"] >= tip - 21600), None)
                t90 = [x for x in q if x["t"] <= tip - 5400]
                r.update({
                    "tip": tip, "tq": last["t"], "ml": (last["a"] + last["b"]) / 2, "al": last["a"], "wl": round(last["a"] - last["b"], 4),
                    "tl": (tip - last["t"]) / 60, "inj": last.get("inj"), "pmn_l": last.get("pmn"),
                    "me": ((early["a"] + early["b"]) / 2) if early else None, "te": ((tip - early["t"]) / 60) if early else None,
                    "pmn_e": early.get("pmn") if early else None,
                    "m90": ((t90[-1]["a"] + t90[-1]["b"]) / 2) if t90 else None,
                    "home": (last.get("gm") or "@").split("@")[-1] == r["tm"],
                })
            else:
                r.update({"tip": None})
            # teammate Outs
            ob = [e for e in outs.get((r["g"], r["tm"]), []) if e["id"] != r["id"]]
            if ob:
                n_e += 1
            r["nout"] = len(ob)
            r["vm"] = round(sum(e["b10"] for e in ob), 2)
            r["vm_star"] = round(max([e["b10"] for e in ob] or [0]), 2)
            r["out_after_q"] = sum(1 for e in ob if r.get("tq") is not None and e["d"] > r["tq"])
            r["out_lag_min"] = (min((r["tq"] - e["d"]) / 60 for e in ob) if (ob and r.get("tq")) else None)
            r["out_tip_min"] = (min((e["tip"] - e["d"]) / 60 for e in ob) if ob else None)
            # DraftKings lines oriented to the player's team
            g = G.get(r["g"])
            if g and r.get("tip") is not None and g.get("sc") is not None and g.get("so") is not None:
                sg = 1 if r.get("home") else -1
                r.update({"to": g.get("to"), "tc": g.get("tc"), "tsp": g["sc"] * sg, "tspo": g["so"] * sg})
            # in-game state
            p = PQ.get((r["g"], r["id"]))
            if p:
                r.update(p)
            ls = LS.get(r["g"])
            if ls and r["tm"] in ls and len(ls) == 2:
                opp = [k for k in ls if k != r["tm"]][0]
                a, b = ls[r["tm"]], ls[opp]
                if len(a) >= 2 and len(b) >= 2:
                    r["h1mar"] = sum(a[0:2]) - sum(b[0:2])
                    r["q3mar"] = sum(a[0:3]) - sum(b[0:3]) if len(a) >= 3 and len(b) >= 3 else None
            f.write(json.dumps(r) + "\n")
    print("legs with quotes", n_q, "legs with teammate Out", n_e, "line-score games", len(LS), file=sys.stderr)


if __name__ == "__main__":
    main()
