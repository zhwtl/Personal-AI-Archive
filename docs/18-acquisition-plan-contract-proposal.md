# Personal AI Archive：AcquisitionPlan 与人工批准记录契约提案

> **STATUS: PROPOSAL — NOT APPROVED**
>
> 本文件只是阶段 2.1.2 设计评审材料，不是正式 Schema、生效政策或已实现能力。字段、状态、ID 和推荐均须所有者批准后才能实现；不得据此联网、下载/上传、创建目录或进行真实馆藏操作。

## 1. 目标与非目标

目标是设计资源文件下载/上传的计划、人工批准与实际执行记录，使授权绑定确切计划版本、资源、来源、操作、目标、范围和限额，并可检测修改、过期、撤销、重放、部分失败和恢复。非目标：不实现执行器、数据库、持久化、签名或真实传输；不修改 D1–D12、现有 Schema/验证器；不把 D5 授权天数移作 D8 默认期限。

## 2. 现有架构调查

| 能力 | 分类 | 实际边界 |
| --- | --- | --- |
| Resource 身份、类型、来源、分组件许可、收藏等级 | 已实现参考 Schema/规则 | `resource.schema.json`；来源 `sources[]`、许可 `rights.components[]`；它描述资源，不是一次操作 |
| Manifest 文件清单、路径/大小/哈希、RFC8785 自摘要 | 已实现参考实现 | `manifest.schema.json`、`archive_rules.py`；获取并校验后封存；当前无真实馆藏 |
| Replica/Location/StoreInstance | 已定义并有参考规则 | 副本指向清单/位置/实例；无真实对象库 |
| Lifecycle Approval | 已定义 | 仅用于预删除/结束正式收藏的两阶段人工审批，不是获取授权 |
| Operational Evidence | 已定义 | 删除授权 `removal_authorization` 等有限类型，不是 D8 传输批准 |
| 统一验证入口 | 已实现参考 | `validate_record.py` 支持 10 种现有类型，无 acquisition/approval/execution |
| 获取流程 | 已定义未实现 | `docs/08:7–11` 已要求事先批准、AcquisitionPlan、staging/quarantine/校验/提升；无对应 Schema/验证器/执行器 |
| AcquisitionPlan、Approval、Execution | 尚未定义 | 本提案首次设计；没有已生效审批或实际执行 |

**为什么不能把下载直接挂在 Resource 上**：Resource 是长期资源/版本身份；同一资源可有多个来源、目标、时间和重试，也可能尚未正式登记。一次获取还含操作方向、时点、大小、费用、凭证与限额，这些不是 Resource 属性。因此以引用关联 Resource，新增计划、人工决定和执行记录，不改 Resource 身份。

## 3. 核心对象及关系

~~~mermaid
flowchart LR
    C[Candidate / Resource] --> P[AcquisitionPlan Revision]
    P --> A[Human Approval Decision]
    A -->|digest + explicit scope| E[Execution Record]
    E --> S[staging / transfer / errors]
    S --> V[verification]
    V --> M[Manifest] --> R[Resource / Replica registration]
    E -. no implicit permission .-> X[Delete / overwrite / expand scope]
~~~

| 对象 | 职责 | 不等于 |
| --- | --- | --- |
| AcquisitionPlan Revision | 申请下载/上传什么、来源、目标、大小、费用、期限与边界 | 不是 Resource、批准或已执行事实 |
| Approval Decision | 明确人类对确切计划版本/摘要和范围的批准、拒绝、撤销 | 不是程序状态或 Lifecycle Event |
| Execution Record | 某批准下实际尝试、传输、错误、部分结果和证据 | 不是授权，不产生或扩大批准 |
| Manifest | 实际取得并校验后的精确文件集合 | 计划 `expected_artifacts` 只是预测 |
| Resource/Replica | 获取后登记的资源身份、实际副本 | 临时文件/上传回执不自动成为有效馆藏副本 |

建议 ID（仅提案）：`pai:acq:<uuidv7>`、`pai:appr:<uuidv7>`、`pai:exec:<uuidv7>`；未登记候选使用计划内 `candidate_ref`，不得伪造正式 resource_id。

## 4. AcquisitionPlan 字段提案

