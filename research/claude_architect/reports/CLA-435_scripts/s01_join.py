"""CLA-435 s01: join every placed Kalshi ticket-leg (Dec 3-26) and every graded Dabble leg
to a referee-crew whistle z.  Reads only prior research extracts (no database, no data/ scan).

Sources (all under research/claude_architect/reports/):
  CLA-269_scripts/audit_legs_replay.jsonl     placed ticket-legs (277 tickets, Dec 3-26)
  CLA-090_scripts/legs_fl.jsonl               Kalshi event code -> ESPN game id (all sports)
  CLA-238_scripts/shadow_crew_games_dec2026.jsonl  NBA pregame crews (research/context), as-of cw_z
  CLA-238_scripts/crew_nba.jsonl              NBA ESPN post-game crew, strictly-prior as-of zw, realised w/ew
  CLA-238_scripts/crew_ncaab.jsonl            NCAAB ESPN post-game crew, as-of zw, realised w/ew
  CLA-246_scripts/shadow_ref_games_dec2026.jsonl   NHL pregame referees, as-of ref_z
  CLA-341_scripts/gz.jsonl                    NHL realised PP chances/60 (NHL API gid; date-level only)
  CLA-088_scripts/legs_u.jsonl                graded Dabble legs (ESPN ev ids)
Output: legs435.jsonl (ticket-leg rows), dabble435.jsonl
"""
import json, collections

R = "research/claude_architect/reports/"
OUT = R + "CLA-435_scripts/"
HOLDOUT = "2026-12-27"  # results from this date on are sealed


def jl(p):
    with open(R + p) as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)


# ---- event code -> ESPN gid --------------------------------------------------------------
code2gid = {}
for r in jl("CLA-090_scripts/legs_fl.jsonl"):
    e, g = r.get("e"), r.get("gid")
    if e and g:
        code = e.split("-", 1)[1] if "-" in e else e
        code2gid.setdefault(code, collections.Counter())[str(g)] += 1
code2gid = {k: v.most_common(1)[0][0] for k, v in code2gid.items()}

# ---- NBA crews ---------------------------------------------------------------------------
nba_pre = {}
for r in jl("CLA-238_scripts/shadow_crew_games_dec2026.jsonl"):
    if r.get("sport") == "NBA" and r.get("event_id"):
        nba_pre[str(r["event_id"])] = r
nba_post = {}
for r in jl("CLA-238_scripts/crew_nba.jsonl"):
    if r.get("gid"):
        nba_post[str(r["gid"])] = r
ncaab_post = {}
for r in jl("CLA-238_scripts/crew_ncaab.jsonl"):
    if r.get("gid"):
        ncaab_post[str(r["gid"])] = r
for r in jl("CLA-238_scripts/shadow_crew_games_2026-12-26.jsonl"):
    if r.get("sport") == "NBA" and r.get("event_id"):
        nba_pre.setdefault(str(r["event_id"]), r)
nhl_pre = {}
for p in ("CLA-246_scripts/shadow_ref_games_dec2026.jsonl", "CLA-246_scripts/shadow_ref_games_2026-12-26.jsonl"):
    for r in jl(p):
        if r.get("event_id"):
            nhl_pre.setdefault(str(r["event_id"]), r)

# NHL post-game (right-rail) crews with as-of z, keyed by NHL API gid; teams from res26
nhl_res = {str(r["gid"]): r for r in jl("CLA-246_scripts/res26.jsonl") if r.get("gid")}
nhl_gz = {}
for r in jl("CLA-341_scripts/gz.jsonl"):
    g = str(r.get("gid"))
    if g in nhl_res:
        nhl_gz[g] = r

# ---- fallback resolver: (date, team-letters) -> game ------------------------------------
ALIAS = {"GSW": "GS", "NOP": "NO", "NYK": "NY", "SAS": "SA", "UTA": "UTAH", "WAS": "WSH",
         "SJS": "SJ", "LAK": "LA", "TBL": "TB", "NJD": "NJ", "MON": "MTL", "CLB": "CBJ"}
MON = {"JAN": "01", "FEB": "02", "MAR": "03", "APR": "04", "MAY": "05", "JUN": "06", "JUL": "07",
       "AUG": "08", "SEP": "09", "OCT": "10", "NOV": "11", "DEC": "12"}


def canon(t):
    t = (t or "").upper()
    return ALIAS.get(t, t)


by_date = collections.defaultdict(list)  # (sport, date) -> [(away, home, key, kind)]
for g, r in nba_pre.items():
    by_date[("nba", r["slate_date"])].append((canon(r["away"]), canon(r["home"]), g))
for g, r in nba_post.items():
    by_date[("nba", r["d"])].append((canon(r["a"]), canon(r["h"]), g))
for g, r in nhl_pre.items():
    by_date[("nhl", r["slate_date"])].append((canon(r["away"]), canon(r["home"]), g))
for g, r in nhl_res.items():
    by_date[("nhl", r["d"])].append((canon(r["a"]), canon(r["h"]), "API" + g))


