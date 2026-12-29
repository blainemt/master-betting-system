# Five additional feed blind spots, prospective only

1. Exchange sequence namespace and subscription reset epoch: detect false continuity across reconnects.
2. Cross-channel event timestamp granularity and clock skew: distinguish definite from indeterminate ordering.
3. Market price-grid changes and tick precision: verify that a proposed passive price is admissible at arrival.
4. Trade correction or reversal identity: avoid assigning execution to an invalidated print.
5. Queue volume uncertainty from hidden, priority, and unobserved arrivals: cannot infer a precise upper bound from an unsynchronized book.
6. Fee version and per-order rounding versus one-contract stress: preserve cost attribution.
7. Retroactive tip-time and venue halt changes: use information actually available at placement.
