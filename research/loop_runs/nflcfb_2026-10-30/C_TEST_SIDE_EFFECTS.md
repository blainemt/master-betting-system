# Required full-suite side effects

The user-required full suites passed. Tests exercise the app/top_lists handlers, which write `data/iteration/list_model_calibration.json` and `.md` using temporary test DB contents but the real report destination on some handler calls. The initial inspection saw zero legs; the tracked HEAD report has one leg, and later working reports changed during concurrent runs. These are not valid current pooled NBA/NHL live ECE references.

No manual edit or restoration of these shared reports was made: other workers also update them, so restoring a guessed pre-run state could overwrite their work. Both observed report paths are included in C_FILES_CHANGED.txt as required-test side effects, distinct from the two authorized append-only ledger writes. No shared Python source was changed. Frozen list files, persistent list snapshot rows and real bet files were not targeted by this wave.
