"""CLA-776 a1: build the placed-leg panel used by every later pass.

Inputs (all read-only, no database):
  CLA-732_scripts/pl732.jsonl     graded placed ticket-legs Dec 1-26 (CLA-732)
  CLA-765_scripts/l765.jsonl      same legs with placement-time mid, 60-min steam, lead, news-in-flight flags
  data/predictions/nba_2026-12-DD[_HHMM].json   production NBA forecast snapshots (pmf per market)
Output:
  CLA-776_scripts/p776.jsonl      one row per ticket-leg (sealed Dec 27+ ticker legs removed)
"""
import json, glob, os, re, datetime as dt, bisect

R = "/workspace/master-betting/research/claude_architect/reports"
ROOT = "/workspace/master-betting"
OUT = f"{R}/CLA-776_scripts/p776.jsonl"

MON = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6, "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12}
TOK = re.compile(r"-(\d\d)([A-Z]{3})(\d\d)")


def ticker_date(tk):
    m = TOK.search(tk)
    if not m:
        return None
    return dt.date(2000 + int(m.group(1)), MON[m.group(2)], int(m.group(3)))


def iso_epoch(s):
    s = s.replace("Z", "+00:00")
    return dt.datetime.fromisoformat(s).timestamp()


STAT_MK = {"KXNBAREB": "player_rebounds", "KXNBAAST": "player_assists", "KXNBAPTS": "player_points",
           "KXNBA3PT": "player_threes", "KXNBAPRA": "player_points_rebounds_assists"}

# ---- NBA forecast snapshots (slate dates <= Dec 26 only)
snaps = {}  # date -> sorted list of (generated_epoch, path)
for p in glob.glob(f"{ROOT}/data/predictions/nba_2026-12-*.json"):
    b = os.path.basename(p)
    d = b[4:14]
    if d > "2026-12-26":
        continue
    snaps.setdefault(d, []).append(p)
snap_meta = {}
cache = {}


def load(p):
    if p not in cache:
        try:
            cache[p] = json.load(open(p))
        except Exception:
            cache[p] = None
    return cache[p]


for d, ps in snaps.items():
    rows = []
    for p in ps:
        j = load(p)
        if not j or "generated" not in j:
            continue
        rows.append((iso_epoch(j["generated"]), p))
    rows.sort()
    snap_meta[d] = rows


def pick_snapshot(d, t):
    rows = snap_meta.get(d) or []
    if not rows:
        return None, None
    if t is None:
        return rows[-1][1], "last_of_day"
    i = bisect.bisect_right([r[0] for r in rows], t) - 1
    if i < 0:
        return None, None
    return rows[i][1], "asof"


def norm(n):
    return re.sub(r"[^a-z]", "", (n or "").lower())


name_index = {}


def player_lookup(p, name):
    if p not in name_index:
        j = load(p)
        name_index[p] = {norm(v.get("display") or k): v for k, v in (j or {}).get("players", {}).items()}
        for k, v in (j or {}).get("players", {}).items():
            name_index[p].setdefault(norm(k), v)
    # Dec 17+ ledger `pl` reads "Name: 6+ rebounds (NO)"; keep the name part only.
    return name_index[p].get(norm((name or "").split(":")[0]))


# ---- live/steam/news fields from l765 keyed by (ticket, ticker, side)
live = {}
for r in map(json.loads, open(f"{R}/CLA-765_scripts/l765.jsonl")):
    live[(r["ticket"], r["tk"], r["sd"])] = r

out = []
sealed = 0
for r in map(json.loads, open(f"{R}/CLA-732_scripts/pl732.jsonl")):
    tkr, side = r["l"].rsplit(":", 1)
    td = ticker_date(tkr)
    if td is not None and td >= dt.date(2026, 12, 27):
        sealed += 1
        continue
    o = {k: r[k] for k in ("tk", "d", "s", "l", "mk", "side", "pl", "prot", "a", "y", "pt", "ptsrc", "mp_t", "cal")}
    o["ticker"] = tkr
    m = re.search(r"-(\d+)$", tkr)
    o["line"] = int(m.group(1)) if m else None
    lv = live.get((r["tk"], tkr, side))
    if lv:
        o.update({"T": lv.get("T"), "lead": lv.get("lead"), "mnow": lv.get("mnow"), "m60": lv.get("m60"),
                  "qc": lv.get("qc"), "tmK": lv.get("tmK"), "tmN": lv.get("tmN"), "nkall": lv.get("nkall"),
                  "rw1": lv.get("rw1"), "live020": lv.get("live020"), "cls765": lv.get("cls"), "b": lv.get("b"),
                  "p2": lv.get("p2"), "game": lv.get("game"), "st": lv.get("st")})
    # Time base (verified in a1): pl732 `pt` is wall clock read as UTC (jq mktime ignores %z), on every
    # date and both sources (`leg`, `tl2`), so true epoch = pt + 28800. l765 `T` is a true epoch on
    # Dec 3-22 and part of Dec 23, but wall clock as UTC on Dec 25-26 (T == pt there). `lead` is logged
    # minutes to start and is correct everywhere (tip - true placement - lead == 0 on 1,537 NBA legs).
    if o.get("pt"):
        t = o["pt"] + 28800
        o["t_src"] = "pt+8h"
    elif o.get("T"):
        t = o["T"] + (28800 if r["d"] >= "2026-12-25" else 0)
        o["t_src"] = "T" if r["d"] < "2026-12-25" else "T+8h"
    else:
        t = None
        o["t_src"] = None
    o["t"] = t
    # NBA forecast join
    if r["s"] == "nba" and r["pl"] and r["mk"] in STAT_MK and o["line"] is not None:
        p, how = pick_snapshot(r["d"], t)
        if p:
            v = player_lookup(p, r["pl"])
            if v:
                mk = v.get("markets", {}).get(STAT_MK[r["mk"]])
                o["fc_file"] = os.path.basename(p)
                o["fc_how"] = how
                o["inj"] = v.get("injury_effective_status")
                o["inj_age_tip"] = v.get("injury_age_min_at_tip")
                o["tip"] = v.get("game_tip_utc")
                o["proj_min"] = v.get("projected_minutes_adjusted") or v.get("projected_minutes")
                if mk and mk.get("pmf"):
                    pmf = mk["pmf"]
                    N = o["line"]
                    pyes = sum(pmf[N:]) if N < len(pmf) else 0.0
                    cum, med = 0.0, None
                    for i, q in enumerate(pmf):
                        cum += q
                        if cum >= 0.5:
                            med = i
                            break
                    o["fc_mean"] = mk.get("mean")
                    o["fc_sd"] = mk.get("predictive_sd")
                    o["fc_med"] = med
                    o["fc_pyes"] = pyes
                    o["fc_pside"] = pyes if side == "yes" else 1 - pyes
    out.append(o)

with open(OUT, "w") as f:
    for o in out:
        f.write(json.dumps(o) + "\n")
print("rows", len(out), "sealed_removed", sealed)
nba_no = [o for o in out if o["s"] == "nba" and o["side"] == "no" and o["mk"] in STAT_MK]
print("nba player NO prop legs", len(nba_no), "with forecast", sum(1 for o in nba_no if "fc_pside" in o))
print("with live join", sum(1 for o in out if "lead" in o))
