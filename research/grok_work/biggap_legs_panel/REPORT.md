# Big-gap legs: confirmed on the full frozen panel (Grok Bot, 2026-11-11 ~01:25 PT)
Checks the overnight forensics proposal (drop legs with model−market gap ≥0.10; found post-hoc on 34 real-ticket legs) on a different population:
every frozen panel line Nov 5/6/7/10, side the model rates ≥70%. Pre-stated criteria in run.py.
| slice | n (24 g) | hit | model | market | LL model | LL market |
|---|---|---|---|---|---|---|
| gap ≥0.10 | 286 | 69.9% | 82.8% | 67.2% | 0.636 | 0.583 |
| gap <0.10 | 2,906 | 86.9% | 84.4% | 83.7% | 0.375 | 0.366 |
- gap ≥0.10: hit − model −12.9 pts (CI −18.4..−6.7); market LL better on 4/4 dates → CONFIRM=true. The market price is the right estimate for these legs (~67–70%), not the model's 83%.
- gap <0.10, model ≥70%: hit 86.9%, slightly above both (+2.5 pts vs model, CI +1.0..+3.9). Agreement legs are the reliable "safe" pool.
Independence caveat: same dates as part of the ticket-forensics window, but a much larger, non-selected population (panel lines vs placed legs), so it is a
partial independent confirmation. Prospective check: Nov 11 panel, same rule, no refit.
Practical rule for ticket/slip builders (paper; not applied to code): for "safe" legs require model ≥70% AND model−market gap <0.10; price legs at market
when the gap is larger. This also means joint hit chances on stacked tickets should use market (or min(model, market+0.10)) for big-gap legs.

## Mechanism breakdown (descriptive, mech.py, ~01:38 PT)
Big-gap overconfidence is broad, not one slice: overs 75.0% hit vs model 85.7% (n 148); unders 64.5% vs 79.7% (n 138, worst). By market (big-gap): points 59% vs 80% (32), PRA 62% vs 80% (98), rebounds 79% vs 89% (66), assists 76% vs 85% (42), threes 75% vs 81% (48); market within ~5 pts in each.
Not explained by stale minutes: |recent3−proj|≥3 big-gap 73.9% vs 81.5%, <3 68.5% vs 84.4%. Injury-listed players (n 19) are the only slice where the model held (84% vs 85%), too small to use.
Side note: even agreement legs on PRA hit only 75.5% (n 200, model 78%), so PRA is a weak "safe" market; agreement unders hit 88.8% (n 2,047) — the most reliable pool.