| 分组 | 字段及语义 |
| --- | --- |
| 身份版本 | `acquisition_plan_id` 逻辑身份；`schema_version` 未来版本；`plan_version` 不可变修订；`created_at/created_by`；`description/purpose`；可选 `supersedes_plan_version`。自动生成计划不等于批准 |
| 目标 | `target.kind=registered_resource/provisional_candidate`；已登记用 `resource_id`，未登记用 `candidate_ref` 及候选名称/声明类型/作者线索；`resource_version` 确切 commit/tag/DOI 或声明版本；`resource_category`；`expected_content` 权重/配置/分词器/许可证/报告/源码角色 |
| 来源 | `source_binding_id`；`locator` 为确切 HTTPS/仓库+commit/附件/DOI；`source_type` official_repository/official_release/owner_authorized_mirror/verified_third_party_mirror/other；`trust_assessment`、核验证据；登录/受限/令牌需求；许可证快照（组件、状态、限制、条款 URL） |
| 操作 | `operation.type` 严格枚举 `download` 或 `upload`，不使用含糊 transfer；`operation_scope` 仅该方向、不含删除/备份/迁移/扩额；`expected_artifacts[]` 每项有 artifact_key、角色、上游标识/相对名、已知大小/摘要、必需/可选；`expected_size_bytes/file_count`；`overwrite_policy` |
| 路径 | 下载：授权项目根内 `location_id/store_instance_id` + 明确暂存目标/相对路径；上传：已有冻结 Manifest/Replica 或明确本地源文件 + 远端账户/服务绑定、容器/路径、协议。不得从目录推导父/邻目录 |
| 网络代码 | `network_requirements`：允许端点/域名/协议、人工登录或 `secret_ref` 引用、是否需运行来源代码/系统修改；凭据值不入计划；执行器不得访问清单外端点 |
| 费用额度 | `cost.applicable` true/false；false 仍记录免费依据并须本次批准；服务、用途、预计费用、调用量、期限；ISO4217+整数最小货币单位/精确十进制，不用二进制浮点；`estimated_amount/requested_cap`；`max_calls/max_bytes/max_files/valid_until`；费用未知不能当零 |

计划创建不要求候选已正式登记 Resource；已登记引用必须存在。下载后取得并校验才创建正式 Resource/Manifest；是否允许先建“待验证 Resource”为 OD-16。远程目录/分片集合未解析时标 `unresolved`，解析成确切清单后须修订并重审，不能用“仓库全部文件”模糊批准。

**下载与上传严格分开**：download 冻结远程源/修订/工件与本地目标；upload 冻结本地已存在源与确切远端目标，不因已有副本或同源旧批准而免审。上传成功只证明传输，不自动令远端 Replica active 或可靠备份。

## 5. Approval Record 字段提案

| 字段 | 语义 |
| --- | --- |
| `approval_id` | 独立不可变决定 ID |
| `acquisition_plan_id / plan_version / plan_snapshot_digest` | 绑定确切计划修订与规范化摘要（建议 RFC8785+SHA-256，待批） |
| `decision` | 人工 `approved/rejected/revoked` 决定；pending/expired 是请求或时间投影，不是伪造的人工决定 |
| `decided_by / decided_at` | 人类档案所有者本人或明确授权身份与决定时间；程序只登记收到决定，不能填自己为批准人；无具体时刻不补造 |
| `decision_reason / rejection_reason / revocation_reason` | 理由及证据引用；拒绝/撤销须原因 |
| `approval_scope` | 批准边界快照，见下；不适用字段用 `{applicable:false, reason:…}`，不用 `*` 或空白代表任意 |
| `expiration / max_executions` | 明确有效期与执行次数；未定参数不得暗定天数；建议先单次执行，待 OPEN 批准 |

`approval_scope` 必须明确：

- 确切计划版本、摘要、Resource/provisional candidate 与版本。
- 确切来源定位器/修订、可信度/许可证快照、访问方式；不批准“任意官方镜像”。
- 严格 operation `download` 或 `upload`、工件 ID、本地/远端路径、文件数/字节硬上限。
- 确切目标/源位置/账户/服务绑定；覆盖默认禁止；若允许覆盖列确切路径/对象版本，不扩展目录或通配。
- 费用是否适用、服务、币种、费用上限、调用/流量上限、使用期限；免费也须本次批准。
- 人工登录/受限访问范围、允许凭证引用、最小权限、可撤销方式。
- 明确不包含删除源、清理临时文件、自动扩额、切未批镜像、改账户/支付、备份等其他动作。

批准只对明确范围有效；Codex 转述、程序记录、旧批准或“长期信任同一来源”均不能代替用户本次决定。D5 允许同一所有者审批不意味着必须引入第二自然人。

