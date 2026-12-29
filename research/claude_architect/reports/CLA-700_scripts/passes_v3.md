# CLA-700 analysis passes (verbatim bodies as run, Dec 28 2026, 07:32–07:38 PT)

All passes are one-line inline `jq` programs (python3 needs approval in this runner; `jq -f` is refused).
Working directory for the j650 passes: `/workspace/master-betting/research/claude_architect/reports`.
Inputs: `CLA-650_scripts/j650.jsonl` (10,953 ticket-leg rows, 277 tickets, games Dec 3–26),
`/workspace/master-betting/data/prewarm_pool/pool_20261226T*.json` (22 pools, 4,012 legs),
`/workspace/master-betting/data/raw/nba_v2/scoreboard/2026-12-26.json` (schedule fields only: `shortName`, `date`).
No Dec 27+ result was opened. Dec 27 games appear in the Dec 26 pools only as pre-game quotes.

Shared definitions: unique contract = earliest placement per `tk+sd`; band 0.80 ≤ a ≤ 0.99; NCAAB excluded;
in-game = `lead <= 0`. `qc` classes in j650: TIGHT = width 0.01–0.04 (bid ≥ 0.76 observed), WIDE_5_7C = 0.05–0.07,
WIDE_BID_BACKED = 0.08–0.42, EMPTY_BOOK, NO_BID, OUT_OF_BAND. "ONESIDED" below = everything not TIGHT or WIDE_5_7C.

---

## Q0 — quote-shape fields on in-game unique legs

```
jq -s -c '[.[] | select(.lead!=null and .a!=null and .y!=null and .a>=0.80 and .a<=0.99 and .sport!="ncaab")] | group_by(.tk+.sd) | map(min_by(.ts)) | map(select(.lead<=0)) | {n:length, qc:(group_by(.qc)|map([.[0].qc, length])), bnull:(map(select(.b==null))|length), midnull:(map(select(.mid==null))|length), spread:(map(select(.b!=null)|.a-.b)|sort|[.[0], .[length/4|floor], .[length/2|floor], .[3*length/4|floor], .[-1]])}' CLA-650_scripts/j650.jsonl
```
Output: n 436; qc EMPTY_BOOK 18, NO_BID 2, TIGHT 340, WIDE_5_7C 53, WIDE_BID_BACKED 23; bid null 2, mid null 2; width quantiles 0.01 / 0.01 / 0.02 / 0.04 / 0.94.

## Q1 — residual vs ask and vs mid by phase × quote class

```
jq -s -c 'def cl(f): (length) as $n | if $n==0 then null else (map(f)|add/$n) as $m | (group_by(.game)|map((map(f)|add) - (length*$m))|map(.*.)|add|sqrt/$n) as $se | {n:$n, g:(map(.game)|unique|length), hit:((map(.y)|add/$n)*1000|round/1000), ask:((map(.a)|add/$n)*1000|round/1000), r:($m*1000|round/10), z:(if $se>0 then ($m/$se*100|round/100) else null end)} end; [.[] | select(.lead!=null and .a!=null and .y!=null and .a>=0.80 and .a<=0.99 and .sport!="ncaab")] | group_by(.tk+.sd) | map(min_by(.ts)) | map(. + {ph:(if .lead<=0 then "live" else "pre" end), q2:(if .qc=="TIGHT" then "TIGHT" elif .qc=="WIDE_5_7C" then "WIDE" else "ONESIDED" end)}) | group_by([.ph,.q2]) | map({ph:.[0].ph, q:.[0].q2, vs_ask:cl(.y-.a), vs_mid:(map(select(.mid!=null))|cl(.y-.mid)), mid:(map(select(.mid!=null))|if length>0 then (map(.mid)|add/length*1000|round/1000) else null end), w:(map(select(.b!=null))|if length>0 then (map(.a-.b)|add/length*1000|round/1000) else null end)})' CLA-650_scripts/j650.jsonl
```
Output (r in pp):

| phase | shape | n | games | hit | ask | r vs ask (z) | r vs mid (z) | mean mid | mean width |
|---|---|---|---|---|---|---|---|---|---|
| live | TIGHT | 340 | 30 | 0.871 | 0.888 | −1.7 (−0.88) | −0.9 (−0.45) | 0.879 | 0.017 |
| live | WIDE | 53 | 14 | 0.811 | 0.897 | −8.5 (−1.83) | −5.7 (−1.22) | 0.868 | 0.057 |
| live | ONESIDED | 43 | 22 | 0.814 | 0.906 | −9.2 (−1.70) | +12.1 (1.44; mid meaningless, 41 legs) | 0.684 | 0.444 |
| pre | TIGHT | 2,414 | 136 | 0.896 | 0.890 | +0.6 (0.79) | +1.5 (1.97) | 0.881 | 0.018 |
| pre | WIDE | 304 | 44 | 0.829 | 0.887 | −5.8 (−2.48) | −3.0 (−1.29) | 0.859 | 0.056 |
| pre | ONESIDED | 259 | 28 | 0.884 | 0.903 | −1.9 (−0.96) | +10.8 (1.45; 175 legs) | 0.755 | 0.309 |

