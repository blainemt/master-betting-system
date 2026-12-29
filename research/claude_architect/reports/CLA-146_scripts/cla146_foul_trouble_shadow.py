#!/usr/bin/env python3
"""CLA-146 foul-trouble shadow features and post-mortem tag.

NEVER EXECUTED. Python is refused in the runner that wrote this file, so it
has not been run even once. Run `--selftest <path to fg.jsonl>` first and do
not use any output until it passes.

Shadow only: nothing here may change a probability, a gate decision or a stake.
The CLA-146 report rejects foul-trouble rate as a pre-game input; the only
recommended use is the post-mortem tag at the bottom.

Reads JSON/JSONL files only. No database, no network.
"""
import argparse
import json
import sys

L25 = 0.0910             # 2025-26 league foul-trouble game rate
PRIOR_GAMES = 10         # pseudo-games toward the player's prior
PREV_SEASON_PRIOR = 20   # pseudo-games toward the league in the prior-season rate
PF_PRIOR_MIN = 100       # pseudo-minutes toward the league foul rate
BC_SHRINK = 4            # pseudo-events for the benching-cost term
FLAG_FTR = 0.15          # top-tercile cut used in the report
SCHEMA = "cla146.foul_trouble.v1"


def is_ft(q):
    """Catalog NBA-09 event: 2+ fouls in Q1, or 3+ by halftime. q = [Q1, Q2, Q3, Q4, OT]."""
    return q[0] >= 2 or (q[0] + q[1]) >= 3


def asof_features(history, league_pf_per_min, prev_events=0, prev_games=0):
    """history: earlier games this season with tip < this game's tip and min > 0.

    Each item: {"min": float, "pf": int, "q": [5 ints], "b10": float or None}.
    The caller must guarantee that no item is from this game or a later one.
    """
    n = len(history)
    ev = [is_ft(h["q"]) for h in history]
    p0 = (prev_events + PREV_SEASON_PRIOR * L25) / (prev_games + PREV_SEASON_PRIOR)
    ftr = (sum(ev) + PRIOR_GAMES * p0) / (n + PRIOR_GAMES)
    pf_sum = sum(h["pf"] for h in history)
    min_sum = sum(h["min"] for h in history)
    pf36 = 36.0 * (pf_sum + PF_PRIOR_MIN * league_pf_per_min) / (min_sum + PF_PRIOR_MIN)
    a = [h["min"] - h["b10"] for h, e in zip(history, ev) if e and h.get("b10") is not None]
    b = [h["min"] - h["b10"] for h, e in zip(history, ev) if (not e) and h.get("b10") is not None]
    if a and b:
        bench_cost = (sum(a) / len(a) - sum(b) / len(b)) * len(a) / (len(a) + BC_SHRINK)
    else:
        bench_cost = 0.0
    return {
        "n_prior": n,
        "pf36_asof": pf36,
        "ftr_asof": ftr,
        "ftr_prior_season": (prev_events / prev_games) if prev_games >= 20 else None,
        "bench_cost_asof": bench_cost,
        "p_ft_tonight": min(0.35, max(0.02, 0.036 + 0.70 * ftr)),  # in-sample line; refit before use
        "flag_ft_hi": ftr >= FLAG_FTR,
    }


def shadow_row(leg, feats, decision_ts, source_max_game_ts):
    """leg: dict with slate_date, game_id, player_id, player, team, opp, leg_ticker,
    side, stat, rung, ask, cal_p, is_prot, tip_ts. Timestamps are ISO-8601 UTC strings."""
    if source_max_game_ts >= leg["tip_ts"]:
        raise ValueError("feature history is not strictly earlier than the tip")
    row = {"schema": SCHEMA, "decision_ts": decision_ts, "source_max_game_ts": source_max_game_ts}
    for k in ("slate_date", "game_id", "player_id", "player", "team", "opp",
              "leg_ticker", "side", "stat", "rung", "ask", "cal_p", "is_prot"):
        row[k] = leg.get(k)
    row.update(feats)
    return row


def postmortem(row, q, pf_final, minutes, b10, hit):
    """Append realised checkpoints and the descriptive tag to a shadow row."""
    ev_ft = is_ft(q)
    ev_q3_4 = (q[0] + q[1] + q[2]) >= 4
    fouled_out = pf_final >= 6
    min_short = (b10 is not None) and (minutes < 0.8 * b10)
    any_ev = ev_ft or ev_q3_4 or fouled_out
    if hit == 0 and any_ev and min_short:
        tag = "foul_trouble"
    elif hit == 0 and any_ev:
        tag = "foul_event_no_minutes_loss"
    else:
        tag = ""
    out = dict(row)
    out.update({
        "pf_q1": q[0], "pf_h1": q[0] + q[1], "pf_q3": q[0] + q[1] + q[2], "pf_final": pf_final,
        "ev_ft": ev_ft, "ev_q3_4": ev_q3_4, "fouled_out": fouled_out,
        "min": minutes, "b10": b10, "min_short": min_short, "hit": hit, "pm_tag": tag,
    })
    return out


def selftest(path):
    """Checks what one fg.jsonl row can verify on its own: the event from `q`,
    the 4-by-Q3 state, and the `ftr` identity from the stored counts.
    It cannot rebuild histories: fg.jsonl starts at each player's sixth game."""
    n = bad = 0
    with open(path) as fh:
        for line in fh:
            r = json.loads(line)
            n += 1
            ok = is_ft(r["q"]) == r["ev"]["f"]
            ok = ok and ((r["q"][0] + r["q"][1] + r["q"][2]) >= 4) == r["ev"]["q3"]
            a = r["a"]
            ftr = (a["nft"] + PRIOR_GAMES * a["p0"]) / (a["n"] + PRIOR_GAMES)
            ok = ok and abs(ftr - a["ftr"]) < 1e-9
            ok = ok and a["n"] == r["n"]
            bad += 0 if ok else 1
    print(json.dumps({"rows": n, "failed": bad}))
    return 0 if (n > 0 and bad == 0) else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--selftest", metavar="FG_JSONL")
    args = ap.parse_args()
    if args.selftest:
        return selftest(args.selftest)
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
