# 阶段 2.1.1.2-Fix：上下文集合身份约束报告

- 日期：2027-01-02
- 父基线：`a7d30fefb1942c225b805d2c646995276fb55`
- 范围：修复统一入口四类 list 上下文的主键唯一性，明确全量快照和只读 Mapping 边界。
- 未改治理政策、正式 Schema、Comparison Policy 算法或 Lifecycle Policy 规则；未实现数据库、持久化、AcquisitionPlan 或真实馆藏操作。

## 1. 审计缺陷与修复

独立审计发现：Schema 合法的 Lifecycle Event，其 context.replicas 含两个相同合法 Replica 时，旧 `_check_list_records()` 只逐项 Schema 检查，`validate_lifecycle()` 又不检查 Replica 集合重复 ID，错误返回 `valid=true, complete=true`。

修复位于 `tools/validate_record.py::_check_list_records()` 与 `_preflight_context()`：

| 上下文 list | 唯一主键 |
| --- | --- |
| replicas | replica_id |
| replica_events | event_id |
| evidence_records | evidence_id |
| lifecycle_events | event_id |

规则：

1. 每条记录先通过对应的 Draft 2020-12 Schema。
2. 仅对 Schema 合法记录提取主键，在同一 list 内维护首次索引。
3. 重复时返回 `context_record_invalid`，location 为第二次出现索引，message 包含重复主键与首次索引。
4. 不排序、不去重、不覆盖、不修改原 list。
5. 每个 list 有独立首见表，不跨集合判断冲突。
6. 空 list 合法。
7. 即使底层业务函数原本会检测某类重复 ID，预检层仍统一检查并在业务验证前短路。

业务验证函数及 Policy/Lifecycle 规则未修改。

## 2. 四种重复 ID 实际反例

统一 Result 共同字段：`valid=false, complete=false, schema_status="passed", business_status="failed", checks=[]`；Mock 确认 `rules.validate_lifecycle` 未被调用。

| 重复集合 | location | 实际 issue message 关键内容 |
| --- | --- | --- |
| replicas | `context.replicas[2]` | `duplicate replica_id 'pai:rep:…0201'; first occurrence at index 0` |
| replica_events | `context.replica_events[2]` | `duplicate event_id 'pai:revt:…0101'; first occurrence at index 0` |
| evidence_records | `context.evidence_records[2]` | `duplicate evidence_id 'pai:proof:…0102'; first occurrence at index 0` |
| lifecycle_events | `context.lifecycle_events[2]` | `duplicate event_id 'pai:evt:…6202'; first occurrence at index 1` |

lifecycle_events 反例特意复制第二个事件，验证 message 正确报告 first occurrence index 1，而非固定写 0。

另测重复检测后的 context 深度比较完全未变化，list 长度仍为 3。

## 3. 合法正例

- 同一上下文快照含两个不同 replica_id 的合法 Replica、两个不同 event_id 的 Replica Event、两个不同 evidence_id 的 Evidence、两个不同 event_id 的 Lifecycle Event：预检通过，`validate_lifecycle` 返回通过，统一 Result `valid=true, complete=true, checks=["validate_lifecycle"]`。
- 不同 list 中的记录可以共享同一 resource_id（真实业务关系），唯一性只在各自主键集合内判断。
- 仅一个合法 Replica 的上下文继续通过。
- Replica/Lifecycle 的空 lists 在确实无需成员时继续通过。
- 外层 context 使用 `MappingProxyType`、内部记录为普通 dict：通过。
- 无关但 Schema 合法的额外 Resource：Evaluation 目标继续通过。
- 无关但畸形的 Resource：按全量快照契约拒绝，业务不调用。

## 4. 全量上下文快照契约

文档位置：`docs/02-architecture.md` 上下文快照契约段、`docs/04-metadata-schema.md` 校验分工、`schemas/README.md`、本报告。

- 调用方传入每个 Mapping/list 代表本次验证使用的完整上下文快照。
- 快照内所有成员都须结构合法，即使与当前目标无直接引用。
- 任一无关成员畸形，整个上下文预检失败。
- 这只保证快照成员结构完整性，不代表所有成员间的跨对象业务关系或全局注册表已验证。
- 不实现引用闭包筛选；保留全量严格预检。

## 5. MappingProxyType 边界

- 外层 context 可为普通 dict 或受支持的只读 Mapping（如 MappingProxyType）。
- 记录值须满足当前 Schema，并能通过现有 JSON 序列化边界。
- 不承诺嵌套 MappingProxyType/任意自定义 Mapping 作为记录内容。
- 实测外层 MappingProxyType+内部普通 dict 通过；外层 dict+某 Evaluation 值为 MappingProxyType 时，Schema helper 无法按 JSON 对象序列化，统一返回结构化 `context_record_invalid`，location 指向该 evaluation key，不抛异常。
- 未引入递归转换系统。

## 6. 测试与结果

新增 `tests/test_context_identity.py` 11 项，全部调用 `validate_record()`：

- 四类重复 ID、Mock 业务未调用及精确 location/message。
- 输入 list 不被修改。
- 四类 list 均含不同 ID 的合法完整正例。
- 单 Replica 与空 list 正例。
- 外层 MappingProxy、嵌套 MappingProxy 结构化拒绝。
- 无关合法额外记录通过、无关畸形成员拒绝。

完整实际运行：

~~~text
$env:PYTHONDONTWRITEBYTECODE='1'
python tests/run_all.py

Ran 151 tests in 118.881s
OK
Draft 2020-12 metaschema checks: 10/10 passed
Schema positive/negative samples: 155/155 passed
Independent archive-rule tests: 151/151 passed
TOTAL: 316/316 passed; failures=0; errors=0; skipped=0
exit=0
~~~

原 305 项全部保留通过，新增 11 项；Policy fail-closed 与既有上下文异常边界测试未回归。

## 7. 剩余边界

- 本修复只保证提供的上下文快照结构及 list 主键唯一；不证明跨对象业务关系全部成立，后者仍由对应业务函数验证。
- 无持久注册表、数据库、事务、并发、可信执行器、签名、AcquisitionPlan 或真实资源操作。
- 未执行 git push；等待独立复审。
