"""Guardian finals backfill, Dec 15 2026 (requested by Grok Bot).
Writes ONLY under data/_guardian_backfill/2026-12-15/finals/. Reads data/raw and data/cbb read-only
to decide what is missing. Uses models/fetch_data.py nhl_one / nba_day / nba_one with RAW redirected here.
Rerunnable: existing files are kept (cached); a rerun adds games that have since gone final.
Usage (repo root): python3 data/_guardian_backfill/2026-12-15/finals/backfill.py
"""
import sys, os, json, csv, time, urllib.request
from datetime import date, datetime, timezone, timedelta

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
OUT = os.path.dirname(os.path.abspath(__file__))
assert OUT == os.path.join(REPO, "data", "_guardian_backfill", "2026-12-15", "finals"), OUT
os.chdir(REPO)
sys.path.insert(0, os.path.join(REPO, "models"))
import fetch_data as fd
fd.RAW = OUT  # redirect all fetch_data writes into this folder
assert os.path.abspath(fd.RAW) == OUT

PT = timezone(timedelta(hours=-8))
DAYS = [date(2026, 12, d) for d in range(11, 16)]
SB = os.path.join(OUT, "scoreboards")
for sub in ("scoreboards", "nba_box", "nhl_box", "nfl_summary", "cbb_summary"):
    os.makedirs(os.path.join(OUT, sub), exist_ok=True)

