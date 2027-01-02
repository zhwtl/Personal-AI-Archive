# Personal AI Archive：AcquisitionPlan Schema 设计基线提案

> **STATUS: DESIGN BASELINE PROPOSAL — NOT APPROVED**
>
> 基准提交：`23c72c13227b6718ba56d15c883a5c727a665e0d`，分支 `main`。
>
> 本文只提出 AcquisitionPlan 第一批正式 Schema 的设计基线，不创建 `schemas/draft/` 文件，不修改验证器、测试、政策或第五轮提案。本文的字段名、类型、版本、约束和伪 Schema 均须独立审查，不是已批准政策、正式 Schema 或已实现能力。

## 1. 设计范围与基准

### 1.1 输入与目标

设计依据为：

- 第五轮提案 `docs/18-acquisition-plan-contract-proposal.md`，尤其 §3–§5、§7–§13；
- 可表达性分析 `docs/19-acquisition-plan-schema-feasibility.md`；
- 现有 10 份 Draft 2020-12 Schema、`schemas/README.md`；
- `tools/validate_record.py`、`tools/validate_record_schema.ps1`、`tools/archive_rules.py` 的既有实现及测试模式。

本轮目标是把“第一批纯记录”设计到可直接进入正式 Schema 编写评审的程度：

1. 通用记录 envelope 与类型识别；
2. ID、版本、时间、摘要、数值、顺序基础类型；
3. Draft Revision、Submitted Revision、Approval Request、Approval Decision、Revocation Event 的字段模型；
4. 可读 JSON 示例与伪 Draft 2020-12 结构；
5. OD 依赖、反例、兼容接入和下一阶段建议。

范围不包括 Plan 内容全部子坐标、Scope Ledger、Execution/Permit/Claim/Gate 的正式字段；这些只在接口上引用或列为后续阶段。本文的“候选”“建议”不因写在设计基线中就自动成为批准政策。

### 1.2 现有资产采用的设计约束

- 现有 Schema 以 `$schema: https://json-schema.org/draft/2020-12/schema`、`$id: urn:pai:schema:draft:<type>:<version>`、`schema_version` 和 `additionalProperties:false` 管理版本；本次建议沿用该风格，但不修改现有 10 份文件。
- `tools/validate_record.py:SCHEMA_BY_TYPE` 目前只映射 10 类；`detect_record_type` 用字段组合和 `pai:revt:` 前缀识别旧记录。新增 Acquisition 类型不能继续靠这种启发式。
- 当前 `validate_record` 返回的 `valid`、`complete` 只说明已执行检查的范围；即使未来新对象达到 `valid and complete and business_status=="passed"`，也不能推出数据库唯一性、人工身份真实性或外部副作用已发生。

## 2. 通用记录 envelope 方案

### 2.1 方案比较

| 方案 | 优点 | 风险/局限 | 结论 |
| --- | --- | --- | --- |
| 继续按字段组合启发式识别 | 不改现有调用外观；兼容旧 Schema | 新对象会共享 `approval_id`、`event_id`、`state`、时间等字段；缺字段/畸形对象可误判；新增版本可能改变候选集合 | 不用于新增 Acquisition 类型；仅保留给现有 10 类历史兼容 |
| 只放一个包含类型的 `$schema` URI | 能解析到文档模型 | JSON 实例通常不携带 `$schema`；URI/版本与业务处理耦合；只看 URI 仍难给出统一错误位置 | 不作为唯一实例 discriminator |
| 单一 `type` 字符串同时含版本 | 一个字段完成分派 | 类型与格式版本混杂；兼容升级会改变类型语义；查询和索引不便 | 不推荐 |
| 显式 `record_type` + 独立 `schema_version` | 分派稳定；格式版本独立演化；未知类型/版本可立即拒绝；不改变旧记录 | 新记录必须多两个字段；需要统一注册和迁移规则 | **推荐** |

**设计建议：** 五类新记录必须有 `record_type: string` 与 `schema_version: string`。建议初始值分别为：

| 记录 | `record_type` 候选取值 | Schema 文件候选名 |
| --- | --- | --- |
| Draft Revision | `acquisition_plan_draft` | `acquisition-plan-draft.schema.json` |
| Submitted Revision | `acquisition_plan_submitted` | `acquisition-plan-submitted.schema.json` |
| Approval Request | `acquisition_approval_request` | `acquisition-approval-request.schema.json` |
| Approval Decision | `acquisition_approval_decision` | `acquisition-approval-decision.schema.json` |
| Revocation Event | `acquisition_revocation_event` | `acquisition-revocation-event.schema.json` |

这些取值和文件名是设计建议，未写入 `schemas/`，也未通过正式 Schema 校验。`schema_version` 候选为精确常量 `1.0.0-draft`；是否沿用 `-draft` 后缀、正式版本号如何升级，属于评审选择。

**Schema 资源号与实例版本映射（候选）：** `$id` 中的 `1.0.0` 是 Schema 发布资源号，实例 `schema_version: 1.0.0-draft` 是带生命周期标记的实例格式版本；二者不是两个已批准版本。建议未来注册表显式保存如下映射，而不是靠字符串裁剪猜测：

| 记录类型 | 实例 `schema_version` | Schema `$id`（候选） | 注册关系 |
| --- | --- | --- | --- |
| Draft Revision | `1.0.0-draft` | `urn:pai:schema:draft:acquisition-plan-draft:1.0.0` | 实例版本唯一映射到该 Schema 资源 |
| Submitted Revision | `1.0.0-draft` | `urn:pai:schema:draft:acquisition-plan-submitted:1.0.0` | 同上 |
| Approval Request | `1.0.0-draft` | `urn:pai:schema:draft:acquisition-approval-request:1.0.0` | 同上 |
| Approval Decision | `1.0.0-draft` | `urn:pai:schema:draft:acquisition-approval-decision:1.0.0` | 同上 |
| Revocation Event | `1.0.0-draft` | `urn:pai:schema:draft:acquisition-revocation-event:1.0.0` | 同上 |

现有 10 类也采用“实例 `0.x.0-draft` 对应资源 `$id ...:0.x.0`”的文件内模式；本设计沿用该模式并显式登记映射，不把候选版本升级为已批准版本，也不因统一命名修改现有十类 Schema。

### 2.2 Envelope 的共同组成部分

推荐把“envelope”理解为所有新记录必须共同具备的**分派与记录来源字段**，不强迫不同对象采用同名主键：

| 共同字段 | 候选 JSON 类型 | 语义 | 生成/信任边界 |
| --- | --- | --- | --- |
| `record_type` | string，Schema 内 const | 记录语义类型；同一类型跨兼容 schema 版本保持稳定 | 受控写入入口设置；Schema 能验证字面值 |
| `schema_version` | string，Schema 内 const | 此记录的格式/约束版本，不是业务修订版本 | 写入入口按目标 Schema 设置；不能由普通调用方把未知版本伪装为支持版本 |
| `recorded_at` | string，RFC 3339 date-time | 此记录被受控入口接收并持久化的时间 | 应由受控系统生成；不能替代 `decided_at`、协调顺序或实际发生时间 |
| `recorded_by` | object，建议 `{type, identity}` | 写入该记录的受控组件/进程主体 | 系统元数据，不等于批准人、提交人或外部服务；Schema 只能验结构 |

**记录身份不强行统一成 `record_id`。** 建议保留领域主键：Request 用 `request_id`，Decision 用 `approval_id`，Revocation 用 `revocation_id`；Revision 用 `(acquisition_plan_id, plan_version)` 复合业务身份。这样避免 `record_id` 与 `approval_id` 双主键漂移。未来验证结果若需要字符串 locator，可在输出层格式化为 `<plan_id>@<plan_version>`，不把它写入快照。

### 2.3 不可变事实与派生投影

- **设计建议：** Draft 是当前可编辑草稿快照；Submitted/Decision/Revocation 是不可变事实记录。派生状态如 `revision_status_projection`、Effective Authorization blockers 不进入这些记录的必填字段，更不得覆盖原始事实。
- **设计建议：** Schema 不为这些记录提供可写 `status: approved/revoked/expired` 字段。Approval Decision 的 `decision` 只允许 `approved` 或 `rejected`；撤销是另一记录。
- **DERIVED：** JSON Schema 只能拒绝不合法字段组合，不能自行保证已写入记录永远不被覆盖。需要未来持久层/审计提供仅追加或条件写；见 `docs/19` 的 C 类约束。

### 2.4 未知字段、兼容与迁移

