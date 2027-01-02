# Personal AI Archive：AcquisitionPlan 公共 Schema 定义冻结边界提案

> **STATUS: PUBLIC SCHEMA FREEZE BOUNDARY PROPOSAL — NOT APPROVED**
>
> 审查基线：本地与 GitHub `main` = `4f8eb868ffac54c2ddfbfd06280fa587ddae44fb`。本文只提出公共定义的冻结边界供所有者审查，不是正式 JSON Schema、完整记录冻结批准、OD 关闭或实现验收。它不修改 docs/18–24、D1–D12、Schema、代码、测试或真实馆藏。

## 1. 依据与定位

本文以以下当前文档为输入：

- docs/18：AcquisitionPlan 契约与 OD 候选；
- docs/19：A/B/C 可表达性与现有验证器分层；
- docs/20：字段、伪 Schema、费用/认证/Revocation 语义边界；
- docs/21：冻结就绪度与 OD 依赖；
- docs/22：设计评审登记表；
- docs/23：所有者已接受/授权选择的 A/B/C 设计决定及 OPEN OD 清单；
- docs/24：正式 Schema 冻结准备度审查及 OD-08 精确依赖范围。

关键前置事实：

- A-01 至 A-07、B-01 至 B-03 是已记录接受的设计决定；C-01 至 C-09 是授权选择的设计方向。
- 这些决定不是正式 Schema 或治理政策批准；OD-01 至 OD-23 仍按来源登记为 OPEN。
- docs/24 没有批准冻结；它只指出公共定义可先进入冻结评审，完整五类记录仍需字段/OD 补齐。
- 公共定义冻结必须同时满足：不扩大 docs/23、24 的决定；不关闭 OD；不把候选字段/技术写成最终；不把未来协调器/执行器能力写成已实现。

## 2. 四类边界

### 2.1 A 类：可进入公共定义冻结评审

“进入评审”不等于已经批准；下列每一项都必须由所有者接受后才成为公共冻结基线。

| ID | 可冻结的抽象定义 | 仍未确定的具体字段/技术 | Schema 不能单独保证的运行时条件 |
| --- | --- | --- | --- |
| PF-01 | `record_type` 与独立 `schema_version` 的职责分离；record type 表达语义类型，schema version 表达格式版本，业务版本不混入 | 最终类型字面值、版本号/后缀策略、错误码字符串 | 分派不能证明记录内容真实或 Schema 已完整实现 |
| PF-02 | 显式 `(record_type, schema_version) → Schema $id` 注册映射；候选 `1.0.0-draft` ↔ 资源 `1.0.0` 不靠字符串裁剪猜测 | 注册器/版本生命周期、现有十类兼容实现、最终正式版本策略 | 映射存在不代表外部验证器/协调器已注册或可信 |
| PF-03 | 未知 record_type / schema_version Fail-Closed；新类型不用字段组合启发式猜测 | 具体错误码/返回值扩展；显式 record_type 的最终优先级 | 运行时不实现检查即不能保证拒绝 |
| PF-04 | 新记录封闭字段；新增或改变约束提升 schema_version；旧记录与事实不追溯重写；旧十类保持原版本 | 是否需要受控扩展命名空间；迁移/映射记录表示 | Schema 防未知字段，但不能阻止存储层覆盖历史 |
| PF-05 | 领域主键名称/角色；Revision 业务身份为 `(acquisition_plan_id, plan_version)`；不增加平行通用 record_id | UUIDv7/最终 pattern、生成器、locator 输出格式 | 全局唯一、版本单调不复用、并发冲突检测需协调器 |
| PF-06 | Draft/Submitted 阶段职责分离；Decision 只 approved/rejected；Revocation 独立追加且不覆盖 Decision | Draft/Submitted 业务内容、Decision 授予字段、Revocation 协调/范围字段 | “不可变/唯一/不覆盖/顺序”最终由持久层与协调器保证 |
| PF-07 | 原始事实与派生投影分离；投影不得写回或覆盖原始事实 | 投影查询/缓存形式、刷新策略 | 任何查询视图正确性需实现验证，不能由 Schema 自证 |
| PF-08 | Schema（A）、跨对象验证器（B）、持久化协调/运行时（C）的职责分层 | 验证器接口、错误结构、协调协议 | 分层是契约边界，不代表 B/C 已存在 |
| PF-09 | 已知金额采用精确表示并拒绝二进制浮点；unknown 不作零、无限额度或有效硬限额 | 整数最小单位/规范十进制、币种、费用标签、免费/未知处理 | 实际金额计算、预留/核销、账单对账需 B/C |
| PF-10 | B-01/02/03 已接受的认证证据引用存在性：approved/rejected Decision、Revocation 均至少一项 `authentication_evidence_refs` | 元素是 string 还是 object，证据类型、渠道 ID、稳定 ID、签名/回执结构，真实性与强度 | 非空引用不证明真实身份、权限、渠道信任、防伪造或防重放；认证需 C/外部机制 |

