"""P11: evaluate the full-sample credit curve at the placer's posted targets and break-even q table."""
import json, os, sys
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, D)
import rfq_mult_shadow as R  # noqa: E402
b = json.load(open(os.path.join(D, "a3_out.json")))["curve_full_beta"]
print("plateau", round(R.g_max(b), 1))
for M in (220, 650, 1600, 3000, 5000, 30000):
    print("g(%d)=%.0f slope %.2f" % (M, R.g(b, M), R.local_slope(b, M)))
for T in (50, 100, 250, 500, 800, 1000):
    v = R.g_inv(b, T)
    print("g_inv(%d)=%s" % (T, round(v, 0) if v else None))
for a in (0.85, 0.90, 0.92, 0.95, 0.97, 0.99):
    print(a, [round(a ** s, 4) for s in (0.82, 1.0, 0.61, 0.25, 0.0)])
