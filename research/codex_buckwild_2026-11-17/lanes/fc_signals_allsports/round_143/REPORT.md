# Head coach — metadata is still not a result, and the grader needs a second set of eyes

Round 142 made a useful NHL field inventory but left the CBB handoff vulnerable to obvious bad records. We drilled the scorer on invented examples. Its validator accepted all three adversarial cases: a canceled competition marked complete, a binary market finalization before scheduled tip, and a different pair of teams under the same event ID. These are synthetic counterexamples, **not findings about the four actual games**. A separate fail-closed advisory preflight rejects each, but it is not integrated into the grader and cannot authenticate the expected team IDs, actual start, source origin, settlement rules or execution. Next: independently authenticate the original selected market records, normal game finality, identity and timing, then score the pilot only after noon PT Dec 2 and all R139/R140 requirements. Never use the old grader alone as clearance.

**Verdict: NEEDS_FORWARD_DATA.** No economic test scored, no cohort retired, no new research hypothesis or cohort, and no promotion. The [coaching](COACH_PROMPTS.md) and [implementation protocol](PREREG.md) were committed as `f644ed2c0` before the synthetic challenge. Two previously open studies are formally reported below; this is not closure or evidence for either direction.

## Test of the handoff, CBB full-game totals

| Invented condition | R140 `validate_record` | Advisory preflight |
|---|---|---|
| Canceled, with completed=true | Accepted | Rejected |
| Settlement after book but before scheduled start | Accepted | Rejected |
| Matching event ID, wrong second team | Accepted | Rejected |
| Normal synthetic final and matching teams | Accepted | Accepted |

Five [synthetic tests](test_preflight.py) passed, including checks for missing, malformed and duplicate inputs. [Preflight](preflight.py) only checks narrow structural conditions and makes no network or file reads. It requires `STATUS_FINAL`, `post`, a true completed flag, strictly post-scheduled-start settlement, and the externally supplied two unique team IDs. The test uses synthetic fields and does not establish that the actual provider encodes all normal finals that way; unsupported formats fail closed. Even valid supplied IDs can be incorrect, and the helper is neither a standalone grader nor an alternative to the original custody, venue result and rule checks. Hashes establish byte consistency, not source authenticity. An official settlement after scheduled start does not prove actual tip, no postponement, or a market's settlement semantics.

**R139 pilot:** four frozen priced games, zero observed outcomes here. Pilot outcome gate noon PT Dec 2 and all original conditions apply. Four planned slots, 0 scored. One pilot date cannot meet the 30-game/10-date validation gate; separately registered discovery/validation are not automatically captured, and the Dec 18–24 holdout remains sealed through its Dec 28 noon PT gate and other original prerequisites. The fixed ±0.10 scenarios derive from the target market and are not independently trained probabilities. Effect sizes, 95% CIs, BH/BY q-values, calibration, log loss and fee-adjusted ROI remain unknown. The earlier prospective screen found one YES and one NO on the same game and neither survived +1¢; these are incompatible hypothetical assumptions, not evidence of an edge.

**R135/R136 NHL totals:** nine already-exposed discovery contracts remain awaiting original exact final venue settlement and independent actual-puck-drop evidence. The two directional slots remain 0/2 estimable; a bookkeeping p=1 is not a null result. The one-date sample cannot satisfy the original 20-date inference minimum. No repeated blocked requests or outcome accesses were made. Parent Firecrawl Nov 25–Dec 21 forward cohort remains sealed until Dec 22.

## Market scoreboard and ticket readiness

| Sport / market | New settled independent legs | Model / ask log loss and calibration | Paper ROI at ask + fee / +1¢ |
|---|---:|---|---|
| CBB early-tip totals, R139 | 0 | Unknown; scenarios market-derived | Unknown / unknown |
| NHL totals, R135/R136 | 0 | Unknown; no independent model | Unknown / unknown |
| NFL, CFB and other markets | Not assessed | Unknown | Unknown |

The previously exposed Nov 13–15 selected mixed-sport reference remains n=473, model/ask log loss **.375/.313**, hit/model/ask **89.6%/79.8%/90.6%**. It is not a new OOS result or a CBB/NHL-specific score, and ROI is not inferred. No independent scored legs in the 75–<85% or 85–<95% model buckets; bucket calibration and CIs unknown. New 750x+ paper constructs / authenticated maker quotes / proven positive EV / settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day counts, calibrated joint chance, actual payout and fill haircut unknown. Gross break-even before costs: **0.133333% at 750x** and **0.100000% at 1000x**. No demonstrated 99%-versus-50% opportunity.

**Original proposed claim [OURS, OPEN, untested]:** A nominal price edge on early-tip CBB totals may be concentrated in games whose game-time revision follows book capture, because schedule news and the affected team composition can reprice at different speeds. Falsifier: independently timestamped, preregistered, sized venue books and authenticated settlements show no repeatable difference in net outcomes or predictive accuracy across revised and stable schedules in either direction. This is a future hypothesis, not a claim of observed edge or novelty across all lanes. Five proposed blind spots are in the coaching file; global feature and playbook files are outside this round's write scope.

For background, 739 direct main-loop REPORT files were read as bytes (ordered path/NUL/content/NUL SHA-256 `749e70cc3d46a84ed2647bf7e1aedd707cd42db9207ea9058452857ee4936ab9`), not individually reanalyzed. No new outcomes, sealed holdouts, bets, orders, RFQs, tickets, Firecrawl credits, network requests, protected service changes, frozen-list edits, file deletions or pushes. Shared scoreboard has unrelated uncommitted edits, so this round's separately committed [scoreboard entry](SCOREBOARD_ENTRY.md) avoids taking ownership of them.