### 2.2 B 类：可以建立草案，但不能冻结完整语义

以下内容可作为公共草稿/`$defs`/结构外壳，不得登记为完整、可授权记录 Schema：

- 公共 envelope：`record_type`、`schema_version`、`recorded_at/by` 的候选结构；
- 基础 `$defs`：ID 字符串/时间格式/精确数值/证据引用等可复用容器；
- actor declaration：声明对象与系统 recorded_by 分离；
- Digest 容器：`{algorithm, value}` 形状和 SHA-256/hex 候选；
- `authentication_evidence_refs` 容器：非空、唯一数组候选，元素模型留给未决 `$defs`；
- Draft/Submitted/Request/Decision/Revocation 的结构外壳：身份、阶段/enum、基础引用、禁止投影字段；
- `coordination_position` 候选容器：只用于明确需要权威位置的记录/字段。

必须保持的边界：

1. `coordination_position` 不是所有记录的共同必填字段；不能放进公共 envelope 的全局 required。
2. Request/Decision 的静态结构、请求绑定和 enum/条件层不依赖 OD-08 才能设计；同 Request 唯一决定和原子额度预留是未来 C 约束，不要求静态记录新增协调 token 才能编写。
3. Revocation 的权威 `coordination_position` 明确依赖 OD-08；Submitted digest 按 docs/20 排除协调顺序和未来协调元数据。
4. 任意 `object` 占位不能让未完成的 `plan_body` 成为可授权记录；宽松 placeholder 只能作设计草稿，旧版本不能据其宣称 valid/complete。
5. 草案 Schema 通过仅说明该草案结构通过；不代表业务记录完整有效、范围/账户/费用已批准或运行时已执行。
6. 认证证据属性存在性已有 B-01/02/03 设计输入，但元素模型/真实认证未定；不能把非空数组当成认证完成。
7. Draft 不得携带权威 snapshot digest；Submitted digest/canonicalization 规则未定前，不能冻结完整摘要语义。

### 2.3 C 类：必须等待 OD 或字段模型

