"""CLA-017 q01: profile live_sharp_consensus.json (read-only, local file only)."""
import json
import os
import statistics as st
from collections import Counter, defaultdict

HERE = "/workspace/master-betting/research/discovery/sharp_traders"
d = json.load(open(os.path.join(HERE, "live_sharp_consensus.json")))
print({k: v for k, v in d.items() if k not in ("per_wallet", "markets")})

pw = d["per_wallet"]
active = [p for p in pw if p["live_sports_positions"] > 0]
print("wallets", len(pw), "active", len(active))
tot_not = sum(p["live_entry_notional_usdc"] for p in pw)
for p in sorted(pw, key=lambda p: -p["live_entry_notional_usdc"])[:25]:
    print(f"  {p['handle'][:28]:28s} pos={p['live_sports_positions']:4d} notional=${p['live_entry_notional_usdc']:>12,.0f} "
          f"share={p['live_entry_notional_usdc']/tot_not:5.1%} tr24h={p['recent_sports_trades_24h']}")
print("total live notional", round(tot_not))
srt = sorted((p["live_sports_positions"] for p in pw), reverse=True)
print("positions top1 share", srt[0] / sum(srt), "top3", sum(srt[:3]) / sum(srt), "top5", sum(srt[:5]) / sum(srt))

mk = d["markets"]
print("markets", len(mk))
print("market[0] keys", list(mk[0].keys()))
print(json.dumps(mk[0], indent=1)[:2500])

by_sport = Counter(m["sport"] for m in mk)
print("by sport (all touched):", by_sport.most_common())
by_type = Counter(m["market_type"] for m in mk)
print("by type:", by_type.most_common())

held = [m for m in mk if m["distinct_sharps_holding_any_side"] > 0]
print("markets with any holder", len(held))
print("held by sport:", Counter(m["sport"] for m in held).most_common())
print("held by sport x type:")
c = Counter((m["sport"], m["market_type"]) for m in held)
for k, v in sorted(c.items(), key=lambda kv: -kv[1]):
    print("   ", k, v)

# consensus distribution
def bucket(m):
    cns = m["consensus"]
    if not cns:
        return None
    return (cns["sharps_on_side"], cns["sharps_on_other_sides"])

cc = Counter(bucket(m) for m in held)
print("(on_side, opp) distribution:")
for k, v in sorted(cc.items(), key=lambda kv: (-(kv[0][0] if kv[0] else 0), kv[0][1] if kv[0] else 0)):
    print("   ", k, v)

us = {"NBA", "NFL", "NHL", "NCAA", "MLB"}
print("US-major consensus by sport and sharps_on_side:")
tab = defaultdict(Counter)
for m in held:
    if m["sport"] in us:
        tab[m["sport"]][min(m["consensus"]["sharps_on_side"], 4)] += 1
for s, cnt in tab.items():
    print("   ", s, dict(sorted(cnt.items())))

print("US-major >=2 on side:")
for m in held:
    cns = m["consensus"]
    if m["sport"] in us and cns["sharps_on_side"] >= 2:
        print(f"   {m['sport']:5s} {m['market_type']:22s} on={cns['sharps_on_side']} opp={cns['sharps_on_other_sides']} "
              f"side={cns['side']!s:18.18s} avg={cns['avg_entry_price']} cur={m['sides'][0]['current_price']} "
              f"$={cns['notional_usdc']:,.0f} | {m['title'][:70]} | slug={m['slug']}")

# notional concentration inside consensus sides
print("--- holder concentration on consensus side (>=2 sharps) ---")
hh = []
for m in held:
    cns = m["consensus"]
    if cns["sharps_on_side"] >= 2:
        top = m["sides"][0]
        costs = [h["cost"] for h in top["holders"]]
        tot = sum(costs)
        hhi = sum((c_ / tot) ** 2 for c_ in costs) if tot > 0 else None
        hh.append((hhi, len(costs)))
if hh:
    print("n", len(hh), "median HHI", st.median(x[0] for x in hh), "median 1/HHI (effective holders)",
          st.median(1 / x[0] for x in hh))

# which wallets appear as holders in >=2 consensus markets: co-occurrence
pair = Counter()
wal_cnt = Counter()
for m in held:
    cns = m["consensus"]
    if cns["sharps_on_side"] >= 2:
        hs = sorted(h["handle"][:16] for h in m["sides"][0]["holders"])
        for h in hs:
            wal_cnt[h] += 1
        for i in range(len(hs)):
            for j in range(i + 1, len(hs)):
                pair[(hs[i], hs[j])] += 1
print("wallet appearance in >=2-sharp consensus sides:", wal_cnt.most_common(15))
print("top co-holding pairs:", pair.most_common(15))

# price buckets of consensus entry
pb = Counter()
for m in held:
    a = m["consensus"]["avg_entry_price"]
    if a is None:
        continue
    b = "<15c" if a < .15 else "15-35c" if a < .35 else "35-65c" if a < .65 else "65-85c" if a < .85 else ">85c"
    pb[b] += 1
print("consensus avg-entry buckets:", pb.most_common())

# flow-only markets (no holders but 24h trades)
flow_only = [m for m in mk if m["distinct_sharps_holding_any_side"] == 0]
print("flow-only markets", len(flow_only), Counter(m["sport"] for m in flow_only).most_common(8))
# sample titles per US sport to see title/slug grammar
for s in sorted(us):
    xs = [m for m in mk if m["sport"] == s][:12]
    print("== sample", s, len([m for m in mk if m["sport"] == s]))
    for m in xs:
        print("    ", m["market_type"], "|", m["title"], "| slug=", m["slug"], "| event=", m["event_slug"],
              "| outcomes=", [sd["outcome"] for sd in m["sides"]])
