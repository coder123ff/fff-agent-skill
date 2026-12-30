# studykit source ships inside the suite and is built in place at install time

Supersedes the clauses in [ADR 0001](0001-suite-layout.md) that the wheel is committed to git and that tool source lives in top-level `tools/`.

studykit source lives in `skills/study/study/tool/studykit/`, is copied to the target machine with the suite, and is built and installed by the `setup` stage with `uv tool install <source directory>`. The version is the `version` in that directory's `pyproject.toml`. The repository no longer commits a wheel and has no build script.

## Considered Options

- Keep committing the wheel: every source change requires rebuilding and committing a binary, source and wheel can drift apart, and nothing catches the mismatch; rejected.
- Put source in top-level `tools/` and copy it at install time: the installation unit is the suite, so top-level directories are not distributed; rejected.

## Consequences

- Source is installation content, no longer violating "a suite is the smallest installation unit".
- First install and upgrades take one extra local build and need network access to download the build backend `uv_build` (dependencies need downloading anyway).
- Development artifacts (`.venv`, `dist`, `__pycache__`) are excluded by `.gitignore`; copy installed skills from a git clone, not from a development directory.
- `uv.lock` serves only the development environment; installation follows the dependency ranges in `pyproject.toml`.
