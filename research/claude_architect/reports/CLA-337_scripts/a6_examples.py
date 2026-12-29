#!/usr/bin/env python3
"""CLA-337 pass A6: rows behind the worked examples. Output: res_A6_examples.json
(i) tonight's shadow rows that are not WIDE_QUOTE / BELOW_FLOOR (pre-bet only);
(ii) ticket audit over the Dec 26 receipts (pre-bet leg lists);
(iii) the three largest team blow-ups on Dec 1-25 tickets, leg by leg (graded, before the holdout).
"""
import json, os, glob, collections, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cla337_pp1_rules as m

R = os.path.dirname(HERE)
ROOT = "/workspace/master-betting"
out = {}

rows = [r for r in m.rd(os.path.join(HERE, "shadow_rules_2026-12-27.jsonl")) if r["row_type"] == "leg"]
keep = [r for r in rows if r["tier"] not in ("WIDE_QUOTE", "BELOW_FLOOR")]
out["tonight_rows"] = keep
for r in sorted(keep, key=lambda r: (r["tier"], -(r["p_use"] or 0))):
    print(r["tier"], r["player_name"], r["ticker"].split("-")[1][7:], r["rung"], r["side"], "ask", r["ask"], "mid", r["mid"], "p_use", r["p_use"],
          r.get("pp_class"), "share", r.get("pp_share_l10"), "p1u", r.get("p_first_unit_tonight"), "age", r.get("feature_age_days"), r.get("role_flags"),
          r["reasons"], "proj_pp1", r.get("proj_pp1"))
wide = [r for r in rows if r["tier"] == "WIDE_QUOTE"]
print("wide", len(wide), "of which p_use>=0.85:", sum(1 for r in wide if (r["p_use"] or 0) >= 0.85))
out["tonight_wide"] = {"n": len(wide), "p_use_ge85": sum(1 for r in wide if (r["p_use"] or 0) >= 0.85)}
ex = [r for r in rows if r["player_name"] in ("David Pastrnak", "Charlie McAvoy", "Connor McDavid", "Nathan MacKinnon")]
for r in ex:
    print("EX", r["player_name"], r["ticker"], r["side"], r["tier"], r["ask"], r["mid"], r["p_use"], r.get("pp_class"), r.get("pp_share_l10"), r["reasons"])

# (ii) Dec 26 receipts
viol = collections.Counter()
pairs = []
n = 0
for p in sorted(glob.glob(os.path.join(ROOT, "data/real_bets/2026-12-26_D2*.json"))):
    j = json.load(open(p))
    if not isinstance(j, dict) or not j.get("legs"):
        continue
    legs = [{"ticker": l.get("ticker"), "side": l.get("side") or "yes"} for l in j["legs"] if isinstance(l, dict) and l.get("ticker")]
    a = m.ticket_audit(legs, j.get("stake"), j.get("tag") or os.path.basename(p))
    n += 1
    for v in a["violations"]:
        viol[v] += 1
    for q in a["opposite_direction_pairs"]:
        pairs.append(dict(q, ticket=a["ticket_id"]))
    if a["n_nhl_legs"]:
        print(a["ticket_id"], "nhl", a["n_nhl_legs"], "player", a["n_nhl_player_legs"], "ptsNO", a["n_nhl_points_no"], "blocks", a["same_game_blocks"],
              "indep", a["independent_nhl_game_legs"], a["violations"])
out["dec26_audit"] = {"tickets": n, "violations": dict(viol), "opposite_pairs_by_kind": dict(collections.Counter(q["kind"] for q in pairs)),
                      "player_pairs": [q for q in pairs if q["kind"] != "game_vs_game"]}
print(out["dec26_audit"]["violations"], out["dec26_audit"]["opposite_pairs_by_kind"], out["dec26_audit"]["player_pairs"])

# (iii) blow-ups
cls = {}
for r in m.rd(os.path.join(R, "CLA-242_scripts", "shadow_legs_all.jsonl")):
    if r["src"] == "placed_dec01_22":
        cls[r["leg"]] = r
want = {("2026-12-03", "NSH"), ("2026-12-03", "EDM"), ("2026-12-11", "DET")}
agg = collections.defaultdict(lambda: {"tickets": set(), "r": None})
for r in m.rd(os.path.join(R, "CLA-242_scripts", "slip_in_kalshi.jsonl")):
    j = cls.get(r["leg"])
    if j is None or (r["slate_date"], j["team"]) not in want:
        continue
    agg[(r["slate_date"], j["team"], r["leg"])]["tickets"].add(r["slip_id"])
    agg[(r["slate_date"], j["team"], r["leg"])]["r"] = j
blow = []
for (d, t, leg), v in sorted(agg.items()):
    j = v["r"]
    row = {"slate": d, "team": t, "leg": leg, "tickets": len(v["tickets"]), "ask": j["ask"], "pp_class": j["pp_class"], "share_l10": j["pp_share_l10"],
           "role_change": j["pp_role_change"], "result": j["result"], "stat": j["outcome_stat"], "realized_share": j["outcome_pp_share"]}
    blow.append(row)
    print(row)
out["blowups"] = blow
json.dump(out, open(os.path.join(HERE, "res_A6_examples.json"), "w"), indent=1)
