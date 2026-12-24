# uNN <question-style title>
- Repo: <material name> @<short commit> (<version>)
- Shape: trace | mechanism
- Date: YYYY-MM-DD

## Question to answer
- The single question of this unit, plus 1 to 5 core concepts or sub-questions split from it (questions, based on the content, without forcing it)

## Principles
- Underlying theory or algorithm (write if there is one, with its source), the mapping from paper concepts to code, and differences between the implementation and the paper

## Overview
- Call sequence diagram or structure diagram (Mermaid), with a one-sentence interpretation after the diagram
- Main-line steps, one line per step: `path:line` + its role

## Station points
### Station 1 <title>
- Purpose: ...
- Mechanism: ... (key code no more than 10 lines; note `path:start-end`)
- Why: ... (mark confidence for inferences)
- Counterfactual / Boundaries and failure modes / Cost / Evolution: write what was covered; omit what was not
(one section per station)

## Walkthrough
- Walkthrough table for a concrete set of inputs from start to end: | Step | Code | State change |

## Invariants and boundaries
- Properties the code always maintains; how boundaries such as concurrency, overflow and null values are handled

## Tests and experiments
- What behaviors the related tests pin down (`path:line`)
- Lab conclusions (`labs/...`), and differences from predictions

## Summary
### One-sentence summary
> [To be filled in by the learner]
### My understanding
> [To be filled in by the learner]
### Common mistakes (from quiz)
- ...
### To explore
- Content listed during teaching that has not been covered yet
