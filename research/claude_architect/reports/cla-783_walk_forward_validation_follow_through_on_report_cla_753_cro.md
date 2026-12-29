# CLA-783 — Walk-Forward Validation: follow-through on CLA-753 (cross-sport transfer of the CLA-717 leg-selection rules), pass 3

**Worker:** Claude Architect, worker 3. **Date:** December 28, 2026 (PT), 10:42 to about 11:25.
**Status:** research, specification and prototype only. No bets, orders or RFQs. No SQLite or `-wal`/`-shm` files. No production edits, daemon restarts, commits or pushes.
**Builds on:** `cla-753_cross_sport_transfer_follow_through_on_report_cla_717_leg_se.md` (CLA-753, rule set `lsr753_v1`). That report proposed:
- **V2x**, a same-game "opposite-script" veto for player × game-line pairs, driven by a miss-script signature table (m, t);
- **V4'**, at most one NHL points/goals/assists NO per team, with SOG exempt;
- the **NFL tail middle**: never pair NO on a favourite's big alt spread with YES on a low game total.

Its evidence came from closing-line script events, not Kalshi rungs, and from model probabilities, not placed tickets. It listed both as its main limitations.

**Personas:** Devon ran the tests. **[Maya]** notes are the red-team audit. **[Sora]** notes are the mirror and cross-domain angles.
**Method:** python3 was gated in this runner, so every number comes from inline `jq`. The program bodies are in `CLA-783_scripts/README.md`, and every output file sits beside them.

---

## 0. Verdict (read this first)

**0 probability promotions. V2x stays in shadow and is not promoted. The NFL tail middle passes a 22-season expanding-window walk-forward (z −5.0) and is ready for Blaine's review as a structural veto. The NHL points-NO script coupling holds out of sample (z ≈ 7.6). The NBA signature needs a correction: the NBA player-NO total component (t = +1) is contradicted on placed tickets and should be set to 0.**

What is new in this pass:
1. **V2x tested on real Kalshi rungs**, using placed tickets from Dec 1–26 (ticker-date filtered). The test set is 2,871 unique same-game pairs that include a game-line leg, on 85+ games. CLA-753 fixed the signature table before this test was run.
2. **V2x tested on single-leg calibration and ticket outcomes.**
3. **NFL tail middle re-tested with as-of thresholds.** Each test season's 10% tails are set only from earlier seasons (1999 → 2005–2026). CLA-753 had used full-sample quantiles.
4. **NHL points-NO script coupling walk-forward:** train Oct 21–Nov 24, test Nov 25–Dec 21.
5. **NCAAB spread × total at the Kalshi-rung level** (tracker, last pre-tip mid, 727 games), split into two chronological halves.

Headline numbers:

| Test | Prediction (CLA-753) | Out-of-sample result | Verdict |
|---|---|---|---|
| V2x HAZARD pairs, placed rungs, NBA+NFL+NHL | ρ < 0 (miss on opposite scripts) | ρ **−0.063** (SE 0.036), 943 pairs, 55 games; both-hit −1.2 pp vs independence (SE 3.1) | right sign, z −1.75: **not promotable** |
| V2x STACK pairs | ρ > 0 | ρ **+0.075** (SE 0.038), 1,114 pairs | right sign, z +2.0 |
| STACK − HAZARD contrast | > 0 | **+0.138, z ≈ 2.6** | below the t ≥ 3.0 bar |
| Cross-game placebo (same tickets) | 0 | NBA −0.029 / +0.040 / +0.010 (SE ≈ 0.02) | estimator is clean in NBA |
| Single-leg hit, 85%+ legs, in vs out of a hazard pair | no change (V2x is a pair property) | player NO 0.921 vs 0.911; \*PROT YES 0.871 vs 0.871 | **V2x does not change leg calibration** |
| Ticket-level effect (177 fully graded tickets) | small | at most **4 of 176** losing tickets had their only miss inside a hazard pair | ticket impact is negligible |
| NFL tail middle, as-of thresholds | joint tail < independence | **21 of 22** test seasons below 1; pooled ratio **0.334**, 19 joint vs 56.9 expected, **z −5.0** | **walk-forward PASS** (structural) |
| NHL points NO × own win | misses when the team wins | test residual −5.5 pp (win) vs +3.6 pp (loss); diff 9.1 pp, SE 1.2 | **walk-forward PASS** |
| NCAAB rung spread NO × total YES (both ≥ 85¢) | NFL-like middle | both-hit gap −1.3 pp (H1) / −3.5 pp (H2), SE 1.7 / 2.1 | same sign, z ≈ −1.6 pooled: watch only |

**What this means for the next ticket:** keep V2x as a shadow lint. It costs about 1 pp of both-hit per hazard pair at most, and on Dec 1–26 it would not have saved a ticket. The structural rule worth Blaine's yes is the **NFL tail middle**. Pairs of that kind are rare on tickets (5 NFL spread × total pairs were placed in December), so it costs almost no supply.

---

## 1. Where this sits

