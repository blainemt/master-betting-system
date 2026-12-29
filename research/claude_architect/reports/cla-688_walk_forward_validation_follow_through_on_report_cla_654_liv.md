# CLA-688 — Walk-Forward Validation: follow-through on CLA-654 (Live and Sharp-Market Integration × A. Modeling & Features), pass 2

**Worker:** Claude Architect, Worker 5 · **Date:** 2026-12-28, 07:17–07:30 AM PT
**Builds on:** `cla-654_live_and_sharp_market_integration_a_modeling_features.md` (pass 1: topic-A features × steam, news and in-game state; 90 looks, 0 promotions; gate spec `cla654.modeling_live.leg.v1`). This pass does not repeat CLA-654's T1/T2/T3 cell tables. It adds a chronological walk-forward of the **gate as a whole** (§3), a per-flag audit of legs that pass the gate (§4), a walk-forward of the one dissent cell that came out of that audit (§5), a Dabble 16-leg ranking replay of CLA-654 §6's proposal (§6), the value of a re-quote by trigger (§7), and a port audit of the CLA-654 Python prototype (§8).
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. No soccer, tennis or UFC rows exist in any input. Research, spec and prototype only. No bets, RFQs, SQLite or `-wal`/`-shm` files, production edits, daemon restarts, commits or pushes. No outcome for any game on or after 2026-12-27 was read (the panel ends on Dec 26).
**Personas:** Devon built the replays. **[Maya]** notes are the red-team audit.
**Method note:** `python3` is refused in this runner, so every number comes from inline `jq` over JSONL. The programs' outputs are saved in `CLA-688_scripts/` (see its `README.md`). The Python patch in §9.4 was **desk-checked, not executed**.

---

## 0. Bottom line

**Verdict: REJECT every probability change. Keep the CLA-654 gate as a process gate. 0 promotions. One new shadow lead (Y688-1). Two port defects must be fixed before any shadow logger runs.**

1. **The gate's price rule works in every class, at every floor, in both halves of the window (§3, 32,356 legs, Dec 3–26).** The rule is: re-read the quote at placement, require width ≤ 5c, set `p_leg` to the mid, and apply the floor to `p_leg`. At a 0.90 floor, admitted legs land within ±0.7 pp of their claimed probability in every class: NBA YES −0.0, NBA NO +0.4, NHL NO +0.7, NCAAB totals +0.2, NCAAB spreads 0.0, and NCAAB moneylines +0.5 pp. Under the same floor, the screen-time ask over-claims by 1.3 to 3.6 pp. The placement-time ask with the placer's 8c spread allowance over-claims by 0.1 to 2.5 pp. Realised hit rates on admitted legs rise in step: NBA YES goes 0.906 → 0.913 → 0.923, NCAAB totals 0.900 → 0.919 → 0.926, and NHL NO 0.908 → 0.924 → 0.930 (screen ask → placement ask → gate).
2. **The legs the gate drops are the losers (§3.2).** Among legs that passed a 0.90 floor on the screen ask, the ones the gate later drops hit 2.7 to 7.6 pp below that screening ask. NCAAB totals, the tail-total booster class, are the worst at −7.6 pp (n 265, game-clustered z −2.52). The legs the gate keeps hit 0.3 to 2.0 pp below the screening ask and are calibrated to their placement mid. **The gate raises realised hit rate by removing legs, not by repricing them.**
3. **No flag changes the probability of a leg that has passed the gate (§4).** That covers news after the last quote, news between quotes, a stale model, S654-1, steam of 4c or more either way, and a first quote 6+ hours before tip. 62 flag × class cells with n ≥ 15 are all within |z_c| ≤ 2.84 with one exception, NBA YES with the model 5+ points above the first mid (+5.2 pp, z_c 3.01). **S654-1 does not replicate.** Pooled over all sports at mid ≥ 0.85 it is −1.4 pp (z_c −0.88, n 390). Its four chronological blocks read +1.9, −1.2, −4.9 and −3.2, and on NCAAB it is −0.8 pp. It stays a shadow item and its forward test keeps running.
4. **Y688-1, NBA YES with the model 5+ points above the first quote, is a shadow lead, not a promotion (§5).** At mid 0.85–0.98 it is positive in all four blocks (+4.2, +3.8, +6.7, +11.2 pp, n 152, 45 games). A walk-forward tilt `p = mid + β·max(0, dissent_first)` picks β = 0.1 and improves Brier by −3.9e-5 ± 1.7e-5 (t ≈ −2.3, better on 10 of 11 dates that changed). But it **reverses below 0.85** (−3.0 pp, n 299). It is stronger at 5–10 points of dissent than at 10+, so it has no dose–response. It is one of about 240 looks. It also matters only for Dabble "More" legs, because non-`*PROT` YES legs at 85–96c cannot go on a Kalshi ticket. Log it and forward-test it.
5. **Dabble 16: the mid is the right ranking, and the model weight in production ranking must stay at or below 25% (§6, 18 slates).** Mean hits per 16-leg slip: mid 15.06, current production `rank_p` (≈25% model, 25% sharp, 50% ask) 15.11 (+0.06 ± 0.15, tie), 50% model + 50% ask 14.72 (−0.33 ± 0.19), model only 14.33 (**−0.72 ± 0.23, t −3.1**). The dose–response is monotone. CLA-654 §6's proposal to rank by the mid and keep `best_p` for display is supported as a guard rather than a gain: the production rule does no harm today, but raising its model weight would.
6. **A re-quote is Brier-neutral on news legs (§7).** On legs with tight quotes at both ends, swapping the first mid for the last mid changes Brier by about 2e-4 or less (SE about 1e-3) when news fell between the two quotes or after the last one. So CLA-654's HOLD_SETTLE/re-quote is free insurance, not an edge. After steam of 4c or more, the re-quote helps NBA NO legs (ΔBrier −0.0046 ± 0.0032 on up-moves). It does **not** help NBA YES legs below 0.85 after up-steam of 4c or more: they hit 0.706 against a last mid of 0.817 (−11.1 pp, n 68, 34 games). That is another post-hoc cell, logged as S688-2.
7. **The CLA-654 prototype would fail open on news for 6 of 30 NBA teams (§8).** ESPN abbreviations (`GS NO NY SA UTAH WSH`) differ from Kalshi's (`GSW NOP NYK SAS UTA WAS`). The prototype's `e.team == team` match then returns G3 PASS where it should HOLD. Its status filter also disagrees with the jq reference: `startswith("Out")` admits 263 `Out/GTD`, `Out/-` and `Out/OFS` events that the reference excluded, and misses `Day-To-Day/OUT` and `Suspension/OUT`. G6 can never fire on its own, because it requires G2 ≠ PASS, and a failing G2 has already held the leg. §9.4 gives the patch.
8. **What cannot be tested on disk.** The NHL goalie hold on team-goals legs (F654-B) still cannot be tested: the tracker log has 0 `KXNHLTOTAL`, `KXNHLSPREAD` or `KXNHLGAME` rows. NFL, NCAAF and MLB have no tracker model snapshots. Only 14 of 32,356 tracker legs are `*PROT`, so protected 96c+ floors are tested on the 96c+ band of standard books (CLA-303: the `*PROT` mid equals the standard mid).

