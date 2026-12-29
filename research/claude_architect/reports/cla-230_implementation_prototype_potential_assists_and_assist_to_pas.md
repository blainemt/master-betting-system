# CLA-230 — Implementation Prototype: Potential Assists and Assist-to-Pass % (catalog item NBA-03)

**Author:** Claude Architect, Worker 4 · **Date:** 2026-12-27 · **Sport:** NBA only (the catalog item is NBA-specific; no other sport is touched)
**Deliverables:** this report and `research/claude_architect/reports/CLA-230_scripts/` (five jq stage programs that ran, a Python port and test file that did not, fixtures, golden outputs, today's shadow feed, a post-mortem file, walk-forward extracts, README).
**Status of everything here:** research and prototype only. No production file was edited, no database was opened, no bet, RFQ, commit or push was made.

---

## 1. Verdict

**The prototype works and is ready to run as a shadow logger. It should not change any probability, stake or leg list.** Four things are worth knowing before the detail.

1. **What was built.** A five-stage pipeline that turns ESPN play-by-play into (a) the potential-assist and assist-to-pass twins specified in CLA-140, (b) a new **passer-to-shooter network** that answers the catalog's instruction to "adjust conversion for the expected shooters on the floor", (c) a per-player shadow row for an upcoming slate (schema `cla230.nba03.v1`, 424 rows written for today's 12-game slate), and (d) a settled-game post-mortem row (schema `cla230.nba03.pm.v1`). The state stage reproduces the CLA-140 walk-forward extract exactly (35 of 35 rows, maximum difference 0).

2. **What ran.** The jq programs ran, on real data and on synthetic fixtures whose answers I worked out by hand first. **The Python port and its 28 tests were written but never executed**: this runner refuses every `python3` form. The tests assert equality with the jq outputs, so the first action for whoever picks this up is `python3 -m unittest test_potential_assists -v`.

3. **What the data say.**
   - The twins remain null, as CLA-140 found. Nothing in this brief changes that.
   - The new feature, **lost assist targets** (the share of a player's last-20-game assists that went to teammates who missed the team's previous game), produced one eye-catching number: on real Kalshi YES assists legs priced 0.90 and up, flagged legs hit **86.9% of 84** against a 93.4% ask, and unflagged legs hit **95.7% of 138** against 93.7%. The contrast is −8.4 ± 3.0 points.
   - **I do not believe that number, and the report explains why in section 9.** It fails five of six checks: no effect in the first half of the dates (−0.7 ± 5.3), no drop in mean assists for flagged players (+0.14 ± 0.18), no rise in their rate of 0–1 assist games (11.0% vs 11.0% over 1,233 player-games), a reversed sign at rungs of 4 and up (+5.6 ± 1.9), and a weaker result when the true absences are used in place of the proxy (−4.3 ± 3.3). A walk-forward haircut built from it lowers Brier by 0.0017 ± 0.0015, which is not distinguishable from zero. About 40 contrasts were examined to find it; its one-sided exact p-value is 0.018.
   - The flag is therefore written as a **shadow label with a pre-registered forward test** (section 12), not as a veto.

4. **One operational finding matters more than any feature.** The play-by-play archive is missing 114 of the 458 regular-season games through Dec 25 (Nov 18–30, Dec 22–23, three Dec 25 games) and all eight Dec 26 games. For today's slate, 20 of 24 teams have one to three recent games absent from the feature state. The feed reports this per row (`team_games_missing`, flag `PA_STALE_STATE`), and consumers must ignore the lost-target fields on those rows. **Backfilling `data/raw/nba_v2/summary/` is the precondition for the forward test.**

| Question in the brief | Answer |
|---|---|
| Working prototype from data on disk | Yes (jq, executed). Python port written, unexecuted |
| Unit-test examples | 5 fixture inputs, 6 golden outputs, 28 Python test cases, 3 parity checks against earlier extracts |
| Shadow schema readable by parlay builder, Dabble builder, pre-bet audit | Yes: section 6, with join keys for each consumer |
| Does it raise leg hit probability or calibration today | No. Stake change $0, probability change 0 points |
| Promotion criteria | Section 12, fixed before any forward data exist |

---

## 2. Scope, data and what could not be done

### 2.1 Sources

| Input | Path | Use | Note |
|---|---|---|---|
| ESPN game summaries | `data/raw/nba_v2/summary/*.json` | play-by-play, box, substitutions | 344 files; read through the CLA-140 extracts `ev140.jsonl` and `pg140.jsonl`, not re-parsed |
| Production forecast | `data/predictions/nba_2026-12-27.json` | slate roster, ESPN ids, injury status as of 08:01 UTC, production assists pmf | 424 players, 12 games |
| Scoreboards | `data/raw/nba_v2/scoreboard/2026-12-*.json` | home/away, games missing from the state | |
| Real Kalshi legs | `CLA-140_scripts/legs140.jsonl` | ask, bid, production probability, result | 2,581 assists legs, Dec 3–25; 1,928 with quote width under 5 cents and a feature row |
| Placed *PROT legs | `CLA-140_scripts/prot140.jsonl` | 87 placed assists floors | 49 join to a feature row; the rest are in games with no summary on disk |

True NBA tracking data (potential assists, passes made, secondary assists from `leaguedashptstats` or `boxscoreplayertrackv3`) is **still not on disk**, and web access is withheld in this runner. Everything called a "twin" below is a play-by-play stand-in. CLA-140 measured the potential-assist twin's correlation with plain assists per 36 at 0.985, which is why it adds no ranking information; that finding stands.

### 2.2 Coverage of the play-by-play archive (measured here)

| Period (Pacific date) | Games with no summary on disk |
|---|---:|
| Oct 20 – Nov 17 | 0 |
| Nov 18 – Nov 30 | 93 (every game in the period) |
| Dec 1 – Dec 21 | 0 |
| Dec 22 / Dec 23 / Dec 25 | 3 / 15 / 3 (two Dec 25 games are present) |
| **Total through Dec 25** | **114 of 458 scheduled; 344 on disk (75%)** |
| Dec 26 | 8 of 8 |

