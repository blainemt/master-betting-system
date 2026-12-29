#!/usr/bin/env python3
"""Local keyword/theme extraction over corpus/episodes.jsonl.gz (zero tokens, stdlib only).

Writes
  analysis/theme_index.json     per theme: episode hits, category breakdown, top episodes
  analysis/theme_passages.jsonl top scored passages per theme (episode metadata + passage text)
  analysis/theme_summary.md     compact human-readable summary
"""
import gzip, json, os, re, collections

HERE = os.path.dirname(os.path.abspath(__file__))
CORPUS = os.path.join(HERE, "corpus", "episodes.jsonl.gz")
OUT = os.path.join(HERE, "analysis")
os.makedirs(OUT, exist_ok=True)

THEMES = {
 "standings_motivation_incentives": [
   r"tank(ing)?", r"playoff (race|spot|seed|picture|implications)", r"seeding", r"play.in", r"clinched", r"eliminated",
   r"nothing to play for", r"rest(ing)? (their |the )?starters", r"sit(ting)? (their |the )?starters", r"load manag\w*",
   r"incentive[s]?", r"contract year", r"motivat\w+", r"opt(ing)? out", r"bowl game", r"lottery", r"must.win",
   r"desperat\w+", r"rotation[s]? (tighten|shorten)", r"short(er)? rotation", r"garbage time", r"week 18", r"draft position"],
 "scheme_playtype_matchups": [
   r"drop coverage", r"switch(ing)? (everything|scheme|defense)?", r"pick.and.roll", r"pick and roll", r"ball screen", r"blitz",
   r"zone defense", r"man.coverage", r"man coverage", r"cover (two|three|four|six|2|3|4|6)", r"zone coverage", r"press coverage",
   r"play.type", r"isolation", r"spot.up", r"transition", r"rim protection", r"paint", r"pass rush", r"pass protection",
   r"offensive line", r"route (tree|participation|running)", r"target share", r"vacated", r"slot", r"matchup[s]?",
   r"expected goals", r"xG", r"corsi", r"line match\w*", r"power play", r"penalty kill", r"goalie", r"goaltend\w+",
   r"pace", r"scheme", r"coverage"],
 "distributions_tails_blowouts_minutes": [
   r"skew\w*", r"median", r"distribution", r"tail[s]?", r"variance", r"standard deviation", r"blowout[s]?", r"blow out",
   r"minutes", r"usage", r"early exit", r"injur\w+", r"left the game", r"ladder", r"alternate line", r"alt line",
   r"poisson", r"negative binomial", r"simulat\w+", r"monte carlo", r"percentile", r"fat tail", r"workload", r"reinjur\w+", r"ramp up"],
 "correlation_parlays_rfq_market_making": [
   r"correlat\w+", r"same.game parlay", r"\bSGP", r"parlay[s]?", r"\bRFQ", r"combo[s]?", r"market mak\w+",
   r"adverse selection", r"bid.ask", r"spread", r"liquidity", r"toxic flow", r"informed", r"inventory", r"hedg\w+",
   r"closing line", r"\bCLV\b", r"vig", r"hold", r"kelly", r"bankroll", r"position siz\w+", r"expected value", r"\bEV\b"],
 "pricing_calibration_decision": [
   r"calibrat\w+", r"probabilit\w+", r"bayes\w*", r"prior", r"regress\w* (to|toward) the mean", r"sample size",
   r"overfit\w*", r"out.of.sample", r"backtest\w*", r"equilibrium", r"\bGTO\b", r"exploit\w+", r"game theory",
   r"forecast\w*", r"brier", r"edge", r"implied probability", r"fair (price|value|odds)"],
}
COMPILED = {k: [re.compile(p, re.I) for p in v] for k, v in THEMES.items()}

def load():
    with gzip.open(CORPUS, "rt", encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]

def passages(text, size=110, stride=80):
    w = text.split()
    for i in range(0, max(1, len(w) - size // 2), stride):
        yield i, " ".join(w[i:i + size])

def main():
    recs = load()
    index = {}
    all_pass = []
    for theme, pats in COMPILED.items():
        ep_scores = []
        cand = []
        for r in recs:
            text = r["transcript_text"]
            counts = [len(p.findall(text)) for p in pats]
            distinct = sum(1 for c in counts if c)
            total = sum(counts)
            if distinct < 3:
                continue
            density = total / max(1, r["word_count"]) * 1000
            ep_scores.append({"episode_id": r["episode_id"], "category": r["category"], "show": r["show"], "title": r["title"],
                              "url": r["url"], "distinct_terms": distinct, "hits": total, "hits_per_1k_words": round(density, 2)})
            for pos, psg in passages(text):
                c = [len(p.findall(psg)) for p in pats]
                d = sum(1 for x in c if x)
                if d >= 3:
                    cand.append((d * 10 + sum(c), {"theme": theme, "episode_id": r["episode_id"], "category": r["category"],
                                 "show": r["show"], "title": r["title"], "url": r["url"], "word_offset": pos,
                                 "distinct_terms": d, "passage": psg}))
        ep_scores.sort(key=lambda x: (-x["distinct_terms"], -x["hits_per_1k_words"]))
        cand.sort(key=lambda x: -x[0])
        top, per_ep = [], collections.Counter()
        for _, p in cand:
            if per_ep[p["episode_id"]] >= 2:
                continue
            per_ep[p["episode_id"]] += 1
            top.append(p)
            if len(top) >= 40:
                break
        all_pass.extend(top)
        index[theme] = {
            "episodes_matching": len(ep_scores),
            "by_category": dict(collections.Counter(e["category"] for e in ep_scores)),
            "top_episodes": ep_scores[:15],
            "top_passages": len(top),
        }
    json.dump({"episodes": len(recs), "themes": index}, open(os.path.join(OUT, "theme_index.json"), "w"), indent=1, ensure_ascii=False)
    with open(os.path.join(OUT, "theme_passages.jsonl"), "w", encoding="utf-8") as f:
        for p in all_pass:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
    lines = [f"# Theme index over {len(recs)} harvested episodes", ""]
    for theme, v in index.items():
        lines.append(f"## {theme}: {v['episodes_matching']} episodes match (>=3 distinct terms)")
        lines.append("By category: " + ", ".join(f"{k} {n}" for k, n in sorted(v["by_category"].items(), key=lambda x: -x[1])))
        for e in v["top_episodes"][:8]:
            lines.append(f"- [{e['show']}] {e['title']} ({e['distinct_terms']} terms, {e['hits_per_1k_words']}/1k) {e['url']}")
        lines.append("")
    open(os.path.join(OUT, "theme_summary.md"), "w").write("\n".join(lines))
    for theme, v in index.items():
        print(theme, v["episodes_matching"], v["by_category"])

if __name__ == "__main__":
    main()
