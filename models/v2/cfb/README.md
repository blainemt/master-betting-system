# CFB research model

Run from repository root:

```sh
python3 -m models.v2.cfb.data
python3 -m models.v2.cfb.enrich_data
python3 models/v2/cfb/train_eval.py
python3 -c 'from models.v2.cfb.core import load; from models.v2.cfb.games import run; run(load()[0])'
python3 models/v2/cfb/predict_daily.py --date 2026-10-31
python3 models/v2/cfb/report.py
```

Research only; no CFB live admission. See `research/loop_runs/nflcfb_2026-10-30/C_PREREG.md` and `C_SUMMARY.md` for full results, features, family selection, leakage checks and limitations. `results.json` contains CV/2025/2026 losses, game-cluster CIs, More/Less deciles, ECE and top20 hit comparisons. Baseline = three pooled role pseudo-games plus prior-ten mean. GLM, fixed LightGBM/XGBoost and ensemble compete on 2024 only. Weekly expanding fits use strictly earlier PT dates. Counts use training-only NB dispersion; yards use smoothed empirical residual quantiles. No posted CFB prop-line history: market-relative edge is unproven. Market-only game output never substitutes the independent research distribution for sportsbook probabilities.

Raw JSON and HTTP receipts are immutable cached source files under data/raw/cfb; normalized panels there are rebuildable derived files. The serialized artifacts are trusted local pickles. Missing data or unsafe cutoffs cause daily prediction to exit nonzero before writing. Raw distributions are not consumed by any newly added shared runtime hook.

| Market | Chosen | 2024 CV LL | 2025 LL / baseline | 2026 LL / baseline |
|---|---|---:|---:|---:|
| player_pass_yds | glm | 0.68064 | 0.70229 / 0.72662 | 0.69954 / 0.71580 |
| player_rush_yds | glm | 0.67858 | 0.66951 / 0.68731 | 0.65972 / 0.67918 |
| player_reception_yds | ensemble | 0.67334 | 0.67423 / 0.67742 | 0.67614 / 0.67812 |
| player_receptions | glm | 0.67986 | 0.68043 / 0.68069 | 0.67175 / 0.67615 |
| player_pass_tds | ensemble | 0.65375 | 0.64965 / 0.65724 | 0.66019 / 0.66807 |
| player_pass_completions | baseline | 0.75099 | 0.78213 / 0.78213 | 0.77652 / 0.77652 |

Daily refresh: `python3 -m models.v2.cfb.data`, then `python3 -m models.v2.cfb.enrich_data`, then `python3 models/v2/cfb/predict_daily.py --date YYYY-MM-DD`. Acquisition reads ESPN through the next 14 days; changing scoreboards, non-final summaries, and rosters are stored as immutable timestamped snapshots. Only unstarted games are exported. If either normalized panel is missing, restore the verified `data/raw/cfb` Drive archive and rerun the two refresh commands. The offloader must retain this entire active tree. The existing fitted artifacts use the October 2026 frozen research cutoff; refresh updates feature history, not the fitted model or admission decisions.
