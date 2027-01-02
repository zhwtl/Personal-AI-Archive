# Personal AI Archive：AcquisitionPlan 公共 Envelope 与基础 `$defs` 所有者评审材料

> **STATUS: OWNER REVIEW MATERIAL — NOT APPROVED**
>
> 审查依据：docs/20、docs/23、docs/24、docs/25、docs/26、docs/27。其中 docs/27 的历史依据提交为 `dfb7c43bf82eeb5d1a949273e297676c440d1423`；该 SHA 只标识 docs/27 的审查基线，不代表本文件或当前 `main` HEAD。本文件只准备所有者决策，不创建/修改 Schema、代码或测试，不关闭 OD，不改变 PF-01 至 PF-10 的已冻结抽象定义。

## 1. 评审目标与阅读约定

docs/26 已冻结 PF-01 至 PF-10 的抽象规则；docs/27 给出候选结构。本材料将候选转成所有者可以决定的选项：

- **建议（RECOMMENDATION）**：仅为本材料的推荐，不是批准。
- **替代方案**：技术上可行但取舍不同。
- **决策状态**：接受/拒绝/暂缓/要求补充，均由所有者选择；尚无预先结论。
- **受 OD 阻断**：字段或语义不能冻结，除非相关 OD 决定；设计选择不能自动关闭 OD。
- **验证/协调责任**：即使具体结构接受，也不代表 B/C 能力已实现。

## 2. 公共 Envelope 评审事项

| ID | 事项 | 推荐方案（未批准） | 替代方案/取舍 | 依据与选择理由 | 对旧记录/未来版本影响 | OD 阻断 |
| --- | --- | --- | --- | --- | --- | --- |
| RE-01 | 五种 record_type 字面值 | 接受 docs/27 候选：`acquisition_plan_draft`、`acquisition_plan_submitted`、`acquisition_approval_request`、`acquisition_approval_decision`、`acquisition_revocation_event`；显式稳定、snake_case | 加域前缀/短名/版本后缀；短名易碰撞，版本后缀混入类型 | PF-01/03；与旧十类区分，避免字段启发式；名称不表示批准 | 新记录才使用；最终确认后绑定 const，不改变旧十类 | 不受 OD 阻断；修改已冻结字面值将破坏兼容 |
| RE-02 | 实例 schema_version 策略 | 采用现有风格候选 exact `1.0.0-draft`；生命周期/发布策略待正式批准。仅当 **Schema 自身**的记录结构、字段类型、字段含义或 Schema 约束发生变化时，使用新的 `schema_version`，不复用旧版本；单个 AcquisitionPlan 实例的业务内容或计划约束变化不因此自动升级 schema_version | 日期版本、整数、无 -draft；可读性/工具兼容不同 | PF-01/03/04；已有十类使用 `0.x-draft` 风格，候选能对应现有工具；`plan_version` 继续标识同一 AcquisitionPlan 的不同 Revision | 新记录无旧迁移；Schema 自身字段/约束变化需新版本；业务内容变化由 `plan_version`/新 Revision 表达，不改变 plan_version 的职责 | 非 OD；最终正式命名/发布策略需设计决定 |
| RE-03 | 公开 Schema $id 命名 | 采用现有 URN 风格候选：`urn:pai:schema:draft:acquisition-plan-draft:1.0.0` 等；实例 `-draft` 与资源数字版本显式映射 | HTTPS URL、不同命名；可寻址性不同 | PF-02、docs/20 版本风格；与现有十份一致；不能把数字资源号视为审批号 | 旧十类不变；发布后变更影响注册/引用 | 非 OD；最终 $id 命名策略未批准 |
| RE-04 | 显式注册映射 | 冻结显式键对表 `(record_type, schema_version) → $id/Schema`；未知/缺失/冲突键 Fail-Closed；不裁剪后缀/文件名猜测 | 单一 URI、启发式字段识别；更少字段但不可靠 | PF-02/03；新类型注入不得被旧启发式误判 | 未知版本不再回退；未来版本须注册新条目 | 非 OD；注册器实现/生命周期未定 |
| RE-05 | `recorded_at` / `recorded_by` | 推荐根共同属性；`recorded_at` string date-time，`recorded_by` 专用系统记录者 actor（非人工声明）；系统生成 UTC 建议、是否实例 ID 待定 | 不记录系统元数据、复用人类 actor、使用通用字符串；审计能力较弱/身份混淆 | PF-01/08；满足审计来源与人工 decided_by 分离；一个 RFC3339 结构可复用 | 新记录要求新增两字段；旧十类不改；未来更严格 actor 结构需新版本 | 非直接 OD；结构可先评审。可信时钟属于独立时间源/运行时可信性问题；`recorded_by` 的真实性属于系统身份与审计机制问题，尚未映射到 OD-08/18/21，也不等同于人工 `decided_by` 认证；Schema 不能证明其可信 |
| RE-06 | Envelope 复用方式 | 各根 Schema 具有共同属性：record_type/schema_version 在根内 const，recorded_at/by 仅内部 `$defs` 引用；避免嵌套 envelope object 或 `allOf`+封闭对象冲突 | 外部公共 $defs、代码生成合并；见 §5 | 当前 `_schema_check` 只接受一个 SchemaPath；本地/内联对旧十类兼容 | 新类型固定；未来 Schema 定义的结构/约束变化需新的 schema_version；外部 resolver 是后续架构变更 | 非 OD；具体复用实现见 §5 待评审 |

