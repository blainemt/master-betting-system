# FBQ-997 progress checkpoint
- Decisions: preregistered primary H1 mega vs 2/3-stage rollover on F3 Dec-2026 high-prob legs with haircut fit on real recorded fills pre-Dec-3 excluding Nov 28-29; reserve Dec 28-30 excluded from primary. No maker claims (fbq404_work/shadow_sim.parquet absent).
- Completed: input schema audit; F3 extraction 24 dates, 77,641 tickers, 154,182 ticker-sides, 71,796 graded joined to results (22 ET dates); haircut panel 517 tickets computable, 158 train pre-Dec-3 excl holdout.
- Remaining: run full script (haircut model, H1/H2/H3, feature discovery, model baselines, bootstrap/BH-Holm, preds), write report+metrics.
- Artifacts: research/freebuff_runs/fbq997_preregistration.json; research/freebuff_runs/fbq997_work/F3_legs_joined.parquet.
