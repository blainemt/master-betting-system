# CLA-775 scripts (worker 8, 2026-12-28, 10:22 to about 10:50 PT)

Every number in the report comes from inline `jq` over files under `research/claude_architect/reports/` and `data/raw/nba_v2/injuries/`. Nothing else was used:
- no SQLite, parquet, network, Python or git;
- no result for a game on or after Dec 27.

Below, `R` = `/workspace/master-betting/research/claude_architect/reports`. The runner refuses shell variables, so the commands that were run spell out absolute paths.

## Stage programs (in run order)

1. **Injury entries**, giving `inj_events.jsonl` (377 rows).
   ```
   cat data/raw/nba_v2/injuries/2026-12-2[1-6]_T*.json | jq -c '(.timestamp) as $ts | .injuries[] | .displayName as $tm | .injuries[] | {tm:$tm, pl:.athlete.displayName, st:.status, nd:.date, ts:$ts}' | jq -s -c 'unique_by([.tm,.pl,.st,.nd]) | map(. + {ne:((.nd|sub("Z$";"")|.[0:16]) + ":00Z" | fromdateiso8601), te:(.ts|.[0:19]+"Z"|fromdateiso8601)}) | .[]'
   ```
   `ne` = news stamp, `te` = first snapshot that showed the entry.

2. **Status changes**, giving `inj_changes.jsonl` (138 rows).
   - Per (team, player), sorted by `ne`.
   - A change is either a status different from the previous entry, or a first listing that first appears more than 1 h after the first snapshot.
   - Count by type: 17 new Out, 43 DTD→Out, 33 new DTD, 45 Out→DTD.

3. **Open stamps**, giving `e1_prot_open.jsonl` (1,119 rows).
   - `grep PROT R/CLA-659_scripts/e1_legs_asof.jsonl | jq -c 'select(.sd=="yes") | {t, osnap, on0, op0, onb, e1:1}'`

4. **Alt-Over close**, giving `close_prot.jsonl` (1,346 rows).
   - Input: the `prot_yes` rows of `R/CLA-285_scripts/legs_book_nba.jsonl` and `R/CLA-285_scripts/legs_book_nba_p26.jsonl`.
   - Keep rows with `pc` not null, then project `{t, pc, sc, two_c, nbc, so, bk:1}`.

5. **Leg join**, giving `x775.jsonl` (550 rows).
   - Input: `cat` of `e1_prot_open`, `close_prot`, `inj_events` and `R/CLA-731_scripts/x731_prot.jsonl`, read with `jq -n 'reduce inputs'`. Each row is routed by a key that only its file has: `e1`, `bk`, `ne` or `ab`.
   - Teams come from a hand map of Kalshi code to ESPN name (in the report session's command).
   - Calibrated alt close: `pcc = sg(lo(pc*1.07) - 0.2698)` when `two_c` is false. This is CLA-285's Dec 15–20 yes delta.

6. **Sentinel fix and tiers**, giving `x775b.jsonl`.
   - `pqt >= 9e9` is set to null, along with its derived fields.
   - `tier` follows CLA-731 (P96 if `a >= 0.96`; LT90 if `ab` is null; VET if `pwf <= ab - 0.03`; else KEPT).
   - `pre = pqt < tip - 300`.

7. **Status-change windows**, giving `x775c.jsonl`.
   - Input: `cat inj_changes.jsonl x775b.jsonl`.
   - Each window excludes the player himself:
     - `c_own_out`, `c_own_dtd`, `c_own_up`, `c_opp`, `c_opp_out`: changes in (`osnap`, `tip`].
     - `cp_own_out`: (`osnap`, `pqt`].
     - `cl_own_out`: (`pqt`, `tip`].
   - Also adds `cg = pcc - ab` and `stm = pcc - pwf`.
   - **Do not use `cp_any`, `cl_any`, `n_ow_*` from `x775`.** The first two are league-wide, not game-filtered. The `n_ow_*` fields count raw re-dated entries (the trap in report §9).

8. **Close two-way main line**, giving `close_twoway.jsonl` (6,612 rows) and `x775d.jsonl`.
   - `close_twoway.jsonl`: rows of `R/CLA-285_scripts/book_rows_nba.jsonl` with `kind == "close"`, `pw2` not null, `nb2 >= 1`, dated Dec 21–26.
   - Join input: `cat R/CLA-684_scripts/w1_params.json close_twoway.jsonl x775c.jsonl`.
   - Key: the ticker's segment 3 with digits removed and lower-cased, trying `code[2:]`, `code[3:]` and `code[4:]` (the CLA-659 rule). The key is dropped if shared by 2 or more players.
   - Main line = `min_by([|pw2 - 0.5|, -nb2])`.
   - Inversion uses the CLA-684 `nbsf` and `solve` with that date's `r[fam]` and `sh.yes`, giving `pcm`.
   - Check: 239 of 240 band legs joined, 1 ambiguous key, median 8 books, 4.4 min before tip.

9. **Shadow rows**, giving `shadow_cla775_legs.jsonl` (550 rows, schema `cla775.live_sharp_leg.v1`).
   - Check: `BLOCK_R1_floor_96c` 479 rows (391 hit); `R1_PASS` 24 (24 hit); `V3_TIMING_UNVERIFIED` 47 (47 hit); `steam_rescue_shadow` 15 (13 hit).

## Analysis helper

`cz(A)` is the same as CLA-731's. It is the game-clustered sandwich SE of a difference of two means, with no small-sample factor. Rows carry `v` (the flag) and `g` (the game).

## Check values

- Reproduction: band 240, vetoed 59 of 80, kept 145 of 160, −16.9 pp, z −3.03.
- Close main line against the open, as cells (V = open veto, M = close-main veto):
  - VM 43/60, Vm 16/20, vM 21/22, vm 123/137.
  - Open alone z −3.01; close-main alone −10.5, z −1.96; either −11.3, z −2.23.
  - Open within M: −23.8, z −3.44. Close within V: −8.3, z −0.72.
- Steam (main line): p10 −2.04, p50 −0.08, p90 +1.55 pp.
  - Vetoed legs by steam: ≤ −2: 2/4; flat: 44/61; ≥ +2: 13/15.
  - Kept legs by steam: ≤ −2: 20/21; flat: 120/134; ≥ +2: 4/4.
  - Rescue z +1.59.
- Brier (239 legs): ask 0.1332, pwf 0.1303, pcm 0.1299, average 0.1300, pcc 0.1323.
- Alt close cells: VC 10/15, Vc 49/65 (alt close 91.6 against ask 91.9), vC 4/5, vm 140/154.
- Status changes:
  - Own team to Out: none −19.3 (z −2.85); with change −12.4 (z −1.78).
  - Opponent: none −18.5 (z −2.81); with change −13.5 (z −1.63).
- Raw-entry artifact: own-team Out entries, none −5.0 (z −0.54); with entries −21.0 (z −3.57).
- Books on the open: 1 book 8/8 and 7/7; 2 or more books 51/72 against 138/153, −19.4, z −3.21.
- Lead time: under 3 h −21.4 (z −1.68); 3–5 h −13.5 (−0.91); 5 h or more −27.5 (−2.82).
  - KEPT pregame by lead: 35/40, 31/32, 32/34.
- Injury timing:
  - 36 games; 20 with a change in the last 24 h (45 changes).
  - 24.4% of changes within 90 min of tip; 33.3% within 4 h.
  - Last change a median 98 min before tip.
  - 79 of 411 placements came before their game's last change.
