"""CLA-516 NHL non-derivative attempt share shadow writer. UNEXECUTED (python3 refused in runner).
Reads NHL api-web play-by-play JSON files and a candidate leg pool; writes log-only JSONL.
Usage: python3 cla516_selfgen_shadow.py '<pbp glob>' <pool.json> <YYYY-MM-DD> <out.jsonl>
Research/shadow only: output never changes selection, sizing or ordering."""
import json, sys, glob
from collections import defaultdict

ATT = {"shot-on-goal", "missed-shot", "blocked-shot", "goal"}
DERIV_TYPES = {"tip-in", "deflected", "bat"}
CUTS = (0.772, 0.873)  # frozen: Kalshi-leg features dated Dec 3-14, 2026


def clock(play):
    mm, ss = (play.get("timeInPeriod") or "0:0").split(":")
    return int(mm) * 60 + int(ss) + 1200 * ((play.get("periodDescriptor") or {}).get("number", 1) - 1)


def game_counts(g):
    plays = [p for p in g["plays"] if (p.get("periodDescriptor") or {}).get("periodType") != "SO"]
    out = defaultdict(lambda: [0, 0])  # player -> [attempts, deriv]
    hist = []  # (t, shooter) of earlier non-goal attempts
    for p in plays:
        k, d = p.get("typeDescKey"), p.get("details") or {}
        if k not in ATT:
            continue
        shooter = d.get("shootingPlayerId") or d.get("scoringPlayerId")
        if shooter is None:
            continue
        t = clock(p)
        follow = any(0 <= t - t0 <= 3 and s0 != shooter for t0, s0 in hist)
        deriv = d.get("shotType") in DERIV_TYPES or follow
        out[shooter][0] += 1
        out[shooter][1] += int(deriv)
        if k != "goal":
            hist.append((t, shooter))
    return out


def build_history(pbp_glob):
    rows = defaultdict(list)  # player -> [(date, att, deriv)]
    for f in sorted(glob.glob(pbp_glob)):
        with open(f) as fh:
            g = json.load(fh)
        if g.get("gameType") != 2:
            continue
        for pid, (a, dv) in game_counts(g).items():
            rows[pid].append((g["gameDate"], a, dv))
    return rows


def tier_for(rows, pid, slate_date):
    w = sorted(r for r in rows.get(pid, []) if r[0] < slate_date)[-20:]
    att = sum(r[1] for r in w)
    if len(w) < 8 or att < 20:
        return None, "NA", len(w), att, (w[-1][0] if w else None)
    nd = 1 - sum(r[2] for r in w) / att
    tier = "T1" if nd < CUTS[0] else ("T3" if nd >= CUTS[1] else "T2")
    return nd, tier, len(w), att, w[-1][0]


def tag(leg, nd_info):
    nd, tier, n, att, src = nd_info
    mid = (leg["bid"] + leg["ask"]) / 2
    flag = None
    if str(leg["ticker"]).startswith("KXNHLPTS") and leg.get("side", "yes") == "no" and 0.85 <= mid < 0.995:
        flag = {"T1": "NHL_DERIV_NO_WATCH", "T3": "NHL_SELFGEN_NO_OK"}.get(tier)
    return {"schema": "cla516.nhl.selfgen.v1", "ticker": leg["ticker"], "side": leg.get("side", "yes"),
            "rung": leg.get("rung"), "bid": leg["bid"], "ask": leg["ask"], "mid": round(mid, 4),
            "player_id": leg.get("player_id"), "player_name": leg.get("player_name"),
            "nd": nd, "tier": tier, "n_games": n, "n_att": att, "source_max_date": src,
            "flag": flag, "switch_candidates": [], "cuts": list(CUTS), "action": "log_only"}


def main(argv):
    pbp_glob, pool_path, slate_date, out_path = argv[1:5]
    hist = build_history(pbp_glob)
    with open(pool_path) as fh:
        legs = json.load(fh)
    legs = legs.get("legs", legs) if isinstance(legs, dict) else legs
    rows = [tag(l, tier_for(hist, l.get("player_id"), slate_date)) for l in legs
            if isinstance(l, dict) and str(l.get("ticker", "")).startswith("KXNHLPTS")]
    for r in rows:  # switch candidates: same rung, T3, mid within 3c (exposure caps: placer ledger)
        if r["flag"] == "NHL_DERIV_NO_WATCH":
            r["switch_candidates"] = [{"ticker": o["ticker"], "player_name": o["player_name"], "mid": o["mid"]}
                                      for o in rows if o["tier"] == "T3" and o["side"] == "no"
                                      and o["rung"] == r["rung"] and abs(o["mid"] - r["mid"]) <= 0.03]
    with open(out_path, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")


if __name__ == "__main__":
    main(sys.argv)
