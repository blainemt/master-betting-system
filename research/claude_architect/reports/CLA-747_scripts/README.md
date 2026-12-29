# CLA-747 scripts: cross-sport transfer of the 2026-12-26 discovery "Findings" (pass 2)

Every number in `../cla-747_cross_sport_transfer_findings.md` came from inline `jq` (jq 1.7, `erf` available) run from this directory. `python3` needed approval in this runner, so `cla747_shadow.py` is an **unexecuted** prototype with a `--selftest`. No database was opened. All graded rows are dated before 2026-12-27.

## Files

| File | Rows | What |
|---|---:|---|
| `g_nba/ncaab/nfl/ncaaf/mlb/nhl.jsonl` | 344 / 2,233 / 7,504 / 311 / 6,352 / 4,535 | Normalized games `{sp,d,g,s,line,tot,fs,fm[,hm,pf,mlh,mla]}` from CLA-085/061/086/062/086/084 extracts |
| `L_<sport>.jsonl` | 3,555 / 28,995 / 97,972 / 3,234 / 69,524 / 38,841 | Ex-ante rung legs `{sp,d,g,s,c,f,k,pm,pb,y}`; counts and `pb` equal CLA-543 `legs_<sport>.jsonl` |
| `W.jsonl` | 189,995 | Test folds 1–4 (blocks 2–5) at pm ≥ 0.70: `ps`, `pl`, `hb`, `dl`, `wa`, `wb`, `ntr`, `tb` |
| `LTT_res.jsonl` / `BLTT_res.jsonl` | 192 / 192 | Set and band LTT per sport × class × fold × T |
| `KLTT_res.jsonl` | 370 | Kalshi band LTT per sport × family × side × date × T on `CLA-186_scripts/base.jsonl` |

## Normalizers (one per sport; NBA shown, others in the report section 1 field map)

```
jq -c 'select(.ou != null and .total != null and .fs != null and .fm != null and .d < "2026-12-27") | {sp:"NBA", d, g:(.id|tostring), s:2027, line:.ou, tot:.total, fs, fm}' ../CLA-085_scripts/nba_feat.jsonl > g_nba.jsonl
# NCAAB: d:.day, fs:(.sp|fabs)                     NFL: fm = home margin if sp >= 0 else −home margin, line:.tl
# NCAAF: line:.t, tot:.tp, fs:(.s|fabs), fm:(if .s <= 0 then .hm else −.hm)   MLB: fm = .m if mlc >= 0.5 else −.m, pf = fav prob
# NHL: line:null, hm:(.hg − .ag)
```

## Leg builder (run once per `g_<sport>.jsonl`; identical program)

```
jq -s -c 'def Phi: 0.5 * (1 + ((. / (2|sqrt)) | erf)); def pois($l; $k): reduce range(0; $k + 1) as $j ({t: ((0 - $l)|exp), s: 0}; .s += .t | .t = .t * $l / ($j + 1)) | .s; <RUNGS> as $R | {"NBA":100,"NCAAB":300,"NCAAF":80,"NFL":500,"MLB":1000,"NHL":1000} as $MIN | <FAMILY> as $F | def yv($g; $c; $k): <CLA-543 outcome()>; def mres($g): if $g.sp == "NHL" then $g.hm elif $g.sp == "MLB" then $g.fm else ($g.fm - $g.fs) end; def pmod($g; $c; $k; $st): <report section 2.1>; .[0].sp as $sp | sort_by(.d) | group_by(.d) | foreach .[] as $day ({nT:0, sT:0, ssT:0, sM:0, ssM:0, sTot:0, h:{}, n:{}, emit:[]}; . as $st | .emit = (if $st.nT >= $MIN[$sp] then [ <one row per game x class x rung using $st> ] else [] end) | reduce $day[] as $g (.; <update residual sums and rung hit counts>); .emit[])' g_<sport>.jsonl > L_<sport>.jsonl
```

`<RUNGS>`, `<FAMILY>` and `outcome()` are copied verbatim from `../CLA-543_scripts/cla543_cross_sport_counts.py`. The model state uses only dates strictly before the slate (state is read before the day's games update it).

## Calibrator walk-forward (`W.jsonl`)

Per sport: unique dates → 5 equal chronological blocks. Per sport × class and test block j = 1..4: training = blocks < j, binned to 0.001 on `pm`. Shift = 10 Newton steps on bins with x ≥ 0.85 (needs 50 legs). Platt = 12 Newton steps with ridge 0.01 on all training bins (pm ≥ 0.70). Hist-bin = 2-pp bins, Laplace, n ≥ 30, else raw. `tb` = in-sample training Brier at x ≥ 0.85.

## Scoring

- Paired Brier vs raw, SE clustered by game: `cd($R; m)` = mean of (B_m − B_raw), SE = sqrt(G/(G−1) Σ_g (s_g − μ n_g)²) / N.
- Shrunk shift: `pss = sg(lg(clip(pm)) + dl * ntr / (ntr + n0))`, n0 ∈ {500, 2000 (primary), 8000}.
- Selection: fit = argmin `tb`; benchmark = argmin OOS Brier of the previous fold (raw for the first).

## LTT

Wilson one-sided 95% (z 1.645), n_eff = distinct games, fixed sequence from 0.99 (set; 0.01 steps) or 0.98 (band; 2-pp bands) down to 0.80, skip under 30 games, stop at first failure. Kalshi version: cells `sp|fam|sd`, test dates from the 6th, training = all earlier dates, `x = m`.

## Golden values

| Check | Value |
|---|---|
| L_* row counts | equal CLA-543 legs_* (242,121 total) |
| MLB pm ≥ 0.85 test: legs, games, raw Brier, Δ shift, Δ shrunk (n0 2000) | 27,792; 4,232; 0.08767; −0.65e-3 (z −6.8); −0.61e-3 (z −7.9) |
| NBA unshrunk ps ≥ 0.90 gate | 1,114 legs, hit 89.8%, claimed 93.6% |
| NCAAB band-LTT T 0.90 | mean τ 0.926, marginal band 5,139 legs hit 93.4% |
| Kalshi NBA band-LTT T 0.90 | 101 of 104 cells abstain |
| NCAAB DK favourites 0.80–0.85 | 143 games, price 82.2%, won 74.8% |
