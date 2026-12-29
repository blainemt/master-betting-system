"""CLA-426 stage 1: game table, as-of opponent free-throw / usage features, ticket-leg join.

Inputs (read-only JSON/JSONL only; no database, no parquet, no network):
  CLA-147_scripts/g147.jsonl                 344 NBA box games (FTA/FTM/PF/TOV)
  data/raw/grading/espn_nba_*.json            ESPN summaries used to fill games g147 lacks
  CLA-305_scripts/ticket_legs_rung.jsonl     every leg of 561 graded Kalshi tickets
  CLA-147_scripts/legs147x.jsonl             tracked plain + *PROT NBA legs (Dec 3-25)
  CLA-088_scripts/legs_u.jsonl               graded Dabble legs
Seal: any game whose PT slate date is 2026-12-27 or later is dropped BEFORE its box is parsed;
any leg whose ticker date token is 26DEC27 or later is dropped before its result is read.

Outputs (this folder): games426.jsonl, legs426.jsonl (placed ticket legs + features + box),
trk426.jsonl (tracked legs + features), dab426.jsonl (Dabble NBA points/PRA legs + features).
"""
import json, os, re, glob, datetime, math, collections

R = "/workspace/master-betting/research/claude_architect/reports"
S = f"{R}/CLA-426_scripts"
GRADING = "/workspace/master-betting/data/raw/grading"
SEAL = "2026-12-26"  # newest slate date allowed

ESPN2K = {"GS": "GSW", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "NO": "NOP", "WSH": "WAS"}
K2ESPN = {v: k for k, v in ESPN2K.items()}
MON = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}


def kcode(espn):
    return ESPN2K.get(espn, espn)


def slate_of(dt):
    """PT slate date of an ISO UTC tip time (UTC minus 10 h, as CLA-421)."""
    t = datetime.datetime.strptime(dt[:16], "%Y-%m-%dT%H:%M")
    return (t - datetime.timedelta(hours=10)).strftime("%Y-%m-%d")


def tok_date(tok):
    """'26DEC26' -> '2026-12-26'."""
    return f"20{tok[0:2]}-{MON[tok[2:5]]:02d}-{tok[5:7]}"


def mins(v):
    if v is None or v == "" or v == "--":
        return 0.0
    if isinstance(v, (int, float)):
        return float(v)
    if ":" in str(v):
        a, b = str(v).split(":")
        return float(a) + float(b) / 60
    try:
        return float(v)
    except ValueError:
        return 0.0


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


# ---------------------------------------------------------------- games
games = {}
for line in open(f"{R}/CLA-147_scripts/g147.jsonl"):
    g = json.loads(line)
    sd = slate_of(g["dt"])
    if sd > SEAL:
        continue
    teams = {t["a"]: {"s": t["s"], "ha": t["ha"]} for t in g["teams"]}
    pl = []
    for p in g["players"]:
        pl.append({"t": p["t"], "id": str(p["id"]), "n": p["n"], "min": num(p.get("min")),
                   "pts": num(p.get("pts")), "reb": num(p.get("reb")), "ast": num(p.get("ast")),
                   "fga": num(p.get("fga")), "fta": num(p.get("fta")), "ftm": num(p.get("ftm")),
                   "tov": num(p.get("tov")), "pf": num(p.get("pf")), "tpm": num(p.get("tpm")), "s": p.get("s")})
    games[g["id"]] = {"id": g["id"], "dt": g["dt"], "sd": sd, "teams": teams, "players": pl, "src": "g147"}

