---
name: study-setup
description: 内部技能,由 study 在找不到工作区(_config/)或 studykit 缺失/过旧时调用,用户不直接触发。确定学习工作区的位置,建立学习偏好配置和学习者画像,在项目指令文件中登记入口,并用 uv 安装或升级命令行工具 studykit。
user-invocable: false
---

**参数**:调用者传入的参数(Claude Code 里在 `$ARGUMENTS`;其他环境里是调用者给你的 `key=value` 文本),可为空;可选 `root=<工作区根>`(重新设置时传入)、`action=tool`(只安装或升级 studykit,直接做第 6 节,做完交回 `study`)。

本技能在主对话中运行,要与用户互动。流程:探查 → 汇报并提问 → 给草稿让用户改 → 才写入 → 安装 studykit。目标是尽快让用户开始学:能用默认值的都用默认值。

模板在 `<skill-dir>/templates/`:`learner.md`、`preferences.md`、`contract.md`。`<skill-dir>` 指本技能所在目录(加载本 SKILL.md 的位置),不是当前工作目录。

## 1. 探查
- **工程根**:当前目录(agent 启动的目录)。看它是不是一个代码工程(有 `.git/`、`package.json`、`pom.xml`、`pyproject.toml`、`src/` 等)。
- **已有资料**:用 `studykit sources`(已安装时)或手工查看 `materials/<类型>/` 和当前目录的直接子目录里的 `.pdf`/`.epub` 与含 `_meta/source.md` 的目录。发现旧布局(资料在根目录)时按约定「资料与类型」一节建议迁移。
- **已有工作区**:传了 `root`,或当前目录/父目录/直接子目录有 `_config/`。有则是重新设置:先读现有内容,只改用户要改的,不覆盖其他内容。
- **项目指令文件**:工程根的 `AGENTS.md`、`CLAUDE.md`、`GEMINI.md`,其中有没有 `## 学习` 块。
- **源码库线索**:项目指令文件或用户话里提到的本机源码目录(可作为 `repo_library` 的推荐值)。

## 2. 汇报并提问
先一两句话说明发现了什么,然后一条消息问完下面几项。每项先给推荐答案,用户回"都按推荐"即可:

1. **工作区位置**:推荐规则——当前目录已经有资料,或者不是代码工程,推荐当前目录;是代码工程且没有资料,推荐 `./study/`(避免和工程文件混在一起)。
2. **默认语言**:推荐"中文"(术语保留原文)。
3. **互动节奏**:推荐 `balanced`(按单元熟悉度自适应)。可选 `interactive`(多提问)、`lecture-first`(先讲透再问)。
4. **每天大致可用学习时间**:推荐 30 分钟。
5. **背景**(可跳过,以后再补):专业领域和经验,一两句话,写进 `learner.md`,方便讲解选例子。
6. **源码库目录**(可跳过):本机存放源码仓库的目录,以后说"学 X 源码"会先在这里找;探查到线索时给出推荐值。
7. **是否在项目指令文件里登记入口**:推荐登记(见第 4 步)。
8. **是否安装命令行工具 studykit**:推荐安装(见第 6 节)。导入书和网页、读源码、看原书图表、复习调度都要用它;它装在 uv 管理的独立环境里,不影响系统 Python。

测验、卡片、复习的参数直接用默认值(测验上限 10 题,实际按内容出题不凑数;通过线 80%;每单元卡片参考上限 10 到 25 张;每次复习 20 张),只在汇报里一句话提到,用户想改再改。用户已经在对话里说过的信息不要再问。

## 3. 确认
把将要写入的 `_config/learner.md`、`_config/preferences.md` 内容,以及指令文件要追加的块,给用户看,让他们改。

## 4. 写入
- 在工作区根建 `_config/`,以模板为起点写 `learner.md` 和 `preferences.md`,并把 `contract.md` 原样拷入(记录工作区契约版本,不给用户看,不改)。偏好格式是 `- 键: 值` 列表,键名见模板,不要增减键名。用户跳过背景时,`learner.md` 保留模板占位;跳过源码库时 `repo_library:` 留空。
- **登记入口**(用户同意时)。目的是让不会自动匹配技能的 agent 也知道该用 `study`,并知道工作区在哪。块内容:

```markdown
## 学习

- 学习相关请求(读书、学源码、读文章、专题;讲解、测验、复习、笔记、卡片、导入新资料、进度)一律使用 `study` 技能,它调度其余 `study-*` 内部技能。
- 学习工作区:`<工作区相对工程根的路径,如 . 或 study/>`;偏好见其中 `_config/preferences.md`,学习者画像见 `_config/learner.md`。
- 原始材料(原书、网页快照、被学习的仓库)只读;未经确认不覆盖已有笔记和卡片。
```

- **写进哪个指令文件**(只写工程根,不新建多余文件):
  - 已有块:原地更新,不动周围内容。
  - 已有 `AGENTS.md`:写进它(Codex、Gemini 等读它)。另有 `CLAUDE.md` 且其中没有 `@AGENTS.md` 时,问用户是否在 `CLAUDE.md` 加一行 `@AGENTS.md`,让 Claude Code 也读到。
  - 只有 `CLAUDE.md` 或只有 `GEMINI.md`:写进它。
  - 都没有:问用户用哪些 agent。只用 Claude Code → 创建 `CLAUDE.md`;其他或混用 → 创建 `AGENTS.md`,混用时再创建只含 `@AGENTS.md` 一行的 `CLAUDE.md`。创建前征得同意。
- 工作区不是工程根时,不在工作区里另建指令文件。

## 5. 收尾
先做第 6 节(用户在第 2 步同意安装时)。然后告诉用户设置已完成,工作区在哪,可以直接编辑 `_config/*.md` 调整偏好;怎么开始:把书(`.pdf`/`.epub`)放进 `materials/book/<书名>/`、给一个仓库路径或"学 X 源码"、给一篇文章的链接,或说"围绕 X 做个专题"。然后把控制权交回 `study`,并把工作区根的绝对路径告诉它,继续用户原来的请求。

## 6. 安装或升级 studykit

studykit 源码在 `<skill-dir>/../study/tool/studykit/`(下文记作 `TOOL`,命令里写绝对路径);版本见其中 `pyproject.toml` 的 `version`。

1. **检查 uv**:运行 `uv --version`。没有 uv 时停下,把对应系统的安装命令告诉用户,由用户自己执行(装好后可能要重开终端):
   - Windows(PowerShell):`powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`,或 `winget install --id=astral-sh.uv -e`
   - macOS / Linux:`curl -LsSf https://astral.sh/uv/install.sh | sh`;macOS 也可 `brew install uv`

   Claude Code 里可以提示用户输入 `! <命令>` 直接在会话中执行。
2. **确认**:`action=tool` 时先用一句话问用户,例如"需要安装(或从 0.2.0 升级到 0.3.0)学习工具 studykit,用 `uv tool install`,可以吗?"。首次设置时用户已在第 2 步答复,不再问。
3. **安装**:`uv tool install --force TOOL`(升级也用这条命令)。uv 会就地构建源码,并按需下载构建后端、Python 和依赖库(pypdfium2、trafilatura、GitPython 等,都有预编译包),需要联网。
4. **验证**:`studykit --version` 应输出 `pyproject.toml` 里的版本,`studykit selftest` 应输出"自检通过"。
   - 找不到 `studykit` 命令:运行 `uv tool update-shell`,请用户重开终端或 agent 会话。在此之前可以用 `uv tool dir --bin` 查到目录,用 `<该目录>/studykit` 的完整路径调用。
   - 自检失败:把输出原样告诉用户,不要绕过。
5. 用一句话告诉用户装好了哪个版本。再运行 `studykit env`:没有 git 时提醒"学源码需要 git"并给出 `hints` 里的安装方法;扫描件 OCR 要另装 ocrmypdf 和 tesseract,只在导入扫描件时才需要,这里不装。
