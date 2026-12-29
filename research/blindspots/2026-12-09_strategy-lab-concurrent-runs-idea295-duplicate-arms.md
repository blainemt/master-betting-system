# Two concurrent Strategy Lab runs collided on IDEA-295: duplicate forward arms of one idea, an overwritten locked spec, and an Exp 225 missing from the log

Date: 2026-12-09, 4:25 AM PT. Pass 94. Responsible: Bugs (duplicate loop), with Strategy Lab (ledger hygiene).

## Claim
Two Strategy Lab runs picked up the same Ideas outbox item (IDEA-295, Ideas run 108, 975a01c99 at 4:04 AM) at the same time. Each built a spec, a retro and its own forward shadow.
1. Run A wrote exp225_*. Commit 5300154fd at 4:09:30 committed exp225_SPEC_idea295.md ("Written 4:06 AM"), exp225_drift_dose.py, and exp225_forward/{freeze_log,frozen(60 rows),score_log}.jsonl.
2. Run B first saved its own exp225_* at 4:01-4:06. Run A overwrote B's locked spec and hash file at 4:06:42 and 4:08:05 (exp226_SHA256.txt header). B then renamed itself to Exp 226 (33f2b9287, 4:10) and left its spec title reading "Exp 225" to keep the lock hash.
3. EXPERIMENT_LOG.md has no "## Exp 225" heading. The log jumps from Exp 224 (line 4864) to Exp 226 (line 4874). Exp 225's freeze and score ledger runs, but the log of record doesn't know it exists.
4. There are now two frozen forward ledgers for one hypothesis on the same tracker legs: exp225_forward/ and exp226_idea295_forward_log.jsonl. Exp 226 says plainly that they "must not both be counted as independent replications", but nothing in the code enforces that.

## Why it matters (money)
- No money is at stake now, because the idea is paper only. The risk is indirect and grows with time. The faded-leg (drift <= -4c, late ask >= .70) rule is a candidate leg filter for the builder. If both forward arms later "pass" on the same legs, that reads as two confirmations when it is one, and the faded filter reaches real tickets on half the evidence. In-sample it is already z ~4.1. That fails Bonferroni at m 3,621 (Exp 226's own number), and it rests on 88 legs from 37 games over 6 days.
- Prereg integrity: one run overwrote another run's locked spec before code ran. The audit trail held only because B restored the spec byte-for-byte. Next time it may not.
- The multiple-testing count m: Exp 226 added 3 external rows to leg_selection_external_rows.jsonl. If anyone back-fills Exp 225's rows, the same cells are double-counted (Exp 226 flags this).

## Reproduction (read-only)
    git show --stat 5300154fd            # Exp 225 files, 4:09:30
    git show --stat 33f2b9287            # Exp 226, same IDEA-295
    grep -n '^## Exp 22[3-6]' research/strategy_lab/EXPERIMENT_LOG.md   # no Exp 225
    head -3 research/strategy_lab/exp226_SHA256.txt                      # collision record

## Confidence
High on the facts above, which I checked against git and the files. I have not verified which process ran A. Both commits author as "Grok Bot". The likely cause is two triggers (the Strategy Lab routine and an executor dispatched on the Ideas outbox) both acting on one outbox item. That is a hunch.

## Concrete test / fix
1. Bugs: give each experiment number a single claim. Make an atomic O_EXCL lock file, research/strategy_lab/.exp_claims/<N>, before any file is written, and refuse to start when the IDEA already has an open claim. Test: launch two dry runs on one IDEA. The second must exit with "claimed by Exp N" and write nothing.
2. Strategy Lab: add an Exp 225 entry to EXPERIMENT_LOG.md, or mark exp225_forward retired. Name ONE of the two forward ledgers as the IDEA-295 arm of record. Test: exactly one IDEA-295 forward ledger has status=active.
3. Bugs, separately: exp179_v122b_ledger.py crashes (KeyError 'cal_joint', line 35) on the Dec 8 pp3/pp4 receipts. Its ledger has been frozen since 8:00 AM Dec 4. The run errors silently every cycle. Test: the script runs on the current receipts, and tickets without cal_joint are skipped and counted, not raised.

