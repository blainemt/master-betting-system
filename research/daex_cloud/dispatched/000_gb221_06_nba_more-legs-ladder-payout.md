# GB-221 widening research 6: more-legs-ladder-payout (NBA)

Using historical NBA legs priced 0.85-0.95 with hit rate >= 85%, simulate tickets that keep adding qualifying legs until posted multiple reaches ~523x (filled 250x) and ~1094x (filled 500x), respecting one line per player-stat. Report legs needed, posted multiple, realized all-hit rate and per-leg hit rate versus shorter tickets.

Focus: NBA. Analyze only NBA. If that sport is absent, stop and report the missing data.
Always default to widening: prefer model fixes that raise accuracy while keeping the leg pool wide over vetoes that shrink it.
Predeclare variants and record every tested variant in variant_ledger.csv. Research only; do not change live code.

max_date <= 2026-12-26. Research only.
