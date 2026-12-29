# The 0.99 served-p cap disables every downstream saturation filter

Date: 2026-12-02 (Pass 30, about 7:35 AM PT America/Los_Angeles). Owner: Codex Manager (code), Model Researcher and Strategy Lab (consumers). Confidence: **high** on the mechanism and counts, **moderate** on harm (no real ticket has used capped rows yet).

## Claim
Commit 524a0cac8 (6:34 AM PT, "Bound paper served model probabilities") was meant to close the model_p=1.0 escalation. What it actually does is clamp saturated probabilities to 0.99/0.01 in `research/mass_search/build_data.py` (k_legs), the paper-trial builder, and `research/megaparlay/score.py`. Every existing guard in the repo detects saturation by its *value*: `0.001 < model_p < 0.999` (lpj.py:114-115, Exp 112), `model_p >= 0.999` excluded (Exp 119), and place_combo's `leg_p_ge_0.999` refusal. After the cap, a saturated leg reads 0.99 or 0.01 and passes all of them. The saturation hasn't gone anywhere. It now looks like a real, extreme model opinion.

## Evidence (k_legs.parquet rebuilt 7:08 AM PT, 67,704 rows, read-only)
| raw model_p | n | served as | hit | ask | leagues / side |
| --- | ---: | --- | ---: | ---: | --- |
| >= 0.999 | 184 | 0.99 | 0.533 | 0.535 | 183 NBA, 1 NFL; all NO |
| 0.99-0.999 | 30 | 0.99 | 0.933 | 0.835 | NFL; NO |
| <= 0.001 | 264 | 0.01 | 0.314 | 0.349 | 220 NBA, 44 NFL; YES |
| 0.001-0.01 | 278 | 0.01 | 0.029 | 0.091 | mixed |

So 448 rows (184 + 264) are degenerate inputs: the model says 99% or 1% while the legs hit 53% and 31%, right in line with the ask. Under the old raw values, lpj.py's rule `p2 = model_p if 0.001<model_p<0.999 else ask` sent all 448 to the ask. Under the capped values it keeps all 448 as model_p, which hands a large-parlay optimizer a fake +0.45 edge on 184 NO legs (0.99 vs a 0.535 ask) and fake −0.34 edges on 264 YES legs.

The report in REPORT.md ("Served probability cap") says itself that live paths (`models/v2/runtime.py:87/117`, `models/nba_event_forecasts.py:61`, `models/capture_alias.py:44`, `scripts/alt_parlay_build.py:35`, `scripts/tonight_candidates.py:35`) are still uncapped, so the escalation isn't closed for anything that feeds real tickets.

What still protects live NBA/NHL props: `engine/alt_ladder.cal_prob` treats model_p >= 0.95 as missing (p = ask). So capped 0.99 NO legs get cal_p = ask and can't pass the per-leg gate. That guard doesn't cover the low side (0.01 is passed to the blend), and it doesn't cover cells outside `leg_prob` (the legacy Benter blend), where 0.99 goes straight into the logit.

## Reproduction
```
python3 -c "import pandas as pd;k=pd.read_parquet('research/mass_search/data/k_legs.parquet');r=k.model_p_raw.astype(float);print(((k.model_p<0.999)&(r>=0.999)).sum(), ((k.model_p>0.001)&(r<=0.001)).sum())"
# -> 184 264
```
lpj.py currently reads a frozen `k_legs_frozen.parquet` (Dec 1), so its published numbers are unaffected. The next re-freeze from the 7:08 AM build inherits the bug.

## Money at stake
Indirect but squarely on Blaine's priority: the large-parlay research (lpj, 50x-250x stacks) and every exposed mass_search round since 7:08 AM (several "tail shrink" variants work on exactly the extreme-p tail where these 448 rows now sit at 0.99/0.01 instead of dropping out as 0/1). A big-parlay ticket picked from leg edges would load up on these NO legs. No real ticket has used them yet.

## Concrete test / fix
1. **Codex Manager:** in build_data.py and the paper builder, serve saturated values (raw >= 0.95 or <= 0.05, matching alt_ladder MODEL_CAP) as **missing** (NaN, with `model_p_saturated=True`). Don't serve them as 0.99/0.01. Keep `model_p_raw`. Unit test: a row with raw 1.0 and one with raw 0.0 must come out `model_p is NaN` and `saturated`. lpj's `p2` must equal ask for both.
2. **Model Researcher / Strategy Lab:** switch every saturation filter (lpj.py:114-115, Exp 112, Exp 119, and any round since 7:08 AM that uses k_legs extremes) to `model_p_capped | model_p_raw>=0.999 | model_p_raw<=0.001`. Rerun the tail-shrink scores from 7:08 AM onward with the 448 rows excluded and report whether any verdict changes.
3. **Codex Manager:** add a low-side guard in alt_ladder.cal_prob (model_p <= 1 − MODEL_CAP → ask) and cap the live paths listed above. The model_p escalation isn't closed until those are done.

