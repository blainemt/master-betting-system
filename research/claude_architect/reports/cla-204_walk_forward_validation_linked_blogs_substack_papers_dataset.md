# CLA-204 — Walk-Forward Validation: Linked blogs / Substack / papers / datasets

Author: Claude Architect (Worker 8). Written 2026-12-27, 02:25–02:52 PST.
Reference input: `research/discovery/reddit_alpha/catalog.md` (795 lines; the section is lines 693–795).
Scope: NBA, NFL, NHL, NCAAB, NCAAF, MLB only. Research and shadow specification only. No production code was edited, no database was opened, nothing was placed, committed or pushed.

---

## 1. Verdict

**Reject the section as a source of new leg features. Nothing new is promoted. One claim (NFL wind) independently replicates a rule CLA-086 already specified; the rest either fail or restate rules we already run.**

The topic is a section heading, not a hypothesis. The section is a ranked list of 100 outbound URLs that the Reddit harvester found in threads (94 tagged blog, 3 Substack, 2 dataset, 1 paper). Only 14 of those pages were saved to disk, and 5 of them are in scope and not already owned by a sibling brief. I read those five, wrote down every claim that bears on a 90%+ leg, and tested each claim on our own graded legs with chronological splits.

| # | Claim from a linked page | Test on our data | Result | Verdict |
|---|---|---|---|---|
| 1 | "A large model-versus-market gap is a model alert, never a discount" (picks-chat) | 7,228 tracked Kalshi legs, Dec 8–25; walk-forward shading of alert legs below the mid | Model-90% legs with mid under 85c hit 74.0% (model said 92.9%, mid 77.5%). Shading below the mid adds nothing: Brier change −0.00006 ± 0.00019 | The price anchor we already run covers it. **No new rule** |
| 2 | "Parlay finders pick losing legs" (Lakeshore Edge) | Top 16 per slate, 13 slates, five ranking rules | Ranked by model edge: 156 of 208 (75.0%), 0 perfect slips. Ranked by mid: 204 of 208 (98.1%), 9 perfect | **Confirms**: never rank by model edge. Already our rule |
| 3 | "The price is the best guess" (Signal & Noise, ten failed strategies) | Mid calibration by band and by sport and side | Mid within ±0.6 pp of realised in every band from 90c to 98c+ | **Confirms** the mid as the probability. No change |
| 4 | "The close is sharper than the open and moves toward the winner" (Lakeshore Edge) | Open versus close moneyline, four sports, 12,962 games | Close better in all four (MLB z 1.8, NCAAB z 1.4). The side the line moved toward won at exactly the closing price | **Confirms** re-pricing at the latest quote. Already measured in CLA-113 |
| 5 | "Wind, not cold, kills NFL overs" (Lakeshore Edge) | Walk-forward line-relative tail legs, 3,795 outdoor games 2006–2026 | In wind of 15+ mph, NO Over (close + 17.5) hit 92.3% versus 88.2% expected; YES Over (close − 17.5) hit 88.8% versus 92.0% | **Replicates CLA-086**, which already blocks YES Over floors in wind and treats NO Over as a preference. Nothing to add; do not raise a ceiling probability on it |
| 6 | "NFL home field is dying" (Lakeshore Edge) | Home margin, closing spread and tail-spread symmetry by era | Home edge fell and the closing spread tracked it; tail-spread asymmetry flips sign between eras | **Reject** as a leg feature |
| 7 | "62.1% winners at 58%+ confidence" (baseballpredictions.net) | MLB closing favourites at 58%+, 4,868 games 2021–2025 | The closing line alone gives 62.4% | **Reject**: the headline number is the market favourite |
| 8 | "Dueness" calendars and form boards (thehomeruns.org) | 13,215 tracked NBA legs with last-5 and last-20 records | A ceiling that held 20 of 20 hit 95.4% versus 94.4% mid. No bounce-back after cold spells | **Reject** |

What this means for the six priority areas is in section 6. The shadow specification, schema and promotion bar are in section 7.

Two facts a reader should carry away:

- **Every ranking rule's hit rate landed on what the mid said and nowhere near what the model said.** The five rules in section 4.2 hit 75.0%, 92.8%, 93.3%, 92.3% and 98.1%; the mid's average for those same legs was 78.2%, 91.8%, 93.2%, 92.9% and 97.9%. The model's was 92.7%, 97.4%, 78.6%, 98.5% and 95.3%.
- **The wind result is the only finding here that the closing number does not already contain, and it is not new.** CLA-086 measured it first on other rungs and wrote the rule (block YES Over floors in 15+ mph wind; prefer, but do not re-price, NO Over ceilings). This brief reproduces it with different rungs, a different chronological split and a control for the level of the total. It rests on kickoff wind from nflverse, which is blank for 117 of 161 outdoor games in 2026 and records no windy game this season, so a live rule needs a forecast feed.

---

## 2. What the section actually contains

`auto_replenish.py` turns each heading of a discovery note into a brief. This heading sits over an auto-generated list, so the brief arrived with a topic and no claim. Sibling briefs cover the other headings of the same file: CLA-199 (umpire metric), CLA-200 (top discoveries table), CLA-201 (harvest coverage), CLA-202 (top 120 threads), CLA-203 (linked GitHub repositories).

**Inventory.**

| Item | Count | Source |
|---|---|---|
| URLs listed in the section | 100 (94 blog, 3 Substack, 2 dataset, 1 paper) | `catalog.md:695-795` |
| URLs of those kinds in the full index | 971 blog, 65 Substack, 20 dataset, 1 paper | `links_index.json` |
| Linked pages saved as text | 14 | `raw/links/link_*.md` |
| Saved pages owned by siblings | 6 (three umpiremetrics pages, three GitHub READMEs) | CLA-199, CLA-203 |
| Saved pages with no usable content | 3 (Baseball-Reference home page, a Wikipedia article on US election forecasting, a duplicate of thehomeruns.org) | — |
| Saved pages in scope and unique to this brief | **5** | below |

The "blog" tag is a catch-all. The list I read (lines 695–782) includes app-store pages, package index pages, video links and eight Baseball Savant clip URLs. The single paper (arXiv 2609.28876, twelve language models against prediction markets) and the Substack posts were not saved, and web access is withheld in this runner, so their content is not tested here. One of the two datasets is a soccer odds set and is out of scope.

**The five pages and the claims taken from them.**

| Page | File | Claims that bear on a leg |
|---|---|---|
| Signal & Noise, "Can You Actually Beat Polymarket?" (index page of a four-part series) | `link_0209b7d5a7e1.md` | Ten strategies tested on 648 markets, all failed: longshot bias, momentum, illiquid markets, calendar arbitrage, copying profitable wallets, a sharp book's close as a signal, market making. "The price is already the best guess in the room." A +4.6% edge became −5.5% on a larger sample |
| Lakeshore Edge blog index | `link_e7fcb01d8c17.md` | Parlay finders' legs won about 21% against 52% for singles, so all six finders were deleted. 22,854 NBA games: market honest at every price, close sharper than open, lines move toward the winner. 8,000+ NFL games: home field fell from about 3.3 to 1.9 points, margins cluster on 3 and 7, wind and not cold lowers scoring. Their own Kalshi bot's dry-run record: 33–58 |
| picks-chat ("The Fixer") board | `link_83ec2d28819a.md` | Status definitions: "MODEL ALERT — the gap is too big to trust; usually the model missing news. Never a discount." "PASS — market already agrees." Record 54.3% (1,332–1,120) |
| baseballpredictions.net | `link_082e6fa3cf6a.md` | "62.1% win rate at 58%+ confidence, 5,986 picks"; 56.8% across 17,555 games; average closing-line value +0.83% |
| thehomeruns.org | `link_56a7b8a88158.md` | Navigation only: a "Dueness Calendar" and a "Form Board". The page states no numbers; the implied claim is that a player is due after a drought and that recent form predicts |

