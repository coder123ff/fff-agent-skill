---
name: study-setup
description: "Internal skill invoked by study when no workspace (`_config/`) is found or studykit is missing/outdated; users do not trigger it directly. Determines the location of the learning workspace, creates the learning preferences configuration and learner profile, registers the entry point in the project instruction file, and installs or upgrades the command-line tool studykit with uv."
user-invocable: false
---

**Parameters**: parameters passed by the caller (in Claude Code via `$ARGUMENTS`; in other environments the `key=value` text the caller gives you); may be empty. Optional `root=<workspace root>` (passed when reconfiguring), `action=tool` (only install or upgrade studykit; go straight to section 6, then hand control back to `study`).

This skill runs in the main conversation and interacts with the user. Flow: explore → report and ask → show drafts for user edits → only then write → install studykit. The goal is to get the user learning as quickly as possible: use defaults wherever defaults work.

Templates are in `<skill-dir>/templates/`: `learner.md`, `preferences.md`, `contract.md`. `<skill-dir>` refers to this skill's directory (where this SKILL.md is loaded), not the current working directory.

## 1. Explore
- **Project root**: the current directory (the directory the agent started in). Check whether it is a code project (has `.git/`, `package.json`, `pom.xml`, `pyproject.toml`, `src/`, etc.).
- **Existing materials**: use `studykit sources` (when installed) or manually check `materials/<type>/` and `.pdf`/`.epub` files and directories containing `_meta/source.md` in the direct subdirectories of the current directory. If a legacy layout is found (materials at the root), suggest migration according to the "Materials and types" section of the conventions.
- **Existing workspace**: `root` was passed, or `_config/` exists in the current directory, a parent directory, or a direct subdirectory. If so, this is reconfiguration: read the existing content first, change only what the user wants to change, and do not overwrite other content.
- **Project instruction file**: `AGENTS.md`, `CLAUDE.md`, `GEMINI.md` at the project root, and whether any of them contains a `## Study` block.
- **Source library clue**: local source code directories mentioned in the project instruction file or the user's message (can be suggested as `repo_library`).

## 2. Report and ask
First explain in one or two sentences what you found, then ask all of the following in a single message. Give the recommended answer first for each item so the user can reply "all recommended":

1. **Workspace location**: recommendation rule—if the current directory already has materials, or is not a code project, recommend the current directory; if it is a code project with no materials, recommend `./study/` (to avoid mixing with project files).
2. **Default language**: recommend `language: en` (keep technical terms as written).
3. **Interaction rhythm**: recommend `balanced` (adapts to unit familiarity). Options: `interactive` (more questions), `lecture-first` (explain thoroughly before asking).
4. **Roughly how much time available for learning each day**: recommend 30 minutes.
5. **Background** (may skip, fill in later): field and experience in one or two sentences, written into `learner.md` to help teaching choose examples.
6. **Source library directory** (may skip): the local directory that stores source code repositories; later "learn X source code" will look here first. Provide a recommended value if you found a clue during exploration.
7. **Whether to register the entry point in the project instruction file**: recommend registering (see step 4).
8. **Whether to install the command-line tool studykit**: recommend installing (see section 6). It is needed to import books and web pages, read source code, view original book figures, and schedule reviews; it installs in a standalone uv-managed environment and does not affect system Python.

Quiz, card, and review parameters use defaults directly (quiz limit 10 questions, actual questions depend on content and are not padded; pass line 80%; reference card limit per unit 10 to 25; 20 cards per review session); just mention them in one sentence in the report, and change them if the user wants. Do not ask again about information the user already provided in the conversation.

## 3. Confirm
Show the user the contents of `_config/learner.md`, `_config/preferences.md`, and the block to append to the instruction file, and let them revise.

