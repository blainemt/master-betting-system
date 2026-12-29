#!/usr/bin/env python3
"""Regenerate README.md from the CSV files in this folder (no access to source data needed)."""
import json, os
import pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); O = lambda p: os.path.join(H, p)
M = json.load(open(O('build_meta.json')))
B = pd.read_csv(O('bets.csv')); L = pd.read_csv(O('bet_legs.csv'), low_memory=False)
C = pd.read_csv(O('model_calibration.csv')); X = pd.read_csv(O('kalshi_extremes_calibration.csv'))
usd = lambda v: ('-' if v < 0 else '') + f'${abs(v):,.2f}'
su = lambda v: ('-' if v < 0 else '+') + f'${abs(v):,.2f}'
pc = lambda v, d=1: f'{v*100:.{d}f}%'
sp = lambda v, d=1: f'{v*100:+.{d}f}%'
def ci(lo, hi): return 'n/a' if pd.isna(lo) else f'[{lo*100:+.1f}, {hi*100:+.1f}]'
def pp(v, lo, hi): return f'{v*100:+.2f} {ci(lo, hi)}'
def wl(r): return f'[{r.wilson_lo*100:.1f}, {r.wilson_hi*100:.1f}]'
def table(head, rows): return '\n'.join(['| ' + ' | '.join(head) + ' |', '|' + '---|' * len(head)] + ['| ' + ' | '.join(map(str, r)) + ' |' for r in rows])

K = B[B.venue == 'kalshi']; F = K[K.pnl_usd.notna()]; OP = K[K.status == 'open']
held = F[F.status == 'settled']; co = F[F.result == 'cashed_out']; W = F[F.result == 'won']
D = B[(B.venue == 'dabble') & B.pnl_usd.notna()]
pnl, stk = F.pnl_usd.sum(), F.stake_usd.sum()
top = F.nlargest(3, 'pnl_usd'); day = F.groupby('bet_date_pt').pnl_usd.sum()
E = K[K.fill_fair_credible == 1]
pend = OP[OP.result == 'lost_pending_settlement']
DS = {'live_quotes_dec2026': 'Dec 2026 live quotes', 'college_candles_hist': 'College candles'}
V = X[(X.view == 'favorite_side') & (X.segment == 'all')]
def sel(b, view='favorite_side'):
    return X[(X.view == view) & (X.segment == 'all') & (X.bucket == b)].sort_values(['dataset', 'sport'], ascending=[False, True])
def x(ds, s, b):
    z = sel(b); return z[(z.dataset == ds) & (z.sport == s)].iloc[0]
XH = ['Data', 'Sport', 'n', 'Games', 'Mean mid', 'Hit rate', 'Wilson 95%', 'Hit − mid, pp [cluster CI]', 'Mean ask', 'Net return [cluster CI]']
def xt(b, view='favorite_side'):
    return table(XH, [[DS[z.dataset], z.sport, f'{z.n:,}', f'{z.n_games:,}', pc(z.mean_mid), pc(z.hit_rate), wl(z),
            pp(z.diff_vs_mid, z.diff_cluster_lo, z.diff_cluster_hi), pc(z.mean_ask), f'{sp(z.net_ret)} {ci(z.net_ret_lo, z.net_ret_hi)}'] for _, z in sel(b, view).iterrows()])
lv, cl = x('live_quotes_dec2026', 'POOLED', 'HIGH_95+'), x('college_candles_hist', 'POOLED', 'HIGH_95+')
per = sel('HIGH_95+'); per = per[per.sport != 'POOLED']
# subgroups: drop duplicates of the full sample
seg = X[(X.segment != 'all') & (X.n >= 100)].merge(per[['dataset', 'sport', 'n']].rename(columns={'n': 'nfull'}), on=['dataset', 'sport'])
seg = seg[seg.n < seg.nfull]; segpos = seg[seg.net_ret > 0]
fine = V[V.bucket_lo.notna() & (V.bucket_lo >= .85)]; fp = fine[fine.net_ret > 0]
above = int((seg.net_ret_lo > 0).sum() + (fine.net_ret_lo > 0).sum())
lst = lambda it: '; '.join(it) or 'none'
Q, CO, RL = M['quotes'], M['college'], M['real_legs']
nsig = int((X.diff_bh_q < .05).sum())
cov = sel('ALL', 'yes_side')