n_grading_new = 0
n_grading_sealed = 0
for fn in sorted(glob.glob(f"{GRADING}/espn_nba_*.json")):
    gid = re.search(r"espn_nba_(\d+)\.json", fn).group(1)
    if gid in games:
        continue
    try:
        d = json.load(open(fn))
    except Exception:
        continue
    try:
        comp = d["header"]["competitions"][0]
        dt = comp["date"]
    except Exception:
        continue
    sd = slate_of(dt.replace("Z", ""))
    if sd > SEAL:  # sealed holdout: drop before reading any box value
        n_grading_sealed += 1
        continue
    if not comp.get("status", {}).get("type", {}).get("completed", True):
        continue
    teams = {}
    for c in comp.get("competitors", []):
        teams[c["team"]["abbreviation"]] = {"s": num(c.get("score")), "ha": c.get("homeAway")}
    pl = []
    for tb in d.get("boxscore", {}).get("players", []):
        ta = tb["team"]["abbreviation"]
        for st in tb.get("statistics", []):
            keys = st.get("keys") or st.get("names") or []
            for a in st.get("athletes", []):
                if a.get("didNotPlay") or not a.get("stats"):
                    continue
                kv = dict(zip(keys, a["stats"]))
                def pair(k):
                    v = kv.get(k, "0-0")
                    try:
                        x, y = str(v).split("-")
                        return num(x), num(y)
                    except ValueError:
                        return 0.0, 0.0
                fgm, fga = pair("fieldGoalsMade-fieldGoalsAttempted")
                ftm, fta = pair("freeThrowsMade-freeThrowsAttempted")
                tpm, _ = pair("threePointFieldGoalsMade-threePointFieldGoalsAttempted")
                pl.append({"t": ta, "id": str(a["athlete"]["id"]), "n": a["athlete"]["displayName"],
                           "min": mins(kv.get("minutes")), "pts": num(kv.get("points")),
                           "reb": num(kv.get("rebounds")), "ast": num(kv.get("assists")),
                           "fga": fga, "fta": fta, "ftm": ftm, "tov": num(kv.get("turnovers")),
                           "pf": num(kv.get("fouls")), "tpm": tpm, "s": a.get("starter")})
    if len(teams) != 2 or len(pl) < 10:
        continue
    games[gid] = {"id": gid, "dt": dt, "sd": sd, "teams": teams, "players": pl, "src": "grading"}
    n_grading_new += 1

G = sorted(games.values(), key=lambda g: (g["sd"], g["dt"]))
with open(f"{S}/games426.jsonl", "w") as f:
    for g in G:
        f.write(json.dumps(g) + "\n")

# team-game rows
TG = []  # one per team per game
for g in G:
    codes = list(g["teams"].keys())
    for t in codes:
        o = [c for c in codes if c != t][0]
        P = [p for p in g["players"] if p["t"] == t]
        Q = [p for p in g["players"] if p["t"] == o]
        agg = lambda L, k: sum(p[k] for p in L)
        TG.append({"g": g["id"], "sd": g["sd"], "t": t, "opp": o,
                   "o_fga": agg(P, "fga"), "o_fta": agg(P, "fta"), "o_ftm": agg(P, "ftm"), "o_tov": agg(P, "tov"),
                   "o_pts": agg(P, "pts"), "o_min": agg(P, "min"), "o_pf": agg(P, "pf"),
                   "d_fga": agg(Q, "fga"), "d_fta": agg(Q, "fta"), "d_pts": agg(Q, "pts")})
TG_by_team = collections.defaultdict(list)
for r in TG:
    TG_by_team[r["t"]].append(r)
team_game = {(r["g"], r["t"]): r for r in TG}

# player-game rows
PG_by_id = collections.defaultdict(list)
for g in G:
    for p in g["players"]:
        if p["min"] <= 0:
            continue
        tg = team_game[(g["id"], p["t"])]
        PG_by_id[p["id"]].append(dict(p, g=g["id"], sd=g["sd"], tg=tg))

SHRINK_FGA = 440.0  # about five games of opponent attempts


def team_state(t, sd, last=None):
    rows = [r for r in TG_by_team.get(t, []) if r["sd"] < sd]
    if last:
        rows = rows[-last:]
    return rows


_league_cache = {}


def league_rate(sd):
    if sd not in _league_cache:
        rows = [r for r in TG if r["sd"] < sd]
        fga = sum(r["o_fga"] for r in rows)
        _league_cache[sd] = (sum(r["o_fta"] for r in rows) / fga if fga else None, len(rows))
    return _league_cache[sd]


def idx(rows, num_k, den_k, L):
    if L is None:
        return None
    n = sum(r[num_k] for r in rows)
    d = sum(r[den_k] for r in rows)
    return ((n + L * SHRINK_FGA) / (d + SHRINK_FGA)) / L


