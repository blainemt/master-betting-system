"""CLA-411 p04: build the tagged NFL ticket-leg panel (read-only inputs, writes only into CLA-411_scripts/).

Inputs (all read-only):
  data/real_kalshi_combos.jsonl                     graded combo legs (row_type == leg_grades) + placement rows
  data/_guardian_backfill/2026-12-26/nfl/*.csv(.gz) 2026 nflverse games, weekly roster, weekly player stats, play-by-play
  CLA-317_scripts/sctx.json, mctx.json              expected-starter scramble context, defence man-rate context
Outputs:
  CLA-411_scripts/nfl_legs.jsonl     one row per (ticket, leg)
  CLA-411_scripts/team_game.jsonl    2026 team-game realised scramble table from true qb_scramble flags
Timing guard: legs for games dated 2026-12-27 or later are dropped before any grade is read.
"""
import csv, gzip, json, re, collections, datetime

ROOT = "/workspace/master-betting/"
B = ROOT + "data/_guardian_backfill/2026-12-26/nfl/"
S317 = ROOT + "research/claude_architect/reports/CLA-317_scripts/"
OUT = ROOT + "research/claude_architect/reports/CLA-411_scripts/"
CUTOFF = "2026-12-27"
MON = dict(JAN=1, FEB=2, MAR=3, APR=4, MAY=5, JUN=6, JUL=7, AUG=8, SEP=9, OCT=10, NOV=11, DEC=12)
K2N = {"LAR": "LA", "JAC": "JAX", "WSH": "WAS"}

# ---------- nflverse 2026 tables ----------
games = {}
by_date_teams = {}
for g in csv.DictReader(open(B + "nfl_games.csv")):
    if g["season"] != "2026":
        continue
    games[g["game_id"]] = g
    by_date_teams[(g["gameday"], frozenset([g["away_team"], g["home_team"]]))] = g
NFLTEAMS = set()
for g in games.values():
    NFLTEAMS.update([g["away_team"], g["home_team"]])
KTEAMS = NFLTEAMS | set(K2N)

roster = collections.defaultdict(list)  # (team, jersey) -> rows
for r in csv.DictReader(open(B + "roster_weekly_2026.csv")):
    roster[(r["team"], r["jersey_number"])].append(r)

week = {}  # (game_id, player_id) -> stats
for r in csv.DictReader(open(B + "nfl_week_2026.csv")):
    week[(r["game_id"], r["player_id"])] = r

# true scramble table from play-by-play
tg = collections.defaultdict(lambda: dict(db=0, scr=0, scr_yds=0.0, qb_db=collections.Counter(), qb_scr=collections.Counter(), qb_scr_yds=collections.Counter()))
with gzip.open(B + "play_by_play_2026.csv.gz", "rt") as f:
    for p in csv.DictReader(f):
        if not p["posteam"]:
            continue
        t = tg[(p["game_id"], p["posteam"])]
        if p["qb_dropback"] == "1":
            t["db"] += 1
            qid = p["passer_player_id"] or p["rusher_player_id"] or p["sack_player_id"]
            pid = p["passer_id"] or p["rusher_id"] or ""
            if pid:
                t["qb_db"][pid] += 1
        if p["qb_scramble"] == "1":
            t["scr"] += 1
            y = float(p["rushing_yards"] or 0)
            t["scr_yds"] += y
            pid = p["rusher_id"] or p["passer_id"] or ""
            if pid:
                t["qb_scr"][pid] += 1
                t["qb_scr_yds"][pid] += y
with open(OUT + "team_game.jsonl", "w") as fo:
    for (gid, tm), t in sorted(tg.items()):
        top = t["qb_db"].most_common(1)
        qid = top[0][0] if top else None
        fo.write(json.dumps(dict(game_id=gid, team=tm, db=t["db"], scr=t["scr"], scr_yds=t["scr_yds"], qb=qid,
                                 qb_db=top[0][1] if top else 0, qb_scr=t["qb_scr"].get(qid, 0),
                                 qb_scr_yds=t["qb_scr_yds"].get(qid, 0.0))) + "\n")

sctx = json.load(open(S317 + "sctx.json"))["ctx"]
mctx = json.load(open(S317 + "mctx.json"))

