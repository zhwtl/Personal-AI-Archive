# Personal AI Archive：AcquisitionPlan 公共 Envelope 与基础 `$defs` 设计草案

> **STATUS: DESIGN DRAFT — NOT APPROVED**
>
> 基准提交：`667041d54365a28b9830ab56ee473beb8d40b205`（本地与 GitHub `main` 已核对一致）。本文件只供独立审查，不创建/修改 JSON Schema、代码、测试、验证器或协调器，不关闭 OD，不修改 docs/18–26 或 D1–D12。

## 1. 设计目标与依据

本草案以 docs/26 已正式接受的 PF-01 至 PF-10 为冻结输入，以 docs/20、23、24、25 的字段/职责/依赖分析为边界：

- PF-01/02/03：分离 `record_type` 与 `schema_version`，显式 `(record_type, schema_version) → Schema $id` 映射，未知类型/版本 Fail-Closed。
- PF-04：封闭字段、版本化修改、不追溯改写旧事实。
- PF-05：领域主键；Revision 复合身份；不增加通用 `record_id`。
- PF-06/07/08：事实/投影分离，Schema/验证器/协调运行时分层。
- PF-09：精确金额、拒绝浮点、unknown 不作硬限。
- PF-10：approved/rejected Decision 与 Revocation 至少一项认证证据引用。

目标是为公共 envelope 与可复用基础定义提出候选结构和明确边界，避免把未决字段以开放 `object` 掩盖。它不冻结完整五类记录 Schema，也不代表任何 B/C 能力已实现。

## 2. 公共 Envelope 候选结构

### 2.1 字段职责

| 字段 | 表达事实 | 语义/元数据分类 | Schema 可验证 | 不能推出 |
| --- | --- | --- | --- | --- |
| `record_type` | 记录的语义类型/记录类 | 记录语义分派 | 每 Schema 内 string const；新族建议枚举候选 | 不能证明业务内容真实、范围有效或已批准 |
| `schema_version` | 此记录格式/约束版本 | 记录格式元数据 | 每 Schema 内 string const | 不是 `plan_version`、OD 版本或批准版本 |
| `recorded_at` | 受控入口接收/记录该快照的时间 | 系统记录元数据 | RFC3339 string/date-time | 不是 `decided_at`、`occurred_at`、权威协调顺序或可信时钟证明 |
| `recorded_by` | 写入/接收该记录的受控组件或系统主体声明 | 系统记录元数据 | actor/recorder object 结构 | 不是已认证人工身份、批准人、权限证明或渠道可信证明 |

**边界：** `recorded_at/by` 与业务人物字段（`submitted_by`、`decided_by`、`revoked_by`）分开。`recorded_by` 默认面向受控服务/组件；人工声明仍由单独的 actor declaration 表示。任何身份真实性均不由 Schema 保证，OD-18/21 未关闭。

### 2.2 如何共同参与注册

已冻结规则要求显式 `(record_type, schema_version) → Schema $id` 映射。候选关系：

- `record_type` 选择语义记录类型；
- `schema_version` 选择该类型的格式版本；
- 注册表把完整键对映射到 `$id`/校验器；
- 不通过裁剪 `-draft`、解析文件名或猜“最新版本”来推导。

候选值/资源号属于 PROPOSAL/OPEN，不是批准：

| 记录候选 | `record_type` 候选值 | 实例 schema_version 候选 | $id 资源号候选 |
| --- | --- | --- | --- |
| Draft Revision | `acquisition_plan_draft` | `1.0.0-draft` | `urn:pai:schema:draft:acquisition-plan-draft:1.0.0` |
| Submitted Revision | `acquisition_plan_submitted` | `1.0.0-draft` | `urn:pai:schema:draft:acquisition-plan-submitted:1.0.0` |
| Approval Request | `acquisition_approval_request` | `1.0.0-draft` | `urn:pai:schema:draft:acquisition-approval-request:1.0.0` |
| Approval Decision | `acquisition_approval_decision` | `1.0.0-draft` | `urn:pai:schema:draft:acquisition-approval-decision:1.0.0` |
| Revocation Event | `acquisition_revocation_event` | `1.0.0-draft` | `urn:pai:schema:draft:acquisition-revocation-event:1.0.0` |

最终字面值、正式版本策略与 `$id` 命名仍 OPEN，上述仅为可审查候选。

