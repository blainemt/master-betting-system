# Job: fix CBB freeze grader identity check and re-grade Dec 1 rejections (paper-only)

Read BLAINE_STANDING_ORDERS.md first. Read research/blindspots/2026-12-02_cbb-freeze-identity-drops-games.md (commit 8be9318ec).

Rules: no bets, no live DB writes, no placement code, no recursive grep/find over data/ or *.db*. Do NOT touch sealed cohorts (r191/209/202/213/217/223/101/119). Do not edit supervisor.sh/forever2.sh. No push. Commit only your files with `git commit --only <paths>`.

Problem: research/model_continuous/round_246/score_freeze.py requires normalize(freeze home/away) to equal an ESPN summary *header* team field (displayName, shortDisplayName, name, location, abbreviation). The header has no shortDisplayName and freezes use short names ("Florida St"), so correct games are rejected as identity failures. Game is already pinned by header.id == game_id. On Dec 1, 16 of 74 games (8 priced) were rejected and never retried.

Tasks:
1. Write a FROZEN alias/identity method BEFORE looking at outcomes: identity passes if header.id == game_id AND (name match on any header field OR Kalshi ticker team codes / ESPN abbreviation match OR a prefix/token-based alias table). Home/away swap must still FAIL. Write the method + alias table to a new file research/codex_manager/cbb_identity_regrade/ALIAS_PREREG.md and commit it first, then proceed.
2. Fix this in a NEW module (do not rewrite history of round_246 in place if other rounds import it unchanged; instead add a patched function used by new grading, and make check_delta's retry list include identity_unverified / identity rejections). Look at round_300 check_delta.py and how score_freeze is imported; make the minimal change so the nightly freeze_2026-12-02 grader uses the fixed identity check. Log every identity rejection with both name strings.
3. Unit tests: 'Florida St' must match Florida State; swapped home/away must fail; a few other abbreviated names from the Dec 1 freeze (Western KY, G Washington, Abilene Chrstn, SF Austin) must match their ESPN teams.
4. Re-grade the 16 Dec 1 identity rejections (round_260 grade.json.gz decisions with reason containing "identity", joined to freeze_2026-12-01/freeze.csv; ESPN summary?event=<game_id> final scores; free ESPN fetches only). Report priced Brier and log loss (model and ask) with and without them, and n. Write results to research/codex_manager/cbb_identity_regrade/REPORT.md and a score json. Do NOT overwrite the sealed freeze_cumulative/score.json or any existing grade file; write new files only.
5. Also report how many identity failures occurred in later retries (round_300 saw 3 more).

End by printing one line: IDENT_DONE <commit> <tests passed> and exit.