| 范围 | 受影响记录/字段 | 阻塞 OD | 当前不能冻结的原因 |
| --- | --- | --- | --- |
| Plan Content | Draft/Submitted `plan_body` target/source/artifacts/destination/operation/cost/path | OD-01、02、03、12、13、14、16、17、19、20、21、22 | 单/多基数、候选 union、工件/费用/路径/凭证结构未定；C-01/02/C-06/C-09 只选原则。OD-09 不属于这些内容字段的算法依赖，另列于 Snapshot Digest 行 |
| Snapshot Digest profile | Submitted `snapshot_canonicalization/snapshot_digest`；Request/Decision binding；Execution/Permit 消费 Approval 时的授权验证链（传递） | OD-09 | RFC 8785+SHA-256+域分离原则已选，但 profile 版本、域字节、排除白名单/类型限制仍未定 |
| Approval Scope/Limits/Cost | Request `presented_scope/normalized_scope/requested_limits`；Decision `approved_scope/granted_limits/not_after` | OD-04、05、10、13、14、17、21 | 规范坐标、费用/额度/执行单位、免费/未知分支、期限/恢复窗口/累计规则未定；unknown 不能作硬限额 |
| Authentication evidence element/channel | Decision/Revocation `authentication_evidence_refs[]`、actor/auth evidence | OD-11、18、21；关联 OD-14 | B 存在性已接受，但 string/object、证据类型、渠道、稳定 ID、主体目录、权限、真实性和防重放未定 |
| Revocation effect/partial scope/coordination | Revocation `coordination_position`、范围/effect 字段；后续 Permit/Gate | OD-06、08；元素认证依赖 OD-11、18、21 | C-07 方向已选，但部分撤销/阶段处置、取消/对账、协调域/token 编码/时序实现仍 OPEN；文档必须继续不自动取消所有 Permit |
| Execution/Permit/Claim/Gate/Usage | Execution 槽、额度账本、Start Permit、Dispatch Claim、Invocation Gate、Attempt、用量记录；消费 Approval Decision 时的授权验证链 | 直接：OD-04、05、06、07、08、10、11、13、14、17、18、19、20、21、22；传递授权：OD-09 | C-08 已选安全对象/原子性/线性化/Fail-Closed 约束，但完整字段、token 编码、计量和恢复协议未定。OD-05 直接约束 Permit/Attempt 的批准有效期与恢复窗口；OD-10 直接决定重叠范围共用账本、累计授权及用量归属。若 Execution/Permit 通过 Approval Decision 消费批准，验证链必须能验证该批准绑定的 Submitted Revision 与 Snapshot Digest，因此传递依赖 OD-09；这不是 Execution 自身重新定义 digest profile，也不决定是否重复存储摘要值、引用编码或验证器实现 |
| Result/Replica/Recovery/Verification | Result/Evidence、Manifest linkage、Replica registration、恢复报告、费用/内容验证 | OD-07、15、23；D4/D6 边界不变 | OD-23 本轮没有完整选择，只保留安全边界；远端内容验证、恢复证据、UI/字段模型未定 |
| Local source/path/temporary directory | 本地源快照、规范绝对路径、解析身份、大小/SHA-256、目录/临时创建清理、TOCTOU | OD-20、22；关联 OD-19 | C-09 已选安全要求，但句柄/复制机制、Junction/Reparse/TOCTOU 防护、临时目录/清理实现与未来覆盖复合申请未定；已选要求不能降级 |

**完整 Submitted 的双重前置：** Submitted envelope 可以先设计，但其完整 Schema 只有在 Plan Content 字段模型（OD-01/02/03/12/13/14/16/17/19/20/21/22 等对应项）和 Snapshot Digest profile（OD-09）都确定后才能正式冻结。OD-09 不进入 Plan Content 字段依赖列表；Plan Content 字段确定也不代表 digest profile 已批准。

**OD-09 的传递授权依赖：** OD-09 不加入 Execution/Permit/Claim/Gate/Usage 的直接字段模型依赖列表；但当它们通过 Approval Decision 消费已批准计划时，授权验证链必须能够验证 Decision 绑定的确切 Submitted Revision 和 Snapshot Digest。该依赖属于授权验证语义的传递前置，不是 Execution 另立摘要算法/profile。是否在 Execution 记录中重复保存摘要值、如何编码引用、由哪个组件/验证器实现核验均未决定。

### 2.4 D 类：运行时责任，不属于 JSON Schema 冻结

以下要求不属于可调用 Schema 单独保证的范围，也不因不在 Schema 中而降低：