- 五类新记录建议均使用 `additionalProperties:false`。旧版本 Schema 静默忽略新增字段会让安全字段看似存在而被业务忽略，必须拒绝。
- 新增字段必须发布新的 `schema_version` 和对应 Schema；不能把字段悄悄加入已冻结版本。
- 已写入旧版本记录不追溯重写。读取方支持哪些 `(record_type, schema_version)` 必须显式；遇到未知组合应返回 `unsupported_record_version` 或基础设施错误，不能回退到启发式。
- 若必须迁移旧记录，迁移结果应标为新的派生/映射记录并引用源记录；是否允许新 ID、如何保持批准摘要绑定须另定，不能原地改变不可变记录。
- `record_type` 保持稳定；单纯兼容增加可选字段仍可保留同一语义类型，但须提升 `schema_version`。破坏性变更不得伪装成旧版本的可选字段。

## 3. 基础数据类型规范

| 类型 | 候选规范 | 性质与边界 | Schema 可验证 | 仍需 B/C |
| --- | --- | --- | --- | --- |
| 逻辑 ID | 建议沿用前缀：`pai:acq:`、`pai:req:`、`pai:appr:`、`pai:rev:`；值建议规范小写 UUIDv7 | 前缀由第五轮提案建议；UUID 版本仍是设计建议，未批准 | pattern/string | 全局唯一、不可复用、同一 ID 不同版本、不同实例冲突需协调器；UUID 时间位不作用户事件顺序 |
| Revision 业务版本 | `plan_version` 建议严格整数，从 1 开始，单调递增，在同一 `acquisition_plan_id` 内永不复用 | 提案规定单调不复用；具体整数/上界是设计建议 | integer、minimum、maximum=9007199254740991，bool 非整数 | 分配、并发冲突和耗尽处理由协调器；达到安全上界应拒绝新版本，不环绕 |
| 时间 | `string` + RFC 3339 `date-time`，必须带时区；系统写入建议规范化为 UTC `Z`，保留可证来源时间 | 提案要求提交/决定/记录时间；没有规定数据库/时钟或精度 | format=date-time，静态先后只能在同记录内做 if/then 不能比较时间 | 时间是否真实、时钟可信、 occurred/decided/recorded 关系由受控入口/B；不得用来排序并发事实 |
| 摘要对象 | 建议 `{algorithm: const SHA-256, value: 64 lower hex}`；规范化 profile 与域分离另列为字段 | RFC 8785/SHA-256/域分离为提案推荐，OD-09 未关闭 | object、const、pattern | B 必须按确切算法排除自身并重算；摘要不是签名，不能证明作者 |
| 数量/字节 | 建议严格非负整数，0..9007199254740991；用于文件数、字节、请求次数、版本等 | 沿用现有 Schema 的安全整数模式；具体每字段上限需设计 | integer、minimum、maximum | 实际计数、计量口径和并发余额由 B/C |
| 费用 | 建议已知金额使用整数最小货币单位或规范十进制字符串，并伴随 ISO 4217/自定义单位与精度定义；不得用二进制浮点 | Request 可如实记录 `cost.kind=unknown`；该值不是零、无限额度或可执行费用上限。approved 的硬限额必须可比较、可执行；OD-13/17 尚未决定未知费用最终如何处理 | integer 或 pattern string，拒绝 number 浮点；Schema 只判形状，不能独自证明硬限额可执行 | 精确解析、单位一致、费用上限和账单对账由 B/C；approved 的未知费用不可充当硬限额；Schema 不证明实际费用 |
| 协调顺序 | 建议 `coordination_position: {ordering_domain:string, position:string, profile_version:string}`；`position` 为同一域内由协调器解释的不透明单调位置 | 提案明确不以本地时钟排序、不能由普通调用方任意填写；具体 token 编码无需在业务 Schema 固定 | 非空字符串/对象结构；不能凭正则证明单调 | 只有 C 能分配和保证先后；B 只能检查同域记录及已提供顺序证据；不能比较不同 ordering_domain |
| 摘要/顺序是否入摘要 | Plan snapshot digest 只覆盖冻结计划语义，排除 digest 自身、投影、展示摘要、Envelope 审计时间和协调顺序 | 提案要求摘要不自引用；精确排除集须由 OD-09/内容 profile 决定 | Schema 可标字段结构，不能计算 | B 重算；C 保护原记录。协调顺序若放入 canonical plan content 会造成无意义循环/每写变化，设计建议排除 |

### 3.1 ID 与版本兼容的设计建议

1. 新 ID 生成器建议 UUIDv7、小写、带连字符，便于按时间局部性索引；UUID 内时间不作为授权或事件顺序证据。
2. `schema_version` 是格式版本，`plan_version` 是业务修订版本，`approval_id`/撤销 ID 是事实身份，四者不可互相替代。
3. 同一 `record_type` + 主 ID 出现两个不同 `schema_version` 不应被当作两份独立业务事实。协调器可将它报为版本/身份冲突；兼容迁移必须显式建模，不能静默覆盖。
4. ID 前缀帮助人读和早期分派，但不取代 `record_type`。`pai:rev:` 与现有 Replica Event 的 `pai:revt:` 不同。

### 3.2 时间的设计建议

- Draft 可有 `created_at` 与当前记录的 `recorded_at`；Submitted 有 `submitted_at` 与系统 `recorded_at`；Decision 有 `decided_at` 与 `recorded_at`；Revocation 可有 `revoked_at`、仅在有证据时记录 `effective_at`，并有系统 `recorded_at`。
- 时间字段表示不同事件。Schema 最多验证格式；是否允许 `recorded_at < decided_at`、未来时间容差、时钟来源由 B 与受控入口定义。不能以“数据库写入时间更早/晚”替代撤销与 Permit 的线性化顺序。
- 时间文本不用于排序并列事件；并发事实必须使用协调位置或由协调器直接判定的结果。

## 4. 五类纯记录模型

以下标记：R=必填；C=条件必填；O=可选；I=不可变（记录冻结后）；D=派生字段，不写入不可变记录。类型为候选，不是已实现 Schema。

### 4.1 Draft Revision

职责：保存正在编辑的完整草稿，可反复修改；不能用于批准、Execution 或 Permit。

| 字段 | 类型 | 必填/可选 | 不可变/摘要 | 生成主体 | Schema 验证 | 跨对象/协调 |
| --- | --- | --- | --- | --- | --- | --- |
| `record_type` | string const `acquisition_plan_draft` | R | 类型固定；不进入未来 snapshot digest | 写入入口 | 是 | 否 |
| `schema_version` | string const | R | 草稿版本固定到格式 profile | 写入入口 | 是 | 未知版本拒绝 |
| `acquisition_plan_id` | string ID | R | 逻辑计划身份；草稿内不应更改 | 系统/受控创建器 | 格式 | 唯一性/同计划版本链由协调器 |
| `plan_version` | strict integer 1..MAX_SAFE | R | 草稿修订身份；不复用 | 受控版本分配器 | 范围 | 单调、并发编号、唯一 |
| `revision_state` | const `draft` | R | 仅表示阶段；不得出现 rejected/approved | 写入入口 | 是 | 不能作为批准权限 |
| `supersedes_plan_version` | integer | O/C | 草稿谱系；一旦提交冻结 | 创建器 | 同记录仅能静态限制 less-than 困难 | B 检查同 plan 且前驱；C 防并发冲突 |
| `change_summary` | string | O | 人类可读，不传递权限 | 请求方 | 长度/类型 | advisory only |
| `created_at` | date-time | R | 草稿首次创建时间；不随编辑改 | 受控写入入口 | 格式 | 真实时间不保证 |
| `recorded_at` / `recorded_by` | date-time / actor object | R | 当前草稿快照接收时间/组件；每次保存可更新 | 系统 | 结构/格式 | 不是人工决定或批准证据 |
| `plan_body` | object（共享内容 profile） | R | 可编辑完整业务内容；提交时复制到 Submitted snapshot | 请求方提供，系统结构校验 | 只能检查内容 profile 的已冻结部分 | 目标/来源/成本等语义由各子 profile 和后续 B 检查 |

**设计建议：** Draft Schema 不包含权威 `snapshot_digest`。若 UI 显示草稿哈希，应标为临时预览、每次保存重算且不进入记录；避免把旧草稿摘要带入后续审批。`plan_body` 的完整递归 Schema 应由 AcquisitionPlan Content profile 设计；本基线不擅自填死 OD-01–03/12/13/16 所控制的分组、数组基数和费用结构。

### 4.2 Submitted Revision

职责：提交边界时封存的完整、自包含、永久不可变计划版本。它是后续 Request 的唯一绑定对象，不表达批准或拒绝状态。

