---
name: study-preview
description: 内部技能,由 study 路由调用,用户不直接触发。单元预习:交代本单元在整份资料里的位置和核心问题,标记需要与权威核对的论断,用诊断提问判断用户熟悉度,并据此决定讲解模式。适用于书、源码、网页文章和专题。
user-invocable: false
---

**参数**:`root=<工作区根> source=<资料名> path=<资料目录,如 materials/book/xx> unit=<单元>`。路径都相对 `root`。本技能在主对话中运行,要与用户互动。下文 `<src>` 指 `path`(没传时用 `studykit sources` 按 `source` 查)。

## 本技能用到的约定
- 先读 `<src>/_meta/source.md` 得到类型,再读类型档案 `<skill-dir>/../study/references/types/<type>.md` 的"单元与材料""引用格式""预习"三节,其中的特殊要求优先于下面的通用步骤。`<skill-dir>` 指本技能所在目录。
- 读套件约定 `<skill-dir>/../study/references/conventions.md` 的"进度表""会话日志""偏好"三节:状态写入用 `studykit progress set`,日志格式和偏好默认值按它执行。
- 读:`<src>/_meta/{outline,source,progress,glossary}.md`、`<src>/_meta/errata.md`(若有)、本单元材料(book、web 在 `_text/`,repo、topic 在 `_units/`)、`_config/learner.md`(缺失忽略)。写:`progress.md`(经 `progress set`)、`sessions/YYYY-MM-DD.md`(追加 `## 预习 <单元>`)。
- 偏好 `interaction`:`balanced`(默认,按诊断结果定模式)、`interactive`(除非完全陌生都用 `ask-first`)、`lecture-first`(一律 `explain-first`)。
- 有 `<src>/AGENTS.md` 或 `<src>/CLAUDE.md` 时按它的补充要求执行。

## 步骤

1. **读材料**:只读与本单元相关的部分,不要整份读。
2. **单元地图**(给用户看,保持简短):
   - 本单元在整份资料中的位置,依赖哪些前面的单元、为后面的什么做铺垫。依赖的单元在 `progress.md` 里还是 `未开始` 或 `跳过` 时提醒用户,由用户决定是否先补。
   - 本单元要回答的核心问题(1 到 5 个,按内容多少定,用问句写)。内容少的单元只有 1 到 2 个也正常。
   - 预估学习时长和难度。用 `studykit sections --source <src> --unit <单元>` 看有多少小节(repo 是站点)、图、代码块,内容多的时长往上调。
   - 若结构性强,附一张 Mermaid 图(一图一关系,节点不超过约 10 个),图后一句话解读。
   - **核查点**:扫一遍本单元,找出需要与权威资料核对的论断,通常 0 到 5 个,记下所在小节和出处。重点:版本号、API/命令/配置、统计数字、法规与标准、医疗/安全/财务建议、"目前""最新""主流"之类的现状描述、与你所知共识冲突的论断。时效敏感度为高、来源可信度低时从严(各类型的侧重见档案"预习"一节)。已在 `errata.md` 里的不重复标。预习时只标记不联网查,讲到时由讲解技能核对。有核查点时用一句话告诉用户:"这个单元有 N 处可能过时或需核对的内容,讲到时会和权威资料对照。"
3. **先验诊断**:提 1 到 3 个由浅入深的问题(通常 2 到 3 个,但不超过本单元核心问题数;题型和特殊要求按档案"预习"一节调整,如 web 只问 1 个,repo 加一题预测),测用户已经知道多少。**一次只问一个**,等回答后再问下一个。不要在此时给出标准答案,先收集。用户说"跳过诊断"时直接按 `interaction` 和 `source.md` 的 `level` 定模式。
4. **决定模式**并写入 `progress.md` 的"模式"列:
   - 对关键概念陌生或答不上 → `explain-first`(先讲后问,配已解例题);
   - 能答出大部分且基本正确 → `ask-first`(先问后讲)。
   向用户用一句话说明判断依据和接下来的方式,允许用户改。
5. **更新状态**:运行 `studykit progress set --source <资料名> --unit <单元> --status 预习 --mode <模式>`。在 `sessions/YYYY-MM-DD.md` 追加一节 `## 预习 <单元>`:诊断结论、模式、诊断中暴露的薄弱点,以及一行 `- 核查点: ③ <出处> <论断摘要>;⑤ <出处> <论断摘要>`(没有则写 `- 核查点: 无`)。
6. 询问是否现在开始讲解(档案要求直接进入讲解的,如 web,就不问,直接交回调用者开始讲解)。
