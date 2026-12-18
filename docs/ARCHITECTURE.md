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
- **vocabulary**: the parser's tables, replayed from `dung.mud` in file order because a later insertion replaces an earlier one: typed verbs and their synonyms (`verbs`), directions, `words` (prepositions, adjectives, buzz words and the verb ids that syntaxes name, with synonyms sharing one canonical id), object names, and the **syntax** of all 129 verbs (`ADD-ACTION`: for each syntax the verb id it selects, its `DRIVER`/`FLIP` flags, and for each of the two object slots the preposition, the flags an object needs, the flags used to guess one, and where to look: hands, room, reach, try to take, must hold).

Facts about the extraction: 196 rooms, 253 objects (214 local, 39 global; `WINDO` is defined twice and the later definition wins, as in MDL). 23 objects have no static location (the thief, the boat, the gnome, ...) and are placed by game code. The computed maximum score is 616.

## Engine

- **State** (`model.py`): the parser's memory (the orphan, what "it" means, the rest of a THEN command, the words for "again" and "oops"), the vehicle, location, ordered contents per holder, per-object flags (`OPENBIT`, `ONBIT`, `TOUCHBIT`, ...), global flags, seen rooms, claimed score, moves, score, clock ticks and flags, the demon's registration order, and the burn stage of each light source (`OLINT`'s counter). Only `State` is saved.
- **Death** (`engine/death.py`, `actions/hades.py`): `jigs_up` ports `JIGS-UP`. The first two deaths cost 10 points, print the death text, put the player in the Entrance to Hades as a ghost (`player_action` = `DEAD-FUNCTION`, which sees every command before its verb and refuses nearly all of them; `pray` at the altar revives), move the lamp to the front of the inventory, scatter the inventory (the first nine items over `RANDOM-LIST`, treasures and the rest over `ROOMS`) and stop the clocks that die with the player. The third death prints the score and sets `Game.finished`.
- **Clocks** (`Game.clock_int`, `clock_enable`, `clock_disable`, `clock_demon`): after every command that parsed (`PARSE-WON`), the demon counts down each enabled event, newest registered first, and `perform`s its action with the verb `C-INT` when the tick reaches zero. `LIGHT-INT` and `LANTERN` (`actions/light.py`) are the first users.
- **Parser** (`engine/parser.py`) ports `parser.mud`: `lex` (words, `,` as AND, `.` as THEN), `Parser.eparse`/`_Sparse` (look each word up in the source's tables, find objects with `get_object`/`search_list`, handle `all`/`but`/`and` lists, `it`, `again` and `oops`), `syn_match` (pick the syntax that fits; DRIVER syntaxes fill what is missing), `gwim` (guess a missing object from what is held or lying here, taking it if the syntax says so) and orphans ("Take what?" followed by "lamp"). The syntax decides the verb id (`look at` is `LKAT`, `turn on` is `TRNON`), so verbs and actions are keyed by those ids. `Game.execute` is RDCOM: after a command it prints "Nothing happens." if nothing was said, then runs the clocks.
- **Verbs** (`engine/verbs.py`) and **descriptions** (`engine/describe.py`) port the routines in `rooms.mud` (`WALK`, `TAKE`, `DROPPER`, `OPENER`, `ROOM-INFO`, `LONG-DESC-OBJ`, `PRINT-CONT`, `INVENT`, `SCORE`, ...) and `act1.mud` (`READER`, ...). The 15 ported verb routines (`look`, `examine`, `look at`, `read`, `take`, `drop`, `inventory`, `open`, `close`, `move`, `turn on`/`off`, `light`, walking and `score`) are all there is so far.
- **Actions** (`actions/`) port the per-object and per-room routines: `house.py` (`WINDOW-FUNCTION`, `LIVING-ROOM`, `TRAP-DOOR`, `RUG`, `CELLAR`, ...), `light.py` (`LANTERN`, `LIGHT-INT`) and `hades.py` (`DEAD-FUNCTION`, `LLD-ROOM`). Their verbs are the source's verb ids (`OPEN`, `LKUND`, `GO-IN`, ...).
- **MissingAction**: anything whose routine is not ported (an object action, an exit action, a verb, a clock action) raises it instead of approximating.

## Tests

- `tests/transcripts/*.txt`: `> command` followed by the exact expected output; the text before the first command is what the game prints on start. Expected text is derived from the MDL source by reading the routines, not copied from engine output.
- `tests/test_provenance.py`: message literals in ported code (arguments of `tell`, `open_close` and `jigs_up`, and the values of `*_MESSAGES` tables) must occur in the source.
- `tests/test_ingest*.py`: extraction, and that the committed `world.json` equals a fresh assembly.
- `tests/test_parser.py`: the lexer, orphans, ambiguity, `it`, `again`, `oops`, THEN and lists; `tests/transcripts/parser.txt` pins the questions the parser asks.
- `tests/test_engine.py` and `tests/test_death.py`: behaviour that a transcript cannot pin down because it is random or long: lamp burn-down, clocks, walking in the dark (with a fixed random generator), death, the afterlife and the end of the game.

## Known gaps and assumptions

- Long strings are printed verbatim, newlines included (I read `TELL` in `tell.mud` and found no wrapping, but it is assembly and I did not trace all of it).
- `LOAD-MAX` is 100; the strength term in `TAKE` is under one point and ignored.
- Walking in the dark is ported (`WALK`: blocked with a 25% chance, 50% once the mirror is broken, otherwise the grue eats you). `JIGS-UP` does not handle actors dying, the end game, or a lamp lying in the Chinese puzzle room (`MissingAction`). `RECORD` (the death log), `QUIT`/`RESTART` (they ask yes or no), the bug-report verbs and the exorcism in `LLD-ROOM` are not ported; the dead cannot be given objects they did not name (`GWIM-DISABLE`). The candles' and the match's clocks, `WAIT`, and the other demons (fighting, the thief) are not ported either.
- Initial clock registration only covers what `OLINT` registers (fuse, candles, lamp); other game code that calls `CLOCK-INT` at start-up is not traced, and neither is any effect it has on the order in which events fire.
- Parser details followed to the letter and worth knowing: a word is only ever one of verb, direction, preposition, adjective, buzz word or object name, checked in that order; a quote or apostrophe ends the input (the source leaves an empty slot there), so `what's` parses as `what` and nothing else; the prompt for a missing preposition prints just `in what?` when the player typed the object (the verb and object are only echoed when the parser guessed the object); an unfinished command with no DRIVER syntax asks using the *last* syntax of the verb (`go` asks `with what?`); a blank line does nothing, whereas the source also runs the other demons.
- Not ported: `BUNCHEM` and `VALUABLES&C` (`take all`, `take a and b`: the parser builds the bunch and the verb `BUNCH` then raises `MissingAction`), vehicles (`State.vehicle` is read but nothing sets it), brief/verbose modes and actors in room descriptions.
- The verb routines written before the syntax tables were ingested (`take`, `drop`, `open`, `close`, `examine`, `read`, `move`, the lamp verbs, `look`, `inventory`) have not been compared line by line with the source since; `take` in particular lacks `You are in it, loser!` and the vehicle and strength rules. The other 114 verbs are vocabulary and syntax only.

## Next steps

1. The subsystems the verbs sit on: a yes/no prompt, save/restore/script, vehicles (`BOARD`, `UNBOARD`, the vehicle rules in `TAKE`) and the fight code in `melee.mud`.
2. Then every verb routine, in the order of the syntax table, each audited against the source: first the small message verbs, then containers, light and fire, then combat, then the rest; `BUNCHEM` and `VALUABLES&C` with `take`, `drop`, `put` and `count`.
3. More regions, each with a transcript: forest and clearing (also where the revived player arrives), cellar and troll, maze.
4. Actors (thief, troll, cyclops) on shared daemon and combat code.
