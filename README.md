# Personal AI Archive

Personal AI Archive 是一个长期维护的个人 AI 生态资源档案库。它同时管理两件事：资源为什么值得收藏、处于什么版本与淘汰状态，以及被收藏的字节实际存放在哪里、是否经过校验和能否恢复。

> 当前状态：阶段 0 设计草案，已完成第三轮小范围业务规则修复，等待审核。尚未创建生产档案、安装依赖、访问模型仓库、下载资源或删除任何真实内容。测试通过不代表正式档案内核已批准上线，也不代表批准模型收藏或大规模下载。

## 本轮交付物

| 文档 | 内容 |
| --- | --- |
| [环境勘察报告](docs/01-environment-survey.md) | 实测环境、存储余量、已有工作与限制 |
| [总体架构](docs/02-architecture.md) | 控制面、数据面、事实来源与组件边界 |
| [目录结构](docs/03-directory-structure.md) | Git 档案库与各存储介质上的目录布局 |
| [元数据 Schema](docs/04-metadata-schema.md) | 标识符、资源、清单、位置、副本和评测记录 |
| [版本关系与预删除](docs/05-version-lifecycle.md) | 升级分类、淘汰状态机、审批和留档规则 |
| [存储规划](docs/06-storage-plan.md) | 容量口径、收藏等级、冗余与恢复验证 |
| [研究与排行榜](docs/07-research-ranking.md) | 发现、筛查、证据分级和分榜规则 |
| [下载、校验与恢复](docs/08-integrity-and-recovery.md) | 获取流程、SHA-256、隔离区和恢复演练 |
| [分阶段实施计划](docs/09-implementation-plan.md) | 阶段目标、交付物、验收门槛与禁止项 |
| [待决策问题](docs/10-open-decisions.md) | 需求冲突、歧义、影响和建议选项 |
| [第一轮 Schema 修订测试报告](docs/11-schema-revision-test-report.md) | 上一轮 0.2.0 合约的历史记录 |
| [第二轮修订与测试报告](docs/12-round2-revision-report.md) | 六项修复、215 项检查；保留为历史记录 |
| [第三轮修订与测试报告](docs/13-round3-revision-report.md) | 五项定向修复、修复前后反例、266 项实际检查、验收判断 |

机器可读草案位于 [schemas/draft](schemas/draft)，说明见 [schemas/README.md](schemas/README.md)。现有 10 份 Schema：资源、Manifest、Replica、Replica 状态事件、操作证据、资源关系、评测证据、评测比较、Retention 生命周期事件、存储位置；尚不是稳定的 `1.0.0` 合约。

## 本轮边界

- 第三轮只修改工作区内相关 Schema、参考验证器、合成测试与文档；没有改动 `.git`、提交、设置远端或写入 E 盘。
- 没有联网、下载模型/数据/论文、上传、安装依赖、注册表修改、格式化或删除任何真实文件。
- 所有真实模型能力均保持“未评估”；测试使用明确标记的合成夹具和临时字节，不构成真实模型的分数、校验值、删除确认或存储成功状态。

审核入口建议先看[待决策问题](docs/10-open-decisions.md)，尤其是预算口径、存储位置、冗余目标、预删除缓冲期与审批方式。
