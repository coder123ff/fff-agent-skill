# fff-agent-skill

Agent Skills 仓库，收录的技能以本仓库为唯一权威源。术语见 [GLOSSARY.md](GLOSSARY.md)，设计决定见 [docs/adr/](docs/adr/)。

## 安装

安装就是把技能组目录下的**全部**技能目录复制到目标技能目录。例如 study 技能组（`skills/study/` 下 18 个技能）必须装在**同一个**目录下，因为 `study` 按 `../study-*` 找内部技能。请从 git 克隆复制，不要从开发过的工作目录复制（会带上 `.venv`、`dist`）。

| 目标目录 | 读取它的 agent |
|---|---|
| `<工程>/.claude/skills/` 或 `~/.claude/skills/` | Claude Code |
| `<工程>/.agents/skills/` 或 `~/.agents/skills/` | Codex CLI、Gemini CLI、pi 及其他遵循 Agent Skills 跨客户端约定的 agent |

工程级只对该工程生效，用户级（`~`）对本机所有工程生效。如果某个 agent 同时扫描两个目录并提示技能重名，只保留它需要的那一个。

bash：

```
cp -r skills/study/* <工程>/.claude/skills/
```

PowerShell：

```
Copy-Item -Recurse -Force skills/study/* <工程>/.claude/skills/
```

**升级**：先删除目标里旧的 `study`、`study-*` 目录再复制，避免残留已删除的文件。

**项目信任**：有的 agent 只在用户信任项目后才加载项目级技能。例如 pi（1.8.0 实测）：不信任时 `.agents/skills/` 下的技能不出现，需在交互中信任该项目，或启动时加 `--approve`。不想逐个工程信任，可装到用户目录。

## study 技能组的依赖

- [uv](https://docs.astral.sh/uv/)：安装命令行工具 studykit 用，uv 自带 Python，无需预装。首次使用时 `study-setup` 经你同意后用 `uv tool install` 安装 studykit，源码随技能包附带（`study/tool/studykit/`）。各系统的 uv 安装方法见 `study-setup` 技能第 6 节。
- git：学源码仓库需要。
- 扫描件（无文本层的 PDF）需另装 `ocrmypdf` 和 `tesseract`（含所需语言包）。
- 看原书图表、网页图片需要 agent 能读图片。
- 联网工具（WebSearch/WebFetch 等）可选，没有时核对结论记为"待核实"。

## 首次使用

在工程里对 agent 说"我要学一本书""学一下 caffeine 源码""帮我学这篇文章 <链接>"或"继续学习"。`study` 找不到工作区时会调用 `study-setup` 完成初始化。
