#!/usr/bin/env python3
"""Discover YouTube channels per podcast category via yt-dlp flat search (metadata only, no media download)."""
import json, subprocess, sys, collections, concurrent.futures as cf
YTDLP = "/workspace/master-betting/research/discovery/podcast_alpha/.venv/bin/yt-dlp"
QUERIES = {
 "sharp_betting": ["sports betting podcast sharp bettor interview","sportsbook trader podcast odds making","prediction market podcast Kalshi Polymarket market maker","Be Better Bettors podcast","Forward Progress podcast sports betting","Sharp Angle podcast","Pinnacle sports betting podcast trading","Circles Off podcast","Unabated podcast betting","Bet The Process podcast","Captain Jack Andrews podcast","professional sports bettor interview podcast modeling"],
 "analytics_film": ["Thinking Basketball podcast","Dunc'd On podcast NBA","NBA analytics podcast play types scheme","The Athletic Football Show podcast","PFF NFL podcast analytics","Establish The Run podcast","Reception Perception Matt Harmon","NFL analytics podcast EPA coverage","Hockey PDOcast","NHL analytics podcast expected goals","college football analytics podcast","baseball analytics podcast sabermetrics"],
 "quant_trading": ["Flirting with Models podcast","Chat With Traders podcast","Jane Street podcast","Odd Lots podcast market making","Top Traders Unplugged podcast","market making podcast adverse selection","quant trading podcast volatility options pricing","algorithmic trading podcast"],
 "poker_decision": ["Thinking Poker podcast","poker podcast GTO solver strategy","Red Chip Poker podcast","poker podcast bankroll variance","decision making podcast probability forecasting superforecasting","Data Skeptic podcast statistics"],
 "sports_science_injury": ["sports injury podcast NBA load management","Jeff Stotts injury podcast","sports medicine podcast return to play athlete","hamstring injury workload podcast","sleep travel fatigue athletes podcast","strength conditioning podcast NBA minutes workload"],
 "coaching_incentives": ["NBA tanking podcast rest stars","NFL week 18 starters rest podcast incentives","coaching podcast basketball tactics scheme","football coaching podcast play calling analytics fourth down","bowl game opt outs podcast college football","NHL tanking lottery podcast","front office podcast NBA general manager roster building"],
}
def search(cat, q, n=25):
    try:
        out = subprocess.run([YTDLP, "--flat-playlist", "--playlist-end", str(n), "--print", "%(id)s\t%(channel_id)s\t%(channel)s\t%(title)s\t%(duration)s", f"ytsearch{n}:{q}"], capture_output=True, text=True, timeout=120).stdout
    except Exception as e:
        return cat, q, []
    rows = [l.split("\t") for l in out.splitlines() if l.count("\t") >= 4]
    return cat, q, rows
jobs = [(c, q) for c, qs in QUERIES.items() for q in qs]
agg = collections.defaultdict(lambda: collections.defaultdict(lambda: {"name": "", "hits": 0, "queries": set(), "samples": []}))
with cf.ThreadPoolExecutor(6) as ex:
    for cat, q, rows in ex.map(lambda a: search(*a), jobs):
        for vid, cid, ch, title, dur in rows:
            d = agg[cat][cid]; d["name"] = ch; d["hits"] += 1; d["queries"].add(q)
            if len(d["samples"]) < 3: d["samples"].append(title[:90])
res = {}
for cat, chans in agg.items():
    res[cat] = sorted([{"channel_id": cid, "name": v["name"], "hits": v["hits"], "queries": sorted(v["queries"]), "samples": v["samples"]} for cid, v in chans.items()], key=lambda x: -x["hits"])
json.dump(res, open(sys.argv[1] if len(sys.argv) > 1 else "discovery_channels.json", "w"), indent=1)
for cat, lst in res.items():
    print("\n###", cat, len(lst))
    for c in lst[:22]:
        print(f"  {c['hits']:3d} {c['channel_id']} {c['name']} :: {' | '.join(c['samples'][:2])[:150]}")
