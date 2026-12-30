
import json, math
from datetime import datetime, timezone
from research.live_snipe import leg_policy_v2 as lp

pool = json.load(open("data/prewarm_pool/latest_pool.json"))
legs = pool.get("legs") or []
# Determine primary slate date (most common game_key date token)
from collections import Counter
MON = {m: i+1 for i, m in enumerate(lp.MON)}
dates = []
for l in legs:
    gk = str(l.get("game_key") or "")
    if len(gk) >= 7 and gk[:2].isdigit() and gk[2:5] in MON and gk[5:7].isdigit():
        dates.append(f"20{gk[:2]}-{MON[gk[2:5]]:02d}-{gk[5:7]}")
slate = Counter(dates).most_common(1)[0][0] if dates else "2026-12-30"
print(f"Pool generated_pt={pool.get('generated_pt')}, total_legs={len(legs)}, primary_slate={slate}")

# Run screen + build_ladder BEFORE (old defaults: max_ask=0.98, veto_ncaab_total_yes=False, veto_nhl_ast_no=False) vs AFTER (new defaults ON)
cfg_before = lp.load_cfg()
cfg_before.update({"max_ask": 0.98, "veto_ncaab_total_yes": False, "veto_nhl_ast_no": False})
cfg_after = lp.load_cfg()

now = datetime.now(timezone.utc)
# Use pool legs directly with cal_p/model_p already attached or screen them
k_bef, d_bef = lp.screen(legs, cfg_before, slate, {}, now=now)
k_aft, d_aft = lp.screen(legs, cfg_after, slate, {}, now=now)
print(f"Screen kept: BEFORE={len(k_bef)} (dropped={len(d_bef)}) -> AFTER={len(k_aft)} (dropped={len(d_aft)})")

# Count newly dropped reasons
bef_set = {(l["ticker"], l["side"]) for l in k_bef}
aft_set = {(l["ticker"], l["side"]) for l in k_aft}
newly_dropped = [d for d in d_aft if (d["ticker"], d["side"]) in bef_set]
print(f"Newly dropped legs ({len(newly_dropped)}):")
rc = Counter(r for d in newly_dropped for r in d["reasons"])
for r, c in rc.most_common(10):
    print(f"  {c:3d}x  {r}")

# Build 5-tier ladder (50x, 100x, 250x, 500x, 1000x) BEFORE vs AFTER
ladder = [50, 100, 250, 500, 1000]
r_bef, i_bef = lp.build_ladder(k_bef, ladder, cfg_before)
r_aft, i_aft = lp.build_ladder(k_aft, ladder, cfg_after)

print("\n=== NEXT LADDER DRY-RUN DIFF (BEFORE vs AFTER) ===")
for t in ladder:
    sb, sa = r_bef[t], r_aft[t]
    mb = math.prod(1 / l["side_ask"] for l in sb) if sb else 0.0
    ma = math.prod(1 / l["side_ask"] for l in sa) if sa else 0.0
    pb = math.prod(l["model_p"] for l in sb) if sb else 0.0
    pa = math.prod(l["model_p"] for l in sa) if sa else 0.0
    evb = pb * mb
    eva = pa * ma
    swapped = len({(l["ticker"], l["side"]) for l in sa} - {(l["ticker"], l["side"]) for l in sb})
    print(f"  {t:4d}x | BEFORE: {len(sb):2d} legs, posted={mb:6.1f}x, est_p={pb:.5f}, EV={evb:.3f} | AFTER: {len(sa):2d} legs, posted={ma:6.1f}x, est_p={pa:.5f}, EV={eva:.3f} | swapped={swapped}")
