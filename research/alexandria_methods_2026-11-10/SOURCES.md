# Sources for alexandria_methods_2026-11-10

Fetched 2026-11-10 ~01:05–01:23 America/Los_Angeles (PST).
Firecrawl CLI v1.23.3, authenticated via stored credentials (`/home/box/.config/firecrawl-cli`).
Used only the free Alexandria Research Index (`firecrawl research search-papers`, `inspect-paper`, `read-paper`).
No paid third-party Alexandria providers; no terms accepted; no credits bought.
`firecrawl search` / `scrape` were not used. Paper PDFs were pulled with curl from arXiv and converted with pdftotext.

Credit check: 100,584 remaining before and after (delta 0). Budget cap was ~300 credits.

## Search queries (search-papers, limit 15–20)

- empirical Bayes / Tweedie winner's curse for extreme probability estimates
- Bayesian shrinkage of forecast probabilities toward market odds after selecting on model edge
- selective inference after top-k selection (retry without category filter after a 504)
- NBA minutes / playing-time distributions and propagation into counting stats
- NB / zero-inflated / Conway-Maxwell-Poisson for sports count props
- copula / shared-game-factor models for same-game parlays
- conformal / Venn-Abers under small samples and distribution shift (retry without categories after a 504)
- pregame basketball minutes models, substitution hazards
- James-Stein / empirical Bayes for binomial rates after ranking

JSON dumps: `search_*.json` in this folder (not all committed).

## Primary papers (new relative to PAPERS_REVIEW, jane_street_deep_dive, methods_literature, outside_models_review)

- James, Radchenko & Rava (2020). Irrational Exuberance: Correcting Bias in Probability Estimates. https://arxiv.org/abs/1910.13570
- Watts (2026). Modeling the Joint Distribution of Box Score Statistics: A Gaussian Copula Approach. https://arxiv.org/abs/2611.10152
- Zrnic & Fithian (2024). A Flexible Defense Against the Winner's Curse. https://arxiv.org/abs/2411.18569
- Bakshi, Gao, Gao & Panigrahi (2026). Flexible Inference for Winners with Conditional Validity. https://arxiv.org/abs/2607.18545
- Satopää, Salikhov, Tetlock & Mellers (2017). Bayesian Ensembles of Binary-Event Forecasts: When Is It Appropriate to Extremize or Anti-Extremize? https://arxiv.org/abs/1705.02391
- van der Wurp, Groll, Kneib, Marra & Radice (2019). Generalised Joint Regression for Count Data with a Focus on Modelling Football Matches. https://arxiv.org/abs/1908.00823
- Thomas et al. (2013). Competing Process Hazard Function Models for Player Ratings in Ice Hockey. https://arxiv.org/abs/1208.0799
- Sellers & Shmueli (2010). A flexible regression model for count data (COM-Poisson). https://arxiv.org/abs/1011.2077
- Zhang, Rastelli & Friel (2026). Bayesian Conway-Maxwell-Poisson model with spike-and-slab priors … football scores. https://arxiv.org/abs/2607.18009
- Boström (2024). Conformal Predictive Systems Under Covariate Shift. https://arxiv.org/abs/2404.15018
- Audited Conformal Prediction for Classification under Unknown Distribution Shift (2026). https://arxiv.org/abs/2606.14909
- van der Laan & Alaa (2024). Self-Calibrating Conformal Prediction. https://arxiv.org/abs/2402.07307 — related to the already-cited 2025 generalized Venn-Abers paper by the same authors; not treated as a new family.
- Reid, Taylor & Tibshirani (2015). Post-selection point and interval estimation of signal sizes in Gaussian samples. https://arxiv.org/abs/1405.3340
- Breaking the Winner's Curse with Bayesian Hybrid Shrinkage (2025). https://arxiv.org/abs/2511.06318
- Efron (2011). Tweedie's Formula and Selection Bias. JASA. pmid:22505788

Local PDF/text cache (not committed): `pdfs/`, `txt/`.

## Already covered elsewhere — not reused as "new"

Venn-Abers (arXiv:2502.05676), log opinion pool (2608.11505), form C / Jane Street adverse selection, Dixon-Coles / Michels, ParlayMarket, Moshrefi, Walsh & Joshi, Baker-McHale, bivariate CMP (2409.17129), Rotogrinders / Unabated / Engelmann minutes pages, Whelan parlays.
