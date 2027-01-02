# Personal AI Archive：AcquisitionPlan Schema 冻结就绪度

> **STATUS: FREEZE-READINESS ANALYSIS — NOT APPROVAL**
>
> 基准提交：`e4fc3f7fdf9912cffa620111efe82fe2f169d436`。本文只判断 `docs/18`–`docs/20` 中哪些设计已经具备冻结条件，不批准 OD、不创建正式 Schema、不修改验证器或协调器。

## 1. 判定方法与范围

冻结不是把候选字符串写入 JSON Schema 文件，而是确认：字段、值和条件在可预见政策选择下不需要破坏性改变；跨对象验证职责清楚；未来协调器能按该形状生成和保存事实。

本文分类：

- **A 类：可独立冻结。** 不依赖未关闭 OD，不间接决定政策，语义和字段边界已明确，未来可兼容扩展。
- **B 类：已有明确设计候选，但仍需所有者/设计评审或保留未决边界。** 可以形成基础结构、草稿和正反样本，但候选尚未批准，或值域、生成规则、运行时保证、最终业务条件仍开放；不能把候选或整记录宣称为独立冻结。
- **C 类：必须等待 OD。** 字段含义、基数、条件或有效边界会随政策决定改变；提前冻结会迫使破坏性升级、错误接受或把开放政策写死。

判定“可以冻结”不等于已经得到所有者批准；它是冻结就绪度结论。每条结论引用第五轮契约、可表达性分析或设计基线中的依据。

## 2. A/B/C 冻结分类

### 2.1 A 类：可独立冻结的基础约定

| 设计元素 | 可冻结内容 | 依据 | 冻结时仍需说明 |
| --- | --- | --- | --- |
| 显式记录类型识别 | 新记录必须携带显式 `record_type`，不再使用字段组合启发式；未知类型 Fail-Closed | docs/20 §2.1、§8.2；docs/19 §4 | 这是分派设计，不代表记录语义已被 Schema 全部验证 |
| 独立 `schema_version` | 格式版本与业务版本、记录类型分离；每版本用 const 固化 | docs/20 §2.1、§2.4 | 不规定业务计划版本或 OD 有效期 |
| 五类候选类型名与独立文件边界 | Draft、Submitted、Request、Decision、Revocation 作为五种记录语义；固定字符串可进入冻结评审 | docs/20 §2.1 | 字符串仍是设计候选；冻结后才变成正式类型名 |
| 注册映射规则 | `(record_type, schema_version)` 唯一映射到 `$id`/Schema；实例 `1.0.0-draft` 对应资源 `1.0.0`；未知组合拒绝；不靠删后缀推导 | docs/20 §2.1、§8.1 | 数字发布号不是政策批准号；现有十类不改 |
| 封闭对象与兼容策略 | 新记录 `additionalProperties:false`；新增/变更字段提升 schema_version；旧事实不追溯重写 | docs/20 §2.4、§8.1 | Schema 防静默忽略，持久层仍须保证旧记录不可改 |
| 记录身份不与 format version 混同 | 领域主键属于业务事实；schema_version 只是格式版本；同一 record_type+ID 的不兼容版本应冲突，非两个事实 | docs/20 §2.2、§3.1、§8.1 | 具体 UUID 实现、迁移映射仍见 B |
| 五类记录的领域主键名称 | `acquisition_plan_id` 逻辑身份、`(acquisition_plan_id, plan_version)` 修订身份、`request_id`、`approval_id`、`revocation_id` 各自承担明确角色 | docs/18 §3–§5；docs/20 §2.2、§4 | 字段名为设计基线；ID 值格式见 B |
| Draft/Submitted 阶段分离 | Draft 可编辑且不授权；Submitted 是独立不可变封存记录，拒绝不改变其 stage | docs/18 §4.1、§7.1；docs/20 §4.1–4.2 | “不可变”运行时保证仍是 C，不是 Schema 自证 |
| Decision 的静态枚举边界 | 只允许 `approved`、`rejected`；撤销、过期、失效不能写入该枚举 | docs/18 §5、§7.2；docs/20 §4.4 | approved 政策字段仍为 C；认证证据引用必填候选属于 B 类待评审，元素模型与认证能力仍为 C |
| Revocation 是独立追加事实 | 独立类型/ID，不提供覆盖 Decision 的字段；不追溯抹除历史事实 | docs/18 §5.2；docs/20 §4.5 | 对 Permit/在途/未来操作的效果仅可保留“先后由协调器确定”，实质政策属 C/OD-06 |
| 派生投影不得成为原始字段 | Request pending、Revision rejected projection、Effective Authorization、Execution 状态、余额等不写回权威事实 | docs/18 §5.3、§7；docs/20 §2.3 | 查询缓存若存在必须可重算，不属于冻结事实 Schema |
| 不把 Schema 通过当运行时保证 | 原子唯一、顺序、人工真实性、物理效果分别由验证器/协调器/外部证据承担 | docs/19 §4；docs/20 §8.3 | 是分层原则，不是某个 JSON 文件可执行保证 |

### 2.2 B 类：可先实现基础结构，必须保留 OPEN 边界

