# Wave12 W3 — confident ticket backtest

Status: **NOT-READY for a validated ticket edge**. Research only; no production thresholds changed, no orders, no push.

Frozen Wave11 earliest-contract history yields one eligible 2-leg live ticket on its sole captured live night. It won, for an estimated fee-inclusive net return of 12.19% on $1. There are no eligible 3–4 leg historical tickets. Pregame list snapshots yield tickets on 0/4 captured nights; pregame pick logs on 0/5; post-start pick logs on 0/2. These denominators include ungraded captured nights and overlapping sources; they must not be pooled or interpreted as all-calendar availability. One win is insufficient to establish a hit rate or positive EV.

The W6 frozen 28-leg pool admits zero legs without confirmation, and 28 after explicitly synthetic starter/lineup flags. Unchanged ticket gates reproduce 364, 3,012, and 15,453 valid combinations at sizes 2, 3, and 4. Best-ticket independent model hit estimates are 96.3251%, 93.1120%, and 88.3168%; fee-inclusive modeled EV per $1 is +5.6377%, +17.3724%, and +29.4510%. These are conditional model calculations with no synthetic outcomes, not measured returns.

The report includes same-game common-uniform dependence scenarios and arbitrary-dependence Fréchet bounds, retaining model marginals. Calibration uncertainty is outside those bounds. Selection uses probability/price before grades; missing grades remain ungraded. Explicit captured starter/lineup flags are required before scanner adaptation. Numeric-plus-role leg counts, count-only size upper bounds, full structural counts, and actual ticket availability remain separate.

See [TICKET_BACKTEST.md](TICKET_BACKTEST.md) and `research/cal89/w12_ticket_backtest.json` for night inventory, ticket identities, scenario EV and hashed inputs. Historical flags and prices cannot prove timely recorder confirmation, simultaneous quote availability or executable RFQs. The synthetic fixture reproduces W6's scanner stage, not its recorder integration.

Reproduce: `python3 -m research.cal89.ticket_backtest`.

Validation: `python3 -m pytest -q tests/test_cal89_ticket_backtest.py tests/test_nhl_confirm_to_tickets.py tests/test_hc_scanner.py` — **44 passed**. Coverage includes dependence/fee arithmetic, grade-blind selection, missing grades, input immutability, strict role flags, duplicate-player/game caps, cohort isolation and ungraded-night denominators.
