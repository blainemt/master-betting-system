# CLA-263 — Implementation Prototype: By sport

Worker 4, 2026-12-27. Two sessions: 8:27–9:05 AM PT wrote the first draft; 9:07–9:45 AM PT re-ran its numbers, corrected it and added the pre-bet audit stage (§0.1 lists every change). Research, spec and prototype only. Nothing here was wired, placed, committed or pushed. No SQLite file was opened. No RFQ was created. No production file was edited. Every output row carries `stake_usd: 0.00`.

## 0. Read this first

**What this brief is.** "By sport" is the sub-heading of §2 of `research/discovery/all_sport_booster_universe.md`: the table that counts booster legs per sport and per price threshold. CLA-173 and CLA-205 already tested whether sport improves leg probability (it does not). This brief turns the heading into a working module: one pass that labels every quoted leg by sport and class, applies the standing rules that differ by sport, rebuilds the "By sport" table for any slate, attaches an as-of sport × class reliability table, and writes rows the parlay builder, the Dabble 16-leg builder and the pre-bet audit can read.

**Verdict.**

| Item | Verdict | Basis |
|---|---|---|
| Sport mapper, class labels and the by-sport rule filter (`kalshi_rec`, v2) | **Ready for a Bet Placer ticket as a pre-bet audit check**, once the Python tests pass in a runtime that allows Python | Reproduces the GB-145 "By sport" table to the last count; zero sport mismatches on 11,036 graded sides and 1,295 Dec 27 sides; v2 labels equal the first-draft labels on all 12,331 measured rows |
| Pre-bet audit stage (rule, scope, independence, sport mix, Dabble length) | **Same ticket.** It is a compliance check, not a hit-rate filter | Ran on all 568 graded Kalshi combo tickets (§9.1). It flags the same 39 Dec 26 legs CLA-205 counted by hand. Flagged standard YES props hit their ask as often as passed legs do |
| NO side of a `*PROT` series | **New rule reason `no_side_use_std_series`** | A first-half exit pays the YES side of a protected market, so the NO side loses the case a NO ceiling on the standard series wins. 159 of the 1,127 NBA booster sides in the reference table are this kind (§3.1). None was ever placed |
| Sport shift, sport × class shift, class shift, or min(mid, sport × class) as the leg probability | **Reject again. Keep the mid** | 14,459 walk-forward legs, 17 slates: every variant is level with or worse than the raw mid (§5) |
| Sport shift on never-scored legs (NFL and NCAAB ladders included) | **Reject** | 952 fresh legs, 174 games: sport minus pooled +0.00006 Brier (SE 0.00010) (§4) |
| Forcing a sport mix into the ticket (round-robin by sport) | **Reject** | Nine 8-leg slates: 91.7% leg hit rate against 94.4% for a sport-blind rank by mid (§6) |
| NHL player-prop NO premium | **Shadow, unchanged** | +2.4 pp on 1,093 walk-forward legs, but −0.8 pp on the 144 never-scored ones (§5.3) |
| NFL `*PROT` YES floors | **Weak shadow lead** | 73 placed legs hit 74.0% against an 87.5% ask, but they come from 7 games. Clustered by game the gap is −13.5 pp with an SE of 6.7 (z = −2.0), not the z = −3.8 the date-clustered SE of the first draft implied (§7.1) |
| Top-of-rank shortfall | **Shadow** | The 16 highest mids per slate hit 95.0% against a 96.5% mean mid (240 legs) (§6) |
| Promote to production | **Nothing statistical.** The rule filter is a compliance check, not a model | |

**What was run.**

| Block | Legs | Dates or games | Source |
|---|---|---|---|
| Sport mapper against the GB-145 series table | 167 series | Dec 26 snapshot | `research/discovery/gb145_rfq_experiments/series_table.json` |
| Never-scored residual panel | 5,518 contracts, 11,036 priced sides, 952 in the booster band | 8 dates, 174 games | model-continuous rounds 544, 550, 551, 553, 554, 555 |
| Full walk-forward (tracked panel + residual + Dec 26) | 14,459 graded legs | 17 test slates, 672 games | `CLA-116_scripts/panel_trk.jsonl`, residual panel, `CLA-173_scripts/dec26.jsonl` |
| Selection tests | 72 legs (8-leg), 240 legs (16-leg) | 9 and 15 slates | same |
| Placed legs by sport × class | 6,285 legs | up to 27 dates | `CLA-173_scripts/wf_plc.jsonl`, `CLA-205_scripts/plc_dec26.jsonl` |
| Dabble league table | 962 legs | 39 dates | `CLA-111_scripts/wf_legs.jsonl` |
| Dec 27 shadow output (today, not yet played) | 853 eligible legs of 1,295 quoted | 12 NBA and 7 NHL games | `research/forward_tracker/log.jsonl`, last pre-game row per leg |
| Pre-bet audit replay (second session) | 568 graded combo tickets, 18,370 ticket-legs, 8,103 unique graded legs | 69 slate dates, Sep 23–Dec 26 | `data/real_kalshi_combos.jsonl`, last `leg_grades` row per ticket |
| Re-run of the first draft's numbers (second session) | all of the above | | stored outputs under `CLA-263_scripts/` |

**What was not run, and why.**

| Not run | Reason |
|---|---|
| The Python port and its tests | `python3` was refused in both sessions. Every number comes from inline `jq`. The Python file is a port of the executed `jq`, with a test file that asserts the `jq` outputs. It has never been executed. A desk check in the second session found and fixed five defects in it (§0.1) |
| Any slate after Dec 26 | Dec 27 games had not started. The Dec 27 file is an unscored shadow output |
| The full Kalshi universe for Dec 27 | Only the GB-145 snapshot of Dec 26 holds every series. The forward tracker logs four NBA prop series and NHL points, so the Dec 27 table is a subset (§3.2) |
| `*PROT` quotes | The tracker and the quote-log slices do not carry protected series. Protected floors are measured on placed legs only |
| MLB | Off-season. The mapper and tests cover `KXMLB*`; there are no legs |
| NCAAF on quotes | No NCAAF contract is in the tracker or the residual slices; 51 placed legs only |

### 0.1 What the second session checked and changed

**Reproduced exactly [M]:** the Stage A output on the 17 fixture legs and on the 1,295 Dec 27 legs; all 853 stored shadow rows from the saved Stage D program; the stored Dec 26 post-mortem (Stage E) and Dec 27 plan (Stage F); the §5.1 Brier row and paired differences on 14,459 legs; the 952-leg result of §4; the placed `*PROT` counts for NBA (542 of 639) and NFL (54 of 73) with their price bands. Not re-run: Stage C itself (the 90-second walk-forward fit), the §6 selection tests, §3.3 and §7.3. Their stored outputs were read, not rebuilt.

**Corrected:**

| # | First draft | Now | Effect on numbers |
|---|---|---|---|
| 1 | The class rule was a substring test. It called `KXNFL1HTD` (first-half touchdown scorer) and `KXNHLFIRSTGOAL` (first goal scorer) game lines, so a YES on either passed the rule filter without a `*PROT` twin. It called `KXNFLOT` a player prop | Class comes from an allow-list of team and game series. Any series not on the list is a player market, so an unknown series fails closed on its YES side | None on measured rows: those series are in no graded panel. 18 NHL first-goal NO sides in the reference table move from game line to NO ceiling |
| 2 | The NO side of a `*PROT` series was `ok` | `no_side_use_std_series` | 159 NBA and 17 NFL reference sides lose `ok` (§3.1). Dec 27 output unchanged: the tracker logs no protected series |
| 3 | Season futures (`KXNCAAF`, `KXNCAAFFINALIST`, `KXNCAAFSF`) were labelled as NCAAF player legs | `not_single_game` when the ticker has no game date; the three series are also on the YES-only list | None on measured rows |
| 4 | Stage B counted NO sides on YES-only events, which the reference definition excludes | Excluded | None on Dec 27 |
| 5 | §2.2 said the displayed-size test applied "when the source has a size". No code did it | Stage A reads an optional `sz`; under 5 is not eligible | None: no source here carries a size |
| 6 | NFL `*PROT` gap reported with a date-clustered SE of 3.59 pp on 4 dates | 7 games; SE by game 6.65 pp | z falls from −3.8 to −2.0 (§7.1) |
| 7 | The audit lines of §9 were a specification only | Stage G runs them; replayed on 568 graded tickets (§9.1) | New |
| 8 | Python port: `KeyError` on a leg with no slate date (hit by its own haircut test); no `g` → `gid` rename; no `by_class`, `by_krec` or games count; post-mortem and plan outputs did not follow the documented schemas; training rows were assembled in a different order from the `jq` | Fixed, and ported to the v2 rules and Stage G. Still not executed | None |

**Labels.** [M] measured here; [C] computed from measured values; [V] read from another report. "Gap" is hit rate minus stated probability in percentage points (pp). "Mid" is (ask + bid) / 2 on the leg's own side. "Booster band" is ask 0.80–0.98 with a bid-ask width of 5¢ or less. Standard errors are clustered by slate date unless a table says "by game".

## 1. Bottom line

