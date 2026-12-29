"""CLA-443 b1: join placed ticket-legs (Dec 3-26) to strictly as-of possession-type
features (CLA-254 stage B) and, where the game is in stage A (slates up to Dec 25),
to realised possession-type outcomes.

Read-only inputs (JSON extracts of earlier briefs; no database, no parquet, no network):
  CLA-269_scripts/audit_legs_replay.jsonl   placed ticket-legs, all sports, Dec 3-26
  CLA-254_scripts/stage_b_asof.jsonl        as-of team/player possession-type rates (+ realised act)
  CLA-424_scripts/legs424c.jsonl            same-game box (minutes, FGA, cushion) for NBA props
  CLA-090_scripts/legs_fl.jsonl             NCAAB Kalshi event code -> ESPN game id
Output: CLA-443_scripts/legs443.jsonl (one row per placed ticket-leg).
"""
import json, re, unicodedata, collections

R = "/workspace/master-betting/research/claude_architect/reports/"
OUT = R + "CLA-443_scripts/"

# Stage C cuts from CLA-254 README "Scoring notes" (centred on league values)
CUT = dict(TR_DEP_HI=0.05, LATE_SCORER=0.055, LATE_CLOCK_HI=0.045, TR_ENV=0.021, OPP_TR=0.014)
KAL2ESPN = {"GSW": "GS", "NOP": "NO", "NYK": "NY", "SAS": "SA", "UTA": "UTAH", "WAS": "WSH"}
MON = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6, "JUL": 7, "AUG": 8,
       "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12}
SUFFIX = {"JR", "JR.", "SR", "SR.", "II", "III", "IV"}


def jl(p):
    with open(p) as f:
        for l in f:
            l = l.strip()
            if l:
                yield json.loads(l)


def translit(s):
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()


def name_keys(nm):
    w = [x for x in translit(nm).replace("-", " ").split() if x.upper() not in SUFFIX]
    if not w:
        return set()
    up = lambda s: re.sub("[^A-Z]", "", s.upper())
    k1 = up(w[0][:1] + "".join(w[1:]))
    k2 = up(w[0][:1] + w[-1])
    return {k1, k2}


def code_date(code):
    m = re.match(r"(\d\d)([A-Z]{3})(\d\d)", code)
    if not m:
        return None
    return "20%s-%02d-%s" % (m.group(1), MON[m.group(2)], m.group(3))


def shift_date(d, k):
    import datetime
    x = datetime.date.fromisoformat(d) + datetime.timedelta(days=k)
    return x.isoformat()


# ---------- stage B index ----------
nba_rows = {}      # (slate, ab) -> row
ncaab_rows = collections.defaultdict(list)  # g -> rows
for b in jl(R + "CLA-254_scripts/stage_b_asof.jsonl"):
    if b["sport"] == "nba":
        nba_rows[(b["slate"], b["ab"])] = b
    else:
        ncaab_rows[b["g"]].append(b)

# ---------- NCAAB event map ----------
ev2gid = {}
for r in jl(R + "CLA-090_scripts/legs_fl.jsonl"):
    if r.get("s") == "ncaab" and r.get("gid"):
        code = r["e"].split("-")[1] if "-" in r["e"] else None
        if code:
            ev2gid[code] = r["gid"]

# ---------- CLA-424 box join ----------
box = {}
for r in jl(R + "CLA-424_scripts/legs424c.jsonl"):
    box[r["ticket"] + "|" + r["tk"] + "|" + r["sd"]] = r


def team_feats(b):
    """Centred team-level features from a stage B row (None if under 4 prior games)."""
    if not b or not b.get("m") or not b.get("f") or not b.get("of"):
        return None
    L, m, om, of = b["L"], b["m"], b["om"], b["of"]
    return dict(
        tr_c=m["tr"] - L["tr"],                    # team offence expected transition share
        hl_c=m["hl"] - L["hl"],                    # team offence expected late-clock share
        ts_c=m["ts"] - L["ts"],
        opp_allow_c=of["tr_d"] - L["tr"],          # opponent allowed transition share
        g_tr_c=(m["tr"] + om["tr"]) / 2 - L["tr"],  # game transition environment
        g_hl_c=(m["hl"] + om["hl"]) / 2 - L["hl"],
        mixd=m.get("mixd"),
        pace=(b["f"]["pace"] + b["of"]["pace"]) / 2,
    )