批准、拒绝、撤销及失效都作为追加决定/事件保存；新撤销不得覆盖原 approved 决定或篡改其 scope，只能令该批准对未来动作失效。

## 6. Execution Record 字段提案

建议每个批准下的独立执行创建一个 Execution Record；恢复尝试作为其 append-only `attempts[]`（次数/机制 OPEN）。

| 字段 | 语义 |
| --- | --- |
| `execution_id` | 独立 ID；请求幂等键防重复启动 |
| `plan_id/version/digest + approval_id` | 启动时核验的绑定；不一致不得运行 |
| `executor` | 执行器类型/版本/受控环境身份、启动主体；不能自称批准人 |
| `status / started_at / ended_at / checkpoint` | 实际执行状态、时序、心跳/检查点 |
| `authorization_checks[]` | 启动、恢复、继续新传输单元时对时间、撤销、digest、范围、额度检查 |
| `resolved_source/destination` | 实际端点/修订/路径；超出批准停止，不自动切镜像 |
| `artifacts[]` | 每个工件 expected/actual 大小/摘要/结果、暂存/远端对象 ID；额外工件是范围错误 |
| `actual_counts` | 实际文件、字节、调用、费用、覆盖动作；由批准额度封顶 |
| `attempts[]` | 每次连接/重试起止、错误码、结果；重试不突破调用/流量/费用 |
| `verification_refs / produced_manifest_ids / produced_replica_ids` | 下载校验、清单封存、提升副本；上传远端验证状态 |
| `staging_and_quarantine_refs / errors / side_effects_observed` | 未完成碎片、隔离、部分成功、实际不可逆副作用与需对账项 |

执行器只能报告实际观察；不能改 Plan/Approval、把失败改成功、补写批准或把上传回执升级为可靠副本。

## 7. 三套状态机

### 7.1 AcquisitionPlan

建议将**持久计划修订**与**查询投影**分开，避免一个 `status` 同时假冒批准和执行事实：

- 不可变修订仅 `draft → submitted → closed`，另有 `cancelled`；已提交内容修改必须生成新 `plan_version`。
- API 可派生 `effective_status`：`draft、pending_approval、approved、executing、succeeded、partially_succeeded、failed、cancelled、expired`。它只是审批/执行记录投影，执行器不得以此字段代替验证。

~~~mermaid
stateDiagram-v2
    [*] --> draft
    draft --> pending_approval: submit version
    pending_approval --> approved: valid human approval
    pending_approval --> draft: rejected / returned for revision
    approved --> executing: execution starts
    approved --> expired: time passes
    executing --> succeeded: verified complete
    executing --> partially_succeeded: some actual results
    executing --> failed: no usable result / error
    draft --> cancelled
    pending_approval --> cancelled
    approved --> cancelled
    executing --> interrupted
    interrupted --> executing: same approval revalidated
~~~

`interrupted` 可作为执行状态；若派生 Plan effective_status 需要单列 `interrupted` 或保留 approved/executing 并显示执行中断，OPEN。成功/部分/失败是对计划全部实际尝试的聚合，不抹历史。

### 7.2 Approval

~~~mermaid
stateDiagram-v2
    [*] --> pending: approval request recorded
    pending --> approved: human approves exact snapshot/scope
    pending --> rejected: human rejects
    pending --> expired: validity passes before decision
    approved --> revoked: human revokes
    approved --> expired: time passes
    approved --> invalidated: plan/source/scope mismatch
    rejected --> [*]
    revoked --> [*]
    expired --> [*]
    invalidated --> [*]
~~~

- 只有明确人类决定能从 pending 进入 approved/rejected/revoked；`expired/invalidated` 可时间/校验派生，不当人工批准。
- 已批准未执行撤销立即不可启动；执行中撤销停止启动新传输单元，不声称能回滚已完成外部副作用。
- 批准到期、计划新版本、摘要/范围不匹配或额度不足均不得继续使用旧批准。

### 7.3 Execution

~~~mermaid
stateDiagram-v2
    [*] --> not_started
    not_started --> running: preflight + approval valid
    running --> succeeded
    running --> partially_succeeded
    running --> failed
    running --> interrupted
    running --> cancelled: user cancellation / revoked
    interrupted --> running: resume preflight valid
    interrupted --> failed: cannot safely resume
    interrupted --> cancelled
~~~

