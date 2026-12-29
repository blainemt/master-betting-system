"""CLA-762 pass 2b: NCAAF bowl ladder quote paths -> graded legs (read-only).

Inputs (read-only):
  research/ncaaf_specialist/ladder_log/ladders_*.csv.gz   (Kalshi public quotes, 45-min passes)
  data/raw/cfb/games.jsonl                                 (ESPN final scores, kickoff)
Output:
  CLA-762_scripts/ncaaf762_paths.jsonl : one row per (market ticker) with event, series, strike,
      kickoff, the pregame tight quote path [(t, mid, width)] and the graded YES outcome.
Holdout: only events whose kickoff is before 2026-12-27 00:00 PT (08:00Z) are graded.
"""
import gzip, json, glob, os, re, collections
from datetime import datetime, timezone, timedelta

ROOT = "/workspace/master-betting"
OUT = os.path.dirname(os.path.abspath(__file__)) + "/ncaaf762_paths.jsonl"
SEAL = datetime(2026, 12, 27, 8, 0, tzinfo=timezone.utc)
MON = {"JAN": 1, "DEC": 12, "NOV": 11}

games = [json.loads(l) for l in open(ROOT + "/data/raw/cfb/games.jsonl")]
by_date = collections.defaultdict(list)
for g in games:
    if not g.get("completed") or len(g.get("teams", [])) != 2:
        continue
    ko = datetime.strptime(g["kickoff"], "%Y-%m-%dT%H:%MZ").replace(tzinfo=timezone.utc)
    g["_ko"] = ko
    for d in (-1, 0, 1):
        by_date[(ko + timedelta(days=d) - timedelta(hours=8)).date()].append(g)

ALIAS = {"IND": "IU", "IU": "IND", "MIA": "MIAMI", "TTU": "TTU", "FRES": "FRES", "USAF": "AF", "AFA": "AF",
         "ULL": "UL","MTU": "MTSU", "MTST": "MTST", "UNT": "UNT", "BUFF": "BUFF",
         "DELM": "DEL", "OH": "OHIO", "GASO": "GASO", "LIB": "LIB", "UNM": "UNM", "ORST": "ORST",
         "TXST": "TXST", "WMU": "WMU", "APP": "APP", "SFA": "SFA", "PEAY": "PEAY", "PV": "PV",
         "SCST": "SCST", "SDAK": "SDAK", "TARL": "TAR", "YSU": "YSU", "SDST": "SDST", "KENN": "KENN",
         "TLSA": "TLSA", "CIN": "CIN", "ALA": "ALA", "CONN": "CONN", "FAU": "FAU", "BYU": "BYU",
         "BSU": "BOIS", "JVST": "JXST", "TEX": "TEX", "IOWA": "IOWA", "TENN": "TENN", "SDSU": "SDSU", "UNLV": "UNLV",
         "WYO": "WYO", "TULN": "TULN", "UTSA": "UTSA", "STAN": "STAN", "ASU": "ASU", "WASH": "WASH",
         "TOL": "TOL", "MER": "MER", "NAVY": "NAVY", "ARMY": "ARMY", "ILL": "ILL", "UNC": "UNC",
         "JMU": "JMU", "PITT": "PITT", "MINN": "MINN", "UCF": "UCF", "MRSH": "MRSH", "CMU": "CMU",
         "UVA": "UVA", "NW": "NU"}


def norm(a):
    return re.sub(r"[^A-Z]", "", (a or "").upper())


