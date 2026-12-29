"""CLA-616 p1: build the joined leg panel and per-game in-game state.

Read-only inputs (derived files only, no database):
  CLA-242_scripts/shadow_legs_all.jsonl   as-of PP class per Kalshi NHL leg (+ graded result)
  CLA-242_scripts/stage_a_games.jsonl     317 final ESPN NHL games (allowlist, all <= 2026-12-26 PT)
  CLA-114_scripts/ft.jsonl                tracker quote paths (NHL points rows)
  CLA-113_scripts/games_nhl.jsonl         DraftKings open/close total + no-vig moneyline (ESPN ids)
  data/raw/grading/espn_nhl_<gid>.json    ESPN play-by-play, opened ONLY for allowlisted gids
Outputs (this folder): g616.jsonl (game state), j616.jsonl (leg panel).
Sealed window: nothing with slate_date >= 2026-12-27 is graded or written.
"""
import json, unicodedata, re, collections, math

ROOT = "/workspace/master-betting/"
R = ROOT + "research/claude_architect/reports/"
OUT = R + "CLA-616_scripts/"
SEAL = "2026-12-27"


def fold(s):
    s = unicodedata.normalize("NFKD", s or "")
    return re.sub("[^a-z]", "", s.encode("ascii", "ignore").decode().lower())


def clock_sec(txt):
    try:
        m, s = txt.split(":")
        return int(m) * 60 + int(s)
    except Exception:
        return None


# ---------- games (allowlist) ----------
SA = {}
for l in open(R + "CLA-242_scripts/stage_a_games.jsonl"):
    g = json.loads(l)
    SA[g["gid"]] = g

games = {}
for gid, sa in SA.items():
    d = json.load(open(ROOT + "data/raw/grading/espn_nhl_%s.json" % gid))
    tmap = {}
    for t in d["boxscore"]["teams"]:
        tmap[str(t["team"]["id"])] = t["team"]["abbreviation"]
    ha = {t["ab"]: t["ha"] for t in sa["teams"]}
    ab = {t["ha"]: t["ab"] for t in sa["teams"]}
    pts = collections.defaultdict(lambda: [0, 0, 0, 0])
    ppts = collections.defaultdict(lambda: [0, 0, 0, 0])  # PP points
    tg = {"home": [0, 0, 0, 0], "away": [0, 0, 0, 0]}
    tppg = {"home": [0, 0, 0, 0], "away": [0, 0, 0, 0]}
    pens = []
    for p in d.get("plays", []):
        per = (p.get("period") or {}).get("number")
        if per is None or per > 4:
            continue  # drop shootout
        ty = p.get("type") or {}
        tid = str((p.get("team") or {}).get("id"))
        side = ha.get(tmap.get(tid))
        if p.get("scoringPlay") and ty.get("text") == "Goal" and side:
            strength = ((p.get("strength") or {}).get("abbreviation") or "").lower()
            isPP = "power" in strength
            tg[side][per - 1] += 1
            if isPP:
                tppg[side][per - 1] += 1
            for pa in p.get("participants") or []:
                if pa.get("type") in ("scorer", "assister"):
                    aid = str(pa["athlete"]["id"])
                    pts[aid][per - 1] += 1
                    if isPP:
                        ppts[aid][per - 1] += 1
        pm = ty.get("penaltyMinutes")
        if pm is not None and side and per <= 3:
            try:
                pm = int(pm)
            except Exception:
                continue
            txt = (ty.get("text") or "").lower()
            ptype = (ty.get("penaltyType") or "").lower()
            if pm not in (2, 4, 5) or "misconduct" in ptype or "fight" in txt:
                continue
            pens.append({"per": per, "c": clock_sec((p.get("clock") or {}).get("displayValue")), "side": side, "m": pm})
    # net power-play opportunities per side per period (coincidental pairs cancel)
    grp = collections.defaultdict(list)
    for x in pens:
        grp[(x["per"], x["c"])].append(x)
    ppo = {"home": [0, 0, 0], "away": [0, 0, 0]}  # PP opportunities FOR side
    carry = {"home": 0, "away": 0}  # PP seconds carried from P2 into P3 FOR side
    for (per, c), xs in grp.items():
        nh = sum(1 for x in xs if x["side"] == "home")
        na = sum(1 for x in xs if x["side"] == "away")
        k = min(nh, na)
        net = {"home": nh - k, "away": na - k}
        for s, n in net.items():
            if n <= 0:
                continue
            opp = "away" if s == "home" else "home"
            ppo[opp][per - 1] += n
            if per == 2 and c is not None:
                dur = max(x["m"] for x in xs if x["side"] == s) * 60
                spill = c + dur - 1200
                if spill > 0:
                    carry[opp] = max(carry[opp], spill)
    games[gid] = {
        "gid": gid, "start": sa["start"], "d": None, "ab": ab, "tg": tg, "tppg": tppg, "ppo": ppo, "carry": carry,
        "pts": {k: v for k, v in pts.items()}, "ppts": {k: v for k, v in ppts.items()},
        "roster": {x["id"]: {"nm": x["nm"], "f": fold(x["nm"]), "t": x["t"], "toi": x["toi"], "pp": x["pp"], "g": x["g"], "a": x["a"]} for x in sa["P"]},
    }

with open(OUT + "g616.jsonl", "w") as f:
    for g in games.values():
        f.write(json.dumps({k: g[k] for k in ["gid", "start", "ab", "tg", "tppg", "ppo", "carry"]}) + "\n")

