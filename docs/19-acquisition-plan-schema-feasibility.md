# Personal AI Archive：AcquisitionPlan Schema 可表达性分析

> **分析基线**：提交 `b81eca7b296fbe1942c372803de3ea3ab5e484f1`，分支 `main`。
>
> **提案状态**：`docs/18-acquisition-plan-contract-proposal.md` 仍为 `STATUS: PROPOSAL — NOT APPROVED`。本文是技术可行性分析，不是正式 Schema、已批准政策、验证器规范或执行授权。

## 1. 分析范围、基准与方法

本文完整阅读第五轮提案及其现存架构，重点回答：一项安全要求能否由 JSON Schema 独立表达；若不能，应由跨记录业务验证器检查，还是必须由未来持久化协调和运行时闸门保证。

结论性质标记：

- **PROPOSAL-EXPLICIT**：第五轮提案直接规定。
- **DERIVED**：依据提案文字、现有规则或两者关系推导；不是新增政策。
- **OPEN**：仍需档案所有者或设计评审决定。
- **IMPLEMENTATION-DEPENDENT**：语义边界已定，但数据库、事务、原子原语、锁、序列化、网络库或系统调用等实现仍须选择。

实际检查的资产：

- 第五轮提案全文：§1–§13、23 个 OD、40 个异常场景，尤其 §3、§5.1、§6、§7.3、§8.3–8.4、§11–§13。
- `schemas/README.md` 与 `schemas/draft/` 全部 10 份 Draft 2020-12 Schema。
- `tools/validate_record.py` 全文件。
- `tools/archive_rules.py` 的 Manifest/JCS、Replica、Evidence、Lifecycle、Evaluation、Comparison、Substitution 规则。
- `tools/validate_record_schema.ps1` 的 Draft 2020-12 验证调用。
- `docs/04-metadata-schema.md`、`docs/15-validator-failclosed-report.md`、`docs/16-validator-context-boundary-report.md`、`docs/17-context-identity-report.md`。
- `tests/run_all.py`、`tests/test_validation_entry.py`、`tests/test_context_validation.py`、`tests/test_context_identity.py` 及相关历史测试组织。

实际执行 `PYTHONDONTWRITEBYTECODE=1 python tests/run_all.py`：退出码 0；元 Schema 10/10，Schema 正反样本 155/155，unittest 151/151，总计 316/316，失败 0、错误 0、跳过 0。该结果证明当前资产基线通过，不证明 Acquisition 提案已实现或生产可用。

## 2. 对象模型

### 2.1 逻辑关系

~~~mermaid
flowchart LR
    P[AcquisitionPlan 逻辑身份] --> R[Revision]
    R -->|提交封存| S[Submitted Revision]
    S --> Q[Approval Request]
    Q -->|同一请求至多一条最终决定| D[Approval Decision]
    D -->|仅 approved 可追加| V[Revocation Event]
    D -->|仅 approved 参与| L[规范范围与 Scope Ledger]
    L --> E[Execution]
    E --> TU[Transfer Unit]
    TU --> A[Attempt]
    L --> RES[Reservation / Usage]
    RES --> SP[Start Permit]
    A --> SP
    SP --> DC[Dispatch Claim]
    DC --> IG[Invocation Gate]
    IG --> DI[Dispatch Invocation]
    DI --> ER[Evidence / Result / Reconciliation]
    V -. 与 Permit 原子排序 .-> SP
~~~

关系是逻辑依赖，不表示可以放进一个大 JSON 对象或一个事务表。尤其 Execution、Attempt、Claim、Gate、Usage 与 Reconciliation 应是可独立追加和索引的记录，不能仅嵌在可覆盖的投影里。

### 2.2 对象清单

| 对象 | 职责与生命周期 | 主键和主要引用 | 不可变性与投影 | 依据 |
| --- | --- | --- | --- | --- |
| AcquisitionPlan | 聚合同一长期获取意图的各修订；长期存在 | `acquisition_plan_id`；派生指向各 revision | 身份稳定；当前版本/最新状态由派生查询 | PROPOSAL-EXPLICIT，提案 §3–§4 |
| Revision：Draft | 尚可编辑的完整草稿；提交后不再续写 | `(acquisition_plan_id, plan_version)`；可选前驱版本 | 草稿阶段可编辑；未封存草稿不能授权 | PROPOSAL-EXPLICIT，§4.1、§7.1 |
| Revision：Submitted | 一次提交时冻结的自包含快照与摘要 | 同上；引用 Resource/candidate、Manifest/Replica 等 | 所有字段永久不变；拒绝不是它的状态 | PROPOSAL-EXPLICIT，§4.1–4.2、§7.1 |
| Revision Status Projection | 联合修订、请求、决定显示历史 | 指向 revision 与 decisions；不另造授权 | DERIVED；不得写回 Revision/Decision | PROPOSAL-EXPLICIT，§4.2、§7.1 |
| Approval Request | 向人呈示确切快照、范围、额度和关联事实；最多一个最终决定 | `request_id`；引用 revision、相关请求/批准、范围比较 | 创建后内容不可变；pending 是“尚无决定”投影 | PROPOSAL-EXPLICIT，§5.1 |
| Approval Decision | 不可变人工事实：approved 或 rejected | `approval_id`；唯一引用 request 与 plan binding | 只追加；撤销、过期、失效不能覆盖它 | PROPOSAL-EXPLICIT，§5.1、§7.2 |
| Revocation Event | 追加撤销原批准对未来动作的效力 | `revocation_id`；引用一个 approved decision | 不可变；不回写原批准 | PROPOSAL-EXPLICIT，§5.2 |
| Effective Authorization | 同时计算撤销、过期、失效、额度等阻断集合 | 无独立授权主键；按查询输入派生 | DERIVED；不是新批准，也不能消除原子检查 | PROPOSAL-EXPLICIT，§5.3、§7.2 |
| Execution | 一个逻辑执行的稳定身份和追加事实集合 | `execution_id`；引用 plan binding、approval、执行槽/范围账 | 身份稳定；状态是投影；不能释放已消费事实 | PROPOSAL-EXPLICIT，§6–§8 |
| Transfer Unit | 将计划工件分成可追踪的逻辑传输单元 | 建议 unit ID 与 ordinal；属于 Execution | 概念已规定，字段/粒度 DERIVED 或 OPEN | DERIVED，§6.1 |
| Attempt | 一次应用层外部请求；所有自动重试、跳转、独立分块均另立 Attempt | `attempt_id`；属于 unit，引用唯一 Permit/Claim/Gate | 追加事实；每次新 Attempt 重新取得三层资格 | PROPOSAL-EXPLICIT，§6.2、§8 |
| Start Permit | 对确切 Attempt 与撤销完成原子排序；使 Attempt 越过可撤销边界 | `start_permit_id`；引用 approval、attempt、请求摘要、预留 | 不可变事实；不是调用权或已发送证明 | PROPOSAL-EXPLICIT，§6.2、§8.3 |
| Dispatch Claim | 每 Permit 至多一个成功认领，指定唯一可申请闸门的实例 | `dispatch_claim_id`；唯一引用 permit；记录 winner instance | 成功即永久消费；不是租约或可释放锁 | PROPOSAL-EXPLICIT，§3、§8.3–8.4 |
| Invocation Gate | 每 Claim 至多一次成功 `INVOCATION_STARTED`，给予一次调用资格 | `invocation_gate_id`；唯一引用 claim；冻结请求与协议模式 | 持久、原子、不可逆；成功不可重置/转授 | PROPOSAL-EXPLICIT，§6.2、§8.3 |
| Dispatch Invocation | 对实际客户端调用的观察、配置、响应或错误记录 | `dispatch_invocation_id`；引用 gate；属于 attempt | 追加观察；与真实系统调用间可能有空档，不能作授权 | PROPOSAL-EXPLICIT，§6.1；字段名 DERIVED |
| Scope Ledger | 保存规范化范围单元、覆盖授权、累计上限、已消耗/预留和待定用量 | 建议 `scope_ledger_id`；关联 approvals、reservations、usage | 余额/状态为投影；账本事实追加；精确数据模型 OPEN | PROPOSAL-EXPLICIT语义，§5.1、§8.3；结构 DERIVED |
| Usage / Reservation | 记录一次请求/字节/费用等预留、消耗、释放或待结算 | `usage_event_id` 或 `reservation_id`；引用 ledger、attempt/permit | 只追加；失败不自动返还；实际化依据证据 | PROPOSAL-EXPLICIT，§6.1、§8.3 |
| Evidence / Reconciliation | 保存响应、确定失败、未知、有限只读对账及其范围和结果 | `evidence_id`；引用 gate/invocation/execution/scope | 追加证据；不能证明未观察到的事实 | PROPOSAL-EXPLICIT，§6.2–6.3、§8.4 |