## Q2 — walk-forward live price arms (test dates = in-game dates after the first two)

```
jq -s -c '[.[] | select(.lead!=null and .a!=null and .y!=null and .a>=0.80 and .a<=0.99 and .sport!="ncaab")] | group_by(.tk+.sd) | map(min_by(.ts)) | map(select(.lead<=0)) | map(. + {tq:(.qc=="TIGHT" and .mid!=null)}) | map(. + {base:(if .tq then .mid else .a end)}) | . as $L | ($L|map(.d)|unique) as $D | [$D[2:][] as $d | ($L|map(select(.d < $d))) as $E | ($E|map(select(.tq))) as $ET | ($E|map(select(.tq|not))) as $EN | ((($ET|map(.base-.y)|add) // 0)/(($ET|length)+20)) as $ht | ((($EN|map(.base-.y)|add) // 0)/(($EN|length)+20)) as $hn | (($E|map(.a-.y)|add)/(($E|length)+20)) as $h | $L[] | select(.d==$d) | . + {p0:.a, p1:(.a-0.05), p2:.base, p3:(.base - (if .tq then $ht else $hn end)), p4:(.a-$h), p5:(if .tq then .mid else .a-0.05 end), p6:(if .tq then .base-$ht else .a-0.05 end)}] | . as $T | ($T|length) as $n | {n:$n, g:($T|map(.game)|unique|length), tight:($T|map(select(.tq))|length), hit:($T|map(.y)|add/$n), arms:(["p1","p2","p3","p4","p5","p6"] | map(. as $k | ($T|map(. as $r | {game:$r.game, dd:((($r.y-$r.a)*($r.y-$r.a)) - (($r.y-$r[$k])*($r.y-$r[$k])))})) as $R | ($R|map(.dd)|add/$n) as $m | ($R|group_by(.game)|map((map(.dd)|add) - (length*$m))|map(.*.)|add|sqrt/$n) as $se | {arm:$k, mp:($T|map(.[$k])|add/$n*1000|round/1000), dB:($m*100000|round/100000), t:($m/$se*100|round/100), brier:($T|map((.y-.[$k])*(.y-.[$k]))|add/$n*10000|round/10000)})), brier_ask:($T|map((.y-.a)*(.y-.a))|add/$n*10000|round/10000)}' CLA-650_scripts/j650.jsonl
```
Output: 360 test legs, 27 games, 284 tight, hit 0.842, Brier at ask 0.1339.

| arm | definition | mean p | ΔBrier | t | Brier |
|---|---|---|---|---|---|
| p1 | ask − 0.05 (CLA-677 L1′) | 0.838 | +0.00209 | 1.18 | 0.1319 |
| p2 | tight mid, else ask | 0.881 | +0.00038 | 1.16 | 0.1336 |
| p3 | base − WF haircut by shape | 0.880 | +0.00115 | 1.33 | 0.1328 |
| p4 | ask − WF pooled haircut | 0.877 | +0.00065 | 0.97 | 0.1333 |
| **p5** | **tight mid, else ask − 0.05** | 0.870 | **+0.00238** | **2.54** | **0.1316** |
| p6 | tight mid − WF tight haircut, else ask − 0.05 | 0.876 | +0.00201 | 1.94 | 0.1319 |

## Q3 — tight in-game legs vs mid by band, sport, width, minutes since tip; LODO