# ---------- quote paths ----------
paths = collections.defaultdict(list)
for l in open(R + "CLA-114_scripts/ft.jsonl"):
    if '"s":"nhl"' not in l:
        continue
    q = json.loads(l)
    if q.get("t") is None or q.get("tip") is None or q["t"] >= q["tip"]:
        continue
    paths[q["tk"] + ":" + q["sd"]].append(q)

# ---------- DraftKings open/close ----------
dk = {}
for l in open(R + "CLA-113_scripts/games_nhl.jsonl"):
    x = json.loads(l)
    dk[x["g"]] = x


def pathfeat(key):
    qs = sorted(paths.get(key, []), key=lambda q: q["t"])
    qs = [q for q in qs if q.get("a") is not None and q.get("b") is not None and q["b"] > 0]
    if not qs:
        return None
    tip = qs[-1]["tip"]
    last = qs[-1]
    first = qs[0]
    t6 = [q for q in qs if q["t"] <= tip - 6 * 3600]
    t2 = [q for q in qs if q["t"] <= tip - 2 * 3600]
    mid = lambda q: (q["a"] + q["b"]) / 2
    return {
        "nq": len(qs), "tip": tip, "t_last": last["t"], "age_min": (tip - last["t"]) / 60.0,
        "mid_last": mid(last), "ask_last": last["a"], "bid_last": last["b"], "w_last": last["a"] - last["b"],
        "mid_first": mid(first), "age_first_min": (tip - first["t"]) / 60.0,
        "mid_t6": mid(t6[-1]) if t6 else None, "mid_t2": mid(t2[-1]) if t2 else None,
        "mg_age_min": (last["t"] - last["mg"]) / 60.0 if last.get("mg") else None,
        "cp_last": last.get("cp"), "mp_last": last.get("mp"),
    }


# ---------- legs ----------
seen = set()
nj = collections.Counter()
out = open(OUT + "j616.jsonl", "w")
for l in open(R + "CLA-242_scripts/shadow_legs_all.jsonl"):
    r = json.loads(l)
    if r["slate_date"] >= SEAL or r["result"] is None:
        continue
    key = r["leg"]
    dup = key in seen
    seen.add(key)
    g = games.get(r["event_id"])
    pf = pathfeat(key)
    row = {
        "src": r["src"], "dup": dup, "d": r["slate_date"], "leg": key, "gid": r["event_id"], "team": r["team"],
        "pl": r["player_name"], "stat": r["stat"], "sd": r["side"], "k": r["rung"], "y": r["result"],
        "cls": r["pp_class"], "rc": r["pp_role_change"], "sh10": r["pp_share_l10"], "shl": r["pp_share_last"],
        "pfu": r["p_first_unit_tonight"], "unit": r["pp1_unit_key"], "ask": r["ask"], "mid": r["mid"], "w": r["width"],
        "qlog": r["quote_logged_at"], "tip_local": r["tip_local"], "path": pf,
    }
    # DK
    x = dk.get(r["event_id"])
    if x:
        row["dk"] = {"to": x["to"], "tc": x["tc"], "po": x["po"], "pc": x["pc"], "hw": x["hw"], "tlo": x.get("tlo"), "tlc": x.get("tlc")}
    # in-game state
    if g and r["player_name"]:
        f = fold(r["player_name"])
        cands = [pid for pid, p in g["roster"].items() if p["f"] == f]
        if not cands:
            sur = fold(r["player_name"].split(" ")[-1])
            cands = [pid for pid, p in g["roster"].items() if p["f"].endswith(sur) and p["f"][0] == f[0]]
        if len(cands) == 1:
            pid = cands[0]
            p = g["roster"][pid]
            side = "home" if g["ab"]["home"] == p["t"] else ("away" if g["ab"]["away"] == p["t"] else None)
            if side:
                opp = "away" if side == "home" else "home"
                pp = g["pts"].get(pid, [0, 0, 0, 0])
                row["st"] = {
                    "pid": pid, "side": side, "dressed": p["toi"] > 0, "pts": pp, "ppts": g["ppts"].get(pid, [0, 0, 0, 0]),
                    "g": p["g"], "a": p["a"],
                    "tg": g["tg"][side], "og": g["tg"][opp], "tppg": g["tppg"][side], "ppo": g["ppo"][side], "oppo": g["ppo"][opp],
                    "carry": g["carry"][side], "ocarry": g["carry"][opp],
                    "pp_sec": p["pp"], "team_pp_sec": sum(q["pp"] for q in g["roster"].values() if q["t"] == p["t"]) / 4.0,
                }
                # PP1 mates (as-of unit key) not dressed tonight
                if r["pp1_unit_key"]:
                    ids = r["pp1_unit_key"].split(":")[1].split("-")
                    mates = [i for i in ids if i != pid]
                    row["st"]["unit_mates"] = len(mates)
                    row["st"]["mates_out"] = sum(1 for i in mates if i not in g["roster"] or g["roster"][i]["toi"] == 0)
                    row["st"]["in_unit"] = pid in ids
                nj["state"] += 1
        else:
            nj["name_miss" if not cands else "name_amb"] += 1
    nj["legs"] += 1
    nj["path"] += pf is not None
    nj["dk"] += x is not None
    out.write(json.dumps(row) + "\n")
out.close()
print(dict(nj), "games", len(games))
