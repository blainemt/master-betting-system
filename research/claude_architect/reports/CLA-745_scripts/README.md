# CLA-745 scripts: post-mortem of placed in-play and start-stamp failures (pass 2 on CLA-704)

**What ran:** only inline `jq` (python3 was refused in this session). `cla745_postmortem_audit.py` and `test_cla745_postmortem_audit.py` are a port of the tagger/audit program below and were **not executed**. The parity target is `fixtures745_expected.json`, which the jq program produced from `fixtures745.jsonl`.

```
python3 -m unittest discover -s /workspace/master-betting/research/claude_architect/reports/CLA-745_scripts -p "test_cla745*.py"
```

**Data rules.** No SQLite database, `-wal`/`-shm` file or parquet was opened. Outcomes are read only for slates up to Dec 26 (the `panel671` rows; `hit` comes from there). `D26LATE_BIG_PROT_5` (Dec 26 slate, mostly Dec 27 legs) was read for leg phase/start fields only; none of its Dec 27 outcomes were read.

R = `/workspace/master-betting/research/claude_architect/reports`

| File | Rows | Built from | What |
|---|---|---|---|
| `tix745.jsonl` | 301 | `R/CLA-671_scripts/panel671.jsonl` | Per ticket: legs, misses, nulls, in-play legs and misses, NCAAB, *PROT<96c, near-tip legs |
| `stakes745.jsonl` | 125 | `data/real_kalshi_combos.jsonl` `combo_fill` rows | Stake/payout keyed by the `S2026…` combo id (`mve`, else `ticker`, else `market_ticker`) |
| `d26late_fills.jsonl` | 5 | same | The five `D26LATE*` fills with leg phase/start fields |
| `fill_legs745.jsonl` | 6,137 | same | One row per placed leg with every start stamp the placement path wrote (`start_utc`, `tip`, `start_time`, `game_time_pt`, `occurrence_utc`), `phase`, `start_source` |
| `stampjoin745.jsonl` | 3,227 non-NCAAB (+cbb) | `panel671` ⋈ `fill_legs745` on combo id + market + side | `lead` = true minutes to start (panel, tracker/ESPN tips); `blead` = minutes to the leg's own stamp; `src` = which stamp |
| `pm_rows745.jsonl` | 3,227 | `stampjoin745` | Post-mortem tag per leg (non-NCAAB) |
| `fixtures745.jsonl` / `fixtures745_expected.json` | 14 / — | hand-built | Tagger and ticket-verdict fixtures, and the jq output |

## Programs (as run)

Stamp parser and join (`stampjoin745`):
```
cat R/CLA-671_scripts/panel671.jsonl R/CLA-745_scripts/fill_legs745.jsonl | jq -n -c 'def ep: if (type != "string") or (length < 16) then null else (.[0:16]) as $b | (.[16:]) as $t | (if ($t|test("-08:00")) then 28800 else 0 end) as $off | (try ((($b + ":00Z") | fromdateiso8601) + $off) catch null) end; reduce inputs as $r ({P:{}, F:[]}; if ($r|has("lead")) then .P[(($r.tk | if startswith("KXMVE") then split("-")[1] else . end) + "|" + $r.m + "|" + $r.s)] = {lead:$r.lead, hit:$r.hit, sp:$r.sp, a:$r.a, d:$r.d} else .F += [$r] end) | .P as $P | .F | map(. as $f | $P[$f.sk + "|" + ($f.m//"") + "|" + $f.s] as $p | select($p != null) | (try ((($f.ts[0:19] + "Z") | fromdateiso8601) + 28800) catch null) as $fu | ([$f.st_utc, $f.tip, $f.st_time, $f.occ] | map(select(. != null)) | first) as $stamp | ($stamp|ep) as $su | {tid:$f.tid, d:$p.d, sp:$p.sp, m:$f.m, s:$f.s, a:$p.a, hit:$p.hit, lead:$p.lead, raw:$stamp, blead:(if $su and $fu then (($su - $fu)/60|round) else null end), src:(if $f.st_utc then "start_utc" elif $f.tip then "tip" elif $f.st_time then "start_time" elif $f.occ then "occ" else "none" end), ph:$f.ph, ss:$f.ss}) | .[]' > R/CLA-745_scripts/stampjoin745.jsonl
```

