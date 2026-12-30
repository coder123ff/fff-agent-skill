# No install script: installation is manual copying

Supersedes the clause in [ADR 0001](0001-suite-layout.md) that "`install.py` is the only distribution mechanism".

There is no install script. Users get the repository from git (or a release package) and copy all skill directories under `skills/<suite>/` into their target skills directory (`.claude/skills/`, `.agents/skills/`, or user-level `~/.claude/skills/`, `~/.agents/skills/`). Installation instructions live in the repository root `README.md`.

## Considered Options

- Keep `install.py` (inside the study skill): the script is inside the package being installed, so users must first get the skill directory to run it; once they have the directory, one copy command does the same job. Its integrity checks and studykit version prompt are covered by the runtime checks in `study/SKILL.md` and by the `setup` stage. Rejected.
- Put the script at the repository top level, outside the distributed skills: avoids the chicken-and-egg problem but maintains a cross-platform script just for one copy command; rejected.

## Consequences

- On upgrade, users delete the old same-named skill directories before copying to avoid leftover files; the README says so.
- If an installed copy is incomplete, the runtime check in `study/SKILL.md` notices and asks the user to copy again.
- If more suites or broader distribution targets appear later, revisit a script, plugin marketplace, or similar mechanism.
