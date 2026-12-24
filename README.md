# fff-agent-skill

English | [简体中文](README.zh-CN.md)

A repository of Agent Skills. Every suite lives under `skills/<suite>/` and is the single source of truth for the skills it contains. More skill suites will be added here over time. Currently this repository contains the **study** suite.

## The study suite

`study` turns learning material into a guided, resumable learning workflow. It supports:

- books: PDF/EPUB, including papers and specifications;
- source code repositories (pinned to a specific commit);
- web articles, either as a single article or as a collection;
- cross-material topics built around one question.

### Design ideas

- **One entry point, internal skills per stage.** `study` is the router. It works out which material and stage you are in, then calls a focused internal skill (`study-preview`, `study-teach`, `study-quiz`, ...). You always just talk to `study`.
- **A workspace that remembers.** Your preferences, profile, progress table, notes, cards, quizzes and session logs live in one workspace on disk. Stop at any point and say "continue" later; `study` picks up where you left off.
- **Stages with real gates.** A unit moves through `not-started → prepared → previewed → taught → quizzed → consolidated → reviewed` (plus `skipped`). Teaching coverage and cards are checked by an independent audit before they are trusted, and a quiz must pass before a unit is consolidated.
- **Everything is sourced.** Teaching, notes, cards and quizzes cite the exact page, section or `path:line` in the material. Claims that may be outdated are checked against authoritative sources and recorded as errata; `studykit` validates `path:line` citations and card formats.
- **Content-driven, not quota-driven.** Quizzes and cards are sized by the number of core concepts and what actually needs practice, not by a fixed count.
- **A companion CLI does the deterministic work.** The bundled `studykit` command extracts PDF/EPUB chapters and figures, captures web snapshots, reads repositories at a pinned commit, schedules reviews with FSRS, and validates state transitions and file formats.

### Study flow

`Import → Preview → Teach → Teaching audit → Quiz → Consolidate (notes + cards + card audit) → Review`

Source-code units add a preparation step (`study-code-trace`) before previewing; topic units are prepared with `study-synthesize`.

## Install

Copy every directory under `skills/study/` into one skills directory. All `study*` skills must sit together in the same directory because `study` calls them via `../study-*`. Clone the repository before copying so development artifacts such as `.venv` and `dist` are not included.

| Target directory | Agents that read it |
|---|---|
| `<project>/.claude/skills/` or `~/.claude/skills/` | Claude Code |
| `<project>/.agents/skills/` or `~/.agents/skills/` | Codex CLI, Gemini CLI, pi, and other agents following the Agent Skills cross-client convention |

Project-level installs apply only to that project; user-level (`~`) installs apply to all projects on the machine. If an agent scans both locations and warns about duplicate skill names, keep only the copy it needs.

bash:

```bash
cp -r skills/study/* <project>/.claude/skills/
```

PowerShell:

```powershell
Copy-Item -Recurse -Force skills/study/* <project>/.claude/skills/
```

**Upgrade**: delete the old `study` and `study-*` directories in the target first, then copy the new ones, so files removed from the source do not linger.

**Project trust**: some agents only load project-level skills after you trust the project. For example, pi (tested on 1.8.0) does not expose `.agents/skills/` until the project is trusted; trust it in the UI or start with `--approve`. To avoid trusting every project, install at user level.

## Usage

In a project, just tell your agent what you want to learn:

- "I want to learn a book", "Learn this PDF"
- "Study the caffeine source code", "How is X implemented in ...?"
- "Help me learn this article <link>"
- "Make a topic around Kafka ISR", "Compare A and B"
- "Continue learning", "Quiz me", "Review", "Make cards", "Where am I?"

`study-setup` initializes the workspace on first use, asks a few questions with sensible defaults, and installs the bundled `studykit` CLI with `uv` after your consent.

## Requirements

- [uv](https://docs.astral.sh/uv/): installs the bundled `studykit` CLI. uv brings its own Python, so no system Python is needed. `study-setup` asks before installing or upgrading it with `uv tool install`.
- git: needed for source-code materials.
- OCR (optional): `ocrmypdf` and `tesseract` with the needed language packs for scanned PDFs; `studykit env` prints hints for what is missing.
- Image reading (optional): the agent needs vision support to inspect original book pages and web images.
- Web tools (optional): WebSearch/WebFetch or similar; without them, claims that need checking are marked `unverified`.
