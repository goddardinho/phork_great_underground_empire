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
- **melee**: the fight tables of `dung.mud` (`ingest/melee.py`): what each weapon and villain says for each outcome (`SWORD-MELEE`, `TROLL-MELEE`, ... as lists of alternatives made of text and the placeholders A, D and W), the outcome tables by relative strength (`DEF1-RES`, `DEF2-RES`, `DEF3-RES`, with the `REST` cuts applied), the villains and each one's best weapon. An object's `OFMSGS` stays a `{"ref": ...}` to one of these tables.
- **globals**: initial value of every flag that guards an exit.
- **strings**: named message constants and lists (`YUKS`, `DUMMY`, `KITCH-DESC`, ...).
- **vocabulary**: the parser's tables, replayed from `dung.mud` in file order because a later insertion replaces an earlier one: typed verbs and their synonyms (`verbs`), directions, `words` (prepositions, adjectives, buzz words and the verb ids that syntaxes name, with synonyms sharing one canonical id), object names, and the **syntax** of all 129 verbs (`ADD-ACTION`: for each syntax the verb id it selects, its `DRIVER`/`FLIP` flags, and for each of the two object slots the preposition, the flags an object needs, the flags used to guess one, and where to look: hands, room, reach, try to take, must hold).

Facts about the extraction: 196 rooms, 253 objects (214 local, 39 global; `WINDO` is defined twice and the later definition wins, as in MDL). 23 objects have no static location (the thief, the boat, the gnome, ...) and are placed by game code. The computed maximum score is 616.

## Engine

