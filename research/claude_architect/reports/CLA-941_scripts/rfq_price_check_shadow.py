"""CLA-941 shadow price check for Kalshi combo quotes and fills.

Research prototype only. NOT executed in the Claude Architect runner (python3 is refused there);
the numbers in the report come from the jq programs in README.md.

It reads prices that already exist on a receipt. It sends no quote request, places no order,
opens no database and never changes a leg probability or a leg selection.
"""
import math

# Model F frozen on 245 tickets dated 2026-12-01 .. 2026-12-26 (see report section 3.1).
F_FROZEN = {"a": 0.5629161784, "b_ln_posted": -0.2632842709, "c_ln_legs": 0.0597052460,
            "fit_through": "2026-12-26", "n_fit": 245}
# 10th and 90th percentile of the 224 walk-forward residuals, Dec 3-26.
Q10, Q90 = -0.621, 0.558
SHORT_MAX, RANGE_MAX, SHORT_KEEP_FLOOR = 25.0, 2000.0, 0.75
SCHEMA = "cla941.rfq_price_check.v1"


def price_check(asks, stake, payout, n_inplay=0):
    """asks: ask of the chosen side for every leg at quote time, dollars per $1 of payout."""
    if not asks or any(a is None or not 0.0 < a < 1.0 for a in asks) or stake <= 0 or payout <= 0:
        return {"schema": SCHEMA, "flag": "NO_PRICE"}
    ln_posted = -sum(math.log(a) for a in asks)
    posted, fill = math.exp(ln_posted), payout / stake
    keep = fill / posted
    n = len(asks)
    row = {
        "schema": SCHEMA,
        "n_legs": n,
        "n_inplay_legs": n_inplay,
        "phase": "pregame" if n_inplay == 0 else ("all_live" if n_inplay == n else "mixed"),
        "ln_posted": ln_posted,
        "posted_mult": posted,
        "fill_mult": fill,
        "keep": keep,
        "model": "F_frozen_" + F_FROZEN["fit_through"],
        "outcome": None,
    }
    if posted >= RANGE_MAX:
        return {**row, "pred_keep": None, "resid_ln": None, "flag": "OUT_OF_RANGE"}
    if posted < SHORT_MAX:
        return {**row, "pred_keep": 1.0, "resid_ln": math.log(keep),
                "flag": "LOW_QUOTE" if keep < SHORT_KEEP_FLOOR else "OK"}
    pred_ln = F_FROZEN["a"] + F_FROZEN["b_ln_posted"] * ln_posted + F_FROZEN["c_ln_legs"] * math.log(n)
    resid = math.log(keep) - pred_ln
    flag = "LOW_QUOTE" if resid < Q10 else ("HIGH_QUOTE" if resid > Q90 else "OK")
    return {**row, "pred_keep": math.exp(pred_ln), "resid_ln": resid, "flag": flag}


def resid_bucket(resid_ln):
    """Post-mortem bucket used in report section 4 (fixed cut-offs)."""
    if resid_ln is None:
        return None
    return "LO" if resid_ln < -0.25 else ("HI" if resid_ln > 0.25 else "MID")


def _self_test():
    # Golden row: D27_PROT_A_50X in shadow_rfq_price_check_d27_29.jsonl
    # (39 legs, ln posted 4.2478, fill 55.0365x, keep 0.7868, pred_keep 0.7141, resid +0.0969, OK).
    n, ln_posted, fill = 39, 4.2478, 55.0365
    a = math.exp(-ln_posted / n)
    r = price_check([a] * n, 1.0, fill)
    assert abs(r["keep"] - 0.7868) < 2e-3, r
    assert abs(r["pred_keep"] - 0.7141) < 2e-3, r
    assert abs(r["resid_ln"] - 0.0969) < 5e-3, r
    assert r["flag"] == "OK" and r["phase"] == "pregame"
    # Short ticket: product of asks holds, so keep 0.90 is OK and keep 0.70 is LOW_QUOTE.
    assert price_check([0.9] * 10, 1.0, 0.90 / 0.9 ** 10)["flag"] == "OK"
    assert price_check([0.9] * 10, 1.0, 0.70 / 0.9 ** 10)["flag"] == "LOW_QUOTE"
    # Above 2,000x posted the model is out of range.
    assert price_check([0.9] * 80, 1.0, 900.0)["flag"] == "OUT_OF_RANGE"
    # Missing ask.
    assert price_check([0.9, None], 1.0, 2.0)["flag"] == "NO_PRICE"
    # A 60-leg, 500x-posted ticket paying 100x is far under the model: LOW_QUOTE.
    a60 = math.exp(-math.log(500.0) / 60)
    assert price_check([a60] * 60, 1.0, 100.0, n_inplay=20)["flag"] == "LOW_QUOTE"
    assert resid_bucket(-0.3) == "LO" and resid_bucket(0.0) == "MID" and resid_bucket(0.3) == "HI"
    return "ok"


if __name__ == "__main__":
    print(_self_test())
