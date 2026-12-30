# Stage: quiz

**Parameters**: `root=<workspace root> source=<material name> path=<material directory, e.g. materials/book/xx> unit=<unit> [skip_audit=yes reason="..."]`. All paths are relative to `root`. This stage runs in the main conversation. Below, `<src>` refers to `path` (when not passed, look it up by `source` via `studykit sources`).

## Conventions used by this stage
- First read `<src>/_meta/source.md` to get the type and genre, then read the `Units and materials`, `Citation format`, `Verifying citations`, and `Quiz` sections of the type profile `<skill-dir>/references/types/<type>.md`, and the `Exercises`/`Quiz` sections of `<skill-dir>/references/genres/<genre>.md`: question count, question types, and grading follow them. `<skill-dir>` refers to the `study` skill directory.
- Read the `Progress table`, `Session log`, `Quiz records`, and `Preferences` sections of the suite conventions `<skill-dir>/references/conventions.md`: status writes use `studykit progress set`; other formats follow it.
- Read: this unit's material, `<src>/_meta/errata.md` (if any; format in conventions.md "Errata table", only use this unit's `verified` entries), records for this unit in `sessions/` (sticking points, to-explore items from teaching), `labs/<unit>-*/README.md` (if any; lab conclusions may be quizzed), `quizzes/<unit>.md` (if any; check previous rounds' wrong answers), and `_config/preferences.md`. Write: `quizzes/<unit>.md`, `progress.md` (via `progress set`), `sessions/YYYY-MM-DD.md` (append `## Quiz <unit>`).
- Preferences (use defaults when missing, continue silently): `quiz_questions` defaults to 10 (maximum number of questions in a session, not a fixed count); `quiz_pass_percent` defaults to 80.

## Writing questions
**List core concepts first**: from the unit's core questions, outline, teaching/preview records, and material, list the core concepts (concepts the unit's core questions depend on and concepts later units depend on, not all points). It is normal for a unit with little content to have only 1 or 2 core concepts.

**Question count**: write 1 to 2 questions per core concept (one testing understanding, plus one testing application or causality when content supports it); add independent concepts from sticking points, previous-round wrong answers, and verified errata (merge the same concept; do not repeat questions). Total questions must not exceed `quiz_questions` (default 10); there is no fixed count or lower bound—1 to 3 questions is also fine for little content; do not pad. If the number of independent concepts to cover exceeds the limit, prioritize "sticking points/wrong answers > verified errata > general coverage" and leave the rest for teaching or review; do not force them in.

**Choose levels naturally**: do not allocate Bloom levels by fixed proportions; label levels according to content. When content supports it, include at least 1 question testing application, causality, or counterfactuals; evaluation and creation only when naturally appropriate, otherwise omit.

**Mark core questions**: mark questions testing core concepts as core; the count follows the number of core concepts naturally, with no fixed quota. The core-question list is fixed before administering the quiz and is not adjusted after grading.

**Retesting and error correction**: retests must cover concepts from the previous round's wrong answers and sticking points; prefer new phrasings or situations; when content is thin, keeping the original question or changing only the wording is allowed—completely unseen new questions are not required. Do not copy original text directly into questions. If this unit has `verified` errata, their independent concepts must be covered by questions; `contested` entries only test "each side's view and basis", not a single answer.

For questions that need a figure or code, redraw the figure (Mermaid/ASCII) or paste the code snippet into the question stem so the user does not need to look at the original; before writing questions, look at the original figure or read the code via `studykit repo show` per the `Verifying citations` section of the profile, to ensure questions and answers match the original.

## Administering
**Ask one question at a time**, waiting for the user's answer. Do not tell the user which questions are core. Give no hints unless the user explicitly asks for help (a question where help was given caps at 1 point). Grade against the original text (use `studykit repo show` to check repo code), scoring 0 / 1 / 2:
- 2: complete and correct points
- 1: partially correct or vague
- 0: wrong or no answer

After grading each question, give: score, what was right, what was missing or wrong, and the citation (in the profile's citation format). **Immediately append that question's row to the current round table in `<src>/quizzes/<unit>.md`** (question, answer summary, score, source) before asking the next question, so an interrupted quiz loses nothing.

Questions involving errata take the authoritative claim from `verified` errata. If the user answers using the old claim in the material: point out the difference and the erratum id, give at most 1 point for that point, note "using old material claim" in the "Answer summary", and write the original location plus `; erratum E03` as the citation.

## Results and gate
After all questions, compute: score rate = total score ÷ (2 × number of questions); required total to pass = ceil(`(quiz_pass_percent / 100)` × 2 × number of questions), e.g. 80% with 5 questions (max 10) needs ≥ 8.
- **Passed**: total ≥ required total and no core question scored 0.
- **Failed**: list weak points and corresponding sections (stations for repo), suggest going back to teaching for those sections, then retest. Do not advance.

## Recording
1. `<src>/quizzes/<unit>.md` (create if absent, title `# <unit> Quiz: <title>`): append a round `## Round k (YYYY-MM-DD)` with table `| # | Level | Core | Question | Answer summary | Score | Source |` (Core `yes` or blank). **Write each question row immediately after grading it** (see Administering), not in one batch at the end. After the last question append `Total: <score>/<max>`, `Result: passed|failed`, and `Wrong: ...` (wrong-answer list). Do not overwrite existing rounds. `studykit progress set` gates on the latest round's `Result: passed`.
2. Run `studykit progress set --source <material-name> --unit <unit> --status <quizzed|taught> --quiz <this round's percentage>`: use `quizzed` if passed, `taught` if failed (same status update, writing only the quiz column). Entering `quizzed` requires the latest audit record to be `passed`; if the caller passed `skip_audit=yes reason="..."` (for example user chose to skip the audit or old material has no checklist), add `--skip-audit --reason "..."` to the command so the skip is logged. Never fabricate an audit record.
3. Append `## Quiz <unit>` to `sessions/YYYY-MM-DD.md`: score, pass/fail, concepts involved in wrong answers, next step.
4. After passing, only prompt "This unit can now be consolidated"; **do not** generate notes and cards yourself—`study` does that after user confirmation.