1. **The mapper reproduces the reference table exactly.** NBA 1,127 / 892 / 634 / 324 at 80 / 85 / 90 / 95%+, NHL 429 / 354 / 267 / 162, NFL 253 / 199 / 144 / 76, NCAAF 65 / 49 / 31 / 17; `*PROT` YES 76 (31 at 90%+) for NBA and 21 (6) for NFL [M].
2. **Sport still adds nothing to the price.** On 14,459 walk-forward legs the Brier score is 0.09625 for the raw mid, 0.09627 with a pooled shift, 0.09627 with a sport shift and 0.09630 with a sport × class shift. Sport minus pooled is 0.00000 (SE 0.00003) [M].
3. **The same holds on legs nobody had scored.** 952 fresh legs across NBA, NHL, NFL and NCAAB: mid 0.05785, sport shift 0.05790. All four sports are within 1.5 pp of their mid; none is two standard errors away [M].
4. **A class shift is worse than no shift.** Class minus pooled is +0.00011 (SE 0.00005) [M].
5. **A sport quota costs hit rate.** Picking eight 90%+ legs, one per game, by mid: 68 of 72 hit. Picking them round-robin across sports: 66 of 72 [M].
6. **What differs by sport is structure, not calibration.** NHL has no protected series, so NHL can only supply NO ceilings and game lines to a Kalshi parlay. NCAAB is barred from Kalshi parlays. Four NBA series are YES-only. The prototype encodes these as one field, `kalshi_rec`.
7. **Depth for the switch-player rule is large in NBA and thin in NHL.** Dec 27: 103 NBA players have a NO ceiling with a mid of 90%+; 24 NHL players do. Dropping to the next tighter rung of the same player costs 11.6 pp of mid on average in NBA [M].
8. **Protected floors missed more in NFL than in NBA, on thin evidence.** NBA `*PROT` YES: 84.8% hit against an 89.3% ask (639 legs, 7 dates). NFL: 74.0% against 87.5% (73 legs), but from 7 games; clustered by game the NFL gap is two standard errors from zero [M].
9. **The YES-prop shortfall of Dec 21–26 is a date effect, not a protected-series effect.** On the same 5 dates, placed NBA `*PROT` YES legs ran 4.2 pp under their ask (640 legs) and placed standard YES props ran 6.4 pp under (146 legs). On the other 25 dates standard YES props ran 0.8 pp over (1,152 legs) [M].
10. **The rule filter is compliance, not edge.** Across all graded tickets, the standard YES props it flags hit 88.6% against an 88.8% ask (1,394 legs in the band); legs it passes hit 88.3% against 88.9% (4,627 legs) [M].
11. **Placed tickets stack games heavily.** Since Dec 21 the average graded ticket held 44.8 legs from 8.8 games. Three of 133 tickets had one leg per game. GB-145 measured same-game legs at 92–96% of face value [M, V].
12. **Of 1,127 NBA booster sides in the reference table, 857 pass the rule filter.** 159 are NO sides on protected series and 111 are standard YES props [M].
13. **Nothing here supports a stake change.**

## 2. The prototype

### 2.1 Files

All under `research/claude_architect/reports/CLA-263_scripts/`.

