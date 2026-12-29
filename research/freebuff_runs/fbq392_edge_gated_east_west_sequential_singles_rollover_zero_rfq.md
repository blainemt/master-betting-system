# FBQ-392: Zero-RFQ-Cut Edge-Gated 2-Stage East-to-West Sequential Singles Rollover

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

## Design
- Universe: NBA props on `fs_parlay_legs.parquet`; high-confidence band p_ask in [0.65, 0.88]; edge=p_cal - ask >= tau in [0.0, 0.01, 0.02, 0.03].
- Model: FBQ-316/FBQ-335 monotonic LightGBM residual anchored on `logit(fair)` with Temperature and Beta calibration; F1/F2 full 75 features; F3 zero-refit common 11 features.
- Wave pairing: per date, best combined-edge East leg (Wave 1) and West leg (Wave 2), distinct gid, and `odds_hist.db` `events.commence_time` gap >= 150 min; zero same-game pairing; zero gid/date overlap; Nov 28-29 excluded.
- Fees: exact Kalshi taker `ceil(0.07*p*(1-p)*100)/100`, maker `ceil(0.0175*p*(1-p)*100)/100`; spread stress [0.0, 0.01, 0.02].
- Architectures: A0=Matched Kalshi 2-leg RFQ combo with empirical median H haircut; A1=Unrolled flat singles, independent $1 stake per leg; A2=2-stage All-In sequential singles rollover (full payout P1 rolled); A3=2-stage Principal-Lock rollover (lock S, roll P1-S); A4=2-stage 50% Profit-Skim rollover (roll S + 0.5*(P1-S))
- Empirical RFQ haircut H=0.5886 (source: rfq_fills.csv median(allin_mult/posted_mult) = SLQ-020 empirical H; combos-only median=0.5381, n=64); leg-ask-only combos median=0.8494.
- Bootstrap B=2000; date-resampled terminal log-wealth with B0 in {$10,$25,$100}; ruin if any prefix wealth < $1.

## Start-time / wave audit
- `odds_hist.db?mode=ro` basketball_nba events=3632; base gids=1297; with commence=1297; coverage=1.0000.
- No same-game pairing by construction; F1/F2 gid overlap=0 and train dates precede test dates.

## Ticket counts and execution
| Fold | Calibrator | tau | Tickets | Dates | Mean gap min | Mean ask1 | Mean ask2 | Win rate |
|---|---|---|---|---|---|---|---|---|
| F1 | temperature | 0.00 | 22 | 22 | 190.0 | 0.761 | 0.726 | 0.636 |
| F1 | temperature | 0.01 | 21 | 21 | 190.5 | 0.756 | 0.721 | 0.619 |
| F1 | temperature | 0.02 | 21 | 21 | 190.5 | 0.756 | 0.721 | 0.619 |
| F1 | temperature | 0.03 | 21 | 21 | 190.5 | 0.756 | 0.721 | 0.619 |
| F1 | beta | 0.00 | 23 | 23 | 197.4 | 0.677 | 0.680 | 0.565 |
| F1 | beta | 0.01 | 23 | 23 | 197.4 | 0.677 | 0.680 | 0.565 |
| F1 | beta | 0.02 | 23 | 23 | 197.4 | 0.677 | 0.680 | 0.565 |
| F1 | beta | 0.03 | 23 | 23 | 197.4 | 0.677 | 0.680 | 0.565 |
| F2 | temperature | 0.00 | 23 | 23 | 192.6 | 0.809 | 0.789 | 0.826 |
| F2 | temperature | 0.01 | 23 | 23 | 192.6 | 0.809 | 0.789 | 0.826 |
| F2 | temperature | 0.02 | 23 | 23 | 192.6 | 0.809 | 0.789 | 0.826 |
| F2 | temperature | 0.03 | 19 | 19 | 201.6 | 0.806 | 0.786 | 0.789 |
| F2 | beta | 0.00 | 23 | 23 | 195.0 | 0.681 | 0.686 | 0.565 |
| F2 | beta | 0.01 | 23 | 23 | 195.0 | 0.681 | 0.686 | 0.565 |
| F2 | beta | 0.02 | 23 | 23 | 195.0 | 0.681 | 0.686 | 0.565 |
| F2 | beta | 0.03 | 23 | 23 | 195.0 | 0.681 | 0.686 | 0.565 |

