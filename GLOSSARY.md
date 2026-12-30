# fff-agent-skill

A repository dedicated to Agent Skills. It is the authoritative source for the skills it contains: development, packaging and release all happen here; consumer projects only hold installed copies.

## Language

**Skill**:
A directory containing `SKILL.md`, the smallest capability unit an agent can load and execute.
_Avoid_: plugin, command

**Suite**:
A folder containing one or more **skills** that must be installed together in the same skills directory, plus suite-level shared assets (such as source code for a bundled CLI tool). A suite is the smallest installation unit; a single skill can also be a suite.
_Avoid_: category, directory, package bundle

**Authoritative source**:
The directory of a **suite** in this repository. Skills of the same name in a consumer project are installed copies; any change must flow back to the authoritative source.
_Avoid_: master copy, upstream

## Learning domain

**Workspace**:
The directory where a learner keeps preferences, profile and all **materials**. A project may contain one workspace.
_Avoid_: project, notebook library

**Material**:
One thing to learn, with a name, a type and one or more **units**. The four types are book (including papers and specifications), source code repository, web article collection, and cross-material topic. Material names are unique within a workspace.
_Avoid_: course, textbook, asset

**Type profile**:
A document describing how one **material** type works: how to identify and import it, how to cite sources, and how to teach and quiz it.
_Avoid_: template, configuration

**Genre**:
The content and teaching form of a **material** (technical, nonfiction, math, language, paper), independent of its type. It selects the profile that governs points, teaching, exercises, quizzes and cards.
_Avoid_: category, subject

**Unit**:
The smallest complete chunk of a **material**: a chapter of a book, one web article, or one topic within a source repository or topic. The unit id is its unique identifier.
_Avoid_: chapter, lesson, module

**Status**:
The learning stage a **unit** is in: not-started, prepared, previewed, taught, quizzed, consolidated, reviewed; plus skipped. It can only move forward one step or roll back to redo.
_Avoid_: progress, phase

**Import**:
Turn raw source material into a **material**: extract content, split **units**, and produce inspectional-reading conclusions and a suggested learning order.
_Avoid_: upload, parse

**Prepare**:
For **materials** whose source is not prose, such as source code and topics, turn each unit into a teachable guide or synthesis text first. Books and web articles have no preparation step.
_Avoid_: setup, lesson planning

**Preview**:
A light survey of a **unit** before teaching: outline its position and core questions, and mark claims that need checking against authoritative sources.
_Avoid_: pre-read

**Teach**:
Explain all points of a **unit** to the learner section by section, and finish by writing a **coverage checklist**. The goal is that the learner does not need to read the original and still misses no point.
_Avoid_: lecture, summarize

**Coverage checklist**:
All points listed when a **unit** is taught, each marked taught or skipped with a reason.
_Avoid_: outline, table of contents

**Teaching record**:
The record of each explanation, written before it is sent to the learner, kept with the **material** so an independent audit can check what was actually taught.
_Avoid_: transcript, teaching log

**Core concept**:
A concept that the core question of a **unit** depends on, or that later units depend on; not every point in the unit.
_Avoid_: key knowledge, key point, fact

**Core-concept question**:
A **quiz** question that tests a **core concept**. Every core concept must be covered by a question; the number follows the core concepts, with no ratio quota.
_Avoid_: key question, must-test question

**Teaching audit**:
An independent check, by a party that does not rely on the teaching context, that goes back to the source and compares it with the **teaching record** and **coverage checklist** to verify whether the checklist is complete and whether sampled points were really taught and taught correctly. It reports its sample size and whether it was independent. Only a passing audit allows moving on to the quiz.
_Avoid_: review, recheck

**Quiz**:
Questions on a taught **unit** to check mastery. Passing requires reaching the total-score threshold and scoring above zero on every core-concept question.
_Avoid_: exam

**Consolidate**:
After a quiz passes and the learner confirms, turn the **unit** into notes and **cards**, then have an independent audit check the cards.
_Avoid_: summarize, archive

**Card**:
A question/answer or cloze item holding one minimal piece of information, with source citation and review-scheduling data.
_Avoid_: flashcard, item

**Review**:
Redo due **cards** according to a spaced-repetition algorithm. A unit counts as reviewed when all its cards have sufficiently long intervals.
_Avoid_: revision

**Erratum** (plural: errata):
A difference recorded on a **material**: the material's claim disagrees with an authoritative source. Only verified errata may enter notes, cards and quizzes.
_Avoid_: error, correction

**Contract**:
The agreed file and directory formats of a **workspace**, with a version number. Skills and command-line tools read and write according to it.
_Avoid_: specification, schema

**Stage**:
A step of the learning workflow (import, preview, teach, audit, quiz, ...) described by a reference file inside the single `study` skill. The router selects a stage and passes it self-contained parameters.
_Avoid_: internal skill, subskill

**Router**:
The role of the `study` skill: determine which **material** the learner is studying and which **status** it is in, run the corresponding **stage**, and ensure state is written back. It does not teach itself.
_Avoid_: controller, dispatcher