def realised_team(b):
    a = b.get("act") if b else None
    if not a or not a.get("n"):
        return None
    return dict(n=a["n"], tr_sh=a["nt"] / a["n"], hl_sh=a["nl"] / a["n"], tr_pts=a.get("pt"), sc=a.get("sc"))


out = []
stats = collections.Counter()
for r in jl(R + "CLA-269_scripts/audit_legs_replay.jsonl"):
    parts = r["tk"].split("-")
    ser = parts[0]
    code = parts[1] if len(parts) > 1 else ""
    row = dict(ticket=r["ticket"], d=r["d"], tag=r["tag"], stake=r["stake"], contracts=r["contracts"],
               sport=r["sport"], cls=r["cls"], tk=r["tk"], sd=r["sd"], a=r["a"], y=r["y"],
               game=r["game"], unit=r["unit"], ser=ser, prot=ser.endswith("PROT"), ts=r["ts"])
    row["thr"] = None
    try:
        row["thr"] = float(parts[-1])
    except Exception:
        pass
    x = None
    rz = None
    flags = []
    if r["sport"] == "nba":
        gd = code_date(code)
        away, home = KAL2ESPN.get(code[7:10], code[7:10]), KAL2ESPN.get(code[10:13], code[10:13])
        mk = re.sub("^KXNBA", "", ser).replace("PROT", "")
        row["mk"] = mk
        is_prop = mk in ("PTS", "3PT", "REB", "AST", "PRA", "STL", "BLK")
        slate = None
        for k in (0, -1, 1):
            dd = shift_date(gd, k) if gd else None
            if dd and (dd, away) in nba_rows and (dd, home) in nba_rows:
                slate = dd
                break
        if slate is None:
            stats["nba_no_game"] += 1
        else:
            if is_prop:
                ptm = KAL2ESPN.get(parts[2][:3], parts[2][:3])
                tok = re.sub("[0-9]", "", parts[2][3:])
                row["team"], row["tok"] = ptm, tok
                b = nba_rows.get((slate, ptm))
                if b is None:
                    stats["nba_prop_team_miss"] += 1
                else:
                    tf = team_feats(b)
                    pl = None
                    for p in b.get("pl", []):
                        if tok in name_keys(p["nm"]):
                            pl = p
                            break
                    if pl is None:
                        stats["nba_prop_player_miss"] += 1
                    elif pl.get("a") is None:
                        stats["nba_prop_player_nohist"] += 1
                        row["player"] = pl["nm"]
                    else:
                        a = pl["a"]
                        LP = b["LP"]
                        row["player"], row["pid"], row["gid"] = pl["nm"], pl["id"], b["g"]
                        x = dict(trp_c=a["trp"] - LP["tr"], lcp_c=a["lcp"] - LP["lc"], trf=a.get("trf"),
                                 ppg=a["ppg"], tppg=a["tppg"], g_prior=a["g"], asof=a["ldt"])
                        if tf:
                            x.update(tf)
                        stats["nba_prop_ok"] += 1
                        if pl.get("act"):
                            pa = pl["act"]
                            rz = dict(pts=pa["pts"], tr_pts=pa["tp"], late_pts=pa["lp"], fga=pa["fga"],
                                      tr_short=pa["tp"] - a["tppg"])
                            rt = realised_team(b)
                            if rt:
                                rz.update({"team_" + k: v for k, v in rt.items()})
                                if tf:
                                    rz["team_tr_surprise"] = rt["tr_sh"] - b["m"]["tr"]
                                    rz["team_hl_surprise"] = rt["hl_sh"] - b["m"]["hl"]
            else:
                bh, ba = nba_rows[(slate, home)], nba_rows[(slate, away)]
                th, ta = team_feats(bh), team_feats(ba)
                row["gid"] = bh["g"]
                if th and ta:
                    x = dict(g_tr_c=(th["tr_c"] + ta["tr_c"]) / 2, g_hl_c=(th["hl_c"] + ta["hl_c"]) / 2,
                             g_ts_c=(th["ts_c"] + ta["ts_c"]) / 2, pace=(th["pace"] + ta["pace"]) / 2)
                    stats["nba_game_ok"] += 1
                rh, ra = realised_team(bh), realised_team(ba)
                if rh and ra:
                    rz = dict(poss=(rh["n"] + ra["n"]) / 2, tr_sh=(rh["tr_sh"] * rh["n"] + ra["tr_sh"] * ra["n"]) / (rh["n"] + ra["n"]),
                              hl_sh=(rh["hl_sh"] * rh["n"] + ra["hl_sh"] * ra["n"]) / (rh["n"] + ra["n"]),
                              total=(rh["sc"] or 0) + (ra["sc"] or 0))
                    if th and ta:
                        rz["g_tr_surprise"] = rz["tr_sh"] - (bh["m"]["tr"] + ba["m"]["tr"]) / 2
    elif r["sport"] == "ncaab":
        row["mk"] = re.sub("^KXNCAAMB", "", ser)
        gid = ev2gid.get(code)
        if gid is None:
            stats["ncaab_no_gid"] += 1
        else:
            row["gid"] = gid
            bs = ncaab_rows.get(gid, [])
            fs = [team_feats(b) for b in bs]
            if len(bs) == 2 and all(fs):
                x = dict(g_tr_c=(fs[0]["tr_c"] + fs[1]["tr_c"]) / 2, g_hl_c=(fs[0]["hl_c"] + fs[1]["hl_c"]) / 2,
                         g_ts_c=(fs[0]["ts_c"] + fs[1]["ts_c"]) / 2, pace=(fs[0]["pace"] + fs[1]["pace"]) / 2)
                stats["ncaab_game_ok"] += 1
            else:
                stats["ncaab_game_nofeat"] += 1
            rr = [realised_team(b) for b in bs]
            if len(bs) == 2 and all(rr):
                rz = dict(poss=(rr[0]["n"] + rr[1]["n"]) / 2,
                          tr_sh=(rr[0]["tr_sh"] * rr[0]["n"] + rr[1]["tr_sh"] * rr[1]["n"]) / (rr[0]["n"] + rr[1]["n"]),
                          total=(rr[0]["sc"] or 0) + (rr[1]["sc"] or 0))
                if x:
                    rz["g_tr_surprise"] = rz["tr_sh"] - (bs[0]["m"]["tr"] + bs[1]["m"]["tr"]) / 2
    else:
        row["mk"] = ser
    # flags
    if x:
        if x.get("trp_c") is not None and x["trp_c"] >= CUT["TR_DEP_HI"]:
            flags.append("TR_DEP_HI")
        if x.get("lcp_c") is not None and x["lcp_c"] >= CUT["LATE_SCORER"]:
            flags.append("LATE_SCORER")
        if x.get("hl_c") is not None and x["hl_c"] >= CUT["LATE_CLOCK_HI"]:
            flags.append("LATE_CLOCK_HI")
        if x.get("tr_c") is not None:
            if x["tr_c"] >= CUT["TR_ENV"]:
                flags.append("TR_ENV_HI")
            elif x["tr_c"] <= -CUT["TR_ENV"]:
                flags.append("TR_ENV_LO")
        if x.get("opp_allow_c") is not None:
            if x["opp_allow_c"] >= CUT["OPP_TR"]:
                flags.append("OPP_TR_ALLOW_HI")
            elif x["opp_allow_c"] <= -CUT["OPP_TR"]:
                flags.append("OPP_TR_DENY")
        # game-environment tiers (fixed cuts chosen before outcomes were looked at: +-0.010 NBA, +-0.015 NCAAB)
        gc = 0.010 if r["sport"] == "nba" else 0.015
        if x.get("g_tr_c") is not None:
            if x["g_tr_c"] >= gc:
                flags.append("G_TR_HI")
            elif x["g_tr_c"] <= -gc:
                flags.append("G_TR_LO")
    row["x"], row["flags"], row["r"] = x, flags, rz
    bx = box.get(r["ticket"] + "|" + r["tk"] + "|" + r["sd"])
    if bx:
        row["box"] = {k: bx.get(k) for k in ("min", "min20", "fga", "fga20", "pts", "m20", "sdp", "cz", "src")}
    out.append(row)

with open(OUT + "legs443.jsonl", "w") as f:
    for row in out:
        f.write(json.dumps(row, separators=(",", ":")) + "\n")
print(len(out), dict(stats))
c = collections.Counter((o["sport"], o["x"] is not None, o["r"] is not None) for o in out)
for k, v in sorted(c.items()):
    print(k, v)