| 字段 | 类型 | 必填/可选 | 不可变/摘要 | 生成主体 | Schema 验证 | 跨对象/协调 |
| --- | --- | --- | --- | --- | --- | --- |
| `record_type` | const `acquisition_plan_submitted` | R | 固定；作为域分离输入之一或不入摘要由 profile 固定 | 写入入口 | 是 | 防止误用草稿 Schema |
| `schema_version` | string const | R | 固定 | 写入入口 | 是 | 版本分派 |
| `acquisition_plan_id`、`plan_version` | string / strict integer | R | 复合业务主键；永久不变 | 来自提交的 Draft；系统封存 | 格式 | B 验证 Draft/前驱/单调；C 原子占用版本并封存 |
| `revision_state` | const `submitted` | R | 永不由拒绝/批准改成其他 state | 封存器 | 是 | 不能原地更新 |
| `supersedes_plan_version`、`change_summary` | integer / string | O | 纳入冻结快照，不能提交后改 | 来自 Draft | 类型 | B 检查谱系 |
| `plan_body` | object（完整内容） | R | 所有有效业务字段冻结 | 来自 Draft | Content profile | B 检查自包含、版本一致 |
| `submitted_at`、`submitted_by` | date-time / actor declaration | R | 提交事实；不可变但不替代决定人 | 请求提交者/入口 | 格式/结构 | 身份真实性取决于渠道；不是批准 |
| `snapshot_canonicalization` | object 常量/profile 版本 | R | 明确 JCS、编码、域分离、排除集 | 系统 | const/enum | B 必须用该版本重算 |
| `snapshot_digest` | Digest object | R | **完整字段不进入自身摘要输入** | 系统摘要器 | 算法 const/hex | B 重算；摘要非签名 |
| `recorded_at`、`recorded_by` | date-time / system actor | R | 持久接收元数据；设计建议不入 plan snapshot digest | 入口 | 格式 | C 保证记录整体不可改；审计来源 |

**摘要范围建议：** `snapshot_digest` 覆盖规范化后的 `{profile_version, acquisition_plan_id, plan_version, effective_plan_body, frozen_lineage_fields}`；排除 `snapshot_digest` 自身、`revision_status_projection`、显示缓存、`recorded_at/recorded_by` 和未来协调元数据。`submitted_at/by` 是否进入 canonical snapshot、域分离字符串和版本 profile 仍需 OD-09 决定；一旦冻结须版本化。Schema 不能证明摘要覆盖了完整内容，只有独立验证器能重算。

### 4.3 Approval Request

职责：向人工呈示一个确切 Submitted Revision、请求范围和限额，并保留当时比较/关联证据；创建后不可变，最多一个最终 Decision。

| 字段 | 类型 | 必填/可选 | 不可变/摘要 | 生成主体 | Schema 验证 | 跨对象/协调 |
| --- | --- | --- | --- | --- | --- | --- |
| `record_type`、`schema_version` | const | R | 固定 | 入口 | 是 | 显式分派 |
| `request_id` | string `pai:req:` ID | R | 永久身份 | 请求创建器/系统 | 格式 | 唯一；重试返回同一 ID 由 C |
| `requested_at` | date-time | R | 请求形成/提交时间；不替代协调顺序 | 请求方或受控入口 | 格式 | 时间真实性 B/入口；并发由 C |
| `plan_binding` | object：plan_id/version/snapshot_digest | R | 与 Request 同冻结；引用精确 Summary | 系统从 Submitted 复制 | 结构与摘要格式 | B 查 Revision 存在且 digest 一致；C 在提交时防 TOCTOU |
| `presented_scope` | object | R | 人实际审阅的动作/路径/端点/能力/费用边界快照 | 请求方提供，入口冻结 | 只能验范围对象结构 | B 规范化并比较；不能证明 UI 真实展示 |
| `normalized_scope` | object | R 或 C | 版本化规范化坐标，记录创建时冻结 | 受控规范化器 | 仅坐标结构 | unknown/算法版本存在仍不能批准；B |
| `requested_limits` | object | R | 申请材料中的执行/请求/字节/文件/费用/窗口提议；费用可明确为未知事实 | 请求方 | 非负整数/精确金额/结构 | 未知费用只是申请事实，不是批准额度或零；B 检查结构，政策值 OD-05/13/17 |
| `requester` | actor object | R | 提交申请人身份声明 | 已认证请求方/入口 | 结构 | 身份认证机制不由 Schema 证明 |
| `requester_idempotency_key` | object：scope/key 或 string | R | 创建请求幂等键；不授权 | 调用方生成，入口命名空间隔离 | 格式/长度 | C 同键同意图返回原请求，同键异内容冲突 |
| `request_reason`、`related_request_ids`、`related_approval_ids` | enum/string + ID arrays | R/O | 拒绝后重审、新范围、旧批准不可用的呈示 | 请求方/受控查询器 | enum/uniqueItems | B 查引用真实、关系比较和已耗用量 |
| `prior_entitlement_snapshot` | object/array | O/C | 呈示时冻结的旧额度、用量、未知项 | 受控查询器 | 结构 | B 查与历史账本一致；C 不因新请求增额 |
| `authorization_family_ref` | string | O | 仅索引，不是关系/额度结论 | 派生器 | 格式 | 不得凭此判 equal/overlap |
| `recorded_at`、`recorded_by` | date-time / system actor | R | 不可变记录元数据 | 入口 | 格式 | C 保证不再修改 |
| `request_status_projection` | — | D，禁止持久字段 | 由是否存在 Decision 派生 | 查询器 | 不进入 Schema | 不得写回 Request |

**设计建议：** `presented_scope` 与 `normalized_scope` 分离可以保留“人看到什么”和“机器怎样比较”；是否把二者合为一个对象留给正式评审。若规范化结果为 `unknown`，Request 可以保留为待决/不可批准材料，不能生成有效 approved Decision 或 Permit。

**未知费用边界：** Request 的 `cost: {"kind":"unknown"}` 可以保留为真实申请事实，但既不是零费用、也不是无限额度、更不能充当 `granted_limits` 中的有效硬限额。approved 必须提供可执行、可比较的费用边界；OD-13/17 尚未决定未知费用应按何种方式转为硬限额、是否要求免费证据、是否允许限额审批或直接阻断，不能由实现者补默认策略。

### 4.4 Approval Decision

职责：原始、不可变、唯一最终的人工决定，只允许 `approved` 或 `rejected`。它不是撤销事件，不是动态授权状态，也不是程序日志。

| 字段 | 类型 | 必填/可选 | 不可变/摘要 | 生成主体 | Schema 验证 | 跨对象/协调 |
| --- | --- | --- | --- | --- | --- | --- |
| `record_type`、`schema_version` | const | R | 固定 | 入口 | 是 | 显式分派 |
| `approval_id` | string `pai:appr:` ID | R | 永久决定身份 | 受控审批入口 | 格式 | 唯一；同请求至多一个最终决定由 C |
| `request_id` | string | R | 指向唯一被回答的 Request | 入口从请求上下文设置 | 格式 | B 查存在；C 唯一最终决定 |
| `plan_binding` | object | R | 复制 Request 对 Submitted 的 frozen binding | 入口 | 结构 | B 逐项等于 Request/Revision |
| `decision` | enum `approved`/`rejected` | R | 人工最终决定 | 受控认证入口记录 | 是 | 不能是程序推断；身份真实性见 OD-18 |
| `decided_by` | actor/principal declaration | R | 声称的决定主体；不自动可信 | 认证渠道提供 | 结构/身份格式 | B 核对批准人资格；认证真实性需外部证据/C |
| `decided_at` | date-time | R | 决定被作出时间；不由系统用当前时间补造 | 认证渠道/人 | 格式 | B 与证据时间规则；不可当协调顺序 |
| `authentication_evidence_refs` | array strings | R（approved 与 rejected 均应具备，设计建议） | 认证会话/签名/批准记录引用，不是秘密；只证明“有证据引用” | 可信渠道/入口 | 字符串数组、至少一项 | 证据是否来自获准渠道、主体是否有权、未被重放由 B/外部机制；OD-11/18 的渠道和证据结构仍 OPEN |
| `decision_reason`、`evidence_refs` | string/array | rejected 必填；approved 可选/条件 | 理由与支持证据 | 决定人提供 | minLength/数组 | 内容真实性与审批政策仍 OPEN |
| `approved_scope` | object | approved 必填；rejected 禁止 | 实际授予范围，可小于请求 | 人/受控入口 | 结构 | B 检查不超请求和规范关系；schema 不比较集合 |
| `granted_limits` | object | approved 必填；rejected 禁止 | 实际授予的执行/请求/字节/文件/费用等可执行硬限额；费用未知不能充当限额 | 人/入口 | 精确数值/明确边界结构；不能以 unknown 代替费用上限 | B/C 检查额度约束和累计账；OD-04/13/17 的最终规则 OPEN |
| `not_after` | date-time | approved 必填；rejected 禁止 | 批准硬到期时间；无默认天数 | 人/入口 | 格式 | OD-05 值 OPEN；B 时间、C 新 Permit 阻断 |
| `expiration`、`revoked`、`effective_status` | — | 禁止作为 Decision 字段 | 过期/撤销/阻断由其他事实派生 | 查询器 | 不进入 Schema | 防止伪装人工决定 |
| `recorded_at`、`recorded_by` | date-time / system actor | R | 接收记录元数据，与 `decided_by` 分离 | 系统 | 格式 | C 不可改；不是认证证据 |

