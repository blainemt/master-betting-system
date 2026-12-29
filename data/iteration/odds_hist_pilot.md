# Historical prop-line report

Snapshots requested five minutes before scheduled start; the API returns the nearest earlier snapshot. These are real pregame closing proxies, not guaranteed final executable closes. Market probabilities use the latest valid snapshot per book, devig each paired quote multiplicatively, then average only books at the same strike. Discrete model probabilities condition on no push; continuous yardage CDFs retain the production no-atom approximation. Pushes are excluded. Paper bets use the modal strike (coverage, then closest to 50%), one per player/game/market; side has model probability above market no-vig. Edge 5 means five probability percentage points. Actual-price ROI uses DraftKings if present, otherwise first alphabetical book; consensus ROI averages decimal quotes and is not executable. No best-price selection or staking optimization. Quotes later than five minutes before the start recorded in their own historical response are excluded; stale event-list start estimates can otherwise introduce in-play quotes. Wilson intervals treat bets as independent and are optimistic with correlated player/game outcomes; inferential tests cluster by date.

Models refit the current production family using prior dates only (NBA/NHL monthly, NFL prior season); no operational fitted pickle is used retrospectively. Frozen feature panels require asof < game date. Inputs lacking historical publication timestamps remain unverified. Model-family and clue specifications were previously selected using some of these seasons: 2023/2024 diagnostics are not untouched OOS; 2025 onward is the post-selection temporal diagnostic, also previously examined by the app. No fresh blind validation or profit claim. NBA earliest season has no pre-season training panel; cold starts and missing features are excluded. Player-name joins require a unique played outcome within 18 hours; DNPs/missing boxes and ambiguous names are reported, never scored as unders. All player-line contracts count in calibration; these are correlated observations, not independent trials.

