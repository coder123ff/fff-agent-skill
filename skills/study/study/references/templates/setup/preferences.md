# Learning preferences

Directly editable. Key names are fixed; do not add or remove them. Missing keys use the default values.

- language: en
- interaction: balanced
- daily_minutes: 30
- quiz_questions: 10
- quiz_pass_percent: 80
- cards_per_unit: 10-25
- review_session_size: 20
- repo_library:

Notes:
- `language`: language used for teaching and generated notes/cards; setup recommends the language of the conversation (default `en` if unclear).
- `interaction`: `balanced` (adapts to unit familiarity), `interactive` (more questions), `lecture-first` (explain thoroughly before asking).
- `daily_minutes`: roughly how much time per day is available for learning (minutes); used to suggest the session amount.
- `quiz_questions`: maximum number of questions in a single quiz (not a fixed count); actual questions depend on the number of core concepts in the unit; ask fewer when there is little content.
- `quiz_pass_percent`: the quiz total must reach this percentage, and no core-concept question may score 0, to pass; the same standard applies when there are few questions, rounding the required total up.
- `cards_per_unit`: reference upper limit for cards per unit (not a required target); better fewer than padding; web articles use half the limit.
- `review_session_size`: maximum number of cards per review session.
- `repo_library`: local directory (or directories, comma-separated) storing source code repositories. "Learn X source code" looks here first.
