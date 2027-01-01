# 第三轮定向修复报告

> 历史状态说明：本报告记录 2027-01-01 第三轮技术修复时的结论与当时未决治理状态。档案所有者已于 2027-01-02 批准 [GOV-D1-D12-v1.0](14-governance-policy-proposal.md)；当前治理状态以正式基线和[决策登记](10-open-decisions.md)为准。本报告原始测试结论保留，政策批准不修改技术实现状态。

- 日期：2027-01-01（UTC+08:00）
- 状态：**第三轮五项定向修复完成；完整入口已实际执行并全部通过。** 这是规则合约/参考验证器的修订结论，不是正式档案内核或模型收藏的自动批准。
- 审核前基线：30 个文件复制到工作区外 `C:\Users\Xten\AppData\Local\Temp\pai-round3-baseline-20270101-222521` 并保存 SHA-256。
- 范围：只修复五项发现，不改变 Resource/Manifest/Replica 分离、独立量化身份、事实/用途关系、精确比较、追加 Replica 历史、资源/副本状态独立等既定设计。

## 1. 修改文件清单

| 类型 | 文件 | 修改目的 |
| --- | --- | --- |
| 修改 Schema | `schemas/draft/operational-evidence.schema.json` | 0.4；新增 `retention_reopen_justification/justified`、`operation_ref`、Resource 归属条件 |
| 修改 Schema | `schemas/draft/lifecycle-event.schema.json` | 0.4；复开只接受规范 `pai:proof` 引用 |
| 修改 Schema | `schemas/draft/evaluation-comparison.schema.json` | 0.4；结构化差异可保存完整 JSON；新增条件类型/非法值原因码 |
| 修改验证器 | `tools/archive_rules.py` | 复开证据验证、强制关闭历史/归属、原始元数据一致性、安全 JSON 条件、严格生命周期政策 |
| 新增测试 | `tests/test_round3.py` | 修改实现前先行加入的 44 项第三轮反例/边界测试 |
| 修改测试夹具 | `tests/schema_cases.py`、`tests/test_archive_rules.py`、`tests/test_round2.py` | 新版本/新证据类型样本；旧复开测试改用真实 operation-bound proof；未删测试/弱化断言 |
| 文档同步 | `README.md`、`schemas/README.md`、`docs/04、05、08、10` | 版本、严格策略、证据复用、关闭参数、条件类型 |
| 历史说明 | `docs/12-round2-revision-report.md` | 保留第二轮原始结论，只加当前状态指向本报告 |

Resource、Manifest、Replica、Replica Event、Evaluation、Resource Relation、Storage Location 的 0.1–0.3 合约未因本轮改变。

## 2. 五项根因、修复与验证

### 2.1 重开收藏只检查非空

**根因**：旧 `reopen_retention` 分支只用真值判断 `evidence_refs` 非空，不解析记录；审批时间取回后也未比较。URL 因此被当成证据。

**修复**：

1. 操作证据新增 `retention_reopen_justification`，合法结果为 `justified`，主体必须是 Resource。
2. 每个引用必须是存在的 `pai:proof`；验证记录自身类型/结果/主体/时间/记录者/方法。必须是当前 Resource、正确类型/结果，`observed_at` 与 `recorded_at` 都不晚于复开事件，观察还不早于进入 `retention_ended`。
3. 证据必须有 `operation_ref` 且精确等于本次 `event_id`。这使复开理由绑定具体操作，不能用同一理由处理另一次复开；重复生命周期事件 ID 也拒绝。完整性/访问/移除等可观测证据仍按状态新鲜度规则复用，跨 `removal_pending` 的旧移除确认继续拒绝。
4. `approval.approved_at` 不得晚于事件；执行者必须人工、批准人必须在外部名单且完整精确匹配。

**反例结果**：修复前有效证据通过；缺失 ID、错误类型、别的 Resource、观察晚于事件、记录晚于事件、审批晚于事件、URL/普通字符串、有效与非法混合引用、错误 `operation_ref` 均未被拒绝。空引用旧逻辑已会拒绝。修复后全部 10 项符合预期。

