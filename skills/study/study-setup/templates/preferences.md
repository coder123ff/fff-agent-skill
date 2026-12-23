# 学习偏好

可直接编辑。键名固定,不要增减;缺失的键使用括号里的默认值。

- language: 中文
- interaction: balanced
- daily_minutes: 30
- quiz_questions: 10
- quiz_pass_percent: 80
- cards_per_unit: 10-25
- review_session_size: 20
- repo_library:

说明:
- `interaction`:`balanced`(按单元熟悉度自适应)、`interactive`(多提问)、`lecture-first`(先讲透再问)。
- `daily_minutes`:每天大致可用的学习时间(分钟),用来建议单次学习量。
- `quiz_questions`:单次测验最多出几题(不是固定题量);实际按单元核心概念数出题,内容少时少出。
- `quiz_pass_percent`:测验总分达到该百分比,且核心概念题没有 0 分,才算通过;题数少时也按同一标准,总分要求向上取整。
- `cards_per_unit`:每个单元的卡片数量参考上限(不是必须达到),宁缺毋滥;网页文章按上限的一半。
- `review_session_size`:每次复习最多出的卡片数。
- `repo_library`:本机存放源码仓库的目录(可多个,逗号分隔)。说"学 X 源码"时先在这里找。
