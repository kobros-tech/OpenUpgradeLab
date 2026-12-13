# Decisions

Recorded when Phase 4 was approved (2026-12-12). The project owner chose the name and license and
delegated the remaining questions of the Phase 3 validation; the answers below are those decisions.

| ID | Question | Decision |
|---|---|---|
| Q6 | Name, license, Python, delivery | Name OpenUpgradeLab, license MIT, Python 3.11 or later. Distribution `openupgradelab`, import package `oulab`, command `oulab`. Code is built in the working environment as a Git repository and delivered as an archive and files. |
| Q1 | G1 adjudication and thresholds | Thresholds of design 4.4 are confirmed as proposed. The audit samples are adjudicated by the implementing assistant with written evidence notes per module and are recorded as a single, non-independent adjudication; the project owner spot-checks at least 10 items at G1. Needed only at the end of R2. |
| Q2 | External readiness assertions | No. A declared external dependency only closes the scope boundary and is never ready. |
| Q3 | Source dump and runner | Unknown today. R5 and R6 are built and tested against a fake Odoo. Real runs wait for a dump and a runner that can hold one uninterrupted run. |
| Q4 | History store | `history.jsonl` stays in the output directory; the owner persists it externally. Change metrics are skipped when it is unavailable. |
| Q5 | R9 success criterion with no tests | R9 is accepted if the whole pipeline runs on real data and reports truthfully, including `invalid: no_test_evidence`. A valid pass is not required. |
| Q7 | Multi-repository integration | Single repository (OpenUpgrade). Other repositories are read-only inputs. |
| Q8 | Four adopted choices | Confirmed: work and obligation fingerprint split; full equivalence required to enable staged mode; left-censoring of lead time; `runtime_tables` fixed at R6 and approved at G2. |
| Q9 | Amendments | F-2 to F-5 accepted. F-8 deferrals accepted: `carry_forward`, `--archive-objects`, arm B3 and the `doctor` and `schema` commands are not built before R9. Schema generation runs as `python -m oulab.schemas`. |