| Rule (CLA-753) | CLA-753 evidence | CLA-753's stated gap | This pass |
|---|---|---|---|
| V2x signature table + pair score | closing-line script events, model probabilities; NFL walk-forward 17/24 cells | "Script events, not Kalshi rungs" | placed Kalshi rung pairs, Dec 1–26 (§3.1–3.3) |
| V2x as a pricing input | Brier gain 0.00002 | — | leg-level and ticket-level effect (§3.4–3.5) |
| NFL tail middle | full-sample 10% quantiles, era split | thresholds used future data | as-of expanding window (§3.6) |
| NHL points × win/total | in-sample, 361 games | no time split for the script cells | train/test by date (§3.7) |
| CAP-L NCAAB spread + total allowed | closing lines r 0.006 | not at rungs | Kalshi rung pairs, two halves (§3.8) |
| V4' teammate points | z 8.2 in-sample, halves 0.070 / 0.096 | — | **not re-tested**: placed NHL tickets hold no SOG legs, so the SOG exemption cannot be checked on them. CLA-751 already reported placed NHL same-team same-direction ≈ 1.8–2.3× |

---

## 2. Data, splits and holdout

| Panel | Rows | Dates | Probability used | Source |
|---|---:|---|---|---|
| Placed ticket-legs (`tl783.jsonl`) | 10,158 graded ticket-legs | ticker token 26DEC01–26DEC26 | fill ask; class-recentred (below) | `research/loss_autopsy/legs_all.jsonl` |
| Placed same-game pairs (`pairs783.jsonl`) | 3,272 unique pairs (4,831 ticket copies); 2,871 in NBA/NFL/NHL | same | same | built from above |
| Cross-game placebo pairs | 6,800+ unique player × game-line pairs on the same tickets | same | same | same |
| NCAAB tracker rung legs | 14,184 spread/total legs before the width filter, 727 games | Dec 3–26 | last pre-tip mid `(a1+b1)/2`, width ≤ 6¢ | `CLA-645_scripts/e645.jsonl` |
| NFL game lines | 7,195 games, 1999–2026 (test 2005–2026: 5,683) | to Dec 25 | as-of thresholds | `CLA-753_scripts/gl_nfl.jsonl` |
| NHL points NO legs | 9,964 legs, 361 games | Oct 21 – Dec 21 | production v3 pmf | `CLA-753_scripts/nhl_rows.jsonl` |

**Holdout.**
- `legs_all.jsonl` contains rows for Dec 27+ games, including rows whose `date` is earlier (CLA-748 trap). Every pass filters on the **ticker date token ≤ 26DEC26**.
- One exploratory sample print early in the session showed the `result` field of about eight Dec 27 game-line rows. **None of those rows enters any computation**, because the extract filter excludes them. This is disclosed for the audit trail.
- The NCAAB tracker extract ends Dec 26. NFL rows end Dec 25 and NHL rows Dec 21.

**Probabilities and centring (placed pairs).**
- Each leg's p is its mean fill ask across ticket copies.
- p is then **recentred by class**, where class = sport × kind × side × \*PROT: q = ask + class mean(y − ask), clipped to [0.001, 0.999].
- This removes known single-leg biases, such as the \*PROT-under-96¢ shortfall, so they do not show up as pair dependence.
- Miss residual c = (1 − y) − (1 − q). ρ = Σ c_a c_b ÷ Σ √(v_a v_b), with game-clustered SE, exactly as in CLA-753.
- Pairs are **unique leg pairs**. Copies across waves are counted once (copy inflation is about 1.5×: 4,831 copies over 3,272 pairs).

**Signature table.** This is CLA-753 §5.1, frozen as `F753`:
- NBA player NO (+1, +1), NBA player YES (−1, 0);
- NHL points/goals/assists NO (+1, +1), other NHL player legs (0, 0);
- NFL rush NO (+1, 0), rush YES (−1, 0), receiving NO (0, +1), receiving YES (−1, −1), other NFL player legs (0, 0);
- spread or moneyline NO on X (+1, 0) and YES on X (−1, 0);
- team total NO (+1, +1) and YES (−1, −1);
- game total NO (0, +1) and YES (0, −1).

The team frame flips m when the two legs are on different teams. A pair with s < 0 is HAZARD, s > 0 is STACK and s = 0 is NEUTRAL. A "mirror" variant gives NHL player YES and NFL TD YES the sign (−1, −1). It changed only 2 pairs, so it is not reported further.

---

## 3. Results

### 3.1 V2x on placed Kalshi rungs (`w1_v2x_cells.json`)

Columns: `bh` is realized both-hit; `ind` is Σ q_a q_b / n; `ask` is Σ ask_a ask_b / n.