def crow(d):
    out = []
    for _, r in d.iterrows():
        b = '' if pd.isna(r.brier_mkt_same_rows) else f'{r.brier_model_same_rows:.4f} / {r.brier_mkt_same_rows:.4f}'
        t = '' if pd.isna(r.brier_gain_t) else f'{r.brier_gain_t:+.1f}'
        out.append([r.dataset, r.predictor, r.sport, f'{r.n:,}', r.n_games, pc(r.mean_pred), pc(r.hit_rate), pp(r['diff'], r.diff_cluster_lo, r.diff_cluster_hi), b, t])
    return table(['Dataset', 'Predictor', 'Sport', 'n', 'Games', 'Mean pred', 'Hit rate', 'Diff pp [cluster CI]', 'Brier model / market', 'Brier gain t'], out)
AL = C[(C.bucket == 'ALL') & (C.n >= 40)]
cmp_ = AL[(AL.predictor == 'model_p') & AL.dataset.isin(['real_bet_legs', 'quote_time_log_favored_side', 'master_forecasts_over', 'forward_tracker']) & AL.brier_gain_t.notna()]
worse = int((cmp_.brier_gain_t < 0).sum()); sigw = int((cmp_.brier_gain_t < -1.96).sum()); sigb = int((cmp_.brier_gain_t > 1.96).sum())
real_hi = C[(C.dataset == 'real_bet_legs') & (C.predictor == 'model_p') & (C.bucket_lo >= .85) & (C.n >= 10)]

def exp_rows():
    out = []
    for col, lab in [('fair_prob', 'fair_prob (price-implied)'), ('model_prob', 'model_prob (logged)'), ('leg_model_p_product', 'product of leg model_p'), ('cal_prob', 'cal_prob (logged)')]:
        h = held[held[col].notna()]
        if col == 'fair_prob': h = h[h.fill_fair_credible == 1]
        out.append([lab, len(h), f'{h[col].sum():.1f}', int((h.result == 'won').sum())])
    return table(['Ticket probability', 'Tickets held to settlement', 'Expected wins', 'Actual wins'], out)
grp = lambda key: [[m, len(d), usd(d.stake_usd.sum()), su(d.pnl_usd.sum())] for m, d in F.groupby(key)]
unf_old = int(((L.result == 'unfinalized') & (L.in_research_holdout == 0)).sum())
tt = '\n'.join(f"- {r.bet_date_pt}: {r.sports.replace('|', ', ')} legs; staked {usd(r.stake_usd)}, P&L {su(r.pnl_usd)}" for _, r in top.iterrows())
co_l = co[co.legs_miss > 0]
nb = int(K.prebet_verdict.notna().sum())
verd = ', '.join(f'{k} ({v})' for k, v in K.prebet_verdict.value_counts().items())
need = 0.99 - max(lv.mean_mid, cl.mean_mid)

