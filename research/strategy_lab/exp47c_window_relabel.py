#!/usr/bin/env python3
"""Exp 47c: re-label Exp 47 (Task A copula / Task B calibration) to the legal windows. PAPER / READ-ONLY, no network.
Exp 47 fitted rho and B1/B2 on TRAIN 2026-11-06..11-19 only (legal; unchanged here), but its TEST (11-20..11-30) included the barred
Nov 28-29 (and Nov 30). This re-runs Exp 47's code UNCHANGED with the input restricted:
  primary:     event days 11-06..11-27  -> TEST = 11-20..11-27 (8 days, TOO SHORT, exploratory)
  final_look:  event days 11-06..11-19 + 11-28..11-30 -> TEST = 11-28..11-30 only; DECLARED FINAL LOOK, labelled, not used for any rule.
Nothing is picked or refitted from TEST. Outputs: exp47c_primary_1106_1127.json, exp47c_finallook_1128_1130.json.
"""
import os, sys, json, shutil, tempfile
import exp47_samegame_copula_calib as X
H = os.path.dirname(os.path.abspath(__file__)); _load = X.load
RES = os.path.join(H, 'exp47_results.json'); ORIG = open(RES, 'rb').read()  # committed Exp 47 output, restored byte-identical below
for tag, keep in (('primary_1106_1127', lambda d: d <= '2026-11-27'), ('finallook_1128_1130', lambda d: d <= '2026-11-19' or d >= '2026-11-28')):
    X.load = lambda keep=keep: (lambda M: M[M.day.map(keep)].reset_index(drop=True))(_load())
    X.main()
    shutil.copy(RES, os.path.join(H, f'exp47c_{tag}.json'))
open(RES, 'wb').write(ORIG)
