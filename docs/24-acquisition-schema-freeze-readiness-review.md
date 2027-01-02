# Personal AI Archive：AcquisitionPlan 正式 Schema 冻结准备度审查

> **STATUS: REVIEW REPORT — NOT SCHEMA FREEZE APPROVAL**
>
> 本文件是冻结准备度独立审查结论，不批准 Schema、不关闭 OD、不修改 docs/18–23、代码、测试或 D1–D12。

## 1. 审查依据与 HEAD

审查基线：

- 本地 `main` 与 GitHub `origin/main`：`826bd081e49391b50ee7af3747111430e47d6dc9`。
- 工作区在审查开始时干净；远端 `main` 经只读查询与本地 HEAD 一致。
- 审查对象：docs/18–23 全部当前行文，尤其 docs/19 的四类分层、docs/20 的字段/伪 Schema、docs/21 的 A/B/C 冻结分类、docs/22 的评审登记表、docs/23 的本轮设计决策和 OPEN OD 清单。

本文件的“可以冻结”仅指可以进入正式 Schema 设计/冻结评审，不代表已经创建、验证或启用 Schema。

## 2. 文档间一致性检查结果

| 检查项 | 结果 | 说明 |
| --- | --- | --- |
| Revision/Draft/Submitted | 一致 | docs/18、20、21 均区分可编辑 Draft、不可变 Submitted、派生拒绝投影；docs/23 A-05 再次确认 |
| 唯一最终 Decision 与 enum | 一致 | docs/18、20、21 均规定 Decision 仅 approved/rejected；最终唯一性由 B/C 保证，不是 Schema 独证 |
| 认证证据必填存在性 | 一致，按时间演进 | docs/20 提出候选；docs/21 将其列为 B 类待评审；docs/22 提供 B-01/02/03 选项；docs/23 记录所有者接受。docs/21/22 作为历史材料保留，不再表示当前未决分类 |
| Revocation 独立追加/不覆盖 | 一致 | docs/18、20、21、23 均保留；docs/23 C-07 选择先后/在途/对账原则，但明确 OD-06 仍 OPEN，不能推导自动取消全部 Permit |
| 未知费用/硬限额 | 一致 | docs/20、21、23 A-07/C-06 均要求 unknown 不作有效硬限额；具体费用标签/单位/释放仍 OPEN |
| 范围账与重复申请 | 一致 | docs/18、20、23 C-04 均保留重叠共享账、仅差集独立授信、不得复制额度 |
| 持久协调与 Claim/Gate | 一致 | docs/18、19、20、23 C-08 均要求持久原子线性化；已消费 Claim/Gate 不因租约/接管复活；具体技术仍 OPEN |
| 本地源冻结与路径 | 一致 | docs/18、20、23 C-09 均要求精确路径/身份/大小/SHA-256/传输期一致性；具体实现仍 OPEN |
| OD-23 分类 | 已纠正且一致 | docs/23 明确本轮没有完整设计选择，仅保留安全边界；docs/18 推荐不是已批准方案 |
| 规则与实现边界 | 一致 | docs/19、20、21、23 A-06 均区分 Schema/B/C；没有文档把 Schema 通过写成持久能力实现 |
| OD 状态 | 一致 | docs/23 记录设计选择但声明不关闭 OD；OD-01…23 仍按治理来源保持 OPEN，设计方向不等于技术实现/治理关闭 |

**发现：** 没有发现需要推翻现有设计的直接定义冲突。主要风险是跨文档阶段差异：docs/20–22 描述候选/评审过程，docs/23 是后置决策记录。后续读者应以 docs/23 为当前设计输入、以 OD 来源为治理状态来源，不能把 docs/21/22 的历史“待评审”字样当作仍无候选，也不能把 docs/23 的 C 选择当作 OD 已关闭。

## 3. 字段与约束四类分类

类别说明：

- **A：JSON Schema 可直接表达**的结构/静态条件。
- **B：跨记录/跨对象验证器**才能检查的关系、计算与历史一致性。
- **C：持久化协调器或受控运行时**才能保证的并发、顺序、不可逆和真实行为。
- **D：因 OD 或字段模型未定而不能冻结**的字段/语义；其中仍可能有一部分静态形状可先草拟。

同一约束可以同时跨越多个层：例如 Evidence 引用的字段存在性是 A/B，真实认证是 C，元素模型未定是 D。表中的“涉及分类”列出决定冻结所需的层，不表示 Schema 能单独保证全部。