```
jq -s -c 'def cl(f): (length) as $n | if $n==0 then null else (map(f)|add/$n) as $m | (group_by(.game)|map((map(f)|add) - (length*$m))|map(.*.)|add|sqrt/$n) as $se | {n:$n, g:(map(.game)|unique|length), hit:((map(.y)|add/$n)*1000|round/1000), p:((map(.a)|add/$n)*1000|round/1000), r:($m*1000|round/10), z:(if $se>0 then ($m/$se*100|round/100) else null end)} end; [.[] | select(.lead!=null and .a!=null and .y!=null and .a>=0.80 and .a<=0.99 and .sport!="ncaab")] | group_by(.tk+.sd) | map(min_by(.ts)) | map(select(.lead<=0)) | map(. + {tq:(.qc=="TIGHT" and .mid!=null)}) | . as $L | ($L|map(select(.tq))) as $T | ($L|map(select(.tq|not))) as $N | {tight_band:($T|group_by(if .mid>=0.96 then 4 elif .mid>=0.90 then 3 elif .mid>=0.85 then 2 else 1 end)|map({b:(if .[0].mid>=0.96 then "96+" elif .[0].mid>=0.90 then "90-96" elif .[0].mid>=0.85 then "85-90" else "80-85" end), c:(map(.a=.mid)|cl(.y-.a))})), tight_sport:($T|group_by(.sport)|map({s:.[0].sport, c:(map(.a=.mid)|cl(.y-.a))})), tight_w:($T|group_by(.a-.b > 0.015)|map({w2plus:(.[0].a-.[0].b > 0.015), c:(map(.a=.mid)|cl(.y-.a))})), tight_tip:($T|group_by(if .lead > -20 then 1 elif .lead > -60 then 2 else 3 end)|map({t:(if .[0].lead > -20 then "0-20" elif .[0].lead > -60 then "20-60" else "60+" end), c:(map(.a=.mid)|cl(.y-.a))})), tight_lodo:($T|map(.d)|unique|map(. as $d | ($T|map(select(.d!=$d))|map(.a=.mid)|cl(.y-.a)|.z))), non_lodo:($N|map(.d)|unique|map(. as $d | ($N|map(select(.d!=$d))|cl(.y-.a)|.z))), non_dates:($N|map(.d)|unique|length), non_sport:($N|group_by(.sport)|map({s:.[0].sport, c:cl(.y-.a)})), non_cls:($N|group_by(.cls)|map({k:.[0].cls, n:length}))}' CLA-650_scripts/j650.jsonl
```
Output (tight, vs mid): 80–85 81 legs −1.1 (z −0.27); 85–90 138 −1.9 (−0.78); 90–96 121 0.926 vs 0.921 +0.4 (0.19); no tight in-game leg with mid ≥ 0.96.
NBA 288 −1.1 (−0.51); NFL 33 −2.2 (−0.96); NHL 19 +5.0 (0.61). Width 1c 200 −1.0; 2–4c 140 −0.7.
Since tip 0–20 125 −1.7; 20–60 119 −2.5; 60+ 96 +2.1. Tight LODO z −0.77 … −0.11 (8 dates).
Non-tight (vs ask) LODO z −2.76 … −1.48 (7 dates); NBA 64 −10.1 (−2.13), NFL 7 −4.0, NHL 25 −6.8 (−0.95).
Non-tight classes: PROP_CEILING_NO 38, PROT_FLOOR_YES 19, STD_PROP_YES 18, TAIL_TOTAL_NO 12, ALT_SPREAD_NO 5, MONEYLINE_NO 2, MONEYLINE_YES 1, SPREAD_YES 1.

## Q4 — floor on ask vs floor on tight mid; tight in-game vs pregame; chronological halves

(First attempt failed to compile: an `as` binding inside an object value; this is the body that ran.)
```
jq -s -c 'def cl(f): (length) as $n | if $n==0 then null else (map(f)|add/$n) as $m | (group_by(.game)|map((map(f)|add) - (length*$m))|map(.*.)|add|sqrt/$n) as $se | {n:$n, g:(map(.game)|unique|length), hit:((map(.y)|add/$n)*1000|round/1000), r:($m*1000|round/10), z:(if $se>0 then ($m/$se*100|round/100) else null end)} end; [.[] | select(.lead!=null and .a!=null and .y!=null and .a>=0.80 and .a<=0.99 and .sport!="ncaab")] | group_by(.tk+.sd) | map(min_by(.ts)) | map(. + {tq:(.qc=="TIGHT" and .mid!=null), live:(.lead<=0)}) | . as $A | ($A|map(select(.live))) as $L | ($L|map(.d)|unique) as $D | ($D|length/2|floor) as $h | {floor_ask90:($L|map(select(.a>=0.90))|cl(.y-.a)), floor_ask90_nom:($L|map(select(.a>=0.90))|map(.a)|add/length), floor_tightmid90:($L|map(select(.tq and .mid>=0.90))|cl(.y-.mid)), floor_tightmid90_nom:($L|map(select(.tq and .mid>=0.90))|map(.mid)|add/length), ask90_dropped_by_mid:($L|map(select(.a>=0.90 and ((.tq and .mid>=0.90)|not)))|cl(.y-.a)), did_tight_live:($A|map(select(.tq and .live))|cl(.y-.mid)), did_tight_pre:($A|map(select(.tq and (.live|not)))|cl(.y-.mid)), early_dates:$D[0:$h], tight_early:($L|map(select(.tq and .d < $D[$h]))|cl(.y-.mid)), tight_late:($L|map(select(.tq and .d >= $D[$h]))|cl(.y-.mid)), non_early:($L|map(select((.tq|not) and .d < $D[$h]))|cl(.y-.a)), non_late:($L|map(select((.tq|not) and .d >= $D[$h]))|cl(.y-.a)), non_all:($L|map(select(.tq|not))|cl(.y-.a)), non_all_ask:($L|map(select(.tq|not))|map(.a)|add/length)}' CLA-650_scripts/j650.jsonl
```
Output:
- Floor ask ≥ 0.90 (in-game): 205 legs, 36 games, hit 0.878 vs nominal 0.926 (−4.8, z −2.28).
- Floor tight mid ≥ 0.90: 121 legs, 25 games, 0.926 vs 0.921 (+0.4, z 0.19).
- Admitted by the ask floor but dropped by the tight-mid floor: 84 legs, 29 games, 0.810 (−11.2 vs ask, z −2.52).
- Tight vs mid: in-game 340 −0.9 (z −0.45); pregame 2,414 +1.5 (z 1.97).
- Halves (early = Dec 8, 10, 16, 17): tight early 90 legs +4.4 (1.91), tight late 250 −2.8 (−1.14); non-tight early 35 −3.6 (−0.66), late 61 −11.8 (−2.41).
- Non-tight all: 96 legs, 29 games, 0.813 vs ask 0.901 (−8.8, z −2.39).

