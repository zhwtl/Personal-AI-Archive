# 阶段 2.1.1：验证器 Fail-Closed 修复报告

> 后续补充：独立审计发现统一入口的 context 成员未经预检，详见 [上下文边界补充报告](16-validator-context-boundary-report.md)。本报告保留首次实现时的记录；当前计数以补充报告为准。

- 日期：2027-01-02
- 基线：GitHub main / 本地父提交 `8fdbf6eba6ce0e6c0dee8cd8fc9f7459884a6fbb`（GOV-D1-D12-v1.0）
- 范围：仅修复畸形 Comparison Policy 异常、增加 Schema→业务规则参考入口、统一 `sampling` 语义并补测试。
- 未修改 D1–D12、正式 Schema 文件版本、未创建 D12 正式指标规则、未确定 D5 授权天数、未实现 AcquisitionPlan/数据库/持久化/真实馆藏操作。

## 1. 缺陷根因

### 1.1 Policy 显式 null/空容器被误当成“未提供”

旧实现 `active_policy = policy or DEFAULT_COMPARISON_POLICY` 将显式 `None`、空列表、0 等 falsy 畸形输入切换为技术默认策略，无法区分调用者省略参数与传入非法值。

修复：模块内部使用 `_POLICY_UNSET` 哨兵。只有真正省略参数才沿用既有技术默认；显式 `None`、空列表、0、False、字符串等全部进入校验并得到 `unknown / invalid_comparison_policy`。

### 1.2 校验报错后仍继续依赖 Policy 内部结构

旧 `derive_comparison_result()` 记录 `invalid_comparison_policy` 后仍执行 `_metric_compatibility`、`_compare_conditions` 与后续 Policy 读取。畸形值实测可抛：

- policy 字符串 → `AttributeError: 'str' object has no attribute 'get'`
- dimension dict/list、metric_name list → `TypeError: unhashable type`
- subject_variables 含 dict/list → tuple/set 构造 `TypeError`
- rules list → `AttributeError: 'list' object has no attribute 'items'`

修复：先在输入边界完整验证 Policy；一旦有错立即返回 `unknown`，不再调用任何依赖其内部结构的比较函数。未使用宽泛 try/except 隐藏错误。

### 1.3 `sampling` 语义不一致

`evaluation.schema.json` 将 `conditions.sampling` 定义为 `object`，但 Round3 业务单测把顶层数组也放入 `sampling`，该输入不能同时通过 Schema 与业务规则。

选择：保留 `sampling: object`。采样参数通常是温度、top-p、seed、停止条件等参数对象，嵌套列表仍可在对象内表达。顶层有序调度/轨迹使用其他具名扩展条件字段，例如 `sampler_schedule`（由 `conditions.additionalProperties:true` 承载），由策略 `allowed_types:["array"]` 明确声明。没有为迁就测试放宽 Schema。

## 2. 修改文件与具体改动

| 文件 | 改动 |
| --- | --- |
| `tools/archive_rules.py` | 新增 `_POLICY_UNSET`；重构 `_validate_condition_policy()` 的字段类型/必填/额外字段/重复/允许类型验证；Policy 校验失败立即终止 `derive_comparison_result()`；wrapper 同步哨兵；`validate_comparison()` 对 registry/policy 值做类型保护 |
| `tools/validate_record.py` | 新增统一验证调度、记录识别、统一 `ValidationIssue/ValidationResult`、Schema 引擎调用、业务规则分派、上下文缺失处理、未验证依赖说明 |
| `tools/validate_record_schema.ps1` | 新增单记录 Draft 2020-12 校验器，复用 PowerShell 7.7 随附 JsonSchema.Net，返回机器可读位置/消息 |
| `tests/test_validation_entry.py` | 新增 20 项畸形 Policy、短路、Schema→业务集成、sampling、上下文和历史回归测试 |
| `tests/schema_cases.py` | 新增 sampling object 有效样本及 array/scalar 无效样本 3 个；Schema 文件本身未改 |
| `tests/test_round3.py` | 顶层数组/可选标量结构化测试改用具名扩展字段；sampling 对象仍覆盖嵌套对象语义，未降低规则强度 |
| `docs/02-architecture.md`、`docs/04-metadata-schema.md`、`schemas/README.md`、本报告 | 同步入口、sampling 语义、测试结果；不改治理政策 |

## 3. 统一验证入口调用流程

`tools/validate_record.py::validate_record(record, record_type=None, context=None)`：

