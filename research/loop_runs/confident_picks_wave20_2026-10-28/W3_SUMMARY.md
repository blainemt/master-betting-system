# Wave20 W3 — RotoWire tonight fixture

Read and honored CLARIFICATION_MODEL_PCT.md. No model, admission, pricing, or NBA rules changed. No orders placed.

Fetched https://www.rotowire.com/hockey/nhl-lineups.php exclusively through recorder.http.Client at 2026-10-28T21:50:05.039151+00:00 (14:50 PT). Client checked robots.txt and allowed the URL; two requests total, with the existing spacing and user agent. Saved the unmodified 380,544-byte HTML under tests/fixtures/nhl_lines/rotowire_2026-10-28.html and provenance/SHA-256 in the adjacent JSON receipt.

The live receipt contains seven goalie Confirmed labels and one Expected label, with no explicit skater confirmation. Offline replay through Sources.nhl_published_lines into an in-memory recorder database matched all four tonight games (including NJ/NJD normalization): 80 projected skaters, confirmed_in=0. Tests use the actual neartip counts function and confirm raw receipt persistence and duplicate suppression.

A clearly synthetic positive control adds Confirmed Lines only to Washington's list: confirmed_in=10, projected=70; only the named Washington skaters in that game are confirmed. The original fixture remains unchanged. Existing parser behavior passes both cases; no production parser change was needed. Tests make no network requests or production database writes.

Validation: python3 -m pytest -q tests/test_recorder_nhl_lines.py tests/test_recorder.py tests/test_recorder_confirmed_lineup.py — 77 passed, 1 skipped (existing opt-in live test).

DONE.
