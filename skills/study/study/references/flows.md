# Import and consolidation flows

Read and executed by the `study` entry skill. Parameter conventions are in section 6 of `SKILL.md`.

## Import flow

1. **Prepare the material folder** `materials/<type>/<material-name>/` (material name uses lowercase letters, digits, and hyphens, unique within the workspace; the type directory matches the material type):
   - book: confirm the original book file is in the folder; if the user gives a path elsewhere, after confirmation **copy** the file in (do not move it or modify the original). Books awaiting import go under `materials/book/`.
   - repo: reference the local repository in place, read-only; do not copy. If only a URL is given, first ask whether the user agrees to a shallow clone into `materials/repo/<material-name>/_src/` (needs network and disk space); if agreed, pass `clone=yes`.
   - web: when creating a new collection, ask for a collection name (recommend by topic, e.g., `kafka-articles`); if a collection with a similar topic already exists, ask which one to add to.
   - topic: confirm the question the topic should answer.
2. Ask everything at once: learning goal (for repo ask "what do you want to understand", for topic ask the core question; for others ask exam / work application / interest), starting level (`beginner` / `intermediate` / `advanced`), deadline (may be none).
3. Call the import skill for that type (fork), with parameters: `root=<workspace root> source=<material name> path=<materials/<type>/<material-name>> goal=<...> level=<...> deadline=<...>`, plus type-specific parameters:
   - `study-init-book`: no extra parameters.
   - `study-init-repo`: `repo_path=<local repo path>` or `url=<URL> clone=yes`, optionally `focus=<what the user cares about>`.
   - `study-init-web`: `action=new|add url=<link>` (or `html=<saved web page file>`).
   - `study-init-topic`: `question=<question>`; when adding material, `action=add material=<newly imported material name>`.
4. Read the report and report key points and questions needing confirmation to the user (extraction quality, incomplete fetch, suggested materials to import, etc.). After confirmation, briefly tell the user the inspectional reading conclusions (what the material covers, how it is organized, the suggested learning order and units to skip), and ask whether to start the first unit.
   - web fetch incomplete: ask the user to save the web page (.html) in the browser; once you have the file, re-import it with `html=`.
   - topic has suggested materials: ask the user item by item whether to import each one; import the ones they want through this flow, then add them to the matrix with `study-init-topic action=add`.

## Consolidation flow (after user confirmation)

After the quiz is passed, only **prompt** "this unit can be consolidated: generate notes and cards?". After the user confirms, in order:
1. Call `study-notes` (fork), parameters `root=<..> source=<..> unit=<..>`.
2. After notes are generated, have the user first write a "one-sentence summary" and "my understanding" in their own words; you then supplement and correct, and edit them into the unit notes.
3. Call `study-cards` (fork), same parameters.
4. Call `study-cards-audit` (fork), same parameters. If it runs in the current context (no isolated subagent), tell the user this audit is not independent and suggest they spot-check a few cards.
5. Call `study-review`, parameters `action=queue`, to refresh the review queue.
6. Run `studykit progress set --source <material name> --unit <unit> --status consolidated`, and append `## Consolidate <unit>` to today's log (`- Notes:`, `- Cards:`, `- Audit:` lines with the notes, card count, and audit conclusion).