| 设计元素 | 现在可以冻结的基础结构 | 必须保留 OPEN 的部分 | 依赖/风险 |
| --- | --- | --- | --- |
| Envelope 审计元数据 | `recorded_at: date-time`、`recorded_by` 对象及与决定/提交 actor 分离 | 可信生成主体、时钟、实例身份、审计留存和防伪；具体 actor 类型枚举 | OD-08 协调、OD-18 身份；Schema 只验结构 |
| 领域 ID 的抽象类型 | 所有主键为非空字符串、类型前缀不同、跨引用使用同一字段 | 是否统一 UUIDv7、大小写、pattern、生成器、耗尽/冲突 | docs/20 的 UUIDv7 只是设计建议；可先冻结“字符串主键”而不能宣称最终 pattern |
| `plan_version` | 正整数候选、同一 plan_id 内单调不复用、建议安全整数上界 | 分配器、并发编号、耗尽/迁移、OD-08；上界是否采用 MAX_SAFE | 字段/边界可先实现；分配与持久唯一性不在 Schema |
| RFC3339 时间 | string + date-time 格式、系统时间建议 UTC；各事件时间字段分离 | 来源时间/系统时间信任、精度、允许偏差、时钟真实性 | Schema 验格式，不能验顺序或真实性 |
| Digest 容器 | `{algorithm, value}` 对象、算法 const/hex pattern 的结构可早期冻结 | SHA-256/规范化/域分离/排除集由 OD-09 决定前，不能冻结 `snapshot_digest` 的输入语义 | 通用容器 A/B；Submitted 摘要 C |
| 精确金额无浮点原则 | 已知金额候选为整数最小单位或规范十进制字符串；拒绝 number 浮点值 | OD-13/17 的最终单位、是否允许十进制、免费/未知/预估/实际标签和硬限额分支 | 可冻结“不用浮点/未知不充当上限”的安全结构，不可冻结完整 approved 费用结构 |
| `coordination_position` 容器 | 可预留对象 `{ordering_domain, position, profile_version}` 的结构边界 | OD-08 的 token 编码/单调/线性化；OD-06 对既有 Permit/各阶段的效果；跨域迁移 | 在决定前不能用整数 sequence 或时间戳把它写死；Revocation 正式冻结属 C |
| `actor declaration` | 可冻结“声明对象与系统 recorded_by 分离”、需要 identity 字段 | OD-18/21 的认证主体、渠道、角色/权限枚举、证据类型 | 声明不是认证事实 |
| 最终决定的认证证据引用存在性 | docs/20 已提出 approved Decision、rejected Decision 与 Revocation Event 均至少携带一项 `authentication_evidence_refs`；可据此形成顶层 required/minItems 草稿和评审材料 | 候选尚未获得正式批准，OD-11/18/21 未关闭，未来评审可能改变必填约定；因此不能列为不依赖 OPEN OD 的独立冻结项 | B 类已有候选、待设计评审；若改变约定必须记录基线修订与 Schema 兼容影响。只约束“有引用”，不选择元素结构、渠道、强度或真实性 |
| `authentication_evidence_refs` 容器 | docs/20 候选结构为 property name、非空且无重复的数组；可先以命名 `$defs` 边界保留每个引用元素 | 元素继续用 string 还是 object、是否含证据类型/渠道/稳定 ID、引用目标与完整性，均依赖 OD-11/18/21；不能把当前 string array 写成永久最终元素类型 | 可先编写/评审非空数组容器草稿；不能把存在性或当前元素模型独立冻结，元素结构和验证能力保留 OPEN，改变元素结构可能需新版本 |
| Schema 兼容/注册代码边界 | 新 `record_type` 先于旧启发式、显式 `(type,version)` 查表、未知版本拒绝、旧十类保持 | 具体 Python 类型、返回值扩展、共享 `$defs` 加载方式 | 可先形成公共基础定义；正式接入要测试，不得把未实现称已支持 |
| JSON Schema 静态条件 | approved 缺范围/限额/到期即失败；rejected 禁止授予字段；Revocation 无覆盖字段 | 认证证据格式、approved 费用硬限额最终分支、scope/limit 结构 | 这些条件可开始写草稿/正反样本，但整记录未必冻结 |

### 2.3 C 类：必须等待 OD 的设计

