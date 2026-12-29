# CLA-482 scripts: failure-mode post-mortem, linked GitHub repositories

Written Dec 27, 2026, 11:21–11:40 PM PT, by Claude Architect worker 4.

- Every number in the report came from a single-line inline `jq` program, run from the repo root with absolute paths on both sides of each redirect.
- `python3` was refused in this runner (approval required), so `cla482_postmortem_audit.py` was **not executed**. Its first run is `python3 -I cla482_postmortem_audit.py --selftest`, which must print `selftest ok`.
- No SQLite database, network call, RFQ or order was used.
- Every input row is dated Dec 26, 2026 or earlier.

`P` = `/workspace/master-betting/research/claude_architect/reports/CLA-473_scripts/pl473.jsonl` and `O` = `/workspace/master-betting/research/claude_architect/reports/CLA-482_scripts`. Write them out in full when pasting, because the runner refuses shell variables.

## Shared helpers (paste into each program)

```
def st: (length) as $n | if $n==0 then {n:0} else ((map(.y - .mid)|add)/$n) as $g | ((group_by(.game)|map(map(.y - .mid - $g)|add)|map(.*.)|add|sqrt)/$n) as $se | {n:$n, gap:($g*1000|round/10), se:($se*1000|round/10), z:(if $se>0 then ($g/$se*100|round/100) else null end)} end;
def s3: ((.cls=="PROT_FLOOR_YES" and .a < 0.96) or .cls=="STD_PROP_YES" or .sport=="ncaab");
def nullp($n;$m;$k): if $m==0 or $k < $m or $k >= $n then 0 else (reduce range(0;$m) as $i (1; . * ($k - $i)/($n - $i))) end;
```

Unique-leg prefix: `map(select(.mid != null and .b != null and .b >= 0.30)) | sort_by(.ts) | unique_by(.tk+"|"+.sd)`. This gives 4,545 legs, matching CLA-473.

## pA: hindsight audit (`pA_hindsight_bin_audit.jsonl`)

```
jq -s -c '<st> def fl($f): ...12 flags... ; <unique prefix> as $U | ($U|map(.d)|unique) as $D | [flags] | map(. as $f | ($U|map(select(fl($f)))) as $F | [$D[] as $d | ($F|map(select(.d < $d))|st) as $pre | {d:$d, n:$pre.n, gap:$pre.gap, z:$pre.z}] as $path | ($path|map(select(.n >= 100 and .z != null and .z <= -2))|first) as $ad | ... {f, full, first_half (d <= 2026-12-18), second_half, adopt_z2, pre_at_adopt, post_z2, adopt_z3, post_z3, first_date}) | .[]' P > O/pA_hindsight_bin_audit.jsonl
```

Flags:

- P96, STDYES, NCAAB;
- B85 (`a < 0.85`);
- WIDE5 (`w >= 5`);
- K85 (`kap < 0.85`);
- E3 (`cpt` or `mp` ≥ mid + 0.03);
- class flags TOTAL_FLOOR_YES, MONEYLINE_YES, ALT_SPREAD_NO, PROP_CEILING_NO and TAIL_TOTAL_NO.

Check values:

- P96: 640 legs, −3.9 pp, z −1.85, never adopted.
- WIDE5: adopted 2026-12-25 (pre z −2.01), post +0.6 on 115 legs.

## pB / pB2: co-miss (`pB2_meltdown_z.json`)

```
def pr($G): ($G|map(1 - .mid)|add) as $s | ($G|map(pow(1 - .mid;2))|add) as $s2 | ($G|map(1 - .y)|add) as $m | {o:($m*($m - 1)), e:($s*$s - $s2)};
def cross($g): ($g|group_by(.unit)|map(pr(.))) as $u | pr($g) as $a | {o:($a.o - ($u|map(.o)|add)), e:($a.e - ($u|map(.e)|add))};
def zt($X): ... ratio = Σo/Σe, z = mean(o - e)/(sd/sqrt(groups));
```

Groups: games with ≥ 2 unique legs (cross-player), and units with ≥ 2 (same player). Splits are by sport, by half, and after S3.

Check values:

- cross 3,252 vs 2,843.8 (1.14, z 0.76);
- same player 406 vs 190.3 (2.13, z 3.88).

Trap: in `pB_game_meltdown.json`, the field `cross_player_same_game` is the same as `all`, because it includes same-player pairs. Use `pB2`.

## pC: rescue de-dup (`pC_rescue_dedup.jsonl`)

For each complete ticket (all `mid` present), the program computes:

- `resc` = drop non-empty and keep non-empty, every kept leg hit, and some dropped leg missed;
- `nul` = nullp(n; M; k);
- `dmiss` = ids of the dropped misses.

It then aggregates distinct miss legs and distinct sorted miss sets.

Check: P96 gives 23 rescued, null 5.82, 17 sets, 40 legs.

Trap: `tag` is nearly unique per ticket (220 tags for 223 tickets), so it is not a wave id. Cluster by `d`.

## pC2: date-clustered rescue t (`pC2_rescue_date_cluster.jsonl`)

Per date, x = Σ resc − Σ nul. The program reports t = mean(x) / (sd(x)/√dates) over 15 dates, plus the leave-one-date-out minimum.

Check: P96 excess 17.18, t 1.52, LOO minimum 8.77.

## pD: one leg per player (`pD_player_cap_cf.json`)

`ucap` keeps the highest-mid leg per `unit` in each ticket, using `sort_by(0 - .mid) | unique_by(.unit)`, and flags the rest as dropped. It runs on raw tickets and on tickets after S3.

Check: raw 0 rescued vs 0.11 null; after S3, 2 vs 0.82.

## pE: Dabble (`pE_dabble_cluster.json`)

Input: `reports/CLA-088_scripts/legs_u.jsonl`, keeping rows with `in16 == true`, `hit` present and 0 < `pf` < 1. Groups are `slip|ev` (same game) and `slip` (dispersion). `zt` is guarded for fewer than 3 groups.

Check: 844 legs, 67 slips; same game 1.22, z 0.65.

## pF: consensus (`pF_consensus.json`)

Runs on unique legs with S3 removed. Splits: `cpt` and `mp` both ≥ mid, both < mid, split, ±3c versions, mid bands, and by class.

Check: 2,763 legs, +1.6 pp, z 2.21.

## pG / pH: class stability and walk-forward selector

The selector, for each date d:

- builds `up` from classes with pre-d n ≥ 30, gap ≥ 2 and z ≥ 2 (S3-compliant unique legs);
- scores date-d legs as selected or not selected.

Check: ALT_SPREAD_NO adopted Dec 21 (−10.1 on 42 legs); TAIL_TOTAL_NO Dec 22–26 (+9.2 on 52, z 2.86); 142 selected in total.

## pI: incremental after S3 (`pI_incremental_after_s3.jsonl`)

Tickets are first filtered to S3-compliant legs, and empty tickets are removed (214 remain). Rules: ALTSPRNO, TOTFLOOR, MLYES, GAMELINE_ANY, B85, WIDE5 and TAILNO.

Check: GAMELINE_ANY 9 vs 5.53; TAILNO 0 vs 1.72 (14 misses vs 33.0 expected).

## pJ: dollar replay (`pJ_dollar_replay.jsonl`)

Per ticket, over the kept legs K (non-empty): stake × Π(1/ask K) × 0.881 when all of K hit. Expected gross is stake × Π(1/ask K) × Π(mid K) × 0.881.

Check: STAND3 $309.91 and $260.32 (matches CLA-473 p12).
