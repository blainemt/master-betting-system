#!/usr/bin/env python3
"""Build the forensics report + verified_sharp_wallets.json from corpus/trader_metrics.json (zero LLM tokens)."""
import gzip, json, math, os, statistics as S
from collections import Counter, defaultdict
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
C = os.path.join(HERE, "corpus")
ms = json.load(open(os.path.join(C, "trader_metrics.json")))
meta = json.load(gzip.open(os.path.join(C, "universe.json.gz"), "rt"))


def pct(x, d=1):
    return "n/a" if x is None else f"{100 * x:.{d}f}%"


def usd(x):
    if x is None:
        return "n/a"
    a = abs(x)
    s = f"${a/1e6:.2f}M" if a >= 1e6 else (f"${a/1e3:.1f}k" if a >= 1e3 else f"${a:.0f}")
    return ("-" if x < 0 else "") + s


def med(v):
    v = [x for x in v if x is not None]
    return S.median(v) if v else None


def top_key(d, min_markets=10):
    items = [(k, v) for k, v in d.items() if v["markets"] >= min_markets and k not in ("Other/Unknown",)]
    if not items:
        items = list(d.items())
    if not items:
        return None
    return max(items, key=lambda kv: kv[1]["pnl"])[0]


ARCH = ["repeatable_sharp", "semi_concentrated", "lucky_or_concentrated_whale"]
G = {a: [m for m in ms if m["archetype"] == a] for a in ARCH}
R = G["repeatable_sharp"]

# ---------------- verified shortlist
cands = []
for m in R:
    if m["sports_markets_settled"] < 50:
        continue
    if (m["roi_settled"] or 0) <= 0.01 or (m["sports_pnl_all_lb"] or 0) <= 0:
        continue
    if (m["nonsport_position_share"] or 0) > 0.20:
        continue
    if (m["top3_share_gross_wins"] or 1) > 0.35:
        continue
    n = m["sports_markets_settled"]
    breadth = min(math.log10(max(n, 10)) / 3.0, 1.0)
    consistency = 0.10 * m.get("boards", {}).__len__()
    month_ok = "month_PNL" in m["boards"] and m["boards"]["month_PNL"]["pnl"] > 0
    week_ok = "week_PNL" in m["boards"] and m["boards"]["week_PNL"]["pnl"] > 0
    score = (m["roi_settled"] * 100) * (0.5 + breadth) * (1 - (m["top3_share_gross_wins"] or 0)) \
        + 1.5 * month_ok + 1.0 * week_ok + consistency
    mm = dict(m)
    mm["score"] = round(score, 3)
    mm["month_profitable_top250"] = month_ok
    mm["week_profitable_top250"] = week_ok
    cands.append(mm)
cands.sort(key=lambda m: -m["score"])
short = cands[:50]

