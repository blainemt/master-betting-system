"""CLA-443 a2: (1) is the placed-leg TR_DEP_HI gap a market effect or a placement-selection effect?
Compare placed legs with the tracked universe (CLA-254 legs254: tracked Kalshi NBA legs Dec 3-25;
postmortem_ptype_unseen: tracked Dec 22-23, placed Dec 26) on the same dates, side and ask band.
(2) ticket win-probability effect of switching flagged legs, using realised replacement rates.
(3) engine-probability gap and leg reuse on flagged placed legs.
"""
import json, math, collections, re, unicodedata

R = "/workspace/master-betting/research/claude_architect/reports/"
O = R + "CLA-443_scripts/"
L = [json.loads(l) for l in open(O + "legs443.jsonl")]
AUD = {}
for l in open(R + "CLA-269_scripts/audit_legs_replay.jsonl"):
    r = json.loads(l)
    AUD[r["ticket"] + "|" + r["tk"] + "|" + r["sd"]] = r
RES = {}


def nk(s):
    return re.sub("[^a-z]", "", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower())


def cell(rows, key="gid"):
    rows = [r for r in rows if r.get("a") is not None]
    n = len(rows)
    if not n:
        return dict(n=0)
    h = sum(r["y"] for r in rows); sa = sum(r["a"] for r in rows)
    cl = collections.defaultdict(float)
    for r in rows:
        cl[r.get(key)] += r["y"] - r["a"]
    v = sum(x * x for x in cl.values())
    return dict(n=n, hit=round(100 * h / n, 1), ask=round(100 * sa / n, 1), pp=round(100 * (h - sa) / n, 1),
                z=round((h - sa) / math.sqrt(v), 2) if v > 0 else None, g=len(cl))


MK = {"player_points": "PTS", "player_rebounds": "REB", "player_assists": "AST", "player_threes": "3PT"}

# ---- universe rows ----
U = []
for l in open(R + "CLA-254_scripts/legs254.jsonl"):
    r = json.loads(l)
    if not r.get("mt") or r.get("ask") is None or r.get("bid") is None:
        continue
    if r["ask"] - r["bid"] >= 0.05:
        continue
    U.append(dict(src="tracked", d=r["d"], gid=r["gid"], pk=r["pk"], mk=MK[r["mk"]], thr=r["thr"], sd=r["side"],
                  a=r["ask"], y=r["hit"], trdep=r["x"]["trp"] >= 0.05))
seen_d = set(u["d"] for u in U)
for l in open(R + "CLA-254_scripts/postmortem_ptype_unseen_dec22_23_26.jsonl"):
    r = json.loads(l)
    if r["slate"] in seen_d and r["src"].startswith("tracked"):
        continue  # avoid double counting Dec 22/23 if already in legs254
    if r.get("ask") is None or r.get("row_status") not in ("OK", "OK_STALE"):
        continue
    mk = MK.get(r["market"])
    if not mk:
        continue
    U.append(dict(src=r["src"], d=r["slate"], gid=r["game_id"], pk=r["name_key"], mk=mk, thr=None, sd=r["side"],
                  a=r["ask"], y=r["hit"], trdep="TR_DEP_HI" in r["flags"]))

# ---- placed unique YES legs with features, ask 0.85-0.96 ----
def uniq(rows):
    g = collections.defaultdict(list)
    for r in rows:
        g[r["tk"] + "|" + r["sd"]].append(r)
    out = []
    for k, v in g.items():
        u = dict(v[0]); u["a"] = sum(x["a"] for x in v) / len(v); u["copies"] = len(v)
        u["tickets"] = sorted(set(x["ticket"] for x in v))
        pe = [AUD[x["ticket"] + "|" + x["tk"] + "|" + x["sd"]].get("p_engine") for x in v]
        pe = [p for p in pe if p is not None]
        u["p_engine"] = sum(pe) / len(pe) if pe else None
        out.append(u)
    return out


