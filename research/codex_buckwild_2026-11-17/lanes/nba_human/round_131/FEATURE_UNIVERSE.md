# Five additional input-integrity blind spots

1. Canonicalizing a vendor abbreviation only on game IDs but not player-history keys can silently split a franchise history.
2. A clean individual game following a team-code alias can still inherit false gaps from the pre-normalized history.
3. A vendor team alias reused by another franchise or historical period could merge unrelated histories.
4. Rotation share can shift when clock seconds are truncated differently across seasons, creating apparent coach changes.
5. Improving retention by resolving one alias can change the training distribution as well as validation, so the new gain is not attributable to retained games alone.
6. A normalized source pair may agree because one vendor copied the other; agreement is not independent schedule authentication.