### 2.3 Fail-Closed 与复用建议

- 未知 `record_type`、未知 `schema_version`、已知类型未知版本、mapping 指向不存在/错误 Schema 时必须拒绝，不回退到字段启发式或“最新版本”。
- 建议把 envelope 表示为每个根 Schema 的共同属性集合，而不是嵌套一个 `envelope` 子对象；`record_type`/schema_version 在各根 Schema 内是 const，`recorded_at/by` 通过内部 `$defs` 引用。
- 不建议 `allOf` 组合另一个 `additionalProperties:false` 对象作为唯一复用手段；它会与封闭根对象的额外属性语义冲突。若采用共享外部 `$defs` 资源，需显式注册 resolver/版本；当前 `_schema_check` 只接受单个 SchemaPath，不能假定外部 `$ref` 已可解析。
- 可先在各 Schema 草案内联/本地引用同一组 `$defs`；是否建立独立公共 JSON 文件是 IMPLEMENTATION/DESIGN OPEN，不是 PF-02 已冻结的实现。

## 3. 基础 `$defs` 候选矩阵

| 候选定义 | 可以确定的抽象约束 | 可提出但未批准的具体结构 | 仍待 OD/设计决定 | Schema 保证 | B/C 或协调器保证 |
| --- | --- | --- | --- | --- | --- |
| 领域 ID 字符串 | PF-05 的领域主键/角色；不增加通用 record_id | 非空 string；候选 `pai:acq/req/appr/rev:<uuid>` | UUIDv7、大小写/pattern、生成器、唯一性 | string/长度/候选 pattern | 全局唯一、生成、冲突/复用检测 |
| Revision 复合身份 | `acquisition_plan_id` + `plan_version` 业务身份 | 候选 object 或根两字段；版本严格正整数 `1..9007199254740991` | 正式字段嵌套/上界/迁移；并发版本分配 | integer/minimum/maximum；复合键结构 | 版本单调/不复用/同 plan 唯一 |
| RFC3339 时间字符串 | 使用 date-time 表示时间字段 | `type:string, format:date-time`；系统时间建议 UTC | 精度、时区/UTC 存储策略、可信时钟/事件关系 | 格式验证（helper 启用 format） | 时间真实性/顺序/时钟源 |
| Digest 候选 A：SHA-256 专用 | 摘要以算法+值表示；不得自引用；PF-09/摘要职责分界 | `{algorithm: const "SHA-256", value: 64 个小写十六进制字符}`；64 hex = 256 bit = 32 字节 | OD-09 profile/域分离/输入/排除字段；是否采用专用结构仍待评审 | object/required/const/pattern；algorithm 固定时才可把 value 固定为 64 hex | 按选定 profile 重算、绑定、版本校验 |
| Digest 候选 B：多算法通用 | 摘要以算法+值表示；不得自引用；算法与值编码/长度必须匹配 | `{algorithm: <允许算法标识>, value: <该算法编码>, encoding: <编码标识>?}` 的版本化判别结构；每个 algorithm 分支绑定自己的 value 编码/长度 | 具体算法集合、编码枚举、长度映射、profile、域分离、输入/排除字段均待 OD-09；不选定最终方案 | 若使用有限算法分支，可用 const/enum + oneOf/if-then 约束；仅 `{algorithm:string,value:string}` 不能保证匹配 | 未知算法必须拒绝；运行验证器按版本化算法 registry/规则校验 algorithm/value/encoding/length 并重算；Schema 通过不等于 digest 正确 |
| 精确金额基础表示 | PF-09：已知金额精确，禁二进制浮点，unknown 非零/非硬限 | 候选 `safe_integer` 或 `canonical_decimal_string` 定义；currency/unit 另对象 | 整数 minor/十进制选择、币种、单位/计量、免费/未知/预估/实际标签 | integer 或 pattern string；拒绝 number 浮点 | 单位一致、精确算术、余额/账单对账、费用政策 |
| actor declaration | 声明主体与系统 recorded_by 分离；身份声明不能自证 | `{type:string, identity:string}` 候选；type/role 枚举开放 | OD-14/18/21 的主体类型、角色、认证渠道/权限 | object/required/string | 真实身份、权限、签名/会话验证 |
| `authentication_evidence_refs` 容器 | PF-10 存在性：Decision approved/rejected、Revocation 至少一项；非空且不重复 | 非空唯一数组；元素可以是 string 或 object，当前未固定 | OD-11/18/21：元素类型、证据 ID/渠道/签名/回执/强度 | property required/minItems≥1/uniqueItems；不能验真实性 | 渠道可信、主体/权限、防伪造/重放；非空不代表认证 |
| `coordination_position` 候选容器 | 只用于需要权威顺序的 Revocation/后续 Permit/Claim/Gate 等，不是公共必填 | `{ordering_domain:string, position:string, profile_version:string}` 候选 | OD-08 的域/token/单调/恢复，OD-06 的阶段/部分范围效果 | object/required/nonempty string | 持久原子线性化、唯一分配、不可回退/不可重发 |
| 系统 recorded actor | recorded_by 是系统记录者声明，不冒充人工身份 | `{type:service?, identity:string}` 候选 | 系统组件身份、实例身份、认证/审计要求 | object/required/string | 受控入口/审计存储保证可信来源；Schema 不保证 |