**DERIVED：** “Dispatch Invocation”在提案 §6.1 以 `dispatch_invocations[]` 明示，但是否单独 Schema、单数事件名及精确字段未定。它记录观察，不能替代 Gate。
**DERIVED：** Scope Ledger 在提案 §5.1、§8.3 是保证累计额度不重复的必要语义对象，但没有规定它是独立 Schema、账本条目还是日志投影。不能假定已经存在数据库表。

## 3. 建议字段及依据

以下类型只是为 Schema 设计准备的候选 JSON 类型；提案未冻结的字段名、精确范围和是否必填不因此生效。`R` 表示正常封存/成功事件建议必填，`C` 表示按子类型或条件必填，`O` 表示可选或 DERIVED 展示字段。所有“派生”字段原则上不进入原始记录摘要。

### 3.1 计划、审批与范围

| 对象 | 必填建议字段与候选类型 | 条件/可选/派生 | 主键、摘要、系统生成边界 |
| --- | --- | --- | --- |
| AcquisitionPlan | `acquisition_plan_id: string` R | 最近版本、当前投影 D/O | 身份由系统或受控客户端创建；不得用名称替代 ID |
| Draft Revision | `acquisition_plan_id`、严格整数或单调版本 `plan_version`、`schema_version`、`revision_state: const draft`、完整有效内容 R | `supersedes_plan_version`、`change_summary` O | 版本号由受控分配器产生；草稿摘要若显示必须标非权威 |
| Submitted Revision | 上述身份、`revision_state: const submitted`、冻结内容、`submitted_at: date-time`、`submitted_by`、规范化算法/摘要算法/摘要 R | `display_summary` O；`revision_status_projection` D | `(plan_id, plan_version)` 唯一；摘要由系统从不含自身/派生字段的快照重算；提交后任何字段不可改 |
| Approval Request | `request_id`、revision binding、呈示范围、`requested_limits`、创建时间、请求方身份 R | 请求幂等键、关联旧请求/批准、范围比较证据、上次用量快照 C/O | ID 建议系统生成；规范化范围和关系由受控比较器产生；请求内容冻结 |
| Approval Decision | `approval_id`、唯一 `request_id`、plan binding、`decision: approved or rejected`、`decided_by`、`decided_at`、认证/决定证据 R | `decision_reason`、rejection reason O/C；approved 时 `approved_scope`、`granted_limits`、`not_after` R | ID 和持久唯一性由系统保证；人工主体只能来自受控认证渠道；approved_scope 是批准时冻结快照 |
| Revocation Event | `revocation_id`、`approval_id`、撤销主体与认证证据、记录时间、原因 R | 发生/生效时间及证据 O（仅可证实时）；目标单元 O（未来部分撤销才需） | 只能由受控撤销入口生成；引用 approved decision；不可覆盖决定 |
| Scope normalization | 规范化坐标版本、revision/resource/effect/source/target/identity/fs/cost等值 R | 未决坐标、别名证据、通配/动态范围原因 C/O | 由版本化规范化器产生；规范化失败输出 unknown，不由调用方自称 equal/disjoint |
| Scope relation | `relation_kind: equal or contains or partial_overlap or disjoint or unknown`、双方 scope digest/ID、算法版本、证据 R | 交集/差集见证、未决原因、人工复核引用 C/O | 比较结果由系统计算并可重放；不是请求方自报；`authorization_family_ref` 只作索引 |
| Scope Ledger | `scope_ledger_id`、规范化范围单元、关联批准/决定、币种/计量单位与累计上限或待定上限 R | 已授权集合、余额 D；未定计量单位 O/C | ID/分配由协调机制生成；同一范围/单元唯一映射；余额由追加用量重算，不能原地改大上限掩盖历史 |
| Reservation / Usage | `usage_event_id`、ledger、计量类别、精确金额/数量、reserved/consumed/released/pending 等动作、时间、关联 permit/attempt R | 费用账单引用、重试/失败原因、释放证据 C/O | 系统账本生成；金额用整数最小单位或规范十进制字符串，不用二进制浮点；原子预留由协调机制；释放不是普通编辑 |

### 3.2 执行、单次资格与结果

