#!/usr/bin/env python3
import json, math, os, sys
from pathlib import Path

sys.path.insert(0, "/workspace/master-betting")
from research.live_snipe import fast_parlay_placer as fpp

# 1. Check Kalshi live balance & today's fills
tr = fpp.Transport(fpp.default_req(), allow_writes=False)
st_b, bal = tr("GET", f"{fpp.TRADE}/portfolio/balance")
st_f, fills = tr("GET", f"{fpp.TRADE}/portfolio/fills?limit=50")
print("BALANCE:", st_b, json.dumps(bal))
today_fills = [f for f in (fills or {}).get("fills", []) if str(f.get("created_time", "")).startswith("2026-12-28")]
print(f"TODAY FILLS: {len(today_fills)}")
for f in today_fills:
    print(" ", f.get("created_time"), f.get("ticker"), f.get("side"), f.get("count_fp") or f.get("count"), f.get("yes_price_dollars") or f.get("yes_price"))

# 2. Check all NFL/NBA players in pool against ESPN injuries by last name
D = Path("/workspace/master-betting/research/live_snipe/dec28_inj")
pool = json.load(open(D / "prewarm/latest_pool.json"))
legs = pool["legs"] if isinstance(pool, dict) else pool

def load_espn_lastnames(path, team_filter=None):
    data = json.load(open(path))
    out = []
    for t in data.get("injuries", []):
        tn = t.get("displayName", "")
        if team_filter and not any(x in tn.lower() for x in team_filter):
            continue
        for inj in t.get("injuries", []):
            name = inj.get("athlete", {}).get("displayName", "")
            st = inj.get("status", "")
            out.append((tn, name, st, (inj.get("shortComment") or "")[:60]))
    return out

nfl_inj = load_espn_lastnames(D / "inj_nfl.json", ["giants", "lions"])
print("\n=== NFL (NYG/DET) ESPN INJURIES ===")
for tn, name, st, sc in nfl_inj:
    if st.lower() not in ("active", "available"):
        print(f"  {tn} | {name} | {st} | {sc}")

nba_teams = ["pelicans", "raptors", "cavaliers", "celtics", "warriors", "suns", "timberwolves", "nuggets"]
nba_inj = load_espn_lastnames(D / "inj_nba.json", nba_teams)
print("\n=== NBA (8 TODAY TEAMS) ESPN NON-ACTIVE ===")
for tn, name, st, sc in nba_inj:
    if st.lower() not in ("active", "available"):
        print(f"  {tn} | {name} | {st} | {sc}")

# 3. Print all NBA & NFL player prop names in pool
print("\n=== POOL PLAYER PROPS (NBA/NFL) ===")
pnames = sorted(set((l["sport"], l["game_key"], (l.get("title") or "").split(":")[0].strip()) for l in legs if l["sport"] in ("NBA", "NFL") and l.get("kind") == "prot_prop"))
for sp, gk, pn in pnames:
    print(f"  {sp} {gk}: {pn}")

# 4. Check pool posted mult after filtering NCAAF, live, and NHL goalie traps
nhl_trap_tickers = {
    "KXNHLTOTAL-26DEC28DETBUF-10",       # Postava vs Ellis (both backups)
    "KXNHLTEAMTOTAL-26DEC28NSHFLA-NSH6", # Schmid backup + Saros unconfirmed
    "KXNHLSPREAD-26DEC28NSHFLA-NSH3",    # Schmid backup + Saros unconfirmed
    "KXNHLTEAMTOTAL-26DEC28NSHFLA-FLA2", # Saros unconfirmed
    "KXNHLTEAMTOTAL-26DEC28TBCAR-CAR2",  # Vasilevskiy unconfirmed
    "KXNHLTEAMTOTAL-26DEC28LAVAN-VAN6",  # Forsberg Likely (backup)
    "KXNHLSPREAD-26DEC28LAVAN-VAN3",     # Forsberg Likely (backup)
}
clean = [l for l in legs if l["sport"] in ("NBA", "NFL", "NHL") and l.get("phase") == "pregame" and l["ticker"] not in nhl_trap_tickers]
p90_only = [l for l in clean if (l.get("best_p") or l["side_ask"]) >= 0.90]
prod_all = 1.0
for l in clean: prod_all *= 1.0 / l["side_ask"]
prod_90 = 1.0
for l in p90_only: prod_90 *= 1.0 / l["side_ask"]
print(f"\nCLEAN LEGS: {len(clean)} (posted_mult={prod_all:.1f}x) | >=90% ONLY: {len(p90_only)} (posted_mult={prod_90:.1f}x)")
