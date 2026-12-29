# Pre-placement beats-ask-plus-fee check

Standalone helper for Bet Placer placement scripts. Import
`research.live_snipe.preplacement_check` and call `check_ticket` on a
ticket's legs **before** sending or accepting an RFQ. This module is not
wired into the live scanner, the auto-placer, the 90/90 standing bar, or
its registry. It does not place, cancel, or accept orders.

## Rule

Refuse the ticket if any leg has

    calibrated p < fill ask + taker fee

A missing or unusable p or ask also refuses the ticket. `raw_p` is never
used as the calibrated probability.

The function also reports:

- **model joint**: product of the calibrated p values (only when every
  leg has a usable p)
- **fill price**: the caller-supplied ticket fill price, compared in
  `notes` to the model joint when both are present
- **expected misses**: `sum(1 - p)` over those same legs

`assert_allowed(result)` raises `PreplacementRefusal` when the decision
is refuse, so a placement script can treat the check as a required step
and write the result (including `failing_legs`) to its ledger.

## Fee formula

Exact general taker fee from the July 7, 2026 schedule:

    fee = ceil_to_centicent(C * P + 0.07 * C * P * (1 - P)) - C * P

`ceil_to_centicent` rounds the total debit up to 0.0001. The per-leg
gate defaults to `C=1` so ask and fee share units (dollars per
contract). That is not the combo-level fee charged on an RFQ fill; the
repo's older one-contract cent-ceiling helper is the wrong tool for
combo RFQs. A leg may supply its own per-contract `fee` instead.

## Fields the gate reads

- **p**: first present of `calibrated_p`, `cal_p`, `model_p`, `p`
- **ask**: first present of `fill_ask`, `market_ask`, `ask`, `ask_now`,
  `live_ask`, `price`
- **side**: recorded on the verdict; p must already be the probability
  of the selected side

## Receipt fields for future Bet Placer tickets

Do not rewrite historical receipts. For new fills, pass the checked legs
through `placement_receipt_leg` / `placement_receipt_legs`. Each record
logs the exact p and ask the gate used at placement:

| field | meaning |
| --- | --- |
| `p` | calibrated p the gate used |
| `ask` | fill ask the gate used |
| `fee` | per-contract taker fee used in the comparison |
| `ask_plus_fee` | `ask + fee` |
| `p_beats_ask_plus_fee` | true only when that leg passed the rule |
| `p_field` / `ask_field` | source field names |
| `model_p` / `market_ask` | aliases equal to `p` / `ask`, for compatibility with older receipts |

## raw_p versus p (Nov 22 T2)

On `data/real_bets/kalshi_nov22_T2_22leg_legs.json`, mean `raw_p` is
about 0.017 and mean `p` is about 0.778. `raw_p` is a probability, not
an edge, and it is not a broken copy of `p`.

In `research/live_snipe/nov22_nfl/score.py`, for a player-prop market:

- `raw_p` is the uncalibrated P(YES / the player exceeds the line) from
  the production PMF: `1 - sum(pmf[:floor(line)+1])`. T2's rungs are
  high NFL yardage lines, so this is a small tail.
- The scored YES `p` is a `cal_blend_v1` Platt map of that raw over:
  `calibrate(raw, platt['over|{sport}'])`.

In `research/live_snipe/nov22_nfl/pool13.py`, every T2 leg is built on
the NO side as

    p = min(1 - raw_p, 1 - scored_yes_p)

and `raw_p` is left on the YES/OVER scale. The over-side Platt slope is
much less than 1, so a tiny raw over is lifted (on T2, about 0.019 to
about 0.23) and `1 - calibrated_over` (about 0.77) sits well below
`1 - raw_p` (about 0.98). The `min()` therefore stores
`1 - calibrated_over` as `p`. That is the source of the gap.

Uncertainty:

- `data/iteration/cal_blend_v1.json` has been refit since Nov 22, so
  today's `over|nfl` coefficients do not reproduce the stored T2 `p`
  exactly. The pool13 formula plus the leftover YES-side `edge` field
  on the T2 leg file (`edge = scored_yes_p - yes_ask`) are enough to
  identify stored `p` as `1 - scored_yes_p`.
