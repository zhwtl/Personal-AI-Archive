# 第二轮 Schema 与业务规则修订报告

> 历史状态说明：本报告保留第二轮当时的实现与 215 项检查结论。第三轮继续修正了五项规则；当前治理状态以 [GOV-D1-D12-v1.0](14-governance-policy-proposal.md) 和[正式决策登记](10-open-decisions.md)为准。历史报告中的待决参数不表示现行政策。

- 日期：2027-01-01（UTC+08:00）
- 状态：**第二轮定向修订完成；最终完整测试实际执行并全部通过。**
- 基线：修改前将 26 个文件备份到工作区外 `C:\Users\Xten\AppData\Local\Temp\pai-round2-baseline-20270101-215847` 并保存 SHA-256。
- 边界：未联网、未下载模型/数据/论文、未安装依赖、未写 E 盘、未删除或移动真实文件、未改个人文件、未提交 Git。测试只在系统临时目录写入合成字节。

## 1. 修改文件

| 类型 | 文件 | 目的 |
| --- | --- | --- |
| 修改 Schema | `schemas/draft/manifest.schema.json` | 0.3；Windows-safe 路径规范 v2，禁止字符模式 |
| 修改 Schema | `schemas/draft/evaluation.schema.json` | 0.3；观察身份、整数/十进制字符串/文本，精确数值 |
| 修改 Schema | `schemas/draft/evaluation-comparison.schema.json` | 0.3；策略、强度、差异声明、聚合计数、原因码 |
| 修改 Schema | `schemas/draft/replica.schema.json` | 0.3；绑定 `state_event_id`，当前状态为历史投影 |
| 修改 Schema | `schemas/draft/lifecycle-event.schema.json` | 0.3；`absent_proven`、typed proof 引用 |
| 新增 Schema | `schemas/draft/operational-evidence.schema.json` | 类型化、归属明确、带时间的操作证据 |
| 新增 Schema | `schemas/draft/replica-event.schema.json` | 追加式物理副本状态事件 |
| 未改 Schema | Resource、resource-relation、storage-location | 已确认核心设计保持原版本 |
| 修改验证器 | `tools/archive_rules.py` | 条件策略、证据聚合、精确有理数、Windows 路径、Replica 状态机、证据和关闭校验 |
| 新增测试 | `tests/test_round2.py` | 先加入并运行的 42 项反例/边界测试 |
| 修改测试夹具 | `tests/schema_cases.py`、`tests/test_archive_rules.py` | 适配 0.3 合约并增加结构样本；原断言未删除或弱化 |
| 同步文档 | `README.md`、`schemas/README.md`、`docs/04、05、06、07、08、10` | 与实际规则一致 |
| 历史/报告 | `docs/11-schema-revision-test-report.md` 加历史声明；新增本报告 | 保留第一轮记录，区分最终结果 |

## 2. 六项缺陷、修复与修复前后结果

### 2.1 比较条件

**原缺陷**：`derive_comparison_outcome` 比较整个 `conditions` 字典；模型修订或量化不同也导致 `unknown`，且没有显式环境差异披露。

**修复**：版本化 `condition_policy_id` 将 `model_revision`、`quantization` 定义为 subject variables；其他字段按指标敏感性逐项配为 `must_match` 或 `declared_difference_allowed`。未分类字段、缺必需条件、禁止差异都返回 `unknown` 和原因；允许差异必须精确匹配 `declared_differences` 的字段、双方值、影响方向与理由，结论为 `declared_differences` 而非 `strict`。输出含结构化结果、强度、原因码、说明与样本计数；原字符串 wrapper 保留。

**修复前**：4 项条件测试均因新策略/结构化 API 不存在而 ERROR。**修复后**：模型/量化不同仍可得 improved；声明硬件差异得 improved + `declared_differences`；未声明或禁止差异、缺 Harness 得 `unknown` 与对应原因，4/4 通过。

### 2.2 多证据冲突与聚合

**原缺陷**：`validate_comparison` 对基线 × 候选生成方向集合，只要记录的 outcome 在集合里即接受，能挑选支持预设结论的一对；没有去重、样本数、聚合或矛盾拒绝。

**修复**：全部选定证据参与；原始 `evaluation` 增加 `observation_id`。同 evaluation ID、同出版者/观察 ID/对象/维度/指标不重复计数，重复引用是错误。`all_consistent` 要求所有配对方向一致，冲突返回 `unknown`/`conflicting_evidence`。`mean`/`median` 对每方唯一观察等权、用精确有理数且不丢弃异质聚合条件；记录方法、样本数、排除重复数。任何不可比子集使整体 `unknown` 并披露原因，不静默过滤后挑选。原观察不修改。