### 2.2 end_retention 可省略 Replica 参数绕过

**根因**：旧逻辑只在 `replicas is not None and replica_events is None` 报错；两个都是 `None` 时整个关闭检查与历史验证被跳过。

**修复**：

1. 只要生命周期流出现 `end_retention`，`replicas` 与 `replica_events` 都必须显式提供，参数默认 `None` 不再代表空馆藏。真实无副本时必须传 `[]` 与 `[]`。
2. 提供 Replica 清单时，逐条检查 `resource_id` 等于生命周期 Resource；同时拒绝其他 Resource 的事件和不在显式清单中的 Replica 事件。
3. 每个 Replica 仍执行完整追加历史、证据和最终投影验证；关闭快照只覆盖关闭时已存在/已知的 Replica，状态等于截至关闭时刻的历史投影。
4. 关闭后新 Replica 可追加且完整历史有效；旧快照若被改写成包含当时未知的 Replica，明确拒绝。

**反例结果**：修复前 `replicas=None/replica_events=None`、只缺 Replica 清单、只缺历史均错误通过；无副本时显式空列表本已通过；已有 Replica 空历史、漏快照、投影不符、回写新 Replica等旧验证已能部分拦截。修复后 9 项全部按预期：省略拒绝、显式空通过、他资源/缺历史/漏项/不符拒绝。

### 2.3 Comparison 可重新命名 Evaluation 的维度/指标

**根因**：旧验证器只用原始 Evaluation 推导，wildcard 条件下未把 Comparison 自己的 `dimension`/`metric_name` 与每条证据核对；改 Comparison 字段不会改变推导结果。

**修复**：在推导前逐条检查所有选定基线、候选及附加证据：`evaluation.dimension == comparison.dimension`，`evaluation.metric.name == comparison.metric_name`。同时显式核对全部证据的 `metric.name/definition/unit/higher_is_better/scale`。任何一条不符都返回包含 Evaluation ID 和字段的明确错误，即使结果为 `unknown` 也不静默放行；原始 Evaluation 不被修改。

**反例结果**：修复前两侧匹配通过，但 coding 冒充 vision、vision 冒充 coding、虚构 metric_name、只改一侧、较大证据集里仅一条不一致等均未被正确拦截。修复后 7 项全部按预期，两侧一致正常通过。

### 2.4 结构化实验条件导致 TypeError

**根因**：旧 `_compare_conditions` 用 `value in {None, ""}` 判空；dict/list 不可哈希。该写法还把 Python 的 `True == 1` 等隐式相等带入普通 `==`。

**修复**：

1. 新增递归严格 JSON 类型识别：object、array、string、integer、finite number、boolean、null；object 键必须字符串，拒绝循环容器、NaN/Infinity、set、bytes 等。
2. 以排序键、无多余空格的确定性 JSON 序列比较值：对象键顺序不影响相等，数组顺序和类型有意义，bool 不与 integer 混淆。声明差异也用同一比较。
3. 每条策略规则可声明 `allowed_types`，默认仅标量；策略中的未知/空/重复类型声明直接使策略无效。结构化值只有在字段明确允许 `object`/`array` 后才可参与，否则给 `condition_type_not_allowed`。
4. null、空字符串与缺失仍是安全判空：必填字段给 `missing_condition`，可选字段按政策跳过。非法 JSON 值给 `invalid_condition_value`。没有捕获所有异常或吞掉程序错误。

**反例结果**：修复前相同/不同/嵌套 dict 与 list 均抛未处理 `TypeError: unhashable type`；NaN/set/bytes 被错误比较，非法 allowed_types 未拒绝。修复后 9 项（含多组子用例）全部得到预期结果且无 TypeError。

### 2.5 生命周期授权政策类型不严

**根因**：旧代码用 `isinstance(x, int)`，于是 bool 被当整数；政策名单只检查键存在，字符串支持子串成员判断；空/重复/非法成员未检查。

