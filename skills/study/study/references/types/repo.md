# Type profile: repo (source code repositories)

Learning source code aims to **explain the details and principles thoroughly**: how the code works, why it is done this way, what would happen if done differently, boundary cases and costs, and to walk through the execution process with concrete numeric values. Preparation (`stage code-trace`) prepares enough material; teaching (`stage code-teach`) explains thoroughly following the "seven layers".

## Identification

- A local directory has `.git`, or is an official source archive without `.git` (contains build files such as `pom.xml`, `go.mod`, `Cargo.toml`).
- A Git hosting URL (a repository page on github.com, gitlab.com, gitee.com, etc., or a `.git` URL).
- The user says "study X source code" or "how does X implement Y". First look in directories listed by the preference `repo_library`: entries whose directory name (ignoring case and numeric prefix, e.g. `B3-caffeine`) contains X; for a repository directory, use `repo/` if the entry has it; otherwise check the source line in the entry's `SOURCE.txt` (e.g. `src\commons-lang3-3.22.0-src`, relative to the entry directory); if neither exists, use the entry itself. `SOURCE.txt` also records the source, commit, and version. If multiple entries match, ask the user which one; if none match, ask the user for the path or URL.

## source.md

```
# <project name> source
- type: repo
- genre: <technical (default) / other of the five genres>
- goal: <what you want to understand, e.g. "the implementation of the W-TinyLFU eviction policy"; or "overall architecture">
- level: <beginner / intermediate / advanced>
- deadline: <YYYY-MM-DD or none>
- time_sensitivity: <high / medium / low> (<one-sentence reason>)
- path: <absolute path to the repository working tree; for a clone under _src/, write the relative path _src/<name>>
- vcs: <git or archive>
- commit: <full commit hash; for archive write the version tag>
- version: <describe output or release version>
- remote: <official repository URL>
- shallow_clone: <yes / no / not applicable (archive)>
- language: <primary language>
- build_tool: <Maven / Gradle / Go / Cargo / …>
- source_entry: <SOURCE.txt path, or none>
```

`path`, `vcs`, and `commit` are read by `studykit repo` and must be accurate.

For an archive snapshot (`vcs: archive`, no `.git`): copy the version line from `SOURCE.txt` verbatim into `commit` (e.g. `commons-lang3-3.22.0-src`; the tool treats it only as a tag); write the release version in `version` (e.g. `3.22.0`); take `remote` from the source line in `SOURCE.txt` or from a source URL in the build file (e.g. `<scm>` in `pom.xml`); write `not applicable (archive)` for `shallow_clone`; for the map baseline's "commit date", write the release date (when it can be found in release notes, `changes.xml`, etc.), otherwise write the download date from `SOURCE.txt` and note it. **All teaching, citations, and cards are pinned to `commit`**; later changes or updates to the working tree do not affect existing citations.

## Workflow

| Stage | Stage file | Description |
|---|---|---|
| Import | `stage init-repo` | Repository overview, repository map `_meta/map.md`, question route set by goal, unit stubs |
| Prepare | `stage code-trace` | Once before each unit's teaching: trace code, find the principle's source, prepare material by the seven layers, list points checklist; status → `prepared` |
| Preview | `stage preview` | |
| Teach | `stage code-teach` | Explain each station thoroughly; when details at a station cannot be explained clearly, propose observation experiments at any time; at the end write the coverage checklist |
| Teaching audit | `stage teach-audit` | After all teaching and before the quiz, independently spot-check coverage; if there are gaps, fill them with more teaching first |
| Lab | `stage lab` | Observation experiments during teaching, and summary experiments at unit end; recommended, the user may skip |
| Quiz | `stage quiz` | |
| Consolidate | `stage notes` → `stage cards` → `stage cards-audit` | |

`u00-repo-map` is the first unit and studies the repository map itself (directory responsibilities, entry points, "where things are"); it does not need preparation (`Prep: not required`), and its status goes directly from `not-started` to `previewed`; teaching uses a tour style.

## Units and materials

