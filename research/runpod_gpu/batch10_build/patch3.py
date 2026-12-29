
p = "run_gpu_batch10.py"
s = open(p).read()
a = """        res[f"rate_pred_{st}"] = np.clip(rate, 1e-4, None)
"""
assert s.count(a) == 1
b = """        rate = np.clip(rate, 1e-4, None)
        # shrink model rate toward the player's own past per-minute rate (past-only feature); fixed weight, set before launch
        if f"rate_{st}" in test.columns:
            hr = test[f"rate_{st}"].values.astype(float)
            hr = np.where(np.isfinite(hr) & (hr > 0), hr, rate)
            rate = RATE_MODEL_WEIGHT * rate + (1 - RATE_MODEL_WEIGHT) * hr
        res[f"rate_pred_{st}"] = np.clip(rate, 1e-4, None)
"""
s = s.replace(a, b, 1)
a2 = "TAUS = [0.05"
s = s.replace(a2, "RATE_MODEL_WEIGHT = 0.25  # 0.25 model rate + 0.75 player's past per-minute rate (last 10 played games)\n" + a2, 1)
open(p, "w").write(s)
print("ok")
