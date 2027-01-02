# 阶段 2.1.1 补充：统一验证入口上下文边界报告

- 日期：2027-01-02
- 父基线：`183e953b1026053afece4e2fd090fa1bd7be0c6e`
- 范围：只修复 `tools/validate_record.py` context 容器/成员边界、补测试和文档。
- 未改 D1–D12、`schemas/draft/*.schema.json`、Comparison Policy 语义、sampling 语义；未实现 AcquisitionPlan、数据库、持久化、注册表、并发或真实馆藏操作。

## 1. 审计发现与根因

旧统一入口只用 `_context_value()` 检查顶层 dict/list 类型，未检查其中的记录，也未拒绝非 Mapping 的 context；之后直接把成员交给底层业务函数。Schema 合法的目标记录带畸形 context 时实际发生：

- Comparison 的 evaluations 含字符串 → 底层 `.get` 抛 `AttributeError`。
- context Evaluation 的 metric 为 null/字符串/列表 → 底层 `.get` 抛 `AttributeError`。
- Evaluation 的 resources 含字符串/null → 底层 `.get` 抛 `AttributeError`。
- context 本身为字符串 → 旧 `_context_value()` 字符串索引抛 `TypeError`。

这些是统一入口边界缺陷；原始独立业务函数仍保持原接口。

## 2. 代码改动

文件：`tools/validate_record.py`。

1. `_context_value()` 支持 `collections.abc.Mapping` 约定；只有 context 为非 None 的 Mapping 才继续。
2. 新增 `_preflight_context(record_type, record, context)`，在 `_business_issues()` 之前执行：
   - context 非 None 但不是 Mapping：返回 `context_type_invalid`，location `context`；对不需要 context 的记录同样拒绝错误提供的非 Mapping。
   - context=None：需要跨对象规则的记录继续返回原有 `context_missing` 每一必需键；不需要 context 的记录仍可正常验证。
   - 检查业务函数实际读取的容器：resources/manifests/evaluations/policies 为 Mapping，replica_events/evidence_records/lifecycle_events/replicas 为 list，lifecycle_policy 与 singular replica 为对象。
   - ID 映射要求非空字符串键且与记录内 ID 一致。
   - resources、manifests、evaluations 成员用对应 Draft 2020-12 Schema 做**仅 Schema 预检**。
   - replica_events、evidence_records、lifecycle_events、replicas 列表逐项用对应 Schema 做仅 Schema 预检。
   - policies 逐项调用 `_validate_condition_policy()` 做纯结构检查，要求 key=policy_id；不调用 Comparison 业务函数。
   - lifecycle_policy 调用 `_validate_lifecycle_policy()` 做纯结构检查；不运行生命周期验证。
3. context 预检失败时立即返回：
   - `valid=false`、`complete=false`
   - 目标记录已通过 Schema 时 `schema_status="passed"`
   - `business_status="failed"`
   - `checks=[]`
   - `issues` 包含 `stage="context"` 与明确 code/location/message
   不调用任何底层业务验证器。
4. 只有在 Schema 和 context 预检均通过后，才调用原 `_business_issues()`。
5. 没有增加 `except Exception`。没有捕获或吞掉内部程序错误；输入结构通过明确类型/Schema 检查返回 invalid。

### 错误代码

| code | 含义 | location 示例 |
| --- | --- | --- |
| `context_missing` | 需要上下文但键缺失或 context=None | `context.resources` |
| `context_type_invalid` | context 非 Mapping、容器类型错、成员不是对象/键非字符串 | `context`、`context.manifests['pai:man:…']`、`context.replica_events[3]` |
| `context_record_invalid` | 成员是对象但 Schema/Policy 结构失败，或映射键与记录 ID 不一致 | `context.evaluations['pai:e:…']`、`context.lifecycle_policy` |

## 3. valid / complete 使用规则