**修复前**：10 项均因新结构化聚合实现不存在而 ERROR。**修复后**：全 improved、全 regressed、全 unchanged、混合冲突、单侧缺失、含不可比子集、重复观察、不同基准版本、精确 mean/median、伪造计数/结论反例全部符合预期，10/10 通过。

### 2.3 精确数值

**原缺陷**：`float(value)` 将 `2^53-1`、`2^53`、`2^53+1` 舍入，相邻大整数可错误相等。

**修复**：`integer` 保持任意精度 Python 整数并转为 `Fraction`；`decimal` 只接受规范十进制字符串并精确转 `Fraction`，不舍入；`text` 只作定性，非法类型/布尔/二进制浮点/NaN 返回 `unknown`/`invalid_numeric_value`。Schema 的数值值只允许 JSON integer 或 string，二进制浮点样本被拒绝。

**修复前**：5 项因新精确比较函数不存在而 ERROR（非法类型方法含多个子用例）。**修复后**：安全边界、超界相邻整数 `2^53+1`、`2^100+1`、正负方向、超长高精度小数精确差、非法类型全部通过，5/5。

### 2.4 跨平台路径

**原缺陷**：实际调用旧 `validate_manifest_path` 时 `bad?.txt`、`bad*.txt`、`bad"name.txt`、`bad<name>.txt`、`bad|name.txt`、`COM¹.txt`、`CONIN$` 等返回空错误列表。

**修复**：规范升级为 `portable-windows-safe-relative-nfc-v2`；业务验证器和 Manifest Schema 拒绝 `? * " < > |`、控制/盘符/流冒号。保留名取首个点前、去尾随空格的词干，处理扩展名、Unicode 上标 COM/LPT 1–3、`CONIN$`/`CONOUT$`/`CLOCK$`。保留 NFC、相对、遍历、反斜线、尾随点空格规则。`validate_materialization_paths(paths,target="ntfs")` 检测目标折叠冲突但绝不改名合并；这是项目 Windows-safe 受控子集，不是把 POSIX 通用规则误用于本规范。

**修复前**：禁止字符、特殊设备名、上标形式等 15 个子用例 FAIL；大小写冲突方法因缺 materialization API ERROR；NFC、正常 Unicode/多级路径、尾随点空格、遍历/绝对路径 4 项已通过。**修复后**：8/8 通过，包括合法 `模型/词表/tokenizer.json` 与 `.hidden/config.json`。

### 2.5 Replica 状态机

**原缺陷**：只有 `validate_replica_link`，没有历史；直接把 Schema/JSON 的 `state` 改掉无法被业务验证器阻止。

**修复**：新增 `replica-event` 与 `operational-evidence`；`Replica.state_event_id` 绑定最后事件，`validate_replica_history` 按时间重放。13 种动作只允许明确的安全转换：重获访问后须新完整性校验；损坏修复回 active 须恢复检查 + 完整性通过；移除先人工授权进入 pending；`removed_verified` 只接受本轮 pending 之后的新 `removal_confirmation/verified_absent`；残余文件回 pending 并需新证明；unverified 重获访问先经 pending 和验证，不能直接 active。重复事件/引用、缺失/陈旧/错归属证据、乱序、状态篡改均拒绝。

**修复前**：7 项状态机测试均因 `validate_replica_history`/`project_replica_state` 不存在 ERROR。**修复后**：active→damaged→active、active→inaccessible→active、授权→pending→verified/unverified、unverified 重获访问、verified 后发现残余、直接危险转换、缺失证据/重复事件/状态篡改均按预期，7/7 通过。

### 2.6 关闭快照与删除证据

**原缺陷**：`removed_verified` 只检查 `evidence_refs` 非空，任意字符串可通过；`old_unique_uses=absent` 不看证据；关闭快照只比 ID，未比历史，且用当前全集会错误要求纳入关闭后才发现的新副本。

**修复**：`pai:proof` 明确 evidence ID/type/outcome/subject type+ID/observed+recorded/actor/method。校验引用存在、类型与结果、归属、观察/记录时间与新鲜度。`removed_verified` 必须由该 Replica 的 `removal_confirmation/verified_absent` 支持，`removal_attempt/unverified` 不够。`old_unique_uses` 分为 present/not_found/absent_proven/unknown；只有 `absent_proven` 且有归属本 Resource 的 `unique_use_assessment/absent_proven` 才可进入预删除；记录时间不晚于事件。关闭只要求覆盖关闭时已存在/已知的副本，快照状态必须等于截至该时刻的 Replica 历史投影；完整历史仍须与当前投影/head 一致。关闭后新副本通过新 Replica + 事件追加，旧快照保持历史原样。