def player_state(pid, sd):
    rows = [r for r in PG_by_id.get(pid, []) if r["sd"] < sd][-20:]
    if not rows:
        return None
    n = len(rows)
    s = lambda k: sum(r[k] for r in rows)
    mn = s("min")
    usage_num = s("fga") + 0.44 * s("fta") + s("tov")
    team_num = sum((r["tg"]["o_fga"] + 0.44 * r["tg"]["o_fta"] + r["tg"]["o_tov"]) * r["min"] / (r["tg"]["o_min"] / 5.0)
                   for r in rows if r["tg"]["o_min"] > 0)
    pts = [r["pts"] for r in rows]
    mu = s("pts") / n
    sdv = math.sqrt(sum((x - mu) ** 2 for x in pts) / (n - 1)) if n > 1 else None
    return {"n": n, "mu_pts": mu, "sd_pts": sdv, "mu_min": mn / n, "mu_fta": s("fta") / n, "mu_ftm": s("ftm") / n,
            "mu_fga": s("fga") / n, "mu_reb": s("reb") / n, "mu_ast": s("ast") / n,
            "ft_share": (s("ftm") / s("pts")) if s("pts") > 0 else 0.0,
            "fta_rate": (s("fta") / s("fga")) if s("fga") > 0 else 0.0,
            "ftpct": (s("ftm") / s("fta")) if s("fta") > 0 else None,
            "pf36": 36 * s("pf") / mn if mn > 0 else None,
            "usg": usage_num / team_num if team_num > 0 else None,
            "zero_ft_share": sum(1 for r in rows if r["fta"] == 0) / n,
            "last_sd": rows[-1]["sd"], "team_last": rows[-1]["t"]}


def features(pid, team, opp, sd):
    L, nL = league_rate(sd)
    ps = player_state(pid, sd)
    to = team_state(opp, sd)
    tt = team_state(team, sd)
    iD = idx(to, "d_fta", "d_fga", L) if to else None
    iD10 = idx(team_state(opp, sd, 10), "d_fta", "d_fga", L) if to else None
    iO_opp = idx(to, "o_fta", "o_fga", L) if to else None
    iO = idx(tt, "o_fta", "o_fga", L) if tt else None
    out = {"L": L, "n_opp": len(to), "n_team": len(tt), "iD": iD, "iD10": iD10, "iO": iO, "iO_opp": iO_opp}
    if ps:
        out.update(ps)
        out["xft"] = ps["mu_ftm"] * (iD - 1) * 0.29 if iD is not None else None  # CLA-237 player pass-through
        out["foul_risk"] = ps["pf36"] * iO_opp if (ps["pf36"] is not None and iO_opp is not None) else None
    return out


def band(i):
    if i is None:
        return "NA"
    return "STINGY" if i < 0.95 else ("SOFT" if i > 1.05 else "MID")


# ---------------------------------------------------------------- name keys for Kalshi tokens
def letters(s):
    return re.sub(r"[^A-Z]", "", s.upper())


def name_keys(n):
    n2 = re.sub(r"\b(Jr|Sr|II|III|IV)\.?$", "", n.strip()).strip()
    parts = n2.replace(".", "").split()
    if len(parts) < 2:
        return {letters(n2)}
    first, rest = parts[0], parts[1:]
    ks = {letters(first[0] + "".join(rest)), letters(first[0] + rest[-1]), letters(first + "".join(rest))}
    full = n.replace(".", "").split()
    ks.add(letters(full[0][0] + "".join(full[1:])))
    return ks


roster = collections.defaultdict(set)  # (kalshi team, key) -> ids
allkey = collections.defaultdict(set)
names = {}
for g in G:
    for p in g["players"]:
        names[p["id"]] = p["n"]
        for k in name_keys(p["n"]):
            roster[(kcode(p["t"]), k)].add(p["id"])
            allkey[k].add(p["id"])

TICK = re.compile(r"^(?P<ser>KXNBA[A-Z0-9]+)-(?P<ev>\d{2}[A-Z]{3}\d{2})(?P<a>[A-Z]{3})(?P<b>[A-Z]{3})-(?P<rest>.+)$")


def resolve_player(team, tok):
    cands = [tok]
    m = re.match(r"^(.*?)(PG|SG|SF|PF|C|G|F)$", tok)
    if m:
        cands.append(m.group(1))
    for c in cands:
        ids = roster.get((team, c))
        if ids and len(ids) == 1:
            return next(iter(ids)), "team"
    for c in cands:
        ids = allkey.get(c)
        if ids and len(ids) == 1:
            return next(iter(ids)), "any"
    return None, "none"


def game_for(sd, team_k):
    for g in G:
        if g["sd"] == sd and any(kcode(t) == team_k for t in g["teams"]):
            return g
    return None