1. **跨记录摘要重算**：验证器按选定 profile 重算 Submitted digest 并核对 Request/Decision binding。
2. **Revision/Request/Decision 绑定**：验证版本、摘要、唯一最终决定、范围/限额和关联历史；快照通过不等于持久唯一。
3. **范围关系与额度账本核验**：equal/contains/partial_overlap/disjoint/unknown、累计范围账、已耗/预留/释放一致性。
4. **唯一最终 Decision**：快照去重 B + 持久原子唯一 C；并发无法由 Schema 独证。
5. **原子额度预留**：范围账/Execution 槽并发预留、消费、释放/待结算不能由 JSON 结构保证。
6. **撤销与 Permit 权威顺序**：协调器线性化，时间戳不作权威；撤销先于 Permit 阻断，Permit 先完成则进入受控边界。
7. **唯一 Dispatch Claim / Invocation Gate**：每 Permit 至多一个成功 Claim、每 Claim 至多一个成功 Gate，唯一 winner 与不可回收由 C 保证。
8. **已消费 Claim/Gate 不可重发**：崩溃、租约过期、接管/旧执行者恢复不能重新发放；未知权威状态必须停止。
9. **本地文件快照身份和传输期间一致性**：C-09 的路径/解析身份/大小/SHA-256/一致性机制必须由受控运行时执行；Schema 字段通过不等于文件未被替换。
10. **真实身份认证、权限和防重放**：非空引用不等于真实 owner、权限或渠道可信；运行时/外部认证与审计必须提供证据。
11. **远端内容验证、恢复验证和费用对账**：传输完成、内容验证、副本登记、恢复验证、账单结算为不同事实，Schema/普通验证不能相互替代。

## 3. 字段/约束与 OD 依赖矩阵

| 字段/约束 | 当前设计输入 | 可由公共定义冻结？ | 仍需 OD/字段模型 |
| --- | --- | --- | --- |
| record_type/schema_version/注册映射/未知拒绝 | docs/23 A-01/02；docs/24 PF-01–03 | 可进入公共冻结评审（需所有者接受本提案） | 最终字面值/版本策略/注册实现待设计评审 |
| 封闭字段/版本迁移/领域主键 | docs/23 A-03/04；docs/24 PF-04/05 | 可冻结抽象定义 | UUIDv7/pattern/生成器未定 |
| 阶段分离/enum/Revocation 追加不覆盖/投影分离/三层职责 | docs/23 A-05/06；docs/24 PF-06–08 | 可冻结抽象定义；仅作结构边界 | 运行时不可变/唯一/顺序/验证器/协调器未实现 |
| 精确金额/unknown 不作硬限额 | docs/23 A-07/C-06；docs/24 PF-09 | 可冻结抽象安全边界 | 费用标签/单位/免费/未知转换/释放 OD-13/17 未定 |
| B-01/02/03 证据引用存在性 | docs/23 B 类；docs/24 PF-10 | 所有者已接受，可进入公共冻结评审 | 元素/渠道/真实认证 OD-11/18/21；非空数组不是认证 |
| Draft/Submitted plan_body | docs/23 C-01/02 等 | 只能作未决草稿，不可冻结完整字段 | Plan Content 字段依赖 OD-01/02/03/12/13/14/16/17/19/20/21/22；不把 OD-09 列作内容字段共同前置 |
| Digest/canonicalization | docs/23 C-03 | 摘要容器可草稿，完整 profile 不可冻结 | OD-09 部署 profile/域/排除集未定；与 Plan Content 是完整 Submitted 的两个独立前置；Execution/Permit 通过 Approval 消费时受其传递授权依赖 |
| Request/Decision scope/limits/cost | docs/23 C-04/C-06 | 静态身份/binding/enum 可草稿；业务字段不可冻结 | OD-04/05/10/13/14/17/21 及范围字段模型未定 |
| Revocation coordination/auth | docs/23 C-07/C-08 | 独立追加/不覆盖/证据引用存在性可草稿 | OD-06/08/18/21；token/部分范围/effect 未定 |
| Execution/Permit/Claim/Gate/Usage | docs/23 C-08；docs/18 §8.3–8.4 | 安全对象/原子性/线性化要求已选，不产生完整字段 Schema | 直接字段/运行时依赖 OD-04/05/06/07/08/10/11/13/14/17/18/19/20/21/22；OD-05 影响许可/尝试的有效期和恢复窗口，OD-10 影响重叠范围账、累计授权及用量归属；通过 Approval Decision 消费时另有 OD-09 传递授权依赖，不另定义 digest profile；其余实现未定 |
| 本地源/路径/临时目录 | docs/23 C-09 | 安全要求已选，可进入未来约束设计 | OD-20/22 的具体快照/路径/TOCTOU/清理实现未定 |
| Result/Replica/恢复验证 | docs/23 OD-23 行；docs/24 | 只能保留安全边界，不可冻结完整结果 Schema | OD-07/15/23 未完整处理 |