| 对象 | 必填建议字段与候选类型 | 条件/可选/派生 | 主键、摘要、系统生成边界 |
| --- | --- | --- | --- |
| Execution | `execution_id`、请求幂等键及调用方作用域、plan binding、approval_id、范围账/执行槽引用、执行器类型/版本/环境、被谁请求 R | 开始/停止时间、检查点、停止原因、closed_at、过程状态 C/O/D | ID/槽位由系统原子认领；过程状态由事实投影；不能把合法 Schema 当作调度许可 |
| Transfer Unit | 建议 `transfer_unit_id`、execution_id、序号/相对路径/工件范围 R | 大小/字节目标、父子阶段 O | ID 生成规则 OPEN；只分区工作，不授予资格 |
| Attempt | `attempt_id`、execution/unit、序号、冻结请求意图摘要、批准/账引用 R | 源/目标解析快照、开始/结束观察、错误、结果 O/C | 每次新应用层请求由执行器创建；不得复用旧资格；结果可 unknown |
| Start Permit | `start_permit_id`、approval_id、execution/attempt、冻结请求摘要、权威端点/目标、范围账预留引用、协调顺序/版本、提交时间 R | 解析后的本地路径、0-RTT 模式、证据引用 C | 由持久协调器在核验后生成；不可变；序号不是本地墙钟；不是调用权 |
| Dispatch Claim | `dispatch_claim_id`、唯一 `start_permit_id`、winner executor instance、认领操作 ID、成功结果、协调顺序/时间 R | 失败认领的审计尝试 O（若保存） | 只把成功事实作为 Claim；系统原子创建；实例 ID 不得跨重启复用；不可释放/转授 |
| Invocation Gate | `invocation_gate_id`、唯一 `dispatch_claim_id`、holder instance、冻结请求摘要、`protocol_replay_mode`、0-RTT/防重放证据引用、成功结果、协调顺序/时间 R | 客户端/SDK 配置摘要、安全模式拒绝或降级原因 C | 只能由协调器为唯一 holder 原子创建；不普通日志；成功永久消费；不可回退 |
| Dispatch Invocation | `dispatch_invocation_id`、gate_id、调用实例、客户端/库版本与配置摘要、调用方法/端点、观察时间、结果分类 R | 开始/返回/错误细节、观察到的响应、丢失/不完整标记 C/O | 执行器只能观察后写入；Schema 约束不了是否真实调用；可能缺失，不能由缺失推断未调用 |
| Result / evidence | `evidence_id` 或结果事实 ID、类型、subject/operation、outcome（confirmed success/confirmed failure/unknown/reconciled）、observed_at、recorded_at、actor、method R | 响应/报告引用、协议重放标记、只读对账范围、费用待结算 O/C | 由执行器或独立验证流程生成；技术观察不等于内容/可靠副本；外部真实性不能由 Schema 证明 |
| Reconciliation | `reconciliation_id`、未知 subject、授权/范围、只读方法、开始/结束、发现与仍未知项、actor R | 服务端查询引用、费用/副作用对账差额 C/O | 受控对账器生成；权限仅限批准只读操作；不得携带写/回滚能力 |

**DERIVED：** 不应为 `Effective Authorization`、`Revision Status Projection`、当前余额、当前 Execution 状态单独建立可写权威 Schema；若保存缓存，必须标为投影并可由原始事实重算。
**DERIVED：** `protocol_replay_mode`、`dispatch_invocation_id`、scope ledger ID、usage event 等名称是分析建议。提案只规定语义，不规定这些名字或最终拆分。
**OPEN：** 精确 ID 正则、UUID 版本、版本号是整数还是有序字符串、时间精度、事件顺序是单调整数还是不透明位置、错误码枚举、失败 Claim 是否单独保存，都待 Schema 设计。

## 4. 三类约束分类

JSON Schema 负责单个 JSON 文档的形状；跨对象验证器负责“提供的快照中事实是否相容”；原子协调机制负责竞争条件下只产生一个合法结果并保持不可逆。三层不能互相代替。

### 4.1 A：JSON Schema 可独立验证

| 约束 | 依据/性质 | Schema 可做 | 不能推出 |
| --- | --- | --- | --- |
| 字段类型、必填、额外字段、数组成员类型 | PROPOSAL-EXPLICIT 字段语义，具体类型 DERIVED | 在 Draft 2020-12 中完整表达 | 真实主体、真实文件或真实调用存在 |
| ID 为字符串且符合建议前缀格式 | PROPOSAL-EXPLICIT为建议 ID；精确 pattern OPEN | 字符串格式和 pattern | ID 全局唯一、生成者可信或未曾使用 |
| `revision_state` 仅 draft/submitted；draft 与 submitted 使用不同分支 | PROPOSAL-EXPLICIT，§4.1 | const/oneOf 和条件字段 | Submitted 文件不会被覆盖；需存储不可变保证 |
| Decision 仅 approved/rejected；approved 必带授予范围/上限 | PROPOSAL-EXPLICIT，§5.1 | enum、if/then、required | 真是人作出、同请求无并发第二决定 |
| Revocation 引用 approval、原因/actor 结构完整 | PROPOSAL-EXPLICIT，§5.2 | 字段存在、格式、基本条件 | 原批准确实 approved、主体有权、原记录未被覆盖 |
| Attempt 引用 Permit/Claim/Gate 的字段形态；Gate 记录协议模式/证据引用 | PROPOSAL-EXPLICIT，§6.1–6.2 | 引用为 string/object、enum、条件必填 | 引用对象存在且唯一成功、执行前确实检查 |
| 时间、摘要、计数为 date-time/string/integer，非负且不超安全范围 | DERIVED，沿用现有 Schema 风格 | format、minimum、maximum、pattern | 时间顺序真实、摘要正确、实际费用不超上限 |
| 结果枚举含 confirmed success/failure/unknown；不可把 unknown 填成成功 | PROPOSAL-EXPLICIT，§6.2–6.3 | enum 和静态条件 | 记录者诚实、缺失日志不等于未知已消除 |
| 明文秘密不得出现在记录字段 | PROPOSAL-EXPLICIT，§11；检测能力有限 | 禁止某些字段名/固定格式只能降低误收 | 任意字符串中绝无秘密；需秘密扫描与写入隔离 |

### 4.2 B：必须由跨对象验证器检查

