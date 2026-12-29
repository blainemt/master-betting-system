#!/usr/bin/env python3
"""Strategy Lab cycle 2 (Nov 28 2026 ~8:40 PM PT): re-run the cycle-1 re-score unchanged (c1_rescore.main) on the refreshed
real_legs_graded.json, writing c2_rescore_results.json so the cycle-1 output stays reproducible. PAPER ONLY, read-only.
Same frozen rules, same NEW-night set (Nov 20-27); Nov 28 still partial -> reported only in calibration['nov28_partial'].
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import c1_rescore as c1
c1.OUT = os.path.join(c1.ROOT, 'research/strategy_lab/c2_rescore_results.json')
if __name__ == '__main__':
    c1.random.seed(20261128)
    c1.main()