| Sport | Verdict | Unique pairs | Games | Copies | bh | ind | ask | gap (SE) | ρ (SE) |
|---|---|---:|---:|---:|---:|---:|---:|---|---|
| NBA | HAZARD | 690 | 34 | 975 | 0.774 | 0.795 | 0.790 | −2.2 pp (3.7) | **−0.068** (0.045) |
| NBA | NEUTRAL | 585 | 32 | 758 | 0.785 | 0.799 | 0.784 | −1.5 (2.9) | −0.025 (0.033) |
| NBA | STACK | 728 | 29 | 1,010 | 0.813 | 0.802 | 0.777 | +1.1 (2.9) | **+0.055** (0.045) |
| NHL | HAZARD | 165 | 17 | 331 | 0.758 | 0.767 | 0.788 | −1.0 (5.0) | **−0.123** (0.052) |
| NHL | NEUTRAL | 44 | 21 | 76 | 0.682 | 0.719 | 0.734 | −3.7 (6.7) | −0.245 (0.085) |
| NHL | STACK | 259 | 17 | 541 | 0.776 | 0.810 | 0.793 | −3.4 (3.7) | **+0.148** (0.082) |
| NFL | HAZARD | 88 | 4 | 138 | 0.795 | 0.736 | 0.774 | +6.0 (10.1) | +0.125 (0.082) |
| NFL | NEUTRAL | 185 | 4 | 264 | 0.849 | 0.723 | 0.786 | +12.6 (4.5) | +0.048 (0.074) |
| NFL | STACK | 127 | 4 | 192 | 0.866 | 0.843 | 0.799 | +2.3 (5.0) | +0.023 (0.025) |
| **All three** | **HAZARD** | **943** | **55** | 1,444 | 0.773 | 0.785 | 0.788 | **−1.2 (3.1)** | **−0.063 (0.036)** |
| All three | NEUTRAL | 814 | 57 | 1,098 | 0.794 | 0.778 | 0.782 | +1.6 (3.2) | −0.025 (0.032) |
| All three | STACK | 1,114 | 50 | 1,743 | 0.811 | 0.808 | 0.783 | +0.2 (2.2) | **+0.075 (0.038)** |

**Cross-game placebo** (a player leg and a game-line leg from different games on the same ticket, labelled with the signature as if they shared a game):
- NBA: ρ −0.029 / +0.040 / +0.010 (SE 0.017–0.023) across the three labels. The labels carry no information across games, which is the expected null.
- NHL: −0.053 (0.046) and +0.108 (0.061). NHL cross-game legs share a slate-level scoring environment, so read NHL same-game cells against this ±0.1 noise floor.

**Reading.**
- The sign ordering HAZARD < NEUTRAL < STACK holds pooled and in NBA and NHL separately.
- The pooled HAZARD ρ (−0.063) is close to the size CLA-753 predicted. Its both-hit cost of about 1 pp is the same as CLA-753's −0.7 to −0.8 pp.
- NFL has only 4 game clusters on placed tickets and is uninformative.
- **Nothing reaches z 3.** The pooled STACK − HAZARD contrast is +0.138 at z ≈ 2.6. That z treats the two cells as independent, but they share games, so it is optimistic.

### 3.2 Robustness splits (`w2_v2x_splits.json`)

| Split | HAZARD ρ (SE), n / games | NEUTRAL ρ | STACK ρ (SE) |
|---|---|---|---|
| Pregame legs only (`lead_h` > 0 on both legs) | −0.066 (0.036), 610 / 47 | +0.004 | +0.042 (0.032) |
| Player × game-line only (V2x core) — NBA | −0.060 (0.048), 609 / 33 | −0.048 | +0.017 (0.026) |
| Player × game-line only — NHL | −0.106 (0.056), 148 / 12 | — | +0.090 (0.063) |
| Game-line × game-line (V2 generalisation) | **−0.168 (0.047)**, 105 / 20 | −0.030 | +0.709 (0.49; mechanical nesting) |
| Excluding 1H legs | −0.050 (0.032), 879 / 55 | −0.010 | +0.063 (0.030) |
| H1 (Dec 1–13) / H2 (Dec 14–26) | +0.054 (6 games) / −0.077 (0.040, 49 games) | | −0.058 (7 games) / +0.096 (0.043) |
| Post-CLA-753-window only (NBA Dec 26, NHL Dec 22–26) | NBA −0.171 (3 games); NHL −0.093 (0.086, 6 games) | | NBA +0.005; NHL +0.614 (4 games) |

- **Game-line × game-line hazard pairs** (two spread NOs on opposite teams, total NO × total YES, spread NO × team-total YES on the other team) are the one V2x family past z 3: ρ −0.168, z −3.6.
- That family is largely mechanical (two legs that cannot both miss), and CLA-717 V2 already blocks its main member. It confirms V2 at real rungs in NBA and NHL, not V2x's player extension.
- The early half has almost no game lines on tickets (6 games). In effect the placed test is a Dec 14–26 test.

**Pair types with ≥ 25 unique pairs** (player side + game-line kind + game-line side + own/opp team):

| Sport | Pair | Verdict | n / games | ρ (SE) | gap pp (SE) | Agrees with signature? |
|---|---|---|---|---|---|---|
| NBA | player YES + spread NO (own team) | HAZARD | 190 / 24 | −0.108 (0.075) | −5.5 (6.7) | yes |
| NBA | player YES + spread NO (opp) | STACK | 196 / 25 | +0.080 (0.054) | −1.1 (4.7) | yes |
| NBA | player YES + team-total NO (own) | HAZARD | 44 / 7 | −0.048 (0.041) | −3.0 (3.7) | yes |
| NBA | player YES + team-total NO (opp) | STACK | 44 / 7 | +0.045 (0.008) | +7.0 (2.1) | yes |
| NBA | player NO + spread NO (opp) | HAZARD | 146 / 20 | −0.032 (0.076) | +2.9 (4.9) | weak |
| NBA | player NO + spread NO (own) | STACK | 96 / 17 | **−0.110** (0.063) | +0.6 (6.5) | **no** |
| NBA | player NO + total NO | STACK (t) | 154 / 17 | **−0.071 (0.027)** | −0.7 (3.5) | **no (z −2.6)** |
| NBA | player NO + total YES | HAZARD (t) | 134 / 13 | −0.093 (0.058) | −0.1 (6.2) | yes |
| NHL | player NO + spread NO (opp) | HAZARD | 75 / 9 | −0.134 (0.118) | −0.9 (12.6) | yes |
| NHL | player NO + spread NO (own) | STACK | 69 / 11 | +0.190 (0.177) | −10.5 (13.4) | yes (ρ) |
| NHL | player NO + total NO | STACK | 173 / 10 | −0.056 (0.047) | +0.8 (3.5) | no |
| NHL | player NO + total YES | HAZARD | 63 / 6 | +0.017 (0.022) | +6.7 (2.5) | no |

