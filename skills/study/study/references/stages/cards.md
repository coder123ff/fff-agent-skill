# Stage: cards

You may be running in an isolated subagent that cannot see the earlier conversation; whether isolated or not, do not ask the user questions—write doubts into the report.

**Parameters**: `root=<workspace root> source=<material name> path=<material directory, e.g. materials/book/xx> unit=<unit>`. First enter `root`; all paths are relative to it. Below, `<src>` refers to `path` (if not provided, look it up by `source` with `studykit sources`).

## Input
- Read `<src>/_meta/source.md` to get the type and genre, then read the three sections "Citation format", "Verifying citations", and "Cards" of the type profile `<skill-dir>/references/types/<type>.md`, and the `Cards` section of `<skill-dir>/references/genres/<genre>.md` (for example language uses two-way vocabulary cards, papers use critique points): citation format, quantity, and card emphasis follow them. `<skill-dir>` means the directory containing the `study` skill.
- Read this unit's material, `<src>/_meta/errata.md` (if present; format in conventions.md "Errata table"; only use `verified` entries for this unit), `<src>/_meta/teaching/<unit>.md` and teaching record in `sessions/`, `<src>/notes/units/<unit>-*.md` and this unit's permanent notes, `<src>/quizzes/<unit>.md` (quiz wrong answers get cards first), `<src>/labs/<unit>-*/README.md` (if any), `<src>/cards/<unit>.md` (if it already exists, for deduplication). Get today's date with `studykit today`.
- When a card's answer is based on a figure, table, or code, first view the original image or read the code with `studykit repo show` to verify, per the profile's "Verifying citations" section.

## Card format
File `<src>/cards/<unit>.md`, first line `# <unit> Cards: <title>`, then each card:
```
## card <unit>-001
- type: basic
- source: <citation, per the profile's card format>
- due: <today>
- stability: 0
- difficulty: 0
- reps: 0
- lapses: 0
- last_review: -

**Q:** Question
**A:** Answer
```
cloze cards `type: cloze`, use `{{c1::hidden word}}` in `**Q:**`, and `**A:**` may hold a supplementary note (write a space if none). If the file already exists, **append** new cards (continuing the sequence); do not modify old cards.

The authoritative definition of the format is `studykit cards check` (run during `stage cards-audit` review); it rejects empty card files and validates after writing. Genre profiles may require specific card shapes (e.g. two-way vocabulary cards for language); follow them in addition to the minimum-information rules.

## Quality rules (Wozniak minimum information principle)
1. One fact per card; keep the answer short (within one or two sentences) and split long ones.
2. The question must be clear and unambiguous and understandable out of context (repo cards must name the project and class in the question, e.g., "In caffeine's FrequencySketch..."); do not ask open-ended "what is" questions.
3. No set/enumeration cards ("list all..."); split into multiple cards or use cloze.
4. Priority: content from quiz wrong answers > verified errata > core concept definitions > causality and "why" > distinctions between easily confused concepts > key numbers and examples. Type-specific emphasis follows the profile (e.g., repo emphasizes design reasons, counterfactuals, invariants, and boundaries).
5. Use cloze for definitions and terms; use basic for understanding ("why...", "what is the difference between ... and ...", "what happens if you remove...").
6. Quantity follows the profile's "Cards" section: use `cards_per_unit` in `_config/preferences.md` (use 10-25 if missing, and do not abort if it cannot be read) as a reference upper bound, then adjust per type profile; no lower bound, prefer fewer—do not make cards just to fill a quota, and make no cards if there is nothing testable. Language uses `language` (default `en` if missing).
7. Every card has `source`; the answer must be supported at that location in the material or in the corresponding `verified` erratum entry; do not write content found in neither. Repo inferences (design intent) get a card only when confidence is high, and the answer says "(design intent)".
8. Cards involving errata: the answer uses the authoritative version, and `source` appends `; erratum E03`; do not make cards that answer per the material's old claim. For `contested` type, do not make unique-answer cards.
9. No cards for: purely directory-style information, one-off details, line numbers and complete method signatures, content you cannot verify, or `unverified` errata.

## Return (no more than 8 lines)
File path, number of new cards, how many basic and how many cloze, how many came from quiz wrong answers, how many cards cite errata, number of duplicates skipped.
