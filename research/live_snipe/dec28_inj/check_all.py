#!/usr/bin/env python3
import json, re, sys
from pathlib import Path

D = Path("/workspace/master-betting/research/live_snipe/dec28_inj")

# 1. NBA 6:15 PM ET PDF — only 12/28/2026 section
txt = open(D / "nba_615pm.txt").read()
lines = txt.splitlines()
print("=== NBA 6:15 PM ET PDF (12/28/2026 ONLY) ===")
in_today = True
nba_pdf_flagged = set()
for line in lines:
    if "12/29/2026" in line:
        break
    if line.strip() and "Page " not in line and "Injury Report:" not in line:
        print(line)
        # Extract player name if status is Out/Doubtful/Questionable
        for st in ("Out", "Doubtful", "Questionable"):
            m = re.search(r"([A-Za-z'\-\. ]+,\s+[A-Za-z'\-\. ]+?)\s+" + st + r"\b", line)
            if m:
                last, first = [x.strip() for x in m.group(1).split(",", 1)]
                nba_pdf_flagged.add((f"{first} {last}".lower(), st))

# 2. ESPN injuries for today's teams
def parse_espn(path, team_abbrs):
    data = json.load(open(path))
    flagged = {}
    for team in data.get("injuries", []):
        tname = team.get("displayName", "")
        for inj in team.get("injuries", []):
            ath = inj.get("athlete", {})
            name = ath.get("displayName", "")
            status = inj.get("status", "")
            short_c = inj.get("shortComment", "") or ""
            # filter to relevant teams by substring or keep all for matching
            flagged[name.lower()] = (tname, status, short_c[:80])
    return flagged

espn_nba = parse_espn(D / "inj_nba.json", None)
espn_nhl = parse_espn(D / "inj_nhl.json", None)
espn_nfl = parse_espn(D / "inj_nfl.json", None)

# 3. Inspect all 99 pregame NBA/NFL/NHL legs in latest_pool.json
pool = json.load(open(D / "prewarm/latest_pool.json"))
legs = pool["legs"] if isinstance(pool, dict) else pool

print("\n=== POOL LEG AUDIT ===")
kept = []
dropped = []
for l in legs:
    if l["sport"] not in ("NBA", "NFL", "NHL"):
        dropped.append((l["ticker"], f"SPORT={l['sport']}"))
        continue
    if l.get("phase") != "pregame":
        dropped.append((l["ticker"], f"PHASE={l.get('phase')}"))
        continue
    # Check player name if prop
    title = l.get("title", "") or l.get("market_title", "")
    pname = title.split(":")[0].strip().lower() if ":" in title else ""
    reason = None
    if pname:
        # check NBA PDF
        for fn, st in nba_pdf_flagged:
            if pname == fn or (pname.split()[-1] in fn and pname.split()[0][:3] == fn.split()[0][:3]):
                reason = f"NBA_PDF_{st}({fn})"
                break
        # check ESPN
        espn_map = {"NBA": espn_nba, "NHL": espn_nhl, "NFL": espn_nfl}[l["sport"]]
        if not reason and pname in espn_map:
            tn, st, sc = espn_map[pname]
            if st.lower() not in ("active", "available", "probable"):
                reason = f"ESPN_{st}({tn}: {sc})"
    if reason:
        dropped.append((l["ticker"], f"{title} -> {reason}"))
    else:
        kept.append(l)

print(f"KEPT: {len(kept)} | DROPPED: {len(dropped)}")
print("\n--- DROPPED LEGS ---")
for t, r in dropped:
    print(" ", t, "|", r)

print("\n--- KEPT BY SPORT & TYPE ---")
st_cnt = {}
p90 = 0
p85 = 0
for l in kept:
    k = f"{l['sport']}:{l.get('leg_type')}"
    st_cnt[k] = st_cnt.get(k, 0) + 1
    bp = l.get("best_p") or l.get("side_ask") or 0
    if bp >= 0.90: p90 += 1
    elif bp >= 0.85: p85 += 1
for k in sorted(st_cnt):
    print(" ", k, st_cnt[k])
print(f"best_p >= 0.90: {p90} | 0.85..0.90: {p85}")

print("\n--- ALL NHL & NFL KEPT LEGS ---")
for l in kept:
    if l["sport"] in ("NHL", "NFL"):
        print(f"  {l['sport']} {l['game_key']} {l.get('leg_type')} | {l['ticker']} {l['side']} ask={l['side_ask']} best_p={l.get('best_p')} src={l.get('prob_source')} | {l.get('title')}")