**Envelope 结论：** 推荐接受 RE-01 至 RE-06 的设计候选后可写公共定义草案；但只有所有者明确接受某候选才成正式设计基线。未批准前，所有表和示例仍是 PROPOSAL；不得创建正式 Schema 文件。

## 3. 基础 `$defs` 评审事项

| ID | 定义 | 可依据已批准规则确定 | 推荐具体结构（未批准） | 必须等待 OD/不能冻结 | 验证/协调责任 |
| --- | --- | --- | --- | --- | --- |
| RD-01 | 领域 ID 字符串 | PF-05：领域主键/角色，不使用通用 record_id | 非空 string；候选 `pai:acq/req/appr/rev:<uuid>`；是否采用 UUIDv7/pattern 待所有者设计决定 | 非 OD 依赖：UUIDv7、最终 pattern、生成器和编码边界尚未确定，不能冻结到具体 regex；不为这些事项虚构 OD 编号 | ID 唯一/生成/冲突/重用检测 C；Schema 仅 string/候选 pattern |
| RD-02 | Revision 复合身份 | PF-05：Revision = `(acquisition_plan_id, plan_version)` | 推荐根或引用对象均使用同两字段；`plan_version` 建议严格正整数 `1..9007199254740991` | 非直接 OD-08 依赖：最终嵌套形状、整数上界、迁移和版本格式是待设计事项；版本唯一分配、单调性/不复用是协调器 C 责任，不削弱要求 | Schema 验类型/范围；版本唯一/单调/不复用/分配由协调器负责 |
| RD-03 | RFC3339 时间字符串 | PF-08：时间可作 A 形状；需与业务时间分离 | `type:string, format:date-time`；系统生成值建议 UTC `Z` | 精度、接受 offset/UTC 策略、时钟可信/事件时序 OPEN；不冻结最终时间策略 | Schema 格式；时间真实性/事件关系/可信时钟 B/C |
| RD-04 | Digest 容器 | PF-08：算法/值容器可草案；PF-09 不把未知当有效限制不代表摘要 | 见 §4 专项：候选 A SHA-256 专用或候选 B 多算法判别 | OD-09 的算法集合、编码/长度映射、canonical profile/域分离/排除集 OPEN；不能冻结完整 Digest | Schema 形态/有限分支；Validator B 重算/算法映射；C 防覆盖 |
| RD-05 | 精确金额基础表示 | PF-09：已知金额精确、禁二进制浮点、unknown 不作零/无限/硬限 | 不冻结统一 money DSL；可先候选 `safe_integer` 与 `canonical_nonnegative_decimal_string` 基础表示 | OD-13/17 决定单位/标签/免费/未知转换/释放；OD-04 决定执行相关限额；不冻结金额/费用对象最终 union | Schema 拒浮点/表示；B 精确计算/单位/账本；C 预留/核销/账单 |
| RD-06 | actor declaration | PF-08：声明者与系统 recorded_by 分离；声明不能自证 | 推荐 `{type:string, identity:string, role?:string}` 候选；type/role 值域不冻结 | OD-14/18/21 决定主体类型、身份声明、权限/认证；不冻结枚举/签名/渠道 | Schema 结构；B 可核对已定义角色；C/外部认证真实性/防伪 |
| RD-07 | `authentication_evidence_refs` | PF-10 存在性：approved/rejected Decision、Revocation 至少一项；数组容器可草案 | 推荐非空且 unique 数组；元素 `$defs/authentication_evidence_ref` 保留未决，不固定 string/object | OD-11/18/21 决定元素、类型/渠道/稳定 ID/签名回执/强度；不能冻结元素与真实认证 | Schema 存在性/非空/unique；B 元素语义（若定义）；C/外部真实性/权限/防重放 |
| RD-08 | `coordination_position` | PF-08/C-08 已选持久原子/线性化/Fail-Closed语义；不是公共必填 | 仅在 Revocation/后续 Permit/Claim/Gate 等记录局部候选：`{ordering_domain:string, position:string, profile_version:string}` | OD-08 决定协调域/token/单调/恢复；OD-06 决定 effect/阶段处置；不冻结编码/公共必填 | Schema 结构；B 不可单独证明单调；C 分配/比较/不可重发 |
| RD-09 | 系统 recorded actor | PF-08：recorded_by 系统记录元数据不是人工身份；Schema 只验声明 | 推荐专用 `{type:service?, identity:string, instance_id?:string}` 候选；是否允许 migration/多实例待设计 | 非直接 OD-18/21：系统组件身份、实例 ID 与审计防伪是尚未映射的系统身份/审计设计和运行时责任；OD-18 是人工审批渠道，OD-21 是外部 Secret/账户身份，不自动覆盖 recorded_by；不能冻结可信身份枚举 | Schema 对象；C 受控入口/审计存储；recorded_by 不得解释为人工批准者 |

