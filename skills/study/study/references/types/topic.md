# Type profile: topic (cross-material topics)

Around one question (e.g. "Kafka's ISR mechanism", "various cache eviction algorithms"), arrange the relevant parts of multiple materials in the workspace into a learning route. One sub-question is one unit. The value of a topic is comparison: for the same question, how the book explains it, how articles explain it, how the code actually does it—where they agree, where they differ, and why.

## Identification

The user says "make a topic", "connect these materials around X", "compare A and B", or "how is X explained in these books".

## source.md

```
# <topic title>
- type: topic
- genre: <technical / nonfiction / math / language / paper>
- goal: …
- level: <beginner / intermediate / advanced>
- deadline: <YYYY-MM-DD or none>
- time_sensitivity: <highest tier among the cited materials> (<one-sentence reason>)
- question: <the core question the topic answers>
```

The material matrix `_meta/materials.md` has `# Material matrix` on the first line:

```
| Unit | Sub-question | Material | Location | Role |
|---|---|---|---|---|
| u01 | What is ISR | kafka-guide | Chapter 6 p.120-128 | concept |
| u01 | What is ISR | kafka-src | u03 `[kafka-src] core/src/main/scala/kafka/cluster/Partition.scala:800-860` | implementation |
| u01 | What is ISR | kafka-articles | u02 §ISR shrinking | opinion |

## Suggested imports
- <missing material: name, why it is needed, where to get it>
```

Values for `Role`: `concept` (definitions and principles), `implementation` (code), `opinion` (experience and tradeoffs), `data` (experiments or benchmarks), `contrast` (that material is not about this question itself, but its mechanism can serve as a counterexample or reference—for example, using a cache's refresh strategy to contrast with a circuit breaker's recovery strategy).

The `Location` column writes `<material name> <that material's own citation format>`; for code write `` `[<material name>] path:line` `` (with a square-bracket tag; `check-refs --tagged-only` checks only tagged citations, while untagged ones are skipped and look like they pass when they were not checked). When a snapshot has no section headings, see the "Citation format" section of web.md.

## Workflow

| Stage | Stage file | Description |
|---|---|---|
| Import | `stage init-topic` | Break down sub-questions, find materials in the workspace, write the matrix and unit stubs; missing materials are only listed as suggestions |
| Prepare | `stage synthesize` | Once before each unit's teaching: read the relevant parts of each material and write the synthesis text; status → `prepared` |
| Preview | `stage preview` | |
| Teach | `stage teach` | Teach in the order "what each material says → comparison → synthesis"; at the end write the coverage checklist |
| Teaching audit | `stage teach-audit` | After teaching and before the quiz, independently spot-check coverage |
| Lab | `stage lab` (optional) | When materials conflict and an experiment can decide |
| Quiz | `stage quiz` | |
| Consolidate | `stage notes` → `stage cards` → `stage cards-audit` | |

The suggested import materials listed by `stage init-topic` are asked about by `study`, which asks the user whether to import them; after import, use `stage init-topic action=add` to add them to the matrix.

## Units and materials

The synthesis text `_units/uNN-<slug>.md` gets only a stub at import (the header lines and `## To prepare`), completed during preparation:

```
# uNN <sub-question>
- Question: …
- Materials: <material names + locations, comma-separated>
- Prep: pending | prepared YYYY-MM-DD

## What each material says
### <material> (<type>, <version or year>, <time sensitivity>)
(points, each with a source; when the same material has multiple locations in this unit, write them in one subsection, separated by location)
## Comparison
| Aspect | <material A> | <material B> | <material C> |
## Agreement and disagreement
(agreements; disagreements and possible reasons: different versions, simplification, different perspectives, errors)
## Synthesis
(your synthesis conclusion, stating the basis)
## To verify
(disagreements that need authoritative verification; handled during teaching)
## Sources
```

## Citation format

`<material name> <that material's citation format>`, e.g. `jvm-g1gc-algorithm Chapter 2 p.30`, `kafka-articles u02 §ISR shrinking`; for code write `` `[kafka-src] path:line` ``. A card's `source` uses this same full form and may append `; synthesis uNN`.

## Verifying citations

Return to the cited material to verify: for book check `_text` or the original page; for web check the snapshot; for repo use `studykit repo show`; and run `studykit repo check-refs --source <repo material> --file <doc> --tagged-only` on the topic document (once for each cited repo material).

## Preview

First ask the user's current view on this sub-question (one open question), then ask 1–2 diagnostic questions. Checkpoints mainly come from the "To verify" section of the synthesis text.

## Teach

- Sectioning: by the sections of the synthesis text (what each material says → comparison → agreement and disagreement → synthesis).
- Points: key claims of each material, each row of the comparison table, each disagreement.
- For each section, first ask the user to predict "will these materials agree?", then teach. Disagreements must be explained with causes; when correctness can be decided, do authoritative verification, and record errors in the **cited material's** errata table, not in the topic.

## Quiz

Question count is based on the number of core concepts (1–2 questions per core concept, merging and deduplicating sticking points / wrong answers / errata), and does not exceed the `quiz_questions` cap (default 10); there is no fixed count, and 1–3 questions is normal for short content. Focus on comparison and synthesis: "Where do A and B differ, and why", "whom to trust in scenario X".

## Notes

Template `references/templates/notes/topic.md` (synthesis notes). Permanent notes may link to existing permanent notes of cited materials (write `[[<material name>/<slug>]]`).

## Cards

Reference cap: the `cards_per_unit` cap (default 25); no lower bound, quality over quantity. Prioritize comparison and disagreement cards; each card's `source` points to a specific location in a specific material.

## Time sensitivity and versions

Time sensitivity takes the highest tier among cited materials. Different materials correspond to different software versions, which is the most common cause of disagreement; align versions first during teaching.
