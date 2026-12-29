# NBA points settlement rule audit

At 18:29 PT Nov 30, the public
[KXNBAPTS series metadata](https://api.elections.kalshi.com/trade-api/v2/series/KXNBAPTS)
identified NBA Player Points and linked the
[NBAPLAYERSTAT certification](https://assets.kalshi.com/regulatory/product-certifications/NBAPLAYERSTAT.pdf).
Its locally retained [PDF](series_certification.pdf) and extracted
[text](series_certification.txt) contain the rule. The
[published contract terms](https://assets.kalshi.com/contract_terms/NBAPLAYERSTAT.pdf)
are independently accessible. This establishes current published series
terms, not the rule version used for historical games or any individual
contract's terms.

For the named standard rule, a player who never enters, whether active on
the bench or ruled out, settles at the exchange-determined last fair price;
that is not necessarily the purchase price. Once the player enters, the
contract settles on credited stats even after injury or benching. The rule
defines entry by official recognition and explicitly gives a no-clock-time
entry example. Therefore positive recorded minutes are an insufficient
definition of action. The precise fair-price outcome cannot be reconstructed
from the rule text alone.

The separate [covered contract terms](https://assets.kalshi.com/contract_terms/NBAENTITYSTATCOVERED.pdf)
have a first-half-only exception under the stated conditions, so standard and
covered markets must not be collapsed. For a combo, Kalshi's
[help page](https://help.kalshi.com/en/articles/13823820-combos) says the
component values multiply, including a scalar component; it is not
automatically a full ticket refund. Specific contract terms govern.

No priced contract or game outcome was inspected to establish the rule. The
rules search returned current-season event-title snippets, but no game
settlement or quote was used; no sealed dataset was opened for this audit.
The public rule is contemporaneous, not proof of historical settlement.
