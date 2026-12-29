# Phork

A data-driven Python engine for the original MIT mainframe Zork (the full *Dungeon*, from which Infocom's Zork I, II and III were later cut). Rooms, objects and vocabulary are ingested from the original MIT MDL source (`zork_mtl_source/`) into one committed JSON file; the engine runs on that data, and behaviour is checked against golden transcripts.

> **Status:** v2.0.0 (see [CHANGELOG.md](CHANGELOG.md)). The whole of the source is ported, from West of House to the treasury of the end game: the house, the cellar, the dam, Hades, the thief and the cyclops, the balloon, the carousel, the robot and cage, the bank, the tea room, the palantir, the Chinese puzzle and the end game (the herald, the crypt, the mirror box, the Inquisitor, the dungeon master and the cells). The parser is the source's own (`parser.mud`, driven by the ingested syntax tables), and so are the foundations the verbs sit on (yes/no questions, save, restore and script, vehicles, fighting). 128 of the 136 verb ids have a routine; the other eight are internal. What is not ported is listed under "Next steps" in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): `RECORD` (the score log) and `WINNERS`. `help`, `info` and `doc` behave as in the source, which printed the host files `MADADV HELP`, `MADADV INFO` and `MADADV DOC` and said "File not found." when they were missing; those files were never part of the source, so put your own copies in the game's working directory if you want them (shipped help text is tracked in #53). The legacy implementation is preserved at tag `v1.5.3-final` (branch `archive/v1.5.3`); the first rewrite is on `backup/pre-rewrite`. See [docs/LESSONS_LEARNED.md](docs/LESSONS_LEARNED.md) for why we restarted.

## Which Zork is this?

Phork recreates the **original mainframe Zork** (also called *Dungeon*), written at MIT in MDL in the late 1970s, not the Infocom games *Zork I*, *II* or *III*. Infocom later split this one large game into the trilogy, so the source in `zork_mtl_source/` (the `historicalsource/zork` repository) contains the whole Great Underground Empire: the Zork I areas (house, forest, cellar, dam, Hades, coal mine, balloon, thief and cyclops) and, as far as we can tell, the material that became Zork II and III (the carousel, the robot and cage, the Bank of Zork, the Gnome of Zurich, the tea room, the dungeon master and the end game). Its own README says it "may be notably different than the original source as it appeared in the mainframe version" and that it "should be considered canonical, but not necessarily the exact source code arrangement for production". It is MDL, although that README calls it ZIL.

So the oracle for this project is that source, and nothing else. Do not check behaviour, text or scoring against the Infocom Zork I-III releases or their walkthroughs: rooms, objects, messages and puzzles can differ from them, and many things in this game (the brick, the robot, the gnomes, the bank) are not in Zork I at all.

## Quick start

```bash
make setup    # venv + dev dependencies
make check    # ruff, mypy, pytest
make run      # play (saves and scripts go to the current directory; see --files)
```

Anything that is not ported yet fails loudly (`[not ported yet: ...]`) rather than guessing.

## Layout

| Path | Purpose |
| --- | --- |
| `src/phork/model.py` | Immutable `World` data and serialisable `State` |
| `src/phork/engine/` | Parser, game loop, descriptions (ROOM-INFO), verb routines, death and score, session, melee, registries |
| `src/phork/actions/` | Hand-ported object and room action routines (`house.py`, `light.py`, `hades.py`) |
| `src/phork/ingest/` | Build-time MDL → JSON: `mdl.py` reader, `rooms.py`, `objects.py`, `clocks.py`, `vocabulary.py`, `world.py` (assembler) |
| `src/phork/data/world.json` | Generated and committed; regenerate with `python -m phork.ingest.world` |
| `tests/transcripts/` | Golden transcripts: the oracle for behaviour |
| `tests/walkthrough.txt` | The whole game from West of House to the Treasury of Zork (616 points, then the end game), replayed by `tests/test_full_game.py` |
| `docs/` | Architecture, ADRs, lessons learned |

## Maps

Maps of the dungeon are drawn from the game's own data: [the White House and the Forest](docs/maps/white-house.svg), [the Cellar and the Troll Room](docs/maps/cellar.svg), [the Round Room and the Chasm](docs/maps/round-room.svg), [the Mirror Rooms and the Cold Passage](docs/maps/mirror-rooms.svg), [the Reservoir](docs/maps/reservoir.svg), [the Dam and the Loud Room](docs/maps/dam.svg), [the Frigid River and the Rainbow](docs/maps/river.svg), [the Maze](docs/maps/maze.svg), [the Mine Entrance and the Gas Room](docs/maps/mine-entrance.svg), [the Coal Mine and the Lower Shaft](docs/maps/coal-mine.svg), [the Volcano and the Glacier](docs/maps/volcano.svg), [the Dome, the Temple and Hades](docs/maps/dome-temple-hades.svg), [the Bank of Zork](docs/maps/bank.svg), [the Tea Room, the Well and the Riddle Room](docs/maps/tea-room.svg), [the Treasure Room and the Chinese Puzzle](docs/maps/treasure-room.svg), [the Slide](docs/maps/slide.svg), [the Hall of Mirrors](docs/maps/mirror-hall.svg) and [the End Game](docs/maps/end-game.svg), which together hold every room (see [#58](https://github.com/goddardinho/phork_great_underground_empire/issues/58)). Regenerate them with `python -m phork.mapgen`.

## Principles

1. Content comes from the source data, never hand-coded in the engine.
2. Code is ported one source routine at a time and keeps the routine's name (`room_info`, `take`, `open_close`, ...).
3. Behaviour is registered (verbs, object and room actions, daemons), not branched inside a central class.
4. Message text in ported code must occur in the source (`tests/test_provenance.py`).
5. Mutable state lives only in `State`, so save/load is trivial.

## Licence and credits

MIT for the code, tests and documentation written for this repo (see `LICENSE`). That licence does **not** cover the game itself.

Zork was written at the MIT Laboratory for Computer Science by Tim Anderson, Marc Blank, Bruce Daniels and Dave Lebling, and its source is marked "(c) Copyright 1978,1979 Massachusetts Institute of Technology. All rights reserved." The original source in `zork_mtl_source/` (the `historicalsource/zork` repository, which states no licence), and everything in this repo that is taken from it (`src/phork/data/world.json`, the text in `tests/transcripts/`, the message literals in the ported code), remains the property of its rights holders and is included for preservation and study. See [NOTICE](NOTICE). If you are a rights holder and want something changed or removed, please open an issue.