- 启动前必须核验批准未过期/撤销、计划摘要版本一致、实际资源/源/目标/覆盖/计数/费用均在 scope。
- 执行器只可消耗批准额度；失败不自动增加权限或切换未批镜像。
- 部分成功必须保留实际工件、远端/本地状态和错误，不把整个任务报成成功或丢弃记录。
- 恢复必须重新核验；若批准过期/撤销或范围变化，只能新申请，不可沿用旧执行权限。
- 执行状态不能写回 Approval.decision 或制造新批准。

## 8. 授权绑定、重放与失效

### 8.1 绑定方案比较

| 方案 | 优点 | 局限 | 建议 |
| --- | --- | --- | --- |
| 仅 plan_id | 简单 | 同 ID 内容变化后旧批准可误用 | 不可接受 |
| plan_id+version | 检测版本变化 | 版本号分配/复用错误或内容漂移可能漏检 | 不足单独使用 |
| 不可变计划快照 | 可人工审阅完整内容，审计清楚 | 存储稍多，需要保留策略 | 建议保留 |
| 规范化内容摘要 | 能检测任何可执行内容变化且紧凑 | 摘要非签名，需约定规范化边界、算法与域分离；防篡改仍需权限/审计 | 建议与不可变快照+版本并用 |

建议批准绑定 `(plan_id, plan_version, plan_snapshot_digest, approval_id, approved_scope, expiration, max_executions)`。摘要只覆盖可执行/安全相关不可变计划内容，排除纯显示缓存、审批状态、执行计数等可变字段；字段边界须正式 Schema 时冻结。规范化可复用 RFC8785 子集+SHA-256，但不提前新增数字签名/区块链。摘要保证内容一致性，不证明批准人身份真实性；身份由未来批准输入渠道/审计/权限保证。

### 8.2 失效规则

下列任一变化使原批准对新动作失效：新增/替换资源或版本；URL/镜像/commit/来源改变；许可/访问限制实质改变；download/upload 互换或操作增加；目标位置/账户/路径改变；预期大小/实际硬上限、文件数、调用数增加；费用增加或服务/币种改变；范围/工件/通配扩大；覆盖策略从禁止变允许或路径改变；有效期限已过；批准被撤销；计划摘要与批准快照不一致。

缩减范围/减小费用是否允许沿用旧批准也要 OPEN；安全推荐是新计划版本、重新确认 scope，至少执行器不得做超出旧上限的动作。计划新版本不删除旧计划和旧批准历史。

### 8.3 防重复使用

- 每次启动用幂等键 `(approval_id, execution_purpose/nonce)`；相同提交返回已有 Execution Record，不重复产生传输。
- 建议一个批准默认最多一次独立执行；同一执行内网络重试/断点恢复有 Attempt 记录并受调用/流量/费用上限，不组合新资源/来源/目标。恢复窗口和次数须所有者定。
- 执行器只读批准、只追加执行证据；达到 max_executions/上限拒绝新运行；重新执行须新批准或明确批准的新 execution slot。

## 9. 关键异常场景

