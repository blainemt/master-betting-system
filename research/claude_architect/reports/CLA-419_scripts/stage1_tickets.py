"""CLA-419 stage 1: graded Kalshi tickets with an NBA assists leg, sealed before Dec 27.

Read-only. Inputs: data/real_kalshi_combos.jsonl (leg_grades rows), research/loss_autopsy/legs_all.jsonl.
Outputs (beside this script): tickets.jsonl (one row per deduplicated graded ticket, all legs),
ast_legs.jsonl (one row per ticket x assists leg).
Seal: a ticket is kept only if every dated leg ticker has a date token <= 26DEC26 (ticker token, not slate_date;
CLA-396 trap).
"""
import json, re, collections, os

ROOT = "/workspace/master-betting/"
OUT = os.path.dirname(os.path.abspath(__file__)) + "/"
MO = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}


def dnum(tk):
    parts = tk.split("-")
    if len(parts) < 2:
        return None
    m = re.match(r"^(\d{2})([A-Z]{3})(\d{2})", parts[1])
    if not m or m.group(2) not in MO:
        return None
    return int(m.group(1)) * 10000 + MO[m.group(2)] * 100 + int(m.group(3))


rows = []
with open(ROOT + "data/real_kalshi_combos.jsonl") as fh:
    for line in fh:
        if '"leg_grades"' not in line:
            continue
        d = json.loads(line)
        if d.get("row_type") != "leg_grades" or not d.get("legs"):
            continue
        legs = []
        for L in d["legs"]:
            t = L.get("market_ticker") or ""
            legs.append({"t": t, "s": (L.get("side") or "yes").lower(), "ser": L.get("series") or t.split("-")[0],
                         "o": L.get("outcome"), "ask": L.get("side_ask"), "mp": L.get("model_p"),
                         "cp": L.get("p_cal") if L.get("p_cal") is not None else L.get("cal_use"),
                         "d": dnum(t)})
        ds = [x["d"] for x in legs if x["d"] is not None]
        if not ds:
            continue
        r = {"combo": d.get("ticker"), "tres": d.get("ticket_result"), "corr": d.get("is_correction"),
             "stake": d.get("stake"), "pnl": d.get("pnl"), "tag": d.get("tag"), "n": len(legs),
             "maxd": max(ds), "mind": min(ds), "legs": legs}
        rows.append(r)

sealed = [r for r in rows if r["maxd"] < 261227]
by = collections.defaultdict(list)
for r in sealed:
    by[r["combo"]].append(r)
tickets = []
for c, grp in by.items():
    best = min(grp, key=lambda r: sum(1 for x in r["legs"] if x["o"] == "unfinalized"))
    best["unf"] = sum(1 for x in best["legs"] if x["o"] == "unfinalized")
    best["nmiss"] = sum(1 for x in best["legs"] if x["o"] == "miss")
    best["nvoid"] = sum(1 for x in best["legs"] if x["o"] not in ("hit", "miss", "unfinalized"))
    tickets.append(best)

# legs_all enrichment (actual, minutes, dnp, player id, stake/pnl, placement time)
LA = {}
LAT = {}
with open(ROOT + "research/loss_autopsy/legs_all.jsonl") as fh:
    for line in fh:
        d = json.loads(line)
        k = (d.get("ticker") or "") + "|" + (d.get("side") or "yes")
        LA.setdefault(k, d)
        if d.get("combo"):
            LAT.setdefault(d["combo"], d)

AST = re.compile(r"^KXNBAAST(PROT)?$")
out_t = open(OUT + "tickets.jsonl", "w")
out_l = open(OUT + "ast_legs.jsonl", "w")
n_ast_tk = 0
for r in tickets:
    la_t = LAT.get(r["combo"], {})
    r["placed"] = la_t.get("placed")
    if r.get("stake") is None and la_t.get("ticket_pnl") is not None and la_t.get("ticket_won") is False:
        r["stake_from_pnl"] = -la_t["ticket_pnl"]
    has_ast = any(AST.match(x["ser"] or "") for x in r["legs"])
    r["has_ast"] = has_ast
    out_t.write(json.dumps(r) + "\n")
    if not has_ast:
        continue
    n_ast_tk += 1
    for x in r["legs"]:
        if not AST.match(x["ser"] or ""):
            continue
        parts = x["t"].split("-")
        rung = int(parts[-1]) if parts[-1].isdigit() else None
        la = LA.get(x["t"] + "|" + x["s"], {})
        out_l.write(json.dumps({
            "combo": r["combo"], "d": x["d"], "t": x["t"], "s": x["s"], "prot": x["ser"].endswith("PROT"),
            "rung": rung, "ptok": parts[2] if len(parts) > 2 else None, "game": parts[1] if len(parts) > 1 else None,
            "o": x["o"], "ask": x["ask"], "mp": x["mp"], "cp": x["cp"], "tn": r["n"], "tmiss": r["nmiss"],
            "tres": r["tres"], "tag": r["tag"], "stake": r.get("stake"),
            "actual": la.get("actual"), "minutes": la.get("minutes"), "dnp": la.get("dnp"),
            "pid": la.get("player_id"), "player": la.get("player"), "pteam": la.get("player_team"),
            "l10_mean": la.get("l10_mean"), "l5_min": la.get("l5_min"), "season_min": la.get("season_min"),
            "margin_abs": la.get("game_margin_abs"), "live": la.get("live_state_reason"),
            "placed": la.get("placed")}) + "\n")
out_t.close(); out_l.close()
print("leg_grades rows", len(rows), "sealed", len(sealed), "dedup tickets", len(tickets), "with assists leg", n_ast_tk)