### 3.1 Digest 容器两种候选结构

**候选 A：SHA-256 专用结构。** 若某个字段只允许 SHA-256，可草案化：

`{ "algorithm": { "const": "SHA-256" }, "value": { "type": "string", "pattern": "^[0-9a-f]{64}$" } }`

这里的 64 是 64 个十六进制字符，不是 64 bit；256 bit 等于 32 字节。此结构只适用于 SHA-256 专用字段，不能把该长度规则套到“任意 algorithm 字符串”上。是否最终采用、具体 profile/排除字段仍由 OD-09 决定；它不在本草案中冻结为正式定义。

**候选 B：支持多算法的通用结构。** 结构必须使 algorithm、value 编码和长度相互匹配，可选方向包括：

- 有限算法枚举 + 版本化判别 union（如 oneOf/if-then），每个算法分支固定 encoding 与 value pattern/长度；未知 algorithm 被拒绝。
- 若未来允许扩展算法，Schema 必须以新版本/受控 registry 列出允许分支；不能仅用开放 `algorithm:string` 与 `value:string` 声称已匹配。验证器可进一步核对算法/编码/长度并重算，但必须使用已冻结的 profile/版本。

多算法的具体算法集合、编码标识、长度/pattern、字段是否包含 encoding、未来算法扩展策略、OD-09 canonical profile/域分离字节/输入与排除字段均 OPEN。上述仅是两个候选，不选择最终方案，不把二者合并成已冻结定义。

### 3.2 金额与 unknown 的基础边界

可先定义的只是基础表示和拒绝规则：不把 JSON number/float 当金额，unknown 不是零或硬上限。不能因此提前确定 OD-13/17 的 final tagged union、免费证据、单位、舍入、释放或计量规则；A-07 是安全边界，C-06 是设计方向，不是费用政策/账本实现。

### 3.3 认证证据的两层定义

PF-10 只冻结存在性。数组容器可作为 Schema 草案；元素 `$defs` 必须是独立未决引用，不可将当前 string 候选定为最终。若未来元素改成 object，元素模型变化可能需要新的 schema_version；不能修改已冻结版本的语义。OD-11/18/21 未关闭前，Schema 通过最多说明引用数组结构通过，不能说明认证成功。

### 3.4 coordination_position 不是公共必填

它不是所有记录的共同字段。公共 envelope 仅含 record_type/schema_version/recorded_at/by 候选；coordination_position 留在需要权威顺序的记录局部定义。Submitted digest 明确排除协调顺序/未来协调元数据；Request/Decision 静态结构不因 OD-08 临时不能设计。只有 Revocation 的权威 coordination_position 及后续受控协调字段需要将其作为 OD-08 字段依赖。

## 4. 各候选定义：冻结/未决边界