**Unit shape**: a unit teaches only one thing; err on the side of a small scope.
- **trace**: one call path (e.g. caffeine's `put` write path).
- **mechanism**: one data structure or algorithm (e.g. frequency sketch, reference counting, remembered set).
- **map**: only `u00`.

**Unit guide** `_units/uNN-<slug>.md`: at import write only a stub (the header lines and `## To prepare`), completed during preparation. Format:

```
# uNN <question-style title>
- Shape: trace | mechanism | map
- Question: <the only question this unit answers>
- Scope: <modules, packages, or directories involved>
- Intentionally not covered: <… (→ u05)>
- Candidate entries: `path:line`, …
- Prep: pending | prepared YYYY-MM-DD @<short commit> | not required
- Pending material: <material>   (optional; only when a new material was added)

## Principle overview
(When the mechanism rests on an established theory: what the principle is, its source (paper/JEP/KIP/design doc, with source ranking), a mapping table from paper concepts to code, and where the implementation differs from the paper)

## Overview
(trace: numbered steps, each `path:line` + one-sentence role; mechanism: structural overview, field table. Attach a Mermaid sequence diagram or structure diagram)

## Station 1 <title>
- Code: `path:A-B`, …
- Worked input: <a set of concrete inputs and expected result>
- Points:
  1. <each branch, field, constant and magic number, invariant, concurrency primitive, and rationale stated in comments; one per item>
- **Purpose**: …
- **Mechanism**: … (worked table | steps | code line | variable | value | explanation |; attach an ASCII state diagram when needed. Every numeric value in the table is actually computed from the code; assertions about where values land are validated with inputs)
- **Why**: … (facts cite their source; inferences marked "inference, confidence high/medium/low")
- **Counterfactual**: …
- **Boundaries and failure modes**: …
- **Cost**: …
- **Evolution**: … (cite commits when history exists; for a shallow clone write "no history, not checked")
(for a layer with nothing to teach, write "none in this station")

## Station 2 … (number of stations depends on content)

## Invariants
## Related tests
(`path:line` + the behavior it pins down)
## Experiment ideas
(each: question to verify, how to do it, expected observation; note which station it suits)
## To explore
## Sources
(papers, docs, commit messages, etc., with version or URL)
```

In the guide, stations use `## Station k` headings and the seven layers use bold labels, so `studykit sections --source <material> --unit uNN` can list the stations.

**Repository map** `_meta/map.md`: baseline (commit, version, file count), top-level structure table (path / contents / role during study), module responsibility table (module / responsibility / entry files / which units will read it), entry file list, one-sentence mnemonic.

## Citation format

- In teaching, guides, and notes write `` `path:line` `` or `` `path:start-end` ``; paths are relative to the repository root and separated by `/`; record the commit once in `source.md`.
- A card's `source` writes `u03 path:start-end@<short commit>` (no backticks), e.g. `u03 caffeine/src/main/java/com/github/benmanes/caffeine/cache/FrequencySketch.java:120-135@a618bb9`.
- When other materials such as topics cite code here, write `` `[<material name>] path:line` ``.
- Cite only locations actually read at the pinned commit. If unsure of a line number, omit the line number and write the class name and method name.
- Always write the full path relative to the repository root (usually 50 to 80 characters). `check-refs` handles abbreviations in two ways: **path only without a line number** (backticked `FrequencySketch.java`) passes if the repository has a file with the same name; **with a line number** (`FrequencySketch.java:82`) must be complete, otherwise it reports "path is incomplete" and gives candidates. When the full path is too long for readability, write it once at the start of each subsection, then use "same file:82" or just the method name.

## Verifying citations

- View the directory structure: `studykit repo ls --source <material> [--path <directory>] [--depth 2]` (the pinned version's directory tree and file count per directory; do not read the working tree directly with find/ls, since that may not be the pinned version).
- Read code: `studykit repo show --source <material> --path <file> --lines A-B` (with line numbers, reading the pinned commit). Search: `studykit repo grep --source <material> --pattern <regex> [--path <directory>]`; the regex is the POSIX extended regex of `git grep -E`: Perl forms such as `(?i)` and `\d` are not supported; add `-i` for case-insensitive matching, and write `[0-9]` for digits.
- The standard for having "read" code (uniform definition): a line seen in `repo grep` output counts as read and can be cited as a single line `path:line`; before citing a range `path:start-end` or a code excerpt, you must have run `repo show` over the entire range. `check-refs` only checks whether paths and line numbers are valid, not whether they were read.
- Batch verification: `studykit repo check-refs --source <material> --file <doc>`, checking each citation for path existence and whether the line number is in range; it can also check card files' `- source:` lines. It recognizes three citation forms: backticked `path:line`, backticked path-only `path` (checks only that the path exists; if the repository has a file ending with it, it counts as an abbreviation and does not report an error), and unbackticked `path:line`. A file name alone (such as `README`), extensionless identifiers, and wildcards are not citations. Fix all problems until it passes.
- Before teaching, run `studykit repo status --source <material>`: when `drift` or `dirty_files` is not 0, remind the user "the working tree differs from the pinned commit; teaching still follows the pinned version".
- History: `studykit repo history --source <material> --path <file> [--lines A-B]`. A shallow clone has only one commit, so "evolution" cannot be taught: write "no history, not checked" in the guide, and put "whether to run `git fetch --unshallow` to fetch history" in the report; `study` asks the user. Do not do it yourself, and do not wait for the user's answer inside isolated stages.

## Preview

- Replace the chapter map with a "unit map": this unit's question, its position in the route, which units it depends on, and which modules to read.
- Add one prediction question to the diagnostic questions: "Where do you think the entry point is / which classes will be traversed / why is this structure needed?"
- Checkpoints: places where repository docs, comments, or blogs/books the user brings may disagree with the code; the code itself is not a checkpoint.
- Duration: about 10 to 20 minutes per station, adjusted upward for mechanism units.

## Teach

Executed by `stage code-teach`; points come from each station's "Points" list in the guide. **The seven layers taught thoroughly at each station**: the first two are mandatory; the last five are taught as the station's actual content warrants; if there is nothing to teach, say "none in this station".
1. **Purpose**: what problem this code solves, in one sentence.
2. **Mechanism**: how it does it branch by branch, walking through a set of concrete inputs and a worked table; use ASCII diagrams for memory layout or state changes.
3. **Why**: design motivation and constraints (performance, concurrency, memory, compatibility), based on comments, design docs, papers, and commit messages.
4. **Counterfactual**: if this part were removed or replaced with a naive approach, in what specific scenario would it fail or slow down.
5. **Boundaries and failure modes**: overflow, concurrency races, null values, resizing, failure paths, and how the code handles them.
6. **Cost**: time and space complexity, lock contention, allocation and GC pressure.
7. **Evolution**: why it became what it is now.

Principle first: when the mechanism has an established theory, the first station teaches the principle first, then maps concepts one by one to the code and points out where the implementation differs from the paper. When the user says "main line only", teach only the first two layers and list the rest as a to-explore checklist.

Each code excerpt is at most 15 lines and marks key lines. Distinguish **facts** (read from the code, with `path:line`) from **inferences** (design intent, marked with confidence). When a book or blog description of the implementation conflicts with the code, the code prevails; record it in that material's errata table.

## Quiz

Question count is based on the number of core concepts (1–2 questions per core concept, merging and deduplicating sticking points / wrong answers / errata), and does not exceed the `quiz_questions` cap (default 10); there is no fixed count, and 1–3 questions is normal for short content. Question stems may include code snippets (no more than 15 lines, with `path:line`); question types focus on the layers taught thoroughly: predict the result given a state, order calls, "what happens if this line is deleted", "what concurrency problem can occur", "why not use a simpler approach", "does this claim match the code". Do not test line numbers or memorizing full signatures. When grading, verify answers with `studykit repo show`.

## Notes

Template `references/templates/notes/repo.md` (source reading notes): organize the seven-layer points by station, keep at least one worked table and the invariants, and mark confidence on design intent. Permanent notes state claims at the design-principle level, without line numbers.

## Cards

Reference cap: 80% of the `cards_per_unit` cap (default 20); no lower bound, quality over quantity. Test "who is responsible for X, why it was designed this way, what happens if it is removed, key invariants, how boundaries are handled", not line numbers or full signatures. `source` uses the card format above; during audit run `studykit repo check-refs`.

## Time sensitivity and versions

Code at the pinned commit is fact; the time-sensitivity issue is "how far this version is from the version the user actually uses". Record the version and commit date on import; when the version the user cares about (e.g. 3.1.8 in production) differs from the pinned version, point out the differences during teaching. To switch versions, re-import as a new material; do not change the existing material's `commit`.