### 3.1 每项的决策分层

- **可以同意原则**：RD-01 领域主键、RD-02 复合身份、RD-03 时间格式建议、RD-04 容器结构候选、RD-05 精确/拒浮点边界、RD-06 声明与记录元数据分离、RD-07 PF-10 存在性、RD-08 C-08 语义、RD-09 系统元数据定位。
- **可现在决定但尚未批准的具体结构**：候选 pattern/字段名/数组/actor shape/根或嵌套/本地内联。建议所有者逐项接受、修改或暂缓。
- **必须等待 OD**：RD-04 的 profile/算法/排除集；RD-05 的金额/单位/计量政策；RD-06/07 的认证元素/渠道/权限/防重放；RD-08 的协调域/token。
- **尚未映射到具体 OD 的设计/运行时问题**：RD-01 的 UUIDv7/pattern/generator/编码边界；RD-02 的最终字段形状、上界/迁移和版本分配运行机制（协调器唯一性/单调/不复用责任仍保留）；RE-05 的 `recorded_at` 时间源可信性与 `recorded_by` 真实性；RD-09 的系统组件身份、实例 ID 与审计防伪。不得把这些事项无依据地归到 OD-08/18/21。
- **验证器/协调器**：字段存在/形状是 A；摘要重算/范围账/证据元素语义是 B；唯一/并发/原子/不可回发/真实认证是 C；Schema 接受不代表这些能力已完成。

## 4. Digest 专项评审

| 项目 | 候选 A：SHA-256 专用 | 候选 B：多算法通用 |
| --- | --- | --- |
| 结构 | `algorithm const SHA-256`；`value` 64 lowercase hex = 256 bit = 32 bytes | `algorithm` 允许集合；`value`/`encoding` 由版本化 algorithm 判别分支绑定；未知算法拒绝 |
| Schema 可表达性 | 简单 `const+pattern`；最直接 | 有限算法集合可用 `oneOf/if-then`；开放 `algorithm:string` 不足以约束 value 编码/长度；无限扩展需版本/registry |
| 扩展能力 | 弱：新算法需新字段/版本或另立定义 | 较好：但每个新算法仍须显式注册、encoding/length/profile；不能自动扩展 |
| 版本迁移 | 简单；从 A 到多算法可能需新结构/版本 | 结构初始复杂但可容纳多算法；错误配置风险高 |
| 验证器复杂度 | 低；验证器只需 SHA-256/profile 重算 | 高；需校验 algorithm/encoding/length/registry 并分别重算 |
| 错误配置风险 | 低，但禁止把 64hex 套用到任意 algorithm | 中/高；algorithm/encoding/value 分支不匹配、未知算法、profile 版本错配 |
| 与现有 Manifest | 最接近现有 SHA-256/64 hex 经验 | 不能直接复用 Manifest 固定 profile |

**建议（待所有者批准）：** 对 Acquisition snapshot digest 可优先考虑候选 A 的 SHA-256 专用方向，因为 docs/23 C-03 已选择 RFC 8785+SHA-256 原则；但 OD-09 的算法集合、编码/长度、canonical profile/域分离/排除字段仍 OPEN，不能由本材料冻结 A。候选 B 建议**暂缓**，除非出现第二个已批准算法或明确要求通用 Digest；如选择 B，必须先冻结算法集合及每个分支的 encoding/length，并由 B/C 验证器实现映射。无论 A/B，均不得使用“开放 algorithm + 固定 64hex”的混合定义。