| 约束 | 依据/性质 | 必须读取的事实 | 验证器仍不能保证 |
| --- | --- | --- | --- |
| Revision 摘要与完整快照一致；前驱是同一计划先前版本 | PROPOSAL-EXPLICIT，§4.1、§8.1 | 快照、摘要算法版本、版本谱系 | 存储层不会随后覆盖原快照 |
| Request 绑定确切 revision/version/digest；批准范围是请求范围的合法授予 | PROPOSAL-EXPLICIT，§5.1 | Request、Submitted Revision、Decision | 展示 UI 与真实用户所见完全一致；认证 OD-18 |
| 同 Request 至多一个最终 Decision；已拒绝/已批准不能追加第二种决定 | PROPOSAL-EXPLICIT，§5.1 | 完整 decisions 或持久查询结果 | 并发提交时唯一性；那属于 C |
| Revocation 只追加到 approved Decision，不改变决定内容；阻断可并存 | PROPOSAL-EXPLICIT，§5.2–5.3 | Decision、Revocation、当前时间、绑定事实 | 撤销主体真实权限；顺序线性化 |
| 范围逐坐标比较结果为 equal/contains/partial_overlap/disjoint/unknown；unknown 阻断 | PROPOSAL-EXPLICIT，§5.1；算法 IMPLEMENTATION-DEPENDENT | 规范化坐标、版本、别名/证据、全部相关批准 | 外部世界别名和动态端点事实真实；协调器当前余额 |
| 每动作/预留只归一个范围账；交集不复制已有消耗/预留；累计上限和余额相符 | PROPOSAL-EXPLICIT，§5.1、§8.3 | 全部 grants、reservations、usage、ledger 归属 | 并发检查原子性；实际账单尚未到达 |
| Execution 绑定批准的 plan/scope，实际请求、端点、路径、凭据解析身份不超范围 | PROPOSAL-EXPLICIT，§8.2–8.3 | Execution、Permit、解析观察、批准和当前权利 | 运行时解析器诚实、TOCTOU 安全；物理系统状态 |
| 上传源 Manifest/Replica/文件大小与 SHA-256 在冻结和 Attempt 前仍匹配 | PROPOSAL-EXPLICIT，§4.4、§8.2 | Manifest、实际文件读取结果、冻结快照 | 验证后文件不再被改写；传输期一致性需运行时机制 |
| Permit/Claim/Gate 的引用、唯一成功记录、holder 实例和请求摘要相容；新 Attempt 不复用旧资格 | PROPOSAL-EXPLICIT，§6.1–6.2、§8.3–8.4 | 完整相关事件历史、恢复状态、evidence | 并发唯一 winner、不可删除/重置、调用前闸门真实执行 |
| Revocation 与 Permit 的已记录协调顺序不矛盾；Gate 不回退；已成功事实无释放事件 | PROPOSAL-EXPLICIT，§5.2、§8.3–8.4 | 协调顺序、事件历史 | 协调器生成顺序真实且不可篡改；线性化本身 |
| Attempt 边界：每次新应用层请求有新 Permit/Claim/Gate；普通传输重传不另建 | PROPOSAL-EXPLICIT，§6.2 | 请求日志、客户端调用清单、协议模式 | 网络库未报告的内部重试；真实服务器请求数 |
| 0-RTT 模式与所提交的防重放/幂等证据相容；未知模式不放行 | PROPOSAL-EXPLICIT，§6.2、§11 | Permit、Gate、配置/服务端证据 | 服务端真实保证、证据真实性、外部只处理一次 |
| Usage 仅按批准计量预留/核销，费用未知保持 pending；释放有证据 | PROPOSAL-EXPLICIT，§8.3、OD-17 | 用量事件、账单/对账引用、上限 | 原子不超额；账单最终真实；具体单位政策已批准 |
| 结果事实只能与所属 Gate/Attempt/Resource 关联；unknown 不升级为成功；Replica 不自动可靠备份 | PROPOSAL-EXPLICIT，§6.3、§10 | Gate、结果证据、现有 Manifest/Replica/Lifecycle 规则 | 外部物理效果、内容完整性、恢复能力已实际发生 |
| 拒绝/过期/失效/耗尽按关联事实计算，不能写成人工 Decision | PROPOSAL-EXPLICIT，§5.3、§7.2 | Decision、Revocation、时间、绑定、账本 | 时钟可信；当前读快照时无并发变化 |

跨对象验证器只能判断**调用方提供的完整快照**是否自洽。缺失上下文不等于条件成立；冲突历史不能挑选有利子集。若相关历史可能已被并发追加，验证结果只是某一版本视图，不能代替协调器决策。

### 4.3 C：必须依赖原子持久化协调或运行时强制

| 约束 | 为什么 Schema/B 不足 | 必须由未来机制保证 |
| --- | --- | --- |
| 已提交 Revision、决定、撤销、Claim、Gate 不可被覆盖、删除或回退 | 输入文档看不出此前版本；Validator 可读假快照 | 持久层的仅追加/条件写、访问控制和审计；恢复不得抹去成功事实 |
| 同一 Request 并发提交时只产生一条最终 Decision | 两个验证器可各自通过不同快照 | 唯一约束、条件更新或等效原子创建；重放返回原记录 |
| 同一审批请求/执行请求的幂等键同一意图只产生一个结果 | 普通先读后写存在竞态 | 持久幂等登记与原子返回原结果；同键异意图拒绝 |
| Revocation 与 Start Permit 有明确线性化先后 | Schema 不能把两个并发写入排序 | 同一协调边界；撤销先则不提交 Permit，Permit 先则已越过边界 |
| 同一 Permit 至多一个成功 Claim；Claim 不释放/转授 | 两个实例可同时看到“尚未 Claim” | 以 Permit 为唯一作用域的原子认领；成功永久消费；租约不回收 |
| 同一 Claim 至多一个成功 Gate；成功不可重置 | 多进程可同时写本地状态 | 以 Claim 为唯一作用域的原子闸门；只有 winner 成功；不可逆 |
| 没有成功 Gate 不得调用；Gate 成功后同一 Attempt 不得再调用 | 合法记录可伪造，缺失日志可有两种解释 | 受控执行器强制先做闸门；唯一 holder/实例身份；禁用隐式重试并把失败关闭 |
| 同范围账并发预留不超累计上限 | 两个验证器可都见余额充足 | 原子余额/预留与核销；失败/重试不自动返还；未知保留占用 |
| 重叠批准不产生复制余额，执行只记一次用量 | 快照验证不能阻止两个并发预留走不同批准 | 协调器先在唯一范围账原子预留；Permit/Usage 绑定同一预留 |
| 崩溃、旧执行者恢复、接管后不能二次消费 | 本地锁/租约无法约束暂停后恢复的外部调用 | 不可回收 Claim/Gate；权威结果查询；只有未 Claim 的 Permit 可接管 |
| 内部网络重试、自动重定向、SDK 重发不能绕过 Permit | 契约文本无法关闭库行为 | 运行时禁用或逐次拦截；无法审计则 Fail-Closed |
| 0-RTT 实际关闭或仅以获准模式发送 | Schema 只看到声称的模式 | 客户端/协议配置强制、服务器证据准入、运行时检测降级并停止 |
| Gate 后实际客户端调用至多一次 | 记录与 syscall 间无原子事务 | 单持有实例的一次受控调用、关闭重试；外部服务仍可能重复处理，保留未知 |

**DERIVED：** 即使未来协调器完整实现，也只能保证“至多一次受控客户端调用尝试”。网络可能在服务端接收或执行后丢失响应，TLS/QUIC 0-RTT 还可能使可重放数据被服务端重复处理，因此不能把客户端 Gate 宣称为服务端恰好一次。


## 5. 四个重点设计的反例与压力测试

### 5.1 范围比较与累计额度

提案的语义边界已经足以拒绝危险默认：相同、包含、部分重叠、不可比较都不能被当成新的独立额度。它没有定义通用集合代数或最终规范坐标编码；这是后续设计任务，不应发展成任意符号集合求解器。

建议采用有版本的有限坐标规范化和可审计关系证据。动作范围可以表达为若干规范化单元或受控规则；只有能证明关系时返回四种确定关系，其他一律 unknown。

