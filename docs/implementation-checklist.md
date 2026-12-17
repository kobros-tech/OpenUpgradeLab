# Implementation checklist

Updated at the end of each phase. It holds no runtime artifacts.

## R0 Skeleton: done

- [x] Repository skeleton, MIT license, `.gitignore` for runtime artifacts
- [x] Configuration model and loader; transition is data (`config/transition.example.yml`)
- [x] `GITHUB_TOKEN` read from the environment only; redacted representation; never required
- [x] Typed models for all nine versioned files (design 12)
- [x] JSON Schemas generated from the models, committed in `schemas/`, drift check
- [x] CLI surface with every stage command as an honest, non-zero stub
- [x] Exit code table (design 13.3); code 5 for invalid validation
- [x] Path guard: `--out` and `--workdir` refuse any Git working tree
- [x] CI workflow with actions pinned by commit SHA
- [x] Unit and contract tests; repository hygiene tests

### Remaining limitations after R0

- No stage command does any work yet; all exit non-zero.
- Dependencies are not yet pinned by hash (planned for R8).
- Models describe the files; their semantic rules (status derivation, metrics) arrive in R2 to R7.
- The `doctor` and `schema` CLI commands are deferred (decisions Q9).

## R1 Collect: done

- [x] Hardened Git adapter (no prompts, no hooks, no user config, file protocol off); read-only
- [x] `git ls-remote` for target tip, previous branch tip, Odoo refs and **every** PR head (no API quota)
- [x] Partial mirror (full history, blobs on demand) and the coverage file read at the pinned tip SHA
- [x] Coverage parser (RST grid table, `|new|` and `|del|` flags, normalized claim)
- [x] Tracker parser (checklist lines, many-to-many, per-URL repository, checkbox state)
- [x] GitHub client: optional token, quota tracking, ETag cache, rate-limit and 404 handling, no token in any output
- [x] Snapshot with provenance (`observed`, `inferred`, `missing`), completeness block, CI results as claims (F-2)
- [x] Merged state inferred only from ancestry; absence of ancestry is `missing`, never false
- [x] `oulab collect` writes `snapshot.yml` atomically and `MANIFEST.sha256` last; `--require-complete` exits 2
- [x] Tests: parsers on real excerpts, local Git repositories, fake GitHub transport, CLI; three planted bugs caught

### Live check, anonymous, 2026-12-17 (no token)

| Check | Result |
|---|---|
| Coverage file | 681 rows: 577 existing, 54 new, 50 deleted; all 577 statuses empty (matches V3) |
| Tracker claims | #6068 base; #6087 bus, mail, web_tour; #6133 product (matches V7) |
| PR heads pinned | 5,175 of 5,175 from `ls-remote` |
| PR #6046 | head is an ancestor of the 20.0 tip: inferred merged, while the tracker leaves it unchecked (matches V7) |
| Metadata | quota exhausted: 137 PRs in scope, 137 without API metadata; Snapshot says `complete: false` and lists `pr.state`, `pr.base_ref`, `pr.merged`, `ci_claims` |

### Remaining limitations after R1

- The authenticated path (a real token) and CI-claim collection were exercised only against a fake
  transport; no token was available here. The anonymous path was exercised live.
- U9 (GitHub native issue and PR relationships) is not settled: it needs authenticated API calls.
- U8 (tracker format stability) is covered only by a frozen copy of the current format.
- API fields exist only for PRs in scope (tracker-listed, or numbered at least the tracker issue).
- `observed_at` is one timestamp for the whole Snapshot, not one per entry.
- The mirror of OpenUpgrade is about 240 MB; it is kept in the work directory outside the repository.
- No Odoo manifests, scripts or analysis files are read yet (R2 and R3).
## R2 Artifacts and migration status (gate G1): not started
## R3 Graphs: not started
## R4 Integrate: not started
## R5 Execute: not started
## R6 E-MIG (gate G2): not started
## R7 Metrics, history, exports: not started
## R8 CI: not started
## R9 End to end 19.0 to 20.0: not started
