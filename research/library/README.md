# Research library (Oct 21, 2026)

Cited reference material for the betting app. These files are docs only. They change no code and claim no edge for this app.

| File | What it covers |
|---|---|
| `STRATEGY_AND_MATH.md` | Closing-line efficiency and CLV; documented inefficiencies (props, favorite-longshot, Kalshi/Polymarket, openers, limits, alt lines); parlay hold compounding; pick'em break-evens; Kelly/fractional Kelly; exact variance and zero-hit odds; a 20,000-path bankroll Monte Carlo for 10/12/16-leg tickets; calibration, shrinkage, count distributions; multiple testing and sample sizes |
| `PARLAY_MATH_DEEP.md` | Alt-line ladders (NBA PTS, NHL SOG, NFL REC YDS); correlation evidence; Gaussian-copula 10/12/16-leg stress tables; shared-bias dollar losses; overlapping-ticket P/L; simultaneous Kelly; Dabble/PrizePicks vs sportsbook; Kalshi combo markup; tracking power (CLV and unique legs vs ticket outcomes) |
| `FACTORS_NBA.md`, `FACTORS_NFL.md`, `FACTORS_NHL.md`, `FACTORS_MLB.md` | First-pass factor inventories. Each factor has granularity, effect size, whether it is priced, data endpoint and cost, and code usage |
| `FACTORS_*_EFFECTS.md` | Deepening pass: per-bucket quantified effect sizes, market-pricing tests from the literature, excluded unverifiable leads, and implications |
| `TESTABLE_IDEAS.md` | 21 ranked, pre-registrable hypotheses not already tested in this repo, with the data needed and whether we have it |

**Verification:** of 273 unique URLs, 234 returned HTTP 200 on an automated recheck (Oct 21). The rest are publisher bot-blocks (403/203 from Wiley, SAGE, SSRN, ResearchGate, PubMed), timeouts from the box network (sfu.ca, aeaweb), or the templated NWS endpoint. Each file's Sources table says whether the full text or only the abstract was read. The files were drafted with Codex under a no-fabrication rule; spot-checked arithmetic matched (hold tables, copula/independence cells, bias-compounding ROI).

**Caveats:** practitioner sources (OverUnderWeather, Covers, Unabated, PFF charts) are labeled Low confidence where their methods are opaque. Effects measured in old eras are not current coefficients.