## Q5 — in-game legs by family × quote shape

```
jq -s -c 'def cl(f): (length) as $n | if $n==0 then null else (map(f)|add/$n) as $m | (group_by(.game)|map((map(f)|add) - (length*$m))|map(.*.)|add|sqrt/$n) as $se | {n:$n, g:(map(.game)|unique|length), hit:((map(.y)|add/$n)*1000|round/1000), r:($m*1000|round/10), z:(if $se>0 then ($m/$se*100|round/100) else null end)} end; def fam: if (.cls=="PROT_FLOOR_YES") then (if .a>=0.96 then "prot96" else "prot_lt96" end) elif (.cls=="TAIL_TOTAL_NO" or .cls=="ALT_SPREAD_NO") then "booster_no" elif .cls=="PROP_CEILING_NO" then "prop_no" elif .cls=="STD_PROP_YES" then "unprot_yes" else "other" end; [.[] | select(.lead!=null and .a!=null and .y!=null and .a>=0.80 and .a<=0.99 and .sport!="ncaab")] | group_by(.tk+.sd) | map(min_by(.ts)) | map(select(.lead<=0)) | map(. + {tq:(.qc=="TIGHT" and .mid!=null), f:fam}) | group_by([.f, .tq]) | map({f:.[0].f, tight:.[0].tq, vs_ask:cl(.y-.a), vs_mid:(if .[0].tq then cl(.y-.mid) else null end)})' CLA-650_scripts/j650.jsonl
```
Output (in-game; pp vs ask, and vs mid for tight):

| family | tight n (g) | tight vs mid (z) | non-tight n (g) | non-tight vs ask (z) |
|---|---|---|---|---|
| booster_no | 44 (10) | −1.8 (−0.50) | 17 (12) | −3.6 (−0.45) |
| prop_no | 150 (21) | −0.8 (−0.29) | 38 (11) | −10.5 (−1.99) |
| prot_lt96 | 31 (5) | −3.0 (−0.51) | 19 (4) | −5.8 (−1.04) |
| unprot_yes | 78 (22) | +1.3 (0.42) | 18 (9) | −17.1 (−2.00) |
| other | 37 (9) | −3.2 (−0.35) | 4 (4) | +7.8 (4/4 hit; z not meaningful) |

## Q6 — ticket-level counts of in-game tight / non-tight legs (no band filter)

```
jq -s -c '[.[] | select(.lead!=null and .a!=null and .y!=null and .sport!="ncaab")] | group_by(.ticket) | map({t:.[0].ticket, tag:.[0].tag, d:.[0].d, n:length, il:(map(select(.lead<=0))|length), ilt:(map(select(.lead<=0 and .qc=="TIGHT"))|length), iln:(map(select(.lead<=0 and .qc!="TIGHT"))|length), pn:(map(select(.lead>0 and .qc!="TIGHT"))|length)}) | {tickets:length, with_il:(map(select(.il>0))|length), il_tot:(map(.il)|add), iln_tot:(map(.iln)|add), ilt_tot:(map(.ilt)|add), tickets_with_iln:(map(select(.iln>0))|length), pn_tot:(map(.pn)|add), tickets_with_pn:(map(select(.pn>0))|length), legs:(map(.n)|add), dec26:(map(select(.d=="2026-12-26" and .il>0))|map({tag, n, il, iln}))}' CLA-650_scripts/j650.jsonl
```
Output: 192 tickets (6,670 ticket-leg rows); 42 with in-game legs; 769 in-game ticket-leg rows (528 tight, 241 non-tight); 33 tickets carry non-tight in-game legs; 1,575 pregame non-tight rows on 136 tickets; no Dec 26 ticket had an in-game leg.

## Q7 — j650 quote-class width bounds

```
jq -s -c '[.[] | select(.a!=null and .b!=null)] | group_by(.qc) | map({qc:.[0].qc, n:length, wmin:(map(.a-.b)|min*1000|round/1000), wmax:(map(.a-.b)|max*1000|round/1000), bmin:(map(.b)|min)})' CLA-650_scripts/j650.jsonl
```
Output: TIGHT 6,639 rows width 0.01–0.04, bid ≥ 0.76; WIDE_5_7C 938 0.05–0.07; WIDE_BID_BACKED 203 0.08–0.42; EMPTY_BOOK 253 0.62–0.94; OUT_OF_BAND 1,123.

