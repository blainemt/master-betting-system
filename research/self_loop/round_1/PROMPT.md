# Round 1 preregistration: earn the right to add game-line legs

Registered at: 2026-11-03T17:11:47.923775+00:00

## Blaine's critique and choice

The north star is a scalable positive-edge system, with ≥250× (preferably 500–1000×) combos and eventually a 90–95% chance of cashing. We have not demonstrated that combination. A 95% leg hit rate is not a 95% ticket hit rate: independent 40-leg survival is 0.95^40 ≈ 12.9%. A 90% ticket at a genuine 250× price would require extraordinary mispricing. A portfolio's P(any cash) is yet another quantity, and can rise while its net return falls.

The NBA prior candidate failed the stronger Kalshi comparison; the all-sports candidates lost to the current saved models; cheap-tail selection lost despite large model EV; wheels improved coverage without establishing executable profit. Broad calibration, synthetic strikes, maker touches, product-of-ask combo prices, tiny-date bootstraps and repeats of the same player/event cannot certify an edge. Live blowout/minutes/pace, rookie translation, availability, selected-region calibration and correlated failures remain unresolved. The game-line priority has only thin earlier same-line price tests, not an admission-grade all-rung, exact-time evaluation. Adding those legs blindly risks making the problem bigger.

No prior self_loop/round_*/REPORT.md exists at registration. The requested all-sports directory REPORT.md is absent: its report.py writes the repository-root REPORT.md, whose title/content are the Nov 2 all-sports report. That report and the directory CALIBRATION.md were read. The later portfolio report was also read so this round does not repeat its wheel experiment.

Unconventional hypotheses, none treated as facts:

1. **Disagreement is missing-information evidence.** A model's biggest apparent edge can identify stale role/goalie/injury inputs rather than exchange error. A hard disagreement veto may improve selected tails while sacrificing nominal EV.
2. **Game lines are a diversification resource only after conditioning on game state.** Low-rung props that clinch before a blowout and a favorite game leg may share much less failure risk than full-game star overs; estimate the joint failure event, not just Pearson correlation or a shared Gaussian factor.
3. **Quote rejection can be the signal.** Exact same-leg-set RFQ markups and quote withdrawals may forecast common-shock risk beyond leg asks. Save rejected/unfilled quotes and test their incremental predictive value before accepting favorable-looking prices.
4. **Code portfolios against failure causes.** Spread exposure across latent failure families (late-game minutes, same offensive possession, goalie uncertainty), not merely ticker/player counts. Near-miss coverage can otherwise concentrate on one unobserved shock.
5. **Stopping-time markets may dominate pregame predictions.** A reliably verified nearly-clinched leg may retain a stale combo quote briefly; time-to-settlement and adverse selection must be measured with timestamped prices, never inferred from a postgame outcome.

The single experiment is the game-line admission test below. It directly resolves whether game lines can add usable high-confidence breadth before another portfolio/model search. No new predictive family, calibration fit or threshold search is allowed in this round.

## Preregistered hypothesis

A fixed independent score model (the prior G01 recipe) can supply ≥85% game-line selections with positive fee-adjusted edge, and a 10-percentage-point model/market disagreement veto preserves credible selections. The veto is a candidate safety rule, not a proved correction. Null: the selected region is miscalibrated, unprofitable, insufficiently observed, or non-executable.

Our own model generates p; normalized paired Kalshi asks are used only as a benchmark/veto/value check. They are never blended into our forecast or substituted for it.

## Frozen data and split

- Snapshot inputs read-only into this directory. Hash inputs/extracts and the registration. Do not touch data/real_bets, frozen lists, services, recorder, account state or serving artifacts.
- Official score history: research/codex_100ideas_2026-11-02/official_score_history.json.gz. NBA/NHL/NFL/CFB G01 rolling team features retain prior-season scores and update whole dates only. Fit StandardScaler + Ridge(alpha=100) to home/away scores through season 2023; estimate joint score residuals from seasons 2024–2025. Use its six basic features exactly. No game-line labels or 2026 outcomes fit any parameter.
- Price/schedule cohort: observed_pregame receipts in data/game_lines.db, with explicit capture/start timestamps, matched to data/master.db events and Kalshi quotes by sport, exact native ID or full-team fixture plus start, side and strike. No old historical closing-line archives or assumed -110 prices.
- Primary later-date test: **Nov 2, 2026 Pacific game date**, which the prior game-line study excluded. Diagnostics: Oct 29–Nov 1. This is chronological retrospective OOS, not an untouched prospective trial: aggregate Nov 2 leg outcomes are already discussed in reports, and the archive has been researched repeatedly.
- Include every scheduled cohort event before outcome lookup. Missing, conflicting, push/scalar and unresolved outcomes stay explicit. Game_lines finals and master event finals must agree when both exist. Primary scoring uses verified full-game scores; absent independent agreement is a separate coverage limitation.
- Metadata-only coverage/schema inspection occurred before registration. No Nov 2 game-line candidate outcomes or performance statistics have been extracted for this rule.

