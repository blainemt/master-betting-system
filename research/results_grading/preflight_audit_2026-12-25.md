# Pre-Flight Audit — 2026-12-25

Updated: Dec 25, 2026 ~5:15 PM PT (Results & Grading evening check, read-only Kalshi API).

## Sources checked
- `research/preflight/REJECT_LOG.jsonl`: **0** entries dated `2026-12-25` (latest line is `2026-12-23`).
- `research/preflight/2026-12-25_*.md`: **0** files found.
- Settled tickets graded so far: **14** (11 afternoon MIA@BOS tickets + 3 evening PHI@LAL / BUF@DEN tickets).

## Counts (Dec 25 settled slate so far)
- **Skipped Pre-Flight:** **14 / 14** settled tickets
  - Afternoon (11): `D25C_MAX` (DUEBTRMRD), `D25A_250` (ZWLFN64HD), `D25A_100` (JIFA7GHSS), `D25A_500` (RFVIQ4NPA), `D25_250` (DZJ4H3ULJ), `D25B_100` (I4OLZJKMQ), `D25B_50` (I42VGDYIK), `D25_1000` (GW2IWJQJC), `D25_500` (KYMZRXOTW), `D25_100` (NHEMDSHDI), `D25_50` (X4NDKKZB4)
  - Evening (3): `D25W3L_500` (AWLJOLPQK), `D25W3_1000` (STEJPPM3N), `blaine_manual_20261225_34LI2IMEF` (34LI2IMEF)
- **False rejects** (rejected/swapped out by Pre-Flight, then hit): **0** (nothing checked)
- **False passes** (passed Pre-Flight, then missed): **0** (nothing checked)
- **UNVERIFIED checks:** **0** (nothing checked)

## Missed legs (all unchecked by Pre-Flight)
### Afternoon (11 MIA@BOS tickets — 5 distinct missed legs, finalized on Kalshi)
- Giannis Antetokounmpo 8+ rebounds YES Protected (final 7) — 10 tickets
- Klay Thompson 2+ threes YES Protected (final 0) — 3 tickets
- Klay Thompson 10+ PRA YES Protected (final 6) — 3 tickets
- Davion Mitchell 4+ assists YES Protected (final 2) — 3 tickets
- Paul George 10+ points YES Protected (final 6) — 1 ticket

### Evening (3 newly settled tickets — 5 distinct missed legs, finalized on Kalshi)
- `D25W3L_500` (AWLJOLPQK): Jaylen Brown 4+ rebounds YES (final 3, live ask 0.93 `live_market_price`)
- `D25W3L_500` (AWLJOLPQK): Ziaire Williams 5+ points YES (final 4, live ask 0.88 `live_market_price`)
- `D25W3_1000` (STEJPPM3N): Josh Allen 30+ rushing yards YES (final 25, live ask 0.84 `live_market_price`, live_note at placement showed 26)
- `blaine_manual` (34LI2IMEF): Jaylen Brown 25+ PRA YES Protected (final 18)
- `blaine_manual` (34LI2IMEF): James Cook III 60+ rushing yards YES Protected (final 56)

## Notes
- `D25W3L_500` and `D25W3_1000` were live-mix overrides (`blaine_request_id: t2897u`) carrying live legs priced with `model_source: "live_market_price"` (`model_p == p_cal == side_ask`, zero independent edge). CoS-086 Guardrail 2 subsequently blocked zero-model live legs (commit `c48405079`).
- Still unfinalized legs remain on all 14 settled tickets (update this file as late games finalize).