games_by_sd = collections.defaultdict(list)
for g in G:
    games_by_sd[g["sd"]].append(g)


def game_lookup(sd, team_k):
    for g in games_by_sd.get(sd, []):
        if any(kcode(t) == team_k for t in g["teams"]):
            return g
    return None


def espn_of(team_k, sd):
    return K2ESPN.get(team_k, team_k)


def parse_leg(m):
    mt = TICK.match(m)
    if not mt:
        return None
    d = mt.groupdict()
    sd = tok_date(d["ev"])
    out = {"ser": d["ser"], "sd": sd, "ta": d["a"], "tb": d["b"]}
    rest = d["rest"]
    pm = re.match(r"^(?P<tm>[A-Z]{3})(?P<tok>[A-Z]+)(?P<j>\d*)-(?P<k>\d+)$", rest)
    if pm and re.search(r"(PTS|PRA|REB|AST|3PT|STL|BLK|2D)", d["ser"]):
        out.update({"tm": pm.group("tm"), "tok": pm.group("tok"), "k": int(pm.group("k")), "kind": "player"})
        out["opp"] = d["b"] if pm.group("tm") == d["a"] else d["a"]
    else:
        tm = re.match(r"^(?P<tm>[A-Z]{3})?(?P<k>\d+)$", rest)
        out["kind"] = "game"
        out["side_team"] = tm.group("tm") if tm else None
        out["k"] = int(tm.group("k")) if tm else None
    return out


def box_line(g, pid):
    for p in g["players"]:
        if p["id"] == pid:
            return p
    return None


def leg_record(base, m):
    P = parse_leg(m)
    if P is None:
        return None
    base = dict(base)
    base.update(P)
    if P["sd"] > SEAL:
        base["sealed"] = True
        return base
    g = game_lookup(P["sd"], P["ta"]) or game_lookup(P["sd"], P["tb"])
    base["has_box"] = g is not None
    if P["kind"] == "player":
        pid, how = resolve_player(P["tm"], P["tok"])
        base["pid"], base["join"] = pid, how
        if pid:
            base["nm"] = names.get(pid)
            base["f"] = features(pid, espn_of(P["tm"], P["sd"]), espn_of(P["opp"], P["sd"]), P["sd"])
            if g:
                base["box"] = box_line(g, pid)
                base["dnp"] = base["box"] is None
    else:
        # game-level legs: whistle features for both teams
        a, b = espn_of(P["ta"], P["sd"]), espn_of(P["tb"], P["sd"])
        fa, fb = features("x", a, b, P["sd"]), features("x", b, a, P["sd"])
        base["f_a"] = {k: fa.get(k) for k in ("iO", "iD", "n_team", "n_opp")}
        base["f_b"] = {k: fb.get(k) for k in ("iO", "iD", "n_team", "n_opp")}
        if g:
            ga = [t for t in g["teams"] if kcode(t) == P["ta"]]
            gb = [t for t in g["teams"] if kcode(t) == P["tb"]]
            if ga and gb:
                base["score_a"] = g["teams"][ga[0]]["s"]
                base["score_b"] = g["teams"][gb[0]]["s"]
                tga = team_game[(g["id"], ga[0])]
                tgb = team_game[(g["id"], gb[0])]
                base["fta_a"], base["fta_b"] = tga["o_fta"], tgb["o_fta"]
                base["fga_a"], base["fga_b"] = tga["o_fga"], tgb["o_fga"]
    return base


# ---------------------------------------------------------------- placed ticket legs
nsealed = 0
out = []
for line in open(f"{R}/CLA-305_scripts/ticket_legs_rung.jsonl"):
    r = json.loads(line)
    if r["sp"] != "nba":
        out.append({"tk": r["tk"], "ld": r["ld"], "sp": r["sp"], "m": r["m"], "s": r["s"], "a": r["a"],
                    "y": r["y"], "stake": r["stake"], "prot": r["prot"], "nba": False})
        continue
    rec = leg_record({"tk": r["tk"], "ld": r["ld"], "sp": "nba", "m": r["m"], "s": r["s"], "a": r["a"],
                      "y": r["y"], "stake": r["stake"], "prot": r["prot"], "th": r.get("th"), "nba": True}, r["m"])
    if rec is None:
        rec = {"tk": r["tk"], "ld": r["ld"], "sp": "nba", "m": r["m"], "s": r["s"], "a": r["a"], "y": r["y"],
               "stake": r["stake"], "prot": r["prot"], "nba": True, "kind": "unparsed"}
    if rec.get("sealed"):
        nsealed += 1
        rec.pop("y", None)
    out.append(rec)
