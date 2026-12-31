#!/usr/bin/env python3
"""
Stage 1: Build Pre-Holdout (< 2026-12-28) 2x2 Causal Dataset & Fetch Real Game/Sports Data.
Strictly read-only on all SQLite DBs. Never touches holdout (>= 2026-12-28) for selection.
Caches external API calls in /tmp/causal_cache/.
"""
import csv
import glob
import json
import math
import os
import random
import re
import sqlite3
import time
import unicodedata
import urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path("/workspace/master-betting")
CACHE = Path("/tmp/causal_cache")
(CACHE / "espn_sb").mkdir(parents=True, exist_ok=True)
(CACHE / "espn_sum").mkdir(parents=True, exist_ok=True)
(CACHE / "nba_stats").mkdir(parents=True, exist_ok=True)

PRE_HOLDOUT_CUTOFF = "2026-12-28"
MONTHS = {
    "JAN": "01", "FEB": "02", "MAR": "03", "APR": "04", "MAY": "05", "JUN": "06",
    "JUL": "07", "AUG": "08", "SEP": "09", "OCT": "10", "NOV": "11", "DEC": "12",
}
DATE_RE = re.compile(r"-(2[567])(JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)(\d{2})")
GAME_RE = re.compile(r"-(?:2[567])(?:JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)\d{2}([A-Z0-9]+)")

NBA_HDRS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
    "Referer": "https://www.nba.com/",
    "Origin": "https://www.nba.com",
    "Accept": "application/json",
}
STD_HDRS = {"User-Agent": "Mozilla/5.0"}

def norm_name(s):
    if not s:
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode("ascii")
    s = re.sub(r"[^a-z0-9 ]+", "", s.lower()).strip()
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", s).strip()
    return re.sub(r"\s+", " ", s)

def tk_date(tk):
    m = DATE_RE.search(tk or "")
    return f"20{m.group(1)}-{MONTHS[m.group(2)]}-{m.group(3)}" if m else None

def tk_game_code(tk):
    m = GAME_RE.search(tk or "")
    return m.group(1) if m else None

def parse_sport_from_ticker(tk, fallback=""):
    s = (fallback or "").upper()
    if s in ("NBA", "NHL", "NFL", "NCAAB", "NCAAF", "MLB"):
        return s
    p = (tk or "").split("-")[0].upper()
    if "NCAAMB" in p or "CBB" in p: return "NCAAB"
    if "NCAAFB" in p or "CFB" in p: return "NCAAF"
    if "NBA" in p: return "NBA"
    if "NFL" in p: return "NFL"
    if "NHL" in p: return "NHL"
    if "MLB" in p: return "MLB"
    return "OTHER"

def parse_market_from_ticker(tk, series=""):
    p = (series or (tk or "").split("-")[0]).upper()
    prot = p.endswith("PROT")
    base = p[:-4] if prot else p
    if base.endswith("TEAMTOTAL"): return ("team_total", "TEAM_TOTAL", prot)
    if base.endswith("TOTAL"): return ("total", "TOTAL", prot)
    if base.endswith("SPREAD"): return ("spread", "SPREAD", prot)
    if base.endswith("GAME"): return ("moneyline", "ML", prot)
    for suf, st in [
        ("PRA", "PRA"), ("PTS", "PTS"), ("REB", "REB"), ("AST", "AST"),
        ("3PT", "3PM"), ("3PM", "3PM"), ("BLK", "BLK"), ("STL", "STL"),
        ("STOCK", "STOCK"), ("2D", "DD"), ("3D", "TD"), ("DD", "DD"), ("TD", "TD"),
        ("GOAL", "GOAL"), ("SOG", "SOG"),
        ("RECYDS", "REC_YDS"), ("RSHYDS", "RUSH_YDS"), ("RUSHYDS", "RUSH_YDS"),
        ("RRYDS", "RR_YDS"), ("PASSYDS", "PASS_YDS"), ("PASSTDS", "PASS_TD"),
        ("PASSINT", "PASS_INT"), ("REC", "REC"), ("ANYTD", "ANYTD"),
    ]:
        if base.endswith(suf):
            return ("player_prop", st, prot)
    return ("other", base, prot)

def parse_line(tk):
    if not tk:
        return None
    parts = tk.split("-")
    if len(parts) < 3:
        return None
    m = re.match(r"^[A-Z]*(-?\d+(?:\.\d+)?)$", parts[-1])
    return float(m.group(1)) if m else None