**条件关系建议：** `approved` 必须有实际范围、可执行硬限额、到期和认证证据；`rejected` 不得携带授予范围/限额，但必须有拒绝原因和认证证据。**approved 与 rejected 都是最终人工决定**：一方面 approved 会形成授权来源，另一方面 rejected 会影响重新申请、历史审计和后续决定路径；只要求 approved 带认证证据会让程序注入的“拒绝”看起来与真实拒绝具有相同权威性。因此设计建议两者均至少持有一项认证证据引用；这统一了字段表和伪 Schema。它只是引用要求，不等于已认证身份，也不决定认证渠道/强度—OD-11、OD-18 仍 OPEN，OD-21 的账户/凭据身份不因本建议关闭。

**approved 费用硬限额：** 如果批准覆盖费用适用的操作，`granted_limits` 必须给出可执行、可比较的金额/单位/上限或其他经治理规定的硬边界；`cost: unknown` 不能满足该条件。对于费用未知的 Request，是要求先查清费用、提供可比较的保守上限、证明免费，还是暂不允许该项执行，仍由 OD-13/17 与 D8 的既有独立付费审批规则决定，本文不选择。

### 4.5 Revocation Event

职责：对已 approved 的 `approval_id` 追加不可逆撤销事实，不修改原 Decision，也不追溯抹去既有批准、已签发事实、执行或历史审计。Revocation 与 Permit 的先后由协调器确定；撤销对特定 Permit、操作阶段和未来授权的法律/执行效果仍由 OD-06 决定，不能仅从 Revocation Event 字段提前推导最终处置。

| 字段 | 类型 | 必填/可选 | 不可变/摘要 | 生成主体 | Schema 验证 | 跨对象/协调 |
| --- | --- | --- | --- | --- | --- | --- |
| `record_type`、`schema_version` | const | R | 固定 | 入口 | 是 | 显式分派 |
| `revocation_id` | string `pai:rev:` ID | R | 永久事件身份 | 受控撤销入口 | 格式 | 唯一；重复同操作返回原事件由 C |
| `approval_id` | string | R | 指向原批准 | 撤销上下文 | 格式 | B 查原 Decision approved；rejected 不可撤销；Schema 不查 |
| `revoked_by` | actor/principal declaration | R | 声称的撤销主体 | 认证渠道 | 结构 | 权限/身份真实性外部；OD-18 |
| `revoked_at` | date-time | R | 撤销请求被作出时间（可证） | 人/渠道 | 格式 | 不能替代协调顺序 |
| `effective_at` | date-time | O，仅可证实 | 声称的生效时间；不得自动由系统补造，也不能替代协调位置或决定各操作最终处置 | 人/证据 | 格式 | 与提交顺序及既有/未来 Permit 的关系由 B/C 和 OD-06；本字段不自行取消 Permit |
| `revocation_reason`、`evidence_refs` | string/array | R/C | 撤销理由和证据 | 人/入口 | 长度/结构 | 内容/正当权限 B/治理 |
| `authentication_evidence_refs` | array strings | R 建议 | 撤销输入的认证证据引用 | 可信渠道 | 结构 | 真实性不由 Schema 证明 |
| `coordination_position` | object：domain/position/profile_version | R 对协调记录 | 与 Start Permit 可比较的持久协调位置；不代表对所有已签发 Permit 的处置结论 | 协调器 | 非空结构 | 仅 C 分配/比较先后；B 查同域；不进入业务摘要或据此推断操作已取消 |
| `recorded_at`、`recorded_by` | date-time / system actor | R | 系统记录时间/主体 | 协调入口 | 格式 | 与 `revoked_at/effective_at` 分开；不可由时钟推断顺序 |

**设计建议与边界：** 第一版权限只支持整批准撤销；不提供直接覆盖 Original Decision 的字段。未来部分撤销/定向取消需新事件版本及范围字段。Revocation 是独立追加的撤销事实，不修改原 Approval Decision；历史事实不得被撤销追溯抹除。撤销与 Permit 的先后关系由协调器确定，Schema 仅保存/验证位置形态，不能证明其单调或线性化。撤销对以下四类情形的影响仍由 OD-06 决定：①撤销发生前已经签发的 Permit；②已取得 Permit 但尚未开始的操作；③已经开始的在途操作；④撤销后的新 Permit。不得从 Revocation Event 本身推导这些操作的最终处置，不得提前宣称撤销只影响未来 Permit、自动取消全部已签发 Permit 或在途操作必然完成/中止。

## 5. JSON 示例与 Schema 结构草案

以下均为**设计示例**：ID、摘要值、actor 和嵌套业务对象是占位样例，不代表有效馆藏记录，也未通过 JsonSchema.Net 或验证器。`plan_body` 的细节仍由 AcquisitionPlan Content profile 和 OPEN DECISIONS 决定；示例只演示记录边界。

### 5.1 可读 JSON 示例

#### 5.1.1 Draft Revision

~~~json
{
  "record_type": "acquisition_plan_draft",
  "schema_version": "1.0.0-draft",
  "acquisition_plan_id": "pai:acq:0194a6d2-7b20-7000-8000-000000000001",
  "plan_version": 1,
  "revision_state": "draft",
  "created_at": "2027-01-03T00:00:00Z",
  "recorded_at": "2027-01-03T00:05:00Z",
  "recorded_by": {
    "type": "service",
    "identity": "controlled-plan-editor"
  },
  "plan_body": {
    "purpose": "collect an exact model revision",
    "operation_type": "download",
    "target": {
      "kind": "provisional_candidate",
      "candidate_ref": "candidate:example-model-revision"
    },
    "requested_effects": ["download"],
    "artifacts": [
      {"artifact_key": "weights", "required": true}
    ]
  }
}
~~~

Draft 示例故意没有 `snapshot_digest`；它可以被继续编辑，不能作为 Approve 或 Permit 的绑定对象。

#### 5.1.2 Submitted Revision

~~~json
{
  "record_type": "acquisition_plan_submitted",
  "schema_version": "1.0.0-draft",
  "acquisition_plan_id": "pai:acq:0194a6d2-7b20-7000-8000-000000000001",
  "plan_version": 1,
  "revision_state": "submitted",
  "submitted_at": "2027-01-03T00:10:00Z",
  "submitted_by": {
    "type": "human",
    "identity": "archive-owner"
  },
  "recorded_at": "2027-01-03T00:10:00Z",
  "recorded_by": {
    "type": "service",
    "identity": "controlled-submission-gateway"
  },
  "snapshot_canonicalization": {
    "profile_version": "acquisition-snapshot-jcs-v1-candidate",
    "json_canonicalization": "RFC8785",
    "digest_algorithm": "SHA-256",
    "domain_separation_id": "pai:acquisition-plan-snapshot:v1-candidate"
  },
  "snapshot_digest": {
    "algorithm": "SHA-256",
    "value": "0000000000000000000000000000000000000000000000000000000000000000"
  },
  "plan_body": {
    "purpose": "collect an exact model revision",
    "operation_type": "download",
    "target": {
      "kind": "provisional_candidate",
      "candidate_ref": "candidate:example-model-revision"
    },
    "requested_effects": ["download"],
    "artifacts": [
      {"artifact_key": "weights", "required": true}
    ]
  }
}
~~~

示例摘要是占位，不是实际计算值。正式 digest profile 必须排除 `snapshot_digest` 自身并明确其他排除字段；`submitted_by` 只是提交者声明，不是批准决定。

#### 5.1.3 Approval Request