| File | What it is | Ran? |
|---|---|---|
| `stage_a_normalise.jq` | Leg → sport, series, class, game key, player key, rung, band, tier, eligibility, `kalshi_rec` (v2; the first draft's program is kept as `stage_a_normalise_v1.jq`) | Yes |
| `stage_b_universe.jq` | The "By sport" table for a slate (v2; first draft kept as `stage_b_universe_v1.jq`) | Yes |
| `stage_g_prebet_audit.jq` | Ticket → rule, scope, independence, sport-mix and Dabble-length lines with a verdict | Yes |
| `tickets_graded.jsonl`, `audit_tickets_graded.jsonl` | 568 graded Kalshi combo tickets and their Stage G rows | Output |
| `tests/fixture_rule_cases_in.jsonl`, `tests/fixture_rule_cases_expected.jsonl` | 22 legs for the v2 rule cases and the Stage A rows `jq` produced | Yes |
| `tests/fixture_tickets_in.jsonl`, `tests/fixture_tickets_expected.jsonl` | 7 tickets (4 Kalshi, 3 Dabble) and the Stage G rows `jq` produced | Yes |
| `tests/fixture_universe_expected.json` | Stage B on the 37 fixture rows | Yes |
| `stage_c_asof_table.jq` | As-of pooled, sport, class and sport × class shifts and cell statistics; walk-forward predictions | Yes |
| `stage_d_shadow.jq` | Shadow leg rows (`cla263.by_sport_leg.v1`) | Yes |
| `stage_e_postmortem.jq` | Graded slate → by-sport and by-cell post-mortem | Yes |
| `stage_f_slate_plan.jq` | Zero-dollar ticket plans from the shadow rows | Yes |
| `by_sport_engine.py` | Python port of stages A–G with a CLI (`shadow` and `audit` commands) | **No** |
| `test_by_sport_engine.py` | `unittest` cases against the `jq` outputs: fixtures, then parity on the real extracts (1,295 Dec 27 legs, 11,036 residual sides, the as-of table, 853 shadow rows, the Dec 26 post-mortem, the Dec 27 plan, 568 audited tickets) | **No** |
| `tests/fixture_legs_in.jsonl`, `tests/fixture_stage_a_expected.jsonl` | 17 hand-built legs and the Stage A output `jq` produced for them | Yes |
| `resid_panel.jsonl` | 11,036 normalised residual sides | Output |
| `wf_c_all.jsonl`, `wf_c_full.jsonl` | Walk-forward predictions and as-of tables | Output |
| `sport_class_table_2026-12-27.json` | The table in force for Dec 27 | Output |
| `universe_by_sport_2026-12-27.jsonl` | Stage B for Dec 27 | Output |
| `shadow_by_sport_2026-12-27.jsonl` | 853 shadow rows for Dec 27 | Output |
| `slate_plan_2026-12-27.json` | Two zero-dollar plans | Output |
| `postmortem_by_sport_2026-12-26.json` | Stage E on Dec 26 | Output |
| `README.md` | Programs, run order, golden values | |

### 2.2 Feature definitions

| Field | Exact definition |
|---|---|
| `series` | Ticker text before the first hyphen |
| `sport` | By series prefix: `KXNBA` → nba, `KXNHL` → nhl, `KXNFL` → nfl, `KXNCAAF` → ncaaf, `KXNCAAMB` → ncaab, `KXMLB` → mlb. Anything else (soccer, tennis, UFC, darts, cricket, international and women's basketball, non-sports) is dropped before any table |
| `leg_class` | `prot_floor_yes`: series contains `PROT` and side is yes. `game_line`: the series with its sport prefix removed is on the allow-list: an optional period token (1H, 2H, 1Q–4Q, 1P–3P, F5) followed by GAME, SPREAD, TOTAL, TEAMTOTAL, TOTALPRECISE or WINMARGIN; or a bare period token; or RACE, OT, FIRSTTDTEAM. `prop_no_ceiling`: any other series, side no. `std_prop_yes`: the rest. Tested in that order. A series not on the allow-list is a player market, so a new series fails closed |
| `game_key`, `player_key`, `rung` | Second ticker segment; third segment when the ticker has four, or has three and the class is a player class; the last segment when it is a number |
| `mid`, `width` | (ask + bid) / 2; ask − bid |
| `band` | By ask: 80–85, 85–90, 90–95, 95–98 |
| `tier` | 0.90 at mid ≥ 0.90; 0.85 at 0.85 ≤ mid < 0.90; otherwise null |
| `booster_eligible` | 0.80 ≤ ask ≤ 0.98 and width ≤ 0.05, and displayed size `sz` ≥ 5 when the row carries `sz`. No source used here carries a size, so the size test never fired |
| `kalshi_rec` | First match of: `ncaab_rule` (sport is ncaab); `not_single_game` (the second ticker segment does not start with a game date such as `26DEC27`: season futures); `yes_only_event` (side no on `KXNBAGAME`, `KXNBA1H`, `KXNBA1Q`, `KXNBARACE`, `KXNCAAMB1H`, `KXNCAAF`, `KXNCAAFFINALIST`, `KXNCAAFSF`); `yes_prop_use_prot_twin` (class `std_prop_yes` and the series is one of the 18 NBA and NFL series that have a protected twin); `yes_prop_no_prot_series` (class `std_prop_yes` otherwise, which covers every NHL YES prop, first-goal and first-half touchdown scorers, and any unknown series); `no_side_use_std_series` (side no on a `*PROT` series); else `ok` |
| `kalshi_rec_ok` | `kalshi_rec` is `ok` |
| `dabble_sport_ok` | Sport is one of the six. NCAAB is allowed on Dabble slips |
| `d_pool`, `d_sport`, `d_cell` | δ solving Σ[y − σ(logit(mid) + δ)] = 0 over graded legs of earlier slates: all of them; the leg's sport; the leg's sport × class × side. Mids clipped to 0.005–0.995, eight Newton steps from 0 |
| `p_pool` | σ(logit(mid) + `d_pool`) |
| `p_sport` | σ(logit(mid) + `d_sport`) when the sport has 300+ earlier legs on 4+ dates; otherwise `p_pool` |
| `p_sport_class` | σ(logit(mid) + `d_pool` + w × (`d_cell` − `d_pool`)), w = n / (n + 2,000), when the cell has 100+ legs on 4+ dates; otherwise `p_pool` |
| `p_class` | For `prot_floor_yes` in NBA: σ(logit(ask) − 0.4155), the haircut CLA-205 fitted on placed protected legs. The mid for every other leg |
| `p_leg_shadow` | min(`p_mid`, `p_sport_class`, `p_class`). A sport or class term can lower a leg, never raise it |
| `cell_n`, `cell_dates`, `cell_hit`, `cell_mid`, `cell_gap`, `cell_se`, `cell_z` | Statistics of the leg's sport × class × side cell on earlier slates; SE clustered by date |
| `evidence_grade` | A: 1,000+ legs on 10+ dates. B: 300+ on 7+. C: 100+ on 4+. Otherwise `none` |
| `sport_cell_warn` | Grade A or B and `cell_z` ≤ −2 |
| `nhl_no_prop_flag` | NHL, side no, series `KXNHLPTS`, booster-eligible, width ≤ 0.04 (CLA-173's arm B, with the band check CLA-205 found missing) |
| `prot_tier90_ok` | `prot_floor_yes`, ask ≥ 0.95, width ≤ 0.04 |
| `rank_key` | Always `mid`. The builders keep ranking by mid |

### 2.3 Pseudocode

```
normalise(leg):                                   # Stage A
    series = leg.ticker.split("-")[0]
    sport  = prefix_map(series);  if sport is None: return None      # never soccer, tennis, UFC, ...
    cls    = prot_floor_yes if "PROT" in series and side == yes
             else game_line if strip_prefix(series) on LINE_ALLOW_LIST
             else prop_no_ceiling if side == no else std_prop_yes     # unknown series = player market
    mid, width = (ask + bid) / 2, ask - bid
    eligible   = 0.80 <= ask <= 0.98 and width <= 0.05 and (size is None or size >= 5)
    rec = ncaab_rule             if sport == ncaab
          not_single_game        if game_key has no date
          yes_only_event         if side == no and series in YES_ONLY
          yes_prop_use_prot_twin if cls == std_prop_yes and series in PROT_TWIN
          yes_prop_no_prot_series if cls == std_prop_yes
          no_side_use_std_series if cls == prop_no_ceiling and "PROT" in series
          else ok
    return leg + {series, sport, cls, game_key, player_key, rung, mid, width, band, tier, eligible, rec}

prebet_audit(ticket):                             # Stage G, prices not needed
    L = label each leg (Kalshi: as above; Dabble: league in the six sports, Kalshi rules not applied)
    RULE         FAIL if any Kalshi leg has rec != ok; list them by reason
    SCOPE        FAIL if any leg is outside the six sports
    INDEPENDENCE WARN if any game holds more than one leg; report games, extra same-game legs
    SPORT MIX    legs by sport and class (information)
    DABBLE       FAIL unless the slip has exactly 16 legs
    verdict = FAIL if RULE, SCOPE or DABBLE fails, else WARN if INDEPENDENCE warns, else PASS

universe_table(legs_of_one_slate):                # Stage B
    booster side = eligible and rec != yes_only_event
    for sport: count booster sides at ask >= 0.80 / 0.85 / 0.90 / 0.95, YES and NO,
               *PROT YES at 80 / 90 / 95, games, rec-ok legs, games holding a rec-ok 90%+ leg,
               players with a NO ceiling at 90%+, players with a *PROT floor at 95%+

asof_table(graded_legs, slate_date):              # Stage C
    train = eligible graded legs with date < slate_date
    d_pool = fit_shift(train)
    for sport, for class|side, for sport|class|side: n, dates, fit_shift, hit, mid, gap, clustered se

shadow_row(leg, table):                           # Stage D
    p_pool, p_sport, p_sport_class as defined, with the fallbacks
    p_class = sigmoid(logit(ask) - 0.4155) if cls == prot_floor_yes and sport == nba else mid
    p_leg_shadow = min(mid, p_sport_class, p_class)
    stake_usd = 0.00

slate_plan(shadow_rows, n, per_game):             # Stage F
    pool = rows with kalshi_rec_ok and mid >= 0.90
    best per game by mid -> sort by mid -> first n     # sport-blind; one leg per game
production selection is unchanged: rank by mid, *PROT on every YES player prop, Protected Picks on,
switch player when a rung is at its exposure cap, Dabble slips exactly 16 legs.
```

### 2.4 Shadow-output schemas

Leg rows, one per eligible leg, `research/shadow/by_sport/by_sport_legs_<YYYY-MM-DD>.jsonl` (the directory does not exist yet; today's file sits in the scripts folder). A real row from Dec 27:

```json
{"schema":"cla263.by_sport_leg.v1","built_at_utc":"2026-12-27T16:45:00Z","quote_logged_at":"2026-12-27T07:11:10-08:00",
 "slate_date":"2026-12-27","ticker":"KXNBA3PT-26DEC27ATLSAS-ATLLDORT0-1","side":"yes","sport":"nba","series":"KXNBA3PT",
 "leg_class":"std_prop_yes","game_key":"26DEC27ATLSAS","game_id":"401910202","player_key":"ATLLDORT0","rung":1,
 "ask":0.86,"bid":0.84,"mid":0.85,"width":0.02,"band":"b85_90","tier":0.85,"lead_min":529,"booster_eligible":true,
 "kalshi_rec":"yes_prop_use_prot_twin","kalshi_rec_ok":false,"dabble_sport_ok":true,
 "p_mid":0.85,"p_pool":0.8516,"p_sport":0.8496,"p_sport_class":0.8509,"p_class":0.85,"p_leg_shadow":0.85,
 "d_pool":0.0128,"d_sport":-0.0034,"d_sport_class":0.0035,"fb_sport":false,"fb_cell":false,
 "cell_key":"nba|std_prop_yes|yes","cell_n":2932,"cell_dates":18,"cell_hit":0.8687,"cell_mid":0.8683,
 "cell_gap":0.0004,"cell_se":0.0071,"cell_z":0.06,"evidence_grade":"A","sport_cell_warn":false,
 "nhl_no_prop_flag":false,"prot_tier90_ok":false,"rank_key":"mid","stake_usd":0.00,"y":null,"graded_at_utc":null}
```

Who reads what:

| Reader | Fields | Use |
|---|---|---|
| Parlay builder | `kalshi_rec_ok`, `kalshi_rec`, `game_key`, `player_key`, `rung`, `mid`, `prot_tier90_ok` | Filter by rule; one leg per game for full multiplier credit; find another player when a rung is capped |
| Dabble 16-leg builder | `dabble_sport_ok`, `sport`, `p_mid`; the league table of §7.3 | Sport label and composition count only. The slip stays at exactly 16 legs |
| Pre-bet audit | `kalshi_rec`, `sport_cell_warn`, `cell_*`, `evidence_grade`, `p_leg_shadow`, `nhl_no_prop_flag` | The lines of §9 |
| Post-mortem | `y`, `graded_at_utc`, all of the above | Stage E |

Slate table (`cla263.by_sport_universe.v2`), one row per slate with a `sports` array: `sport, sides_quoted, d80, d85, d90, d95, yes80, no80, prot_yes80, prot_yes90, prot_yes95, games, krec80, krec90, games_krec90, players_no90, players_prot95, mean_mid90, by_class, by_krec`. Counts leave out NO sides on YES-only events; `players_no90` counts rec-ok NO ceilings only.

Audit row (`cla263.by_sport_prebet_audit.v1`), one per ticket. The row `jq` produced for the fixture ticket that breaks every rule, with the `fails` and `legs` arrays cut to their first element:

```json
{"schema":"cla263.by_sport_prebet_audit.v1","ticket":"FX-K-RULEFAIL","kind":"kalshi","slate_date":"2026-12-27","n_legs":8,
 "rule":{"status":"FAIL","n_fail":7,"by_reason":{"ncaab_rule":1,"no_side_use_std_series":1,"not_single_game":1,
   "yes_only_event":1,"yes_prop_no_prot_series":2,"yes_prop_use_prot_twin":1},
   "fails":[{"t":"KXNBAPTS-26DEC27BOSNYK-NYKJBRUNSON11-20","sd":"yes","krec":"yes_prop_use_prot_twin"}]},
 "scope":{"status":"PASS","n_dropped":0,"dropped":[]},
 "independence":{"status":"PASS","games":8,"games_multi":0,"max_legs_per_game":1,"same_game_extra_legs":0},
 "sport_mix":{"nba":{"legs":3,"by_class":{"game_line":1,"prop_no_ceiling":1,"std_prop_yes":1}},
   "ncaab":{"legs":1,"by_class":{"game_line":1}},"ncaaf":{"legs":1,"by_class":{"std_prop_yes":1}},
   "nfl":{"legs":1,"by_class":{"std_prop_yes":1}},"nhl":{"legs":2,"by_class":{"game_line":1,"std_prop_yes":1}}},
 "dabble_len":"NA","verdict":"FAIL","stake_usd":0.00,
 "legs":[{"t":"KXNBAPTS-26DEC27BOSNYK-NYKJBRUNSON11-20","sd":"yes","sp":"nba","cls":"std_prop_yes",
   "krec":"yes_prop_use_prot_twin","gk":"26DEC27BOSNYK","a":0.93,"o":null}],
 "result":null,"complete":null}
```

Input per ticket: `{ticket, kind: "kalshi" | "dabble", d, legs}`. A Kalshi leg is `{t, sd}` with optional `a`; a Dabble leg is `{league, event}`. `o`, `result` and `complete` are null before the games and are filled by the post-mortem.

As-of table (`cla263.sport_class_table.v1`): `asof, n_train, dates_train, d_pool, sport{n, D, shift}, cls{n, D, shift}, cell{n, D, G, hit, mid, ask, gap, se, z, shift, shrunk_w, grade}`.

Post-mortem (`cla263.by_sport_postmortem.v1`) and plan (`cla263.by_sport_slate_plan.v1`) are shown in §8 and §3.4.

### 2.5 Unit-test examples

Seventeen hand-built legs went through Stage A in `jq`; the output is the expected file the Python tests assert against [M]:

| Ticker, side, ask / bid | sport | class | `kalshi_rec` | eligible |
|---|---|---|---|---|
| `KXNBAPTSPROT-…-NYKJBRUNSON11-20` yes 0.96 / 0.93 | nba | `prot_floor_yes` | ok | yes |
| `KXNBAPTS-…-NYKJBRUNSON11-20` yes 0.93 / 0.91 | nba | `std_prop_yes` | `yes_prop_use_prot_twin` | yes |
| `KXNBAREB-…-BOSDWHITE9-8` no 0.95 / 0.93 | nba | `prop_no_ceiling` | ok | yes |
| `KXNBAGAME-…-BOS` no 0.85 / 0.83 | nba | `game_line` | `yes_only_event` | yes |
| `KXNBAGAME-…-BOS` yes 0.84 / 0.82 | nba | `game_line` | ok | yes |
| `KXNHLPTS-…-TORAMATTHEWS34-3` no 0.92 / 0.90 | nhl | `prop_no_ceiling` | ok | yes |
| `KXNHLPTS-…-TORAMATTHEWS34-1` yes 0.82 / 0.80 | nhl | `std_prop_yes` | `yes_prop_no_prot_series` | yes |
| `KXNHLTOTAL-…-10` no 0.97 / 0.95 | nhl | `game_line` | ok | yes |
| `KXNFLSPREAD-…-DAL14` no 0.94 / 0.92 | nfl | `game_line` | ok | yes |
| `KXNFLRECPROT-…-DALCLAMB88-3` yes 0.95 / 0.92 | nfl | `prot_floor_yes` | ok | yes |
| `KXNCAAFTOTAL-…-63` no 0.97 / 0.94 | ncaaf | `game_line` | ok | yes |
| `KXNCAAMBSPREAD-…-DUKE12` no 0.90 / 0.88 | ncaab | `game_line` | `ncaab_rule` | yes |
| `KXMLBTOTAL-27APR01NYYBOS-12` no 0.95 / 0.93 | mlb | `game_line` | ok | yes |
| `KXNBAPTS-…-BOSJTATUM0-45` no 0.99 / 0.97 | nba | `prop_no_ceiling` | ok | no (ask above 0.98) |
| `KXNBA3PT-…-BOSJTATUM0-6` no 0.90 / 0.82 | nba | `prop_no_ceiling` | ok | no (8¢ wide) |
| `KXNCAAWBGAME-…-UCONN` yes 0.90 / 0.88 | dropped | | | |
| `KXEPLTOTAL-…-5` no 0.97 / 0.95 | dropped | | | |

Twenty-two more legs cover the v2 rule cases (second session); 17 are shown, the other five are the opposite sides and close variants [M]:

| Ticker, side, ask | sport | class | `kalshi_rec` | eligible |
|---|---|---|---|---|
| `KXNHLFIRSTGOAL-…-TORAMATTHEWS34` yes 0.12 | nhl | `std_prop_yes` | `yes_prop_no_prot_series` | no (price) |
| `KXNHLFIRSTGOAL-…-MTLJDOE99` no 0.98 | nhl | `prop_no_ceiling` | ok | yes |
| `KXNFL1HTD-…-DALCLAMB88` yes 0.85 | nfl | `std_prop_yes` | `yes_prop_no_prot_series` | yes |
| `KXNFLOT-26DEC27DALWAS` no 0.95 | nfl | `game_line` | ok | yes |
| `KXNFLFIRSTTDTEAM-…-DAL` yes 0.55 | nfl | `game_line` | ok | no (price) |
| `KXNFLTEAMFIRSTTD-…-DALCLAMB88` yes 0.30 | nfl | `std_prop_yes` | `yes_prop_no_prot_series` | no (price) |
| `KXNFL1HTEAMTOTAL-…-DAL3` yes 0.90 | nfl | `game_line` | ok | yes |
| `KXNBATOTALPRECISE-…-251` no 0.97 | nba | `game_line` | ok | yes |
| `KXNBARACE-…-BOS` no 0.90 | nba | `game_line` | `yes_only_event` | yes |
| `KXNHL1P-…-TIE` no 0.82 | nhl | `game_line` | ok | yes |
| `KXNCAAFSF-26-OSU` yes 0.85 | ncaaf | `std_prop_yes` | `not_single_game` | yes |
| `KXNCAAF-27-UGA` no 0.97 | ncaaf | `prop_no_ceiling` | `not_single_game` | yes |
| `KXNBAPTSPROT-…-NYKJBRUNSON11-35` no 0.90 | nba | `prop_no_ceiling` | `no_side_use_std_series` | yes |
| `KXNBAREB-…-BOSDWHITE9-8` no 0.95, size 3 | nba | `prop_no_ceiling` | ok | no (size) |
| `KXNBAREB-…-BOSDWHITE9-9` no 0.96, size 40 | nba | `prop_no_ceiling` | ok | yes |
| `KXMLBF5TOTAL-27APR01NYYBOS-7` no 0.93 | mlb | `game_line` | ok | yes |
| `KXMLBKS-…-NYYGCOLE45-4` yes 0.90 | mlb | `std_prop_yes` | `yes_prop_no_prot_series` | yes |

The MLB series names are guesses (no MLB market is listed in the off-season); the two rows show that an unlisted player series fails closed.

Seven fixture tickets through Stage G [M]:

| Ticket | Legs | RULE | SCOPE | INDEPENDENCE | DABBLE | Verdict |
|---|---|---|---|---|---|---|
| Kalshi, 8 clean legs in 8 games | 8 | PASS | PASS | PASS | n/a | PASS |
| Kalshi, one leg per rule reason | 8 | FAIL, 7 legs, 6 reasons | PASS | PASS | n/a | FAIL |
| Kalshi with a soccer leg and a women's college leg | 4 | PASS | FAIL, 2 dropped | PASS | n/a | FAIL |
| Kalshi, three legs from one game | 4 | PASS | PASS | WARN, 2 extra | n/a | WARN |
| Dabble, 16 legs, NCAAB included | 16 | PASS | PASS | PASS | PASS | PASS |
| Dabble, 15 legs | 15 | PASS | PASS | PASS | FAIL | FAIL |
| Dabble, 16 legs, one EPL leg, one repeated event | 16 | PASS | FAIL, 1 dropped | WARN | PASS | FAIL |

Numeric cases the test file asserts:

| Case | Expected | Source |
|---|---|---|
| `fit_shift` on mids 0.90, 0.92, 0.95, 0.85, 0.88, 0.97, 0.91, 0.83 with outcomes 1, 1, 1, 0, 1, 1, 0, 1 | −1.152514 | `jq` [M] |
| σ(logit(0.90) − 1.152514) | 0.739758 | `jq` [M] |
| Protected haircut at a 0.93 ask | 0.8976 | [C]; matches CLA-205 §12.3 |
| GB-145 roll-up, NBA | 1,127 / 892 / 634 / 324; `*PROT` YES 76 | [M] |
| NBA placed `*PROT` YES shift | −0.4155 on 639 legs | [M]; matches CLA-205 |
| Dec 27 shadow rows; rec-ok; `use_prot_twin` | 853; 571; 281 | [M] |
| Dec 26 post-mortem | 1,043 legs, 110 misses | [M] |
| Stake on every row | `0.00` | |
| Dabble slip length guard | Accepts 16 only | |

## 3. Stage B: the "By sport" table

### 3.1 Golden check against GB-145 [M]

Rolling the 167-series snapshot up with the prototype's sport mapper:

| Sport | D26 80%+ | 85%+ | 90%+ | 95%+ | D26 `*PROT` YES 80%+ (90%+) | All dates 80%+ / 90%+ | Reference table |
|---|---|---|---|---|---|---|---|
| NBA | 1,127 | 892 | 634 | 324 | 76 (31) | 1,208 / 683 | identical |
| NHL | 429 | 354 | 267 | 162 | 0 | 494 / 282 | identical |
| NFL | 253 | 199 | 144 | 76 | 21 (6) | 2,190 / 1,222 | identical |
| NCAAF | 65 | 49 | 31 | 17 | 0 | 153 / 83 | identical |
| NCAAB (men) | 0 | 0 | 0 | 0 | 0 | 44 / 29 | reference shows 58 / 39 for men and women together |
| MLB | no series listed | | | | | | |
| Dropped | soccer 292 / 156, non-sports 108 / 78, women's college basketball 14 / 10, darts 5 / 2, international basketball 5 / 2, cricket 1 / 0 | | | | | | |

The only difference from the reference is deliberate: the reference row "NCAAB/WCBB" mixes men and women; the six-sport scope keeps men only.

**The same Dec 26 sides split by rule reason (v2, second session) [M].** The reference counts every tight 80–98¢ side. The rule filter passes fewer:

| Sport | D26 sides at 80%+ | `ok` | NO side on a `*PROT` series | Standard YES prop | Of the `ok` sides: game lines / `*PROT` YES |
|---|---|---|---|---|---|
| NBA | 1,127 | 857 (76.0%) | 159 | 111 | 415 / 76 |
| NFL | 253 | 213 (84.2%) | 17 | 23 | 66 / 21 |
| NHL | 429 | 429 | 0 | 0 | 111 / 0 |
| NCAAF | 65 | 65 | 0 | 0 | 65 / 0 |

- Why the NO side of a protected series is not `ok`: CLA-102 §6.1 records that `*PROT` pays on a first-half exit [V]. The market is binary, so that payment is a loss for its NO side. The same rung on the standard series wins when the player leaves early short of the rung. For hit rate the standard-series NO is the better twin at every rung [C]. No NO leg on a protected series appears among 5,955 placed walk-forward legs or the 465 Dec 26 legs [M], so the rule is preventive.
- All 33 NHL YES sides at 80%+ are on game-line series, so NHL loses nothing to the YES-prop rule on this snapshot.
- Series whose class changed from the first draft: `KXNHLFIRSTGOAL` (18 NO sides, now NO ceilings), `KXNFLOT` (1 NO side, now a game line), `KXNFL1HTD` and `KXNFLFIRSTTDTEAM` (no tight sides). I read "player market" from the market count per game in the snapshot: `KXNFL1HTD` lists about 20 markets per game and `KXNHLFIRSTGOAL` 16, against 1 for `KXNFLOT` and 3 for `KXNFLFIRSTTDTEAM` [C]. The reference lists a first-goal leg by player name.

### 3.2 Dec 27 (tracker-logged series only) [M]

| Sport | Sides quoted | 80%+ | 85%+ | 90%+ | 95%+ | YES / NO at 80%+ | Games | Rec-ok at 80%+ / 90%+ | Games with a rec-ok 90%+ leg |
|---|---|---|---|---|---|---|---|---|---|
| NBA | 1,186 | 767 | 559 | 333 | 76 | 281 / 486 | 12 | 486 / 220 | 12 |
| NHL | 109 | 86 | 64 | 35 | 11 | 1 / 85 | 7 | 85 / 35 | 7 |

Quotes are the last pre-game tracker row per leg, latest at 8:13 AM PT, a median of about 8 hours before start. The tracker logs `KXNBAPTS`, `KXNBAREB`, `KXNBAAST`, `KXNBA3PT` and `KXNHLPTS` only. Game lines, protected series, NFL and NCAAF are missing from this table, not from Kalshi.

By rule: 281 NBA YES props are `yes_prop_use_prot_twin` and one NHL YES prop is `yes_prop_no_prot_series`. Neither kind may go on a Kalshi parlay as quoted. 571 legs are rec-ok, all of them NO ceilings.

### 3.3 Switch depth for the exposure-cap rule [M]

The rule is: when a safer ceiling rung is at its exposure cap, move to another player, not to a tighter rung. Dec 27 NO ceilings, by mid:

| | NBA | NHL |
|---|---|---|
| Eligible NO legs; player-markets; players | 486; 405; 123 | 85; 83; 83 |
| Player-markets whose safest rung has a mid of 90%+ (95%+) | 173 (32) | 24 (3) |
| Distinct players with a 90%+ NO ceiling | 103 | 24 |
| Such players per game: fewest / median / most | 4 / 9 / 12 | 2 / 5 / 6 |
| Player-markets with a second, tighter eligible rung | 78 | 2 |
| Mean mid of that tighter rung; mean drop | 82.2%; 11.6 pp | 79.3%; 16.0 pp |

The tighter rung of the same player is an 82% leg on average. Another player's safest rung at 90%+ exists in every game on the slate. The data agree with the rule. The sibling brief CLA-262 (booster counts) replays the swap itself; this table only supplies the per-sport depth.

### 3.4 Zero-dollar plans for Dec 27 [M]

Pool: rec-ok legs with a mid of 90%+: 198 legs in 18 games (NBA 174 legs, 12 games, 103 players; NHL 24 legs, 6 games, 24 players).

| Plan | Legs | Mean mid | All-hit probability from mids | Posted multiplier (product of 1 / ask) |
|---|---|---|---|---|
| Top 8 by mid, one per game | 8 NBA NO ceilings, all at a 98¢ ask | 96.9% | 78.0% | 1.175x |
| Top 8, round-robin across sports | 4 NBA, 4 NHL | 96.0% | 72.1% | 1.250x |

These are illustrations of the output, not recommendations: exposure caps, protected twins and RFQ quotes were not consulted, and §6 shows mids at the top of the rank have run about 1.5 pp high.

## 4. Walk-forward on never-scored legs

**Data.** Model-continuous rounds 544, 550, 551, 553, 554 and 555 each extracted contracts from the quote-time log that no earlier scoring had touched, took the last valid pre-game quote per contract, and settled them from box scores. The six files hold 5,518 contracts with no overlap. Each gives two priced sides (NO ask = 1 − YES bid). 952 sides fall in the booster band.

**Design.** For each test date, shifts are fitted on every band leg of earlier dates (tracked panel plus earlier residual legs), then applied to that date's residual legs. NFL never reaches 300 earlier legs, so its sport shift is the pooled shift throughout: that is the honest forecast for a sport with no history.

**By sport [M]** (SE by game):

| Sport | Legs | Games | Hit | Mean mid | Gap, pp (SE) | Brier: ask / mid / pooled / sport / sport × class | Sport − pooled (SE) |
|---|---|---|---|---|---|---|---|
| NBA | 530 | 50 | 96.23% | 94.73% | +1.49 (0.78) | 0.03592 / 0.03614 / 0.03611 / 0.03615 / 0.03613 | +0.00004 (0.00002) |
| NCAAB | 161 | 97 | 86.96% | 86.80% | +0.16 (3.05) | 0.10845 / 0.10811 / 0.10814 / 0.10806 / 0.10804 | −0.00008 (0.00024) |
| NFL | 117 | 9 | 89.74% | 88.67% | +1.07 (5.96) | 0.08669 / 0.08690 / 0.08694 / 0.08694 / 0.08694 | 0 (fallback) |
| NHL | 144 | 18 | 93.75% | 94.59% | −0.84 (2.44) | 0.05825 / 0.05793 / 0.05793 / 0.05827 / 0.05805 | +0.00033 (0.00058) |
| All | 952 | 174 | 93.49% | 92.62% | +0.86 (1.03) | 0.05780 / 0.05785 / 0.05784 / 0.05790 / 0.05785 | +0.00006 (0.00010) |
| Rec-ok only | 704 | 77 | 94.46% | 93.74% | +0.72 (1.18) | 0.05032 / 0.05040 / 0.05039 / 0.05047 / 0.05043 | +0.00008 (0.00012) |
| Ask 90¢+ | 769 | 112 | 96.23% | 94.78% | +1.45 (0.75) | 0.03631 / 0.03651 / 0.03648 / 0.03657 / 0.03651 | +0.00009 (0.00011) |

**By cell [M]:**

| Cell | Legs | Games | Hit | Mean mid | Gap, pp (SE) |
|---|---|---|---|---|---|
| NBA prop NO ceiling | 443 | 50 | 95.94% | 94.80% | +1.13 (0.80) |
| NBA standard YES prop | 87 | 36 | 97.70% | 94.36% | +3.34 (1.67) |
| NHL prop NO ceiling | 144 | 18 | 93.75% | 94.59% | −0.84 (2.44) |
| NFL game line NO | 85 | 8 | 91.76% | 89.02% | +2.75 (4.89) |
| NFL game line YES | 32 | 8 | 84.38% | 87.75% | −3.37 (9.49) |
| NCAAB game line NO | 128 | 86 | 84.38% | 87.21% | −2.84 (3.72) |
| NCAAB game line YES | 33 | 23 | 96.97% | 85.18% | +11.79 (3.06) |

Reading. The NHL shift, the only sport shift far from zero (+0.20 logit by Dec 27), made the never-scored NHL legs worse. The first real-ask NFL ladders (9 games) sit on their mid within a standard error of 6 pp, which says nothing either way. The NCAAB YES cell is 33 legs.

## 5. Full walk-forward

Tracked panel (Dec 8–25), the residual panel and the Dec 26 tracker slice together: 14,459 graded band legs on 17 test slates. Dec 26 gives 1,043 legs, the same count CLA-205 reports for its Dec 26 union.

### 5.1 Probability variants [M]

| Set | Legs | Dates | Hit | Mean mid | Gap, pp (SE) | Brier: ask / mid / pooled / sport / class / sport × class / min |
|---|---|---|---|---|---|---|
| All | 14,459 | 17 | 88.82% | 88.72% | +0.10 (0.21) | 0.09635 / 0.09625 / 0.09627 / 0.09627 / 0.09637 / 0.09630 / 0.09628 |
| Rec-ok | 6,450 | 16 | 89.12% | 88.68% | +0.44 (0.50) | 0.09406 / 0.09406 / 0.09407 / 0.09405 / 0.09409 / 0.09406 / 0.09410 |
| Mid 90%+ | 6,608 | 16 | 93.84% | 93.55% | +0.30 (0.17) | 0.05743 / 0.05734 / 0.05734 / 0.05733 / 0.05738 / 0.05736 / 0.05735 |
| Rec-ok, mid 90%+ | 2,899 | 15 | 94.14% | 93.58% | +0.55 (0.53) | 0.05509 / 0.05508 / 0.05507 / 0.05504 / 0.05508 / 0.05507 / 0.05509 |

Paired differences on all legs (date-clustered): sport − pooled 0.00000 (SE 0.00003); sport × class − pooled +0.00003 (0.00003); class − pooled +0.00011 (0.00005); sport − mid +0.00002 (0.00003); sport × class − mid +0.00004 (0.00003); min − mid +0.00002 (0.00001).

The one subset where the sport shift is ahead is the rec-ok 90%+ pool: sport − mid −0.00004 (SE 0.00002). That is 0.07% of the Brier score, and all of it comes from the NHL NO cell, which fails on the fresh NHL legs of §4.

### 5.2 Reliability by sport and mid band [M]

| Sport | 80–85% | 85–90% | 90–95% | 95–98% |
|---|---|---|---|---|
| NBA: legs; hit vs mid; gap (SE) | 2,327; 80.2 vs 81.9; −1.6 (1.1) | 2,233; 88.5 vs 87.4; +1.0 (0.6) | 2,149; 92.4 vs 92.2; +0.1 (0.6) | 975; 96.2 vs 96.1; +0.1 (0.4) |
| NCAAB | 1,196; 81.4 vs 81.8; −0.4 (1.0) | 1,387; 87.1 vs 87.4; −0.3 (0.9) | 1,867; 91.9 vs 92.2; −0.3 (0.6) | 1,113; 97.3 vs 96.3; +1.0 (0.5) |
| NHL | 313; 86.3 vs 81.9; +4.4 (1.9) | 332; 89.5 vs 87.5; +2.0 (1.4) | 345; 94.2 vs 92.2; +2.0 (1.5) | 105; 95.2 vs 95.9; −0.6 (1.2) |
| NFL | 39; 82.1 vs 82.3 | 24; 79.2 vs 87.5 | 34; 100 vs 92.4 | 20; 100 vs 96.2 |

### 5.3 By sport and by cell [M]

| Sport or cell | Legs | Dates | Games | Hit | Mean mid | Gap, pp (SE) | Sport − pooled (SE) |
|---|---|---|---|---|---|---|---|
| NBA | 7,684 | 13 | 98 | 88.04% | 88.18% | −0.14 (0.51) | +0.00003 (0.00004) |
| NCAAB | 5,563 | 14 | 489 | 89.54% | 89.58% | −0.04 (0.48) | +0.00003 (0.00002) |
| NHL | 1,095 | 10 | 76 | 90.59% | 88.20% | +2.39 (1.10) | −0.00031 (0.00032) |
| NFL | 117 | 5 | 9 | 89.74% | 88.67% | +1.07 (5.59) | 0 (fallback) |
| NBA prop NO ceiling | 5,240 | 13 | 98 | 88.80% | 88.77% | +0.03 (0.59) | |
| NBA standard YES prop | 2,444 | 13 | 98 | 86.42% | 86.92% | −0.50 (0.56) | |
| NCAAB game line NO | 3,529 | 14 | 475 | 89.88% | 90.04% | −0.16 (0.96) | |
| NCAAB game line YES | 2,034 | 14 | 462 | 88.94% | 88.78% | +0.16 (0.99) | |
| NHL prop NO ceiling | 1,093 | 10 | 76 | 90.58% | 88.21% | +2.36 (1.08) | |

NHL NO is the only cell away from its mid: +2.36 pp (z = 2.2) on the walk-forward set, −0.84 pp (SE 2.44) on the 144 legs of §4 that no one had scored. That is the pattern CLA-205 found on Dec 26 (tracker rungs up, deeper rungs down). It stays in shadow.

### 5.4 The table in force for Dec 27 [M]

18,845 training legs on 22 dates. Pooled shift +0.0128. Sport shifts: NBA −0.0034, NCAAB −0.0071, NHL +0.1976, NFL +0.1147 (117 legs, so the pooled shift is used).

| Cell | Legs | Dates | Games | Hit | Mean mid | Gap, pp (SE) | z | Grade |
|---|---|---|---|---|---|---|---|---|
| NBA prop NO ceiling | 6,266 | 18 | 116 | 88.62% | 88.69% | −0.07 (0.50) | −0.14 | A |
| NBA standard YES prop | 2,932 | 18 | 116 | 86.87% | 86.83% | +0.04 (0.71) | 0.06 | A |
| NCAAB game line NO | 5,103 | 19 | 672 | 89.95% | 89.83% | +0.12 (0.69) | 0.17 | A |
| NCAAB game line YES | 2,824 | 19 | 658 | 88.28% | 88.68% | −0.40 (0.89) | −0.45 | A |
| NHL prop NO ceiling | 1,598 | 15 | 114 | 89.80% | 87.94% | +1.86 (0.90) | 2.08 | A |
| NFL game line NO | 85 | 5 | 8 | 91.76% | 89.02% | +2.75 (4.37) | 0.63 | none |
| NFL game line YES | 32 | 4 | 8 | 84.38% | 87.75% | −3.37 (9.66) | −0.35 | none |

No cell triggers `sport_cell_warn`. On Dec 27, `p_leg_shadow` sits below the mid on 494 of 853 rows, by 0.0001 on average. The field is inert, which is the correct reading of this table.

## 6. Selection: does a sport-aware rank or a sport mix help?

Pools are rebuilt per slate from the walk-forward legs.

**Kalshi-style 8 legs** (rec-ok, mid 90%+, best leg per game, nine slates with 8+ games) [M]:

| Rank rule | Legs | Hit | Mean mid | All 8 hit | 7+ hit | Sports picked |
|---|---|---|---|---|---|---|
| Mid | 72 | 94.44% | 96.80% | 5 of 9 | 9 of 9 | NBA 59, NHL 11, NFL 2 |
| Sport × class shift | 72 | 94.44% | 96.80% | 5 of 9 | 9 of 9 | same picks |
| Sport shift | 72 | 94.44% | 96.76% | 5 of 9 | 9 of 9 | NBA 53, NHL 17, NFL 2 |
| min(mid, sport × class) | 72 | 94.44% | 96.80% | 5 of 9 | 9 of 9 | same picks as mid |
| Round-robin across sports | 72 | 91.67% | 96.24% | 5 of 9 | 7 of 9 | NBA 36, NHL 33, NFL 3 |

**16-leg accuracy proxy** (six sports, mid 80%+, up to two legs per game, 15 slates). These are Kalshi legs standing in for a 16-leg slip; they are not Dabble legs [M]:

| Rank rule | Legs | Hit | Mean mid | All 16 hit | 15+ hit |
|---|---|---|---|---|---|
| Mid | 240 | 95.00% | 96.49% | 7 of 15 | 11 of 15 |
| Sport × class shift | 240 | 95.42% | 96.49% | 7 of 15 | 12 of 15 |
| Sport shift | 240 | 94.58% | 96.46% | 7 of 15 | 10 of 15 |
| min(mid, sport × class) | 240 | 95.42% | 96.49% | 7 of 15 | 12 of 15 |

Reading. The rank rules differ by one or two legs out of 240; none is separable. The round-robin costs two hits in 72 and gives no gain in all-hit tickets: the NHL legs it pulls in hit 87.9% (33 legs). Independence comes from different games, and GB-145 found other games in the same sport are paid at 99–101% of face value [V], so a sport quota buys nothing.

Two cautions for the builders [C]. The top-ranked legs hit below their mids: −2.4 pp on the 8-leg picks (binomial SE 2.7) and −1.5 pp on the 16-leg picks (SE 1.4). Neither is significant. The all-hit rate implied by the mids was 77% for 8 legs and 60% for 16; the realised rates were 5 of 9 and 7 of 15.

## 7. By-sport evidence for each priority

### 7.1 Protected star floors and other placed classes [M]

Placed legs in the band, against the ask (no bid is stored), 6,285 legs:

| Sport | Class | Legs | Dates | Hit | Mean ask | Gap, pp (SE) |
|---|---|---|---|---|---|---|
| NBA | `*PROT` YES floor | 639 | 7 | 84.82% | 89.32% | −4.50 (0.56) |
| NFL | `*PROT` YES floor | 73 | 4 | 73.97% | 87.45% | −13.47 (3.59) |
| NBA | Prop NO ceiling | 1,846 | 21 | 90.20% | 89.95% | +0.24 (0.65) |
| NHL | Prop NO ceiling | 897 | 15 | 90.08% | 88.33% | +1.75 (1.10) |
| NFL | Prop NO ceiling | 395 | 9 | 87.59% | 88.98% | −1.39 (1.66) |
| NBA | Standard YES prop | 1,141 | 27 | 88.87% | 89.13% | −0.26 (0.77) |
| NFL | Standard YES prop | 81 | 9 | 82.72% | 85.84% | −3.12 (2.57) |
| NBA | Game line | 469 | 19 | 87.21% | 86.24% | +0.97 (2.31) |
| NHL | Game line | 139 | 16 | 85.61% | 86.90% | −1.29 (3.91) |
| NFL | Game line | 31 | 7 | 83.87% | 87.35% | −3.48 (10.88) |
| NCAAF | Game line | 51 | 4 | 86.27% | 90.06% | −3.78 (4.56) |
| NCAAB | Game line | 522 | 15 | 86.97% | 89.38% | −2.40 (0.98) |

- NBA protected floors reproduce CLA-205: 639 legs, shift −0.4155; 90–95¢ asks hit 85.1% (242 legs), 95–98¢ hit 96.6% (89).
- NFL protected floors are worse: 54 of 73. The 49 legs at 80–90¢ hit 67.3% against an 84.5% ask; the 16 at 90–95¢ hit 81.3%; the 8 at 95–98¢ all hit.
- **The NFL sample is 7 games, and the SE in the table above understates the uncertainty (second session) [M].** Clustered by game the gap is −13.47 pp with an SE of 6.65 pp (z = −2.0, six degrees of freedom). Five of the seven games were under their ask:

| Game | Date | Legs | Hit | Mean ask |
|---|---|---|---|---|
| NE@KC | Dec 21 | 13 | 8 | 87.8% |
| HOU@PHI | Dec 24 | 2 | 1 | 81.5% |
| BUF@DEN | Dec 25 | 9 | 9 | 87.7% |
| GB@CHI | Dec 25 | 7 | 3 | 86.4% |
| LAR@SEA | Dec 25 | 8 | 7 | 87.0% |
| CIN@IND | Dec 26 | 11 | 7 | 89.7% |
| WAS@MIN | Dec 26 | 23 | 19 | 87.0% |

  By stat: receiving yards 17 of 27 (63.0%), receptions 21 of 24 (87.5%), passing yards 9 of 13, rushing yards 6 of 6, passing touchdowns 1 of 3. The shortfall sits in the yardage floors under 90¢. Receptions floors held their price. These are counts from 7 games, not estimates to act on.
- **Protected against standard YES props on the same dates (second session) [M].** Unique placed NBA legs in the band, against the ask:

| Set | Legs | Dates | Hit | Mean ask | Gap, pp (SE) |
|---|---|---|---|---|---|
| `*PROT` YES, the 7 dates that have protected legs | 650 | 7 | 85.08% | 89.33% | −4.25 (0.59) |
| Standard YES props, same 7 dates | 156 | 7 | 82.05% | 87.37% | −5.31 (1.25) |
| `*PROT` YES, Dec 21–26 | 640 | 5 | 85.16% | 89.36% | −4.20 (0.61) |
| Standard YES props, Dec 21–26 | 146 | 5 | 80.82% | 87.17% | −6.35 (0.73) |
| Standard YES props, the other 25 dates | 1,152 | 25 | 89.93% | 89.17% | +0.76 (0.58) |

  Both kinds of YES prop missed on Dec 21–26, and the protected twin missed by about 2 pp less. The −4.5 pp on protected floors is therefore mostly those five slates, not the protected series. This agrees with CLA-173 (−4.4 against −5.7 on six dates) [V]. A leg is counted once per date at its first in-band ask, which is why 650 differs from the 639 above. NFL on its 4 protected dates: `*PROT` 74 legs at −13.2 pp, standard YES 17 legs at −4.2 pp (SE 12.1).
- NHL has no protected series, so the rule "`*PROT` on every YES player prop" means **no NHL YES player prop is ever recommendable**. The prototype labels them `yes_prop_no_prot_series`.
- Placed NCAAB game lines ran 2.4 pp under their ask (z = −2.4) while tracked NCAAB lines sit on their mid (§5.3). An ask is about 1 pp above the mid, so roughly half of that gap is the half-spread. NCAAB stays off Kalshi parlays in any case.

### 7.2 Right-tail ceilings, tail totals and spreads

- NO ceilings are on their price in NBA (+0.03 pp at the mid on 5,240 legs; +0.24 pp at the ask on 1,846 placed) and slightly under in NFL (−1.39 pp at the ask, 395 placed). NHL is discussed in §5.3.
- Tail totals and alt spreads on real asks: only the 117 NFL legs of §4 (9 games) and CLA-205's Dec 26 ladders exist. They are too few to say anything by sport. The per-sport tail tables of CLA-084 to CLA-086 remain the reference [V].

### 7.3 Dabble 16-leg accuracy [M]

Walk-forward Dabble engine legs (CLA-111 file), all rows:

| League | Legs | Dates | Hit | Mean engine p | Gap, pp (SE) | Brier |
|---|---|---|---|---|---|---|
| NBA | 476 | 31 | 63.66% | 62.28% | +1.37 (3.43) | 0.2240 |
| NHL | 446 | 32 | 68.83% | 67.56% | +1.27 (2.77) | 0.2037 |
| NFL | 40 | 2 | 67.50% | 59.06% | +8.44 (7.31) | 0.2251 |
| All | 962 | 39 | 66.22% | 64.60% | +1.62 (2.29) | 0.2146 |
| Engine p 60%+ | 623 | 38 | 68.70% | 69.52% | −0.82 (2.58) | 0.2022 |

No league is distinguishable from its engine probability. CLA-173 tested a per-league shift walk-forward and it lost (Brier 0.2048 engine, 0.2052 pooled shift, 0.2064 league shift) [V]. The Dabble builder should read `sport` for composition reporting only. Slips stay at exactly 16 legs.

### 7.4 Combo multiplier efficiency

One leg per game is what earns full credit [V: GB-145, 99–101% for other games, 92–96% for the same game]. Stage B's `games_krec90` is therefore the number of full-credit slots a sport offers: 12 NBA and 7 NHL on Dec 27 by ask, 12 and 6 by mid. `players_no90` and `players_prot95` say how many alternatives each slot has.

## 8. Post-mortem example: Dec 26 [M]

Stage E on the 1,043 graded Dec 26 legs (89.45% hit, 110 misses; SE by game):

| Sport | Legs | Games | Share of legs | Share of misses | Hit | Mean mid | Gap, pp (SE) |
|---|---|---|---|---|---|---|---|
| NBA | 732 | 8 | 70.2% | 72.7% | 89.07% | 88.62% | +0.45 (1.08) |
| NHL | 267 | 11 | 25.6% | 21.8% | 91.01% | 90.46% | +0.55 (2.82) |
| NFL | 44 | 2 | 4.2% | 5.5% | 86.36% | 89.27% | −2.91 (14.34) |

| Cell | Legs | Share of legs | Share of misses | Gap, pp (SE) |
|---|---|---|---|---|
| NBA prop NO ceiling | 499 | 47.8% | 42.7% | +1.20 (1.39) |
| NBA standard YES prop | 233 | 22.3% | 30.0% | −1.14 (2.40) |
| NHL prop NO ceiling | 267 | 25.6% | 21.8% | +0.55 (2.82) |
| NFL game line NO | 34 | 3.3% | 3.6% | −1.24 (11.74) |
| NFL game line YES | 10 | 1.0% | 1.8% | −8.60 (24.32) |

The by-sport gaps equal CLA-205 §5.1 to the digit, which checks Stage E against an independent program. Sport shares of misses track shares of legs; the class split inside NBA is where the difference sits.

## 9. Pre-bet and post-mortem audit lines

**Pre-bet (read-only):**

1. `RULE` — count of ticket legs whose `kalshi_rec` is not `ok`, listed by reason. Any `ncaab_rule`, `yes_only_event` or `yes_prop_no_prot_series` leg is a FAIL. A `yes_prop_use_prot_twin` leg is a FAIL unless the ticket holds the protected twin instead. CLA-205 counted 39 standard-series YES prop legs on Dec 26 tickets [V]; this line would have listed them.
2. `SCOPE` — any leg the mapper drops (soccer, tennis, UFC, women's or international basketball) is a FAIL.
3. `INDEPENDENCE` — legs per `game_key`; more than one is a WARN with the GB-145 credit range.
4. `SPORT MIX` — legs, mean mid and product of mids per sport. Information only.
5. `CELL` — for each leg: `cell_key`, `cell_n`, `cell_gap`, `cell_z`, `evidence_grade`. `sport_cell_warn` prints as WARN. Cells graded `none` (all NFL and NCAAF today) print "no by-sport history; price only".
6. `PROT` — for each protected YES leg: ask, `p_class`, `prot_tier90_ok`. NFL protected floors under 95¢ get a WARN quoting §7.1.
7. `SWITCH` — when the builder reports a capped rung: the number of other players in that sport with a 90%+ NO ceiling (`players_no90`) and the mid lost by taking the tighter rung instead.
8. `DABBLE` — slip length must be 16; league counts; NCAAB allowed.

**Post-mortem (per slate and weekly):** the two tables of §8; the §7.1 table extended by the new placed legs; realised hit rate of the top 8 and top 16 by mid against their mean mid.

Stage G implements lines 1–4 and 8 and needs only the ticket's legs. Lines 5–7 read the shadow leg rows and the Stage B table, and are not yet joined into the audit row.

### 9.1 The audit replayed on every graded Kalshi combo ticket (second session) [M]

Input: the last `leg_grades` row per combo ticket in `data/real_kalshi_combos.jsonl`: 568 tickets on 69 slate dates (Sep 23–Dec 26), 18,370 ticket-legs. The audit uses tickers and sides only, so nothing from after placement enters a verdict. It applies today's standing rules to every date; the file does not say when each rule began, so a FAIL on an older ticket is "today's audit would have flagged it", not a finding that a rule in force was broken.

| Verdict | Tickets | Won | Mean legs | Mean extra same-game legs |
|---|---|---|---|---|
| FAIL | 377 | 4 | 32.9 | 22.1 |
| WARN (same-game legs only) | 127 | 5 | 39.1 | 31.0 |
| PASS | 64 | 0 | 15.5 | 0 |

Nine winners in 568 tickets cannot rank the verdicts. One ticket fails SCOPE. 475 tickets trip the INDEPENDENCE line.

**RULE line from Nov 10, the first date with a placed `*PROT` leg:** 434 tickets, 293 FAIL.

| Reason | Tickets | Ticket-legs |
|---|---|---|
| `yes_prop_use_prot_twin` | 230 | 2,448 |
| `ncaab_rule` | 120 | 1,278 |
| `yes_prop_no_prot_series` | 20 | 79 |
| `yes_only_event`, `no_side_use_std_series`, `not_single_game` | 0 | 0 |

Dec 21–26, the five most recent slates: 69 of 133 tickets FAIL (Dec 21: 13 of 31; Dec 22: 8 of 8; Dec 23: 19 of 29; Dec 25: 10 of 25; Dec 26: 19 of 40). On Dec 26 the line lists 138 ticket-legs, which are 39 unique standard-series YES props: the count CLA-205 made by hand [V]. That is an independent check of the labels.

**Do flagged legs hit worse? No.** Unique graded legs with an ask in the 80–98¢ band, against the ask, SE clustered by date:

| `kalshi_rec` | Legs | Dates | Hit | Mean ask | Gap, pp (SE) |
|---|---|---|---|---|---|
| `ok` | 4,627 | 32 | 88.33% | 88.90% | −0.57 (0.56) |
| `yes_prop_use_prot_twin` | 1,394 | 35 | 88.59% | 88.77% | −0.17 (0.75) |
| `ncaab_rule` | 521 | 15 | 86.95% | 89.40% | −2.45 (1.02) |
| `yes_prop_no_prot_series` | 2 | 2 | 2 of 2 | | |

Standard YES props hit their ask as well as rule-passing legs. The filter enforces the standing rule; it should not be sold as a hit-rate gain. The one place the data lean toward the rule is the same-date table of §7.1, where the protected twin missed by about 2 pp less. NCAAB legs ran 2.5 pp under their ask, the same sample as §7.1.

**INDEPENDENCE line, Dec 21–26:** 133 tickets averaged 44.8 legs from 8.8 games, so 36.0 legs per ticket shared a game with another leg. The median ticket's most-used game held 10 legs. Three tickets had one leg per game. GB-145 measured same-game additions at 92–96% of face value and found two that lowered the best quote [V]. The audit reports the count; whether a deliberate ladder ticket should stack one game this way is a builder decision this report does not test.

## 10. Promotion criteria (registered here)

Counting starts with the first slate logged to `research/shadow/by_sport/`. Dec 27 is the first candidate. Promotion always means a ticket for Bet Placer with the evidence attached.

| Arm | Promote when all hold | Stop when |
|---|---|---|
| R. Rule filter and audit lines 1–4, 8 (Stage G) | `test_by_sport_engine.py` passes in a Python runtime, including the 568-ticket parity test; on 3 new slates the audit's rule counts equal a manual count on the placed tickets (Dec 26 already agrees: 39 legs); the owner confirms that a NO on a `*PROT` series should fail and that first-goal and first-half touchdown scorers count as player props | A rule changes; then update the mapper and the fixtures first |
| S1. `p_sport_class` as a builder input | 30+ new slates, 10,000+ new graded legs; Brier below the mid by 0.00010 or more with date-clustered z ≤ −2.5; top-16 hit rate at least 0.5 pp above the mid rank | Difference ≥ 0 after 30 slates: remove the field, keep the table for audit. Today: +0.00004 (SE 0.00003) |
| S2. `sport_cell_warn` | 300+ flagged legs on 10+ dates hitting 2 pp or more under their mid with z ≤ −2 | No flagged legs in 30 slates, or flagged legs within 1 pp of their mid |
| S3. NHL prop NO premium | CLA-173 arm B and CLA-205's amendment, unchanged: a positive gap on tracker rungs and on deeper rungs separately | As registered there |
| S4. NFL `*PROT` YES floors | 300+ placed legs from 25+ games; gap to the ask ≤ −5 pp with game-clustered z ≤ −3 (today: −13.5 pp, z = −2.0, 7 games). Ticket: treat NFL protected yardage floors under 90¢ as 80% legs. The legs stay `*PROT` | Gap ≥ −2 pp on 300 legs |
| S5. Top-of-rank shortfall | 30+ slates; the top 16 by mid hit 1 pp or more under their mean mid with z ≤ −2.5. Ticket: the builders' all-hit forecast uses mid − 1.5 pp for top-ranked legs | Gap within 0.5 pp after 30 slates |
| S6. Sport round-robin | Rejected; not logged | |

Why these numbers [C]. The paired Brier SE is 0.00003 on 14,459 legs, so 10,000 new legs resolve a difference of 0.0001 at about z = 2.5. The NFL protected sample is 73 legs from 7 games with a game-clustered SE of 6.7 pp; that SE shrinks with the number of games, so 25 games bring it near 3.5 pp. If the gap stays near −13 pp that gives z near −3.8; if the true gap is nearer −5 pp it will not reach z = −3 and the arm stays in shadow. Treat S4 as a lead to watch, not one close to promotion. With the regular season ending, 300 NFL protected legs may not arrive before the playoffs end; the arm then carries over to next season.

## 11. Limits and traps

- **Python never ran, in either session.** `by_sport_engine.py` and its tests were written against executed `jq` and have not been executed. The second session's desk check found five defects in the first draft, one of which would have crashed its own test, so expect the first real run to find more. Treat that run as part of the work.
- **Two class decisions are inferred, not confirmed.** That `KXNFL1HTD` and `KXNHLFIRSTGOAL` are player markets comes from market counts per game. That a NO on a `*PROT` series loses on a first-half exit comes from CLA-102's description of the clause. Neither was checked against Kalshi's rulebook, which this runner cannot reach.
- **The audit replay applies today's rules to old tickets.** Rule start dates are not on disk.
- **The game-line allow-list is closed.** A new team-level series will be labelled a player market until it is added, which blocks its YES side. That is the intended failure direction. MLB series names are unknown until listings return.
- **Audit lines 5–7 are not in Stage G.** They need the shadow rows joined to the ticket.
- **The Dec 27 tables cover tracker series only.** They understate NBA and NHL and omit NFL, NCAAF, game lines and protected series.
- **Residual NO prices are derived** as 1 − YES bid. Same order book, not checked against a stored NO quote.
- **Residual outcomes were graded on Dec 27** for slates of Dec 18–26. The walk-forward treats them as known the day after each slate, which is true of the scores but not of any file that existed then.
- **Dec 26 was already examined** by CLA-173 and CLA-205.
- **Few clusters outside NBA and NCAAB.** NFL: 9 games. NHL residual: 18 games. NCAAF: no quotes.
- **Game ids come from two sources.** Tracked rows carry ESPN ids, round-544 rows a ticker key; a ticker-to-ESPN map built from the other rounds joins them. Any game it missed could be picked twice in the §6 tests.
- **Placed-leg tables are against the ask** and cover legs someone chose to place.
- **The round-robin test has nine slates.** Two hits separate the rules.
- **No size field** exists in the tracker or residual sources; the size ≥ 5 test applies only where a source has it.
- **`jq` traps met:** a quoted comma inside a CSV field (the NFL model-source label) shifts every later column, so quoted strings are replaced before splitting; round 544 uses different column names from the later rounds.

## 12. Reproduction

Programs, run order and golden values are in `research/claude_architect/reports/CLA-263_scripts/README.md`. Each `.jq` file is one line and must be pasted inline in this runner (`jq -f` is refused).
