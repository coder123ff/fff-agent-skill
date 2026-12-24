---
name: study-review
description: "Internal skill invoked by study routing; users do not trigger it directly. Aggregates due cards across materials (books, source code, articles, topics), conducts spaced-repetition review card by card and writes back scheduling state; also provides due-count statistics, review-queue refresh, unit consolidated-state sync, and batch verification of errata pending verification."
user-invocable: false
compatibility: "Requires the command-line tool studykit (installed by study-setup with uv)."
---

**Parameters**: parameters passed by the caller (in Claude Code via `$ARGUMENTS`; in other environments the `key=value` text the caller gives you):
- `root=<workspace root>`: enter it before running commands (defaults to the current directory if not passed).
- `action=review` (default): do one review session. Optional `source=<material>` (review only one material), `limit=<count>` (defaults to `review_session_size` in `_config/preferences.md`, or 20 if missing).
- `action=count`: only count due cards and return one sentence; do not review.
- `action=queue`: refresh each material's `review/queue.md` and sync units' `reviewed` status; return one sentence.
- `action=errata`: batch-verify `unverified` errata (see below); optional `source=<material>`.

This skill runs in the main conversation. Scheduling is executed by `studykit review` (FSRS algorithm, Anki's default algorithm; day-based scheduling, never calculate by hand). It finds the workspace root by walking up from the current directory to the directory containing `_config/`, so run it at the workspace root or a subdirectory; you can also pass `--root <workspace root>`. Output is consistently UTF-8 with `\n` newlines, readable directly by any shell. In JSON, `material` is the material name and `source` is the card's citation.

## action=count
Run `studykit review due --count` and return one sentence (e.g. "There are 12 cards due today, 3 of them overdue"). If none are due, return "No cards are due today".

## action=queue
1. Run `studykit review queue`.
2. Run `studykit review sync` to sync unit status (see "Unit status" below).
3. Return each material's total card count and due-today count.

## action=review

1. Fetch due cards: `studykit review due --limit <limit> [--source <material>]`. Output is a JSON list (with `material`, `file`, `id`, `type`, `front`, `back`, `source`). If there are no due cards, tell the user and finish.
2. **Interleave**: shuffle the card order so cards from different units and materials alternate as much as possible; do not show the same unit consecutively.
3. Opening sentence: N cards today, estimated time (about 1 minute per card). Then go **card by card**:
   - basic card: show only `front`. cloze card: show `front` with each `{{c1::…}}` replaced by `[…]`.
   - **Stop and wait for the user's answer** (the user can say "don't remember").
   - Reveal `back` (for cloze, reveal the hidden parts) and `source`.
   - Judge and suggest a grade: 0 forgot / 1 vague / 2 recalled / 3 easy. Explain the reason in one sentence; allow the user to override with a single number.
   - Run `studykit review grade --file <file> --id <id> --grade <0-3>` and read the returned new `due`. Pass `<file>` exactly as given in the `review due` output (e.g. `materials/book/<material>/cards/<unit>.md`).
   - Cards graded 0 are shown once more at the end of this session, without changing scheduling again.
4. After finishing:
   - Run `studykit review queue` to refresh each material's `review/queue.md`.
   - Run `studykit review sync` to sync unit status (see below).
   - Report: number of cards reviewed, count of each grade, most-forgotten concepts (list them, suggest returning to teaching or supplementing notes), distribution of due counts for the next period.
   - Append a `## Review` section to `sessions/YYYY-MM-DD.md` for each material involved.

## Unit status
Run `studykit review sync` (the tool decides using `studykit review units`'s `consolidated`, atomically written back through the progress state machine):
- All cards of the unit have intervals ≥ 21 days and the current status is `consolidated` → change to `reviewed`.
- No longer satisfied (some card was forgotten) and the current status is `reviewed` → change back to `consolidated`.
- Other statuses are untouched. Do not edit `progress.md` by hand.

## action=errata (batch-verify unverified errata)
1. Run `studykit errata list --status unverified [--source <material>]`. If empty, return "No unverified errata".
2. If there are no online tools (e.g. WebSearch/WebFetch) and the entries do not involve repo materials in the workspace, only return the backlog count and distribution; do not verify.
3. Verify each entry according to the `Authoritative verification` and `Errata table` sections of the suite conventions `<skill-dir>/../study/references/conventions.md` (apply its source ranking and `verified` threshold; `<skill-dir>` refers to this skill's directory):
   - If a high-ranking source supporting the authoritative claim is found: update the original entry (status `verified`, add source and verification date); do not add a new id.
   - If verification shows the material is actually right: update the entry to explain the conclusion, change the kind to an appropriate value, or delete the entry per the conventions (only one entry per location and claim).
   - If still unverifiable: keep `unverified` and explain in the report where you got stuck.
4. If a newly verified entry was already cited as `unverified` by existing cards or notes (previously not allowed, so theoretically none), or if cards already exist based on the old claim in the material: list the affected card ids and note files, and suggest the user run `study-cards-audit`; do not silently modify them.
5. Report: number checked, number verified, number remaining, affected cards; append a `## Review` section to `sessions/YYYY-MM-DD.md` for the materials involved, noting that this was an errata review.

## Rules
- Do not grade a card 3 directly for the user; do not give 3 without a basis in the user's answer.
- Do not calculate dates and intervals by hand; always let `studykit review` compute them.
- Review only tests card content and does not expand into new knowledge; if the user wants to dig deeper, suggest going back to teaching separately.
- If the user wants to see the original source of a card, you may show it without expanding into teaching: for books, figures use `studykit figures show` or `studykit page render` (give the image path); for repo, use `studykit repo show --source <material> --path <file> --lines <range>` to extract those lines; for web, the relevant passage from the snapshot.