def parse_player_code(tk):
    # e.g. KXNBA3PT-26NOV20SACLAL-SACZLAVINE8-1 -> ("SAC", "ZLAVINE")
    parts = (tk or "").split("-")
    if len(parts) >= 4:
        mid = parts[2]
        # strip trailing jersey number
        mid_no_num = re.sub(r"\d+$", "", mid)
        if len(mid_no_num) >= 5:
            return mid_no_num[:3], mid_no_num[3:]
    return None, None

def ask_band(a):
    if a is None: return "unk"
    if a < 0.85: return "<0.85"
    if a < 0.88: return "0.85-0.88"
    if a < 0.91: return "0.88-0.91"
    if a < 0.94: return "0.91-0.94"
    return "0.94+"

def fetch_json(url, headers=STD_HDRS, timeout=12):
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))

# ---------------------------------------------------------
# 1. Load Taken Universe (Pre-Holdout < 2026-12-28)
# ---------------------------------------------------------
print("[1] Loading pre_holdout_ge85.jsonl...")
pre_rows = [json.loads(l) for l in open(ROOT / "research/leg_veto/pre_holdout_ge85.jsonl")]
taken_misses = [r for r in pre_rows if r["miss"] == 1]
taken_hits_all = [r for r in pre_rows if r["hit"] == 1]
print(f"  Taken pre-holdout: total={len(pre_rows)}, misses={len(taken_misses)}, hits={len(taken_hits_all)}")

# Stratified 1:1 matched random sample of hits
rng = random.Random(42)
by_k1 = defaultdict(list)
by_k2 = defaultdict(list)
by_k3 = defaultdict(list)
for h in taken_hits_all:
    ab = ask_band(h.get("side_ask"))
    by_k1[(h["sport"], h["market_cat"], h["stat"], ab)].append(h)
    by_k2[(h["sport"], h["market_cat"], ab)].append(h)
    by_k3[(h["sport"], ab)].append(h)
for d in (by_k1, by_k2, by_k3):
    for k in d:
        rng.shuffle(d[k])

used_hit_keys = set()
taken_hits_sample = []
for m in taken_misses:
    ab = ask_band(m.get("side_ask"))
    picked = None
    for d, k in [
        (by_k1, (m["sport"], m["market_cat"], m["stat"], ab)),
        (by_k2, (m["sport"], m["market_cat"], ab)),
        (by_k3, (m["sport"], ab)),
    ]:
        while d[k]:
            cand = d[k].pop()
            ck = (cand["ticker"], cand["side"])
            if ck not in used_hit_keys:
                used_hit_keys.add(ck)
                picked = cand
                break
        if picked:
            break
    if picked:
        taken_hits_sample.append(picked)
print(f"  Matched controls sampled: {len(taken_hits_sample)}")

# Build full taken_keys set from real_kalshi_combos.jsonl
taken_keys_all = set()
for l in open(ROOT / "data/real_kalshi_combos.jsonl"):
    try:
        j = json.loads(l)
    except Exception:
        continue
    if not isinstance(j, dict):
        continue
    for lg in (j.get("legs") or []):
        if not isinstance(lg, dict):
            continue
        tk = lg.get("ticker") or lg.get("market_ticker")
        sd = (lg.get("side") or "").lower()
        if tk and sd:
            taken_keys_all.add((tk, sd))

# ---------------------------------------------------------
# 2. Load Skipped Candidate Pool (Pre-Holdout < 2026-12-28)
# ---------------------------------------------------------
print("[2] Scanning pre-holdout prewarm_pool files (Dec 26-27)...")
prewarm_files = sorted(
    glob.glob(str(ROOT / "data/prewarm_pool/pool_20261226*.json"))
    + glob.glob(str(ROOT / "data/prewarm_pool/pool_20261227*.json"))
)
pool_pre = {}
drop_pre = {}
for fp in prewarm_files:
    try:
        j = json.load(open(fp))
    except Exception:
        continue
    for lg in (j.get("legs") or []):
        if not isinstance(lg, dict):
            continue
        tk = lg.get("ticker") or lg.get("market_ticker")
        sd = (lg.get("side") or "").lower()
        gd = tk_date(tk)
        if tk and sd and gd and gd < PRE_HOLDOUT_CUTOFF:
            # Keep the snapshot with non-null model_p if available, else latest
            prev = pool_pre.get((tk, sd))
            if prev is None or (prev.get("model_p") is None and lg.get("model_p") is not None):
                pool_pre[(tk, sd)] = lg
    dd = j.get("dropped_detail") or {}
    if isinstance(dd, dict):
        for stage, items in dd.items():
            if not isinstance(items, list):
                continue
            for it in items:
                if not isinstance(it, dict):
                    continue
                tk = it.get("ticker") or it.get("market_ticker")
                sd = (it.get("side") or "yes").lower()
                gd = tk_date(tk)
                if tk and gd and gd < PRE_HOLDOUT_CUTOFF:
                    drop_pre[(tk, sd)] = (stage, it)

