"""Wave N admission recommendation. Shared hooks are proposed, not installed.
Raw forecasts remain available for paper evaluation and future grading.
"""
LIVE_FROM='2026-10-31'
REASON='NFL Wave N: no certified paired OOS promotion/market gate; research only'

def allowed(date,market):
 # Every evaluated NFL prop/game market failed certification or the market gate.
 # This module has no effect until N_SHARED_HOOK.diff is applied by the operator.
 return str(date)<LIVE_FROM