| 设计范围 | 对应 OD | 受影响的记录/字段 | 提前冻结的风险 | 重新评审条件 |
| --- | --- | --- | --- | --- |
| Plan Content target/source/artifacts | OD-01、02、03、12、16 | Draft/Submitted `plan_body`、Request/Decision scope、后续 Execution | 单/多资源、来源、目标、批处理、候选的数组基数和 union 改变；宽松 object 会掩盖缺失语义 | 所有者确认基数、目标/来源结构、候选是否可批准及批处理 |
| 完整 snapshot canonicalization | OD-09 | Submitted `snapshot_canonicalization`、`snapshot_digest`；Approval Request `plan_binding.snapshot_digest` | 排除字段、域分离、profile 版本改变会使旧摘要不可重现或错误绑定 | OD-09 冻结规范输入、域分离/版本、排除集 |
| 审批有效期/使用窗口 | OD-05 | Request limits、Decision `not_after`、权限投影 | 是否必须显式到期、允许无到期形式/恢复窗口不明；提前默认日期会越权 | 所有者裁定 D8 审批有效期/恢复规则，字段可仍由人显式填值 |
| 再申请/累计授权 | OD-10 | Request related IDs/previous entitlement、Decision 累计上限、Scope Ledger | 新 Request ID 可绕过旧额度；是否需要累计增量字段/关联基数未定 | 裁定同范围重审、重叠/续期/累计账 |
| 认证证据引用元素模型、人工确认与认证能力 | OD-11、18、21；相关 OD-14 | Decision/Revocation `authentication_evidence_refs[]` 的元素结构、证据类型/渠道/稳定 ID；`decided_by`、`revoked_by`、角色权限；证据真实性与防重放 | “至少有一项引用”的既有候选已在 B 类保留但不独立冻结；把 string/object 元素或强度写死可能阻碍签名、回执或稳定证据 ID；非空数组不能证明证据真实、渠道可信、主体有权或未被重放 | OD-11/18/21 决定元素模型、渠道、证据格式/强度、主体目录与防重放；这些决定前不得把引用形状宣布为最终或生产可用。若必填存在性本身被改，记录基线变更/兼容性影响 |
| 费用/额度/硬限额 | OD-13、17、04 | Request `requested_limits`、Decision `granted_limits`、费用/执行/字节/重试单位 | unknown 不能当硬限额，但直接用整数 minor/固定枚举会与 OD-17 计量/预留/费用模型冲突 | 裁定未知/免费处理、精确金额/单位、计量、预留/释放；approved 必须仍具有可执行界限 |
| 撤销效果与协调位置 | OD-06、08；身份见 OD-18 | Revocation `effective_at/coordination_position`、后续 Permit/Attempt；未来部分范围字段 | OD-06 可能区分已有 Permit、尚未开始、在途、后续及只读对账；OD-08 决定 token/协调域；冻结“只影响未来”或固定整数序号会固化错误政策 | 裁定四类操作效果、持久协调语义/顺序表示后再冻结 Revocation 正式记录 |
| 0-RTT/协议证据 | OD-17、相关路径/凭据 OD-21/22 | 后续 Permit/Gate/Attempt 协议模式、外部防重放证据 | 先冻结布尔/字符串模式可能无法承载服务端证明/降级；客户端至多一次不等于服务端一次 | 决定允许模式、证据标准与运行时强制；不属于本批五类纯记录全部字段，但影响共享基础 |
| 覆盖/本地源/文件系统能力 | OD-19、20、22（影响 plan_body、scope 和后续执行） | Plan content operation/path/filesystem; Request/Decision scope | 普通上传、覆盖、备份、本地源/symlink 路径边界会改变字段 union 和条件必填 | 对应 OD 关闭或明确只允许某子集 |

### 2.4 认证证据的三层边界

| 层次 | docs/20 已有结论（候选，非批准） | 冻结判断 | 不能被误认为 |
| --- | --- | --- | --- |
| 1. 是否要求最终人工决定携带引用 | docs/20 已提出 approved Decision、rejected Decision 都必须至少有一项 `authentication_evidence_refs`，Revocation Event 也有对应必填候选；并说明两种最终决定都需保留可核验链 | **B 类：已有明确候选、待所有者/设计评审。** 可以据此形成顶层 required/minItems 草稿和评审材料，但相关 OD 未关闭且候选可能被改变，不能认定不依赖 OPEN OD 的独立冻结项。改变时须记录基线修订和兼容影响 | 已独立冻结/已批准认证政策；或“尚无任何候选结论” |
| 2. 证据引用的字段结构 | docs/20 候选为非空、无重复字符串数组，并明确具体结构/渠道/证据 ID 仍待 OD-11/18/21 | **B 容器 / C 元素。** 属性名、数组/minItems 的抽象容器可先草拟；元素用 string/object、证据类型、渠道标识、稳定 ID、完整性引用仍依赖 OD，不得永久写死 | 数组容器通过即引用有效；元素最终是字符串已批准 |
| 3. 证据真实性与认证能力 | docs/20 明确引用不证明渠道可信、证据真实或主体有权，OD-11/18/21 未关闭 | **C 类：** 如何验证真实证据、可信渠道、决定主体、权限、防伪造/重放依赖 OD 和运行时机制；Schema 只验形状/非空 | 非空数组能认证所有者、能防程序自批或能关闭 OD-18 |

## 3. 五类记录逐项冻结判断

### 3.1 Draft Revision

| 项目 | 结论 |
| --- | --- |
| 可以冻结的字段 | `record_type`、`schema_version`、`acquisition_plan_id`、正整数 `plan_version`、`revision_state=const draft`、`created_at/recorded_at/recorded_by`、可选 `supersedes_plan_version/change_summary`；禁止权威 `snapshot_digest` 与派生状态字段；`additionalProperties:false` |
| 暂时不能冻结的字段 | `plan_body` 的完整内容、目标/来源/工件/目标位置/费用/路径/网络/代码能力的精确基数与条件；OD-01/02/03/09 对最终 plan profile 的上下文、OD-12/13/14/16/17/19/20/21/22 中影响内容者 |
| 可以编写的 Schema 范围 | Envelope、身份字段、Draft约束、拒绝 digest/投影/未知字段的结构壳；共享基础约束与正反样本可直接开始 |
| 不能正式冻结的范围 | 不能把 `plan_body` 写成任意开放 object 后宣称 Draft 完整可验证；不能用宽松 schema 掩盖尚未决定的政策字段 |
| 依赖 OD | OD-01/02/03/12/16 是核心；OD-09 影响最终 plan profile；费用/路径/覆盖等按域依赖其他 OD |

