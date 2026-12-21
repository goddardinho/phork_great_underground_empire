# ADR 0001: Restart as a data-driven engine

**Status:** accepted

**Which Zork:** the source of truth is the original MIT mainframe Zork (*Dungeon*, MDL) in `zork_mtl_source/`, which holds the whole game that Infocom later split into Zork I, II and III. See the README.

**Context:** v1 hand-coded objects, NPCs and puzzles in a 2.7k-line `game.py` and claimed canonical accuracy without a reliable oracle (see `docs/LESSONS_LEARNED.md`).

**Decision:** Restart in this repo on branch `rewrite/v2`. Content is ingested from `zork_mtl_source/` into committed JSON at build time. Behaviour is registered via verb, daemon and action registries. Golden transcripts are the acceptance criterion. Legacy code stays in `v1.5.3-final`, `archive/v1.5.3`, and `backup/pre-rewrite`.

**Consequences:** Upfront parser work before gameplay returns; in exchange, canonical content becomes provable and cheap to extend. Hand-written logic is limited to the original action routines.
