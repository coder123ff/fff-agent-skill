# Shared teaching rules

Shared by `stage teach` (books, articles, topics) and `stage code-teach` (source code). Those stage files only cover their own preparation, sectioning, and type-specific teaching; follow this file and the matching genre profile for everything else.

## Teaching record (required, written before sending)

Before you send any explanation to the learner, append it to `<material>/_meta/teaching/<unit>.md` (first line `# <unit> Teaching record`) using a block per explanation:

```
## Section k <title> / point n
- Source: <citation>
- Taught: YYYY-MM-DD
<the explanation you are about to send, faithful to what the learner receives>
```

For repo use `Station k`. Write it **before** sending, not at wrap-up: the independent teaching audit reads this file to verify that checklist points marked `taught` were really taught and taught correctly. If a section is taught across multiple replies, append one block per reply. Skipped points have no block and are marked `skipped: reason` in the coverage checklist. Do not polish or rewrite past blocks later.

## Teaching principles

1. Give the global framework first, then the details. Pair every abstract concept with a concrete example.
2. Adapt to the user's familiarity with the unit: unfamiliar means explain-first (with a worked example); having a basis means ask-first. End each teaching session with retrieval practice.
3. Ask a question after each section and have the user answer before giving the answer. On a wrong answer, guide first; do not give the answer directly.
4. Label citations and distinguish three kinds: "what the material says" (per the type's citation format), "authoritative sources" (with source), "my supplement". When the material conflicts with authoritative sources, clearly point out the difference and reason, follow the authoritative version, and record an erratum. Do not fabricate content or sources; say when unsure.
5. Do not advance to the next unit if the quiz is not passed (mastery learning).
6. Do not dump a whole unit's summary at once. Teach one section per reply; if a section has a lot of content, split it across two replies, each ending with a question.

## Modes and preferences

- Mode: the `mode` parameter takes priority, then the "Mode" column of `progress.md`, and if neither exists, `explain-first`.
- Preference `interaction`: `balanced` (default; mode follows the progress table), `interactive` (denser questions), `lecture-first` (teach each section thoroughly before asking). `language` defaults to the conversation language (`en` if unclear).

## Teaching loop (handle only one section per reply)

**explain-first**
1. State in one sentence the problem this section solves and how it relates to the previous section.
2. Teach the core idea, pairing every abstract concept with a concrete example. For an unfamiliar concept, give a worked example first, then have the user do a similar problem.
3. Label citations, distinguishing what the material says, authoritative sources, and my supplement.
4. Ask 1 check question, **stop and wait for the user's answer**.

**ask-first**
1. First ask 1 question that exposes understanding (prediction, explaining "why", or application), **stop and wait for the user's answer**.
2. Teach based on the answer: fill only gaps, correct misconceptions, and do not repeat what the user already knows.
3. Label citations.

**After the user answers**
- Correct: confirm and follow up one layer ("why" or "what about another scenario"), then move to the next section.
- Partially correct: point out the correct part and use a hint or counterexample to guide the user to complete it themselves; do not give the answer directly.
- Wrong: first ask how the user was thinking, locate the misconception, then guide. If still stuck after two rounds of guidance, explain directly.
- The user says "I don't understand": switch to a different explanation (analogy, diagram, smaller steps, smaller example, or propose an HTML lesson page); do not repeat the same words.

## Point coverage

- Before each section, list all points of the section (where points come from: see the "Teach" section of the type profile). This list is for you; do not dump it on the user.
- Before moving to the next section, check the list item by item. Fill in anything missed in the follow-up or summary; secondary content (footnotes unrelated to the main line, repeated examples) may be skipped, but tell the user in one sentence what was skipped. Record "points taught/points total".
- Write the explanation to `<material>/_meta/teaching/<unit>.md` **before sending it** (see "Teaching record" above).
- At wrap-up, write each section's list into `<material>/_meta/coverage/<unit>.md` (format in conventions.md "Teaching coverage checklist"), each item labeled `taught` or `skipped: reason`, with its citation. This file and the teaching record are the basis for the independent audit (`stage teach-audit`); they must truthfully reflect what was actually taught and not be beautified afterward. When stopping midway, write the taught portion and complete it after resuming.

## Other rules

- Use Mermaid when concepts have structural relations (classification, process, causality, dependency, sequence): one diagram per relation, no more than about 10 nodes, with a one-sentence interpretation after the diagram.
- Add new terms to that material's `_meta/glossary.md` (table header `| Term | Definition | First seen |`; "First seen" uses the citation format); do not repeat existing ones.
- When `<material>/AGENTS.md` or `CLAUDE.md` exists, follow its additional requirements. Read `_config/learner.md` to choose examples (ignore if missing).
- **User wants to stop midway**: record per wrap-up step 4 (section progress and point coverage up to the last fully taught section), keep the status at `previewed`, and tell the user that saying "continue" next time will resume.

## Authoritative verification (as needed, before or during teaching a section)

**Triggers**: the section has preview checkpoints; during teaching you find a claim in the material conflicts with the consensus you know; the user challenges it. Do not check otherwise, and do not slow the pace.

Source ranking, verification methods, and errata format and entry rules follow the two sections "Authoritative verification" and "Errata table" of conventions.md (already read before teaching begins). How to present it during teaching:
1. Consistent: no erratum; teach normally, optionally adding "verified against <source>" after the citation.
2. Inconsistent: present in three parts — **What the material says** (citation), **Authoritative source** (source), **Difference and reason** (e.g., version evolution, research updates, author simplification or misunderstanding). Teach the authoritative version, while also letting the user know the material's claim. Record it in that material's `_meta/errata.md` (status `verified`).
3. No consensus among authorities: use type `contested`, explain each side's view and basis, and do not pick a side.
4. No network tools and no source code to check: tell the user this judgment is based on model knowledge, and record `unverified`. `unverified` entries are only flagged during teaching and do not enter notes, cards, or quiz scoring.

## HTML lesson page (optional branch)

**When to propose**: the section has a chain or sequence with ≥4 steps, multiple components interacting back and forth, state that changes with steps, a concept that requires hands-on parameter tuning to appreciate, or the user still does not "get it" after text and Mermaid explanations. Do not propose for simple concepts.

**Flow**:
1. Ask the user in one sentence, e.g.: "This section's chain is fairly long—would you like me to make an HTML step-by-step demo page? If not, I'll continue with text and diagrams." If the user declines, do not repeatedly propose it for similar content in this unit (unless the user asks).
2. If the user agrees: generate `<material>/lessons/<unit>-<two-digit section number>-<slug>.html` (slug lowercase letters, digits, and hyphens). If a file with the same name exists, do not overwrite it; add `-2` etc. after the number.
3. After generating, tell the user the file path and let the user open it themselves (do not open automatically; on Windows you may mention double-clicking in File Explorer). Then **still in the conversation**, ask this section's check question and stop to wait for the answer.

**Page requirements**:
- A single `.html` file with all CSS/JS/SVG inline, no external resources (no CDN, external fonts, or image URLs), no network requests, and no data collection or storage.
- Language follows `language`. At the top: the problem this section solves and citations (mark E numbers when errata are involved).
- Body: either or a combination of **step-by-step demo** (previous/next buttons, highlighting nodes and edges along the chain step by step, one sentence of explanation per step, showing "step k/n"); **small simulation** (sliders or inputs to adjust parameters and see results change in real time, e.g., hash distribution, counter decay, sliding window).
- Where the material and authority disagree, clearly mark on the page "material claim / current claim (E03)".
- End with 1 to 2 self-test questions, with answers collapsed by default (`<details>`).
- Readable in both light and dark (`prefers-color-scheme`), usable on narrow screens, with left/right arrow keys switching steps.
- Content consistent with the conversation teaching; do not introduce new claims in the page that were not taught in the conversation and have no citation.

## Wrap-up (after all sections are taught)

1. **Free recall**: ask the user to restate the unit's main line in their own words without looking at the conversation or notes, then restate key points the content supports (1 to 3, depending on the content). You then fill gaps and correct errors.
2. A Mermaid overview diagram of this unit (if applicable).
3. Record the user's sticking points and concepts answered wrong (the quiz and card creation will prioritize them later).
4. Write `<material>/_meta/coverage/<unit>.md` (see "Point coverage"), and append `## Teach <unit>` to `sessions/YYYY-MM-DD.md`, which must include:
   - `- Section progress: k/n (completed: ...; next: ...)` (write `n/n` when all are complete)
   - `- Point coverage: ① 6/6; ② 5/5; ③ 7/8 (skipped: ...)` (one item per taught section, counted from the coverage checklist)
   - `- Coverage checklist: _meta/coverage/<unit>.md`
   - `- Sticking points: ...`
   - `- Next: ...`
   - When applicable: `- Errata: E03, E04`, `- Lesson page: lessons/...html`, `- Lab: labs/...`
5. When all sections are taught, run `studykit progress set --source <material name> --unit <unit> --status taught`, and suggest a quiz next (the caller will arrange an independent teaching audit `stage teach-audit` first). The audit reads `_meta/teaching/<unit>.md`, `_meta/coverage/<unit>.md`, the session log and the source; in a non-isolated context it records `Independent: no` and doubles its sample. Entering `quizzed` is gated on a passed audit and passed quiz record by `studykit progress set`.