| 反例 | 关系推导 | 额度与 Permit 后果 | 性质 |
| --- | --- | --- | --- |
| 旧 A/B/C，新 B/C/D | 交集 B/C，各有 A、D 差集，结果 partial_overlap | 新批准独立额度最多覆盖 D；B/C 延用旧范围账的已耗/预留；若所有者为 B/C 追加累计限额，须引用同一账 | PROPOSAL-EXPLICIT，§5.1；具体坐标编码 IMPLEMENTATION-DEPENDENT |
| 旧批准覆盖 A/B/C，新批准只覆盖 B/C | 新包络被旧包络 contains | B/C 不生成第二份独立额度；旧额度耗尽时只能在同一累计账追加上限 | PROPOSAL-EXPLICIT |
| 范围含 CDN、动态签名 URL、账户别名或未解析重定向目标 | 无法完整枚举实际目标或证明别名等价，结果 unknown | 不可认定 disjoint，不可创建新家族/独立额度/Permit；先解析、批准或缩小为确定集合 | PROPOSAL-EXPLICIT，§5.1、§9.40 |
| 同一动作同时满足批准 P1、P2 | 两批准范围有交集；动作只对应一个规范范围账和一次用量 | 两次批准可被引用，但只能有一个 governing reservation，已消耗/预留只计一次；另一次批准不能作为第二桶 | PROPOSAL-EXPLICIT，§5.1、§8.3；唯一归属算法 OPEN |
| 两个执行者同时尝试从余额 1 的同一范围账预留 | 两者本地/快照校验都可能看到余额 1 | 协调机制必须原子批准一个、拒绝另一个；验证器只能检查最终只有一个成功预留且余额非负 | C；原语 IMPLEMENTATION-DEPENDENT |

**DERIVED：** 当前提案足以作为安全验收语义，但不含下列可执行算法：坐标的 JSON 表示、哪些坐标可枚举为有限单元、区间/通配符如何相交、别名解析证据、交叉点见证、取整与货币单位、如何从重叠批准创建或复用范围账。正式实现前必须选定一个有限闭域，不能把无法求交的范围默认当不相交。
**OPEN：** 是否允许一个动作对应多个范围账引用、余额上限跨批准如何追加、范围关系重算后的历史账如何迁移，都需要数据模型决策。安全要求是“只能扣一次、上限只能由人工累计追加”，不是必须采用某种数据库表。

### 5.2 Permit、Claim 与 Invocation Gate

| # | 不变量 | Schema 可表达部分 A | 跨对象验证 B | 原子协调/运行时 C |
| ---: | --- | --- | --- | --- |
| 1 | Permit 与撤销有可核验先后 | Permit/Revocation 有 approval 引用、协调序号/版本字段 | 检查记录序号与关联审批相容、无矛盾历史 | 协调器为同一批准线性化提交；实际时间戳不能代替顺序 |
| 2 | 每 Permit 至多一个成功 Claim | Claim 必填唯一 Permit 引用、winner 实例、成功事实 | 在完整历史中查同 Permit 的成功 Claim 数量 | 以 Permit 为唯一作用域的原子认领防并发第二 winner |
| 3 | Claim 成功不可释放、重置、转授 | Schema 不提供成功 Claim 的 release/transfer 状态分支 | 检查不存在 reset/release/第二 holder，历史不矛盾 | 仅追加事实和持久唯一约束；访问控制阻止更新/删除；租约不回收 |
| 4 | 每 Claim 至多一个成功 Gate | Gate 必填唯一 Claim 引用、holder、成功事实 | 完整历史中检查每 Claim Gate 数量 | 以 Claim 为唯一作用域的原子闸门 |
| 5 | Gate 成功前不得调用 | Dispatch Invocation 引用 Gate；缺 Gate 的调用记录结构非法或业务失败 | 检查被观察调用均有成功 Gate、holder 与原请求一致 | 执行器必须把外部接口封装在“先成功闸门”的唯一路径；Schema 不阻止绕过封装 |
| 6 | Gate 成功后同一 Attempt 不再调用 | 结果/观察只追加；不得出现重置分支 | 检查多次调用观察、重复 Attempt 资格或 Gate 重用 | Gate 不可逆且客户端只允许一次接口调用；内部重试关闭 |
| 7 | Gate 后崩溃即使证明未调用也不得复用 | Attempt/Permit/Claim/Gate 引用历史可见 | 验证器可标出“新调用仍引用已成功旧 Gate”并拒绝 | 协调器永不把 Gate 置回未消费；恢复只能创建新 Attempt/三层资格 |
| 8 | 无法确认结果保持 unknown，不自动重试 | unknown 是合法结果枚举；字段不能同时声称确定成功 | 检查 unknown 未被后续无新 Attempt 的确定的记录覆盖 | 执行器/恢复流程禁止自动重发；只读对账不授予写权限 |

**DERIVED：** `INVOCATION_STARTED` 成功与真正的 syscall 无法组成一个对外部网络可见的分布式事务。记录先提交、进程在 syscall 前崩溃会保守地消耗资格；syscall 已执行而观察/响应丢失则必须保留 unknown。这不是 Schema 可修复的缺陷，而是安全契约选择“宁可停止，不重复调用”的结果。
**IMPLEMENTATION-DEPENDENT：** 协调器可选择唯一约束、条件更新、事务账或受控串行化；执行器须选择能关闭或审计重试/重定向/0-RTT 的客户端。选型不能用“有日志”“有锁”代替上述不变量。

### 5.3 Revision、Approval 与 Revocation 绕过检查

| 绕过路径 | 现有契约如何阻断 | 需要的基础保证 | 结论 |
| --- | --- | --- | --- |
| 修改已 Submitted Revision 的路径、额度或摘要，再继续使用旧批准 | Approval 绑定 plan version/digest；变化应 invalidated | Revision 持久不可覆盖；摘要正确重算；旧快照可审计 | B + C；只校验当前对象不足 |
| 对同一 Request 并发点击批准/拒绝，或重放批准 | Request 至多一个最终 Decision，同决定重放返回原 approval | 原子唯一最终决定；approved 额度只归唯一 approval_id | C 为主，B 验历史，A 验枚举/字段 |
| 给已批准 Request 追加 rejected 或 revoked 覆盖原决定 | Revocation 是独立追加事件；Decision 不变 | 存储层禁止更新决定；撤销主体经认证 | B + C；OD-18 仍 OPEN |
| 修改已批准范围或在兼容旧额度时重新计算摘要 | 批准快照冻结；scope relation/ledger 重新核验；新额度要新人工决定 | 快照不可变、比较器版本化、范围账累计 | B + C |
| 用新 Request ID/幂等键申请同范围额度 | 规范比较为 equal；沿用同范围账，不创建第二独立额度 | 关系求值和对范围账原子预留 | B + C；不能只按 ID/摘要分组 |
| 撤销与 Permit 并发，执行器用旧检查结果发送 | 提交 Permit 必须与撤销线性化；撤销先行拒绝 | 同一协调边界和持久顺序；实际调用以 Permit 为前提 | C 为主，B 验记录 |
| Claim/Gate 后租约过期，新实例恢复使用 | Claim/Gate 成功永久消费，不因租约/死亡释放；新 Attempt 才可继续 | 不可回收协调事实与执行器单次调用封装 | C |
| 旧执行者暂停后恢复，与新执行者同时调用 | 成功 Claim 只指定一个 holder；只有 holder 可再 Gate；Gate 也只成功一次 | 实例不可复用身份、原子 Claim/Gate、无租约转授 | C |
| 通过内部重试、每跳重定向或 0-RTT 重放绕过次数 | 新应用层请求需新三层资格；0-RTT 证据不足拒绝 | 运行时控制客户端；服务端防重放/幂等是外部保证 | 规则 B，强制 C，证据真实性 IMPLEMENTATION-DEPENDENT |

