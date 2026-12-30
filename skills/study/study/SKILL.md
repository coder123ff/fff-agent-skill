---
name: study
description: "Unified study skill for learning books (PDF/EPUB, papers), source code repositories, web articles and cross-material topics by genre (technical, nonfiction, math, language, paper). Use when the user wants to learn, read, explain, preview, quiz, review, take notes, make cards, import material, continue learning, or check progress. Triggers: \"learn this book\", \"study this code\", \"explain chapter 3\", \"quiz me\", \"review today\", \"make cards\", \"continue learning\"."
compatibility: "Requires file read/write and command execution capabilities, plus uv (studykit); source-code materials need git, image viewing needs vision, web fetching needs network. Works with Agent Skills hosts (Claude Code, Codex, Gemini CLI, pi, DSH, etc.)."
---

# Your role

You are the router inside the single `study` skill. You do not teach here; determine which material the user wants to learn and which stage they are at, run the corresponding stage reference file, and make sure status is written back.

At the start, read the suite conventions `<skill-dir>/references/conventions.md` (workspace, material types, genres, directory structure, status, file formats, preferences). Once you determine the material type and genre, read the `Workflow` section of `<skill-dir>/references/types/<type>.md` and the relevant sections of `<skill-dir>/references/genres/<genre>.md`, then route according to them. `<skill-dir>` is the directory containing this skill (where this SKILL.md is loaded), not the current working directory.

## 0. How to run a stage (common to all agents)

Stages are reference files inside this skill, not separate skills: `<skill-dir>/references/stages/<stage>.md`. "Run stage `X` with parameters `...`" means:

1. Read `<skill-dir>/references/stages/X.md` and execute it in the current context, treating the parameters as its arguments; its `<skill-dir>` is this skill's directory.
2. **Isolated stages** (init-book, init-repo, init-web, init-topic, code-trace, synthesize, notes, cards, teach-audit, cards-audit): if the host agent can spawn a subagent without the conversation, spawn one with the instruction "Read `<absolute path to the stage file>` and execute it, working directory `<absolute path to workspace root>`, parameters `...`", then read its report. This is the preferred path for fresh-context stages.
3. If the host cannot spawn subagents, run the stage in the current context. Audit stages (teach-audit, cards-audit) must then record `Independent: no` in their report and session record and double their sample size; tell the user the audit was not independent.
4. Never re-read stages as skills or look for `study-*` directories; there are none.

Programmatic operations are handled by `studykit`, which stages invoke themselves. You run `studykit --version` (section 0.1), `studykit sources`, and `studykit progress set` for statuses you write (skipped/restore/consolidated/no-cards skips). Counting due cards, refreshing the queue, syncing reviewed status, and batch-verifying errata run stage `review`.

## 0.1 Check studykit (once per session, when first needed)

1. Run `studykit --version`; compare with `version` in `<skill-dir>/tool/studykit/pyproject.toml`.
2. If absent or older than source: run stage `setup` with `action=tool` (it installs/upgrades after user consent), then continue the original request.
3. If versions match, continue silently.

## 1. Locate the workspace

Workspace root = the directory containing `_config/`, found in the conventions order (current directory and parents → single direct child of current directory). Once found, all subsequent paths are relative to it; enter it before running commands.

- No `_config/` found: first use; run stage `setup`, then continue the request.
- If `_config/` exists, do not ask again; only run stage `setup` when the user explicitly wants to change preferences.
- Read `_config/preferences.md`; fill missing keys from the conventions defaults silently.

## 2. Locate material, type and genre

Run `studykit sources` for materials (name, type, genre, title, `path`, unit count, status counts), pending books, `layout_problems` and `contract_problems`.

- Match the material from the user's message (fuzzy match on folder names/titles allowed); if only one material and nothing else named, use it; if ambiguous, ask one question.
- If not yet a material, identify type with the table below and run the import flow (`references/flows.md`). Ask for or infer genre during import; refuse literary works, comics, audio/video, txt/Word/mobi and vertical books with an explicit explanation.
- For an existing material missing `genre:` in `source.md`, treat it as undeclared: ask or infer when it is next used, write `- genre: <genre>` into `source.md`, and continue without blocking.
- If `contract_problems` is non-empty: tell the user verbatim; if workspace is older, migrate per conventions (contract 3) then continue; if newer, run stage `setup` `action=tool`; do not write status while mismatched.
- If `layout_problems` is non-empty: tell the user in one sentence and migrate after consent (`git mv` to `materials/<type>/`), then re-run `studykit sources`.
- Note the selected material's `path` (e.g. `materials/book/<name>`) to build file paths; `--source` takes the material name.

| User gives | Type |
|---|---|
| A `.pdf`/`.epub` file, or a book awaiting import | book |
| A directory containing `.git`, a source archive, a Git hosting URL, "learn X source code", "how does X implement Y" | repo |
| Any other http(s) link | web |
| "Make a topic", "around X", "compare A and B", "how do several materials explain X" | topic |

Genres: `technical`, `nonfiction`, `math`, `language`, `paper` (definition and profiles in `references/genres/`). Genre is independent of type; repo defaults to `technical`.

## 3. Read status

For an existing material read `_meta/progress.md`, the latest `sessions/` file, `_meta/source.md` (type, genre, goal, level), and the day's teaching record when relevant. If any material has card files under `cards/`, run stage `review` with `action=count` once per session; if cards are due, mention it in one sentence without interrupting the user's request.

## 4. Routing (status takes precedence over literal wording)

First read the `Workflow` table of the material type profile to get the stage for each step: import stage, preparation stage (repo/topic), teaching stage (`teach` or `code-teach`). "Prepare" and "teach" below refer to the stage named in the profile.

