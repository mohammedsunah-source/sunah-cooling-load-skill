# Integration record — SUNAH Integrated Engineering AI

## Destination and source

- Destination repository: `mohammedsunah-source/sunah-cooling-load-skill`.
- Destination base at integration start: `676d3676743145a71f66fb8c242464996348197b`.
- Source repository: `mohammedsunah-source/sunah-project-estimator-ai`.
- Source snapshot: `feature/project-planning-cpm-foundation` at `22ad51edfbebf8c0629a3672dd7a7280aefcadce`.
- The source snapshot contains Project Estimator AI v1.10.8 plus the CPM foundation from source PR #4. Source PR #4 remains separate and is not merged into the source repository's `main`.

## Integration design

- Preserve the Cooling Load skill, its root scripts, references, examples, validation and existing distribution identity.
- Vendor the Project Estimator module under `project-estimator/` to avoid path/name collisions between the two engines.
- Keep the two `SKILL.md` instruction sets: root `SKILL.md` routes estimating, procurement and scheduling tasks to `project-estimator/SKILL.md`.
- Extend the distribution builder to package the nested module and extend CI to test both modules.
- Keep source files and tests under their own subdirectory. The Project Estimator workflow file is not copied as an active nested workflow; its checks are incorporated into the destination's root CI.

## Exclusions

The source's historical ZIP import archive and generated binary assets/workbooks were not copied into the vendored source tree. These are not required source code for the estimator engine; example CSV/DXF inputs and source documentation/tests are retained. The existing Cooling Load branding/assets remain authoritative at the root.

## CPM boundary

The included CPM engine supports FS/SS/FF/SF relationships, integer durations/lags, early/late relative offsets, total float and one representative critical path. It does not yet support calendar dates, working calendars, productivity-derived durations, resources, cost loading, baselines, progress, earned value or delay analysis.

## Validation policy

The combined CI runs the original Cooling Load regression suite and the Project Estimator regression, adversarial, drawing-reader, reconciliation and CPM tests. A green CI run demonstrates only that the listed automated tests passed; it does not certify general engineering accuracy, code compliance, benchmark equivalence or construction readiness.