## Headline post-fee ROI (taker, spread 0c, date-clustered 95% CI)
| Fold | Calibrator | tau | Arch | n | ROI | 95% CI | p(>0) | CI>0 |
|---|---|---|---|---|---|---|---|---|
| F1 | temperature | 0.00 | A0 | 22 | -37.0579% | [-58.24%, -18.34%] | 1.0000 | no |
| F1 | temperature | 0.00 | A1 | 22 | +23.9916% | [+19.64%, +27.91%] | 0.0005 | YES |
| F1 | temperature | 0.00 | A2 | 22 | +6.9368% | [-29.82%, +39.47%] | 0.3508 | no |
| F1 | temperature | 0.00 | A3 | 22 | -0.5058% | [-25.74%, +20.78%] | 0.4918 | no |
| F1 | temperature | 0.00 | A4 | 22 | +6.4774% | [-25.52%, +37.42%] | 0.3493 | no |
| F1 | temperature | 0.01 | A0 | 21 | -37.9481% | [-59.09%, -17.19%] | 1.0000 | no |
| F1 | temperature | 0.01 | A1 | 21 | +24.2872% | [+19.75%, +28.53%] | 0.0005 | YES |
| F1 | temperature | 0.01 | A2 | 21 | +5.4244% | [-29.18%, +40.75%] | 0.4008 | no |
| F1 | temperature | 0.01 | A3 | 21 | -1.4373% | [-26.51%, +21.86%] | 0.5427 | no |
| F1 | temperature | 0.01 | A4 | 21 | +5.0175% | [-31.10%, +37.13%] | 0.3928 | no |
| F1 | temperature | 0.02 | A0 | 21 | -37.9481% | [-59.13%, -17.48%] | 1.0000 | no |
| F1 | temperature | 0.02 | A1 | 21 | +24.2872% | [+19.55%, +28.30%] | 0.0005 | YES |
| F1 | temperature | 0.02 | A2 | 21 | +5.4244% | [-28.93%, +40.13%] | 0.3958 | no |
| F1 | temperature | 0.02 | A3 | 21 | -1.4373% | [-26.16%, +22.82%] | 0.5212 | no |
| F1 | temperature | 0.02 | A4 | 21 | +5.0175% | [-27.52%, +36.62%] | 0.3868 | no |
| F1 | temperature | 0.03 | A0 | 21 | -37.9481% | [-57.57%, -18.11%] | 1.0000 | no |
| F1 | temperature | 0.03 | A1 | 21 | +24.2872% | [+19.62%, +28.39%] | 0.0005 | YES |
| F1 | temperature | 0.03 | A2 | 21 | +5.4244% | [-28.91%, +39.32%] | 0.3758 | no |
| F1 | temperature | 0.03 | A3 | 21 | -1.4373% | [-27.25%, +21.51%] | 0.5282 | no |
| F1 | temperature | 0.03 | A4 | 21 | +5.0175% | [-28.86%, +36.47%] | 0.3968 | no |
| F1 | beta | 0.00 | A0 | 23 | -31.4824% | [-57.18%, -7.07%] | 0.9965 | no |
| F1 | beta | 0.00 | A1 | 23 | +32.2346% | [+25.93%, +37.77%] | 0.0005 | YES |
| F1 | beta | 0.00 | A2 | 23 | +16.4093% | [-27.08%, +59.68%] | 0.2504 | no |
| F1 | beta | 0.00 | A3 | 23 | +8.7465% | [-21.51%, +34.95%] | 0.2769 | no |
| F1 | beta | 0.00 | A4 | 23 | +14.9911% | [-23.36%, +52.43%] | 0.2289 | no |
| F1 | beta | 0.01 | A0 | 23 | -31.4824% | [-57.28%, -6.21%] | 0.9945 | no |
| F1 | beta | 0.01 | A1 | 23 | +32.2346% | [+26.01%, +37.87%] | 0.0005 | YES |
| F1 | beta | 0.01 | A2 | 23 | +16.4093% | [-26.89%, +54.30%] | 0.2454 | no |
| F1 | beta | 0.01 | A3 | 23 | +8.7465% | [-19.78%, +35.36%] | 0.2579 | no |
| F1 | beta | 0.01 | A4 | 23 | +14.9911% | [-24.09%, +50.96%] | 0.2294 | no |
| F1 | beta | 0.02 | A0 | 23 | -31.4824% | [-57.69%, -6.72%] | 0.9940 | no |
| F1 | beta | 0.02 | A1 | 23 | +32.2346% | [+26.05%, +37.99%] | 0.0005 | YES |
| F1 | beta | 0.02 | A2 | 23 | +16.4093% | [-27.45%, +59.04%] | 0.2439 | no |
| F1 | beta | 0.02 | A3 | 23 | +8.7465% | [-19.87%, +35.93%] | 0.2684 | no |
| F1 | beta | 0.02 | A4 | 23 | +14.9911% | [-19.85%, +51.03%] | 0.2244 | no |
| F1 | beta | 0.03 | A0 | 23 | -31.4824% | [-57.73%, -9.34%] | 0.9985 | no |
| F1 | beta | 0.03 | A1 | 23 | +32.2346% | [+26.24%, +37.74%] | 0.0005 | YES |
| F1 | beta | 0.03 | A2 | 23 | +16.4093% | [-27.88%, +57.70%] | 0.2569 | no |
| F1 | beta | 0.03 | A3 | 23 | +8.7465% | [-20.06%, +36.39%] | 0.2769 | no |
| F1 | beta | 0.03 | A4 | 23 | +14.9911% | [-25.20%, +53.15%] | 0.2389 | no |
| F2 | temperature | 0.00 | A0 | 23 | -27.5726% | [-42.19%, -15.28%] | 1.0000 | no |
| F2 | temperature | 0.00 | A1 | 23 | +19.4112% | [+16.50%, +22.10%] | 0.0005 | YES |
| F2 | temperature | 0.00 | A2 | 23 | +23.0520% | [-2.69%, +44.10%] | 0.0360 | no |
| F2 | temperature | 0.00 | A3 | 23 | +12.0758% | [-3.90%, +24.82%] | 0.0600 | no |
| F2 | temperature | 0.00 | A4 | 23 | +21.8235% | [-2.81%, +41.85%] | 0.0335 | no |
| F2 | temperature | 0.01 | A0 | 23 | -27.5726% | [-42.73%, -15.23%] | 1.0000 | no |
| F2 | temperature | 0.01 | A1 | 23 | +19.4112% | [+16.43%, +22.12%] | 0.0005 | YES |
| F2 | temperature | 0.01 | A2 | 23 | +23.0520% | [-1.19%, +43.35%] | 0.0290 | no |
| F2 | temperature | 0.01 | A3 | 23 | +12.0758% | [-3.77%, +24.88%] | 0.0670 | no |
| F2 | temperature | 0.01 | A4 | 23 | +21.8235% | [-3.59%, +41.82%] | 0.0440 | no |
| F2 | temperature | 0.02 | A0 | 23 | -27.5726% | [-42.26%, -15.04%] | 1.0000 | no |
| F2 | temperature | 0.02 | A1 | 23 | +19.4112% | [+16.40%, +22.18%] | 0.0005 | YES |
| F2 | temperature | 0.02 | A2 | 23 | +23.0520% | [-1.60%, +43.54%] | 0.0325 | no |
| F2 | temperature | 0.02 | A3 | 23 | +12.0758% | [-4.31%, +24.68%] | 0.0665 | no |
| F2 | temperature | 0.02 | A4 | 23 | +21.8235% | [-2.68%, +41.64%] | 0.0355 | no |
| F2 | temperature | 0.03 | A0 | 19 | -30.6057% | [-48.37%, -16.07%] | 1.0000 | no |
| F2 | temperature | 0.03 | A1 | 19 | +18.9325% | [+15.45%, +22.01%] | 0.0005 | YES |
| F2 | temperature | 0.03 | A2 | 19 | +17.8990% | [-13.09%, +42.96%] | 0.0870 | no |
| F2 | temperature | 0.03 | A3 | 19 | +9.5318% | [-9.49%, +24.15%] | 0.1469 | no |
| F2 | temperature | 0.03 | A4 | 19 | +16.8497% | [-11.43%, +40.26%] | 0.0925 | no |
| F2 | beta | 0.00 | A0 | 23 | -32.5373% | [-57.33%, -10.79%] | 0.9970 | no |
| F2 | beta | 0.00 | A1 | 23 | +30.3350% | [+23.83%, +36.12%] | 0.0005 | YES |
| F2 | beta | 0.00 | A2 | 23 | +14.6171% | [-27.86%, +56.27%] | 0.2304 | no |
| F2 | beta | 0.00 | A3 | 23 | +0.0898% | [-29.99%, +31.64%] | 0.4748 | no |
| F2 | beta | 0.00 | A4 | 23 | +11.2669% | [-28.36%, +51.15%] | 0.2904 | no |
| F2 | beta | 0.01 | A0 | 23 | -32.5373% | [-57.92%, -7.67%] | 0.9970 | no |
| F2 | beta | 0.01 | A1 | 23 | +30.3350% | [+24.02%, +36.66%] | 0.0005 | YES |
| F2 | beta | 0.01 | A2 | 23 | +14.6171% | [-28.47%, +56.59%] | 0.2719 | no |
| F2 | beta | 0.01 | A3 | 23 | +0.0898% | [-31.73%, +29.13%] | 0.4963 | no |
| F2 | beta | 0.01 | A4 | 23 | +11.2669% | [-29.41%, +48.83%] | 0.2754 | no |
| F2 | beta | 0.02 | A0 | 23 | -32.5373% | [-57.76%, -6.95%] | 0.9970 | no |
| F2 | beta | 0.02 | A1 | 23 | +30.3350% | [+23.82%, +36.41%] | 0.0005 | YES |
| F2 | beta | 0.02 | A2 | 23 | +14.6171% | [-28.95%, +52.95%] | 0.2569 | no |
| F2 | beta | 0.02 | A3 | 23 | +0.0898% | [-31.21%, +29.33%] | 0.4938 | no |
| F2 | beta | 0.02 | A4 | 23 | +11.2669% | [-27.32%, +51.44%] | 0.2569 | no |
| F2 | beta | 0.03 | A0 | 23 | -32.5373% | [-55.23%, -7.59%] | 0.9980 | no |
| F2 | beta | 0.03 | A1 | 23 | +30.3350% | [+24.05%, +36.46%] | 0.0005 | YES |
| F2 | beta | 0.03 | A2 | 23 | +14.6171% | [-28.08%, +54.35%] | 0.2484 | no |
| F2 | beta | 0.03 | A3 | 23 | +0.0898% | [-30.74%, +31.16%] | 0.4803 | no |
| F2 | beta | 0.03 | A4 | 23 | +11.2669% | [-28.46%, +49.04%] | 0.2624 | no |