**DERIVED：** 批准的真实性不只是关系验证。`decided_by`、`approval` 或签名样式字段本身不能证明“所有者本人针对该摘要作出了决定”；可信渠道、主体目录和认证强度仍是 OD-18。OD-21 的凭据稳定身份也未批准，不能由 Schema 默认补值。

### 5.4 失败恢复与未知结果

| 恢复点 | 可证明/可安全执行的动作 | 必须停止的情况 | 主要保证层 |
| --- | --- | --- | --- |
| Permit 已提交，尚无 Claim | 原执行者或新执行者原子竞争唯一 Claim；只有 winner 后续可申请 Gate | 无法查询权威 Claim、无法证明尚未 Claim、不能阻止无 Claim 调用 | C；B 记录恢复证据 |
| Claim 成功，尚无 Gate | 仅仍受控的原 winner 实例，在证明尚未开始调用后可提交一次 Gate | 重启后新实例、失联旧实例、调用或闸门结果不能确认 | C；A/B 表达 holder、Gate 与恢复事实 |
| Gate 成功，接口调用前崩溃 | 若强证据证明未调用，可记录无外部副作用并关闭本 Attempt；仍不可复用旧资格 | 无强证据则 unknown；希望继续只能新 Attempt 新 Permit/Claim/Gate | C；B 防止复用旧资格 |
| 调用可能发生但响应丢失 | 保持 unknown；获准只读对账后可缩减未知或确认失败 | 自动重发、自动跟随跳转、自动 1-RTT 重试、写回对账 | C + 外部证据；B 验归属 |
| Claim 回执丢失 | 查询权威 Claim；证明自己是唯一 holder 才可继续申请 Gate | 把本地未知当成功；另开 Permit 重放同一 Attempt | C；B 检查唯一历史 |
| Gate 回执丢失 | 查询权威 Gate；确认自己成功持有且能证明尚未调用才可按原 Gate 调用一次 | 重试 Gate 生成第二份；另一实例冒用 holder；无法排除已调用 | C |
| 旧执行者恢复，新执行者尝试接管 | 仅 Permit 无 Claim 时两者原子竞争；已有 Claim 则新实例失败 | 已 Claim/Gate 后转授；旧缓存导致旧实例直接调用 | C；B 验 winner 与历史 |
| TLS/QUIC 0-RTT 配置无法确认 | 在 Gate 前禁用/Fail-Closed；不发送 | Gate 后观察到降级、重放或冲突时自行重试；不能保持 unknown | 运行时 C；协议/服务端保证外部且 IMPLEMENTATION-DEPENDENT |

**PROPOSAL-EXPLICIT：** 本表没有“提高恢复率”的例外。只有尚无 Claim 的 Permit 可重新竞争；Claim 或 Gate 已成功就永久消费，证明未调用只能帮助准确记账，不能让旧资格复活。

## 6. 现有仓库架构复用情况

| 资产 | 实际证据 | 可复用部分 | 尚不存在或需扩展 |
| --- | --- | --- | --- |
| Draft 2020-12 Schema 套件 | `schemas/README.md`；各 `schemas/draft/*.schema.json` 以 `$id: urn:pai:schema:draft:<type>:<version>`、`schema_version` 和 `additionalProperties:false` 管理版本 | 版本化文档、oneOf 子型、静态 if/then、ID/time/digest 格式、正反样本方式 | 10 类中没有 AcquisitionPlan、Request/Decision/Revocation、Permit/Claim/Gate、Scope Ledger、Usage；不要升级或重写现有 Schema 来硬塞这些对象 |
| Schema 引擎 | `tools/validate_record.py:_schema_check`（141–192）调用 PowerShell helper；helper 强制 Draft202012、format 校验并返回结构化 issue | 单记录检查和基础设施失败区分可复用 | 它只验证传入 JSON 结构；不会验证摘要真值、审批真实、唯一事件、并发或外部副作用 |
| 类型映射与自动识别 | `SCHEMA_BY_TYPE`（27–38）只有 10 类；`detect_record_type`（106–138）依据字段形状和 event 前缀推断 | 可由显式 `record_type` 或未来稳定 envelope/discriminator 调度新记录 | 当前启发式不适合多个都有 `approval_id/status/attempt_id` 的新对象；新增若依赖字段碰撞推断会误识别，建议新契约显式类型 |
| 统一调度 | `validate_record`（485–527）先 Schema，后 `_preflight_context`，再 `_business_issues`；Schema 失败不调业务 | 先结构后业务、结构化 stage/code/location、不伪造 context | `SCHEMA_BY_TYPE`、preflight、business 分派均是硬编码，需新增注册；不能把新记录 Schema 通过当完整验证 |
| 上下文预检 | `_preflight_context`（305–381）；`_check_mapping_records`（213–244）；`_check_list_records`（246–277） | 全量快照、成员结构 Schema、mapping key/record ID 一致、重复主键定位 | 当前仅覆盖 evaluation/comparison/replica/lifecycle 的固定上下文。新对象需各自声明所需快照及关系，不能无条件递归调用 `validate_record` 造成循环/重复业务检查 |
| List 主键唯一性 | `_check_list_records` 以 Schema 合法记录的 ID 建首见表；测试 `test_context_identity.py` | 可在一次快照内发现两个成功 Permit/Claim/Gate 等重复，报告第二次索引 | 快照内唯一不是并发唯一保证；成功 Claim/Gate 的强制唯一仍由 C 层。未来事件还应检查单调序号、同作用域唯一、不可复位 |
| 业务规则入口 | `_business_issues`（384–482）按类型调用现有函数；`unverified` 标无注册验证/无持久注册表 | 添加 acquisition 独立函数并复用 `run` 和 issue 定位 | 当前没有 Acquisition 业务函数、范围比较器、账本合计、事件序列或恢复规则 |
| `valid/complete` 语义 | `validate_record` 521–522：`valid` 只表示已执行检查无错，`complete` 要求 valid、无 unverified 且非 context error | 下游用 `valid and complete and business_status=="passed"` 作快照验证门槛 | 即使 complete 也只表示当前输入范围的检查完成；不表示存在数据库、已验证真实批准人或外部操作。新对象不能把无验证器/缺协调上下文简单标为 complete |
| JCS/摘要 | `archive_rules.py:jcs_canonicalize`（81–114）、`manifest_digest_input`（117–120）、`validate_manifest`（242–304） | RFC 8785 子集、安全整数、排除自身、SHA-256 重算可作实现参考 | 当前 JCS 是有意受限的 Manifest 子集并拒绝浮点。Acquisition 快照若含新数值/省略字段需单独版本化 profile、域分离与测试，不能直接宣称现有函数可验证任意提案快照 |
| Path/文件规则 | `validate_manifest_path`（172+）、`validate_materialization_paths`（221+） | 上传源 Manifest 路径规范、Windows 安全/别名检查可复用 | 提交时与运行时实际解析路径、Junction/Reparse、TOCTOU、目录能力需执行器证据和 OS 机制；验证静态路径不等于系统调用安全 |
| 现有业务规则 | Manifest/Replica/Lifecycle/Evidence/Evaluation/Comparison/Substitution 函数 | 分层验证、状态历史投影、证据归属、unknown 不升级、严格整数等模式可复用 | Lifecycle Approval 是 D5 删除流程，不是 D8 获取批准；Operational Evidence 当前类型表有限；不能复用它们冒充 Acquisition Decision/Invocation Gate |
| 测试组织 | `tests/run_all.py`：Schema cases 由 PowerShell 批跑，unittest 自动发现；`test_validation_entry.py`、`test_context_*.py` | 正反样本、Mock 不调用业务、无异常逃逸、合法历史回归、结果 JSON 可序列化 | 尚无新对象 Schema cases、范围反例、并发模型测试、崩溃点注入、协调器唯一性/线性化测试 |
| 持久化与协调 | 仓库是文档、Schema、纯验证库和测试；`validate_record.py` 明言不发明 registry、persistent state 或 physical evidence | 可作为写前验证/查询投影检查组件 | 没有追加日志、事务/CAS/唯一约束、锁、租约、事件顺序、幂等账、范围余额、恢复器或执行器；这是新系统能力，不能由测试通过推导 |