def resolve(sport, code):
    if not code or len(code) < 9:
        return None
    try:
        d = "20" + code[:2] + "-" + MON[code[2:5]] + "-" + code[5:7]
    except KeyError:
        return None
    teams = code[7:]
    import datetime
    d0 = datetime.date.fromisoformat(d)
    for dd in (d0, d0 - datetime.timedelta(days=1), d0 + datetime.timedelta(days=1)):
        cands = by_date.get((sport, dd.isoformat()), [])
        for i in range(2, len(teams) - 1):
            a, h = canon(teams[:i]), canon(teams[i:])
            hits = [k for (ca, ch, k) in cands if ca == a and ch == h]
            if hits:
                pre = [k for k in hits if not k.startswith("API")]
                return (pre or hits)[0], [k for k in hits if k.startswith("API")]
    return None


def crew_for(sport, gid, api=None):
    """Return crew z (as-of, season-centred), its source, realised whistle residual and BP-88 veto."""
    out = {"z": None, "zsrc": None, "pregame": False, "wr": None, "veto": None}
    if gid is None and not api:
        return out
    if sport == "nhl" and api:
        gz = nhl_gz.get(api[0][3:])
        if gz:
            out["wr"] = gz.get("y")  # realised PP chances per 60 (NHL)
            if gz.get("rated") and gz.get("z") is not None:
                out.update(z=gz["z"], zsrc="rightrail_asof")
    if gid is None:
        return out
    if sport == "nba":
        pre, post = nba_pre.get(gid), nba_post.get(gid)
        if pre and pre.get("rated") and pre.get("cw_z") is not None and pre.get("usable_prebet"):
            out.update(z=pre["cw_z"], zsrc="pregame_ctx", pregame=True)
        elif post and post.get("zw") is not None:
            out.update(z=post["zw"], zsrc="espn_crew_asof")
        if post and post.get("ew") is not None:
            out["wr"] = post["ew"]  # realised whistles minus league mean (same game)
        if pre:
            out["veto"] = pre.get("bp88_nba_fast_pace_veto")
    elif sport == "ncaab":
        post = ncaab_post.get(gid)
        if post and post.get("zw") is not None:
            out.update(z=post["zw"], zsrc="espn_crew_asof")
        if post and post.get("ew") is not None and post.get("nh") is not None:
            out["wr"] = post["ew"]
    elif sport == "nhl":
        pre = nhl_pre.get(gid)
        if pre and pre.get("status") == "RATED" and pre.get("ref_z") is not None:
            out.update(z=pre["ref_z"], zsrc="pregame_ctx", pregame=True)
        if pre:
            out["veto"] = pre.get("bp88_nhl_ref_veto", pre.get("bp88_veto"))
            for k in ("pp_chances_60_actual", "whistle_actual", "pp60_actual"):
                if pre.get(k) is not None:
                    out["wr"] = pre[k]
    return out


legs = [r for r in jl("CLA-269_scripts/audit_legs_replay.jsonl") if r["d"] < HOLDOUT]
cov = collections.Counter()
with open(OUT + "legs435.jsonl", "w") as f:
    for r in legs:
        sp = r["sport"]
        gid = code2gid.get(r.get("game"))
        api = None
        if sp in ("nba", "nhl"):
            rs = resolve(sp, r.get("game"))
            if rs:
                k, api = rs
                if gid is None and not k.startswith("API"):
                    gid = k
        c = crew_for(sp, gid, api)
        cov[(sp, gid is not None, c["zsrc"])] += 1
        tk = r["tk"]
        row = {
            "ticket": r["ticket"], "d": r["d"], "ts": r.get("ts"), "tag": r.get("tag"),
            "stake": r.get("stake"), "contracts": r.get("contracts"),
            "sport": sp, "cls": r["cls"], "sd": r["sd"], "tk": tk, "game": r.get("game"),
            "mk": tk.split("-")[0], "a": r["a"], "y": r["y"], "prot": "PROT" in tk.split("-")[0],
            "prot_below_96": r.get("prot_below_96"), "gid": gid, **c,
        }
        f.write(json.dumps(row) + "\n")
print("ticket-legs", len(legs))
for k, v in sorted(cov.items(), key=lambda x: (x[0][0], -x[1])):
    print(k, v)

# ---- Dabble ------------------------------------------------------------------------------
dab = [r for r in jl("CLA-088_scripts/legs_u.jsonl") if r.get("date", "9") < HOLDOUT]
dc = collections.Counter()
with open(OUT + "dabble435.jsonl", "w") as f:
    for r in dab:
        sp = (r.get("lg") or "").lower()
        gid = str(r["ev"]) if r.get("ev") else None
        c = crew_for(sp, gid)
        dc[(sp, c["zsrc"])] += 1
        row = {k: r.get(k) for k in ("slip", "date", "lg", "player", "team", "ev", "stat", "line",
                                    "side", "period", "hit", "pf", "in16", "actual")}
        row.update(c)
        f.write(json.dumps(row) + "\n")
print("dabble legs", len(dab))
for k, v in sorted(dc.items(), key=lambda x: -x[1]):
    print(k, v)
