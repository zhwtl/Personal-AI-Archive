# 元数据 Schema 设计（第三轮修订）

机器可校验草稿在 [`schemas/draft/`](../schemas/draft)。第三轮将 `operational-evidence`、`lifecycle-event`、`evaluation-comparison` 升级到 `0.4.0-draft`；Manifest、Replica/Replica Event、Evaluation 保留 0.3，Resource、资源关系保留 0.2，存储位置保留 0.1。核心对象分离与既定比较/状态原则未变。

## 1. 标识与记录边界

| 实体 | 稳定 ID | 说明 |
| --- | --- | --- |
| 资源 | `pai:r:<uuidv7>` | 一个确定的模型权重版本、独立量化/转换衍生品、基础设施版本、数据集条目或报告 |
| 文件清单 | `pai:man:<uuidv7>` | 一个 Resource 在确定来源/形态下的一份完整逻辑文件集合 |
| 物理副本 | `pai:rep:<uuidv7>` | 某清单在某存储实例上的一次实际副本 |
| 资源关系 | `pai:rel:<uuidv7>` | 事实来源关系或用例范围的替代判断 |
| 原始评测 | `pai:e:<uuidv7>` | 针对实际测试的确切 Resource 的一条原始观察 |
| 评测比较 | `pai:cmp:<uuidv7>` | 引用原始证据得出的有日期结论 |
| 位置 / 实例 | `pai:loc:<uuidv7>` / `pai:store:<uuidv7>` | 逻辑位置及实际对象库生命周期；换盘/重格式化换实例 ID |
| 保留事件 | `pai:evt:<uuidv7>` | 只追加的资源保留事实 |
| 退出方案 | `pai:exit:<uuidv7>` | 预删除理由、替代品、证据、缓冲期、拟处理副本及复核期限 |
| 操作报告 | `pai:op:<uuidv7>` | 校验、恢复、移除确认或结束正式收藏时的报告 |
| 操作证据 | `pai:proof:<uuidv7>` | 带类型、结果、归属 Resource/Replica、观察/记录时间、记录人与方法的证据；`retention_reopen_justification` 还绑定具体复开事件 `operation_ref` |
| Replica 状态事件 | `pai:revt:<uuidv7>` | 一次物理副本状态转换，只追加并引用操作证据 |

ID 创建后不随改名或迁移改变。基座与量化版是两个 Resource，各自拥有清单、校验值和评测。一个 Resource 可拥有多份 Manifest；同一 Manifest 可复制为多份 Replica。

## 2. Resource 与专业 profile

`resource.schema.json` 做双向条件约束：

| resource_type | 必须且只能出现的专业 profile |
| --- | --- |
| `model` | `model_profile` |
| `ai_infrastructure` | `infrastructure_profile` |
| `dataset` | `dataset_profile` |
| `technical_report` | `technical_report_profile` |
| `other` | 不得带上述四种 profile |

缺 profile 或混入不匹配 profile 都会被拒绝。profile 内信息可省略或用 `"unknown"` 明示未知；`model_profile: {}` 仅表示尚未查实，不表示参数量为零或能力已确认。模型模型字段包括架构、总/激活参数、模态、上下文、格式、执行风险；量化模式为 `quantized`、`converted` 或 `reconstructed` 时必须记录 `source_resource_id`，派生品仍是独立 Resource。基础设施、数据集、报告各用自己的专业字段，不套模型参数量或统一总分。

公共字段保留身份、版本、作者、官方来源与修订、分组件许可证、模态/规模等事实、清单/评测/关系引用，以及独立的收藏等级、理由和拟保管范围。授权条款、远程代码、Pickle、自定义算子等风险如实标明；未知不填假值。Resource 不保存“当前在 E 且有效”等易变断言。

## 3. Manifest 与 RFC 8785