**修复前**：8 项因 `validate_lifecycle` 不接受证据/历史参数而 ERROR。**修复后**：真实归属证据有效、假引用/错类型/错归属/自动化移除授权均拒绝、unverified 不能伪装 verified、not_found/无证据/错归属不能证明 absent、快照与历史一致/不一致、关闭后新副本、旧 `absent` 空证据回归均通过，8/8。

## 3. 修复前、后的实际运行

修复前先运行 `python -m unittest tests.test_round2 -v`，退出非零：

```text
Ran 42 tests in 0.021s
FAILED (failures=15, errors=40)
```

多数 ERROR 是旧实现没有新策略、聚合、精确数值、Replica 历史、证据参数等接口；路径测试直接断言旧函数返回错误列表，产生 15 个失败子用例。加入测试后只修正了合成夹具自身的时间/漏 append 错误，没有删测试、改 skip 或弱化断言。

最终实际运行 `python tests/run_all.py`（退出码 0）：

| 层 | 最终实际结果 |
| --- | ---: |
| Draft 2020-12 元 Schema | 10 / 10 |
| 有效/无效 Schema 样本 | 145 / 145 |
| 独立业务规则 unittest | 60 / 60 |
| **合计** | **215 / 215** |

失败 0、错误 0、跳过 0。原有 18 项业务测试全部保留并通过；新增 42 项业务测试全部通过。原 102 个结构样本适配新版本并扩充到 145；新增两份 Schema 均有有效/无效样本。

### 3.1 新增 42 项测试逐项目的

| 编号 | 测试方法（`tests/test_round2.py`） | 目的 | 修复前 | 修复后 |
| --- | --- | --- | --- | --- |
| C1 | test_model_revision_and_quantization_are_treatment_variables | 修订/量化不同仍可严格比较 | ERROR | 通过 |
| C2 | test_declared_environment_difference_is_allowed_but_not_strict | 声明硬件差异只算 declared | ERROR | 通过 |
| C3 | test_undeclared_or_forbidden_environment_difference_is_unknown | 未声明/禁止差异 unknown+原因 | ERROR | 通过 |
| C4 | test_missing_sensitive_condition_is_not_ignored | 缺敏感条件不得忽略 | ERROR | 通过 |
| A1 | test_all_evidence_improved | 全部证据 improved | ERROR | 通过 |
| A2 | test_all_evidence_regressed | 全部证据 regressed | ERROR | 通过 |
| A3 | test_all_evidence_unchanged | 精确相等才 unchanged | ERROR | 通过 |
| A4 | test_conflicting_evidence_cannot_be_cherry_picked | 混合方向不得挑有利证据 | ERROR | 通过 |
| A5 | test_partial_missing_evidence_is_unknown | 单侧缺失 unknown | ERROR | 通过 |
| A6 | test_incomparable_subset_cannot_be_silently_mixed | 不可比子集不得混入 | ERROR | 通过 |
| A7 | test_duplicate_observation_is_not_counted_twice | 重复观察只计一次 | ERROR | 通过 |
| A8 | test_different_benchmark_versions_are_not_aggregated | 不同基准版本不混合 | ERROR | 通过 |
| A9 | test_mean_and_median_are_exact_and_record_sample_counts | mean/median 精确且记样本数 | ERROR | 通过 |
| A10 | test_validate_comparison_rejects_conclusion_against_conflict_and_bad_counts | 拒绝矛盾结论/假计数 | ERROR | 通过 |
| N1 | test_safe_integer_boundary | `2^53-1` 边界 | ERROR | 通过 |
| N2 | test_adjacent_integers_above_safe_integer_are_not_equal | `2^53/2^53+1/2^100` 精确 | ERROR | 通过 |
| N3 | test_negative_boundary_and_direction | 负边界、方向反转 | ERROR | 通过 |
| N4 | test_decimal_strings_are_exact_without_binary_float_rounding | 十进制字符串不舍入 | ERROR | 通过 |
| N5 | test_invalid_numeric_types_return_unknown_with_reason | bool/float/NaN/null 拒绝 | ERROR | 通过 |
| R1 | test_active_damaged_and_restore_back_to_active | 损坏与修复需恢复+校验 | ERROR | 通过 |
| R2 | test_active_inaccessible_and_reaccess_requires_fresh_integrity_check | 重获访问需新完整性检查 | ERROR | 通过 |
| R3 | test_removal_pending_to_verified_requires_authorization_and_confirmation | 移除授权/确认顺序 | ERROR | 通过 |
| R4 | test_pending_to_unverified_and_later_reaccess_requires_intermediate_verification | unverified 重访须经中间核验 | ERROR | 通过 |
| R5 | test_removed_verified_but_residual_files_found_goes_back_to_pending_and_needs_new_proof | 残余回 pending，旧证明失效 | ERROR | 通过 |
| R6 | test_direct_unsafe_transitions_are_rejected | 禁止直接危险转换 | ERROR | 通过 |
| R7 | test_state_cannot_be_edited_without_matching_history_missing_refs_or_duplicate_event | 状态篡改/缺证/重复事件拒绝 | ERROR | 通过 |
| L1 | test_valid_close_with_resolved_evidence_and_matching_snapshot | 完整真实引用与历史快照通过 | ERROR | 通过 |
| L2 | test_removed_verified_cannot_use_nonempty_fake_or_wrong_evidence | 假字符串/错类型不能冒充删除 | ERROR | 通过 |
| L3 | test_wrong_owner_evidence_is_rejected | 证据须归属对应对象 | ERROR | 通过 |
| L4 | test_unverified_cloud_removal_cannot_be_relabelled_verified | 云端未证实不得标 verified | ERROR | 通过 |
| L5 | test_old_unique_use_absence_needs_explicit_proof_owned_by_resource | absent_proven 需真实归属证据 | ERROR | 通过 |
| L6 | test_snapshot_state_must_match_replica_history | 快照须等于历史投影 | ERROR | 通过 |
| L7 | test_post_close_new_replica_is_appended_and_not_required_in_old_snapshot | 关闭后新副本可追加 | ERROR | 通过 |
| L8 | test_legacy_empty_evidence_acceptance_regression | 旧 absent/空证据不再接受 | ERROR | 通过 |
| P1 | test_case_collisions_are_detected_without_merging | 检测大小写冲突且不合并 | ERROR | 通过 |
| P2 | test_forbidden_windows_characters | 六种 Windows 禁止字符 | FAIL | 通过 |
| P3 | test_nfc_and_non_nfc_are_not_silently_merged | NFC 与分解形式不静默合并 | 通过 | 通过 |
| P4 | test_traversal_and_absolute_paths_remain_rejected | 遍历/绝对/反斜线继续拒绝 | 通过 | 通过 |
| P5 | test_reserved_devices_and_extended_forms | 设备名、扩展、上标、CONIN$ | FAIL | 通过 |
| P6 | test_superscript_device_forms | COM/LPT Unicode 上标数字 | FAIL | 通过 |
| P7 | test_trailing_space_and_dot | 尾随点/空格 | 通过 | 通过 |
| P8 | test_normal_unicode_and_multilevel_relative_paths_are_accepted | 正常 Unicode/合法多级相对路径 | 通过 | 通过 |