verified = {
    "generated_at_local": datetime.now().strftime("%Y-%m-%d %H:%M PT"),
    "source": "Polymarket Data API v2 (/v2/leaderboard category=SPORTS; /v2/positions CLOSED+OPEN; /v2/activity TRADE; /v2/user-stats)",
    "definition": {
        "repeatable_sharp": ">=30 settled sports markets AND top-3 markets <=50% of gross winning PnL AND settled sports PnL > 0",
        "shortlist_filters": ">=50 settled sports markets, settled ROI > 1%, top-3 gross-win share <= 35%, non-sport position share <= 20%, all-time sports leaderboard PnL > 0",
        "score": "roi_pct*(0.5+breadth)*(1-top3_share) + 1.5*month_top250_profitable + 1.0*week_top250_profitable + 0.1*boards_listed",
        "caveat": "Leaderboard-conditioned sample (survivorship). Positions capped at 5,000 per status for very large wallets (positions_complete=false => metrics on most-recent slice). Research only; not wired to live betting.",
    },
    "counts": {
        "leaderboard_unique_wallets_seen": meta["total_seen"],
        "profitable_wallets_seen": meta["n_profitable"],
        "universe_kept": len(meta["universe"]),
        "deep_analyzed": len(ms),
        "archetypes": {a: len(G[a]) for a in ARCH},
        "shortlist_candidates": len(cands),
        "shortlisted": len(short),
    },
    "wallets": [],
}
for i, m in enumerate(short, 1):
    b = m["boards"]
    verified["wallets"].append({
        "rank": i,
        "wallet": m["wallet"],
        "handle": m["name"],
        "x_username": m.get("x") or None,
        "score": m["score"],
        "sports_pnl_all_time": round(m["sports_pnl_all_lb"] or 0, 2),
        "month_pnl": round(b["month_PNL"]["pnl"], 2) if "month_PNL" in b else None,
        "week_pnl": round(b["week_PNL"]["pnl"], 2) if "week_PNL" in b else None,
        "settled_sports_markets": m["sports_markets_settled"],
        "profile_distinct_markets_all_categories": m["profile_distinct_markets"],
        "positions_complete": m["positions_complete"],
        "win_rate_by_market": round(m["win_rate_market"], 4) if m["win_rate_market"] is not None else None,
        "settled_roi": round(m["roi_settled"], 4) if m["roi_settled"] is not None else None,
        "top1_share_gross_wins": round(m["top1_share_gross_wins"], 4) if m["top1_share_gross_wins"] is not None else None,
        "top3_share_gross_wins": round(m["top3_share_gross_wins"], 4) if m["top3_share_gross_wins"] is not None else None,
        "specialty_sport": top_key(m["by_sport"]),
        "specialty_market_type": top_key(m["by_type"]),
        "cost_weighted_avg_entry": round(m["cost_weighted_avg_entry"], 4) if m["cost_weighted_avg_entry"] is not None else None,
        "sell_ratio_usd": round(m["sell_ratio_usd"], 4) if m["sell_ratio_usd"] is not None else None,
        "both_sides_market_share": round(m["both_sides_market_share"], 4) if m["both_sides_market_share"] is not None else None,
        "avg_trades_per_market_sampled": round(m["avg_trades_per_market"], 2) if m["avg_trades_per_market"] is not None else None,
        "style_tags": m["style_tags"],
    })
json.dump(verified, open(os.path.join(HERE, "verified_sharp_wallets.json"), "w"), indent=1)

# ---------------- report
L = []
A = L.append
A("# Polymarket Sports Sharp-Trader Forensics — Dec 26, 2026")
A("")
A(f"Generated {datetime.now().strftime('%Y-%m-%d %H:%M')} PT by `harvest_polymarket_sports_traders.py` + `build_sharp_report.py` (local Python, zero LLM tokens). Read-only public data; no DB touched; no live wiring.")
A("")
A("## Data source notes")
A("- Polymarket **Data API v1 is retired** (`/v1/leaderboard`, `/trades`, `/positions`, `/closed-positions` and `lb-api.polymarket.com` return HTTP 410). Harvest uses **Data API v2**: `/v2/leaderboard`, `/v2/positions?status=CLOSED|OPEN`, `/v2/activity?type=TRADE`, `/v2/user-stats`.")
A("- Settled book = `CLOSED` positions **plus** settled-but-unredeemed `REDEEMABLE` rows returned under `status=OPEN`. Using `CLOSED` alone would drop most losing positions (losers are usually never redeemed) and inflate win rates.")
A("- Leaderboard `volume` is in shares; ROI here = settled sports position PnL / settled entry cost (avg_price × total_size).")
A(f"- HTTP: {meta.get('http')}.")
A("")
A("## Coverage")
A(f"- Sports leaderboards pulled: ALL / MONTH / WEEK × PNL / VOLUME, top 250 rows each → **{meta['total_seen']} unique wallets**, **{meta['n_profitable']} profitable** on ≥1 board; universe kept (best rank) = **{len(meta['universe'])}**.")
A(f"- Deep-analyzed (closed + open/redeemable positions + up to 3,000 recent trades + profile stats): **{len(ms)}** wallets, ranked by all-time sports PnL.")
inc = sum(not m['positions_complete'] for m in ms)
A(f"- Wallets whose position history exceeded the 5,000-row/status cap (metrics on most-recent slice): {inc}.")
A("")
A("## Archetypes (sharps vs lucky whales)")
A("")
A("| Archetype | Traders | Median settled sports markets | Median win rate (market) | Median settled ROI | Median top-1 share of gross wins | Median top-3 share | Median all-time sports PnL |")
A("|---|---:|---:|---:|---:|---:|---:|---:|")
for a in ARCH:
    g = G[a]
    A(f"| {a} | {len(g)} | {med([m['sports_markets_settled'] for m in g]):.0f} | {pct(med([m['win_rate_market'] for m in g]))} | {pct(med([m['roi_settled'] for m in g]))} | {pct(med([m['top1_share_gross_wins'] for m in g]))} | {pct(med([m['top3_share_gross_wins'] for m in g]))} | {usd(med([m['sports_pnl_all_lb'] for m in g]))} |")