Tagger and ticket verdict (fixture form; the real-data run used the same `tag` def with `select(.sp != "cbb")` first):
```
jq -s -c 'def tag: if .sp == "cbb" then "PM_SCOPE_NCAAB" elif .lead == null then "PM_TRUE_START_UNKNOWN" elif .lead < 0 and .blead != null and .blead < 0 then "PM_INPLAY_STAMPED_LIVE" elif .lead < 0 and .blead != null then "PM_INPLAY_START_LATE" elif .lead < 0 then "PM_INPLAY_NO_STAMP" elif .blead == null then "PM_PREGAME_NO_STAMP" else "PM_PREGAME_STAMPED" end; def early: .lead != null and .lead < 0 and .lead >= -20; map(. + {tag:tag, early:early}) as $L | {legs:($L|map({fx, tid, tag, early})), tickets:($L|group_by(.tid)|map({tid:.[0].tid, n:length, verdict:(if any(.[]; .tag == "PM_SCOPE_NCAAB") then "REFUSE_SCOPE" elif any(.[]; .tag|startswith("PM_INPLAY")) then "REFUSE_INPLAY" elif any(.[]; .tag == "PM_PREGAME_NO_STAMP" or .tag == "PM_TRUE_START_UNKNOWN") then "REFUSE_NO_START" else "OK" end), early:(map(select(.early))|length)}))}' R/CLA-745_scripts/fixtures745.jsonl
```
(The real-data tagger used `.lead > -21` for `early`; leads are integer minutes, so this is identical.)

Game-clustered cell (used for every leg table in the report):
```
def cl: . as $R | ($R|group_by(.g) | map({n:length, r:(map(.hit - .a)|add)})) as $G | ($R|length) as $N | (($G|map(.r)|add)/$N) as $m | ($G|length) as $k | ($G|map(pow(.r - .n*$m;2))|add) as $v | {n:$N, games:$k, res_pp:($m*10000|round/100), se_pp:((($v*$k/($k-1))|sqrt)/$N*10000|round/100)};
```

Walk-forward of flat vs minute-bucket haircut: expanding window by day on `R/CLA-704_scripts/u704.jsonl` in-play rows; flat `h` = trailing mean(ask − hit); bucket `h_b` per {0–20, 20–60, 60+} min when the bucket has ≥ 20 training legs, else flat; both clipped to [0, 0.15]. Program body in the CLA-745 report §2.3 table notes; it is the one-liner beginning `def bk: if .lead < -60 then "ip60" …` run on `u704.jsonl`.

## Check values
- `u704` in-play by minutes in play: 0–20 min n 137, 11 games, −9.86 pp (SE 3.44); 20–60 min n 163, −3.10 (2.60); 60+ min n 190, +0.68 (2.63). Pregame 0–10 min n 204, +2.13 (2.30).
- Walk-forward (470 legs, 8 days): Brier ask 0.13697, flat 0.13622, bucket 0.13751.
- `pm_rows745` tags: PREGAME_STAMPED 1,741 rows; INPLAY_STAMPED_LIVE 257; INPLAY_NO_STAMP 283; PREGAME_NO_STAMP 767; TRUE_START_UNKNOWN 179; INPLAY_START_LATE 0.
- Ticket verdicts (Dec 23–26 fills joined): OK 42 tickets, 164 misses vs 166.8 expected at ask; REFUSE_INPLAY 28 tickets, 205 vs 132.1; REFUSE_NO_START 3 tickets, 47 vs 25.4.
- Same-game pairs within tickets (deduped by pair key): both in play phi 0.026 (4,735 pairs); both pregame phi 0.034 (18,049 pairs).
