# Head coach: a locked fixture is progress, not a trading edge

Round 146 showed that exclusive file creation can let a later completed listing win, but its cooperative lock example was only simulated. The next drill was actual processes and interruption. This round shows a common advisory lock can serialize the controlled cooperative case, and also shows exactly how a writer outside that lock defeats it. It still does not establish a production-safe collector or score a price edge.

**Verdict: NEEDS_FORWARD_DATA.** Confidence is **high** in these narrow controlled process observations and **unknown** in real cohort integrity, execution and profitability. New economic preregs **0**; previously opened studies formally reported **3**, scored **0**; promotions **0**. The [coaching board](COACH_PROMPTS.md) and [execution plan](PREREG.md) were committed locally as `9923172e2` before running fixtures. This is an engineering plan, not an amendment to a scientific protocol.

## First-capture drill

The [fixture](custody_stress.py) ran five cases using actual processes and `flock` on one local shared lock. [Results](results.json), small traces and [verification](verification.json) are retained.

- **Two cooperative cases:** A's synthetic response completed while it held the lock; it published a nonempty or empty first manifest, then B acquired the lock and did not issue a listing. Both controlled cases passed. The fixtures deliberately retain an in-flight marker to respect the no-deletion rule, so B quarantined on that marker; these cases do **not** prove a clean existing-manifest-only retry branch or automatic recovery.
- **Interrupted writer:** A durably recorded an in-flight marker, recorded synthetic response completion, then exited with code 23 before publishing. B acquired the released lock, saw the marker and refused to list. One constructed case passed; the marker cannot distinguish a completed response from a request that never completed, so safe recovery needs investigation rather than recapture.
- **Uncooperative writer:** A completed first while holding the lock; B ignored it, completed later and created the shared manifest first. A detected the exclusive-create conflict. This counterexample demonstrates that advisory locking cannot protect against an old or otherwise uncooperative writer.
- **Duplicate roots:** Two existing manifests across the fixture inventory roots caused quarantine before a listing. This is one constructed duplicate, not proof that a real inventory is exhaustive.

All **5/5** fixture assertions passed. An independent read-back reproduced the retained traces and files, and a separate process held the lock while a nonblocking probe was rejected; the probe acquired it after release. **11/11** checks passed, but the read-back shares the same fixture evidence. The fixture calls file and directory `fsync`; it does not simulate power loss or prove storage durability. It does not authenticate source schedules, time validity, identities, quotes, execution or settlement. Its in-flight marker has no production recovery implementation, it does not discover all possible real writers, and lock-file replacement can split coordination. No frozen collector was run or changed. Do not use the fixture as a capture tool.

## Existing forward studies: formally reported, not scored

| Open study | Previously reported frozen discovery | Status |
|---|---:|---|
| [R137](../round_137/PREREG.md) | 9 players, 1 game | Discovery sealed until Dec 9 noon PT and complete compatible finality; requires 30 games and 100 players for inference. |
| [R138](../round_138/PREREG.md) | 8 players, 1 game | Discovery sealed until Dec 30 noon PT and complete compatible finality; validation has separate original gates. |
| [R139](../round_139/PREREG.md) | 9 players, 1 game | Discovery sealed until Dec 30 noon PT and complete compatible finality; validation until discovery completion and Feb 17 2027 noon PT plus finality. The 2027 holdout remains untouched. |

These counts are carried from [round 146](../round_146/REPORT.md), not newly checked outcomes. Formal reporting neither closes nor retires a cohort. Their original date splits, both-side tests, game-cluster intervals, BH/BY corrections with planned test counts, fee proxy `0.07*p*(1-p)`, +1¢ stress and remaining promotion conditions govern eventual scoring. Effects, CIs, calibration, model-vs-ask log loss, Brier and ROI are unavailable while sealed. The lanes' unscored-cohort cap prevents a new economic prereg.

P4/R101 and P5/R119 remain sealed at least until **Dec 22, 8 AM PT**, with their original completion and finality conditions; R119 needs a genuine independent schedule audit. The prior metadata-only check found pregame-named files in both overlapping streams for **13** archived Nov 26/29 games, with **4, 6 or 7** empty Thanksgiving half-hour filename bins and **3–4** Sunday bins. File names and mtimes do not prove usable quotes, continuous coverage, schedule completeness, displayed size or execution. No protected selection, receipt payload or outcome was read.

## Scoreboard and next drill

| Sport / market | New independently settled legs | Model / ask log loss; calibration | Paper ROI at ask plus fee / +1¢ |
|---|---:|---|---|
| NFL receptions, R137–R139 | 0 | Unavailable; sealed | Unavailable / unavailable |
| Other sports and markets | Not assessed | Unavailable | Unavailable |

The prior selected mixed-sport Nov 13–15 real-leg reference remains **n=473**, model/ask log loss **0.375/0.313**, hit/model/ask **89.6%/79.8%/90.6%**. It is not a new NFL-specific or independent forward score. The 75–<85% and 85–<95% forward buckets received **0** newly settled independent legs. Round-built ≥750x paper candidates / authenticated maker payouts / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day counts, calibrated joint probability, actual payout-implied chance and fill haircut are unknown. Gross pre-fee break-even is **0.133333% at 750x** and **0.100000% at 1000x**.

Next: score an existing cohort only when its original release and complete finality gates are met; independently establish schedule identity and settlement compatibility. Before considering any future capture, design and review crash recovery and inventory across every potential writer and immutable lock identity, including empty responses and corrupted or partial artifacts. An advisory lock cannot make the existing uncooperative collectors safe. No bets, orders, RFQs or venue tickets were placed; no protected process, frozen prereg, held-out set, real-bet data or deployed model was modified. Local commits only.
