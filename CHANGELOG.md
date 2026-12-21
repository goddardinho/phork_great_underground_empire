# Changelog

## 2.0.0 (2026-12-21)

Phork 2.0.0 is a rewrite, not an upgrade of 1.x. The engine is data-driven: rooms, objects, vocabulary, clocks and fight tables are ingested from the original MIT MDL source in `zork_mtl_source/` into one committed `world.json`, and the routines behind them are ported one at a time under their source names. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/adr/0001-restart-data-driven-engine.md](docs/adr/0001-restart-data-driven-engine.md).

### What is in it

- The whole game of the mainframe Zork (*Dungeon*), from West of House to the Treasury of Zork: 616 points, the thief, the cyclops and the troll, the dam and the river, the balloon, the bank, the carousel, the robot and cage, the tea room, the palantirs, the Chinese puzzle, Hades, and the end game (the herald, the crypt, the mirror box, the Inquisitor, the dungeon master and the cells) with its own 100 points.
- The source's own parser, driven by the ingested syntax tables, and the foundations the verbs sit on: yes/no questions, save, restore and script, vehicles, actors (`tell`) and fighting.
- `tests/walkthrough.txt`, replayed by `tests/test_full_game.py`: a complete game with all 616 points and no deaths, then the end game, played through the front door with nothing set behind the engine's back.
- Golden transcripts, provenance checks (message text in ported code must occur in the source) and a check that the committed `world.json` equals a fresh ingest.

- Files the game reads from its directory (help files, saves) are printed without control characters, a damaged save or an unreadable file fails with "Restore failed." or "File not found." instead of crashing, and the CI workflow has read-only permissions.

### Known gaps

- `help`, `info` and `doc` print the host files `MADADV HELP`, `MADADV INFO` and `MADADV DOC`, as the source does, and say "File not found." when they are missing. Those files were never part of the source, so put your own copies in the game's working directory. Shipped help text is tracked in #53.
- `RECORD` (the score log) and the list of users `WINNERS` are not ported.
- The three questions of the end game's Master depend on the player's name, as in the source; the engine draws them with Python's random generator, not the source's.

### Compatibility

- Save files from 1.x do not load, and 2.0.0 save files carry their own version number.
- The 1.x implementation is preserved at tag `v1.5.3-final` (branch `archive/v1.5.3`); the first rewrite attempt is on `backup/pre-rewrite`. See [docs/LESSONS_LEARNED.md](docs/LESSONS_LEARNED.md) for why the project restarted.
- The oracle is the MDL source only. Behaviour, text and scoring are not checked against Infocom's Zork I-III.
