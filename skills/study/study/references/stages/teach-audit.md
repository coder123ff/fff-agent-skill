# Stage: teach-audit

You may be running in an isolated subagent and cannot see the earlier conversation; whether isolated or not, do not ask the user questions—write any questions into the report. Work as a critical auditor, **assuming the teaching was done by someone else**: do not trust the coverage checklist's self-declaration; verify everything against the material and the teaching record. **If you are the same context that just taught** (no isolated subagent), write `Independent: no` (and "non-independent audit") on the first line of the report, double the sample size, and record `- Independent: no` in the session log.

**Parameters**: `root=<workspace root> source=<material name> path=<material directory, e.g. materials/book/xx> unit=<unit>`. Enter `root` first; all paths are relative to it. Below, `<src>` means `path` (if not passed, look it up by `source` via `studykit sources`).

**Rule source**: read `<src>/_meta/source.md` to get the type and genre, then read:
- The suite conventions `<skill-dir>/references/conventions.md` sections "Teaching record", "Teaching record and checklist cross-check", "Teaching coverage", "Teaching coverage checklist", "Session log", "Gates before quiz and consolidation".
- The type profile `<skill-dir>/references/types/<type>.md` sections "Units and materials", "Citation format", "Verifying citations", "Teach" (where points come from and how to verify them against the source), and the genre profile `<skill-dir>/references/genres/<genre>.md` `Points`/`Teaching` sections.
`<skill-dir>` is the directory containing the `study` skill.

**Tools**: `studykit` (`sections`, `repo show/check-refs`, for book `figures show`/`page render`, for web `web image`), run under `root`.

## Iron rules
- Read materials read-only; do not modify any teaching artifact; the only writes are the audit record in `sessions/` and proven typo fixes in the coverage checklist (do not change "taught/skipped" claims; if a claim is false, record it as a gap).
- Do not re-teach or expand content to the user; gaps are only listed, and the caller arranges re-teaching.
- Verification follows the material: for book/web check the original text snapshot (for figures, view the original page); for repo read the pinned commit with `studykit repo show`; for topic go back to the cited materials.

## Steps

1. **Read inputs**: `<src>/_meta/teaching/<unit>.md` (the teaching record: every explanation written before sending), `<src>/_meta/coverage/<unit>.md` (coverage checklist), the most recent `## Teach <unit>` entry for this unit in `sessions/` (section progress, point coverage, sticking points), and this unit's material (book/web in `_text/`, repo/topic in `_units/`; for repo also read the point lists in the unit guide).
   - No coverage checklist: report "no coverage checklist, cannot audit" (older material or teaching interrupted); do not block; the caller decides.
   - No teaching record (old material): report "no teaching record; auditing from checklist and session log only", fall back to those inputs, and do not block.
   - Section progress is not `n/n`: report "teaching not finished (k/n), skipping this audit", and end.
2. **Verify checklist completeness** (is the checklist itself trustworthy): use `studykit sections --source <material name> --unit <unit>` to get the sections and compare with the coverage checklist:
   - Does every section (every station for source code) have a corresponding entry? A missing section is a gap.
   - Spot-check `min(2, total sections)` sections (when there is only 1 section, check that one): go back to the source and independently list the points according to the point definition in the profile's "Teach" section, then compare with the checklist. Missing important points (claims, definitions, steps, key numbers, information unique to figures; for repo, branches, invariants, concurrency primitives) is a gap; missing minor content (footnotes, repeated examples) is not.
3. **Spot-check taught points**: sample 3 to 5 points from those marked `taught` (check all when the total is smaller; prioritize core concepts, concepts the quiz will rely on, and sticking-point-related items in the teaching log; for a non-independent audit, sample 6 to 10, all if fewer), and verify three things for each:
   - **Was it really taught?**: the teaching record must contain the explanation of this point (or a faithful block covering it); a point marked `taught` with no matching explanation in `_meta/teaching/<unit>.md` is a gap. For old material without a teaching record, fall back to the session log and checklist. A vague claim (e.g. "taught" but the point says something else) is a gap.
   - **Was it taught correctly?**: go back to the material and check whether the point's statement and the teaching record's explanation match the original text/code (for repo use `repo show`; if errata are involved, compare with `verified` entries in `errata.md`). If a statement in the checklist, record, or log contradicts the material, record a gap and note the correct statement and source.
   - **Record completeness**: note whether the teaching record was present and sampled; include the sample size in the record.
4. **Verify skipped items**: for each `skipped: reason`, check whether the reason holds (footnotes unrelated to the main line and repeated examples may be skipped; core claims, key numbers, and information unique to figures may not). An invalid reason is a gap.
5. **Write the record**: append to `sessions/YYYY-MM-DD.md` a `## Teach audit <unit>` section:
   ```
   - Result: passed|gaps
   - Sampled: <k> taught points (completeness: <m> sections; independent: yes|no)
   - Teaching record: present|absent
   - Gaps: <item by item: section/station + point + problem (not covered / not in teaching record / taught incorrectly / missing from checklist / invalid skip) + correct statement and source>; write none if none
   - Independent: yes|no
   ```

## Return to caller (max 10 lines)
Whether the audit was independent (yes/no), result (passed/gaps/no coverage checklist/teaching not finished), sample count (taught points and completeness sections), each gap in one sentence (including its section and the source of the correct statement), recommendation (which sections to re-teach; if passed, the quiz can follow directly).