A("")
A("Definitions: `lucky_or_concentrated_whale` = <15 settled sports markets, or <30 with top-1 ≥50% of gross wins; `repeatable_sharp` = ≥30 markets, top-3 ≤50% of gross wins, settled sports PnL >0; rest = `semi_concentrated`.")
A("")
lucky = sorted(G["lucky_or_concentrated_whale"], key=lambda m: -(m["sports_pnl_all_lb"] or 0))[:8]
A("Largest concentrated whales (high PnL, tiny market count):")
A("")
A("| Handle | All-time sports PnL | Settled sports markets | Top-1 share of gross wins | Settled ROI |")
A("|---|---:|---:|---:|---:|")
for m in lucky:
    A(f"| {m['name']} | {usd(m['sports_pnl_all_lb'])} | {m['sports_markets_settled']} | {pct(m['top1_share_gross_wins'])} | {pct(m['roi_settled'])} |")
A("")

A("## How the repeatable sharps win")
A("")
A("### Price buckets (entry = position avg_price; repeatable sharps only)")
A("")
A("| Bucket | Positions | Entry cost | PnL | Pooled ROI | Median trader ROI | Traders ROI>0 | Median cost share |")
A("|---|---:|---:|---:|---:|---:|---:|---:|")
for b in ["<15c", "15-35c", "35-65c", "65-85c", ">85c"]:
    n = sum(m["buckets"][b]["positions"] for m in R)
    c = sum(m["buckets"][b]["cost"] for m in R)
    p = sum(m["buckets"][b]["pnl"] for m in R)
    rois = [m["buckets"][b]["roi"] for m in R if m["buckets"][b]["cost"] >= 1000]
    share = [m["buckets"][b]["cost"] / m["settled_cost_sports"] for m in R if m["settled_cost_sports"] > 0]
    A(f"| {b} | {n} | {usd(c)} | {usd(p)} | {pct(p/c if c else None)} | {pct(med(rois))} | {sum(r>0 for r in rois)}/{len(rois)} | {pct(med(share))} |")
A("")
A("Pooled <15c ROI is dominated by a handful of wallets; the median repeatable sharp loses on sub-15c longshots.")
A("")
for key, label in (("by_sport", "Sport"), ("by_type", "Market type")):
    A(f"### {label} breakdown (repeatable sharps)")
    A("")
    A(f"| {label} | Markets | Entry cost | PnL | Pooled ROI | Traders (≥10 mkts, ≥$5k cost) | Median trader ROI | Share traders ROI>0 |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|")
    D = defaultdict(lambda: [0, 0.0, 0.0])
    for m in R:
        for k, v in m[key].items():
            D[k][0] += v["markets"]; D[k][1] += v["cost"]; D[k][2] += v["pnl"]
    for k, (n, c, p) in sorted(D.items(), key=lambda kv: -kv[1][0]):
        rois = [m[key][k]["pnl"] / m[key][k]["cost"] for m in R if k in m[key] and m[key][k]["cost"] >= 5000 and m[key][k]["markets"] >= 10]
        A(f"| {k} | {n} | {usd(c)} | {usd(p)} | {pct(p/c if c else None)} | {len(rois)} | {pct(med(rois)) if rois else 'n/a'} | {pct(sum(r>0 for r in rois)/len(rois),0) if rois else 'n/a'} |")
    A("")