def get_raw(url):
    req = urllib.request.Request(url, headers={"User-Agent": "master-betting-research/0.1"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()

def save_scoreboard(name, url):
    fp = os.path.join(SB, name)
    raw = get_raw(url)
    j = json.loads(raw)
    open(fp, "wb").write(raw)
    return j

def pt_day(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(PT).date()

report = {"run_pt": datetime.now(PT).strftime("%Y-%m-%d %H:%M PT"), "leagues": {}}
manifest = []  # rows: league, date, id, matchup, status, saved, file, note

def add(lg, d, gid, matchup, status, saved, fp, note=""):
    manifest.append(dict(league=lg, date=str(d), id=str(gid), matchup=matchup, status=status,
                         saved=saved, file=os.path.relpath(fp, OUT) if fp else "", note=note))

# ---------------- scoreboards ----------------
espn = {"nba": "basketball/nba", "nhl": "hockey/nhl", "nfl": "football/nfl",
        "cbb": "basketball/mens-college-basketball"}
boards = {}
for lg, path in espn.items():
    for d in DAYS:
        extra = "&groups=50&limit=400" if lg == "cbb" else ""
        boards[(lg, d)] = save_scoreboard(f"espn_{lg}_{d:%Y%m%d}.json",
            f"https://site.api.espn.com/apis/site/v2/sports/{path}/scoreboard?dates={d:%Y%m%d}{extra}")
nhle = {d: save_scoreboard(f"nhle_score_{d:%Y-%m-%d}.json", f"https://api-web.nhle.com/v1/score/{d:%Y-%m-%d}") for d in DAYS}

def teams(e):
    c = e["competitions"][0]
    return " ".join(f"{t['team']['abbreviation']} {t.get('score','')}" for t in c["competitors"]), c["status"]["type"]

# ---------------- NBA (fetch_data.nba_day + nba_one, RAW redirected) ----------------
v2box = set(os.listdir("data/raw/nba_v2/box")) if os.path.isdir("data/raw/nba_v2/box") else set()
rawbox = set(os.listdir("data/raw/nba_box"))
for d in DAYS:
    finals = dict(fd.nba_day(d))
    for e in boards[("nba", d)].get("events", []):
        sc, st = teams(e)
        gid = e["id"]
        note = f"in data/raw/nba_v2/box: {gid + '.json' in v2box}; in data/raw/nba_box: {gid + '.json' in rawbox}"
        if gid in finals and st.get("completed"):
            fp = os.path.join(OUT, "nba_box", f"{gid}.json")
            r = fd.nba_one((gid, finals[gid]))
            ok = os.path.exists(fp)
            if ok:
                j = json.load(open(fp))
                if not j.get("players"):
                    ok = False; note += "; box has no players"
            add("nba", d, gid, f"{e['shortName']} | {sc}", st["name"], ok, fp if ok else None, f"{r}; {note}")
        else:
            add("nba", d, gid, f"{e['shortName']} | {sc}", st["name"], False, None, f"not final, skipped; {note}")
        time.sleep(0.2)

# ---------------- NHL (fetch_data.nhl_one, RAW redirected) ----------------
rawhl = set(os.listdir("data/raw/nhl_box"))
for d in DAYS:
    esp = {}
    for e in boards[("nhl", d)].get("events", []):
        esp[e["id"]] = e
    for g in nhle[d].get("games", []):
        gid = str(g["id"])
        matchup = f"{g['awayTeam']['abbrev']} @ {g['homeTeam']['abbrev']} {g['awayTeam'].get('score','')}-{g['homeTeam'].get('score','')}"
        note = f"in data/raw/nhl_box: {gid + '.json' in rawhl}"
        fp = os.path.join(OUT, "nhl_box", f"{gid}.json")
        if g.get("gameState") in ("OFF", "FINAL"):
            r = fd.nhl_one(gid)
            ok = os.path.exists(fp)
            add("nhl", d, gid, matchup, g.get("gameState"), ok, fp if ok else None, f"{r}; {note}")
        else:
            add("nhl", d, gid, matchup, g.get("gameState"), False, None, f"not final, skipped; {note}")
        time.sleep(0.2)

# ---------------- NFL (ESPN summary, same as finals_dec10/nfl_summary) ----------------
for d in DAYS:
    for e in boards[("nfl", d)].get("events", []):
        sc, st = teams(e)
        gid = e["id"]
        fp = os.path.join(OUT, "nfl_summary", f"{gid}.json")
        if st.get("completed"):
            if not os.path.exists(fp):
                open(fp, "wb").write(get_raw(f"https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event={gid}"))
            j = json.load(open(fp))
            comps = j.get("header", {}).get("competitions", [{}])[0]
            done = comps.get("status", {}).get("type", {}).get("completed")
            add("nfl", d, gid, f"{e['shortName']} | {sc}", st["name"], bool(done), fp, "summary completed" if done else "summary not completed")
        else:
            add("nfl", d, gid, f"{e['shortName']} | {sc}", st["name"], False, None, "not final, skipped")
        time.sleep(0.2)

# ---------------- NCAAB (ESPN summary + results table) ----------------
import pandas as pd
cg = pd.read_parquet("data/cbb/games.parquet", columns=["game_id", "final", "state"])
cg = {int(r.game_id): (bool(r.final), r.state) for r in cg.itertuples()}
cbb_sums = set(os.listdir("data/cbb/summaries"))
cbb_rows = []
for d in DAYS:
    for e in boards[("cbb", d)].get("events", []):
        sc, st = teams(e)
        gid = e["id"]
        c = e["competitions"][0]
        pq = cg.get(int(gid))
        note = f"games.parquet final={pq[0] if pq else 'absent'} state={pq[1] if pq else ''}; summary in data/cbb/summaries: {gid + '.json' in cbb_sums}"
        fp = os.path.join(OUT, "cbb_summary", f"{gid}.json")
        if st.get("completed"):
            if not os.path.exists(fp):
                try:
                    open(fp, "wb").write(get_raw(f"https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/summary?event={gid}"))
                except Exception as ex:
                    add("cbb", d, gid, f"{e['shortName']} | {sc}", st["name"], False, None, f"summary fetch error {ex}; {note}")
                    continue
            try:
                j = json.load(open(fp))
                hc = j.get("header", {}).get("competitions", [{}])[0]
                done = hc.get("status", {}).get("type", {}).get("completed")
            except Exception:
                done = False
            add("cbb", d, gid, f"{e['shortName']} | {sc}", st["name"], bool(done), fp, ("summary completed; " if done else "summary not completed; ") + note)
            home = next(t for t in c["competitors"] if t["homeAway"] == "home")
            away = next(t for t in c["competitors"] if t["homeAway"] == "away")
            def h1(t):
                ls = t.get("linescores") or []
                return ls[0].get("value") if ls else None
            cbb_rows.append(dict(game_id=int(gid), slate_date_pt=str(d), start_utc=e["date"],
                neutral=c.get("neutralSite"), periods=c["status"].get("period"), status=st["name"],
                home_id=int(home["team"]["id"]), home_abbr=home["team"].get("abbreviation"), home_name=home["team"].get("displayName"),
                home_score=home.get("score"), home_h1=h1(home),
                away_id=int(away["team"]["id"]), away_abbr=away["team"].get("abbreviation"), away_name=away["team"].get("displayName"),
                away_score=away.get("score"), away_h1=h1(away),
                games_parquet_final=pq[0] if pq else None))
        else:
            add("cbb", d, gid, f"{e['shortName']} | {sc}", st["name"], False, None, f"not final, skipped; {note}")
        time.sleep(0.15)

pd.DataFrame(cbb_rows).to_csv(os.path.join(OUT, "cbb_finals_from_espn.csv"), index=False)

# NFL results table from scoreboards
nfl_rows = []
for d in DAYS:
    for e in boards[("nfl", d)].get("events", []):
        c = e["competitions"][0]; st = c["status"]["type"]
        if not st.get("completed"): continue
        home = next(t for t in c["competitors"] if t["homeAway"] == "home")
        away = next(t for t in c["competitors"] if t["homeAway"] == "away")
        nfl_rows.append(dict(espn_id=e["id"], slate_date_pt=str(d), start_utc=e["date"], week=e.get("week", {}).get("number"),
            away=away["team"]["abbreviation"], away_score=away.get("score"), home=home["team"]["abbreviation"], home_score=home.get("score"), status=st["name"]))
pd.DataFrame(nfl_rows).to_csv(os.path.join(OUT, "nfl_finals_from_espn.csv"), index=False)

with open(os.path.join(OUT, "manifest.csv"), "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(manifest[0].keys())); w.writeheader(); w.writerows(manifest)

# summary
summ = {}
for m in manifest:
    k = (m["league"], m["date"])
    s = summ.setdefault(k, {"espn_games": 0, "final": 0, "saved": 0, "missing": []})
    s["espn_games"] += 1
    if m["saved"]: s["saved"] += 1
    if not m["note"].startswith("not final"): s["final"] += 1
    elif True: pass
    if not m["saved"]: s["missing"].append(f"{m['id']} {m['matchup']} ({m['status']})")
for (lg, d), s in sorted(summ.items()):
    print(lg, d, s)
json.dump({"run_pt": report["run_pt"], "summary": {f"{lg} {d}": s for (lg, d), s in sorted(summ.items())}},
          open(os.path.join(OUT, "summary.json"), "w"), indent=1)
print("run", report["run_pt"])
