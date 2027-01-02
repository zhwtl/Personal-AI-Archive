# Personal AI Archive：AcquisitionPlan Envelope 与基础 `$defs` 正式设计决策

> **STATUS: APPROVED — ENVELOPE AND PRIMITIVES DESIGN DECISIONS**
>
> 本文件记录所有者已批准的公共 Envelope、基础 `$defs`、Digest 方向和首轮复用方式。它不是完整记录 Schema、OD 关闭或实现验收；所有未明确冻结的细节、OD 与运行时能力继续开放。

## 1. 决策状态与依据

| 项目 | 记录 |
| --- | --- |
| 决策主体 | 档案所有者 |
| 决定日期 | **2027-01-02（UTC+08:00）** |
| 依据 | 所有者在 ChatGPT 对话中明确批准的 RE-01 至 RE-06、RD-01 至 RD-09、Digest 候选 A 与首轮 `$defs` 复用方式 |
| 上游依据 | docs/26 已批准的 PF-01 至 PF-10；docs/27 公共 Envelope/base `$defs` 草案；docs/28 所有者评审材料 |
| 审查基线 | 本地与 GitHub `main` 形成本记录前一致为 `7e11277ba9579bc7bb2f6de8c9af15502771e143`；该 SHA 仅标识本记录形成前基线 |
| 效力边界 | 设计决定记录；非正式 JSON Schema、非完整记录冻结、非 D1–D12 修改、非运行时实现 |

本记录不补造其他会议、外部审批人或签名证据。所有决定均来自上述所有者明确批准。

## 2. 已批准的 Envelope 决定：RE-01 至 RE-06

| ID | 正式批准的决定 | 明确未冻结/不表示 |
| --- | --- | --- |
| RE-01 | 新 Acquisition 族接受五个 `record_type` 字面值：`acquisition_plan_draft`、`acquisition_plan_submitted`、`acquisition_approval_request`、`acquisition_approval_decision`、`acquisition_revocation_event` | 字面值获批不等于记录正文/业务字段已冻结；旧十类不改变 |
| RE-02 | 采用 `1.0.0-draft` 的候选风格作为 Acquisition 实例 `schema_version`；仅当 Schema 自身的记录结构、字段类型、字段含义或 Schema 约束变化时使用新的 `schema_version`。单个 AcquisitionPlan 实例的业务内容/计划约束变化不自动升级 schema_version；`plan_version` 继续标识同一 AcquisitionPlan 的不同 Revision | 正式发布/生命周期策略、错误码未冻结；业务修订不使用 schema_version；PF-01/03/04 保持 |
| RE-03 | 接受候选 URN 风格 Schema `$id`；对应候选为 `urn:pai:schema:draft:acquisition-plan-draft:1.0.0` 等，与实例 `1.0.0-draft` 显式对应 | 数字资源号不是审批号；最终 $id 命名/正式发布策略不得超出已批准候选范围；不改旧十类 |
| RE-04 | 接受显式 `(record_type, schema_version) → $id/Schema` 映射；未知、缺失或冲突映射必须 Fail-Closed；禁止通过裁剪版本后缀或文件名猜测 Schema | 注册器实现、版本生命周期代码未冻结；未知类型/版本运行时不实现拒绝仍不具备保证 |
| RE-05 | 接受根级 `recorded_at`、`recorded_by` 公共属性；`recorded_by` 是系统记录者元数据，不是人工审批者声明；`recorded_at` 是系统接收/记录时间 | Schema 不能证明系统身份或时间源真实性；与 `decided_by`/人工认证不同；可信时钟/系统审计是独立未映射运行时问题，不归入 OD-08/18/21 的直接依赖 |
| RE-06 | 各根 Schema 采用共同 Envelope 属性，`record_type/schema_version` 在根内 const，`recorded_at/by` 等基础定义通过内部 `$defs` 引用；不采用嵌套 envelope object；不依赖 `allOf` 与封闭对象组合实现公共字段继承 | 外部公共 Schema 资源/resolver、代码生成、具体 Schema 文件均未批准/实现；后续公共定义结构或约束变化才需要新 schema_version |

## 3. 已批准的 $defs 决定：RD-01 至 RD-09

