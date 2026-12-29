"""CLA-253 possession-length / transition-frequency shadow feed (Python port).

NEVER EXECUTED in the session that wrote it: Python is refused in the research runner.
The executed implementation is the jq pipeline (stage_*.jq, run inline). Before any use:

    python3 poss_transition.py --selftest tests
    python3 -m unittest test_poss_transition -v

Both compare this port with the jq outputs in tests/. Reads JSON only. Opens no SQLite
file. Changes no probability: every output row carries prob_adjustment 0.
"""
import json
import math
import os
import re
import sys
from datetime import datetime, timezone

CFG = {
    "NCAAB": dict(sp="NCAAB", reg=2, plen=1200, trs=10, off=18000, k=150, half=1200,
                  L0=dict(tr=0.2, apl=16), min_games=6, stale_days=10),
    "NBA": dict(sp="NBA", reg=4, plen=720, trs=8, off=28800, k=300, half=1440,
                L0=dict(tr=0.16, apl=14.5), min_games=5, stale_days=4),
}
K_PTS, K_FGA = 100, 80
Z = dict(n=0, ls=0, ln=0, tr=0, tr6=0, tr8=0, tr10=0, trp=0, liv=0, sL=0, em7=0, pts=0)
CONSUMER = dict(parlay_builder="ignore", dabble_builder="ignore", prebet_audit="log", postmortem="tag")
POINTS_ONLY = ("NBA_PTS_OPP_TRANSITION_HI", "NBA_PTS_OPP_TRANSITION_LO", "TRANSITION_SCORER", "HALFCOURT_SCORER")


def _tonum(s, default=0):
    try:
        v = float(s)
    except (TypeError, ValueError):
        return default
    return int(v) if v == int(v) else v


def r4(x):
    """jq: (x * 10000 | round) / 10000, half away from zero (Python round() is banker's)."""
    if x is None:
        return None
    v = x * 10000
    return math.copysign(math.floor(abs(v) + 0.5), v) / 10000


