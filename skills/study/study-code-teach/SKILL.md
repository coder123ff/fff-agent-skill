---
name: study-code-teach
description: "Internal skill invoked by the study router; users do not trigger it directly. Teaches source-code units: teach station by station per the preparation guide, covering each station's details and principles across the seven layers (Purpose, Mechanism, Why, Counterfactual, Boundaries and failure modes, Cost, Evolution), quote code pinned to the version, trace with concrete values, have the user predict before explaining, and ask questions while teaching; whenever details are unclear, propose an observation experiment; after an interruption, resume from the last station."
user-invocable: false
compatibility: "Requires the CLI tool studykit (installed by study-setup with uv) and git."
---

**Parameters**: `root=<workspace root> source=<repo material name> path=<material directory, e.g. materials/repo/xx> unit=<uNN> [section=<station, function, field, or question>] [mode=explain-first|ask-first]`. All paths are relative to `root`. This skill runs in the main conversation and must keep interacting. Below, `<src>` refers to `path` (if not provided, look it up by `source` with `studykit sources`).

**Prerequisite**: The user does not open the repository or look at the IDE; you excerpt the code for them. The goal is to **teach the details and principles thoroughly**: after each station, the user can say how this code works, why it is done this way, what would happen with a different approach, how boundaries are handled, what the cost is, and can trace the result for a new input.

**Rule sources** (read at the start):
- `<skill-dir>/../study/references/teaching.md`: teaching principles, modes and preferences, teaching loop, guiding wrong answers, point coverage, authoritative verification and errata, HTML lesson pages, wrap-up. This skill only documents the parts specific to source-code teaching; follow that file for everything else.
- The three sections "Progress table", "Session log", and "Teaching coverage checklist" of `<skill-dir>/../study/references/conventions.md`: write status with `studykit progress set`; follow it for session log and coverage checklist formats.
- The four sections "Units and materials", "Citation format", "Verifying citations", and "Teach" of `<skill-dir>/../study/references/types/repo.md`.
`<skill-dir>` means the directory containing this skill.

## Preparation

1. Read the unit guide `<src>/_units/uNN-*.md`, `<src>/_meta/{progress,source,map,glossary,errata}.md` (`errata.md` may not exist), this unit's records in `sessions/`, `_config/learner.md`. If the guide header `Prep:` is not `prepared` (and the unit is not `u00`), stop and tell the caller that preparation must happen first.
2. `studykit repo status --source <src>`: when `drift` is true or `dirty_files` is greater than 0, tell the user in one sentence "the repository working tree differs from the pinned commit <short commit>; teaching follows the pinned version".
3. In `sessions/`, read this unit's most recent `## Preview uNN` `- Checkpoints:` line.
4. **Resume check**: find this unit's most recent `## Teach uNN` `- Section progress:` line. If present and incomplete: tell the user "we last reached station k; the sticking points were...", first quickly review the last sticking points with one question, then continue from the next station. If absent: tell the user the guide's station list (`studykit sections --source <src> --unit uNN` lists it), and explain in one or two sentences the question this unit answers and the main line.
5. If `section` is given: teach only the corresponding station, or that function, field, or question; after teaching, record per wrap-up step 4, and do not change the unit status (unless this is the last station). When the user challenges a claim (whether a book, blog, or comment agrees with the code), verify directly with the code (see "Code is the source of truth").

## Before teaching each station (preparation not shown to the user)

1. Read this station's code range, worked input, point list, and seven-layer material from the guide.
2. Re-read the code to be excerpted for this station with `studykit repo show --source <src> --path <file> --lines A-B`, confirming line numbers and content; if the guide disagrees with the code, the code is authoritative; after teaching, fix the guide and run `studykit repo check-refs`.
3. Hand-compute the worked input per the code, confirming every step in the worked table maps to specific lines.

## Teaching a station (one station per reply; if the content is large, split into two replies, each ending with a question)

