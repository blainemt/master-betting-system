# Grok hypothesis ledger (NBA props, frozen-panel era; started 2026-11-11 01:00 PT)
Columns: hypothesis | mechanism | data/denominator | pregame-available | test | baseline | result | independent confirmation | next

| H | mechanism | denominator | pregame | test | baseline | result | confirm | next |
|---|---|---|---|---|---|---|---|---|
| Minutes-gap rule (|recent3−proj|≥3 → market) | stale minutes inputs | Nov 10, 1,044 rows/6 g | yes | frozen T=3 | incumbent model | PASS, gain from late-Out teams | none yet | Nov 11 prospective |
| Fixed 50/50 / form C c=0.10 blend | model overconfident | Nov 10, 1,367/6 g | yes | fixed, CI | model | borderline fail | — | superseded by market-only baseline |
| Late-Out teammate under-pricing | no vacated-usage refresh | Nov 5/6/7 retro | partly (pre-tip news) | dir+LL | market | NULL (1/3 dates) | — | descriptive only |
| Over-side logit shift | global side bias | 5,145/24 g, 4 dates LOGO | yes | LOGO, CI | model | NULL (CI spans 0) | — | shelved |
| Model weight in logit blend | model info beyond market | 5,145/24 g LOGO | yes | LOGO | market | w≈0; market-only best | — | market = incumbent |
| Same-team 3-leg correlation mixture | shared game script | 496 tickets/10 g | yes | LOGO LL | independence | NULL | — | calibrate marginals first |
| Model predicts line movement (CLV) | slow market info | 3,880/17 g, 3 dates | yes | slope + noise control | earlier-mid reversion | +0.051 (CI .012–.091); big-gap move 1.5¢ vs 4.5¢ half-spread, not tradable | none yet | Nov 11 prospective |
| Selected-under overconfidence | selection bias | Nov 5/9 | yes | Wilson | model | not replicated | — | grade Nov 10 selected |
| Selected-leg shrink/cap toward market (real tickets) | selection winner's curse | 714 legs/165 g (533 model-p), Oct28–Nov10 | yes | expanding-window OOS by date | market | NULL: blend dLL vs market +0.0023 (CI −.009..+.012); market best LL .4404 | — | market stays incumbent |
| Gap≥0.10 (model−mid) legs bust | model missing info | 34 legs, 2 disjoint periods | yes | descriptive, threshold post-hoc | market | hit 50% (60% pre-Nov5 n20; 43% Nov5+ n14) vs model .77, mkt .65 | 2 periods, exploratory | prospective gate test |
| Nov 10 real tickets (6) | — | 40 unique legs | — | settle | — | 0/6, $5.91 lost; misses 4–6 per ticket ≈ expected for 18-leg; 3 shared busting legs | — | no-overlap rule |
| Big-gap legs overconfident (model ≥70%, gap ≥0.10) | model misses info market has | 286 legs/24 g panel, 4 dates | yes | dir + LL, CI | market | hit 69.9% vs model 82.8% vs mkt 67.2%; 4/4 dates | partial (ticket forensics 34 legs, different population) | Nov 11 prospective; builder rule |
| Agreement legs (model ≥70%, gap <0.10) under-priced (fav–longshot) | market shades heavy favorites | 2,906 legs/24 g; 8-leg stacks 3 dates | yes | leg CI; stack sim | no-vig mid; ask | +3.2 pts vs mid but −0.9 pts vs ASK (CI −2.5..+0.5): REJECTED at price paid | — | Nov 11 check (expected null) |
