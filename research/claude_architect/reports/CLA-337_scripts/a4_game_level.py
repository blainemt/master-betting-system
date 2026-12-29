#!/usr/bin/env python3
"""CLA-337 pass A4: game-level leg events against PP1 skater events, PP context against blowouts,
and the Dec 26 ticket post-mortem for NHL points NO legs. Output: res_A4_game_level.json
Dec 26 is the last slate read; nothing from Dec 27 onward is opened here.
"""
import json, math, os, collections, glob

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.dirname(HERE)
ROOT = "/workspace/master-betting"
CUT = "2026-12-26"


def rd(p):
    with open(p) as f:
        for l in f:
            l = l.strip()
            if l:
                yield json.loads(l)


rows = [r for r in rd(os.path.join(R, "CLA-242_scripts", "shadow_all.jsonl")) if r["source"] == "replay_game" and r["slate_date"] <= CUT]
tg = collections.defaultdict(lambda: collections.defaultdict(int))
meta = {}
for r in rows:
    tg[r["event_id"]][r["team"]] += r["outcome"]["goals"]
    meta[(r["event_id"], r["team"])] = (r["slate_date"], r["home_away"])
out = {}
TG = []
for g, v in tg.items():
    if len(v) != 2:
        continue
    (a, ga), (b, gb) = list(v.items())
    for t, own, opp in ((a, ga, gb), (b, gb, ga)):
        d, ha = meta[(g, t)]
        TG.append({"g": g, "t": t, "d": d, "ha": ha, "own": own, "opp": opp})
n = len(TG)


def rate(sel, fn):
    return round(sum(1 for x in sel if fn(x)) / len(sel), 4) if sel else None


EVT = {"win_by3": lambda x: x["own"] - x["opp"] >= 3, "win_by2": lambda x: x["own"] - x["opp"] >= 2,
       "team_ge2": lambda x: x["own"] >= 2, "team_ge4": lambda x: x["own"] >= 4, "team_ge6": lambda x: x["own"] >= 6}
out["team_game_base_rates_excl_shootout_goal"] = {"team_games": n, **{k: rate(TG, f) for k, f in EVT.items()},
                                                  "home_win_by3": rate([x for x in TG if x["ha"] == "home"], EVT["win_by3"]),
                                                  "away_win_by3": rate([x for x in TG if x["ha"] == "away"], EVT["win_by3"])}
# PP1 skater events against the team's game-level events
tgk = {(x["g"], x["t"]): x for x in TG}
p1 = [r for r in rows if r["pp_class"] == "PP1" and (r["event_id"], r["team"]) in tgk]
dep = {}
for en, ef in EVT.items():
    for an, af in (("pts2", lambda r: r["outcome"]["points"] >= 2), ("pts1", lambda r: r["outcome"]["points"] >= 1),
                   ("sog2", lambda r: r["outcome"]["sog"] >= 2), ("a2", lambda r: r["outcome"]["assists"] >= 2)):
        a = [1 if af(r) else 0 for r in p1]
        b = [1 if ef(tgk[(r["event_id"], r["team"])]) else 0 for r in p1]
        m = len(p1)
        pa, pb = sum(a) / m, sum(b) / m
        p11 = sum(1 for i in range(m) if a[i] and b[i]) / m
        den = math.sqrt(pa * (1 - pa) * pb * (1 - pb))
        dep["%s|%s" % (en, an)] = {"n": m, "p_player": round(pa, 4), "p_team": round(pb, 4),
                                   "p_player_given_team": round(p11 / pb, 4) if pb else None,
                                   "p_player_given_not_team": round((pa - p11) / (1 - pb), 4) if pb < 1 else None,
                                   "phi": round((p11 - pa * pb) / den, 4) if den else None}
out["PP1_skater_vs_own_team_event"] = dep

# PP context against win-by-3+: walk-forward terciles of (a) expected PP seconds edge, (b) PP1 unit scoring edge
ctx = collections.defaultdict(lambda: {"etp": None, "u": []})
for r in rows:
    f = r["features"]
    if not f:
        continue
    k = (r["event_id"], r["team"])
    if f.get("exp_team_pp_sec") is not None:
        ctx[k]["etp"] = f["exp_team_pp_sec"]
    if r["pp_class"] == "PP1" and f.get("pts_pg_l10") is not None:
        ctx[k]["u"].append(f["pts_pg_l10"])
