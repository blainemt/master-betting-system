# CLA-404 scripts: follow-through on CLA-361 (marginal effect of adding one leg)

Worker 7, 2026-12-27, 9:19–10:00 PM PT. All numbers came from single-line inline `jq` programs run on extracts already on disk. `python3` is refused in this runner, so the Python in the report is a spec and was **not executed**. No database was opened. No result for a game dated December 27 or later was read (the tracked panel ends December 25, the placed tickets December 26, the Dabble legs December 1 at the latest for the high-probability band, and the `*PROT` pool quotes are December 26 pre-game quotes with no outcomes).

## Inputs (read only, nothing rewritten)

| File | Use |
|---|---|
| `../CLA-103_scripts/panel_trk.jsonl` | Tracked candidate legs; filter `sp != "ncaab"`, ask 0.70–0.995, `m` present, `a − m <= 0.025` → 12,767 NBA/NHL legs, 18 days (Dec 3–25). Fields `d, sp, fam, sd, a, m, y, g`. No player id. |
| `../CLA-361_scripts/tickets.jsonl` | 162 placed, priced, graded tickets (Nov 30–Dec 26) with legs, fill price `P`, walk-forward floor `f`, `target`. **NCAAB legs are labelled `sp: "cbb"`, not `"ncaab"`** (trap: an `ncaab` filter silently keeps them). |
| `../CLA-303_scripts/pool_dec26_last_pregame.jsonl` | 91 Dec 26 pool legs with last pre-game bid/ask; 49 `*PROT` YES with a positive bid (24 players). Quotes only, no outcomes. |
| `../../../../data/prewarm_pool/pool_20261226T1919.json` | One Dec 26 pool snapshot (36 `*PROT` YES legs) as a cross-check. Quotes only. |
| `../CLA-088_scripts/legs_all.jsonl` | 1,040 graded Dabble legs on 67 sixteen-leg slips. |

## Programs (paste inline; `jq -f` is refused)

P1. Band `kappa_real` with leave-one-day-out jackknife (report section 3.1):

```
jq -s -c 'map(select(.sp != "ncaab" and .a >= 0.70 and .a <= 0.995 and .m != null and (.a - .m) <= 0.025)) | map(. + {p: ([.m, .a] | min), b: (if .a < 0.85 then "70-85" elif .a < 0.95 then "85-95" elif .a < 0.98 then "95-98" else "98+" end)}) as $L | ($L | map(.d) | unique) as $D | def kr($x): ($x | (map(.a)|add/length) as $a | (map(.y)|add/length) as $h | (if $h > 0 and $h < 1 then ($a|log)/($h|log) else null end)); def stat($x): {k85: kr($x | map(select(.b == "85-95"))), k95: kr($x | map(select(.b == "95-98"))), k98: kr($x | map(select(.b == "98+")))} | . + {d1: (.k85 - .k95), d2: (.k85 - .k98)}; stat($L) as $full | ($D | map(. as $dd | stat($L | map(select(.d != $dd))))) as $jk | ($D | length) as $n | {days: $n, full: $full, se: (["k85","k95","k98","d1","d2"] | map(. as $f | {($f): ((($n - 1) / $n) * ($jk | map((.[$f] - (($jk | map(.[$f]) | add) / $n)) | . * .) | add) | sqrt)}) | add)}' CLA-103_scripts/panel_trk.jsonl
```

P2. Realized vs predicted kappa by ask band × `kappa_mid` bin (section 3.2): same filter; `km = ln(a)/ln(min(m,a))`; bins `<0.60, 0.60–0.80, 0.80–0.90, 0.90–0.95, 0.95+`; per cell `k_pred = ln(mean a)/ln(mean p)`, `k_real = ln(mean a)/ln(hit)`.

P3. Tight vs wide 95–98c with jackknife and Dec 14 split (section 3.2): `hiT` = ask 0.95–0.98 and `km >= 0.80`; `hiW` = same band, `km < 0.80`; `fil` = 0.85–0.95.

P4. Ticket-build replay (section 3.3): per day, sort the filtered pool by the policy key, add legs subject to a per-game cap (4 or 8), close a ticket when `Σ ln(1/a) >= ln(target)`; record legs, realized misses `Σ(1−y)`, expected misses `Σ(1−p)`, survival at mid `exp(Σ ln p)`. Policies: `SAFE_p` (highest `p` first), `R7_85_95_w3` (CLA-361 R7: ask 0.85–0.95, width ≤ 3c, rank `km`), `km80_lt98` (ask 0.85–0.98, `km >= 0.80`), `KM_rank_all` (`km >= 0.60`, rank `km`), `ge95_by_p`.

P5. Reuse contrast, ex-NCAAB, stratified (section 3.4):

