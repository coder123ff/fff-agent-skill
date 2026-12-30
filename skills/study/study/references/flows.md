# Import and consolidation flows

Read and executed by the `study` router. Parameter conventions are in section 6 of `SKILL.md`.

## Import flow

1. **Check support and prepare the material folder** `materials/<type>/<material-name>/` (material name uses lowercase letters, digits, and hyphens, unique within the workspace; the type directory matches the material type):
   - Refuse unsupported material at import with an explicit explanation and stop: literary works (novels, poetry, drama), comics, audio/video, `.txt`/`.doc`/`.docx`/`.mobi` files, and vertical-layout books. Do not import first and handle badly later.
   - book: confirm the original `.pdf` or `.epub` file is in the folder; if the user gives a path elsewhere, after confirmation **copy** the file in (do not move it or modify it). Books awaiting import go under `materials/book/`. If the PDF is a scan/vertical book or literary work, refuse.
   - repo: reference the local repository in place, read-only; do not copy. If only a URL is given, first ask whether the user agrees to a shallow clone into `materials/repo/<material-name>/_src/` (needs network and disk space); if agreed, pass `clone=yes`.
   - web: when creating a new collection, ask for a collection name (recommend by topic, e.g., `kafka-articles`); if a collection with a similar topic already exists, ask which one to add to.
   - topic: confirm the question the topic should answer.
2. Ask everything at once: learning goal (for repo ask "what do you want to understand", for topic ask the core question; for others ask exam / work application / interest), starting level (`beginner` / `intermediate` / `advanced`), deadline (may be none), and **genre** (`technical` / `nonfiction` / `math` / `language` / `paper`; infer from type where obvious, e.g. repo → technical, otherwise recommend and let the user confirm; uncertain genre asks whether the material fits one of the five). For books/PDFs also confirm it is not a literary work, comic, audio/video, txt/Word/mobi or vertical book.
3. Run the import stage for that type in an isolated subagent when available, with parameters: `root=<workspace root> source=<material name> path=<materials/<type>/<material-name>> goal=<...> level=<...> deadline=<...> genre=<genre>`, plus type-specific parameters:
   - `init-book`: no extra parameters.
   - `init-repo`: `repo_path=<local repo path>` or `url=<URL> clone=yes`, optionally `focus=<what the user cares about>`.
   - `init-web`: `action=new|add url=<link>` (or `html=<saved web page file>`).
   - `init-topic`: `question=<question>`; when adding material, `action=add material=<newly imported material name>`.
   Every import stage writes `- genre: <genre>` into `_meta/source.md`, creates `_meta/teaching/`, and refuses unsupported formats if it discovers them.
4. Read the report and report key points and questions needing confirmation to the user (extraction quality, incomplete fetch, suggested materials to import, etc.). After confirmation, briefly tell the user the inspectional reading conclusions (what the material covers, how it is organized, the suggested learning order, genre used, and units to skip), and ask whether to start the first unit.
   - web fetch incomplete: ask the user to save the web page (.html) in the browser; once you have the file, re-import it with `html=`.
   - topic has suggested materials: ask the user item by item whether to import each one; import the ones they want through this flow, then add them to the matrix with `stage init-topic action=add`.

## Consolidation flow (after user confirmation)

After the quiz is passed, only **prompt** "this unit can be consolidated: generate notes and cards?". After the user confirms, in order:
1. Run `stage notes` (isolated when available), parameters `root=<..> source=<..> path=<..> unit=<..>`.
2. After notes are generated, have the user first write a "one-sentence summary" and "my understanding" in their own words; you then supplement and correct, and edit them into the unit notes.
3. Run `stage cards` (isolated when available), same parameters.
4. Run `stage cards-audit` (isolated when available), same parameters. If it runs in the current context (no isolated subagent), tell the user this audit is not independent, ensure its record says `Independent: no` and doubled sample, and suggest they spot-check a few cards.
5. Run `stage review`, parameters `action=queue`, to refresh the review queue.
6. Run `studykit progress set --source <material name> --unit <unit> --status consolidated`. The tool requires a valid, non-empty `cards/<unit>.md`; if the user chose to consolidate without cards, pass `--no-cards --reason "<reason>"` and the reason is logged. Append `## Consolidate <unit>` to today's log (`- Notes:`, `- Cards:`, `- Audit:` lines with the notes, card count, and audit conclusion).
