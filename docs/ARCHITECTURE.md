# Architecture

```
zork_mtl_source/ --(phork.ingest.world, build time)--> src/phork/data/world.json
                                                              |
                                                    phork.model.load_world
                                                              v
 input --> engine.parser --> Command --> Game.execute (RDCOM)
                                            |  resolve nouns (visible, lit)
                                            |  player action        (the dead: DEAD-FUNCTION)
                                            |  VERBS[verb]          (engine/verbs.py)
                                            |    -> OBJECT_ACTIONS  (actions/*.py)
                                            |  ROOM_ACTIONS[room]   (after a verb wins)
                                            |  clock demon          (after a command that parsed)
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
- **clocks**: the `CEVENT` table from `dung.mud` (id, action routine, initial tick and flag, whether it dies with the player) and the order in which the objects' `OLINT` expressions register them with the demon. The events defined in `act4.mud` (end game) are not ingested yet.
- **room_order**: the source's `ROOMS` list (newest room first, where a room is created when first mentioned, exits before the room that names them). `JIGS-UP` walks it to scatter a dead player's treasures.
- **globals**: initial value of every flag that guards an exit.
- **strings**: named message constants and lists (`YUKS`, `DUMMY`, `KITCH-DESC`, ...).
- **vocabulary**: verbs and synonyms, directions, prepositions, buzz words.

Facts about the extraction: 196 rooms, 253 objects (214 local, 39 global; `WINDO` is defined twice and the later definition wins, as in MDL). 23 objects have no static location (the thief, the boat, the gnome, ...) and are placed by game code. The computed maximum score is 616.

## Engine

- **State** (`model.py`): location, ordered contents per holder, per-object flags (`OPENBIT`, `ONBIT`, `TOUCHBIT`, ...), global flags, seen rooms, claimed score, moves, score, clock ticks and flags, the demon's registration order, and the burn stage of each light source (`OLINT`'s counter). Only `State` is saved.
- **Death** (`engine/death.py`, `actions/hades.py`): `jigs_up` ports `JIGS-UP`. The first two deaths cost 10 points, print the death text, put the player in the Entrance to Hades as a ghost (`player_action` = `DEAD-FUNCTION`, which sees every command before its verb and refuses nearly all of them; `pray` at the altar revives), move the lamp to the front of the inventory, scatter the inventory (the first nine items over `RANDOM-LIST`, treasures and the rest over `ROOMS`) and stop the clocks that die with the player. The third death prints the score and sets `Game.finished`.
- **Clocks** (`Game.clock_int`, `clock_enable`, `clock_disable`, `clock_demon`): after every command that parsed (`PARSE-WON`), the demon counts down each enabled event, newest registered first, and `perform`s its action with the verb `C-INT` when the tick reaches zero. `LIGHT-INT` and `LANTERN` (`actions/light.py`) are the first users.
- **Parser** (`engine/parser.py`): vocabulary from the source, words compared on five letters. Syntax is the common `VERB [PREP] NOUN [PREP NOUN]` plus a small rewrite table; the source syntax tables are not ingested yet.
- **Verbs** (`engine/verbs.py`) and **descriptions** (`engine/describe.py`) port the routines in `rooms.mud` (`WALK`, `TAKE`, `DROPPER`, `OPENER`, `ROOM-INFO`, `LONG-DESC-OBJ`, `PRINT-CONT`, `INVENT`, `SCORE`, ...) and `act1.mud` (`READER`, ...). The 15 ported verb routines (`look`, `examine`, `look at`, `read`, `take`, `drop`, `inventory`, `open`, `close`, `move`, `turn on`/`off`, `light`, walking and `score`) are all there is so far.
- **Actions** (`actions/`) port the per-object and per-room routines: `house.py` (`WINDOW-FUNCTION`, `LIVING-ROOM`, `TRAP-DOOR`, `RUG`, `CELLAR`, ...), `light.py` (`LANTERN`, `LIGHT-INT`) and `hades.py` (`DEAD-FUNCTION`, `LLD-ROOM`). Their verbs are the source's verb ids (`OPEN`, `LKUND`, `GO-IN`, ...).
- **MissingAction**: anything whose routine is not ported (an object action, an exit action, a verb, a clock action) raises it instead of approximating.

## Tests

- `tests/transcripts/*.txt`: `> command` followed by the exact expected output; the text before the first command is what the game prints on start. Expected text is derived from the MDL source by reading the routines, not copied from engine output.
- `tests/test_provenance.py`: message literals in ported code (arguments of `tell`, `open_close` and `jigs_up`, and the values of `*_MESSAGES` tables) must occur in the source.
- `tests/test_ingest*.py`: extraction, and that the committed `world.json` equals a fresh assembly.
- `tests/test_engine.py` and `tests/test_death.py`: behaviour that a transcript cannot pin down because it is random or long: lamp burn-down, clocks, walking in the dark (with a fixed random generator), death, the afterlife and the end of the game.

## Known gaps and assumptions

- Long strings are printed verbatim, newlines included (I read `TELL` in `tell.mud` and found no wrapping, but it is assembly and I did not trace all of it).
- `LOAD-MAX` is 100; the strength term in `TAKE` is under one point and ignored.
- Walking in the dark is ported (`WALK`: blocked with a 25% chance, 50% once the mirror is broken, otherwise the grue eats you). `JIGS-UP` does not handle actors dying, the end game, or a lamp lying in the Chinese puzzle room (`MissingAction`). `RECORD` (the death log), `QUIT`/`RESTART` (they ask yes or no), the bug-report verbs and the exorcism in `LLD-ROOM` are not ported; `GWIM-DISABLE` has nothing to disable until the parser guesses objects. The candles' and the match's clocks, `WAIT`, and the other demons (fighting, the thief) are not ported either.
- Initial clock registration only covers what `OLINT` registers (fuse, candles, lamp); other game code that calls `CLOCK-INT` at start-up is not traced, and neither is any effect it has on the order in which events fire.
- Brief/verbose modes, actors in room descriptions, and the "What do you want to ...?" prompts are not ported.
- The verb table beyond the ported verbs exists as vocabulary only.

## Next steps

1. Forest and clearing (`FOREST-ROOM`, the song bird clock), which is also where the revived player arrives; `WAIT`, the candles and the match on the same clock code.
2. Ingest the syntax tables (`ADD-ACTION` bodies) so the parser stops being hand-shaped.
3. More regions, each with a transcript: cellar and troll, maze.
4. Actors (thief, troll, cyclops) on shared daemon and combat code.
