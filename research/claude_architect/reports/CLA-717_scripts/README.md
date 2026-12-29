# CLA-717 scripts: leg-selection rules from the CLA-693 follow-through

All passes are inline `jq -s` over reused row files (no new extracts, no SQLite, no network).
`python3` was gated in this runner, so `cla717_leg_selector.py` is **unexecuted**; run
`python3 cla717_leg_selector.py --self-check` before any use.

## Inputs

| File | What | Rows |
|---|---|---:|
| `../CLA-685_scripts/e685.jsonl` | tracker legs, first/last pre-tip quote, outcome `y` (Dec 3–26) | 32,356 |
| `../CLA-641_scripts/tl_lead.jsonl` | placed ticket-legs with fill ask, outcome, protected flag, lead (Dec 1–25) | 9,761 |
| `/workspace/master-betting/data/prewarm_pool/latest_pool.json` | Dec 28 08:10 PT pool, quotes and labels only (no outcomes) | 235 legs |

Holdout: no outcome for any game on or after Dec 27 was read.

## Outputs

| File | Pass |
|---|---|
| `p1_dependence.json` | P1: residual correlation within game / player / market, by sport |
| `p1b_ncaab_class_pairs.json` | P1b: NCAAB within-game class pairs |
| `p1c_nba_nhl_pairs.json` | P1c: NBA/NHL same player same market, same player other market, teammates, opponents |
| `p1d_halves.json` | P1d: H1 (≤ Dec 14) vs H2 stability of the P1 cells that set caps |
| `p2_wf_inclusion.json` | P2: expanding-window walk-forward of learned class×band inclusion lists (15 test dates) |
| `p3_mult_eff.json` | P3: placed-leg hit vs ask and R10 by sport × class × ask band × phase |
| `p3b_tracker_R10_by_band.json` | P3b: tracker hit vs ask, kappa and R10 by ask band, H1/H2 |
| `p4_pool_ladder_feasibility.json` | P4: Dec 28 pool, clean-set supply and greedy ladder reach |
| `p4b_tracker_slate_reach.json` | P4b: tracker slates, safest-first 3 per game |
| `p4c_sweetspot_slate_reach.json` | P4c: tracker slates, 86–93¢ legs, 1 per player, 3 per game |
| `p4d_sweetspot_nba5_nhl1team.json` | P4d: same with NBA ≤ 5 per game and NHL ≤ 1 per team |
| `p4e_pool_kappa.json` | P4e: kappa distribution of the clean Dec 28 pool |
| `p5_dabble_caps.json`, `p5b_dabble_caps_paired.json` | P5: Dabble 16 per-game cap variants (paired on common full slates) |
| `p6_f2_decomp.json` | P6: F2 `NBA_UP_FROM_90` by market × side and by last-quote lead |

## Definitions used in every pass

- residual `r = (1 − y) − (1 − m1)` (miss minus expected miss); `v = m1(1 − m1)`.
- pairwise residual correlation in a group: `Σ_{i≠j} r_i r_j / Σ_{i≠j} √(v_i v_j)`, computed as
  `((Σr)² − Σr²) / ((Σ√v)² − Σv)`; cross-level cells are differences of nested sums (game − team − player);
  SE is the ratio-estimator SE over groups, `√Σ_g (num_g − ρ·den_g)² / Σ_g den_g`.
- `kappa = ln(ask / p_use) / (−ln ask)` (hidden cost per unit of log-multiplier).
- `R10 = exp(ln 10 · (ln hit − ln ask) / (−ln ask))` = realized ÷ priced probability per 10× of multiplier.
  When the mid is calibrated, `R10 ≈ 10^(−kappa)`.
- Team side for NHL/NBA player legs: `A` when the player code's first 3 letters equal the game code's first 3
  letters, else `B` (approximate; mislabels a few 2-letter team codes).

## Program bodies (as run; paths absolute in the runner)