**判断：B/C。** Draft 的 envelope 可先冻结，整张 Draft 记录不能正式冻结。必须先定义 Content profile，才能写好 plan_body；即便 Draft 不计算权威摘要，提交后的 Submitted 会冻结相同内容，因此不能独立忽略 OD-09 的影响。

### 3.2 Submitted Revision

| 项目 | 结论 |
| --- | --- |
| 可以冻结的字段 | 独立 `record_type`、`schema_version`、复合身份、`revision_state=const submitted`、提交者声明、提交时间、recorded 元数据、不可写回的状态投影边界 |
| 暂时不能冻结的字段 | `snapshot_canonicalization` 的算法/域分离/排除集；`snapshot_digest` 的输入和重算规则；`plan_body` 完整内容；提交者认证是否/如何入证据 |
| 可以编写的 Schema 范围 | Envelope、摘要对象的暂定形状、禁止自引用的设计说明、正反样本草案、版本/不可变性测试规格 |
| 不能正式冻结的范围 | 不能在没有 OD-09 时冻结 digest 字段的完整语义，也不能在没有 plan content 时把 Submitted 标为完整冻结 |
| 依赖 OD | OD-09；OD-01/02/03/12/16 及 plan_body 的 OD 依赖 |

**判断：B/C。** 可先冻结 Submitted envelope/身份/字段分离；正式冻结须等待 OD-09 和完整内容 profile。即使 Schema 接受摘要对象，也需验证器重算和协调器防覆盖。

### 3.3 Approval Request

| 项目 | 结论 |
| --- | --- |
| 可以冻结的字段 | 显式类型/版本、`request_id`、`requested_at/recorded_at/recorded_by`、`requester` 声明、幂等键形状、`plan_binding` 的抽象结构、请求不可变/无状态投影、关联引用数组的可选占位（边界见 B） |
| 暂时不能冻结的字段 | 完整 `presented_scope/normalized_scope`、`requested_limits` 的费用/计数单位/基数、关联旧批准/累计用量结构、request_reason 的开放枚举、认证/账户身份字段 |
| 可以编写的 Schema 范围 | Request envelope、binding 结构、幂等键/关联字段的可选结构、未知费用标签的申请侧形状、基础必填/禁止字段 |
| 不能正式冻结的范围 | 不能把 scope 或 limits 写成无约束 object；不能预先固定累计/再申请政策或把 unknown 费用定义为可批准硬限额 |
| 依赖 OD | OD-01/02/03/09/10/12/13/14/16/17/18/21；OD-05 影响请求窗口 |

**判断：B/C。** 结构层可开始；完整正式 Schema 等待范围/额度/认证和再申请规则。

### 3.4 Approval Decision

| 项目 | 结论 |
| --- | --- |
| 可以独立冻结的字段 | `approval_id`、唯一 `request_id`、decision enum、decided_at/by 与系统 recorded 元数据的分离、approved/rejected 互斥条件、禁止撤销/过期作为原始 Decision 状态 |
| 已有候选但待评审的字段 | docs/20 已提出 approved 与 rejected 都必须具备至少一项 `authentication_evidence_refs`；可编写顶层 required/minItems 草稿，但候选未批准、相关 OD 未关闭，属于 B 类，不加入独立冻结集合 |
| 暂时不能冻结的字段 | `authentication_evidence_refs[]` 的元素模型（string 只是 docs/20 候选）、证据类型/渠道标识/稳定 ID、证据强度和验证机制；`approved_scope`、`granted_limits`、费用硬限额、`not_after` 值域/窗口政策、reason/evidence 条件 |
| 可以编写的 Schema 范围 | Decision envelope、enum、基本 if/then（approved 必须有三类授予字段、rejected 禁止授予）、将认证证据属性作为顶层必填非空数组的候选草稿，以及把元素保留为未决 `$defs` 引用/结构边界的反例草案 |
| 不能正式冻结的范围 | 不能冻结“approved 的 unknown 费用可授权”、不能把 opaque evidence strings 宣称为认证、不能把固定默认天数/额度写死 |
| 依赖 OD | OD-04/05/10/11/13/14/17/18/21；范围外形依赖 OD-01/02/03/12/16 |

**判断：B 待评审存在性 / B 容器边界 / C 元素与认证能力。** docs/20 已经提出 approved 与 rejected 都必带认证证据引用，因此不能描述为“尚无约定”；它是待批准的设计基线候选。顶层 required/minItems 可形成冻结评审材料，但相关 OD 未关闭且评审可能改变约定，不属于严格 A 类独立冻结项。引用数组的具体元素结构和真实性验证仍须 OD-11/18/21。若最终设计评审不采纳两者均必填，或某个 OD 要求改变必填约定，必须显式修订基线、说明兼容/迁移影响，不能静默更改。approved 必须有可执行硬限额仍按 docs/20 保持；未知仅可留在 Request 材料，有限费用形态待 OD-13/17。

