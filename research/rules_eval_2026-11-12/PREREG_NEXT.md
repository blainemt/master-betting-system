# Pre-registration (written 2026-11-12 ~21:15 PT, before any Nov 13 outcome)
H-CEIL (props): on NBA prop frozen panels from 2026-11-13 onward (pooled until ≥8 games), cost of payout k=ln(hit)/ln(ask) for legs with
min(model,ask) ≥0.85 minus legs 0.70–0.85, game-cluster bootstrap 2000 seed 4 (panels.py method). Confirm iff diff CI lower > 0.
If confirmed → propose a prop-leg ceiling of 0.85 ask for multiplier filling. Also report the same on real Kalshi ticket legs as they settle.
H-GAP: real Kalshi legs Nov 13+ with model−ask ≥0.08: hit−model CI upper < 0 (confirms the explicit gap drop).
H-JOINT: per ticket, record model joint and Kalshi-ask joint; after ≥20 tickets compare expected vs actual wins.
Timing: for every placed leg log ask at build, T-90, T-5 (drift = closing − placement).
No refits. Paper only.