## Multiplicity
- Primary pre-registered family: m=80, BH q<=0.05 count=61, Holm<=0.05 count=56, min BH q=0.000714.
- Secondary beta family: m=80, BH q<=0.05 count=56, min BH q=0.000714.
- Stress family (maker/1c/2c): m=4000, BH q<=0.05 count=1723, min BH q=0.001432.
- Full family: m=4800, min BH q=0.001433.

## F3 Dec-2026 zero-refit
- Status: **leg_level_only**. odds_hist.db basketball_nba events max commence_time=2026-04-13T00:40:00Z; no 2026-27 commence times exist, so the strict Wave1+150min<=Wave2 pairing cannot be verified for Dec-2026. Forward ask-fair spread is structurally 0 (fair==ask), so spread<=0.05 filter is non-binding; DNP/non-binary hit rows excluded.
- Forward rows=7230, dates=13, gids=78.
- Best/last leg-level taker/s=0 diagnostics (leg-level, not strict wave):
  - temperature, tau=0.00: leg-level ROI=-2.2265%
  - temperature, tau=0.01: leg-level ROI=-2.2593%
  - temperature, tau=0.02: leg-level ROI=-1.9776%
  - temperature, tau=0.03: leg-level ROI=-1.3929%
  - beta, tau=0.00: leg-level ROI=-4.1766%
  - beta, tau=0.01: leg-level ROI=-4.4972%
  - beta, tau=0.02: leg-level ROI=-4.1011%
  - beta, tau=0.03: leg-level ROI=-3.2964%

## Gates
- deployable_fix_gate: False
- edge_gate: False
- deployable_candidates: []
- edge_candidates: []
- verdict: NO EDGE

## Caveats
- F3 strict-wave evaluation is not verifiable because `odds_hist.db` ends 2026-04-13 for NBA events and forward ask==fair (spread structurally 0).
- Strict East<=19:30 ET / West>=21:30 ET clock subset is reported only as a diagnostic in ticket summaries; primary wave uses conference + >=150 min gap.
- Empirical H uses the derived SLQ-020 median (0.589); combos-only median is lower (0.538) because only few combo rows contain full leg asks.
- Small ticket counts (one best East/West pair per date) imply wide CIs and low power.

## Artifacts
- `fbq392_edge_gated_east_west_sequential_singles_rollover_zero_rfq.py`, `fbq392_edge_gated_east_west_sequential_singles_rollover_zero_rfq.json`, `fbq392_edge_gated_east_west_sequential_singles_rollover_zero_rfq.md`; read-only inputs only; no raw prediction dumps retained; no bets/APIs/secrets/live processes; no git push.
