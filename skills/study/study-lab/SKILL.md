---
name: study-lab
description: "Internal skill invoked by study or the teaching skills; users do not trigger it directly. Designs and runs a minimal reproducible experiment for a learning question: first asks the user to predict the result, and after consent writes and runs code under the material's labs/, then explains differences against the prediction. Most commonly used for source code; also usable for books (e.g. databases, JVM, networking)."
user-invocable: false
---

**Parameters**: `root=<workspace root> source=<material name> path=<material directory, e.g. materials/repo/xx> unit=<unit> [question=<question to verify>]`. All paths are relative to `root`. This skill runs in the main conversation and interacts with the user. Below, `<src>` refers to `path` (when not passed, look it up by `source` via `studykit sources`).

**Purpose**: let the user see for themselves things that static reading cannot clarify, such as actual call order, interleavings under concurrency, an object's memory layout, the actual value of a counter, or behavior after a configuration change. One lab answers one question.

## Conventions used by this skill
- Lab directory `<src>/labs/<unit>-<slug>/` (slug uses lowercase letters, digits, and hyphens; if a directory with the same name exists, append `-2`), containing: `README.md`, `src/`, run scripts (write `run.ps1` on Windows, `run.sh` on other systems; write at least one for the user's current system), `out/` (run output).
- Fixed sections in `README.md`: `## Question`, `## Prediction` (the user's own words), `## Environment` (JDK/build tool/dependency versions used), `## Steps`, `## Result` (key output excerpts), `## Conclusion` (differences from the prediction and why, citing `path:line` or the material citation).
- Append `## Lab <unit>` to session log `sessions/YYYY-MM-DD.md`: question, prediction, result, conclusion, lab directory.
- Read `<src>/_meta/source.md` for the material type; for repo materials read the unit guide's `Experiment ideas`; read code with `studykit repo show/grep --source <src>`.

## Hard rules
- **Never write into the repository being studied, and do not build or run inside the repository directory.** Lab code is written only under `labs/`.
- Do not install software, change system configuration, or change environment variables. If a JDK, Maven, database, or similar environment is missing, tell the user what is missing and how to install it, and let the user decide.
- Before taking action, show the plan to the user and get consent; if dependencies must be downloaded (network), the run will take more than about 2 minutes, or it will use a lot of memory or disk, state that in the plan.
- Do not do destructive operations, and do not connect to the user's production environment or real databases; if a database is needed, use only a local test instance explicitly specified by the user.
- Do not put any secrets or personal information in lab code.

## Steps

1. **Define the question**: use `question` if provided; otherwise pick one from the unit guide's `Experiment ideas` (repo) or this unit's content that best deepens understanding, and tell the user in one sentence what will be verified.
2. **Choose the approach** (the minimal one that can yield a conclusion fastest):
   - Depending on the library being studied: use the same release as the pinned version (e.g. Maven coordinates `com.github.ben-manes.caffeine:caffeine:<version>`). If the pinned commit has no corresponding release, use the nearest release and explain possible differences between the two.
   - Observing JVM or runtime behavior: use the JDK already installed locally with diagnostic flags (e.g. `-Xlog:gc*`, `-Xlog:class+load`, `jcmd`), use JOL to print object layout, or a minimal `main` program to print internal state (use reflection to read private fields if necessary, and explain this is only for observation).
   - Verifying just a piece of logic: copy a minimal equivalent version of that logic into the lab and run it (note the source `path:line`), or write a minimal unit test.
   - First use read-only commands to check the environment (e.g. `java -version`, `mvn -v`, `gradle -v`, `go version`).
3. **Ask the user to predict**: ask one concrete prediction question ("What do you think line 3 of the output will be?" "Will the evicted entry be A or C?"), and **stop and wait for the answer**. The user may say they don't know; record that as "no prediction".
4. **Give the plan and get consent**: files to be written (list paths), commands to run, environment needed, whether network is needed to download dependencies (will be written to the user's local dependency cache, e.g. `~/.m2`), estimated time. Start only after the user agrees; if they disagree, ask how they want to adjust or give up the lab and return to teaching.
5. **Write the code**: keep code minimal; comments explain what each part verifies and where it corresponds to in the source code. The run script writes output to `out/` as well.
6. **Run**: run as planned with reasonable timeouts; on error, read the error, fix the lab code, and retry; if it fails twice, stop and tell the user where you are stuck.
7. **Explain the result**: extract the key output (do not dump the whole log) and compare it with the user's prediction: if it matches, follow up with "Why does this happen?"; if not, explain why clearly, going back to the code at `path:line` or the material citation. If the result disagrees with the unit guide or notes, the experiment and code take precedence; tell the user, and correct the guide (for repo materials, run `studykit repo check-refs` after correcting).
8. **Record**: fill in Result and Conclusion in `README.md`; append `## Lab <unit>` to the session log. Then hand control back to the caller to continue teaching or proceed to the quiz.