### 3.5 Revocation Event

| 项目 | 结论 |
| --- | --- |
| 可以独立冻结的字段 | 独立 `revocation_id`、引用 `approval_id`、无覆盖 Decision 字段、追加/不可变语义、撤销主体声明、理由/证据引用、recorded 元数据 |
| 已有候选但待评审的字段 | docs/20 已提出 Revocation 至少携带一项 `authentication_evidence_refs`；可形成顶层 required/minItems 草稿，但候选未批准、OD-11/18/21 未关闭，属于 B 类，不加入独立冻结集合 |
| 暂时不能冻结的字段 | `authentication_evidence_refs[]` 的元素模型、证据类型/渠道/稳定 ID、真实性和权限验证（OD-11/18/21）；`coordination_position` 具体编码/协调域（OD-08）、生效时间/是否可证、撤销范围/是否部分或定向及操作效果（OD-06） |
| 可以编写的 Schema 范围 | Revocation envelope、独立类型与禁止覆盖、reason/evidence 引用边界、将认证证据作为顶层必填非空数组的候选草稿、把元素结构保留为未决边界；正反样本与不可追加覆盖测试规格 |
| 不能正式冻结的范围 | 不能冻结“只影响未来 Permit”或默认 cancel 所有既有 Permit；不能在 OD-06 前用固定 whole-approval scope 封死未来部分撤销/分阶段处置 |
| 依赖 OD | OD-06、08、11、18、21；协调位置与执行效果相关 OD-17 |

**判断：B 待评审存在性 / B 容器边界 / C 元素、认证与撤销效果。** 独立追加/不覆盖事实可先冻结；docs/20 的认证证据必填候选可形成顶层结构草案，但相关 OD 未关闭且候选可能改变，不等于独立冻结、已批准或已认证。元素结构和真实性依赖 OD-11/18/21；协调位置、部分/分阶段范围和具体撤销效果等仍待 OD-06/08。Revocation 表结构必须先服务“撤销事实”，不能先写“取消所有已签发 Permit 的状态机”。

## 4. 公共基础类型能力矩阵

| 元素 | 字段结构已明确？ | 值规范已明确？ | 生成/验证规则已明确？ | 运行时保障已明确？ | 冻结分类 |
| --- | --- | --- | --- | --- | --- |
| `record_type` | 是，explicit discriminator | 候选字面值，非已批准 | 注册/未知拒绝规则明确，代码未实现 | 类型不是认证，运行时只分派 | A（字段/规则）；值名需设计确认 |
| `schema_version` | 是，string const | 候选 `1.0.0-draft` | 每版本对应 Schema，未实现注册 | 版本管理不保证内容真实性 | A/B |
| 注册映射 | 是，映射表 | 候选 1.0.0 ↔ 1.0.0-draft | 未知类型/版本 Fail-Closed 设计明确；验证器未接入 | 注册器/协调器未实现 | A/B |
| 领域主键 | 是，字段名/角色明确 | 前缀/UUIDv7 只是候选 | 生成器/pattern/唯一性规则部分建议 | 无持久唯一、冲突检测实现 | A（字段名）；B（值/生成） |
| UUIDv7 | 候选类型 | 未批准 | 生成/单调/冲突未定 | 无生成器 | B（不能冻结完整 pattern） |
| `plan_version` | 是，正整数候选 | 单调不复用，上界建议 | 分配/并发冲突未定 | 无协调器 | A/B（字段边界）；C 分布式保证 |
| RFC3339 时间 | 是，date-time | 时区/UTC/精度建议 | 格式可验证，来源/顺序规则未定 | 无可信时钟/持久时间实现 | B |
| SHA-256 Digest | 是，对象形状 | 算法/hex 明确为建议 | 摘要输入/排除/域分离未定 | 无 CRC/hash 实现绑定 | B（容器）；C（snapshot） |
| RFC 8785 | 提案推荐 | OD-09 未关闭，profile/排除集未定 | 仅现有 Manifest 子集实现可参考 | 不能直接证明任意新快照 | C（snapshot canonicalization） |
| 精确金额/货币 | 是，integer 或 canonical decimal 建议 | OD-13/17 单位/精度/分支未定 | 浮点拒绝/硬限额语义可写部分 | 无费用账本/验证器 | B/C；approved 费用硬限额 C |
| `coordination_position` | 候选对象结构 | 不透明 token、单调语义未定 | OD-08 无实现；B 不可比较 | 无协调器/顺序存储 | C（正式冻结需 OD-06/08） |
| `recorded_at/by` | 是，结构建议 | 系统生成建议 | 时区/主体真实性未定 | 无受控入口 | B |
| actor declaration | 是，声明对象 | identity/type/role 值域未定 | 无认证渠道/权限目录 | 字符串声明不能防伪 | B/C（认证/账户需 OD） |
| `authentication_evidence_refs` | 候选为非空唯一数组；docs/20 已提出 approved/rejected Decision 与 Revocation 均至少一项，仍待设计批准 | 当前字符串元素只是候选；对象/证据类型/渠道/稳定 ID 依赖 OD-11/18/21 | Schema 可验属性存在、数组/非空/唯一等容器规则；不可验证签名/回执/主体权限/防重放 | 无认证渠道或证据验证器；非空数组不等于已认证 | 存在性/容器 B（已有候选待评审）；元素模型/真实性 C；不属于严格 A 类 |

