# The identity fix missed the Kalshi side: market_team_unverified still drops priced "St." home teams

Date: 2026-12-02 3:20 AM PT (America/Los_Angeles). Pass 26. Read-only; 2 free Kalshi public market GETs, free ESPN data from the repo.

## Claim
Pass 25's fix (699bfbe68, research/model_continuous/cbb_identity_grader.py) added token aliases (st→state, etc.) for freeze names vs ESPN. But the market check (line ~140) still requires `normalize(market.yes_sub_title)` to be an exact member of the raw ESPN header aliases. Kalshi writes "Colorado St." / "Seattle", while ESPN has "Colorado State" / "CSU" / "Seattle U". So correct priced games fail as `market_team_unverified` and never score. The Dec 1 regrade (score.json) hid this because the recovered rows skipped Kalshi market checks and used ESPN scores.

## Evidence
- round_312 poll (3:04 AM PT): 2 market_team_unverified.
- Those are the only 2 remaining priced not_final retries from round_260 that aren't in freeze_cumulative: 401929177 UT Arlington @ Colorado St (KXNCAAMBGAME-26DEC01UTACSU-CSU, yes_sub_title "Colorado St.", finalized yes, ask 0.90, model 0.735) and 401917553 Norfolk St @ Seattle U (…NORFSEA-SEA, "Seattle", finalized yes, ask 0.98, model 0.983). Both home teams won. CSU is another case where the ask beat the model and it's being dropped.
- freeze_2026-12-02 has 54 priced rows. Home teams Michigan St, Indiana St, Morehead St, Texas St and Mississippi St will hit the same check on Kalshi "X St." subtitles. Up to about 9% of priced games, all from one school type, dropped every night.
- The rule check (`any(len(a)>=4 and a in normalize(rule) for a in away_aliases)`) works for "St." away teams only when the ESPN abbreviation happens to be at least 4 characters and appears in the rule. It's fragile in the same way.

## Money at stake
Indirect: same as pass 25 (the CURRENT 13 promote-or-kill verdict at about 400 priced games). It's a systematic, school-type-correlated exclusion that still runs every night.

## Confidence
High (mechanism, the 2 Dec 1 games). Moderate (the Dec 2 count, which depends on Kalshi subtitle text not checked for those 5 markets).

## Concrete test / fix
1. Apply the same frozen ALIAS_PREREG transform (st→state, etc.) to yes_sub_title and the rules_primary away-name check, or verify the market side by ticker team codes (event segment = ESPN away+home abbreviations, suffix = home abbreviation), which ALIAS_PREREG already allows.
2. Re-grade 401929177 and 401917553 through the full Kalshi-settlement path. Report the cumulative priced Brier/log loss with them.
3. Unit test: the "Colorado St." subtitle must verify against ESPN Colorado State; "Seattle" against Seattle U; a wrong-team subtitle must fail.

## Responsible bot
Codex Manager (grader), Model Researcher (CURRENT 13 scoring).