def _epoch(ts):
    return datetime.strptime(ts[:16], "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc).timestamp()


def clock_seconds(play):
    parts = ((play.get("clock") or {}).get("displayValue") or "0:00").split(":")
    return _tonum(parts[0]) * 60 + _tonum(parts[1]) if len(parts) == 2 else _tonum(parts[0])


def elapsed(play, c):
    p = (play.get("period") or {}).get("number") or 1
    s = clock_seconds(play)
    if p <= c["reg"]:
        return (p - 1) * c["plen"] + c["plen"] - s
    return c["reg"] * c["plen"] + (p - c["reg"] - 1) * 300 + 300 - s


def period_start(p, c):
    return (p - 1) * c["plen"] if p <= c["reg"] else c["reg"] * c["plen"] + (p - c["reg"] - 1) * 300


def kind(play, c):
    t = (play.get("type") or {}).get("text") or ""
    if c["sp"] == "NBA":
        if "Free Throw" in t:
            return "F"
        if play.get("shootingPlay"):
            return "S"
        if "Turnover" in t or t == "Traveling":
            return "T"
        if t == "Offensive Rebound":
            return "O"
        if t == "Defensive Rebound":
            return "d" if "team rebound" in (play.get("text") or "") else "D"
        return "-"
    if "FreeThrow" in t:
        return "F"
    if "Shot" in t and t != "Block Shot":
        return "S"
    if "Turnover" in t:
        return "T"
    if t in ("Offensive Rebound", "Defensive Rebound"):
        return t[0]
    return "L" if t == "Steal" else "-"


def _stat(team_box, name):
    for st in (team_box or {}).get("statistics") or []:
        if st.get("name") == name:
            return _tonum(st.get("displayValue"), None)
    return None


def stage_a(doc):
    """One ESPN summary -> team-game rows ("tg") then NBA player-game rows ("pg")."""
    slug = ((doc.get("header") or {}).get("league") or {}).get("slug") or ""
    c = CFG["NCAAB"] if slug == "mens-college-basketball" else CFG["NBA"]
    hc = doc["header"]["competitions"][0]
    plays = doc.get("plays") or []
    final = (((hc.get("status") or {}).get("type") or {}).get("name") or "") == "STATUS_FINAL"
    if not final or len(plays) <= 100:
        return []
    ev = []
    for p in plays:
        k, x = kind(p, c), (p.get("team") or {}).get("id")
        if k == "-" or x is None:
            continue
        parts = p.get("participants") or []
        ev.append(dict(k=k, x=x, t=elapsed(p, c), p=(p.get("period") or {}).get("number") or 1,
                       sc=bool(p.get("scoringPlay")), v=p.get("scoreValue") or 0,
                       a=((parts[0].get("athlete") or {}).get("id")) if parts else None,
                       stl=c["sp"] == "NBA" and "steals" in (p.get("text") or "")))
    for i in range(len(ev) - 1):  # NCAAB: a Steal logged before its Turnover at the same clock
        if ev[i]["k"] == "L" and ev[i + 1]["k"] == "T" and ev[i]["t"] == ev[i + 1]["t"]:
            ev[i], ev[i + 1] = ev[i + 1], ev[i]
    agg, pl = {}, {}
    s = dict(cur=None, per=0, start=0, st="P", first=None, last=0, lk="-", pts=0, tr=False)

    def close():
        if s["cur"] is None:
            return
        a = agg.setdefault(s["cur"], dict(Z))
        length, first, st = s["last"] - s["start"], s["first"], s["st"]
        live = st in ("D", "L") and first is not None and first >= 0
        a["n"] += 1
        a["pts"] += s["pts"]
        if 0 <= length <= 60:
            a["ls"] += length
            a["ln"] += 1
        a["liv"] += 1 if st in ("D", "L") else 0
        a["sL"] += 1 if st == "L" else 0
        if live and first <= c["trs"]:
            a["tr"] += 1
            a["trp"] += s["pts"]
        for w in (6, 8, 10):
            a["tr%d" % w] += 1 if live and first <= w else 0
        a["em7"] += 1 if st == "M" and first is not None and 0 <= first <= 7 else 0

    for e in ev:
        if s["cur"] is None or e["p"] != s["per"] or e["x"] != s["cur"]:
            close()
            prev_per, prev_lk, prev_last = s["per"], s["lk"], s["last"]
            s.update(cur=e["x"], first=None, pts=0, tr=False, per=e["p"])
            if e["p"] != prev_per:
                s.update(st="P", start=period_start(e["p"], c))
            elif e["k"] in ("D", "d", "L"):
                s.update(st=e["k"], start=e["t"])
            elif prev_lk in ("L", "M"):
                s.update(st=prev_lk, start=prev_last)
            else:
                s.update(st="X", start=prev_last)
        if s["first"] is None and e["k"] in ("S", "F", "T"):
            s["first"] = e["t"] - s["start"]
            s["tr"] = s["st"] in ("D", "L") and 0 <= s["first"] <= c["trs"]
        shot = e["k"] in ("S", "F")
        pv = (1 if e["k"] == "F" else e["v"]) if (shot and e["sc"]) else 0
        s["pts"] += pv
        if c["sp"] == "NBA" and shot and e["a"] is not None:
            q = pl.setdefault(e["a"], dict(t=e["x"], fga=0, pts=0, tfga=0, tpts=0))
            fg = 1 if e["k"] == "S" else 0
            q["fga"] += fg
            q["pts"] += pv
            if s["tr"]:
                q["tfga"] += fg
                q["tpts"] += pv
        s["last"] = e["t"]
        if shot:
            s["lk"] = "M" if e["sc"] else "m"
        elif e["k"] == "T":
            s["lk"] = "L" if e["stl"] else "T"
        else:
            s["lk"] = "l" if e["k"] == "L" else e["k"]
    close()

    tm = [dict(id=x["team"]["id"], ab=x["team"].get("abbreviation"), ha=x.get("homeAway"),
               sc=_tonum(x.get("score"), None)) for x in hc["competitors"]]
    slate = datetime.fromtimestamp(_epoch(hc["date"]) - c["off"], tz=timezone.utc).strftime("%Y-%m-%d")
    box = {b["team"]["id"]: b for b in ((doc.get("boxscore") or {}).get("teams") or [])}
    pick = (doc.get("pickcenter") or [{}])[0] or {}
    rows = []
    for i in (0, 1):
        me, op = tm[i], tm[1 - i]
        a, o = agg.get(me["id"], Z), agg.get(op["id"], Z)
        rows.append(dict(r="tg", sport=c["sp"], g=doc["header"]["id"], dt=hc["date"], slate=slate,
                         t=me["ab"], tid=me["id"], opp=op["ab"], otid=op["id"], ha=me["ha"],
                         sc=me["sc"], osc=op["sc"], n=a["n"], ls=a["ls"], ln=a["ln"], tr=a["tr"],
                         tr6=a["tr6"], tr8=a["tr8"], tr10=a["tr10"], trp=a["trp"], liv=a["liv"],
                         sL=a["sL"], em7=a["em7"], pts=a["pts"], on=o["n"], ols=o["ls"], oln=o["ln"],
                         otr=o["tr"], otrp=o["trp"], oliv=o["liv"],
                         fbp=_stat(box.get(me["id"]), "fastBreakPoints"),
                         ou=pick.get("overUnder"), spr=pick.get("spread"), np=len(plays)))
    ab = {t["id"]: t["ab"] for t in tm}
    for aid, q in pl.items():
        rows.append(dict(r="pg", sport=c["sp"], g=doc["header"]["id"], slate=slate, id=aid, tid=q["t"],
                         t=ab.get(q["t"]), fga=q["fga"], pts=q["pts"], tfga=q["tfga"], tpts=q["tpts"]))
    return rows


def _sh(num, den, k, league):
    return ((num or 0) + k * league) / ((den or 0) + k)


def stage_b(rows):
    """Stage A rows plus target rows -> the same rows with league values L and as-of features a.

    Every feature on a row uses only rows with a strictly earlier slate date."""
    out = []
    for sp in sorted({r["sport"] for r in rows}):
        c = CFG[sp]
        k = c["k"]
        T, P, hist_tr, hist_apl = {}, {}, [], []
        S = dict(n=0, tg=0, tr=0, ls=0, ln=0, pts=0, tpts=0, fga=0, tfga=0)
        srows = [r for r in rows if r["sport"] == sp]
        for slate in sorted({r["slate"] for r in srows}):
            day = [r for r in srows if r["slate"] == slate]
            L = dict(tr=S["tr"] / S["n"] if S["n"] > 0 else c["L0"]["tr"],
                     apl=S["ls"] / S["ln"] if S["ln"] > 0 else c["L0"]["apl"],
                     ptr=S["tpts"] / S["pts"] if S["pts"] > 0 else None,
                     tfs=S["tfga"] / S["fga"] if S["fga"] > 0 else None,
                     n=S["n"], ppg=S["n"] / S["tg"] if S["tg"] > 0 else None)

            def tf(s):
                return dict(g=s["g"], tr_o=_sh(s["tr"], s["n"], k, L["tr"]), tr_d=_sh(s["otr"], s["on"], k, L["tr"]),
                            apl_o=_sh(s["ls"], s["ln"], k, L["apl"]), apl_d=_sh(s["ols"], s["oln"], k, L["apl"]),
                            ldt=s.get("ldt"))

            rank = sorted(T, key=lambda t: -tf(T[t])["tr_d"])  # stable; ties keep first-seen order
            nh = len(hist_tr)
            day_rows = []
            for r in day:
                if r["r"] not in ("tg", "target"):
                    continue
                a = tf(T[r["tid"]]) if r["tid"] in T else None
                b = tf(T[r["otid"]]) if r["otid"] in T else None
                if a is None or b is None:
                    f = dict(g=a["g"] if a else 0, og=b["g"] if b else 0)
                else:
                    f = dict(g=a["g"], og=b["g"], tr_o=a["tr_o"], tr_d=a["tr_d"], apl_o=a["apl_o"], apl_d=a["apl_d"],
                             o_tr_o=b["tr_o"], o_tr_d=b["tr_d"], o_apl_o=b["apl_o"], o_apl_d=b["apl_d"],
                             tr_exp=a["tr_o"] * b["tr_d"] / L["tr"], o_tr_exp=b["tr_o"] * a["tr_d"] / L["tr"],
                             apl_exp=a["apl_o"] + b["apl_d"] - L["apl"], o_apl_exp=b["apl_o"] + a["apl_d"] - L["apl"],
                             ldt=a["ldt"], oldt=b["ldt"])
                    f["tr_g"] = f["tr_exp"] + f["o_tr_exp"]
                    f["apl_g"] = (f["apl_exp"] + f["o_apl_exp"]) / 2
                    f["tr_gap"] = abs(f["tr_o"] - f["o_tr_o"])
                    f["apl_gap"] = abs(f["apl_o"] - f["o_apl_o"])
                    f["poss_exp"] = c["half"] / f["apl_g"] if L["ppg"] is None else L["ppg"] * L["apl"] / f["apl_g"]
                has = f.get("tr_exp") is not None
                f.update(rk=rank.index(r["otid"]) + 1 if has else None, nrk=len(rank), nh=nh,
                         pct_tr=sum(1 for v in hist_tr if v < f["tr_g"]) / nh if has and nh else None,
                         pct_apl=sum(1 for v in hist_apl if v < f["apl_g"]) / nh if has and nh else None)
                day_rows.append(dict(r, L=L, a=f))
            day_players = []
            for r in day:
                if r["r"] not in ("pg", "ptarget"):
                    continue
                q = P.get(r["id"])
                a = dict(gp=0) if q is None else dict(
                    gp=q["gp"], ptr=None if L["ptr"] is None else _sh(q["tpts"], q["pts"], K_PTS, L["ptr"]),
                    tfs=None if L["tfs"] is None else _sh(q["tfga"], q["fga"], K_FGA, L["tfs"]),
                    lt=q["lt"], ldt=q["ldt"])
                day_players.append(dict(r, L=L, a=a))
            out.extend(day_rows + day_players)
            # state is updated only after every row of the slate has been emitted
            for r in day:
                if r["r"] == "tg" and r["n"] >= 40 and r["on"] >= 40:
                    t = T.setdefault(r["tid"], dict(g=0, n=0, on=0, tr=0, otr=0, ls=0, ln=0, ols=0, oln=0))
                    t["g"] += 1
                    for key in ("n", "on", "tr", "otr", "ls", "ln", "ols", "oln"):
                        t[key] += r[key]
                    t["ldt"] = r["dt"]
                    S["tg"] += 1
                    for key in ("n", "tr", "ls", "ln"):
                        S[key] += r[key]
            for r in day_rows:
                a = r["a"]
                if (r["r"] == "tg" and r["ha"] == "home" and r.get("ou") is not None
                        and a.get("tr_g") is not None and a["g"] >= 3 and a["og"] >= 3):
                    hist_tr.append(a["tr_g"])
                    hist_apl.append(a["apl_g"])
            for r in day:
                if r["r"] == "pg":
                    q = P.setdefault(r["id"], dict(gp=0, pts=0, tpts=0, fga=0, tfga=0))
                    q["gp"] += 1
                    for key in ("pts", "tpts", "fga", "tfga"):
                        q[key] += r[key]
                        S[key] += r[key]
                    q["lt"], q["ldt"] = r["t"], r["slate"]
    return out


def _days(a, b):
    return None if a is None or b is None else (_epoch(a) - _epoch(b)) / 86400


def mk_side(r, built_at_utc=None):
    """Stage C game-side row. Frozen flag rules: report section 4."""
    c, a, L = CFG[r["sport"]], r["a"], r["L"]
    d1, d2 = _days(r.get("dt"), a.get("ldt")), _days(r.get("dt"), a.get("oldt"))
    stale1, stale2 = d1 is not None and d1 > c["stale_days"], d2 is not None and d2 > c["stale_days"]
    if a.get("tr_exp") is None:
        status = "NO_HISTORY"
    elif min(a["g"], a["og"]) < c["min_games"]:
        status = "THIN_HISTORY"
    else:
        status = "OK_STALE" if (stale1 or stale2) else "OK"
    ok = status in ("OK", "OK_STALE")
    nba, nh, pt, pa = r["sport"] == "NBA", a.get("nh") or 0, a.get("pct_tr"), a.get("pct_apl")
    rules = [
        ("NBA_PTS_OPP_TRANSITION_HI", ok and nba and a.get("nrk") == 30 and a["rk"] <= 10),
        ("NBA_PTS_OPP_TRANSITION_LO", ok and nba and a.get("nrk") == 30 and a["rk"] >= 21),
        ("NCAAB_NO_OVER_LOW_TRANSITION", ok and not nba and nh >= 150 and pt is not None and pt < 1 / 3),
        ("PACE_FAST", ok and nh >= 100 and pa is not None and pa <= 0.2),
        ("PACE_SLOW", ok and nh >= 100 and pa is not None and pa >= 0.8),
        ("TRANSITION_GAME_HI", ok and nh >= 100 and pt is not None and pt >= 0.8),
        ("TRANSITION_GAME_LO", ok and nh >= 100 and pt is not None and pt <= 0.2),
        ("THIN_HISTORY", not ok), ("STALE_TEAM_WINDOW", stale1), ("STALE_OPP_WINDOW", stale2)]
    seen = [x for x in (a.get("ldt"), a.get("oldt")) if x is not None]
    smax = max(seen) if seen else None
    g = lambda key: r4(a.get(key))  # noqa: E731
    return dict(
        schema="cla253.poss.v1", row="game_side", feed="POSS-TRANS", catalog_row="NCAAB-05", sport=r["sport"],
        shadow_only=True, slate=r["slate"], game_id=r["g"], tip_utc=r.get("dt"), built_at_utc=built_at_utc,
        source_max_game_utc=smax, leak_ok=smax is None or smax < r["dt"], team=r["t"], team_id=r["tid"],
        opp=r["opp"], opp_id=r["otid"], home_away=r.get("ha"), status=status,
        flags=[name for name, hit in rules if hit], prob_adjustment=0,
        league=dict(tr=r4(L["tr"]), apl=r4(L["apl"]), poss_per_team_game=r4(L["ppg"]), n_poss=L["n"]),
        team_rates=dict(n_games=a["g"], tr_o=g("tr_o"), tr_d=g("tr_d"), apl_o=g("apl_o"), apl_d=g("apl_d")),
        opp_rates=dict(n_games=a["og"], tr_o=g("o_tr_o"), tr_d=g("o_tr_d"), apl_o=g("o_apl_o"), apl_d=g("o_apl_d")),
        matchup=dict(tr_exp=g("tr_exp"), opp_tr_exp=g("o_tr_exp"), apl_exp=g("apl_exp"), opp_apl_exp=g("o_apl_exp"),
                     tr_g=g("tr_g"), apl_g=g("apl_g"), tr_gap=g("tr_gap"), apl_gap=g("apl_gap"), poss_exp=g("poss_exp")),
        rank=dict(opp_trd_rank=a.get("rk"), n_ranked=a.get("nrk"), tr_g_pct=r4(pt), apl_g_pct=r4(pa), n_hist=a.get("nh")),
        market=dict(total=r.get("ou"), spread=r.get("spr")), days_since_team=r4(d1), days_since_opp=r4(d2),
        consumer=dict(CONSUMER))


def name_key(name):
    return re.sub("[^a-z]", "", "".join(ch.lower() if "A" <= ch <= "Z" else ch for ch in name))


def mk_player(r, side_target, built_at_utc=None):
    S, q, s = mk_side(side_target, built_at_utc), r["a"], side_target
    gp, ptr = q.get("gp") or 0, q.get("ptr")
    status = "NO_HISTORY" if gp == 0 else ("THIN_PLAYER" if gp < 10 else S["status"])
    pok = gp >= 10 and ptr is not None
    ptrx = None if ptr is None or s["a"].get("o_tr_d") is None else ptr * s["a"]["o_tr_d"] / s["L"]["tr"]
    extra = [("TRANSITION_SCORER", pok and ptr >= 0.26), ("HALFCOURT_SCORER", pok and ptr <= 0.1),
             ("TEAM_CHANGED", q.get("lt") is not None and q.get("lt") != r["t"]),
             ("LISTED_OUT", r.get("inj") == "Out"), ("THIN_PLAYER", gp < 10)]
    return dict(
        schema="cla253.poss.v1", row="player", feed="POSS-TRANS", catalog_row="NCAAB-05", sport=r["sport"],
        shadow_only=True, slate=r["slate"], game_id=r["g"], tip_utc=r.get("dt"), built_at_utc=built_at_utc,
        forecast_asof_utc=r.get("asof"), source_max_game_utc=S["source_max_game_utc"], leak_ok=S["leak_ok"],
        team=r["t"], team_id=r["tid"], opp=r["opp"], opp_id=r["otid"], home_away=r.get("ha"), player_id=r["id"],
        player=r["nm"], name_key=name_key(r["nm"]), inj_status=r.get("inj"), proj_min=r4(r.get("pm")),
        status=status, flags=S["flags"] + [n for n, hit in extra if hit], prob_adjustment=0,
        features=dict(n_games=gp, ptr=r4(ptr), tfs=r4(q.get("tfs")), ptr_x=r4(ptrx),
                      ptr_league=r4(r["L"]["ptr"]), tfs_league=r4(r["L"]["tfs"])),
        side=dict(tr_exp=S["matchup"]["tr_exp"], apl_exp=S["matchup"]["apl_exp"], poss_exp=S["matchup"]["poss_exp"],
                  opp_trd=S["opp_rates"]["tr_d"], opp_trd_rank=S["rank"]["opp_trd_rank"], n_ranked=S["rank"]["n_ranked"]),
        consumer=dict(CONSUMER))


def stage_c(rows_b, built_at_utc=None):
    targets = [r for r in rows_b if r["r"] == "target" and r.get("src") == "sb"]
    by_key = {(t["g"], t["tid"]): t for t in targets}
    out = [mk_side(t, built_at_utc) for t in targets]
    for p in rows_b:
        if p["r"] == "ptarget" and p.get("src") == "fc" and (p["g"], p["tid"]) in by_key:
            out.append(mk_player(p, by_key[(p["g"], p["tid"])], built_at_utc))
    return out


def annotate_legs(shadow_rows, legs):
    """Stage E. Pre-bet reader: flags in scope, standing-rule checks, never a probability change.

    Hard fails: a Kalshi YES player prop without *PROT; a Dabble slip that is not exactly 16 legs."""
    G, P = {}, {}
    for r in shadow_rows:
        if r.get("schema") != "cla253.poss.v1":
            continue
        if r["row"] == "game_side":
            G[(r["sport"], r["game_id"], r["team"])] = r
            if r["home_away"] == "home":
                G[(r["sport"], r["game_id"], "*")] = r
        else:
            P[(r["sport"], r["game_id"], r["player_id"])] = r
    slip = {}
    for l in legs:
        if l.get("engine") == "dabble16":
            slip[l.get("slip_id")] = slip.get(l.get("slip_id"), 0) + 1
    out = []
    for l in legs:
        app = l["sport"] in ("NBA", "NCAAB")
        s = G.get((l["sport"], l["game_id"], l.get("team") or "*")) if app else None
        p = P.get((l["sport"], l["game_id"], l.get("player_id"))) if app and l.get("player_id") is not None else None
        src = (p or {}).get("flags") or (s or {}).get("flags") or []
        flags = []
        for f in src:
            if f in POINTS_ONLY:
                keep = l["market"] == "player_points"
            elif f == "NCAAB_NO_OVER_LOW_TRANSITION":
                keep = l["market"] == "game_total" and l["side"] == "no" and (l.get("ask") or 0) >= 0.9
            else:
                keep = True
            if keep:
                flags.append(f)
        audit = []
        if l["engine"] == "kalshi" and l["market"].startswith("player_") and l["side"] == "yes" and l.get("protected") is not True:
            audit.append("PROT_REQUIRED_MISSING")
        if l["engine"] == "dabble16" and slip.get(l.get("slip_id")) != 16:
            audit.append("DABBLE_SLIP_NOT_16")
        if "LISTED_OUT" in flags:
            audit.append("PLAYER_LISTED_OUT")
        if not app:
            audit.append("FEED_NOT_APPLICABLE")
        elif s is None:
            audit.append("NO_FEED_ROW")
        elif s["status"] == "OK_STALE":
            audit.append("STALE_FEED")
        elif s["status"] != "OK":
            audit.append("THIN_FEED")
        if "PROT_REQUIRED_MISSING" in audit or "DABBLE_SLIP_NOT_16" in audit:
            result = "FAIL_STANDING_RULE"
        else:
            result = "WARN" if "PLAYER_LISTED_OUT" in audit else "LOG_ONLY"
        feat = (p or {}).get("features") or {}
        out.append(dict(
            schema="cla253.poss.leg.v1", leg_key=l["leg_key"], engine=l["engine"], slip_id=l.get("slip_id"),
            sport=l["sport"], slate=l["slate"], game_id=l["game_id"], team=l.get("team"), player_id=l.get("player_id"),
            market=l["market"], side=l["side"], rung=l.get("rung"), ask=l.get("ask"), protected=l.get("protected") or False,
            feed_status="NOT_APPLICABLE" if not app else ("NO_FEED_ROW" if s is None else (p or s)["status"]),
            flags=flags,
            ctx=None if s is None else dict(
                opp_trd_rank=s["rank"]["opp_trd_rank"], tr_exp=s["matchup"]["tr_exp"], apl_g=s["matchup"]["apl_g"],
                poss_exp=s["matchup"]["poss_exp"], tr_g_pct=s["rank"]["tr_g_pct"], apl_g_pct=s["rank"]["apl_g_pct"],
                ptr=feat.get("ptr"), ptr_x=feat.get("ptr_x")),
            prob_adjustment=0, audit=audit, audit_result=result))
    return out


def postmortem(leg, box, player_box):
    """Stage D. leg: joined leg with p{rk, tr_exp, apl_g, poss_exp, gp, ptr}; box: realised tg row or None."""
    p = leg.get("p")
    if box is None or p is None:
        return dict(tags=["NO_BOX"], against_leg=[], verdict="NO_BOX", realised=None)
    R = dict(poss=box["n"], tr_share=box["tr"] / box["n"],
             apl_game=(box["ls"] + box["ols"]) / (box["ln"] + box["oln"]), ot=(box["ls"] + box["ols"]) > 3000,
             player_tr_pts=(player_box or {}).get("tpts"))
    pts = leg["mk"] == "player_points"
    rules = [("PACE_SHORTFALL", R["apl_game"] - p["apl_g"] >= 0.6), ("PACE_SURPLUS", R["apl_game"] - p["apl_g"] <= -0.6),
             ("OVERTIME", R["ot"]), ("TRANSITION_SHORTFALL", R["tr_share"] - p["tr_exp"] <= -0.045),
             ("TRANSITION_SURPLUS", R["tr_share"] - p["tr_exp"] >= 0.045),
             ("PLAYER_TRANSITION_DRY", pts and p.get("gp", 0) >= 10 and p.get("ptr") is not None
              and p["ptr"] >= 0.2 and R["player_tr_pts"] == 0),
             ("PLAYER_TRANSITION_SPIKE", pts and R["player_tr_pts"] is not None and R["player_tr_pts"] >= 8)]
    tags = [n for n, hit in rules if hit]
    adverse = (("PACE_SHORTFALL", "TRANSITION_SHORTFALL", "PLAYER_TRANSITION_DRY") if leg["side"] == "yes"
               else ("PACE_SURPLUS", "OVERTIME", "TRANSITION_SURPLUS", "PLAYER_TRANSITION_SPIKE"))
    against = [t for t in tags if t in adverse]
    if leg.get("hit") == 1:
        verdict = "HIT"
    elif leg.get("hit") is None:
        verdict = "UNGRADED"
    else:
        verdict = "MISS_POSSESSION_CONTEXT" if against else "MISS_NOT_POSSESSION"
    return dict(tags=tags, against_leg=against, verdict=verdict,
                realised=dict(poss=R["poss"], tr_share=r4(R["tr_share"]), apl_game=r4(R["apl_game"]),
                              overtime=R["ot"], player_tr_pts=R["player_tr_pts"]))


def read_jsonl(path):
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def close_enough(a, b, tol=1e-9):
    if isinstance(a, dict) and isinstance(b, dict):
        return set(a) == set(b) and all(close_enough(a[k], b[k], tol) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(close_enough(x, y, tol) for x, y in zip(a, b))
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool):
        return abs(a - b) <= tol
    return a == b


def selftest(folder):
    """Compare every stage with the jq goldens. Returns a dict of stage -> bool."""
    j = lambda name: os.path.join(folder, name)  # noqa: E731
    res = {}
    got_a = []
    for name in ("fixture_summary_nba.json", "fixture_summary_ncaab.json"):
        with open(j(name)) as fh:
            got_a += stage_a(json.load(fh))
    res["stage_a"] = close_enough(got_a, read_jsonl(j("out_stage_a.jsonl")))
    got_b = stage_b(read_jsonl(j("fixture_rows.jsonl")))
    res["stage_b"] = close_enough(got_b, read_jsonl(j("out_stage_b.jsonl")))
    got_c = [{k: v for k, v in r.items() if k != "built_at_utc"} for r in stage_c(got_b)]
    res["stage_c"] = close_enough(got_c, read_jsonl(j("out_stage_c.jsonl")))
    got_e = annotate_legs(read_jsonl(j("out_stage_c.jsonl")), read_jsonl(j("fixture_legs_prebet.jsonl")))
    res["stage_e"] = close_enough(got_e, read_jsonl(j("out_stage_e.jsonl")))
    return res


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--selftest":
        result = selftest(sys.argv[2])
        print(json.dumps(result, indent=2))
        sys.exit(0 if all(result.values()) else 1)
    print(__doc__)
