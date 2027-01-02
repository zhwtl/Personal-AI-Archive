# Personal AI Archive：AcquisitionPlan 公共 Schema 抽象定义冻结决定

> **STATUS: APPROVED — ABSTRACT PUBLIC DEFINITIONS ONLY**
>
> 本文件记录档案所有者对 AcquisitionPlan 公共 Schema 抽象定义的正式冻结决定。冻结仅限 PF-01 至 PF-10 的抽象定义及本文明确写出的边界；不批准完整记录 Schema、不关闭 OD、不修改 D1–D12。

## 1. 决策状态与摘要

| 项目 | 记录 |
| --- | --- |
| 决策主体 | 档案所有者 |
| 决定依据 | 所有者在 ChatGPT 对话中明确决定接受 docs/25 中 PF-01 至 PF-10 的公共定义抽象冻结建议 |
| 决定日期 | **2027-01-02（UTC+08:00）**，取自本次实际系统日期，不补造时刻或会议证据 |
| 审查基线 | docs/25 及此前 docs/23、24；提交依据为本地/远端 `37afa0fb28dfd019ccf240fc08306f832954511f` |
| 冻结范围 | PF-01 至 PF-10 的抽象公共定义及明确安全边界 |
| 未冻结范围 | 完整五类记录 Schema、业务字段模型、OD 决策、具体实现与运行时能力 |
| 效力 | 正式设计冻结决定；非正式 JSON Schema、非实现验收、非 D1–D12 变更 |

本决定没有其他会议、外部审批人或签名证据；依据仅为所有者本次明确决定及其所接受的 docs/25 文本。

## 2. 决策背景与依据

- docs/23 记录了所有者已接受 A-01 至 A-07、B-01 至 B-03，以及授权选择的 C-01 至 C-09；C 类是设计方向，不是 OD 关闭或运行能力实现。
- docs/24 审查认为公共定义可进入正式冻结评审，但完整五类记录仍受字段模型、OD 和运行时责任阻断。
- docs/25 提出 PF-01 至 PF-10 的公共抽象冻结边界，明确 A 类公共定义、B 类草案、C 类等待 OD、D 类运行时责任。
- 所有者现已明确接受 docs/25 PF-01 至 PF-10 的抽象定义冻结建议。本文件将该决定记录为正式设计冻结，不扩大其范围。

## 3. 正式冻结决定：PF-01 至 PF-10

以下十项抽象定义正式冻结。

| ID | 已冻结的抽象定义 | 明确未冻结 / 不属于本决定 |
| --- | --- | --- |
| PF-01 | `record_type` 表达记录语义类型；`schema_version` 表达记录格式版本；业务版本不得混入 Schema 格式版本。两者职责分离 | 最终 record_type 字面值、版本号/后缀策略、错误码字符串；不冻结字段正文 |
| PF-02 | 使用显式 `(record_type, schema_version) → Schema $id` 映射；不通过裁剪字符串后缀或文件名猜测 Schema | 注册器实现、版本生命周期管理、现有十类接入代码、最终正式版本策略；不代表验证器已支持新类型 |
| PF-03 | 未知 `record_type` 或 `schema_version` 必须 Fail-Closed；不使用字段组合启发式猜测未知记录类型 | 具体错误码、返回值格式、显式类型优先级实现；运行时不执行检查即不能获得保证 |
| PF-04 | 新记录采用封闭字段原则；新增字段或改变既有字段约束必须通过 Schema 版本演进表达；不得追溯改写旧记录/历史事实；旧十类继续遵循原有版本体系 | 扩展命名空间、迁移实现/映射记录表示、具体版本策略；Schema 不能自行阻止存储层覆盖 |
| PF-05 | 使用各记录自己的领域主键；Revision 业务身份为 `(acquisition_plan_id, plan_version)`；不增加平行通用 `record_id` | UUIDv7、最终 pattern、ID 生成器、验证器 locator 输出格式；全局唯一/单调分配仍是协调责任 |
| PF-06 | Draft 与 Submitted 分离；Approval Decision 仅允许 `approved` 或 `rejected`；Revocation Event 独立追加，不覆盖原 Decision | 完整业务字段、Decision 授予内容、Revocation 协调/范围/effect 字段、运行时不可变/唯一/顺序实现 |
| PF-07 | 原始事实与派生投影分离；派生投影不得写回或覆盖原始事实 | 缓存、查询、刷新和投影存储实现；投影正确性仍需未来实现验证 |
| PF-08 | 明确三层职责：1) JSON Schema 负责记录结构与局部静态约束；2) 跨记录验证器负责跨对象关系/业务约束；3) 持久化协调器/运行时负责并发、原子操作、权威顺序和执行约束 | 冻结的是职责边界；不冻结具体验证器/协调器接口、错误结构或运行时协议，不代表后两层已实现 |
| PF-09 | 已知金额必须采用精确表示；禁止二进制浮点作为金额表示；`unknown` 不得解释为零费用、无限额度或有效批准硬限额 | 具体金额单位、币种、整数/规范十进制选择、计量方式、免费/未知转换、释放规则和费用政策；不表示费用账本或实际费用验证已实现 |
| PF-10 | approved Decision 至少一项 `authentication_evidence_refs`；rejected Decision 至少一项；Revocation Event 至少一项。冻结的是引用存在性要求 | 引用元素最终是 string 还是 object、证据类型、渠道 ID、稳定证据 ID、签名/回执结构、主体真实性、权限、渠道可信、防伪造与防重放；非空引用不等于认证已经完成 |

**冻结解释：** PF-10 的数组容器可据抽象存在性进入 Schema 草案，但元素模型仍 OPEN；PF-09 的精确/非浮点/unknown 不作硬限额是安全边界，不是费用业务政策或账本实现。

