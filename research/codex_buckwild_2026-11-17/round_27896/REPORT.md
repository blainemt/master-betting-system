# Round 27896 — prevent post-play score leakage in football clock inputs

## Head-coach review

R27895 protected training against finals arriving after a prediction, but it left a more basic leak in the upstream football adapter: the two score fields it treated as pre-play are documented as end-of-play totals. A scoring play could feed its own result into the supposedly pre-snap state. That defect makes any future fit using the old adapter's score difference unreliable. R27893–27895 used synthetic data only and reported no historical results, so this finding does not invalidate a reported football performance score. The wider program still lacks proven market-beating, executable evidence. Individual substantive reviews of all earlier rounds remain incomplete.

## Work completed

The [new pre-play wrapper](preplay_clock.py) maps `posteam_score` and `defteam_score` into home and away scores before calling the existing in-memory state and boundary-selection code. It requires the offense and defense to be the distinct named game teams and ignores the source's post-play total fields. It does not modify R27893 or make its direct `pre_snap_state` call safe for nflfastR rows: future NFL work must use the new wrapper or make an equivalent correction.

The [nflfastR field documentation](https://nflfastr.com/reference/fast_scraper.html) distinguishes start-of-play possession/defense scores from end-of-play home/away totals. It describes `spread_line` as the closing line, with a positive value indicating the home favorite; mapping its sign and proving that any particular value was available before kickoff remain separate tasks. This documentation does not authenticate the historical archive's receipt times or establish the eligibility of any actual game.

Four [synthetic tests](test_preplay_clock.py) passed. They cover home and away possession, invariance to altered post-play totals, rejection of missing or inconsistent pre-play fields, spread-declaration rejection, and boundary selection. Run:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s research/codex_buckwild_2026-11-17/round_27896 -p 'test_preplay_clock.py' -v
```

The [engineering specification](PREREG.md) was committed as `6d1d25c7f` before testing. This is not a registered statistical look. No actual archive row or outcome was examined, no existing preregistration was retired, and no fitting or scoring was performed. The requested historical walk-forward comparison remains incomplete: an eligible preregistration closure, family/sample/embargo reconciliation, authenticated spread and final timing, actual source integrity and eligible pre-snap ordering remain necessary. A pregame-custody flag supplied by a caller is not proof.

## Scoreboard and limits

No new Brier, log loss, game-clustered interval, Holm result, market comparison, calibration or paper ROI is available. No 750x+ paper ticket, fill, calibrated joint probability or paper hit was produced. Before costs, fair gross breakeven requires a joint hit probability of 0.1333% at 750x and 0.1000% at 1000x; this work does not estimate either. The shared scoreboard has unrelated working-tree changes; [the round entry](SCOREBOARD_ENTRY.md) records that no new score is available without staging those changes.

No sealed outcome, forward-gate check, live database, real-bet data, placement code or protected process was accessed; no bet, order or RFQ was placed. Approximately 21 GiB was free, below the 25 GB threshold. This round created no bulky derived files to compress and deleted nothing. Broad regrading and a new empirical quant test were not performed in this one-item round.