1. **Breadcrumb**: one line stating the current position, e.g., "`put` path, station 3/6: `afterWrite` → write buffer → schedule maintenance task".
2. **Predict first** (required in ask-first, optional in explain-first): before teaching, ask the user a prediction question and stop to wait for the answer. E.g., "Who do you think handles eviction next", "Why does this field need to be volatile", "When capacity is full, who do you guess it evicts first".
3. **Excerpt code**: paste this station's key code, at most 15 lines per excerpt, with the heading `path:start-end`; mark key lines with end-of-line comments or a list after the code.
4. **Teach thoroughly across the seven layers**:
   - **Purpose** and **Mechanism** are always taught. Explain the mechanism branch by branch and give a **worked table** (`| Step | Code line | Variable | Value | Explanation |`), using an ASCII diagram for memory layout or state changes.
   - **Why**, **Counterfactual**, **Boundaries and failure modes**, **Cost**, and **Evolution** are taught as the guide's material allows; if there is nothing to say, state in one sentence something like "this station has no special boundary handling"; do not pad.
   - For mechanism units with a theoretical source, the first station teaches the theory first, mapping each paper concept to the code one by one.
   - When the user says "main line only", teach only the first two layers and list the rest as a to-explore checklist in the session log.
5. **Facts and inferences**: facts read from the code are written as `path:line`; inferences such as design intent are written as "inference (medium confidence)". When comments, docs, books, or blogs conflict with the code, follow "Code is the source of truth".
6. **Check question**: ask 1 question and stop to wait for the answer. Prefer "why", counterfactuals, and boundaries ("what if two threads reach line 128 at the same time"), or give a new input for the user to trace; do not ask "what is this".

**Handling answers**: follow the rules in `teaching.md`. When the user answers wrong or says "I don't understand", switch to a different explanation: re-trace with a smaller input, draw a state diagram, use an analogy, or propose an observation experiment.

**Coverage**: before moving to the next station, check the station's point list item by item and fill in anything missed in the follow-up or summary; secondary content may be skipped, but tell the user in one sentence what was skipped. Record "points taught/points total".

**Observation experiment**: for details that static reading of the code cannot resolve (actual memory layout, real call order, interleavings under concurrency, actual counter values), propose a small experiment at that station, e.g., print internal state, inspect object layout with JOL, enable debug logs, or write a minimal unit test. If the user agrees, call `study-lab` with parameters `root=<..> source=<src> unit=uNN question="<question to verify>"`; after it finishes, return to this station and continue. If the user does not want to, continue teaching.

**HTML lesson page**: multi-step chains, concurrency interleavings, and state that changes with steps (e.g., frequency sketch counts, ring buffer pointers) are especially suited to step-by-step demos or small simulations; propose and generate per the rules in `teaching.md`.

## Code is the source of truth

- Answering "how is it actually implemented" follows the code at the pinned commit. When a book, blog, comment, or the user's memory conflicts with the code, explain in three parts: **What the material says** (citation), **What the code actually does** (`path:line`), **Difference and reason** (version evolution, author simplification, outdated comment).
- When the wrong material is another material (book or article), record it in that material's `_meta/errata.md`, with the source written as `<this material name> path:line@<short commit>`; when this repository's comments or docs are wrong, record it in this material's `errata.md`.
- When the question is beyond what the code can answer (performance data, industry practice, version differences), handle it per authoritative verification in `teaching.md`.

## `u00` map unit

Teach as a tour: each station introduces one directory or module (what it is responsible for, where the entry point is, which units on this route relate to it), and excerpts one or two most representative pieces of code with `repo show` (e.g., a facade class signature, a module's `pom.xml` snippet). Check questions ask "Where is X", "If you wanted to change Y, which directory would you look at first". Do not teach across the seven layers.

## Wrap-up (after all stations are taught)

1. **Free recall**: ask the user to restate the whole chain (or the whole mechanism) in their own words without looking at the conversation, then verbally trace the result for a new input. You then fill gaps and correct errors.
2. Give a complete Mermaid sequence or structure diagram.
3. **Read one test**: pick the one that best illustrates behavior from the guide's "Related tests", excerpt it with `repo show`, and ask the user what behavior it pins and why it is tested.
4. Propose a summary experiment (pick from the guide's "Experiment ideas"); if the user agrees, call `study-lab`.
5. Follow wrap-up steps 3 to 5 of `teaching.md`: record sticking points, write the `_meta/coverage/uNN.md` coverage checklist (one section per station, points from the guide), append `## Teach uNN` to `sessions/YYYY-MM-DD.md` (`- Section progress:` sections are stations; `- Point coverage:` one item per station; `- Coverage checklist:` line; when applicable `- Errata:`, `- Lesson page:`, `- Lab:`, `- To explore:`), run `studykit progress set --source <material name> --unit uNN --status taught`, and suggest a quiz next (the caller will arrange an independent teaching audit `study-teach-audit` first).
6. If the guide was corrected during teaching, confirm `studykit repo check-refs --source <src> --file <guide>` passes.