Only the index page of each site was saved. Where a claim is a one-line teaser (the Lakeshore items), I tested the claim as worded and did not assume the article's method.

---

## 3. Data and method

Everything was computed with single-line `jq` programs. Python and DuckDB are refused in this runner, so no parquet was read. The prototype in `CLA-204_scripts/` was written and **not executed**.

| Panel | Rows | Period | Source file | Used for |
|---|---|---|---|---|
| Tracked Kalshi legs, model or mid at 90%+, quote width 5c or less | 7,228 (NBA 2,615; NCAAB 4,287; NHL 326) | Dec 8–25, 2026 | `CLA-183_scripts/wf.jsonl` | Claims 1, 2, 3 |
| Placed Kalshi ticket-legs | 8,241 rows, 215 tickets | Dec 1–25 | `research/loss_autopsy/legs_all.jsonl` | Claim 1 on real fills, ticket outcomes |
| Placed NBA legs, holdout | 279 (133 at ask 90c+) | Dec 26 | `CLA-193_scripts/placed_lights_dec26.jsonl` | Class totals only (no model column) |
| Game tables with open and close | MLB 10,453; NCAAB 2,233; NCAAF 309; NHL 139 | 2021–2026 | `CLA-113_scripts/games_*.jsonl` | Claims 4, 7 |
| NFL games with close, weather, roof | 7,504 | 1999–2026 | `CLA-086_scripts/nfl_feat.jsonl` | Claims 5, 6 |
| Tracked NBA legs with last-5/10/20 records | 13,215 | Dec 3–25 | `CLA-193_scripts/nba_lights.jsonl` | Claim 8 |
| Graded Dabble legs with walk-forward outputs | 962 | Oct 21–Dec 2026 | `CLA-111_scripts/wf_legs.jsonl` | Dabble check |

**Rules applied throughout.**

- A prediction for date *d* uses only rows dated before *d*. The alert test (4.1) expands by slate date within sport. The wind test (4.5) expands by season: the table for season *S* is built from seasons before *S*.
- Standard errors are clustered by slate date for Kalshi legs, by month for MLB games, by game for the wind legs. Hit-rate differences are quoted in percentage points (pp) with the standard error in brackets.
- "Mid" is (bid + ask) / 2 on quotes 5c wide or tighter. "Model" is the production calibrated probability `cal_p`.
- Kalshi player-prop YES legs are counted in two classes, protected (`*PROT`) and standard, because they behave differently.
- I looked at bucket tables before choosing thresholds in two places (the 15 mph wind cut and the 85c alert cut). Both are flagged where they appear. Eight claim families were tested, so a single z of 2 is not evidence.

---

## 4. Results

### 4.1 Claim 1 — "a big model-versus-market gap is an alert, never a discount"

**Hit rate by gap (model minus mid), tracked legs, tight quotes.**

| Sport | Gap bucket | Legs | Hit | Mid | Model | Hit − mid (SE) |
|---|---|---|---|---|---|---|
| NBA | −2 to +2 pp | 2,583 | 93.0% | 93.0% | 93.5% | +0.0 (0.5) |
| NBA | +2 to +5 | 31 | 87.1% | 90.7% | 92.9% | −3.6 (5.0) |
| NCAAB | −5 or lower | 965 | 94.0% | 94.3% | 83.3% | −0.3 (0.6) |
| NCAAB | −5 to −2 | 439 | 94.3% | 93.6% | 90.3% | +0.7 (1.3) |
| NCAAB | −2 to +2 | 1,337 | 95.4% | 95.3% | 95.5% | +0.1 (0.6) |
| NCAAB | +2 to +5 | 593 | 93.8% | 92.2% | 95.4% | +1.6 (0.9) |
| NCAAB | +5 to +10 | 583 | 88.5% | 88.6% | 95.6% | −0.1 (1.3) |
| NCAAB | above +10 | 370 | 71.9% | 77.9% | 94.3% | −6.0 (2.7) |
| NHL | −2 to +2 | 268 | 93.3% | 91.7% | 92.8% | +1.6 (1.7) |
| NHL | +2 to +5 | 58 | 84.5% | 88.7% | 91.1% | −4.2 (2.1) |

The model's opinion carries no information in either direction once the mid is known. Where the model is 10+ pp above the market, legs hit 71.9%, which is 22 pp under the model. Where the model is 5+ pp below the market, legs hit 94.0%, which is 11 pp over the model. The mid is right in both tails.

Three cells sit below the mid by 3.6 to 6.0 pp (NBA +2 to +5, NHL +2 to +5, NCAAB above +10). That is the pattern the blog describes, so I tested it forward.

**Walk-forward test.** For each slate date and sport, estimate from earlier dates the average shortfall (mid − hit) on alert legs, shrink it toward zero with 50 pseudo-legs, floor it at zero, and subtract it from the mid on that day's alert legs. Three alert thresholds were scored. Brier difference against the bare mid; positive is worse.

| Universe | Legs | Brier of mid | Model | min(model, mid) | Alert at +2 pp | Alert at +5 pp | Alert at +10 pp |
|---|---|---|---|---|---|---|---|
| All tracked | 7,228 | 0.06856 | +0.00506 (0.00081) | +0.00194 (0.00035) | +0.00004 (0.00006) | −0.00000 (0.00010) | −0.00006 (0.00019) |
| Model 90%+ | 6,244 | 0.06901 | +0.00378 (0.00083) | +0.00017 (0.00009) | +0.00004 (0.00006) | −0.00000 (0.00011) | −0.00007 (0.00022) |
| Mid 90%+ | 6,116 | 0.05666 | +0.00246 (0.00050) | +0.00230 (0.00043) | +0.00007 (0.00002) | +0.00013 (0.00004) | no legs |
| NBA | 2,615 | 0.06513 | +0.00002 (0.00011) | −0.00001 (0.00003) | +0.00001 (0.00000) | no legs | no legs |
| NCAAB | 4,287 | 0.07012 | +0.00849 (0.00086) | +0.00328 (0.00034) | +0.00006 (0.00010) | −0.00000 (0.00016) | −0.00010 (0.00032) |
| NHL | 326 | 0.07566 | +0.00026 (0.00034) | −0.00001 (0.00003) | −0.00008 (0.00011) | no legs | no legs |

Alert legs scored: 1,635 at +2 pp (NCAAB 1,546, NHL 58, NBA 31), 953 at +5 pp and 370 at +10 pp (all NCAAB).

