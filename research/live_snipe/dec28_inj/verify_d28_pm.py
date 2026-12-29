#!/usr/bin/env python3
import json, re
from pathlib import Path

D = Path("/workspace/master-betting")
tiers = ["50X", "100X", "250X", "500X", "1000X"]

# Load NBA 6:15 PM ET PDF flagged players (12/28 only)
txt = open(D / "research/live_snipe/dec28_inj/nba_615pm.txt").read()
nba_out = set()
for line in txt.splitlines():
    if "12/29/2026" in line:
        break
    for st in ("Out", "Doubtful", "Questionable"):
        m = re.search(r"([A-Za-z'\-\. ]+,\s+[A-Za-z'\-\. ]+?)\s+" + st + r"\b", line)
        if m:
            last, first = [x.strip() for x in m.group(1).split(",", 1)]
            nba_out.add((f"{first} {last}".lower(), st))

# Load ESPN non-active for NBA/NFL/NHL
espn_flagged = {}
for sp, fn in [("NBA", "inj_nba.json"), ("NFL", "inj_nfl.json"), ("NHL", "inj_nhl.json")]:
    data = json.load(open(D / "research/live_snipe/dec28_inj" / fn))
    for t in data.get("injuries", []):
        for inj in t.get("injuries", []):
            name = (inj.get("athlete", {}).get("displayName") or "").lower()
            st = inj.get("status", "")
            if st.lower() not in ("active", "available", "probable"):
                espn_flagged[(sp, name)] = st

print("=== D28_PM_* RECEIPTS SUMMARY ===")
total_stake = 0.0
for t in tiers:
    p = D / f"data/real_bets/2026-12-28_D28_PM_{t}.json"
    r = json.loads(p.read_text())
    sports = {}
    inj_hits = []
    non_prot_props = []
    for l in r.get("legs", []):
        sp = l.get("sport", "?")
        sports[sp] = sports.get(sp, 0) + 1
        title = l.get("title") or l.get("market_title") or ""
        pname = title.split(":")[0].strip().lower() if ":" in title else ""
        if l.get("kind") == "prot_prop" and "PROT" not in l.get("ticker", ""):
            non_prot_props.append(l["ticker"])
        if pname:
            for fn, st in nba_out:
                if pname == fn:
                    inj_hits.append(f"{title} (NBA_PDF:{st})")
            if (sp, pname) in espn_flagged:
                inj_hits.append(f"{title} (ESPN:{espn_flagged[(sp, pname)]})")
    stake = r.get("stake") or 0.0
    total_stake += stake
    print(f"{r.get('ticket')} | legs={r.get('n_legs')} (prot={r.get('prot_legs')}) | stake=${stake:.4f} | fill={r.get('fill_multiple')}x | payout=${r.get('contracts',0):.2f} | posted={r.get('posted_mult')}x | ts={r.get('ts_pt')} | sports={sports} | ticker={r.get('ticker')}")
    if inj_hits:
        print("   INJURY_HITS:", inj_hits)
    if non_prot_props:
        print("   NON_PROT:", non_prot_props)

print(f"TOTAL STAKE: ${total_stake:.4f}")

# Check jsonl tail
lines = (D / "data/real_kalshi_combos.jsonl").read_text().strip().splitlines()
pm_in_jsonl = []
for line in lines[-15:]:
    try:
        j = json.loads(line)
        if str(j.get("ticket", "")).startswith("D28_PM_"):
            pm_in_jsonl.append(j.get("ticket"))
    except Exception:
        pass
print("JSONL total lines:", len(lines), "| D28_PM_* in JSONL:", pm_in_jsonl)
