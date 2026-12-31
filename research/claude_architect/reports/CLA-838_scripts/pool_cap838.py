"""Max gate-only ticket on the Dec 29 23:53 PT pool (prices only) + write the multiple-testing ledger."""
import json, math, collections, os
HERE = os.path.dirname(os.path.abspath(__file__))
R = [json.loads(l) for l in open(os.path.join(HERE, "shadow_v3_pool_20261229T2353.jsonl"))]
out = {}
for name, tiers in (("v3_A_B", ("A", "B")), ("v3_A_B_F", ("A", "B", "F")), ("v2_A_B", None)):
    if tiers is None:
        L = [r for r in R if r["v2_tier"] in ("A", "B") and r["sport"] != "NCAAB"]
    else:
        L = [r for r in R if r["tier"] in tiers]
    L = sorted(L, key=lambda r: -r["est"])
    cnt = collections.Counter(); pick = []
    for r in L:
        if cnt[r["game_key"]] < 2:
            pick.append(r); cnt[r["game_key"]] += 1
    out[name] = {"legs": len(pick), "games": len(cnt),
                 "mult_at_ask": round(1 / math.prod(r["ask"] for r in pick), 2) if pick else None,
                 "p_all_est": round(math.prod(r["est"] for r in pick), 3) if pick else None,
                 "exp_misses_est": round(sum(1 - r["est"] for r in pick), 2),
                 "legs_detail": [(r["ticker"], r["side"], r["ask"], r["est"], r["tier"]) for r in pick]}
json.dump(out, open(os.path.join(HERE, "pool_cap838.json"), "w"), indent=1)
for k, v in out.items():
    print(k, {a: b for a, b in v.items() if a != "legs_detail"})
ledger = [
    {"brief": "CLA-838", "family": "tier_calibration_unique_legs", "cells": 15, "note": "v2 tiers x pregame/live"},
    {"brief": "CLA-838", "family": "class_group_pre_live", "cells": 24},
    {"brief": "CLA-838", "family": "fold_cells_class_group", "cells": 21},
    {"brief": "CLA-838", "family": "fix_cells_by_fold", "cells": 20, "note": "pass_pre_nonSPR, SPRno, live, all x 5"},
    {"brief": "CLA-838", "family": "fix_differences", "cells": 2},
    {"brief": "CLA-838", "family": "ticket_length_by_fold", "cells": 10},
    {"brief": "CLA-838", "family": "constructive_replay", "cells": 84, "note": "7 selections x 2 game caps x 6 k; nested k"},
    {"brief": "CLA-838", "family": "cf_replacement", "cells": 8, "note": "CF1, CF2, all-at-block, 5 R sensitivities"},
    {"brief": "CLA-838", "family": "pass_by_cls_band", "cells": 13},
    {"brief": "CLA-838", "family": "wave_duplicate_exposure", "cells": 8},
]
with open(os.path.join(HERE, "multiple_testing_ledger.jsonl"), "w") as f:
    for row in ledger:
        f.write(json.dumps(row) + "\n")
print("ledger cells", sum(r["cells"] for r in ledger))