Consequences, stated once and assumed everywhere below:
- "Last 20 games" and "the team's previous game" mean games **on disk**. A team's first game after Nov 30 is compared with a "previous game" from Nov 17.
- Per-team coverage in today's state is 21–25 games against roughly 30 played.
- The real-leg panel starts Dec 3, so the Nov hole touches it only through each team's first one or two December games.

### 2.3 Runner constraints

`python3`, `duckdb` and `jq -f` are refused. All computation is single-line inline `jq` (logistic fits by Newton steps, date- and player-clustered standard errors). The odds parquet files are unreadable here, so "ask" and "mid" come from the forward-tracker extract that CLA-140 saved, not from the parquet closes.

### 2.4 Method in one paragraph

Features for a game use only games that tipped earlier. League rates use only earlier dates. The ladder model is fitted on five chronological blocks of seven dates, each block predicted from the blocks before it (block 0 is train-only; test rows run Nov 11 – Dec 25). Standard errors are clustered by slate date; where a result looked interesting it was re-clustered by player. A leg is "0.90+" when the base model (model panel) or the ask (real panel) is at least 0.90. The lost-target threshold of 0.20 was fixed before the first result was read; every other cut in section 9 is labelled as a second look.

---

## 3. Prototype design

```
ESPN summary JSON ──A,B (CLA-140)──► ev140 (events) ─┬─► pg140 (player-game, on-floor teammate shots)
                                                     └─1─► an230 (passer → shooter assists)
pg140 + an230 ──2──► tgt230            strictly prior lost-target rows, one per player-game   (backtest)
pg140 + an230 + slate date ──3──► state     league row, team rows, player rows                (as-of)
state + weights + production forecast + scoreboards ──4──► shadow feed  cla230.nba03.v1       (pre-game)
state(cutoff = settled date) + pg140 ──5──► post-mortem rows  cla230.nba03.pm.v1              (post-game)
```

| Stage | jq program (ran) | Python function (unexecuted) | Rows produced on real data |
|---|---|---|---:|
| 1 | `stage1_assist_network.jq` | `assist_network` | 5,616 passer-games, 18,082 assists |
| 2 | `stage2_walkforward_targets.jq` | `walkforward_targets` | 3,942 player-games, 35 dates |
| 3 | `stage3_state.jq` | `build_state` | 1 + 30 + 406 |
| 4 | `stage4_shadow.jq` | `shadow_rows` | 424 |
| 5 | `stage5_postmortem.jq` | `postmortem_rows` | 35 (Dec 25) |

Design choices worth stating:
- **The slate file sets the cutoff.** Stage 3 reads `.date` from the production forecast file and uses every game with a Pacific date before it. The same program therefore serves live use, the Dec 25 parity run and the fixtures without a literal changing.
- **Stage 4 writes a row for every player in the forecast file**, including players with no history, so a consumer can tell "no row" (pipeline failure) from "no features" (`status`).
- **Stages 3 and 5 share one state format.** A post-mortem is stage 3 run with the settled date as cutoff, then stage 5.
- **The lineup tracker is reused, not rewritten.** Stages A and B are the CLA-140 programs (`CLA-140_scripts/README.md` sections 1–2); their checks (on-floor minutes within one minute of the box on 7,542 of 7,578 rows) carry over.

---

## 4. Feature definitions

All windows are the player's last 20 games on disk before the slate (minimum 8). Shot types `t`: `3` three, `R` layup or dunk, `M` other two; putbacks and tips are excluded.

### 4.1 Twins carried over from CLA-140 (unchanged)

| Field | Definition |
|---|---|
| `m20`, `min20`, `r36` | Mean assists, mean minutes, assists per 36 |
| `pa20_tw`, `pa36_tw` | Potential-assist twin: `Σ_t A_t · TA_t / TM_t` per game and per 36, where `A_t` = his assists on type-`t` makes, `TA_t`/`TM_t` = teammate attempts/makes of type `t` while he was on the floor |
| `xFG_t` | `(TM_t(all prior) + 150 · league_t) / (TA_t(all prior) + 150)` |
| `conv20_tw`, `xconv_tw` | `A / PA` and `Σ_t PA_t · xFG_t / PA` |
| `luck20_tw`, `luck10_tw`, `luck5_tw` | `(A − Σ_t PA_t · xFG_t) / games` over 20, 10, 5 games |
| `mu_delucked` | `m20 − luck20_tw` |
| `a2p_tw` | Assist-to-pass twin: `A / (A + FGA + 0.44·FTA + TOV)` |
| `ash_tw`, `mix3_tw` | `A / on-floor teammate makes`; share of assists on threes |

### 4.2 New in this brief: the passer-to-shooter network

