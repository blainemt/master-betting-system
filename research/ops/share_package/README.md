# Algo Pass Off share package

A shareable, sanitized copy of the project for another person (and their AI assistant).
Blaine shares the Drive folder himself; nothing here shares anything.

## Build locally (read-only, no network, no Drive)
    bash research/ops/share_package.sh            # full build (about 1 minute)
    bash research/ops/share_package.sh --skip-snapshot   # doc + picks only, reuses last snapshot info
Options: `--out DIR` (default `/workspace/share_package`, or `SHARE_OUT`), `--split-mb 90`, `--history-days 14`.
Exit code 2 = the secret scan found something: **do not upload**; read `OUT/secret_scan.txt`.

Outputs in OUT:
- `START_HERE.md` - briefing, rendered from `START_HERE.template.md` (edit the template, not the output).
- `snapshot/master-betting-code_<date>.tar.zst` (+ `.partNN` if over `--split-mb`), `SHA256SUMS.txt`, `MANIFEST.txt`,
  `EXCLUDED.txt` (private: names of files left out, do NOT upload).
- `secret_scan.txt` - post-staging rg scan; must say `HITS: 0`.
- `picks/sheet_payload.json` (one key per sheet tab: rows to write), `picks/*.csv`, `picks/history_full.csv`.
- `state.json` - status line + live lines (this run and previous run), snapshot info, hashes.

What the snapshot keeps and drops: git-tracked + untracked-not-ignored text/code files only (py, md, sh, sql,
html/css/js, yaml, small json/csv); never `data/`, `.git`, logs, DBs, pickles/parquet, `*.box-store-snap-*`,
browser/cookie/token/key/credential/env files, real-bet folders (ledgers, receipts, live_snipe, bankroll_scaling,
postmortems, daily_grading_*, codex_scale_plan, paper_trial). Any file whose content matches a secret pattern
(PEM/private keys, api_key=, Authorization, KALSHI_*KEY*, KALSHI-ACCESS, sk-/ghp_/xox/AKIA/AIza tokens, Bearer,
password/secret literals, cookies) is excluded whole. Docs/data with account details (balances, real bets,
order ids, emails, phone numbers) are line-redacted (md/txt) or excluded (json/csv). A public-market sample
(`sample_data/legs_nfl.json`) is added. DBs are opened with `mode=ro`.

## Nightly refresh routine (Drive connector `user-Google-drive`; IDs in `drive_ids.json`)
1. `cd /workspace/master-betting && bash research/ops/share_package.sh` - stop if exit code is not 0 or
   `secret_scan.txt` is not `HITS: 0`.
2. Doc "Algo Pass Off - START HERE" (`start_here_doc.id`), in place:
   - If `state.json` `template_sha256` != `previous_template_sha256` (template edited), tell the parent/Blaine: the
     body changed and needs a manual rewrite of the changed section (doc link must not change; never recreate).
   - Otherwise update only the dynamic lines: for the status line and each entry of `state.json.live_lines`
     (strip the leading "- "), `docs_find_text` a stable prefix ("Last refreshed:", "Graded model picks",
     "Today tab:", "nfl NO ask 0.15-0.60", "nfl receptions NO", "nfl NO 0.15-0.60 start>=", "Code snapshot:"),
     take the match's `paragraph_text`, and `docs_replace_text` it with the new line.
3. `START_HERE.md` (`start_here_md.id`): `update_file_content` with `$file:/workspace/share_package/START_HERE.md`.
4. Sheet (`picks_sheet.id`): for each tab in `picks/sheet_payload.json`: `sheets_clear_range` (A1:Z2000) then
   `sheets_write_range` at A1 with that tab's rows (each tab is kept under 10,000 cells; History is the newest
   60 rows of the last 3 days).
5. `Daily Picks - full history.csv` (`history_csv.id`): `update_file_content` with `$file:.../picks/history_full.csv`.
6. Snapshot: `UploadFile` each file in `snapshot/` matching `master-betting-code_*.tar.zst*` to folder `folder.id`
   (Drive has no in-place binary update, so this makes a new file each night; the folder link stays the same).
   Then `trash_file` the previous `snapshot_current.id` (only that bot-created file) and write the new id into
   `drive_ids.json`. `update_file_content` SHA256SUMS.txt and MANIFEST.txt by id. Never upload `EXCLUDED.txt`.
7. Never call `share_file`. Never touch the private backup folders.
