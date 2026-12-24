---
name: study-teach-audit
description: "Internal skill invoked by the study router after a unit has been taught and before the quiz; not triggered directly by the user. Independently verify teaching coverage: check whether the coverage checklist itself is complete (going back to the source and the unit guide), spot-check whether taught points were actually taught and taught correctly, and verify skipped reasons; list gaps for the teaching skill to fill."
user-invocable: false
context: fork
background: false
compatibility: "Requires the studykit CLI (installed by study-setup via uv). It is an independent audit only when run in an isolated subagent."
---

You may be running in an isolated subagent and cannot see the earlier conversation; whether isolated or not, do not ask the user questions—write any questions into the report. Work as a critical auditor, **assuming the teaching was done by someone else**: do not trust the coverage checklist's self-declaration; verify everything against the material. **If you are the same context that just taught** (no isolated subagent), write "non-independent audit" on the first line of the report and double the sample size.

**Parameters**: `root=<workspace root> source=<material name> path=<material directory, e.g. materials/book/xx> unit=<unit>`. Enter `root` first; all paths are relative to it. Below, `<src>` means `path` (if not passed, look it up by `source` via `studykit sources`).

**Rule source**: read `<src>/_meta/source.md` to get the type, then read:
- The suite conventions `<skill-dir>/../study/references/conventions.md` sections "Teaching coverage", "Teaching coverage checklist", "Session log".
- The type profile `<skill-dir>/../study/references/types/<type>.md` sections "Units and materials", "Citation format", "Verifying citations", "Teach" (where points come from and how to verify them against the source).
`<skill-dir>` is the directory containing this skill.

**Tools**: `studykit` (`sections`, `repo show/check-refs`, for book `figures show`/`page render`, for web `web image`), run under `root`.

## Iron rules
- Read materials read-only; do not modify any teaching artifact; the only writes are the audit record in `sessions/` and proven typo fixes in the coverage checklist (do not change "taught/skipped" claims; if a claim is false, record it as a gap).
- Do not re-teach or expand content to the user; gaps are only listed, and the caller arranges re-teaching.
- Verification follows the material: for book/web check the original text snapshot (for figures, view the original page); for repo read the pinned commit with `studykit repo show`; for topic go back to the cited materials.

## Steps

1. **Read inputs**: `<src>/_meta/coverage/<unit>.md` (coverage checklist), the most recent `## Teach <unit>` entry for this unit in `sessions/` (section progress, point coverage, sticking points), and this unit's material (book/web in `_text/`, repo/topic in `_units/`; for repo also read the point lists in the unit guide).
   - No coverage checklist: report "no coverage checklist, cannot audit" (older material or teaching interrupted); do not block; the caller decides.
   - Section progress is not `n/n`: report "teaching not finished (k/n), skipping this audit", and end.
2. **Verify checklist completeness** (is the checklist itself trustworthy): use `studykit sections --source <material name> --unit <unit>` to get the sections and compare with the coverage checklist:
   - Does every section (every station for source code) have a corresponding entry? A missing section is a gap.
   - Spot-check `min(2, total sections)` sections (when there is only 1 section, check that one): go back to the source and independently list the points according to the point definition in the profile's "Teach" section, then compare with the checklist. Missing important points (claims, definitions, steps, key numbers, information unique to figures; for repo, branches, invariants, concurrency primitives) is a gap; missing minor content (footnotes, repeated examples) is not.
3. **Spot-check taught points**: sample 3 to 5 points from those marked `taught` (check all when the total is smaller; prioritize core concepts, concepts the quiz will rely on, and sticking-point-related items in the teaching log; for a non-independent audit, sample 6 to 10, all if fewer), and verify two things for each:
   - **Was it taught?**: the session log and the coverage checklist's claim are consistent with the point; a vague claim (e.g. "taught" but the point says something else) is a gap.
   - **Was it taught correctly?**: go back to the material and check whether the point's statement matches the original text/code (for repo use `repo show`; if errata are involved, compare with `verified` entries in `errata.md`). If a statement in the checklist or log contradicts the material, record a gap and note the correct statement and source.
4. **Verify skipped items**: for each `skipped: reason`, check whether the reason holds (footnotes unrelated to the main line and repeated examples may be skipped; core claims, key numbers, and information unique to figures may not). An invalid reason is a gap.
5. **Write the record**: append to `sessions/YYYY-MM-DD.md` a `## Teach audit <unit>` section:
   ```
   - Result: passed|gaps
   - Sampled: <k> points (completeness: <m> sections)
   - Gaps: <item by item: section/station + point + problem (not covered / taught incorrectly / missing from checklist / invalid skip) + correct statement and source>; write none if none
   - Independent: yes|no
   ```

## Return to caller (max 10 lines)
Whether the audit was independent, result (passed/gaps/no coverage checklist/teaching not finished), sample count, each gap in one sentence (including its section and the source of the correct statement), recommendation (which sections to re-teach; if passed, the quiz can follow directly).
