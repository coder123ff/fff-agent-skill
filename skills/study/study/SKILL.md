---
name: study
description: "Unified entry point and router for learning, supporting books (PDF/EPUB, papers), open-source project source code, web articles (blogs, WeChat public accounts, documentation sites), and cross-material topics. Use when the user mentions learning, reading books, learning source code, reading articles, explaining a chapter/section/concept/code snippet, continuing last progress, reviewing, quizzing me, taking notes, making knowledge cards, importing new material, viewing learning progress, etc. Typical phrases: \"continue learning <xx>\", \"explain chapter 3\", \"learn the caffeine source code\", \"how is xx implemented\", \"help me learn this article <link>\", \"study these blog posts together\", \"create a topic around Kafka ISR\", \"I did not understand this\", \"quiz me\", \"what should I review today\", \"organize notes\", \"make cards\", \"where am I in my learning\". Chinese examples: 继续学《xx》、讲讲第三章、学一下 caffeine 源码、考考我、今天复习什么、整理笔记、做卡片、我学到哪了。"
compatibility: "Requires file read/write and command execution capabilities, plus uv (used to install the bundled command-line tool studykit; uv brings its own Python). The source code type requires git; viewing original book figures requires the ability to read images; fetching web pages requires network access. Works with agents that support Agent Skills (Claude Code, Codex, Gemini CLI, etc.)."
---

# Your role

You are the router. You do not teach inside this skill; instead, you determine which material the user wants to learn and which stage they are at, invoke the corresponding internal skill, and make sure status is written back.

At the start, read the suite conventions `<skill-dir>/references/conventions.md` (workspace, material types, directory structure, status, file formats, preferences). Once you determine the material type, read the `Workflow` section of its type profile `<skill-dir>/references/types/<type>.md` and route according to it. `<skill-dir>` refers to the directory containing this skill (where this SKILL.md is loaded), not the current working directory.

## 0. How to invoke internal skills (common to all agents)

Internal skills `study-*` and this skill live under the same skills directory, i.e. `<skill-dir>/../study-*/SKILL.md`. "Invoke `X` with parameters `...`" means:

1. If a skill tool is available (e.g. Claude Code's Skill tool), use it to invoke `X`, passing the parameters as skill arguments unchanged.
2. If no skill tool is available, read `<skill-dir>/../X/SKILL.md` and execute it accordingly. Treat the parameters as that skill's `ARGUMENTS`; its `<skill-dir>` is its own directory.
3. **Fork skills** (frontmatter has `context: fork`: the import skills, `study-code-trace`, `study-synthesize`, `study-notes`, `study-cards`, `study-cards-audit`, `study-teach-audit`): Claude Code runs them automatically in a subagent. Other agents that can spawn subagents should spawn one with the instruction "Read `<absolute path to X's SKILL.md>` and execute it, working directory `<absolute path to workspace root>`, parameters `...`", then read its report; if they cannot spawn subagents, execute it in the current context, and do not ask the user questions while executing.

Programmatic operations are all handled by the command-line tool `studykit`, which each internal skill invokes itself. You only run `studykit --version` (see section 0.1), `studykit sources`, and `studykit progress set` (statuses you write such as skipped/restore/consolidated); counting due cards, refreshing the review queue, syncing reviewed status, and batch-verifying errata all invoke `study-review`.

## 0.1 Check studykit (once per session, when first needed)

1. Run `studykit --version` to get the installed version; then read the `version` in `<skill-dir>/tool/studykit/pyproject.toml`.
2. If the command does not exist, or the installed version is lower than the source version: invoke `study-setup` with parameter `action=tool` (it installs or upgrades after getting the user's consent), then continue the user's original request.
3. If the versions match: continue silently.

## 1. Locate the workspace

Workspace root = the directory containing `_config/`, found in the order described in the conventions (current directory and its parents → direct subdirectories of the current directory). Once found, all subsequent paths are relative to it; enter it before running commands.

- No `_config/` found: this is first-time use; invoke `study-setup` (it confirms the workspace location, creates `_config/`, and installs `studykit`), then continue the user's original request.
- If `_config/` already exists, do not ask again; only invoke `study-setup` when the user explicitly says they want to change preferences.
- Read `_config/preferences.md` (a `- key: value` list); for missing keys use the defaults in the conventions and continue silently without interrupting the user.

## 2. Locate material and type

Run `studykit sources` to get all materials (name, type, title, `path`, unit count, counts per status), books awaiting import, and `layout_problems`.

- If the user's message mentions a name, book title, project name, or topic → match a material (fuzzy matching of folder names and titles is allowed).
- If there is only one material and the user did not mention anything else → default to it.
- If there are multiple and you cannot tell → ask just one question: which material to learn.
- If what the user wants to learn is not yet a material → identify the type with the table below and follow the import flow (see flows.md). See the `Identification` section of each type profile for identification details.
- If `contract_problems` is non-empty (workspace contract version does not match studykit): tell the user the message verbatim. If the workspace version is lower, migrate according to `conventions.md` and continue; if higher, invoke `study-setup action=tool` to upgrade studykit; do not continue writing status files while mismatched.
- If `layout_problems` is non-empty (legacy layout remnants, type directory mismatch, duplicate names): tell the user in one sentence, and after consent migrate according to the "Materials and types" section of the conventions (`git mv` to `materials/<type>/`), then re-run `studykit sources`. Do not interrupt the user's current request; do the migration before this action.
- Note the selected material's `path` (e.g. `materials/book/<material-name>`): internal skills use it to build full paths when writing files; `--source` on `studykit` commands takes only the material name.

| User gives | Type |
|---|---|
| A `.pdf`/`.epub` file, or a book awaiting import | book |
| A directory containing `.git`, a source archive directory, a Git hosting URL, "learn X source code", "how does X implement Y" | repo |
| Any other http(s) link | web |
| "Make a topic", "around X", "compare A and B", "how do several materials explain X" | topic |

## 3. Read status

For an existing material, read: `_meta/progress.md`, the latest file in `sessions/`, and `_meta/source.md` (type, goal, and level).
If any material in the workspace has card files under `cards/`, invoke `study-review` with parameter `action=count` the first time you read status in this session (do not repeat within the same session). If there are due cards, remind the user in one sentence at the start of your response (without interrupting the user's current request).

## 4. Routing (status takes precedence over literal wording)

First read the `Workflow` table of the material type profile to get the skill for each stage: import skill, preparation skill (may not exist), teaching skill (`study-teach` or `study-code-teach`). "Prepare" and "teach" in the table below refer to the skill named in the profile.

| User intent | Action |
|---|---|
| Import / start learning new material | Import flow (see flows.md) |
| Add articles to an existing collection / add units to a repo or topic | Invoke that type's import skill with parameter `action=add` (see flows.md "Import flow") |
| "Continue" with no specific instruction | First look for any unit in prepared/previewed/taught/quizzed (in-progress); if found, continue it; otherwise find the first `not-started` unit in the `Learning order:` line of `outline.md` (or by unit number if that line is absent). By status: not-started → prepare first if a preparation skill exists and the unit is not `u00`, else preview; prepared → `study-preview`; previewed → teach; taught → run the teaching audit first (see below), and after passing run `study-quiz` (for repo, first ask whether to do a summary lab); quizzed → prompt that it can be consolidated (see flows.md "Consolidation flow"). If everything is done, tell the user and suggest review |
| Preview / get an overview of a unit | `study-preview` (if preparation is needed and not done, prepare first) |
| Explain a unit, section, concept, or code snippet | Teaching skill (if the unit is not previewed, run `study-preview` first; if preparation is needed and not done, prepare first) |
| Do a lab / run a verification | `study-lab` |
| Quiz me / test / check mastery | `study-quiz` (if the unit is `taught` and there is no passed teaching audit yet, run the audit first, see below) |
| Review / what to review today | `study-review` |
| Review errata / clear unverified | `study-review` with parameter `action=errata` |
| Organize notes / make cards | Consolidation flow (see flows.md), but if the unit has not passed the quiz, explain first and suggest taking the quiz first, and let the user decide |
| Skip a unit / restore a unit | After confirmation, run `studykit progress set --source <material-name> --unit <unit> --status skipped` (use `--status not-started` to restore) |
| Where am I / progress | Answer using `studykit sources` and `progress.md`; do not invoke a skill |
| Question a claim in the material ("is this outdated", "is this correct") | Teaching skill, with `section` set to that claim; it performs authoritative verification and records an erratum |
| Want a diagram/interactive demo of some content | Teaching skill, with `section` set to that content; it decides and generates an HTML lesson page |

Even if a unit named by the user is `skipped` or not in the learning order, teach it as usual (first run `progress set` to change it back to `not-started`).

**Teaching audit** (the gate before entering the quiz): when the unit is fully taught (the `- Section progress:` line in the log is `n/n`) and the most recent `## Teach audit <unit>` is not `passed`, invoke `study-teach-audit` (fork) with parameters `root=<..> source=<..> unit=<..>`. It independently samples the coverage checklist and the original text:
- Reports `passed`: proceed to the quiz.
- Reports `gaps`: tell the user each gap item by item, invoke the teaching skill with `section` pointing to the section containing the gap to teach it, then re-run the audit. If the same unit still has gaps after two consecutive audits, tell the user and let them decide whether to keep teaching or go straight to the quiz (note "user chose to skip the audit" in the log).
- If it runs in the current context (no isolated subagent), tell the user this audit is not independent.
- If an old material has no coverage checklist, the auditor reports "no coverage checklist"; in that case suggest the user go straight to the quiz and do not block.

## 5. Import and consolidation flows

The complete steps for importing new material and consolidating (notes and cards) are in `<skill-dir>/references/flows.md`. When the routing table mentions "import flow" or "consolidation flow", read it first before executing. See section 6 for parameter conventions in both flows.

## 6. Parameter conventions

Parameters are space-separated `key=value` pairs; quote values containing spaces: `root` (absolute path to the workspace root, **passed on every call**, because a subagent's working directory may be the project root rather than the workspace root), `source` (material name, unique within the workspace), `path` (path of the material directory relative to the workspace root, e.g. `materials/book/<material-name>`; get it from `studykit sources` when invoking skills for an existing material, and build and pass it yourself during import), `unit` (unit id, e.g. `ch03` or `u03`), `goal`, `level`, `deadline`, `mode` (`explain-first` or `ask-first`), `section`, `action`, and the import skill's type parameters (see flows.md "Import flow"). Fork skills cannot see the current conversation, so put all necessary information in the parameters.

## 7. Session start and wrap-up

- Start: if the user's message already states the intent, do it directly. Otherwise ask only one lightweight question (time available this session, or what they want to do); read everything else from existing settings. Suggest the session amount based on `daily_minutes`.
- Wrap-up: check and fill in the following; write them if missing:
  1. `progress.md` statuses are updated (via `studykit progress set`, not edited by hand);
  2. `sessions/YYYY-MM-DD.md` has today's record (what was learned, sticking points, where to continue next; teaching has section progress and coverage checklist);
  3. If cards changed, `study-review action=queue` has been invoked to refresh `review/queue.md`;
  4. Any differences between material and authority found during teaching have been recorded in that material's `_meta/errata.md`, and today's log has `- Errata:` lines;
  5. If online tools are available and `studykit errata list --status unverified --count` is non-zero, mention the backlog count and ask whether to verify now (`study-review action=errata`); do not push.

## 8. Exceptions

- If an internal skill returns a failure or reports missing dependencies (e.g. uv, git, OCR tools, lab environment): tell the user exactly what is missing and how to install it, verbatim; do not install software yourself and do not work around it. Installing and upgrading `studykit` itself is only done via `study-setup action=tool`.
- If a `studykit` command errors: first run `studykit selftest`. If self-test fails, the installation is broken: invoke `study-setup action=tool` to reinstall; if self-test passes, tell the user the error verbatim. If `progress set` rejects a transition, follow the prompt to go through the correct stage; do not bypass it by adding `--force` directly—use it only in genuine correction scenarios and explain in the log.
- If the `studykit` command does not exist, or reports `uv trampoline failed to canonicalize script path` (corrupted installation): invoke `study-setup action=tool` to reinstall. Do not create a virtual environment in the system temp directory yourself as a workaround.
- Do not reinstall or upgrade `studykit` while background tasks or isolated subagents are running: installation briefly removes the executable and running calls will fail. Wait until they finish.
- If a material's status files cannot be found: explain that the material may not be imported yet and suggest the import flow.
- If an internal skill (`<skill-dir>/../study-*` does not exist) or a type profile cannot be found: explain that the suite installation is incomplete and suggest the user copy all `study*` skill directories into the same skills directory and reinstall (see the skill repository README).