For passer `i` and teammate `j`, `a3_ij` and `a2_ij` are `i`'s assists on `j`'s made threes and twos in the window (from the assisted-make events; 18,082 assists against CLA-140's 18,081 by type, the extra one being, by my inference, an assisted putback that is kept here as a two).

| Field | Definition | Timing |
|---|---|---|
| `f3_j`, `f2_j` | Shooter `j`'s own 3P% and 2P% on all earlier games, shrunk to the league: `(makes + 50·league) / (attempts + 50)` | prior |
| `pa_ij` | Implied potential assists to `j`: `a3_ij / f3_j + a2_ij / f2_j` | prior |
| `xconv_targets` | `Σ_j a_ij / Σ_j pa_ij`: the conversion rate expected from **his own mix of shooters** | prior |
| `top1_share`, `hhi`, `n_targets` | Largest target's share of his assists, sum of squared shares, number of targets | prior |
| `tos_prev` | **Lost-target share**: `Σ a_ij` over targets `j` who did not play in the team's previous game on disk, divided by `Σ a_ij`. Departed players count as lost | prior |
| `sha_prev` | Conversion of the remaining targets minus `xconv_targets` (does the absent shooter raise or lower expected conversion) | prior |
| `tos_out` | Same share for targets listed `Out` in the forecast file, or absent from the slate roster | pre-game, live only, **not backtested** |
| `tos_dtd` | Share to targets listed Day-To-Day, Questionable or Doubtful | pre-game, live only |
| `tos_real` | Share to targets who did not play tonight | **post-game**: post-mortem and a look-ahead reference arm only |

Descriptive facts (3,942 player-games): a player has 8.5 targets on average and sends 28% of his assists to the largest one; mean `tos_prev` is 0.170 and 35% of rows reach 0.20; the standard deviation of `sha_prev` is 0.014, so a change of shooters moves expected conversion by about a point and a half. `tos_prev` predicts tonight's true absences with slope 0.64 ± 0.04: 72% of proxy-flagged rows are also flagged on the truth, and the proxy catches 62% of true flags.

### 4.3 Reference ladder (`rungs[]`)

For each OK player and each rung `k` in 2, 4, …, 14:

```
s = sqrt(m20 + 1);  z = (k − 0.5 − m20) / s
x = [1, z, z², ln(m20 + 1) − 1.5, clip((l3 − min20)/5, −2, 2), (min20 − 28)/8, sdA/s − 0.8, start_share_last5]
floor   (k ≤ m20 − 1):          side yes, p_ref = σ(w_floor · x)
ceiling (m20 + 2 ≤ k ≤ m20 + 9): side no,  p_ref = 1 − σ(w_ceil · x)
```

`p_ref` is the probability that the leg wins on its stated side. Weights are in `ref_weights.json` (floors: 1,899 training legs; ceilings: 12,817; fitted on all data through Dec 25). `prod_p` beside it is the production model's probability for the same leg, read from its pmf. **`p_ref` contains no lost-target, luck or injury term.** It is a reference for the audit, not a price, and it knows nothing about tonight's minutes projection.

### 4.4 Labels (shadow only)

| Flag | Rule | Source of the threshold |
|---|---|---|
| `PA_HOT_CONV` | `luck10_tw ≥ 0.20` | CLA-140 |
| `PA_COLD_CONV` | `luck10_tw ≤ −0.15` | CLA-140 |
| `PA_TGT_LOST` | `tos_prev ≥ 0.20` | fixed here before any result |
| `PA_TGT_OUT` | `tos_out ≥ 0.20` | same value, live only |
| `PA_TGT_CONCENTRATED` | `top1_share ≥ 0.40` | fixed here; too rare to test (15 real 0.90+ legs) |
| `PA_STALE_STATE` | `team_games_missing > 0` | data-quality guard |
| `PA_LOW_SAMPLE` | fewer than 12 games in the window | data-quality guard |
| `PA_TEAM_CHANGED` | state team differs from slate team | data-quality guard |

### 4.5 Post-mortem split (CLA-140 section 11, now emitted per row)

```
exp_assists_at_attempts = Σ_t share_t · tonight's on-floor teammate attempts_t · xFG_t
exp_assists_at_makes    = Σ_t share_t · tonight's on-floor teammate makes_t
pm_vol   = exp_assists_at_attempts − mu_delucked     minutes, pace, shot volume
pm_conv  = exp_assists_at_makes − exp_assists_at_attempts   teammates shot hot or cold
pm_share = ast − exp_assists_at_makes                he assisted more or fewer of the makes
pm_base  = −luck20                                   the prior mean itself was inflated
pm_vol + pm_conv + pm_share + pm_base = ast − m20    (identity; holds to rounding on all 35 rows)
pm_class = the largest of |pm_vol|, |pm_conv|, |pm_share|
```

---

## 5. Unit tests and parity checks

### 5.1 Fixtures

A synthetic team AAA plays 11 games. Passer `p1` records five assists a game: three on threes by `p2`, one layup by `p3`, one mid-range shot by `p4`. In game 10 `p2` sits and `p6` takes his threes. In game 11 `p2` returns and `p4` sits. The slate file lists `p2` as Out, `p3` as Day-To-Day and omits `p6`; the scoreboard holds one AAA game that the state does not have.

| Check (worked by hand first) | Expected | jq output |
|---|---:|---:|
| Game 11 `tos_prev` (p2 took 27 of 50 prior assists and missed game 10) | 0.54 | 0.54 |
| Game 11 `tos_real` (p4 took 10 of 50 and sits tonight) | 0.20 | 0.20 |
| Game 11 `hhi` = 0.54² + 0.06² + 0.2² + 0.2² | 0.3752 | 0.3752 |
| Game 11 `xconv_targets` = 50 / (27/0.3408 + 3/0.3032 + 20 + 20) | 0.38727 | 0.387266 |
| Game 10 `tos_prev` / `tos_real` (p2 played the previous game, sits tonight) | 0 / 0.6 | 0 / 0.6 |
| State `pa20_tw` = 3·20/8 + 10/6 + 10/4 | 11.6667 | 11.6667 |
| State `luck20_tw` (teammates shoot exactly their own rates) | 0 | 0 |
| Slate `tos_out` = p2 Out (30 of 55) + p6 off roster (3 of 55) | 0.60 | 0.60 |
| Slate `tos_dtd` = p3 (12 of 55) | 0.2182 | 0.2182 |
| Slate flags for `p1` | OUT, CONCENTRATED, STALE, LOW_SAMPLE | same |
| Slate `team_games_missing` for AAA / BBB | 1 / 0 | 1 / 0 |
| Post-mortem at prior rates: all parts 0, `tos_real` | 0.20 | 0.20 |

### 5.2 Python test file (`test_potential_assists.py`, **not executed**)

28 cases: 4 helpers (rounding, the three name keys, the ticker-to-key rule on four real tickers, Pacific date), 2 for stage 1, 3 for stage 2 (golden, hand values, and a **no-look-ahead test** that rewrites tonight's box line and requires the `prev` features not to move), 5 for stage 3, 7 for stage 4 (golden; never-acts invariants `promoted=false`, `action=NONE`, 0 points, $0; hand values; rung regions; only OK rows carry rungs; Out outranks no-history; the consumer helpers), 3 for stage 5 (golden, a hand case where cold teammate shooting gives `pm_conv = −2.25` and class `conversion`, the identity), and 4 that re-derive the real extracts row for row and skip themselves when those files are absent.

### 5.3 Parity checks that did run

| Check | Result |
|---|---|
| Stage 3 at a Dec 25 cutoff vs `feat140.jsonl` (m20, luck20, luck10, pa36, a2p, conv20, xconv, sdA, mix3) | 35 of 35 rows matched, max absolute difference 0 |
| Stage 3 at a Dec 25 cutoff vs stage 2 rows for Dec 25 (`xc_all`, `top1`, `hhi`, `tos_prev`) | 36 of 36, max difference 1.1e-16 |
| Stage 5 vs CLA-140's `epm`, `epa` | 35 of 35, max difference 4.9e-5 (four-place rounding) |
| Stage 3 re-run after moving the cutoff from a literal to the slate file | identical row counts and identical parity |

---

## 6. Shadow-output schema

### 6.1 Pre-game row, `cla230.nba03.v1`

One JSON object per line, one line per player in the production forecast file. Suggested location `data/shadow/nba03_potential_assists/<slate_date>.jsonl` (nothing was created there; today's file is `CLA-230_scripts/shadow_nba03_20261227.jsonl`). 35 top-level keys.

| Key | Type | Meaning |
|---|---|---|
| `schema_version`, `feature_set`, `mode`, `sport` | string | `cla230.nba03.v1`, `nba03_potential_assists_assist_to_pass`, `shadow`, `NBA` |
| `generated_at_utc`, `tip_utc` | string | A row is valid only if the first precedes the second |
| `slate_date`, `espn_event_id`, `team`, `opponent`, `home_away` | string | ESPN abbreviations (`GS`, `NY`, `SA`, `UTAH`, `WSH`) |
| `player_id`, `player_name` | string | ESPN athlete id and display name |
| `player_key` | string | Lowercase letters only, suffix kept (`garytrentjr`) |
| `player_key_nosuffix` | string | Same with a trailing jr/sr/ii/iii/iv removed: the Dabble `norm()` key |
| `kalshi_player_key` | string | First initial + remaining name, upper case (`JGIDDEY`): the key inside a Kalshi ticker |
| `injury_status`, `injury_asof_utc` | string | The player's own status in the forecast file and its stamp |
| `status` | string | `OK`, `PLAYER_OUT`, `NO_HISTORY` (fewer than 8 games), `LOW_MINUTES` (under 12 a game), `NO_ASSIST_HISTORY` |
| `asof_last_game_date`, `asof_games` | string, int | The player's last game in the state and his game count |
| `state_cutoff`, `state_last_date` | string | Slate date and the newest game date anywhere in the state |
| `team_games_missing` | int | Scoreboard games for his team between its last game in the state and the slate |
| `features` | object or null | `n20, m20, min20, r36, pa36_tw, pa20_tw, conv20_tw, xconv_tw, luck20_tw, luck10_tw, luck5_tw, mu_delucked, a2p_tw, ash_tw, mix3_tw` |
| `targets` | object or null | `n_targets, top1_share, hhi, xconv_targets, tos_prev, tos_out, tos_dtd, sha_prev, top[3]{player_id, name, share, status}` |
| `prod` | object | `mean, sd, projected_minutes` from the production forecast |
| `rungs` | array | `{k, region: floor or ceiling, side: yes or no, p_ref, prod_p}`; empty unless `status` is `OK` |
| `flags` | array | Section 4.4 |
| `applies_to` | array | `kalshi_nba_assists_yes_prot, kalshi_nba_assists_no, dabble_nba_assists, prebet_audit, post_mortem` |
| `promoted`, `action`, `leg_adjust_pp`, `max_stake_change_usd` | bool, string, number, number | Always `false`, `NONE`, `0`, `0` |
| `notes` | string | Fixed text |

Example (trimmed), Alperen Sengun, HOU vs OKC, today:

```json
{"schema_version":"cla230.nba03.v1","slate_date":"2026-12-27","team":"HOU","opponent":"OKC",
 "player_name":"Alperen Sengun","kalshi_player_key":"ASENGUN","status":"OK","team_games_missing":0,
 "features":{"m20":7.55,"pa36_tw":16.8011,"conv20_tw":0.4737,"xconv_tw":0.4634,"luck10_tw":0.295,
             "mu_delucked":7.3859,"a2p_tw":0.266},
 "targets":{"top1_share":0.2318,"tos_prev":0.0066,"tos_out":0,"tos_dtd":0.1656,
            "top":[{"name":"Kevin Durant","share":0.2318,"status":"Not listed"},
                   {"name":"Amen Thompson","share":0.1788,"status":"Not listed"},
                   {"name":"Jabari Smith Jr.","share":0.1656,"status":"Day-To-Day"}]},
 "prod":{"mean":7.5777,"sd":3.6804},
 "rungs":[{"k":2,"region":"floor","side":"yes","p_ref":0.9879,"prod_p":0.9804},
          {"k":4,"region":"floor","side":"yes","p_ref":0.9276,"prod_p":0.88},
          {"k":12,"region":"ceiling","side":"no","p_ref":0.9189,"prod_p":0.8577},
          {"k":14,"region":"ceiling","side":"no","p_ref":0.9711,"prod_p":0.9322}],
 "flags":["PA_HOT_CONV"],"promoted":false,"action":"NONE","leg_adjust_pp":0,"max_stake_change_usd":0}
```

### 6.2 Post-mortem row, `cla230.nba03.pm.v1`

`slate_date, espn_event_id, team, opponent, player_id, player_name, ast, min, m20, min20, exp_assists_at_makes, exp_assists_at_attempts, pm_total, pm_vol, pm_conv, pm_share, pm_base, pm_class, pm_min_ratio, tos_real, onfloor_tm_fga, onfloor_tm_fgm`. Join to the pre-game row on `(slate_date, player_id)`.

Example from Dec 25: LaMelo Ball, 4 assists in 35 minutes against a 20-game mean of 6.42. Volume +1.26 (he was on the floor for 46 teammate attempts), conversion −0.20, share −3.37, base −0.11: a **share** miss. 29.5% of his prior assists went to teammates who did not play.

### 6.3 How each consumer reads it

| Consumer | Join key | What it may do today | What it may never do |
|---|---|---|---|
| **Kalshi parlay builder** | `(slate_date, kalshi_player_key)`. From `KXNBAAST[PROT]-<date><away><home>-<TEAM><KEY><jersey>-<rung>`, drop the three-letter team code and the trailing jersey digits from the third segment; if there are no digits, drop a trailing `PG`/`SG`/`SF`/`PF` (`ticker_player_key()`). On a miss retry with the surname's last word: CLA-228 found Kalshi spells multi-word surnames both ways | Log `p_ref`, `prod_p` and `flags` beside each assists leg it considers | Use `p_ref` as a probability; drop *PROT from a YES prop; disable Protected Picks; move to a tighter rung |
| **Dabble 16-leg builder** | `(slate_date, player_key_nosuffix)` = `norm(player name)` | Log the row beside assists-family legs | Change which legs fill the slip; the slip stays exactly 16 legs |
| **Pre-bet audit** | `(slate_date, player_id)` or either key above | Print `audit_note(row, rung, side)`: reference vs model probability, flags, and the top three targets with their injury status | Block a ticket |
| **Post-mortem** | `(slate_date, player_id)` | Attach `pm_*` and `tos_real` to every settled assists leg | — |

Reader rules, in order:
1. Ignore a row unless `schema_version == "cla230.nba03.v1"` and `status == "OK"`.
2. Drop a row whose `generated_at_utc` is not before `tip_utc`.
3. If `team_games_missing > 0`, ignore `targets.tos_prev`, `PA_TGT_LOST` and the luck fields: the state is behind.
4. While `promoted` is `false` the row is display and logging only.
5. If a rule is ever promoted, its only permitted action is **skip the leg and substitute a different player**. If a safer ceiling rung is at its exposure cap, the same applies: a different player, not a tighter rung.

`index_feed()` and `audit_note()` in `potential_assists.py` implement the three lookups and the audit text.

---

## 7. Today's feed (Dec 27 slate, 12 games)

| Item | Value |
|---|---:|
| Rows | 424 |
| `OK` / `PLAYER_OUT` / `NO_HISTORY` / `LOW_MINUTES` | 235 / 72 / 68 / 49 |
| Slate teams with 0 / 1 / 2 / 3 games missing from the state | 4 / 4 / 14 / 2 |
| OK rows with a fully current state | 35 |
| Rungs written | 934 |
| Floors with `p_ref ≥ 0.90` | 51 (mean `p_ref` 0.952, production 0.917; 12 differ by more than 5 points) |
| Ceilings with `p_ref ≥ 0.90` | 710 (0.981 vs 0.978; 25 differ by more than 5 points) |
| `m20` minus production mean, OK rows | −0.04 on average, 0.40 mean absolute |
| Mean `tos_prev` / `tos_out` / `tos_dtd` | 0.227 / 0.146 / 0.084 |

Flags on OK rows: `PA_STALE_STATE` 200, `PA_TGT_LOST` 118, `PA_TGT_OUT` 67, `PA_COLD_CONV` 19, `PA_HOT_CONV` 17, `PA_LOW_SAMPLE` 16, `PA_TGT_CONCENTRATED` 13, `PA_TEAM_CHANGED` 1.

Reading it honestly: **today's feed is mostly stale.** Half of the OK players carry `PA_TGT_LOST`, against 35% in the backtest, because for 26 of the league's 30 teams the last game on disk is from Dec 19–21. The 35 current rows are the only ones whose lost-target fields mean what section 4 says. `tos_out`, which uses this morning's injury report, does not depend on the previous game and is usable on every row.

The reference ladder is more confident than production on floors (0.952 vs 0.917). That is not evidence that production is too low: `p_ref` has no minutes projection for tonight, and its own out-of-fold record (section 8) runs one point under the hit rate at 0.90+. The 12 floors where the two differ by more than 5 points are a reasonable daily list for the audit to print.

---

## 8. Walk-forward backtest of the ladder and the new arms

Model panel: every rung 2–14 in the floor or ceiling region for 3,633 player-games with features (339 players). Arms: `p0` base; `p6` adds `tos_prev`; `p7` adds `tos_prev` and `sha_prev`; `p8` adds `tos_real`, which is **look-ahead** and is shown only as an upper bound.

### 8.1 YES floors

| Sample | Legs | Dates | Players | Hit rate | Mean `p0` | Brier `p0` | `p6` − `p0` | `p7` − `p0` | `p8` − `p0` (look-ahead) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| All floors | 1,593 | 28 | 117 | 0.8732 | 0.8730 | 0.1035 | +0.0001 ± 0.0001 | 0.0000 ± 0.0004 | +0.0003 ± 0.0002 |
| `p0 ≥ 0.90` | 678 | 28 | 73 | 0.9587 | 0.9478 | 0.0390 | +0.0001 ± 0.0001 | −0.0002 ± 0.0002 | 0.0000 ± 0.0000 |

Calibration of the base arm:

| `p0` bucket | Legs | Mean `p0` | Hit rate |
|---|---:|---:|---:|
| under 0.60 | 6 | 0.559 | 0.333 |
| 0.60–0.80 | 302 | 0.749 | 0.745 |
| 0.80–0.90 | 607 | 0.854 | 0.847 |
| 0.90–0.95 | 347 | 0.925 | 0.928 |
| 0.95+ | 331 | 0.971 | 0.991 |

### 8.2 NO ceilings (probabilities on the NO side)

| Sample | Legs | Dates | Players | Hit rate | Mean `p0` | Brier `p0` | `p6` − `p0` | `p7` − `p0` | `p8` − `p0` (look-ahead) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| All ceilings | 10,875 | 28 | 339 | 0.9599 | 0.9586 | 0.0354 | 0.0000 ± 0.0000 | +0.0001 ± 0.0001 | 0.0000 ± 0.0001 |
| `p0 ≥ 0.90` | 9,258 | 28 | 339 | 0.9796 | 0.9792 | 0.0192 | 0.0000 ± 0.0000 | 0.0000 ± 0.0000 | 0.0000 ± 0.0000 |

| `p0` bucket | Legs | Mean `p0` | Hit rate |
|---|---:|---:|---:|
| 0.60–0.80 | 297 | 0.761 | 0.781 |
| 0.80–0.90 | 1,320 | 0.859 | 0.862 |
| 0.90–0.95 | 1,467 | 0.928 | 0.922 |
| 0.95–0.98 | 1,704 | 0.967 | 0.967 |
| 0.98+ | 6,087 | 0.995 | 0.997 |

### 8.3 Reading

- The base ladder is calibrated out of fold on both sides, which is all that is asked of a reference: floors at 0.90+ hit 95.9% against 94.8% predicted (+1.1 ± 0.9 points), ceilings 98.0% against 97.9%.
- **No arm improves Brier anywhere**, including the arm that is handed tonight's true absences. Fitted weights on `tos_prev` are 0.06, 0.15, 0.06, −0.01 across floor folds and −0.10, −0.03, −0.03, −0.01 across ceiling folds: small, and not even stable in sign once all data are in (0.014 and 0.005).
- `sha_prev` cannot matter much by construction: its standard deviation is 0.014, so swapping shooters moves a six-assist player's expectation by about 0.2 assists.

**As a probability input, the passer-to-shooter network is rejected on this evidence.**

---

## 9. The lost-target flag: a large number that does not survive

Because a flag can matter at the top of the ladder without moving Brier over the whole range, the pre-stated flag `tos_prev ≥ 0.20` was also tested as a contrast on 0.90+ legs.

### 9.1 The result that looks like a finding

Real Kalshi assists legs, quote width under 5 cents, Dec 3–25 (15 dates). "Gap" is hit rate minus ask.

| Legs | Group | n | Dates | Players | Hit rate | Mean ask | Mean mid | Gap |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| YES, ask ≥ 0.90 | flagged | 84 | 14 | 40 | 0.869 | 0.934 | 0.925 | −6.4 ± 2.4 |
| YES, ask ≥ 0.90 | unflagged | 138 | 15 | 53 | 0.957 | 0.937 | 0.928 | +2.0 ± 1.5 |
| YES, all asks | flagged | 237 | 14 | 91 | 0.814 | 0.835 | 0.827 | −2.1 ± 1.6 |
| YES, all asks | unflagged | 439 | 15 | 109 | 0.861 | 0.837 | 0.829 | +2.4 ± 1.5 |
| NO, ask ≥ 0.90 | flagged | 179 | 14 | 107 | 0.927 | 0.944 | 0.934 | −1.7 ± 2.3 |
| NO, ask ≥ 0.90 | unflagged | 295 | 15 | 129 | 0.925 | 0.942 | 0.933 | −1.7 ± 1.2 |
| NO, all asks | flagged | 469 | 14 | 151 | 0.853 | 0.852 | 0.844 | +0.1 ± 1.2 |
| NO, all asks | unflagged | 783 | 15 | 172 | 0.825 | 0.849 | 0.841 | −2.4 ± 1.0 |

On YES legs at 0.90+ the flagged-minus-unflagged contrast is **−8.4 ± 3.0 points** (date-clustered). The production model does not see it either: its calibrated probability is 0.927 for flagged legs and 0.931 for unflagged. Nine of the eleven flagged misses are "2+ assists" legs that finished on exactly one.

Baseline for these 222 legs: hit rate 0.923; mean ask 0.936, mid 0.927, production 0.929; Brier 0.0693, 0.0694, 0.0692.

### 9.2 Six checks

| # | Check | Result | Pass? |
|---|---|---|---|
| 1 | Survives clustering by player (67 players) | −8.4 ± 3.9, z = −2.2 | weak |
| 2 | Same in both halves of the dates | Dec 3–10: **−0.7 ± 5.3** (80 legs); Dec 11–25: −13.3 ± 3.2 (142 legs) | **no** |
| 3 | Flagged players record fewer assists | All 3,633 player-games: **+0.07 ± 0.05** assists vs their mean. Players averaging 4+: +0.14 ± 0.18 (815 player-games) | **no** |
| 4 | Flagged players have more 0–1 assist games | Players averaging 3+ (1,233 player-games): 11.0% flagged vs 11.0% unflagged (0.0 ± 2.0). Before Dec 3: 4.5% vs 11.4%; from Dec 3: 13.9% vs 10.5%. **The sign flips between periods** | **no** |
| 5 | Stronger when tonight's true absences replace the proxy | Real legs: −4.3 ± 3.3. Model panel: −1.8 ± 1.9. **Weaker with better information** | **no** |
| 6 | Same direction at every rung | Model panel, `p0 ≥ 0.90`: rung 2, −4.5 ± 1.4 (553 legs); rungs 4+, **+5.6 ± 1.9** (125 legs) | **no** |

Supporting detail:
- **Model panel, all dates.** At `p0 ≥ 0.90`, flagged floors hit 93.5% of 200 against 94.6% predicted; unflagged 96.9% of 478 against 94.8%. Contrast −3.2 ± 1.3 by date, ± 2.3 by player. The real-leg panel is a subset of these player-games, and the contrast shrinks from −8.4 to −3.2 as the sample widens. Over all 1,593 floors the contrast is +0.3 ± 1.6 points.
- **Before the real-leg window** (Nov 11 – Dec 2, 235 model legs): −1.9 ± 2.3. By fold: +1.3, −3.6, −4.9, −5.2.
- **Dose.** The slope on `tos_prev` itself is −17 ± 17 points per unit on real legs. Legs with `tos_prev ≥ 0.35` hit 20 of 22.
- **Mechanism runs the other way.** When a fifth or more of his targets are truly out, a passer plays more and assists more than his mean: +1.1 ± 0.2 minutes and +0.21 ± 0.05 assists over all 3,633 player-games; +1.2 ± 0.4 minutes and +0.55 ± 0.24 assists for players averaging 4+. Losing a shooter costs a share of makes but adds usage.
- **Single date.** Excluding Dec 21, the date CLA-140 found to hold 10 of 13 placed-leg misses, leaves −8.1 ± 3.5.
- **Exact test.** 11 misses among 84 flagged legs against 6.4 expected: one-sided hypergeometric p = 0.018. Roughly 40 contrasts were computed in this brief.
- **Ceilings.** Nothing: flagged NO legs at `p0 ≥ 0.90` run +0.2 ± 0.2 points against the model, unflagged −0.1 ± 0.2; the paired contrast is +0.3 ± 0.3 over 9,258 legs.

### 9.3 Walk-forward use on real legs

To score the flag the way it would be used, each date's flagged YES 0.90+ legs were given a haircut equal to the flagged-minus-unflagged gap on all earlier dates (30 earlier legs required in each group, so test dates start Dec 11).

| Test sample (Dec 11–25, 8 dates) | Legs | Hit rate | Mean mid | Mean adjusted | Brier, mid | Brier, adjusted | Difference |
|---|---:|---:|---:|---:|---:|---:|---:|
| All YES 0.90+ | 142 | 0.923 | — | — | 0.0703 | 0.0686 | −0.0017 ± 0.0015 |
| Flagged only | 48 | 0.833 | 0.924 | 0.856 | 0.1458 | 0.1408 | — |

A skip rule over the same dates would have kept 94 legs hitting 96.8% (ask 0.934) in place of 142 hitting 92.3% (ask 0.933). The learned haircut grew from −0.6 to −8.4 points as dates accumulated, which is the pattern of a rule chasing its own sample: the test dates are the same dates that created the gap.

### 9.4 Conclusion on the flag

The direction is plausible and the real-leg gap is large, so it is worth logging. But a real "lost targets cost assists" effect would show up in mean assists, in the low tail, at every rung, in both halves, and most clearly when the true absences are known. It shows up in none of those. **My reading is that −8.4 is mostly selection noise around a true effect somewhere between zero and the model panel's −3 points.** It is recorded as a shadow label; section 12 says what would change that reading.

---

## 10. Placed tickets and the post-mortem

**Placed assists *PROT floors.** 87 placed legs (72 hit, 13 missed, 2 void). 49 join to a feature row. Of the other 38, 35 are in games with no summary on disk (one on Dec 22, nine on Dec 23, two on Dec 25), two are in a Dec 21 game that is on disk (one ticker ends in a position code, `…LACMSTRUSSF`, which my join did not strip; the other, `DGARLAND`, has no matching box line), and one player has too little history.

| Group | Legs | Hit | Mean ask |
|---|---:|---:|---:|
| `PA_TGT_LOST` | 25 | 22 (88%) | 0.880 |
| Not flagged | 24 | 19 (79%) | 0.877 |
| `tos_prev ≥ 0.35` | 6 | 6 | 0.852 |

On the tickets actually placed the flag points the wrong way, on a sample too small to mean anything. All eight joined misses are 2+ rungs on Dec 21 and three of them were flagged (Williamson 0.30, Burries 0.30, Randle 0.32); the flag does not explain that cluster. *PROT stays on every YES player prop regardless.

**Post-mortem, Dec 25.** Of 35 player-games, 27 were share-driven, 6 volume-driven and 2 conversion-driven, in line with CLA-140's variance budget (about 75% share, 17% volume, 10% conversion). This is the part of the prototype with immediate use: a missed assists floor can be labelled "he was on the floor for the shots and teammates made them, but he did not assist them" (share) against "he lost minutes" (volume) against "teammates missed" (conversion), and `tos_real` records whether his usual targets were absent. Only the volume class points at something a minutes or blowout model could have known before tip.

---

## 11. Effect on each priority in the brief

| Priority | Effect of this prototype |
|---|---|
| Protected star floors (*PROT YES) | No probability change. `PA_TGT_LOST` is logged for a forward test. *PROT remains mandatory on every YES player prop; Protected Picks stays enabled |
| Right-tail breakouts / NO ceilings | Null. Flag contrast at 0.90+ is +0.3 ± 0.3 points across 9,258 model legs; real NO legs at 0.90+ show 0.0 ± 3.3 |
| Independent tail-total and spread boosters | Not applicable: the feature is player-level. CLA-140 found team shooting luck and assist rate do not move totals against the close; not retested |
| Dabble 16-leg accuracy | Row is joinable by `player_key_nosuffix`. No Dabble legs were tested against the new fields here; the slip stays exactly 16 legs |
| Combo multiplier efficiency | No change |
| Pre-bet audit | New: reference-vs-model probability per rung, top three assist targets with injury status, staleness per team |
| Post-mortem audit | New: per-row volume / conversion / share split and `tos_real` |
| Stakes | $0 change on every ticket |

For scale, were the real-leg gap true at full size, a flagged leg would cut the win probability of any ticket containing it by a factor of 0.869 / 0.934 = 0.93. On a $25 ticket priced at fair value that is about $1.73 of expected return per affected ticket. That is the prize the forward test is sized to detect, and the reason it is worth 30 dates of logging.

---

## 12. Thresholds, promotion criteria and the forward test

### 12.1 Constants

Window 20 games (10 and 5 for luck); minimum 8 earlier games and 12 mean minutes; shrinkage 150 on-floor attempts per shot type and 50 attempts for a shooter's own percentages; rungs 2–14 (the only assist rungs in the 2,581 Kalshi quote rows on disk) in steps of 2; floor region `k ≤ m20 − 1`, ceiling region `m20 + 2 ≤ k ≤ m20 + 9`; label thresholds as in section 4.4.

### 12.2 Forward test for `PA_TGT_LOST` (fixed now)

- **Sample.** YES assists legs with ask ≥ 0.90 and quote width under 5 cents, on slate dates from 2026-12-27, restricted to rows with `team_games_missing == 0` and `generated_at_utc` before tip.
- **Size.** At the rates seen here (about 15 such legs a date, 38% flagged), 30 dates give roughly 170 flagged and 275 unflagged legs and a standard error near 2.9 points. A true −8.4 gap would read z ≈ −2.9; a true −3 gap would not be detectable, and a rule that small is not worth a veto.

**Promotion requires all of:**
1. **Data.** Summaries backfilled and current; 30 or more new dates.
2. **Real legs.** 150+ flagged and 250+ unflagged legs; flagged minus unflagged hit-minus-mid at −5.0 points or beyond; z at −2.5 or beyond under date clustering **and** under player clustering; negative in both halves of the new dates.
3. **Mechanism.** `PA_TGT_OUT` (this morning's injury report) is at least as strong as `PA_TGT_LOST`; and on the player-game panel flagged players averaging 3+ assists have a 0–1 assist rate at least 3 points above unflagged.
4. **Probability use.** A walk-forward haircut lowers Brier against the mid by 0.0010 or more with a paired z of −2.5 or beyond, and adjusted probabilities at 0.90+ stay within 1.5 points of the hit rate.
5. **Action limits.** The only action is to skip the leg and substitute a **different player**. Never a tighter rung, never without *PROT, never with Protected Picks off, never a Dabble slip of other than 16 legs. Stake change stays $0 until a separate sizing review.

**Stop rule.** After 30 new dates, if the contrast is inside −3 points or |z| is under 1.5, stop writing `PA_TGT_LOST` and `PA_TGT_OUT` and keep the `targets` block for the post-mortem only.

### 12.3 Other labels

`PA_HOT_CONV` and `PA_COLD_CONV` keep CLA-140's criteria and stop rule unchanged. `PA_TGT_CONCENTRATED` has no test until it reaches 100 real 0.90+ legs (15 today).

### 12.4 Build order for whoever implements

1. Run `python3 -m unittest test_potential_assists -v`. Fix the port until all 28 pass; the jq outputs are the reference.
2. Backfill ESPN summaries for Nov 18–30, Dec 22–23, Dec 25 (three games) and Dec 26, then rebuild `ev140`/`pg140` (CLA-140 programs) and stages 1–3.
3. Schedule stage 3 and stage 4 after the morning forecast file is written, passing every scoreboard file since the oldest team `last_d`. Re-run stage 4 after each injury refresh so `tos_out` is current.
4. Schedule stage 3 (cutoff = yesterday) and stage 5 after box scores settle.
5. Wire the audit print (`audit_note`). Leave both builders untouched apart from logging.
6. Replace the twins with tracked potential assists and passes if `leaguedashptstats` (Passing) is ever archived daily with fetch times; the schema has room (`pa36_tw` → `pa36`).

---

## 13. Limitations

- **Python unexecuted.** The port is a careful transcription, and transcriptions contain mistakes. Until the tests pass, only the jq programs are evidence.
- **One season, 35 feature dates, 15 real-leg dates.** Every interval above is clustered, but 15 clusters is few.
- **Archive holes.** 25% of games are missing, including a 13-day block. "Previous game" is the previous game on disk. This biases `tos_prev` toward noise in early December and inflates today's flag count.
- **Twins, not tracking.** A pass that leads to a missed shot is inferred from on-floor teammate attempts, not observed.
- **`tos_out` is untested.** No historical injury-report join was built; the backtest uses the previous-game proxy and, separately, the truth.
- **Multiple looks.** About 40 contrasts were examined. Only the 0.20 threshold was fixed in advance; the halves, rung split, 0.35 cut and concentration flag are second looks and are labelled as such.
- **Prices.** Asks and mids are tracker snapshots saved by CLA-140, filtered to widths under 5 cents; they are not audited closes.
- **`p_ref`** ignores tonight's minutes projection and injuries, and is trained on the same season it describes.
- **Fixed UTC−8 dates.** Pacific dates use a constant offset, as in the CLA-140 extracts; a game tipping before 08:00 UTC in daylight time would land on the wrong day (none exist in this sample).
- **Reference lines.** Paths and counts refer to the repository as read between 05:52 and 06:30 PT on 2026-12-27; other workers write to it continuously.

---

## 14. Reproduction

Everything is in `research/claude_architect/reports/CLA-230_scripts/`; `README.md` there lists each command as run, the walk-forward fit body, the scoring helpers and the traps met.

| To reproduce | Use |
|---|---|
| Stage outputs | README "Commands as run" with the `.jq` bodies pasted inline |
| Section 5 tables | `tests/fixture_*` in, `tests/expected_*` out |
| Section 7 | `shadow_nba03_20261227.jsonl` |
| Section 8 | `oof230_floor.jsonl`, `oof230_ceil.jsonl` (rows without `fold`); ceilings are scored after `y → 1 − y`, `p → 1 − p` |
| Section 9 | `CLA-140_scripts/legs140.jsonl` joined to `tgt230.jsonl` on `gid|id`; `CLA-140_scripts/feat140.jsonl` joined on `g|id` |
| Section 10 | `CLA-140_scripts/prot140.jsonl` joined through `pg140.jsonl` names on slate date + ticker key; `postmortem_nba03_20261225.jsonl` |