P = [r for r in L if r["sport"] == "nba" and r["cls"] in ("PROT_FLOOR_YES", "STD_PROP_YES", "PROP_CEILING_NO") and r["x"] and r["a"] is not None]
PU = uniq(P)
placed_keys = set()
for u in PU:
    if u.get("player") and u["thr"] is not None:
        placed_keys.add((u["d"], nk(u["player"]), u["mk"], u["thr"], u["sd"]))

# (1) universe vs placed, by side and ask band 0.85-0.96, same dates as placed
dates = sorted(set(u["d"] for u in PU))
tab = []
for sd, cls_set in (("yes", ("PROT_FLOOR_YES", "STD_PROP_YES")), ("no", ("PROP_CEILING_NO",))):
    for trd in (True, False):
        pl = [u for u in PU if u["sd"] == sd and u["cls"] in cls_set and 0.85 <= u["a"] < 0.96 and ("TR_DEP_HI" in u["flags"]) == trd and u["mk"] in ("PTS", "REB", "AST", "3PT")]
        un = [u for u in U if u["sd"] == sd and 0.85 <= u["a"] < 0.96 and u["trdep"] == trd and u["d"] in dates]
        un_np = [u for u in un if (u["d"], u["pk"], u["mk"], u["thr"], u["sd"]) not in placed_keys]
        tab.append(dict(side=sd, trdep=trd, placed=cell(pl), universe=cell(un), universe_not_placed=cell(un_np)))
RES["U1_placed_vs_universe"] = tab
# by date for YES trdep
byd = []
for d in dates:
    pl = [u for u in PU if u["d"] == d and u["sd"] == "yes" and u["cls"] in ("PROT_FLOOR_YES", "STD_PROP_YES") and 0.85 <= u["a"] < 0.96 and "TR_DEP_HI" in u["flags"]]
    un = [u for u in U if u["d"] == d and u["sd"] == "yes" and 0.85 <= u["a"] < 0.96 and u["trdep"]]
    if pl or un:
        byd.append(dict(d=d, placed=cell(pl), universe=cell(un)))
RES["U2_yes_trdep_by_date"] = byd

# (2) engine gap: p_engine - ask on placed YES legs, trdep vs not
eg = {}
for trd in (True, False):
    s = [u for u in PU if u["sd"] == "yes" and u["cls"] in ("PROT_FLOOR_YES", "STD_PROP_YES") and ("TR_DEP_HI" in u["flags"]) == trd and u["p_engine"] is not None]
    eg[str(trd)] = dict(n=len(s), mean_engine=round(100 * sum(u["p_engine"] for u in s) / len(s), 1), mean_ask=round(100 * sum(u["a"] for u in s) / len(s), 1),
                       hit=round(100 * sum(u["y"] for u in s) / len(s), 1), mean_copies=round(sum(u["copies"] for u in s) / len(s), 2),
                       ppg=round(sum(u["x"]["ppg"] for u in s) / len(s), 1),
                       cz_pts=[round(u["box"]["cz"], 2) for u in s if u.get("box") and u["box"].get("cz") is not None][:0])
    czs = [u["box"]["cz"] for u in s if u.get("box") and u["box"].get("cz") is not None and u["mk"] == "PTS"]
    eg[str(trd)]["pts_cushion_n"] = len(czs)
    eg[str(trd)]["pts_cushion_mean"] = round(sum(czs) / len(czs), 2) if czs else None
    mins = [u for u in s if u.get("box") and u["box"].get("min") is not None and u["box"].get("min20")]
    eg[str(trd)]["minutes_loss_rate"] = round(100 * sum(1 for u in mins if u["box"]["min"] < 0.75 * u["box"]["min20"]) / len(mins), 1) if mins else None
    eg[str(trd)]["minutes_n"] = len(mins)
RES["U3_engine_gap_yes"] = eg