| # | 场景/检测 | 状态与批准 | 恢复/证据 |
| ---: | --- | --- | --- |
| 1 | 用户拒绝：人工 decision=rejected | Approval rejected；Plan 不得 approved/executing，返回修订或取消 | 不需自动重审；保留拒绝原因，修订后重新申请 |
| 2 | 批准后修改计划：版本/digest/字段差异 | 旧批准 invalidated；新版本 pending_approval | 必须重新批准；旧快照/摘要/修改差异保留，不能执行 |
| 3 | 来源失效/不可达：预检 HTTP/对象/修订失败 | Approval 可 revoked/invalidated或 Execution失败；不自动切镜像 | 需批准新来源；保失败证据，不无限重试 |
| 4 | 许可变化/不明：执行前/中重新核验发现变化 | 停止/失效，Execution failed/interrupted/cancelled | 重新法律/所有者审批；已下载字节隔离不提升，保许可证证据 |
| 5 | 目标改变：resolved target ≠ approved | Context/digest/scope拒绝，Execution not_started或failed | 新目标须新批准；记录差异，不写替代目标 |
| 6 | 费用预估增加/实际接近上限 | 达到申请上限暂停；Approval invalidated/Execution interrupted | 不自动扩额；实际用量证据、新费用申请 |
| 7 | 网络中断：I/O/超时 | Execution interrupted/partial；批准不自动延长 | 若批准仍有效、范围/计数未超且批准允许恢复，检查点后重试；否则新批准；保尝试/暂存证据 |
| 8 | 上传部分成功：逐件结果混合 | Execution partially_succeeded（或 running 中已记录成功项） | 不重传已确认项除非批准允许；未批重试/新源/清理需重审；保远端对象/回执 |
| 9 | 执行器崩溃：心跳/租约失效、重启发现未闭合运行 | Execution interrupted/unknown recovery | 先对账本地 staging/远端副作用，不假设失败=无副作用；同批准有效才恢复；保日志/检查点 |
| 10 | 执行中批准到期 | 停止开始新传输单元；Approval expired；已完成项实际保留，未完成 Execution interrupted/partial | 到期后不启动/恢复；新批准才能继续；证据含到期边界/已完成项 |
| 11 | 执行前撤销：人工 revocation | Approval revoked；Execution not_started 被拒绝 | 新批准才可；保撤销时间/理由与未执行证据 |
| 12 | 执行中撤销：继续前/每单元检查 | 停止启动新单元；Execution cancelled/interrupted，部分结果实际记录 | 撤销不授予回滚/删除权；恢复须新批准；保撤销及已发生副作用 |
| 13 | 重复提交：same idempotency key/digest | 返回已有 Plan/Execution，不重复创建/传输 | 不同内容同 version 报冲突；幂等记录，不静默覆盖 |
| 14 | 同一批准重复使用：Execution已有/次数达 max | 拒绝新运行，Approval可能 consumed/expired；不改批准记录 | 新批准；审计 execution_id/nonce，重放不传输 |
| 15 | 计划与批准快照不一致：digest/scope recompute失败 | invalidated/not_started拒绝 | 不修复批准；新版本/新批准；保差异证据 |
| 16 | Resource/Manifest 不存在 | download 候选可 provisional；registered resource ID不存在则计划 invalid；upload Manifest不存在不得执行 | 先登记/解析并修订；不伪造引用，保验证结果 |
| 17 | 资源已存在仍需操作 | 执行前检查不得跳过 D8 | 仍须本次下载/上传批准；已有文件/远端对象不自动授权覆盖或跳过 |
| 18 | 试图覆盖现有文件 | `forbid` 或路径不在批准精确覆盖列表即拒绝；执行时发现冲突停止 | 新批准明确确切路径/版本与备份策略（备份另行授权）；保现有文件摘要/冲突证据 |
| 19 | 目标越出项目目录：规范化路径/真实路径越界、父目录或符号链接推导 | 拒绝计划/执行；不得跟随 symlink 越界 | 仅新批准明确授权项目目录；不能从父/邻目录推导，保拒绝路径证据 |
| 20 | 额度不足：剩余 cap < 下一单元必须字节/调用/费用 | 不启动该单元，暂停/partial/failed；不自动扩容 | 已完成为实际结果；需新额度批准；保预计与实际用量 |

## 10. 与现有 Resource、Manifest、Lifecycle 的关系

- AcquisitionPlan 不要求目标已是正式 Resource；已登记引用必须存在。成功后由校验/提升流程创建或确认正式 Resource，Manifest 在精确文件集合与 SHA-256 已知后封存；计划阶段仅有 expected artifacts。
- 下载临时文件属于 staging/quarantine，不是正式 Manifest/Replica；部分成功保留执行结果与临时/隔离引用，成功子集是否可作为独立 Manifest/Resource 入藏需另行审查，不能自动把半成品馆藏化。
- Upload 源应引用现有 Manifest/Replica 或明确本地文件；上传成功不自动产生远端 active Replica，不自动等于备份；远端验证另记 Operational Evidence。
- Approval Record 不是 Lifecycle Event；获取计划、下载、上传均不改变正式收藏 retained/pending/predelete/retention_ended。获取成功后登记资源/副本与生命周期事件是独立动作。
- 执行失败、取消或过期保留计划和批准/执行历史，不删除记录；取消不授予清理临时文件/远端回滚/删除权限，D6/D5 仍独立。

## 11. 安全边界与未来执行器 Fail-Closed

1. 用户批准的是具体动作范围，不是无限信任 Codex/执行器。
2. 每次启动/恢复只读核验 Plan digest、Approval decision/scope/expiry/revocation、执行次数和额度；任一不一致/未知即拒绝。
3. 只操作批准列出的确切资源/工件、来源/修订、目标/账户、路径、覆盖位置；不从目录推导父/邻目录，不广化通配。
4. 来源仅官方/核验镜像仍须本次批准；失败不自动切镜像，公开/已有文件不豁免。
5. 凭据仅外部 secret ref；计划、批准、执行、Git 不含密码/token；登录/受限访问人工或明确授权，不擅建账户/绑支付/扩额。
6. 网络目的、代码执行和系统级修改必须在 scope；默认不执行远程仓库代码。
7. 下载与上传、备份、删除、覆盖、清理是不同动作；一个批准不隐含另一个。
8. 达到字节/文件/调用/费用/时间上限即暂停；不自动充值、扩额度或删文件腾空间。
9. 执行器无批准写权限；拒绝/失败/过期不可能被程序改写成 approved。批准撤销/失效立即阻断新单元。
10. 预计值/实际值/不确定性分开；未知大小/费用/许可不作为零或安全默认。