def match_event(tok):
    """tok like 26DEC19IOWATENN -> ESPN game dict or None. Two teams are concatenated; try every split."""
    m = re.match(r"(\d\d)([A-Z]{3})(\d\d)([A-Z]+)$", tok)
    if not m:
        return None, None
    yy, mon, dd, teams = m.groups()
    d = datetime(2000 + int(yy), MON[mon], int(dd)).date()
    cands = by_date.get(d, [])
    best = None
    for i in range(2, len(teams) - 1):
        a, h = teams[:i], teams[i:]
        for g in cands:
            ab = {norm(t["abbr"]) for t in g["teams"]}
            ok_a = a in ab or ALIAS.get(a) in ab or any(x.startswith(a) or a.startswith(x) for x in ab if len(x) >= 2)
            ok_h = h in ab or ALIAS.get(h) in ab or any(x.startswith(h) or h.startswith(x) for x in ab if len(x) >= 2)
            if ok_a and ok_h:
                gd = (g["_ko"] - timedelta(hours=8)).date()
                score = (0 if gd == d else 1)
                if best is None or score < best[0]:
                    best = (score, g, (a, h))
    if best:
        return best[1], best[2]
    return None, None


def team_score(g, code, split):
    """Return (score_of_team, score_of_opponent) for a Kalshi team code."""
    a, h = split
    ab = [(norm(t["abbr"]), t) for t in g["teams"]]

    def find(c):
        for x, t in ab:
            if x == c or ALIAS.get(c) == x:
                return t
        for x, t in ab:
            if x.startswith(c) or c.startswith(x):
                return t
        return None
    t = find(code)
    if t is None:
        return None
    o = [u for _, u in ab if u is not t][0]
    return t["score"], o["score"]


paths = collections.defaultdict(list)
meta = {}
files = sorted(glob.glob(ROOT + "/research/ncaaf_specialist/ladder_log/ladders_*.csv.gz"))
for f in files:
    ts = None
    try:
        fh = gzip.open(f, "rt")
        for line in fh:
            line = line.strip()
            if line.startswith("#pass"):
                ts = datetime.strptime(line.split(",")[1], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
                continue
            p = line.split(",")
            if len(p) < 7 or ts is None:
                continue
            tk, strike, bid, ask = p[0], p[1], p[2], p[3]
            try:
                bid, ask = int(bid), int(ask)
            except ValueError:
                continue
            paths[tk].append((ts.timestamp(), bid, ask))
            if tk not in meta:
                meta[tk] = strike
    except (EOFError, OSError):
        pass  # truncated tail of a live gzip stream: keep what was read

n_out = 0
unmatched = collections.Counter()
with open(OUT, "w") as out:
    for tk, q in paths.items():
        parts = tk.split("-")
        ser, ev = parts[0], parts[1]
        g, split = match_event(ev)
        if g is None:
            unmatched[ev] += 1
            continue
        if g["_ko"] >= SEAL:
            continue
        home = [t for t in g["teams"] if t["home"]][0]
        away = [t for t in g["teams"] if not t["home"]][0]
        tot = home["score"] + away["score"]
        strike = meta[tk]
        y = None
        if ser == "KXNCAAFGAME":
            sc = team_score(g, parts[2], split)
            if sc:
                y = int(sc[0] > sc[1])
        elif ser == "KXNCAAFTOTAL":
            y = int(tot > float(strike))
        elif ser == "KXNCAAFSPREAD":
            code = re.sub(r"\d+$", "", parts[2])
            sc = team_score(g, code, split)
            if sc:
                y = int(sc[0] - sc[1] > float(strike))
        elif ser == "KXNCAAFTEAMTOTAL":
            code = re.sub(r"\d+$", "", parts[2])
            sc = team_score(g, code, split)
            if sc:
                y = int(sc[0] > float(strike))
        if y is None:
            continue
        ko = g["_ko"].timestamp()
        q = sorted(set(q))
        pre = [(t, (b + a) / 200.0, (a - b) / 100.0, b / 100.0) for t, b, a in q if t < ko]
        inplay = [(t, (b + a) / 200.0, (a - b) / 100.0, b / 100.0) for t, b, a in q if t >= ko]
        out.write(json.dumps({"tk": tk, "ser": ser, "ev": ev, "espn": g["event"], "strike": strike,
                              "ko": ko, "y": y, "pre": pre, "inplay_n": len(inplay),
                              "inplay_first": inplay[0] if inplay else None}) + "\n")
        n_out += 1
print("markets written", n_out, "unmatched events", dict(unmatched))
