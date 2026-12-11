# Phork

A data-driven Python engine for Zork I. Rooms, objects and syntax are ingested from the original MDL source (`zork_mtl_source/`) into committed JSON; the engine runs on that data, and correctness is proven by golden transcripts.

> **Status:** v2 scaffold. The legacy implementation is preserved at tag `v1.5.3-final` (branch `archive/v1.5.3`); the first rewrite is on `backup/pre-rewrite`. Read [docs/LESSONS_LEARNED.md](docs/LESSONS_LEARNED.md) for why we restarted.

## Quick start

```bash
make setup    # venv + dev dependencies
make check    # ruff, mypy, pytest
make run      # play (needs src/phork/data/world.json, not yet generated)
```

## Layout

| Path | Purpose |
| --- | --- |
| `src/phork/model.py` | Immutable `World` data and serialisable `State` |
| `src/phork/engine/` | Parser, verb/daemon registries, game loop, built-in verbs |
| `src/phork/ingest/` | Build-time MDL → JSON ingestion (`mdl.py` reader, `rooms.py`, `objects.py`) |
| `src/phork/data/` | Generated, committed data (`rooms.json`, `objects.json`); regenerate with `python -m phork.ingest.rooms` / `python -m phork.ingest.objects` |
| `tests/transcripts/` | Golden transcripts: the oracle for canonical behaviour |
| `docs/` | Architecture, ADRs, lessons learned |

## Principles

1. Content comes from the source data, never hand-coded in the engine.
2. Behaviour is registered (verbs, daemons, object/room actions), not branched inside a central class.
3. Every "canonical" claim is backed by a passing transcript.
4. Mutable state lives only in `State`, so save/load is trivial.

## Licence

MIT for the code in this repo (see `LICENSE`). The original Zork source in `zork_mtl_source/` is reference material and is **not** under an open licence.
