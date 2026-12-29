# CLA-437 scripts: empty-net post-mortem (NHL-10)

Written 2026-12-27, 10:16–10:45 PM PT, by Claude Architect worker 7. Research only. Report: `../cla-437_failure_mode_and_post_mortem_review_empty_net_time_on_ice_sh.md`.

Nothing here opens a database, calls a trading API, sends an RFQ or edits production code. **Holdout:** E1 drops every ticket that holds any leg dated 26DEC27 or later before any outcome field is used. No December 27 outcome was read.

## State

| Piece | State |
|---|---|
| jq passes E1–E3, A1–A7 below | **Executed** inline in this session (`jq -f` and `python3` are refused in the parallel runner, so each body was pasted inline) |
| `cla437_en_postmortem.py` | **Not executed.** Standard-library port of the post-mortem classifier (A1/A2) and the pre-bet shadow tagger, with `--selftest`. First job: `python3 cla437_en_postmortem.py --selftest` |

## Files

| File | Rows | What it is |
|---|---:|---|
| `nhl_tickets_raw.jsonl` | 259 | E1: graded tickets (`leg_grades`, `graded_complete`) with ≥1 `KXNHL` leg, every leg dated ≤ 261226. 9,191 ticket legs, 3,754 NHL |
| `placements.jsonl` | 1,450 | Placement rows of `data/real_kalshi_combos.jsonl`: ticker, cost, max payout (`mp`, null on 117 of the 259 NHL tickets), contracts, mode, tag |
| `pg437.jsonl` | 21,996 | E2: skater-games (611 games, Sep 29–Dec 26): Kalshi game key, Kalshi team code, name key (team + first initial + surname letters), box g/a/sog/TOI, and pulled-goalie parts `gen, aen` (empty-net-for goals/assists) and `gx6, ax6` (own goalie pulled). Source `pbp` (CLA-089 `nhl_pg.jsonl`, to Dec 22) or `espn` (Dec 26, CLA-248 `stage1c_espn_goals.jsonl`; six-on-five by clock rule) |
| `tickets437.jsonl` | 259 | E3: tickets with every leg; NHL legs enriched with `fam, gk, tm, k, st` (realised stat or margin), `en` (empty-net part), `x6` (six-on-five part), `yb` (box grade), `ycf` (grade with empty-net goals removed), `ycfx` (grade with both pulled-goalie states removed), `pf` (no-vig closing win probability of the leg team from CLA-339 `gm339.jsonl`), `ppull` |
| `legs437_uniq.jsonl` | 1,890 | Unique NHL legs (ticker + side) whose box grade agrees with the ledger, with `copies` and `tickets` |
| `res_cells.jsonl` | 20 | A3: calibration cells vs ask, game-clustered SE, four date blocks |
| `res_rules.jsonl` | 10 | A4: ticket counterfactuals for leg-removal rules R1–R9 |
| `res_rungup.jsonl` | 2 | A5: ticket counterfactual moving NO-spread legs to a looser rung |
| `cla437_en_postmortem.py` | | Prototype (unexecuted) |

## Golden values

- E1: 259 tickets, $518.36 staked, 4 winners. E3 join: 3,677 of 3,685 graded NHL legs re-grade from the box exactly as the ledger (66 no-join, 1 ambiguous name key, 39 void).
- A1: 564 graded NHL miss instances; 68 empty-net-for caused, 93 with six-on-five added. Unique: 314 misses, 32 and 39.
- A2: tickets killed by empty-net goals 2 (`…XTUJK3VX7`, `…I3VUA7QYZ`), by pulled-goalie states 3 (adds `…NT3KPVT2E`); tickets made by empty-net goals 0.
- A6 walk-forward: n 46, Brier(ask) 0.2082, Brier(wf) 0.2066, t 0.31.

## Programs (paste inline between single quotes)

R = `/workspace/master-betting`, S = `research/claude_architect/reports` (run from R/S; the start directory of this run).

**E1 tickets** — the CLA-409 E1 program with `KXNFL` replaced by `KXNHL` and extra fields `stake, pnl` (both null in these rows) and per-leg `mp:.model_p, pc:.p_cal, ev:.expiration_value, d:(.market_ticker|dk)`:
```
grep leg_grades R/data/real_kalshi_combos.jsonl | jq -c 'def dk: (split("-")[1] // "") as $s | ($s[0:2]) + ({"JAN":"01",…,"DEC":"12"}[$s[2:5]] // "99") + $s[5:7]; select(any(.legs[]?; .market_ticker|startswith("KXNHL"))) | select(.graded_complete == true) | select(all(.legs[]; (.market_ticker|dk) <= "261226")) | {t:.ticker, corr:.is_correction, r:.ticket_result, n:.n_legs, h:.n_hit, m:.n_miss, v:.n_void, stake, pnl, maxd:([.legs[].market_ticker|dk]|max), legs:[.legs[]|{tk:.market_ticker, side, o:.outcome, ask:.side_ask, ser:.series, sp:.sport_from_series, mp:.model_p, pc:.p_cal, ev:.expiration_value, d:(.market_ticker|dk)}]}' > CLA-437_scripts/nhl_tickets_raw.jsonl
```

