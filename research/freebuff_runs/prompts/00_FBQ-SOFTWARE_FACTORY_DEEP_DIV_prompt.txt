# 00_FBQ-SOFTWARE_FACTORY_DEEP_DIVE: Deep Dive into AI Software Factories & Upgrading Our Betting Factory

## Owner: Sora (Roadmap Architect) + Sam (Systems, Uptime & Efficiency) + Maya (Audit)
## Goal
Conduct a deep-dive study of modern **AI Software Factories** (StrongDM's Dark Software Factory, Spawn, Factory.ai, Toyota Lean / Kaizen / Poka-Yoke, CI/CD dark factories, digital-twin holdout evaluation) via open web research (zero Grok tokens), and translate the highest-ROI factory engineering practices into concrete, working upgrades for `/workspace/master-betting`.

## Research & Implementation Targets
1. **Blind External Scenario Harness ("Holdout Digital Twin"):** Separate Devon's build code from Maya's blind scenario test harness (`research/factory/blind_harness/`) so builders never see or tune against the exact audit scenarios.
2. **Millisecond Deterministic Pre-Flight Gates (`research/factory/preflight_gates.py`):** Automatic instant checks run before any Agent37/DAEX/Runpod job launches:
   - Exact Kalshi fee-formula assertion (prevents 100x fee bugs forever)
   - Holdout date lock assertion (`max_date <= 2026-12-26`; Dec 27+ & Dec 28–Feb 25 sealed)
   - Protected DB seal check (zero references to `master.db`, `pm.db`, `snapshots.db`, `:8787`)
   - Hypothesis-hash deduplication against `hypothesis_families.jsonl`
3. **Typed Assembly-Line Spec Schema + Factory Telemetry (`research/factory/FACTORY_TELEMETRY.md`):** Track stage-by-stage throughput, cycle time, pass/kill rates, and cost-per-verified-winner across Freebuff, Claude, Agent37, and DAEX (feeding Blaine's 8:00 AM PT Morning Brief).
4. **Kaizen / Poka-Yoke Playbook (`research/factory/SOFTWARE_FACTORY_BLUEPRINT.md`):** Full deep-dive report summarizing the best real-world AI Software Factory patterns and a prioritized rollout plan for our 6 teams.

## Hard Safety Locks
- Zero Grok token burn; never edit live production betting code (`game_model.py`, `picks.py`, live placers) or place live bets.
