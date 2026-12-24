---
name: study-synthesize
description: "Internal skill invoked by the study router; not triggered directly by the user. Preparation for topic units: read the relevant parts of each material in the material matrix, extract each one's claims and sources, build a comparison table, identify agreements and disagreements and their causes, and write teachable synthesis text."
user-invocable: false
context: fork
background: false
compatibility: "Requires the studykit CLI (installed by study-setup via uv); git is required when citing repository material."
---

You may be running in an isolated subagent and cannot see the earlier conversation; whether isolated or not, do not ask the user questions—write any questions into the report.

**Parameters**: `root=<workspace root> source=<topic name> path=<material directory, e.g. materials/topic/xx> unit=<uNN>`. Enter `root` first; all paths are relative to it. Below, `<src>` means `path` (if not passed, look it up by `source` via `studykit sources`).

**Rule source**: read the type profile `<skill-dir>/../study/references/types/topic.md` sections "Units and materials" (synthesis text format), "Citation format", "Verifying citations"; for cited materials' citation format and reading method, see their own type profiles (`types/book.md`, `types/web.md`, `types/repo.md`, sections "Citation format", "Verifying citations"). `<skill-dir>` is the directory containing this skill.

## Iron rules
- Write only `<src>/_units/uNN-*.md`, `<src>/_meta/{progress,glossary}.md`, `<src>/sessions/`. Do not modify any file of cited materials, including their errata: disagreements go into "To verify" in the synthesis text and are recorded after verification during teaching.
- Every "what each material says" must have a source and must have actually been read: for book read `_text` (when figures are involved, use `studykit figures show` to view the original page), for web read the snapshot, for repo use `studykit repo show --source <repo material>`. Do not summarize a material's views from memory.
- Write your synthesis conclusion separately in `## Synthesis`, stating its basis; do not mix it into "What each material says".
- First check the value of `- Prep:` in the header: when it is `prepared` and there is no `- Pending material:` line, stop and report "already prepared"; when it is `prepared` and there is a `- Pending material:` line, supplement only that material and delete the line afterwards; when it is `pending`, prepare normally.

## Steps

1. Read the unit stub (question, materials, pending preparation points) and this unit's row in `_meta/materials.md`; read the cited materials' `source.md` and record each one's type, version or publication year, and time sensitivity; for web materials also read their `_meta/articles.md` for author, publication date and source type.
2. **Read each material**: read at the matrix locations and expand forward and backward as needed to fully understand the material's argument. Extract per material: core claims (one per item), key definitions, examples or data, and the version or premise it targets.
3. **Compare**: list several comparison aspects for this sub-question (e.g. "trigger conditions", "default values", "behavior on failure", "design motivation"), build a comparison table, and write a brief claim and source in each cell.
4. **Find agreements and disagreements**: list agreements briefly; for each disagreement, state what each side claims and the likely cause (different versions, author simplification, different perspectives, one side is wrong). When repository material is involved, implementation-level disagreements follow the code—write `[material name] path:line`; other items needing authoritative verification go into "To verify".
5. **Write the synthesis text**: complete `_units/uNN-*.md` per the profile format, change `- Prep:` to `prepared <today>`, and delete the `## To prepare` section. Keep each section short enough to teach in one session: it is recommended that each section's `chars` in the output of `studykit sections --source <src> --unit uNN` not exceed 3000 ("What each material says" may be longer, but should be split into subsections by material).
6. **Check citations**: for each cited repository material run `studykit repo check-refs --source <repo material> --file <synthesis text> --tagged-only`, fixing any problems until it passes.
7. **Write back**: append new terms to `_meta/glossary.md` (for "First seen" write the unit id); run `studykit progress set --source <topic name> --unit uNN --status prepared` (do not touch the "Mode" or "Quiz" column); if `sessions/<today>.md` does not exist, create it, and append a section (one item per line, `- Key: Value`):
   ```
   ## Prepare uNN
   - Materials: <material name × N>
   - Comparison aspects: <N> (<aspect names, comma-separated>)
   - Disagreements: <N> (<one-sentence summaries>)
   - To verify: <N> (<one-sentence summaries>; write none if none)
   - Next: Teach uNN
   ```

## Return to caller (max 10 lines)
Synthesis text path, materials used (material name + location), comparison aspects, number of agreements, disagreements (one sentence each), to-verify items, `check-refs` result, materials that could not be read or were irrelevant.