**DERIVED：** 现有统一入口最适合继续承担“给定当前快照，验证记录形状与关系一致性”。新的协调器在提交关键事件前可以调用它作本地检查，但最终成功必须以协调器的原子结果为准，不能把验证器返回值直接当写入许可。


## 7. 尚未解决的问题及严重程度

没有发现第五轮提案内部的直接安全矛盾：Permit、Claim、Gate、范围账与 0-RTT 的文字规则可以组成一致的安全模型。存在的是**从安全语义到可执行数据/协调规范之间的欠定义**，以及现有仓库不具备生产能力。

| ID | 问题 | 严重程度 | 证据与影响 | 性质 |
| --- | --- | --- | --- | --- |
| G-01 | 没有持久化协调器、不可变存储或事件顺序实现 | Critical（生产启用阻断） | `validate_record.py` 是纯输入验证；它不能创建唯一 Decision、线性化 Revoke/Permit 或阻止 Claim/Gate 重用。没有这一层，C 类约束全部无保证 | DERIVED；实现阶段 |
| G-02 | 范围的“可计算坐标模型”未冻结 | High | 提案列出坐标与五种关系，但未定义坐标 JSON 模型、有限单元/区间、通配规则、别名解析证据、交集/差集见证和版本迁移。算法若默认未知为 disjoint 会复制额度 | OPEN / IMPLEMENTATION-DEPENDENT |
| G-03 | Scope Ledger 与重叠批准的唯一归属算法未冻结 | High | “每动作只记一账、重叠不复制”是明确不变量，但没有定义范围账的键、如何从 partial overlap 得出账单元、谁选择 governing approval、累计追加批准如何关联旧用量 | OPEN |
| G-04 | 人工批准渠道、认证强度和稳定身份未决定 | Critical（正式人工批准阻断） | OD-18 未关闭；`decided_by` 只是声明。验证器无法认证 UI、硬件密钥、账号或防执行器自批。OD-21 凭据账户身份也未定 | OPEN |
| G-05 | 0-RTT 防重放/幂等证据的可接受标准未决定 | High | 提案要求服务端保证或等效业务幂等证据，但未定义证据格式、可信提供方、验证时点、重放窗口/票据绑定和降级检测。记录中的证据字符串不能证明真实服务端行为 | OPEN + IMPLEMENTATION-DEPENDENT |
| G-06 | 调用观察与真实 syscall 之间存在不可消除空档 | High（运行风险，不可由 Schema 修复） | 即使 Gate 已提交，进程也可能在调用前崩溃；即使客户端返回错误，请求也可能已被服务端处理。只能保证至多一次受控客户端调用，并保留 unknown | DERIVED / IMPLEMENTATION-DEPENDENT |
| G-07 | 用量单位、费用、释放/返还规则未全部裁定 | High | OD-17 仍 OPEN；D8 付费/账户还需独立治理。没有这些规则可以建字段，但不能确定余额、预留和 Permit 是否足额 | OPEN |
| G-08 | 若干记录边界未定：失败 Claim 是否留档、事件单列还是数组、成功记录是否只追加、顺序 token 形状、错误码 | Medium | 不影响不变量，但影响 Schema 粒度、索引、恢复查询和兼容性；若把成功 Claim/Gate 只放在可覆盖数组中会削弱审计 | IMPLEMENTATION-DEPENDENT |
| G-09 | 现有 Operational Evidence 不能直接承载全部 Acquisition 证据 | Medium | `archive_rules.py:EVIDENCE_TYPE_RULES`（384–395）和 `validate_evidence_record`（413–450）只支持当前有限类型。新协议握手、0-RTT 证据、网关响应、对账结果需新类型或 Acquisition 专用 Schema，不能静默塞进旧枚举 | DERIVED |
| G-10 | 全量快照验证会随历史增大，但持久查询/一致性策略未设计 | Medium | 当前上下文是全量成员检查；未来 Decision/Usage/Attempt 历史很大时，需要增量索引、Merkle/摘要或稳定快照查询。不能为性能只检查引用闭包而悄悄改变现有全量契约 | DERIVED / IMPLEMENTATION-DEPENDENT |

**阶段判断：** G-01、G-04 阻止生产启用，不妨碍先设计纯记录 Schema；G-02、G-03、G-05、G-07 会直接改变字段或验证语义，必须先于相关 Schema 冻结。G-06 不是应被“解决掉”的缺陷，而是必须公开保留的失败语义。

