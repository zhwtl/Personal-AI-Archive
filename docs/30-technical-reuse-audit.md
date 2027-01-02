# Personal AI Archive：全项目技术复用审计

> **STATUS: AUDIT REPORT — NO TECHNOLOGY ADOPTION APPROVED**
>
> 审计基线：本地 `main` 与 GitHub `origin/main` = `5250de760a98b534c4d0c0cc7881d616f9923000`；审计日期 2027-01-02（UTC+08:00）。本文件只调查、比较和建议，不安装依赖、不修改代码/Schema/治理政策、不启动资源操作。

## 1. 审计目的与范围

本审计遵循 **Reuse Before Reinventing**：对成熟标准、库、工具和现成项目先评估复用；PAI 特有的授权、事件语义、安全边界与治理规则不能被通用工具替代。

检查范围覆盖 README、docs/01–29、10 份 Schema、tools、tests 与当前运行时。官方 GitHub/PyPI/标准文档仅用于只读元数据与能力核实；观察到的版本是审计日快照，不是拟采用的锁文件。本文状态术语：

- **ALREADY ADOPTED**：当前代码/运行环境已经实际使用。
- **RECOMMEND FOR APPROVAL**：建议采用/先采用，尚未批准。
- **POC REQUIRED**：值得做受控 PoC，现不采用。
- **DEFER**：未来场景出现时再评估。
- **NOT RECOMMENDED / NOT NEEDED NOW**。
- **UNKNOWN**：信息不足或尚未验证。

## 2. 当前项目技术资产盘点

| 资产/能力 | 实际现状 | 结论 |
| --- | --- | --- |
| 控制面/数据面 | README、docs/02–09：控制仓库管理 Schema/审计；未来实际存储/传输为独立数据面；当前无真实馆藏/生产存储 | 架构边界正确，不应因本次审计切换控制面技术栈 |
| 元数据 Schema | `schemas/draft/` 10 份 Draft 2020-12；每份以 `$schema`、URN `$id`、实例 `schema_version` 管理版本；部分文件局部 `$defs` | 已复用 JSON Schema 标准；没有外部公共 Schema resolver |
| 统一验证入口 | `tools/validate_record.py`：类型识别、`_schema_check`、`_preflight_context`、`_business_issues`、`ValidationResult`；支持 10 类 | 已有可复用控制层；无数据库/注册表/物理证据能力 |
| 业务规则 | `tools/archive_rules.py`：RFC8785 子集、Manifest/SHA-256、路径、Replica 状态、Lifecycle、Evaluation/Comparison/Substitution | 大部分是 PAI 特有治理语义，不应外包给通用库 |
| Schema 引擎 | `tools/validate_record_schema.ps1` 加载 PowerShell 7 自带 `JsonSchema.Net.dll`；helper 强制 Draft202012、format 校验 | **ALREADY ADOPTED**；跨 Python/PowerShell 运行时是兼容性/性能待观察点 |
| 运行时 | 实测 Python 3.15.2、PowerShell 7.7.0、SQLite 3.53.4；Python `uuid.uuid7` 可用 | 可优先用标准库，不因能力存在而自动改用 |
| 第三方 Python 依赖 | 仓库无 `requirements*`、`pyproject.toml`、Pipfile/poetry lock；tools/tests 使用标准库、unittest、subprocess、tempfile | 当前依赖面小；未来一旦引入须固定版本/许可证/SBOM |
| 测试 | `python tests/run_all.py` 本次实际运行：元 Schema 10/10、样本155/155、unittest151/151，总计316/316，失败/错误/跳过0，退出码0 | 当前基线可验证；历史316报告不替代未来修改后的回归 |
| 获取/协调/恢复执行 | 当前无 HTTP 下载/上传客户端、数据库层、协调器、执行器、真实备份/巡检 | AcquisitionPlan/OD 设计不等于实现；SQLite/HTTP等应分阶段评估 |

## 3. 当前已经复用的标准、库和工具

