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

## R1 Collect: not started
## R2 Artifacts and migration status (gate G1): not started
## R3 Graphs: not started
## R4 Integrate: not started
## R5 Execute: not started
## R6 E-MIG (gate G2): not started
## R7 Metrics, history, exports: not started
## R8 CI: not started
## R9 End to end 19.0 to 20.0: not started