**结论：** 这四列不能合并。字段结构明确只说明可以画 JSON 形状；值规范、生成/验证和运行时保证分别由 Schema、B、C 承担。当前最稳妥的可冻结集合是前两列已经稳定的通用壳、分派/注册规则及记录边界，不是全部核心字段。

## 5. 最小可行推进顺序与依赖回答

### 5.1 是否可以先创建公共 `$defs`

可以，但只能先作为**设计草案共享定义**或未来 Schema 的内部 `$defs`，不能把它当作完整可验证记录。可先汇总：

- `record_type`、`schema_version` const 的基础约束；
- 类型专属 ID 的字符串/前缀抽象约束（UUIDv7 若未批准，不把末位 pattern 当政策）；
- RFC3339、Digest 容器、记录 actor 声明、非空 evidence reference 的结构；
- 未知字段/类型/版本拒绝、不可写派生字段的共同规则。

不建议先把共同文件作为未定义的远程引用：当前 `_schema_check` 只提交一个 SchemaPath，外部 `$ref` 解析与资源注册需后续实现；最小推进可以先在各 Schema 草稿内联同一组 `$defs`，共享加载方式留待工具评审。

### 5.2 是否可以先编写 Draft Revision Schema

可以编写 Draft 的**共享 envelope/身份/不可变边界草稿**，不能正式冻结完整 Draft Schema。可先写：

`record_type/schema_version → acquisition_plan_id/plan_version → state=draft → timestamps/recorded_by → forbid digest/projection → additionalProperties:false`

这部分独立于 OD-01/02/03/12/16。含 `plan_body` 的根 Schema 必须等 content profile；若先用 `plan_body: {type:"object"}` 占位，会使空/任意对象通过并让旧版本看似可用，不建议正式发布。

### 5.3 Draft 的 `plan_body` 是否必须等待 OD-01/02/03/12/16

是。它们直接改变 `plan_body` 中 target/source/artifact/target-location/批处理的基数、union、条件必填和含义。可以先冻结**字段容器名**及 envelope，但不能把 plan_body 的具体约束写成任意 object 或提前选单一目标/多目标。OD-09 对 digest 的规范化输入还会影响 Submitted 与 Draft→Submitted 快照复制，不能把 plan_body 字段当作与摘要无关。

### 5.4 是否可以先冻结 Submitted 的 envelope，但暂缓摘要规则

可以。先冻结记录类型/版本、复合身份、state=submitted、提交主体声明、时间、recorded 元数据、禁止写回状态/覆盖字段；摘要对象先只保留候选结构，`snapshot_canonicalization/snapshot_digest` 的完整 profile 等 OD-09。此时可以写静态形状/正反样本草稿，但不能宣称 Submitted 完整冻结，也不能让旧 envelope 被当作未校验摘要的授权基础。

### 5.5 Request 和 Decision 能否拆成结构层与业务约束层

可以，且建议这样推进：

- **结构层可先做：** 独立 record type/ID、revision binding 对象形状、decision enum、approved 必须有授予字段/rejected 禁止授予字段、记录主体声明、封闭字段；按 docs/20 已有候选中，可把 approved/rejected Decision 的 `authentication_evidence_refs` 写成 B 类顶层必填非空数组草稿，并把元素形状保留为 `$defs` 未决边界。Revocation 同一候选存在性也在其草稿中同步。
- **存在性属于待评审 B 类，不等于独立冻结、结构最终或认证完成：** docs/20 已提出两个最终 Decision 分支和 Revocation 都必须有证据引用，但它是待批准的设计基线且相关 OD 未关闭；不能列入严格 A 类独立冻结集合。元素继续用字符串还是对象，是否有类型/渠道/稳定 ID，以及证据真实/权限/防重放仍依赖 OD-11/18/21。若评审改变必填约定，必须记录基线变更和兼容影响。
- **业务约束必须等待：** scope 规范化/关系与累计、额度硬限和费用形式、有效期政策、认证渠道/证据强度/元素结构、再申请关联、批准人权限、未知费用的最终处理。
- 不能把业务约束缺失当成“结构层已冻结完整”：应标明哪些条件仍是 OPEN，不能用空 object/`anyOf: [true]` 让它成为可授权记录。Request 和 Decision 的最终 Schema 必须成对评审依赖。

### 5.6 Revocation 是否必须等待 OD-06/08 才能正式冻结

其**语义不变量**可以立即冻结：追加、不覆盖 Decision、历史不抹除、先后由协调器确定。其**完整正式 Schema 字段集**不能现在冻结：

- OD-06 决定撤销前已签发 Permit、尚未开始、在途和未来 Permit 的处置；可能决定是否需要事件内范围/生效边界或仅由协调器处理；
- OD-08 决定协调域、顺序 token 和线性化实现；
- OD-18/21 决定认证证据引用元素、真实认证能力与主体身份；不得因此把 docs/20 已提出的“至少一项引用”候选说成从未形成。该存在性是 B 类已有候选待设计评审，不属于独立冻结项，元素/验证能力继续 OPEN；
- 因此可以先实现开放 envelope/禁止覆盖的设计草稿，不能把“只影响未来 Permit”或自动取消写进正式 Schema。

