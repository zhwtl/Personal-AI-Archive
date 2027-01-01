# 模型版本关系、保留状态与预删除机制

## 1. 事实关系、用途替代与升级判断

新权重、改名、重新上传、同族发布都只是事实线索，不能自动推出替代或淘汰。`resource-relation.schema.json` 将两类记录分开：

- `provenance` 记录 `same_family`、`derived_from`、`quantized_from`、`fine_tuned_from`、`converted_from`、`supersedes_release`，只表示谱系/来源。`supersedes_release` 是发布先后事实，不是“可以替代”的结论。
- `substitution` 是带日期、用途和证据的判断：`full`（完全替代）、`partial`（部分替代）、`none`（不可替代）或 `unknown`。部分替代必须列出 `applicable_uses` 与 `uncovered_uses`，记录判断时间和至少两条原始评测证据；独立验证器核对证据分别指向替代品和原对象。未知既不是完全替代也不是不可替代。

研究评估继续使用四种升级分类：

| 分类 | 判定要点 | 对旧版的影响 |
| --- | --- | --- |
| 全面升级 `comprehensive` | 与旧版目标用途相关的多个主要能力均提升，且没有明显回退 | 可考虑退出正式收藏，但仍须证明无独立生态位 |
| 取舍式升级 `tradeoff` | 部分提升，部分下降或成本/语言/规模等取舍变差 | 旧版覆盖新版本失去的用途时必须保留 |
| 定位改变 `repositioned` | 用途、风格、场景或接口已改变 | 通常各自有定位，不视作直接接班人 |
| 不确定 `uncertain` | 证据不足、冲突或不可比 | 保持正常收藏/待评估，禁止进入预删除 |

替代品也可是有证据的其他模型，不必须是官方下一代。分类只是评价，不直接改变状态，更不授权删除字节。

## 2. 资源保留状态机

```mermaid
stateDiagram-v2
    [*] --> retained: 登记收藏
    retained --> pending_assessment: 发现替代候选或复核
    pending_assessment --> retained: 评估后保留
    pending_assessment --> pre_deletion: 人工批准进入预删除
    pre_deletion --> retained: 撤销淘汰
    pre_deletion --> pre_deletion: 人工授权结束保留
    pre_deletion --> retention_ended: 人工记录结束正式收藏
    retention_ended --> retained: 人工重开
```

| 资源保留状态 | 含义 | 物理副本含义 |
| --- | --- | --- |
| `retained` 正常收藏 | 正式馆藏，可研究、评测、检查和复制 | 独立记录；可暂时没有 active 副本 |
| `pending_assessment` 待评估 | 仍正式收藏，不因待评估撤下副本 | 不自动改变任何 Replica |
| `pre_deletion` 预删除 | 仍正式收藏，完整保留且可撤销 | 不自动转为移除状态 |
| `retention_ended` 结束正式收藏 | 资源不再算正式馆藏，历史档案永久保留 | 不等于全部删除；仍可 active、damaged、inaccessible、removal_unverified 或部分 removed_verified |

旧的单一 `deleted` 资源状态已删除。结束正式收藏与物理移除是两个可独立成立的事实；副本六种状态见[元数据 Schema](04-metadata-schema.md)。

## 3. 待评估与预删除记录

待评估至少回答：替代品的确切修订与版本是什么；各维度提升、回退、未知是什么；旧版是否仍有独特用途；替代品是否已经取得并校验；失去旧版权重的风险与再取得难度。

进入预删除必须生成 `pai:exit` 方案，包含：

- 结束正式收藏的理由、替代资源、能力差异、旧版独特用途及证据；
- 决定依据、风险与仍存在的阻塞条件；
- 各已知副本的拟处理动作（移除、保留为不受管副本、进一步调查）；
- 提议者、人工批准、`buffer_started_at`、`review_not_before` 与 `end_retention_not_before`；
- 政策 ID、复核报告与预计处置范围。

正式政策 `GOV-D1-D12-v1.0 / D5` 已批准最低缓冲期：Core 180 天、Important 90 天、Representative 90 天。政策没有为 Reference only 或其他未列等级规定最低天数，不补造数值。缓冲期届满不自动删除或改变状态。业务验证器要求方案日期满足传入政策；存在 `uncertain` 升级、未知独特用途或未解除阻塞时不能进入预删除。未知不得当作“没有独特用途”。

`old_unique_uses[]` 的评估值分为 `present`、`not_found`、`absent_proven`、`unknown`。“没有发现”只是 `not_found`，不足以进入预删除；只有 `absent_proven` 才表示已有证据证明不存在仍相关的独特用途，并且至少引用一条真实存在的 `pai:proof`，类型为 `unique_use_assessment`、结果为 `absent_proven`、归属本 Resource、观察和记录时间不晚于进入事件。文字字符串或归属其他模型的证明都不合格。该证明是受控流程中的证据声明，尚不等于对外部现实独立鉴证。

## 4. 两个人工门槛与到期规则