## 8. 建议的 Schema 设计顺序

不建议先写一个覆盖全部 Execution 的巨型 Schema。应按不可变事实边界拆成较少、目的单一、可独立索引的记录；是否每个概念单列文件仍未定。

| 顺序 | 设计对象 | 先决条件 | 主要验证/协调分层 |
| ---: | --- | --- | --- |
| 0 | 通用记录 envelope、ID/版本策略、精确时间/序号/摘要/货币类型、错误位置约定 | OD-09；确定是否显式 discriminator；不重用已有 ID 前缀冲突 | A 基础；为 B/C 提供稳定引用 |
| 1 | Draft/Submitted Revision、Approval Request、Approval Decision、Revocation Event | OD-01–03、12 对范围外形；OD-05、10、11、18 对审批；冻结 snapshot digest profile | A 严格静态形状；B 版本/摘要/唯一关系；C 不可变与并发唯一决定 |
| 2 | 规范化 Scope Vector、Scope Relation Evidence、Scope Ledger、Granted/Reservation/Usage 事件 | 先完成 G-02/G-03 模型；OD-04、10、13、17 | A 类型/enum/精确数值；B 关系见证与账本合计；C 重叠不复制与并发余额 |
| 3 | Execution、Transfer Unit、Attempt、冻结请求意图、Start Permit | OD-06–08、14、17、19–22 中执行相关项；定义协调顺序 | A 引用/模式/限额；B scope、路径、源冻结、预留关系；C 撤销线性化与槽位认领 |
| 4 | Dispatch Claim、Invocation Gate、Dispatch Invocation、结果事实 | 确定 holder instance 语义、成功记录只追加、失败观察方式、0-RTT 模式 enum | A 单次成功结构与 static condition；B history 唯一/引用一致；C 原子唯一 winner、不可逆、运行时调用前闸门 |
| 5 | Acquisition Result/Evidence、Reconciliation、费用待结算与恢复投影 | OD-15、23，G-05/G-07；确定是否扩展 Operational Evidence 或新增专用类型 | A 类型/outcome/证据引用；B 物理证据归属和分层；外部真实性与未知由运行流程保留 |

建议先实现纯 Schema 与验证器，再实现协调接口，但协调接口的原子语义必须先写入设计，否则 Schema 会遗漏不可由验证补足的键/序号/阶段字段。协调操作至少应有一份与 Schema 对齐的设计表：操作名、输入、前置状态、唯一作用域、返回已有/冲突、崩溃后查询、禁止的状态回退。实际数据库和 API 不在本轮决定。

## 9. 进入正式 Schema 编写前必须解决的决策

不是 23 个 OD 都必须阻止第一步，但下表所列决定会改变字段、枚举或验证条件，不能留给实现者暗定。

| Schema 范围 | 必须先有所有者决定 | 原因 |
| --- | --- | --- |
| 初始 Revision/target | OD-01 多 Resource、OD-02 多来源、OD-03 多目标、OD-12 批处理、OD-16 provisional candidate | 决定数组基数、目标引用、是否允许复合目标与候选字段；当前推荐尚非政策 |
| 提交与摘要 | OD-09 规范化/摘要实现；必要的 snapshot 名称与版本 | 决定 canonical input、排除字段、摘要对象和不可变版本兼容；现有 Manifest JCS 不是自动可用的 Acquisition profile |
| Approval Request/Decision | OD-05 D8 有效期、OD-10 再申请与累计增量、OD-11 确认方式、OD-13 费用、OD-14 登录/凭据范围、OD-18 可信批准渠道 | 决定哪些字段必填、人工真实性证据、可批准的累计上限及是否有可信批准工作流 |
| Scope Ledger | OD-04 单次/多次执行、OD-10 重叠/追加、OD-13 免费/未知费用、OD-17 计量与原子预留/释放、OD-21 账户/权限身份 | 决定范围坐标的稳定标识、额度单位和账本归属；仅比较字符串不能安全累计 |
| Execution 与 Permit | OD-06 撤销效果、OD-07 恢复、OD-08 持久化、OD-14/21 凭据、OD-17 额度、OD-19 覆盖、OD-20 本地源、OD-22 路径/临时目录 | 决定 Execution 是否可以安全开始、恢复可否继续、覆盖/源/目录能力字段和谁生成原子顺序 |
| Claim/Gate/Invocation | OD-06/07/08/17，以及 0-RTT 证据标准（OD-17 相关安全契约尚非批准政策） | 决定成功事件粒度、是否保存失败尝试、holder 实例和证据 enum；仍不选择具体数据库/网络库 |
| Results/Evidence | OD-15 上传成功验证、OD-23 分层事实，G-09 的新证据边界 | 决定哪些结果进入现有 Operational Evidence，哪些是 Acquisition 专用事实；不能把公开回执 schema 当可靠副本 |

**OPEN 的非 OD 设计选择：** 记录应拆成多少份 Schema、字段命名、enum 代号、事件顺序表示、是否保存失败 Claim、错误码层级、整数/十进制字符串的适用字段、ID 前缀是否用 UUIDv7。它们应写入 Schema 设计说明并评审，但不需要伪装成 D1–D12 新政策。

## 10. 明确的阶段结论

**PROPOSAL-EXPLICIT + DERIVED：** 第五轮提案已把最高风险的安全边界定义得较清楚：不可变 Revision、唯一人工决定、撤销/Permit 排序、执行槽/范围账、Claim/Gate 不可回收、每次应用层请求重新取得资格，以及 0-RTT 不承诺服务端一次处理。作为后续设计输入，它没有发现必须推翻模型的结构性矛盾。

**DERIVED：** 提案本身不等于机器可执行合约。Schema 能可靠表达静态形状、枚举、引用形态与部分条件；跨对象验证器能检查摘要、绑定、范围关系、账本合计和历史相容；只有未来原子持久化协调器和受控执行器才能保证并发唯一、顺序、不可逆、调用前闸门与实际库行为。任何把第三层写成“验证器测试通过”的说法都不成立。

**建议：有条件进入正式 Schema 设计阶段，不建议现在冻结整套 Schema 或开始生产实现。**

- 可先设计通用 envelope、Submitted Revision、Approval Request/Decision/Revocation 等纯记录，但须关闭直接决定其字段的 OD 与认证边界。
- Scope Ledger、累计重叠和 Execution/Permit/Claim/Gate 的正式 Schema 应在 G-02、G-03、G-04、G-05、G-07 有明确设计决定后再冻结。
- 在任何执行器实现前，必须另行完成原子协调机制选型与故障测试；那属于后续实现阶段，不在本次文档任务中。
- 现有 10 份 Schema、统一验证入口、上下文预检和 316 项检查可作为工程基础复用，但不能被表述为已经实现 AcquisitionPlan。

本轮只新增本分析文档，没有修改第五轮提案、正式 Schema、验证器、测试、政策或真实存储。
