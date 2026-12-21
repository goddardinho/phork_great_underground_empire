# Lessons Learned (pre-restart snapshot)

> **Which Zork:** the target is the original MIT mainframe Zork (*Dungeon*) in `zork_mtl_source/`, not Infocom's Zork I; see the README. Where this snapshot says "Zork I" (for example option B below, the Zork I ZIL), it was written before that was clear.

Captured before restarting the project. Snapshot: v1.5.3, branch `feature/canonical-npcs`, ~8.3k lines in `src/`, 148 commits (2025-11 → 2026-03). This repo was already rewritten once (`backup/pre-rewrite`).

## What worked (keep)

- **Original MDL source as ground truth.** `zork_mtl_source/` plus a parser for rooms gave 196 rooms, 100% connectivity and canonical descriptions. Rooms parsed from source were the most reliable part of the project.
- **Canonical-behaviour validators.** Audit and validation scripts (room wiring, connectivity, canonical accuracy) caught real defects and are the right idea. They should be real tests, not loose scripts.
- **Phased feature work with docs.** Phase-by-phase NPC delivery (combat → thief → troll → cyclops), a changelog, and an issue template gave good traceability.
- **Fast core.** Parsing and room/object operations performed well, so performance is not a design constraint.
- **Security basics.** Path-traversal and input validation were already handled and can be reused as requirements.
- **Parser/response personality.** Verified snarky responses, synonym tables, bulk actions ("take all") and disambiguation are valuable specs to carry forward.

## What hurt (avoid)