### 3.2 最终 Schema 样本分布

| Schema | 有效 | 无效 |
| --- | ---: | ---: |
| manifest | 2 | 16 |
| evaluation | 4 | 10 |
| evaluation-comparison | 4 | 8 |
| replica | 6 | 9 |
| replica-event | 4 | 4 |
| operational-evidence | 9 | 8 |
| lifecycle-event | 8 | 11 |
| resource | 6 | 9 |
| resource-relation | 10 | 10 |
| storage-location | 2 | 5 |
| **合计** | **55** | **90** |

## 4. 剩余限制与待决定事项

- 条件策略是数据驱动但仍需批准的策略注册表。默认 `pai.strict-nuisance-v1` 与测试政策不等于正式排名口径；哪些指标允许硬件/运行时声明差异、最低样本数仍需决策（D12）。
- `mean`/`median` 使用精确有理数、等权、不删异常值、不自动舍入。当前不计算置信区间、显著性、按来源加权或修复批次相关性；需要时另行设计，不能把正式比较简化为一个不透明小数。
- 重复检测依赖同一出版者复用 `observation_id`；不同出版者转载并重新编号同一原始运行无法仅凭本账本自动识别。需要来源血缘或人工合并。
- 操作证据验证保证账本引用完整、类型正确、归属和时间合理；它不能证明独立执行者诚实、云端回执真实、介质数据物理不可恢复。可信采集器、权限隔离、签名与抽查/恢复演练仍是后续工作。
- 参考验证器只处理数据规则和临时字节；真实对象库、Replica 执行器、删除工具、恢复调度与 UI 尚未实现，本轮没有执行任何真实删除或模型获取。
- 政策参数 D1–D12、真实存储位置、冗余/恢复目标和授权名单仍待用户决定。它们不阻止本轮合约/参考验证器验收，但在正式启用档案内核前必须批准；模型收藏与大规模下载仍需单独授权。

## 5. 结论

本轮六项定向修订已完成，没有仍阻止第二轮 Schema/业务规则验收的技术缺陷。所有 215 项检查为实际执行结果；未把部分执行写成完整通过。该结论只确认当前草案与参考验证器，不自动批准正式档案上线、真实删除或模型收藏/批量下载。
