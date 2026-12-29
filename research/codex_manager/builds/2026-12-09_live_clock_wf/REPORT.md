# College live-total clock walk-forward — December 9, 2026

The clock model improved on the specified clock-free baseline in this **exposed historical diagnostic**: log loss fell by 0.10577 and Brier by 0.04849. This does not establish an edge against a live market or support promotion. The clock-free baseline is deliberately limited: it sees points and the retrospective total line but cannot know how much time has elapsed, which makes it a weak comparator.

| Game-weighted metric | Clock-free | Clock model | Clock minus baseline | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Log loss | 0.616102 | 0.510337 | -0.105765 | [-0.114687, -0.096650] | 0.000800 |
| Brier | 0.214562 | 0.166071 | -0.048492 | [-0.052451, -0.044586] | 0.000800 |

There were 717 test games and 2,867 second-half states across 17 UTC dates, November 8–24. Input includes 999 valid games and 3,995 states from 1,006 scheduled games with a unique half-point explicit total; six final scores did not match the last play and one had no valid final wallclock. The two prespecified comparisons used 5,000 whole-game bootstrap draws and Holm correction. Intervals assume independent games, not independent dates or teams; prior exposure and retrospective data limit inference.

For each test date, both models refit using only earlier game dates whose last play timestamp is before that UTC date began; each game has equal fitting and scoring weight. [metrics.json](metrics.json) records each fold's latest training date and final timestamp. Three synthetic tests pass for date and completion separation, choosing only an earlier-or-equal clock state, and no future-first-play substitution. States are reconstructed from postgame files and may be stale or revised, not verified as received at the time. The total is a retrospectively labeled closing line, not an authenticated pregame observation. Possession is unavailable; no possession was inferred. The total line is a pregame scoring proxy, not a team-strength rating.

**v2 comparison unavailable:** `clock_emp_v2` predicts NBA home-win probability and has no NCAAB total distribution or total probability; scoring it against this over/under outcome would be invalid. **ROI unavailable:** no matched historical executable live ask was identified for the selected college games; a retrospective closing total is not a live ask, and no fills or economic return are assumed.

The newer NBA live capture overlaps frozen forward cohorts, the NBA historical game-winner family is closed, and the existing college game-winner clock study prohibits another historical window hop. The distinct college total target was selected before scoring, with its fixed protocol and hash registered in the shared ledger. The Nov 25–Dec 10 college cohort was excluded. This is not a forward look, and the NBA v2 request remains unfulfilled pending an eligible unsealed target and applicable model. No bets, model promotion, production changes, or protected process changes were made.

Reproduction: `OPENBLAS_NUM_THREADS=1 python3 -m unittest discover -s research/codex_manager/builds/2026-12-09_live_clock_wf -p 'test_*.py' -v`. The already-scored look is closed; do not rerun the study for further analysis. Inputs are mutable so the saved metrics and fold audit are the authoritative result of this run.