~~~json
{
  "record_type": "acquisition_approval_request",
  "schema_version": "1.0.0-draft",
  "request_id": "pai:req:0194a6d2-7b20-7000-8000-000000000002",
  "requested_at": "2027-01-03T00:12:00Z",
  "recorded_at": "2027-01-03T00:12:00Z",
  "recorded_by": {
    "type": "service",
    "identity": "controlled-approval-request-gateway"
  },
  "plan_binding": {
    "acquisition_plan_id": "pai:acq:0194a6d2-7b20-7000-8000-000000000001",
    "plan_version": 1,
    "snapshot_digest": {
      "algorithm": "SHA-256",
      "value": "0000000000000000000000000000000000000000000000000000000000000000"
    }
  },
  "requester": {
    "type": "human",
    "identity": "archive-owner"
  },
  "requester_idempotency_key": {
    "scope": "acquisition-request-v1",
    "key": "example-0001"
  },
  "request_reason": "initial_authorization_request",
  "presented_scope": {
    "profile_version": "acquisition-scope-v1-candidate",
    "operation_effects": ["download"],
    "artifacts": ["weights"]
  },
  "normalized_scope": {
    "profile_version": "acquisition-scope-v1-candidate",
    "coordinates": {},
    "status": "complete"
  },
  "requested_limits": {
    "execution_count": 1,
    "request_count": 1,
    "cost": {"kind": "unknown"}
  }
}
~~~

该示例只表达字段关系。Request 中的 `cost: {"kind":"unknown"}` 是申请时如实记录的未知费用事实，不表示零费用、无限额度或已经批准任何费用；它不能直接成为 approved 的 `granted_limits` 费用硬限额。`normalized_scope.coordinates` 的最终形状、费用标签和最低上限均未冻结；`normalized_scope.status=unknown` 的请求只能保留为不可批准材料。

#### 5.1.4 Approval Decision：approved

以下示例使用一个**仅用于说明硬限额形状的示意金额**（USD 最小货币单位 10000），不是实际授权、不是默认费用、也不是 OD-13/17 已选择单位。它刻意不使用 `cost: {"kind":"unknown"}`，因为 unknown 不能满足 approved 的可执行硬限额要求。

~~~json
{
  "record_type": "acquisition_approval_decision",
  "schema_version": "1.0.0-draft",
  "approval_id": "pai:appr:0194a6d2-7b20-7000-8000-000000000003",
  "request_id": "pai:req:0194a6d2-7b20-7000-8000-000000000002",
  "plan_binding": {
    "acquisition_plan_id": "pai:acq:0194a6d2-7b20-7000-8000-000000000001",
    "plan_version": 1,
    "snapshot_digest": {
      "algorithm": "SHA-256",
      "value": "0000000000000000000000000000000000000000000000000000000000000000"
    }
  },
  "decision": "approved",
  "decided_by": {
    "type": "human",
    "identity": "archive-owner"
  },
  "decided_at": "2027-01-03T00:20:00Z",
  "authentication_evidence_refs": ["example:approval-evidence:0001"],
  "approved_scope": {
    "profile_version": "acquisition-scope-v1-candidate",
    "coordinates": {}
  },
  "granted_limits": {
    "execution_count": 1,
    "request_count": 1,
    "cost": {
      "kind": "bounded_hard_cap_illustrative",
      "currency": "USD",
      "amount_minor_units": 10000
    }
  },
  "not_after": "2027-01-04T00:20:00Z",
  "recorded_at": "2027-01-03T00:20:01Z",
  "recorded_by": {
    "type": "service",
    "identity": "controlled-human-approval-gateway"
  }
}
~~~

rejected 分支不携带 `approved_scope`、`granted_limits`、`not_after`，且应包含 `decision_reason` 与认证证据引用。例子中的一日有效期只是占位，绝不构成 D8 默认期限或 OD-05 决定。示意费用标签和金额同样不是已批准的费用政策；OD-13/17 对未知费用如何转成硬限额、免费如何证明及具体单位仍未决定，不能用本示例绕过。

#### 5.1.5 Revocation Event

~~~json
{
  "record_type": "acquisition_revocation_event",
  "schema_version": "1.0.0-draft",
  "revocation_id": "pai:rev:0194a6d2-7b20-7000-8000-000000000004",
  "approval_id": "pai:appr:0194a6d2-7b20-7000-8000-000000000003",
  "revoked_by": {
    "type": "human",
    "identity": "archive-owner"
  },
  "revoked_at": "2027-01-03T01:00:00Z",
  "revocation_reason": "owner withdrew authorization",
  "authentication_evidence_refs": ["example:revocation-evidence:0001"],
  "coordination_position": {
    "ordering_domain": "pai:example-coordination-domain",
    "position": "opaque-token-0001",
    "profile_version": "coordinated-position-v1-candidate"
  },
  "recorded_at": "2027-01-03T01:00:01Z",
  "recorded_by": {
    "type": "service",
    "identity": "controlled-revocation-gateway"
  }
}
~~~

`opaque-token-0001` 只演示不透明位置；它不应被跨域比较，也不能从 `revoked_at` 推导。Revocation 的记录不代表其自动取消任何已经签发的 Permit，也不代表所有尚未开始或已经开始的操作为何/是否继续；这些最终效果是 OD-06 的待决范围。示例中的 `effective_at` 未给出，避免把未批准效果写成事实。

### 5.2 JSON Schema 结构草案

这是伪结构：省略号、引用名和候选版本不是可执行 Schema。正式编写时必须：

- 每个根对象直接列全属性或采用 `unevaluatedProperties:false`，避免 `allOf` 与局部 `additionalProperties:false` 组合导致属性被错误拒绝/接受；
- 对严格整数拒绝 bool（JSON Schema integer 不含 bool，Python 端仍需保持现有严格校验习惯）；
- 给所有 ID、digest、decimal string、nonce/key 提供版本化 pattern；
- 将复杂对象拆为 `$defs`/共享 profile，而不是复制不可维护的长正则。

五个伪 Schema 的 `$id` 写为 `urn:pai:schema:draft:<type>:1.0.0`，而实例 `schema_version` const 写为 `1.0.0-draft`；这是第 2.1 节明确的“Schema 资源数字发布号 ↔ 实例生命周期版本”候选映射，沿用现有十类文件内模式，不是有意宣称已从候选升级为正式版本。

#### 5.2.1 建议共享定义

~~~jsonc
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$defs": {
    "timestamp": { "type": "string", "format": "date-time" },
    "sha256": { "type": "string", "pattern": "^[0-9a-f]{64}$" },
    "digest": {
      "type": "object",
      "additionalProperties": false,
      "required": ["algorithm", "value"],
      "properties": {
        "algorithm": { "const": "SHA-256" },
        "value": { "$ref": "#/$defs/sha256" }
      }
    },
    "recorded_by": {
      "type": "object",
      "additionalProperties": false,
      "required": ["type", "identity"],
      "properties": {
        "type": { "enum": ["service", "migration"] },
        "identity": { "type": "string", "minLength": 1 }
      }
    }
  }
}
~~~

`recorded_by.type`、ID pattern、actor 类型和所有 profile 版本均需正式评审；这里只固定“系统记录者”和“决定/提交声明者必须分离”的结构边界。

#### 5.2.2 Draft Revision 伪 Schema

~~~jsonc
{
  "$id": "urn:pai:schema:draft:acquisition-plan-draft:1.0.0",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "record_type", "schema_version", "acquisition_plan_id", "plan_version",
    "revision_state", "created_at", "recorded_at", "recorded_by", "plan_body"
  ],
  "properties": {
    "record_type": { "const": "acquisition_plan_draft" },
    "schema_version": { "const": "1.0.0-draft" },
    "acquisition_plan_id": { "$ref": "#/$defs/plan_id" },
    "plan_version": { "type": "integer", "minimum": 1, "maximum": 9007199254740991 },
    "revision_state": { "const": "draft" },
    "supersedes_plan_version": { "type": "integer", "minimum": 1 },
    "change_summary": { "type": "string", "minLength": 1 },
    "created_at": { "$ref": "#/$defs/timestamp" },
    "recorded_at": { "$ref": "#/$defs/timestamp" },
    "recorded_by": { "$ref": "#/$defs/recorded_by" },
    "plan_body": { "$ref": "#/$defs/acquisition_plan_content" }
  },
  "not": {
    "anyOf": [
      { "required": ["snapshot_digest"] },
      { "required": ["revision_status_projection"] }
    ]
  }
}
~~~

`supersedes_plan_version < plan_version` 是同记录数值关系，JSON Schema 不能通用比较两个实例数值；必须由 B 检查或采用枚举/生成后不变量。Draft 不创建权威摘要。

#### 5.2.3 Submitted Revision 伪 Schema