`manifest.schema.json` 保存 `manifest_id`、唯一所属 `resource_id`、`generated_at`、`canonicalization`、`files[]` 与 `canonical_digest`。每文件有 `entry_type: "regular_file"`、`path`、`size_bytes`（0 至 9,007,199,254,740,991）、64 位小写 `sha256`，可选 `role` 与上游对象标识。

### 3.1 路径规范化 `portable-windows-safe-relative-nfc-v2`

1. 路径是以 `/` 分层的 UTF-8/Unicode 标量字符串，必须已是 Unicode NFC；验证器不静默改写后沿用旧摘要。
2. 只允许相对文件路径：禁止首尾斜线、空段、`.`、`..`、反斜线、盘符/流冒号、NUL 与控制字符，并拒绝 Windows 禁止的 `? * " < > |`。适配器确认原始分隔符确为层级后才能转换成 `/`。
3. 禁止段尾点/空格及 Windows 特殊设备名：`CON`、`PRN`、`AUX`、`NUL`、`COM1`–`COM9`、`LPT1`–`LPT9`、上标形式 `COM¹`/`COM²`/`COM³` 与 `LPT¹`/`LPT²`/`LPT³`，以及 `CONIN$`、`CONOUT$`、`CLOCK$`。设备名检查取第一个点前的词干并忽略尾部空格，因此 `CON.txt`、`CON .txt`、`CONIN$.log`、`COM¹.txt` 都被拒绝；扩展名不能使保留设备名变合法。
4. Manifest 路径比较**区分大小写**。`A.txt` 与 `a.txt` 是两个逻辑名；`validate_materialization_paths(paths, target="ntfs")` 在写入前按目标文件系统检测大小写折叠冲突并停止或要求显式映射，不静默改名、不合并、不覆盖。NTFS 检查采用保守 Unicode case-fold，不是对所有文件系统行为的完整模拟。
5. 规范化后完全相同的路径重复即无效。大小写不同不算重复路径，但属于目标文件系统的别名冲突。
6. 只列普通文件；目录由路径隐含，空目录不保存。符号链接、目录联接/重解析点禁止且不跟随。源端硬链接按普通文件字节读取，每个逻辑文件分别登记摘要。
7. `files` 必须按规范化路径的 UTF-8 字节升序排列。RFC 8785 只规范对象键顺序，不会替数组排序。

Schema 拒绝常见坏路径；NFC、重复、排序、保留名和 NTFS 别名冲突由独立验证器处理，不把复杂规则硬塞进正则。

这是项目为“可在 Windows 安全物化”选定的受控跨平台子集，比普通 POSIX 文件名规则更严格。POSIX 上合法的 `? * " < > |` 等名称在此档案规范中仍不允许；这并不声称所有 POSIX 名称非法。

### 3.2 规范化、摘要及自引用排除

| 项目 | 合约 |
| --- | --- |
| JSON 规范化 | RFC 8785 JSON Canonicalization Scheme |
| 编码/空白 | UTF-8、无 BOM、无多余空白 |
| 对象键 | 按 RFC 8785 的 UTF-16 代码单元顺序排序，嵌套对象同样处理 |
| 数值/字符串 | 本清单只需安全整数；字符串按 RFC 8785/ECMAScript JSON 规则转义，不允许浮点数进入摘要输入 |
| 摘要算法 | SHA-256，结果 64 位小写十六进制 |
| 摘要对象 | **整个 Manifest 顶层对象移除 `canonical_digest` 字段后**的 JCS UTF-8 字节 |
| 摘要字段 | `canonical_digest: {"algorithm":"SHA-256","value":"<64 hex>"}` |
| 前置条件 | 已满足 NFC、普通文件、唯一路径、路径 UTF-8 升序 |

生成：形成无 `canonical_digest` 的清单 → RFC 8785 序列化 → SHA-256 → 写入摘要字段。验证：检查规范化条件 → 移除整个顶层 `canonical_digest` → 重算比较。

