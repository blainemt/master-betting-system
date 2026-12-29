# CLA-491 scripts (follow-through on CLA-458, booster-engine blueprint post-mortem)

All numbers come from single-line inline `jq` programs run from `/workspace/master-betting` on Dec 27, 2026, 11:33–11:50 PM PT. `python3` needed approval in this runner and was not used. `cla491_lint_v2.py` is an **unexecuted** port with a `--selftest` that asserts the golden values below. No SQLite database, order, RFQ, daemon or production file was touched. No game dated Dec 27, 2026 or later was read: `D26LATE_BIG_PROT_5`, which holds Dec 27 legs, is not in the CLA-459 source.

| File | Built from | Contents |
|---|---|---|
| `tk491_d26.jsonl` | `CLA-459_scripts/d26_legs.jsonl` (itself from `CLA-453_scripts/shadow_cla453_dec26.jsonl`) | 38 Dec 26 tickets in the `tk458` layout: `{tk, d, tag, win, n_missed, priced, legs:[{t, sp, sd, a, y, g, ser, w, c}]}`. `a` = CLA-459 `a2` (ask, or the mean ask of the same ticker+side on other Dec 26 tickets); `w` = placement window (`day` before 4:30 PM, `eve_pre`, `post` after 6:36 PM); `c` = the CLA-458 `comp` component. 34 tickets are fully priced. |
| `results.jsonl` | `tk458.jsonl`, `tk491_d26.jsonl`, `CLA-295_scripts/wf_plc.jsonl` | Every table in the report, one block per row (`block` field). |
| `cla491_lint_v2.py` | — | Shadow lint v2, the rule evaluator with random-drop null and slate-clustered z, and the fixed classifier. Unexecuted. |

## Programs

**Dec 26 table:** `jq -c 'fromjson? // empty' CLA-459_scripts/d26_legs.jsonl | jq -s -c 'def comp: <CLA-458 comp>; group_by(.ticket) | map({tk:.[0].ticket, d:"2026-12-26", tag:.[0].ticket_tag, win:(map(.win)|unique|join(",")), n_missed:(map(select(.y==0))|length), priced:(all(.[]; .a2!=null)), legs:map({t:.ticker, sp:.sport, sd:.side, a:.a2, y, g:.game, ser:.series, w:.win} | . + {c:comp})}) | .[]'`

**Rule replay with random-drop null** (same body for both files). Additions to the CLA-458 `run`:
- `rnull($n;$m;$k)` = Π_{i<k} (n−m−i)/(n−i), or 0 if k > n−m. This is the exact chance that k legs kept at random from a ticket with n legs and m misses are all hits.
- `h5` keeps the highest-ask game-level leg (`^C1_|^A_`) per game.
- `cap1`/`capK` walk the tickets in file order (or reversed) with a per-slate `seen` count keyed by `d|ticker|side`.
```
def rnull($n;$m;$k): if $k > ($n-$m) then 0 else reduce range(0;$k) as $i (1; . * (($n-$m-$i)/($n-$i))) end;
... reduce .[] as $tk ({seen:{}, out:[]}; ($tk.legs|map(select(veto($r)|not))) as $k0 | (if ($r|index("h5")) then ($k0|h5) else $k0 end) as $k1 | .seen as $s | (if ($r|index("cap1")) then ($k1|map(select(($s[$tk.d+"|"+.t+"|"+.sd]//false)|not))) else $k1 end) as $k | .seen = ($s + ($k|map({key:($tk.d+"|"+.t+"|"+.sd), value:true})|from_entries)) | .out += [{n:($k|length), m:($k|map(1-.y)|add // 0), pa:(Π .a), rn:rnull($tk.legs|length; $tk.legs|map(1-.y)|add; $k|length)}]) | .out | map(select(.n>0)) | ...
```

**Clustered z:** group the kept tickets by `d` (Dec 1–25) or by wave (the tag with its rung suffix stripped, Dec 26). Then z = Σ_g (clean_g − Σpa_g) / sqrt(Σ_g (clean_g − Σpa_g)²).

**Overdispersion:** take `wf_plc.jsonl` rows with `kind=="leg"`, `cls=="prop_no_ceiling"`, sport not NCAAB and ask 0.80–0.99. Group them by `d|series`, `gk|series` or `d|sport`, keeping cells with at least 2 legs. Then VR = Σ S² / Σ V, where S = Σ(y−a) and V = Σ a(1−a).

**Safest-first builder:** for each slate, take the unique compliant legs (R7 or R8 vetoes removed, ask from the floor up to 0.99) and sort them by ask, highest first. Add legs one per player (`game|ticker segment 3`; game lines keyed by series) until the ask product is ≤ 1/rung. A rung counts as reached only if the product actually gets there.

## Golden values (selftest)

- tk458 R7: 193 tickets, 22 clean, 16.88 expected at the ask, random-drop null 12.77, date-clustered z 0.53.
- tk458 R0: 215 / 1 / 6.93; R8: 193 / 25 / 19.35 / null 15.08 (matches CLA-458 `res_cf_rules`).
- tk491 R7: 33 tickets, 10 clean, 7.06 expected, null 1.01, wave-clustered z 1.57.
- Overdispersion: slate×series VR 0.998 (126 cells, 3,163 legs); game×series VR 1.03 (580 cells).
