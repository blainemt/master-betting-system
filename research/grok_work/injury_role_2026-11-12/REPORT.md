# 2026-11-12 overnight (Grok Bot, no Codex) — injury-tag role uncertainty on Nov 11 frozen panel
Pre-stated in run.py: rule R = market mid for injury-tagged players (Day-To-Day/Out), 50/50 blend otherwise; success iff LL(R)−LL(5050) game-bootstrap CI < 0. No fitting. Paper only.
(Fix before grading by tag: first pass treated "Not listed" as tagged; corrected to exclude it.)
- n=1,917 legs / 10 games; tagged 70, untagged 1,847.
- Tagged: model−market LL +1.150 (CI −0.047..+3.658) — model very badly overconfident on a few injury-tagged legs; 50/50−market +0.024 (CI −0.127..+0.186).
- Untagged: model−market +0.011 (CI −0.002..+0.025); 50/50−market +0.0015 (CI −0.004..+0.008).
- R−5050: −0.0009 (CI −0.0069..+0.0032) → FAIL (not significant).
- Read: the raw model is dangerous on injury-tagged players, but the 50/50 blend already absorbs most of it; deferring fully to market on tagged players is not a proven gain. Builder guidance (no model change): avoid selecting legs on Day-To-Day/Out-tagged players where model and market disagree. Box files lack minutes, so minutes MAE by tag could not be computed.
- Next: re-run the same frozen rule on the Nov 12 panel once graded (2nd date); add minutes to box parse.