**没有摘要自引用**：摘要字段（含 `algorithm` 与 `value`）完全不参与自身输入。只改摘要字段不会改变待摘要对象，却会使验证失败。规范化常量、算法名、ID、生成时间、路径、大小、文件 SHA-256 均参与摘要。规范化摘要证明清单内容完整，不单独证明作者身份；签名是另一层。

文件 `sha256` 摘要实际字节；`canonical_digest` 把全部文件摘要及元数据绑定为一个集合，不重新哈希大权重。发布者提供的文件摘要与档案首次观测摘要仍须区分信任来源，见[完整性流程](08-integrity-and-recovery.md)。

## 4. Replica：物理副本

`replica.schema.json` 是追加历史的当前投影，必填 `replica_id`、`resource_id`、`manifest_id`、`location_id`、`store_instance_id`、`state`、`state_event_id`、非秘密的 `storage_locator_hint` 与 `created_at`；可记录 `last_verified_at`、`last_restore_verified_at`、报告引用、`removed_at` 与说明。`state_event_id` 必须等于该副本最后应用的 `pai:revt` 事件；仅编辑状态 JSON 会被拒绝。转换与证据要求见[存储规划](06-storage-plan.md)，形状见 `replica-event.schema.json` 与 `operational-evidence.schema.json`。

资源一旦出现 `end_retention`，调用方必须显式提供当前 Resource 的完整 `replicas` 清单与 `replica_events` 历史；确实没有副本时也传两个空列表，`None`/缺省不能绕过。验证器拒绝混入其他 Resource 的 Replica 或事件、重复事件、缺失历史、快照漏项以及与关闭时点历史投影不同的状态。关闭后新发现的副本可追加，但旧事件快照保持原样。

| 状态 | 含义与必要条件 |
| --- | --- |
| `active` | 受管且最近完整性校验通过；必须有 `last_verified_at`、校验报告 |
| `damaged` | 发现损坏；必须有校验尝试时间、报告、异常说明 |
| `removal_pending` | 已进入待处置/移除流程，结果未确认 |
| `removed_verified` | 受管范围内实际移除并核验；必须有 `removed_at`、移除报告 |
| `removal_unverified` | 声称移除但无验证、仅人工上传记录或失联；必须有说明，不能算已确认移除 |
| `inaccessible` | 断连、账号不可用或路径暂不可达；不等于损坏或已删除，必须有说明 |

计划复制、正在接收和 `staging` 是操作过程，不混入六种实际副本状态。恢复读过不表示现在在线；`last_restore_verified_at` 必须伴随恢复报告。同一 Manifest 可以有多份 Replica。同盘硬链接、目录视图或物理来源相同的重复记录不能算独立故障域。

资源保留状态与副本状态独立：正常收藏可能暂时没有任何 `active` 副本；`retention_ended` 也可能仍有 `active`、`damaged`、`inaccessible` 或 `removal_unverified` 副本。一个状态不能覆盖或自动改写另一个。

## 5. 关系与评测比较

`resource-relation.schema.json` 用 `oneOf` 分两类：

- **来源事实 `provenance`**：`same_family`、`derived_from`、`quantized_from`、`fine_tuned_from`、`converted_from`、`supersedes_release`。记录主体/客体、方向、时间和来源证据。`same_family` 对称；派生由衍生方指向来源；`supersedes_release` 由后续发布指向先前版本，仅是谱系事实，没有替代等级字段。
- **用途替代 `substitution`**：`replacement_resource_id` 针对 `incumbent_resource_id` 给出 `full`、`partial`、`none`、`unknown`，只覆盖明确用途，不直接改变收藏或保留状态。`partial` 必须同时有非空 `applicable_uses`、非空 `uncovered_uses`、至少两条原始评测证据与 `assessed_at`；`full` 未覆盖为空，`none` 无适用用途且列未覆盖用途，`unknown` 不得解释为任一已确定结论。独立验证器检查证据存在且覆盖双方确切资源。

