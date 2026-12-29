# OddsQuant Football CLV & Market Movement Research Kit (5,000-Match Open Sample)

A clean, zero-null **5,000-match stratified sample** of historical football Opening-to-Closing (CLV) multi-market odds across **143 countries and 650 leagues** (2023–2026), extracted from the full **194,200+ match / 1,047-league** [OddsQuant Quantitative Football Market Data API](https://getoddsquant.com).

## What's Inside This Repository

| File | Description |
| :--- | :--- |
| `oddsquant_football_clv_sample_5k.csv` | 5,000 fully enriched matches (44 columns): FT/HT scores, Opening & Closing 1X2, Over/Under 2.5, BTTS, Asian Handicap line/prices, opening & closing overround (vig), fair closing probabilities, and de-vigged probability shifts (`dp_*` in percentage points). |
| `oddsquant_clv_research_demo.ipynb` | Reproducible Jupyter Notebook demonstrating proportional de-vigging, **Fake Longshot Trap vs. True De-Vigged Steam ($\Delta P \ge +8\text{pp}$)** analysis, and querying the live OddsQuant REST API in Python. |

## Key Empirical Findings (Full 85,018-Match 4-Year Study, 2023–2026)

Average closing 1X2 market overround (vig): **8.72%** across 6 global bookmakers (`bet365`, `1xBet`, `Unibet`, `Betfair`, `bwin`, `William Hill`).

| Market Pattern | De-Vigged Definition | Sample (N) | Win Rate | Mid-Move Yield | Close Yield | Z-Score |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| **Underdog Steam** | Open `3.20–6.50`, $\Delta P \ge +8.0\text{pp}$ | 1,326 | 38.3% | **+28.02%** | **+0.76%** | +6.2 |
| **Locked Draw Anomaly** | Draw $\Delta P \ge +6.0\text{pp}$ & Under 2.5 $\Delta P \ge +5.0\text{pp}$ | 131 | 31.3% | **+41.19%** | **+12.90%** | +2.1 |
| **Crushing Favorite** | Win $\Delta P \ge +6.0\text{pp}$ & Over 2.5 $\Delta P \ge +6.0\text{pp}$ | 2,319 | 68.6% | **+12.06%** | **0.00%** | +6.7 |
| **Asian Handicap Extreme** | Main AH line $\Delta P \ge +16.0\text{pp}$ | 2,002 | 51.5% | **+27.63%** | -2.67% | +10.4 |
| **Retail Bubble (Trap)** | Open $\ge 6.50$, naive drop $\ge 15\%$, real $\Delta P < 2.5\text{pp}$ | 961 | 7.0% | **-29.33%** | **-36.68%** | -4.6 |

> **Why naive percentage drops mislead models:** When a longshot moves from `12.00` to `9.50`, a naive drop scanner screams **-20.8% DROP!**, yet the actual de-vigged implied probability moved by barely **+1.8 percentage points** — statistically indistinguishable from noise (`-36.68%` closing ROI across 961 matches, $z = -4.6$). Measuring de-vigged $\Delta P$ strips out bookmaker overround and longshot denominator distortion.

## Quickstart: Query All 194,200+ Matches via REST API

Claim a free **500 req/month Sandbox API key** (no credit card required) at **[getoddsquant.com](https://getoddsquant.com)**:

```python
import requests

API_KEY = "oq_live_YOUR_FREE_SANDBOX_KEY"

# 1. Exact/tolerance historical 1X2 distribution across 194,200+ matches
resp = requests.post(
    "https://api.getoddsquant.com/v1/patterns/1x2",
    headers={"X-API-Key": API_KEY, "Content-Type": "application/json"},
    json={
        "home_odds": 1.85,
        "draw_odds": 3.40,
        "away_odds": 4.20,
        "tolerance": 0.05,
        "odds_type": "close",
    },
    timeout=15,
)
print(resp.json()["distribution"])

# 2. Public 4-year out-of-sample benchmark JSON (no key needed)
benchmarks = requests.get("https://api.getoddsquant.com/v1/signals/performance", timeout=15).json()
print("Dataset size:", benchmarks["dataset_size"])
```

- **Interactive Playground & Free Key:** [https://getoddsquant.com](https://getoddsquant.com)
- **OpenAPI 3.0.3 Spec:** [https://api.getoddsquant.com/v1/openapi.json](https://api.getoddsquant.com/v1/openapi.json)

---

*Disclaimer: Strictly for statistical research, machine learning, and quantitative sports market analysis. OddsQuant is not a sportsbook and provides no wagering or financial advice.*
