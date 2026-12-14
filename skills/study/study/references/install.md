# 安装与跨 agent 使用

套件由 18 个技能组成,必须装在**同一个**技能目录下(`study` 按 `../study-*` 找内部技能):

| 作用 | 技能 |
|---|---|
| 入口与设置 | `study`、`study-setup` |
| 导入(每种资料类型一个) | `study-init-book`、`study-init-repo`、`study-init-web`、`study-init-topic` |
| 备课(源码、专题) | `study-code-trace`、`study-synthesize` |
| 学习 | `study-preview`、`study-teach`(书、文章、专题)、`study-code-teach`(源码)、`study-lab`、`study-quiz` |
| 独立核对 | `study-teach-audit`(讲解覆盖)、`study-cards-audit`(卡片,列在沉淀与复习) |
| 沉淀与复习 | `study-notes`、`study-cards`、`study-cards-audit`、`study-review` |

`study/references/` 下是数据契约 `conventions.md`、导入与沉淀流程 `flows.md`、讲解公共规则 `teaching.md` 和各类型档案 `types/{book,repo,web,topic}.md`。

## 安装

```
python3 -I <study 技能目录>/scripts/install.py install --target <工程目录>
python3 -I <study 技能目录>/scripts/install.py install --user          # 对本机所有工程生效
python3 -I <study 技能目录>/scripts/install.py check   --target <工程目录>
```

Windows 上 `python3` 不可用时用 `python` 或 `py -3`;没有系统 Python 时把 `python3 -I` 换成 `uv run --no-project`。

`--agents` 选择装到哪里(默认都装):

| 取值 | 目录 | 读取它的 agent |
|---|---|---|
| `claude` | `.claude/skills/` | Claude Code |
| `agents` | `.agents/skills/` | Codex CLI、Gemini CLI、pi 及其他遵循 Agent Skills 跨客户端约定的 agent |

如果某个 agent 同时扫描两个目录并提示技能重名,只保留它需要的那一个(用 `--agents` 只装一个)。

**项目信任**:有的 agent 只在用户信任项目后才加载项目级技能。例如 pi(1.8.0 实测):不信任时 `.agents/skills/` 下的技能完全不出现,需要在交互中信任该项目,或启动时加 `--approve`。不想逐个工程信任,可以用 `--user` 装到用户目录(pi 读 `~/.agents/skills/`;用户级技能是否免信任未实测)。

安装后 `check` 会确认全部技能、参考文件、模板和 `study/tool/studykit/` 里的 studykit 源码齐全;本机已装 studykit 时再跑一遍 `studykit selftest`,没装或版本旧时给出提示。

## 首次使用

在工程里对 agent 说"我要学一本书""学一下 caffeine 源码""帮我学这篇文章 <链接>"或"继续学习"。`study` 找不到工作区时会调用 `study-setup`:确定工作区位置(代码工程里默认 `study/`)、写偏好(含可选的本机源码库目录)、在项目指令文件里登记入口,并经你同意后用 `uv tool install` 安装命令行工具 studykit。

技能包升级后(`study/tool/studykit/pyproject.toml` 的版本升高了),`study` 在下次会话开始时发现已装的 studykit 旧了,会提示升级。

## 各 agent 的差异

| 能力 | Claude Code | 其他 agent |
|---|---|---|
| 调用内部技能 | Skill 工具 | 读 `<study 目录>/../<技能>/SKILL.md` 执行 |
| 参数 | `$ARGUMENTS` 替换 | 调用者在指令里给出 `key=value` |
| fork 技能 | `context: fork` 自动开子 agent | 能开子 agent 就开,否则在当前上下文执行 |
| 内部技能隐藏 | `user-invocable: false` | 出现在技能列表里,描述注明"内部技能" |
| 卡片独立审核 | 子 agent,独立 | 无子 agent 时为非独立审核,会在汇报中注明 |

## 依赖

- [uv](https://docs.astral.sh/uv/):安装 studykit 用,uv 会自备 Python,用户机器不需要预装 Python。各系统安装方法见 `study-setup` 技能第 6 节。
- studykit:源码随技能包附带(`study/tool/studykit/`),安装时由 uv 就地构建,依赖的库(pypdfium2、Pillow、EbookLib、markdownify、BeautifulSoup、markdown-it-py、trafilatura、requests、GitPython、py-fsrs)由 uv 在安装时自动下载,Windows、macOS、Linux 都有预编译包。改源码后升 `pyproject.toml` 和 `__init__.py` 的版本号即可,不需要打包。
- git:学源码仓库(repo 类型)需要。
- 只有扫描件(无文本层的 PDF)需要另装 `ocrmypdf` 和 `tesseract`(含所需语言包)。
- 看原书图表、网页图片需要 agent 能读图片(Claude Code 可以);不能读图的 agent 只能按正文描述讲图。
- 联网工具(如 WebSearch/WebFetch)可选:权威核对、查论文和官方文档时用;没有时核对结论记为"待核实"。