**修复**：新增独立 `_validate_lifecycle_policy`，在遍历任何事件前验证并返回规范化政策副本：

- `buffer_days`：严格 `type is int`、`1..3650`；`authorization_valid_days`：严格整数、`1..366`。因此 True/False、字符串、浮点、None、容器、负数、0 和越界都拒绝。0 明确不允许，因为核心规则要求预删除有实际缓冲、授权有实际有效期；上限是防误配安全边界，不是批准具体 D5 天数。
- `approvers`：只接受非空 list 或 set；list 重复拒绝；每个元素必须为非空、无空白的完整身份，格式 `^[^\\W_][\\w.@:-]{0,127}$`（Unicode 字母数字开头，后续可含字母数字、下划线、点、@、冒号、连字符）。
- 名单转成精确身份集合后用于 `approved_by`；拒绝字符串本身，不做子串匹配。审批人资格/时序仍由每条批准事件检查。没有新增默认审批人、默认期限或 D1–D12 政策值。

**反例结果**：修复前 True/False 通过、字符串名单及子串匹配 owner 通过、空/重复/非法成员在空事件政策验证时通过；修复后 9 项全部符合预期：合法整数/名单/精确身份通过，其余在事件执行前拒绝。

## 3. 修复前与修复后实际测试

### 3.1 修复前

先新增并运行：

```powershell
python -m unittest tests.test_round3 -v
```

实际退出非零：

```text
Ran 44 tests in 0.022s
FAILED (failures=48, errors=8)
```

failures/errors 包含 subTest 子用例计数。方法层面 44 项中 10 项旧行为已正确、34 项失败或抛出未处理异常：8 个未处理错误来自 dict/list 条件；其余为旧验证器接受缺陷输入或缺少明确错误。修复过程中仅修正了两条测试自身预期：set 是要求允许的显式集合；错误文案匹配完整短语。没有删除测试、skip、弱化断言或靠捕获异常通过。

### 3.2 修复后完整入口

实际命令：

```powershell
python tests/run_all.py
```

退出码 `0`，实际输出汇总：

| 层 | 通过 / 总数 |
| --- | ---: |
| Draft 2020-12 元 Schema | 10 / 10 |
| Schema 有效/无效样本 | 152 / 152 |
| 独立业务规则 unittest | 104 / 104 |
| **合计** | **266 / 266** |

failures=0、errors=0、skipped=0。第二轮原有 60 项业务测试继续全部通过；本轮新增 44 项全部通过。结构样本由 145 增至 152：Operational Evidence 增加 1 有效/4 无效，Lifecycle Event 增加 1 无效复开 URL，Evaluation Comparison 增加 1 结构化声明有效样本。没有删除原有样本。

### 3.3 新增 44 项测试目的与前后结果

