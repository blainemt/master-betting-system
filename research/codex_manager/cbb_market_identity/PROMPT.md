# Job: fix Kalshi-side team verification in the CBB identity grader (paper-only)

Read BLAINE_STANDING_ORDERS.md first, then research/blindspots/2026-12-02_market-team-check-drops-st-teams.md (commit 122897a91) and research/codex_manager/cbb_identity_regrade/REPORT.md + ALIAS_PREREG.md (prior fix 699bfbe68).

Rules: no bets, no live DB writes, no placement code, no recursive grep/find over data/ or *.db*. Do NOT touch sealed cohorts (r191/209/202/213/217/223/101/119). Do not edit supervisor.sh/forever2.sh. No push. Commit only your files with `git commit --only <paths>`. Do not overwrite existing score/grade files; write new files only. Free public Kalshi GETs and ESPN only.

Problem: research/model_continuous/cbb_identity_grader.py (~line 140): market_team_unverified compares normalize(market.yes_sub_title) to the raw ESPN aliases, so Kalshi "Colorado St." / "Seattle" fail vs ESPN "Colorado State" / "Seattle U". The rules_primary away-name check (any(len(a)>=4 and a in normalize(rule)...)) is fragile the same way.

Tasks:
1. Write and commit first a short addendum research/codex_manager/cbb_market_identity/ALIAS_PREREG_ADDENDUM.md BEFORE re-grading: apply the SAME frozen ALIAS_PREREG transform (st->state, etc.) to yes_sub_title and the rules_primary away-name check, or verify by ticker team codes (event segment = away+home abbreviations, suffix = home abbreviation) which ALIAS_PREREG already allows. Keep strictness: a wrong-team subtitle or swapped home/away must still FAIL; the rule must still start with "If <subtitle> wins the ".
2. Implement in cbb_identity_grader.py (minimal change; apply the transform to both sides). Make sure market_team_unverified / market_rule_unverified are in check_delta's retry list so nightly polls recover them.
3. Unit tests: 'Colorado St.' matches Colorado State; 'Seattle' matches Seattle U; wrong-team subtitle fails; swapped home/away fails; also dry-run tonight's Dec 2 priced 'State' home teams (Michigan St, Indiana St, Morehead St, Texas St, Mississippi St) against freeze_2026-12-02 rows and live Kalshi market subtitles (read-only) and report how many would now verify vs fail.
4. Re-grade 401929177 (UT Arlington @ Colorado St, KXNCAAMBGAME-26DEC01UTACSU-CSU) and 401917553 (Norfolk St @ Seattle U, KXNCAAMBGAME-26DEC01NORFSEA-SEA) through the full Kalshi-settlement path. Report cumulative Dec 1 priced Brier and log loss (model vs ask, n, CI) with them, in REPORT.md and a new score json.

This must land before tonight's Dec 2 freeze grade. End with one line: MKT_IDENT_DONE <commit> <tests passed> and exit.
