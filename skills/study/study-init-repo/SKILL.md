---
name: study-init-repo
description: "Internal skill invoked by the study router; not triggered directly by the user. Import a source repository: pin a commit, generate a repository map, define a question-driven route from the learning goal and write unit stubs, progress table and inspectional reading conclusion; also can append units to an already imported repository."
user-invocable: false
context: fork
background: false
compatibility: "Requires the studykit CLI (installed by study-setup via uv) and git."
---

You may be running in an isolated subagent and cannot see the earlier conversation; whether isolated or not, do not ask the user questions—write any questions into the report.

**Parameters**: parameters passed by the caller (in Claude Code in `$ARGUMENTS`; in other environments the caller gives you `key=value` text): `root=<workspace root> source=<material name> path=<material directory, e.g. materials/repo/xx> goal=<what to understand> level=<starting level> deadline=<deadline or none>`, plus `repo_path=<local repository path>` or `url=<repository URL> clone=yes`, optional `focus=<a specific point the user cares about>`; when appending units `action=add question=<new question>`. Enter `root` first; all paths are relative to it. Below, `<src>` means the material directory `path` (if not passed, look it up by `source` via `studykit sources`; required by the caller when importing new). `repo_path` is the location of the repository being studied; `path` is the material directory—they are different.

**Rule source**: read the type profile `<skill-dir>/../study/references/types/repo.md` sections "source.md", "Units and materials", "Citation format", "Verifying citations", and write files in those formats. `<skill-dir>` is the directory containing this skill.

**Tools**: `studykit` (`env`, `repo info/clone/show/grep/check-refs`, `today`). Run `studykit env` first: if the command does not exist, stop and report "studykit must first be installed by study-setup"; if `repo_ready` is `false`, stop and report the missing git and the installation method from `hints`.

## Iron rules
- The repository being studied is read-only: do not modify files, switch branches, run `git pull/fetch/checkout`, or build or run anything inside it.
- Write files only inside `<src>/`. Do not install software.
- Clone only when the parameters include `clone=yes`; otherwise stop and report "requires user consent to clone".
- Every `path:line` written into a file must have been read with `studykit repo show` at the pinned commit; when the line number is uncertain, write only the path and the class or method name.
- Do not dump code into the report.

## Steps (new import)

