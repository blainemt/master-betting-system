"""CLA-671 s7: replay cla671_live_sharp_gate on placed legs Dec 1-26 (panel671.jsonl).

Each unique leg is re-scored at its earliest placement. Fields that history cannot supply are left None, so
those checks come out NOT_EVALUATED: a same-second book read (k_read_ts = now is assumed, because the fill ask
was the book at fill), sharp books and news. Modes:
  live_ticket : the policy proposed for real tickets (pregame only).
  shadow      : the in-play exception path (anchor floor + posted < 25 + no same-game).
Floors tested: 0.80 (placer default), 0.85, 0.90.
Writes shadow_cla671_dec01_26.jsonl and s7_replay.json.
"""
import json, math, collections, sys

S = "/workspace/master-betting/research/claude_architect/reports/CLA-671_scripts/"
sys.path.insert(0, S)
import cla671_live_sharp_gate as G  # noqa: E402

rows = [json.loads(l) for l in open(S + "panel671.jsonl")]
best = {}
for x in rows:
    if x["lead"] is None or x["sp"] == "cbb" or x["a"] is None:
        continue
    k = (x["src"], x["m"], x["s"])
    if k not in best or x["lead"] > best[k]["lead"]:
        best[k] = x
U = list(best.values())


def st(L):
    L = [x for x in L if x["hit"] is not None]
    n = len(L)
    if not n:
        return {"n": 0}
    r = sum(x["hit"] - x["a"] for x in L) / n
    g = collections.defaultdict(float)
    for x in L:
        g[x["g"]] += x["hit"] - x["a"] - r
    se = math.sqrt(sum(v * v for v in g.values())) / n
    return {"n": n, "games": len(g), "ask": round(sum(x["a"] for x in L) / n, 4), "hit": round(sum(x["hit"] for x in L) / n, 4),
            "res": round(r, 4), "se": round(se, 4), "t": round(r / se, 2) if se > 0 else None}


out = {}
shadow = []
for floor in (0.80, 0.85, 0.90):
    for mode in ("live_ticket", "shadow"):
        acts = collections.defaultdict(list)
        for x in U:
            now = 1_000_000_000.0
            start = now + x["lead"] * 60.0
            anchor_ts = None if x.get("pm_age_min") is None else start - x["pm_age_min"] * 60.0
            # pl_join mlast / path aL-bL: 1c-wide proxy book around the fill ask is NOT used; ask is the book ask
            bid = x["a"] - 0.01  # placed legs were filtered on width by the placer; exact bids not in panel
            leg = G.LegState(ticker=x["m"], side=x["s"], sport=x["sp"], game_key=x["g"],
                             is_player_prop=("PROT" in x["ser"] or any(t in x["ser"] for t in ("PTS", "REB", "AST", "3PT", "SOG", "YDS", "REC", "GOAL", "PTS"))),
                             is_prot=x["prot"], start_utc=start, k_bid=bid, k_ask=x["a"], k_read_ts=now,
                             anchor_mid=(x["pm_pre"] if x["lead"] < 0 else None), anchor_ts=(anchor_ts if x["lead"] < 0 else None))
            ctx = G.TicketCtx(mode=mode, posted=x.get("posted"), floor=floor, same_game_n=max(0, (x.get("kg") or 1) - 1))
            res = G.gate_leg(leg, ctx, now)
            cat = res.action + ":" + (res.flags[-1] if res.action == "BLOCK" and res.flags else "")
            acts[cat].append(x)
            acts["KEPT" if res.action in ("PASS", "REPRICE") else "REMOVED"].append(x)
            if floor == 0.85 and mode == "shadow":
                shadow.append(G.shadow_row(leg, ctx, now, res, {"slate": x["d"], "ticket": x["tk"], "result": x["hit"],
                                                                "replay": True, "fill_ask": x["a"]}))
        out[f"floor{floor}_{mode}"] = {k: st(v) for k, v in sorted(acts.items())}
        # forward-day split for the key cells
        out[f"floor{floor}_{mode}_dec26"] = {k: st([y for y in v if y["d"] == "2026-12-26"]) for k, v in sorted(acts.items())}

json.dump(out, open(S + "s7_replay.json", "w"), indent=1)
with open(S + "shadow_cla671_dec01_26.jsonl", "w") as f:
    for r in shadow:
        f.write(json.dumps(r) + "\n")
for k, v in out.items():
    print("==", k)
    for kk, vv in v.items():
        print("   ", kk, vv)
