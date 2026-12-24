# Workspace contracts carry a version checked by the tool at startup

The single description of the workspace format (directories, statuses, cards, logs) is `conventions.md`. The `Contract version: N` line near its top must equal `studykit.CONTRACT_VERSION`. A workspace records the version it was created with in `_config/contract.md`; when `studykit sources` finds a mismatch with the tool, it reports `contract_problems`, and the entry skill uses it to prompt migration or a tool upgrade rather than writing files while versions disagree. Workspaces without that file are treated as version 1.

## Considered Options

- Do not record a version and rely on `layout_problems` to find old layouts item by item: only known legacy shapes can be detected, and every format change needs a new check; rejected.
- Embed a version number in every file: redundant across files and every migration has to touch them all; rejected.

## Consequences

- Any incompatible directory or format change bumps `CONTRACT_VERSION` and updates `conventions.md` and `templates/contract.md`; tests check these three agree.
- After a tool upgrade, old workspaces must be migrated before use; migration steps live in `conventions.md`.