# ---------- placement rows (time) ----------
placed_at = {}
graded = {}
for line in open(ROOT + "data/real_kalshi_combos.jsonl"):
    try:
        r = json.loads(line)
    except Exception:
        continue
    tk = r.get("mve") or r.get("ticker") or r.get("market_ticker")
    if not tk or not str(tk).startswith("KXMVE"):
        continue
    ts = r.get("placed_at") or r.get("ts_pt") or r.get("created_time")
    if r.get("row_type") != "leg_grades" and ts and tk not in placed_at:
        placed_at[tk] = (ts, r.get("tag") or r.get("ticket_id"), r.get("stake") or r.get("all_in") or r.get("allin"))
    if r.get("row_type") == "leg_grades" and isinstance(r.get("legs"), list):
        prev = graded.get(tk)
        if prev is None or str(r.get("graded_at")) >= str(prev.get("graded_at")):
            graded[tk] = r


def kdate(code):
    m = re.match(r"(\d\d)([A-Z]{3})(\d\d)", code)
    return "20%s-%02d-%s" % (m.group(1), MON[m.group(2)], m.group(3)) if m else None


def split_teams(s):
    for i in range(2, 4):
        a, b = s[:i], s[i:]
        if a in KTEAMS and b in KTEAMS:
            return a, b
    return None


def to_dt(ts):
    try:
        x = datetime.datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        if x.tzinfo is None:
            return None
        return x.astimezone(datetime.timezone.utc)
    except Exception:
        return None


def kickoff_utc(g):
    # nflverse gametime is US Eastern; December/November games are EST (UTC-5)
    try:
        d = datetime.datetime.strptime(g["gameday"] + " " + g["gametime"], "%Y-%m-%d %H:%M")
    except Exception:
        return None
    off = 4 if d.month in (9, 10) or (d.month == 11 and d.day < 2) else 5
    return (d + datetime.timedelta(hours=off)).replace(tzinfo=datetime.timezone.utc)


STAT = {"KXNFLRSHYDS": "rushing_yards", "KXNFLRECYDS": "receiving_yards", "KXNFLREC": "receptions",
        "KXNFLPASSYDS": "passing_yards", "KXNFLPASSTDS": "passing_tds", "KXNFLPASSCOMP": "completions",
        "KXNFLPASSINT": "passing_interceptions", "KXNFLRRYDS": None, "KXNFLTD": None}

