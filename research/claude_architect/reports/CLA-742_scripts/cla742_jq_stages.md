# CLA-742 jq stages (executed inline; `jq -f`, `--slurpfile`, `xargs` and `python3` were refused in this worker)

Paths are relative to `research/claude_architect/reports/`. Every program below was run inline with absolute paths. Multi-file joins pass the price tables and the leg file as separate inputs to one `jq -s` call and tell them apart by key (`src` on price rows, `leg` on leg rows).

Common definitions:

```jq
def mid: ((.ask+.bid)/2);                                         # valid-book legs only (.v)
def ph: (if .v then ((.ask+.bid)/2) else (.ask-0.01) end);        # leg p-hat used for EV
def chunks(k): . as $a | ($a|length) as $n | [range(0;k)] | map(. as $i | $a[($i*$n/k|floor):((($i+1)*$n/k)|floor)]);
def take(T): reduce .[] as $x ({s:0, L:[]}; if .s >= T then . else {s:(.s - ($x.ask|log)), L:(.L+[$x])} end) | .L;
# game-clustered z
def z: (map(.y - mid)|add) as $s | (group_by(.g)|map((map(.y-mid)|add)|.*.)|add) as $v | $s/($v|sqrt);
```

| Stage | Input | Output | Program (core) |
|---|---|---|---|
| S0 price tables | `CLA-640_scripts/t640.jsonl`; `data/real_kalshi_combos.jsonl` | `tprice_t640.jsonl` (157 Dec 1–25 tickets), `combos742.jsonl`, `tprice_d26.jsonl` (Dec 26 fills, P = stake/contracts) | `group_by(.tk)|map(.[0]|{t:(.tk|capture("-(?<s>S[0-9A-Z]+)-").s),d,tag,P,A,stake,n,src:"t640"})`; combos: `select(.event=="combo_fill" or .event=="accept_fill")`; Dec 26: `select(.sd=="2026-12-26" and .contracts>0)|{t:.S,P:(.stake/.contracts),A:.aj,src:"combo"}` |
| S1 meter replay | `CLA-735_scripts/pl735b.jsonl` | report §3 | unique valid legs `map(select(.v))|group_by(.leg)|map(.[0])`; `act(e)`: ADD if mid ≥ ask^(1−e), ADD_COSTED if 1 − mid/ask^(1−e) ≤ 0.02, else REJECT_COST; cells by e ∈ {0.09, 0.19, 0.32, 0.415} |
| S2 settlements | `data/real_kalshi_combos.jsonl` | `settle742.jsonl` | `select(.event=="settlement" and slate in Dec 21–26)`; count `n_missed==1`, `revenue>0`; completeness via `graded_complete`, `n_unfinalized` |
| S3 ticket table | S0 + pl735b | `tickets742.jsonl` | join on S-code; Π ask over legs equals ticket A to 1e-12 on all 229 priced tickets |
| S4 K-split | S0 + pl735b | `ksplit742.jsonl` | ticker-sorted contiguous chunks; part price `A_i·max(1.05, r·(A/A_i)^e)`, `r = P/A`; K applied only when n ≥ 2K; realized = Σ payout of parts with no miss; EV = Σ Π ph × payout |
| S5 coupling | pl735b | report §7 | per group: m misses, E = Σ(1−mid), V = Σ mid(1−mid), C = (Σσ)² − Σσ²; D = Σ(m−E)²/ΣV; ρ = (Σ(m−E)² − ΣV)/ΣC; z on w = (m−E)² − V |
| S6 calibration bins | pl735b | report §8 | width, κ̂ = ln mid/ln ask, mid bins |
| S7 walk-forward haircuts | pl735b | report §8.2 | unique legs, first occurrence by date; train Dec 3–17, test Dec 18–26; Brier of mid vs mid + train bias |
| S8 EV decomposition | `ksplit742.jsonl` | report §5 | ln EV/$ = ln(Π ph · posted) − ln r; spread share = Σ first / Σ both |
| S9 half-multiplier subsets | S0 + pl735b | `halftrim742.jsonl` | target T = ½·Σ ln(1/ask); orders: κ̂ asc, ph desc, ticker, ask asc; `take(T)`; e = 0.19 floored price |
| S10 receipts | `data/real_bets/2026-12-26_*.json` (37 files listed explicitly) | `receipts_d26_audit.jsonl` | `.chosen_quote.id as $c | (.rfq_attempts|map(.quotes)|add) as $q | {cy:([$q[]|select(.id==$c)|.yes_price][0]), miny:($q|map(.yes_price)|min), pp:.protected_picks}` |