## 12. OPEN DECISIONS

以下均未批准；推荐不等于政策。共 **16 项**：

| ID | 待决问题 | 推荐/备选与风险 |
| --- | --- | --- |
| OD-01 | 一个 Plan 是否多个资源 | 推荐 v1 单目标确 version；多资源批处理延后或拆计划。批量备用更高效但扩大误授权/部分失败复杂度 |
| OD-02 | 一个 Plan 是否多来源/镜像回退 | 推荐每计划一个确切来源，失败不自动切；镜像另建计划/批准。多源冗余方便但需逐源核验/许可 |
| OD-03 | 是否多目标位置 | 推荐一次执行一个明确目标；同内容到多目标分别批准。批量提高效率但扩大范围和复制/费用审计 |
| OD-04 | 批准绑定单次还是多次执行 | 推荐一次批准一个 Execution Record；同执行重试/恢复受限；新独立执行重新批准。多次额度方便但增加重放风险 |
| OD-05 | D8 批准有效期/恢复窗口 | 每次申请明确服务/用途/费用/调用量/期限，所有者逐次填；不沿用 D5 未定天数。短更安全、长更便利但陈旧 |
| OD-06 | 执行中撤销效力 | 推荐立即停止启动新传输单元，不承诺回滚已完成外部动作；是否允许在途单请求完成后对账需定。立即中断成本高，过宽削弱撤销 |
| OD-07 | 部分成功如何恢复 | 推荐保留实际结果，同批准未过期/额度内可续传；范围/额度变则新批准；是否允许自动重试次数待定 |
| OD-08 | Execution 是否独立持久化 | 推荐生产时独立 append-only 执行日志/证据引用；本阶段不实现 DB。仅内存无法防重启/重放 |
| OD-09 | Plan 版本/摘要实现 | 推荐不可变修订+RFC8785规范化执行字段+SHA-256；保留人工可读快照。摘要非签名，规范边界需正式 Schema |
| OD-10 | 失败/拒绝后重申请 | 推荐新 revision+新批准，可引用旧失败证据；是否允许快速复审由所有者定，不自动复用旧批准 |
| OD-11 | 是否要求人工逐字确认摘要 | 推荐批准 UI明确展示范围/上限/费用并保留确认；无需人工手算 hash。强制摘要输入增加负担/误操作 |
| OD-12 | 是否支持批处理 | 推荐 v1 不支持跨资源/多源/多目标批授权；未来批处理仍逐项可审计、不能扩大范围 |
| OD-13 | 免费/未知费用表示 | 推荐 applicable=false+免费依据并仍审批；未知费用阻断或填保守上限后才可批准，不当零 |
| OD-14 | 凭证/人工登录范围 | 推荐只存 secret_ref/访问方式，最小权限可撤销、人工完成受限登录；执行器不得读取超范围令牌 |
| OD-15 | Upload 成功如何定义/验证 | 推荐区分传输完成与远端内容验证；需另定可验证回执/再下载校验，未验证不记可靠副本 |
| OD-16 | provisional candidate 何时正式登记 Resource | 推荐计划用 candidate_ref，成功校验后新建正式 Resource/Manifest；是否预建 draft Resource 由所有者定 |

## 13. 后续实现建议与自检

顺序建议：所有者先关闭影响正式 Schema 的 OPEN（尤其单/多目标、单次授权、有效期、撤销/恢复、持久化）；随后独立评审并版本化 Plan/Approval/Execution Schema；再实现纯验证器/状态投影与异常场景测试；最后才设计受控执行器适配层。当前不开始 Schema/代码实现。

自检：下载/上传严格分开；公开、已有文件、旧批准、失败均不豁免或扩权；批准绑定摘要/范围；计划/批准/执行状态分开；Resource/Manifest/Plan 不混同；D6 删除不隐含；D5 天数未移植；D8 人工事先批准保持；未引入签名/区块链、数据库、真实存储或执行器。实现前如需改变任何 D1–D12，必须走治理版本流程，不修改本提案偷渡政策。
