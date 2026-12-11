# Architecture

```
zork_mtl_source/ --(phork.ingest.world, build time)--> src/phork/data/world.json
                                                              |
                                                    phork.model.load_world
                                                              v
 input --> engine.parser --> Command --> Game.execute (RDCOM)
                                            |  resolve nouns (visible, lit)
                                            |  VERBS[verb]          (engine/verbs.py)
                                            |    -> OBJECT_ACTIONS  (actions/*.py)
                                            |  ROOM_ACTIONS[room]   (after a verb wins)
                                            |  DAEMONS              (every turn)
                                            v
                                          text
```

## Data

`world.json` holds everything the engine needs from the source:

- **rooms**: name, description (empty when a room action prints it), exits, flags, global bits, value.
  Exits are `room`, `blocked` (message), `conditional` (global flag and/or action) or `door` (door object must be open), keyed by canonical direction (`OUT` and `LEAVE` are `EXIT`).
- **objects**: ids are the source's five-letter ids; names, adjectives, flags, action routine name, properties (`ODESC1`, `OSIZE`, `OFVAL`, `OLINT`, ...). Property values that are code or unresolved globals stay symbolic (`{"ref": ...}`, `{"call": ...}`).
- **contents**: ordered initial contents per holder (`R:<room>`, `O:<object>`). Doors between two rooms appear in both.
- **globals**: initial value of every flag that guards an exit.
- **strings**: named message constants and lists (`YUKS`, `DUMMY`, `KITCH-DESC`, ...).
- **vocabulary**: verbs and synonyms, directions, prepositions, buzz words.

Facts about the extraction: 196 rooms, 253 objects (214 local, 39 global; `WINDO` is defined twice and the later definition wins, as in MDL). 23 objects have no static location (the thief, the boat, the gnome, ...) and are placed by game code. The computed maximum score is 616.

## Engine

- **State** (`model.py`): location, ordered contents per holder, per-object flags (`OPENBIT`, `ONBIT`, `TOUCHBIT`, ...), global flags, seen rooms, claimed score, moves, score. Only `State` is saved.
- **Parser** (`engine/parser.py`): vocabulary from the source, words compared on five letters. Syntax is the common `VERB [PREP] NOUN [PREP NOUN]` plus a small rewrite table; the source syntax tables are not ingested yet.
- **Verbs** (`engine/verbs.py`) and **descriptions** (`engine/describe.py`) port the routines in `rooms.mud` (`WALK`, `TAKE`, `DROPPER`, `OPENER`, `ROOM-INFO`, `LONG-DESC-OBJ`, `PRINT-CONT`, `INVENT`, ...) and `act1.mud` (`READER`, ...).
- **Actions** (`actions/`) port the per-object and per-room routines (`WINDOW-FUNCTION`, `LIVING-ROOM`, `TRAP-DOOR`, `RUG`, ...). Their verbs are the source's verb ids (`OPEN`, `LKUND`, `GO-IN`, ...).
- **MissingAction**: anything whose routine is not ported (an object action, an exit action, a verb, walking in the dark) raises it instead of approximating.

## Tests

- `tests/transcripts/*.txt`: `> command` followed by the exact expected output; the text before the first command is what the game prints on start. Expected text is derived from the MDL source by reading the routines, not copied from engine output.
- `tests/test_provenance.py`: message literals in ported code must occur in the source.
- `tests/test_ingest*.py`: extraction, and that the committed `world.json` equals a fresh assembly.

## Known gaps and assumptions

- Long strings are printed verbatim, newlines included (I read `TELL` in `tell.mud` and found no wrapping, but it is assembly and I did not trace all of it).
- `LOAD-MAX` is 100; the strength term in `TAKE` is under one point and ignored.
- Walking in the dark (grues), the lamp's burn clock (`LNTIN`), brief/verbose modes, actors in room descriptions, and the "What do you want to ...?" prompts are not ported.
- The verb table beyond the ported verbs exists as vocabulary only.

## Next steps

1. Clocks and daemons (`CEVENT`, `CLOCK-INT`, `CLOCK-DEMON`), then `LANTERN`, `LIGHT-INT` and lamp on/off; then darkness and the cellar (`CELLAR`, trap door crashing shut).
2. Ingest the syntax tables (`ADD-ACTION` bodies) so the parser stops being hand-shaped.
3. More regions, each with a transcript: forest and clearing, cellar and troll, maze.
4. Actors (thief, troll, cyclops) on shared daemon and combat code.