**Multiple-testing ledger: about 240 looks this pass, 0 promotions** (§10). Running topic-A total: about 435 looks across CLA-190, 280, 378, 561, 654 and 688, with 0 promotions.

---

## 1. Inputs, leakage controls and statistics

| Input | Rows | Role |
|---|---:|---|
| `CLA-645_scripts/e645.jsonl` | 32,356 legs, Dec 3–26 | First and last pre-tip ask/bid, `cal_p` (`c1`), `model_p` at first (`mp0`) and last (`mp1`) quote, model snapshot time, outcome |
| `CLA-654_scripts/j654_nba_news.jsonl` | 14,498 NBA legs | News class and last pre-quote teammate-Out stamp, on the corrected clock (CLA-654 §2) |
| `CLA-114_scripts/ev.jsonl` | 1,878 ESPN events | Status-string and team-code audit (§8) |
| `research/forward_tracker/log.jsonl` | grep only | NHL team-market coverage check: 0 rows |
| `research/live_snipe/prewarm_pool.py:1026-1050` (read only) | — | `combine_probs` and `leg_rank_p` for §6 |

Joined panel: `CLA-688_scripts/p688.jsonl` (32,356 rows). It reproduces CLA-654's counts exactly: news after the last quote 539, between quotes 1,426, before the first quote 2,942, stale model 621.

- **Classes, mapped to the brief's objectives.**
  - `nba_yes` (90%+ YES floors; at 96c+ the protected-floor proxy).
  - `nba_no` and `nhl_no` (player NO ceilings: Dabble "Less" only, since they are banned on Kalshi tickets).
  - `ncaab_total` and `ncaab_spread` (the only extreme team total/spread legs in the tracker, used as the tail-total/spread booster mechanism test; NCAAB itself stays off live tickets).
  - `ncaab_moneyline`.
  - `nhl_yes` (only 1 tight leg, so it is not reported).
- **Leakage.** All prices are tracker quotes stamped before tip. `dis0 = mp0 − mid_first` uses the model snapshot that was current at the first quote. Walk-forward fits (§5) train only on dates before the test date. Ranking replays (§6) fit nothing.
- **Statistics.** `gap = mean(y − p)`. `z_c` is game-clustered: Σ(y − p) / √Σ_g(Σ_{i∈g}(y − p))². Brier differences use date-clustered SEs (§5) or game-clustered SEs (§7). Chronological halves are Dec 3–14 and Dec 15–26; blocks B1–B4 are Dec 3–8, 9–14, 15–20 and 21–26.
- **Policies replayed (§3).**
  - `screen_ask`: admit at the first quote if the ask ≥ floor, the ask < 0.98 and the width ≤ 8c. Claimed p = first ask.
  - `place_ask`: the current placer behaviour (CLA-652/675). Re-read at the last quote; admit if the ask ≥ floor, the ask < 0.98 and the width ≤ 8c. Claimed p = last ask.
  - `gate654`: the CLA-654 rule. At the last quote, require width ≤ 5c, mid ≥ floor, mid ≤ 0.98 and ask < 0.98. Claimed p = mid.

## 2. What pass 1 left open, and what this pass does about it

| CLA-654 item | Open question | Pass-2 test | Result |
|---|---|---|---|
| G2 tight-mid `p_leg` and floor | Does the integrated gate improve realised hit rate and calibration, by class and floor, chronologically? | §3 W1/W1b | Yes, by dropping losers. Calibrated in every class and both halves. |
| G3/G4/G6 flags | Should passed legs with a flag be blocked? | §4 W2 | No. Calibrated at the placement mid. |
| S654-1 | Does it replicate across blocks and sports? | §4–5 W3 | No: +1.9 / −1.2 / −4.9 / −3.2 by block, NCAAB −0.8. Stays shadow. |
| T1b symmetric blend (null) | Is there an asymmetric, band-limited version? | §5 W3/W4 | Y688-1 shadow (WF t ≈ 2.3, reverses below 0.85) |
| §6 ranking proposal | Does `leg_rank_p` with a model weight hurt selection? | §6 W5 | Dose–response: 25% weight is neutral, 50% −0.33, 100% −0.72 hits per slip |
| F654-A news re-quote | Does a re-quote improve Brier? | §7 W6 | Neutral on news legs; helps NO legs after steam |
| F654-B goalie hold | Testable now? | grep | No: 0 NHL team-market rows in the tracker |
| Prototype (not executed) | Port correctness | §8 | 3 defects, 2 of them fail-open |

## 3. W1 — Gate walk-forward: realised hit rate and calibration by policy

### 3.1 Admitted sets by floor (`w1_policy_floor_replay.json`)

Format: n · hit · claimed p · gap pp · z_c · Brier · gap H1/H2.

