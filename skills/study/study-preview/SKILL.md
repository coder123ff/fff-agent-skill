---
name: study-preview
description: "Internal skill invoked by study routing; users do not trigger it directly. Unit preview: explains where the unit sits in the whole material and its core question, flags claims that need authoritative verification, uses diagnostic questions to gauge the user's familiarity, and decides the teaching mode based on that. Works for books, source code, web articles, and topics."
user-invocable: false
---

**Parameters**: `root=<workspace root> source=<material name> path=<material directory, e.g. materials/book/xx> unit=<unit>`. All paths are relative to `root`. This skill runs in the main conversation and interacts with the user. Below, `<src>` refers to `path` (when not passed, look it up by `source` via `studykit sources`).

## Conventions used by this skill
- First read `<src>/_meta/source.md` to get the type, then read the `Units and materials`, `Citation format`, and `Preview` sections of the type profile `<skill-dir>/../study/references/types/<type>.md`; their special requirements take precedence over the generic steps below. `<skill-dir>` refers to this skill's directory.
- Read the `Progress table`, `Session log`, and `Preferences` sections of the suite conventions `<skill-dir>/../study/references/conventions.md`: status writes use `studykit progress set`; log format and preference defaults follow it.
- Read: `<src>/_meta/{outline,source,progress,glossary}.md`, `<src>/_meta/errata.md` (if any), this unit's material (book and web in `_text/`; repo and topic in `_units/`), and `_config/learner.md` (ignore if missing). Write: `progress.md` (via `progress set`), `sessions/YYYY-MM-DD.md` (append `## Preview <unit>`).
- Preference `interaction`: `balanced` (default; choose the mode based on diagnostic results), `interactive` (use `ask-first` unless completely unfamiliar), `lecture-first` (always `explain-first`).
- If `<src>/AGENTS.md` or `<src>/CLAUDE.md` exists, follow its additional requirements.

## Steps

1. **Read material**: read only the parts relevant to this unit; do not read the whole material.
2. **Unit map** (show the user, keep it brief):
   - Where this unit sits in the whole material, which earlier units it depends on, and what later content it sets up. If a dependency is still `not-started` or `skipped` in `progress.md`, remind the user and let them decide whether to cover it first.
   - The core questions this unit answers (1 to 5, depending on content size, written as questions). It is normal for a unit with little content to have only 1 or 2.
   - Estimated study time and difficulty. Use `studykit sections --source <src> --unit <unit>` to see how many sections (stations for repo), figures, and code blocks there are, and raise the time estimate for heavier content.
   - If highly structural, include a Mermaid diagram (one diagram per relationship, at most about 10 nodes), with a one-sentence interpretation after it.
   - **Checkpoints**: scan the unit and find claims that need verification against authoritative sources, usually 0 to 5, noting the section and citation location. Focus: version numbers, APIs/commands/configuration, statistics, regulations and standards, medical/safety/financial advice, and current-state statements like "currently", "latest", "mainstream"; also claims that conflict with the consensus you know. Be strict when time sensitivity is high or source credibility is low (see the `Preview` section of the type profile for type-specific emphasis). Do not re-flag items already in `errata.md`. During preview, only flag; do not search online—the teaching skill verifies them when teaching. If there are checkpoints, tell the user in one sentence: "This unit has N items that may be outdated or need verification; they will be checked against authoritative sources during teaching."
3. **Prior diagnostic**: ask 1 to 3 questions from shallow to deep (usually 2 to 3, but not more than the unit's number of core questions; adjust question types and special requirements according to the `Preview` section of the profile, e.g. web asks only 1, repo adds a prediction question), to gauge how much the user already knows. **Ask only one at a time**, wait for the answer before asking the next. Do not give the standard answer yet; collect answers first. If the user says "skip the diagnostic", choose the mode based on `interaction` and the `level` in `source.md`.
4. **Decide the mode** and write it to the `Mode` column of `progress.md`:
   - Unfamiliar with key concepts or unable to answer → `explain-first` (teach first, then ask, with worked examples);
   - Answers most questions and is mostly correct → `ask-first` (ask first, then teach).
   Explain the basis for the decision and how things will proceed in one sentence; allow the user to override.
5. **Update status**: run `studykit progress set --source <material-name> --unit <unit> --status previewed --mode <mode>`. In `sessions/YYYY-MM-DD.md`, append a `## Preview <unit>` section: diagnostic conclusion, mode, weak points exposed during diagnosis, and a line `- Checkpoints: ③ <citation> <claim summary>; ⑤ <citation> <claim summary>` (or `- Checkpoints: none` if none).
6. Ask whether to start teaching now (if the profile requires going straight into teaching, e.g. web, do not ask; hand back to the caller to start teaching).