| 字段/约束 | 涉及分类（可跨层） | 可表达层与原因 | 当前冻结判断 |
| --- | --- | --- | --- |
| `record_type` / `schema_version` / 显式分派 | A | string/const/enum、unknown 拒绝；Schema 可直接表达 | 可先冻结公共定义；最终字面值/注册实现待评审 |
| `$id` 与版本映射 | A/B | Schema 资源标识/const 是 A；注册器映射与未知组合拒绝部分 B/C | 可先冻结映射设计与注册契约；运行实现未定 |
| 领域主键、Revision 复合身份 | A/B | 字段形式是 A；全局唯一/单调/不可重用是 B/C | 字段名称/角色可冻结；UUID pattern/生成器未定 |
| `plan_version` | A/B/C | 正整数范围是 A；版本链/单调关系 B；并发分配 C | 字段边界可草拟；分配/上界和迁移仍待决定 |
| RFC3339 时间 | A/B/C | 格式是 A；事件时间关系是 B；时钟来源/可信记录是 C | 格式候选可用；精度/UTC/信任边界待评审 |
| Digest 容器 | A/B | object/algorithm/hex 是 A；重算与绑定是 B | 容器可草拟；具体 snapshot 输入是 D/C |
| RFC 8785/域分离/排除集 | D/B | 具体 profile 字段尚 OPEN，B 重算依赖版本 | Submitted/Request digest 绑定暂不能全冻结 |
| 金额精确表示/unknown 不作硬限额 | A/B/D | number 拒绝/字段形状可 A；单位/费用分支 D；账单对账 B | 抽象安全边界已选；具体费用结构不能冻 |
| `coordination_position` | C/D | token 编码/单调性/线性化是 C；具体结构待 OD-08 | 容器可预留草稿，正式字段不能冻结 |
| `recorded_at/by` | B/C | 结构是 A/B；系统真实生成/不可改是 C | 字段可草拟；可信生成/时钟/审计未实现 |
| actor declaration | A/B/C | 声明对象 A；资格/归属 B；真实身份常由 C/外部认证 | 可作声明形状，不能作认证证明 |
| `authentication_evidence_refs` 存在性 | A+B | 属性 required/minItems 是 A；B-01/02/03 已记录接受；身份/真实性需 C | 存在性可进入冻结草案；元素/渠道仍 D/C |
| `authentication_evidence_refs[]` 元素 | D/C | string/object、类型/渠道/稳定 ID 未定，非空数组不能认证 | 暂不能冻结最终元素模型 |
| Draft/Submitted stage、Decision enum、Revocation 追加边界 | A/C | enum/阶段/无覆盖字段是 A；不可变/唯一/顺序是 C | 可冻结设计边界并写 Schema 草稿；运行时保证未实现 |
| `plan_body` target/source/destination/artifacts | D | C-01/02 选择单目标与候选方向，但精确字段、版本表示、工件/candidate union 未定 | Draft/Submitted 完整 Schema 冻结阻断 |
| `plan_body` costs/path/filesystem | D | C-06/C-09 已有原则，具体标签/路径/临时实现仍 OPEN | 可用文字/草稿表示，不能正式冻结字段 |
| Snapshot canonicalization/digest | D/B/C | 需具体 OD-09 profile/字段清单，B 重算、C 防覆盖 | Submitted 正式冻结阻断 |
| Approval scope/limits/expiry | D/B | C-04/06 选原则；规范坐标、费用/额度结构、过期窗口值仍 OPEN | Request/Decision 完整 Schema 冻结阻断 |
| Approval 唯一最终 Decision | B/C | 快照去重 B，原子唯一 C | 不是 Schema A 独证；不能宣称已有实现 |
| authenticated Decision/Revocation | D/C | 存在性已选，元素/渠道/身份仍 OPEN | B 项可记录接受；正式元素/认证能力不能冻结 |
| Revocation 对既有/在途/未来 Permit 效果 | D/C | C-07 选定方向但部分撤销/取消/对账操作细节待治理/实现 | 可冻结独立追加/不覆盖；效果完备 Schema 暂不能冻结 |
| Execution/Permit/Claim/Gate/Usage | A/B/C/D | 最终字段模型未冻结 D；形状 A/B；并发唯一/线性化 C | 后续阶段；不能先冻结完整 Schema |
| local source snapshot/path capability | D/B/C | 已选路径/身份/大小/SHA/一致性要求；机制/OS 实现 OPEN | 规则可输入未来 Schema，完整上传/路径 Schema 待 OD |
| Result/Replica/恢复/验证证据 | D/B/C | OD-15/23 未完整处理；B/C 真实性和外部效果 | 后续执行阶段，不能以 Schema 通过替代实际验证 |

**结论：** 当前只有少量公共分派/容器/枚举/边界能进入 A 类正式冻结；大量关键字段为 D 类，不能因名称/形状看似简单就提前冻结。

