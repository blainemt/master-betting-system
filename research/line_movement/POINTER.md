# Moved: Line Movement Watcher merged into Kalshi Market Scout (Dec 9 2026)
Copies of these files live in research/market_scout/from_line_movement_watcher/.
Originals stay here (nothing moved or deleted). Caches (*/cache/) are rebuildable and were not copied.
LIVE: the shadow logger still runs FROM THIS FOLDER and writes shadow_logger/shadow_quotes.db here (WAL; read with mode=ro).
Do not relocate it mid-run; control it with: cd research/line_movement/shadow_logger && python3 shadow_logger.py status|start|stop
Owner from Dec 9 2026: Kalshi Market Scout.