| 定义 | 当前可写草案 | 不能写成正式冻结 |
| --- | --- | --- |
| record_type/schema_version | 字段职责、const 分派、显式映射、未知拒绝 | 最终字面值、正式版本号/发布/迁移策略、registry 实现 |
| recorded_at/by | date-time 和系统 actor 对象草案 | 时间精度/UTC/时钟可信、actor 枚举、实例身份、不可改存储 |
| 领域 ID/Revision identity | domain key 字段、复合身份、正整数范围候选 | UUIDv7/pattern/生成/并发唯一/最终嵌套形状 |
| 时间/actor | format/结构与分离规则 | 真实性、权限、事件顺序、可信时间 |
| Digest 候选 A/B | A：SHA-256 专用形状（algorithm const + 64 hex=32 bytes）；B：有限判别/版本化 algorithm/value/encoding/length 配套结构 | OD-09 的算法集合、编码/长度映射、canonical profile/domain separator/exclusions；单一开放 algorithm:string 不能保证长度匹配；本草案不选定 A 或 B，不冻结完整 Digest 定义 |
| 金额 | 精确表示/拒浮点/unknown 边界 | 单位/币种/标签/免费/未知处理/释放 |
| auth evidence | PF-10 存在性与数组容器草稿 | 元素 string/object、证据类型/渠道/稳定 ID/签名/回执、真实认证 |
| coordination position | 仅限需要权威位置的局部候选容器 | 公共必填、域/token 编码、顺序/恢复实现 |
| actor/auth 关系 | 声明 vs 系统记录元数据分离 | 认证渠道、主体目录/权限、防重放和审计可信性 |

## 5. 与现有十份 Schema 的兼容性

| 现有约定 | 可复用经验 | 不能自动提升为 Acquisition 公共定义 |
| --- | --- | --- |
| Draft 2020-12，`$schema` URL | 保持同一 dialect；helper 强制 Draft2020-12/format | 不修改任何现有文件或版本 |
| `$id: urn:pai:schema:draft:<type>:<release>` + 实例 `schema_version: <release>-draft` | 候选映射/资源号风格可复用 | 最终 Acquisition `$id`/正式版本策略未批准；不升级候选为已批准 |
| 根 `additionalProperties:false`、局部 `$defs` | 可沿用封闭结构/内部引用风格 | 现有十类局部定义不自动跨类型共享；外部公共 `$defs` resolver 未实现 |
| 类型专属 ID pattern（现有 UUIDv7） | 候选 `pai:...` 前缀/字符串主键思路可参考 | Acquisition 仍不得擅自冻结 UUIDv7/pattern；不同业务 ID 不能直接套用现有 regex |
| date-time 字符串、部分 Schema 的 recorded/occurred 字段 | 可复用日期格式与字段区分经验 | 具体时间精度/UTC/可信时钟和事件顺序未定 |
| Manifest 的 SHA-256/hex/RFC8785 子集 | 可参考 SHA-256 专用结构中 64 hex=32 bytes、重算/自排除经验 | Manifest 是具体 SHA-256 专用 profile，不能提升为“任意 algorithm+固定长度”的通用 Digest；路径/字段排除和 profile 应用到 Acquisition snapshot 仍由 OD-09 决定 |
| Evaluation 的 integer/canonical decimal/no float | 精确数值表示经验可复用 | 不能因此选定费用单位/标签/费用政策 |
| `tools/validate_record.py:SCHEMA_BY_TYPE` 硬编码十类、`detect_record_type` 启发式 | 新族接入可复用统一 ValidationResult/Fail-Closed 模式 | 不能继续用字段组合猜测新类型；需显式 record_type/version 分派扩展 |
| `_schema_check` 单 SchemaPath、PowerShell JsonSchema.Net helper | 可复用单个 Draft2020-12 校验器和基础设施错误处理 | 外部 `$defs` 资源注册/解析尚未实现；公共定义暂宜本地内联或待注册器设计 |
| 现有 ten schemas 的版本迁移与测试方式 | 正反样本/unittest/无回归经验 | 新类型/版本必须独立注册；旧十类行为不变，不因为草案通过就升级其版本 |

**兼容性结论：** 本草案不改现有十份 Schema、版本或帮助器。公共定义复用需要后续单独决定：本地 `$defs` 内联、生成时合并或注册外部 Schema 资源；在 resolver 支持前不假定共享文件 `$ref` 可解析。

## 6. Schema、验证器、协调器职责分界

- **JSON Schema（A）**：拒未知字段、验证 record_type/schema_version 分派、静态 required/const、string/date-time 格式；若选定 Digest 候选 A 可验 SHA-256 const+64 hex，若选定有限多算法 B 可按算法分支验编码/长度/pattern；金额拒绝浮点、PF-10 数组存在性/非空/唯一、结构条件。
- **跨记录验证器（B）**：重算 Digest profile、Revision↔Request↔Decision binding、范围关系/账本合计、证据引用元素语义/归属、历史一致性、actor/角色资格等，前提是字段模型已冻结。
- **持久化协调器/运行时（C）**：不可变/唯一最终 Decision、原子范围账/Execution 槽预留、撤销/Permit 线性化、唯一 Claim/Gate、不可重发、真实认证/防重放、本地文件一致性、远端/恢复验证和账单对账。

