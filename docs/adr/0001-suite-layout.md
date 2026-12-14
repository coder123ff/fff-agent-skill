# 技能组两层布局：组即安装单位

> 状态:已被 [ADR 0002](0002-tool-source-in-suite.md) 部分取代(wheel 与 `tools/` 两条);"`install.py` 是唯一分发机制"一条已被 [ADR 0006](0006-no-install-script.md) 取代。

本仓库按 `skills/<技能组>/<技能>/SKILL.md` 两层固定深度存放技能。study 套件的 18 个技能有硬约束——`study` 入口按 `../study-*` 相对路径寻找内部技能，必须同级平铺——因此"技能组"目录直接充当它们的共同技能目录，组内不能再按功能分子层。安装就是把组目录下的全部技能目录复制到目标技能目录。

## Considered Options

- 组内按功能再分层（导入/学习/复习各一目录）：破坏 `../study-*` 相对查找，否决。
- 配套工具源码放组内（`skills/study/_tool-src/`）：组目录混入非安装内容，"组=安装的最小整体单位"语义变浑；改为顶层 `tools/<工具名>/`。
- 仅存打包成品、开发留在 read-books：产生两份副本、同步方向不明；改为以本仓库为唯一权威源。

## Consequences

- wheel 必须提交进 git（`skills/study/study/tool/` 恰好一个），技能包自包含，目标机不需要源码；改 studykit 源码后须运行 `tools/build-studykit.py` 刷新 wheel。
- 不维护 dist zip 发行物；分发方式见 ADR 0006。