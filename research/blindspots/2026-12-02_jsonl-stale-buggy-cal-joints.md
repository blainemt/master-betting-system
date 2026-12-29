# Dec 2 forced-ticket rows in real_kalshi_combos.jsonl still carry the buggy raw-model cal_joint (2026-12-02, Pass 40)

**Claim.** The build2.py cal_use bug (raw NBA model_p used as "cal") was fixed in 428fbac93 and corrected EVs were written to LEDGER.md and research/live_snipe/dec02_hp/correction_dec02_evs.json. The canonical ticket file data/real_kalshi_combos.jsonl was NOT patched. 7 of 18 Dec 2 fill rows (source dec02_hp_forced) still store inflated cal_joint / cal_joint_p / cal_EV_filled / shrunk_EV, and their own EV_note says "cal EV and shrunk EV < 1.0", which contradicts the stored cal_EV_filled of 1.47 to 6.87. The correction JSON is keyed by labels ("Ma 40-leg", "250x dup1"), not tickers or order ids, so no script can join it back.

**Evidence (re-derived from the jsonl, read-only).**

| ticker | legs | ask_joint | stored cal_joint | ratio | stored cal_EV_filled | ledger corrected EV |
|---|---|---|---|---|---|---|
| JEWRYLDZK (Ma) | 40 | 0.00365 | 0.0375 | 10.3x | 6.868 | 0.31 |
| BUO5IEGLK (Sa) | 29 | 0.00081 | 0.00385 | 4.7x | 2.251 | 0.29 |
| OHTYIPEPY (Ta) | 18 | 0.00077 | 0.00413 | 5.3x | 2.760 | 0.36 |
| L5UY2O34D (Va) | 24 | 0.00026 | 0.00204 | 8.0x | 1.470 | 0.11 |
| RHIBIDLEM (Xa) | 13 | 0.0120 | 0.0326 | 2.7x | 2.348 | 0.67 |
| RGAIFFJ6L (Ya) | 10 | 0.00855 | 0.0262 | 3.1x | 2.637 | 0.76 |
| LF6EX55QB (Za) | 9 | 0.0122 | 0.0274 | 2.2x | 1.971 | 0.70 |

Across the 16 settled Dec 2 forced tickets ($16.8357 all-in, 0 wins): sum of stored cal_joint = 0.176 expected wins; sum of ask_joint = 0.095; fill price = 0.111; ask x 0.9757^legs = 0.059. 0 of 16 is unremarkable under any honest number (P(0) about 0.89 to 0.94). Under the stored cal numbers it looks like the "model was overconfident" again, which is false attribution: it was a builder bug, already known.

Second contamination: JBUKXNIWC, AO3FAQLI7, 3GY223V46 are the same 14-leg combo (launcher loop bug). All three rows have no shared group id, so any pooled per-ticket calibration counts one outcome three times.

**Reproduction.** python3 over data/real_kalshi_combos.jsonl: filter source=='dec02_hp_forced', join settlements by ticker (source results_grading_20261202), print ask_joint, cal_joint_p, model_joint_p, cal_EV_filled. Sums above.

**Money at stake.** Direct cash small (these $1 tickets are gone). Indirect: standing target #2 ("stored model p-products overconfident, 0 wins vs 2.72 expected") and any real-ticket calibration or Kelly input re-run on this file will absorb an extra ~0.08 phantom expected wins from 7 rows, and triple-count one combo. That is how a false "model is overconfident, shrink harder" or "model fine, bad luck" conclusion gets minted. Moderate.

**Confidence.** High on the stored values and ratios. High that the correction JSON has no ticker key. Unknown whether any scorer has already consumed these rows (no scored real-ticket calibration run since 4:30 PM PT found).

**Concrete test / fix.** (1) Results & Grading: append one correction row per affected ticker (event 'ev_correction', ticker, order_id, cal_joint_corrected, EV_corrected from correction_dec02_evs.json, source 'correction_dec02_428fbac93') rather than editing history; add combo_group='dec02_250x_14leg' to the three duplicate tickers. (2) Any real-ticket calibration script must assert: no row with source dec02_hp_forced uses cal_joint unless a later ev_correction row exists; dedupe by combo_group. Pass = re-running the 0-wins-vs-expected calculation gives ask-based expected wins 0.095 on the 16 Dec 2 rows, not 0.176.

**Responsible.** Results & Grading (jsonl correction rows); Model Researcher (calibration scripts must dedupe and use corrected joints).

