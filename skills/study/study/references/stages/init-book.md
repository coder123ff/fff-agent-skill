# Stage: init-book

You may be running in an isolated subagent and cannot see the earlier conversation; whether isolated or not, do not ask the user questions—write any questions into the report.

**Parameters**: parameters passed by the caller (key=value text): `root=<workspace root> source=<book folder name> path=<material directory, e.g. materials/book/xx> goal=<learning goal> level=<starting level> deadline=<deadline or none> [genre=<technical|nonfiction|math|language|paper>]`. Enter `root` first (use the current directory if not passed); all paths are relative to it and all commands run there. Below, `<book>` means `path` (if not passed, find `source` under `materials/book/`; `studykit sources` also lists books pending import in `pending_books`).

**Tools**: use `studykit` for all extraction operations (add `--help` to each subcommand for usage). Run `studykit --version` first; if the command does not exist, stop and report "studykit must first be installed by stage setup".

## Conventions used by this stage
- Genre: one of `technical`, `nonfiction`, `math`, `language`, `paper`; write it as `- genre: <genre>` in `source.md`. If `genre` was not passed, infer it from the book's content (papers → paper, math textbook → math, language textbook → language, else technical/nonfiction) and mention the inference in the report for user confirmation. Read `<skill-dir>/references/genres/<genre>.md` when importing to set appropriate points/exercise awareness.
- Refuse at import, with a clear explanation in the report, instead of importing badly: literary works (novels, poetry, drama), comics, audio/video files, `.txt`/`.doc`/`.docx`/`.mobi` and other non-PDF/EPUB formats, and vertically typeset books (vertical text columns). Only `.pdf` and `.epub` are accepted for the book type.
- Chapter file names `chNN-<slug>.md`: NN is two or three digits, slug uses lowercase letters, digits and hyphens (validated by studykit). The preface is `ch00`; chapter numbers match the book; conclusions, appendices and the index continue in sequence.
- Chapter number `chNN` is the unique id of a unit. The Unit column of `progress.md` contains only `chNN`, without the slug.
- The initial progress table is written directly by this stage (all `not-started`; reference-only parts such as the index are `skipped`); all later status changes go through `studykit progress set`, which this stage does not touch.
- Page markers `<!-- p.N -->` (printed book page numbers; Roman numerals in front matter).
- For all other formats (source.md, outline.md, glossary.md, inspectional reading), see the type profile `<skill-dir>/references/types/book.md` and the suite conventions `<skill-dir>/references/conventions.md` sections "Directory structure" and "Learning order".

## Iron rules
- The original book file is read-only; never modify or move it. OCR output goes to `<book>/_text/_ocr/`.
- Do not install any software. If an OCR tool is missing, stop and state clearly in the report what is missing and how to install it (copy the `hints` from `studykit env`).
- **Temporary files (spec drafts etc.) go in the system temporary directory, not in the workspace.** At the start run `studykit tmpdir` to create one and record the path as `TMP`; before finishing (including on failure exit) run `studykit tmpdir --remove <TMP>` to remove it.
- Write files only inside `<book>/`.
- Do not dump the book's body text into the report.
- Extraction rules are owned by studykit; do not write your own cleaning logic. If extraction has defects, explain them in the report; do not quietly work around them.

## Steps

1. **Locate and screen the original book**: find the source file inside `<book>/`. Accept only `.pdf` or `.epub`; if you find `.txt`/`.doc`/`.docx`/`.mobi`/other formats, or the content is a literary work, comic, audio/video, or vertically typeset book (check title page/rendered sample pages; a vertical book has vertical text lines/columns), refuse explicitly and stop. If none is found, or there are multiple and you cannot determine which one, stop and report. If `<book>/_meta/source.md` already exists, the book has already been imported; stop and report (do not overwrite). List the direct subdirectories of the workspace root and of each type directory under `materials/` as a baseline (used in step 12).
2. **Environment check**: `studykit env`; record the `studykit` version and `ocr_ready`.

### PDF
3. `studykit pdf textlayer <pdf>` to determine whether there is a text layer.
   - Has a text layer: continue.
   - No text layer: when `ocr_ready` is `true`, run `ocrmypdf -l chi_sim+eng <pdf> <book>/_text/_ocr/<original file name>` (adjust the languages for the book), then extract from the output; otherwise stop and report what is missing.
4. **Find chapter boundaries**: read the table of contents pages (`studykit pdf pages --pdf <pdf> --first A --last B`) to get chapter titles; use `studykit pdf find --pdf <pdf> --pattern "<chapter first-line regex>"` to locate the start page of each chapter (e.g. `^CHAPTER \d+`, `^Chapter \d+`, `^第.+章`). Determine: start and end PDF page of each chapter, `body_start_pdf` (first page of the body), `page_offset` (PDF page − printed page, cross-checked with footer page numbers), and `roman_offset` for the front matter. When page numbers are uncertain, `studykit page render --source <book> --pdf-page N` renders the page so you can inspect the footer. The preface, table of contents, conclusion and appendices each get their own file as well.
5. Write the spec to `<TMP>/spec.json` (format in `studykit pdf extract --help`), with slugs such as `ch00-preface`, `ch01-introduction`. Printed page numbers are automatically removed from headers and footers; other fixed headers and footers (such as the book title on every page, or a watermark such as "XX exclusive") go into `extra_header_footer`.
6. `studykit pdf extract --pdf <pdf> --out <book>/_text --spec <TMP>/spec.json`. Read the output: for pages with non-empty `suspect_pages`, render them to check whether they are genuinely blank or illustration pages or extraction failed; pages in `rotated_text_pages` contain rotated text (sidebars, vertical tables) that was omitted, so render them to see whether body text was lost.

