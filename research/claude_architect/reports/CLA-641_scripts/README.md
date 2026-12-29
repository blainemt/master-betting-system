# CLA-641 scripts (inline jq; python3 refused in this runner)

Run from the repo root `/workspace/master-betting`. Every path below is relative to that root. `R` = `research/claude_architect/reports` and `S` = `R/CLA-641_scripts` are written in full when pasting, because the runner refuses shell variables.

## Files

| File | Rows | What |
|---|---|---|
| `placed_tk.txt` | 5,521 | Unique December placed leg tickers from `CLA-177_scripts/tl.jsonl` |
| `q_raw.jsonl` | 17,213 | Tracker quotes for those tickers. Fields: `l` leg, `tk`, `sd`, `sp`, `mk`, `tip`, `t` (local time parsed as Z, epoch), `a`, `b`, `c` cal_p |
| `pl_join.jsonl` | 4,470 | Ticket-leg × pre-placement quote state. Fields: `lead` min to start, `nq`, `age` min since last quote, `mnow`/`anow`/`wnow`/`cnow` at placement, `m60` mid 60 min earlier, `mfirst`, `mlast` (last pre-tip mid), `tlast` |
| `tips.jsonl` | 981 | Game key → earliest tracker `tip` |
| `tl_lead.jsonl` | 9,761 | Every December ticket-leg with `lead` (tracker tip, or NFL kickoffs from `CLA-407_scripts/kickoffs.jsonl`); `prot` flag |
| `fills_rows.jsonl` | 230 | December fills with `A`: `r` = P/A, `post` = 1/A, `known` legs with start time, `live` legs in play at fill |
| `a1_lead_tier.json`, `a2_age_move.json`, `a3_panel_live.json`, `a4_live_pooled.json`, `fills_live.json` | — | Saved result tables used in the report |

Time convention: every timestamp is converted as `(.[0:10]+"T"+.[11:19]+"Z")|fromdateiso8601` on the local PT string. Differences are correct because all December stamps are −08:00. NFL `ko_utc` is shifted by −28,800 s to match.

## Programs (paste inline, one line each)

1. **Placed tickers**
   ```
   jq -r 'select(.ld >= "2026-12-01") | .m' R/CLA-177_scripts/tl.jsonl | sort -u > S/placed_tk.txt
   ```

2. **Quotes** (run in the background)
   ```
   grep -h -F -f S/placed_tk.txt research/forward_tracker/log.jsonl | jq -c 'select(.ask != null and .bid != null) | {l:.leg, tk:.ticker, sd:.side, sp:.sport, mk:.market, tip:.tip, t:((.logged_at[0:19]+"Z")|fromdateiso8601), off:.logged_at[19:], a:.ask, b:.bid, c:.cal_p}' > S/q_raw.jsonl
   ```

3. **pl_join**
   ```
   cat S/q_raw.jsonl R/CLA-177_scripts/tl.jsonl | jq -n -c 'def ep: (.[0:10]+"T"+.[11:19]+"Z")|fromdateiso8601; reduce inputs as $r ({Q:{}, L:[]}; if ($r|has("l")) then .Q[$r.l] += [[$r.t, (($r.a + $r.b)/2), $r.a, ($r.a - $r.b), $r.c, ($r.tip|ep)]] elif ($r.ld >= "2026-12-01") then .L += [$r] else . end) | . as $S | $S.L[] | . as $x | ($S.Q[$x.m + ":" + $x.s] // []) | sort_by(.[0]) as $q | select(($q|length) > 0) | ($x.ts|ep) as $ts | ($q[0][5]) as $tip | ($q | map(select(.[0] <= $ts))) as $pre | ($q | map(select(.[0] <= ($ts - 3600)))) as $pre60 | ($q | map(select(.[0] < $tip))) as $pt | {tk:$x.tk, m:$x.m, s:$x.s, sp:$x.sp, ser:$x.ser, g:$x.g, kg:$x.kg, rg:$x.rg, nl:$x.nl, ng:$x.ng, d:$x.ld, a:$x.a, hit:(if $x.o == "hit" then 1 elif $x.o == "miss" then 0 else null end), lead:((($tip - $ts)/60)|round), nq:($pre|length), age:(if ($pre|length) > 0 then ((($ts - ($pre|last|.[0]))/60)|round) else null end), mnow:(if ($pre|length) > 0 then ($pre|last|.[1]) else null end), anow:(if ($pre|length) > 0 then ($pre|last|.[2]) else null end), wnow:(if ($pre|length) > 0 then ($pre|last|.[3]) else null end), cnow:(if ($pre|length) > 0 then ($pre|last|.[4]) else null end), m60:(if ($pre60|length) > 0 then ($pre60|last|.[1]) else null end), mfirst:($q[0][1]), mlast:(if ($pt|length) > 0 then ($pt|last|.[1]) else null end), tlast:(if ($pt|length) > 0 then ((($tip - ($pt|last|.[0]))/60)|round) else null end)}' > S/pl_join.jsonl
   ```