T2 = []
for x in TG:
    opp = [k for k in tgk if k[0] == x["g"] and k[1] != x["t"]][0]
    me, ot = ctx[(x["g"], x["t"])], ctx[opp]
    if me["etp"] is None or ot["etp"] is None or len(me["u"]) < 3 or len(ot["u"]) < 3:
        continue
    T2.append(dict(x, e_edge=me["etp"] - ot["etp"], u_edge=sum(me["u"]) / len(me["u"]) - sum(ot["u"]) / len(ot["u"])))
T2.sort(key=lambda x: x["d"])


def wf_terc(key):
    hi, mid_, lo = [], [], []
    for x in T2:
        prior = sorted(q[key] for q in T2 if q["d"] < x["d"])
        if len(prior) < 80:
            continue
        c_hi, c_lo = prior[int(len(prior) * 2 / 3)], prior[int(len(prior) / 3)]
        (hi if x[key] >= c_hi else lo if x[key] < c_lo else mid_).append(x)
    return {nm: {"n": len(s), "win_by3": rate(s, EVT["win_by3"]), "team_ge2": rate(s, EVT["team_ge2"]), "team_ge4": rate(s, EVT["team_ge4"])}
            for nm, s in (("hi", hi), ("mid", mid_), ("lo", lo))}


out["blowout_by_pp_context_walk_forward_terciles"] = {"rows": len(T2), "expected_pp_seconds_edge": wf_terc("e_edge"), "pp1_unit_points_edge": wf_terc("u_edge")}

# Dec 26 ticket post-mortem: NHL points NO legs on the Dec 26 receipts (pre-bet fields from the receipts,
# outcome from the graded Dec 26 forward panel of CLA-242)
legs = {}
for r in rd(os.path.join(R, "CLA-242_scripts", "shadow_legs_all.jsonl")):
    if r["src"] == "ft_dec26":
        legs[r["leg"]] = r
pm = []
seen = set()
for p in sorted(glob.glob(os.path.join(ROOT, "data/real_bets/2026-12-26_D2*.json"))):
    j = json.load(open(p))
    if not isinstance(j, dict):
        continue
    for l in j.get("legs") or []:
        tk = (l.get("ticker") or "") if isinstance(l, dict) else ""
        if not tk.startswith("KXNHLPTS") or "26DEC26" not in tk:
            continue
        key = tk + ":" + str(l.get("side"))
        if key in seen:
            continue
        seen.add(key)
        s = legs.get(key)
        pm.append({"tag": j.get("tag"), "leg": key, "title": l.get("title"), "side_ask": l.get("side_ask"),
                   "tracked": s is not None,
                   **({} if s is None else {"pp_class": s["pp_class"], "share_l10": s["pp_share_l10"], "p_first_unit": s["p_first_unit_tonight"],
                                            "role_change": s["pp_role_change"], "status": s["status"], "mid": s["mid"], "result": s["result"],
                                            "points": s["outcome_stat"], "realized_share": s["outcome_pp_share"], "team_pp_sec": s["outcome_team_pp_sec"]})})
out["dec26_ticket_points_NO_legs"] = pm
cl = collections.Counter((x.get("pp_class"), x.get("result")) for x in pm)
out["dec26_ticket_points_NO_summary"] = {"legs": len(pm), "by_class_result": {"%s|%s" % k: v for k, v in sorted(cl.items(), key=str)}}
json.dump(out, open(os.path.join(HERE, "res_A4_game_level.json"), "w"), indent=1)
print(json.dumps(out["team_game_base_rates_excl_shootout_goal"]))
for k, v in dep.items():
    print(k, v)
print(json.dumps(out["blowout_by_pp_context_walk_forward_terciles"]))
print(json.dumps(out["dec26_ticket_points_NO_summary"]))
for x in pm:
    print(x.get("tag"), x["leg"].split("-")[2], x["leg"][-4:], x.get("side_ask"), x.get("pp_class"), x.get("share_l10"), x.get("p_first_unit"), x.get("role_change"), x.get("status"), "res", x.get("result"), "pts", x.get("points"), "ysh", x.get("realized_share"))
