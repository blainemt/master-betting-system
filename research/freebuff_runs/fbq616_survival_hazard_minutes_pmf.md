# FBQ-616: Right-Censored Survival/Hazard Minutes + NB2 PMF

**Verdict: NO EDGE** | EDGE=False | DEPLOYABLE_FIX=False

- Historical input: audited FBQ-615 `consensus_main` real-vig panel; synthetic `translated_main_fair` rows used: 0.
- Model: discrete exit hazard with spread, B2B, starter foul proxy, and OT-extension proxy; NB2 tail integrated over full/exit minutes and rate-anchored to market-implied mean.
- Fixed split: F1 2023-24 -> 2024-25; F2 <=2024-25 -> 2025-26; F3 settled Dec-2026 Kalshi holdout.

## OOS metrics
- F1: n=40,806, model Brier=0.246018, market Brier=0.246015, dBrier=+0.000003, dLL=+0.000008, gid dLL CI=[-0.00014287857782200054, 0.000164369945518731].
- F2: n=38,543, model Brier=0.245472, market Brier=0.245465, dBrier=+0.000007, dLL=+0.000018, gid dLL CI=[-0.00010690757470001567, 0.00014141371516513657].
- F3: n=1,876, dates=16, model Brier=0.157479, Kalshi-mid Brier=0.156601, dLL=+0.002508.
- Multiplicity: 6 global score tests; BH pass=0, Holm pass=0.

## Guardrails and limitations
- No SQLite was opened; no live process, API, recorder, or trading endpoint was touched.
- No maker ROI is claimed. The required empirical maker adverse-selection simulator is therefore not part of this verdict; any future maker claim must use `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`.
- F3 uses the already-audited causal FBQ-615 pregame hazard score because no future box outcomes can be used to refit a minute model. A positive F3 ROI or EDGE claim is not supported.
- BH/Holm gates do not pass and clustered intervals overlap zero; verdict remains NO EDGE.