接受推荐结构不等于所有字段名、pattern、枚举、嵌套形状和具体约束都已无条件冻结；下列每项保留相应 OPEN/设计细节。

| ID | 已批准结构与边界 | 明确未冻结/责任 |
| --- | --- | --- |
| RD-01 | 领域 ID 使用非空字符串；接受候选前缀思路，遵循 PF-05 的领域主键 | UUIDv7、最终 pattern、生成器、编码边界、大小写/唯一实现继续待设计；没有虚构 OD 依赖；Schema 仅验字符串/候选格式，ID 唯一/冲突/重用由 C 协调责任保证 |
| RD-02 | Revision 使用 `(acquisition_plan_id, plan_version)` 复合身份，遵循 PF-05 | 具体字段嵌套形状、整数上界和迁移策略继续待设计；版本唯一分配、单调性、不复用仍是协调器 C 责任；没有直接 OD-08 依赖归属；Schema 类型验证不替代协调分配 |
| RD-03 | 采用 RFC3339 `date-time` 字符串候选 | 精度、UTC/offset 策略、时钟可信性和最终时间策略不在本次冻结范围；Schema 只验格式，时间真实性/事件顺序/可信时钟由 B/C/运行时负责 |
| RD-04 | 接受 Digest 容器的基础设计方向；最终选择见 §4 | 完整定义仍受 OD-09 阻断；具体算法集合、编码/长度、canonical profile、域分离、输入/排除字段和测试向量未定；不得把容器通过当 digest 正确 |
| RD-05 | 接受精确金额、禁止二进制浮点、`unknown` 不得充当有效硬限额的原则，遵循 PF-09 | 不冻结统一 money DSL；整数最小单位/规范十进制、币种、单位、计量、免费/未知转换和释放规则仍待设计/OD；费用账本/精确计算/对账由 B/C/运行时 |
| RD-06 | 接受 actor declaration 候选结构 `{type, identity, role?}`；声明与系统 recorded_by 分离 | 主体类型、身份、权限、认证渠道/签名语义继续等待 OD-11/18/21/14；Schema 只验声明结构，不证明真实主体 |
| RD-07 | 接受 `authentication_evidence_refs` 为非空且唯一的数组容器；遵循 PF-10/approved/rejected Decision、Revocation 至少一项引用 | 元素最终 string/object、证据类型、渠道 ID、稳定 ID、签名回执结构、主体真实性/权限/防重放未定；非空数组不等于认证；元素语义/真实性由 B/C/外部机制 |
| RD-08 | 接受 `coordination_position` 作为仅用于需要权威位置的 Revocation/后续协调记录的局部候选；不得设为公共必填 | 编码、协调域、单调性、恢复协议由 OD-08 协商；撤销 effect/阶段处置由 OD-06；C-08 持久原子线性化/Fail-Closed要求不降级，Schema 不证明顺序 |
| RD-09 | 接受专用系统 recorded actor 候选结构（候选字段 `type: service?`、`identity: string`、`instance_id?: string`）；`recorded_by` 是系统记录者，不得解释为人工批准者或人工身份声明 | 枚举/最终字段细节、系统组件身份、实例 ID、审计防伪继续待系统身份/审计设计与运行时责任；OD-18 是人工审批渠道、OD-21 是外部 Secret/账户身份，不自动覆盖 recorded_by；Schema 不证明其可信 |

**关于“接受候选结构”：** 接受的是 docs/28 推荐的结构方向与明确边界；未批准的具体字段名、pattern、枚举、嵌套形状、上界或业务约束不得由实现者补成默认值。需要冻结具体字面结构时，应另行设计评审/决定。

## 4. Digest 正式选择：候选 A SHA-256 专用

所有者选择 **候选 A：SHA-256 专用方向**：

- `algorithm` 为 SHA-256 专用定义方向；
- 不采用开放算法字符串搭配固定 64 个十六进制值的混合设计；
- 64 个**小写十六进制字符**对应 SHA-256 的 256 bit/32 字节摘要（不是 64 bit）；
- 候选 A 只用于 SHA-256 专用字段，不能把 64 hex 长度套到其他算法。

**未冻结/仍 OPEN：**