| 组 | 测试方法 | 测试目的 | 修复前 | 修复后 |
| --- | --- | --- | --- | --- |
| Reopen | test_valid_bound_reopen_evidence_and_human_approval | 有效绑定证据/人工审批通过 | 通过 | 通过 |
| Reopen | test_missing_evidence_id_is_rejected | 不存在 ID 拒绝 | FAIL | 通过 |
| Reopen | test_wrong_evidence_type_is_rejected | 错误证据类型拒绝 | FAIL | 通过 |
| Reopen | test_other_resource_evidence_is_rejected | 其他 Resource 归属拒绝 | FAIL | 通过 |
| Reopen | test_observation_time_after_reopen_is_rejected | 观察晚于事件拒绝 | FAIL | 通过 |
| Reopen | test_record_time_after_reopen_is_rejected | 记录晚于事件拒绝 | FAIL | 通过 |
| Reopen | test_approval_after_reopen_is_rejected | 审批晚于事件拒绝 | FAIL | 通过 |
| Reopen | test_url_and_non_proof_strings_are_rejected | URL/普通字符串拒绝 | FAIL | 通过 |
| Reopen | test_empty_and_mixed_valid_invalid_refs_are_rejected | 空引用、夹带非法引用拒绝 | FAIL | 通过 |
| Reopen | test_reopen_justification_is_operation_bound_and_not_reusable | operation_ref 绑定且不可复用 | FAIL | 通过 |
| Closure | test_none_replicas_and_none_history_cannot_bypass_end | 两参数均省略拒绝 | FAIL | 通过 |
| Closure | test_none_replicas_cannot_bypass_even_with_events | 仅缺 Replica 清单拒绝 | FAIL | 通过 |
| Closure | test_none_history_cannot_bypass_even_with_replicas | 仅缺历史拒绝 | FAIL | 通过 |
| Closure | test_explicit_empty_replicas_and_history_pass_when_none_exist | 确实无副本时空列表通过 | 通过 | 通过 |
| Closure | test_existing_replica_with_empty_history_is_rejected | 已有副本但空历史拒绝 | 通过 | 通过 |
| Closure | test_foreign_resource_replica_is_rejected_even_with_consistent_own_history | 他资源 Replica 即使自身历史一致也拒绝 | FAIL | 通过 |
| Closure | test_missing_known_replica_from_snapshot_is_rejected | 快照漏已知副本拒绝 | 通过 | 通过 |
| Closure | test_snapshot_must_equal_historical_projection | 快照须等于历史投影 | 通过 | 通过 |
| Closure | test_old_snapshot_cannot_be_rewritten_to_include_post_close_discovery | 旧快照不得回写纳入关闭后新副本 | 通过 | 通过 |
| Compare | test_both_sides_matching_metadata_pass | 双方元数据一致通过 | 通过 | 通过 |
| Compare | test_coding_evaluations_disguised_as_vision_are_rejected | coding 伪装 vision 拒绝 | FAIL | 通过 |
| Compare | test_vision_evaluations_disguised_as_coding_are_rejected | vision 伪装 coding 拒绝 | FAIL | 通过 |
| Compare | test_fake_metric_name_is_rejected | 虚构 metric_name 拒绝 | FAIL | 通过 |
| Compare | test_only_candidate_metadata_mismatch_is_rejected | 仅候选不一致拒绝 | FAIL | 通过 |
| Compare | test_only_baseline_metadata_mismatch_is_rejected | 仅基线不一致拒绝 | FAIL | 通过 |
| Compare | test_any_mismatched_evaluation_in_larger_set_is_rejected | 多条中任一条不一致拒绝 | FAIL | 通过 |
| Conditions | test_equal_nested_objects_compare_deterministically | 嵌套对象同值稳定相等 | ERROR | 通过 |
| Conditions | test_different_objects_are_mismatch_not_equal | 不同对象判 mismatch | ERROR | 通过 |
| Conditions | test_equal_lists_compare_in_order | 相同列表相等 | ERROR | 通过 |
| Conditions | test_different_list_order_is_not_equal | 列表顺序不同不等 | ERROR | 通过 |
| Conditions | test_nested_mixed_structures_are_supported_without_crash | 嵌套混合 JSON 不崩溃 | ERROR | 通过 |
| Conditions | test_optional_null_empty_or_missing_is_controlled_by_policy | null/空串/缺失按必填可选规则 | 通过 | 通过 |
| Conditions | test_field_not_allowing_structured_value_is_explicitly_rejected | 未允许结构类型明确拒绝 | ERROR | 通过 |
| Conditions | test_invalid_json_values_are_explicitly_rejected_without_typeerror | NaN/Inf/非字符串键/set/bytes 明确拒绝 | FAIL | 通过 |
| Conditions | test_invalid_allowed_types_in_policy_are_rejected_before_comparison | allowed_types 声明非法提前拒绝 | FAIL | 通过 |
| Policy | test_legal_strict_integers_and_exact_approver_list_pass | 合法整数与身份列表通过 | 通过 | 通过 |
| Policy | test_bool_days_are_rejected_even_with_no_events | True/False 冒充天数拒绝 | FAIL | 通过 |
| Policy | test_negative_zero_and_excessive_days_are_rejected | 负/0/越界拒绝 | ERROR | 通过 |
| Policy | test_wrong_day_types_are_rejected | 错误天数类型拒绝 | FAIL | 通过 |
| Policy | test_string_and_other_non_collection_approvers_are_rejected_before_events | 字符串等非集合名单先拒绝 | FAIL | 通过 |
| Policy | test_empty_or_duplicate_approvers_are_rejected | 空/重复拒绝，set 合法 | FAIL | 通过 |
| Policy | test_invalid_identity_members_are_rejected | 空/空白/斜线/非字符串成员拒绝 | FAIL | 通过 |
| Policy | test_string_policy_cannot_substring_match_owner | owner 不得匹配 owner-admin 子串 | FAIL | 通过 |
| Policy | test_unlisted_identity_is_rejected_and_exact_identity_passes | 未授权拒绝、精确身份通过 | 通过 | 通过 |

