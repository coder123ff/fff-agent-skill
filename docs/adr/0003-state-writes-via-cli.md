# Learning state is written only through the CLI

A unit's **status** (the status, mode and quiz columns in `progress.md`) may only be changed with `studykit progress set`; skills never edit the table by hand. Transition rules (advance one step, roll back to redo, skip from any status, restore before studying a skipped unit) live in `progress.py`. When a transition is rejected, follow the prompt to go through the right step; `--force` is only for fixing bad historical data and must be noted in the log.

## Considered Options

- Let every skill edit the Markdown table directly according to documented rules: a dozen skills would each implement the same rules, drift could only be found by reading, and models easily skip steps; rejected.
- Store state in a structured file (JSON): easier for machines to read, but learners cannot easily inspect or hand-edit history; rejected. Keep the Markdown table as a readable view and centralize writes in one place.

## Consequences

- State rules are implemented once in code; `conventions.md` only describes them, and tests compare the status chain for consistency.
- Import skills still write the initial table and append rows for new units directly (new rows may only be `not-started` or `skipped`); this is the only exception.
- Adding a new status requires changing code, docs and tests in three places.
