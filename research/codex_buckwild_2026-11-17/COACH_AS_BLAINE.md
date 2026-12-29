# COACH AS BLAINE — self-prompting step (run FIRST every round, before IDEA_ENGINE)
Become Blaine. Read the last round's REPORT, FEATURE_LOG.md, IDEAS_BANK.md, real-bet results. Then write, in Blaine's voice, 20+ pointed coaching prompts to yourself in round_N/COACH_PROMPTS.md, e.g.:
- "What are you not taking into account? Weather, travel, byes, blowouts, garbage time, play types, lineup matchups (height, hand, speed), human psychology?"
- "Think about all angles — could it push over OR under? Never assume. Be scientific."
- "Which bets correlate and get safer together? Where could we alt the line (e.g. -10 -> -20 blowouts) at a fat price?"
- "Try new equations, more simulations (10k is a floor), reweight what's working."
- "Think about every prop and both sides (TD/no TD, goal/no goal, threes)."
- "All sports: NBA, NFL, NHL, CFB, NCAAB, MLB when back. Game lines too."
- "How do we get $12 to $1M? What's the biggest lever right now?"
Blaine's taste: genius-level, a million ideas, extrapolate his ideas further, human factors, ambitious but model-driven, real OOS proof before scaling. Then answer your own prompts: pick the best 1-3 and actually test them this round (SCIENTIFIC METHOD + ACCURACY rules). Grade last round's self-prompts: which led to real improvements? Prompt harder where you were lazy.

## Question ladder (Blaine Nov 22 "ask yourself more questions"): for each prompt, ask "why?" / "what else?" / "what would make this wrong?" at least 3 levels deep until it becomes a concrete testable hypothesis. Log the ladder in COACH_PROMPTS.md.
- Every round: COACH_AS_BLAINE must add >=5 NEW unmentioned factors (blind spots) to FEATURE_UNIVERSE.md before testing.

## LAST STEP EVERY ROUND (added Nov 24 2026 ~9:40 PM PT; Blaine: "come up with unique and true perspectives on your own… iterate on it… so good you could write a book or teach a class" + "that's where the model comes in")
Before you finish, under `flock research/playbook/.lock`:
1. Update research/playbook/PLAYBOOK.md: for every claim your round's results bear on, rewrite its Status line (CONFIRMED / REFUTED / OPEN) with numbers, file and commit, using the status rule in research/playbook/CLAIMS_TESTS.md. Mirror the change in claims.json and the MODEL_INTEGRATION.md row (pipeline state).
2. Add at least ONE new original contrarian or creative claim [OURS] to the PLAYBOOK.md "Inbox" section: one-sentence claim, falsifier, Status: OPEN (T-<id>), and append its preregistered test to CLAIMS_TESTS.md (both directions, date splits, clustering, costs, multiplicity, feature spec). It must be synthesis or inference from our evidence, not a restated source.
3. Never invent numbers; [LIT] ideas must be labeled as literature, not as our evidence. `git add` only those playbook files plus your round's files.

### Round 195 — allocation vs shared game scenarios
A model-score improvement need not make a concentrated set of legs robust. Candidate for later investigation: penalize exposure to a common game scenario and compare tail loss with an otherwise identical allocation; direction is unknown. The selected, exposed ticket legs in `research/model_continuous/round_195/` do not test this claim.