skipped_raw = []
for (tk, sd), lg in pool_pre.items():
    if (tk, sd) in taken_keys_all:
        continue
    mp = lg.get("model_p")
    sa = lg.get("side_ask")
    ps = lg.get("prob_source") or ""
    if mp is None or ps == "NO_MODEL_P":
        reason = "no_model_p"
    elif mp < 0.85:
        reason = "model_below_floor"
    elif sa is not None and (sa > 0.95 or sa < 0.85):
        reason = "ask_out_of_band"
    elif sa is not None and mp < sa:
        reason = "model_below_ask"
    else:
        reason = "qualified_not_selected"
    skipped_raw.append({
        "ticker": tk, "side": sd, "game_date": tk_date(tk), "game_code": tk_game_code(tk),
        "sport": parse_sport_from_ticker(tk, lg.get("sport")),
        "series": lg.get("series") or tk.split("-")[0],
        "side_ask": sa, "model_p": mp, "prob_source": ps,
        "title": lg.get("title") or lg.get("market_title") or "",
        "skip_reason": reason, "skip_detail": ps,
    })

for (tk, sd), (stage, it) in drop_pre.items():
    if (tk, sd) in taken_keys_all or (tk, sd) in pool_pre:
        continue
    rs = it.get("reasons") or ([it.get("reason")] if it.get("reason") else [stage])
    detail = "; ".join(str(x) for x in rs if x)
    if stage == "dedupe":
        reason = "dropped_dedupe"
    elif stage == "prob_gate":
        reason = "dropped_prob_gate"
    elif stage == "tail_vet":
        reason = "dropped_tail_vet"
    elif stage == "injury_out":
        reason = "dropped_injury_out"
    else:
        reason = f"dropped_{stage}"
    skipped_raw.append({
        "ticker": tk, "side": sd, "game_date": tk_date(tk), "game_code": tk_game_code(tk),
        "sport": parse_sport_from_ticker(tk, it.get("sport")),
        "series": it.get("series") or tk.split("-")[0],
        "side_ask": it.get("side_ask"), "model_p": it.get("model_p"),
        "prob_source": it.get("prob_source") or "",
        "title": it.get("title") or "",
        "skip_reason": reason, "skip_detail": detail[:160],
    })

print(f"  Pre-holdout prewarm pool: total_in_pool={len(pool_pre)}, taken_from_pool={sum(1 for k in pool_pre if k in taken_keys_all)}, skipped_total={len(skipped_raw)}")
print("  Skipped reasons:", Counter(r["skip_reason"] for r in skipped_raw).most_common())

# Grade skipped legs via Kalshi public API (cached)
kalshi_cache_path = CACHE / "kalshi_markets.json"
kalshi_cache = json.load(open(kalshi_cache_path)) if kalshi_cache_path.exists() else {}
need_tk = sorted({r["ticker"] for r in skipped_raw if r["ticker"] not in kalshi_cache})
print(f"  Grading {len(need_tk)} uncached skipped tickers via Kalshi public API (cached={len(kalshi_cache)})...")

def fetch_kalshi_market(tk):
    url = f"https://api.elections.kalshi.com/trade-api/v2/markets/{tk}"
    for attempt in range(3):
        try:
            d = fetch_json(url, timeout=10)
            m = d.get("market") or {}
            return tk, {
                "result": (m.get("result") or "").lower(),
                "status": m.get("status"),
                "expiration_value": m.get("expiration_value"),
                "floor_strike": m.get("floor_strike"),
                "title": m.get("title"),
                "yes_sub_title": m.get("yes_sub_title"),
            }
        except Exception as e:
            if "429" in str(e):
                time.sleep(0.5 * (attempt + 1))
            else:
                time.sleep(0.15)
    return tk, {"result": "", "status": "err"}

