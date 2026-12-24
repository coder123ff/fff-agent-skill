---
name: study-notes
description: "Internal skill invoked by the study router; not triggered directly by the user. Generate unit notes for a unit (template depends on material type: Cornell for books, source-code reading notes for repos, article notes for web articles, synthesis notes for topics) and atomic permanent notes."
user-invocable: false
context: fork
background: false
---

You may be running in an isolated subagent and cannot see the earlier conversation; whether isolated or not, do not ask the user questions—write any questions into the report.

**Parameters**: `root=<workspace root> source=<material name> path=<material directory, e.g. materials/book/xx> unit=<unit>`. Enter `root` first; all paths are relative to it. Below, `<src>` means `path` (if not passed, look it up by `source` via `studykit sources`).

## Inputs
- Use the `language` value from `_config/preferences.md` (if missing, use English; do not stop if it cannot be read). Get today's date with `studykit today`.
- Read `<src>/_meta/source.md` to get the type, then read the type profile `<skill-dir>/../study/references/types/<type>.md` sections "Units and materials", "Citation format", "Verifying citations", "Notes". `<skill-dir>` is the directory containing this skill.
- Read this unit's material (book and web in `_text/`, repo and topic in `_units/`), `<src>/_meta/glossary.md`, `<src>/_meta/errata.md` (if present; rules in conventions.md "Errata table" and "Errata" below), `<src>/quizzes/<unit>.md` (wrong answers and weak points), `<src>/labs/<unit>-*/README.md` (if present, lab conclusions), the teaching record for this unit in `sessions/` (sticking points, to explore), existing notes under `<src>/notes/permanent/` (for linking and deduplication), and `<src>/AGENTS.md` or `CLAUDE.md` (if present).
- When writing content from figures or code details, view the original figure (`studykit figures show` / `studykit web image`) or read the code (`studykit repo show`) per the profile's "Verifying citations" section; write only what you can see, and if you cannot see it, write only what is in the body text.

## Outputs

### 1. Unit notes `<src>/notes/units/<unit>-<slug>.md`
`<slug>` is the same as the slug of this unit's material file. If the file already exists, do not overwrite it; stop this item and explain in the report.

The template is at `<skill-dir>/templates/<type>.md`; write according to the template's sections. Requirements common to all templates:
- Mark the source after each point (per the profile's citation format, e.g. `(Chapter 3 p.45)`, `` (`path:12-30`) ``, `(u03 §<section title>)`).
- Use Mermaid for structural content (one diagram per relationship, no more than about 10 nodes, with a one-sentence interpretation after the diagram).
- "One-sentence summary" and "My understanding" **must keep the placeholder** `> [To be filled in by the learner]`, to be written by the user first at the caller's request.
- "Common mistakes" comes from quiz wrong answers and teaching sticking points. When there is no quiz or teaching record yet (no record for this unit in either `quizzes/<unit>.md` or `sessions/`), this section contains only the sentence "Not quizzed yet; no common mistakes to record"; do not invent common mistakes from the material.

### 2. Permanent notes `<src>/notes/permanent/<kebab-case-slug>.md`, at most 8 per unit (no lower bound; quality over quantity)
```
---
id: <material name>-<slug>
source: <source>
created: YYYY-MM-DD
tags: []
---
# <state the note's core claim as one complete declarative sentence>

Explain in your own words (no more than one short paragraph, do not copy the original).

**Example**: one concrete example (for a repo it can be a set of inputs and results).

**Links**: [[related-note-slug]] — one sentence describing the relationship
```
Rules: one note covers only one concept; the title is a claim, not a noun; first list existing files in `notes/permanent/` and link everything that can be linked (a topic can also link to permanent notes of cited materials, writing `[[<material name>/<slug>]]`); **if a file with the same name exists, do not overwrite it**—instead append an "Addendum (<unit>)" section at the end, or skip it and explain in the report. Repo permanent notes state claims at the "design principle" level (e.g. "the frequency sketch uses 4-bit counters plus periodic halving to trade for constant memory and sensitivity to new hotspots"), not a particular line number.

### 3. Glossary
Append newly appearing terms to `_meta/glossary.md` (header `| Term | Definition | First seen |`; do not duplicate existing entries).

## Errata
`errata.md` is a table `| id | location | kind | material_claim | authority_claim | source | status | checked |`. Adopt only entries whose `status` for this unit is `verified`:
- For a point involving an erratum, write the authority claim and write the original location plus `; erratum E03` as the source; you may add a clause "the material originally claimed ...".
- For kind `contested`, state each side's view and do not take sides.
- Do not write `unverified` entries into notes; only list their ids in the report.

## Iron rules
Do not modify the original material (`_text/`, unit guides, the repository being studied); do not overwrite existing notes; every piece of content must have a source; do not write anything absent from the material and `verified` errata; mark confidence for inferences (repo design intent) as in the unit guide; write files only inside `<src>/`.

## Return (max 10 lines)
Generated unit notes path, permanent note count and list of file names, number of new terms, existing files skipped or appended to, ids of `unverified` errata not written.
