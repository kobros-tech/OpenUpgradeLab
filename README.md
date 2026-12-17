# OpenUpgradeLab

An independent, read-only engine that measures the real state of an
[OpenUpgrade](https://github.com/OCA/OpenUpgrade) migration, tests combinations of unmerged upstream
work, and exports reliable progress evidence to external systems. License: MIT.

The repository holds the engine, its tests, schemas, templates, documentation and CI only. Reports,
snapshots, databases, dumps and history are written to external locations, never to this repository.

## Principle

Never report a module as migrated, integrated or validated merely because a related file, PR or
successful process exists. Each claim needs its own evidence, and missing evidence is `unknown`,
never success.

## Status

Phase 4, implementation in progress. See `docs/implementation-checklist.md`.

| Phase | Objective | State |
|---|---|---|
| R0 | skeleton, configuration, models, schemas, CLI surface | done |
| R1 | collection of sources into an immutable Snapshot (`oulab collect`) | done |
| R2 to R9 | classification, graphs, integration, execution, E-MIG, metrics, CI, end to end | not started |

`oulab collect` works. The other stage commands report that they are not implemented and exit non-zero.

## Use

```
pip install -e ".[dev]"
oulab --help
python -m oulab.schemas --check     # schemas must match the models
pytest
```

The transition (for example 19.0 to 20.0) is runtime configuration: see
`config/transition.example.yml`. The GitHub token is read only from `GITHUB_TOKEN`; no command needs
one, and anonymous mode degrades explicitly.

Design documents (Phase 2 design, Phase 3 validation) are kept with the project owner; decisions
taken during implementation are recorded in `docs/decisions.md`.