with open(f"{S}/legs426.jsonl", "w") as f:
    for r in out:
        f.write(json.dumps(r) + "\n")

# ---------------------------------------------------------------- tracked legs (CLA-147 panel)
trk = []
for line in open(f"{R}/CLA-147_scripts/legs147x.jsonl"):
    r = json.loads(line)
    if r["sd"] > SEAL or not r.get("id"):
        continue
    hit = r.get("hit")
    if hit is None and r.get("res") in ("hit", "miss"):
        hit = 1 if r["res"] == "hit" else 0
    if hit is None:
        continue
    pid = str(r["id"])
    # team of the player on that date: last game before sd
    ps = player_state(pid, r["sd"])
    team = ps["team_last"] if ps else None
    f = features(pid, team, r["opp"], r["sd"]) if team else None
    trk.append({"src": r["src"], "mk": r["mk"], "side": r["side"], "sd": r["sd"], "id": pid, "nm": r["nm"],
                "opp": r["opp"], "thr": r["thr"], "ask": r.get("ask"), "bid": r.get("bid"), "cp": r.get("cp"),
                "hit": hit, "f": f})
with open(f"{S}/trk426.jsonl", "w") as f:
    for r in trk:
        f.write(json.dumps(r) + "\n")

# ---------------------------------------------------------------- Dabble NBA legs
nk = lambda s: re.sub(r"(jr|sr|ii|iii|iv)+$", "", re.sub(r"[^a-z]", "", s.lower()))
id_by_nk = collections.defaultdict(set)
for pid, n in names.items():
    id_by_nk[nk(n)].add(pid)
dab = []
stats_seen = collections.Counter()
for line in open(f"{R}/CLA-088_scripts/legs_u.jsonl"):
    r = json.loads(line)
    if r.get("lg") != "nba":
        continue
    stats_seen[r.get("stat")] += 1
    if r["date"] > SEAL:
        continue
    ids = id_by_nk.get(nk(r["player"]), set())
    pid = next(iter(ids)) if len(ids) == 1 else None
    rec = {"date": r["date"], "player": r["player"], "team": r.get("team"), "stat": r.get("stat"),
           "line": r.get("line"), "side": r.get("side"), "hit": r.get("hit"), "pf": r.get("pf"),
           "slip": r.get("slip"), "in16": r.get("in16"), "pid": pid, "period": r.get("period")}
    if pid:
        ps = player_state(pid, r["date"])
        g = None
        if ps:
            for gg in games_by_sd.get(r["date"], []):
                if ps["team_last"] in gg["teams"]:
                    g = gg
        if ps and g:
            opp = [t for t in g["teams"] if t != ps["team_last"]][0]
            rec["opp"] = opp
            rec["f"] = features(pid, ps["team_last"], opp, r["date"])
            rec["box"] = box_line(g, pid)
        elif ps:
            rec["f_noopp"] = True
    dab.append(rec)
with open(f"{S}/dab426.jsonl", "w") as f:
    for r in dab:
        f.write(json.dumps(r) + "\n")

summary = {
    "games": len(G), "games_from_grading": n_grading_new, "grading_files_sealed_skipped": n_grading_sealed,
    "game_dates": [G[0]["sd"], G[-1]["sd"]],
    "games_by_month": dict(collections.Counter(g["sd"][:7] for g in G)),
    "games_dec22_26": {d: len(games_by_sd.get(d, [])) for d in ["2026-12-22", "2026-12-23", "2026-12-24", "2026-12-25", "2026-12-26"]},
    "games_nov18_30": sum(len(games_by_sd.get(f"2026-11-{d:02d}", [])) for d in range(18, 31)),
    "ticket_legs": len(out), "nba_legs": sum(1 for r in out if r.get("nba")), "sealed_legs": nsealed,
    "tracked_legs": len(trk), "tracked_with_f": sum(1 for r in trk if r["f"]),
    "dabble_nba": len(dab), "dabble_stats": dict(stats_seen),
    "dabble_with_f": sum(1 for r in dab if r.get("f")),
}
json.dump(summary, open(f"{S}/build_summary.json", "w"), indent=1)
print(json.dumps(summary, indent=1))