### 5.7 是否有比 Docs20 五类顺序更合理的顺序

有：按依赖**成组**而不是单文件串行：

1. **阶段 0：** 公共分派/版本/封闭规则/ID 容器/精确数值/字段分离等基础定义与正反样本设计。
2. **阶段 1：** Draft + Submitted 作为一对，先 envelope，后在 OD-01/02/03/12/16 与 OD-09 明确后冻结 content/digest。
3. **阶段 2：** Request + Decision 作为一对，先结构/条件壳，后范围/额度/认证/费用 OPEN 关闭再冻结。
4. **阶段 3：** Revocation 正式 Schema，先保留独立追加不变量，随后等待 OD-06/08/18 等边界；不能比 Decision 更早冻结生效语义。
5. **阶段 4：** 才进入 Permit/Claim/Gate/Usage 与协调器验证，不能把五类纯记录完成当作生产执行器就绪。

这个顺序比“先完成 Revocation 再等审批”更安全，因为 Revocation 没有 Decision/身份/协调依赖时只能冻结弱结构，不能形成可执行模型。

## 6. 反例压力测试

| # | 如果过早冻结 | 风险 | 避免方法 |
| ---: | --- | --- | --- |
| 1 | 先冻结基础类型，后续 OD 改变值语义 | 例如把 `granted_limits.cost` 固定为整数最小单位，OD-17 可能选择不同计量/十进制/免费标签；旧 Schema 无法承载 | A 类只冻结“精确、无浮点、unknown 不当硬限额”的抽象规则；具体单位/标签保留 B/C 并版本化 |
| 2 | 用宽松 `plan_body: object` 代替未定义内容 | 任意空/恶意内容通过 Schema，旧验证器返回 valid+complete（若无 unverified），后续严格化成为破坏性变化 | 先冻结 envelope/禁止摘要等壳；不得正式发布宽松根；plan_body profile 等 OD 后以明确版本冻结 |
| 3 | 先冻结 Decision 的证据元素，却发现认证证据结构需改变 | docs/20 已有“至少一项引用”的顶层候选；但相关 OD 未关闭，候选仍需评审，OD-18 可能需要签名对象、渠道回执或稳定证据 ID；当前字符串元素不够，改变元素 $defs 会破坏旧记录 | 将存在性列为 B 类已有候选，先形成草稿/冻结评审材料，但不在设计评审接受前宣称独立冻结；非空数组容器可草拟，引用元素和真实认证保留 OPEN |
| 4 | 先冻结费用类型，OD-17 计量方式不兼容 | 费用可能是精确货币、配额单位、未知/免费/延迟账单；用 number/单一单位会导致精度和余额错误 | 只用整数/规范十进制候选表达精确金额；费用 tagged union/硬限额分支等 OD-13/17；Request unknown 与 approved hard cap 分开 |
| 5 | 先冻结 Revocation，OD-06 要求部分撤销/分阶段处置 | 只写整批准 Revocation 可能无法表达目标/已签发 Permit/在途阶段；或误写自动取消状态 | 冻结“追加、不覆盖、历史不抹除”原则；字段形态、范围/效果与协调位置等 OD-06/08 后再定 |
| 6 | 先冻结 Submitted，OD-09 改变摘要排除集 | 旧 digest 包含/排除字段不同，摘要无法重算；批准摘要与 Permit 绑定失效，必须新版本 | 等 OD-09 冻结 canonical profile/domain/field exclusions；在等待期只冻结 envelope，摘要对象不宣称完整 |
| 7 | 新增字段复用旧 schema_version | 旧验证器忽略字段或按旧条件拒绝；批准看到的快照与执行解释不一致 | 每新增/改变条件提升 schema_version；旧版本不可追溯修改；注册表记录映射 |
| 8 | 只冻结 Schema，没有验证器/协调器能力 | 结构合法记录被误认为已批准、唯一、不可覆盖、已调用或已记账；生产安全无法实现 | 同步定义 B/C 职责、测试和故障注入；Schema complete 不等于协调器/外部事实；下一阶段先验证器/协调协议后执行器 |

**补充边界：** “可先实现基础结构”只允许共享定义/不可变记录外壳/静态形状，不代表可先运行真实批准或 Permit。任何未来的 A 类冻结都必须经过设计评审和文档版本记录；OD-01…23 仍保持 OPEN，旧十类 Schema 保持原版本。

## 7. 最终建议

### 7.1 当前可以冻结的最小设计集合

建议先冻结但不创建正式 Schema 的 A 类最小集合：

1. 显式 `record_type` + 独立 `schema_version`、未知类型/版本拒绝；
2. `(record_type, schema_version) → $id` 显式注册映射及 `1.0.0`/`1.0.0-draft` 候选对应说明；
3. 新记录封闭字段、版本变更/迁移规则、旧十类不受影响；
4. 领域主键名称/角色和 Revision 复合身份；
5. Draft/Submitted 阶段分离、Decision 仅 approved/rejected、Revocation 独立追加不覆盖；
6. 原始事实与派生投影分离，Schema/验证器/协调器三层职责；
7. 已知金额拒绝二进制浮点、unknown 不充当硬限额的安全边界。
这些是设计冻结建议而非已批准政策；其字段形状部分可先写入公共 `$defs` 草稿，完整记录 Schema 仍受 OD 依赖。

