# Worker 1 — Navigation completeness

Added High-confidence (`/hc`) to desktop navigation and the More sheet. Added Outside to desktop navigation so High-confidence, Bankroll, and Outside are available in both locations. Preserved all existing navigation items and labels; no CSS or business logic changes.

Expanded the navigation assertions in `tests/test_ui_home.py` to check exact href attributes for `/hc`, `/bankroll`, and `/outside` in each navigation area, and their visible labels. Existing evidence and escaping coverage still passes.

Validation: `python3 -m pytest tests/test_ui_home.py -q` — **6 passed, 4 subtests passed**.

No pushes or orders performed.