R = f"""# Raw data pack for independent review

Sports-prediction model and real-money parlay record. Built {M['built_at_pt']} (Pacific time). Every recorded loss is included.

## Summary

- **Real money (Kalshi), {K.bet_date_pt.min()} to {K.bet_date_pt.max()}:** {len(F)} closed tickets, {usd(stk)} staked, net P&L **{su(pnl)} ({sp(pnl/stk)})**. Another {len(pend)} tickets ({usd(pend.stake_usd.sum())}) had lost a leg but were not formally settled; counting them gives about {su(pnl - pend.stake_usd.sum())}.
- **{len(W)} of {len(held)} tickets held to settlement won.** The largest winning multiple was {W.filled_multiple.max():.1f}x; the median multiple across all tickets was {K.filled_multiple.median():.0f}x. The large gains came from early cash-outs.
- The three best tickets made {su(top.pnl_usd.sum())}. Without them P&L is {su(pnl - top.pnl_usd.sum())}. {int((day > 0).sum())} of {len(day)} betting days were profitable.
- **Execution cost:** the median fill paid {E.fill_fair.median():.2f} times the payout implied by multiplying the individual leg asks (n={len(E)}).
- **Model accuracy:** raw model probabilities had a worse Brier score than the market price in {worse} of {len(cmp_)} dataset/sport cells ({sigw} with t < −1.96, {sigb} with t > +1.96).
- **Kalshi extremes:** pregame favorites priced at 95% or more (mid) won about as often as their price implied. December 2026: {pc(lv.hit_rate)} against a {pc(lv.mean_mid)} mid (n={lv.n:,}, {lv.n_games:,} games), **{sp(lv.net_ret)}** return after buying at the ask and paying fees. Historical college data: {pc(cl.hit_rate)} against {pc(cl.mean_mid)} (n={cl.n:,}), **{sp(cl.net_ret)}**. The idea that these contracts win 99–100% of the time is not supported here.

## Files

| File | Contents |
|---|---|
| ~bets.csv~ | One row per real ticket |
| ~bet_legs.csv~ | One row per leg of every Kalshi ticket |
| ~pnl_summary.csv~ | Daily and cumulative trading P&L in dollars, by venue |
| ~model_calibration.csv~, ~.png~ | Predicted vs. realized hit rate for real and paper predictions |
| ~kalshi_extremes_calibration.csv~, ~.png~ | Kalshi pregame price vs. settlement, with net returns |
| ~kalshi_contracts.csv~ | Row-level data behind the extremes analysis and the quote-log calibration, excluded rows included |
| ~paper_forecasts.csv~, ~paper_forward_tracker.csv~ | Row-level paper predictions |
| ~fetched_settlements.csv~ | Public Kalshi results fetched to fill gaps |
| ~build_pack.py~, ~make_readme.py~, ~scan_secrets.py~, ~build_meta.json~ | Code and build counts |

## Real-money record

{table(['Outcome', 'Tickets', 'Staked', 'P&L'], grp('result') + [['Total Kalshi', len(F), usd(stk), su(pnl)], ['Dabble (partial coverage)', len(D), usd(D.stake_usd.sum()), su(D.pnl_usd.sum())]])}

{table(['Month', 'Tickets', 'Staked', 'P&L'], grp(F.bet_date_pt.str[:7]))}

{table(['Origin (heuristic)', 'Tickets', 'Staked', 'P&L'], grp('origin'))}

Largest gains:
{tt}

{len(co_l)} of the {len(co)} cashed-out tickets later missed at least one leg and would have lost if held. Their cash-out P&L was {su(co_l.pnl_usd.sum())}.

{exp_rows()}

These comparisons omit cash-outs, which tends to remove strong outcomes, and same-day tickets overlap heavily, so read them descriptively. The median ticket had {K.n_legs.median():.0f} legs. {pc((E.fill_fair >= .85).mean(), 0)} of priced fills reached the project's 0.85 fill/fair target.

### Definitions (~bets.csv~)
- Source: ~data/real_kalshi_combos.jsonl~ ({M['ledger_rows']:,} append-only rows), joined to receipts in ~data/real_bets/~, ~research/execution_audit/*.json~, ~data/real_kalshi_combos_backfill.jsonl~ and ~research/live_tracker/latest.json~. Unfilled resting orders excluded: {M['unfilled_resting_orders_excluded']}.
- ~ticket_id~ is the public Kalshi market ticker. Multiple fills of one combo form one ticket (~n_fills~).
- ~stake_usd~ includes entry fees and ~received_usd~ is net of exit fees. ~pnl_usd = received_usd − stake_usd~. For cash-outs the close record is authoritative.
- ~filled_multiple = contracts / stake_usd~. A winning contract pays $1, so ~filled_payout_usd = contracts~.
- ~quoted_multiple~ is the posted multiple, ~1 / product of leg asks~, from the first available of: execution audit, logged value, logged ask product, backfill, or the leg prices when all are known (~quoted_basis~). ~quoted_payout_usd~ applies it to the stake.
- ~fair_prob = 1 / quoted_multiple~. Asks include half the spread, so this tends to overstate the win probability. ~fill_fair = filled_multiple / quoted_multiple~; values over 1.5 that fail a credibility screen have ~fill_fair_credible = 0~.
- ~model_prob~ and ~cal_prob~ are ticket win probabilities logged at placement, with the source field named. Only {int(K.model_prob.notna().sum())} and {int(K.cal_prob.notna().sum())} of {len(K)} tickets have them. A bare ticket-level ~model_p~ on multi-leg rows looked like a per-leg figure and is not used. ~leg_model_p_product~ multiplies leg probabilities when all exist and ignores correlation.
- ~origin = reconstructed_or_manual~ marks tickets backfilled from account history or placed outside the placement scripts.
- ~placed_in_game~ uses logged flags only and likely undercounts. ~prebet_verdict~ is recent and sparsely recorded: {verd}.
- ~pnl_summary.csv~ groups closed tickets by ~bet_date_pt~ (slate date, else placement date in Pacific time, else last game date). Deposits, withdrawals, credits and balances are excluded.
- **Dabble** coverage is partial. Only the {len(D)} December entries in ~research/dabble_tracking/results_ledger.csv~ have recorded dollars; some of their payouts are estimates and their legs are omitted. Three October entries ($12.30 total stake) were logged as losses without payouts, and other October–November slips lack a reliable dollar record. None of those are in the totals.

## Leg data (~bet_legs.csv~)

{len(L):,} legs. Outcomes follow official Kalshi settlement: ~hit~ when it matches the chosen side, ~void~ for scalar settlements, ~unfinalized~ when unsettled or ungraded at build time ({unf_old} on games through {M['research_cutoff']}).

~kalshi_price~ is the ask for the chosen side logged around placement; combos have no separate per-leg fill price. {len(L) - RL['with_price']:,} legs lack a price and {len(L) - RL['with_model_p']:,} lack a model probability. ~model_p~ is the first of ~model_p~, ~model~, ~p~, ~hit_prob~, ~raw_p~. {RL['model_p_flagged_fallback']} values marked as market stand-ins carry ~market_fallback = 1~ and are left out of calibration. ~cal_p~ is blank where it only copied the ask. ~line~ is the logged value or is inferred from the ticker (the YES side needs more than ~line~).

## Model calibration

![Model calibration](model_calibration.png)

| Dataset | Kind | Definition |
|---|---|---|
| ~real_bet_legs~ | REAL_MONEY | Decided legs, flagged in-game tickets dropped, each (market, side) counted once at its earliest recorded value. All dates. |
| ~real_bet_legs_le_{M['research_cutoff']}~ | REAL_MONEY | The same, ending before the research holdout. |
| ~quote_time_log_favored_side~ | PAPER | Model probability captured with each pregame quote, about an hour before start, scored on the side the model favored. |
| ~master_forecasts_over~ | PAPER | Player-prop "over" forecasts locked before start (~master.db.forecasts~), latest model per forecast. |
| ~forward_tracker~ | PAPER | Latest pre-start row per leg in ~research/forward_tracker/log.jsonl~ (legs at 70%+). ~data/leg_prob_sidecar.jsonl~ copies part of this log and is not scored twice. |

The market benchmark is the leg ask for real legs, the no-vig sportsbook probability for ~master_forecasts_over~, and the bid/ask midpoint otherwise. A negative ~brier_gain_t~ means the model did worse. Overall rows with n ≥ 40:

{crow(AL)}

Real-money legs with model probability of 85% or more (n ≥ 10):

{table(['Sport', 'Bucket', 'n', 'Mean pred', 'Hit rate', 'Wilson 95%'], [[r.sport, r.bucket, r.n, pc(r.mean_pred), pc(r.hit_rate), wl(r)] for _, r in real_hi.iterrows()])}

## Are extreme Kalshi prices miscalibrated?

Hypothesis tested: pregame contracts priced at 95% or more win about 99–100% of the time.

![Kalshi extremes](kalshi_extremes_calibration.png)

**Favorite side, mid ≥ 95%.** Each contract once, on whichever of YES or NO is favored; one moneyline per game.

{xt('HIGH_95+')}

**Favorite side, ask ≥ 95%** (a buyer paying 95¢ or more):

{xt('ASK_95+')}

**Favorite side, ask = 99¢:**

{xt('ASK_99')}

**YES side only, mid ≥ 95%:**

{xt('HIGH_95+', 'yes_side')}

**YES side only, mid < 5%:**

{xt('LOW_<5', 'yes_side')}

Findings:
- By sport, favorites at 95%+ won between {per.diff_vs_mid.min()*100:+.2f} and {per.diff_vs_mid.max()*100:+.2f} pp relative to their mid. Even the tops of the pooled intervals ({lv.diff_cluster_hi*100:+.2f} and {cl.diff_cluster_hi*100:+.2f} pp) fall short of the {need*100:.1f}+ pp needed to reach 99%.
- {nsig} of {M['bh_family_size']} testable sport × price-bucket gaps pass a Benjamini–Hochberg 5% false-discovery correction (~diff_bh_q~).
- Buying 95%+ favorites at the ask lost money in {(per.net_ret < 0).sum()} of {len(per)} sport samples. Positive point estimates appeared in {len(fp)} of {len(fine)} finer buckets at 85%+ ({lst(f'{r.sport} {r.bucket}, n={r.n}' for _, r in fp.iterrows())}) and {len(segpos)} of {len(seg)} distinct subgroups with n ≥ 100 ({lst(f'{r.sport} {r.segment} {sp(r.net_ret)}' for _, r in segpos.iterrows())}). Number of those cells whose interval lies wholly above zero: {above}.
- The CSV holds every bucket and subgroup (props vs. game lines, spreads ≤ 2¢, earlier vs. later dates).

### Method

{table(['Data', 'Sport', 'Contracts', 'Games', 'Dates', 'From', 'To', 'Median min before start'], [[DS[r.dataset], r.sport, f'{r.n:,}', f'{r.n_games:,}', r.n_days, r.first_date, r.last_date, f'{r.median_minutes_to_tip:.0f}'] for _, r in cov.iterrows()])}

- **Holdout.** This analysis and all paper sets use only games dated {M['research_cutoff']} or earlier (Eastern date). The project's research rules reserve games from 2026-12-27 onward. Later real bets remain in the betting record and are flagged ~in_research_holdout~.
- **Timing.** Prices are anchored to scheduled game start, not Kalshi's close time. Close usually comes after the game, so using it would leak the outcome.
  - ~live_quotes_dec2026~ (~research/model_continuous/quote_time_log/log/~): the snapshot nearest 60 minutes before start, within 15–180 minutes; {Q['with_quote_in_window']:,} of {Q['contracts_logged']:,} contracts qualified. Markets are moneylines, spreads and totals for four leagues, plus NBA points, rebounds, assists and threes and NHL points.
  - ~college_candles_hist~ (~research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet~): the last completed hourly candle at or before the scheduled ESPN start, for NCAAB and NCAAF moneylines, spreads and totals.
- **Filters.** Yes/no settlements only ({Q['results'].get('scalar', 0):,} scalar results dropped in December); two-sided quotes ({Q['invalid_one_sided']:,} December and {CO['invalid_one_sided']:,} college dropped); spread at most 10¢ ({Q['wide_spread_gt_10c']:,} and {CO['wide_spread_gt_10c']:,} dropped). Buckets are [low, high) on the midpoint. On 1¢ ticks with bids of 1¢ or more and asks of 99¢ or less, midpoints stay inside 1–99¢, so the extreme 99¢ case is reported in the ask-based ~ASK_99~ rows.
- **Returns.** Buy one contract at the ask and hold to settlement (NO ask = 1 − YES bid). Taker fee = 0.07 × P × (1 − P) without rounding; ~net_ret_cent_rounded_100lot~ rounds up to the cent per 100 contracts. ~net_ret = sum(payout − cost) / sum(cost)~. Available depth is ignored.
- ~POOLED~ rows are descriptive totals. Judge each sport on its own.
- **Sources not used.** ~pm.db~: some candles are stored at 1/100 scale and most start times are missing. ~snapshots.db~ and ~master.db.quotes~: costly scans on live databases (an earlier project study of October–December NBA/NHL game lines from ~master.db.quotes~, ~research/market_scout/sweep24_H32_findings_2026-12-24.md~, likewise found no actionable taker edge). ~odds_hist.db~ holds sportsbook lines. A longer export limited to 85–95¢ asks was skipped because it stops at 95¢ and its construction was not verified.

## Uncertainty and caveats

- **Dependence.** Ladder rungs, props in the same game and overlapping tickets move together. Wilson intervals assume independence and are too narrow. ~cluster~ intervals take the wider of game- and date-clustered 95% intervals. They are blank with fewer than 5 clusters or fewer than 10 instances of the rarer outcome. ~n_games~ and ~n_days~ say more about effective sample size than ~n~.
- **Sample size.** The December market data covers roughly three weeks, with very few NFL games. Long-shot parlay P&L hinges on a few outcomes, so one good or bad month proves little.
- **Multiple testing.** These tables hold hundreds of cells, the same dates have been used in thousands of earlier project experiments, and this pack was not preregistered. An isolated attractive cell should be treated as noise until it holds up on new games.
- **Selection and survivorship.** Real legs are those the system chose. Models, rules and stakes changed throughout, so the record does not describe one fixed strategy. Older legs often lack model values. On unfinished days only early-resolving legs are counted. Some bets, particularly older and Dabble ones, may be missing. The college data leaves out games not matched to a schedule and sampled rather than collected all older spread and total rungs. The December quote log has gaps on some days.
- **Mixed fields.** ~model_p~ combines several model versions. {RL['model_p_equals_price']} leg values equal the price exactly, and a few unmarked market stand-ins may remain.
- **Scope.** The extremes test covers buying every qualifying pregame contract at the ask. It says nothing direct about in-game trading, passive maker orders or selective strategies.

## Reproduce

~python3 build_pack.py~ rebuilds all data files and charts from the project's source tree. It is read-only toward the sources and needs pandas, numpy, pyarrow, duckdb and matplotlib. The script is split into labeled sections for each output. The ledgers are live, so rerunning adds newer bets. ~python3 make_readme.py~ regenerates this page. Without the source tree, the calibration tables can be recomputed from the row-level CSVs included here.

Order, fill, RFQ and account identifiers, balances and free-text notes were omitted. The folder was scanned with gitleaks and ~scan_secrets.py~.
""".replace(chr(126), chr(96))
open(O('README.md'), 'w').write(R)