rows = []
unmatched = collections.Counter()
for tk, r in graded.items():
    legs = [g for g in r["legs"] if isinstance(g, dict)]
    nfl = [g for g in legs if (g.get("market_ticker") or "").startswith("KXNFL")]
    if not nfl:
        continue
    pa = placed_at.get(tk, (None, None, None))
    # ticket-level counts over all legs (any sport)
    oc = collections.Counter(g.get("outcome") for g in legs)
    for g in nfl:
        mt = g["market_ticker"]
        parts = mt.split("-")
        series = parts[0]
        base = series[:-4] if series.endswith("PROT") else series
        ev = parts[1] if len(parts) > 1 else ""
        date = kdate(ev)
        if not date or date >= CUTOFF:
            continue
        tt = split_teams(ev[7:])
        gm = None
        if tt:
            gm = by_date_teams.get((date, frozenset(K2N.get(x, x) for x in tt)))
        row = dict(ticket=tk, tag=pa[1], placed=pa[0], stake=pa[2], date=date, mt=mt, series=series, base=base,
                   prot=series.endswith("PROT"), side=g.get("side"), ask=g.get("side_ask"), model_p=g.get("model_p"),
                   cal=g.get("cal_use") if g.get("cal_use") is not None else g.get("p_cal"), outcome=g.get("outcome"),
                   t_legs=len(legs), t_miss=oc.get("miss", 0), t_void=oc.get("void", 0), t_hit=oc.get("hit", 0),
                   t_unf=sum(v for k, v in oc.items() if k not in ("hit", "miss", "void")), n_nfl=len(nfl))
        if gm:
            row["game_id"] = gm["game_id"]
            row["week"] = int(gm["week"])
            ko = kickoff_utc(gm)
            pt = to_dt(pa[0])
            row["in_game"] = (pt > ko) if (pt and ko) else None
            row["mins_before_ko"] = round((ko - pt).total_seconds() / 60) if (pt and ko) else None
            row["close_total"] = float(gm["total_line"]) if gm["total_line"] else None
            row["close_spread_home"] = float(gm["spread_line"]) if gm["spread_line"] else None
            row["final_total"] = int(gm["away_score"]) + int(gm["home_score"]) if gm["away_score"] else None
        else:
            unmatched[base] += 1
        # player legs
        if len(parts) >= 4 and base in STAT and gm:
            pc = parts[2]
            team_k = None
            for t in sorted(tt, key=len, reverse=True):
                if pc.startswith(t):
                    team_k = t
                    break
            m = re.match(r"([A-Z]+?)(\d+)$", pc[len(team_k):]) if team_k else None
            if m:
                team = K2N.get(team_k, team_k)
                namecode, jersey = m.group(1), m.group(2)
                cands = roster.get((team, jersey), [])
                pick = None
                for c in cands:
                    ln = re.sub(r"[^A-Z]", "", (c["last_name"] or "").upper())
                    if namecode[1:].startswith(ln[:6]) or ln.startswith(namecode[1:][:6]):
                        pick = c
                if pick is None and cands:
                    pick = cands[-1]
                if pick:
                    row.update(player=pick["full_name"], pid=pick["gsis_id"], pos=pick["position"], team=team)
                    opp = gm["home_team"] if team == gm["away_team"] else gm["away_team"]
                    row["opp"] = opp
                    row["line"] = float(parts[3]) if re.match(r"^\d+(\.\d+)?$", parts[3]) else None
                    st = week.get((gm["game_id"], pick["gsis_id"]))
                    if STAT[base] and st:
                        row["actual"] = float(st[STAT[base]] or 0)
                    if st:
                        row["box"] = dict(att=st["attempts"], car=st["carries"], ry=st["rushing_yards"], py=st["passing_yards"], tg=st["targets"], rec=st["receptions"])
            else:
                unmatched["parse_" + base] += 1
        elif gm and base in ("KXNFLSPREAD", "KXNFLGAME", "KXNFLTEAMTOTAL"):
            tcode = parts[2] if len(parts) > 2 else ""
            tm = None
            for t in tt:
                if tcode.startswith(t):
                    tm = K2N.get(t, t)
            row["team"] = tm
            if tm:
                row["opp"] = gm["home_team"] if tm == gm["away_team"] else gm["away_team"]
        # context for own team and opponent
        if gm and row.get("team"):
            for who, key in (("own", row["team"]), ("opp", row.get("opp"))):
                if not key:
                    continue
                c = sctx.get(gm["game_id"] + "|" + key)
                if c:
                    row[who + "_qb"] = c.get("eqn")
                    row[who + "_sr8"] = c.get("sr8")
                    row[who + "_sbk"] = c.get("sbk")
                    row[who + "_top10"] = c.get("top10")
                t = tg.get((gm["game_id"], key))
                if t:
                    row[who + "_scr"] = t["scr"]
                    row[who + "_db"] = t["db"]
                    top = t["qb_db"].most_common(1)
                    row[who + "_qbscr"] = t["qb_scr"].get(top[0][0], 0) if top else None
                    row[who + "_qbscr_yds"] = t["qb_scr_yds"].get(top[0][0], 0) if top else None
            dm = mctx["prev"].get("2026|" + (row.get("opp") or ""))
            row["opp_def_man_z"] = dm["z"] if dm else None  # defence faced by this team's offence
            om = mctx["prev"].get("2026|" + row["team"])
            row["own_def_man_z"] = om["z"] if om else None
        if gm and base == "KXNFLTOTAL":
            a, h = gm["away_team"], gm["home_team"]
            for who, key in (("away", a), ("home", h)):
                c = sctx.get(gm["game_id"] + "|" + key)
                if c:
                    row[who + "_sbk"] = c.get("sbk")
                    row[who + "_sr8"] = c.get("sr8")
                d = mctx["prev"].get("2026|" + (h if key == a else a))
                row[who + "_faces_man_z"] = d["z"] if d else None
        rows.append(row)

with open(OUT + "nfl_legs.jsonl", "w") as fo:
    for r_ in rows:
        fo.write(json.dumps(r_) + "\n")
print("graded tickets", len(graded), "nfl legs", len(rows), "unmatched", dict(unmatched))
print("tickets with nfl", len(set(r_["ticket"] for r_ in rows)))
print(collections.Counter((r_["base"], r_.get("pos")) for r_ in rows).most_common(40))
print(collections.Counter(r_["date"][:7] for r_ in rows))
print("sctx 2026 rows", sum(1 for k in sctx if k.startswith("2026_")), "max week", max((int(k[5:7]) for k in sctx if k.startswith("2026_")), default=None))
