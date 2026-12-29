# CLA-623 scripts and outputs

Research only. Every input is an earlier sibling extract under `research/claude_architect/reports/`. No SQLite, `-wal`/`-shm`, network or credential source was opened. Every row is dated before 2026-12-27 (holdout sealed).

`python3` needed approval in this runner, so every number in the report came from inline `jq` (Gauss-Jordan OLS, game-clustered SE, normal-CDF Brier via `erf`).

| File | What it is | Executed? |
|---|---|---|
| `out_a_steam.json` | Pass A: DK open→close total and spread moves, and final−close, on matchup whistle `w` and foul-drawing gap (date-demeaned OLS) | yes (jq) |
| `out_a2_cells.json` | Pass A2: NO Over close+15/+20 and YES Over close−15/−20 by `w` class × total steam; spread cover of the foul-edge team by spread-steam bucket; 5 date folds | yes (jq) |
| `out_d_kalshi.json` | Pass D: real Kalshi NCAAB legs at 85c+ (width ≤ 2.5c) by foul class × Kalshi first→last quote move, hit − last mid, game-clustered | yes (jq) |
| `out_b_half.json` | Pass B: halftime. H1/H2 whistle on pre-game `w`; H2 points on close, H1 score, H1 whistle, pre-game `w`; 4-fold expanding walk-forward Brier of a 90% halftime NO Over line | yes (jq) |
| `out_c_injury.json` | Pass C: top foul drawer missing (post-game absence proxy for pre-game OUT news): team FTA residual, points vs implied, opponent fouls, DK total steam | yes (jq) |
| `cla623_foul_live_gate.py` | Shadow gate prototype (schema `cla623.foul_live.leg.v1`) | **no** |
| `a623_analysis.py` | Python twin of passes A–D (written first; superseded by the jq passes) | **no** |

## Inputs

- `CLA-344_scripts/g344.jsonl` — 1,730 lined NCAAB games with as-of foul state (`xh`, `xa`, `Lp`, `hf.g`, `af.g`), realised box (`rh`, `ra`).
- `CLA-113_scripts/games_ncaab.jsonl` — DK open/close total (`to`, `tc`), spread (`so`, `sc`, home perspective), final (`ft`), home margin (`hm`).
- `CLA-527_scripts/h_ncaab.jsonl` — per-game half splits: total fouls `w1`, `w2`, points `s1`, `s2` (s2 includes OT), close `ou`.
- `CLA-344_scripts/kl344.jsonl` + `kal_ncaab_src.jsonl` — real Kalshi NCAAB legs; joined on `gid|m|sd|thr|lm|la|hit` to get the first mid `fm`.
- `CLA-344_scripts/pl344.jsonl` — regular-player games with earlier means (`n`, `mm`, `fm` = earlier FTA mean, `it` = implied team total).

## Core jq definitions (paste inline; `jq -f` is refused in the worker runner)

```
def solve($A; $b): ($A|length) as $n
  | reduce range(0;$n) as $i ({M:$A, v:$b};
      .M[$i][$i] as $p | .M[$i] = (.M[$i]|map(./$p)) | .v[$i] = (.v[$i]/$p)
      | reduce range(0;$n) as $r (.; if $r == $i then . else .M[$r][$i] as $f | .M[$i] as $Ri | .v[$i] as $vi
          | .M[$r] = [range(0;$n) as $c | .M[$r][$c] - $f*$Ri[$c]] | .v[$r] = (.v[$r] - $f*$vi) end))
  | .v;
def uni($xs; $ys): ...univariate OLS on $-bound arrays (closure params re-evaluate per index: 100x slower)...
def dm(f): group_by(.day) | map((map(f)|add/length) as $m | map(. + {_v:(f - $m)})) | flatten | map(._v);
def Phi: (1 + (./(2|sqrt)|erf))/2;
w     = xh + xa - 2*Lp            (only when hf.g >= 3 and af.g >= 3)
class = HI if w >= 0.0381, LO if w < -0.0094 (CLA-344 November cuts), else MID
gap   = xh - xa (home), edge if |gap| >= 0.015
Kalshi steam = last mid - first mid: TOWARD >= +0.03, AWAY <= -0.03
DK total steam = tc - to: UP >= +2, DOWN <= -2;   DK spread flat = |sc - so| < 1
halftime line = base OLS(s2 ~ 1 + ou + s1) fit on earlier dates + 1.2816 * sigma
drawer out = player in team's previous game (<= 7 days earlier) with n >= 5, mm >= 20, fm >= 4.0 FTA, absent from this game
```

## Trap found

- `def uni(xs; ys)` with filter parameters re-evaluates `dm()` on every array index; the first run timed out at 120 s. Bind arrays with `$xs`/`$ys`.
