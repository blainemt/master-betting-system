# W4 confidence audit — NOT-READY

Offline retrospective audit. Earliest exact contract before filtering; source cohorts overlap and are never pooled. Binary grades only; void/push/ungraded excluded. No independently locked forward test or held-out date split is asserted. Wilson intervals assume independent trials; correlated legs and overlapping tickets violate that assumption.

| Source | Cohort | Wins/n | Hit | Wilson 95% | Mean Model |
|---|---|---:|---:|---|---:|
| pick_log | <50 | 272/573 | 47.5% | 43.4%–51.6% | 36.6% |
| pick_log | 50-70 | 1077/1845 | 58.4% | 56.1%–60.6% | 58.0% |
| pick_log | 70-80 | 212/291 | 72.9% | 67.5%–77.6% | 73.9% |
| pick_log | 80-89 | 49/90 | 54.4% | 44.2%–64.3% | 83.3% |
| pick_log | 89-90 | 1/4 | 25.0% | 4.6%–69.9% | 89.5% |
| pick_log | 90-95 | 15/19 | 78.9% | 56.7%–91.5% | 92.3% |
| pick_log | 95-100 | 20/27 | 74.1% | 55.3%–86.8% | 97.5% |
| pick_log | >=89 | 36/50 | 72.0% | 58.3%–82.5% | 94.9% |
| pick_log | requested joint filter | 0/0 | — | — | — |
| pick_log | full parlay_rules admission | 0/0 | — | — | — |

pick_log: dates ['2026-10-21', '2026-10-22', '2026-10-23']; ≥89 props missing starter evidence: 50.

| official_list | <50 | 0/0 | — | — | — |
| official_list | 50-70 | 71/107 | 66.4% | 57.0%–74.6% | 63.4% |
| official_list | 70-80 | 34/42 | 81.0% | 66.7%–90.0% | 75.8% |
| official_list | 80-89 | 33/43 | 76.7% | 62.3%–86.8% | 83.6% |
| official_list | 89-90 | 1/2 | 50.0% | 9.5%–90.5% | 89.1% |
| official_list | 90-95 | 19/25 | 76.0% | 56.6%–88.5% | 93.3% |
| official_list | 95-100 | 71/73 | 97.3% | 90.5%–99.2% | 96.9% |
| official_list | >=89 | 91/100 | 91.0% | 83.8%–95.2% | 95.9% |
| official_list | requested joint filter | 0/0 | — | — | — |
| official_list | full parlay_rules admission | 0/0 | — | — | — |

official_list: dates ['2026-10-21', '2026-10-22']; ≥89 props missing starter evidence: 100.


## Paper combo replay

Graded universe only; earliest captures must all precede the first start. Full current combo_reasons applied without threshold changes. This omits unknown outcomes and cannot estimate prospective strategy performance. UTC start dates define nights. Overlapping tickets are dependent; no ticket CI is claimed.

Admitted legs: 0; 2–4 leg tickets: 0.

| Source | Night | Legs | Wins/n | Joint hit | Independent estimate |
|---|---|---:|---:|---:|---:|

Rejection counts (a row may have several): {'Kalshi yes ask must be > 0 and <= 0.90': 3064, 'Prop requires a starter in the confirmed lineup': 3110, 'Model probability must be >= 0.89 and <= 1': 2991, 'Model % exceeds Kalshi ask by > 0.15 (market disagreement; long-shot by price)': 5}