1. **JSON Schema Draft 2020-12**：Schema 结构与条件约束复用标准而非自建 DSL；Python 侧只负责调度/业务规则。
2. **JsonSchema.Net / json-everything**：由 PowerShell 7.7 随附使用；官方仓库 MIT、未归档、审计日有近期维护。[官方仓库](https://github.com/json-everything/json-everything)
3. **Python 标准库 SHA-256/hashlib**：`archive_rules.py:sha256_file` 逐块读取实际文件并调用 `hashlib.sha256`；没有自写密码算法。
4. **Python 标准库 JSON/pathlib/re/unicodedata/fractions/datetime/unittest/tempfile/subprocess**：已有解析、精确有理数、测试和子进程机制；不要重复实现通用部分。
5. **RFC 8785 原则**：规范化和 Manifest digest 已有标准语义，但当前 `jcs_canonicalize` 是 Manifest 受限子集（拒绝 float 等），不等同于已采用完整外部 JCS 库。
6. **Git/GitHub markdown 工作流**：文档/版本审计已使用；无额外应用框架。

## 4. 各技术领域候选

### 4.1 数据结构与验证

| 候选 | 官方地址/维护与许可证 | 能覆盖 | 不能覆盖/风险 | 建议 |
| --- | --- | --- | --- | --- |
| JsonSchema.Net / json-everything | [GitHub](https://github.com/json-everything/json-everything)；GitHub API 审计日未归档、MIT；当前 PowerShell helper 已使用 | Draft 2020-12、`$ref`/format 等 JSON Schema 能力；当前离线工具链 | 不提供 PAI 业务规则、跨记录 context、事件协调；当前每记录以 PowerShell 子进程调用，性能/跨运行时是 PoC 项 | **已采用**；首轮保留，不无故替换 |
| Python jsonschema | [官方文档](https://python-jsonschema.readthedocs.io/en/stable/) / [GitHub](https://github.com/python-jsonschema/jsonschema)；PyPI 4.26.0、MIT、>=3.10；未归档 | Python 内 Schema 校验、Draft2020-12/format、与 PAI Python业务规则同进程 | 替换现有 helper 会影响 316 项验证/错误格式；不提升新类型/业务持久能力 | **POC REQUIRED**：比较性能、format/错误位置、离线依赖、是否值得去 PowerShell 子进程 |
| referencing | [文档](https://referencing.readthedocs.io/en/stable/) / [GitHub](https://github.com/python-jsonschema/referencing)；PyPI 0.37.0、MIT、>=3.10；未归档 | 资源/retriever/registry 模式，适合未来外部 `$ref` 注册与版本解析 | 不是业务注册器；使用前要固定离线资源与版本解析策略，当前本地内联 `$defs` 不需它 | **POC REQUIRED**，仅当 Python jsonschema 方案或外部公共资源引入时；当前不改 resolver |
| 结构化校验结果 PAI dataclass | `tools/validate_record.py` 已实现 | `stage/code/location/message`、`valid/complete/business_status/checks/unverified` | 通用库不定义 PAI 授权/上下文语义 | **继续保留自研结果模型**；无需因形式统一引入额外框架 |

### 4.2 摘要、规范化与完整性

| 候选 | 官方地址/维护与许可证 | 能覆盖 | 不能覆盖/风险 | 建议 |
| --- | --- | --- | --- | --- |
| hashlib / `hashlib.file_digest` | [Python 3.15 docs](https://docs.python.org/3.15/library/hashlib.html)；Python 标准库 | SHA-256、流式文件读取；当前 `sha256_file` 已经用 hashlib | 只证明字节哈希，不证明来源可信/许可；现有小块循环正确，无需为“更现代”强改 | **ALREADY ADOPTED**；可评估用标准 `file_digest` 简化代码，非当前必要 |
| rfc8785.py | [官方文档](https://trailofbits.github.io/rfc8785.py/) / [GitHub](https://github.com/trailofbits/rfc8785.py)；PyPI rfc8785 0.1.4、Apache-2.0、>=3.8；仓库未归档 | 完整 RFC8785 的成熟实现候选；可与现有 JCS 结果交叉验证 | 可能与 PAI 安全整数/禁浮点受限 profile 行为不同；引入依赖需许可证/供应链审批 | **POC REQUIRED**：用现有 316 测试和边界/浮点/Unicode 做差分，不直接替换 |
| cyberphone/json-canonicalization | [GitHub](https://github.com/cyberphone/json-canonicalization)；未归档，审计日许可为 Other/NOASSERTION | 参考/多语言 JCS 实现经验 | 许可证需单独核实；不适合在许可证不清时直接引入 | **DEFER / license review required**，不替换现有实现 |
| PAI Manifest/path/业务规则 | `tools/archive_rules.py` 自研 | 项目特有路径集合、Windows 安全、自排除、版本/证据绑定 | 外部 JCS/hash 库不懂 PAI 规则；自写这些业务规则有合理性 | **继续自研**并用 mature hash/JCS 库做底层验证 |

### 4.3 身份、事件与持久化

| 候选 | 官方地址/维护与许可证 | 能覆盖 | 不能覆盖/风险 | 建议 |
| --- | --- | --- | --- | --- |
| Python 标准库 uuid | [Python docs](https://docs.python.org/3.15/library/uuid.html)；本机 Python 3.15.2 实测 `uuid.uuid7` 存在 | 生成 UUIDv7 等；避免自行写时间位/随机位布局 | PF-05 只冻结领域主键，UUIDv7/pattern 仍是 docs/29 未决设计；UUID 时间位不能作权威顺序 | **RECOMMEND FOR APPROVAL（仅在 ID 方案获批后）**：优先 stdlib，不引第三方 UUID 包 |
| SQLite（标准库 sqlite3） | [SQLite WAL](https://sqlite.org/wal.html) / [Atomic Commit](https://sqlite.org/atomiccommit.html)；本机 SQLite 3.53.4、Python sqlite3 线程安全级别3 | 本地嵌入式 ACID、事务、唯一约束、索引、检查点/崩溃恢复候选；适合单机最小协调候选 | 不提供 PAI 业务序列化；trigger/权限不能对拥有 DB 文件的恶意主体提供不可篡改证明；不适用于未经审查的网络共享盘 | **POC REQUIRED**：仅在 OD-08/数据库设计批准后，离线 PoC 测试 Execution 槽/额度/Claim/Gate 唯一性与故障恢复；本任务不配置 DB |
| 自建事件日志/数据库 | 当前仓库没有持久层 | 可定义 PAI 专属事件 schema | 重写事务/唯一约束/恢复等于重新造轮子；但 PAI 语义仍须自研 | **不建议从零写存储引擎**；候选 SQLite 或未来成熟 DB，保留 PAI 事件语义 |
| 通用 Event Sourcing 框架 | 本次未找到必须引入的具体候选且不指定框架 | 可提供事件溯源模式 | 与 PAI 的审批/顺序/OD 边界强耦合，增加框架/迁移成本 | **DEFER / NOT NEEDED NOW**；先冻结业务合约与 PoC |

### 4.4 获取与传输

| 候选 | 官方地址/维护与许可证 | 能覆盖 | 不能覆盖/风险 | 建议 |
| --- | --- | --- | --- | --- |
| HTTPX | [官方站点](https://www.python-httpx.org/) / [GitHub](https://github.com/encode/httpx)；PyPI 0.29.0、BSD-3-Clause、>=3.10；未归档 | Python HTTP 客户端、streaming/timeouts/redirect/TLS 等通用能力 | 不能自动提供 PAI Permit/Claim/Gate、限额、未知副作用、取消/重试约束；默认配置必须审计，HTTP/2等额外组件需另审 | **POC REQUIRED**：在授权/执行设计批准后，用本地/测试服务验证关闭隐式重试/重定向、流式哈希、超时/取消；当前不下载真实资源 |
| requests | [官方文档](https://requests.readthedocs.io/) / [GitHub](https://github.com/psf/requests)；PyPI 2.34.2、Apache-2.0、>=3.10；未归档 | 成熟同步 HTTP、可配 stream/timeouts/redirects | 常见重定向/重试默认需显式控制；不能替代 PAI 业务审批 | **ALTERNATIVE POC**：若团队更熟悉可比较，先与 HTTPX 做同类测试；不选最终库 |
| urllib3 | [文档](https://urllib3.readthedocs.io/) / [GitHub](https://github.com/urllib3/urllib3)；PyPI 2.8.1、MIT、>=3.10；未归档 | 连接池/Retry/底层 HTTP；dependents 常用于构建客户端 | Retry API/错误语义复杂，PAI 对外部尝试要求逐次 Permit，不应让通用 Retry 自动循环；直接使用并非首选 | **DEFER / NOT RECOMMENDED AS FIRST WRAPPER** |
| huggingface_hub | [官方下载文档](https://huggingface.co/docs/huggingface_hub/guides/download) / [GitHub](https://github.com/huggingface/huggingface_hub)；PyPI 2.9.0、Apache-2.0、>=3.10；未归档 | Hugging Face Hub 下载/cache/auth/resume 等来源专用能力 | 自动缓存/并发/重试/认证流程可能绕过 PAI Attempt/Permit/Gate、额度与路径规则；只适用 Hub，不覆盖任意 HTTP/镜像 | **DEFER / POC ONLY AS SOURCE ADAPTER**：未来单独隔离 staging，禁用/审计自动重试，只读元数据与下载器分层；当前不采用 |
| tenacity | [官方文档](https://tenacity.readthedocs.io/) / [GitHub](https://github.com/jd/tenacity)；PyPI 2.9.1、Apache-2.0、>=3.10；未归档 | 通用重试/退避策略 | PAI 上传/下载重试需新 Permit/Claim/Gate/额度，不应自动重试外部尝试 | **NOT RECOMMENDED FOR TRANSFER RETRY**；未来只可考虑非副作用元数据查询 |
| PAI Acquisition/Approval/Execution 状态机 | docs/18–29 自研治理设计 | 人工授权、范围账、撤销、Permit/Claim/Gate、未知副作用 | 通用 HTTP/下载库均无法替代 | **必须保留自研**；外部库只作薄底层 |
| 断点续传/分段下载 | HTTPX/requests 可通过 Range/stream 手工实现；hf_hub 有 Hub专用恢复 | 技术能力可复用，但 PAI 每段/重试仍是新应用层尝试、需新资格 | 库的自动 resume不能默认沿用旧 Permit；Range/服务端校验语义需 PoC | **DEFER**：先实现 Permit/Gate 设计与测试，再选具体客户端；不引入复杂调度器 |

### 4.5 存储与恢复

| 候选 | 官方地址/维护与许可证 | 能覆盖 | 不能覆盖/风险 | 建议 |
| --- | --- | --- | --- | --- |
| Python 标准库 file I/O / shutil / tempfile / os.replace / hashlib | Python docs；当前已用 Path/open/hashlib/tempfile | 受控复制、临时文件、同卷原子替换、流式校验基础 | stdlib 不自动实现 NTFS 事务式写、ACL/Reparse Point 策略、跨卷原子性、持久 fsync 语义；需平台 PoC | **RECOMMEND FOR APPROVAL（底层stdlib）**；PAI 路径/副本规则继续自研 |
| portalocker / filelock | [portalocker](https://github.com/wolph/portalocker)（BSD-3，PyPI4.5.0）、[filelock](https://github.com/tox-dev/filelock)（MIT，PyPI4.7.0）；均未归档 | 锁文件/ advisory lock 便利接口 | 锁不能阻止不遵守协议的进程；不解决 TOCTOU、权限/ACL 或失败恢复；不能当不可逆 Claim/Gate 权威 | **DEFER / NOT SUFFICIENT FOR SECURITY BOUNDARY**；若未来只作本地互斥辅助需PoC |
| Windows NTFS/句柄级防护 | 需使用 Windows官方API/系统调用；当前不引入依赖 | CreateFile/open handle、共享模式、校验对象身份、ACL/Reparse Point 检查可作实际防护 | Python跨平台封装不自动覆盖全部 Windows语义；必须实际 Windows测试 | **FUTURE POC AFTER OD-20/22**；本轮不选库/系统调用 |
| HTML/Document parsers/report renderers | 当前报告为 Markdown/JSON，无复杂模板需求 | 无需引入 | — | **NOT NEEDED NOW** |

### 4.6 研究、评测与报告

| 候选 | 官方地址/维护与许可证 | 能覆盖 | 不能覆盖/风险 | 建议 |
| --- | --- | --- | --- | --- |
| EleutherAI lm-evaluation-harness | [GitHub](https://github.com/EleutherAI/lm-evaluation-harness)；PyPI lm-eval 0.4.13、MIT、>=3.10；未归档 | 模型评测/任务执行生态候选 | 依赖模型/硬件/数据下载；不替代 PAI D12 条件策略、来源分层、原始证据 Schema；资源和执行需另批 | **DEFER**：有真实本机评测需求且获准后PoC |
| Inspect AI | [官方文档](https://inspect.aisi.org.uk/) / [GitHub](https://github.com/UKGovernmentBEIS/inspect_ai)；PyPI inspect-ai 0.3.299、MIT、>=3.11；未归档 | 评测 harness/日志/可复现运行候选 | 同样不能自动满足 PAI 的 condition policy/来源分层；可能引入较大运行依赖 | **DEFER**：与 lm-eval 比较后才选，不在当前核心里装 |
| 数据采集/评测框架 | 当前只保留 PAI Schema/规则设计，没有真实采集运行 | 可未来复用 HTTP/适配器/报告工具 | 自动访问/下载受 D8；不能把外部框架默认行为当批准 | **DEFER until real research workflow approved** |
| PAI 精确数值/条件比较/来源分层 | `archive_rules.py` 自研+Python Fraction/Decimal/std lib | PAI特有比较规则、unknown不推断、原始证据保留 | 外部报告库不理解 PAI 语义 | **继续自研**；外部框架只产原始结果/证据，不替代规则 |

### 4.7 日志、审计与安全

| 候选 | 官方地址/维护与许可证 | 能覆盖 | 不能覆盖/风险 | 建议 |
| --- | --- | --- | --- | --- |
| Python logging/JSON stdlib | Python docs；当前无生产日志模块 | 结构化运行日志基础、标准库、离线 | 运行日志可轮转/修改，不等同追加审计事实；不能替代持久协调 | **RECOMMEND FOR APPROVAL later**；审计事实另建受控事件存储 |
| Gitleaks | [官网](https://gitleaks.io/) / [GitHub](https://github.com/gitleaks/gitleaks)；MIT、未归档、审计日活跃 | Git secret 扫描，可提前阻断秘密提交 | 规则误报/漏报；不提供运行时 D8 认证或 audit；安装/CI需批准 | **RECOMMEND FOR APPROVAL as dev/CI tool later**；本轮不安装/配置 |
| keyring | [GitHub](https://github.com/jaraco/keyring)；PyPI25.7.0、MIT、>=3.9；官方 GitHub 元数据许可证字段空但 PyPI说明MIT，需法务复核 | 通过OS凭据后端访问秘密的成熟候选 | 仅凭据存储适配器；不提供 PAI 人工审批、最小权限、防重放、账户稳定身份；OD-14/18/21未定 | **DEFER / license metadata reconcile**；D8禁止擅用账户/秘密，当前不采用 |
| 认证/授权库 | OD-18渠道和实施技术未选；不指定通用OAuth/OIDC库 | 未来认证实现可复用成熟协议库 | 不得用库替所有者决定认证渠道/信任边界；不能自动解决人工审批semantic | **UNKNOWN / OWNER DECISION REQUIRED**；本轮不选 |
| 通用结构化日志框架/APM | 当前没有生产服务/API/分布式trace；stdlib足够 | — | 增加依赖/运维复杂度，可能把审计日志与运行日志混淆 | **NOT NEEDED NOW** |

## 5. 候选方案对比与推荐状态

| 能力 | 现有/候选 | 审计结论 |
| --- | --- | --- |
| JSON Schema验证 | JsonSchema.Net（已有） vs Python jsonschema/referencing | 保留现有；Python方案仅PoC比较，不直接替换 |
| 摘要 | Python hashlib（已有） vs 自写更多哈希 | hashlib已采用；不新建密码/哈希实现 |
| RFC8785 | 现有受限自研 JCS vs rfc8785.py | 保留现有规则；外部库PoC差分，许可证Apache-2.0可审 |
| 跨记录/业务规则 | PAI archive_rules/validate_record | 继续自研/薄分层，通用库不能替代 |
| ID | Python uuid.uuid7标准库 | ID方案批准后优先标准库，当前不冻结UUIDv7 |
| 持久化/事务 | Python sqlite3/SQLite | PoC候选，未批准；不先建库/目录 |
| HTTP | HTTPX vs requests/urllib3 | HTTPX优先PoC，requests备选；当前无真实下载 |
| 来源适配 | huggingface_hub | 仅未来来源适配PoC，绝不替代授权/Attempt/Permit |
| 重试 | tenacity/库自动retry | 不用于资源传输自动重试；保留PAI逐尝试控制 |
| 文件安全/恢复 | stdlib+Windows原生API候选 vs portalocker/filelock | stdlib可用；锁库不能作安全权威；Windows PoC后置 |
| 评测 | lm-eval/inspect | 未来评测阶段候选，当前暂缓 |
| 秘密/审计 | keyring/gitleaks/stdlib logging | 当前不碰凭据；gitleaks可未来CI，keyring等待OD；审计事件保留自研 |

## 6. 推荐采用但尚未批准

1. **保留并继续使用** Python标准库`hashlib`做SHA-256；不引入第三方哈希实现。
2. **保留** JsonSchema.Net/PowerShell现有路径作为当前验证基线，不立即替换。
3. **候选PoC**：rfc8785.py 0.1.4作为JCS交叉验证的Apache-2.0实现；结果通过后才考虑薄封装替换当前自定义函数。
4. **候选PoC**：Python `jsonschema`/`referencing` 用于比较迁移价值；不在本轮改验证入口。
5. **候选PoC**：在OD-08批准后，Python内置 SQLite 作为本地嵌入式协调存储原型；未批准前不建DB。
6. **候选PoC**：未来获取阶段优先比较 HTTPX与requests的受控行为；不得自动下载真实模型。
7. **未来来源适配**：Hugging Face Hub只作为可关闭/隔离的来源适配器候选；不替代PAI授权与安全状态机。
8. **未来研发工具**：Gitleaks可在所有者批准后用于CI/pre-commit secret检查；本轮不安装。
9. **未来评测阶段**：lm-eval/Inspect等仅作为真实评测工作流候选，不能替代PAI D12规则。

上述均为建议，不是已批准依赖。

## 7. 建议保留自研的 PAI 特有部分

- D1–D12治理、人工D8事先批准、collection等级/保留/D6删除证据。
- AcquisitionPlan Revision冻结、Approval唯一Decision/Revocation、范围账、Execution槽/额度、Permit/Claim/Gate与未知副作用语义。
- 跨对象验证、Context快照、来源可信/许可评估、Evaluation condition policy、精确有理数比较、D9来源分层/无默认综合分。
- Manifest封存/路径安全/Windows别名规范、Replica/Lifecycle/证据归属与恢复状态。
- 原始证据不可变、unknown不推断、权限最小化、fail-closed审计语义。
- 通用库只能帮助产生/验证/保存这些事实，不能替PAI决定政策或授权。

## 8. 暂不需要实现或暂不采用

- 数据库/ORM/消息队列/分布式协调：当前没有生产持久层；先PoC SQLite候选，不直接采用。
- NAS/云同步/备份调度/巡检：D1–D12当前未启用相关操作；不因审计而配置。
- 复杂下载器/自动同步/调度器/账户绑定：D8/OD14/18/21未定；当前不安装HF Hub/HTTP客户端。
- 通用事件溯源框架：当前缺少明确收益，PAI事件语义还需自研；暂缓。
- 文件锁库作为安全边界：portalocker/filelock可辅助但非充分；Windows句柄/ACL/TOCTOU按OD20/22后置。
- 认证/OAuth框架：OD18未选，不能提前锁定服务商/技术。
- 评测框架/大规模数据采集：OD/成本/资源授权未定，当前不安装；先完成本地单对象内核。

## 9. 风险、许可证与兼容性

### 9.1 已观察元数据（审计日快照）

| 项目 | 审计日观察 | 风险/限制 |
| --- | --- | --- |
| JsonSchema.Net/json-everything | MIT；GitHub未归档、近期维护 | PowerShell/.NET耦合；不自动解决业务规则 |
| jsonschema | 4.26.0、MIT、>=3.10、未归档 | 与JsonSchema.Net format/错误语义可能不同，需兼容测试 |
| referencing | 0.37.0、MIT、>=3.10、未归档 | registry/retriever配置和外部资源/离线安全需设计 |
| rfc8785.py | 0.1.4、Apache-2.0、>=3.8、仓库未归档 | 许可证/归属需SBOM；完整标准行为与PAI受限profile需差分 |
| cyberphone/json-canonicalization | 未归档，GitHub license=Other/NOASSERTION | 许可证不明确前不直接引入 |
| HTTPX / requests / urllib3 | BSD-3 / Apache-2.0 / MIT；均未归档 | 都需审计重试、重定向、TLS、流式/取消；不能替代Permit |
| huggingface_hub | Apache-2.0、2.9.0、>=3.10 | 自动cache/retry/auth与PAI规则冲突风险；只作来源适配候选 |
| SQLite | 本机3.53.4、标准库sqlite3、SQLite官方WAL/atomic docs；软件public domain | Windows/网络盘/并发/备份语义需PoC；不是业务授权系统 |
| portalocker/filelock | BSD-3/MIT、PyPI4.5.0/4.7.0；活跃 | advisory lock不阻止其他进程，不能替代句柄/ACL/协调器 |
| keyring | PyPI25.7.0、GitHub/PyPI许可证元数据不完全一致 | 需许可证复核；OD未定；当前不用 |
| gitleaks | MIT、GitHub未归档、活跃 | 仅secret扫描，不能保证零秘密；配置/二进制供应链需审 |
| lm-eval/Inspect | MIT、PyPI0.4.13/0.3.299、活跃 | 运行依赖大、模型/数据/硬件与D12条件治理不兼容需PoC/批准 |

**说明：** “未归档/近期维护”只说明审计日官方元数据观察，不构成长期维护承诺、法律意见或供应链认证。未查询全部传递依赖的许可证；任何采用前须固定版本、审查许可证/SBOM和离线可用性。

### 9.2 兼容性风险

- 当前 Python3.15.2/PS7.7可运行，但未来版本/平台升级可能改变 format/编码/CLI输出；PoC须固定 lock/test matrix。
- 当前 JsonSchema.Net由 PowerShell 随附，不是Python依赖文件锁定；部署环境必须验证版本/离线可用。
- 外部库允许的通用行为可能比PAI允许的行为更宽（JCS floats、HTTP redirects/retries、SQLite无业务规则）；必须在外层 Fail-Closed，不可把库默认作为PAI政策。
- 引入数据库/HTTP/secret工具会增加依赖、配置、凭据、审计、许可证和维护面；本审计不建议现在安装。

## 10. 分阶段实施建议

1. **现在（仅设计/审计）**：保留已用标准库与JsonSchema.Net；确认当前316/316回归；不安装依赖、不改代码/Schema。
2. **PoC 1（离线、低风险）**：在所有者批准后，用rfc8785.py对现有Manifest/未来Snapshot向量做差分测试（含Unicode、浮点拒绝、安全整数边界）；不改生产依赖。
3. **PoC 2（离线兼容）**：在隔离环境评估Python jsonschema/referencing是否能在错误位置、format、Draft2020-12、Context/性能上替代或补充现有PowerShell helper；保留316回归对照。
4. **PoC 3（OD-08批准后）**：用临时内存/临时目录SQLite验证唯一约束、事务、WAL/回滚、崩溃恢复、只追加/权限边界；不创建E盘库/不存真实资源。
5. **后续获取阶段**：先完成AcquisitionPlan/Permit/Claim/Gate设计，再以mock/本地测试服务器比较HTTPX/requests，审计redirect/retry/timeout/cancel；HF Hub只作隔离来源适配器。
6. **评测/工具阶段**：有权重/预算/硬件批准后再评估lm-eval/Inspect；CI secret scanning/Gitleaks与keyring依OD/许可证另行批准。

## 11. 需要所有者决定的事项

- D30-01：是否批准rfc8785.py差分PoC，以及若通过是否允许引入Apache-2.0依赖替代/封装现有JCS子集。
- D30-02：是否批准Python jsonschema/referencing PoC，及保留JsonSchema.Net还是未来迁移；不得默认替换。
- D30-03：是否在OD-08确定后批准SQLite PoC/嵌入式数据库候选；不关闭OD、不创建生产DB。
- D30-04：未来获取阶段是否优先HTTPX、是否允许hf_hub来源适配；需先有D8/OD执行边界与许可。
- D30-05：是否批准Gitleaks CI扫描、keyring未来凭据存储评估；许可证/账户/认证OD未定前暂缓。
- D30-06：是否批准lm-eval/Inspect等评测框架PoC；当前不因审计安装。
- D30-07：是否要求未来所有第三方依赖固定版本、SBOM、许可证清单与离线PoC；建议采用但尚未批准。

这些是技术复用建议，不是新增OD或正式政策批准。

## 12. 参考来源

- JSON Schema Draft 2020-12：<https://json-schema.org/draft/2020-12>
- python-jsonschema：<https://python-jsonschema.readthedocs.io/en/stable/> / <https://github.com/python-jsonschema/jsonschema>
- referencing：<https://referencing.readthedocs.io/en/stable/> / <https://github.com/python-jsonschema/referencing>
- JsonSchema.Net/json-everything：<https://github.com/json-everything/json-everything>
- RFC 8785：<https://www.rfc-editor.org/rfc/rfc8785.html>
- rfc8785.py：<https://trailofbits.github.io/rfc8785.py/> / <https://github.com/trailofbits/rfc8785.py>
- Python hashlib/uuid：<https://docs.python.org/3.15/library/hashlib.html> / <https://docs.python.org/3.15/library/uuid.html>
- SQLite WAL/Atomic Commit：<https://sqlite.org/wal.html> / <https://sqlite.org/atomiccommit.html>
- HTTPX/requests/urllib3：<https://www.python-httpx.org/> / <https://requests.readthedocs.io/> / <https://urllib3.readthedocs.io/>
- huggingface_hub：<https://huggingface.co/docs/huggingface_hub/guides/download>
- portalocker/filelock：<https://github.com/wolph/portalocker> / <https://github.com/tox-dev/filelock>
- keyring：<https://github.com/jaraco/keyring>
- Gitleaks：<https://gitleaks.io/> / <https://github.com/gitleaks/gitleaks>
- lm-evaluation-harness / Inspect：<https://github.com/EleutherAI/lm-evaluation-harness> / <https://inspect.aisi.org.uk/>
- PyPI 官方元数据：<https://pypi.org/>（审计日只读查询上述包）
- GitHub 官方仓库/API 元数据：<https://api.github.com/>（审计日只读查询维护/归档/license 字段）

本审计没有安装任何上述候选、修改代码/Schema/测试、创建数据库/服务/账户、下载模型或数据、执行真实资源操作，也没有关闭或修改任何OD。许可证/维护结论须在真正采用前重新核对，不能将本报告当作依赖批准或生产就绪声明。