- 这不是 OD-09 关闭；OD-09 仍决定最终算法集合、编码、canonical profile、域分离字节、输入与排除字段以及测试向量。
- RFC 8785 + SHA-256 的既有原则继续保留，不得擅自扩展或改变；候选 A 不等同于完成 snapshot canonicalization。
- 多算法候选 B 暂不采用；未来若出现第二算法或通用需求，须另行设计评审/变更，不得静默改写本次选择。
- Schema 可表达固定 SHA-256 const+64 hex；验证器仍须按 OD-09 profile 重算和绑定，Schema 通过不代表摘要正确。

## 5. $defs 首轮复用方式决定

正式采用：**首轮各根 Schema 在各文件本地内联公共 `$defs` 副本。**

理由与边界：

- 保持每个 Schema 文件自包含；
- 兼容当前 `tools/validate_record.py:_schema_check` 只传单个 SchemaPath 的工具约定；
- 不引入当前尚未具备的外部公共 Schema resolver；
- 不引入本轮不需要的生成器、构建流程或额外依赖。

这是首轮设计/实现方式决定，不代表已经生成或修改 Schema 文件。未来若维护成本增加，可另行评审“生成时合并公共定义”或“独立公共 Schema 资源 + 显式 resolver”；后两者不属于本次批准内容，也不能假定外部 `$ref` 已可解析。

## 6. 未冻结范围与 OD 状态

**正式冻结的只是：** RE-01 至 RE-06、RD-01 至 RD-09 已批准的结构方向/边界、Digest 候选 A 方向以及首轮本地 `$defs` 复用方式。

**本次明确没有冻结：**

1. 五类记录的完整字段模型；
2. Plan Content 完整字段模型；
3. Snapshot Digest 完整规范（尤其 OD-09 profile/域分离/排除字段）；
4. Approval Scope、Limits、Cost 的完整字段模型；
5. Authentication evidence 元素、渠道和真实身份验证；
6. Revocation 的协调位置编码、部分/定向撤销、effect 和运行时顺序；
7. Execution、Permit、Claim、Gate、Usage 的完整字段 Schema；
8. Result、Replica、Recovery、Verification 完整 Schema；
9. 本地源/路径/TOCTOU 防护、临时目录/清理的具体字段与实现；
10. 验证器、协调器、执行器、持久化能力的实现；
11. 最终 UUIDv7/pattern/生成器、actor 枚举、金额 DSL/单位、证据元素、协调 token、正式版本发布策略等未定具体项。

### 6.1 OD 状态

**OD-01 至 OD-23 全部继续保持 OPEN**。本文件不关闭、重开或修改任何 OD，也不将设计方向解释为 OD 决策。OD-23 仍未完整评审，只保留传输/内容/可靠副本安全边界。

特别保留：

- OD-09 不进入 Plan Content 字段模型的直接依赖；
- Execution/Permit 通过 Approval Decision 消费批准时，对 Submitted Revision/Snapshot Digest 的授权验证传递依赖仍存在；
- C-08 持久化/原子性/线性化/Fail-Closed、C-09 本地源冻结/路径安全要求不被本次决定降低。

## 7. 与 docs/26、27、28 的关系

| 文档 | 关系 |
| --- | --- |
| docs/26 | 已批准 PF-01 至 PF-10 抽象冻结；本文件不修改、重解释其边界 |
| docs/27 | 提供候选 Envelope、基础 `$defs`、Digest A/B 和复用方案；本文件记录所有者选择的具体设计决定 |
| docs/28 | 提供 RE/RD 评审材料、推荐/替代与未决边界；本文件记录所有者已批准推荐、Digest A 和首轮本地 `$defs` |
| 本文件 | **APPROVED — ENVELOPE AND PRIMITIVES DESIGN DECISIONS**；决定范围严格受 RE/RD、Digest A、§5 及本文排除项限制 |

本决定日期：**2027-01-02（UTC+08:00）**。本文件不创建正式 JSON Schema，不修改 docs/18–28、PF-01–10、OD-01–23、D1–D12、任何代码/测试/真实馆藏，也不授权任何真实下载、上传、账户、付费或系统操作。全部设计决定不等于验证器、协调器或执行器已经实现，更不代表完整 AcquisitionPlan Schema 已冻结。