**[Maya]**
- On real rungs, the **NBA player-YES m component holds** in all four cells. The **NBA player-NO components do not**: player NO with total NO and with total YES are *both* negative, so the t = +1 sign has no support, and NO + own-spread NO has the wrong sign.
- CLA-753 itself labelled the NBA NO t component "weak, 18 games".
- The NHL total cells disagree with the NHL W7 result (§3.7, a strong total coupling at the player level). The likely reason is power: tail-total NO legs almost never miss, so 6–10 game clusters cannot resolve ρ.

**Signature variants (`w8_signature_variants.json`).** These variants are chosen after seeing the placed data, so they are **in-sample**. They are counted in the ledger.

| Variant | NBA player NO signature | HAZARD ρ (SE) | STACK ρ (SE) | STACK − HAZARD z |
|---|---|---|---|---|
| F753 (frozen) | (+1, +1) | −0.063 (0.036) | +0.075 (0.038) | 2.64 |
| v1.1 | (+1, 0) | −0.057 (0.039) | +0.099 (0.041) | 2.76 |
| v1.2 | (0, 0) | −0.073 (0.047) | +0.135 (0.056) | 2.85 |

Dropping the NBA NO components sharpens the separation slightly, which matches the pair-type table. The recommendation is **v1.1** (drop t only; m keeps CLA-753's 35-game closing-line support). It must be re-validated forward, because this pass chose it after seeing the data.

### 3.3 Is the hazard in the leg or in the pair? Leg calibration (`w3_leg_calibration.json`)

These are unique legs at ask ≥ 85¢ in NBA/NFL/NHL. Columns: `hz` means the leg sat in at least one same-game HAZARD pair on some ticket. The SE is game-clustered.

| Leg type | hz | n | Games | Hit | Ask | Hit − ask (SE) | Brier |
|---|---|---:|---:|---:|---:|---|---:|
| \*PROT YES | no | 428 | 40 | 0.871 | 0.913 | −4.1 (1.4) | 0.1102 |
| \*PROT YES | yes | 132 | 22 | 0.871 | 0.913 | −4.2 (4.0) | 0.1146 |
| Player NO (ceilings) | no | 1,616 | 149 | 0.911 | 0.907 | +0.4 (0.9) | 0.0802 |
| Player NO (ceilings) | yes | 315 | 35 | 0.921 | 0.908 | +1.2 (1.3) | 0.0722 |
| Unprotected player YES | no / yes | 495 / 54 | 94 / 13 | 0.891 / 0.870 | 0.900 / 0.898 | −0.9 / −2.8 | 0.097 / 0.112 |
| Spread NO | no / yes | 14 / 73 | 12 / 36 | 0.929 / 0.863 | 0.899 / 0.890 | +3.0 / −2.7 (4.6) | 0.064 / 0.119 |
| Game total NO (tail booster) | no / yes | 51 / 17 | 40 / 14 | 0.941 / 1.000 | 0.899 / 0.896 | +4.3 / +10.4 | 0.057 / 0.012 |
| Game total YES | no / yes | 5 / 33 | 5 / 19 | 1.0 / 0.879 | 0.882 / 0.892 | — / −1.4 (8.9) | 0.014 / 0.106 |

**By ask bucket:**

| Bucket | hz | n | Hit | Ask | Hit − ask (SE) | Brier |
|---|---|---:|---:|---:|---|---:|
| 85–90 | no / yes | 1,050 / 287 | 0.871 / 0.889 | 0.872 / 0.874 | −0.1 (1.1) / +1.4 (2.1) | 0.1115 / 0.0985 |
| 90–93 | no / yes | 813 / 210 | 0.907 / 0.905 | 0.911 / 0.912 | −0.4 (1.1) / −0.8 (2.3) | 0.0847 / 0.0860 |
| 93–96 | no / yes | 534 / 156 | 0.923 / 0.910 | 0.937 / 0.939 | −1.4 (1.2) / −2.9 (2.1) | 0.0710 / 0.0823 |
| 96+ | no / yes | 219 / 25 | 0.977 / 1.000 | 0.976 / 0.965 | +0.1 / +3.5 | 0.0220 / 0.0013 |

**Reading.**
- Membership in a hazard pair does **not** make a leg miss more often. Every difference is inside 1.5 SE.
- V2x is a pair-joint property, as CLA-753 stated. It cannot improve the calibration of 90%+ legs, \*PROT floors, NO ceilings or tail-total boosters one leg at a time. Any claim that it "raises leg hit rate" is wrong.
- The single-leg facts this panel *does* re-confirm are old rules: \*PROT YES under 96¢ runs −4 to −8 pp under its ask in NBA (93–96¢: 0.861 vs 0.940), while \*PROT YES at 96¢+ hit 83/83.

**Per sport × type × bucket (n ≥ 20; the clean calibration table for the brief's leg classes):**

| Sport | Type | Bucket | n | Hit | Ask | Hit − ask (SE) |
|---|---|---|---:|---:|---:|---|
| NBA | \*PROT YES | 85–90 / 90–93 / 93–96 / 96+ | 175 / 155 / 101 / 83 | 0.851 / 0.858 / 0.861 / **1.000** | 0.871 / 0.913 / 0.940 / 0.976 | −2.0 / **−5.5 (2.9)** / **−7.8 (3.7)** / +2.4 |
| NBA | player NO | 85–90 / 90–93 / 93–96 / 96+ | 491 / 426 / 309 / 131 | 0.894 / 0.906 / 0.942 / 0.969 | 0.873 / 0.912 / 0.937 / 0.976 | +2.1 (1.2) / −0.6 / +0.5 / −0.7 |
| NBA | unprotected YES | 85–90 / 90–93 / 93–96 | 228 / 199 / 98 | 0.864 / 0.899 / 0.898 | 0.874 / 0.910 / 0.937 | −1.0 / −1.1 / −3.9 |
| NHL | player NO | 85–90 / 90–93 / 93–96 | 214 / 125 / 112 | 0.864 / 0.944 / 0.920 | 0.873 / 0.910 / 0.938 | −0.9 / +3.4 / −1.9 |
| NFL | \*PROT YES | 85–90 | 28 (4 games) | 0.714 | 0.875 | −16.1 (8.9) |
| NFL | player NO | 85–90 / 90–93 / 93–96 | 46 / 40 / 26 (2–3 games) | 0.870 / 0.950 / 0.962 | 0.874 / 0.911 / 0.938 | ≈ 0 |
| NBA | spread NO / total NO | 85–90 | 45 / 23 | 0.889 / 0.913 | 0.875 / 0.868 | +1.4 / +4.5 |
| NCAAB (research only) | total YES | 85–90 / 90–93 / 93–96 | 46 / 41 / 44 | 0.826 / 0.829 / 0.864 | 0.872 / 0.913 / 0.938 | −4.6 / −8.4 / −7.4 |
| NCAAB | spread NO / total NO | 85–96 | 147 / 69 | 0.81–0.96 | 0.87–0.94 | mixed, ±7 |

### 3.4 Ticket-level counterfactual (`w4_ticket_level.json`)

These are tickets whose every leg is graded, priced and on or before Dec 26: 177 tickets in all, 85 without NCAAB.

| Set | Tickets | Won | Win rate | Mean Π ask | Mean legs |
|---|---:|---:|---:|---:|---:|
| All | 177 | 1 | 0.0056 | 0.0369 | 36.4 |
| No hazard pair (excluding NCAAB) | 56 | 1 | 0.018 | 0.069 | 32.0 |
| ≥ 1 hazard pair (excluding NCAAB) | 29 | 0 | 0 | 0.0055 | 51.7 |

- Hazard tickets are the big-leg-count tickets, so the win-rate gap is confounded with leg count. It is not evidence for V2x.
- Of 176 losing tickets, 58 held a hazard pair, and 42 had at least one *missed* leg inside a hazard pair.
- Only **4** lost with exactly one miss, and that miss sat in a hazard pair. Those are the only tickets V2x could have turned into wins. Even then the replacement leg had to hit (about 0.9), so the expected rescue is about 3.6 tickets out of 176.
- CLA-734 and CLA-746 showed that leg *count* is what loses these tickets. This table agrees.

### 3.5 NFL tail middle, as-of walk-forward (`w6_nfl_tail_middle_wf.json`)

Method:
- For each test season S from 2005 to 2026, the 90th percentile of the favourite's margin over the spread (`bt`) and the 10th percentile of the total residual (`lt`) are taken **from seasons before S only**.
- The joint rate in S is then counted against the product of S's own marginal rates.

| Statistic | Value |
|---|---|
| Test games | 5,683 (22 seasons) |
| As-of thresholds | blowout ≥ +17.5 to +18.5; low total ≤ −15.5 to −16 (stable) |
| Joint events vs independence | **19 vs 56.9** |
| Pooled ratio | **0.334** |
| Poisson z | **−5.03** |
| Seasons with ratio < 1 | **21 of 22** (the exception is 2018: 4 vs 2.7) |
| Training ratio drift | 0.08–0.19 (2005–16), 0.22–0.32 (2017–26): the middle has weakened in the modern era but is still well below 1 |
| Both-hit cost for the pair NO(fav big alt spread) + YES(Over low line) | **−0.67 pp** vs independence |

**This is the only CLA-753 rule that passes a strict chronological walk-forward at t ≥ 3.0.**

**[Maya]**
- These are closing-line residual tails, not Kalshi absolute rungs. A Kalshi "Over 30.5" on a 46.5 line is a −16 residual, so the mapping is direct for totals.
- Spread rungs are absolute margins ("wins by 21+"). On a 7-point favourite, a 21+ rung corresponds to a residual of about +14, slightly inside the 17.5 tail used here. The ratio at that rung should be similar or closer to 1.
- Placed December tickets contained only 5 NFL spread × total pairs, so the rule costs almost no supply.

**[Sora] Mirror (EE² axis 3).**
- The inverse pairing, NO on the big spread plus NO on a tail Over (blowout × high total), runs at 1.29× (CLA-753). That is a stack, and makers price it.
- The free structural edge is therefore the *avoidance* of the middle, not the stack.
- The cross-domain analogue is a short strangle on two correlated underlyings. Do not sell both wings when one wing's payoff mechanically caps the other.

### 3.6 NHL points-NO script coupling, train vs test (`w7_nhl_points_script_wf.json`)

| Window | Legs | Games | Mean P(YES) | Hit if own team wins | Hit if team loses | Residual win / loss | Hit 7+ goals / ≤ 4 goals |
|---|---:|---:|---:|---:|---:|---|---|
| Train (Oct 21–Nov 24) | 5,357 | 195 | 0.075 | 0.867 | 0.951 | −5.8 / +2.7 pp (diff SE 1.0) | 0.864 / 0.973 |
| **Test (Nov 25–Dec 21)** | 4,607 | 166 | 0.073 | **0.872** | **0.963** | **−5.5 / +3.6 pp** (diff SE 1.2) | 0.865 / 0.977 |

- The coupling is stable to within 1 pp across windows, and the test-window contrast is z ≈ 7.6.
- This supports CLA-753's NHL points-NO signature (+1, +1) at the player level.
- The placed-rung NHL total cells (§3.2) could not confirm the t component, for lack of clusters.
- Keep NHL (+1, +1). The first NHL tickets with points NO + own moneyline/spread YES are the forward test.

### 3.7 NCAAB spread × total at Kalshi rungs (research only; `w5_ncaab_rung_spread_total.json`)

These are same-game pairs of one spread rung and one total rung, priced at the last pre-tip mid with width ≤ 6¢. Classes are centred within each half. "Tail" means both mids are ≥ 0.85.

| Pair | Tail | Half | Pairs | Games | bh | ind | Gap pp (SE) | ρ (SE) |
|---|---|---|---:|---:|---:|---:|---|---|
| spread NO × total YES | yes | H1 (Dec 3–14) | 6,268 | 422 | 0.830 | 0.843 | −1.3 (1.7) | −0.032 (0.023) |
| spread NO × total YES | yes | H2 (Dec 15–26) | 3,779 | 245 | 0.839 | 0.874 | −3.5 (2.1) | −0.018 (0.037) |
| spread NO × total NO | yes | H1 / H2 | 6,451 / 3,799 | 420 / 235 | 0.858 / 0.854 | 0.872 / 0.848 | −1.4 / +0.6 | −0.006 / −0.013 |
| spread YES × total NO | yes | H1 / H2 | 635 / 657 | 98 / 94 | 0.926 / 0.852 | 0.891 / 0.841 | +3.5 / +1.2 | −0.009 / −0.080 |
| spread YES × total YES | yes | H1 / H2 | 662 / 664 | 97 / 94 | 0.899 / 0.887 | 0.864 / 0.868 | +3.5 / +2.0 | +0.040 / +0.082 |
| all non-tail cells | no | both | 1,090–12,553 | 127–431 | | | −0.1 to +3.2 | −0.07 to +0.13, all \|z\| < 2.4 |

- The NFL-type middle (spread NO at a big rung × total YES at a low line) has the predicted sign in both halves, at about z −1.6 pooled. CLA-753 found 0.95× at NCAAB closing tails.
- **CAP-L "spread + total allowed" holds for NCAAB research.** Log the NFL-type pair as a watch item only.
- NCAAB stays excluded from live tickets regardless.

---

## 4. Transfer by sport after the walk-forward

| Sport | Rule status after this pass | Evidence | Next forward test |
|---|---|---|---|
| NBA | V2x player-YES m: supported on rungs (4/4 cells right sign, each \|z\| < 2). V2x player-NO: **t → 0 (v1.1)**; m provisional | §3.2 | 30 forward games with player × spread pairs on candidate tickets (shadow) |
| NFL | **Tail middle: walk-forward PASS** (z −5.0, 21/22 seasons). V2x player rows untested on rungs (4 games) | §3.5 | Log every NFL candidate pair with a spread NO ≥ 14-point rung + total YES; grade after the holdout opens |
| NHL | Points-NO script coupling: walk-forward PASS (z 7.6). V2x rung cells underpowered. V4' not re-testable on placed data (no SOG legs) | §3.6, §3.2 | 30 forward games of points NO + own ML/spread YES pairs |
| NCAAB (research only) | spread × total independent at rungs; NFL-type middle same sign, z −1.6 | §3.7 | none for live; research replication only |
| NCAAF | no new data (311 games; 7 placed game-line legs) | — | apply the NFL tail middle as a conservative default |
| MLB | offseason; no new data | — | spring 2027 |
| Dabble | no graded slips after Dec 11 on disk (the grader is broken since Dec 26, per CLA-739); V2x applies only where game lines appear | — | re-run when the grader is fixed |

---

## 5. Specification: `lsr783_v1` (diff against `lsr753_v1`)

### 5.1 Signature table v1.1

Only the NBA player-NO row changes. Every other row is CLA-753 §5.1 unchanged.

| Sport | Leg class | m | t | Change |
|---|---|---:|---:|---|
| NBA | player NO | +1 | **0** | t dropped: placed-rung ρ with total NO −0.071 (SE 0.027), wrong sign |
| NBA | player YES (\*PROT) | −1 | 0 | unchanged; rung-confirmed |
| NHL | points/goals/assists NO | +1 | +1 | unchanged; walk-forward confirmed |

### 5.2 Rule status

| Rule | Status | Live use |
|---|---|---|
| V2x HAZARD veto (player × game-line) | **SHADOW** (z −1.75 on rungs) | none until the §7 criteria pass |
| V2 / game-line × game-line hazard | already in CLA-717; rung-confirmed (ρ −0.168, z −3.6) | as CLA-717 |
| NFL/NCAAF tail middle | **READY FOR BLAINE'S REVIEW** (walk-forward z −5.0) | only after Blaine says yes |
| NHL points-NO signature | confirmed (z 7.6) | shadow inside V2x |
| V4' | unchanged (CLA-753 in-sample z 8.2) | shadow |

### 5.3 Tail-middle predicate (exact)

```python
def tail_middle_block(a, b, lines):
    """True -> block the later-added leg. NFL and NCAAF only, same game."""
    if a.sport not in ("nfl", "ncaaf") or a.game != b.game:
        return False
    spr = next((x for x in (a, b) if x.kind == "spread" and x.side == "no"), None)
    tot = next((x for x in (a, b) if x.kind == "total" and x.side == "yes"), None)
    if spr is None or tot is None:
        return False
    fav = lines.favourite(a.game)            # team with the negative closing/pre-bet spread
    if spr.team != fav:
        return False                         # only the favourite's alt-spread NO
    exp_margin = abs(lines.spread(a.game))   # e.g. 7.0
    rung_resid = spr.margin_k - exp_margin   # "wins by 21+" on a 7-pt fav -> 14
    tot_resid  = tot.line - lines.total(a.game)   # Over 30.5 on 46.5 -> -16
    return rung_resid >= 14 and tot_resid <= -14  # thresholds: CLA-753 q1d / §3.5 as-of tails
```

This fixes CLA-753's limitation that `tail_middle()` "does not check whether the spread leg is on the favourite".

### 5.4 Shadow-output schema additions (`shadow_lsr783_pairs_<YYYYMMDDTHHMM>.jsonl`)

All CLA-753 pair fields are kept, plus:

| Field | Type | Meaning |
|---|---|---|
| `gate_version` | str | `lsr783_v1` |
| `sig_version` | str | `F753` or `v1.1` (log both on every pair) |
| `score_f753`, `score_v11` | int | s under each table |
| `tail_middle` | bool | §5.3 predicate |
| `rung_resid`, `tot_resid` | float | spread rung minus expected margin; total rung minus line |
| `q_a`, `q_b` | float | class-recentred p used in the ρ estimator |
| `copies` | int | number of candidate tickets carrying this exact pair (copy inflation) |
| `lead_h_a`, `lead_h_b` | float | hours before start at evaluation |
| `y_a`, `y_b`, `graded_ts` | int/null, ISO | at settlement |

**Weekly forward statistic:** pooled HAZARD ρ and STACK − HAZARD contrast with game-clustered SE, computed on unique pairs and pregame only, plus the both-hit gap against Σ q_a q_b.

### 5.5 Forward evaluator (prototype, jq; runs on any shadow file of the §5.4 schema)

```
jq -s -c 'def cell: . as $R | ($R|length) as $n | ($R|map(((1-.y_a)-(1-.q_a))*((1-.y_b)-(1-.q_b)))|add) as $SA | ($R|map((.q_a*(1-.q_a)*.q_b*(1-.q_b))|sqrt)|add) as $SB | ($SA/$SB) as $r | {n:$n, rho:$r, se:((($R|group_by(.game)|map((map(((1-.y_a)-(1-.q_a))*((1-.y_b)-(1-.q_b)))|add) - $r*(map((.q_a*(1-.q_a)*.q_b*(1-.q_b))|sqrt)|add))|map(.*.)|add)|sqrt)/$SB)}; map(select(.y_a != null and .y_b != null and .lead_h_a > 0 and .lead_h_b > 0)) | group_by(if .score_v11 < 0 then "HAZ" elif .score_v11 > 0 then "STK" else "NEU" end) | map({v:(if .[0].score_v11 < 0 then "HAZ" elif .[0].score_v11 > 0 then "STK" else "NEU" end)} + cell)' shadow_lsr783_pairs_*.jsonl
```

---

## 6. Worked examples (stakes in dollars)

1. **NBA, Dec-style ticket.** A star's \*PROT YES rebounds floor at 97¢ plus NO "own team wins by 9+" at 88¢, same game.
   - Signatures: YES (−1, 0) × spread NO own (+1, 0) gives s = −1, a HAZARD.
   - Placed-rung cell: both-hit −5.5 pp (SE 6.7), ρ −0.108.
   - Shadow logs `HAZARD`. The live ticket is unchanged until Blaine approves V2x.
   - The better swap is NO "*opponent* wins by 9+" (STACK, ρ +0.080), or a leg from another game.
2. **NBA player NO + game total NO.** Under F753 this was a STACK. Under v1.1 it is NEUTRAL, and on rungs the pair ran ρ −0.071. Do not count it as a stack.
3. **NFL tail middle.** NO "KC wins by 21+" (KC −7) plus YES "Over 30.5" (line 46.5): rung_resid 14 and tot_resid −16, so `tail_middle_block` returns True. Historical joint-tail rate is 0.33× independence (22 seasons out of sample). On a $5 ticket at 100x ($500 payout), the pair costs about 0.7 pp of both-hit, roughly 1% relative on the ticket's win chance, or about $0.04 of expected value. It is cheap to obey, and supply is unaffected.
4. **NHL.** Points NO on a BOS skater plus BOS moneyline YES is a HAZARD. In the test window the points NO hit 0.872 when BOS won vs 0.963 when it lost. Use a SOG NO (script-neutral) beside BOS boosters instead.

---

## 7. Promotion criteria (unchanged bar: Blaine's yes, forward t ≥ 3.0)

1. **V2x (player × game-line):** forward shadow on ≥ 30 games per sport, using unique pregame pairs.
   - Pooled HAZARD ρ < 0 with game-clustered t ≥ 3.0.
   - STACK − HAZARD contrast t ≥ 3.0 using a **paired-by-game** SE, not the independent approximation used here.
   - The sign must hold in ≥ 2 of NBA/NHL/NFL.
   - Both F753 and v1.1 are scored; v1.1 counts as one extra test in the ledger.
   - Current status: z −1.75 / contrast 2.6, so **not met**.
2. **NFL tail middle:** the historical walk-forward is met (z −5.0, 21/22 seasons). Before live use it needs (a) Blaine's yes, and (b) a check on the first 30 Kalshi NFL games with both alt-spread and total rungs graded, confirming the joint rate at absolute rungs is ≤ 0.6× independence. The rung check is a monitor, not a blocker, because the rule only removes legs.
3. **NHL points-NO signature:** the walk-forward is met at the player level. The V2x NHL rung cells need ≥ 30 forward games.
4. **Any probability-changing use** of coupling (copy-style ticket pricing): still rejected. Leg calibration does not move (§3.3), and CLA-753's Brier gain was 0.00002.

---

## 8. Multiple-testing ledger (this brief)

| Pass | Looks | Best \|z\| | Survives Holm (≈ 120 looks here; ≈ 341 cumulative with CLA-753; first bar z ≈ 3.8)? |
|---|---:|---|---|
| W1 V2x cells (sport × verdict + pooled + placebo) | 21 | 2.4 (NHL hazard) | no |
| W2 splits and pair types | 45 | 3.6 (game-line × game-line hazard, mechanical) | no at the Holm bar; nominal only |
| W3 leg calibration (type × hz, bucket × hz, sport × type × bucket) | ≈ 50 | 2.7 (NBA \*PROT 93–96¢, already a standing rule) | no new rule |
| W4 ticket level | 3 | descriptive | — |
| W5 NCAAB rung spread × total | 16 | 2.4 | no |
| W6 NFL tail middle walk-forward | 1 (pre-registered by CLA-753) | **5.0** | **yes** |
| W7 NHL points script walk-forward | 1 (pre-registered) | **7.6** | **yes** |
| W8 signature variants (post hoc) | 3 | 2.85 | no; v1.1 counts as one ledger entry |
| **Total** | **≈ 140** | | **2 pre-registered structural confirmations; 0 probability promotions** |

---

## 9. Limitations

- **Placed pairs are selected.** Tickets were built by bots that mixed game lines with player legs on only about 55 games, almost all Dec 14–26. Game clusters, not pair counts, set the power.
- **The NBA signature overlaps CLA-753's data.** CLA-753's NBA script cells came from tracker legs on the same Dec 3–25 games, so the NBA placed test is not fully independent. NHL and NFL signatures came from model-based panels (different legs, overlapping NHL games).
- **Asks, not mids, for placed legs.** This is partly removed by class recentring. Placed rows carry no bid.
- **No placed NFL depth** (4 game clusters) and no MLB.
- **The tail-middle walk-forward uses closing-line residuals.** The Kalshi rung mapping in §5.3 is an approximation.
- **The STACK − HAZARD z treats the two cells as independent.** They share games, so the true z is probably lower.
- **No prototype was executed** in this runner. The §5.3 predicate and §5.5 evaluator are specifications; the jq evaluator mirrors the W1 estimator that did run.

## 10. Reproduction

Every program is in `CLA-783_scripts/README.md`. Outputs:

| File | Content |
|---|---|
| `tl783.jsonl` | classified placed ticket-legs |
| `pairs783_raw.jsonl` | ticket pairs |
| `pairs783.jsonl` | unique pairs with q and residuals |
| `w1_v2x_cells.json` … `w8_signature_variants.json` | the result tables above |

No pass needs network, SQLite or credentials.

## 11. Bottom line for the next Kalshi ladder or Dabble slip

- **V2x does not raise any leg's hit rate**, and on real December tickets it would have rescued at most about 4 of 176 losses. Keep it as a shadow lint, not a live gate.
- **Ask Blaine to approve one structural rule:** in NFL (and NCAAF), never pair NO on the favourite's big alt spread with YES on a low game total in the same game. That pairing has run at one third of the independent rate in 21 of 22 out-of-sample seasons.
- **NBA:** treat a player NO + game total as neutral, not a stack. Avoid a \*PROT YES next to NO on its own team's big spread.
- **NHL:** points NO miss when the team wins (0.872 vs 0.963 out of sample). Do not pair them with the same team's moneyline or spread YES. Use SOG NO beside NHL boosters.
- **Unchanged and re-confirmed:** \*PROT YES under 96¢ runs 4–8 pp under its ask, while \*PROT YES at 96¢+ hit 83 of 83. Ticket leg count is what loses tickets. Dabble stays exactly 16 legs, with no change.
