# CLA-462 scripts and extracts

Support files for `../cla-462_failure_mode_and_post_mortem_review_not_done.md`. Everything was computed on Dec 27, 2026, between 10:54 and about 11:20 PM PT, using single-line inline `jq` from the repo root. The runner refuses `python3`, so the Python in report §8 was not executed. No database, network call, RFQ or order was used, and no outcome for a Dec 27+ game was read. The Dec 26–27 pre-bet receipts were read for **check statuses only**. Their legs are on Dec 27 games, which are sealed.

## Inputs (read-only)

- `../CLA-206_scripts/tl2.jsonl`: 18,202 ticket-legs on 561 graded tickets, Sep 23 – Dec 26. It has no ticker carrying a 26DEC27+ date token.
- `../CLA-456_scripts/settle.jsonl`: settlement rows (`mk`, `won`, `rev`).
- `../CLA-054_scripts/ft_last_pretip.jsonl` and `../CLA-268_scripts/stage1_legs_panel.jsonl`: quote panels used to backfill asks.
- `research/discovery/reddit_alpha/posts.jsonl`: the Reddit harvest (titles, selftext, top comments, `created_utc`).
- `research/preflight/receipts/PREBET_RECEIPTS.jsonl` and `research/preflight/receipts/2026-12-2{6,7}/*.json`: 58 pre-bet receipts.
- `research/availability/snapshots/<date>/`: file names only, used for injury-snapshot timing.
- `research/execution_audit/`: file names only (which slate days were audited).
- `data/real_kalshi_combos.jsonl`: `combo_fill` rows only, used for the placer census.

## Files

| File | Rows | Content |
|---|---|---|
| `tnd.jsonl` | 561 | One row per graded ticket. Fields: `nu` (unpriced legs), `npm` (legs with a model p), `aud` (an execution-audit day file exists for the placement or slate date), `price`, `ct`, `stake`, `rev`, `A` (ask product, if every leg is priced), `nm`, `win`. |
| `unpriced_legs.jsonl` | 3,508 | Ticket-legs with no placement ask (`a == null`). |
| `fill_keys.jsonl` | 115 | `combo_fill` ticket keys and the placer field. |
| `reddit_nba_dec.jsonl` | 130 | NBA-related posts from late Nov through Dec 26 in r/NBAanalytics, r/sportsbook, r/nba and r/fantasybball: post date in PT (`cd`) and lower-cased text. |
| `nba_mention_legs.jsonl` | 2,746 | Unique priced NBA player legs from Dec 7 to Dec 26 (`prop_yes`, `prot_yes`, `prop_no`). Flags: `pre` (surname appears in a post 1–3 days before the game date), `post` (placebo: 1–3 days after), `far` (placebo: 10–20 days before), `npre`, `sn` (surname), `pk` (team + player token). |
| `nba_inj_first.json` | 7 dates | Time of the first `nba_inj_HHMMPT.json` snapshot per date. |

## Programs (single-line jq; run from the repo root with absolute output paths)

**T1. Ticket table.**

```
cat CLA-456_scripts/settle.jsonl CLA-206_scripts/tl2.jsonl | jq -s -c '[AUDITED_DAYS] as $AUD | (map(select(has("mk")))|reduce .[] as $s ({}; .[$s.mk|split("-")[0]] = $s)) as $S | map(select(has("tk"))) | group_by(.tk) | map(. as $L | $L[0] as $f | ($L|map(.d)|max) as $d | ($f.ts[0:10]) as $pd | {tk:$f.tk, pd:$pd, d:$d, mo:$pd[0:7], n:($L|length), nm:($L|map(select(.y==0))|length), win:($L|all(.y==1)), stake:$f.stake, ct:$f.contracts, price:$f.price, rev:($S[$f.tk].rev // 0), nu:($L|map(select(.a==null))|length), npm:($L|map(select(.pm!=null))|length), aud:(($AUD|index($pd))!=null or ($AUD|index($d))!=null), A:(...)}) | .[]' > CLA-462_scripts/tnd.jsonl
```

`AUDITED_DAYS` is the list of `research/execution_audit/2026-*.json` dates up to Dec 26 (27 dates; see report §2.4).

**T2. Summary by flag.** `group_by(.nu>0)`, `group_by(.npm>0)` and `group_by(.aud)`. Each group reports n, wins, `Σ price` (wins implied by the fill price), `Σ A`, stake, revenue, median length and one-miss count.

**T3. Backfill.** Concatenate `unpriced_legs.jsonl`, `ft_last_pretip.jsonl` and `stage1_legs_panel.jsonl`. Run `jq -n 'reduce inputs …'` keyed on `ticker:side`, then `unique_by([.m,.s])`, and report hit rate against the backfilled ask.

**M1. Mention flags.** The surname is the player segment of the ticker with the 3-letter team prefix (taken from the game token) and the first initial removed, digits stripped, and lower-cased. Windows are in seconds relative to the game date's midnight: pre `[-259200, -86400]`, post `[86400, 259200]`, far `[-1728000, -864000]`. Surnames shorter than 4 letters never match.

**M2. Cell statistic.** `cs` reports n, hit, ask and `gap = mean(y − a)`, with SEs clustered by game date (`se_d`) and by player (`se_p`):

```
def cs: (length) as $n | (map(.y - .a)|add/$n) as $m | (group_by(.d)|map(map(.y - .a - $m)|add)|map(.*.)|add) as $q | (group_by(.pk)|map(map(.y - .a - $m)|add)|map(.*.)|add) as $qp | {n:$n, hit, ask, gap:$m, se_d:(($q|sqrt)/$n), se_p:(($qp|sqrt)/$n)};
```

**M3. Ticket counterfactual.** For each rule, drop the flagged legs from each ticket. Report legs, misses and hits dropped; wins before and after; and the conditional kill test from CLA-456 P6 (tickets whose kept legs all hit: killed observed vs `Σ(1 − Π a_dropped)`).

**I1. Injury-snapshot timing.** Take unique NBA player legs from Dec 21–26. `pre` is true when the leg was placed on an earlier date, or before that date's first `nba_inj` snapshot.