## 4. 冻结边界与明确排除项

本决定不表示以下事项已经确定：

1. OD-01 至 OD-23 仍全部保持 OPEN；本文件不关闭、重开或修改任何 OD 状态。
2. Plan Content 完整字段模型未冻结；target/source/artifacts/candidate/destination/operation/path/cost 的具体字段、基数与条件仍待 OD/字段模型评审。
3. Snapshot Digest profile 仍受 OD-09 阻断；RFC 8785+SHA-256+域分离只是已选方向，profile 版本、域字节、排除白名单和类型限制未定。
4. Approval Scope、Limits、Cost 完整字段模型未冻结；规范坐标、费用/额度单位、免费/未知处理、恢复窗口和累计上限未定。
5. Authentication Evidence 元素模型和真实认证渠道未冻结；非空数组只约束存在性，不能证明主体/权限/渠道真实性或防重放。
6. Revocation 的权威 `coordination_position`、部分/定向撤销、effect、取消/对账细节仍未冻结；OD-06/08/11/18/21 相关边界继续 OPEN。
7. Execution、Permit、Claim、Gate、Usage 的完整字段 Schema 未冻结。C-08 已选持久、原子、线性化、Fail-Closed 等安全约束，但具体数据库/事务/锁/token/恢复协议未定。
8. Result、Replica、Recovery、Verification 的完整 Schema 未冻结；OD-07/15/23 的恢复、验证、证据和展示边界仍未完整处理。
9. 本地源快照、规范路径、实际解析身份、大小/SHA-256/传输期一致性是已选安全要求；其具体复制/句柄机制、Windows Junction/Reparse Point/TOCTOU 防护、临时目录与清理实现仍 OPEN，不能降级已选要求。
10. 验证器、协调器、持久化层和执行器均未实现；本冻结不代表任何运行时/真实资源能力已经存在。

### 4.1 OD-09 传递授权依赖仍保留

OD-09 不属于 Plan Content 字段模型的直接依赖；但 Execution/Permit 通过 Approval Decision 消费批准时，授权验证链必须能够验证该决定绑定的 Submitted Revision 和 Snapshot Digest。该关系是 OD-09 的**传递授权依赖**，不是 Execution 重新定义一套 digest profile。是否在 Execution 记录重复保存摘要值、如何编码引用、由哪个验证器实现仍未决定。

## 5. OPEN OD 状态

本文件不更新治理登记，OD-01、OD-02、OD-03、OD-04、OD-05、OD-06、OD-07、OD-08、OD-09、OD-10、OD-11、OD-12、OD-13、OD-14、OD-15、OD-16、OD-17、OD-18、OD-19、OD-20、OD-21、OD-22、OD-23 均保持原状态 OPEN。

docs/23 的设计原则/方向不因本次抽象冻结自动升级为 OD 决策；OD-23 仍为未完整评审，只保留传输/内容/可靠副本的安全边界。任何 OD 关闭须另循治理流程，本文件不提供关闭依据。

## 6. 对后续 Schema 设计工作的约束

1. 后续公共 `$defs`、envelope、记录 Schema 草案和正式 Schema 设计必须以 PF-01 至 PF-10 为已冻结输入，不得静默改写其抽象含义。
2. 可继续为公共 envelope、基础类型、五类记录结构外壳编写设计草案；草案不得被表述为完整记录冻结或已通过业务完整验证。
3. 完整 Draft/Submitted 仍需 Plan Content 字段模型和 Snapshot Digest profile；完整 Request/Decision 仍需 Scope/Limits/Cost/认证元素等字段模型；完整 Revocation 仍需协调位置/范围/effect/认证元素边界。
4. Schema 只承担 A 类结构/局部约束；B 类跨对象验证和 C 类持久化协调/运行时约束不得因本冻结被降低或误称实现。
5. 任何未来实现不得用“本文件已 APPROVED”宣称为完整 Schema 已批准、OD 已关闭、真实身份已认证或资源操作已授权。

## 7. 版本演进与变更控制

- 本次冻结的 PF-01 至 PF-10 抽象定义不得在后续文档、Schema 草案或实现中被静默修改、删除或重新解释。
- 若后续发现必须变更任一冻结定义，须提出明确变更理由、影响范围、与旧定义的兼容性分析、对 existing records/versions 的影响，并取得所有者审批。
- 具体记录 Schema 的版本升级按 PF-04 与未来确定的版本策略执行；未获批准的具体版本号、字段名、错误码、元素模型和技术实现不得从本冻结推导为已确定。
- 对 PF-10 元素模型/PF-09 金额政策/PF-06 撤销效果等的 OPEN 变更，不得借“实现需要”反向修改抽象定义；须分别通过设计和 OD 治理流程。

## 8. 与 docs/23、24、25 的关系

| 文档 | 关系 |
| --- | --- |
| docs/23 | 提供 A/B/C 设计决定与 OPEN OD 输入；本文件不修改其设计依据或 OD 状态 |
| docs/24 | 提供冻结准备度审查与 OD/字段阻断分析；本文件只接受 docs/25 PF-01–10，不把 docs/24 报告本身当 Schema 批准 |
| docs/25 | 提出 PF-01–10 公共抽象冻结建议；本次所有者决定正式接受并冻结这十项抽象定义 |
| 本文件 | **APPROVED — ABSTRACT PUBLIC DEFINITIONS ONLY**；记录的冻结范围严格限于 PF-01–10 与明确排除项 |

本决定日期：**2027-01-02（UTC+08:00）**。本文件不修改 docs/18–25、D1–D12、任何 JSON Schema、Python 代码、测试或真实馆藏；不授权任何真实下载、上传、账号、付费或系统操作。它不代表 AcquisitionPlan 完整 Schema 已创建或生产能力已实现。