**Placements**
```
grep -v leg_grades R/data/real_kalshi_combos.jsonl | jq -c 'select(.ticker != null or .market_ticker != null) | {t:(.ticker // .market_ticker), cost:(.cost // .stake // null), mp:(.max_payout // .payout // .contracts // null), ct:(.contracts // null), at:(.placed_at // .ts // null), mode:(.mode // null), tag:(.tag // null)}' > CLA-437_scripts/placements.jsonl
```

**E2 skater table**: `cat CLA-089_scripts/nhl_pg.jsonl CLA-248_scripts/stage1b_box_states.jsonl CLA-248_scripts/stage1c_espn_goals.jsonl | jq -s -c '<E2>' > CLA-437_scripts/pg437.jsonl`. E2 indexes `nhl_pg` by `gid|pid` and the ESPN goal list by `date|home`; for each box skater it emits the Kalshi game key `YYMONDD + away + home` (Kalshi team codes: NJD→NJ, TBL→TB, LAK→LA, SJS→SJ), the name key `team + initial + SURNAME` (ASCII letters only, from the box name "C. Makar"), and the pulled-goalie parts. ESPN fallback: empty-net goals by `en == true`; six-on-five by `en == false and per == 3 and sec >= 1020 and def in [1,2]`; a skater is the scorer if the first ESPN name starts with the initial and ends with the surname, an assister if a later name does.

**E3 ticket enrichment**: `cat CLA-343_scripts/g343.jsonl CLA-339_scripts/gm339.jsonl CLA-437_scripts/pg437.jsonl CLA-437_scripts/placements.jsonl CLA-437_scripts/nhl_tickets_raw.jsonl | jq -s -c '<E3>' > CLA-437_scripts/tickets437.jsonl`. Ticker reading: player `KXNHL{PTS,GOAL,AST}-<gk>-<TEAM><I><SURNAME><no>-<k>`; `KXNHLSPREAD-<gk>-<TEAM><k>` = TEAM wins by k or more; `KXNHLTEAMTOTAL-<gk>-<TEAM><k>` = TEAM scores k or more; `KXNHLTOTAL-<gk>-<k>` = total k or more; `KXNHLGAME-<gk>-<TEAM>` = TEAM wins. Margin and team-score empty-net parts come from `g343` `he, ve` (empty-net goals are always scored by the leader, so removing them never changes the winner). **Bug fixed in session:** the first E3 run wrote `{tm}` (the leg field, null) instead of `tm:$tm` for player legs; A3 was unaffected (it uses `pf`), R8a/R9 were re-run on the fixed file.

**A1 attribution** (printed): unique and instance counts by `fam_side` of `miss`, `en_miss` (`o=="miss" and ycf`), `pg_miss` (`ycfx`), `en_made` (`o=="hit" and (ycf|not)`), `pg_made`.

**A2 ticket oracle** (printed): `win_en = all non-void legs hit when NHL legs use ycf` (non-NHL legs keep the ledger outcome); `killed_by_en = (m > 0) and win_en`.

**A3 cells**: helper `cell(name; f)` over `legs437_uniq.jsonl` rows with an ask: n, games, hit, mean ask, gap = mean(y − ask), game-clustered SE = sqrt(Σ_g (Σ_g(y − ask) − gap·n_g)²)/n, z, Brier of the ask, gaps by date block (≤ 261115, ≤ 261202, ≤ 261215, later). `n_all` and `hit_all` include rows with no ask.

**A4 rules**: for each ticket, the rule returns the removed legs X; kept legs K; flip = `m > 0 and all(K hit) and |K| >= 2 and |X| > 0`. Flip payout = max payout × Π(ask of X) (ask null → 0.9); max payout null → cost / Π(all asks) (marked `*`). Winner payout lost = max payout × (1 − Π ask of X). R8a/R8b keep the highest-ask leg in each (game, harmed team) or game group of NO legs harmed by an empty-net goal (NO spread/team total/player leg on the team, NO total on either).

**A5 rung-up**: NO spread legs with k ≤ 3 replaced by k + 1 (or by k = 4), graded from the realised margin; new ask = 1 − (1 − ask) × P(margin ≥ new k)/P(margin ≥ k) from the league table (0.2889, 0.1989, 0.0851 for k = 2, 3, 4); payout scales by ask_old/ask_new.

**A6 walk-forward haircut** (printed): unique NO-spread legs k ≤ 3 with an ask, sorted by date; for each date with ≥ 15 earlier legs, shift = Σ(y − ask)/(n + 20) over earlier legs, p = clamp(ask + shift, 0.01, 0.99); paired Brier difference, game-clustered t.

**A7 floors** (printed): skater-games with TOI ≥ 900 s (realised, descriptive only) from `pg437` (`src == "pbp"`) joined to `gm339` `ph`; counts of 1+/2+/3+ points and those that needed an empty-net or six-on-five point, by favourite bucket.

## Traps

- `{tm}` inside an object built after `($p.tm) as $tm` reads the input leg's `tm`, not the variable. Write `tm:$tm`.
- `def keep1($kf)` evaluates `$kf` once against the array; use `def keep1(kf)` for a per-element key.
- 8 legs disagree between box and ledger (one is `SEAKKAKKO84`, box 1 point, ledger miss on NO 2+); drop them from attribution, keep the ledger outcome at ticket level.
- An all-NO-spread ticket (`…I3VUA7QYZ`, 10 legs) cannot flip by removal; only a rung change can save it.