## 4. 公共 envelope 与基础类型建议

### 4.1 公共 envelope 能否独立于完整 plan_body 冻结？

**可以冻结公共 envelope 的抽象字段/规则，不能冻结要求完整 plan_body 的 Draft/Submitted 记录 Schema。** 可冻结的 envelope 是 record_type/schema_version（及经评审的 recorded metadata/ID 规则）；plan_body 是业务内容，未定义时不得用任意 object 代替。反例：若把 plan_body 写成 `{}`/自由 object，Draft/Submitted 的合法空内容会被下游误当可提交计划；若未来再收紧字段只能发布新版本。允许把 plan_body 作为未决 `$defs`/草案引用，但正式冻结的 Draft/Submitted 必须等字段模型。

### 4.2 基础类型哪些可冻结、哪些只能是候选？

- **可冻结抽象**：字符串主键/复合身份规则、类型/版本分离、RFC3339 日期字符串格式、通用 Digest 容器形状、actor 声明与系统记录者分离、精确数值不浮点、unknown 不作硬限额。
- **只能候选**：UUIDv7 pattern/生成器、具体时间精度/UTC/时钟策略、SHA-256 的 Acquisition canonical input/profile、费用单位/标签、协调位置 token、actor 类型枚举。
- **不能冻结**：把任何未来 B/C 保证写成 Schema；例如 Digest 重算、协调顺序/原子性、身份真实性不能靠 object 形状保证。基础类型候选若未来改变可能需新 schema_version；不得改同一冻结版本。

### 4.3 认证证据数组的存在性与元素模型

- B-01/02/03 已由所有者接受的是**存在性**：approved、rejected Decision 与 Revocation 至少一项引用，并可形成非空唯一数组容器草案。
- 元素模型（string/object、证据类型、渠道、稳定证据 ID、签名/回执）仍待 OD-11/18/21；当前字符串只是 docs/20 候选，不可写成最终 type。
- 非空数组不是认证证明；真实主体、权限、防伪造/重放是 C/外部机制。改变存在性/元素模型需记录设计基线并升级所需 Schema 版本，不能静默修改旧冻结版本。

### 4.4 coordination_position 是否公共必填？

**不是。** 它不是所有记录的共同字段，公共 envelope 不得把其设为全局 required。它仅作为需要权威协调位置的 Revocation/后续 Permit/Claim/Gate 等记录的候选容器，具体编码/域/顺序依赖 OD-08；Submitted digest 明确排除协调顺序/未来协调元数据，Request/Decision 静态结构不因 OD-08 临时不能设计。反例：若把 position 放进所有记录，会迫使 Draft/Request/Decision 结构等待实现技术并污染无需该字段的记录；若用整数/时间戳提前固定，可能违背 C-08 的线性化语义。

### 4.5 五类记录结构外壳能否分批冻结？

可以分批**设计/评审**，不能把外壳草案当完整记录冻结：

- **Draft/Submitted**：可先共享 envelope/身份/阶段/禁止投影，完整 plan_body 与 digest 后置。
- **Request/Decision**：可先 ID/binding 形状、enum、approved/rejected 条件、证据存在性；scope/limits/cost/element 后置。
- **Revocation**：可先独立/不覆盖/证据引用存在性；coordination/partial effect 后置。
- Schema 的 required/condition 只有在对应字段模型和 OD 决定后才可冻结；未决字段不能以 `any` 永久隐藏。

