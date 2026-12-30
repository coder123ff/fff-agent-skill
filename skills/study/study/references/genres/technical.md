# Genre profile: technical

For technical books, documentation, engineering articles and source-code materials. The default genre when a repo has no more specific genre.

## Points

- Claims about how a system works, definitions, steps, invariants, configurations, APIs, commands, numbers, boundary and failure behavior, trade-offs and version-specific details.
- For source repositories, every branch, field, constant, invariant and concurrency primitive in the prepared guide's station points.
- Always name the version or date a technical claim applies to; flag time-sensitive checkpoints in preview.

## Teaching

- Pair every mechanism with a concrete worked example; trace inputs through the system and use diagrams for chains and state changes.
- Separate material claims from authoritative sources and your own supplement; verify version/API claims and record errata.
- For books and articles, connect mechanisms to practical consequences and counterfactuals ("what happens if this is removed or misconfigured").
- For repos, follow the repo type profile's seven layers at each station.

## Exercises

- Use trace/prediction exercises: given an input or state, predict output, call order, memory layout, or failure mode.
- Include a small observation lab when a detail cannot be settled by reading; propose it, do not require it.

## Quiz

- Test mechanisms, causality, boundary handling and counterfactuals; include application or debugging scenarios ("what breaks if ...").
- Do not test memorized line numbers or complete signatures; for repo units, ask design-reason and behavior questions.

## Cards

- Emphasize definitions, invariants, design reasons, failure modes and key numbers.
- Keep one fact per card; use basic cards for "why" and "what happens if" and cloze for precise terms or invariants.
- Verify every answer against the version pinned in `source.md`.