- **State** (`model.py`): the parser's memory (the orphan, what "it" means, the rest of a THEN command, the words for "again" and "oops"), the vehicle, the player's wounds (`strength`, `staggered`) and the villains' strengths, location, ordered contents per holder, per-object flags (`OPENBIT`, `ONBIT`, `TOUCHBIT`, ...), global flags, seen rooms, claimed score, moves, score, clock ticks and flags, the demon's registration order, and the burn stage of each light source (`OLINT`'s counter). Only `State` is saved.
- **Services** (`engine/services.py`): the engine never touches the terminal or the disk. `Game` is given a `FileStore` (`DirectoryStore` for the command line, `MemoryStore` for tests) and an optional `Reader`. `Game.yes_no` flushes what has been printed (the question included) to the reader and takes the first letter of the answer: only `T` or `Y` is a yes, and with no reader the answer is no. Text handed to a reader is not part of what `execute` returns.
- **Session** (`engine/session.py`): `quit`, `restart`, `save`, `restore`, `script` and `unscript` (`FINISH`, `RESTART`, `DO-SAVE`, `DO-RESTORE`, `DO-SCRIPT`, `DO-UNSCRIPT`). A save is the JSON of `State` with a version number, in `ZORK.SAVE`; scripting appends each command and reply to `ZORK.SCRIPT`.
- **Vehicles**: `State.vehicle` is the vehicle the player is in. `BOARD` and `DISEM` put the player's own object (`#####`) in it or take it out; `Game.goto` moves the vehicle with the player and refuses rooms it cannot enter (`OVTYPE` names the room flag it needs); the room description says `You are in the ...` and marks everything outside it `[in the room]`; `TAKE` refuses the vehicle (`You are in it, loser!`). The vehicles' own routines (boat, balloon, barrel, bucket) are not ported, so boarding one raises `MissingAction` until they are.
- **Melee** (`engine/melee.py`) ports `melee.mud`: `blow` (one blow either way: strengths, the outcome tables, `PRES`, wounds, weapons lost, death of a villain), `fighting` (the fight demon: villains in the room start or continue a fight, unconscious ones wake with a growing chance, those left behind calm down), `cure_clock` (a wound heals one point per 30 moves), `diagnose`, and the verbs `kill`, `attack` and `swing` (`KILLER`, `ATTACKER`, `SWINGER`). The villains' own routines (`TROLL`, `ROBBER-FUNCTION`, `CYCLOPS`) answer the demon's questions `1ST?`, `FGHT?`, `IN!`, `OUT!` and `DEAD!`; they are not ported, so a fight with them raises `MissingAction`.
- **Death** (`engine/death.py`, `actions/hades.py`): `jigs_up` ports `JIGS-UP`. The first two deaths cost 10 points, print the death text, put the player in the Entrance to Hades as a ghost (`player_action` = `DEAD-FUNCTION`, which sees every command before its verb and refuses nearly all of them; `pray` at the altar revives), move the lamp to the front of the inventory, scatter the inventory (the first nine items over `RANDOM-LIST`, treasures and the rest over `ROOMS`) and stop the clocks that die with the player. The third death prints the score and sets `Game.finished`.
- **Clocks** (`Game.clock_int`, `clock_enable`, `clock_disable`, `clock_demon`): after every command that parsed (`PARSE-WON`), the demon counts down each enabled event, newest registered first, and `perform`s its action with the verb `C-INT` when the tick reaches zero. `LIGHT-INT` and `LANTERN` (`actions/light.py`) are the first users.
- **Parser** (`engine/parser.py`) ports `parser.mud`: `lex` (words, `,` as AND, `.` as THEN), `Parser.eparse`/`_Sparse` (look each word up in the source's tables, find objects with `get_object`/`search_list`, handle `all`/`but`/`and` lists, `it`, `again` and `oops`), `syn_match` (pick the syntax that fits; DRIVER syntaxes fill what is missing), `gwim` (guess a missing object from what is held or lying here, taking it if the syntax says so) and orphans ("Take what?" followed by "lamp"). The syntax decides the verb id (`look at` is `LKAT`, `turn on` is `TRNON`), so verbs and actions are keyed by those ids. `Game.execute` is RDCOM: after a command it prints "Nothing happens." if nothing was said, then runs the clocks.
- **Verbs** (`engine/verbs.py`) and **descriptions** (`engine/describe.py`) port the routines in `rooms.mud` (`WALK`, `TAKE`, `DROPPER`, `OPENER`, `ROOM-INFO`, `LONG-DESC-OBJ`, `PRINT-CONT`, `INVENT`, `SCORE`, ...) and `act1.mud` (`READER`, ...). 30 of the 136 verb ids have a routine: look, examine, look at, read, take, drop/give/pour/throw (one routine), inventory, open, close, move, turn on/off, light, walk, score, board, disembark, diagnose, kill, attack, swing, and the session verbs above.
- **Actions** (`actions/`) port the per-object and per-room routines: `house.py` (`WINDOW-FUNCTION`, `LIVING-ROOM`, `TRAP-DOOR`, `RUG`, `CELLAR`, ...), `light.py` (`LANTERN`, `LIGHT-INT`) and `hades.py` (`DEAD-FUNCTION`, `LLD-ROOM`). Their verbs are the source's verb ids (`OPEN`, `LKUND`, `GO-IN`, ...).
- **MissingAction**: anything whose routine is not ported (an object action, an exit action, a verb, a clock action) raises it instead of approximating.

## Tests

- `tests/transcripts/*.txt`: `> command` followed by the exact expected output; the text before the first command is what the game prints on start. Expected text is derived from the MDL source by reading the routines, not copied from engine output.
- `tests/test_provenance.py`: message literals in ported code (arguments of `tell`, `open_close` and `jigs_up`, and the values of `*_MESSAGES` tables) must occur in the source.
- `tests/test_ingest*.py`: extraction, and that the committed `world.json` equals a fresh assembly.
- `tests/test_parser.py`: the lexer, orphans, ambiguity, `it`, `again`, `oops`, THEN and lists; `tests/transcripts/parser.txt` pins the questions the parser asks.
- `tests/test_session.py`, `tests/test_vehicles.py` and `tests/test_melee.py`: the subsystems, with a scripted random generator (`ScriptedRandom`) deciding fights blow by blow.
- `tests/test_engine.py` and `tests/test_death.py`: behaviour that a transcript cannot pin down because it is random or long: lamp burn-down, clocks, walking in the dark (with a fixed random generator), death, the afterlife and the end of the game.

## Known gaps and assumptions

- Long strings are printed verbatim, newlines included (I read `TELL` in `tell.mud` and found no wrapping, but it is assembly and I did not trace all of it).
- `LOAD-MAX` is 100, less a wound: the strength term of `TAKE` is `<FIX <* </ 1.0 .LOAD-MAX> <ASTRENGTH .WIN>>>`, so a player at `-10000` (dead or nearly) can carry nothing.
- The prompts (`Do you wish to leave the game? (Y is affirmative): `) end in a newline, because `TELL`'s default is a closing CRLF (`defs.mud`); the answer is typed on the next line. `save` keeps the game going and prints `Saving.` then `Saved.`: the source calls `FINISH` after a save, which shows the score and leaves, and that is deliberately not followed; `restore` of a file that is not there prints `Restore failed.` (the source prints the system's own error); `restart` begins the game again from the first room rather than reloading the saved image; `RECORD` (the log of finished games) and the `time`, `name`, `brief` and `verbose` verbs are not ported.
- Fights: in `BLOW` a bare `<RETURN>` is taken to return `T` (neither false nor unconscious), so a villain facing a player of no strength simply does nothing. The fight demon runs after the clock demon each turn (the source's `DEMONS` list order depends on the order its files were loaded, which I could not establish; `WAIT` runs the clock first). `VILLAIN-STRENGTH` reads the weapon of the *current command* even when the villain is the attacker, as the source does. A villain whose strength is 0 is dead and gone; if one were left in the room the outcome tables would be indexed with 0 (an error in MDL).
- Vehicles: `PUTTER` (dropping or putting things while in a vehicle) is not ported, so doing so raises `MissingAction`; `MUNG-ROOM`/`RMUNGBIT` (rooms whose description a puzzle replaces) is not ported, so `GOTO` ignores it. `drop boat` while inside it never reaches `DROPPER` because the `DROP` syntax wants the object in hand; the routine still handles it.
- Walking in the dark is ported (`WALK`: blocked with a 25% chance, 50% once the mirror is broken, otherwise the grue eats you). `JIGS-UP` does not handle actors dying, the end game, or a lamp lying in the Chinese puzzle room (`MissingAction`). `RECORD` (the death log), the bug-report verbs and the exorcism in `LLD-ROOM` are not ported; the dead cannot be given objects they did not name (`GWIM-DISABLE`). The candles' and the match's clocks, `WAIT`, and the thief's demon (`ROBBER`) and the sword's glow demon are not ported either.
- Initial clock registration only covers what `OLINT` registers (fuse, candles, lamp); other game code that calls `CLOCK-INT` at start-up is not traced, and neither is any effect it has on the order in which events fire.
- Parser details followed to the letter and worth knowing: a word is only ever one of verb, direction, preposition, adjective, buzz word or object name, checked in that order; a quote or apostrophe ends the input (the source leaves an empty slot there), so `what's` parses as `what` and nothing else; the prompt for a missing preposition prints just `in what?` when the player typed the object (the verb and object are only echoed when the parser guessed the object); an unfinished command with no DRIVER syntax asks using the *last* syntax of the verb (`go` asks `with what?`); a blank line does nothing, whereas the source also runs the other demons.
- Not ported: `BUNCHEM` and `VALUABLES&C` (`take all`, `take a and b`: the parser builds the bunch and the verb `BUNCH` then raises `MissingAction`), brief/verbose modes and actors in room descriptions.
- The verb routines written before the syntax tables were ingested (`take`, `drop`, `open`, `close`, `examine`, `read`, `move`, the lamp verbs, `look`, `inventory`) have not all been compared line by line with the source since (`take` and `drop` were, when vehicles and wounds were added). The other verbs are vocabulary and syntax only: 106 verb ids.

## Next steps

1. Every remaining verb routine, in the order of the syntax table, each audited against the source: first the small message verbs, then containers, light and fire, then the rest; `BUNCHEM`, `VALUABLES&C` and `PUTTER` with `take`, `drop`, `put` and `count`.
2. More regions, each with a transcript: forest and clearing (also where the revived player arrives), cellar and troll, maze.
3. Actors (thief, troll, cyclops) on the combat code that is now there: their routines answer the fight demon.