A("### Trading style & timing (repeatable sharps)")
A("")
A("| Style split | Traders | Median settled ROI | Median win rate | Median markets |")
A("|---|---:|---:|---:|---:|")
splits = [
    ("Buy-and-hold (sell $ < 8%)", lambda m: (m["sell_ratio_usd"] or 0) < 0.08),
    ("Occasional seller (8–30%)", lambda m: 0.08 <= (m["sell_ratio_usd"] or 0) < 0.30),
    ("Active seller / early exit (≥30%)", lambda m: (m["sell_ratio_usd"] or 0) >= 0.30),
    ("Both sides of market ≥25%", lambda m: max(m["both_sides_market_share"] or 0, m["trade_both_sides_share"] or 0) >= 0.25),
    ("Both sides <25% (directional)", lambda m: max(m["both_sides_market_share"] or 0, m["trade_both_sides_share"] or 0) < 0.25),
    ("Favorite buyer (avg entry ≥75c)", lambda m: (m["cost_weighted_avg_entry"] or 0) >= 0.75),
    ("Mid-price (35–75c avg entry)", lambda m: 0.35 < (m["cost_weighted_avg_entry"] or 0) < 0.75),
    ("Heavy scaling (≥20 trades/market)", lambda m: (m["avg_trades_per_market"] or 0) >= 20),
    ("Few entries (<5 trades/market)", lambda m: (m["avg_trades_per_market"] or 0) < 5),
]
for name, f in splits:
    g = [m for m in R if f(m)]
    A(f"| {name} | {len(g)} | {pct(med([m['roi_settled'] for m in g]))} | {pct(med([m['win_rate_market'] for m in g]))} | {(med([m['sports_markets_settled'] for m in g]) or 0):.0f} |")
A("")
up = sum(m["sells_above_entry"] for m in R); dn = sum(m["sells_below_entry"] for m in R)
A(f"- Median sell ratio (USD) among repeatable sharps: **{pct(med([m['sell_ratio_usd'] for m in R]))}** → they overwhelmingly hold to settlement.")
A(f"- When repeatable sharps do sell, {up} sampled sells were at/above avg entry vs {dn} below ({pct(up/(up+dn) if up+dn else None)} profit-taking).")
A(f"- Median trades per market (recent-trade sample): {med([m['avg_trades_per_market'] for m in R]):.1f}; median cost-weighted entry {med([m['cost_weighted_avg_entry'] for m in R]):.2f}; median hours from first entry to last position event {med([m['median_hold_hours'] for m in R]):.1f}h.")
mk = sum(1 for m in R if (m['maker_rebate'] or 0) > (m['taker_rebate'] or 0))
A(f"- Maker rebate > taker rebate for {mk}/{len(R)} repeatable sharps (profile-level, all categories).")
A("")

A(f"## Verified shortlist — top {len(short)} repeatable sports sharps")
A("")
A(f"Candidates passing shortlist filters: {len(cands)}. Full detail in `verified_sharp_wallets.json`.")
A("")
A("| # | Handle | Wallet | All-time sports PnL | Mkts | Win rate | ROI | Top-3 share | Sport | Type | Style |")
A("|---:|---|---|---:|---:|---:|---:|---:|---|---|---|")
for w in verified["wallets"]:
    A(f"| {w['rank']} | {w['handle']} | `{w['wallet']}` | {usd(w['sports_pnl_all_time'])} | {w['settled_sports_markets']}{'' if w['positions_complete'] else '*'} | {pct(w['win_rate_by_market'])} | {pct(w['settled_roi'])} | {pct(w['top3_share_gross_wins'])} | {w['specialty_sport']} | {w['specialty_market_type']} | {', '.join(t for t in w['style_tags'] if t != 'mid_price')} |")
A("")
A("\\* = position history truncated at cap; metrics computed on most-recent slice.")
A("")
A("## Kalshi public leaderboard")
A("")
A("- `https://kalshi.com/social/leaderboard`: plain HTTP returned **429 Vercel Security Checkpoint**. One Firecrawl scrape loaded the page but it shows **“Unlock the leaderboard — available to verified Kalshi users. Sign up or log in”**. No public trader rows are readable without a logged-in Kalshi account, so no Kalshi leaderboard data was harvested.")
A("")
A("## Caveats")
A("- Survivorship: wallets are drawn from leaderboards, so ROI is conditional on having won.")
A("- Sport/market-type labels are slug/title heuristics (~4% of positions remain Other/Unknown, mostly non-sport 'will-' markets and niche leagues).")
A("- Trade style uses up to the 3,000 most recent TRADE activity rows per wallet.")
A("- Combo/parlay specialists (e.g. MumiaTriste) hold combo positions not served by `/v2/positions`; they show 0 single-market positions.")
open(os.path.join(HERE, "2026-12-26_polymarket_sports_sharps_forensics.md"), "w").write("\n".join(L) + "\n")
print(json.dumps(verified["counts"]))