## 4. Write
- Create `_config/` in the workspace root, write `learner.md` and `preferences.md` starting from the templates, and copy `contract.md` verbatim (records the workspace contract version; do not show it to the user, do not edit it). Preference format is a `- key: value` list; use the key names in the template and do not add or remove keys. If the user skips background, keep the template placeholder in `learner.md`; if the user skips the source library, leave `repo_library:` empty.
- **Register the entry point** (when the user agrees). The goal is to let agents that do not auto-match skills know to use `study` and know where the workspace is. Block content:

```markdown
## Study

- Learning-related requests (books, source code, articles, topics; teaching, quizzes, review, notes, cards, importing new material, progress) always use the `study` skill, which dispatches the other `study-*` internal skills.
- Learning workspace: `<path of workspace relative to project root, e.g. . or study/>`; preferences are in its `_config/preferences.md`, and the learner profile is in `_config/learner.md`.
- Original materials (original books, web snapshots, repositories being studied) are read-only; never overwrite existing notes and cards without confirmation.
```

- **Which instruction file to write to** (only at the project root; do not create extra files):
  - Existing block: update in place, do not touch surrounding content.
  - Existing `AGENTS.md`: write into it (Codex, Gemini, etc. read it). If there is also a `CLAUDE.md` and it does not contain `@AGENTS.md`, ask the user whether to add a line `@AGENTS.md` to `CLAUDE.md` so Claude Code reads it too.
  - Only `CLAUDE.md` or only `GEMINI.md`: write into it.
  - None of them: ask which agents the user uses. Claude Code only → create `CLAUDE.md`; others or mixed → create `AGENTS.md`, and for mixed use also create a `CLAUDE.md` containing only the single line `@AGENTS.md`. Get consent before creating.
- If the workspace is not the project root, do not create an additional instruction file inside the workspace.

## 5. Wrap up
Do section 6 first (if the user agreed to install in step 2). Then tell the user setup is complete, where the workspace is, and that they can edit `_config/*.md` directly to adjust preferences; how to start: put a book (`.pdf`/`.epub`) into `materials/book/<book-name>/`, give a repository path or say "learn X source code", give an article link, or say "make a topic around X". Then hand control back to `study`, giving it the absolute path of the workspace root, to continue the user's original request.

## 6. Install or upgrade studykit

The studykit source is at `<skill-dir>/../study/tool/studykit/` (denoted `TOOL` below; use the absolute path in commands); the version is the `version` in its `pyproject.toml`.

1. **Check uv**: run `uv --version`. If uv is missing, stop and tell the user the install command for their system to run themselves (they may need to reopen the terminal afterward):
   - Windows (PowerShell): `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`, or `winget install --id=astral-sh.uv -e`
   - macOS / Linux: `curl -LsSf https://astral.sh/uv/install.sh | sh`; on macOS, `brew install uv` also works

   In Claude Code, you can prompt the user to type `! <command>` to run it directly in the session.
2. **Confirm**: for `action=tool`, first ask the user in one sentence, e.g. "Install (or upgrade from 0.3.0 to 0.4.0) the learning tool studykit with `uv tool install`, okay?". On first setup, the user already answered in step 2, so do not ask again.
3. **Install**: `uv tool install --force TOOL` (the same command is used for upgrades). uv builds the source in place and downloads the build backend, Python, and dependencies on demand (pypdfium2, trafilatura, GitPython, etc., all have prebuilt wheels); network access is needed.
4. **Verify**: `studykit --version` should output the version from `pyproject.toml`, and `studykit selftest` should output "self-test passed".
   - If the `studykit` command is not found: run `uv tool update-shell` and ask the user to reopen the terminal or agent session. Before that, you can find the directory with `uv tool dir --bin` and invoke `<that directory>/studykit` by its full path.
   - If self-test fails: tell the user the output verbatim; do not work around it.
5. Tell the user in one sentence which version was installed. Then run `studykit env`: if git is missing, remind them "learning source code needs git" and give the install method from `hints`; scanned-document OCR requires additionally installing ocrmypdf and tesseract, needed only when importing scans, so do not install them here.