if need_tk:
    with ThreadPoolExecutor(max_workers=12) as ex:
        futs = [ex.submit(fetch_kalshi_market, tk) for tk in need_tk]
        done = 0
        for f in as_completed(futs):
            tk, info = f.result()
            kalshi_cache[tk] = info
            done += 1
            if done % 250 == 0:
                print(f"    Kalshi graded {done}/{len(need_tk)}...", flush=True)
    json.dump(kalshi_cache, open(kalshi_cache_path, "w"))

skipped_graded = []
for r in skipped_raw:
    km = kalshi_cache.get(r["ticker"]) or {}
    res = km.get("result")
    if res not in ("yes", "no"):
        continue
    mcat, stat, prot = parse_market_from_ticker(r["ticker"], r["series"])
    hit = 1 if res == r["side"] else 0
    r.update({
        "market_cat": mcat, "stat": stat, "protected": prot,
        "line": km.get("floor_strike") if km.get("floor_strike") is not None else parse_line(r["ticker"]),
        "exp_val": km.get("expiration_value"),
        "title": r["title"] or km.get("title") or "",
        "yes_sub_title": km.get("yes_sub_title") or "",
        "outcome": "hit" if hit else "miss",
        "hit": hit, "miss": 1 - hit,
        "quadrant": "skipped_hit" if hit else "skipped_miss",
    })
    skipped_graded.append(r)

print(f"  Skipped graded: {len(skipped_graded)} (hits={sum(r['hit'] for r in skipped_graded)}, misses={sum(r['miss'] for r in skipped_graded)})")

# ---------------------------------------------------------
# 3. Unify 2x2 Leg List & Fetch ESPN Scoreboards + Summaries
# ---------------------------------------------------------
all_legs = []
for r in taken_misses:
    c = dict(r)
    c["quadrant"] = "taken_miss"
    c["skip_reason"] = "taken"
    c["skip_detail"] = ""
    all_legs.append(c)
for r in taken_hits_sample:
    c = dict(r)
    c["quadrant"] = "taken_hit"
    c["skip_reason"] = "taken"
    c["skip_detail"] = ""
    all_legs.append(c)
all_legs.extend(skipped_graded)

# Also tag Dec 26-27 taken legs from pre_holdout_ge85 for exact Dec 26-27 pool comparison
print(f"[3] Total unified 2x2 legs to enrich: {len(all_legs)}")
sport_dates = sorted({(r["sport"], r["game_date"]) for r in all_legs if r.get("sport") in ("NBA","NHL","NFL","NCAAB","NCAAF") and r.get("game_date")})
print(f"  Unique (sport, game_date) scoreboards to fetch: {len(sport_dates)}")

ESPN_PATHS = {
    "NBA": "basketball/nba",
    "NHL": "hockey/nhl",
    "NFL": "football/nfl",
    "NCAAB": "basketball/mens-college-basketball",
    "NCAAF": "football/college-football",
}

def fetch_espn_sb(sport, gdate):
    p = CACHE / "espn_sb" / f"{sport}_{gdate}.json"
    if p.exists():
        return (sport, gdate), json.load(open(p))
    ymd = gdate.replace("-", "")
    extra = "&groups=50&limit=350" if sport == "NCAAB" else ("&groups=80&limit=200" if sport == "NCAAF" else "&limit=100")
    url = f"https://site.api.espn.com/apis/site/v2/sports/{ESPN_PATHS[sport]}/scoreboard?dates={ymd}{extra}"
    try:
        j = fetch_json(url, timeout=15)
        json.dump(j, open(p, "w"))
        return (sport, gdate), j
    except Exception as e:
        return (sport, gdate), {"events": [], "err": str(e)}

scoreboards = {}
with ThreadPoolExecutor(max_workers=12) as ex:
    for k, j in ex.map(lambda sd: fetch_espn_sb(*sd), sport_dates):
        scoreboards[k] = j