1. 按记录主键/形状识别 Resource、Manifest、Replica、Replica Event、Operational Evidence、Storage Location、Resource Relation、Evaluation、Evaluation Comparison、Lifecycle Event 之一；未知或歧义直接无效。
2. 严格 JSON 序列化输入（拒绝 NaN/Infinity/非 JSON 类型），调用 `tools/validate_record_schema.ps1` 对相应 `schemas/draft/*.schema.json` 做 Draft 2020-12 验证。
3. Schema 失败：`valid=false, schema_status=failed, business_status=not_run`；不调用业务函数。
4. Schema 通过：调用已有 `archive_rules` 验证函数，保留独立函数不改其原有用途。
5. 需要跨对象上下文者由调用方显式传入：如 Replica 需 resources/manifests/replica_events/evidence_records；Comparison 需 evaluations/policies；Lifecycle 需完整事件流、政策、副本/副本事件/证据。缺失或类型错返回 `context_missing/context_type_invalid`，不伪造注册表。
6. 返回结构化 `ValidationIssue`：`stage`、`code`、`location`、`message`，Schema 问题另含 `schema_location`；`ValidationResult` 包含 record_type/id、valid、complete、schema/business 状态、checks、unverified。

`valid` 表示实际执行的适用检查全部通过；`complete` 还要求没有未验证依赖。Resource/Storage/Provenance 当前没有独立跨对象业务验证器，因此可得到 `valid=true`（Schema/适用规则通过）但 `complete=false` 及明确 `unverified` 说明，绝不冒充注册表已核验。

本入口是纯内存参考调度，不是生产登记服务；无数据库、事务、持久化、网络或物理操作。业务校验仍是账本一致性检查，不能证明外部事实真实发生。

## 4. 测试结果

### 修复前复现

直接调用旧 `derive_comparison_result` 分别传字符串、dimension dict、metric_name list、subject_variables 含 dict、rules list，实测抛 `AttributeError/TypeError`；显式 `policy=None` 错误回退默认。

### 修复后最终实际运行

命令：`python tests/run_all.py`；退出码 `0`。

| 层 | 最终 | 说明 |
| --- | ---: | --- |
| Draft 2020-12 元 Schema | 10/10 | Schema 文件未改 |
| Schema 有效/无效样本 | 155/155 | 原 152 + sampling valid 1 / invalid 2；总 valid 58、invalid 97 |
| 原有业务规则测试 | 104/104 | test_archive_rules 18、round2 42、round3 44，全部继续通过 |
| 新增验证入口测试 | 20/20 | 畸形 policy、短路、统一入口集成等 |
| **合计** | **289/289** | failures=0 errors=0 skipped=0 |

新增 20 项：

- 非对象 policy：字符串、数组（空/非空）、数字（0/整数/小数）、bool、显式 null 均返回 `unknown/invalid_comparison_policy`。
- dimension dict/list/null、metric_name list/dict/数字、subject_variables 含 dict/list/重复/空、rules 数组/字符串/None/数字及规则值非对象。
- allowed_types 非列表/空/重复/未知类型/非字符串；缺失必需 Policy/Rule 字段、额外畸形 Policy/Rule 字段、坏 required。
- mock 依赖函数证明 Policy 失败后不调用 `_metric_compatibility`/`_compare_conditions`。
- 合法 Policy 与原省略 Policy 的历史调用回归。
- 统一入口：有效/无效 Resource；Manifest Schema+业务通过及 Schema 通过但摘要业务失败；sampling 对象通过、数组在 Schema 阶段拒绝且不调业务；完整 Evaluation、Comparison 正反；缺上下文不伪造；未知/歧义类型拒绝；Provenance Schema-only 明示不完整；Operational Evidence；Replica 使用真实调用方上下文；结果 JSON 可序列化且含可定位问题。
- 全部 10 种受支持记录类型的自动识别与 Schema 检查。

### 向后兼容性

- 合法自定义 Policy 的计算结果保持不变；原 104 项业务测试全部通过。
- 省略 `policy` 的旧调用继续使用既有技术默认 `pai.strict-nuisance-v1`；这只是兼容既有验证行为，不是新批准的 D12 正式指标规则。
- 显式 `policy=None`、空容器等过去偶然回退默认的畸形调用现在 fail-closed；这是有意修复。
- Schema 文件没有修改、版本没有升级；只新增测试样本和具名扩展字段使用，不改变已合法 Evaluation 数据。
- 原独立业务函数仍可调用；统一入口是新增协调层，不删除或替换旧 API。

## 5. 尚未解决 / 不在本轮范围

- 统一入口尚无 CLI/HTTP/服务接口、持久登记、ID 唯一索引、事务、并发或部分失败恢复。
- Resource/Storage/Provenance 的跨对象闭包未实现；结果以 `complete=false/unverified` 明示，未伪造注册表。
- D5 最终授权有效天数仍由所有者决定；D12 正式 `Benchmark × Metric` 规则未创建。
- AcquisitionPlan、真实下载/上传审批执行、对象库、备份、恢复、巡检、删除均未实现或启用。
- 证据签名、可信执行器、防抵赖、物理事实证明仍是后续生产化工作。
- 本轮没有新增数据库、持久化或其他阶段功能。

## 6. 约束与 Git

未修改 D1–D12 政策或 Schema 文件；未联网、下载/上传资源、创建 E/G 目录、执行真实删除/巡检/备份/迁移、安装依赖或访问个人文件。仅本地修改允许的文件并创建本地提交，不 push。