## 4. 正式 Schema 冻结阻断项

### 4.1 必须先解决（阻断全部或对应记录正式冻结）

| 阻断项 | 影响 | 当前状态/依赖 |
| --- | --- | --- |
| Plan Content 字段级模型 | Draft/Submitted `plan_body`、Request/Decision scope | C-01/02 已选方向，但 target/source/artifact/candidate/operation/path/cost 的最终字段仍受 OD-01/02/03/12/13/14/16/17/19/20/21/22 影响；不能把 object 占位当冻结 |
| Snapshot Digest profile | Submitted digest、Request/Decision binding | OD-09 已选 RFC 8785+SHA-256+域分离原则，但 profile 版本、域字节、排除白名单仍 OPEN |
| Approval Scope/Limits | Request、Decision approved 分支、范围账 | OD-04/05/10/13/14/17/21 的规范坐标、费用/额度表示、有效期/恢复窗口仍 OPEN |
| Authentication evidence element/auth channel | Decision approved/rejected、Revocation | B 存在性已接受，但 OD-11/18/21 的元素模型、渠道、主体目录、权限、真实性、防重放未定 |
| Revocation effect + authoritative coordination fields | Revocation `coordination_position`、后续 Permit/Claim/Gate 的权威顺序字段 | C-07/C-08 选择方向；OD-06 的部分/阶段效果及 OD-08 的协调域/token/顺序实现仍 OPEN。阻断这些需要权威位置的记录，不泛化为阻断 Submitted/Request/Decision 静态结构 |
| 公共基础类型最终值规范 | 新记录共用类型；其中 `coordination_position` 仅用于明确要求权威位置的记录/字段 | UUIDv7/pattern、时间精度/时区策略、金额精确表示等需设计评审；协调位置编码仍待 OD-08，但不是所有记录的共同必填 |

### 4.2 可在 Schema 中预留但不能宣称语义已冻结

- `authentication_evidence_refs` 的非空数组容器存在性已由 B-01/02/03 接受，但元素模型必须独立 `$defs` 边界；不要把 string 固定成最终。
- `plan_body` 可以预留业务命名空间/引用占位供设计草稿，但正式 Draft/Submitted Schema 不能将任意 object 作为已冻结内容；不得让 placeholder 通过成为可授权计划。
- `coordination_position` 仅在需要权威顺序的 Revocation/后续协调记录中预留对象形状；token 编码/单调/域语义未冻结，不能宣称持久线性化已实现。Submitted 的 snapshot digest 明确排除协调顺序与未来协调元数据，Request/Decision 静态结构也不应仅因 OD-08 未关闭而整体等待。
- `granted_limits` 可保留 tagged/精确数值边界，但在 OD-13/17 决定前不得固化单位、免费/未知分支或宣称费用政策完成。
- Revocation 可保留 approval 引用/理由/证据/证据引用/记录元数据，但 partial/范围/effect/position 的最终字段需要后续版本。

### 4.3 可以留给验证器或协调器

- Digest 重算、计划摘要/版本绑定、范围关系重算、账本合计、证据归属与历史一致性交给跨对象验证 B。
- 唯一最终 Decision、唯一 Claim/Gate、原子额度预留、撤销/Permit 顺序、不可回退/租约不重发交给协调 C。
- 真实认证、实际客户端调用、内容/远端/恢复验证、费用账单对账交给外部/运行时证据；Schema 不应假装保证。

**不得误解依赖范围：** 把 OD-08 限定到权威位置字段/相关记录，不会降低 docs/23 C-08 已选的持久化、原子性、线性化、撤销/Permit 顺序、已消费 Claim/Gate 不可重发和权威状态不明即停止要求；这些仍是未来协调器的必备运行时约束。

### 4.4 可以推迟到后续执行阶段

- OD-07 的部分成功恢复细节、OD-15 的远端验证方法、OD-23 的 Result/Evidence 分层：本轮只保留安全边界，不阻断五类纯记录中的公共信封设计，但阻断任何声称完整执行/证据 Schema 的冻结。
- Execution/Permit/Claim/Gate/Usage 的完整 Schema 可在前五类记录稳定后另立阶段；C-08 的记录对象约束先进入共享设计，不要求现在就一次性冻结所有执行记录。
- 数据库/事务/锁/网络库等实现选择继续 IMPLEMENTATION-DEPENDENT；它们不是正式 JSON Schema 文件本身的字段，但不能被宣称已选定。

## 5. 推荐冻结范围

### 5.1 可进入正式冻结评审的最小集合

可以冻结的是**公共设计/定义**，不是完整五类记录：