4. **tips**
   ```
   grep -o -E '"tip":"[^"]+","event":"[^"]+"' research/forward_tracker/log.jsonl | sort -u | jq -R -c 'capture("tip.:.(?<tip>[^\"]+).,.event.:.(?<e>[^\"]+)") | {g:(.e|split("-")[1]), tip:.tip}' | jq -s -c 'group_by(.g) | map({g:.[0].g, tip:(map(.tip)|min), ntips:(map(.tip)|unique|length)}) | .[]' > S/tips.jsonl
   ```

5. **tl_lead**
   ```
   cat S/tips.jsonl R/CLA-407_scripts/kickoffs.jsonl R/CLA-177_scripts/tl.jsonl | jq -n -c 'def ep: if (. == null or length < 19) then null else ((.[0:10]+"T"+.[11:19]+"Z")|fromdateiso8601) end; reduce inputs as $r ({T:{}, K:[], L:[]}; if ($r|has("ntips")) then .T[$r.g] = ($r.tip|ep) elif ($r|has("ko_utc")) then .K += [[$r.code, ($r.ko_utc - 28800)]] elif ($r.ld >= "2026-12-01") then .L += [$r] else . end) | . as $S | $S.L[] | . as $x | ($x.ts|ep) as $t | (if $t == null then null else ($S.T[$x.g] // ([$S.K[] | select(.[0] == ($x.g[7:])) | select((.[1] - $t) > -172800 and (.[1] - $t) < 172800) | .[1]] | first)) end) as $tip | {tk:$x.tk, m:$x.m, s:$x.s, sp:$x.sp, ser:$x.ser, g:$x.g, kg:$x.kg, nl:$x.nl, d:$x.ld, a:$x.a, hit:(if $x.o == "hit" then 1 elif $x.o == "miss" then 0 else null end), prot:($x.ser|endswith("PROT")), lead:(if $tip == null then null else ((($tip - $t)/60)|round) end)}' > S/tl_lead.jsonl
   ```

6. **fills_rows**: same join as step 5, but over `R/CLA-080_scripts/fills_raw.jsonl` rows with `date >= "2026-12-01"`, `A != null` and `ts != null`. Per fill it emits `{d, tag, mve, n, P, A, r:P/A, post:1/A, known, live, prot, maxg, ng}`, where `live` counts the fill's `games[]` whose start is ≤ the fill time. Start times come from the `q_raw` event keys, with `kickoffs` as the fallback; tips are keyed as `tk|split("-")[1]`.

7. **Unique-leg stats helper**, used by every pass:
   ```
   def st: map(select(.hit != null and .a != null)) | length as $n | (map(.hit - .a)|add/$n) as $r | (group_by(.g) | map(map(.hit - .a - $r)|add)) as $c | {n:$n, g:($c|length), a:(map(.a)|add/$n), hit:(map(.hit)|add/$n), res:$r, se:((($c|map(.*.)|add)|sqrt)/$n)}
   ```
   Unique legs: `map(select(.sp != "cbb" and .lead != null)) | group_by(.m+":"+.s) | map(max_by(.lead))`. Each leg keeps its earliest placement.

8. **Markup regression with day fixed effects.** Within-day demeaning of `y = ln r`, `x0 = ln post`, `x1 = live/n` and `x2` = share of the fill's `asks` ≥ 0.98. Then a 3×3 `inv3` by adjugate, `b = inv(X'X) X'y`, and a day-clustered sandwich `inv · Σ_d (X_d'e_d)(X_d'e_d)' · inv`. The fill filter is `known >= 0.8·n`. Check values: `b = [0.2834, 1.0373, 8.9664]`, `se = [0.0656, 0.2068, 4.7122]`, `n = 147`, 12 days.

9. **Walk-forward offset.** For each window `[w0, w1)` in Dec 18–21, Dec 21–23 and Dec 23–26, the offset is the mean `hit − a` of in-play legs dated before `w0`. The test is Brier of `a` against `clip(a + off)` on in-play legs inside the window. Check: Dec 23–26 gives `nte = 208`, `br_ask = 0.132024`, `br_off = 0.130104`.

## Check values

- Pooled non-NCAAB in play: n 424, 38 games, res −0.0406, SE 0.0207.
- Pregame: n 3,276, res −0.0036, SE 0.0075.
- First 20 min: n 117, res −0.1018, SE 0.0379.