P1 (by sport; NCAAB grouped as one sport):
```
jq -s -c 'def r: ((1-.y) - (1-.m1)); def v: (.m1*(1-.m1));
def agg(f): group_by(f) | map({k:length, sr:(map(r)|add), sr2:(map(r*r)|add), sq:(map(v|sqrt)|add), sv:(map(v)|add)}) | map(.num=(.sr*.sr-.sr2) | .den=(.sq*.sq-.sv));
def rho(a): (a|map(.num)|add) as $n | (a|map(.den)|add) as $d | {groups:(a|map(select(.k>1))|length), pairs_w:$d, rho:(if $d>0 then $n/$d else null end), se:(if $d>0 then ((a|map(pow(.num - ($n/$d)*.den;2))|add)|sqrt)/$d else null end)};
map(select(.ok1 and .m1>=0.85 and .m1<=0.995) | .pid = (.l|split("-")|.[2]|split(":")|.[0]) | .grp = (if (.cls|test("^ncaab")) then "ncaab" else .s end))
| group_by(.grp) | map(. as $a | ($a|agg(.g)) as $G | ($a|agg(.g+"|"+.pid)) as $P | ($a|agg(.g+"|"+.mk)) as $M |
  {sport:$a[0].grp, n:length, games:($a|map(.g)|unique|length), game: rho($G), same_player_or_team: rho($P), same_market_in_game: rho($M),
   cross_player_same_game: ((($G|map(.num)|add) - ($P|map(.num)|add)) as $n | (($G|map(.den)|add) - ($P|map(.den)|add)) as $d | {rho:($n/$d), pairs_w:$d})})' e685.jsonl
```

P1b/P1c/P1d use the same `r`, `v`, `st(a) = {sr, sq, sr2, sv}` and `within(s) = {num: sr²−sr2, den: sq²−sv}`;
cross-class pairs use `num = 2·sr_A·sr_B`, `den = 2·sq_A·sq_B`. P1c splits each game by `.tm`, `.pid` and
`.pid+"|"+.mk` and differences the nested sums. P1d repeats the P1c/P1b cells per `.h`.

P2 (walk-forward):
```
bands on m1: 85-90 / 90-93 / 93-96 / 96-99.5; cell = cls|band; legs ok1, 0.85 ≤ m1 ≤ 0.995.
for each test date t ≥ 2026-12-10: training = all legs with d < t;
  selA(cell) = n_train ≥ 100 and mean(y − a1)_train ≥ 0;  selM(cell) = n_train ≥ 100 and mean(y − m1)_train ≥ 0
test stats: n, games, hit, ask, mid, hit − ask (pp) with game-clustered SE, Brier vs m1.
arms: learned_on_ask, learned_on_mid, fixed m1 ≥ 0.90, and their intersections.
```

P3 (placed legs): `tl_lead` rows with `hit` and `a` non-null, `0.85 ≤ a < 1`; class = PROT_yes / line_yes /
line_no / prop_yes / prop_no (line = series matches SPREAD|TOTAL|GAME|TEAMTOTAL); ask band 85-90 / 90-96 / 96+;
phase = pre (`lead > 0`), live, unk; cells with ≥ 40 rows; SE clustered by `g`.

P3b (tracker): ask bands 85-88 / 88-91 / 91-94 / 94-97 / 97-99.5 on `a1`; groups NBA+NHL props vs NCAAB.

P4: pool legs, `elig(floor)` = not NCAAB, pregame, width ≤ 0.05, bid ≥ 0.30, PROT YES ask ≥ 0.96, no
unprotected YES prop, `p_use = min(mid, model_p if prob_source == "model")` ≥ floor; greedy safest-first
(`p_use` descending) with ≤ 3 legs per game until `Σ −ln ask ≥ ln M`.

P4b–P4d (tracker slates, non-NCAAB, ok1): per date, one leg per (game, player) — P4b the highest `m1`, P4c/P4d the
ask closest to 0.895 inside 0.86–0.93 — then per-game caps (P4b/P4c 3; P4d NBA 5, NHL one per team side).

P5: per date, legs ok1 with 0.80 ≤ m1 ≤ 0.97, ranked by `m1`, one leg per (game, player) (NCAAB: per ticker),
per-game cap 1 / 2 / 4, top 16; compared on dates where every variant filled 16.

P6: NBA, ok0 and ok1, 0.90 ≤ m0 ≤ 0.99; rose = `m1 − m0 ≥ 0.02`, flat = `|m1 − m0| < 0.02`; by `mk|sd` and by `lead1`.
