# Suite layout: one folder, one installation unit

> Status: partly superseded by [ADR 0002](0002-tool-source-in-suite.md) (the wheel and top-level `tools/` clauses), [ADR 0006](0006-no-install-script.md) (the clause that "`install.py` is the only distribution mechanism"), and [ADR 0007](0007-one-study-skill.md) (the 18-sibling-skill layout).

This repository stores skills at a fixed two-level depth: `skills/<suite>/<skill>/SKILL.md`. The 18 skills of the study suite have a hard constraint: the `study` entry skill finds internal skills via relative paths `../study-*`, so they must be flat siblings. The suite directory therefore serves directly as their shared skills directory, and skills inside a suite cannot be split into functional subdirectories. Installing means copying every skill directory under the suite directory into a target skills directory.

## Considered Options

- Group skills by function inside a suite (separate directories for import/learn/review): breaks the `../study-*` relative lookup; rejected.
- Keep companion tool source inside the suite (`skills/study/_tool-src/`): mixes non-installable content into the suite directory and blurs "the suite is the smallest installation unit"; changed to top-level `tools/<tool-name>/`.
- Keep only built wheels and develop in read-books: creates two copies with an unclear sync direction; changed to making this repository the authoritative source.

## Consequences

- The wheel had to be committed to git (exactly one under `skills/study/study/tool/`), keeping the skill package self-contained so target machines need no source; after changing studykit source, run `tools/build-studykit.py` to refresh the wheel.
- No dist zip release is maintained; see ADR 0006 for distribution.
