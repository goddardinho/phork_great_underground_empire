# Architecture

```
zork_mtl_source/ --(phork.ingest, build time)--> src/phork/data/*.json
                                                        |
                                              phork.model.load_world
                                                        v
 input --> engine.parser --> Command --> engine.registry.VERBS --> text
                                              |        ^
                                              v        |
                                        State (mutable) + DAEMONS (per turn)
```

- **World** (`model.py`): frozen rooms/objects from JSON. **State**: location, object locations, flags, moves, score. Only `State` is saved.
- **Parser** (`engine/parser.py`): table-driven; will be generated from the source syntax definitions.
- **Registries** (`engine/registry.py`): `@verb("name")` handlers and `@daemon` per-turn hooks. Room and object actions (RACTION/OACTION equivalents) will register the same way.
- **Oracle** (`tests/transcripts/`): `> command` + expected output. A transcript `foo.txt` runs against `tests/fixtures/foo.json`.

## Next steps

1. ~~Parse ROOM definitions~~ — done: `python -m phork.ingest.rooms` writes `src/phork/data/rooms.json` (196 rooms; exit kinds `room`, `blocked`, `conditional`, `door`). The engine does not consume it yet.
2. Parse OBJECT definitions (flags, synonyms, initial locations) and resolve the `objects` ids that rooms reference.
3. Assemble `data/world.json`, extend `model.Room` to carry the richer exits, and write the first real walkthrough transcript (above ground → cellar).
4. Parse the syntax table, then add room/object action hooks and the daemon-driven actors (thief, troll, cyclops).