1. A-01/02：显式 record_type/schema_version 与注册映射。
2. A-03：封闭对象、版本化变更、旧记录不追溯。
3. A-04：领域主键名称/角色和 Revision 复合身份。
4. A-05 的静态阶段/enum/追加不覆盖边界（运行时保证仍由 C 类）。
5. A-06 的分层责任和禁止投影写回边界。
6. A-07 的精确金额/拒绝浮点/unknown 不作硬限额安全边界。
7. B-01/02/03 的存在性候选已由所有者接受，可作为将来 required/minItems 的边界，但元素模型/认证能力仍 OPEN，不能单独冻结完整记录。

### 5.2 当前可以开始写的 Schema（只能作为草案/部分定义）

- 公共 envelope/`$defs` 的分派、版本、标识字符串、时间格式、Digest 容器、actor 声明、证据引用容器和错误码约定。
- Draft 的结构外壳（身份/state/timestamps/禁止摘要），但 plan_body 暂留未决引用。
- Submitted 的结构外壳和摘要对象，摘要输入/排除规则暂不冻结。
- Request/Decision 的结构层：ID、binding 对象形状、decision enum、approved/rejected 互斥条件、证据存在性候选；scope/limits/cost/elements 可暂用未决标记，不能以 any object 替代最终语义。
- Revocation 的独立记录/不覆盖/存在性结构；协调位置和撤销效果字段不冻结。

**OD-08 的依赖范围：** Request/Decision 的静态记录结构、请求绑定和 enum/条件层不需要先选定权威协调位置编码；同 Request 唯一最终决定、原子额度预留等是未来运行时 C 约束，须由协调器满足，但不要求这些静态记录新增 OD-08 token 才能编写。若某个 Request/Decision 字段被设计为记录权威协调位置，则该字段单独依赖 OD-08。Submitted 的摘要按 docs/20 排除协调顺序/未来协调元数据，因此 OD-08 不阻断 Submitted envelope 设计；完整 Submitted 仍被 OD-09 与 Plan Content 阻断。Revocation 的 `coordination_position` 明确依赖 OD-08。

### 5.3 当前必须等待 OD/字段模型、不能正式冻结的 Schema

- 完整 Draft/Submitted（Plan Content、OD-09 Snapshot Digest）。
- 完整 Request/Decision（scope/limits/cost、认证元素、OD-04/05/10/11/13/14/17/18/21）。
- 完整 Revocation（OD-06/08/11/18/21 的协调/部分范围和认证元素）。
- Execution/Permit/Claim/Gate/Usage（后续阶段；C 语义已选但字段/实现未定）。
- Result/Replica/恢复验证证据（OD-15/23 等后续决策）。

## 6. 后续阶段建议及依赖关系

1. **先完成正式冻结边界清单。** 将本文 §5.1、docs/23 A/B 决定和 docs/21 的 A/B/C 历史分类合并为“可冻结公共定义”记录；不修改 docs/18–23，新增决定记录须单独评审。
2. **按字段区分 P0 依赖，不作全局绑定。** 完整 Submitted 仍等待 OD-09 profile 与 Plan Content 字段模型；完整 Request/Decision 的业务字段仍等待 scope/limits/cost/认证相关 OD，但它们的静态结构层不把 OD-08 当作共同前置。OD-08 只阻断 Revocation `coordination_position`、后续 Permit/Claim/Gate 等需要权威顺序的字段及其完整记录冻结。
3. **按两组记录推进 Schema 设计：** Draft 与 Submitted 先冻结 envelope，再随 OD-09/Plan Content 关闭冻结完整 body/digest；Request 与 Decision 先冻结结构/条件，再随审批/费用/认证 OD 冻结业务边界。
4. **Revocation 最后冻结。** C-07/C-08 只确定安全方向，OD-06/08/18/21 的最终范围/协调/证据元素未定；不能先冻结自动取消或仅未来 Permit 的字段。
5. **随后再进入 Execution/Permit/Claim/Gate/Usage 及协调器实现。** 先实现公共 Schema/验证器和上下文预检，再实现协调原子接口/故障注入，最后才设计真实执行器；任何阶段都不能用 Schema 通过替代运行时能力。
6. **始终保留 OPEN/Safety boundary。** 任何实现者不得因为 A/B 已接受或 C 已授权方向，就把 OD 细节自行冻结或把未知费用/认证/撤销效果写成默认真理。

## 7. 明确声明

本文件是冻结准备度审查报告，不是 Schema 冻结批准，不是正式 JSON Schema，不是实现验收或生产能力声明。它没有关闭 OD-01…23、没有修改 docs/18–23、D1–D12、任何 Schema、代码、测试或真实馆藏，也没有授权任何下载、上传、账户、付费或系统操作。