- This account is for the nov22_nfl score/pool path that wrote T2.
  Other scorers may write `raw_p` differently (in the same `score.py`,
  game-line rows store `raw['win']` as uncalibrated P(YES) for that
  game-line selection). Do not treat `raw_p` as the calibrated
  probability of the bet side.

## Unit test

`tests/test_preplacement_check.py` feeds
`data/real_bets/kalshi_nov22_T2_22leg_legs.json` and expects refusal,
and has a synthetic passing ticket where every leg has `p >= ask + fee`.

## Placer gate with a 1¢ margin (`scripts/placer_gate.py`)

The pre-placement check above refuses a leg when `p < ask + fee`. Placement
scripts should also import `scripts.placer_gate` and call
`assert_placeable` / `check_placeable` before an RFQ. That module is
stricter in three ways, and is still not wired into the live scanner, the
auto-placer, the 90/90 standing bar, or its registry:

- refuse if calibrated p < fill ask + exact fee + 0.01 (one cent)
- refuse any leg with no model p (no market fallback; `raw_p` is not p)
- if the ticket is labeled safe, refuse more than two legs from the same game

Every rejected leg is appended to
`research/bankroll_scaling/placer_refusals.jsonl`. Existing placer scripts
were not edited in the change that added this module; new or future placers
should import it:

```python
from scripts.placer_gate import assert_placeable

assert_placeable(
    legs,
    ticket_id="T2",
    ticket_name="nov22 NFL T2",
    placer="nov22_nfl/pick22.py",
    safe=False,
)
```

`tests/test_placer_gate.py` feeds `research/live_snipe/nov22_nfl/legs_T2.json`
and expects refusal, and writes refusals to a temp ledger path.

## Committed Kalshi helper (`research/live_snipe/kq.py`)

The Kalshi request/signing helper used by the live_snipe placers lived only
at `/tmp/kq.py` (1,729 bytes). It reads `KALSHI_PRIVATE_KEY` and
`KALSHI_API_KEY_ID` from the environment; it has no embedded secret. A
byte-identical copy is now committed at `research/live_snipe/kq.py` (same
bytes as `nov20_50x/kq.py` and `nov21_50x/kq.py`).

The 39 existing scripts that do `sys.path.insert(0, '/tmp'); import kq`
were not rewritten. After a box replacement, restore the helper with either:

```bash
cp /workspace/master-betting/research/live_snipe/kq.py /tmp/kq.py
```

or, in new code, import the committed copy (lazy, because the helper loads
the env keys on import):

```python
from scripts.placer_gate import load_kq
kq = load_kq()  # research.live_snipe.kq, not /tmp/kq.py
```

Do not put a key in the repo copy, and do not print the env values.

## Shared combo entry point (`scripts/place_combo.py`)

Every **new** placer should call `scripts.place_combo.place_combo` rather
than talking to the Kalshi RFQ endpoints itself. The flow is: create an
RFQ, fetch quotes, run the per-leg `placer_gate`, then the ticket-level
quote check, then accept only if every check passes.

Ticket-level rule: refuse unless `Π(cal_p) × contracts / all-in ≥ 1.05`,
with `cal_p` from `engine.alt_ladder.cal_prob` (not raw model p and not a
stored `model_joint`). The quote must also be under 90 seconds old, at
least 40% of the posted multiplier (strict), have all-in (contracts ×
price + exact taker fee) stay ≥ $1.00 if the yes price improves by 5
ticks, and belong to an RFQ we created (never a foreign or leftover RFQ,
and never our own maker quote).

Default mode is `dry_run=True`: no Kalshi writes. Live placement requires
explicit `live=True` from the caller. Tests must inject a mock client;
the helper will not load `kq` under pytest. Existing per-night
`place*.py` scripts were not rewritten. `scripts/check_placers_use_gate.py`
scans new `place*.py` files under `research/live_snipe/` on or after
2026-11-30 (nov30_tonight and later) and exits nonzero if one does not
import `place_combo` or `placer_gate`. The already-shipped
`nov30_tonight/place.py` is grandfathered. This check is not hooked into
the live scanner.