Envelope/基础 `$defs` 草案通过不等于 B/C 保证成立；`recorded_by`、actor declaration 或认证引用字段都不能把 C 责任转成 Schema 证明。

## 7. OD 依赖关系

| 依赖 | 影响的公共/基础定义 | 状态与边界 |
| --- | --- | --- |
| OD-09 | Digest 候选 A/B、算法集合/编码/长度匹配、canonical profile/域分离/排除集 | OPEN；SHA-256 专用与多算法通用都只是未批准候选，完整 Submitted digest 语义不能冻结；OD-09 不进入 Plan Content 直接字段依赖；Execution/Permit 经 Approval 消费时保留传递授权依赖，但不另立 profile |
| OD-05/04/10/13/14/17/21 | 精确金额/单位/限额/期限/再申请/范围/凭据/额度基础 | OPEN；PF-09 只冻结 exact/no-float/unknown boundary，不决定费用政策/单位/账本；OD-05/10 也是 Execution/Permit/Usage 相关直接字段/运行时依赖 |
| OD-11/18/21；关联 OD-14 | authentication refs 元素、actor 真实性、渠道/权限/防重放 | OPEN；只能冻结 PF-10 存在性和数组容器草案，元素/认证不能冻结 |
| OD-06/08 | coordination_position、修订/许可/操作顺序、恢复 | OPEN；只对需要权威位置的记录局部候选，不是公共 envelope 必填；C-08 持久原子线性化/Fail-Closed 要求不降级 |
| OD-01/02/03/12/16/19/20/22 | Plan Content、target/source/操作/路径/上传能力 | OPEN；不影响公共 envelope 抽象草案，但阻断完整 plan_body；C-09 路径/一致性安全要求不降级 |
| OD-07/15/23 | Result/Replica/恢复/验证 | OPEN；Result/Replica/验证完整 Schema 不能由公共 `$defs` 推导 |

**特别保持：** OD-09 不进入 Plan Content 的直接字段模型依赖；但当 Execution/Permit 通过 Approval Decision 消费已批准计划时，授权验证链必须能验证绑定的 Submitted Revision 和 Snapshot Digest。该传递授权依赖不决定 Execution 是否重复存储摘要、引用编码或验证器实现。

## 8. 推荐后续实现顺序

1. **先评审本草案**：确定候选 record_type 字面值、正式 schema_version/`$id` 策略、公共 envelope 字段名、本地 `$defs` 复用方式。当前所有候选仍是 PROPOSAL，非正式冻结。
2. **先写公共定义设计决定**：将 PF-01 至 PF-10 的已冻结抽象与候选结构对照评审，记录接受/拒绝/暂缓；不得在评审前创建正式 Schema。
3. **实现前确定公共验证策略**：先评审 Digest 候选 A SHA-256 专用或候选 B 多算法是否采用及算法/编码/长度匹配结构，再决定 B 重算如何接算法；金额精确表示如何按 OD 决定映射；证据元素如何用版本化 `$defs`；协调位置 resolver/版本边界。
4. **按记录分批：** Draft/Submitted 先 envelope，再等 Plan Content/OD-09；Request/Decision 先结构/条件，再等范围/费用/认证 OD；Revocation 最后等协调/效果/元素边界；Execution/Result 后续单独阶段。
5. **实现顺序：** Schema 公共定义/草案验证 → 跨对象验证器 → 协调原子接口/故障注入 → 最后才真实执行器。公共 Schema 通过不是业务完整或可执行授权。

## 9. 明确未批准事项

本文件未创建或修改任何 JSON Schema、外部 `$defs` 资源、验证器、协调器、执行器、测试、版本或 D1–D12。没有冻结公共 envelope、最终类型/版本字面值、UUIDv7/pattern、Digest 候选 A/B/最终算法集合/编码长度/profile、金额单位/费用政策、认证证据元素/渠道、coordination_position 编码或任何 OD。所有候选结构均须独立设计评审；本状态保持 **DESIGN DRAFT — NOT APPROVED**。
