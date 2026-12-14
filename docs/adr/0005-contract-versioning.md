# 工作区契约带版本号,工具启动时校验

工作区格式(目录、状态、卡片、日志)的单一说明是 `conventions.md`,其第一行 `契约版本: N` 与 `studykit.CONTRACT_VERSION` 必须相等。工作区在 `_config/contract.md` 记录创建时的版本;`studykit sources` 发现与工具不一致时输出 `contract_problems`,入口技能据此提示迁移或升级工具,不在不匹配时继续写文件。没有该文件的旧工作区按版本 1 处理。

## Considered Options

- 不记版本,靠 `layout_problems` 逐项发现旧布局:只能识别已知的旧形态,每次格式变化都要新增检测。否决。
- 在每个文件里嵌版本号:多处冗余,迁移时要改全部文件。否决。

## Consequences

- 任何不兼容的目录或格式改动都要升 `CONTRACT_VERSION`,同时改 `conventions.md` 和 `templates/contract.md`;测试检查这三处一致。
- 工具升级后,旧工作区需要迁移才能继续使用,迁移步骤写在 `conventions.md` 里。
