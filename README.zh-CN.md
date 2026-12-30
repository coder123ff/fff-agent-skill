# fff-agent-skill

[English](README.md) | 简体中文

一个 Agent Skills 仓库。每个技能组放在 `skills/<技能组>/` 下，是该组技能的唯一权威源。后续会在这里加入更多技能组；目前仓库包含 **study** 技能组：一个与具体 agent 无关的 `study` 技能。

## study 技能组

`study` 把学习材料变成一条可暂停、可续上的引导式学习流程，支持：

- 书籍：PDF/EPUB，包括论文和规范；
- 源码仓库：固定在指定提交上学习；
- 网页文章：单篇或合集；
- 跨资料专题：围绕一个问题对照多份资料。

每份资料还有一个体裁（genre）——`technical`、`nonfiction`、`math`、`language`、`paper`——决定如何提取要点、讲解、练习、测验和制卡。文学作品、漫画、音视频、txt/Word/mobi 和竖排书在导入时会被明确拒绝。

### 设计理念

- **一个技能，阶段用参考文件组织。** `study` 是唯一的调度入口，各阶段说明放在 `references/stages/` 下。它判断你正在学哪份资料、处于哪个环节，然后在当前对话或独立子 agent 中执行对应阶段。你只需要和 `study` 对话。
- **工作区记住一切。** 偏好、画像、进度表、讲解记录、笔记、卡片、测验和会话日志都存在同一个工作区里。随时可以停下，下次说“继续学习”，`study` 会从上次的位置接着来。
- **分环节，有关卡。** 单元按 `not-started → prepared → previewed → taught → quizzed → consolidated → reviewed`（另有 `skipped`）推进。讲解覆盖和卡片要经过独立核对才被信任；`studykit progress set` 直接读取工作区记录，进入 `quizzed` 需要通过的测验和讲解核对，进入 `consolidated` 需要有效卡片。
- **一切有出处。** 讲解、笔记、卡片和测验都标出材料中的具体页码、小节或 `path:line`。可能过时的论断会与权威资料核对并记入勘误；`studykit` 会校验 `path:line` 引用和卡片格式。
- **按内容定，不凑数。** 测验题量和卡片数量按核心概念数与实际需要决定，不设固定配额；体裁档案决定形式（数学带提示的练习、语言原文导读和双向词汇卡、论文批评式测验）。
- **随包命令行工具做机械操作。** 附带的 `studykit` 负责 PDF/EPUB 分章与图表提取、网页快照、按钉住的提交读仓库、FSRS 间隔复习调度，以及状态迁移、关卡和文件格式校验。

### 学习流程

`导入 → 预习 → 讲解 → 讲解核对 → 测验 → 沉淀（笔记 + 卡片 + 卡片审核） → 复习`

源码单元在预习前多一步备课（`code-trace`）；专题单元用 `synthesize` 备课。

## 安装

只需把 `skills/study/study/` 这一个目录复制到技能目录。请从 git 克隆后复制，避免带上 `.venv`、`dist` 等开发产物。

| 目标目录 | 读取它的 agent |
|---|---|
| `<工程>/.claude/skills/` 或 `~/.claude/skills/` | Claude Code |
| `<工程>/.agents/skills/` 或 `~/.agents/skills/` | Codex CLI、Gemini CLI、pi、DSH 及其他遵循 Agent Skills 跨客户端约定的 agent |

工程级只对该工程生效，用户级（`~`）对本机所有工程生效。如果某个 agent 同时扫描两个目录并提示技能重名，只保留它需要的那一份。

bash：

```bash
cp -r skills/study/study <工程>/.claude/skills/
```

PowerShell：

```powershell
Copy-Item -Recurse -Force skills/study/study <工程>/.claude/skills/
```

**升级**：先删除目标里旧的 `study`、`study-*` 目录，再复制新的 `study` 目录，避免已从源仓库删除的文件残留。

**项目信任**：有的 agent 只在用户信任工程后才加载工程级技能。例如 pi 在信任工程前不显示 `.agents/skills/` 下的技能，需要在界面里信任该工程，或启动时加 `--approve`。不想逐个工程信任，可以装到用户目录。

## 使用

在工程里直接告诉 agent 你想学什么：

- “我想学一本书”“学一下这本 PDF”
- “学一下 caffeine 源码”“xx 是怎么实现的？”
- “帮我学这篇文章 <链接>”
- “围绕 Kafka ISR 做个专题”“对比 A 和 B”
- “继续学习”“考考我”“复习”“做卡片”“我学到哪了”

首次使用时，setup 阶段会初始化工作区，用推荐默认值问你几个问题，并在征得同意后用 `uv` 安装随包附带的 `studykit` 命令行工具。

## 依赖

- [uv](https://docs.astral.sh/uv/)：安装随包附带的 `studykit`。uv 自带 Python，无需预装系统 Python。setup 阶段经你同意后用 `uv tool install` 安装或升级它。
- git：学习源码仓库时需要。
- OCR（可选）：扫描件 PDF 需要 `ocrmypdf` 和 `tesseract`（含所需语言包）；缺什么 `studykit env` 会给出提示。
- 读图能力（可选）：agent 需要能看图片，才能查看原书页面和网页图片。
- 联网工具（可选）：WebSearch/WebFetch 等；没有时，需要核对的论断记为 `unverified`。