1. **进入预删除**：从 `pending_assessment` 到 `pre_deletion`，需要明确的人工批准。自动研究可以提出建议和准备证据，不能完成此转换。
2. **缓冲期**：预删除期间不自动删除任何副本。撤销是显式 `cancel_pre_deletion`，回到 `retained`。期限届满只让方案具备提交最终审批的条件，不调用任何状态转换。
3. **授权结束保留**：缓冲期结束后必须重新审查，并由档案所有者本人明确作出第二次批准，记录 `authorize_retention_end`；仍保持 `pre_deletion`。最终授权针对具体资源和具体操作，采用短期有效原则，但**具体有效天数尚未确定**，不得把测试值写成正式有效期。资源身份或操作范围变化时，原授权失效；过期须重新评估/审批。
4. **记录关闭**：人工 `end_retention` 才进入 `retention_ended`。必须引用同一方案的授权事件和关闭报告，并列出关闭时已知的全部受管副本实际快照 `replica_outcomes`。快照状态必须等于对应 Replica 事件历史截至关闭时点的投影，不是当前状态字段的自由抄写。即使确实没有副本，也必须显式传 `replicas=[]` 与 `replica_events=[]`；`None`/缺省不能绕过关闭校验。

两次审批均由档案所有者本人完成，不要求第二个自然人参与；它们仍是两个有时间的独立人工决定：先批准进入预删除，缓冲期结束后再重新审查并明确批准结束正式收藏。没有第二次明确批准，不得结束正式收藏。保留资源身份、审批理由、证据、时间和审批人。自动化可以提醒/汇编报告，但不能代替任一批准或因计时器触发状态转换。

技术实现当前由外部显式传入政策，不内置正式授权天数或默认审批人；`buffer_days` 的通用检查上限是 `1..3650`、`authorization_valid_days` 是 `1..366` 的严格整数，bool、字符串、浮点、0、负数和越界值拒绝；这只是验证器的安全边界，**不是批准的具体授权期限或完整等级政策实现**。`approvers` 是无重复、合法完整身份集合，不做子串匹配。正式 D5 政策已批准，但相应生命周期配置/执行尚未启用；公开基线不包含可供工具冒充正式值的逐案授权天数。

## 5. 结束正式收藏不等于删净

`end_retention` 的 `replica_outcomes` 必须逐项记录：

- `removed_verified`：受管范围内已移除，有移除时间/报告与证据引用；
- `removal_unverified`：声称移除但无验证、仅人工云盘记录或失联，保持未证实；
- `inaccessible`：介质离线/账号不可达，不能当删除；
- `active`、`damaged`、`removal_pending`：副本仍存在或尚未完成物理处置。

Schema 允许 `retention_ended` 与这些物理结果并存。`removed_verified` 必须引用真实存在、归属该 Replica 的 `removal_confirmation / verified_absent` 操作证据；只有 `removal_attempt / unverified`、完整性通过记录、非空字符串或属于别的副本的证据都不够。云盘或远端无法给出可核验删除确认时必须保留 `removal_unverified`。

正式 D6 进一步限定：只有受控本地工具执行删除并核验后才能记 `removed_verified`；具体云接口及验证能力未经审查前，不得凭删除回执称已验证，只能保持 `removal_unverified`。人工确认、截图、普通成功提示是辅助材料；结束收藏与物理删除分离，不能自动扩大删除范围。当前没有启用的真实删除工具。

关闭快照只要求覆盖 `occurred_at <= 关闭时间` 已知的副本。关闭后才发现的持久副本须创建/追加 Replica 记录和状态事件，当前物理状态可独立变为 `active` 或其他状态；历史快照保持原样、不会被回写，也不会因“已经关闭”而忽略新副本。业务验证器重放各副本截至关闭时点的历史来比较快照，随后仍验证完整历史的最终投影与当前 `replica.state`、`state_event_id` 一致。后续物理清理继续使用追加 Replica 事件与操作证据，不能覆盖旧事件或假装当时已删除。

若结束后发现本不应存在的权重或决定重新收藏，须人工 `reopen_retention` 回到 `retained`。`evidence_refs` 必须非空，且每个引用都解析到真实 `pai:proof`；证据类型为 `retention_reopen_justification`、结果 `justified`、归属当前 Resource，观察与记录时间不得晚于事件，观察也不得早于进入 `retention_ended`。证据 `operation_ref` 必须等于本次 `event_id`，因此一份理由不能复用于另一次复开。任意 URL、普通字符串、错误类型、其他 Resource、缺失 ID、晚于事件或审批晚于事件都拒绝；人工/授权人资格仍严格检查。重开不抹去过去关闭事实，也不表示字节被恢复。

## 6. 防误删与安全边界

- 网络/研究/下载适配器没有物理移除权限；初版只实现验证器，不提供真实馆藏删除命令。
- 物理移除必须针对确切的受管存储实例、Replica 与不再被任何保留清单引用的对象；盘符复用、范围外文件、共享分词器/分片、未知路径都必须停止并报告。
- `removal_unverified` 与 `inaccessible` 不计已确认移除或可靠冗余。人工云端不能验证时不宣称已删净。
- 自动建议不能改变收藏等级、评测、有效副本数或保留状态。任何状态转换必须留下带时间、执行者、理由与证据的追加事件。
- 关闭后的新证据只能追加；若它表明某个旧状态错误，应记录新的转换和理由，不能修改已关闭事件的副本结果来“修正历史”。
- 证据复用边界：完整性、访问、移除等观察证据可按状态新鲜度规则被相关报告引用；移除确认不能跨入新的 `removal_pending` 区间。`retention_reopen_justification` 与 `operation_ref` 绑定本次事件，必须针对该操作生成，不能复用。重复生命周期事件 ID 同样拒绝。