---

## A1 — Dec 26 pool summary

```
cat /workspace/master-betting/data/prewarm_pool/pool_20261226T*.json | jq -n -c '[inputs | . as $P | .legs[] | . + {gen:$P.generated_pt}] | {n:length, pools:(map(.gen)|unique|length), src:(group_by(.start_source)|map([.[0].start_source, length])), phase:(group_by(.phase)|map([.[0].phase, length])), sport:(group_by(.sport)|map([.[0].sport,length])), gen_sample:(map(.gen)|unique|.[0:3]), start_sample:(.[0]|{start_utc, sharp_commence_utc, occurrence_utc, start_source, phase, side_ask, side_bid, spread})}'
```
Output: 4,012 legs, 22 pools (19:19–23:53 PT). start_source: none 505, kalshi_occurrence_datetime(unreliable) 45, odds_api_commence 3,462. Phase: live 214, pregame 3,798. NBA 2,001, NFL 1,375, NHL 624, NCAAF 12.

## A2 — phase recomputed at build and +15 min; Kalshi occurrence vs Odds API commence

```
cat /workspace/master-betting/data/prewarm_pool/pool_20261226T*.json | jq -n -c 'def ep: if . == null then null else (.[0:19]+"Z"|fromdateiso8601) end; def gep: (.[0:19]+"Z"|fromdateiso8601) + 28800; [inputs | . as $P | .legs[] | . + {g:($P.generated_pt|gep)}] | map(. + {s:(.start_utc|ep), src:(.start_source // "none")} | . + {m0:(if .s then ((.s - .g)/60) else null end)} | . + {ph_re:(if .m0==null then "unknown" elif .m0 >= 2 then "pregame" else "live" end), ph15:(if .m0==null then "unknown" elif .m0 >= 17 then "pregame" else "live" end), tight:(.side_bid != null and .side_ask != null and .side_bid >= 0.30 and (.side_ask - .side_bid) <= 0.0501)}) | {by_src_phase:(group_by([.src,.phase])|map({src:.[0].src, ph:.[0].phase, n:length, re_live:(map(select(.ph_re=="live"))|length), live_at_15:(map(select(.ph15=="live"))|length), tight:(map(select(.tight))|length), m0_med:(map(.m0)|sort|.[length/2|floor]|if . then round else . end)})), live_rank_vs_ask:(map(select(.phase=="live" and .rank_p!=null and .side_ask!=null))|{n:length, mean_diff:(map(.rank_p - .side_ask)|add/length)}), kalshi_vs_sharp:(map(select(.sharp_commence_utc!=null and .occurrence_utc!=null))|map(((.occurrence_utc|ep) - (.sharp_commence_utc|ep))/3600)|{n:length, hist:(group_by(round)|map([.[0]|round, length]))})}'
```
Output: on the pool's own start_utc, 0 pregame-labelled legs are live at build, 54 go live within 15 min (Kalshi 5, none 8, odds_api 41). Live legs rank_p − ask = 0 on all 188 (rank by live ask). Kalshi occurrence − Odds API commence: 3,462 legs, all round to 3 h (mean 2.83 h).

## A3 — Kalshi-clock and none-source legs

```
cat /workspace/master-betting/data/prewarm_pool/pool_20261226T*.json | jq -n -c 'def ep: if . == null then null else (.[0:19]+"Z"|fromdateiso8601) end; def gep: (.[0:19]+"Z"|fromdateiso8601) + 28800; [inputs | . as $P | .legs[] | . + {g:($P.generated_pt|gep), gen:$P.generated_pt[11:16]}] | map(. + {s:(.start_utc|ep), src:(.start_source // "none")} | . + {m0:((.s - .g)/60)}) | {kalshi:(map(select(.src|startswith("kalshi")))|map({gen, sport, gk:.game_key, m0:(.m0|round), m_corr:((.m0 - 170)|round), occ:.occurrence_utc, st:.start_utc})|group_by(.gk)|map({gk:.[0].gk, sport:.[0].sport, n:length, gens:(map(.gen)|unique), m0:(map(.m0)|min), m_corr_min:(map(.m_corr)|min)})), none_by_pool:(map(select(.src=="none"))|group_by(.gen)|map([.[0].gen, length, (map(.sport)|unique)])), none_sample:(map(select(.src=="none"))|.[0]|{start_utc, occurrence_utc, sharp_commence_utc, phase, sport, game_key})}'
```
Output: Kalshi-clock legs: DETCHI 7 (19:27, 19:45; 14 min to Kalshi start), PHXDAL 3 (14 min), WASMIN NFL 1 (33 min), MEMLAC 33 (183 min), SFKC 1. After the 170-min correction DETCHI/PHXDAL/WASMIN were 137–156 min past start. none-source legs are the whole of the three oldest pools (19:19 169, 19:20 168, 19:22 168): an older pool format with no start_source key; DETCHI start_utc there = 04:00Z (the Kalshi time).

