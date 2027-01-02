# Schema 草稿与记录验证入口

`draft/` 保存待审核的 JSON Schema Draft 2020-12，共 10 份。第三轮只升级 Operational Evidence、Lifecycle Event 和 Evaluation Comparison 到 `0.4.0-draft`；其余合约保持原版本。

| 文件 | 版本 | 本轮状态与职责 |
| --- | --- | --- |
| [resource.schema.json](draft/resource.schema.json) | 0.2.0-draft | 未改：Resource 身份、专业 profile、量化独立来源 |
| [manifest.schema.json](draft/manifest.schema.json) | 0.3.0-draft | 路径规范升为 `portable-windows-safe-relative-nfc-v2`，Schema 拒绝 Windows 禁止字符；保留 RFC 8785 子集 |
| [replica.schema.json](draft/replica.schema.json) | 0.3.0-draft | 当前状态投影；必须带 `state_event_id`，仅修改 JSON 状态不足以形成合法转换 |
| [replica-event.schema.json](draft/replica-event.schema.json) | 0.3.0-draft | 新增：追加式物理副本状态事件与操作证据引用 |
| [operational-evidence.schema.json](draft/operational-evidence.schema.json) | 0.4.0-draft | 操作证据；新增 `retention_reopen_justification/justified` 与 `operation_ref`，绑定具体复开事件 |
| [resource-relation.schema.json](draft/resource-relation.schema.json) | 0.2.0-draft | 未改：来源事实与用途替代分开 |
| [evaluation.schema.json](draft/evaluation.schema.json) | 0.3.0-draft | 原始观察加 `observation_id`、`value_type`；整数/十进制字符串精确数值；拒绝二进制浮点值 |
| [evaluation-comparison.schema.json](draft/evaluation-comparison.schema.json) | 0.4.0-draft | 差异声明支持完整 JSON 值；原因码新增结构化条件类型/非法值；验证仍须核对原始 Evaluation 元数据 |
| [lifecycle-event.schema.json](draft/lifecycle-event.schema.json) | 0.4.0-draft | 复开证据必须为 `pai:proof`；`absent_proven`、关闭结果继续使用 typed proof；资源与副本状态仍独立 |
| [storage-location.schema.json](draft/storage-location.schema.json) | 0.1.0-draft | 未改：逻辑位置、实例、能力与容量 |

## 结构约束与独立验证器

JSON Schema 只检查字段、枚举、类型、基本条件与引用形式。以下规则在 [tools/archive_rules.py](../tools/archive_rules.py) 中验证：

- 比较策略把 `model_revision`、`quantization` 作为受试变量；其他条件按指标策略要求严格相等或只在声明后允许差异；缺失、未分类或不允许的差异返回 `unknown` 及原因。
- 所有选定原始观察纳入检查；重复引用或同一 `source.publisher + observation_id` 不重复计数；冲突不能挑选有利证据。`all_consistent`、精确有理数 `mean`、`median` 的规则透明且不改原始记录。
- 整数用任意精度精确比较；小数只用规范十进制字符串并转为精确有理数，不舍入为二进制浮点。
- Windows 安全路径、保留设备名（含扩展形式和上标数字）、尾随点空格、NFC、重复和目标文件系统别名冲突。
- Replica 13 种动作的状态转换、证据类型/结果/归属/新鲜度、重复事件、历史投影与 `state_event_id` 一致性。
- 生命周期关闭时仅覆盖关闭时已发现的副本；快照须等于该时刻的历史投影；关闭后新发现的副本可追加。`removed_verified` 需对应副本的 `removal_confirmation/verified_absent`；`absent_proven` 需归属 Resource 的 `unique_use_assessment/absent_proven`。
- 第三轮：`reopen_retention` 的每条证据必须存在、归属当前 Resource、类型为 `retention_reopen_justification`、结果 `justified`、`operation_ref` 等于本次事件 ID，且观察/记录不晚于事件；审批须是授权名单中的完整身份且不晚于事件。历史证据可按状态新鲜度复用，复开理由不可跨操作复用。
- 第三轮：存在 `end_retention` 时必须显式传 `replicas` 与 `replica_events`；空馆藏要传空列表，不能用默认 `None` 省略。所有 Replica/事件须属于当前 Resource，完整校验历史与关闭时点投影。
- 第三轮：Comparison 的 `dimension` 与 `metric_name` 必须逐条等于所有引用 Evaluation；指标定义/单位/方向/尺度须彼此一致。条件策略规则可声明 `allowed_types`；对象/数组按确定 JSON 语义比较，非法条件值给原因码而非抛 `TypeError`。
- 第三轮：生命周期政策必须显式提供。`buffer_days` 为 1..3650 的严格整数，`authorization_valid_days` 为 1..366 的严格整数，bool、0、负数、越界都拒绝；`approvers` 为非空、无重复的 `list`/`set`，成员是合法完整身份字符串。不提供默认授权人。
- 阶段 2.1.1：`evaluation.conditions.sampling` 明确为采样参数对象；顶层有序调度等使用其他具名字段，业务策略以 `allowed_types` 声明。新增 `tools/validate_record.py` 统一入口：Schema 失败不执行业务规则；业务上下文先做全量快照成员结构预检，缺失或畸形不伪造注册表、不调用业务规则并返回结构化无效结果。replicas、replica_events、evidence_records、lifecycle_events 各自在 list 内强制主键唯一，重复项定位到第二次索引。没有升级任何 Schema 版本。

## 复现测试

在工作区根目录运行 `python tests/run_all.py`。阶段 2.1.1 含上下文集合身份修复的最终实际结果：Draft 2020-12 元 Schema **10/10**，有效/无效样本 **155/155**，业务规则及集成 unittest **151/151**，合计 **316/316**，失败 0、错误 0、跳过 0。详见 [验证器 Fail-Closed 报告](../docs/15-validator-failclosed-report.md)、[上下文边界补充报告](../docs/16-validator-context-boundary-report.md) 与 [上下文集合身份报告](../docs/17-context-identity-report.md)。