1. **Hand-coded content despite having the source.** `ZorkObjectLoader.load_from_mud_files` still has `# TODO: Parse OBJECT definitions` and instead builds objects by hand (`_create_mailbox_and_leaflet`, `_create_kitchen_objects`, …). Each new canonical object or bug (e.g. the open `BUG_EGG_OPENABLE_TOO_EARLY`) was a one-off patch. Rooms were data-driven; objects, NPCs and puzzles were not.
2. **God object.** `src/game.py` is 2,667 lines with ~42 `_handle_*` methods. Command handling, world state, save/load, debug and NPC wiring all live together. Every feature touched it.
3. **No data-driven verb/action model.** The original game's verb → object-flag → action-routine design was re-implemented as ad-hoc Python branches (e.g. special-case `_handle_climb`), which is why many bugs were "missing handler" bugs.
4. **NPCs as bespoke classes.** `thief.py`, `troll.py` and `cyclops.py` (340–440 lines each) share little; the original uses a common actor/daemon/interrupt model. Timed events, death/restart and inventory weight are still undone.
5. **Docs claimed more than reality.** TODO/CHANGELOG say "100% canonical accuracy" and "100% success" while objects were hand-made and a known canonical puzzle bug was open. Percent-complete claims came from self-written validators with weak oracles.
6. **Repo hygiene.** 73 files in `tests/`, mixing real tests, debug scripts, JSON reports and `gaps.txt`, plus `*_old.py` copies. `parser/` and `parsers/` coexist. `htmlcov/` and CHANGELOG at 837 lines add noise. Version bumps and feature branches were manual (`scripts/`).
7. **Environment friction.** No pinned dev tooling working out of the box (system `python3` has no pytest; `python` isn't on PATH), so tests couldn't be run as-is in this session.
8. **Scope sequencing.** Polish (colour, maps, multi-language) and NPC AI were queued before a faithful object/puzzle/action engine existed. Parity features such as death/restart, light timers and weight limits were left out.

## Domain knowledge worth keeping

- Rooms: 196, with `RLANDBIT`/dark/dangerous flags and per-room `RACTION` behaviour. Four rooms (LROOM, CLEAR, CELLA, MGRAT) needed special parser handling.
- Scoring uses `OFVAL`/`OTVAL`; treasure case and ranks are canonical.
- Light: lamp/torch/matches, grue on darkness, multiple deaths.
- NPC specifics already researched: thief (steal priority treasures > weapons > tools; drops loot on death), troll (blocks exits; toll or combat), cyclops (sleep/wake, wrath, food/drink, staircase). Remaining: master, woodsman, sailor.
- Known bugs/specs: egg should not be openable until the thief (or proper tool) is involved; the nest starts open; the grate needs a key.
- Save/load edge-case matrix (`docs/development/ENHANCEMENTS.md`) is a good acceptance list.

## Options for moving forward

### A. Data-driven engine, rooms *and* objects *and* actions from source (recommended)
Extend the MDL parser to read OBJECT/ROOM/syntax/action definitions, and model the game as: world data + flags + verb table + action handlers + daemons. Hand-write only what can't be parsed (the RACTION/OACTION routines), as small, registered handler functions. Build a golden-transcript test suite (known walkthrough, command → output) as the oracle.
- Pros: fixes the root cause of most defects; makes "canonical" provable. Cons: parser work upfront; MDL is quirky.

### B. Port from ZIL/Z-machine data
Use the Zork I ZIL (or an existing open `zork1.z3` data/walkthrough) to generate the data, or build a small Z-machine interpreter and wrap it. Cons: legal and licensing questions over the game data (the source README says it is "not under an open license") and it's a different project (an interpreter, not a rewrite).
- Check licensing before choosing this.

### C. Keep the code, refactor in place
Split `game.py` into `engine/` (state, loop), `commands/` (one module per verb), `persistence/`, `npcs/` (shared Actor base + daemon scheduler); finish the object loader; consolidate `parser/` and `parsers/`; move real tests to `tests/` and tooling to `tools/`.
- Pros: least risk, keeps 8k lines of working behaviour. Cons: inherits the data model.

### D. Fresh repo, smaller goal
Restart with a vertical slice (above ground + house + first treasure + cellar + troll) on Option A's architecture, then grow by region, each region gated by golden transcripts.

## Suggested restart plan (A + D)

1. **Freeze**: tag `v1.5.3-final`; keep `backup/pre-rewrite`; archive this repo or rename it (e.g. `phork-legacy`). Don't delete the branches.
2. **Create the oracle first**: write the walkthrough and transcript tests (above-ground, then region by region) before any engine code.
3. **Tooling baseline**: `pyproject.toml`, venv, pytest, ruff/black, mypy, GitHub Actions CI, and a one-command `make test`.
4. **Engine skeleton**: `World`, `Object` (flags/properties), `Actor`, `Parser` (syntax table), `Action` registry, `Daemon` scheduler, and save/load via serialisable state only.
5. **Source ingestion**: parse rooms, objects, syntax; generate JSON/YAML data (committed, regenerated by a script) so the engine never imports MDL at runtime.
6. **Vertical slice**, then regions in game order; the thief/troll/cyclops become actors using shared combat and daemon code.
7. **Docs discipline**: one README, one CHANGELOG generated from conventional commits, ADRs for decisions; progress claims must reference a passing test.
8. **Defer polish** (colour, maps, hints, web UI) until transcript parity is reached.

## Salvage list from this repo

| Reuse | Where |
| --- | --- |
| MDL room parser and its special cases | `src/parsers/mdl_parser.py`, `src/world/room_loader.py` |
| Verb/synonym tables and canonical responses | `src/parser/command_parser.py`, `src/responses.py` |
| Score/rank logic | `src/score.py` |
| Puzzle and combination specs (as test cases, not code) | `src/puzzles.py`, `src/combinations.py` |
| NPC behaviour notes | `docs/reports/NPC_STATUS_REPORT.md`, `docs/features/FEATURE_CANONICAL_NPCS.md` |
| Validators as test seeds | `tests/canonical_accuracy_audit.py`, `tests/room_wiring_auditor.py` |
| Save/load edge cases | `docs/development/ENHANCEMENTS.md` |
| Security expectations | `docs/reports/SECURITY_REPORT.md` |