```json
{
  "sport": "basketball_nba",
  "season": "2024-25",
  "pull_manifest": {
    "event_ids": [
      "03107774cb0b0cc72417346ff491d10b",
      "03276aad1c7feb2d452d1484c3a2f459",
      "0619b014dfdc9d5586485d1092d0ad57",
      "081e6621470f217e705dfdb7a7002270",
      "0a4fb355d858aeb88bbb23481ea3cd4c",
      "0a627c5170c3cbe1838d20797c318495",
      "0b974c5823fdb0fde39fb43ca45fdc2e",
      "0e1dde121b5be88b7c95e744d43c877f",
      "19588d18dd485a02f3cd4b0205255548",
      "30397cce5394ae6ddb2c658d04968cfa",
      "3089f727bed6fa0465c44c7bb8ca6bcd",
      "33c0f2f5adf69508f90c0ddca3f7d4ac",
      "3c08e999c5f8c6d6954b8f618b5df9a8",
      "405771221c6013dc40aecf9964df0adc",
      "417efaa5b7a4706dfa04b33aef252675",
      "48d37852ee2198cb4cdde174b41e98b5",
      "4a4a2472a449232216e801c0081d6aeb",
      "5c456f4536f90b8d9a31a8a5b996abd2",
      "5eca5e45e635e3195ab9050b0f54a564",
      "6578b9d1dbb7c5574f00c3f79ace17ac",
      "6aed95c15b1b55b0d40f911cf702c2e8",
      "6d44f54f4f7dd906b61977e3736d0550",
      "75b64ab4b7b899475e75f3c3fed6e6d6",
      "77edacd134038bd26fb356dd29652cf3",
      "7b880ef73891d31d2d33fddd77800847",
      "842ec88046f2bba42a95f2bac85ff78a",
      "842fec2c988d27ea3a614d68d9b3cd00",
      "92cf7db605a734b10e69eabf56e1eac9",
      "9b2809453fe61d0a5e1269a2fb7a2af0",
      "9bcbac9c9a2d69aba5d65416ad520221",
      "9c0cdf4d91abf7e718d57cb1565a7079",
      "a480ee72fa8d5276d08ce1f84356058f",
      "bed37b3ba4b2db925d6281d708d9840f",
      "cf4360ae388e3a68fb1c2aea7c890815",
      "e1bcff9bf41c7fede8e3f8eb12b0270c"
    ],
    "run_ids": [
      "c3788d9f9cff4f9cb249f1b5e28ee107",
      "ef4b5bd4a3944a15b42bfc3796b5735b"
    ],
    "credits": 384,
    "listing_credits": 34,
    "listing_calls": 34,
    "remaining": 99616,
    "cache_files": [
      "raw/odds_hist/basketball_nba/4cdf89873a3e96d92386dd9195482b3a892c64b6b19ecd63c9690fcc65ebf61d.json",
      "raw/odds_hist/basketball_nba/9c3edfe11cc9642731963d4dabe694101ed6e99ecfe8ccc19d8eb87cc7719aff.json",
      "raw/odds_hist/basketball_nba/c561d895fea79adaf4135387f63159156d9c5d4350fe8deb47c3b75f6ee6f57c.json",
      "raw/odds_hist/basketball_nba/5a65e94fd1ae6bbda3b1402fd804a1d144f4f303d5b862f2ac9e03a7cc2d8c74.json",
      "raw/odds_hist/basketball_nba/b52724b511d54e0dbee88711b1150ea2c3a831df467d2964ac0980a360d89ae5.json",
      "raw/odds_hist/basketball_nba/d9ca5f39797693b4aca65998dfd16190efca94e1e07327026d053a85723bf284.json",
      "raw/odds_hist/basketball_nba/39fee692e61cc1c8ac35a90f646f70a02db39baa22086f6c6c56295ef201b87b.json",
      "raw/odds_hist/basketball_nba/7a5055bf09ebc8405eb82ad3ce3c544debecde606c928d61f8388859bde1bdce.json",
      "raw/odds_hist/basketball_nba/e1f2608c154f1068528f787d968df8d211e08af5e54fec78471e19295ee012a7.json",
      "raw/odds_hist/basketball_nba/0ff119f0fcc3a7067f35179a6a2854c12a39e73fb85a5cf542ccefd6852fa474.json",
      "raw/odds_hist/basketball_nba/8db25ca39b53ab29166e7672e258e81ff55b06186ae0d1035da9137f134b8821.json",
      "raw/odds_hist/basketball_nba/32893265364de6ff47ade759e65d1ff4a83d736351ba9a011fa758de167d794d.json",
      "raw/odds_hist/basketball_nba/be20ec24e160408e712d09b7dac185b3581a6fc48977debb8d3010abde51f3fc.json",
      "raw/odds_hist/basketball_nba/162f9036c32117584ccf8eba005decb40ceb114c3588c270829365e979203557.json",
      "raw/odds_hist/basketball_nba/f543cc850d73ab32823fb5586a1b7aa947fca9021da1ae8c389dba5f18b8b6a1.json",
      "raw/odds_hist/basketball_nba/d45d844aa123ce8c2f8da8cb00b5605067a861f0ad84cf8d5b83449c0ae12b0e.json",
      "raw/odds_hist/basketball_nba/246173fb18032b7babd8c0aa49c59d295727a2da85e5ca2c3431afd7f7d2a107.json",
      "raw/odds_hist/basketball_nba/d43b6f7f72782ae6a5237b6fe405874823af7841adbb654efcd00953c145ae1b.json",
      "raw/odds_hist/basketball_nba/c0a3db0ffa41448bd1ce212ffd31de0a66e6eee8a2f4348c9596c5c61f2cef1b.json",
      "raw/odds_hist/basketball_nba/5db15898a631e582b33e1dce3fa0e1a548c5c8a976431a56ed6ac197974bcdd2.json",
      "raw/odds_hist/basketball_nba/b174171775dc4d1e6030f34efece0a999f84228c8d976742a16dd7c2a7ba7029.json",
      "raw/odds_hist/basketball_nba/7ccfe6e8bd6de54ff15a428655a81f11d134ae98551be90dd4bc579283acf1f0.json",
      "raw/odds_hist/basketball_nba/2f75fec4076131ceec1d60956e66b669e70585dd34d8e6c136b50aea587baebf.json",
      "raw/odds_hist/basketball_nba/3b07a913f8df2b9c2af811cacb8f1cd633bbb8e96eadd7052fabbb09eda06f14.json",
      "raw/odds_hist/basketball_nba/06c21093b3e8cb074f22fc55bac9438f18971951ab8f1d587b7a179b28db809a.json",
      "raw/odds_hist/basketball_nba/c4f5a9b4416d82bdbd2a06a5ae171765a7d0be5d502765cb25f380e0d3ee9284.json",
      "raw/odds_hist/basketball_nba/dc0a48f9ea5abc80356f5ed377c9c9067162aa074d081a238c3533cf2063713f.json",
      "raw/odds_hist/basketball_nba/d9d8422cb6045a20afcbc76e3d5c8a0984f3547d3c9f1db0c6db651b2a5d8894.json",
      "raw/odds_hist/basketball_nba/4ef68f40e633216edea11f3ceb3a2ff8ed5fa063458a289cb97b4bb9b3d3a2c5.json",
      "raw/odds_hist/basketball_nba/407edf36a4ac959f0d915055743ce0ae8096ba5dcffaf8aedbdcd42aa4da8e4f.json",
      "raw/odds_hist/basketball_nba/f3206019031aac06216f37555233de9ad0b7f48d04df6399535303363c0f4053.json",
      "raw/odds_hist/basketball_nba/2ac171e15fa2b91875168e317eda6dd6b2048c6c49499beab822d193aff3d33b.json",
      "raw/odds_hist/basketball_nba/c8a57de7724b6f8c84833e21693b8b6c869740a17c3abaa1e6505d65db6299ce.json",
      "raw/odds_hist/basketball_nba/418342297f6a294d1171413fdb75e341bd6d40ce7f28fb24d2cdf1ff8dced191.json",
      "raw/odds_hist/basketball_nba/3b0681687acacb8bf551bb9bc9fb6f23abbae5a95fc6c5e83f3e705dc2063d13.json"
    ]
  },
  "coverage": {
    "excluded_unsafe_rows": 41,
    "excluded_unsafe_events": 1,
    "anchored_events": 34,
    "join_policy": "Exact normalized names within 18 hours; reversed token/unique first-name abbreviation matches only inside events anchored by >=2 exact athletes",
    "markets": {
      "player_points": {
        "rows": 3104,
        "games": 34,
        "contracts": 1000,
        "matched": 990,
        "pushes": 0,
        "unmatched": 10,
        "match_rate": 0.99
      }
    },
    "raw_rows": 3104,
    "games": 34,
    "contracts": 1000,
    "matched": 990,
    "pushes": 0,
    "unmatched": [
      {
        "event_id": "30397cce5394ae6ddb2c658d04968cfa",
        "player": "Jayson Tatum",
        "market": "player_points",
        "line": 24.5,
        "reason": "no played outcome (DNP/alias/missing box)"
      },
      {
        "event_id": "30397cce5394ae6ddb2c658d04968cfa",
        "player": "Jayson Tatum",
        "market": "player_points",
        "line": 23.5,
        "reason": "no played outcome (DNP/alias/missing box)"
      },
      {
        "event_id": "a480ee72fa8d5276d08ce1f84356058f",
        "player": "Jaylen Brown",
        "market": "player_points",
        "line": 21.5,
        "reason": "no played outcome (DNP/alias/missing box)"
      },
      {
        "event_id": "a480ee72fa8d5276d08ce1f84356058f",
        "player": "Kristaps Porzingis",
        "market": "player_points",
        "line": 15.5,
        "reason": "no played outcome (DNP/alias/missing box)"
      },
      {
        "event_id": "5c456f4536f90b8d9a31a8a5b996abd2",
        "player": "Cole Anthony",
        "market": "player_points",
        "line": 15.5,
        "reason": "no played outcome (DNP/alias/missing box)"
      },
      {
        "event_id": "0a4fb355d858aeb88bbb23481ea3cd4c",
        "player": "Giannis Antetokounmpo",
        "market": "player_points",
        "line": 30.5,
        "reason": "no played outcome (DNP/alias/missing box)"
      },
      {
        "event_id": "0a4fb355d858aeb88bbb23481ea3cd4c",
        "player": "Giannis Antetokounmpo",
        "market": "player_points",
        "line": 32.5,
        "reason": "no played outcome (DNP/alias/missing box)"
      },
      {
        "event_id": "842fec2c988d27ea3a614d68d9b3cd00",
        "player": "Bronny James",
        "market": "player_points",
        "line": 1.5,
        "reason": "no played outcome (DNP/alias/missing box)"
      },
      {
        "event_id": "0a627c5170c3cbe1838d20797c318495",
        "player": "Jusuf Nurkic",
        "market": "player_points",
        "line": 8.5,
        "reason": "no played outcome (DNP/alias/missing box)"
      },
      {
        "event_id": "0a627c5170c3cbe1838d20797c318495",
        "player": "Vincent Williams Jr",
        "market": "player_points",
        "line": 4.5,
        "reason": "no played outcome (DNP/alias/missing box)"
      }
    ],
    "match_rate": 0.99,
    "books": {
      "betmgm": {
        "rows": 489,
        "games": 33
      },
      "betonlineag": {
        "rows": 443,
        "games": 34
      },
      "betrivers": {
        "rows": 306,
        "games": 33
      },
      "bovada": {
        "rows": 390,
        "games": 34
      },
      "draftkings": {
        "rows": 459,
        "games": 33
      },
      "fanatics": {
        "rows": 136,
        "games": 11
      },
      "fanduel": {
        "rows": 416,
        "games": 32
      },
      "williamhill_us": {
        "rows": 465,
        "games": 33
      }
    }
  },
  "models": [
    {
      "market": "player_points",
      "family": "v3_glm_empirical",
      "matched": 990,
      "scored": 988,
      "missing_or_cold_start": 2,
      "operational_cutoff": "2026-04-13",
      "policy": "Refit selected production family and selected lab correction recipe on strictly earlier dates; all saved fitted coefficients discarded"
    }
  ],
  "markets": {
    "player_points": {
      "market": {
        "n": 990,
        "games": 34,
        "mean_p_over": 0.500720988274474,
        "actual_over": 0.4797979797979798,
        "brier": 0.2463361693788593,
        "logloss": 0.6856765004150797,
        "bins": [
          {
            "lo": 0.3,
            "hi": 0.4,
            "n": 31,
            "pred": 0.33392561474215027,
            "actual": 0.1935483870967742
          },
          {
            "lo": 0.4,
            "hi": 0.5,
            "n": 467,
            "pred": 0.4753124475297841,
            "actual": 0.4625267665952891
          },
          {
            "lo": 0.5,
            "hi": 0.6,
            "n": 454,
            "pred": 0.5249265518218842,
            "actual": 0.5088105726872246
          },
          {
            "lo": 0.6,
            "hi": 0.7,
            "n": 38,
            "pred": 0.6598557055573149,
            "actual": 0.5789473684210527
          }
        ]
      },
      "model": {
        "n": 988,
        "games": 34,
        "mean_p_over": 0.4444700152618025,
        "actual_over": 0.4807692307692308,
        "brier": 0.2552298904000774,
        "logloss": 0.7060201271587568,
        "bins": [
          {
            "lo": 0.0,
            "hi": 0.1,
            "n": 1,
            "pred": 0.09176020177078512,
            "actual": 0.0
          },
          {
            "lo": 0.1,
            "hi": 0.2,
            "n": 19,
            "pred": 0.16255698623713843,
            "actual": 0.42105263157894735
          },
          {
            "lo": 0.2,
            "hi": 0.3,
            "n": 75,
            "pred": 0.26141635533831603,
            "actual": 0.4266666666666667
          },
          {
            "lo": 0.3,
            "hi": 0.4,
            "n": 228,
            "pred": 0.35696804218669403,
            "actual": 0.42543859649122806
          },
          {
            "lo": 0.4,
            "hi": 0.5,
            "n": 367,
            "pred": 0.4531635628142604,
            "actual": 0.5040871934604905
          },
          {
            "lo": 0.5,
            "hi": 0.6,
            "n": 232,
            "pred": 0.5432042001881253,
            "actual": 0.5043103448275862
          },
          {
            "lo": 0.6,
            "hi": 0.7,
            "n": 61,
            "pred": 0.6387825172066034,
            "actual": 0.5409836065573771
          },
          {
            "lo": 0.7,
            "hi": 0.8,
            "n": 5,
            "pred": 0.73219126467261,
            "actual": 0.6
          }
        ]
      },
      "paper": {
        "n": 524,
        "games": 34,
        "wins": 271,
        "hit_rate": 0.517175572519084,
        "wilson95": [
          0.4744209183081503,
          0.5596802302454622
        ],
        "break_even": 0.5333421452080032,
        "roi": -0.02952561990730353,
        "consensus_roi": -0.030284562352570987
      },
      "edge5": {
        "n": 320,
        "games": 34,
        "wins": 164,
        "hit_rate": 0.5125,
        "wilson95": [
          0.4579117723205248,
          0.5667916737086924
        ],
        "break_even": 0.5316652235034177,
        "roi": -0.035328851722230215,
        "consensus_roi": -0.03798574321840473
      }
    }
  }
}
```
