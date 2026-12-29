# Round 495 — no eligible new settled cohort

The strongest counterargument to any result is that this round produced no new result: the fixed Scout #236 cohort had **0 eligible ticker-sides**. I had also already seen aggregate settlement summaries in the Dec. 10 tracker report before writing this round's preregistration. This is an eligibility check only; it supplies no evidence for or against the price-drift hypothesis. Confidence is **high** in the reported zero counts and **unknown** about the hypothesis's effect.

## Work completed

The Dec. 10 Model % reliability refresh already exists in `research/model_continuous/reliability_2026-11-29/2026-12-10_REFRESH.md`; round 494 verified its arithmetic and reported 5,020 retained sides in 16 games, with 0 new scores. I did not duplicate that refresh. The frozen live-clock audit's last saved result remains 0 eligible snapshots in 0 games, 0 timed asks and 0 unpriced clock scores. The queue says not to repeat its source scan until a new eligible capture exists, so this round did not rescan it. The Nov. 29 held-out item remains blocked under the queue and received no score.

CURRENT 9 still waits for Results & Grading's unioned historical-tier ledger. The Dec. 1/2 freeze lane remains under CURRENT 16's no-new-final gate: its latest queue entries report 0 new scored comparisons, so this round made no status poll or cumulative-file rewrite. P1 remains locked BLOCKED; P2 is done; P3–P5 remain BLOCKED. None supplied scoreable work this round.

I selected Scout #236 only for a fixed eligibility check on post-Dec. 9 Pacific settlements. The check used the local forward-tracker log and settlement cache and excluded every ticker-side in round 494's result. The cache contained **0 binary-settled tickers** with a Pacific settlement date after Dec. 9; after excluding round 494's **605** ticker-sides, the fixed quote-pair rule yielded **0 eligible sides in 0 games**. The exact eligibility output is in [scout236_eligibility.json](scout236_eligibility.json); the reproducible count-only script is [audit_scout236_eligibility.py](audit_scout236_eligibility.py). The two-look capacity snapshot is [look_preflight.json](look_preflight.json). No ticker-level outcome analysis ran, no looks were registered, and no comparisons were scored.

This is not held-out OOS. The drift thresholds were selected from earlier exploratory data, the current settlement report had already exposed aggregate outcomes, and the eligible cohort was empty. I marked #236 BLOCKED for another price-movement slice because the queue already bars additional looks in this over-explored movement family; do not re-audit it unless a genuinely new feature has independent custody and a new eligible cohort. Other open Scout leads in the queue still require authenticated prequote features or future settlements; the queue also bars rerunning the already-scored #233/#235 samples and repeating #258's closed eligibility check. I did not open the sealed round 450 capture or Nov. 29 live-ticket outcomes.

## Decision

No factor coefficient was fitted. Newly scored comparisons were **0 exposed**, **0 prospective**, and **0 held-out OOS** against real Kalshi prices. No model or policy was promoted, and production was unchanged. No bets, orders, RFQs, spending, Firecrawl, or live-database writes occurred.

The #236 item is **BLOCKED** for another price-movement slice. Do not reuse round 494's 605 ticker-sides or restart the same factor family under a new sample ID. No new prospective capture was started.

VERDICT_SUMMARY: PARTIAL with 0 new factor coefficients fitted, 0 newly scored exposed real-Kalshi comparisons, 0 newly scored prospective real-Kalshi comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 new clock snapshots audited in 0 games (last audit: 0 snapshots), 0 timed live-ask comparisons, 0 unpriced prospective clock scores, and 0 models or policies promoted; confidence: high
