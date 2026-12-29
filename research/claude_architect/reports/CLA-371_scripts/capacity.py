"""CLA-371 capacity check: how far can the Dec 27 11:57 pool go under relaxed caps? Prices only."""
import json, math, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cla371_rules as RB  # noqa: E402
import analyze as A  # noqa: E402

legs = A.load_shadow()
variants = [
    ("strict", dict()),
    ("band80", dict(BOOST_ASK_LO=0.80)),
    ("pergame3_gl2", dict(PER_GAME_MAX=3, GAME_LEVEL_PER_GAME=2)),
    ("band80_pergame3_gl2", dict(BOOST_ASK_LO=0.80, PER_GAME_MAX=3, GAME_LEVEL_PER_GAME=2)),
    ("band80_pg3_gl2_w5", dict(BOOST_ASK_LO=0.80, PER_GAME_MAX=3, GAME_LEVEL_PER_GAME=2, W_MAX=0.05)),
]
base = {k: getattr(RB, k) for k in ["BOOST_ASK_LO", "PER_GAME_MAX", "GAME_LEVEL_PER_GAME", "W_MAX"]}
out = {}
for name, ov in variants:
    for k, v in base.items():
        setattr(RB, k, v)
    for k, v in ov.items():
        setattr(RB, k, v)
    rg = RB.build_rung(legs, 100)
    n_boost = sum(1 for l in legs if RB.tier(l) == "BOOSTER")
    out[name] = {k: rg[k] for k in ["status", "n_legs", "posted_proxy", "exp_misses", "p_all_mid", "games"]}
    out[name]["eligible_boosters"] = n_boost
    print(name, out[name])
# Arithmetic: legs needed at a given mid/ask to reach the 100X posted requirement
for a in (0.85, 0.90, 0.94):
    need_u = math.log(118.0)
    # invert qp: u where qp(u) = ln 118 (= 4.77, inside the 90% segment)
    u = 3.0 + (need_u - 3.0) / 0.90
    n = u / -math.log(a)
    print(f"ask {a}: legs needed ~{n:.1f}, P(all) at p=ask {a**n:.4f}, exp misses {n*(1-a):.2f}")
json.dump(out, open(HERE / "out/capacity.json", "w"), indent=1)
