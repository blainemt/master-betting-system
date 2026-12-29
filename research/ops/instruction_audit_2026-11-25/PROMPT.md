You are working in /workspace/master-betting (Blaine's betting model repo). This is a one-shot audit, not a forever2/lane round.

HARD RULES:
- Commit locally only, never push.
- Place NO real bets, orders, RFQs or tickets. Do not change data/real_bets or data/real_kalshi_combos.jsonl (read them only).
- Never delete data. Never print credentials/keys.
- NEVER TOUCH: the recorder, stall_watchdog, the :8787 app, Codex forever2.sh or its watchdog, the mass_search daemon (research/mass_search/daemon.sh and its pid), any *.box-store-snap-* file, or Firecrawl run_loop.sh.
- You cannot change Grok Bot routines. If a routine needs a change, list it precisely (routine name + exact change) in the audit report for the parent to apply. Do not invent or edit routine configs that live outside this repo unless you find them here as docs only.
- Open big DBs read-only. Keep jobs light (nice -n 10 ionice -c3 if scanning). Other Codex lanes are running in parallel.
- git add only your own files (never git add -A). Use a private GIT_INDEX_FILE so you do not clobber other lanes' index.

MISSION (Blaine asked: "can you like double check everything ive seen"):
Verify every lasting instruction he has given is (a) recorded in /workspace/master-betting/BLAINE_STANDING_ORDERS.md and (b) actually being followed by the live system (research lanes, Codex forever2 lane configs, scripts, routine behavior seen in logs/ledgers, bet rules).

SOURCES TO READ (read; do not rewrite wholesale except standing orders fixes below):
- /workspace/master-betting/BLAINE_STANDING_ORDERS.md (canonical orders file; some Nov 25 items were appended at the bottom and may not be folded into numbered sections)
- research/ops/instruction_audit_2026-11-25/BLAINE_INSTRUCTIONS_FROM_RECENT_CHAT.md (compiled Nov 2026 checklist)
- research/USER_DIRECTIONS.md
- research/grok_work/ notes (esp. 2026-11-18 through 2026-11-25 coach files)
- research/codex_buckwild_2026-11-17/NEXT_FOCUS.md and lanes/COMMON.md, lanes/LANES, each lane's current prompt/config
- research/playbook/PLAYBOOK.md (only as needed for "original perspectives" / science rules)
- research/bankroll_scaling/LEDGER.md
- data/real_bets/ and data/real_kalshi_combos.jsonl (check bets obeyed: pregame only, injury recheck, alted 75%+ Model % legs for parlays, $1 big-payout tickets, no deposits/withdrawals)
- research/firecrawl_sources/CREDIT_FLOOR, DAILY_BUDGET, fc_guard.py / fc_common.py
- research/ops/ disk/Drive scripts (DRIVE_OFFLOAD.md, disk_maintenance.py)
- Auto-bet / listing-time scripts and logs if present (research/listing_times/, any auto-bet scripts)
- Prereg / test window language in lane prompts and research scripts (3–5 season primary window, current season holdout)

KEY ITEMS THAT MUST APPEAR IN THE AUDIT (plus every other lasting order you find):
- Tests use last 3–5 seasons with current season holdout
- Explain things simply (plain words, no jargon) in reports to Blaine
- Firecrawl generous but keep >=15,000 credits
- Bet early when Kalshi lists (night-before NBA props, morning NHL props); injury recheck before tip and exit if ruled out; track CLV
- Quirky edges + book blind spots + Pinnacle research lanes exist and are running
- Back up to Google Drive when disk is full without asking; Drive changes never need permission
- Codex for ALL heavy work; Grok Bot only quick checks, bets, messages
- Never stop model work during his questions
- No post-mortems
- Commit locally, never push
- Never touch recorder / stall_watchdog / :8787 / forever2 / watchdog / mass_search daemon / *.box-store-snap-* / Firecrawl run_loop.sh
- Never use his work (Freebuff) browser
- Never share Algo Pass Off folder
- Pregame only; no deposits/withdrawals; parlays only from alted 75%+ Model % legs; $1 tickets until proven

OUTPUT:
Write research/ops/INSTRUCTION_AUDIT_2026-11-25.md listing each instruction, where it is recorded (file + section), evidence it is followed (script/lane/log/ledger citation), and status: OK / missing from orders / not followed.

At the top, put counts: OK / missing from orders / not followed, then a short "Problems" list (one plain-English line each). Then the full table/list. Then "Fixes applied" (files changed). Then "Routine changes needed" (routine name + exact change; empty if none). Then the local commit hash.

FIXES (safe, in-repo only):
- Add any missing lasting orders to BLAINE_STANDING_ORDERS.md. Fold the Nov 25 appendix bullets into the correct numbered sections (bet-early into §2, simple language into §7, Drive-without-asking already in §10 but make §8 explicitly say Drive changes never need permission, Codex-for-all-heavy-work strengthen §9 as TOP PRIORITY, do-not-touch §12 must include mass_search daemon and Firecrawl run_loop.sh if missing). Do not delete older orders; if something was replaced, keep the "(replaces …)" style. Bump the header date to Nov 25 2026 if you edit it.
- Fix lane configs/scripts if an order is recorded but the live config clearly contradicts it (e.g. test windows still using pre-2021 as primary; Firecrawl floor missing in a collector). Do not rewrite lane science mid-round. Do not touch forbidden files listed above.
- If auto-bet scripts in this repo still assume hourly 6 AM–11 PM only, and listing-time research already recommended 15-min bursts 8 PM–1 AM and 4–8 AM, fix the in-repo script/docs if that is clearly a config in this repo. If the schedule lives only in a Grok Bot routine, do not change it; list the routine change.
- Do not "fix" bets already placed. Only report rule breaches in the ledger/combos.

COMMIT:
Stage only files you authored or safely edited. Suggested set: research/ops/INSTRUCTION_AUDIT_2026-11-25.md, research/ops/instruction_audit_2026-11-25/**, BLAINE_STANDING_ORDERS.md if edited, plus any lane config/script you actually fixed.
Use a private index, never git add -A, never push. Example:

  cd /workspace/master-betting
  export GIT_INDEX_FILE=/tmp/instruction_audit_2026-11-25.index
  git read-tree HEAD
  git add -- path1 path2 ...
  git commit -m "Audit Blaine standing orders vs live system (2026-11-25)"

If .git/index.lock or a HEAD race fails, wait 20s and retry a few times.
Write the resulting commit hash into the audit report.

When done, the audit markdown must exist and the commit must be on HEAD for those files only. Stop. Do not start unrelated research.
