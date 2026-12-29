#!/usr/bin/env python3
"""Parse batch_07.md chunks, score relevance, print compact index."""
import re, json, os

ROOT = "/workspace/master-betting"
PATH = os.path.join(ROOT, "research/discovery/scribd_docs/corpus/freebuff_batches/batch_07.md")
text = open(PATH, encoding="utf-8").read()

parts = re.split(r"\n## \[", text)
chunks = []
for p in parts[1:]:
    m = re.match(r"([^\]]+)\]\s*(.*)\nurl:\s*(\S+)\s*\|\s*bucket:\s*([^|]+)\|\s*score:\s*([\d.]+)\s*\|\s*formula_density:\s*([\d.]+)\s*\|\s*master_overlap:\s*([\d.]+)\n(.*)", p, re.S)
    if not m:
        chunks.append({"raw_header": p[:120], "body": p})
        continue
    cid, title, url, bucket, score, fd, ov, body = m.groups()
    chunks.append({
        "id": cid.strip(), "title": title.strip(), "url": url.strip(),
        "bucket": bucket.strip(), "score": float(score), "fd": float(fd),
        "ov": float(ov), "body": body.strip()
    })

print(f"chunks parsed: {len(chunks)}")

KW = {
    "betting": r"\b(betting|bookmaker|sportsbook|odds|parlay|wager|kelly|expected value|\bEV\b|edge|price|handicap|spread|over/under|moneyline|vig|juice|implied probability|payout|stake|bankroll|kalshi|prop)\b",
    "sport": r"\b(basketball|nba|nfl|nhl|ncaab|football|soccer|tennis|baseball|hockey|player prop|props|points|rebounds|assists|touchdown|yards)\b",
    "dist": r"\b(poisson|negative binomial|binomial|zero-inflated|hurdle|gamma|lognormal|weibull|copula|normal distribution|skew|kurtosis|overdispers|mixture|dirichlet|multinomial|categorical)\b",
    "model": r"\b(regression|xgboost|gradient boost|random forest|neural|bayesian|hierarchical|markov|kalman|state-space|time series|arima|garch|survival|hazard|quantile|isotonic|calibration|brier|log loss|cross-valid)\b",
    "prop": r"\b(probability distribution|conditional distribution|predictive distribution|posterior predictive|dispersion|variance|standard deviation|mean)\b",
    "pricing": r"\b(implied probability|fair odds|odds ratio|arbitrage|closing line|market efficiency|efficient market|monte carlo|simulation|bootstrap|shrinkage|regulariz|ensemble|stacking)\b",
}
for c in chunks:
    b = c.get("body", "")
    low = b.lower()
    c["hits"] = {k: len(re.findall(v, low)) for k, v in KW.items()}
    c["len"] = len(b)

print(f"parse fails: {sum(1 for c in chunks if 'id' not in c)}")
for i, c in enumerate(chunks):
    if "id" not in c:
        print(i, "PARSEFAIL", c.get("raw_header", ""))
        continue
    h = c["hits"]
    print(f"{i:3d} | {c['id']:>16} | {c['bucket'][:16]:16} | s={c['score']:5.1f} fd={c['fd']:4.2f} ov={c['ov']:.2f} len={c['len']:5d} | b={h['betting']:2d} sp={h['sport']:2d} d={h['dist']:2d} m={h['model']:2d} p={h['pricing']:2d} | {c['title'][:62]}")

out = []
for i, c in enumerate(chunks):
    d = {k: v for k, v in c.items() if k not in ("body",)}
    d["idx"] = i
    out.append(d)
json.dump(out, open(os.path.join(ROOT, "research/freebuff_runs/scribd_b07_index.json"), "w"), indent=1)