## 4. 一致性检查

- Operational Evidence `0.4.0-draft` 的新证据类型/结果/operation_ref 与验证器一致；Lifecycle Event `0.4` 复开分支只允许 `pai:proof`；Comparison `0.4` 声明差异支持完整 JSON，原因码包含新增两类。
- 原有 0.3 Schema 样本随受影响合约更新版本；其他已确认核心设计、精确数值算法、Replica 状态机、Manifest RFC 8785 子集、替代关系均未更改。
- Markdown 链接检查 0 缺失；实际最终工作区无 `__pycache__` 残留；所有测试夹具为合成，不含真实模型成绩/馆藏。

## 5. 仍存在的限制、待决策与生产化边界

### 5.1 当前正式验收判断

1. **五项是否全部修复？** 是。每项均有修复前反例和修复后通过测试，完整入口 266/266。
2. **是否发现新的实质性缺陷？** 在本轮五项范围与现有 104 项规则测试内没有发现未处理的新实质缺陷。期间额外加固了批准身份非字符串、重复生命周期事件 ID、其他 Resource/未列 Replica 事件，不改变确认架构。
3. **是否还有阻止正式档案内核验收的问题？** 有，主要是治理批准尚未完成：合约仍是 draft；D1–D12 未全部决策，尤其 D5 的具体缓冲/授权天数与授权身份名单、D12 的正式条件策略/最低样本数尚未由用户批准；真实操作证据来源的可信度与审批责任也需档案所有者确认。参考验证器不能替代这些决定，因此不宣布正式内核已验收上线。
4. **哪些是未来生产化增强而非本轮验收阻碍？** 对 evidence/API 回执做外部签名或硬件密钥、可信采集器与云端可验证回执、完整对象库/下载/删除/恢复调度与 UI、置信区间/加权聚合/显著性、跨出版者转载血缘识别、NAS/缓存/搜索索引等均可后续实现；它们不否定本轮五项规定已正确落在合约和参考验证器中。

### 5.2 具体限制

- 复开证据的操作绑定、类型/归属/时间可验证； justification 的内容是否真实充分仍靠人工治理审查，系统不会判断理由在认识论上是否成立。
- 天数范围是安全边界（1..3650、1..366），不是批准的 D5 政策值；0 被禁止。
- 条件策略的 `allowed_types` 默认标量；正式策略注册表及哪些结构化字段被允许仍需 D12 决策。确定性 JSON 序列用于条件相等，不改变评分数值的精确有理数规则。
- 全部 266 项为本地合成检查，无联网/真实模型下载/真实馆藏操作。测试通过不批准大规模下载、正式档案上线或自动删除。

## 6. 安全约束执行

本轮未联网、未访问外部服务、未下载模型/数据/论文、未安装依赖、未向 E 盘写入、未修改用户个人文件、未删除/移动/修改真实馆藏、未执行 Git commit/push。仅修改工作区项目文件并在系统临时目录创建合成测试输入/审核基线副本。完成本轮后等待用户审核，不开始模型下载或馆藏导入。