No alert correction beats the mid. On legs the market itself prices at 90c or better, shading them because the model is higher makes the forecast worse (z about 3 at both thresholds).

The in-sample shortfall on the largest gaps did not persist. Model-90% NCAAB legs with a mid under 85c:

| Period | Legs | Hit | Mid |
|---|---|---|---|
| Dec 8–15 | 187 | 69.0% | 77.5% |
| Dec 16–23 | 201 | 78.6% | 77.5% |
| Both | 388 | 74.0% | 77.5% (model 92.9%) |

**Model-90% legs by where the mid sits.** This is the table that matters for a pre-bet audit.

| Mid | Sport | Legs | Hit | Model | Mid |
|---|---|---|---|---|---|
| under 85c | NCAAB | 388 | 74.0% | 92.9% | 77.5% |
| 85–90c | NBA | 169 | 90.5% | 90.4% | 89.3% |
| 85–90c | NCAAB | 463 | 86.6% | 93.8% | 87.5% |
| 85–90c | NHL | 92 | 88.0% | 90.7% | 88.7% |
| 90c+ | NBA | 2,404 | 93.2% | 93.7% | 93.3% |
| 90c+ | NCAAB | 2,494 | 95.1% | 95.3% | 94.8% |
| 90c+ | NHL | 234 | 93.2% | 93.2% | 92.1% |

**Placed legs, ask 90c+, Dec 1–25 (unique legs), by model minus ask.**

| Class | Gap bucket | Legs | Hit | Ask | Model | Hit − ask (SE) |
|---|---|---|---|---|---|---|
| NO | −5 or lower | 117 | 94.9% | 93.0c | 84.4% | +1.9 (1.2) |
| NO | −5 to −2 | 149 | 96.0% | 92.6c | 89.3% | +3.4 (1.2) |
| NO | −2 to +2 | 872 | 92.0% | 93.0c | 92.9% | −1.0 (0.8) |
| NO | +2 to +5 | 51 | 96.1% | 91.5c | 94.7% | +4.6 (1.0) |
| NO | above +5 | 4 | 4 of 4 | 90.5c | 96.3% | — |
| `*PROT` YES | −5 or lower | 11 | 11 of 11 | 93.8c | 86.6% | — |
| `*PROT` YES | −5 to −2 | 29 | 86.2% | 92.7c | 89.7% | −6.5 (4.4) |
| `*PROT` YES | −2 to +2 | 203 | 87.2% | 93.2c | 92.6% | −6.0 (0.6) |
| `*PROT` YES | +2 to +5 | 4 | 3 of 4 | 93.0c | 96.5% | — |
| Standard YES | −5 or lower | 35 | 85.7% | 92.1c | 84.6% | −6.4 (4.0) |
| Standard YES | −5 to −2 | 46 | 89.1% | 92.2c | 89.0% | −3.0 (5.2) |
| Standard YES | −2 to +2 | 316 | 89.9% | 92.1c | 92.0% | −2.2 (1.6) |
| Standard YES | +2 to +5 | 24 | 24 of 24 | 92.5c | 95.7% | — |
| Standard YES | above +5 | 9 | 5 of 9 | 91.8c | 98.6% | — |

Read across the NO rows: the legs where the model was most pessimistic beat their ask, and so did the legs where it was most optimistic. The gap does not order outcomes. Protected floors at 90c+ hit 216 of 247 (87.4%) against an average ask near 93c whatever the model said.

Counting note: a leg bought on several tickets at different asks is counted once in this table, at one of its asks. Counting every protected leg that was bought at 90c+ on any ticket gives 254 legs and 223 hits (87.8%): Dec 21, 102 of 118; Dec 22, 6 of 7; Dec 23, 90 of 101; Dec 25, 25 of 28. On the Dec 26 holdout protected floors at 90c+ hit 92 of 101 (91.1%, ask 94.4c), NO legs 24 of 25, standard YES 6 of 7. That file has no model column, so the gap split cannot be repeated on it.

The only cell that fits the blog's warning on real fills is standard YES with the model 5+ pp above a 90c+ ask: 5 of 9. Nine legs.

**Verdict.** The claim is true as a description and adds nothing as a rule. A model-90% leg whose mid is under 85c is a 74% leg, and the existing ask floor already refuses it. Do not shade below the mid, and do not use a pessimistic model as a veto on a market-90% leg.

### 4.2 Claim 2 — "parlay finders pick losing legs"

Lakeshore Edge reports that legs chosen by its parlay finders won about 21% against 52% for its singles. The mechanism would be selection: ranking by model edge picks the legs where the model is most wrong. Test: on each slate take the top 16 legs, one per game, under five ranking rules. Thirteen slates between Dec 8 and Dec 23 had 16 qualifying legs under every rule.

| Ranking rule | Legs | Hits | Hit rate | Model said | Mid said | Avg ask | Perfect slips of 13 | Joint per model | Joint per mid |
|---|---|---|---|---|---|---|---|---|---|
| Model edge (model − ask), model 90%+ | 208 | 156 | **75.0%** | 92.7% | 78.2% | 79.0c | **0** | 29.7% | 2.4% |
| Model edge, model 90%+ and mid 90%+ | 208 | 193 | 92.8% | 97.4% | 91.8% | 92.8c | 4 | 66.6% | 26.1% |
| Most pessimistic model (ask − model), mid 90%+ | 208 | 194 | 93.3% | 78.6% | 93.2% | 94.3c | 1 | 3.4% | 32.5% |
| Highest model probability | 208 | 192 | 92.3% | 98.5% | 92.9% | 94.1c | 4 | 78.5% | 30.6% |
| Highest mid | 208 | 204 | **98.1%** | 95.3% | 97.9% | 98.8c | **9** | 46.3% | 71.3% |

Hits per slate, in date order:

- Model edge: 12, 12, 14, 12, 9, 9, 12, 11, 12, 12, 14, 13, 14
- Highest model: 13, 15, 16, 14, 14, 15, 14, 16, 15, 16, 16, 13, 15
- Highest mid: 16, 16, 15, 16, 16, 16, 16, 16, 15, 16, 16, 15, 15

Paired by slate, the mid ranking beat the edge ranking by 3.7 legs per slip (t = 6.9) and the model ranking by 0.9 legs (t = 2.8). The mid ranking's nine perfect slips of 13 (69%) match the 71.3% its own mids implied, so the mid is calibrated at slip level as well as leg level. The rows for "highest model" and "highest mid" reproduce CLA-183; the three edge rows are new.

**In dollars**, one $10 ticket per slate, paid at the product of posted asks, with no fees and no RFQ improvement:

| Ranking rule | Staked | Returned | Net | Expected return if the mid is true |
|---|---|---|---|---|
| Model edge, model 90%+ | $130 | $0.00 | −$130.00 | $109.92 |
| Model edge, model and mid 90%+ | $130 | $114.63 | −$15.37 | $109.79 |
| Highest model | $130 | $109.60 | −$20.40 | $106.06 |
| Highest mid | $130 | $110.96 | −$19.04 | $113.14 |

No rule made money at posted asks. Sixteen legs each priced about 1c above the mid cost roughly 13% of stake, and ranking by mid does not change that; it changes how often the slip cashes (9 times in 13 against 0 to 4). That matches the brief's instruction to rank on hit probability, and it is the reason the RFQ multiplier work matters more than leg selection for the dollar result.

