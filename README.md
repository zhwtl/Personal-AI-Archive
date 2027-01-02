# Personal AI Archive

Personal AI Archive 是长期维护的个人 AI 生态资源档案项目。它管理资源身份、版本/保留关系、采集与评测证据，以及实际存储副本的校验和恢复状态。

> **当前阶段（2027-01-02）：D1–D12 治理政策已由档案所有者正式批准，基线 `GOV-D1-D12-v1.0`。**
> **政策已批准，实际馆藏和生产存储尚未启用。** 当前没有创建 E 正式对象库目录、配置额外备份、下载/上传资源文件、启用巡检/自动调度/删除/迁移，也没有真实馆藏入库或购买设备。参考 Schema/验证器/测试的记录是历史技术基线，不代表生产系统上线或模型收藏获批。

## 正式治理入口

- [D1–D12 治理政策正式基线 `GOV-D1-D12-v1.0`](docs/14-governance-policy-proposal.md)：批准记录、十二项政策正文、实施状态、开放参数与兼容性说明。文件沿用原名称，但自批准起不再是待决提案；旧提案保留在 Git 历史 `dd81d99`。
- [决策历史与正式状态](docs/10-open-decisions.md)：旧问题/建议标明为历史存档，D1–D12 当前均为 `approved`/已关闭；未定参数单列，不重新打开已批准原则。

## 文档地图

| 文档 | 内容 |
| --- | --- |
| [环境勘察](docs/01-environment-survey.md) | 2027-01-01 环境与容量快照；不是现行介质分配政策 |
| [总体架构](docs/02-architecture.md) | 控制面/数据面与事实来源 |
| [目录结构](docs/03-directory-structure.md) | 控制仓库与未来对象库布局；不代表目录已创建 |
| [元数据 Schema 设计](docs/04-metadata-schema.md) | Resource、Manifest、Replica、证据与版本关系 |
| [版本与保留](docs/05-version-lifecycle.md) | 等级缓冲、两阶段人工审批、证据与结束收藏 |
| [存储规划](docs/06-storage-plan.md) | D1–D4/D6/D11：预算、对象库路径、等级目标与介质定位 |
| [研究与评测](docs/07-research-ranking.md) | D7/D9/D12：来源分层、原始证据、条件规则与榜单边界 |
| [完整性与恢复](docs/08-integrity-and-recovery.md) | D6/D8：事先批准、校验、证据、未来巡检/恢复设计 |
| [实施计划](docs/09-implementation-plan.md) | 政策完成与未来实际存储/工具/试点阶段边界 |
| [决策历史与正式状态](docs/10-open-decisions.md) | D1–D12 已关闭；历史建议与开放参数 |
| [治理政策正式基线](docs/14-governance-policy-proposal.md) | 当前批准政策唯一正式入口 |
| [阶段 2.1.1 验证器 Fail-Closed 报告](docs/15-validator-failclosed-report.md)、[上下文边界补充报告](docs/16-validator-context-boundary-report.md)、[上下文集合身份报告](docs/17-context-identity-report.md) | 畸形 Policy 修复、统一入口上下文预检与 list 身份唯一性、sampling 语义与 316 项测试 |
| [第一轮报告](docs/11-schema-revision-test-report.md)、[第二轮报告](docs/12-round2-revision-report.md)、[第三轮报告](docs/13-round3-revision-report.md) | 历史技术修订记录；其中未决/验收状态已被正式治理基线更新 |

技术合约仍为 [schemas/draft 草稿](schemas/README.md)（10 份），参考验证器与测试属于技术资产；治理政策批准没有修改它们。

## 当前权限边界

- **下载/上传**：所有模型权重、数据集、论文文件、源码包及其他档案资源文件下载与上传都须事先获得档案所有者批准；普通公开信息/元数据查询可自动，但不授权资源文件传输。
- **存储**：E 盘首个正式对象库路径已批准为 `E:\PersonalAIArchive\store-v1\pai-store`，但当前未创建、未写入；E 其他个人文件不可触碰。G 仅辅助试点，迅雷仅人工冷存候选且不自动同步，NAS/独立盘未来优先；当前无可靠独立故障域备份。
- **保留与删除**：Core ≥180 天、Important/Representative ≥90 天；到期不自动删除；档案所有者两次独立人工决定；没有第二轮明确批准不得结束正式收藏。只有受控本地工具删除并核验后才能记 `removed_verified`，当前无真实删除启用。
- **备份/巡检**：元数据备份未配置；周期/自动巡检、调度和恢复演练频率均未批准启用；当前不购买设备/云服务。
- **评测**：具体 `Benchmark × Metric` 规则、最低样本与允许聚合尚未批准，不发布默认综合总分；官方/独立/本机/社区默认不混算。

审核和后续工作以正式基线[开放参数](docs/14-governance-policy-proposal.md#open-parameters)为准；不得将旧建议、测试默认值或技术验证通过当作所有者批准。