```
jq -s -c '[.[] | .pd as $d | .legs[] | select(.sp != "cbb") | {d: $d, k, a, y, cls, sp}] as $A | def run($x): ($x | group_by(.d + "|" + .k) | map({d: .[0].d, a: .[0].a, y: .[0].y, cls: .[0].cls, sp: .[0].sp, r: length}) | map(. + {ru: (if .r > 1 then 1 else 0 end), b: (if .a < 0.80 then "lt80" elif .a < 0.90 then "80-90" elif .a < 0.95 then "90-95" else "95+" end)}) | map(. + {s: (.b + "|" + .cls + "|" + .sp)})) as $U | ($U | group_by(.d) | map(select((map(.ru) | unique | length) == 2)) | map(.[0].d)) as $DD | ($U | map(select(.d as $q | $DD | index($q)))) as $V | ($V | group_by(.s) | map({key: .[0].s, value: (map(.y - .a) | add / length)}) | from_entries) as $mu | ($V | map(. + {e: (.y - .a), rr: (.y - .a - $mu[.s])})) as $W | ($W | map(select(.ru == 1)) | length) as $nR | ($W | map(select(.ru == 0)) | length) as $nS | [["e", "rr"][] as $f | ($W | map(. + {z: (if .ru == 1 then .[$f] / $nR else (0 - .[$f]) / $nS end)})) as $z | ($z | map(.z) | add) as $diff | ($z | group_by(.d)) as $g | ($g | length) as $D | {f: $f, diff_pp: ($diff * 1000 | round / 10), se_pp: ((($D / ($D - 1)) * ($g | map((map(.z) | add) - $diff / $D) | map(. * .) | add)) | sqrt * 1000 | round / 10), nR: $nR, nS: $nS, days: $D}]; {all: run($A), current_rules_only: run($A | map(select(.cls != "PLAYER_YES_STD"))), h1: run($A | map(select(.d < "2026-12-14"))), h2: run($A | map(select(.d >= "2026-12-14")))}' CLA-361_scripts/tickets.jsonl
```

P6. Paid multiple vs posted (section 3.5): `post = 1/Π a`, `paid = 1/P`; buckets of `post/T` (1–1.25, 1.25–1.6, 1.6–2.5, 2.5–4, 4+) for T in 100/250/500/1000; count `paid >= 0.95 T`. Split at Dec 14. Rule comparison on the 63 tickets whose `target` is 100/250/500: floor rule `post >= 1/(1/T − f)` vs ratio rule `post >= 1.6 T`.

P7. Walk-forward linear price model `P = b0 + b1·A` (OLS on earlier days, posted ≥ 20x, at least 15 training tickets) vs the constant floor `P = A + f` vs `P = A`; mean absolute log error by posted size.

P8. `*PROT` YES admissibility (section 3.6): `pool_dec26_last_pregame.jsonl`, `series` contains `PROT`, side yes, bid > 0; `p = min(mid, ask)`, `km = ln(a)/ln(p)`; counts passing V8 (`p >= 0.96`) and R6 (`km >= 0.60`).

P9. Dabble feasibility (section 3.7): `legs_all.jsonl`, `size == 16`, graded, `pf` present; per slip count of legs with `pf >= 0.80`; calibration of `pf >= 0.80` legs.

P10. Slate feasibility under a per-game cap of 4 (section 3.3): per day, best 4 legs per game by `km` among ask 0.85–0.95, `a − m <= 0.015`; sum of `ln(1/a)` vs `ln(118)`, `ln(400)`, `ln(800)`.

## Golden values

- Jackknife (18 days): `kappa_real` 85–95c 0.961 (SE 0.038), 95–98c 0.767 (SE 0.113), 98c+ 0.315 (SE 0.054). 85–95 minus 95–98: 0.19 (SE 0.11). 85–95 minus 98+: 0.65 (SE 0.046).
- 95–98c split by `kappa_mid`: tight (≥ 0.80) 0.878, n 519; wide 0.665, n 504; difference 0.21 (SE 0.22); folds 0.81/0.63 and 0.97/0.70. Fillers minus tight 95–98c: 0.08 (SE 0.20).
- Reuse (ex-NCAAB, 11 days): raw −2.9 pp (SE 2.1); stratified by band × class × sport −2.3 pp (SE 1.7); halves 0.0 (SE 1.1) and −4.1 (SE 2.2).
- Paid ≥ 0.95 T when posted is 1.6–2.5 T: 100X 13/13, 250X 9/12, 500X 10/13; 1000X 1/7. Ratio rule on targeted 500X tickets: 13 of 16 meeting it paid; 0 of 13 not meeting it paid. Floor rule: only 2 of 29 met it, 11 of 27 not meeting it paid.
- `*PROT` YES Dec 26: 49 legs, 14 with `p >= 0.96`, 2 of those with `km >= 0.60`, 0 with `km >= 0.80`.
- Dabble: 2 of 67 slips had 16 legs at `pf >= 0.80`; `pf >= 0.80` legs hit 0.884 at mean `pf` 0.879 (n 121, 13 days).