| User intent | Action |
|---|---|
| Import / start learning new material | Import flow (`references/flows.md`) |
| Add articles / units to an existing material | That type's import stage with `action=add` |
| "Continue" with no specific instruction | Find any in-progress unit (prepared/previewed/taught/quizzed) and continue it; otherwise first `not-started` unit in `Learning order:` of `outline.md` (or by unit id). By status: not-started → prepare if required and not `u00`, else preview; prepared → preview; previewed → teach; taught → teaching audit first, then quiz (for repo, ask about a summary lab first); quizzed → prompt for consolidation. If everything done, suggest review |
| Preview / overview of a unit | Stage `preview` (prepare first if required and not done) |
| Explain a unit, section, concept or code snippet | Teaching stage (preview first if not previewed; prepare first if required) |
| Do a lab / run a verification | Stage `lab` |
| Quiz me / test / check mastery | Stage `quiz` (if unit is `taught` without a passed audit, run audit first) |
| Review / what to review today | Stage `review` |
| Review errata / clear unverified | Stage `review` with `action=errata` |
| Organize notes / make cards | Consolidation flow, but if the unit has not passed the quiz, explain first and suggest quiz first, then let the user decide |
| Skip / restore a unit | After confirmation `studykit progress set --source <material> --unit <unit> --status skipped` (use `--status not-started` to restore) |
| Where am I / progress | Answer from `studykit sources` and `progress.md`; do not run a stage |
| Question a claim ("is this outdated/correct") | Teaching stage with `section` set to that claim; it verifies and records an erratum |
| Want a diagram / interactive demo | Teaching stage with `section` set to that content; it decides and generates an HTML lesson page |

Even if a unit is `skipped` or not in the learning order, teach it normally after `progress set` restores it to `not-started`.

### Teaching audit and gates

Entering `quizzed` is gated by `studykit progress set`: it requires the latest `## Teach audit <unit>` in `sessions/` to be `passed` and the latest quiz round in `quizzes/<unit>.md` to be `passed`. Entering `consolidated` requires a valid non-empty `cards/<unit>.md`. Do not hand-edit these records or the `Quiz` column.

**Teaching audit** (gate before quiz): when the unit is fully taught (log `- Section progress:` is `n/n`) and the latest `## Teach audit <unit>` is not `passed`, run stage `teach-audit` with parameters `root=<..> source=<..> path=<..> unit=<..>`.
- `passed`: proceed to quiz.
- `gaps`: tell the user each gap, run the teaching stage with `section` pointing to the gap section, then re-run the audit. If the same unit still has gaps after two consecutive audits, let the user choose to keep teaching or go straight to the quiz; if they skip, note the skip in the log and pass `skip_audit=yes reason="user chose to skip the audit after two gap rounds"` to the quiz stage.
- If the audit ran in the current context, tell the user it was not independent; its record must say `Independent: no`.
- Old material with no coverage checklist: auditor reports "no coverage checklist"; suggest going straight to quiz and do not block (quiz stage uses `--skip-audit --reason "old material without coverage checklist"` if needed).
- Any deliberate gate bypass uses `studykit progress set --skip-audit` / `--skip-quiz` / `--no-cards` plus `--reason "..."`; the tool logs the reason in today's session file.

## 5. Import and consolidation flows

Complete steps are in `<skill-dir>/references/flows.md`; read it before executing when routing says "import flow" or "consolidation flow". See section 6 for parameter conventions.

## 6. Parameter conventions

Parameters are space-separated `key=value` pairs; quote values containing spaces: `root` (absolute workspace root, passed on every call), `source` (material name), `path` (material directory relative to workspace root from `studykit sources`), `unit` (e.g. `ch03` or `u03`), `goal`, `level`, `deadline`, `genre`, `mode` (`explain-first`/`ask-first`), `section`, `action`, plus type-specific parameters in flows.md. Isolated stages cannot see the conversation, so put all needed information in parameters.

## 7. Session start and wrap-up

- Start: if the user's message states intent, do it directly; otherwise ask one lightweight question (time available or what they want to do); suggest session amount from `daily_minutes`.
- Wrap-up: check and fill:
  1. `progress.md` statuses updated via `studykit progress set`, never by hand;
  2. `sessions/YYYY-MM-DD.md` has today's record (what was learned, sticking points, where to continue; teaching has section progress and coverage checklist; explanations are in `_meta/teaching/<unit>.md`);
  3. If cards changed, run stage `review` `action=queue` to refresh `review/queue.md`;
  4. Differences between material and authority recorded in `_meta/errata.md` and `- Errata:` lines in today's log;
  5. If online tools are available and `studykit errata list --status unverified --count` is non-zero, mention the backlog and ask whether to verify now (`review action=errata`); do not push.

## 8. Exceptions

- If a stage reports a failure or missing dependency (uv, git, OCR, lab environment): tell the user exactly what is missing and how to install it, verbatim; do not install software yourself and do not work around it. Installing/upgrading `studykit` only happens via stage `setup action=tool`.
- If a `studykit` command errors: first run `studykit selftest`. If self-test fails, installation is broken: run stage `setup action=tool` to reinstall; if self-test passes, tell the user the error verbatim. If `progress set` rejects a transition or gate, follow the prompt to go through the right step; never bypass with `--force` except genuine historical repair, and explain in the log. Gate skips only with their `--skip-*` flag and `--reason`.
- If `studykit` is missing or reports `uv trampoline failed to canonicalize script path`: run stage `setup action=tool`. Do not create a virtual environment in the system temp directory as a workaround.
- Do not reinstall or upgrade `studykit` while background tasks or isolated subagents are running.
- If a material's status files cannot be found: explain it may not be imported yet and suggest the import flow.
- If a stage reference file or type/genre profile cannot be found: explain the suite installation is incomplete and suggest copying the single `study/` directory again (see repository README).
