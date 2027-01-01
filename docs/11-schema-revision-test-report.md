# Schema 审核修订与测试报告

> 历史记录：本报告对应第一轮 0.2.0 草案及其 128 项检查。后续技术修订见第二、三轮报告；当前治理状态以 [GOV-D1-D12-v1.0](14-governance-policy-proposal.md) 和[正式决策登记](10-open-decisions.md)为准。历史报告中的未决/建议不表示现行政策。

- 日期：2027-01-01（UTC+08:00）
- 范围：只修订数据合约、相关说明与本地测试；没有下载模型、联网、安装依赖、写入 E 盘、删除馆藏或提交 Git。
- 基线：修改前将 16 个既有文件复制到工作区外的临时审核快照并登记 SHA-256；本轮没有覆盖旧的自定义内容，生命周期与元数据说明因状态边界变化同步重写。

## 1. 修改清单

| 类别 | 文件 | 修订 |
| --- | --- | --- |
| 新增 Schema | `schemas/draft/manifest.schema.json` | 文件清单、规范化参数、RFC 8785 自身摘要 |
| 新增 Schema | `schemas/draft/replica.schema.json` | 物理副本、六状态、校验/恢复/移除引用，多对多语义 |
| 新增 Schema | `schemas/draft/resource-relation.schema.json` | 六种来源事实；用途替代四等级与部分替代必填证据 |
| 新增 Schema | `schemas/draft/evaluation-comparison.schema.json` | improved/regressed/unchanged/unknown 与双方原始证据 |
| 修改 Schema | `schemas/draft/resource.schema.json` | 类型—profile 双向约束；量化来源；清单引用改用稳定 ID |
| 修改 Schema | `schemas/draft/evaluation.schema.json` | 实际测试对象语义；移除 tested_variant 别名；版本升至 0.2 |
| 修改 Schema | `schemas/draft/lifecycle-event.schema.json` | `retention_ended`；两阶段人工授权；缓冲；副本结果快照 |
| 未改 Schema | `schemas/draft/storage-location.schema.json` | 保留原存储位置合约，未无故重写 |
| 独立规则 | `tools/archive_rules.py` | RFC 8785 子集、摘要、路径、实际文件 SHA、引用/关系、生命周期、替代与比较规则 |
| 自动化测试 | `tests/schema_cases.py`、`tests/validate_with_jsonschema_net.ps1`、`tests/test_archive_rules.py`、`tests/run_all.py` | 102 个正反结构样本、18 个业务规则测试及统一运行入口 |
| 文档 | `README.md`、`schemas/README.md`、`docs/02`–`10` 相关段落、本报告 | 与 0.2.0 草案同步；`docs/01` 环境勘察无需改变 |

存储位置 Schema 未改，所以保持 `0.1.0-draft`；其余修订/新增为 `0.2.0-draft`。这是未提交草案的有意版本区分，不表示存储位置已经稳定批准。

## 2. 关键合约修订

1. **Manifest**：列出普通文件路径、大小、实际字节 SHA-256；规范化采用 RFC 8785，顶层 `canonical_digest` 整个排除在自身输入外，再对规范化 UTF-8 计算 SHA-256。路径要求相对、NFC、正斜线、无遍历/控制/冒号/保留名，数组按路径 UTF-8 升序，完全重复拒绝，比较区分大小写；符号链接禁止且不跟随。NTFS 大小写折叠冲突由物化前检查。
2. **Replica**：一个清单多个副本，一个资源多个清单。状态为 active、damaged、removal_pending、removed_verified、removal_unverified、inaccessible；校验、恢复、移除报告分开，异常/未证实必须有说明。
3. **关系**：`provenance` 与 `substitution` 是 `oneOf` 两种形状。部分替代必须同时记录适用用途、未覆盖用途、判断时间与双方评测证据。同族/晚发布/`supersedes_release` 均不推出替代。
4. **Resource**：model、ai_infrastructure、dataset、technical_report 分别必须有且仅有对应 profile；`other` 不带四种技术 profile。未知可省略或 unknown，不填造。
5. **边界**：资源只有 retained、pending_assessment、pre_deletion、retention_ended。结束正式收藏不再宣称删净，关闭事件逐项快照 active/damaged/removal_pending/removed_verified/removal_unverified/inaccessible。独立验证器证明 `retention_ended` 与仍 active 的副本可以同时合法。
6. **评测**：原始观察不被比较覆盖。量化版自己的 ID 是 subject；结论性比较必须由双方数值、同指标/方向/条件 derive；缺测、不可比、撤回均 unknown，不是 unchanged。
7. **审批与缓冲**：进入预删除及结束保留是分开的带时点人工决定；方案有 buffer_started、review_not_before、end_retention_not_before；授权有有效期，关闭须引用同方案授权并覆盖全部受管副本。期限流逝不改变投影。

