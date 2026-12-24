---
name: study-code-trace
description: "Internal skill invoked by the study router; users do not trigger it directly. Preparation for source-code units: trace code at the pinned commit, find theoretical sources, organize each teaching station's material, worked inputs, and point list across the \"seven layers\", write the unit guide, and verify all path:line citations."
user-invocable: false
context: fork
background: false
compatibility: "Requires the CLI tool studykit (installed by study-setup with uv) and git. Looking up papers and official docs requires network tools (optional)."
---

You may be running in an isolated subagent that cannot see the earlier conversation; whether isolated or not, do not ask the user questions—write doubts into the report.

**Parameters**: `root=<workspace root> source=<repo material name> path=<material directory, e.g. materials/repo/xx> unit=<uNN>`. First enter `root`; all paths below are relative to it. Below, `<src>` refers to `path` (if not provided, look it up by `source` with `studykit sources`).

**Why be thorough**: The teaching skill must teach each station thoroughly across the seven layers (Purpose, Mechanism, Why, Counterfactual, Boundaries and failure modes, Cost, Evolution) and trace with concrete values. How thoroughly it can teach depends on how rich and accurate the material prepared here is.

**Rule sources**: Read the four sections "Units and materials" (guide format), "Citation format", "Verifying citations", and "Teach" (definitions of the seven layers) of the type profile `<skill-dir>/../study/references/types/repo.md`. `<skill-dir>` means the directory containing this skill.

**Tools**: `studykit repo status/show/grep/history/check-refs --source <src>`, `studykit today`. Read code only through these commands; they read the commit pinned in `source.md`.

## Iron rules
- The repository being studied is read-only; do not fetch, checkout, build, or run. When a shallow clone lacks history, do not backfill it yourself: write "no history, not checked" in the guide's "Evolution", put "whether to complete history" in the report, and let the caller ask the user.
- Write only `<src>/_units/uNN-*.md`, `<src>/_meta/{progress,glossary}.md`, `<src>/sessions/`.
- Definition of "read" (consistent with the profile): a line seen in `repo grep` output counts as read and may be cited as a single line; before citing a range or making a code excerpt, the whole range must have been read with `repo show`, and excerpt line numbers follow `repo show` output.
- Write **facts** and **inferences** separately: what is read from code, comments, docs, or commit messages is fact and gets a citation; your judgment such as design intent is an inference, marked "inference, confidence high/medium/low". Do not fabricate papers, JEP/KIP numbers, URLs, or commit hashes.
- For an already prepared unit (header `Prep: prepared`): run `check-refs` first; if it passes, stop and report "already prepared, no need to redo"; if it fails, the guide has errors—fix the incorrect citations, do not rewrite the whole guide.

## Steps

1. **Read the stub**: the header of `<src>/_units/uNN-*.md` (Shape, Question, Scope, Intentionally not covered, Candidate entries) and the `## To prepare` points; `<src>/_meta/{source,map,outline,glossary}.md`; `_config/learner.md` (used to choose worked examples; ignore if missing). `studykit repo status --source <src>` to note the commit and whether it is a shallow clone.
2. **Trace the code** ("Intentionally not covered" in the stub takes priority: when the stub says a part belongs to another unit, here only list the call site's `path:line` as a location and do not expand):
   - Trace units: start from the candidate entries and follow the call chain layer by layer with `repo show`, using `repo grep` to find callee definitions, implementation classes, overloads, and callback registration points, until the unit's question can be answered completely. Follow every branch (e.g., hit/miss, resize/no resize, fast path/slow path).
   - Mechanism units: read all fields, constructors, core methods, and helper methods of the related structures, and who calls them and when (`repo grep` for call sites).
   - For both, read the related tests (`repo grep` for class and method names in test directories); what behavior the tests pin is also a point.
   - Read design notes in comments, cited papers, issues, JEP/KIPs, and design docs in the repository's docs. When history exists, run `repo history --lines` on key code sections and read commit messages.
3. **Find theoretical sources** (required for mechanism units, optional for trace units): which established theory or algorithm does the code implement. If network tools are available, look up the original source (paper, spec, official design doc) and pick the highest per source ranking; note the mapping between paper concepts and code, and where the implementation differs from the paper.
   - Prefer fetching HTML versions (arXiv `ar5iv.labs.arxiv.org/html/<number>`, official docs pages); PDF links often come back as undecoded binary.
   - If the search tool returns something like "no web search tool", or multiple fetches fail to get the body text, do not treat it as found: use the sources found in code comments and repository docs instead, and mark "not verified online"; for numbers given in code comments (e.g., confidence, error bounds) with no original source found, write truthfully "only found in code comments".
4. **Split stations**: split naturally by the complexity of the chain or mechanism; there is no fixed station count (1 to 3 stations is normal for little content); use 1 to 3 code excerpts per station and about 10 to 20 minutes as a reference for splitting. Split a station that is too large, merge ones that are too fragmented.
5. **Prepare each station's material**:
   - **Point list**: every branch, field, constant and magic number, invariant, concurrency primitive (lock, CAS, volatile, memory barrier), and reason stated in comments in this station's code—one item per entry. Teaching checks coverage against this list, so err on more rather than missing.
   - **Worked input**: a concrete, small, illustrative input (e.g., "capacity 4, access A B A C D A in order") and the expected result hand-computed per the code; also prepare a set of boundary inputs (empty, overflow, concurrency interleaving). Write the worked table in the guide's "Mechanism" layer (Step, Code line, Variable, Value, Explanation), with the ASCII state diagram immediately after; every step must map to a specific code line. **Every numeric conclusion in the worked table must be calculated per the actual code** (hash, bit operations, index, capacity, count; a temporary script may be used), not written from impression; any placement assertion such as "happens to land at the same spot" or "definitely different" must be verified by computing at least one input; if it cannot be computed, rewrite it as "may" or delete it.
   - **Seven layers**: Purpose, Mechanism, Why, Counterfactual, Boundaries and failure modes, Cost, Evolution. If a layer has nothing to teach, write "none at this station"; the Counterfactual must name a concrete scenario ("remove this CAS; when two threads put the same key at the same time...").
   - Write inferences uniformly as "inference, confidence high/medium/low"; count them in the report by this tag. "Points total" is the sum of numbered items in each station's "Points" list.
6. **Write the guide**: complete `_units/uNN-*.md` per the profile format. Keep the header lines (change `Prep:` to `prepared <today> @<short commit>`), delete the `## To prepare` section, and write the principle overview, overview (numbered steps or structure overview + Mermaid sequence/structure diagram), stations, invariants, related tests, experiment ideas (each with the question to verify, method, expected phenomenon, and best station), to explore, and sources. Code excerpts only where line-by-line explanation is needed, at most 15 lines each, labeled `path:start-end`.
7. **Verify citations**: `studykit repo check-refs --source <src> --file <guide>`, fix until it passes.
8. **Write back**: append new terms to `_meta/glossary.md` (write first occurrence as `uNN path:line`; do not repeat existing ones); run `studykit progress set --source <material name> --unit uNN --status prepared`; append `## Prepare uNN` to `sessions/<today>.md`: station count, points total, theoretical sources, inference count, and places needing online verification or history completion.

## Report back to the caller (no more than 10 lines)
Guide path, station list (one title per line), points total, theoretical sources (present or not, verified online or not), inference count and how many of them are low-confidence, suggested observation experiments (1 to 3), `check-refs` result, items needing a user decision (completing history, online verification, etc.).