**不纳入当前 A 类最小集合：** docs/20 的“最终 Decision 与 Revocation 至少具有一项认证证据引用”是已有明确候选，但候选未批准、OD-11/18/21 未关闭且未来评审可能改变必填约定，因此只能列为 B 类待设计评审。它可以形成冻结评审材料，不能作为不依赖 OPEN OD 的独立冻结项；其元素结构、渠道、强度和真实性验证仍属于 C 类/OPEN。

### 7.2 当前可以开始编写的 Schema

- 公共 envelope/`$defs` 的草稿和正反样本设计；
- Draft 的 envelope 外壳草稿（不包含可授权 plan_body）；
- Submitted 的 envelope/静态禁止字段草稿（摘要完整规则待 OD-09）；
- Request/Decision/Revocation 的共享身份、枚举、追加/不覆盖/字段分离和静态草稿；
- Decision 的 approved/rejected 两分支与 Revocation 可按 docs/20 已有 B 类候选把 `authentication_evidence_refs` 写成顶层必填非空数组草稿；在设计评审接受前不独立冻结该存在性，引用元素只留未决 `$defs` 边界，不能把候选 string array 写成最终已批准元素模型，也不能把数组通过当作真实认证。
- 但**不能将上述任一片段登记为已完成的正式记录 Schema**，除非评审明确将其标为草稿/部分范围并防止下游把 valid 当完整能力。

### 7.3 当前必须等待 OD 的 Schema

- Draft/Submitted 完整 plan_body 与 Submitted snapshot digest；
- Request 完整范围/额度/累计/认证字段；
- Decision 完整 approved 授权边界、硬限额条件，以及 `authentication_evidence_refs[]` 的元素模型、真实/权限/防重放验证能力；
- Revocation 的协调位置、部分/分阶段范围、撤销效果联动，以及其认证证据引用的元素模型与真实认证能力；
- 未来 Permit/Claim/Gate/Usage 与执行器执行能力。

**不属于纯 C 的认证证据存在性：** docs/20 的“最终 Decision 与 Revocation 至少一项引用”是 B 类已有候选；其正式冻结等待设计评审接受，不能直接列为 C 类“尚无结论”，也不能因已有候选就列为严格 A 类。若评审接受，应在冻结记录中明确注明该存在性候选独立于元素模型评审，而元素模型/真实性仍 OPEN；是否转为冻结项及其条件以评审结论为准。若评审/OD 改变它，则重新归类并记录基线/兼容影响。

### 7.4 最先需要所有者决定的事项

按对冻结范围的阻断程度排序：

1. **OD-09**：摘要规范化/域分离/排除集，否则 Submitted 及所有 plan binding 不可冻结。
2. **OD-01/02/03/12/16**：目标/来源/工件/批处理/候选结构，否则 plan_body 与范围不能冻结。
3. **OD-18/11/21**：可信批准渠道、引用元素形式、证据强度和人工确认边界，否则 Decision/Revocation 认证引用的完整结构/验证能力不能冻结；docs/20 的存在性候选可先评审但不能当已批准认证政策。
4. **OD-13/17/04**：未知/免费费用、精确单位、硬限额与执行计量，否则 Request/Decision limits 不可冻结。
5. **OD-06/08**：撤销对既有 Permit、未开始、在途、未来 Permit 的效果与协调位置，否则 Revocation 及后续执行顺序不可冻结。
6. 其余 OD-05/07/10/14/19/20/22/23 按对应阶段补齐，不得由实现者代为默认。

**非 OD 的待批准设计评审：** 认证证据“至少一项引用”的候选来自 docs/20，不是尚未形成的 OD 建议；但它本身未获正式批准，且相关 OD 未关闭时可能改变，因此由设计评审明确接受/拒绝或暂缓，不能写成已批准政策，也不能归入严格 A 类独立冻结。

### 7.5 下一阶段工作顺序

1. 所有者逐项裁定上述阻断 OD，保留未决定项为 OPEN；
2. 评审并版本化 A 类公共设计，同时对 B 类“认证证据至少一项引用”候选作显式设计评审；建立“已冻结/待评审/等待 OD”记录，不创建生产 Schema；
3. 先草拟公共 `$defs`、acquisition ID/版本注册、封闭类型和基础正反样本；
4. 等 Plan/摘要决策后冻结 Draft+Submitted，等审批/费用/认证决策后冻结 Request+Decision，等 OD-06/08 后冻结 Revocation；
5. 再实现独立验证器/上下文预检与协调协议，最后才评估实施执行器。

**阶段结论：** 当前没有任何一条完整的五类 Acquisition 记录可以同时跨越所有 A/B/C 边界并安全地宣称“正式冻结”。可以冻结的是公共记录分派与事实边界的最小集合；认证证据“至少一项引用”是 docs/20 已有的 B 类候选，待设计评审而不能列为独立冻结；可以开始的是共享定义和结构草稿；必须等待 OD 的是会改变政策含义、金额/权限/范围、摘要语义、认证引用元素及撤销协调效果的字段。不得把本报告当作 Schema 已实现或生产能力验收。
