# CLA-763 scripts (inline jq; python3 refused in this runner)

Run from `/workspace/master-betting` with absolute paths. `R` = `research/claude_architect/reports`, `S` = `R/CLA-763_scripts`, `P` = `R/CLA-641_scripts`. Write these out in full when pasting, because the runner refuses shell variables.

## Files

| File | Rows | What |
|---|---:|---|
| `tl26_lead.jsonl` | 1,718 | Dec 26 ticket-legs from `R/CLA-175_scripts/tl.jsonl`, joined to tracker tips in `P/tips.jsonl`. `hit` = `y` |
| `tl26_lead2.jsonl` | 1,718 | Same, with NFL kickoffs from `data/real_bets/2026-12-26_D26_PROT_250X.json` `game_time_pt`: CININD 13:30 PT, WASMIN 17:00 PT; `tipsrc` marks those rows |
| `placed26_tk.txt` | 356 | Dec 26 tickers with lead and ask |
| `q26_raw.jsonl` | 729 | Tracker quotes for those tickers (same fields as `P/q_raw.jsonl`) |
| `pl26_join.jsonl` | 540 | Dec 26 ticket-leg × quote state (`mnow`, `anow`, `wnow`, `mlast`, `alast`, `wlast`, `tlast`). All pregame; no in-play matches |
| `pool_audit.jsonl` | 95 | One row per `data/prewarm_pool/pool_202612*.json`: `n`, `sharp`, `src` (start_source counts), `off_h`, `started_label_pre`, `age` quantiles. Structural fields only |

## Programs

1. **tl26_lead**
   ```
   cat P/tips.jsonl R/CLA-175_scripts/tl.jsonl | jq -n -c 'def ep: if (. == null or length < 19) then null else ((.[0:10]+"T"+.[11:19]+"Z")|fromdateiso8601) end; reduce inputs as $r ({T:{}, L:[]}; if ($r|has("ntips")) then .T[$r.g] = ($r.tip|ep) elif ($r.ld == "2026-12-26") then .L += [$r] else . end) | . as $S | $S.L[] | . as $x | ($x.ts|ep) as $t | ($S.T[$x.g]) as $tip | {tk:$x.tk, m:$x.m, s:$x.s, sp:$x.sp, ser:$x.ser, g:$x.g, d:$x.ld, a:$x.a, n:$x.n, ng:$x.ng, price:$x.price, stake:$x.stake, ts:$x.ts, hit:$x.y, prot:($x.ser|endswith("PROT")), cls:$x.cls, lead:(if ($tip == null or $t == null) then null else ((($tip - $t)/60)|round) end)}' > S/tl26_lead.jsonl
   ```

2. **NFL kickoffs**
   ```
   jq -c 'if .lead == null and .ts != null and (.g=="26DEC26CININD" or .g=="26DEC26WASMIN") then ((.ts[0:10]+"T"+.ts[11:19]+"Z")|fromdateiso8601) as $t | (if .g=="26DEC26CININD" then ("2026-12-26T13:30:00Z"|fromdateiso8601) else ("2026-12-26T17:00:00Z"|fromdateiso8601) end) as $tip | .lead = ((($tip-$t)/60)|round) | .tipsrc="real_bets_game_time_pt" else . end' S/tl26_lead.jsonl > S/tl26_lead2.jsonl
   ```

3. **Quotes and join**: same as CLA-641 programs 2–3, applied to `placed26_tk.txt` and `tl26_lead2.jsonl` (rows with `lead` and `ts`).

4. **Pool audit**
   ```
   cat data/prewarm_pool/pool_202612*.json | jq -c 'def epz: (.[0:19]+"Z")|fromdateiso8601; (.generated_pt) as $g | ((($g[0:19]+"Z")|fromdateiso8601) + 28800) as $gt | {gen:$g, n:(.legs|length), sharp:([.legs[]|select(.prob_source=="sharp")]|length), src:([.legs[]|.start_source // "none"]|group_by(.)|map({(.[0]):length})|add), off_h:([.legs[]|select(.sharp_commence_utc != null and .start_utc != null)|(((.start_utc|epz) - (.sharp_commence_utc|epz))/3600)]|group_by(.)|map({(.[0]|tostring):length})|add), started_label_pre:([.legs[]|select(.phase=="pregame")|(if .sharp_commence_utc then (.sharp_commence_utc|epz) elif .start_utc then ((.start_utc|epz) - (if (.start_source // "") == "odds_api_commence" then 0 else 10800 end)) else null end) as $st | select($st != null and $st <= $gt)]|length), age:([.legs[]|select(.sharp_age_min != null)|.sharp_age_min]|sort|if length>0 then {med:.[length/2|floor], p90:.[(length*0.9)|floor], max:.[-1], gt30:(map(select(.>30))|length), n:length} else null end)}' > S/pool_audit.jsonl
   ```
   The −3 h correction for non-Odds-API starts reconstructs the true start for the pre-fix pools, following the CLA-649 trap. The 29 post-fix mislabels come from `unreliable`-source legs.

5. **Analysis passes**: these use the unique-leg helper `st` from CLA-641 (program 7) over `cat P/tl_lead.jsonl S/tl26_lead2.jsonl | jq -s`. Filter: `sp` not cbb/cfb, `lead`, `hit` and `a` non-null; `group_by(.m+":"+.s) | map(max_by(.lead))`.
   - **LTT:** test dates Dec 21, 22, 23, 25, 26. The grid is τ ∈ [120,90,60,45,30,20,10,0], fixed sequence. Certify if n ≥ 20 and mean(a − hit) + 1.645·SE_game ≤ 0.01.
   - **Grid, jump, walk-forward and Murphy:** these run over `P/pl_join.jsonl` in-play unique legs with `mlast`. Blends are `mlast + w(a − mlast)`. Murphy bins are `floor(p·20)`.

## Check values

- Pooled Dec 1–26 in play: n 494, 46 games, res −0.036, SE 0.019.
- Dec 26 in play: n 66, 8 games, res −0.001, SE 0.033.
- LTT blocked forward: 365 legs, pooled −0.0475.
- In-play prior-shift panel: n 121, 17 games; Brier ask 0.1492, mlast 0.1486, half 0.1467.
- Pool audit: 95 files, 26,245 legs, 25,410 `odds_api_commence`, 122 started-but-pregame; `*PROT` sharp inputs 185 of 17,189, ages 111.4–261.4 min.