~~~jsonc
{
  "$id": "urn:pai:schema:draft:acquisition-plan-submitted:1.0.0",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "record_type", "schema_version", "acquisition_plan_id", "plan_version",
    "revision_state", "submitted_at", "submitted_by", "recorded_at", "recorded_by",
    "snapshot_canonicalization", "snapshot_digest", "plan_body"
  ],
  "properties": {
    "record_type": { "const": "acquisition_plan_submitted" },
    "schema_version": { "const": "1.0.0-draft" },
    "acquisition_plan_id": { "$ref": "#/$defs/plan_id" },
    "plan_version": { "type": "integer", "minimum": 1, "maximum": 9007199254740991 },
    "revision_state": { "const": "submitted" },
    "submitted_at": { "$ref": "#/$defs/timestamp" },
    "submitted_by": { "$ref": "#/$defs/actor_declaration" },
    "recorded_at": { "$ref": "#/$defs/timestamp" },
    "recorded_by": { "$ref": "#/$defs/recorded_by" },
    "snapshot_canonicalization": { "$ref": "#/$defs/snapshot_profile" },
    "snapshot_digest": { "$ref": "#/$defs/digest" },
    "plan_body": { "$ref": "#/$defs/acquisition_plan_content" }
  }
}
~~~

Schema 只能固定字段形状；B 必须计算 canonical bytes 并排除 digest 自身，C 必须防止封存后被覆盖。

#### 5.2.4 Approval Request 伪 Schema

~~~jsonc
{
  "$id": "urn:pai:schema:draft:acquisition-approval-request:1.0.0",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "record_type", "schema_version", "request_id", "requested_at",
    "recorded_at", "recorded_by", "plan_binding", "requester",
    "requester_idempotency_key", "presented_scope", "normalized_scope",
    "requested_limits", "request_reason"
  ],
  "properties": {
    "record_type": { "const": "acquisition_approval_request" },
    "schema_version": { "const": "1.0.0-draft" },
    "request_id": { "$ref": "#/$defs/request_id" },
    "requested_at": { "$ref": "#/$defs/timestamp" },
    "recorded_at": { "$ref": "#/$defs/timestamp" },
    "recorded_by": { "$ref": "#/$defs/recorded_by" },
    "plan_binding": { "$ref": "#/$defs/submitted_plan_binding" },
    "requester": { "$ref": "#/$defs/actor_declaration" },
    "requester_idempotency_key": { "type": "object" },
    "presented_scope": { "$ref": "#/$defs/scope_presentation" },
    "normalized_scope": { "$ref": "#/$defs/scope_normalization" },
    "requested_limits": { "$ref": "#/$defs/requested_limits" },
    "request_reason": { "type": "string", "minLength": 1 },
    "related_request_ids": { "type": "array", "items": { "type": "string" }, "uniqueItems": true },
    "related_approval_ids": { "type": "array", "items": { "type": "string" }, "uniqueItems": true },
    "prior_entitlement_snapshot": { "type": "object" },
    "authorization_family_ref": { "type": "string" }
  }
}
~~~

`normalized_scope` 的 `unknown` 不是 Schema 错误，而是业务上不可批准的原因；需独立结果码表达，不能靠删字段绕过。

#### 5.2.5 Approval Decision 伪 Schema 与条件

~~~jsonc
{
  "$id": "urn:pai:schema:draft:acquisition-approval-decision:1.0.0",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "record_type", "schema_version", "approval_id", "request_id", "plan_binding",
    "decision", "decided_by", "decided_at", "authentication_evidence_refs",
    "recorded_at", "recorded_by"
  ],
  "properties": {
    "record_type": { "const": "acquisition_approval_decision" },
    "schema_version": { "const": "1.0.0-draft" },
    "approval_id": { "$ref": "#/$defs/approval_id" },
    "request_id": { "$ref": "#/$defs/request_id" },
    "plan_binding": { "$ref": "#/$defs/submitted_plan_binding" },
    "decision": { "enum": ["approved", "rejected"] },
    "decided_by": { "$ref": "#/$defs/actor_declaration" },
    "decided_at": { "$ref": "#/$defs/timestamp" },
    "authentication_evidence_refs": {
      "type": "array", "minItems": 1, "items": { "type": "string", "minLength": 1 }, "uniqueItems": true
    },
    "recorded_at": { "$ref": "#/$defs/timestamp" },
    "recorded_by": { "$ref": "#/$defs/recorded_by" },
    "decision_reason": { "type": "string", "minLength": 1 },
    "evidence_refs": { "type": "array", "items": { "type": "string" }, "uniqueItems": true },
    "approved_scope": { "type": "object" },
    "granted_limits": { "$ref": "#/$defs/approved_granted_limits" },
    "not_after": { "$ref": "#/$defs/timestamp" }
  },
  "allOf": [
    {
      "if": { "properties": { "decision": { "const": "approved" } }, "required": ["decision"] },
      "then": { "required": ["approved_scope", "granted_limits", "not_after"] }
    },
    {
      "if": { "properties": { "decision": { "const": "rejected" } }, "required": ["decision"] },
      "then": {
        "required": ["decision_reason", "evidence_refs"],
        "not": { "anyOf": [
          { "required": ["approved_scope"] },
          { "required": ["granted_limits"] },
          { "required": ["not_after"] }
        ] }
      }
    }
  ]
}
~~~

`authentication_evidence_refs` 对 approved 与 rejected 都是顶层必填，这与字段表一致：两种都是最终人工决定，都需要保留认证证据引用用于核验。但引用只证明“记录指向某项证据”，不证明渠道可信、证据真实或主体有权；其结构和强度由 OD-11/18/21 决定。正式 approved 分支还必须引用可执行的 `approved_granted_limits`，其中费用硬限额不得是 `kind=unknown`；具体精确金额/单位/免费证据分支仍待 OD-13/17，伪 `$defs` 名称不表示已冻结结构。正式 Schema 至少应让 rejected 无法携带授予范围，并让 approved 缺任一硬边界即失败。

#### 5.2.6 Revocation Event 伪 Schema

~~~jsonc
{
  "$id": "urn:pai:schema:draft:acquisition-revocation-event:1.0.0",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "record_type", "schema_version", "revocation_id", "approval_id",
    "revoked_by", "revoked_at", "revocation_reason",
    "authentication_evidence_refs", "coordination_position",
    "recorded_at", "recorded_by"
  ],
  "properties": {
    "record_type": { "const": "acquisition_revocation_event" },
    "schema_version": { "const": "1.0.0-draft" },
    "revocation_id": { "$ref": "#/$defs/revocation_id" },
    "approval_id": { "$ref": "#/$defs/approval_id" },
    "revoked_by": { "$ref": "#/$defs/actor_declaration" },
    "revoked_at": { "$ref": "#/$defs/timestamp" },
    "effective_at": { "$ref": "#/$defs/timestamp" },
    "revocation_reason": { "type": "string", "minLength": 1 },
    "authentication_evidence_refs": {
      "type": "array", "minItems": 1, "items": { "type": "string", "minLength": 1 }, "uniqueItems": true
    },
    "coordination_position": { "$ref": "#/$defs/coordination_position" },
    "recorded_at": { "$ref": "#/$defs/timestamp" },
    "recorded_by": { "$ref": "#/$defs/recorded_by" }
  }
}
~~~

Revocation 伪 Schema 不提供 `decision`、`approved_scope` 或覆盖更新语义。B 必须核对引用的是 approved Decision；C 必须把 Revocation 与该批准下 Permit 放入同一协调域以确定先后。撤销发生后，已签发 Permit、尚未开始操作、在途操作和未来 Permit 各自如何处置仍由 OD-06 决定；Schema 字段和协调先后本身都不提前决定取消、继续、回滚或失效范围。

## 6. OPEN DECISIONS 依赖表