Live scan replay (original logged estimator; separate cohort):
{
  "methodology": "Original v1 logged live estimates, exact scan_ts batches only; first admission per ticker-set; current full rules. No final-box starter evidence injected. Separate from pregame replay and v2 evaluation.",
  "by_size": {
    "2": {
      "n": 135,
      "wins": 112,
      "joint_hit": 0.8296296296296296,
      "independent_estimate": 0.8877860928148148
    },
    "3": {
      "n": 161,
      "wins": 101,
      "joint_hit": 0.6273291925465838,
      "independent_estimate": 0.8298347984086957
    },
    "4": {
      "n": 85,
      "wins": 25,
      "joint_hit": 0.29411764705882354,
      "independent_estimate": 0.7793351147258768
    }
  },
  "tickets": [
    {
      "scan_ts": 1792637167.8573508,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR8",
        "KXNBASPREAD-26OCT21PHXPOR-POR9"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.89319637
    },
    {
      "scan_ts": 1792637167.8573508,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR7",
        "KXNBASPREAD-26OCT21PHXPOR-POR8"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.90819531
    },
    {
      "scan_ts": 1792637167.8573508,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR8",
        "KXNBATOTAL-26OCT21GSWLAL-226"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.88465267
    },
    {
      "scan_ts": 1792637167.8573508,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR8",
        "KXNBATOTAL-26OCT21GSWLAL-224"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.8970885
    },
    {
      "scan_ts": 1792637167.8573508,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR7",
        "KXNBASPREAD-26OCT21PHXPOR-POR9"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.90015903
    },
    {
      "scan_ts": 1792637167.8573508,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR9",
        "KXNBATOTAL-26OCT21GSWLAL-226"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.87682471
    },
    {
      "scan_ts": 1792637167.8573508,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR9",
        "KXNBATOTAL-26OCT21GSWLAL-224"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.8891505
    },
    {
      "scan_ts": 1792637167.8573508,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR7",
        "KXNBATOTAL-26OCT21GSWLAL-226"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.8915487299999999
    },
    {
      "scan_ts": 1792637167.8573508,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR7",
        "KXNBATOTAL-26OCT21GSWLAL-224"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.9040815
    },
    {
      "scan_ts": 1792637167.8573508,
      "tickers": [
        "KXNBATOTAL-26OCT21GSWLAL-224",
        "KXNBATOTAL-26OCT21GSWLAL-226"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.8806454999999999
    },
    {
      "scan_ts": 1792637167.8573508,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR8",
        "KXNBASPREAD-26OCT21PHXPOR-POR9",
        "KXNBATOTAL-26OCT21GSWLAL-226"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8323696972029999
    },
    {
      "scan_ts": 1792637167.8573508,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR8",
        "KXNBASPREAD-26OCT21PHXPOR-POR9",
        "KXNBATOTAL-26OCT21GSWLAL-224"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8440705696499999
    },
    {
      "scan_ts": 1792637167.8573508,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR7",
        "KXNBASPREAD-26OCT21PHXPOR-POR8",
        "KXNBATOTAL-26OCT21GSWLAL-226"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.846347209389
    },
    {
      "scan_ts": 1792637167.8573508,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR7",
        "KXNBASPREAD-26OCT21PHXPOR-POR8",
        "KXNBATOTAL-26OCT21GSWLAL-224"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8582445679499999
    },
    {
      "scan_ts": 1792637167.8573508,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR8",
        "KXNBATOTAL-26OCT21GSWLAL-224",
        "KXNBATOTAL-26OCT21GSWLAL-226"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.83599677315
    },
    {
      "scan_ts": 1792637167.8573508,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR7",
        "KXNBASPREAD-26OCT21PHXPOR-POR9",
        "KXNBATOTAL-26OCT21GSWLAL-226"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.838858200057
    },
    {
      "scan_ts": 1792637167.8573508,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR7",
        "KXNBASPREAD-26OCT21PHXPOR-POR9",
        "KXNBATOTAL-26OCT21GSWLAL-224"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8506502833499999
    },
    {
      "scan_ts": 1792637167.8573508,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR9",
        "KXNBATOTAL-26OCT21GSWLAL-224",
        "KXNBATOTAL-26OCT21GSWLAL-226"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8285993509499999
    },
    {
      "scan_ts": 1792637167.8573508,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR7",
        "KXNBATOTAL-26OCT21GSWLAL-224",
        "KXNBATOTAL-26OCT21GSWLAL-226"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8425135498499998
    },
    {
      "scan_ts": 1792637167.8573508,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR8",
        "KXNBASPREAD-26OCT21PHXPOR-POR9",
        "KXNBATOTAL-26OCT21GSWLAL-224",
        "KXNBATOTAL-26OCT21GSWLAL-226"
      ],
      "legs": 4,
      "y": 1,
      "independent_estimate": 0.7865893638568349
    },
    {
      "scan_ts": 1792637167.8573508,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR7",
        "KXNBASPREAD-26OCT21PHXPOR-POR8",
        "KXNBATOTAL-26OCT21GSWLAL-224",
        "KXNBATOTAL-26OCT21GSWLAL-226"
      ],
      "legs": 4,
      "y": 1,
      "independent_estimate": 0.7997981128726049
    },
    {
      "scan_ts": 1792637167.8573508,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR7",
        "KXNBASPREAD-26OCT21PHXPOR-POR9",
        "KXNBATOTAL-26OCT21GSWLAL-224",
        "KXNBATOTAL-26OCT21GSWLAL-226"
      ],
      "legs": 4,
      "y": 1,
      "independent_estimate": 0.792720999053865
    },
    {
      "scan_ts": 1792637441.43478,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR4",
        "KXNBASPREAD-26OCT21PHXPOR-POR6"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.8881319
    },
    {
      "scan_ts": 1792637441.43478,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR4",
        "KXNBASPREAD-26OCT21PHXPOR-POR5"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.8971702
    },
    {
      "scan_ts": 1792637441.43478,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR5",
        "KXNBASPREAD-26OCT21PHXPOR-POR6"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.8802905
    },
    {
      "scan_ts": 1792637713.7867792,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR6",
        "KXNBASPREAD-26OCT21PHXPOR-POR7"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.89168313
    },
    {
      "scan_ts": 1792637816.8720405,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR6",
        "KXNBASPREAD-26OCT21PHXPOR-POR8"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.88661916
    },
    {
      "scan_ts": 1792637816.8720405,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR5",
        "KXNBASPREAD-26OCT21PHXPOR-POR8"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.89379864
    },
    {
      "scan_ts": 1792637816.8720405,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR8",
        "KXNBATOTAL-26OCT21SACLAC-217"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.8980876799999999
    },
    {
      "scan_ts": 1792637816.8720405,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR6",
        "KXNBATOTAL-26OCT21SACLAC-217"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.9159068799999999
    },
    {
      "scan_ts": 1792637816.8720405,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR5",
        "KXNBASPREAD-26OCT21PHXPOR-POR7"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.9031929200000001
    },
    {
      "scan_ts": 1792637816.8720405,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR5",
        "KXNBATOTAL-26OCT21SACLAC-217"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.92332352
    },
    {
      "scan_ts": 1792637816.8720405,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR7",
        "KXNBATOTAL-26OCT21SACLAC-217"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.90752704
    },
    {
      "scan_ts": 1792637816.8720405,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR6",
        "KXNBASPREAD-26OCT21PHXPOR-POR8",
        "KXNBATOTAL-26OCT21SACLAC-217"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.853991574912
    },
    {
      "scan_ts": 1792637816.8720405,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR5",
        "KXNBASPREAD-26OCT21PHXPOR-POR8",
        "KXNBATOTAL-26OCT21SACLAC-217"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8609068500479999
    },
    {
      "scan_ts": 1792637816.8720405,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR7",
        "KXNBASPREAD-26OCT21PHXPOR-POR8",
        "KXNBATOTAL-26OCT21SACLAC-217"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.846178212096
    },
    {
      "scan_ts": 1792637816.8720405,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR5",
        "KXNBASPREAD-26OCT21PHXPOR-POR6",
        "KXNBATOTAL-26OCT21SACLAC-217"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8779883351679999
    },
    {
      "scan_ts": 1792637816.8720405,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR6",
        "KXNBASPREAD-26OCT21PHXPOR-POR7",
        "KXNBATOTAL-26OCT21SACLAC-217"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.862967462336
    },
    {
      "scan_ts": 1792637816.8720405,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR5",
        "KXNBASPREAD-26OCT21PHXPOR-POR7",
        "KXNBATOTAL-26OCT21SACLAC-217"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.869955420544
    },
    {
      "scan_ts": 1792637919.8737328,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR9",
        "KXNBATOTAL-26OCT21SACLAC-213"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.86405715
    },
    {
      "scan_ts": 1792637919.8737328,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR8",
        "KXNBASPREAD-26OCT21PHXPOR-POR9",
        "KXNBATOTAL-26OCT21SACLAC-213"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.82880361828
    },
    {
      "scan_ts": 1792638023.0295331,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR10",
        "KXNBASPREAD-26OCT21PHXPOR-POR8"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.90719064
    },
    {
      "scan_ts": 1792638023.0295331,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR10",
        "KXNBASPREAD-26OCT21PHXPOR-POR9"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.9000132
    },
    {
      "scan_ts": 1792638023.0295331,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR10",
        "KXNBATOTAL-26OCT21SACLAC-215"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.85628748
    },
    {
      "scan_ts": 1792638023.0295331,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR10",
        "KXNBATOTAL-26OCT21SACLAC-213"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.87149232
    },
    {
      "scan_ts": 1792638023.0295331,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR8",
        "KXNBATOTAL-26OCT21SACLAC-215"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.87097602
    },
    {
      "scan_ts": 1792638023.0295331,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR9",
        "KXNBATOTAL-26OCT21SACLAC-215"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.8640850999999999
    },
    {
      "scan_ts": 1792638023.0295331,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR10",
        "KXNBASPREAD-26OCT21PHXPOR-POR8",
        "KXNBATOTAL-26OCT21SACLAC-215"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.822549753288
    },
    {
      "scan_ts": 1792638023.0295331,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR10",
        "KXNBASPREAD-26OCT21PHXPOR-POR8",
        "KXNBATOTAL-26OCT21SACLAC-213"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.837155522592
    },
    {
      "scan_ts": 1792638023.0295331,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR10",
        "KXNBASPREAD-26OCT21PHXPOR-POR9",
        "KXNBATOTAL-26OCT21SACLAC-215"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8160419684399999
    },
    {
      "scan_ts": 1792638023.0295331,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR10",
        "KXNBASPREAD-26OCT21PHXPOR-POR9",
        "KXNBATOTAL-26OCT21SACLAC-213"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8305321809599999
    },
    {
      "scan_ts": 1792638023.0295331,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR10",
        "KXNBATOTAL-26OCT21SACLAC-213",
        "KXNBATOTAL-26OCT21SACLAC-215"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.7901820865439999
    },
    {
      "scan_ts": 1792638023.0295331,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR8",
        "KXNBASPREAD-26OCT21PHXPOR-POR9",
        "KXNBATOTAL-26OCT21SACLAC-215"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8300401470599998
    },
    {
      "scan_ts": 1792638023.0295331,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR8",
        "KXNBATOTAL-26OCT21SACLAC-213",
        "KXNBATOTAL-26OCT21SACLAC-215"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8037366712559999
    },
    {
      "scan_ts": 1792638023.0295331,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR9",
        "KXNBATOTAL-26OCT21SACLAC-213",
        "KXNBATOTAL-26OCT21SACLAC-215"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.7973777302799999
    },
    {
      "scan_ts": 1792638023.0295331,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR10",
        "KXNBASPREAD-26OCT21PHXPOR-POR8",
        "KXNBATOTAL-26OCT21SACLAC-213",
        "KXNBATOTAL-26OCT21SACLAC-215"
      ],
      "legs": 4,
      "y": 1,
      "independent_estimate": 0.7590489123341663
    },
    {
      "scan_ts": 1792638023.0295331,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR10",
        "KXNBASPREAD-26OCT21PHXPOR-POR9",
        "KXNBATOTAL-26OCT21SACLAC-213",
        "KXNBATOTAL-26OCT21SACLAC-215"
      ],
      "legs": 4,
      "y": 1,
      "independent_estimate": 0.7530435284764319
    },
    {
      "scan_ts": 1792638023.0295331,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR8",
        "KXNBASPREAD-26OCT21PHXPOR-POR9",
        "KXNBATOTAL-26OCT21SACLAC-213",
        "KXNBATOTAL-26OCT21SACLAC-215"
      ],
      "legs": 4,
      "y": 1,
      "independent_estimate": 0.7659610477069678
    },
    {
      "scan_ts": 1792638125.7921042,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR12",
        "KXNBATOTAL-26OCT21SACLAC-217"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.90611079
    },
    {
      "scan_ts": 1792638125.7921042,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR12",
        "KXNBATOTAL-26OCT21SACLAC-215"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.91741182
    },
    {
      "scan_ts": 1792638125.7921042,
      "tickers": [
        "KXNBATOTAL-26OCT21SACLAC-215",
        "KXNBATOTAL-26OCT21SACLAC-217"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.89100738
    },
    {
      "scan_ts": 1792638125.7921042,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR12",
        "KXNBATOTAL-26OCT21SACLAC-215",
        "KXNBATOTAL-26OCT21SACLAC-217"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.860624028342
    },
    {
      "scan_ts": 1792638228.9205315,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR12",
        "KXNBASPREAD-26OCT21PHXPOR-POR14"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.91886067
    },
    {
      "scan_ts": 1792638228.9205315,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-215"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.88642134
    },
    {
      "scan_ts": 1792638228.9205315,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-217"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.87215184
    },
    {
      "scan_ts": 1792638228.9205315,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR12",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-215"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.856194372306
    },
    {
      "scan_ts": 1792638228.9205315,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR12",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-217"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8424114622559999
    },
    {
      "scan_ts": 1792638228.9205315,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-215",
        "KXNBATOTAL-26OCT21SACLAC-217"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8126710845119999
    },
    {
      "scan_ts": 1792638228.9205315,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR12",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-215",
        "KXNBATOTAL-26OCT21SACLAC-217"
      ],
      "legs": 4,
      "y": 1,
      "independent_estimate": 0.7849590005301408
    },
    {
      "scan_ts": 1792638331.4839113,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-217"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.91678167
    },
    {
      "scan_ts": 1792638536.7001507,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-219"
      ],
      "legs": 2,
      "y": 0,
      "independent_estimate": 0.91102764
    },
    {
      "scan_ts": 1792638639.507616,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 2,
      "y": 0,
      "independent_estimate": 0.92572275
    },
    {
      "scan_ts": 1792638639.507616,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-223"
      ],
      "legs": 2,
      "y": 0,
      "independent_estimate": 0.9185834999999999
    },
    {
      "scan_ts": 1792638639.507616,
      "tickers": [
        "KXNBATOTAL-26OCT21SACLAC-221",
        "KXNBATOTAL-26OCT21SACLAC-223"
      ],
      "legs": 2,
      "y": 0,
      "independent_estimate": 0.9384625
    },
    {
      "scan_ts": 1792638639.507616,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-221",
        "KXNBATOTAL-26OCT21SACLAC-223"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.89332245375
    },
    {
      "scan_ts": 1792638851.5105793,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBASPREAD-26OCT21PHXPOR-POR18"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.90574974
    },
    {
      "scan_ts": 1792638851.5105793,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR18",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 2,
      "y": 0,
      "independent_estimate": 0.90103524
    },
    {
      "scan_ts": 1792638851.5105793,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBASPREAD-26OCT21PHXPOR-POR18",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.865534451544
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBASPREAD-26OCT21PHXPOR-POR16"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.9130044
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21PHXPOR-POR16"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.88856922
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR16"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.87123729
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21PHXPOR-POR16"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.8989873200000001
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21PHXPOR-POR14"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.9044248
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR14"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.8867836
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21PHXPOR-POR14"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.9150288
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 2,
      "y": 0,
      "independent_estimate": 0.9231264
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-223"
      ],
      "legs": 2,
      "y": 0,
      "independent_estimate": 0.9126188
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.8630501800000001
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBAGAME-26OCT21SACLAC-LAC"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.8905394400000001
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 2,
      "y": 0,
      "independent_estimate": 0.89842032
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBATOTAL-26OCT21SACLAC-223"
      ],
      "legs": 2,
      "y": 0,
      "independent_estimate": 0.8881939400000001
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.87316908
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 2,
      "y": 0,
      "independent_estimate": 0.8808962400000001
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBATOTAL-26OCT21SACLAC-223"
      ],
      "legs": 2,
      "y": 0,
      "independent_estimate": 0.87086933
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 2,
      "y": 0,
      "independent_estimate": 0.9089539200000001
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBATOTAL-26OCT21SACLAC-223"
      ],
      "legs": 2,
      "y": 0,
      "independent_estimate": 0.89860764
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBASPREAD-26OCT21PHXPOR-POR16"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8565807280800001
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBASPREAD-26OCT21PHXPOR-POR16"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8398727475600001
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBASPREAD-26OCT21PHXPOR-POR16"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8666237764800001
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.8742930134400001
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-223"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.86434126548
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR16"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8173948254780001
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21PHXPOR-POR16"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.843429903624
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.850893885072
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-223"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.841208480574
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR16"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8269784356680001
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.834296828904
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-223"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.824800342443
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.8608702576320001
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-223"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.8510712958440001
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR14"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8319803735200001
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21PHXPOR-POR14"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.85848002016
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.86607718848
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-223"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.85621895816
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR14"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.84173499312
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.84918397536
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-223"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.83951803412
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.87623157888
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-223"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.86625776496
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-221",
        "KXNBATOTAL-26OCT21SACLAC-223"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.87392376288
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8192072308560001
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.8264568523680001
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBATOTAL-26OCT21SACLAC-223"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.8170496054060001
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.8527805677440001
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBATOTAL-26OCT21SACLAC-223"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.8430736878480001
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBATOTAL-26OCT21SACLAC-221",
        "KXNBATOTAL-26OCT21SACLAC-223"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.8505345169440001
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.8361467110080001
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBATOTAL-26OCT21SACLAC-223"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.8266291680360001
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBATOTAL-26OCT21SACLAC-221",
        "KXNBATOTAL-26OCT21SACLAC-223"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.8339444704080001
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBASPREAD-26OCT21PHXPOR-POR16"
      ],
      "legs": 4,
      "y": 1,
      "independent_estimate": 0.7879686117607921
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBASPREAD-26OCT21PHXPOR-POR16"
      ],
      "legs": 4,
      "y": 1,
      "independent_estimate": 0.8130664270935362
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.8202617052094081
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-223"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.8109249752733361
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBASPREAD-26OCT21PHXPOR-POR16"
      ],
      "legs": 4,
      "y": 1,
      "independent_estimate": 0.7972072119839521
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.8042621430634561
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-223"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.7951075301150521
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.8298789283572481
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-223"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.8204327291936161
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-221",
        "KXNBATOTAL-26OCT21SACLAC-223"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.8276931958236481
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR16"
      ],
      "legs": 4,
      "y": 1,
      "independent_estimate": 0.7758711683437177
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.782737284877733
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-223"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.7738276812800227
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.8076684757103425
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-223"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.7984750897608408
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-221",
        "KXNBATOTAL-26OCT21SACLAC-223"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.8055412409976624
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.7919145499956769
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-223"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.7829004850468957
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-221",
        "KXNBATOTAL-26OCT21SACLAC-223"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.7898288079234168
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR14"
      ],
      "legs": 4,
      "y": 1,
      "independent_estimate": 0.7897157705451842
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.7967044056827521
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-223"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.7876358196113841
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.822080467305216
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-223"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.8127230350854721
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-221",
        "KXNBATOTAL-26OCT21SACLAC-223"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.819915274334016
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.806045429411712
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-223"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.7968705179867039
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-221",
        "KXNBATOTAL-26OCT21SACLAC-223"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.803922469473312
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.7844728442677057
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBATOTAL-26OCT21SACLAC-223"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.7755434854513753
    },
    {
      "scan_ts": 1792639056.8000221,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBATOTAL-26OCT21SACLAC-221",
        "KXNBATOTAL-26OCT21SACLAC-223"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.7824067021367858
    },
    {
      "scan_ts": 1792639262.0974724,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-225"
      ],
      "legs": 2,
      "y": 0,
      "independent_estimate": 0.89851377
    },
    {
      "scan_ts": 1792639262.0974724,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-225"
      ],
      "legs": 2,
      "y": 0,
      "independent_estimate": 0.9145468
    },
    {
      "scan_ts": 1792639262.0974724,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBATOTAL-26OCT21SACLAC-225"
      ],
      "legs": 2,
      "y": 0,
      "independent_estimate": 0.8900703400000001
    },
    {
      "scan_ts": 1792639262.0974724,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBATOTAL-26OCT21SACLAC-225"
      ],
      "legs": 2,
      "y": 0,
      "independent_estimate": 0.87270913
    },
    {
      "scan_ts": 1792639262.0974724,
      "tickers": [
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBATOTAL-26OCT21SACLAC-225"
      ],
      "legs": 2,
      "y": 0,
      "independent_estimate": 0.8857063199999999
    },
    {
      "scan_ts": 1792639262.0974724,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-225"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.8661672742800001
    },
    {
      "scan_ts": 1792639262.0974724,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-225"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.842985619014
    },
    {
      "scan_ts": 1792639262.0974724,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-225"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.826542817023
    },
    {
      "scan_ts": 1792639262.0974724,
      "tickers": [
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-225"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.8388524556720001
    },
    {
      "scan_ts": 1792639262.0974724,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-225"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.85802780776
    },
    {
      "scan_ts": 1792639262.0974724,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-225"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.84129160132
    },
    {
      "scan_ts": 1792639262.0974724,
      "tickers": [
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-225"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.8538208924799999
    },
    {
      "scan_ts": 1792639262.0974724,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBATOTAL-26OCT21SACLAC-225"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.8187757057660001
    },
    {
      "scan_ts": 1792639262.0974724,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBATOTAL-26OCT21SACLAC-225"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.8309696694240001
    },
    {
      "scan_ts": 1792639262.0974724,
      "tickers": [
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBATOTAL-26OCT21SACLAC-225"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.8147612437680001
    },
    {
      "scan_ts": 1792639262.0974724,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-225"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.812638136729496
    },
    {
      "scan_ts": 1792639262.0974724,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-225"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.796787275610172
    },
    {
      "scan_ts": 1792639262.0974724,
      "tickers": [
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-225"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.808653767267808
    },
    {
      "scan_ts": 1792639262.0974724,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-225"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.7754624709309788
    },
    {
      "scan_ts": 1792639262.0974724,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-225"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.7870113739114704
    },
    {
      "scan_ts": 1792639262.0974724,
      "tickers": [
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-225"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.7716603739726728
    },
    {
      "scan_ts": 1792639262.0974724,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-225"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.7892997803584241
    },
    {
      "scan_ts": 1792639262.0974724,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-225"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.801054761324736
    },
    {
      "scan_ts": 1792639262.0974724,
      "tickers": [
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-225"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.785429838992352
    },
    {
      "scan_ts": 1792639262.0974724,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBATOTAL-26OCT21SACLAC-225"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.7644089989031377
    },
    {
      "scan_ts": 1792639364.9732766,
      "tickers": [
        "KXNBATOTAL-26OCT21SACLAC-223",
        "KXNBATOTAL-26OCT21SACLAC-225"
      ],
      "legs": 2,
      "y": 0,
      "independent_estimate": 0.8820517499999999
    },
    {
      "scan_ts": 1792639364.9732766,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-223",
        "KXNBATOTAL-26OCT21SACLAC-225"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.850297887
    },
    {
      "scan_ts": 1792639364.9732766,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-223",
        "KXNBATOTAL-26OCT21SACLAC-225"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.8353912124249999
    },
    {
      "scan_ts": 1792639364.9732766,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBATOTAL-26OCT21SACLAC-223",
        "KXNBATOTAL-26OCT21SACLAC-225"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.82754095185
    },
    {
      "scan_ts": 1792639364.9732766,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBATOTAL-26OCT21SACLAC-223",
        "KXNBATOTAL-26OCT21SACLAC-225"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.8113994048250001
    },
    {
      "scan_ts": 1792639364.9732766,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-223",
        "KXNBATOTAL-26OCT21SACLAC-225"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.8053171287777
    },
    {
      "scan_ts": 1792639364.9732766,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-223",
        "KXNBATOTAL-26OCT21SACLAC-225"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.7977494775834
    },
    {
      "scan_ts": 1792639364.9732766,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-223",
        "KXNBATOTAL-26OCT21SACLAC-225"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.7821890262512999
    },
    {
      "scan_ts": 1792639364.9732766,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-223",
        "KXNBATOTAL-26OCT21SACLAC-225"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.7837640354971349
    },
    {
      "scan_ts": 1792639364.9732766,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-223",
        "KXNBATOTAL-26OCT21SACLAC-225"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.7684763763097575
    },
    {
      "scan_ts": 1792639364.9732766,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBATOTAL-26OCT21SACLAC-223",
        "KXNBATOTAL-26OCT21SACLAC-225"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.7612549216068151
    },
    {
      "scan_ts": 1792639467.9535365,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-219"
      ],
      "legs": 2,
      "y": 0,
      "independent_estimate": 0.8722791000000001
    },
    {
      "scan_ts": 1792639467.9535365,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBATOTAL-26OCT21SACLAC-219"
      ],
      "legs": 2,
      "y": 0,
      "independent_estimate": 0.8640822
    },
    {
      "scan_ts": 1792639467.9535365,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-219"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.8408770524000001
    },
    {
      "scan_ts": 1792639467.9535365,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-219"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.81837225162
    },
    {
      "scan_ts": 1792639467.9535365,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-219"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.8024095440900001
    },
    {
      "scan_ts": 1792639467.9535365,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-219",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.7875807993900001
    },
    {
      "scan_ts": 1792639467.9535365,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-219"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.8329752408000001
    },
    {
      "scan_ts": 1792639467.9535365,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-219"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.8167276956
    },
    {
      "scan_ts": 1792639467.9535365,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-219",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.8016343476
    },
    {
      "scan_ts": 1792639467.9535365,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBATOTAL-26OCT21SACLAC-219"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.7948692157800001
    },
    {
      "scan_ts": 1792639467.9535365,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBATOTAL-26OCT21SACLAC-219",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.7801798183800001
    },
    {
      "scan_ts": 1792639467.9535365,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBATOTAL-26OCT21SACLAC-219",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.76496207091
    },
    {
      "scan_ts": 1792639467.9535365,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-219"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.7889108505616801
    },
    {
      "scan_ts": 1792639467.9535365,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-219"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.7735228005027601
    },
    {
      "scan_ts": 1792639467.9535365,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-219",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.7592278906119602
    },
    {
      "scan_ts": 1792639467.9535365,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-219"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.7528206342652382
    },
    {
      "scan_ts": 1792639467.9535365,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-219",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.7389083059876981
    },
    {
      "scan_ts": 1792639467.9535365,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-219",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.7244955773588612
    },
    {
      "scan_ts": 1792639467.9535365,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-219"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.7662539240119202
    },
    {
      "scan_ts": 1792639467.9535365,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-219",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.7520933449183201
    },
    {
      "scan_ts": 1792639467.9535365,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-219",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.7374234363572401
    },
    {
      "scan_ts": 1792639467.9535365,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBATOTAL-26OCT21SACLAC-219",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.7176874149277621
    },
    {
      "scan_ts": 1792639570.4602392,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-217"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.82234306308
    },
    {
      "scan_ts": 1792639570.4602392,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-217"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.800334296454
    },
    {
      "scan_ts": 1792639570.4602392,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-217"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.784723427103
    },
    {
      "scan_ts": 1792639570.4602392,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-217"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.81461541736
    },
    {
      "scan_ts": 1792639570.4602392,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-217"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.79872598852
    },
    {
      "scan_ts": 1792639570.4602392,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBATOTAL-26OCT21SACLAC-217"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.7773492971260001
    },
    {
      "scan_ts": 1792639570.4602392,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-217"
      ],
      "legs": 4,
      "y": 1,
      "independent_estimate": 0.7715222617816561
    },
    {
      "scan_ts": 1792639570.4602392,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-217"
      ],
      "legs": 4,
      "y": 1,
      "independent_estimate": 0.756473383727292
    },
    {
      "scan_ts": 1792639570.4602392,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-217"
      ],
      "legs": 4,
      "y": 1,
      "independent_estimate": 0.7362275193080347
    },
    {
      "scan_ts": 1792639570.4602392,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-217"
      ],
      "legs": 4,
      "y": 1,
      "independent_estimate": 0.7493647224294641
    },
    {
      "scan_ts": 1792639878.5452228,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL3",
        "KXNBASPREAD-26OCT21PHXPOR-POR14"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.872902
    },
    {
      "scan_ts": 1792639878.5452228,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL3",
        "KXNBASPREAD-26OCT21PHXPOR-POR16"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.85759905
    },
    {
      "scan_ts": 1792639878.5452228,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21GSWLAL-LAL3"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.8495401
    },
    {
      "scan_ts": 1792639878.5452228,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21GSWLAL-LAL3"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.83296945
    },
    {
      "scan_ts": 1792639878.5452228,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL3",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBASPREAD-26OCT21PHXPOR-POR16"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8267254842
    },
    {
      "scan_ts": 1792639878.5452228,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21GSWLAL-LAL3",
        "KXNBASPREAD-26OCT21PHXPOR-POR14"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8189566564
    },
    {
      "scan_ts": 1792639878.5452228,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21GSWLAL-LAL3",
        "KXNBASPREAD-26OCT21PHXPOR-POR14"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8029825498
    },
    {
      "scan_ts": 1792639878.5452228,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL3",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.7857863803999999
    },
    {
      "scan_ts": 1792639878.5452228,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21GSWLAL-LAL3",
        "KXNBASPREAD-26OCT21PHXPOR-POR16"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.80459942871
    },
    {
      "scan_ts": 1792639878.5452228,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21GSWLAL-LAL3",
        "KXNBASPREAD-26OCT21PHXPOR-POR16"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.7889053660950001
    },
    {
      "scan_ts": 1792639878.5452228,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL3",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.77201066481
    },
    {
      "scan_ts": 1792639878.5452228,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21GSWLAL-LAL3",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.76475599802
    },
    {
      "scan_ts": 1792639878.5452228,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21GSWLAL-LAL3",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.74983909889
    },
    {
      "scan_ts": 1792639878.5452228,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21GSWLAL-LAL3",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBASPREAD-26OCT21PHXPOR-POR16"
      ],
      "legs": 4,
      "y": 1,
      "independent_estimate": 0.7756338492764401
    },
    {
      "scan_ts": 1792639878.5452228,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21GSWLAL-LAL3",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBASPREAD-26OCT21PHXPOR-POR16"
      ],
      "legs": 4,
      "y": 1,
      "independent_estimate": 0.76050477291558
    },
    {
      "scan_ts": 1792639878.5452228,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL3",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.74421828087684
    },
    {
      "scan_ts": 1792639878.5452228,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21GSWLAL-LAL3",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.7372247820912801
    },
    {
      "scan_ts": 1792639878.5452228,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21GSWLAL-LAL3",
        "KXNBASPREAD-26OCT21PHXPOR-POR14",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.72284489132996
    },
    {
      "scan_ts": 1792639878.5452228,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21GSWLAL-LAL3",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.724300405724742
    },
    {
      "scan_ts": 1792639878.5452228,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21GSWLAL-LAL3",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-221"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.710172610558719
    },
    {
      "scan_ts": 1792639981.1487076,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL3",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-223"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.753346381095
    },
    {
      "scan_ts": 1792639981.1487076,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21GSWLAL-LAL3",
        "KXNBATOTAL-26OCT21SACLAC-223"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.75974371143
    },
    {
      "scan_ts": 1792639981.1487076,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21GSWLAL-LAL3",
        "KXNBATOTAL-26OCT21SACLAC-223"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.744924579135
    },
    {
      "scan_ts": 1792639981.1487076,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21GSWLAL-LAL3",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-223"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.706789574743329
    },
    {
      "scan_ts": 1792639981.1487076,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21GSWLAL-LAL3",
        "KXNBASPREAD-26OCT21PHXPOR-POR16",
        "KXNBATOTAL-26OCT21SACLAC-223"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.6930033359692905
    },
    {
      "scan_ts": 1792640083.8580053,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21PHXPOR-POR20"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.92082855
    },
    {
      "scan_ts": 1792640083.8580053,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL4",
        "KXNBASPREAD-26OCT21PHXPOR-POR20"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.8843877
    },
    {
      "scan_ts": 1792640083.8580053,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL3",
        "KXNBASPREAD-26OCT21PHXPOR-POR20"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.8966949
    },
    {
      "scan_ts": 1792640083.8580053,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR20"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.9074637
    },
    {
      "scan_ts": 1792640083.8580053,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21GSWLAL-LAL4"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.88089246
    },
    {
      "scan_ts": 1792640083.8580053,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL3",
        "KXNBASPREAD-26OCT21GSWLAL-LAL4"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.8578054799999999
    },
    {
      "scan_ts": 1792640083.8580053,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21GSWLAL-LAL4"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.86810724
    },
    {
      "scan_ts": 1792640083.8580053,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21GSWLAL-LAL4",
        "KXNBASPREAD-26OCT21PHXPOR-POR20"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.84697810029
    },
    {
      "scan_ts": 1792640083.8580053,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21GSWLAL-LAL3",
        "KXNBASPREAD-26OCT21PHXPOR-POR20"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.85876470573
    },
    {
      "scan_ts": 1792640083.8580053,
      "tickers": [
        "KXNBAGAME-26OCT21GSWLAL-LAL",
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21PHXPOR-POR20"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8690779854899999
    },
    {
      "scan_ts": 1792640083.8580053,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL3",
        "KXNBASPREAD-26OCT21GSWLAL-LAL4",
        "KXNBASPREAD-26OCT21PHXPOR-POR20"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.82477996902
    },
    {
      "scan_ts": 1792640083.8580053,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21GSWLAL-LAL4",
        "KXNBASPREAD-26OCT21PHXPOR-POR20"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.83468511126
    },
    {
      "scan_ts": 1792640083.8580053,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21GSWLAL-LAL3",
        "KXNBASPREAD-26OCT21PHXPOR-POR20"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8463006466199999
    },
    {
      "scan_ts": 1792640186.6613126,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL5",
        "KXNBASPREAD-26OCT21PHXPOR-POR20"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.8974641
    },
    {
      "scan_ts": 1792640186.6613126,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL6",
        "KXNBASPREAD-26OCT21PHXPOR-POR20"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.8849646
    },
    {
      "scan_ts": 1792640186.6613126,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21GSWLAL-LAL5"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.89849084
    },
    {
      "scan_ts": 1792640186.6613126,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21GSWLAL-LAL6"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.88597704
    },
    {
      "scan_ts": 1792640186.6613126,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL4",
        "KXNBASPREAD-26OCT21GSWLAL-LAL5"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.88168964
    },
    {
      "scan_ts": 1792640186.6613126,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL4",
        "KXNBASPREAD-26OCT21GSWLAL-LAL6"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.86940984
    },
    {
      "scan_ts": 1792640186.6613126,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL3",
        "KXNBASPREAD-26OCT21GSWLAL-LAL5"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.8907436200000001
    },
    {
      "scan_ts": 1792640186.6613126,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL5",
        "KXNBASPREAD-26OCT21GSWLAL-LAL6"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.85910136
    },
    {
      "scan_ts": 1792640186.6613126,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL3",
        "KXNBASPREAD-26OCT21GSWLAL-LAL6"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.87833772
    },
    {
      "scan_ts": 1792640186.6613126,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21GSWLAL-LAL5",
        "KXNBASPREAD-26OCT21PHXPOR-POR20"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8638989426600001
    },
    {
      "scan_ts": 1792640186.6613126,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL2",
        "KXNBASPREAD-26OCT21GSWLAL-LAL6",
        "KXNBASPREAD-26OCT21PHXPOR-POR20"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8518669239600001
    },
    {
      "scan_ts": 1792640186.6613126,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL4",
        "KXNBASPREAD-26OCT21GSWLAL-LAL5",
        "KXNBASPREAD-26OCT21PHXPOR-POR20"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.84774458886
    },
    {
      "scan_ts": 1792640186.6613126,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL4",
        "KXNBASPREAD-26OCT21GSWLAL-LAL6",
        "KXNBASPREAD-26OCT21PHXPOR-POR20"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.83593756116
    },
    {
      "scan_ts": 1792640186.6613126,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL3",
        "KXNBASPREAD-26OCT21GSWLAL-LAL5",
        "KXNBASPREAD-26OCT21PHXPOR-POR20"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.85644999063
    },
    {
      "scan_ts": 1792640186.6613126,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL5",
        "KXNBASPREAD-26OCT21GSWLAL-LAL6",
        "KXNBASPREAD-26OCT21PHXPOR-POR20"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.82602595764
    },
    {
      "scan_ts": 1792640186.6613126,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL3",
        "KXNBASPREAD-26OCT21GSWLAL-LAL6",
        "KXNBASPREAD-26OCT21PHXPOR-POR20"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8445217177800001
    },
    {
      "scan_ts": 1792640392.1308866,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR20",
        "KXNBASPREAD-26OCT21PHXPOR-POR22"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.9306855600000001
    },
    {
      "scan_ts": 1792640392.1308866,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL7",
        "KXNBASPREAD-26OCT21PHXPOR-POR20"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.9082254300000001
    },
    {
      "scan_ts": 1792640392.1308866,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL5",
        "KXNBASPREAD-26OCT21PHXPOR-POR22"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.9143174400000001
    },
    {
      "scan_ts": 1792640392.1308866,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL6",
        "KXNBASPREAD-26OCT21PHXPOR-POR22"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.90493688
    },
    {
      "scan_ts": 1792640392.1308866,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL7",
        "KXNBASPREAD-26OCT21PHXPOR-POR22"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.8941205200000001
    },
    {
      "scan_ts": 1792640392.1308866,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL5",
        "KXNBASPREAD-26OCT21GSWLAL-LAL7"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.8922523200000001
    },
    {
      "scan_ts": 1792640392.1308866,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL6",
        "KXNBASPREAD-26OCT21GSWLAL-LAL7"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.8830981400000001
    },
    {
      "scan_ts": 1792640392.1308866,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL5",
        "KXNBASPREAD-26OCT21PHXPOR-POR20",
        "KXNBASPREAD-26OCT21PHXPOR-POR22"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8889908469120001
    },
    {
      "scan_ts": 1792640392.1308866,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL6",
        "KXNBASPREAD-26OCT21PHXPOR-POR20",
        "KXNBASPREAD-26OCT21PHXPOR-POR22"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8798701284240001
    },
    {
      "scan_ts": 1792640392.1308866,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL7",
        "KXNBASPREAD-26OCT21PHXPOR-POR20",
        "KXNBASPREAD-26OCT21PHXPOR-POR22"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8693533815960002
    },
    {
      "scan_ts": 1792640392.1308866,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL5",
        "KXNBASPREAD-26OCT21GSWLAL-LAL7",
        "KXNBASPREAD-26OCT21PHXPOR-POR20"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8675369307360001
    },
    {
      "scan_ts": 1792640392.1308866,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL6",
        "KXNBASPREAD-26OCT21GSWLAL-LAL7",
        "KXNBASPREAD-26OCT21PHXPOR-POR20"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8586363215220001
    },
    {
      "scan_ts": 1792640392.1308866,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL5",
        "KXNBASPREAD-26OCT21GSWLAL-LAL6",
        "KXNBASPREAD-26OCT21PHXPOR-POR22"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8643957077760002
    },
    {
      "scan_ts": 1792640392.1308866,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL5",
        "KXNBASPREAD-26OCT21GSWLAL-LAL7",
        "KXNBASPREAD-26OCT21PHXPOR-POR22"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8540639207040002
    },
    {
      "scan_ts": 1792640392.1308866,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL6",
        "KXNBASPREAD-26OCT21GSWLAL-LAL7",
        "KXNBASPREAD-26OCT21PHXPOR-POR22"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8453015396080001
    },
    {
      "scan_ts": 1792640392.1308866,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL5",
        "KXNBASPREAD-26OCT21GSWLAL-LAL6",
        "KXNBASPREAD-26OCT21PHXPOR-POR20",
        "KXNBASPREAD-26OCT21PHXPOR-POR22"
      ],
      "legs": 4,
      "y": 1,
      "independent_estimate": 0.840451946670605
    },
    {
      "scan_ts": 1792640392.1308866,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL5",
        "KXNBASPREAD-26OCT21GSWLAL-LAL7",
        "KXNBASPREAD-26OCT21PHXPOR-POR20",
        "KXNBASPREAD-26OCT21PHXPOR-POR22"
      ],
      "legs": 4,
      "y": 1,
      "independent_estimate": 0.8304063501004993
    },
    {
      "scan_ts": 1792640392.1308866,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL6",
        "KXNBASPREAD-26OCT21GSWLAL-LAL7",
        "KXNBASPREAD-26OCT21PHXPOR-POR20",
        "KXNBASPREAD-26OCT21PHXPOR-POR22"
      ],
      "legs": 4,
      "y": 1,
      "independent_estimate": 0.8218866869608585
    },
    {
      "scan_ts": 1792640494.7473183,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL7",
        "KXNBASPREAD-26OCT21PHXPOR-POR18"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.8819928
    },
    {
      "scan_ts": 1792640494.7473183,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL6",
        "KXNBASPREAD-26OCT21PHXPOR-POR18"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.8925465600000001
    },
    {
      "scan_ts": 1792640494.7473183,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL6",
        "KXNBASPREAD-26OCT21GSWLAL-LAL7",
        "KXNBASPREAD-26OCT21PHXPOR-POR18"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8354235801600001
    },
    {
      "scan_ts": 1792640597.4516063,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL9",
        "KXNBASPREAD-26OCT21PHXPOR-POR18"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.87021405
    },
    {
      "scan_ts": 1792640597.4516063,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL8",
        "KXNBASPREAD-26OCT21PHXPOR-POR18"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.88246395
    },
    {
      "scan_ts": 1792640597.4516063,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL8",
        "KXNBASPREAD-26OCT21GSWLAL-LAL9"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.86485775
    },
    {
      "scan_ts": 1792640597.4516063,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL7",
        "KXNBASPREAD-26OCT21GSWLAL-LAL9"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.8752932999999999
    },
    {
      "scan_ts": 1792640597.4516063,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL7",
        "KXNBASPREAD-26OCT21GSWLAL-LAL8"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.8876147
    },
    {
      "scan_ts": 1792640597.4516063,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL8",
        "KXNBASPREAD-26OCT21GSWLAL-LAL9",
        "KXNBASPREAD-26OCT21PHXPOR-POR18"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.814955457825
    },
    {
      "scan_ts": 1792640597.4516063,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL7",
        "KXNBASPREAD-26OCT21GSWLAL-LAL9",
        "KXNBASPREAD-26OCT21PHXPOR-POR18"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.82478887659
    },
    {
      "scan_ts": 1792640597.4516063,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL7",
        "KXNBASPREAD-26OCT21GSWLAL-LAL8",
        "KXNBASPREAD-26OCT21PHXPOR-POR18"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8363993318099999
    },
    {
      "scan_ts": 1792640699.807638,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL8",
        "KXNBASPREAD-26OCT21PHXPOR-POR18",
        "KXNBATOTAL-26OCT21PHXPOR-214"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.8073879968880001
    },
    {
      "scan_ts": 1792640699.807638,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL9",
        "KXNBASPREAD-26OCT21PHXPOR-POR18",
        "KXNBATOTAL-26OCT21PHXPOR-214"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.7961886328680001
    },
    {
      "scan_ts": 1792640699.807638,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL8",
        "KXNBASPREAD-26OCT21GSWLAL-LAL9",
        "KXNBATOTAL-26OCT21PHXPOR-214"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.781103304432
    },
    {
      "scan_ts": 1792640699.807638,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL8",
        "KXNBASPREAD-26OCT21GSWLAL-LAL9",
        "KXNBASPREAD-26OCT21PHXPOR-POR18",
        "KXNBATOTAL-26OCT21PHXPOR-214"
      ],
      "legs": 4,
      "y": 0,
      "independent_estimate": 0.7461879867238898
    },
    {
      "scan_ts": 1792640802.577706,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL9",
        "KXNBASPREAD-26OCT21PHXPOR-POR20"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.8651436200000001
    },
    {
      "scan_ts": 1792640802.577706,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL8",
        "KXNBASPREAD-26OCT21PHXPOR-POR20"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.87731292
    },
    {
      "scan_ts": 1792640802.577706,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL8",
        "KXNBASPREAD-26OCT21GSWLAL-LAL9",
        "KXNBASPREAD-26OCT21PHXPOR-POR20"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8108126006640002
    },
    {
      "scan_ts": 1792640905.0268366,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL9",
        "KXNBASPREAD-26OCT21PHXPOR-POR22"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.8804281500000001
    },
    {
      "scan_ts": 1792640905.0268366,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL8",
        "KXNBASPREAD-26OCT21PHXPOR-POR22"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.8926999200000001
    },
    {
      "scan_ts": 1792640905.0268366,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL8",
        "KXNBASPREAD-26OCT21GSWLAL-LAL9",
        "KXNBASPREAD-26OCT21PHXPOR-POR22"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8261937759600001
    },
    {
      "scan_ts": 1792640905.0268366,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL7",
        "KXNBASPREAD-26OCT21GSWLAL-LAL9",
        "KXNBASPREAD-26OCT21PHXPOR-POR22"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8359665284250001
    },
    {
      "scan_ts": 1792640905.0268366,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL7",
        "KXNBASPREAD-26OCT21GSWLAL-LAL8",
        "KXNBASPREAD-26OCT21PHXPOR-POR22"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8476185740400001
    },
    {
      "scan_ts": 1792641007.9169927,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR22",
        "KXNBASPREAD-26OCT21PHXPOR-POR24"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.88947495
    },
    {
      "scan_ts": 1792641007.9169927,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL9",
        "KXNBASPREAD-26OCT21PHXPOR-POR24"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.86154795
    },
    {
      "scan_ts": 1792641007.9169927,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL8",
        "KXNBASPREAD-26OCT21PHXPOR-POR24"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.8735565599999999
    },
    {
      "scan_ts": 1792641007.9169927,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL9",
        "KXNBASPREAD-26OCT21PHXPOR-POR22",
        "KXNBASPREAD-26OCT21PHXPOR-POR24"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.823209066225
    },
    {
      "scan_ts": 1792641007.9169927,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL8",
        "KXNBASPREAD-26OCT21PHXPOR-POR22",
        "KXNBASPREAD-26OCT21PHXPOR-POR24"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.83468329308
    },
    {
      "scan_ts": 1792641007.9169927,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL8",
        "KXNBASPREAD-26OCT21GSWLAL-LAL9",
        "KXNBASPREAD-26OCT21PHXPOR-POR24"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.80847659628
    },
    {
      "scan_ts": 1792641007.9169927,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL8",
        "KXNBASPREAD-26OCT21GSWLAL-LAL9",
        "KXNBASPREAD-26OCT21PHXPOR-POR22",
        "KXNBASPREAD-26OCT21PHXPOR-POR24"
      ],
      "legs": 4,
      "y": 1,
      "independent_estimate": 0.7724993877455401
    },
    {
      "scan_ts": 1792641110.3723166,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL10",
        "KXNBASPREAD-26OCT21PHXPOR-POR22"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.8866813600000001
    },
    {
      "scan_ts": 1792641110.3723166,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL10",
        "KXNBASPREAD-26OCT21PHXPOR-POR24"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.8640576799999999
    },
    {
      "scan_ts": 1792641110.3723166,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL10",
        "KXNBASPREAD-26OCT21GSWLAL-LAL9"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.87166072
    },
    {
      "scan_ts": 1792641110.3723166,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL10",
        "KXNBASPREAD-26OCT21PHXPOR-POR22",
        "KXNBASPREAD-26OCT21PHXPOR-POR24"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8262983593840001
    },
    {
      "scan_ts": 1792641110.3723166,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL10",
        "KXNBASPREAD-26OCT21GSWLAL-LAL9",
        "KXNBASPREAD-26OCT21PHXPOR-POR22"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8335691465360001
    },
    {
      "scan_ts": 1792641110.3723166,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL10",
        "KXNBASPREAD-26OCT21GSWLAL-LAL9",
        "KXNBASPREAD-26OCT21PHXPOR-POR24"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.812300624968
    },
    {
      "scan_ts": 1792641110.3723166,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL10",
        "KXNBASPREAD-26OCT21GSWLAL-LAL9",
        "KXNBASPREAD-26OCT21PHXPOR-POR22",
        "KXNBASPREAD-26OCT21PHXPOR-POR24"
      ],
      "legs": 4,
      "y": 1,
      "independent_estimate": 0.7768030876568984
    },
    {
      "scan_ts": 1792641786.488616,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL18",
        "KXNBASPREAD-26OCT21PHXPOR-POR26"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.90167455
    },
    {
      "scan_ts": 1792641786.488616,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL20",
        "KXNBASPREAD-26OCT21PHXPOR-POR26"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.8711239199999999
    },
    {
      "scan_ts": 1792641786.488616,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL18",
        "KXNBASPREAD-26OCT21GSWLAL-LAL20",
        "KXNBASPREAD-26OCT21PHXPOR-POR26"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8201631706799999
    },
    {
      "scan_ts": 1792642097.1394272,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL22",
        "KXNBASPREAD-26OCT21PHXPOR-POR28"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.9147234999999999
    },
    {
      "scan_ts": 1792642199.7775023,
      "tickers": [
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21GSWLAL-LAL22"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.90259038
    },
    {
      "scan_ts": 1792642302.1327107,
      "tickers": [
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21PHXPOR-POR28"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.90080496
    },
    {
      "scan_ts": 1792642302.1327107,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR28",
        "KXNBASPREAD-26OCT21SACLAC-LAC2"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.87994584
    },
    {
      "scan_ts": 1792642302.1327107,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL22",
        "KXNBASPREAD-26OCT21SACLAC-LAC2"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.8768477600000001
    },
    {
      "scan_ts": 1792642302.1327107,
      "tickers": [
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21SACLAC-LAC2"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.84996736
    },
    {
      "scan_ts": 1792642302.1327107,
      "tickers": [
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21GSWLAL-LAL22",
        "KXNBASPREAD-26OCT21PHXPOR-POR28"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.866844613008
    },
    {
      "scan_ts": 1792642302.1327107,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL22",
        "KXNBASPREAD-26OCT21PHXPOR-POR28",
        "KXNBASPREAD-26OCT21SACLAC-LAC2"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.846771881832
    },
    {
      "scan_ts": 1792642302.1327107,
      "tickers": [
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21PHXPOR-POR28",
        "KXNBASPREAD-26OCT21SACLAC-LAC2"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.820813479552
    },
    {
      "scan_ts": 1792642302.1327107,
      "tickers": [
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21GSWLAL-LAL22",
        "KXNBASPREAD-26OCT21SACLAC-LAC2"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.817923590528
    },
    {
      "scan_ts": 1792642302.1327107,
      "tickers": [
        "KXNBAGAME-26OCT21SACLAC-LAC",
        "KXNBASPREAD-26OCT21GSWLAL-LAL22",
        "KXNBASPREAD-26OCT21PHXPOR-POR28",
        "KXNBASPREAD-26OCT21SACLAC-LAC2"
      ],
      "legs": 4,
      "y": 1,
      "independent_estimate": 0.7898688113728896
    },
    {
      "scan_ts": 1792642661.3591082,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL22",
        "KXNBASPREAD-26OCT21PHXPOR-POR36",
        "KXNBASPREAD-26OCT21SACLAC-LAC3"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.790238237724
    },
    {
      "scan_ts": 1792642661.3591082,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL22",
        "KXNBASPREAD-26OCT21PHXPOR-POR36",
        "KXNBASPREAD-26OCT21SACLAC-LAC2"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8027735248500001
    },
    {
      "scan_ts": 1792642661.3591082,
      "tickers": [
        "KXNBASPREAD-26OCT21PHXPOR-POR36",
        "KXNBASPREAD-26OCT21SACLAC-LAC2",
        "KXNBASPREAD-26OCT21SACLAC-LAC3"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.7995593034
    },
    {
      "scan_ts": 1792642661.3591082,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL22",
        "KXNBASPREAD-26OCT21SACLAC-LAC2",
        "KXNBASPREAD-26OCT21SACLAC-LAC3"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.7952564334000001
    },
    {
      "scan_ts": 1792642661.3591082,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL22",
        "KXNBASPREAD-26OCT21PHXPOR-POR36",
        "KXNBASPREAD-26OCT21SACLAC-LAC2",
        "KXNBASPREAD-26OCT21SACLAC-LAC3"
      ],
      "legs": 4,
      "y": 1,
      "independent_estimate": 0.73887275227194
    },
    {
      "scan_ts": 1792642764.377584,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL20",
        "KXNBASPREAD-26OCT21SACLAC-LAC3"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.85978536
    },
    {
      "scan_ts": 1792642764.377584,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL20",
        "KXNBASPREAD-26OCT21SACLAC-LAC2"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.8692056800000001
    },
    {
      "scan_ts": 1792642764.377584,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL20",
        "KXNBASPREAD-26OCT21SACLAC-LAC4"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.84855344
    },
    {
      "scan_ts": 1792642764.377584,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL20",
        "KXNBASPREAD-26OCT21SACLAC-LAC5"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.8353287600000001
    },
    {
      "scan_ts": 1792642764.377584,
      "tickers": [
        "KXNBASPREAD-26OCT21SACLAC-LAC2",
        "KXNBASPREAD-26OCT21SACLAC-LAC3"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.91085232
    },
    {
      "scan_ts": 1792642764.377584,
      "tickers": [
        "KXNBASPREAD-26OCT21SACLAC-LAC3",
        "KXNBASPREAD-26OCT21SACLAC-LAC4"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.88921056
    },
    {
      "scan_ts": 1792642764.377584,
      "tickers": [
        "KXNBASPREAD-26OCT21SACLAC-LAC3",
        "KXNBASPREAD-26OCT21SACLAC-LAC5"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.87535224
    },
    {
      "scan_ts": 1792642764.377584,
      "tickers": [
        "KXNBASPREAD-26OCT21SACLAC-LAC2",
        "KXNBASPREAD-26OCT21SACLAC-LAC4"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.89895328
    },
    {
      "scan_ts": 1792642764.377584,
      "tickers": [
        "KXNBASPREAD-26OCT21SACLAC-LAC2",
        "KXNBASPREAD-26OCT21SACLAC-LAC5"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.88494312
    },
    {
      "scan_ts": 1792642764.377584,
      "tickers": [
        "KXNBASPREAD-26OCT21SACLAC-LAC4",
        "KXNBASPREAD-26OCT21SACLAC-LAC5"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.86391696
    },
    {
      "scan_ts": 1792642764.377584,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL20",
        "KXNBASPREAD-26OCT21SACLAC-LAC2",
        "KXNBASPREAD-26OCT21SACLAC-LAC3"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8250500314560001
    },
    {
      "scan_ts": 1792642764.377584,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL20",
        "KXNBASPREAD-26OCT21SACLAC-LAC3",
        "KXNBASPREAD-26OCT21SACLAC-LAC4"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.805446925248
    },
    {
      "scan_ts": 1792642764.377584,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL20",
        "KXNBASPREAD-26OCT21SACLAC-LAC3",
        "KXNBASPREAD-26OCT21SACLAC-LAC5"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.792894058992
    },
    {
      "scan_ts": 1792642764.377584,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL20",
        "KXNBASPREAD-26OCT21SACLAC-LAC2",
        "KXNBASPREAD-26OCT21SACLAC-LAC4"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.814271881024
    },
    {
      "scan_ts": 1792642764.377584,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL20",
        "KXNBASPREAD-26OCT21SACLAC-LAC2",
        "KXNBASPREAD-26OCT21SACLAC-LAC5"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.8015814780960001
    },
    {
      "scan_ts": 1792642764.377584,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL20",
        "KXNBASPREAD-26OCT21SACLAC-LAC4",
        "KXNBASPREAD-26OCT21SACLAC-LAC5"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.782535982368
    },
    {
      "scan_ts": 1792642867.1689892,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL20",
        "KXNBASPREAD-26OCT21SACLAC-LAC6"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.8509085200000001
    },
    {
      "scan_ts": 1792642867.1689892,
      "tickers": [
        "KXNBASPREAD-26OCT21SACLAC-LAC5",
        "KXNBASPREAD-26OCT21SACLAC-LAC6"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.89402698
    },
    {
      "scan_ts": 1792642867.1689892,
      "tickers": [
        "KXNBASPREAD-26OCT21SACLAC-LAC4",
        "KXNBASPREAD-26OCT21SACLAC-LAC6"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.90360886
    },
    {
      "scan_ts": 1792642867.1689892,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL20",
        "KXNBASPREAD-26OCT21SACLAC-LAC5",
        "KXNBASPREAD-26OCT21SACLAC-LAC6"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.809809638484
    },
    {
      "scan_ts": 1792642867.1689892,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL20",
        "KXNBASPREAD-26OCT21SACLAC-LAC4",
        "KXNBASPREAD-26OCT21SACLAC-LAC6"
      ],
      "legs": 3,
      "y": 1,
      "independent_estimate": 0.818488905388
    },
    {
      "scan_ts": 1792643072.0976822,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL24",
        "KXNBASPREAD-26OCT21SACLAC-LAC6"
      ],
      "legs": 2,
      "y": 0,
      "independent_estimate": 0.88425756
    },
    {
      "scan_ts": 1792643072.0976822,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL24",
        "KXNBASPREAD-26OCT21SACLAC-LAC7"
      ],
      "legs": 2,
      "y": 0,
      "independent_estimate": 0.87072732
    },
    {
      "scan_ts": 1792643072.0976822,
      "tickers": [
        "KXNBASPREAD-26OCT21SACLAC-LAC6",
        "KXNBASPREAD-26OCT21SACLAC-LAC7"
      ],
      "legs": 2,
      "y": 1,
      "independent_estimate": 0.87211737
    },
    {
      "scan_ts": 1792643072.0976822,
      "tickers": [
        "KXNBASPREAD-26OCT21GSWLAL-LAL24",
        "KXNBASPREAD-26OCT21SACLAC-LAC6",
        "KXNBASPREAD-26OCT21SACLAC-LAC7"
      ],
      "legs": 3,
      "y": 0,
      "independent_estimate": 0.819441480852
    }
  ]
}

## history_n / shrink: NOT-YET

- 0-9: {'n': 0, 'wins': 0, 'hit_rate': None, 'wilson95': None, 'mean_model': None}
- 10-29: {'n': 0, 'wins': 0, 'hit_rate': None, 'wilson95': None, 'mean_model': None}
- 30+: {'n': 0, 'wins': 0, 'hit_rate': None, 'wilson95': None, 'mean_model': None}
Missing history_n in ≥89 official lists: 100.
Descriptive strata only; no frozen shrink counterfactual or independent forward validation. Do not change weights.

{
  "coverage": {
    "history_bearing_rows": 932,
    "history_bearing_ge89_rows": 193
  },
  "strata": {
    "0-9": {
      "n": 0,
      "wins": 0,
      "hit_rate": null,
      "wilson95": null,
      "mean_model": null
    },
    "10-29": {
      "n": 0,
      "wins": 0,
      "hit_rate": null,
      "wilson95": null,
      "mean_model": null
    },
    "30+": {
      "n": 0,
      "wins": 0,
      "hit_rate": null,
      "wilson95": null,
      "mean_model": null
    }
  },
  "methodology": "All freeze versions, earliest history-bearing >=89 pregame capture per contract. Diagnostic selection differs from official lists; not an OOS shrink comparison."
}

## Live comparison

One night, four prop games / three game-line games; repeated scan rows are not independent trials. v2 threshold result is retrospective after fitting; blowout/margin fallback is heuristic and in-sample. Post-start pick_log Model% is not a live estimator grade.

First crossing estimates (original artifact rounded rates and CIs, not inferred integer wins):

{
  "prop:est>=0.89": {
    "n_markets": 75,
    "mean_p": 0.926,
    "hit": 0.773,
    "wilson95": [
      0.667,
      0.853
    ],
    "mean_ask": 0.824,
    "n_games": 4,
    "with_ask_le_90": {
      "n": 34,
      "hit": 0.676,
      "wilson95": [
        0.508,
        0.809
      ],
      "mean_ask": 0.677
    }
  },
  "prop:mid>=0.89": {
    "n_markets": 27,
    "mean_p": 0.921,
    "hit": 0.926,
    "wilson95": [
      0.766,
      0.979
    ],
    "mean_ask": 0.956,
    "n_games": 4,
    "with_ask_le_90": {
      "n": 0,
      "hit": null,
      "wilson95": [
        null,
        null
      ],
      "mean_ask": null
    }
  },
  "prop:ask>=0.89": {
    "n_markets": 146,
    "mean_p": 0.925,
    "hit": 0.753,
    "wilson95": [
      0.678,
      0.816
    ],
    "mean_ask": 0.925,
    "n_games": 4,
    "with_ask_le_90": {
      "n": 55,
      "hit": 0.636,
      "wilson95": [
        0.504,
        0.751
      ],
      "mean_ask": 0.895
    }
  },
  "game_line:est>=0.89": {
    "n_markets": 95,
    "mean_p": 0.929,
    "hit": 0.821,
    "wilson95": [
      0.732,
      0.885
    ],
    "mean_ask": 0.869,
    "n_games": 3,
    "with_ask_le_90": {
      "n": 62,
      "hit": 0.806,
      "wilson95": [
        0.691,
        0.886
      ],
      "mean_ask": 0.831
    }
  },
  "game_line:mid>=0.89": {
    "n_markets": 85,
    "mean_p": 0.919,
    "hit": 0.894,
    "wilson95": [
      0.811,
      0.943
    ],
    "mean_ask": 0.929,
    "n_games": 3,
    "with_ask_le_90": {
      "n": 17,
      "hit": 0.824,
      "wilson95": [
        0.59,
        0.938
      ],
      "mean_ask": 0.9
    }
  },
  "game_line:ask>=0.89": {
    "n_markets": 91,
    "mean_p": 0.921,
    "hit": 0.868,
    "wilson95": [
      0.784,
      0.923
    ],
    "mean_ask": 0.921,
    "n_games": 3,
    "with_ask_le_90": {
      "n": 39,
      "hit": 0.821,
      "wilson95": [
        0.673,
        0.91
      ],
      "mean_ask": 0.895
    }
  }
}

v2 ≥89 with ask ≤90: {"n": 10, "hit": 0.7, "wilson95": [0.397, 0.892], "mean_p": 0.898, "mean_ask": 0.892, "roi_at_ask": -0.215}

**NOT-READY for confident live picks.** Original live ≥89 props hit 77.3% (n=75, CI 66.7–85.3%); game lines 82.1% (n=95, CI 73.2–88.5%). v2 priced subset hit 70% (n=10). These are different cohorts from the pregame table, not a controlled comparison. One-night correlation, missing lineup/history evidence and absent independent forward calibration prevent a confidence claim. No promotion or production changes made.