### 4.6 即使 Schema 可表达，哪些不能冻结？

- Plan Content 的宽泛 object/单多基数未决定；
- OD-09 的 digest profile/排除字段；
- 费用标签/精确单位/unknown 转换；
- 认证引用元素/渠道/主体权限；
- coordination_position 及撤销阶段/部分范围；
- Execution/Permit/Claim/Gate/Usage 字段及运行时协调；
- Result/Replica/恢复验证证据。
这些都是“可由 Schema 表示形状但语义未批准”的内容，必须单独评审/版本化后再冻结。

## 5. 推荐冻结顺序

| 顺序 | 阶段 | 可做 | 不可做/阻断 |
| ---: | --- | --- | --- |
| 0 | 公共定义冻结评审 | 评审本提案 A 类公共抽象、docs/23 A/B 决定和 D 类职责；形成公共冻结记录 | 不关闭 OD；不创建完整记录 Schema |
| 1 | 公共 envelope/基础 `$defs` 草案 | 类型/版本/注册、封闭规则、ID/时间/Digest/证据容器的结构和正反样本草案 | 不宣称完整验证；元素/算法/值域未定 |
| 2 | Draft + Submitted 结构外壳 | 可先写身份/state/timestamps/禁止摘要；保存未决 plan_body 边界 | 完整 plan_body、OD-09 profile、Submitted digest 未定前不冻结完整记录 |
| 3 | Request + Decision 结构外壳 | 可写 binding/enum/approved-rejected 条件/证据存在性容器草案 | scope/limits/cost/证据元素/有效期/再申请未定前不冻结完整记录 |
| 4 | Revocation 结构外壳 | 可写独立/不覆盖/证据引用存在性/理由/记录元数据草案 | OD-06/08/11/18/21 的协调位置/部分范围/effect/元素未定前不冻结完整记录 |
| 5 | Execution/Permit/Claim/Gate/Usage | 只把 C-08/C-07 安全要求和对象清单纳入实现设计 | 字段模型及 OD-04/05/06/07/08/10 等直接依赖未定；通过 Approval 消费还传递依赖 OD-09 的 Submitted/Digest 验证链；协调器/数据库/事务/恢复协议未实现，不能冻结完整执行 Schema |
| 6 | Result/Replica/恢复验证证据 | 保留传输/内容/副本/恢复不同事实边界 | OD-07/15/23 未完整处理；不能冻结完整结果/验证 Schema |

**顺序原则：** 公共定义先于记录；结构层先于业务层；字段/算法/范围模型明确后才冻结；运行时保证必须在验证器/协调器实现阶段单独验收。草案通过永远不等于正式冻结。

## 6. 运行时责任边界

以下 C 类责任不得因公共 Schema 不表达而遗漏或降低：

- 跨记录摘要重算与 Revision/Request/Decision 绑定、范围关系/额度账本核验；
- 唯一最终 Decision、原子额度预留、撤销/Permit 权威顺序、唯一 Dispatch Claim/Invocation Gate；
- 已消费 Claim/Gate 不可重发、崩溃/租约过期/接管后的 Fail-Closed；
- 本地文件快照身份与传输期间内容一致性、真实身份/权限/防重放；
- 远端内容验证、恢复验证、费用/账单对账。

这些能力的实现和测试属于后续阶段；本提案只定义哪些可由 JSON Schema 结构表达、哪些必须由 B/C 承担。不得因字段不在 Schema 中就放宽 C-08/C-09 已选安全要求，也不得将未来能力描述为已经存在。

## 7. 明确声明

本文件是公共 Schema 定义冻结边界提案，**不是正式 Schema、完整记录冻结批准、OD 关闭、验证器/协调器/执行器实现或生产能力验收**。A/B/C 设计决定来自 docs/23，OD-01…23 仍保持 OPEN；公共定义是否冻结须所有者进一步审查。未修改 docs/18–24、D1–D12、任何 Schema、代码、测试或真实馆藏，也未授权任何下载、上传、账户、付费或系统操作。