**Placed tickets.** Among 177 fully graded tickets (16 dates, 2 to 150 legs, median 34), split into thirds by the ratio of the model's joint probability to the product of asks:

| Third | Model ÷ ask product | Tickets | All legs hit | Avg ask product | Avg model product |
|---|---|---|---|---|---|
| Model most pessimistic | 0.12–0.96 | 59 | 0 | 1.4% | 0.8% |
| Middle | 0.96–1.06 | 59 | 1 | 6.4% | 6.4% |
| Model most optimistic | 1.06–5.99 | 59 | 0 | 3.3% | 4.2% |

One ticket of 177 had every leg hit; the ask products sum to 6.5. The ledger's `ticket_won` flag is true for four tickets, because it counts cash-outs (documented in the loss-autopsy notes). Tickets on a slate share legs, so these are not 177 independent trials. The table shows only that the model's claimed advantage did not pick out winners.

**Verdict.** Confirmed and already policy: rank by mid, one leg per game, never by model edge.

### 4.3 Claim 3 — "the price is the best guess"; longshot bias and thin markets

The Signal & Noise series tested favourite–longshot bias and illiquid markets on Polymarket and found nothing. The same check at our end of the price range:

| Mid band | Legs | Hit | Mid | Ask | Model | Hit − mid (SE) | Hit − ask |
|---|---|---|---|---|---|---|---|
| under 90c (model 90%+) | 1,112 | 82.9% | 84.4% | 85.4c | 92.7% | −1.5 (0.9) | −2.5 |
| 90–92c | 1,716 | 91.3% | 90.9% | 91.9c | 90.3% | +0.4 (0.5) | −0.6 |
| 92–94c | 1,511 | 92.7% | 92.8% | 93.8c | 91.8% | −0.1 (0.5) | −1.1 |
| 94–96c | 1,217 | 94.2% | 94.8% | 95.8c | 93.4% | −0.6 (0.7) | −1.7 |
| 96–98c | 1,368 | 97.4% | 96.8% | 97.9c | 95.0% | +0.6 (0.5) | −0.5 |
| 98c+ | 304 | 98.4% | 98.2% | 99.0c | 95.2% | +0.2 (0.6) | −0.6 |

| Split (mid 90c+) | Legs | Hit | Mid | Hit − mid (SE) |
|---|---|---|---|---|
| Width 2c or less | 4,371 | 94.0% | 93.7% | +0.3 (0.2) |
| Width 3–5c | 1,745 | 93.6% | 94.0% | −0.4 (0.4) |
| NO legs | 4,445 | 94.2% | 94.0% | +0.2 (0.2) |
| YES legs | 1,671 | 93.2% | 93.2% | −0.0 (0.5) |
| NBA NO | 1,862 | 93.6% | 93.4% | +0.2 (0.6) |
| NBA YES | 584 | 91.6% | 92.5% | −0.9 (0.6) |
| NCAAB NO | 2,349 | 94.7% | 94.6% | +0.1 (0.6) |
| NCAAB YES | 1,087 | 94.0% | 93.6% | +0.4 (0.9) |
| NHL NO | 234 | 93.2% | 92.1% | +1.0 (2.0) |

No favourite–longshot bias in the mid between 90c and 99c, no side effect, no width effect inside 5c. The ask overstates by 0.5 to 1.7 pp. This agrees with CLA-103 and CLA-125 and is the reason the alert test in 4.1 had nothing left to find.

One place where a sportsbook price does understate heavy favourites is the proportional no-vig moneyline in NCAAB (next section). That is a de-vig artefact of a two-way book price with a margin, and it does not appear in Kalshi mids.

### 4.4 Claim 4 — "the close is sharper than the open and moves toward the winner"

| Sport | Games with both | Brier, open | Brier, close | Open − close (SE) | Games moved 2+ pp | Side moved toward: won | Its closing price | Its opening price |
|---|---|---|---|---|---|---|---|---|
| MLB 2021–Aug 2025 | 10,453 | 0.24106 | 0.24062 | +0.00044 (0.00024) | 4,094 | 54.1% | 54.0% | 50.6% |
| NCAAB 2026–27 | 2,065 | 0.1621 | 0.1610 | +0.00113 (0.00079) | 858 | 55.7% | 55.7% | 51.0% |
| NCAAF 2026 | 305 | 0.1890 | 0.1886 | +0.00043 (0.00354) | 215 | 55.3% | 58.4% | 51.6% |
| NHL 2026–27 | 139 | 0.2266 | 0.2243 | +0.00227 (0.00240) | 42 | 64.3% | 55.5% | 51.9% |

The close is better in all four sports. In MLB and NCAAB, the side the line moved toward won at its closing price to within 0.1 pp. A leg priced off an old line is therefore wrong by the size of the move, and a leg priced off the latest line is not. CLA-113 measured the same thing on tail legs. NBA and NFL files carry spreads and totals only, so they are not in this table.

**Closing moneyline favourites, NCAAB (DraftKings, proportional no-vig).**

| Close band | Games | Won | Close | Won − close (SE) |
|---|---|---|---|---|
| under 58% | 411 | 46.7% | 53.6% | −6.9 (2.3) |
| 58–65% | 318 | 59.1% | 61.3% | −2.2 (2.8) |
| 65–75% | 359 | 71.3% | 70.0% | +1.3 (1.7) |
| 75–85% | 286 | 77.6% | 80.0% | −2.4 (2.4) |
| 85–90% | 173 | 87.3% | 87.5% | −0.3 (2.4) |
| 90–95% | 240 | 95.8% | 92.9% | +3.0 (1.0) |
| 95%+ | 278 | 99.6% | 96.7% | +3.0 (0.4) |

Heavy NCAAB favourites win about 3 pp more often than a proportional de-vig says (518 games at 90%+). CLA-193 found the same and showed power de-vig closes most of it. It is listed here because it qualifies the Lakeshore line "honest at every price": true for a mid, not for a proportionally de-vigged book price at the extremes. NCAAF has 18 games at 90%+ (16 won); too few to say.

**Verdict.** Confirmed; no new rule. Keep re-pricing every leg at the most recent quote before placement.

### 4.5 Claim 5 — "wind, not cold, kills NFL overs"