# Build (sport, gdate) -> list of events with team abbreviations
TEAM_ALIASES = {
    "GSW": "GS", "SAS": "SA", "NYK": "NY", "NOP": "NO", "UTA": "UTAH", "WAS": "WSH",
    "PHX": "PHX", "PHO": "PHX", "BKN": "BKN", "BRK": "BKN", "CHA": "CHA", "CHO": "CHA",
    "LA": "LAR", "LV": "LV", "JAX": "JAX", "JAC": "JAX", "TB": "TB", "KC": "KC", "SF": "SF", "GB": "GB", "NE": "NE",
    "SJ": "SJ", "SJS": "SJ", "NJ": "NJ", "NJD": "NJ", "LA": "LA", "LAK": "LA", "TBL": "TB", "VGK": "VGK", "WPG": "WPG",
    "MTL": "MTL", "MON": "MTL", "CBJ": "CBJ", "NSH": "NSH", "FLA": "FLA", "CGY": "CGY", "EDM": "EDM", "VAN": "VAN",
    "SEA": "SEA", "STL": "STL", "COL": "COL", "CAR": "CAR", "BUF": "BUF", "OTT": "OTT", "TOR": "TOR", "BOS": "BOS",
    "NYR": "NYR", "NYI": "NYI", "PHI": "PHI", "PIT": "PIT", "WSH": "WSH", "DET": "DET", "CHI": "CHI", "MIN": "MIN",
    "DAL": "DAL", "ANA": "ANA", "UTA": "UTAH",
}

def norm_abbr(a):
    a = (a or "").upper()
    return TEAM_ALIASES.get(a, a)

def match_espn_event(sport, gdate, game_code):
    sb = scoreboards.get((sport, gdate)) or {}
    gc = (game_code or "").upper()
    if not gc:
        return None
    best = None
    best_score = 0
    for ev in sb.get("events", []):
        comp = (ev.get("competitions") or [{}])[0]
        comps = comp.get("competitors") or []
        abbrs = []
        raw_abbrs = []
        for c in comps:
            ab = (c.get("team", {}).get("abbreviation") or "").upper()
            raw_abbrs.append(ab)
            abbrs.append(norm_abbr(ab))
        # Direct concat check (away+home or home+away)
        if len(raw_abbrs) == 2:
            cands = {
                raw_abbrs[0] + raw_abbrs[1], raw_abbrs[1] + raw_abbrs[0],
                abbrs[0] + abbrs[1], abbrs[1] + abbrs[0],
            }
            if gc in cands:
                return ev["id"]
            # Also try normalizing 3-char chunks of gc
            if len(gc) == 6:
                a1, a2 = norm_abbr(gc[:3]), norm_abbr(gc[3:])
                if {a1, a2} == set(abbrs):
                    return ev["id"]
            # Fuzzy prefix match for NCAAB/NCAAF where Kalshi uses 3-4 char codes
            sc = 0
            for ra, na in zip(raw_abbrs, abbrs):
                if ra and (gc.startswith(ra) or gc.endswith(ra) or (len(ra) >= 3 and ra[:3] in gc)):
                    sc += 1
                elif na and (gc.startswith(na) or gc.endswith(na)):
                    sc += 1
            if sc > best_score:
                best_score = sc
                best = ev["id"]
    return best if best_score >= 2 else None

matched_ev_ids = set()
ev_match_count = Counter()
for r in all_legs:
    eid = match_espn_event(r["sport"], r["game_date"], r.get("game_code"))
    r["espn_event_id"] = eid
    if eid:
        matched_ev_ids.add((r["sport"], eid))
        ev_match_count[(r["quadrant"], "matched")] += 1
    else:
        ev_match_count[(r["quadrant"], "unmatched")] += 1

print("  ESPN event matching:", dict(ev_match_count))
print(f"  Fetching {len(matched_ev_ids)} unique ESPN game summaries...")

def fetch_espn_sum(sport, eid):
    p = CACHE / "espn_sum" / f"{sport}_{eid}.json"
    if p.exists():
        return (sport, eid), True
    url = f"https://site.api.espn.com/apis/site/v2/sports/{ESPN_PATHS[sport]}/summary?event={eid}"
    try:
        j = fetch_json(url, timeout=15)
        json.dump(j, open(p, "w"))
        return (sport, eid), True
    except Exception:
        return (sport, eid), False

ok_sum = 0
with ThreadPoolExecutor(max_workers=14) as ex:
    futs = [ex.submit(fetch_espn_sum, sp, eid) for sp, eid in sorted(matched_ev_ids)]
    for i, f in enumerate(as_completed(futs), 1):
        _, ok = f.result()
        if ok: ok_sum += 1
        if i % 100 == 0:
            print(f"    ESPN summaries {i}/{len(matched_ev_ids)}...", flush=True)
