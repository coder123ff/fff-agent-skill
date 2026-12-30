# One agent-agnostic study skill

Supersedes the 18-sibling-skill layout in [ADR 0001](0001-suite-layout.md) and the `context: fork` mechanism in [ADR 0004](0004-independent-audit-via-fork.md).

The study suite is one skill named `study`. The router and every workflow stage live in the same skill directory: each former internal skill becomes a reference file under `references/stages/`. The router reads the stage reference and passes it only self-contained parameters; stages that need fresh context run in a separate agent without the conversation when the host agent supports one. Without subagents, non-audit stages run in the current context, and audits run there too but must report `Independent: no` and double their sample size. Frontmatter keeps only Agent Skills spec fields and an English description under 500 characters. Installation copies one `study/` directory; old `study-*` directories are deleted on upgrade.

## Considered Options

- Keep 18 sibling skills with `../study-*` relative lookup: requires agent-specific frontmatter (`context: fork`, `background`, `user-invocable`), fails the Agent Skills reference validator, and descriptions get truncated by some hosts; rejected.
- Keep one skill but make every stage read-only prose with no isolation: audits can no longer check teaching independently; rejected.

## Consequences

- One skill directory is the installation unit and passes strict skill validators; the router description must stay under 500 characters, so trigger examples move into the body if needed.
- Fork-style behavior becomes host-dependent: hosts with subagents get fresh-context stages; hosts without them fall back as described in the audit reports.
- Existing installs are a breaking upgrade: delete all old `study` and `study-*` directories before copying the new `study/` directory.