同族、发布更晚或 `supersedes_release` 不自动产生替代关系。必须另立有证据、日期和用途的 substitution 判断。

`evaluation.schema.json` 保留原始观察、指标、单位、方向、条件、不确定性与来源。`observation_id` 在同一 `source.publisher` 下标识一次上游运行/观察，转载保留同一 ID，真实重跑用不同 ID。`value_type` 为 `integer`（任意精度 JSON 整数）、`decimal`（规范十进制字符串）或 `text`（仅定性）；JSON 二进制浮点值不进入数值排名。`subject_resource_id` 是实际测试的确切资源，量化测试不能写给基座。

`conditions.sampling` 的语义是采样参数对象（如温度、top-p、seed、停止条件等），Schema 维持 `object`，不放宽为任意类型；嵌套在对象内的列表仍可表达有序参数。若实验需要记录顶层有序调度/轨迹，应使用 `conditions` 的其他具名扩展字段（例如 `sampler_schedule`，由 `additionalProperties: true` 承载）并在条件策略中声明 `allowed_types: ["array"]`。业务规则验证器与 Schema 对 `sampling` 的类型结论保持一致：对象可通过，数组/标量由 Schema 拒绝。

`evaluation-comparison.schema.json` 保存基线/候选 Resource、`condition_policy_id`、`comparison_strength`、声明差异、聚合方法、样本数、结论、原因码和证据引用。`strict` 表示策略要求的实验条件匹配，受试变量 `model_revision`、`quantization` 可以不同；允许的硬件/运行时差异必须写入 `declared_differences`。第三轮起差异声明可保存完整 JSON 值，规则可用 `allowed_types` 明确允许 `object`/`array` 等类型；对象键顺序不改变相等性、数组顺序有意义，NaN/非字符串键/非 JSON 类型被明确拒绝。条件不符、冲突、缺失、撤回、非法值或不允许的类型为 `unknown` 并记录原因，绝不等于 `unchanged`。

Comparison 不能改写原始证据语义：`dimension` 和 `metric_name` 必须逐条等于全部参与 Evaluation；指标 `name/definition/unit/higher_is_better/scale` 也必须彼此一致。任何一条基线、候选或额外证据不一致都返回明确错误，不允许继续接受结论。规则见[研究与排行榜](07-research-ranking.md)。

## 6. 校验分工

- JSON Schema 2020-12：字段、枚举、ID、profile、量化来源、条件性最低证据数、Windows 禁止字符形态、状态事件/操作证据/复开证据格式、结构化差异声明与原因码。
- `tools/archive_rules.py`：RFC 8785、实际文件 SHA-256、精确有理数、条件类型与确定性 JSON 比较、原始 Evaluation 元数据一致性、Replica 转换/历史、复开证据归属/时间/操作绑定、强制关闭参数、严格生命周期政策、证据类型/新鲜度、部分替代。
- `tools/validate_record.py`：统一调度 Draft 2020-12 Schema 与现有业务函数；Schema 通过后先对实际使用的 context 容器和记录做 Schema/Policy 结构预检，失败返回结构化 `context_type_invalid/context_record_invalid/context_missing` 且不调用业务函数。全量上下文快照的每个成员都须结构合法；四类 list 的 event_id/evidence_id/replica_id 在同一集合内唯一，重复项返回第二次索引和首次索引。外层只读 Mapping 可接受，嵌套记录须是当前 JSON 序列化边界支持的合法记录。它不替代业务函数，也不把 Schema 通过当成物理事实。
- 后续操作工具负责读取真实介质并生成证据；JSON 或 Python 规则通过都不能替代对实际字节的完整读取。

阶段 2.1.1 的修复范围、调用流程与实测结果见 [验证器 Fail-Closed 报告](15-validator-failclosed-report.md)。
