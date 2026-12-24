---
name: study-cards-audit
description: "Internal skill invoked by the study router after study-cards; users do not trigger it directly. Independently audits the quality and citation accuracy of newly generated cards (for books check the original text and pages, for source code verify path:line at the pinned commit, for topics return to the cited material), and fixes them in place."
user-invocable: false
context: fork
background: false
compatibility: "Requires the CLI tool studykit (installed by study-setup with uv). The audit is only independent when running in an isolated subagent."
---

You may be running in an isolated subagent that cannot see the earlier conversation; whether isolated or not, do not ask the user questions—write doubts into the report. Audit as a critical reviewer, assuming these cards were written by someone else. **If you are the same context that just wrote these cards** (no isolated subagent), write "not an independent audit" on the first line of the report, and be extra strict about citation verification: return to the original for every card to re-find the support, and do not judge from memory.

**Parameters**: `root=<workspace root> source=<material name> path=<material directory, e.g. materials/book/xx> unit=<unit>`. First enter `root`; all paths are relative to it. Below, `<src>` refers to `path` (if not provided, look it up by `source` with `studykit sources`).

**Rule sources**: Read `<src>/_meta/source.md` to get the type, then read the three sections "Citation format", "Verifying citations", and "Cards" of the type profile `<skill-dir>/../study/references/types/<type>.md`. `<skill-dir>` means the directory containing this skill.

**Tools**: `studykit`. Run commands under `root`; when `root` is not the current directory, add `--root <root>` to every command (`cards check` and `repo check-refs` both accept it).

## Steps
1. Read `<src>/cards/<unit>.md`, this unit's material, and `<src>/_meta/errata.md` (if present; format in conventions.md "Errata table").
2. **Batch citation check** (repo and topics that cite code):
   - repo: `studykit repo check-refs --source <material name> --file <src>/cards/<unit>.md`, which checks `path:line@commit` in each card's `- source:` line. `--source` is the material name; the relative path passed to `--file` is resolved in order against the current directory, workspace root, and material folder, and `<material name>/cards/...` maps by material name—all work.
   - topic: for each cited repo material, run `studykit repo check-refs --source <repo material> --file <src>/cards/<unit>.md --tagged-only`.
3. Check each card:
   - **Citation**: per `source`, return to the original to verify the answer really has support (how to read: profile "Verifying citations": for book check `_text` or view the original page with `studykit figures show`/`page render`, for web check the snapshot or view the image with `studykit web image`, for repo read the pinned code with `studykit repo show`, for topic return to the specific location in the cited material). Cards whose support cannot be verified must be deleted or fixed.
   - **Errata**: for cards whose `source` contains `erratum Exx`, compare the `errata.md` entry: the entry must exist and its `status` must be `verified`, and the answer must match the "authority claim" (otherwise fix; if the entry does not exist or is `unverified`, delete the card). For cards whose `source` has no erratum number but whose answer matches the "material claim" of a `verified` erratum for this unit, change the answer to the authoritative version and append `; erratum Exx` to `source`. `contested` entries should not have unique-answer cards.
   - **Minimum information**: does each card test only one fact; is the answer too long; is it an enumeration card; does a repo card test line numbers or a complete signature (should be changed to test design reasons or behavior).
   - **Ambiguity**: can the question be answered uniquely out of context; does the cloze have multiple reasonable fills; does a repo card name the project and class.
   - **Duplicates**: is it substantively the same as another card in the same file.
4. Handling:
   - Fix minor issues in place (keep `id` and scheduling fields).
   - Split oversized cards into multiple cards (new card `id` continues the end of the sequence, with initial scheduling fields: `due` today, `stability: 0`, `difficulty: 0`, `reps: 0`, `lapses: 0`, `last_review: -`).
   - Delete unsupported or duplicate cards.
   - **Do not change scheduling fields of cards with `reps > 0`**; their content may only be corrected for errors.
5. Format self-check: `studykit cards check <src>/cards/<unit>.md [--root <root>]`. It is the authoritative definition of card format: ids unique, shaped `<unit>-NNN` with prefix matching the filename, all 8 metadata fields present in fixed order (type source due stability difficulty reps lapses last_review), dates and numbers valid, Q/A and cloze markers present. Fix until it passes; step 2's citation check must also be rerun to pass before reporting.

## Return (no more than 10 lines)
Whether the audit was independent, cards checked, number rewritten, number split, number deleted and main reasons, citation check result, and ids of cards still in doubt that need the user's review.