This is the only claim that produced something the closing number does not already contain. It is also not new: I found after running the test that CLA-086 had measured the same effect from the same nflverse file. What follows is an independent replication on different rungs (±10.5 to ±21.5 against CLA-086's ±14 to ±24), a different split (2006–2015 against 2016–2026, where CLA-086 used 1999–2019 against 2020–2026) and with a control CLA-086 did not run.

| | CLA-086 (as reported there) | This brief |
|---|---|---|
| YES Over floor in 15+ mph wind | total − 14: 83.6% against 86.4% predicted (359 games); total − 21: 95.0% against 95.7% | close − 14.5: 82.6% against 87.5% (466 games); close − 21.5: 94.0% against 96.0% |
| NO Over ceiling in 15+ mph wind | total + 21: 95.8% against 92.6%; total + 24: 97.5% against 94.8% | close + 21.5: 95.3% against 92.5%; close + 17.5: 92.3% against 88.2% |
| Separate wind probability table | No Brier gain over all games (0.05364 against 0.05362); helps ceilings inside the windy subset | −0.00015 (z −1.7) over all games; −0.00175 (z −2.7) on ceilings inside the windy subset |
| Decision | Block floors in wind; ceilings are a preference, probability not raised; at most 2 wind-preferred ceilings per ticket | Agree with all three |

**Raw check, outdoor and open-roof games with recorded wind, total points minus closing total.**

| Period | Wind | Games | Mean residual (SE) | Over rate |
|---|---|---|---|---|
| 1999–2012 | 0–9 mph | 1,731 | +1.38 (0.32) | 50.7% |
| 1999–2012 | 10–14 mph | 672 | +1.28 (0.53) | 50.2% |
| 1999–2012 | 15+ mph | 413 | −1.38 (0.70) | 42.0% |
| 2013–2026 | 0–9 mph | 1,610 | +0.83 (0.34) | 51.8% |
| 2013–2026 | 10–14 mph | 552 | −1.29 (0.53) | 41.4% |
| 2013–2026 | 15+ mph | 271 | −1.55 (0.76) | 44.6% |

| Period | Temperature, wind under 10 mph | Games | Mean residual (SE) | Over rate |
|---|---|---|---|---|
| 1999–2012 | 32°F or colder | 93 | +2.98 (1.43) | 56.5% |
| 1999–2012 | warmer | 1,638 | +1.29 (0.33) | 50.4% |
| 2013–2026 | 32°F or colder | 94 | +1.07 (1.53) | 53.8% |
| 2013–2026 | warmer | 1,516 | +0.82 (0.34) | 51.7% |

Games in 15+ mph wind finished about 1.4 to 1.5 points under the closing total in both halves. Cold without wind did not lower scoring against the close. The 10–14 mph bucket shows the effect only in the second half, so there is no clean dose–response and I set the flag at 15 mph. I chose that cut after seeing this table and before reading CLA-086 and CLA-026, which had fixed the same 15 mph cut earlier.

**Walk-forward tail legs.** For each season from 2006 to 2026, build two line-relative probability tables from all earlier seasons: one pooled, one split by windy (15+ mph) versus not. Score every outdoor game of that season with recorded wind on eight legs: NO Over at close + K and YES Over at close − K, for K of 10.5, 14.5, 17.5 and 21.5. 3,795 games; 466 windy.

| Leg | Wind | Games | Hit | Pooled table said | Wind table said | Hit 2006–2015 | Hit 2016–2026 |
|---|---|---|---|---|---|---|---|
| NO Over close + 10.5 | calm | 3,329 | 76.4% | 76.1% | 75.3% | 75.2% | 77.7% |
| NO Over close + 10.5 | 15+ | 466 | 83.5% | 76.0% | 80.6% | 82.8% | 84.3% |
| NO Over close + 14.5 | calm | 3,329 | 84.5% | 83.7% | 83.4% | 83.4% | 85.6% |
| NO Over close + 14.5 | 15+ | 466 | 88.8% | 83.7% | 85.4% | 88.9% | 88.7% |
| **NO Over close + 17.5** | calm | 3,329 | 88.8% | 88.2% | 87.9% | 87.6% | 90.2% |
| **NO Over close + 17.5** | 15+ | 466 | **92.3%** | 88.2% | 90.2% | 92.7% | 91.7% |
| **NO Over close + 21.5** | calm | 3,329 | 93.5% | 92.5% | 92.3% | 92.8% | 94.2% |
| **NO Over close + 21.5** | 15+ | 466 | **95.3%** | 92.5% | 93.5% | 94.7% | 96.1% |
| YES Over close − 10.5 | calm | 3,329 | 79.4% | 79.0% | 79.9% | 79.8% | 79.0% |
| YES Over close − 10.5 | 15+ | 466 | 74.3% | 79.0% | 73.4% | 76.0% | 72.1% |
| YES Over close − 14.5 | calm | 3,329 | 87.7% | 87.5% | 88.1% | 87.4% | 88.0% |
| YES Over close − 14.5 | 15+ | 466 | 82.6% | 87.5% | 83.4% | 83.2% | 81.9% |
| **YES Over close − 17.5** | calm | 3,329 | 92.2% | 92.0% | 92.5% | 92.2% | 92.2% |
| **YES Over close − 17.5** | 15+ | 466 | **88.8%** | 92.0% | 88.7% | 88.5% | 89.2% |
| **YES Over close − 21.5** | calm | 3,329 | 96.0% | 96.0% | 96.3% | 96.3% | 95.7% |
| **YES Over close − 21.5** | 15+ | 466 | **94.0%** | 96.0% | 93.7% | 94.7% | 93.1% |

The windy halves are 262 games (2006–2015) and 204 (2016–2026). In both, the NO Over ceiling gains and the YES Over floor loses, at every rung.

| Brier, wind table minus pooled table | Legs | Games | Difference (game-clustered SE) | z |
|---|---|---|---|---|
| NO Over, all games | 15,180 | 3,795 | −0.00015 (0.00009) | −1.7 |
| YES Over, all games | 15,180 | 3,795 | −0.00012 (0.00015) | −0.8 |
| NO Over, windy games only | 1,864 | 466 | −0.00175 (0.00066) | −2.7 |
| YES Over, windy games only | 1,864 | 466 | −0.00106 (0.00112) | −0.9 |

Over all games the gain is small, which is what CLA-086 reported ("a wind-bucket table did not beat the pooled table"). It is concentrated in the 12% of games that are windy, and there the hit-rate gaps at the 90%+ rungs are 2 to 4 pp: NO Over close + 17.5 runs 4.1 pp above the pooled expectation (binomial SE 1.2, z 3.3); YES Over close − 17.5 runs 3.2 pp below (SE 1.5, z −2.2).

**Is it just that windy games have lower totals?** Windy games close about 1.2 points lower (41.8 against 43.0 in 2006–2015). A lower total narrows both tails, which would raise both legs. Matching calm games to the windy games' mix of closing-total bands:

| Leg | Windy, 466 games | Calm, same total mix |
|---|---|---|
| NO Over close + 17.5 | 92.3% | 88.9% |
| YES Over close − 17.5 | 88.8% | 92.5% |
| NO Over close + 21.5 | 95.3% | 93.5% |
| YES Over close − 21.5 | 94.0% | 96.2% |

The two legs move in opposite directions, so this is a shift in the centre of the distribution and not a change in spread. By total band the NO Over gain is uneven: +6.7 pp at totals of 40–44.5 (196 windy games), nil at 45–49.5 (122 games).

**What the replication changes: nothing in the rule.** CLA-086's floor block costs only a refused leg, so it is reasonable to run on observed-wind evidence. Going further and raising a ceiling's probability in wind is not supported, for these reasons:

1. The wind value is what nflverse recorded for the game, not a forecast available at bet time. Forecast error will shrink the effect by an amount I did not measure. CLA-086 cites CLA-026: a forecast of 15+ mph fires on about 4% of outdoor NFL games against about 11% for observed wind.
2. The comparison is against a table built on the closing total, not against a Kalshi or sportsbook tail price. A tail-total ask may already lean under in wind. No NFL alt-total price history is readable here.
3. Coverage has collapsed: wind is recorded for 636 of 777 outdoor games in 2022–2025 and 44 of 161 in 2026, with no windy game recorded this season. The later half of the test is thinner than it looks.
4. Eight claim families were tested in this brief. The windy-only Brier z of −2.7 does not survive a strict correction on its own; the hit-rate gaps at the two 90%+ rungs do, but the four rungs share games. The agreement with CLA-086 is not independent evidence, because both briefs read the same games.
5. Windy games cluster by week (CLA-086 counted 684 windy games in 333 weeks), so wind-preferred ceilings on one slate share a cause and should not be treated as independent boosters.
6. `research/live_snipe/tail_total_boosters.py` (1,281 lines as read at 02:41 PST) carries a `weather` detail field through at line 1030 and contains no wind term. A search of `research/live_snipe/*.py` for `wind_mph`, `wind15`, `wind_15` and `windy` returned nothing, so as far as that search shows the CLA-086 floor block is specified and not yet built. I did not search other directories.

### 4.6 Claim 6 — "NFL home field is dying"; key numbers

| Seasons | Games (non-neutral) | Mean home margin | Mean closing spread, home | Margin − spread (SE) | Home cover rate | Home beats spread by 10.5+ | Home misses by 10.5+ | Beats by 14.5+ | Misses by 14.5+ |
|---|---|---|---|---|---|---|---|---|---|
| 1999–2009 | 2,896 | 2.71 | 2.60 | +0.11 (0.25) | 48.9% | 21.5% | 21.0% | 14.9% | 14.0% |
| 2010–2018 | 2,368 | 2.59 | 2.42 | +0.17 (0.27) | 49.4% | 20.6% | 19.5% | 13.8% | 12.4% |
| 2019–2022 | 1,084 | 1.11 | 1.71 | −0.60 (0.39) | 47.6% | 17.9% | 20.9% | 11.1% | 12.4% |
| 2023–2026 | 1,053 | 2.13 | 1.63 | +0.50 (0.39) | 50.1% | 21.0% | 18.7% | 13.0% | 12.1% |

The home edge did fall, from about 2.7 points to between 1.1 and 2.1, and the closing spread fell with it (2.6 to 1.6). The residual is inside 1.6 standard errors in every era. For tail-spread boosters the question is whether one side of a spread ± 10.5 or ± 14.5 leg is safer, and the answer changes sign between 2019–2022 and 2023–2026. No rule.

| Final margin (absolute) | 1999–2014 (4,248 games) | 2015–2026 (3,256 games) |
|---|---|---|
| 1 | 3.9% | 4.5% |
| 2 | 3.7% | 4.6% |
| 3 | 15.3% | 14.9% |
| 4 | 5.1% | 4.7% |
| 6 | 5.3% | 7.0% |
| 7 | 9.3% | 8.6% |
| 10 | 6.1% | 4.8% |
| Margin within half a point of the close | 5.8% | 7.4% |

Margins still cluster on 3 and 7. This is descriptive: one margin in seven lands exactly on 3, so an alternate-spread rung that sits just past 3 or 7 buys more probability per half point than any other. I did not walk-forward test a rung-choice rule built on it, so it is recorded as a note for whoever next audits alternate-spread rung selection, with no verdict.

### 4.7 Claim 7 — "62.1% at 58%+ confidence"

MLB consensus closing moneyline, 10,453 games, April 2021 to August 2025:

| Closing favourite band | Games | Won | Close | Won − close (SE, month clusters) |
|---|---|---|---|---|
| under 58% | 5,585 | 54.2% | 53.9% | +0.3 (0.7) |
| 58–65% | 3,388 | 59.4% | 61.1% | −1.7 (1.1) |
| 65–75% | 1,437 | 69.1% | 68.4% | +0.7 (1.1) |
| 75%+ | 43 | 74.4% | 76.4% | −2.0 (5.8) |

| Closing favourite 58%+ | Games | Won | Close |
|---|---|---|---|
| 2021 | 903 | 62.9% | 63.3% |
| 2022 | 1,196 | 63.6% | 63.7% |
| 2023 | 1,090 | 61.2% | 63.3% |
| 2024 | 987 | 63.9% | 63.1% |
| 2025 (to Aug 16) | 692 | 59.3% | 63.2% |
| All | 4,868 | **62.4%** | 63.4% |

Backing every closing favourite priced at 58% or better wins 62.4%. The site's headline of 62.1% at "58%+ confidence" is that number. Its all-games 56.8% compares with 58.0% for all closing favourites. Nothing on the saved page shows information beyond the favourite's price, and a high win rate on favourites says nothing about value. MLB has no leg above 85% on a moneyline (43 games at 75%+ in five seasons), so moneylines cannot serve as 90%+ legs in this sport in any case.

**Verdict.** Reject. Useful only as a reminder for the track-record audit: compare any quoted win rate with the rate from backing the market favourite at the same threshold.

### 4.8 Claim 8 — "dueness" and form boards

Tracked NBA legs, quotes 5c wide or tighter. "Record" is how often the leg's own side won over the player's last 5 and last 20 games at that rung.

| Universe | Flag | Legs | Hit | Mid | Hit − mid (SE) |
|---|---|---|---|---|---|
| NO, mid 90c+ | Ceiling held 20 of 20 ("due for a breakout") | 591 | 95.4% | 94.4% | +1.1 (1.0) |
| NO, mid 90c+ | Other, full history | 1,645 | 93.4% | 93.1% | +0.3 (0.6) |
| NO, mid 90c+ | Short history (under 5 recent or under 15 of last 20) | 129 | 90.7% | 93.4% | −2.7 (2.1) |
| YES, mid 90c+ | Floor cleared 20 of 20 | 181 | 91.7% | 93.3% | −1.5 (1.4) |
| YES, mid 90c+ | Other, full history | 555 | 92.8% | 92.3% | +0.5 (0.8) |
| YES, mid 90c+ | Short history | 42 | 88.1% | 92.0% | −3.9 (4.1) |
| Any side, mid under 90c | Cold last 5 (2 or fewer) with good last 20 (70%+): "due to bounce back" | 280 | 74.3% | 75.9% | −1.7 (2.0) |
| Any side, mid under 90c | Hot last 5 (5 of 5) with weak last 20 | 164 | 79.9% | 74.3% | +5.6 (2.3) |
| Any side, mid under 90c | Perfect 20 | 298 | 86.9% | 85.6% | +1.3 (1.7) |
| Any side, mid under 90c | Other | 8,175 | 79.3% | 79.1% | +0.2 (0.5) |

A player is not "due". A ceiling that has held 20 straight games holds slightly more often than its price says. Legs coming off a cold five do not bounce back beyond their price. The one cell above 2 standard errors (hot five on a weak twenty, +5.6 pp, 164 legs) is under 90c, is one of thirteen cells computed (three with under 10 legs or no flag are omitted from the table), and points the opposite way from dueness. The short-history legs run 3 pp under their mid on 171 legs (not significant); that is carried as a shadow flag because it is cheap and plausible.

**Verdict.** Reject dueness. This agrees with the traffic-light results in CLA-193.

### 4.9 Dabble

The Dabble leg table (962 graded legs, 39 dates, Oct 21–Dec 25) has no room for an alert test: where both exist, the builder's probability sits within 5 pp of the market anchor on 483 of 486 legs, and more than 5 pp above it on one. The comparison that can be made is by how the leg was priced:

| Pricing tier | Legs | Dates | Hit | Probability used |
|---|---|---|---|---|
| Anchored to Dabble's own price | 503 | 25 | 69.6% | 66.4% (anchor) |
| Model only, no market anchor | 302 | 12 | 60.3% | 67.6% (model) |

Model-only legs fell 7.3 pp short of the model's number. Anchored legs beat their anchor by 3.2 pp. This repeats CLA-111 and is the Dabble form of the same result: where a price exists, use it; where none exists, the model overstates. The builder's highest probability in the panel is 0.94, and CLA-183 counted 47 builder legs at 0.90+ (46 hit), which is too few for a 90%+ bucket test of any of these claims. A slip stays at exactly 16 legs; nothing here changes how those 16 are chosen beyond "prefer anchored legs".

---

## 5. What was not tested, and why

- **The paper and the Substack posts.** Pages not saved; web withheld. Nothing is claimed about them.
- **Lakeshore's NBA study on its own sample.** Our NBA game table has spreads and totals but no moneyline, so claim 4 was tested on MLB, NCAAB, NCAAF and NHL.
- **Closing-line value as a faster audit metric** ("stabilises about 7 times faster than win rate"). It would need an entry price and a closing mid for every placed leg. CLA-098 found the post-mortem pipeline's closing-line figures biased, so I did not build on them.
- **A wind forecast as of bet time.** I did not locate or read a forecast archive. CLA-026 worked from a forecast feed (CLA-086 quotes its 4% firing rate), so one exists somewhere; joining it to these games is the open job.
- **The gap split on the Dec 26 holdout.** That file carries no model probability.
- **Key-number rung selection.** Descriptive only (4.6).

---

## 6. Impact on the brief's priority areas

| Priority | What this section's material gives | Size |
|---|---|---|
| Protected star floors | Nothing. Protected YES floors at 90c+ hit 216 of 247 (87.4%) on Dec 21–25 and 92 of 101 on Dec 26, against asks of 93–94c, and the model-versus-ask gap does not separate winners from losers. `*PROT` stays mandatory on every YES player prop; none of these pages bears on it | 0 |
| Right-tail breakouts (NO ceilings) | "Due for a breakout" is false: 20-for-20 ceilings hit 95.4% against a 94.4% mid. A pessimistic model is not a veto on a market-90% ceiling (NO legs with the model 5+ pp under a 90c+ ask hit 94.9%) | 0, removes two tempting vetoes |
| Independent tail-total and spread boosters | NFL wind of 15+ mph: NO Over close + 17.5 hit 92.3% against 88.2%; YES Over close − 17.5 hit 88.8% against 92.0%. Replicates CLA-086's floor block and ceiling preference; adds no rule. No home/away tilt on tail spreads | 0 new. The existing rule is worth 2 to 5 pp on floors in about 12% of outdoor NFL games on observed wind, less on a forecast |
| Dabble 16-leg accuracy | Model-only legs overstate by 7.3 pp; anchored legs do not. Already known from CLA-111 | 0 new |
| Combo multiplier efficiency | Ranking by model edge produced 0 perfect 16-leg slips in 13; ranking by mid produced 9. At posted asks every ranking still returned less than staked ($110.96 on $130 for the best), so the multiplier, not leg choice, decides the dollar result | Confirms current policy |
| Pre-bet and post-mortem audit | Three cheap labels (section 7.1). One track-record check: quote any win rate beside the market-favourite rate at the same threshold | Labels only |

If a safer ceiling rung is at its exposure cap, the standing rule applies unchanged: switch to a different player; nothing here supports dropping to a tighter rung.

---

## 7. Shadow specification

Nothing below changes a placed ticket. Stakes attached to any shadow row are $0.

### 7.1 Feature definitions

| Feature | Definition | Inputs available before the bet | Use |
|---|---|---|---|
| `mid` | (bid + ask) / 2 from the most recent quote, only if ask − bid ≤ 0.05 | Kalshi quote | Leg probability for ranking |
| `gap_model_mid` | `cal_p − mid` | production calibrator, quote | Audit only |
| `alert_label` | `MODEL_ALERT` if `cal_p ≥ 0.90` and `mid < 0.85`; `MODEL_HIGH` if gap ≥ +0.05; `MODEL_LOW` if gap ≤ −0.05; else `AGREE` | as above | Audit label. No probability change |
| `rank_key` | `mid`, descending, one leg per game | quote | Top-N selection. Never `cal_p − ask` |
| `short_hist` | NBA prop leg whose player has fewer than 5 games in the last-5 window or fewer than 15 in the last-20 window | box scores before the slate date | Shadow flag |
| `nfl_wind15` | 1 if the game is outdoors or open-roof and forecast sustained wind at kickoff is 15 mph or more, from a forecast issued before the bet; 0 if under 15; null if indoors or no forecast | stadium roof, a timestamped forecast | Logged to verify the CLA-086 rule on forecast wind. The rule itself belongs to CLA-086 |
| `p_tail_pooled`, `p_tail_wind` | Share of earlier-season outdoor games with (final total − closing total) below +K for NO Over, above −K for YES Over; pooled, and split by `nfl_wind15` | closing total history through the prior season | Shadow probabilities; `p_tail_wind` is never used to price a leg |

Reference values for the wind tables, from the 2006–2026 walk-forward (realised, not fitted):

| K | NO Over, calm | NO Over, windy | YES Over, calm | YES Over, windy |
|---|---|---|---|---|
| 10.5 | 76.4% | 83.5% | 79.4% | 74.3% |
| 14.5 | 84.5% | 88.8% | 87.7% | 82.6% |
| 17.5 | 88.8% | 92.3% | 92.2% | 88.8% |
| 21.5 | 93.5% | 95.3% | 96.0% | 94.0% |

Shadow thresholds: flag `WIND_PREFER_NO_OVER` on NO Over legs at K ≥ 17.5 in windy games; flag `WIND_VETO_YES_OVER` on YES Over floors at any K in windy games. These mirror CLA-086's floor block and ceiling preference so that the shadow log can check them against a forecast; they are not a second rule.

### 7.2 Pseudocode

```
for leg in candidate_legs(slate):                      # all six sports
    q = latest_quote(leg, before=now)
    if q is None or q.ask - q.bid > 0.05:
        emit(leg, alert_label="NO_TIGHT_QUOTE"); continue
    mid = (q.bid + q.ask) / 2
    gap = leg.cal_p - mid
    label = ("MODEL_ALERT" if leg.cal_p >= 0.90 and mid < 0.85 else
             "MODEL_HIGH"  if gap >=  0.05 else
             "MODEL_LOW"   if gap <= -0.05 else "AGREE")
    row = {mid, gap, label, p_shadow = mid}            # no shading below the mid

    if leg.sport == "nba" and leg.is_player_prop:
        row.short_hist = (n_games_last5(leg.player) < 5) or (n_games_last20(leg.player) < 15)

    if leg.sport == "nfl" and leg.market == "game_total":
        w = forecast_wind_mph(leg.game, issued_before=now)     # None if roof closed or no forecast
        row.nfl_wind15 = None if w is None else int(w >= 15)
        K = abs(leg.threshold - closing_or_current_total(leg.game))
        row.p_tail_pooled = table_pooled(leg.side, K, seasons < leg.season)
        row.p_tail_wind   = table_wind(leg.side, K, row.nfl_wind15, seasons < leg.season)
        if row.nfl_wind15 == 1 and leg.side == "NO_OVER"  and K >= 17.5: row.wind_flag = "WIND_PREFER_NO_OVER"
        if row.nfl_wind15 == 1 and leg.side == "YES_OVER":               row.wind_flag = "WIND_VETO_YES_OVER"
    emit(leg, row)

shadow_top16 = take_one_per_game(sort(rows, key=mid, descending), 16)   # rank_key = mid
```

A Python version of the same logic is in `CLA-204_scripts/cla204_external_claims_shadow.py`. It has not been run.

### 7.3 Shadow output schema

One JSON object per leg per evaluation, appended to `research/claude_architect/shadow/cla204_external_claims.jsonl` (proposed path; not created).

| Field | Type | Meaning |
|---|---|---|
| `ts_eval` | ISO-8601 string | When the row was computed; must precede game start |
| `slate_date` | string | Local slate date |
| `sport` | enum of six | `nba`, `nfl`, `nhl`, `ncaab`, `ncaaf`, `mlb` |
| `event_id`, `ticker`, `side` | string | Game and contract; `side` is `yes` or `no` |
| `leg_class` | string | `PROT_YES`, `STD_YES`, `NO`, `TAIL_TOTAL`, `TAIL_SPREAD` |
| `bid`, `ask`, `mid`, `width` | number | From the latest quote before `ts_eval` |
| `quote_ts` | ISO-8601 string | Time of that quote |
| `cal_p` | number | Production calibrated probability |
| `gap_model_mid` | number | `cal_p − mid` |
| `alert_label` | string | `AGREE`, `MODEL_HIGH`, `MODEL_LOW`, `MODEL_ALERT`, `NO_TIGHT_QUOTE` |
| `p_shadow` | number | Equal to `mid` |
| `rank_mid`, `rank_model`, `rank_edge` | integer | Position on the slate under each ranking, one per game |
| `in_top16_mid`, `in_top16_edge` | boolean | Membership of each shadow slip |
| `short_hist` | boolean or null | NBA props only |
| `nfl_wind15` | 0, 1 or null | NFL totals only |
| `wind_mph_forecast`, `wind_forecast_ts`, `wind_source` | number, string, string | Forecast provenance |
| `tail_K` | number or null | Distance of the rung from the total |
| `p_tail_pooled`, `p_tail_wind` | number or null | Section 7.1 tables |
| `wind_flag` | string or null | `WIND_PREFER_NO_OVER`, `WIND_VETO_YES_OVER` |
| `stake_usd` | number | Always 0 in shadow |
| `result` | 0, 1 or null | Filled at grading |
| `graded_ts` | ISO-8601 string or null | When graded |

### 7.4 Promotion criteria

| Item | Promote when | Otherwise |
|---|---|---|
| `alert_label` | Not a candidate for promotion as a probability change. Keep as an audit label. Revisit only if `MODEL_ALERT` legs with a tight quote hit 3+ pp under their mid on 500+ new legs across at least 15 slates **and** in both halves of that sample | Label only |
| Ranking by mid | Already policy. Stop reporting if 30 further slates show no difference between mid and model rankings | Keep |
| `short_hist` | 400+ flagged legs at mid 90c+, hit at least 2 pp under mid, date-clustered z ≤ −2, same sign in both halves | Drop after 400 legs |
| NFL wind: floor block and ceiling preference | Already decided in CLA-086; this brief agrees and adds no bar | — |
| NFL wind: raising a NO Over ceiling's probability | All four: (a) with a forecast issued at least 3 hours before kickoff, NO Over close + 17.5 in flagged games hits at least 2 pp above the pooled table on 250+ flagged games, lower 90% bound above zero; (b) against real alt-total prices, flagged NO Over legs hit at least 1.5 pp above a power-de-vigged price, game-clustered z ≥ 2; (c) same sign in both chronological halves; (d) YES Over floors in flagged games hit at least 2 pp under the pooled table on the same games | Probability stays on the pooled table |

About 23 windy outdoor games a season were recorded in 2016–2021 (139 in six seasons), and a forecast flags fewer than observed wind does. Forward logging alone would take more than ten seasons to reach 250, so criterion (a) needs a backfill: a forecast archive for 2016–2025 joined to the Odds API alt-total parquet, which this runner cannot read. Until that exists the ceiling probability is unchanged. Any use of the flag is a leg swap inside an existing ticket at the same dollar stake (for a $10 ticket, still $10): prefer a NO Over rung in a windy game over a YES Over floor in the same game, with Protected Picks left on.

---

## 8. Limitations

- **One season of Kalshi legs.** The leg panels cover Dec 1–25, 2026, in three sports (NBA, NCAAB, NHL). NFL, NCAAF and MLB appear only through game-level tables.
- **The tracked panel is selected.** It holds legs where the model or the mid was at 90%+, so the under-90c mid band is, by construction, legs the model liked and the market did not.
- **Thirteen slates.** The top-16 comparison is 13 slips per rule. The mid-versus-edge gap is large (t = 6.9); the mid-versus-model gap (t = 2.8) is not large for a 13-point sample.
- **Tickets share legs.** The 177-ticket table is not 177 independent results.
- **Observed wind.** Covered in 4.5. Also, the pooled tables are built on closing totals from nflverse, not on a traded tail price.
- **Thresholds chosen after looking**: 15 mph and 85c. Both are labelled. The 15 mph cut matches the one CLA-026 and CLA-086 fixed earlier.
- **Eight claim families.** One nominally significant cell among dozens is expected by chance; only the wind result repeats in two chronological halves.
- **The wind replication is not independent of CLA-086.** Same file, same games, different rungs and split.
- **Index pages only.** Each site's claims were taken from a landing page. The articles behind them may define things differently.
- **MLB closes** come from the CLA-113 consensus table; an earlier brief found about 3% of rows in the underlying cache carry in-game prices.
- **Not executed**: the Python prototype.

---

## 9. Files

All under `research/claude_architect/reports/CLA-204_scripts/`.

| File | Rows | Contents |
|---|---|---|
| `alert_wf.jsonl` | 7,228 | Tracked legs with gap, the walk-forward alert shortfall at three thresholds (`dl`), training counts (`ntr`) and the three alert-adjusted probabilities (`qa`) |
| `nfl_wind_wf.jsonl` | 30,360 | Eight walk-forward tail legs for each of 3,795 outdoor NFL games 2006–2026: side, K, windy flag, outcome, pooled and wind-table probabilities |
| `README.md` | — | The three main programs verbatim, the definitions of the other tables, and golden values |
| `cla204_external_claims_shadow.py` | — | Prototype of section 7. Not executed |

Line numbers quoted from production files refer to their state at 02:41 PST on 2026-12-27.
