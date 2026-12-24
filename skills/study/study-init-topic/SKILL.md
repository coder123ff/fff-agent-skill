---
name: study-init-topic
description: "Internal skill invoked by the study router; not triggered directly by the user. Create a cross-material topic: split the question into sub-questions, find material for each sub-question among existing workspace materials, write the material matrix, unit stubs, outline and progress table, and list suggested materials to import; also add a newly imported material to the matrix."
user-invocable: false
context: fork
background: false
compatibility: "Requires the studykit CLI (installed by study-setup via uv)."
---

You may be running in an isolated subagent and cannot see the earlier conversation; whether isolated or not, do not ask the user questions—write any questions into the report.

**Parameters**: `root=<workspace root> source=<topic name> path=<material directory, e.g. materials/topic/xx> question=<core question> goal=<..> level=<..> deadline=<..>`; when adding material `action=add material=<newly imported material name>`. Enter `root` first; all paths are relative to it. Below, `<src>` means `path` (if not passed, look it up by `source` via `studykit sources`; required by the caller when creating new).

**Rule source**: read the type profile `<skill-dir>/../study/references/types/topic.md` sections "source.md", "Units and materials", "Citation format". `<skill-dir>` is the directory containing this skill.

**Tools**: `studykit sources`, `studykit sections`, `studykit repo grep/show` (when citing repository material), `studykit today`.

## Iron rules
- Write files only inside `<src>/`; do not modify any file of cited materials.
- Do not fetch material online or import new material; missing material goes only into "Suggested imports".
- Every cell in the matrix must actually have been read (for a book, the corresponding chapter in `_text`; for an article, the snapshot sections; for a repository, `repo show`), never guessed from titles.

## Steps (new)

1. If `<src>/_meta/source.md` already exists, stop and report. List the direct subdirectories of the workspace root and of each type directory under `materials/` as a baseline (used at the end).
2. **Split sub-questions**: according to the complexity of the question itself, split `question` into 1 to 8 sub-questions, one unit per sub-question; having only one sub-question is normal—do not force a split. Order concepts before implementation, consensus before disagreements; the last unit is usually "Synthesis and trade-offs".
3. **Find material**: `studykit sources` lists all materials. First read each material's `_meta/source.md` (`goal`), `outline.md` and `glossary.md` (for a repository also read `map.md`) to judge relevance. **The outline and map only state what the material itself cares about; they do not mean a mechanism is unrelated to the topic**: a material may have a goal different from the topic while a mechanism in it still serves as a contrast or counterexample, so search each material with keywords at least once (e.g. `studykit repo grep --source <material> -i --pattern "circuit|breaker"`); do not exclude a material based on its outline alone.
   Then confirm at concrete locations (each location must actually be read):
   - book: `studykit sections --source <material> --unit chNN` to find sections and page numbers;
   - web: read `_meta/articles.md` (take author, publication, source type and time sensitivity from there), then look at the snapshot's section headings;
   - repo: locations from existing unit guides (unprepared stubs have no usable locations); if none, use `studykit repo grep --source <material> --pattern <keyword>` to find candidates, then read them with `studykit repo show` and cite as `` `[<material name>] path:line` ``.
   Each sub-question should preferably have 2 or more materials with different roles (concept/implementation/opinion/data/contrast); when there is only one, still write it and explain in the report.
4. **List suggested imports**: when a sub-question has no material or only one role, write into the `## Suggested imports` section of `materials.md`: what material is needed, why, and where to get it (official documentation, a particular book, a particular repository—concrete enough to find, without fabricating URLs).
5. **Write files**:
   - Directories: create `_meta _units notes/units notes/permanent cards quizzes sessions review`.
   - `_meta/source.md`: first line `# <topic title>`, second line `- type: topic`, then `goal`, `level`, `deadline`, `time_sensitivity` (take the highest time sensitivity among the cited materials, i.e. the one needing the most careful verification), `question`.
   - `_meta/materials.md`: first line `# Material matrix`, then write the matrix and `## Suggested imports` per the profile format.
   - `_units/uNN-<slug>.md` stubs: header `# uNN <sub-question>`, `- Question:`, `- Materials:` (material name + location), `- Prep: pending`, plus a `## To prepare` section with the comparison points and disagreements expected for this sub-question.
   - `_meta/outline.md`: topic introduction, sub-question list (unit, sub-question, material count, difficulty, estimated time), sub-question dependencies Mermaid, `## Inspectional reading` (what this topic answers, the role of each material, suggested path, time sensitivity and version reminders); inspectional reading is the last section, and on its last line (also the last line of the file) write on its own line `Learning order: u01, u02, ...`.
   - `_meta/glossary.md` (title `# Glossary` and header `| Term | Definition | First seen |`; for "First seen" write the unit id).
   - `_meta/progress.md`: title `# Learning progress`, header `| Unit | Title | Status | Mode | Quiz | Updated |`, one row per unit: `| uNN | <sub-question> | not-started | | | <studykit today> |` (leave "Mode" and "Quiz" empty).

## Steps (action=add)

1. Read `materials.md`, `outline.md` and each unit stub.
2. In the new material `material`, find locations for each sub-question (same as step 3) and add them to the matrix; remove already satisfied entries from "Suggested imports".
3. For prepared units, append the new material to the `- Materials:` line and add a line `- Pending material: <material>` below the unit header (during the next preparation, `study-synthesize` merges it into the synthesis text); for unprepared units, update the `- Materials:` line directly.
4. When the new material brings new sub-questions, add units per new steps 2 and 5, and update the outline and learning order.

## Wrap-up

List the direct subdirectories of the workspace root and of each type directory under `materials/`, compare with the baseline from step 1, and confirm there are no new ones besides `<src>/` (directories created concurrently by other skills do not count; mention them in the report).

## Return to caller (max 12 lines)
Sub-question list (unit id + one sentence), material count and role for each sub-question, sub-questions with only one material, suggested materials to import (item by item, for study to ask the user), learning order.
