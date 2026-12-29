"""CLA-793 walk-forward monitor prototype (research only, standard library only).

DESK-CHECKED, NOT EXECUTED: the Claude Architect parallel runner refuses `python3`.
The jq outputs in this directory are the reference numbers.

Reads graded shadow rows (cla748.xsport.leg.v1 plus a `y` outcome) from a JSONL
file and writes one cla793.wf_monitor.v1 summary per fold. It never places, never
sends RFQs, never opens SQLite, never reads outcomes for games on or after the
holdout date unless explicitly told to (forward window only).

Rules implemented (see report section 8):
  M1  p_leg = tight mid, no per-sport offset (W1: learned offsets lose out of sample)
  M2  Protected YES only at first-copy ask >= 0.96 (W7)
  M3  tail-total NO booster evidence counted one leg per game (W5b)
  M4  ticket compliance: no *PROT < 0.96, no NCAAB, one leg per player entity (W3b)
"""
import json
import math
import sys
from collections import defaultdict

HOLDOUT_START = "2026-12-27"   # research must not read outcomes on/after this date
SHRINK_N0 = 300                # pre-registered shrinkage prior used in W1
PROT_MIN = 0.96


def fold_of(date, bounds):
    """bounds: sorted list of fold start dates, e.g. ["2026-12-03","2026-12-09",...]."""
    k = 0
    for i, b in enumerate(bounds):
        if date >= b:
            k = i + 1
    return k


def leg_class(row):
    mk = row.get("market_family") or row.get("mk") or ""
    side = row.get("side", "yes")
    if row.get("is_prot"):
        return "prot_yes_96" if row["ask"] >= PROT_MIN else "prot_yes_lt96"
    if "total" in mk.lower():
        return "total_" + side
    if "spread" in mk.lower() or "game" in mk.lower() or "moneyline" in mk.lower():
        return "line_" + side
    return ("floor_yes" if side == "yes" else "ceil_no")


def cluster_stats(rows, pkey):
    """gap = mean(y - p), game-clustered z, Brier, per-leg factor f = sum y / sum p."""
    n = len(rows)
    if n == 0:
        return {"n": 0}
    sr = sum(r["y"] - r[pkey] for r in rows)
    by_g = defaultdict(float)
    for r in rows:
        by_g[r["game"]] += r["y"] - r[pkey]
    vg = sum(v * v for v in by_g.values())
    hy = sum(r["y"] for r in rows)
    hp = sum(r[pkey] for r in rows)
    return {
        "n": n,
        "games": len(by_g),
        "hit": round(hy / n, 4),
        "p": round(hp / n, 4),
        "gap_pp": round(100 * sr / n, 2),
        "zc": round(sr / math.sqrt(vg), 2) if vg > 0 else None,
        "f": round(hy / hp, 5) if hp > 0 else None,
        "brier": round(sum((r["y"] - r[pkey]) ** 2 for r in rows) / n, 6),
    }


def offset_test(train, test):
    """W1 replication: does a shrunk per-class offset learned on `train` beat the mid on `test`?"""
    out = {}
    by_c = defaultdict(list)
    for r in train:
        by_c[(r["sport"], r["cls"])].append(r["y"] - r["mid"])
    for key in sorted({(r["sport"], r["cls"]) for r in test}):
        q = by_c.get(key, [])
        d = (sum(q) / len(q)) * len(q) / (len(q) + SHRINK_N0) if q else 0.0
        rows = [r for r in test if (r["sport"], r["cls"]) == key]
        diffs = []
        for r in rows:
            pc = min(0.995, max(0.005, r["mid"] + d))
            diffs.append(((r["y"] - pc) ** 2 - (r["y"] - r["mid"]) ** 2, r["game"]))
        m = sum(dd for dd, _ in diffs) / len(diffs)
        by_g = defaultdict(float)
        for dd, g in diffs:
            by_g[g] += dd - m          # centred per leg, then summed by game (as in w1b jq)
        se = math.sqrt(sum(v * v for v in by_g.values())) / len(diffs)
        out["%s:%s" % key] = {"n": len(rows), "offset": round(d, 4),
                              "brier_corr_minus_mid": round(m, 6),
                              "z": round(m / se, 2) if se > 0 else None}
    return out


def ticket_compliance(ticket_legs):
    """M4 lint. ticket_legs: list of dicts with sport, is_prot, ask, entity_group."""
    prot_lt = sum(1 for l in ticket_legs if l.get("is_prot") and l["ask"] < PROT_MIN)
    cbb = sum(1 for l in ticket_legs if l["sport"] == "ncaab")
    ents = defaultdict(int)
    for l in ticket_legs:
        if l.get("entity_group") and l["sport"] != "ncaab":
            ents[l["entity_group"]] += 1
    dup = sum(1 for v in ents.values() if v > 1)
    return {"prot_lt96": prot_lt, "ncaab": cbb, "dup_entity": dup,
            "clean": prot_lt == 0 and cbb == 0 and dup == 0}


def booster_evidence(rows):
    """M3: tail-total NO legs, one per game (safest rung), so a low-scoring game counts once."""
    best = {}
    for r in rows:
        if r["cls"] != "total_no":
            continue
        g = r["game"]
        if g not in best or r["ask"] > best[g]["ask"]:
            best[g] = r
    return cluster_stats(list(best.values()), "ask")


def main(path, bounds, forward=False):
    rows = []
    with open(path) as fh:
        for line in fh:
            r = json.loads(line)
            if r.get("y") is None or r.get("decision") != "ADMIT":
                continue
            if r["sport"] not in ("nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"):
                continue
            if (not forward) and r["slate"] >= HOLDOUT_START:
                continue
            r["game"] = r.get("game") or r["leg_id"].split("-")[1]
            r["cls"] = leg_class(r)
            r["fold"] = fold_of(r["slate"], bounds)
            rows.append(r)
    for k in sorted({r["fold"] for r in rows}):
        test = [r for r in rows if r["fold"] == k]
        train = [r for r in rows if r["fold"] < k]
        summary = {
            "schema": "cla793.wf_monitor.v1",
            "fold": k,
            "by_sport_class": {
                "%s:%s" % key: cluster_stats([r for r in test if (r["sport"], r["cls"]) == key], "mid")
                for key in sorted({(r["sport"], r["cls"]) for r in test})
            },
            "offset_test": offset_test(train, test) if train else None,
            "booster_one_per_game": booster_evidence(test),
            "action": "log_only",
        }
        print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    # usage: wf_monitor_793.py shadow_rows.jsonl 2026-12-29,2027-01-05,2027-01-12 [--forward]
    main(sys.argv[1], sys.argv[2].split(","), forward="--forward" in sys.argv)