## Fixed replay and candidate

1. One decision per fixture at scheduled start minus 30 minutes. Latest same-contract paired Kalshi asks at/before decision; primary quote age ≤15 minutes, both sides captured at the same instant. Reject crossed/invalid prices. Never use a later capture as an entry. Prespecified stale-availability sensitivity ≤24h is diagnostic only.
2. Moneyline, spread/puck line and game total, all available sports. A team total is allowed only with its own observed contract/semantics; do not synthesize one. CFB/live/team-total gaps must be reported rather than filled from other sports or pregame data. Moneyline ties require verified contract semantics; otherwise exclude. Integer non-ML strikes require explicit binary semantics; absent proof exclude rather than silently calling a push a loss. Half-point lines have unambiguous strict comparisons.
3. G01 uses joint residual margin/total standard deviation with Normal tails and its original continuity/no-push conditioning. This is an independently generated research forecast being tested for calibration, not an already approved serving probability. Report train/residual/feature cutoffs.
4. Original admission control: own p ≥.85; .10≤ask≤.97; p_risk=max(.001,p−.05); p_risk minus fee-inclusive cost ≥.03. Candidate adds abs(p−paired_ask_fair)≤.10. The 5pp haircut is a stress assumption, not a confidence interval. Pick at most **one game-line family per fixture** by largest risk-adjusted edge, ties by market/side/strike/quote ID. Outcome-blind selection.
5. One $1-payoff contract per selected leg in price-only research. Fee cost uses 0.07*q*(1−q), conservative cent-ceiled total debit; prespecified centicent and +1¢/+2¢ slippage sensitivities. Series-specific verified fee multipliers supersede the default; otherwise fees stay explicitly assumed and execution cannot pass.
6. Diagnostic normal-rung arm: nearest previously captured actual sportsbook main line of same market/event (ML inherently normal; spread/total exact same half-point line), .55≤p, with otherwise identical risk/edge/veto/time rules. It cannot be used to rescue a failed ≥85% primary hypothesis or receive promotion this round.
7. Before grading, write a forecast/selection-only file with hashes. Join outcomes only after selection. Include rejected candidates and reasons; never drop an ungraded selection to improve ROI. Binary outcomes yield lower/upper profit bounds for unresolved entries. Pushes receive no invented Kalshi refund.
8. Closes: exact same fixture/side/strike paired prices strictly before start, within 15 minutes. Record no-vig close minus cost and fair close minus fair entry. Historical missing tickers, depth, bid/ask, rules and issuance evidence are explicit. A simulated buy at an ask is not an actual fill; volume is not depth.

## Tests and success criteria (all required, per sport × market × side × normal/alt segment)

- Report count, events, dates, actual hit/mean p, Brier, log loss, 10-bin reliability, paired losses versus normalized paired asks, monetary ROI, missing-outcome bounds and exact close coverage. Report the ≥85/90/95% regions and unfiltered/vetoed selection separately. Whole-date paired bootstrap: 10,000 draws, seed 20261103. One-date intervals are not estimable; small-date intervals are descriptive only. No row-IID uncertainty claims.
- Admission needs ≥500 settled binary selections, ≥200 distinct events and ≥60 dates, ≥80% verified exact-contract close coverage, positive 95% lower bounds for net ROI and net close value, positive paired Brier AND log-loss gains against the price benchmark, and a selected calibration-error interval wholly within ±3pp. The fixed veto must not introduce clear deterioration versus control. No pooled sport/market success subsidizes a failed segment.
- Also require exact ticker/side/rules, historically available probability inputs/versions, actual series fee verification, and observed taker depth or timestamped maker-fill evidence. Retrospective forecast reconstruction alone cannot satisfy original issuance proof.
- **Promote only if every gate passes and a fresh unchanged-policy confirmation exists.** Otherwise retain all production policies, bankroll caps and builders; write a rejection/coverage diagnosis. No real bets or RFQs, no push.
- No combination can be promoted from single-leg success. Report the independent p^k and union-bound failure-budget implications as arithmetic diagnostics only; ≥250× combo use still requires exact RFQ economics and separately validated joint failure/portfolio outcomes. No invented joint ROI.

## Required artifacts

PROMPT.md (this immutable registration), input/extraction manifest, model artifact/cutoffs, forecast-only selections and lock, independently joined graded rows, metrics/buckets/coverage, meaningful verification tests, promotion decision, REPORT.md with measured results/edge estimate/limitations and a concrete next step. Commit this registration before outcome extraction; commit final artifacts locally, never push.