print(f"  ESPN summaries ready: {ok_sum}/{len(matched_ev_ids)}")

# ---------------------------------------------------------
# 4. Fetch NBA.com Season Tracking Baselines (2026-27)
# ---------------------------------------------------------
print("[4] Fetching NBA.com 2026-27 season baselines & tracking tables...")
NBA_TABLES = {
    "player_base": "https://stats.nba.com/stats/leaguedashplayerstats?College=&Conference=&Country=&DateFrom=&DateTo=&Division=&DraftPick=&DraftYear=&GameScope=&GameSegment=&Height=&ISTRound=&LastNGames=0&LeagueID=00&Location=&MeasureType=Base&Month=0&OpponentTeamID=0&Outcome=&PORound=0&PaceAdjust=N&PerMode=PerGame&Period=0&PlayerExperience=&PlayerPosition=&PlusMinus=N&Rank=N&Season=2026-27&SeasonSegment=&SeasonType=Regular+Season&ShotClockRange=&StarterBench=&TeamID=0&VsConference=&VsDivision=&Weight=",
    "pt_catchshoot": "https://stats.nba.com/stats/leaguedashptstats?College=&Conference=&Country=&DateFrom=&DateTo=&Division=&DraftPick=&DraftYear=&GameScope=&Height=&ISTRound=&LastNGames=0&LeagueID=00&Location=&Month=0&OpponentTeamID=0&Outcome=&PORound=0&PerMode=PerGame&PlayerExperience=&PlayerOrTeam=Player&PlayerPosition=&PtMeasureType=CatchShoot&Season=2026-27&SeasonSegment=&SeasonType=Regular+Season&StarterBench=&TeamID=0&VsConference=&VsDivision=&Weight=",
    "pt_pullup": "https://stats.nba.com/stats/leaguedashptstats?College=&Conference=&Country=&DateFrom=&DateTo=&Division=&DraftPick=&DraftYear=&GameScope=&Height=&ISTRound=&LastNGames=0&LeagueID=00&Location=&Month=0&OpponentTeamID=0&Outcome=&PORound=0&PerMode=PerGame&PlayerExperience=&PlayerOrTeam=Player&PlayerPosition=&PtMeasureType=PullUpShot&Season=2026-27&SeasonSegment=&SeasonType=Regular+Season&StarterBench=&TeamID=0&VsConference=&VsDivision=&Weight=",
    "pt_defend_3pt": "https://stats.nba.com/stats/leaguedashptdefend?College=&Conference=&Country=&DateFrom=&DateTo=&DefenseCategory=3+Pointers&Division=&DraftPick=&DraftYear=&GameSegment=&Height=&LastNGames=0&LeagueID=00&Location=&Month=0&OpponentTeamID=0&Outcome=&PORound=0&PerMode=PerGame&Period=0&PlayerExperience=&PlayerPosition=&Season=2026-27&SeasonSegment=&SeasonType=Regular+Season&StarterBench=&TeamID=0&VsConference=&VsDivision=&Weight=",
    "hustle": "https://stats.nba.com/stats/leaguehustlestatsplayer?College=&Conference=&Country=&DateFrom=&DateTo=&Division=&DraftPick=&DraftYear=&GameScope=&Height=&ISTRound=&LastNGames=0&LeagueID=00&Location=&Month=0&OpponentTeamID=0&Outcome=&PORound=0&PerMode=PerGame&PlayerExperience=&PlayerPosition=&Season=2026-27&SeasonSegment=&SeasonType=Regular+Season&TeamID=0&VsConference=&VsDivision=&Weight=",
}
for name, url in NBA_TABLES.items():
    p = CACHE / "nba_stats" / f"{name}.json"
    if not p.exists():
        try:
            j = fetch_json(url, headers=NBA_HDRS, timeout=18)
            json.dump(j, open(p, "w"))
            print(f"  NBA.com {name}: OK ({len(j['resultSets'][0]['rowSet'])} rows)")
        except Exception as e:
            print(f"  NBA.com {name}: ERR {e}")
    else:
        j = json.load(open(p))
        print(f"  NBA.com {name}: cached ({len(j['resultSets'][0]['rowSet'])} rows)")

# Save unified raw 2x2 leg list for Stage 2 enrichment & tagging
out_path = CACHE / "unified_2x2_raw.json"
json.dump(all_legs, open(out_path, "w"))
print(f"Saved {len(all_legs)} unified 2x2 legs to {out_path}")