# (2b) trdep YES by ppg tier and by prot
tiers = []
for lab, f in (("ppg<12", lambda u: u["x"]["ppg"] < 12), ("12-20", lambda u: 12 <= u["x"]["ppg"] < 20), ("20+", lambda u: u["x"]["ppg"] >= 20)):
    for trd in (True, False):
        s = [u for u in PU if u["sd"] == "yes" and u["cls"] in ("PROT_FLOOR_YES", "STD_PROP_YES") and ("TR_DEP_HI" in u["flags"]) == trd and f(u)]
        tiers.append(dict(ppg=lab, trdep=trd, **cell(s)))
RES["U4_trdep_by_ppg"] = tiers

# (3) ticket win-probability multiplier from switching S1 / R2b legs
tickets = collections.defaultdict(list)
for r in L:
    tickets[r["ticket"]].append(r)
YES = [u for u in PU if u["sd"] == "yes" and u["cls"] in ("PROT_FLOOR_YES", "STD_PROP_YES")]
def rate(sel):
    s = [u for u in YES if sel(u)]
    return sum(u["y"] for u in s) / len(s), len(s)
p_flag, n_flag = rate(lambda u: "TR_DEP_HI" in u["flags"] and u["a"] < 0.96)
p_rest, n_rest = rate(lambda u: "TR_DEP_HI" not in u["flags"] and u["a"] < 0.96)
mult = []
for tid, legs in tickets.items():
    F = [r for r in legs if r["sport"] == "nba" and r["cls"] in ("PROT_FLOOR_YES", "STD_PROP_YES") and r["a"] is not None and r["a"] < 0.96 and "TR_DEP_HI" in r["flags"]]
    m = sum(1 for r in legs if r["y"] == 0)
    fm = sum(1 for r in F if r["y"] == 0)
    mult.append(dict(ticket=tid, d=legs[0]["d"], tag=legs[0]["tag"], legs=len(legs), misses=m, flagged=len(F), flagged_missed=fm,
                     stake=legs[0]["stake"], payout=legs[0]["contracts"], winprob_mult=(p_rest / p_flag) ** len(F)))
fl = [t for t in mult if t["flagged"] > 0]
RES["T1_switch_multiplier"] = dict(p_flag=round(p_flag, 3), n_flag=n_flag, p_rest=round(p_rest, 3), n_rest=n_rest, per_leg_mult=round(p_rest / p_flag, 3),
                                   tickets=len(mult), tickets_flagged=len(fl), flagged_legs=sum(t["flagged"] for t in fl),
                                   median_flagged=sorted(t["flagged"] for t in fl)[len(fl) // 2] if fl else 0,
                                   max_mult=round(max((t["winprob_mult"] for t in fl), default=1), 2),
                                   stake_on_flagged=round(sum(t["stake"] for t in fl), 2),
                                   misses_after_removal_le1=sum(1 for t in fl if t["misses"] - t["flagged_missed"] <= 1 and t["misses"] > 1),
                                   misses_after_removal_0=sum(1 for t in fl if t["misses"] - t["flagged_missed"] == 0 and t["misses"] > 0),
                                   flagged_missed_share=round(sum(t["flagged_missed"] for t in fl) / max(1, sum(t["misses"] for t in fl)), 3),
                                   miss_hist=collections.Counter(min(t["misses"], 15) for t in mult))
RES["T1_near_rescues"] = sorted([t for t in fl if t["misses"] - t["flagged_missed"] <= 2], key=lambda t: t["misses"] - t["flagged_missed"])[:12]

# (4) leg reuse on S1-type legs
s1 = [u for u in YES if "TR_DEP_HI" in u["flags"] and u["a"] < 0.96]
RES["T2_reuse"] = dict(unique=len(s1), ticket_legs=sum(u["copies"] for u in s1), missed_unique=sum(1 for u in s1 if u["y"] == 0),
                       missed_ticket_legs=sum(u["copies"] for u in s1 if u["y"] == 0),
                       top_missed=sorted([(u["player"], u["mk"], u["thr"], u["d"], u["copies"]) for u in s1 if u["y"] == 0], key=lambda t: -t[4])[:12])

json.dump(RES, open(O + "res_a2.json", "w"), indent=1, default=str)
for k, v in RES.items():
    print(k, json.dumps(v, default=str)[:1800])