## A4 — NBA Dec 26 pool legs vs ESPN scheduled tip

```
cat /workspace/master-betting/data/raw/nba_v2/scoreboard/2026-12-26.json /workspace/master-betting/data/prewarm_pool/pool_20261226T*.json | jq -n -c 'def ep: if . == null then null else (.[0:19]+"Z"|fromdateiso8601) end; def ep2: (.[0:16]+":00Z"|fromdateiso8601); def gep: (.[0:19]+"Z"|fromdateiso8601) + 28800; def kc: {"WSH":"WAS","UTAH":"UTA","NO":"NOP","GS":"GSW","NY":"NYK","SA":"SAS"}[.] // .; reduce inputs as $r ({e:{}, L:[]}; if ($r|has("events")) then reduce $r.events[] as $v (.; .e[($v.shortName|split(" @ ")|map(kc)|add)] = ($v.date|ep2)) else . as $acc | .L += [$r.legs[] | select(.sport=="NBA") | . + {g:($r.generated_pt|gep), gen:$r.generated_pt[11:16]}] end) | .e as $E | .L | map(. + {tt:$E[.game_key[7:]], s:(.start_utc|ep), src:(.start_source // "none")}) | map(. + {mt:(if .tt then ((.tt - .g)/60) else null end), mp:((.s - .g)/60)}) | {n:length, unmatched:(map(select(.tt==null))|length), cells:(group_by([.src, .phase, (if .mt==null then "nomatch" elif .mt < 0 then "started" elif .mt < 15 then "within15" else "pregame15+" end)])|map({src:.[0].src, pool_phase:.[0].phase, espn:(if .[0].mt==null then "nomatch" elif .[0].mt < 0 then "started" elif .[0].mt < 15 then "within15" else "pregame15+" end), n:length, games:(map(.game_key)|unique), pools:(map(.gen)|unique|length)})), odds_vs_espn_min:(map(select(.src=="odds_api_commence" and .tt!=null))|map(((.s - .tt)/60)|round)|group_by(.)|map([.[0], length]))}'
```
Note: the ESPN lookup keys on the 6-letter suffix, so Dec 27 NBA games with the same matchup would collide; none did (all 1,682 Dec 27 legs are "nomatch").
Output: 2,001 NBA legs, 1,682 unmatched (Dec 27 games). Pool "pregame" but ESPN already started: 36 legs (Kalshi clock 10, none 26) on DET@CHI and PHX@DAL (tip 01:00Z = 17:00 PT; pools 19:19–19:45). Pool "pregame" within 15 min of ESPN tip: 181 legs on MEM@LAC (Kalshi 33, none 107, odds_api 41). Odds API commence − ESPN scheduled tip = +10 min on all 143 matched legs.
ESPN Dec 26 schedule: POR@WSH 18:00Z, CHA@ATL 20:30Z, IND@UTAH 22:00Z, NO@BKN 23:00Z, TOR@ORL 00:00Z, DET@CHI 01:00Z, PHX@DAL 01:00Z, MEM@LAC 03:30Z.

## A5–A7 — v3 stage summaries

Stage body: `stage_v3.jq`. Summary of `shadow_v3_dec26_pregame.jsonl`:
```
jq -s -c '{n:length, action:(group_by(.action)|map([.[0].action,length])), clock:(group_by(.clock_source)|map([.[0].clock_source,length])), phase:(group_by([.phase_pool,.phase])|map([.[0].phase_pool,.[0].phase,length])), shape_by_phase:(group_by([.phase,.quote_shape])|map([.[0].phase,.[0].quote_shape,length])), reasons:([.[].blocks[]]|group_by(.)|map([.[0],length])), holds:([.[].holds[]]|group_by(.)|map([.[0],length])), flags:([.[].flags[]]|group_by(.)|map([.[0],length])), stale_games:(map(select(.flags|map(startswith("pool_phase_stale"))|any))|group_by(.game_key)|map([.[0].game_key, .[0].sport, length, (map(.clock_source)|unique)])), untrusted:(map(select(.phase=="unknown"))|group_by(.game_key)|map([.[0].game_key, .[0].sport, length])), gap:(map(.espn_odds_gap_min)|map(select(.!=null))|unique), pass_by_fam:(map(select(.action=="pass"))|group_by(.family)|map([.[0].family,length]))}' shadow_v3_dec26_pregame.jsonl
```
Output: block 2,131 / hold 424 / pass 1,457. Clock: odds_api_commence 3,319, none 372, espn_scoreboard 176, espn+odds_api 143, kalshi 2. Phase pool→v3: live→live 214, pregame→live 217, pregame→unknown 374, pregame→pregame 3,207. Blocks: prot_yes_under_96c 1,305, below_floor_on_p_shadow 1,016, in_game_on_pregame_ticket 431, start_clock_untrusted 374, live_non_tight_book 112. Holds: requote_non_tight_book 1,312, quote_stale 431 (= every live-phase leg, since the 15-min lag exceeds the 2-min live quote cap; all already blocked). Pass by family: booster_no 1,063, team_total_yes 356, moneyline_yes 19, prot_floor_yes 19. ESPN−Odds gap 10.0–10.5 min.