**Floor 0.90 (Blaine's usual probability floor)**

| Class | screen_ask | place_ask (current placer) | gate654 |
|---|---|---|---|
| nba_yes | 997 · 0.906 · 0.925 · −2.0 · −1.73 · 0.0853 · −1.8/−2.1 | 1,181 · 0.913 · 0.923 · −1.0 · −1.09 · 0.0794 · −0.7/−1.2 | **865 · 0.923 · 0.923 · −0.0 · −0.02 · 0.0714 · +0.1/−0.1** |
| nba_no | 2,787 · 0.920 · 0.933 · −1.3 · −2.25 · 0.0732 · −2.5/−0.3 | 3,014 · 0.929 · 0.933 · −0.4 · −0.70 · 0.0655 · −1.2/+0.3 | **2,472 · 0.934 · 0.930 · +0.4 · +0.74 · 0.0614 · −0.7/+1.2** |
| nhl_no | 541 · 0.908 · 0.931 · −2.3 · −1.69 · 0.0844 · −3.5/+0.3 | 696 · 0.924 · 0.925 · −0.1 · −0.12 · 0.0703 · −1.4/+2.8 | **541 · 0.930 · 0.922 · +0.7 · +0.59 · 0.0655 · −1.3/+5.5** |
| ncaab_total | 730 · 0.900 · 0.936 · −3.6 · −2.21 · 0.0914 · −5.3/−3.0 | 2,732 · 0.919 · 0.931 · −1.2 · −1.64 · 0.0744 · −1.2/−1.3 | **2,017 · 0.926 · 0.924 · +0.2 · +0.31 · 0.0680 · +0.4/+0.1** |
| ncaab_spread | 481 · 0.925 · 0.944 · −1.9 · −1.55 · 0.0686 · −3.6/−1.0 | 1,981 · 0.929 · 0.943 · −1.4 · −2.10 · 0.0654 · −0.8/−2.2 | **1,738 · 0.936 · 0.936 · 0.0 · +0.01 · 0.0593 · +0.3/−0.4** |
| ncaab_moneyline | 88 · 0.920 · 0.936 · −1.6 · −0.56 | 80 · 0.913 · 0.937 · −2.5 · −0.79 | **69 · 0.942 · 0.937 · +0.5 · +0.17** |

**Floor 0.85**: the pattern is identical. Gate gaps by class: nba_yes +0.9, nba_no +0.6, nhl_no +0.4, ncaab_total −0.1, ncaab_spread −0.2 and ncaab_moneyline +0.3 pp, all |z_c| ≤ 1.32. Screen-ask gaps run −1.2 to −2.6 pp, and NCAAB totals reach −2.6 pp with leg-level z −3.0.

**Floor 0.96 (the protected-floor band)**

| Class | screen_ask | place_ask | gate654 |
|---|---|---|---|
| nba_yes | 103 · 0.961 · 0.966 · −0.4 | 81 · 0.951 · 0.965 · −1.5 | 29 · 1.000 · 0.963 · +3.7 |
| nba_no | 578 · 0.955 · 0.965 · −1.0 | 658 · 0.956 · 0.965 · −0.9 | 237 · 0.962 · 0.962 · 0.0 |
| ncaab_total | 142 · **0.908** · 0.964 · **−5.6** (z −3.6, z_c −1.98) | 452 · 0.954 · 0.965 · −1.1 | 57 · 0.965 · 0.961 · +0.4 |
| ncaab_spread | 205 · 0.961 · 0.966 · −0.5 | 727 · 0.957 · 0.966 · −0.8 | 254 · 0.976 · 0.962 · +1.5 |
| nhl_no | 95 · 0.937 · 0.965 · −2.9 | 51 · 0.941 · 0.965 · −2.4 | 11 (n too small) |

Reading:
- **Calibration.** The gate's claimed probability matches realised hit rate within ±0.9 pp in every class at 0.85 and 0.90, in both halves (largest single-half gap: NHL NO H2 +5.5 at 0.90, on the favourable side). Both ask-based policies over-claim in every class, and the screen ask over-claims most.
- **Realised hit rate.** The gate's admitted legs have the highest realised hit rate in every class at every floor. Part of that is mechanical, because a mid floor is stricter than an ask floor. The like-for-like test is §3.2.
- **[Maya]** At 0.96, NBA YES under the gate (29 legs, all hit) and NCAAB moneyline at 100% have zero residual variance in most games. Their z_c values of 4.56 and 5.15 in the JSON are artefacts. Read them as "no misses in a small sample". The 96c+ protected-floor rule still rests on CLA-296/359/360/648, which found `*PROT` 96c+ legs 47 of 47 at any timing.
- **Tail-total boosters.** NCAAB totals at 96c+ bought on the screen ask hit 90.8% against a claimed 96.4% (n 142). That is the largest over-claim in the table, and it is exactly the class where a stale screen does the most damage. On the gate's rule the same class is calibrated (+0.4 pp).

### 3.2 W1b — The same screened legs, split by the gate's decision (`w1b_screen_pass_vs_drop.json`)

Legs admitted on the screen ask (first quote, ask ≥ floor, width ≤ 8c), then split by `gate654` at the last quote.

| Floor | Class | Screened | Kept: n · hit · gap vs screen ask · gap vs placement mid | Dropped: n · hit · gap vs screen ask (z_c) · gap vs placement mid | Drop reasons |
|---|---|---:|---|---|---|
| 0.90 | nba_yes | 997 | 691 · 0.916 · −1.6 · −0.7 | 306 · 0.882 · −2.7 (−1.25) · −0.4 | 284 mid below floor, 14 wide, 8 at 98c |
| 0.90 | nba_no | 2,787 | 2,019 · 0.932 · −0.6 · +0.4 | 768 · 0.888 · **−3.0 (−2.43)** · −0.2 | 636 / 58 / 74 |
| 0.90 | nhl_no | 541 | 337 · 0.920 · −2.0 · −0.1 | 204 · 0.887 · −2.8 (−1.10) · +0.5 | 200 / 3 / 1 |
| 0.90 | ncaab_total | 730 | 465 · 0.929 · −1.3 · +0.6 | 265 · 0.849 · **−7.6 (−2.52)** · −3.7 | 206 / 57 / 2 |
| 0.90 | ncaab_spread | 481 | 372 · 0.941 · −0.9 · +0.6 | 109 · 0.872 · −5.2 (−1.64) · −2.4 | 74 / 17 / 18 |
| 0.85 | nba_yes | 1,913 | 1,589 · 0.898 · −0.8 · +0.2 | 324 · 0.812 · **−5.5 (−2.25)** · −2.7 | 288 / 28 / 8 |
| 0.85 | nba_no | 4,566 | 3,802 · 0.910 · −0.4 · +0.6 | 764 · 0.830 · **−5.1 (−3.13)** · −1.8 | 604 / 86 / 74 |
| 0.85 | ncaab_total | 958 | 780 · 0.908 · −1.9 · +0.3 | 178 · 0.837 · −5.8 (−1.79) · −1.3 | 117 / 59 / 2 |
| 0.85 | nhl_no | 939 | 740 · 0.896 · −2.0 · −0.0 | 199 · 0.879 · +1.5 (+0.51) · +4.7 | 195 / 3 / 1 |

Reading:
- **Dropped legs are bad buys at the screening price.** In 10 of the 11 class-floor cells they hit below the screening ask: −2.7 to −7.6 pp. The exception is NHL NO at 0.85, at +1.5 pp. NHL NO is also the one class whose kept legs are no better than dropped ones. That fits CLA-675's finding that NHL screens move least.
- **Kept legs are calibrated to the placement mid:** −0.7 to +0.6 pp.
- **Dropped legs are mostly calibrated to their own placement mid.** NCAAB totals at 0.90 run −3.7 pp, but they would not be bought anyway. Most drops are "mid fell below the floor", so the drop is the screen going stale, not noise.
- **[Maya]** Leg-level, not ticket-level. The ticket lesson follows from calibration arithmetic. A 10-leg ticket of 0.93 legs priced on screen asks that over-claim 2 pp has a true win probability of (0.91/0.93)^10 = 0.80 of what was claimed. That is a 20% relative shortfall on every $ staked, with no change to the posted multiplier.

## 4. W2 — Flags on legs that already pass the gate (`w2_flags_on_gate_pass.json`)

Universe: `gate654` passes at floor 0.85 (tight last mid 0.85–0.98, ask < 0.98). Gap is measured against the placement mid.

| Class | Flag | n | Games | Hit | Mid | Gap pp | z_c | H1 / H2 |
|---|---|---:|---:|---:|---:|---:|---:|---|
| nba_yes | (all) | 1,961 | 117 | 0.905 | 0.896 | +0.9 | 1.29 | +1.8 / +0.3 |
| nba_yes | G3 news after last quote | 84 | 20 | 0.952 | 0.901 | +5.1 | 2.18 | +0.8 / +9.9 |
| nba_yes | G3 news between | 203 | 28 | 0.892 | 0.895 | −0.3 | −0.12 | −0.4 / −0.3 |
| nba_yes | G4 stale model | 93 | 22 | 0.957 | 0.896 | +6.1 | 1.72 | +7.5 / +5.4 |
| nba_yes | S654-1 | 55 | 40 | 0.891 | 0.884 | +0.7 | 0.18 | +0.7 / +0.8 |
| nba_yes | **model 5+ above first mid (Y688-1)** | 152 | 45 | 0.941 | 0.889 | **+5.2** | **3.01** | +3.9 / +9.1 |
| nba_yes | first quote wider than 5c | 444 | 51 | 0.932 | 0.893 | +3.9 | 2.84 | +3.2 / +7.5 |
| nba_yes | steam up 4c+ | 189 | 48 | 0.926 | 0.895 | +3.1 | 1.66 | +1.6 / +6.8 |
| nba_yes | first quote > 6 h before tip | 103 | 54 | 0.893 | 0.902 | −0.9 | −0.30 | +4.5 / −6.7 |
| nba_no | (all) | 4,446 | 117 | 0.911 | 0.905 | +0.6 | 1.32 | −0.1 / +1.1 |
| nba_no | G3 after last | 137 | 22 | 0.920 | 0.901 | +1.9 | 0.92 | −2.7 / +5.9 |
| nba_no | G3 between | 418 | 29 | 0.914 | 0.905 | +0.9 | 0.52 | +0.7 / +1.1 |
| nba_no | G4 stale | 180 | 26 | 0.894 | 0.903 | −0.8 | −0.27 | +0.4 / −1.5 |
| nba_no | S654-1 | 83 | 47 | 0.843 | 0.893 | −5.0 | −1.28 | −1.8 / −7.8 |
| nba_no | steam down 4c+ | 58 | 28 | 0.897 | 0.874 | +2.2 | 0.51 | +5.8 / −8.0 |
| nba_no | model 5+ above | 204 | 80 | 0.868 | 0.881 | −1.4 | −0.43 | −1.6 / −1.2 |
| nhl_no | (all) | 1,092 | 110 | 0.902 | 0.898 | +0.4 | 0.31 | −0.6 / +2.7 |
| nhl_no | steam down 4c+ | 107 | 41 | 0.879 | 0.877 | +0.2 | 0.05 | — |
| nhl_no | first quote > 6 h | 81 | 40 | 0.877 | 0.896 | −1.9 | −0.46 | −6.3 / +6.9 |
| ncaab_total | (all) | 3,415 | 670 | 0.903 | 0.903 | −0.1 | −0.08 | −0.1 / 0.0 |
| ncaab_total | S654-1 | 89 | 65 | 0.854 | 0.899 | −4.5 | −1.00 | −2.5 / −6.8 |
| ncaab_total | model 5+ below | 347 | 193 | 0.870 | 0.896 | −2.6 | −0.97 | −3.4 / −2.0 |
| ncaab_total | steam up 4c+ | 1,372 | 489 | 0.918 | 0.907 | +1.1 | 1.18 | +0.9 / +2.3 |
| ncaab_spread | (all) | 2,473 | 684 | 0.915 | 0.917 | −0.2 | −0.28 | +0.3 / −1.0 |
| ncaab_spread | S654-1 | 158 | 138 | 0.930 | 0.921 | +1.0 | 0.47 | +2.2 / −1.6 |
| ncaab_spread | steam up 4c+ | 973 | 437 | 0.917 | 0.919 | −0.2 | −0.17 | +1.6 / −6.5 |

The full table, with 62 cells at n ≥ 15, is in the JSON.

Reading:
- **No flag calls for a block.** Every negative cell is within |z_c| ≤ 1.28. News, stale-model and steam legs that pass the gate hit at or above their placement mid. CLA-654's G3 and G4 stay process gates: re-quote, display-only. They are not vetoes.
- **The positive NBA YES cells overlap heavily.** Model-above, first-wide, stale-model, news-after-last and steam-up are largely the same legs. Their common feature is a YES leg whose first quote was wide or stale and whose mid moved up. 118 of the 152 Y688-1 legs had a first quote wider than 5c. §5 tests this one cell properly.
- **S654-1 fails to replicate (W3, `w3_dissent_blocks.json`).** At mid ≥ 0.85 across all sports it is −1.4 pp (z_c −0.88, n 390). By block: +1.9, −1.2, −4.9 and −3.2. By sport: NBA −2.7 (n 138), NCAAB −0.8 (n 251). On the full mid range it is −1.3 pp (n 751). Only block B4 reaches |z_c| ≥ 2 (−5.3 pp, z_c −2.07), and the pooled NBA all-band figure is −2.6 (z_c −1.37). That is the late-half drift CLA-654 already saw, not a stable effect. **It stays shadow and keeps its pre-registered forward test (§9.3). There is no live action.**

## 5. W3/W4 — Y688-1: walk-forward of the asymmetric YES dissent tilt

**Definition (frozen here):** NBA YES player prop with tight placement quote, `mid_last ∈ [0.85, 0.98]`, and `dis0 = model_p_at_first_quote − mid_first ≥ 0.05`.

### 5.1 Chronological blocks (`w3_dissent_blocks.json`)

| Cut | n | Games | Hit | Mid | Gap pp | z_c |
|---|---:|---:|---:|---:|---:|---:|
| All | 152 | 45 | 0.941 | 0.889 | +5.2 | 3.01 |
| B1 Dec 3–8 | 47 | 12 | 0.936 | 0.894 | +4.2 | 1.52 |
| B2 Dec 9–14 | 67 | 14 | 0.925 | 0.888 | +3.8 | 1.38 |
| B3 Dec 15–20 | 18 | 9 | 0.944 | 0.877 | +6.7 | 1.10 |
| B4 Dec 21–26 | 20 | 10 | 1.000 | 0.888 | +11.2 | 2.66 |
| Tight first quote only | 34 | 22 | 0.941 | 0.874 | +6.8 | 1.52 |
| Wide first quote only | 118 | 27 | 0.941 | 0.893 | +4.8 | 2.63 |
| By market: assists / rebounds / points / threes | 32 / 76 / 18 / 26 | — | — | — | +7.3 / +4.7 / +6.0 / +3.7 | 2.25 / 1.99 / 1.16 / 0.75 |
| Dissent measured at placement (`mp1 − mid_last ≥ 0.05`) | 36 | 23 | 0.917 | 0.869 | +4.8 | 1.05 |
| Same rule, NBA NO legs (mirror) | 204 | 80 | 0.868 | 0.881 | −1.4 | −0.43 |
| Same rule, NHL NO legs | 82 | 54 | 0.866 | 0.878 | −1.3 | −0.33 |
| Baseline: NBA YES, model agrees within 5 pts | 1,354 | 117 | 0.904 | 0.899 | +0.5 | 0.57 |

### 5.2 Sensitivity (`w3b_y688_sensitivity.json`)

| Cut | n | Gap pp | z_c |
|---|---:|---:|---:|
| Mid 0.70–0.85 (below the band) | 299 | **−3.0** | −1.12 |
| Mid 0.85–0.90 | 103 | +5.8 | 2.62 |
| Mid 0.90–0.96 | 48 | +4.0 | 1.40 |
| Mid ≥ 0.96 | 1 | — | — |
| Dissent 5–10 pts | 78 | +7.8 | 2.95 |
| Dissent ≥ 10 pts | 74 | +2.5 | 1.14 |
| With steam up 2c+ | 126 | +5.2 | 3.11 |
| Flat steam | 25 | +5.1 | 0.92 |

### 5.3 Walk-forward Brier (`w4_wf_yes_dissent_blend.json`)

Universe: NBA YES, tight last mid 0.85–0.98, n 1,662 on 13 test dates; each test date needs at least 5 earlier dates. β is chosen on earlier dates from {0, 0.1, …, 0.6}, and p is clipped to [0.01, 0.995].

| Arm | β path | Brier (base 0.08964) | ΔBrier ± date-clustered SE | Dates better / worse |
|---|---|---:|---:|---:|
| A1 `mid + β·max(0, dis0)` (asymmetric, first quote) | 0, 0, then 0.1 on every later date | 0.08960 | **−3.9e-5 ± 1.7e-5** (t ≈ −2.3) | 10 / 1 |
| A2 `mid + β·(mp1 − mid)` (symmetric, at placement) | 0.2–0.3, falling to 0 | 0.08975 | +1.09e-4 ± 1.41e-4 | 2 / 4 |

**[Maya] Why this is not a promotion:**
1. **t ≈ 2.3 < 3.0.** The Brier gain is 0.04% of baseline.
2. **The rule was found post hoc.** It came from W2's 62 cells, which are part of about 240 looks this pass. At that many looks one |z_c| ≈ 3 is the expected maximum, so a Bonferroni-adjusted p is about 0.6.
3. **No dose–response.** Larger dissent (10+ points) is weaker than 5–10 points.
4. **It reverses just below the band** (−3.0 pp at 0.70–0.85), so the 0.85 cut-off is doing the work.
5. **It does not persist to placement.** Dissent measured at the placement quote shrinks the cell to 36 legs. The signal is "the model saw it before the wide first quote moved", which is CLA-654 T1's "model leads the move" again, with some residual.
6. **It does not touch Kalshi tickets.** Non-`*PROT` YES props are not ticket-eligible, and the ≥ 0.96 cell has 1 leg. Its only possible use is Dabble "More" legs (§6: +0.11 hits per slip, SE 0.07).

**Verdict: shadow lead Y688-1, with the pre-registered forward test in §9.3.**

## 6. W5 — Dabble 16-leg ranking replay (`w5_dabble16_rank_rules.json`)

Daily pool: NBA and NHL player props, both sides (Dabble allows "Less"), tight placement quote, mid 0.80–0.98, ask < 0.98. Each slip is the greedy top 16 under one rule, with one leg per player and at most 3 per game. **Every slip has exactly 16 legs.** 18 slates have 40 or more eligible legs. No parameters are fitted, so every slate is out of sample.

| Rule | Ranking key | Mean hits / 16 | Mean expected (Σ mid) | All-16 slates | Δ hits vs mid ± SE |
|---|---|---:|---:|---:|---:|
| R1 | mid | **15.06** | 14.82 | 8 | — |
| R2d | production-faithful `rank_p` = 0.5·(0.5·model + 0.5·mid) + 0.5·ask | 15.11 | 14.80 | — | +0.06 ± 0.15 (2 better, 2 worse) |
| R2b | 0.5·cal_p + 0.5·ask | 15.00 | 14.80 | 8 | −0.06 ± 0.17 |
| R3 | ask | 14.83 | 14.79 | 6 | −0.22 ± 0.15 |
| R5 | mid + 0.1·max(0, dis0) on YES (Y688-1 tilt) | 15.17 | 14.81 | 9 | +0.11 ± 0.07 |
| R2 | 0.5·model + 0.5·ask | 14.72 | 14.76 | 6 | −0.33 ± 0.19 |
| R2c | R2 with a stale model replaced by the ask (G4) | 14.67 | 14.76 | 6 | −0.39 ± 0.19 |
| R6 | model only | 14.33 | 14.38 | 7 | **−0.72 ± 0.23** (t −3.1) |

Reading:
- **The dose–response in model weight is monotone:** 0% (mid) 15.06, about 25% (production) 15.11, 50% 14.72, 100% 14.33. Production `combine_probs` (`prewarm_pool.py:1029`) sets `best_p = 0.5·model + 0.5·sharp`, and `leg_rank_p` (`:1050`) blends that 50/50 with the ask. So the live model weight is about 25%, which is harmless today. **The risk is drift.** If a future change drops the sharp half (for example when `sharp_p` is missing, `:1033`, `prob_source = "model"`), the ranking moves to R2, which costs about 0.33 hits per slip. CLA-654 §6 proposed ranking on the mid, or on κ for Kalshi pricing. That is supported as a guard rather than a gain.
- **G4 (stale model display-only) gives nothing on its own (R2c ≈ R2).** Stale-model legs are only 621 of 14,498, so they rarely reach a top-16 slip.
- **The realised all-16 count (8 of 18 slates under R1) is in line with the Σ∏mid expectation of 9.1.** Mids are calibrated at the slip level too.
- **R5 (+0.11 ± 0.07) is Y688-1's best case.** Its sign matches, it is not significant, and it adds 0.5 YES legs per slip. Shadow only.

## 7. W6 — The value of a re-quote, by trigger (`w6_requote_value_by_trigger.json`)

Universe: legs with tight first and last quotes. ΔBrier = Brier(last mid) − Brier(first mid), with a game-clustered SE.

| Class | Trigger | n | Hit | Mid first → last | Gap vs first / last | ΔBrier ± SE |
|---|---|---:|---:|---|---|---:|
| nba_no | news between | 733 | 0.838 | 0.842 → 0.833 | −0.4 / +0.5 | −0.00023 ± 0.00141 |
| nba_no | news after last | 297 | 0.825 | 0.821 → 0.819 | +0.4 / +0.6 | +0.00009 ± 0.00081 |
| nba_yes | news between | 380 | 0.816 | 0.813 → 0.823 | +0.2 / −0.7 | −0.00019 ± 0.00122 |
| nba_yes | news after last | 164 | 0.860 | 0.809 → 0.813 | +5.0 / +4.7 | −0.00004 ± 0.00075 |
| nba_no | steam down 4c+ | 163 | 0.748 | 0.787 → 0.724 | −3.9 / +2.4 | −0.00553 ± 0.00697 |
| nba_no | steam up 4c+ | 220 | 0.814 | 0.743 → 0.796 | +7.1 / +1.8 | **−0.00464 ± 0.00316** |
| nba_yes | steam up 4c+ | 68 | 0.706 | 0.763 → 0.817 | −5.7 / **−11.1** | +0.00588 ± 0.00454 |
| nba_yes | steam down 4c+ | 62 | 0.790 | 0.785 → 0.736 | +0.5 / +5.4 | +0.00375 ± 0.00543 |
| ncaab_total | steam up 4c+ | 42 | 0.810 | 0.685 → 0.733 | +12.5 / +7.7 | −0.01042 ± 0.00760 |
| ncaab_total | steam down 4c+ | 62 | 0.726 | 0.697 → 0.642 | +2.8 / +8.4 | +0.00794 ± 0.00860 |
| ncaab_spread | steam down 4c+ | 35 | 0.457 | 0.632 → 0.578 | −17.5 / −12.1 | −0.02025 ± 0.01368 |
| (all classes) | quiet (|move| < 2c) | 11,472 | — | — | within ±0.8 pp except NCAAB totals +2.8 and moneylines −2.9 at both ends | |ΔB| ≤ 0.0009 |

Reading:
- **On news legs a re-quote is Brier-neutral.** With tight quotes at both ends, the first mid was already about right and the last mid is about right. HOLD_SETTLE plus re-quote costs only latency, so keep it, because CLA-114 shows Kalshi lags ESPN by 10–20 minutes. **F654-A is answered on history: legs re-quoted after news hit at the new mid.**
- **NO legs gain from a re-quote after steam. YES legs below 0.85 do not.** NBA YES after up-steam of 4c+ overshoots by 11.1 pp (z ≈ −2.4 leg-level, 34 games). A mirror of CLA-662's coherent ladder repricing would predict otherwise. At mid ≥ 0.85, the same NBA YES up-steam cell is +3.1 pp (§4). So this is a sub-0.85 overshoot and has nothing to do with protected floors. It is logged as **S688-2** (shadow) and is post hoc.
- **[Maya]** The steam rows on NCAAB totals and spreads have under 65 legs each, with a range of ±12 pp. They are noise at this n and are listed only for the ledger.

## 8. Port audit of `CLA-654_scripts/cla654_modeling_live_gate.py`

The jq reference (`CLA-654_scripts/README.md:46`) and the ESPN extract (`CLA-114_scripts/ev.jsonl`) were compared line by line with the prototype.

| # | Line | Defect | Effect | Severity |
|---|---|---|---|---|
| D1 | `:66` `e.get("team") == team` | ESPN team codes `GS NO NY SA UTAH WSH` differ from Kalshi's `GSW NOP NYK SAS UTA WAS` (checked against every e645 NBA ticker and every ev.jsonl team) | 6 of 30 teams never match, so G3 returns **PASS** instead of HOLD (fail-open). G4 never sees their news either. | High |
| D2 | `:66` `str(to_state).startswith("Out")` | The reference uses `to == "Out/OUT"` exactly. ev.jsonl has 674 `Out/OUT`, 255 `Out/GTD`, 6 `Out/-`, 2 `Out/OFS`, 6 `Day-To-Day/OUT` and 1 `Suspension/OUT` | The prototype admits 263 events the backtest never tested and misses 7 OUT events. The gate does not match the evidence behind it. | Medium |
| D3 | `:154` G6 fires only if `G2_quote != "PASS"` | Any non-PASS G2 already holds the leg | G6 can never stop a leg on its own. That is acceptable, because §7 shows a re-quote absorbs steam, but the gate should be labelled `G6_steam_info` and kept out of decisions. | Low |
| D4 | `:125` `q1["ts"]` | When the quote is missing (G2 NOT_EVALUATED) but news inputs exist, this raises a TypeError | The logger crashes instead of writing NOT_EVALUATED | Medium |
| D5 | `:167` | `p_leg` does not enforce mid ∈ [0.05, 0.98], which the report's tight-quote definition requires | 98c+ mids can carry a `p_leg`, although G0_98c still blocks them | Low |
| D6 | `:63-75` | Only teammate Out events are handled. The §5.1 news watch also names "own player any status change" and teammate GTD. | Own-player changes stay on the prewarm injury check, which fails open on None (CLA-650) | Medium (spec gap) |
| D7 | Output keys | The prototype emits `tip_ts` and `eval_ts` (epoch). The shadow file and the schema example use `tip_utc` and `t_first_quote_utc` (ISO). | Two incompatible v1 files | Low |

## 9. Specification changes (pass 2)

### 9.1 Decisions

| Item | Pass-1 status | Pass-2 decision |
|---|---|---|
| `p_leg` = tight placement mid; floor on `p_leg` | Spec | **Validated on history in every class and both halves (§3). This is the single most useful part of the CLA-654 gate.** It is a process change to the placer's floor: CLA-652/675 already proposed it, and it still needs Blaine's sign-off. |
| G2 width ≤ 5c and re-read ≤ 10 min | Spec | Keep. The dropped legs are the losers (§3.2). |
| G3 news HOLD_SETTLE 20 min + re-quote | Spec | Keep as a process gate. A re-quote is Brier-neutral (§7), so it costs nothing in probability. Fix D1, D2 and D4 first. |
| G4 stale model → display-only | Spec | Keep as a label. It does not change Dabble ranking (§6). |
| G5 NHL goalie hold (team-goals legs) | Spec | Not testable: the tracker has 0 NHL team-market rows. The CLA-643/654 ask to log NHL team totals stands. |
| G6 adverse steam | Spec | Relabel as info only (D3). |
| S654-1 | Shadow | Shadow. It did not replicate (§4). The forward test continues. |
| Y688-1 | — | **New shadow** (§5) |
| S688-2 (NBA YES below 0.85 after up-steam of 4c+) | — | New shadow, post hoc (§7) |
| Model weight in `leg_rank_p` | Proposal | **Guard:** effective model weight ≤ 0.25, or rank on the mid (§6) |

### 9.2 New feature definitions (shadow only)

| Field | Definition | Threshold |
|---|---|---|
| `dis0_first` | `model_p` at the first pool sighting of the leg − `mid` at that sighting. Freeze it at first sighting and never update it. | — |
| `Y688_1` | `sport == nba` and `side == yes` and `market` starts with `player_` and `0.85 ≤ mid_last ≤ 0.98` and width_last ≤ 0.05 and `dis0_first ≥ 0.05` | flag |
| `S688_2` | `sport == nba` and `side == yes` and `mid_last < 0.85` and `mid_last − mid_first ≥ 0.04` and both quotes tight | flag |
| `rank_model_weight` | Effective weight of `model_p` in the ranking key. Today it is 0.25 when `prob_source = model+sharp` and 0.5 when `prob_source = model`. | Alert if > 0.25 |
| `team_code_norm` | Map ESPN → Kalshi `{GS:GSW, NO:NOP, NY:NYK, SA:SAS, UTAH:UTA, WSH:WAS}` before any news join | Required |
| `news_status_set` | Qualifying `to` values: `Out/OUT`, `Day-To-Day/OUT`, `Suspension/OUT`. Log `Out/GTD` and the rest under a separate `news_class_gtd`. | Required |

### 9.3 Shadow output schema `cla688.modeling_live.wf.leg.v1` (extends `cla654.modeling_live.leg.v1`)

```json
{"schema":"cla688.modeling_live.wf.leg.v1","parent_schema":"cla654.modeling_live.leg.v1",
 "leg_id":"KXNBAREB-26DEC10XXXYYY-XXXPLAYER0-4:yes","sport":"nba","market":"player_rebounds","side":"yes",
 "slate":"2026-12-29","tip_utc":"2026-12-30T00:30:00Z","eval_utc":"2026-12-29T22:05:00Z","clock_base":"true_epoch",
 "first_seen_utc":"2026-12-29T15:12:00Z","mid_first":0.86,"width_first":0.08,"model_p_first":0.92,"dis0_first":0.06,
 "mid_last":0.885,"width_last":0.03,"ask_last":0.90,"p_leg":0.885,"p_leg_source":"tight_mid_last",
 "floor_requested":0.85,"admit_gate654":true,"admit_place_ask":true,"admit_screen_ask":true,
 "news_team_code_kalshi":"XXX","news_team_code_espn":"XX","news_class":"none","news_class_gtd":"none",
 "rank_key":"mid","rank_model_weight":0.25,
 "gates":{"G1_phase":"PASS","G2_quote":"PASS","G3_news":"PASS","G4_model_fresh":"PASS","G6_steam_info":"PASS"},
 "shadow_flags":["Y688-1"],"dabble_slip_id":null,"kalshi_ticket_id":null,
 "action":"log_only","y":null,"graded_at":null}
```

Validator: everything in v1 (core six sports only, `action == "log_only"`, enumerated gate values), plus `clock_base == "true_epoch"`, `dis0_first` frozen (it must equal the value in the first row for that `leg_id`), and `rank_model_weight ∈ [0, 1]`. A row whose `news_team_code_espn` is null for an NBA leg is invalid.

**Pre-registered forward tests.** Rules are frozen as of this report. The window opens with slates logged after the freeze; the Dec 27+ research holdout stays sealed.

| ID | Population | Statistic | Pass bar |
|---|---|---|---|
| Y688-1 | Flagged NBA YES legs | hit − `p_leg`, game-clustered | ≥ 300 legs, ≥ 40 games, t ≥ 3.0, same sign in both halves, and also positive at mid 0.85–0.90 and 0.90–0.98 separately |
| S654-1 | As in CLA-654 | hit − `p_leg` | As in CLA-654 §8. It must also be negative in NCAAB to count as "all sports". |
| S688-2 | Flagged NBA YES below 0.85 | hit − `p_leg` | ≥ 300 legs, ≥ 40 games, t ≥ 3.0 (Dabble-relevant only) |
| G-floor | All legs at Blaine's floor | gap of `gate654`-admitted vs `place_ask`-admitted legs | gate654 gap within ±1 pp and place_ask gap ≤ −1 pp, in each of the next two 7-day windows |

### 9.4 Prototype patch (desk-checked, not executed; standard library)

`CLA-688_scripts/cla688_gate_patch.py` wraps the CLA-654 `evaluate()`:

```python
ESPN_TO_KALSHI = {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"}
OUT_STATES = {"Out/OUT", "Day-To-Day/OUT", "Suspension/OUT"}          # matches the CLA-654 jq reference + OUT shorts
def norm_events(events):                       # D1, D2
    out = []
    for e in events:
        t = ESPN_TO_KALSHI.get(e.get("team"), e.get("team"))
        st = str(e.get("to_state", ""))
        out.append({**e, "team": t, "to_state": "Out" if st in OUT_STATES else ("GTD:" + st)})
    return out
def evaluate_v2(leg, first_seen):
    leg = dict(leg)
    if leg.get("news_events") is not None:
        leg["news_events"] = norm_events(leg["news_events"])
    if not leg.get("quote") or leg["quote"].get("ts") is None:   # D4: never crash, never PASS
        leg["news_events"] = None
    rec = cla654.evaluate(leg)
    g = rec["gates"]
    if "G6_steam" in g:                                           # D3: info only
        g["G6_steam_info"] = g.pop("G6_steam")
    m1, w1 = rec["mid_last"], rec["width_last"]
    if rec["p_leg"] is not None and not (0.05 <= m1 <= 0.98):     # D5
        rec["p_leg"] = None
    d0 = None if first_seen.get("model_p") is None else first_seen["model_p"] - first_seen["mid"]
    rec.update(schema="cla688.modeling_live.wf.leg.v1", parent_schema=cla654.SCHEMA,
               dis0_first=d0, clock_base="true_epoch")
    if (rec["sport"] == "nba" and rec["side"] == "yes" and rec["market"].startswith("player_")
            and rec["p_leg"] is not None and 0.85 <= m1 <= 0.98 and d0 is not None and d0 >= 0.05):
        rec["shadow_flags"].append("Y688-1")
    if (rec["sport"] == "nba" and rec["side"] == "yes" and rec["p_leg"] is not None and m1 < 0.85
            and rec["mid_first"] is not None and m1 - rec["mid_first"] >= 0.04):
        rec["shadow_flags"].append("S688-2")
    rec["action"] = "log_only"
    return rec
```

Pseudocode for the logger:

```
on each prewarm build (15 min):
    for leg in pool (pregame only, core six):
        fs = first_seen.setdefault(leg_id, {ts, mid, width, model_p})    # frozen
        rec = evaluate_v2(leg_with_fresh_quote, fs)
        rec.admit_gate654 = rec.p_leg is not None and rec.p_leg >= floor and ask < 0.98
        rec.admit_place_ask = ask >= floor and width <= 0.08                # what the placer does today
        append(rec)  # log only; never alters the pool, ranking or placement
nightly: grade rows whose games have settled; run the §9.3 tests; never read Dec 27+ outcomes for research
```

## 10. Impact on each objective

| Objective | Pass-2 finding | Action |
|---|---|---|
| 90%+ legs | The gate's floor-on-mid admits calibrated sets (±0.7 pp) in every class. Ask-based admission over-claims 1–4 pp. | Process proposal, carried from CLA-652/675 and now validated by class: floor on the tight placement mid |
| Protected star floors (`*PROT` YES 96c+) | 96c+ band calibrated under the gate. Only 14 `*PROT` rows exist in the tracker. Y688-1 has 1 leg at 96c+. | No change. Protected Picks stay on, and `*PROT` stays mandatory on every YES player prop. |
| Right-tail breakouts | Low-band YES after up-steam of 4c+ overshoots (S688-2, −11.1 pp, post hoc) | Shadow only |
| Tail-total/spread boosters | NCAAB totals bought on the screen ask at 96c+ hit 90.8% vs 96.4% claimed. Dropped-at-placement totals −7.6 pp. Under the gate: calibrated. | Re-read and re-floor every booster at placement. NHL team-goals legs remain untestable. |
| NO ceilings (Dabble only) | NBA/NHL NO legs passing the gate are calibrated. No flag changes them. | No change |
| Dabble 16 legs | Mid ranking 15.06 hits per slip; production rank tie; model-heavier ranking −0.33 to −0.72 | Guard: model weight ≤ 0.25 or rank on the mid. Exactly 16 legs. NHL legs after the ~2:30 PM PT goalie reports. |
| Combo multiplier efficiency | Nothing new. A gate re-quote adds latency, not markup. | — |
| Pre-bet audit | 7 prototype defects, 2 fail-open | Fix D1, D2 and D4 before any logger runs |
| Post-mortem | Misses on gate-passed legs are not attributable to news, stale model or steam flags | Attribute misses to the screen-vs-placement drop class first |

**Dollar framing.** None of these items changes a leg's expected hit rate against the placement mid, so a $5 ticket's EV in calibrated-leg arithmetic is unchanged by the flags. The floor-on-mid rule matters because of what it avoids. A 10-leg ticket built from 0.93 screen asks that over-claim 2 pp per leg wins about 20% less often than its legs claim (§3.2), whatever the stake. Take a $5 ticket at a posted 2.0x, which is roughly fair for ten 0.93 legs. Its claimed win probability is 0.93^10 = 0.484, and its true win probability is 0.91^10 = 0.389. That is $5 × 2.0 × 0.095 ≈ $0.95 of EV lost per ticket.

## 11. Multiple-testing ledger (this pass)

| Test | Looks | Max valid \|z_c\| | Result |
|---|---:|---:|---|
| W1 policy × class × floor (descriptive calibration) | 54 | 2.25 (screen ask over-claim, expected) | Gate calibrated everywhere |
| W1b kept vs dropped | 48 | 3.13 (NBA NO dropped legs vs screen ask: the gate working, not a new effect) | Supports gate |
| W2 flags × class | 62 | 3.01 (Y688-1) | Shadow |
| W3 dissent/S654-1 blocks, sports, bands | 35 | 2.66 (Y688-1 B4) | S654-1 not replicated |
| W3b Y688-1 sensitivity | 9 | 3.11 (steam-up subset of the same legs) | No dose–response |
| W4 walk-forward blend arms | 2 | t ≈ 2.3 | Below the bar |
| W5 Dabble ranking rules | 7 | t 3.1 (model only, worse; direction pre-stated in CLA-654 §6) | Guard, not promotion |
| W6 re-quote by trigger | 24 | ≈ 2.4 (S688-2) | Shadow |
| **Total** | **≈ 240** | | **0 promotions** |

At about 240 looks, the expected number of |z| ≥ 3 by chance is about 0.6. Two cells reached it: Y688-1 at 3.01, and the model-only Dabble ranking at t 3.1, whose direction CLA-654 §6 predicted. W1b's 3.13 is the mechanism the gate was designed for, not a discovery. Running topic-A ledger: CLA-190 about 25, CLA-280 31, CLA-378 22, CLA-561 27, CLA-654 90, CLA-688 about 240; about 435 in total with 0 promotions.

## 12. Limitations [Maya]

- **The tracker cadence is 91–137 minutes** (CLA-668). "Placement quote" means the last tracker quote, not a live 10-minute re-read. The real placer re-reads closer to the order, so W1's `place_ask` row is a lower bound on the placer's quality, while the 8c spread allowance problem (CLA-675) remains.
- **There are no ticket-eligible Kalshi legs in the panel.** Non-`*PROT` YES props, player NO ceilings and NCAAB are all off live tickets. The class results test the mechanism, which the 96c+ band and the `*PROT`-mid-equals-standard-mid result (CLA-303) carry over to protected floors.
- **The Dabble replay uses Kalshi mids as the probability and Kalshi outcomes.** Dabble's own lines and payouts are not on disk for Dec 3–26 (`data/dabble_board` ends Nov 14).
- **Game clustering is applied throughout, but slates cluster too.** Dec 22 scored 9 of 16 under every rule.
- **NFL, NCAAF and MLB have no tracker model snapshots**, so for them §9 is a specification only.
- **The Python patch is not executed.** The jq outputs in `CLA-688_scripts/` are the reference.

## 13. Files (`research/claude_architect/reports/CLA-688_scripts/`)

| File | Content |
|---|---|
| `README.md` | Inputs, the panel build program and how each output was made |
| `p688.jsonl` | 32,356-leg joined panel: e645 + j654 news/stale, with derived mids, widths, steam and dissent |
| `w1_policy_floor_replay.json` | §3.1 |
| `w1b_screen_pass_vs_drop.json` | §3.2 |
| `w2_flags_on_gate_pass.json` | §4 |
| `w3_dissent_blocks.json`, `w3b_y688_sensitivity.json` | §4–5 |
| `w4_wf_yes_dissent_blend.json` | §5.3 |
| `w5_dabble16_rank_rules.json` | §6 (R2d result in README) |
| `w6_requote_value_by_trigger.json` | §7 |
| `cla688_gate_patch.py` | §9.4 patch (not executed) |