## 3. 自动化测试结果

工作区根目录实际执行 `python tests/run_all.py`，退出码 0。工具为 Python 3.15.2 标准库，以及 PowerShell 7.7 已随附的 `JsonSchema.Net 7.0.0`；没有安装任何包。

| 检查层 | 通过 / 总数 | 说明 |
| --- | ---: | --- |
| Draft 2020-12 元 Schema | 8 / 8 | 全部 `schemas/draft/*.json` 交给 `MetaSchemas.Draft202012` 检查 |
| Schema 正反样本 | 102 / 102 | 有效样本应通过，无效样本应被对应 Schema 拒绝 |
| 独立业务规则 | 18 / 18 | unittest 全部 OK，无失败、错误、跳过 |
| **合计** | **128 / 128** | 0 failures、0 errors、0 skipped |

### 3.1 每个 Schema 的样本

| Schema | 有效 | 无效 | 重点 |
| --- | ---: | ---: | --- |
| resource | 6 | 9 | 五种类型对应；模型/基础设施/数据/报告 profile 错配；量化必须有来源；旧版本被拒绝 |
| manifest | 2 | 10 | 已封存多文件、零字节/NFC 路径；自引用范围、错误算法、绝对/父遍历/反斜线、符号链接、大写摘要、负大小、坏时间 |
| replica | 6 | 8 | 六状态；active 缺校验/报告、恢复时间无报告、removed_verified 缺移除证据、未证实/不可达缺说明 |
| resource-relation | 10 | 10 | 六种来源事实、四种替代等级；部分用途/时间/证据缺失、full 有未覆盖、none 有适用用途、事实混入替代字段 |
| evaluation | 3 | 6 | 原始数值/文字、量化对象自己的 ID；旧别名、缺对象、布尔/null 假数值、坏维度 |
| evaluation-comparison | 4 | 8 | 四种结论；结论性证据不足、非法证据引用、非合约结果名 |
| lifecycle-event | 8 | 9 | 八种动作；缺方案/审批、旧 deleted 状态、缺结果快照、已核验移除无证据、未知副本状态、重开无证据 |
| storage-location | 2 | 5 | 候选未知与完整实例；明文凭据、坏实例 ID、缺保护、负容量、未知类型 |

### 3.2 独立规则测试覆盖

18 项测试内部还使用循环/子用例检查多组边界，主要覆盖：

- RFC 8785 对象键顺序（含 UTF-16 代理对）、字符串转义、安全整数限制、摘要往返/篡改检测、顶层摘要自排除；
- 规范化路径、NFC、完全重复、数组排序、大小写敏感比较与 NTFS 折叠冲突；禁止链接/遍历/保留名；
- 在临时目录写入合成字节并实际计算 SHA-256；正确文件通过，改一字节、缺失、额外文件分别被检测，未触碰真实馆藏；
- 同一 Manifest 多 Replica、同一 Resource 多 Manifest、错误资源引用；资源保留和副本状态互不约束；
- 合法两阶段流程；缓冲未满、授权过期、自动审批、未授权人、跳过授权、自动结束、未决阻塞、未知独特用途、关闭漏副本、移除无证据均被拒绝；
- 部分替代必须有适用/未覆盖用途且证据覆盖双方；Provenance 不能当替代；unknown 不等同 none；
- 缺测、只测一方、条件不同、缺协议、撤回均为 unknown；方向反转、回归、严格相等才得相应结果；记录结论与原始证据不一致会被拒绝；量化证据不能挂到基态 ID。

## 4. 仍待处理与限制

- `tools/archive_rules.py` 是当前草案的参考验证器，不是带签名的生产治理服务。审批人名单、缓冲/授权期限由未来批准的政策注入，测试值不是已批准档案政策；`docs/10-open-decisions.md` 的 D1–D11 仍需决定。
- JCS 实现只覆盖本 Manifest 合约需要的对象/数组/字符串/布尔/null/安全整数，显式拒绝浮点；这是受控子集而非通用浮点库。后续若清单扩入浮点必须另做完整 RFC 8785 数值向量验证。
- Schema/规则测试证明结构与逻辑行为；实际介质操作、真实校验报告、恢复演练、对象共享引用计数及删除执行工具尚未实现。本轮临时文件测试没有下载或验证任何真实模型。
- 物理故障域、账户权限、远端元数据备份与云端可验证性仍是运行环境问题，不能由 Schema 解决。已确认移除只覆盖实际授权的受管范围，不能凭人工记忆声称外部副本消失。