Live mode summary (`shadow_v3_dec26_live.jsonl`):
```
jq -s -c '{n:length, live:(map(select(.phase=="live"))|{n:length, shape:(group_by(.quote_shape)|map([.[0].quote_shape,length])), action:(group_by(.action)|map([.[0].action,length])), reasons:([.[].blocks[]]|group_by(.)|map([.[0],length])), pass_fam:(map(select(.action=="pass"))|group_by(.family)|map([.[0].family,length, (map(.p_shadow)|add/length*1000|round/1000)])), mid_vs_ask_pass:(map(select(.action=="pass"))|map(.ask - .p_shadow)|add/length*1000|round/1000)}), kflag:(map(select(.flags|index("kalshi_clock_implies_started")))|length), pool_live_but_now_pregame:(map(select(.phase_pool=="live" and .phase!="live"))|length)}' shadow_v3_dec26_live.jsonl
```
Output: 287 in-game legs at t_submit = build (TIGHT 240, WIDE 41, ONESIDED 6); 195 pass, 92 block (prot_yes_under_96c 52, live_non_tight_book 47, below_floor 29). Passing in-game legs: booster_no 112 (mean p 0.961), prot_floor_yes 41 (0.974), moneyline_yes 17, team_total_yes 17, game_total_no 8; mean ask − p_shadow 0.008. kalshi flag 0 (stage only flags pregame phase; see port fix b).

Per-pool stale legs and Kalshi-implied starts (pregame mode):
```
jq -s -c '{kimp_pool_pregame:(map(select(.kalshi_implied_started and .phase_pool=="pregame"))|group_by([.game_key,.phase])|map([.[0].game_key,.[0].phase,.[0].clock_source,length])), by_pool_stale:(map(select(.flags|map(startswith("pool_phase_stale:pregame->live"))|any))|group_by(.pool_generated_pt[11:16])|map([.[0].pool_generated_pt[11:16], length, (map(.game_key)|unique)]))}' shadow_v3_dec26_pregame.jsonl
```
Output: kalshi_implied_started on pool-pregame legs: DETCHI 7, PHXDAL 3, MEMLAC 74 (all v3 live), WASMIN 1 (unknown). pregame→live per pool: 19:19 43, 19:20 44, 19:22 46, 19:27 42, 19:28 37, 19:45 5; none after 19:45.

---

## D26 — Dec 26 out-of-sample pass (run by the main thread after the packaging fork launched)

The three program bodies for this pass were run in the main thread after this file was first written, and the packaging fork could not see them. **The main thread must paste them here verbatim.** Below are the outputs as reported, checked against the saved files where possible.

1. **`dec26_starts.jsonl` build** (from `shadow_v3_dec26_pregame.jsonl`). One trusted start per Dec 26 game: 9 rows with fields `gk`, `st`, `src`. ESPN is the clock for DETCHI, PHXDAL and MEMLAC (01:00Z, 01:00Z, 03:30Z). The Odds API commence is the clock for CBJWSH 01:08Z, MINNUCF 00:37:18Z, UTALA 03:09Z, VANCGY 03:13Z, VGKSJ 03:09Z and WASMIN 01:10:26Z. WASMIN's Kalshi clock said 04:00Z.
2. **`dec26_timed.json` join** (ESPN NBA Dec 26 scoreboard + `dec26_starts.jsonl` + the j650 Dec 26 rows). 1,718 rows: 176 have a blank `ts` and 1,491 are timed. 7 games have no start: CININD, DETNSH, NJBUF, NYIBOS, PITCAR, TBFLA, TORMTL. Row fields: `a b cls game ld mid qc sd sport tag ticket tk ts y`, with `ld` = minutes from placement to start (negative = in-game). The file also holds `tickets_live` (14 tags).
3. **Cells and tickets.**
   - **Cell pass.** 46 unique in-game legs in 7 games went 0.935 against an ask of 0.908. Tight books: 22 legs at 0.955. Non-tight books: 24 legs at 0.917. Brier: 0.0639 at the ask, 0.0649 for p5, 0.0690 for p1. This runs **against the December sign**: on this one date the in-game legs beat the ask. The max |z| of 3.44 is the pregame non-tight cell.
   - **Per-ticket pass.** 14 tickets carried in-game legs. The fork re-checked the timing on `dec26_timed.json`:

     | Tags | Placed (PT) | In-game games | Furthest in-game |
     |---|---|---|---|
     | D26_PROT_250X / 500X / 1000X | 14:16–14:20 | CHA@ATL, IND@UTA | 107–110 min after start |
     | D26EVE_PROT_100X / 250X / 500X / 1000X / MAX | 16:31–16:50 | TOR@ORL | 32–50 min |
     | D26LATE_PROT_100X / 250X / 500X / 1000X | 20:08–20:15 | MEMLAC, UTALA, VANCGY, VGKSJ | 60–66 min |
     | 2 untracked tickets | 18:36 and 18:43 | DETCHI, MINNUCF, PHXDAL, WASMIN | 120–127 min |

     In-game leg counts per tag (`tickets_live`): D26EVE 13/8/11/10/5, D26LATE 25/16/15/21, D26_PROT 21/15/20, untracked 16 and 6.

