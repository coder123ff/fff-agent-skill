---
name: study-teach
description: "Internal skill invoked by the study router; users do not trigger it directly. Teaches text-based units (book chapters, web articles, topic sub-questions): teach each section thoroughly and cover all points in the material, ask questions as you teach, and end with retrieval practice; for books, view the original page and redraw figures and tables; for articles, evaluate the author's claims in each section; for topics, teach by comparing materials; verify against authoritative sources when needed and record errata; optionally generate an HTML lesson page for complex chains; after an interruption, resume from the last section. Use study-code-teach for source-code units."
user-invocable: false
---

**Parameters**: `root=<workspace root> source=<material name> path=<material directory, e.g. materials/book/xx> unit=<unit> [section=<section or concept>] [mode=explain-first|ask-first]`. All paths are relative to `root`. This skill runs in the main conversation and must keep interacting. Below, `<src>` refers to `path` (if not provided, look it up by `source` with `studykit sources`).

**Prerequisite**: The user may not read the original at all; the material is handed to you. So teaching must cover all points, and you must view figures yourself and redraw them for the user; never say "look at the figure in the original".

**Rule sources** (read at the start):
- `<skill-dir>/../study/references/teaching.md`: teaching principles, modes and preferences, teaching loop, guiding wrong answers, point coverage, authoritative verification and errata, HTML lesson pages, wrap-up. This skill only documents the parts specific to text-based units; follow that file for everything else.
- Read `<src>/_meta/source.md` to get the type (`book`, `web`, or `topic`; if it is `repo`, stop and tell the caller to use `study-code-teach`), then read the four sections "Units and materials", "Citation format", "Verifying citations", and "Teach" of the type profile `<skill-dir>/../study/references/types/<type>.md`.
`<skill-dir>` means the directory containing this skill.

## Conventions used by this skill
- Read the four sections "Progress table", "Session log", "Teaching coverage checklist", and "Errata table" of `<skill-dir>/../study/references/conventions.md`: write status with `studykit progress set`; follow it for session log and coverage checklist formats.
- Read: this unit's material (book and web in `_text/<unit>-*.md`, topic in `_units/<unit>-*.md`), `<src>/_meta/{progress,source,glossary,errata}.md` (`errata.md` may not exist; for book also read `figures.md`), this unit's records in `sessions/`, `_config/learner.md`. Write: `progress.md` (via `progress set`), `glossary.md`, `errata.md`, `_meta/coverage/<unit>.md`, `lessons/`, `sessions/YYYY-MM-DD.md` (append `## Teach <unit>`).
- Write citations per the profile's "Citation format".
- Tools: `studykit` (`sections`, `today`, `progress set`; for book also `figures show`, `page render`; for web also `web images`, `web image`; to verify implementation details use `repo show/grep --source <repo material>`), run under `root`.

## Preparation
1. Read this unit's material and the files above. If a topic unit's header `Prep:` is not `prepared`, stop and tell the caller that preparation must happen first.
2. In `sessions/`, read this unit's most recent `## Preview <unit>` `- Checkpoints:` line and note which sections need verification.
3. Run `studykit sections --source <src> --unit <unit>` to get the sections and each section's citation range, figures, tables, code blocks, and footnote count. If a book's `_meta/figures.md` does not exist, first run `studykit figures index --source <src>`.
4. **Resume check**: in `sessions/`, find this unit's most recent `## Teach <unit>` `- Section progress:` line.
   - Present and incomplete: keep that section list, tell the user "we last reached section k; the sticking points were...", first quickly review the last sticking points with one question, then continue from the next section.
   - Absent: split into teaching sections using the "Teach" section of the type profile, first tell the user the section list so they know the route.
5. If `section` is given: teach only that section or concept; after teaching, record per wrap-up step 4 of `teaching.md`, and do not change the unit status (unless this is the last section). If the user asks "is this outdated / is this correct", directly perform authoritative verification on that claim, then continue teaching.

## Before teaching each section (preparation not shown to the user)
1. **Point list**: read this section's source text and list all points per the "Teach" section of the type profile.
2. **View figures**:
   - book: when this section has figures, tables, or listings, run `studykit figures show --source <src> --id "<ID>"` for each (add `--pages 2` if it spans pages), and open the PNG with an image-reading tool; where the text layer is unclear use `studykit page render --source <src> --page <printed book page>`. Note information present in the figure but not in the text; those are points too. If a figure conflicts with the text, follow the figure and authoritative sources.
   - web: when this section has images, find the numbers with `studykit web images`, fetch the image with `studykit web image --n K`, and open it.
   - If you cannot view an image (the agent has no image-reading capability or fetching fails), tell the user "I can only redraw this figure from the text description"; do not pretend you saw it.
3. **Code**: paste verbatim from the material (indentation preserved); for book, compare with the page image; if you find an extraction error, the page is authoritative and tell the user.

## Teaching a section
Teach per the teaching loop in `teaching.md`, one section per reply. Type-specific teaching:
- **book**: when teaching a figure, redraw it with Mermaid (structure, flow), an ASCII diagram (memory layout, bitmap, timeline), or an HTML lesson page, labeling the figure number and book page (e.g., "Figure 2.2, p.9"); convert tables to Markdown tables; paste code listings as code blocks and explain the key lines.
- **web**: after each section, before the check question, evaluate the section's key claims in one or two sentences: `verified` (consistent with official docs, specs, or source code; include the source), `opinion only` (the author's experience or preference), `problematic` (outdated, incorrect, or imprecise; handle per authoritative verification in `teaching.md` and record an erratum). When the workspace has corresponding repo material, prefer `studykit repo show/grep` to compare the code.
- **topic**: at the start of each section, first ask the user to predict whether the materials will agree, then teach as "what each material says → comparison → synthesis", citing the specific location in each specific material. When a disagreement in the "To verify" section of the synthesis text comes up, perform authoritative verification; when you judge a cited material wrong, record it in **that material's** `_meta/errata.md`, not in the topic.

## Wrap-up
Follow the wrap-up in `teaching.md` (including writing the `_meta/coverage/<unit>.md` coverage checklist and `progress set --status taught`). For web add one step after free recall: ask the user how far this article can be trusted and which parts need other materials to supplement, then you supplement. After everything is taught, tell the caller: before the quiz, an independent teaching audit (`study-teach-audit`) will run first.
