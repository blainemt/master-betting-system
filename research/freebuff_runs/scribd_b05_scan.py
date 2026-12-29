#!/usr/bin/env python3
"""Parse batch_05.md chunks, score relevance, print compact index."""
import re, json

PATH = "research/discovery/scribd_docs/corpus/freebuff_batches/batch_05.md"
text = open(PATH, encoding="utf-8").read()

parts = re.split(r"\n## \[", text)
chunks = []
for p in parts[1:]:
    m = re.match(r"([^\]]+)\]\s*(.*)\nurl:\s*(\S+)\s*\|\s*bucket:\s*([^|]+)\|\s*score:\s*([\d.]+)\s*\|\s*formula_density:\s*([\d.]+)\s*\|\s*master_overlap:\s*([\d.]+)\n(.*)", p, re.S)
    if not m:
        chunks.append({"id": "PARSEFAIL", "title": "", "url": "", "bucket": "", "score": 0, "fd": 0, "ov": 0, "body": p})
        continue
    cid, title, url, bucket, score, fd, ov, body = m.groups()
    chunks.append({"id": cid.strip(), "title": title.strip(), "url": url.strip(), "bucket": bucket.strip(),
                   "score": float(score), "fd": float(fd), "ov": float(ov), "body": body.strip()})

print(f"chunks parsed: {len(chunks)}")

KW = {
    "betting": r"\b(betting|bookmaker|sportsbook|odds|parlay|wager|kelly|expected value|\bEV\b|edge|price|handicap|spread|over/under|total|moneyline|vig|juice|implied probability|payout|stake|bankroll)",
    "sport": r"\b(basketball|nba|nfl|nhl|ncaab|football|soccer|tennis|baseball|hockey|player prop|props|points|rebounds|assists|touchdown|yards)",
    "dist": r"\b(poisson|negative binomial|binomial|zero-inflated|hurdle|gamma|lognormal|weibull|copula|normal distribution|skew|kurtosis|overdispers|mixture|dirichlet|multinomial|categorical)",
    "model": r"\b(regression|xgboost|gradient boost|random forest|neural|bayesian|hierarchical|markov|kalman|state-space|time series|arima|garch|survival|hazard|quantile|isotonic|calibration|brier|log loss|cross-valid)",
    "prop": r"\b(probability distribution|conditional distribution|predictive distribution|posterior predictive|dispersion|variance|standard deviation|mean)\b",
    "formula": r"(=|\bsum\b|\\frac|\\sum|logit|maximize|minimize|argmax|derivative|theorem|equation|likelihood)",
}
for c in chunks:
    b = c.get("body", "")
    low = b.lower()
    c["hits"] = {k: len(re.findall(v, low, re.I)) for k, v in KW.items()}
    c["len"] = len(b)

for i, c in enumerate(chunks):
    if "id" not in c:
        print(i, "PARSEFAIL")
        continue
    h = c["hits"]
    print(f"{i:3d} | {c['id']:>16} | {c['bucket'][:18]:18} | s={c['score']:5.1f} fd={c['fd']:4.2f} ov={c['ov']:.2f} len={c['len']:5d} | b={h['betting']:2d} sp={h['sport']:2d} d={h['dist']:2d} m={h['model']:2d} f={h['formula']:2d} | {c['title'][:62]}")

out = []
for i, c in enumerate(chunks):
    d = {k: v for k, v in c.items() if k != "body"}
    d["idx"] = i
    out.append(d)
json.dump(out, open("research/freebuff_runs/scribd_b05_index.json", "w"), indent=1)
print("unique docs:", len(set(c.get("id", "").split("#")[0] for c in chunks)))