## 5. 复用与实现方式比较

| 方案 | 优点 | 缺点/风险 | 当前兼容性 | 推荐 |
| --- | --- | --- | --- | --- |
| 各根 Schema 本地内联 `$defs` | 单文件自包含；现有 `_schema_check` 单 SchemaPath 可直接工作；无外部 resolver | 公共定义重复、可能漂移，需测试/评审保持同步 | **立即可兼容**，但尚非正式实现 | 首版推荐的保守方案（需所有者接受） |
| 生成时合并公共定义到各 Schema | 单一源生成多个自包含文件；运行时无外部 resolver；可校验生成物一致 | 引入生成器/构建流程/漂移测试；本轮不实现 | 可兼容当前 helper，但需后续代码设计 | 未来公共定义增多后的候选 |
| 独立公共 Schema 资源 + 显式 resolver | 单一公共资源、无重复，可独立版本化 | 当前 `_schema_check` 只传单个 SchemaPath，未注册外部资源；离线/版本/缓存/错误解析风险 | **当前不兼容，不能假定可解析** | 暂缓；需单独架构决定/工具测试 |

**建议：** 首轮公共 `$defs` 采用“经评审的本地 `$defs` 内联副本”作为可验证草案；若维护成本上升，再评审生成合并；独立公共资源须另行设计 resolver/版本注册，不能在本轮暗中假定支持。

## 6. 决策依赖关系与建议顺序

可独立作出的设计决定：

1. RE-01 五类 record_type 候选字面值；
2. RE-02/RE-03/RE-04 Schema 格式版本与 $id/注册映射候选；`schema_version` 仅随 Schema 结构/约束变化，业务 Revision 仍由 `plan_version` 表达；
3. RE-05/RE-06 envelope 字段/复用方式；
4. RD-01/02/03/06/09 的基础字段结构候选；
5. §5 的首轮本地 `$defs` 复用方式。

必须等待/联动 OD，以及尚未映射事项：

- RD-04：OD-09 决定最终 Digest 算法集合/profile 后才冻结完整定义；可先决定候选方向/评审 A/B。
- RD-05：OD-13/17/04 决定单位/费用/预留政策后才冻结金额业务字段。
- RD-06/RD-07：OD-11/18/21 决定证据元素/渠道/真实身份/权限；只可先冻结存在性/声明结构。
- RD-08：OD-06/08 决定位置编码、协调域和撤销/阶段效果；不可放入公共必填。
- 未直接映射到 OD：RE-05 的时间源可信性及系统记录者真实性；RD-09 的系统组件身份/实例/审计防伪；RD-01 的 UUIDv7/pattern/生成器/编码；RD-02 的最终嵌套形状/上界/迁移/版本分配运行机制。它们是独立设计或运行时问题，不能伪造 OD 依赖；版本唯一、单调、不复用与系统审计责任仍须保留。
- Plan Content/Request/Decision/Revocation 完整字段仍需各自 OD，不因 Envelope 基础定义评审通过而解除。

建议顺序：先评审 §2/§3 具体候选 → 评审 §5 复用方式 → 形成正式公共定义决定（另行文档）→ 编写公共 `$defs` 草案/正反样本 → 等待相关 OD 后分批编写五类记录 Schema。

## 7. 明确未批准事项与结论

- 本文件所有 RE/RD 推荐均为待所有者评审的 PROPOSAL，不是已批准决定；docs/27 候选没有因本材料升级为正式冻结。
- 未创建/修改任何 JSON Schema、公共 `$defs` 资源、Python/PowerShell、测试、documents 18–27、D1–D12 或 OD 状态。
- 未关闭 OD-01 至 OD-23；OD-09 不进入 Plan Content 直接字段依赖，Execution/Permit 消费 Approval 时对 Submitted Revision/Snapshot Digest 的传递授权依赖继续保留。
- RE-05、RD-09 的系统记录者/可信时间/审计问题不等于人工审批认证或外部账户身份；RD-01/02 的格式、形状和版本分配机制也没有被无依据归入 OD-08。未映射事项继续待设计/运行时评审，不因本次修订关闭或新增 OD。
- 公共 Envelope 或基础 `$defs` 是否接受、候选 A/B 如何取舍、复用方式如何落地，必须由所有者明确决定；在此之前保持 `OWNER REVIEW MATERIAL — NOT APPROVED`。
