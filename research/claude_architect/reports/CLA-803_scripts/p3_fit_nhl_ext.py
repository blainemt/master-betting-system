"""CLA-803 B2: the NHL tracker and NFL placed fits hit the lam = 0.5 grid edge in p3_fit.py; refit on a wider grid."""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import p3_coupling as C  # noqa: E402
import p3_fit as P  # noqa: E402

P.LAMS = [0.0, 0.4, 0.5, 0.6, 0.7, 0.8]
P.RHOS = [-0.75, -0.5, -0.25, 0.0]
res = []
for sp, src, gf in (("nhl", "tracker", C.tracker_games), ("nfl", "placed", C.placed_games)):
    f_all = P.fit(P.prep(gf(sp)), f"{src}_{sp}_all")
    res.append(f_all)
    print(json.dumps({k: v for k, v in f_all.items() if k != "grid"}), flush=True)
    p_h1 = P.prep(gf(sp, "h1"))
    if p_h1:
        f1 = P.fit(p_h1, f"{src}_{sp}_h1")
        res.append(f1)
        print(json.dumps({k: v for k, v in f1.items() if k != "grid"}), flush=True)
        pr = P.predict(P.prep(gf(sp, "h2")), f1["best"]["lam"], f1["best"]["rho_ot"], f"{src}_{sp}_h2_given_h1fit")
        res.append(pr)
        print(json.dumps(pr), flush=True)
json.dump(res, open(HERE + "/p3_fit_nhl_ext.json", "w"), indent=1)
