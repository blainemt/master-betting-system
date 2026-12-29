#!/usr/bin/env python3
"""Score the CLA-288 engine on real placed pregame total legs (research/loss_autopsy/legs_all.jsonl).

Join: a placed KX<sport>TOTAL leg to a CLA-113 game row on (date within one day, final total == leg's
recorded `actual`), kept only when exactly one game matches. The engine for each leg is fitted on games
dated strictly before the leg's slate date. Output: placed_totals_scored.jsonl + printed summary.
Read-only; no database.
"""
import json
import os
import sys
from collections import defaultdict
from datetime import date, timedelta

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
import cla288_ext_queue_engine as E  # noqa: E402

SERIES = {"KXNCAAMBTOTAL": "ncaab", "KXNBATOTAL": "nba", "KXNFLTOTAL": "nfl", "KXNHLTOTAL": "nhl"}
legs = [json.loads(l) for l in open(os.path.join(here, "placed_game_line_legs.jsonl"))]
games = {sp: E.load_games(sp) for sp in set(SERIES.values())}
by_key = defaultdict(list)
for sp, gs in games.items():
    for g in gs:
        by_key[(sp, g["d"], int(g["ft"]))].append(g)

engines = {}


def engine_for(sp, d):
    k = (sp, d)
    if k not in engines:
        tr = [g for g in games[sp] if g["d"] < d]
        engines[k] = E.TailEngine.fit(sp, "total", [E.total_residual(g) for g in tr],
                                      E.recency_weights([g["season"] for g in tr], E.season_key(sp, d))
                                      if len({g["season"] for g in tr}) >= 4 else None)
    return engines[k]


out = []
stats = defaultdict(int)
for l in legs:
    sp = SERIES.get(l["series"])
    if not sp or l["in_game"] or l["result"] not in ("hit", "miss") or l["actual"] is None or l["thr"] is None:
        continue
    stats["candidates"] += 1
    d0 = date.fromisoformat(l["date"])
    cands = []
    for dd in (d0 - timedelta(days=1), d0, d0 + timedelta(days=1)):
        cands += by_key.get((sp, dd.isoformat(), int(l["actual"])), [])
    if len(cands) != 1:
        stats["ambiguous_or_missing"] += 1
        continue
    g = cands[0]
    if g["d"] > l["date"]:
        pass
    c, thr = float(g["tc"]), float(l["thr"])
    side = l["side"]
    # event "total > thr"; YES wants above, NO wants below
    if side == "yes":
        leg_class = "floor" if thr < c else "near_or_wrong_side"
    else:
        leg_class = "ceiling" if thr > c else "near_or_wrong_side"
    e = engine_for(sp, l["date"])
    dist = abs(thr - c)
    if leg_class == "near_or_wrong_side":
        # P(total > thr) for a YES above the line, or P(total < thr) for a NO below it, via the symmetric engine
        p_over = e.symmetric_tail(dist) if thr > c else 1 - e.symmetric_tail(dist)
        p_eng = p_over if side == "yes" else 1 - p_over
    else:
        p_eng = e.p_leg(leg_class, dist, use_side=E.side_active("total", sp, e.n_eff))
    fu = E.live_formula_total_under(c, thr, sp, 0.5)
    p_f = (1 - fu) if side == "yes" else fu
    hit = int(l["result"] == "hit")
    out.append({**l, "sport": sp, "center": c, "dist": dist, "leg_class": leg_class, "p_engine": round(p_eng, 4),
                "p_formula": round(p_f, 4), "hit": hit, "engine_n_eff": round(e.n_eff, 1), "game_d": g["d"]})
    stats["joined"] += 1

with open(os.path.join(here, "placed_totals_scored.jsonl"), "w") as fh:
    for r in out:
        fh.write(json.dumps(r) + "\n")
print(dict(stats))
cells = defaultdict(list)
for r in out:
    cells[(r["sport"], r["side"], r["leg_class"])].append(r)
    cells[(r["sport"], "all", "all")].append(r)
for k, rs in sorted(cells.items()):
    n = len(rs)
    m = lambda f: sum(r[f] for r in rs if r[f] is not None) / n
    be = sum((r["p_engine"] - r["hit"]) ** 2 for r in rs) / n
    ba = sum((r["ask"] - r["hit"]) ** 2 for r in rs if r["ask"]) / n
    print(k, f"n={n} dates={len({r['date'] for r in rs})} hit={m('hit')*100:.1f} ask={m('ask')*100:.1f} "
             f"engine={m('p_engine')*100:.1f} formula={m('p_formula')*100:.1f} dist={m('dist'):.1f} "
             f"brier engine={be:.4f} ask={ba:.4f}")
# engine-vs-ask disagreement buckets (placed legs are taken at the ask)
print("== by engine minus ask ==")
for lo, hi in ((-1, -0.05), (-0.05, -0.02), (-0.02, 0.02), (0.02, 1)):
    rs = [r for r in out if r["ask"] and lo <= r["p_engine"] - r["ask"] < hi]
    if rs:
        n = len(rs)
        print(f"[{lo:+.2f},{hi:+.2f}) n={n} dates={len({r['date'] for r in rs})} hit={sum(r['hit'] for r in rs)/n*100:.1f} "
              f"ask={sum(r['ask'] for r in rs)/n*100:.1f} engine={sum(r['p_engine'] for r in rs)/n*100:.1f}")
