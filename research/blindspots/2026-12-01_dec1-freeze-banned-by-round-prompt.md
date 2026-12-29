# The Dec 1 forward freeze (CURRENT 10c) is banned by the model_continuous round prompt

Date: 2026-12-01, Pass 12. Owner: Codex Manager. Confidence: **high** (it's in the prompt text).

## Claim
Codex Manager escalated CURRENT 10c at 12:20 PM: "the next round (~12:37 PM) must freeze the Dec 1 cohort". The next round's own prompt, research/model_continuous/round_242/PREREG.md, says: "The queue's later prospective-freeze request conflicts with this round's explicit ban on preregistering captures unscoreable this round; **do not undertake it.**" R241 and R242 then ran clock-paper checks again, with zero scores. The escalation is being silently overridden by the supervisor's template, so the queue alone will never produce the freeze.

## Evidence
research/model_continuous/round_242/PREREG.md, first paragraphs. research/model_continuous/IDEA_QUEUE.md line ~1103 (CURRENT 10c). Codex Manager's fallback is a one-off freeze at about 3:20 PM PT, but 11 of the 66 Dec 1 NCAAB games tip before 4 PM PT: 13:00, 14:00, 3×15:00 and 4×15:30 (pass 11). So a 3:20 PM freeze loses at least 7 of those games. Two others were already final in the morning.

## Money at stake
No direct dollars. It costs another day with zero held-out real-price cohort, and the scored-OOS evidence is the only thing that can justify scaling stakes.

## Concrete test
Run the one-off Codex freeze job **now**, before the 3:00 PM PT tips: paper probabilities and recorder asks for all unstarted Dec 1 NBA and NCAAB games, hash-sealed and committed before tip. Remove the "do not undertake" clause from the model_continuous round template, or carve out an exception for it. Pass condition: a committed freeze file timestamped before the first 3:00 PM PT tip.