| OD | 影响字段/记录 | 不决定时的设计不确定性 | 可否先保留未决 | 是否阻止正式冻结 |
| --- | --- | --- | --- | --- |
| OD-01 多 Resource | `plan_body.target` 基数、Submitted digest 内容 | 单对象还是数组、多目标如何绑定工件 | 可在 Draft 放草稿结构，不能把未知当批准边界 | 阻止 Plan Content/Submitted 正式冻结 |
| OD-02 多来源/回退 | `plan_body.sources`、端点集合、Request/Decision scope | 一个来源还是数组、失败是否允许切换 | 可保留候选结构，禁止自动回退需明确 | 阻止 content/scope 冻结 |
| OD-03 多目标位置 | `plan_body.destinations`、Execution 绑定 | 单目标/多目标 cardinality 与费用 | 同 OD-01 | 阻止 content/scope 冻结 |
| OD-09 规范化摘要 | `snapshot_canonicalization`、`snapshot_digest`、排除集 | 规范化 profile、域分离字符串、摘要输入范围未定 | 字段外形可建议，算法常量不能冒充决定 | 阻止 Submitted digest 正式冻结 |
| OD-12 批处理 | `plan_body` 批组/数组、Request 关联 | 能否复合资源/目标、批失败边界 | 可只允许单对象候选设计 | 阻止 content 基数冻结 |
| OD-16 provisional candidate | `target.kind`、`candidate_ref` 与 `resource_id` 条件 | 未登记候选字段/是否预建 Resource | 可定义 union 草案，具体值待定 | 阻止 target 条件冻结 |
| OD-05 D8 有效期 | Decision `not_after`、Request 记录窗口 | 必填是否显式、是否存在无到期形式、恢复窗口 | 可要求人工填明确值而不默认天数 | 阻止 approved 分支生产冻结 |
| OD-10 再申请/累计 | Request 关联字段、Decision 累计上限、Ledger 引用 | 哪些关联必需、累计增量如何表达 | 可设可选关联数组，语义无法完成 | 阻止 Request/累计额度正式冻结 |
| OD-11 人工确认形式 | `authentication_evidence_refs`、`decided_by`/reason | 逐字确认、UI 证据、签名/回执形态；本文件“approved/rejected 都要求证据引用”是待审设计建议 | 可留引用字段，具体结构和确认强度未定 | 阻止认证证据正式冻结 |
| OD-13 免费/未知费用 | Request `requested_limits.cost`、Decision `granted_limits.cost` | Request 未知可保留；approved 必须可执行硬限额，unknown 本身不足。所有者仍须决定未知费用如何查清、证明免费、给保守上限、允许限额审批或阻断 | 可保留 Request `kind=unknown`；不能把 unknown 放入有效 approved 费用限额；不决定所有未知费用操作一律允许/禁止 | 阻止费用对象与 approved 费用上限正式冻结 |
| OD-14 登录/凭据范围 | Request/Decision scope、actor/auth 引用 | 何种 secret/交互登录字段、权限范围 | 可只存引用/声明，正式结构待定 | 阻止身份/认证子结构冻结 |
| OD-18 可信批准渠道 | `decided_by`、auth evidence、Decision 生成入口 | 如何验证 approved 与 rejected 的决定确为所有者、证据格式/强度/撤销权；引用不等于认证 | 可保留声明和 opaque ref；两种决定均要求证据引用是设计建议，不能生产 | **阻止任何生产批准边界冻结** |
| OD-21 Secret/账户身份 | scope/plan body 的 account/principal/permission | 哪级身份稳定、轮换规则 | 可要求稳定标识字段，编码未定 | 阻止涉及认证账户的字段冻结 |
| OD-04 单次/多次执行 | Request/Decision 限额、后续 Permit | max executions 结构/累计政策 | 可候选整数，不默认 1 为政策 | 阻止 granted limits 正式冻结 |
| OD-06 撤销效果 | Revocation `effective_at`/position、既有和后续 Permit、Attempt 阶段 | 明确保留待决：撤销前已签发 Permit、已签发但尚未开始、已开始/在途操作、撤销后新 Permit 的处置；是否允许只读对账 | 可明确 Revocation 独立追加、不覆盖 Decision、先后由协调器决定；不得从事件推导自动取消/继续或只影响未来 | 阻止撤销→执行联动及生效规则冻结 |
| OD-08 持久化 | `recorded_at/by`、`coordination_position`、唯一性 | 采用何协调域/幂等/顺序表示 | Schema 可保留不透明位置，不能宣称单调 | 阻止 C 保证及 Revocation 顺序正式冻结 |
| OD-17 计量/费用/0-RTT | requested/granted limits、protocol evidence、花费字段 | 精确单位、预留/释放、未知费用如何满足硬限额、0-RTT 证据格式；approved 不得用 unknown 当费用上限 | 可保留 Request unknown 与 tagged fields；不擅自决定未知费用操作的全部允许/禁止规则 | 阻止 limits/费用/协议执行字段冻结 |

**设计判断：** OD-01/02/03/09/12/16 影响共享 Plan Content 与 Submitted digest；OD-05/10/11/13/14/18/21 影响 Approval 记录/证据；OD-04/06/08/17 影响限额与 Revocation 协调接口。Request 可以保留明确 `unknown` 事实，approved 的费用/额度硬限额却不能用 unknown 代替；撤销可以保留独立事件和协调位置，但其对各类 Permit/操作阶段的最终处置仍由 OD-06 决定。“未决”不能被 Schema 默认转换成 approved、zero、false、now、自动取消或不相交。

## 7. 反例压力测试

以下不是实际运行结果，而是设计级预期；本轮没有新增/运行测试代码。

| # | 反例 | JSON Schema 能做什么 | B 跨对象验证器能做什么 | C 协调/运行时必须做什么 |
| ---: | --- | --- | --- | --- |
| 1 | Draft 修改后仍携带旧摘要 | Draft 可禁止权威 `snapshot_digest`；若允许预览字段也只能是派生/易失 | 如读取显示摘要，重算并标失效 | 提交时不复制旧摘要，生成新 Submitted snapshot |
| 2 | Submitted 内容改变但摘要未变 | 只能验类型/hex | 重算 canonical digest 并拒绝；查版本/前驱 | 禁止原地覆盖不可变记录；审计保留原快照 |
| 3 | Request 绑定错误 Revision/version/digest | 验 binding 结构 | 查 Revision 存在、自洽、摘要匹配；不能自行修正 | 请求登记与引用查询同一稳定快照；冲突拒绝 |
| 4 | 同 Request 同时有 approved/rejected | Schema 分别允许单一决定 | 在完整 decisions 快照发现 >1 条并拒绝 | 持久原子唯一最终决定；重放同意图返回原记录 |
| 5 | Revocation 试图覆盖 Decision | Schema 无覆盖字段，类型分开 | 查原 Decision 未变、approved 且事件独立追加；不能由新事件推断已签发 Permit 自动取消 | 存储仅追加，禁止 UPDATE/DELETE 原决定；撤销权限受控；对有 Permit/在途操作的处理按 OD-06 尚未决定 |
| 6 | `decided_by` 伪造所有者 | 只能验 actor 字符串/结构 | 若批准人名单/认证证据可查，可检查引用与资格 | 可信认证渠道签发/接收决定；Schema 和普通验证器无法证明字符串来源 |
| 7 | 同 ID、不同 `schema_version` 混淆记录 | 各 Schema 只接受自己的 const 版本 | 输出不兼容/版本冲突；不能把两格式当两业务事实 | 注册表以 record_type/ID 防冲突；未知版本 Fail-Closed；迁移显式 |
| 8 | 费用用 JSON 浮点数或 approved 用 unknown 冒充硬限额 | 拒绝浮点；approved 的 granted_limits 结构必须引用可执行费用边界，`kind=unknown` 不满足 | 校验十进制 grammar、币种/单位、上限和非未知硬限额；不能补精度或把 unknown 变零 | 精确存储/计算；按人工批准的已知硬限额预留/对账。未知费用如何获准仍由 OD-13/17 决定，不能自动允许或禁止所有相关操作 |
| 9 | 用 `recorded_at` 推断撤销早于 Permit | 只能验日期格式 | 检查原因/证据字段，不用时间文本决定线性顺序；先后不自动等于取消/继续 | 协调器分配/比较 `coordination_position`；无法确定先后不能假定安全顺序。先后确定后，对既有已签发 Permit、未开始、在途和未来 Permit 的处置仍按 OD-06 |
| 10 | 旧版本验证器忽略新增安全字段 | 严格封闭版本并拒绝未知字段；未知 record_type/version 不进入旧 Schema | 对新 schema_version 走新注册器；旧验证器不得 silently accept | 发布/部署版本清单，未知版本 Fail-Closed，不能把字段留在未校验扩展袋 |

**撤销压力测试补充：** Revocation 追加成功、记录变更或协调位置可比较，仅能证明撤销事实及先后；本文件不把“已签发 Permit 自动取消”“未开始操作一定不能继续”“在途操作必然完成/中止”“未来 Permit 一律失效”写成既定结果。这四种情况及撤销前已签发 Permit 的处置均保留给 OD-06，历史审批、证据、成功调用与失败/未知事实不得被撤销追溯抹除。

## 8. 与现有架构的兼容性

### 8.1 独立文件与版本注册

**设计建议：** 新增 5 个独立的 Draft 2020-12 文件，不把 Acquisition 字段塞进 Resource、Manifest 或 Lifecycle Event，也不升级现有 10 份 Schema。候选文件位于未来 `schemas/draft/`，名字见第 2.1 节；本轮不创建它们。

未来注册至少形成两个显式字典：

- `SCHEMA_BY_TYPE`：`record_type` -> 已知 Schema/profile；
- `SUPPORTED_VERSIONS`：`(record_type, schema_version)` -> 受支持的 Schema 文件/校验器。

