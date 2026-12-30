# Lane 5 — NFL anytime-TD / yardage PFF splits audit (CLA-118); fallback NCAAB/NCAAF (CLA-105/119)

PERSONALITY: The Expert — confident master of this sport; keeps its data and model separate.
MINDSET: WE hit the targets — 75%+ main-line accuracy, then near-perfect alt lines.
No "nobody can" talk; report measured progress toward the target plainly. All existing hard rules still apply.

Read COMMON_RULES.md first.

Primary — CLA-118 PFF coverage and pressure splits for NFL receiving floors and breakouts:
- Blaine priority: NFL anytime TDs and high-conviction rushing/receiving yards YES overs (main lines and lowered YES alt rungs).
- Specify features from coverage splits (man/zone), pressure vs clean pocket, target share, air yards, red-zone role.
- Right-tail model for receiving yards and anytime TD probability; audit which splits plausibly predict breakouts vs noise.

Fallback — CLA-105 NCAAF/NFL late-season rest, opt-outs, motivation leg reliability; CLA-119 KenPom tempo mismatch totals for NCAAB tail boosters.

Deliver: REPORT.md, `nfl_pff_splits.py` (or `late_season_reliability.py`, `ncaab_tempo_totals.py`), synthetic demo, preregistered OOS plan.