Fork verification body (ran):
```
jq -c '[.out[] | select(.ld!=null and 0 >= .ld)] | group_by(.tag) | map({tag:.[0].tag, ts:(map(.ts)|unique|[first,last]), games:(map(.game)|unique), ldmin:(map(.ld)|min|round)})' dec26_timed.json
```

### D26 program bodies (verbatim, run from reports/)

D26-1 trusted starts (writes `dec26_starts.jsonl`, 9 rows):
```
jq -s -c 'map(select(.start_trusted_utc != null and (.game_key[0:7]=="26DEC26"))) | group_by(.game_key) | map({gk:.[0].game_key, st:(map(.start_trusted_utc)|min), src:(map(.clock_source)|unique)}) | .[]' CLA-700_scripts/shadow_v3_dec26_pregame.jsonl
```

D26-2 timing join (input order: ESPN scoreboard 2026-12-26.json, dec26_starts.jsonl, CLA-650_scripts/j650.jsonl; writes `dec26_timed.json`):
```
jq -n -c 'def kc: {"WSH":"WAS","UTAH":"UTA","NO":"NOP","GS":"GSW","NY":"NYK","SA":"SAS"}[.] // .; def e2: (.[0:16]+":00Z"|fromdateiso8601); reduce inputs as $r ({m:{}, R:[]}; if ($r|has("events")) then reduce $r.events[] as $v (.; .m["26DEC26" + ($v.shortName|split(" @ ")|map(kc)|add)] = ($v.date|e2)) elif ($r|has("gk")) then .m[$r.gk] = (.m[$r.gk] // ($r.st|e2)) elif ($r.d=="2026-12-26" and (($r.game // "")|startswith("26DEC26"))) then .R += [$r] else . end) | .m as $M | .R | map(. + {st:$M[.game], tse:(if ((.ts // "")|length) >= 19 then ((.ts[0:19]+"Z"|fromdateiso8601) + 28800) else null end)}) | map(. + {ld:(if (.st != null and .tse != null) then ((.st - .tse)/60) else null end)}) | {rows:length, no_ts:(map(select(.tse==null))|length), timed:(map(select(.ld!=null))|length), games_untimed:(map(select(.st==null))|map(.game)|unique), tickets_live:(map(select(.ld!=null and 0 >= .ld))|group_by(.tag)|map([.[0].tag, length])), out:(map(select(.ld!=null))|map({ticket,tag,tk,sd,sport,cls,game,y,a,b,mid,qc,ts,ld}))}'
```

D26-3 cells and Brier:
```
jq -c 'def cl(f): (length) as $n | if $n==0 then null else (map(f)|add/$n) as $m | (group_by(.game)|map((map(f)|add) - (length*$m))|map(.*.)|add|sqrt/$n) as $se | {n:$n, g:(map(.game)|unique|length), hit:((map(.y)|add/$n)*1000|round/1000), r:($m*1000|round/10), z:(if $se>0 then ($m/$se*100|round/100) else null end)} end; .out | map(select(.a!=null and .y!=null and .sport!="ncaab")) as $ALL | ($ALL | map(select(.a>=0.80 and .a<=0.99)) | group_by(.tk+.sd) | map(min_by(.ts)) | map(. + {tq:(.qc=="TIGHT" and .mid!=null), live:(0 >= .ld)}) | {uniq:length, live_tight_mid:(map(select(.live and .tq))|cl(.y-.mid)), live_non_ask:(map(select(.live and (.tq|not)))|cl(.y-.a)), pre_tight_mid:(map(select((.live|not) and .tq))|cl(.y-.mid)), pre_non_ask:(map(select((.live|not) and (.tq|not)))|cl(.y-.a)), live_all_ask:(map(select(.live))|cl(.y-.a)), p5_brier:(map(select(.live)) | {n:length, ask:(map((.y-.a)*(.y-.a))|add/length), p1:(map((.y-.a+0.05)*(.y-.a+0.05))|add/length), p5:(map(((.y - (if .tq then .mid else .a-0.05 end)) | .*.))|add/length)})})' CLA-700_scripts/dec26_timed.json
```
(The run also printed ticket-row counts; that part is omitted here. The per-ticket pass grouped `.out` by `.ticket`, selected tickets with any `ld <= 0`, and printed tag, ts[11:16], and in-game count and games.)