- `valid=true` 只表示实际执行的 Schema/业务检查没有发现错误，不代表所有适用检查已完成。
- `complete=true` 才表示当前入口要求的验证范围已完成且没有 `unverified`。
- 需要完整验证的下游不得只检查 `valid`；至少使用 `valid and complete`。
- 若业务流程要求必须执行独立业务验证，还须检查 `business_status == "passed"`。
- Resource/Storage/Provenance 无独立跨对象业务验证器，可保持 `valid=true, complete=false, business_status=not_applicable, checks=[]` 并列出 unverified；这是显式的范围限制，不应解读为完整验收。
- Operational Evidence 的 Schema/账本验证即使通过，也不能证明真实删除、硬件校验等外部物理事实已经发生。

本轮保留字段，不做重命名。

## 4. 测试

新增 `tests/test_context_validation.py` 16 项，全部实际调用 `validate_record()`：

- context 字符串/整数/列表/bool 对需要和不需要上下文的类型均结构化拒绝；None 对 Evaluation 保持 context_missing，对 Manifest 保持无需上下文可正常通过。
- Comparison evaluations 成员为字符串/null/list：context_type_invalid，业务函数 Mock 未调用，location 指向 evaluation ID。
- context Evaluation metric 为 null/字符串/list：context_record_invalid 并指出来源 Schema；目标 Evaluation 自身 metric 错仍在 Schema 阶段失败且业务不调用。
- Evaluation resources 值字符串/null：context_type_invalid，业务 Mock 未调用；合法 Mapping 仍通过。
- policies 为字符串/null/list/空对象/畸形规则：context_record_invalid/type_invalid，位置到 policy key。
- 只读 `MappingProxyType` context 被接受，合法历史普通 dict 仍通过。
- Replica manifests 成员字符串/null/list；replica_events/evidence_records 列表成员字符串/null/list/错误对象，location 到映射 ID 或列表索引。
- Lifecycle 生命周期事件/副本列表畸形成员、lifecycle_policy 类型或结构错误、context_missing；业务 Mock 未调用。
- 合法 Replica 与 Lifecycle context 均返回 valid=true、complete=true 且执行原有业务检查。
- Schema 失败的 target 即使带畸形 context 仍在 Schema 阶段返回 business_status=not_run，不进入 context 或业务阶段。
- 每个自测断言 valid=false、complete=false；不产生 AttributeError/TypeError/KeyError 未处理异常。

修复前独立审计的四个实际异常现在返回结构化 invalid；原审计探针重跑结果：

~~~text
comparison_eval_string     valid=False complete=False schema=passed business=failed checks=[] context_type_invalid   context.evaluations['…3001']
comparison_eval_metric_null valid=False complete=False schema=passed business=failed checks=[] context_record_invalid context.evaluations['…3001']
evaluation_resource_string valid=False complete=False schema=passed business=failed checks=[] context_type_invalid   context.resources['…0001']
context_string             valid=False complete=False schema=passed business=failed checks=[] context_type_invalid   context
~~~

完整入口实际运行：

~~~text
python tests/run_all.py
exit=0
Ran 140 tests in 81.304s
OK
Draft 2020-12 metaschema checks: 10/10 passed
Schema positive/negative samples: 155/155 passed
Independent archive-rule tests: 140/140 passed
TOTAL: 305/305 passed; failures=0; errors=0; skipped=0
~~~

原 289 项全部保留通过；新增 16 项。未新增依赖。运行时间增加来自真实逐成员 Schema 预检的 PowerShell 调用，不影响结果语义。

## 5. 兼容性和剩余边界

- 合法历史 dict/list context 通过；另接受只读 Mapping。
- 独立底层函数仍保持原接口，直接调用不会自动经过统一入口；调用者若绕过 `validate_record()` 需自行负责 Schema/结构检查。
- 仅预检当前 record_type 实际需要的 context 键；无关额外键忽略。
- context 记录必须是当前 Schema 版本的合法记录；旧的 draft 记录需按后续迁移机制处理，本轮未实现持久迁移。
- 仍无持久注册表、CLI/服务、事务、并发、可信执行器、签名、AcquisitionPlan、真实存储/网络操作。
- valid/complete 命名误用风险仍由文档和调用规则约束；本轮按要求保留字段，不重命名。

## 6. 约束

未修改 D1–D12、正式 Schema、Policy 算法或 sampling 语义；未联网、下载/上传、创建 E/G、真实馆藏操作或 push。仅本地提交。
