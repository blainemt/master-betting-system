# Dry run: unified NFL served-p haircut on the Nov 29 NFL slate (before = h 0, after = h 0.02)

Inputs: research/live_snipe/nov29_live500x/mkts.json (Kalshi asks snapshot), data/predictions/nfl_2026-11-29_v4.json, games_2026-11-29.json. 490 YES legs priced by scripts/nfl_pool.py (yards+passing via forecast quantiles, receptions via PMF, ML via games file). Latest NFL slate with full inputs; there is no Dec 6 forecast file yet.

## 1. Pool: how many legs clear each model-p floor

| floor | before | after | dropped |
|---:|---:|---:|---:|
| 0.70 | 72 | 69 | 3 |
| 0.75 | 60 | 51 | 9 |
| 0.80 | 39 | 33 | 6 |
| 0.85 | 21 | 14 | 7 |

## 2. Pool: legs where model p beats ask + fee (the builder EV rule)

before 158 legs, after 138 legs, dropped 20, added 0. (Also with p>=.80: before 20, after 14.)

## 3. Legacy pick rule (nov29_live500x/build.py: 0.5<=ask<=0.93, p>=.60, rank by p-ask, top 70)

eligible before 75, after 67; top-70 set changes: out 5, in 0; rank order of the common legs unchanged: True

- OUT AJ Barner LRECYDS 19.5 ask 0.53 p 0.616 -> 0.596
- OUT George Kittle LRECYDS 39.5 ask 0.51 p 0.606 -> 0.586
- OUT Kimani Vidal LRSHYDS 14.5 ask 0.55 p 0.616 -> 0.596
- OUT Corey Kiner LRSHYDS 19.5 ask 0.57 p 0.616 -> 0.596
- OUT Austin Ekeler LRSHYDS 14.5 ask 0.71 p 0.616 -> 0.596

## 4. The 13-leg Nov 29 live ticket (FHQDTPEJR), recomputed

| leg | line | ask | p before | p after | clears .80 before/after | beats ask+fee before/after |
|---|---:|---:|---:|---:|:--:|:--:|
| DeMario Douglas | 19.5 | 0.57 | 0.838 | 0.818 | Y/Y | Y/Y |
| George Kittle | 24.5 | 0.68 | 0.848 | 0.828 | Y/Y | Y/Y |
| Corey Kiner | 14.5 | 0.59 | 0.747 | 0.727 | n/n | Y/Y |
| Rashid Shaheed | 14.5 | 0.51 | 0.657 | 0.637 | n/n | Y/Y |
| AJ Barner | 9.5 | 0.72 | 0.838 | 0.818 | Y/Y | Y/Y |
| SF ML | None | 0.49 | 0.559 | 0.539 | n/n | Y/Y |
| Trey McBride | 29.5 | 0.83 | 0.879 | 0.859 | Y/Y | Y/Y |
| Zach Charbonnet | 29.5 | 0.8 | 0.818 | 0.798 | Y/n | Y/n |
| Tre' Harris | 39.5 | 0.48 | 0.505 | 0.485 | n/n | Y/n |
| Kimani Vidal | 19.5 | 0.45 | 0.485 | 0.465 | n/n | Y/Y |
| Chig Okonkwo | 14.5 | 0.8 | 0.768 | 0.748 | n/n | n/n |
| Austin Ekeler | 14.5 | 0.68 | 0.616 | 0.596 | n/n | n/n |
| NE ML | None | 0.41 | 0.650 | 0.630 | n/n | Y/Y |

Joint model p (product, independence): before 0.0088, after 0.0060 (x0.679). Legs >=.80: 5 -> 4. Legs beating ask+fee: 11 -> 9. Ticket legs priced by the pool: 13/13.

## 5. Informational: p capped at ask (Blindspots rule), NOT applied

Legs with p above ask: before 168, after 153 of 490; mean claimed edge on those legs +0.113 -> +0.104. Under min(p, ask) every leg would claim zero edge; the flat 2pp cut leaves most of the claimed edge in place.