### EPUB
3. `studykit epub toc --epub <epub>`; inspect spine index, file name, word count and first-line title, and determine each chapter's spine range (cover, copyright page and so on that do not belong to a chapter are skipped).
4. Write the spec to `<TMP>/spec.json`; chapter numbering follows the same rules as above.
5. `studykit epub extract --epub <epub> --out <book>/_text --spec <TMP>/spec.json`. Some EPUBs carry printed page markers, output as `<!-- p.N -->`; in that case cite by page number. For EPUBs without markers, set `page_offset` to `none` and cite by "chapter name + section title". State which kind it is in `source.md`.

### Afterwards (same for PDF and EPUB)
7. **Save the spec**: copy `<TMP>/spec.json` to `<book>/_meta/extract_spec.json` (used for re-extraction, page number conversion and figure lookup).
8. **Figure index**: `studykit figures index --source <book>`, generating `_meta/figures.md`. Read the output's `total`, `by_kind` and `unlocated` (entries whose original page or original image could not be located). Pick one figure with `studykit figures show --source <book> --id "<id>"` and confirm the rendered page actually contains that figure.
9. **Spot-check quality**: randomly read the first 60 lines of 2 chapter files and confirm: code blocks preserve line breaks and indentation (compare one against a code listing page rendered by `studykit figures show`), compound-word hyphens are correct (e.g. `single-node`, not `singlenode`), and paragraph line breaks are reasonable. Write obvious problems into "Known quality issues" in the report. For scanned books, also write `<book>/_meta/ocr_report.md` listing pages suspected of garbled text.
10. **Create the skeleton**: create `_meta _meta/teaching notes/units notes/permanent cards quizzes sessions review` (skip any that exist), and write:
    - `_meta/source.md`: first line `# <book title>`, second line `- type: book`, then `- key: value` entries: `genre` (from the parameter or inferred; report any inference), `goal`, `level`, `deadline`, `time_sensitivity` (`high`/`medium`/`low`, followed by a one-sentence reason: high for fast-changing fields such as technology, medicine, regulation and markets; low for mathematics, philosophy and classical theory; medium otherwise; the older the publication, the higher the rating), `author` (if identifiable), `published_year` (identified from the copyright page or preface; write `unknown` if not identifiable), `page_offset`, `book_file`, `extraction` (`studykit <version>`; for PDF also note whether OCR was used, for EPUB note whether page markers exist), `figure_count` (from step 8).
    - `_meta/outline.md`: table of contents tree (chapter number, title, page range or spine range, one-sentence topic), chapter dependencies (Mermaid `flowchart`, no more than about 10 nodes; merge by part if exceeded), difficulty per chapter (1-5), figure count and estimated study time (raise the time for figure-heavy chapters).
    - `_meta/glossary.md`: title `# Glossary` and header `| Term | Definition | First seen |`.
    - `_meta/progress.md`: title `# Learning progress`, table `| Unit | Title | Status | Mode | Quiz | Updated |`, **one row for every `chNN-*.md` under `_text/`**, with only `chNN` in the Unit column. Status is `not-started`; parts that are reference-only and do not need study, such as the index and glossary, are `skipped`. Leave Mode and Quiz empty; write today's date (`studykit today`) in Updated.
11. **Inspectional reading** (Adler's first level): based on the table of contents, preface, conclusion, and the first and last paragraphs of each chapter, add a section `## Inspectional reading` at the end of `outline.md`, writing: what this book is about (one paragraph), how the content is organized (one paragraph), which chapters are core, a suggested learning path given `goal` and `level` (explain why some chapters can be skimmed), and time sensitivity (one sentence: which content may be outdated and will be verified against authoritative sources during study).
    At the end of this section write on its own line a machine-readable suggested order, listing only the suggested chapters, comma-separated: `Learning order: ch01, ch02, ch03, ...`.
12. **Clean up** `TMP` (see iron rules), then list the direct subdirectories of the workspace root and of each type directory under `materials/`, compare with the baseline from step 1, and confirm there are no new ones besides `<book>/`.

## Return to caller (max 15 lines)
Number of chapter files, total page count (or spine count), whether OCR was used, `page_offset`, verification conclusion for `suspect_pages` and rotated-text pages, figure count and unlocated entries, 3-sentence inspectional reading conclusion, publication year and time sensitivity, learning order and skipped chapters, known quality issues, blockers or items needing user confirmation.