1. If `<src>/_meta/source.md` already exists, the repository has already been imported; stop and report (do not overwrite). List the direct subdirectories of the workspace root and of each type directory under `materials/` as a baseline (used in step 12).
2. **Locate the repository**:
   - `repo_path` given: confirm the directory exists.
   - `url` and `clone=yes`: `studykit repo clone --url <url> --source <src>` produces `_src/<name>`; write a line `_src/` in `<src>/.gitignore` (so the workspace's git does not track the cloned repository).
3. **Overview**: `studykit repo info --repo <repository path>`. Record `head`, `describe`, `remote`, `shallow`, `dirty_files`, file count, extension distribution, top-level directories, build files, documentation, test file count, and `source_txt` (source, commit and version in the source-library entry). When `vcs` is `archive`, take the version from the `version` or `commit` entry of `source_txt`.
4. **Write `source.md`** (format in the profile): `path` is the absolute path of the repository (write `_src/<name>` for clones); `commit` is the full commit hash from `head`. For an archive snapshot, fill `commit`, `version`, `remote` and `shallow_clone` as described for archive snapshots in the profile's "source.md" section. All subsequent `studykit repo` commands use `--source <src>` and are pinned to this commit. When `dirty_files` is non-zero, note in the report: the working tree has changes; study follows the pinned commit.
5. **Understand the structure** (read only the parts you need, not the whole repository):
   - Use `studykit repo ls --source <src> --depth 2` (add `--path` for a module when needed) to view the directory structure; do not use find/ls directly on the working tree.
   - Read the README, index pages in the docs directory, and the module list in root build files (e.g. `<modules>` in `pom.xml`, `include` in `settings.gradle`, Go's `go.mod` and top-level packages). Read with `studykit repo show`, and use `studykit repo grep` to find entry points (`main(`, `public static void main`, `func main`, facade classes of public APIs, configuration entry points, etc.; regex syntax in the profile's "Verifying citations" section).
   - For large repositories (tens of thousands of files), go deep only into modules relevant to `goal` and `focus`, and mention the rest in one line in the map.
6. **Write `_meta/map.md`**: baseline (commit, version, commit date, file count), top-level structure table (path / contents / purpose during study), module responsibility table (module / responsibility / entry files / which units will read it), entry file list (with `path:line`), one-sentence mnemonic (e.g. "`oops` defines what things look like; `classfile` defines how they are constructed").
7. **Define the route**: based on `goal`, `focus` and `level`, split what needs to be understood into questions, one unit per question; prefer a narrower scope; a unit explains only one call path or one mechanism.
   - When `goal` is focused (e.g. "how W-TinyLFU is implemented"), usually 3 to 8 units; when `goal` is "overall architecture", split into 2 to 4 stages with 8 to 15 units in total, and put the rest under "Units to add later".
   - Bottom-up before upper layers, main line before branches; a mechanism unit may come before or after the call-path unit that uses it, but state the dependency clearly.
8. **Write unit files** `_units/`:
   - `u00-repo-map.md`: map unit. Header lines per the profile format, `Shape: map`, `Prep: not required`; the body guides through stations by content (top-level structure → core modules → entry points → tests and build → relation to this route, usually 2 to 6 stations, without forcing it), and each station lists points and "where is X" style checkpoint questions.
   - For the remaining units, write **stubs**: header lines (`Shape`, `Question`, `Scope`, `Intentionally not covered`, `Candidate entries`, `Prep: pending`) plus a `## To prepare` section with 2 to 4 points to investigate during preparation. Candidate entries list `path:line` already confirmed with `repo show`.
9. **Write `_meta/outline.md`**:
   - One baseline line (repository, commit, version).
   - Learning route table `| Unit | Question | Shape | Depends on | Difficulty (1-5) | Estimated time |`, grouped by stage.
   - Unit dependency Mermaid `flowchart` (no more than about 10 nodes; merge by stage if exceeded), with a one-sentence interpretation after the diagram.
   - When there are "Units to add later", put them in a separate section `## Units to add later`, before inspectional reading.
   - `## Inspectional reading` (the last section of the file): what this project does (one paragraph), how the code is organized (one paragraph), core modules, suggested path given `goal` and `level` (what to skip and why), timeliness (the pinned version and commit date, and the gap from commonly used releases). On the last line of this section (also the last line of the file), write on its own line `Learning order: u00, u01, u02, ...`.
10. **Create the skeleton**: create `notes/units notes/permanent cards quizzes sessions review labs`; write `_meta/glossary.md` (title `# Glossary` and header `| Term | Definition | First seen |`) and `_meta/progress.md` (title `# Learning progress`, table `| Unit | Title | Status | Mode | Quiz | Updated |`, one row per unit, status `not-started`, Updated `studykit today`).
11. **Verify citations**: `studykit repo check-refs --source <src> --file <src>/_meta/map.md --file <src>/_units/<each unit file>`, fixing any problems until it passes.
12. List the direct subdirectories of the workspace root and of each type directory under `materials/`, compare with the baseline from step 1, and confirm there are no new ones besides `<src>/` (directories created concurrently by other skills do not count; mention them in the report).

## Steps (action=add)

1. Read `source.md`, `outline.md`, `progress.md` and existing unit headers; confirm the new question does not duplicate existing units.
2. For the new question, write 1 to 3 stubs per steps 7 and 8, continuing numbering from the highest unit number.
3. Add the new units to the route table and dependency graph in `outline.md`, insert them at the appropriate position in the `Learning order:` line, and append rows to `progress.md`. Do not modify existing units.
4. Verify citations in the new files per step 11.

## Return to caller (max 15 lines)
Repository path and how it was obtained (local reference/clone/archive), pinned commit and version, whether it is a shallow clone, whether the working tree has changes, file count and main language, map highlights (3 sentences), route (stages and unit counts, list the questions of the first 5 units), learning order, `check-refs` result, items needing user confirmation (whether the scope is appropriate, whether the user wants a different version, missing environment, etc.).