每个 Schema 仍用 `$id: urn:pai:schema:draft:<type>:<version>` 和 `schema_version const` 固化版本。候选映射明确为：实例 `schema_version` 的 `1.0.0-draft`（生命周期标记）对应 Schema 资源 `$id` 的数字发布号 `1.0.0`；注册表保存完整对照，不通过正则删除后缀自动推导，也不把该候选号视为已批准正式版本。现有十类 Schema 的版本文件与实例行为保持不变。遇到未知 `record_type` 或未知 `(record_type, schema_version)` 必须 Fail-Closed；不能退回旧启发式，也不能尝试“最新 Schema”猜测兼容。

### 8.2 类型识别接入顺序

建议未来修改 `tools/validate_record.py` 时采用如下逻辑；本轮仅写方案：

1. 若记录是非对象/非 JSON，保持现有 dispatch/record_not_json 失败。
2. 若对象显式含 `record_type`：只按该字段查新注册表。未知类型立即 `record_type_unknown`/unsupported；不得再运行旧字段组合检测。
3. 若对象含未知 `schema_version` 或与目标 Schema const 不符：版本失败，`schema_status=failed`，不调用业务验证。
4. 只有不含 `record_type` 的对象才走现有 `detect_record_type`；现有 10 类行为保持原样。
5. 显式 `record_type` 与字段形状冲突时，由对应 Schema 拒绝额外/缺失字段；不允许调用方用 `record_type` 把一个畸形旧对象重解释为新类型后成功。

现有 `detect_record_type` 的启发式（`validate_record.py` 106–138）继续服务历史记录；不建议为五个新类型增加更多字段组合猜测。

### 8.3 统一入口、Schema 与业务检查

未来接入顺序仍应是：

`原始 strict JSON → 显式类型/版本分派 → Draft 2020-12 Schema → Context 全量结构预检 → Acquisition 业务验证器 → 结果投影`

- Schema 失败绝不调用上下文或业务函数；基础设施执行失败不计普通业务拒绝。
- `ValidationResult` 建议继续使用现有 `valid/complete/schema_status/business_status/issues/checks/unverified`，新增业务 issue code/location；不因新对象重命名公共结果字段。
- 对于没有业务验证器或没有协调上下文的类型，应写入 `unverified` 并使 `complete=false`，不能因为 Schema 通过就返回完整验证成功。
- Schema 通过而缺少 cross-object context 时，应返回明确 `context_missing`；不生成伪造的 Revision、Decision、账本或顺序。

### 8.4 Context 预检模式

建议复用现有 `_preflight_context`、`_check_mapping_records`、`_check_list_records` 的 Fail-Closed 模式，但 Acquisition 需要独立上下文规格，不能直接套当前硬编码分支：

| 记录 | 未来可能需要的最小上下文 | 预检/业务检查 |
| --- | --- | --- |
| Draft Revision | 同 plan 的既有版本清单可选；检查版本唯一/前驱 | 单记录 Schema + 版本协调；不能要求草稿已批准 |
| Submitted Revision | 源 Draft 或 plan 版本历史、摘要 profile | 重算摘要/谱系；Schema 只验摘要对象形状 |
| Approval Request | Submitted Revision、既有 Requests/Approvals、Scope Ledger快照 | binding、范围关系、关联额度/用量；缺快照不可伪造 |
| Approval Decision | Request、绑定 Revision、认证证据/渠道、已有 Decisions | 唯一最终决定、批准人资格、范围/限额约束；真实性需外部渠道 |
| Revocation Event | 原 Approval Decision、认证证据、协调域位置 | 只可撤销 approved；与 Permit 的顺序由协调器而非预检决定；对既有/未开始/在途/未来 Permit 的效果由 OD-06，不由 Context 预检决定 |

新列表建议在 Context 预检中强制主键唯一：Requests 的 `request_id`、Decisions 的 `approval_id`、Revocations 的 `revocation_id`；同一 Request 最终决定数至多 1 还需专用业务规则，不能只靠全局 ID 唯一。Submitted Revision 可用复合键 `(plan_id, plan_version)`，Future 协调器不能靠普通列表去重代替唯一约束。

### 8.5 保持现有行为的边界

- 不改现有 10 份 Schema、不改 Comparison Policy、Lifecycle Policy、Replica/Evaluation 测试或模型。
- 新 `record_type` 不存在于旧记录，旧 `detect_record_type` 分支不应见到新对象；若测试注入未知 `record_type`，应在分派阶段拒绝而不是抛出异常。
- 没有新增业务规则时，现有 316 项检查预期保持；未来新增 tests 应独立添加，不能把旧“全部通过”当作新契约已验证。
- `additionalProperties:false` 与新版本限制是防旧验证器静默忽略字段的关键；未来升级不得为方便把根对象改为任意扩展。

## 9. 尚未解决的问题

1. **OPEN：** `record_type` 字面值、Schema 文件名、`1.0.0-draft` 正式版本号、ID 是否统一 UUIDv7、actor/recorded_by 类型枚举需设计评审确认。
2. **OPEN：** OD-09 的摘要 canonical profile、域分离字符串、排除字段和版本号尚未批准；当前只能给出形状与重算分工，不能宣称摘要算法已冻结。
3. **OPEN：** `plan_body` 的共享内容 Schema 未设计，受 OD-01/02/03/12/16 等目标/来源/多目标/候选政策影响。
4. **OPEN：** Approval 认证证据的结构/强度与可信渠道 OD-18，认证账户/凭据身份 OD-21，人工确认方式 OD-11，不能由 `decided_by` 字符串代替。本文件建议 approved/rejected 都具备证据引用，只统一设计条件，不等于渠道/主体已认证或这些 OD 已关闭。
5. **OPEN：** OD-05 的实际到期/恢复窗口、OD-10 的累计再申请、OD-13 的免费/未知费用、OD-17 的计量/预留/释放仍影响字段值和条件。Request 可以记录未知费用；approved 必须有可比较硬限额，未知费用如何转为上限/证明免费/阻断或有限批准仍未决定。
6. **OPEN：** OD-06/08 对撤销前已签发 Permit、已签发但未开始、在途及撤销后新 Permit 的最终效果、协调域、顺序不透明 token 外形和持久化实现未定；本基线只规定 Revocation 独立追加、不覆盖 Decision、先后由协调器确定，不从 Revocation 推导各操作的最终处置。
7. **IMPLEMENTATION-DEPENDENT：** 正式 Schema 需要确认 JSON Schema 版本器是否支持所用 `if/then`、`not`、`uniqueItems`、`format` 组合；本机 JsonSchema.Net 当前可用，但新增 Schema 仍需独立正反样本。
8. **DERIVED：** Schema 无法验证人类身份、摘要重算、同一 Request 的并发唯一、Revocation/Permit 线性顺序、存储不可改或真实副作用。这些限制不是本轮设计缺陷，必须在正式编写说明和测试门中标明。

## 10. 下一阶段实施建议

1. **先做设计评审，不改代码。** 请所有者/评审者重点确认本文件的 envelope、基础类型、五个 record_type、字段表、伪 Schema 条件表和 OD 依赖表。OPEN 仍不得被实现者补默认值。
2. **先冻结无政策争议的公共部分。** 若评审接受，优先冻结 `record_type + schema_version`、类型专属主键、`recorded_at/by`、严格整数版本、RFC3339、Digest object、不透明协调位置等基础类型；这些是本设计建议，不是已批准政策。
3. **按依赖逐张编写正式 Schema。** 建议顺序：Draft envelope → Submitted（待 OD-09）→ Request（待 OD-01/02/03/12/16 与 OD-10/13/14/18/21 的范围/认证结构）→ Decision（待 OD-05/10/11/13/18）→ Revocation（待 OD-06/08 协调位置）。没有关闭的 OD 只能保留明确 OPEN 占位/不批准分支，不能造默认正式值。
4. **每个新 Schema 同时写正反样本。** 至少覆盖本文件第 7 节十项压力测试、Draft 禁止权威摘要、Submitted 摘要自排除、Decision approved/rejected 条件、Revocation 独立追加、未知版本/字段 Fail-Closed；再补跨对象验证器的正确 context、缺失 context、畸形成员、重复 ID 和不修改输入测试。
5. **协调语义先于执行器实现。** 任何未来 Permit/Claim/Gate 的原子行为、唯一 winner、Revocation 顺序和范围账并发预留，必须先形成可测试的协调接口与故障注入方案；Schema 通过不能替代这些测试，更不能据此启用真实下载、上传、备份或删除。

**阶段结论：** 本基线足以让下一阶段在明确设计评审后开始编写第一批 Schema，但应在“正式冻结”之前关闭影响字段结构的 OD-01/02/03/09/12/16、OD-05/10/11/13/14/18/21，以及 Revocation 所依赖的 OD-06/08。当前没有创建 Schema，也没有声称新对象已可验证或可执行；本轮完成后只新增本设计基线文档。
