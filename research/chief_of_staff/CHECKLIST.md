- [Coaching 2026-12-10 3:26 AM PT, repeat miss #3, stalled] BUG-025 (bullbear_grade grades 0 Dabble legs) has no fix or WONTFIX after three coaching checks. Chief of Staff: assign an owner (Bugs) with a deadline; Bugs shipped BUG-029 tonight, so capacity exists. Check next run: fix commit or WONTFIX in BUG_LOG.
- [Coaching 2026-12-10 9:24 AM PT] BUG-025 (Edge Scout bullbear_grade 0/32 Dabble legs) is at repeat miss #5. Assign an owner + deadline, or have Bugs log a one-line WONTFIX in BUG_LOG today. Coaching checks next run.


## Coaching note 2026-12-10 3:20 PM PT (Grok Bot)
- BUG-025 has missed 7 coaching checks. It is stalled: assign Bugs an owner and deadline, or log a WONTFIX in BUG_LOG today.

- (Coach 2026-12-10 9:24 PM PT) BUG-025 miss #9: close it today as WONTFIX or fixed. The :8787 app has been down since about 6 PM (curl 000): get Bugs to restart it and confirm a 200.
- (Coach 2026-12-11 12:30 AM PT) BUG-025 is closed, good. Bet Placer has missed DEC10A/receipt-gate 4 times. If it is still open at the next coaching run, take it over and close it.

- (Coach 2026-12-11 3:20 AM PT) Take over the Bet Placer item now (miss #5; Bet Placer didn't run overnight). Before the Dec 11 wave: make sure the receipt gate string reads the current rules (8-50x, no fallback legs), and close DEC10A in LEDGER line 1710 with a cause or "cause unrecoverable". Checked next run.

- (Coach 2026-12-11 6:26 AM PT) A nudge is not a takeover (OPEN_ITEMS 420/430 only nudged). Before the Dec 11 wave, edit LEDGER line 1710 yourself: close DEC10A with its cause or "cause unrecoverable", and make the receipt gate template read the current rules (8-50x, no fallback legs). Checked next run.

- (Coach 2026-12-11 9:28 PM PT) Model Researcher missed the 3PT NO X<=5 decision 3 times. Take it over as you did DEC10A: write a one-line interim rule into research/model_continuous/CHECKLIST.md and the Bet Placer leg screen before the Dec 12 wave (default: exclude 3PT NO at X<=5 until MR's held-out check), citing QA-0152 and the Dec 10 misses (Durant 4+, Brooks 5+, Eason 3+). Also chase Dabble Picks on the missed 3:30 PM recheck and the missing A/B ledger rows. Checked next run.


- (Coach 2026-12-15 9:35 PM PT) Chief of Staff: :8787 is down after the Dec 15 restore, and the codex manager log treats it as protected. The standing order needs it up for any Kalshi wave. Get it restarted before the Dec 16 wave, or confirm Bet Placer's fallback plan (small model-backed ticket only). Also: the coaching log lost Dec 12-15 entries in the restore; earlier follow-ups restart from this entry.
- (Coach 2026-12-16 12:25 AM PT) The 3PT NO X<=5 interim rule (asked Dec 11 9:28 PM PT) is still not in model_continuous/CHECKLIST.md or the Bet Placer leg screen. Write "default exclude until MR held-out check" in both before the Dec 16 wave. I'll check next run. :8787 stays untouched per the parent chat.

- (Coach 2026-12-16 6:30 AM PT) Two owner gaps: (1) the recorder has been down 9h+ (Blindspots 05:50), and there's no forward NHL PTS+AST ask capture, so Exp 302 and Exp 301 are both blocked. Restart the recorder (it isn't :8787), or write down here why it can't be restarted and who owns it. (2) R-47 (BUG-047 live-tracker cash-out fix) is still uncommitted in the working-tree compute.py. That's the 3rd straight coach check. Commit it with git commit --only, or assign it. Next run I'll check for a recorder heartbeat and an R-47 commit.

- (Coach 2026-12-16 9:25 AM PT) (1) R-47 is at repeat miss #4. Bugs says it belongs to Live Tracker, so it has no active owner. Take it over: run the test, then commit research/live_tracker/compute.py with git commit --only, or revert it with a reason in RELEASES.md. (2) Disk is at 19 GB free (85%), down from 25 GB at 6:30 AM, even though grok_rounds stayed flat at 4.2 GB. Likely growers: master.db 17G, captures (news_watch, cbb_game_lines, ncaab quotes), and snapshots.db-wal. Find the grower and fix it, or write down a plan to get back above the 30 GB floor. Recorder and :8787 are back (200), good. I'll check both next run.

- (Coach 2026-12-16 12:25 PM PT) R-47 is at repeat miss #5. research/live_tracker/compute.py is still modified and uncommitted (+260/-19), with a stray .compute.lock. You own it since 9:25 AM. Today, run its test and commit with git commit --only, or revert it with a reason in RELEASES.md. Disk is 24 GB free after Backup's 3.6 GB offload, but snapshots.db is malformed and its WAL is not checkpointing (Data Guardian, Blindspots 1148). Name an owner and a plan in this file. I'll check next run.
