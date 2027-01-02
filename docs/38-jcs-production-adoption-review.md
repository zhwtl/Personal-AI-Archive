# PAI-39：JCS 生产技术采用决策评审材料

> **STATUS: TECHNOLOGY ADOPTION REVIEW — NOT APPROVED**
>
> 评审基线：`main` / `origin/main` 的 `159ca7190db0c026e17e5ab7bca4b630e0a637e5`。资料核对日期：2027-01-02（UTC）。本文整理已有实验和官方依赖资料，供项目所有者决定，不实施生产改造，也不预选方向。

## 1. 结论摘要

当前证据足以证明：在已测试的 Windows/CPython 3.15.2 环境中，PAI-37 C 的紧凑分帧、延迟路径校验可以与固定 `rfc8785==0.1.4`、PAI-33 异常/输出边界及 SHA-256 摘要可靠组合。它不仅覆盖旧实现已有的允许域，还显式处理循环、宽度放大和部分深层结构。

但当前**不适合直接进入生产替换实施或部署**。缺少的关键不是下一个算法 PoC，而是所有者对目标与边界的批准：

- 保留内建实现、正式引入外部依赖，还是改进内建实现；
- 正式深度、节点和工作量、输入/输出字节限制；
- 生产错误接口、目标 Python/平台矩阵及并发语义；
- 依赖升级、安全维护和离线部署责任；
- 在接近真实工作负载上的可接受性能。

`B: rfc8785 + PAI 独立政策校验` 是实验链条最完整的候选架构，但不能因为 PoC 通过就认定它应被采用。`A: 保留当前实现` 仍是当前生产事实且在多数成功完成的基准中更快；`C: 改进内建实现` 有利用 PAI-37 思路的空间，但“规范化核心也改为迭代实现”尚未实验。

## 2. 三个可选方向

### A. 保留当前生产内建 JCS

**当前事实**

- `tools/archive_rules.py::jcs_canonicalize()` 递归处理对象、数组/元组、字符串、布尔、null 和安全整数；float、超安全整数、非字符串键等按 PAI 政策拒绝。
- 它只服务 PAI 受限 Manifest profile，不是通用 RFC 8785 浮点实现；SHA-256 由标准库 `hashlib` 完成。
- 现有实现没有正式节点数、宽度或容器深度预算。PAI-34 在本机 harness 观察到 list/dict/交错结构最大成功 497 层、498 层原始 `RecursionError`。
- PAI-35 统计：真实业务 Manifest 样本为 0；22 个普通合成 Manifest 夹具全部深度 3、最多 38 个节点、最大宽度 9。当前有限 Schema 也无法进入递归深度结构，但 `files[]` 宽度无上限。
- PAI-38 中生产内建完整链在深层 256、交替 256、宽 dict/list、混合、二叉树、共享等成功完成的场景中均比外部库链快。例：5 万宽 dict 约 59.3 ms，对比集成 C 约 109.3 ms。

**优点**

- 无新增第三方运行时依赖、许可证义务、供应链升级或 resolver/离线内嵌问题。
- 当前受限输入范围内字节结果、性能及 316 项回归都可复现。
- 对现有调用签名和 `ArchiveRuleError` 改动最小。

**代价与风险**

- 递归核心有已知深度边界，宽度场景校验/规范化内存较高；当前调用入口没有稳定、提前的结构化资源拒绝。
- 自研实现持续承担 RFC 8785 字符串转义、UTF-16 键排序、数字规则和安全边界维护。
- 若仅在外层加保护，仍需防止递归核心在宽度或深层输入上消耗过多资源。

保留 A 时通常仍需要单独补充循环/深度、节点/字节保护及对应测试，而不是保持原状即视为资源安全。

### B. 正式采用 `rfc8785==0.1.4` + PAI 独立政策校验 + PAI-37 C

**完整候选链路**

1. PAI-37 C `validate_compact_lazy()` 执行完整输入政策、Unicode、活动路径循环检测和可配置深度检查；
2. 只有政策成功才调用 `rfc8785.dumps()`；
3. 外部失败映射为 PAI-33 风格 `ExternalNormalizerError` 并保留 cause；
4. 输出必须为 `bytes` 且严格可解 UTF-8，否则为 `AdapterContractError`；
5. 最后才以实际 bytes 计算 SHA-256，返回冻结结果。

**已有收益**

- PAI-31：外部库通过 6/6 公开参考向量、26/26 RFC Appendix B 数值示例；PAI 允许域 62 个设计用例、2000 个确定性生成用例、适用公开向量及代表性 Manifest 字节一致。
- PAI-33/38：政策前置校验阻止外部库接受 PAI 禁止的有限浮点；政策、外部失败、输出契约三类异常可区分；故障注入不生成摘要。
- PAI-38：151 个分组用例通过；PAI-34 的循环、PAI-35 的资源治理、PAI-36 的宽度栈和 PAI-37 的深度/路径内存改进已进入端到端组合。
- C 相比 PAI-33 递归适配器在 512 层完成峰值约 0.126 MiB 对 0.487 MiB；700 层校验峰值约 0.092 MiB；宽平坦输入仍为常量级校验内存。

**代价与风险**

- 外部库自身递归。PAI-34 在本机观察到直接 `rfc8785.dumps()` 最大成功 993 层、994 层 `RecursionError`；PAI-38 确认未设政策上限的 1500 层输入会在外部阶段失败。该数字随调用栈、Python 和库版本变化，不是规范常量。
- PAI-38 中生产内建完整链多数成功场景更快；外部库在 5 万宽 dict/list 的完整峰值约 7.795/0.681 MiB，宽 dict 时是主要成本。分帧校验器低内存不等于整个链低延迟。
- 新增运行时依赖、版本/哈希锁定、许可证归档、离线安装、安全公告监控、升级回归和最终维护责任。
- PyPI classifier 仍为 Beta、版本 `0.1.x`；当前没有正式生产错误码、目标矩阵、并发输入语义或预算值。

### C. 继续改进现有内建实现

**可借鉴但尚未实现的部分**

- PAI-37 C 的迭代政策校验和延迟路径构造可以继续由内建实现提供，用于循环/深度/Unicode 前置检查；是否还会调用现有递归规范化器，需要新的候选实现决定。
- 若目标是彻底消除当前实现的递归与宽度内存问题，则需要把“规范化输出核心”也改为显式栈，而不仅是校验器。现有 PAI-33 至 PAI-38 没有实现或验证这种内建迭代规范化器。
- 内建实现可继续只维护 PAI 受限 profile，不必支持完整浮点域，可能比外部库的通用功能更小。

**优点**

- 保留现有快路径、无新依赖和控制权；可在当前生产性能基础上增加保护。
- PAI-37 C 的延迟路径和紧凑栈是 PAI 自有实验产物，技术上可移植。

**代价与风险**

- 重写规范化核心会重新承担 RFC 8785 的字符串转义、UTF-16 排序、安全整数、错误路径和未来规范兼容责任；必须重新建立独立参考向量、性质测试与回归，不能只复用现有 316 项。
- 先加迭代校验只会增加现有规范化前的工作；PAI-38 表明生产内建规范化本身在多数场景较快，但额外保护的净性能和最坏资源仍需实测。
- 长期看需要持续维护自研实现；相比外部成熟库是否更低成本，当前没有证据。

## 3. 已有实验事实与证据等级

| 报告 | 已验证的受测结果 | 证据边界 |
| --- | --- | --- |
| PAI-30 技术复用审计 | 当前生产只有受限自研 JCS，无第三方运行时依赖；建议先 PoC 而非替换 | 审计建议，不是采用决定 |
| PAI-31 RFC 8785 差分 | 6/6 参考向量、26/26 数值示例；允许域 62+2000 等字节一致；外部库接受 PAI 禁止的有限 float | 受测向量与确定性用例，不是穷尽证明 |
| PAI-33 适配器 | 62 允许、18 拒绝及嵌套/代理/故障边界；政策先于外部调用；三类异常 | 循环/深度仍是未决；临时环境 |
| PAI-34 深度边界 | 5 类循环可靠拒绝、2 类共享 DAG 接受；本机旧实现/适配器/外部库递归边界 | 精确层数依调用栈，不是协议保证 |
| PAI-35 资源需求 | 真实样本 0；22 个合成夹具深度 3；5 万宽对象暴露 push-all 栈和内存风险 | 压力对象不代表业务需求，`tracemalloc` 非整机 RSS |
| PAI-36 分帧遍历 | 宽度栈从 50001 降到 1；循环/共享与基准行为一致 | 当前通用帧在深链上更耗内存 |
| PAI-37 帧布局 | 专用紧凑帧+延迟路径在深链、长键和宽对象上降低峰值；B 单独收益有限 | 单环境微基准，C 非所有场景最快 |
| PAI-38 端到端集成 | 151 分组用例；摘要门控、异常 cause、cap 矩阵、外部 RecursionError 分类和三链资源对比 | 无并发/跨平台/长期吞吐；不是生产实现 |

**必须保留的反证与限制**

- 生产内建实现在多数成功完成的 PAI-38 场景仍更快；不能把安全/边界改进写成普遍性能提升。
- 外部库自身有递归边界，PAI 深度上限不能取消；高深度由外部失败时必须保持外部阶段错误。
- C 的优势主要在深层结构、长键和路径相关内存；宽对象上外部规范化的时间/峰值仍占主导。
- `tracemalloc` 是单次 Python 新增分配峰值，不等于进程 RSS/工作集，不含输入常驻、解释器、原生扩展、页缓存或系统映射。
- 尚无真实 AcquisitionPlan 业务样本；没有实测业务深度/节点/字节分布，不能合理选择正式预算。
- 尚无跨平台、跨 Python 版本、并发输入修改或生产负载持续运行验证。

证据等级应按以下方式使用：字节一致性、错误映射、调用次数和受测边界是可复现实验结果；毫秒、MiB 和精确递归层数是单环境观察；C 值得继续研究、B 集成可行是合理推断；真实容量、长期安全和替换收益仍未知。

## 4. 上游依赖核验：`rfc8785==0.1.4`

审计日核验的官方来源：

- PyPI JSON 与项目页：<https://pypi.org/project/rfc8785/0.1.4/>
- 官方仓库与发布：<https://github.com/trailofbits/rfc8785.py/releases/tag/v0.1.4>
- 官方 API 文档：<https://trailofbits.github.io/rfc8785.py/rfc8785.html>
- 官方标签到主分支比较：<https://github.com/trailofbits/rfc8785.py/compare/v0.1.4...main>
- Sigstore TSC 捐赠提议：<https://github.com/sigstore/TSC/issues/64>

| 项目 | 审计日事实 | 对决策的含义 |
| --- | --- | --- |
| 官方来源 | PyPI Source 指向 Trail of Bits 组织的 `trailofbits/rfc8785.py`，发布标签 `v0.1.4` 对应提交 `4d9b161f6054…` | 来源和发布对应关系可追溯 |
| 最新 PyPI 发布 | `0.1.4`，2024-09-27 上传；PyPI 共 8 个版本；最新发布的 classifier 为 Beta | 发布线成熟度仍标 Beta；不是“多年稳定版”表述 |
| GitHub Release | 官方 Releases 共 8 个、与标签对应；`v0.1.4` 正常发布 | 发布记录存在 |
| 代码维护状态 | 仓库未归档；主分支最近推送观察为 2026-12-27；2026 年活动主要是依赖/CI、类型、文档和 Python 版本支持 | 仓库有持续维护活动，但不等于有安全响应 SLA |
| 维护责任治理状态（审计日） | Sigstore TSC Issue #64 “Donating `rfc8785.py`” 自 2026-04-27 起为 `open`，只有 `question` 标签、0 条评论；时间线只有创建者打标签事件。审计日仓库仍为 `trailofbits/rfc8785.py`，查询 `sigstore/rfc8785.py` 返回 404 | 这是**尚未正式接受的捐赠提议**。Trail of Bits 原文称 `Trail of Bits is committed to continuing maintenance of this library, under Sigstore's stewardship.`；该意向以 Sigstore stewardship 为前提，不能写成已完成的治理转移、已接受的 TSC 决定或新的安全 SLA |
| PyPI 发布 provenance 与上传标记 | PyPI 0.1.4 官方页面显示 wheel 与 sdist 均为 `Uploaded using Trusted Publishing: Yes`，同时两者均显示 `Without provenance`。PyPI Simple JSON 的 `provenance` 字段为空，`/integrity/.../provenance` 端点返回 HTTP 404，PyPI JSON 标记 `has_sig=false` | **Trusted Publishing 标记说明文件经配置的可信发布通道上传，是上传认证证据；它不等于 PEP 740 provenance。** 当前没有可供 `pip`/审计方直接验证的 PyPI 构建 provenance，不能把上传标记写成已验证的源码提交绑定或具体 OIDC 身份 |
| GitHub Release 资产签名 | 官方 `v0.1.4` Release 额外提供 wheel、sdist 和源码包的 `.sigstore.json` bundle；实测 wheel bundle 存在且含 `messageSignature` 与 `verificationMaterial` | 这是 GitHub Release 资产侧的另一条签名材料，不等同于 PyPI provenance，也没有被本轮密码学验证；若未来依赖它，必须单独定义信任身份、验证步骤和失败策略 |
| 许可证 | GitHub SPDX `Apache-2.0`；PyPI classifier Apache；0.1.4 wheel 包含 LICENSE | Apache-2.0 可采用/归档，仍需履行 NOTICE/归属等合规流程 |
| 运行时依赖 | PyPI 非 extra `requires_dist` 为空；已安装 wheel metadata 只有可选 doc/lint/test extras | 0.1.4 运行时无传递 Python 依赖；构建/测试 extras 不进入生产 wheel |
| Python 兼容 | 已发布 0.1.4 要求 Python `>=3.8`；PAI 实测 CPython 3.15.2 | 已发布版本支持声明较宽；PAI 只验证了 3.15.2 |
| 当前主分支计划 | 未发布的主分支 `pyproject.toml` 已改为 `>=3.10`；官方仓库有 “Drop Python 3.8/3.9” 提交 | 未来发布可能缩小支持矩阵；不能把 0.1.4 的 `>=3.8` 当成永久承诺 |
| API | 官方 API 文档公开 `dumps`、`dump`、`CanonicalizationError`、`FloatDomainError`、`IntegerDomainError` | 接口小且文档化；没有在已核对资料中找到正式弃用/长期 API 稳定性承诺，标记未知 |
| 升级/未来版本 | PyPI 无晚于 0.1.4 的发布；主分支比标签前移 47 个提交。官方 diff 对 `_impl.py` 的可见修改是类型标注及安全整数边界文档说明，未显示数字/字符串输出算法改动 | 当前不存在可正式升级的新 PyPI 版本；不能保证未来版本的字节行为不变 |
| 已知问题 | 官方 issue/PR 列表唯一开放项是 mypy 检查增强 PR；历史 issue 涉及非字符串键异常、整数边界文档和 Python 支持 | 未看到开放的生产算法缺陷；关闭/开放列表不等于完整缺陷披露 |
| 安全维护 | GitHub 仓库安全公告接口当时返回 0 条公开记录；运行时依赖为空 | 只能说明该官方渠道当时无公开 advisory；不是安全审计或“无漏洞”证明 |

0.1.4 release notes 主要记录 GitHub Actions 依赖和将测试打入 sdist；这不构成新的算法保证。PAI 已独立执行 RFC Appendix B、上游参考向量、允许域差分与异常边界测试。

### v0.1.4 的发布者、文件与构建溯源

审计日从 PyPI 0.1.4 JSON 可核实：

| 文件 | 上传时间（2024-09-27，UTC） | SHA-256 | 大小 | 状态 |
| --- | --- | --- | ---: | --- |
| `rfc8785-0.1.4-py3-none-any.whl` | 16:33:29 | `520d690b448ecf0703691c76e1a34a24ddcd4fc5bc41d589cb7c58ec651bcd48` | 9240 | 未 yanked；Trusted Publishing: Yes；`has_sig=false`；Without provenance |
| `rfc8785-0.1.4.tar.gz` | 16:33:31 | `e545841329fe0eee4f6a3b44e7034343100c12b4ec566dc06ca9735681deb4da` | 14321 | 未 yanked；Trusted Publishing: Yes；`has_sig=false`；Without provenance |

PyPI 0.1.4 官方页面还分别标明：wheel 与 sdist 的 `Uploaded using Trusted Publishing: Yes`，以及两者的 `Without provenance`。PyPI 的 Author-email 为 `Trail of Bits <opensource@trailofbits.com>`，公开 JSON 没有 uploader 字段；上游 `v0.1.4` 发布工作流配置在 GitHub Release published 时使用 `pypa/gh-action-pypi-publish`。这些资料共同支持“经配置的 Trusted Publishing 自动化通道上传”的判断，但页面上的布尔标记不等于 PyPI 已向审计方给出具体 OIDC subject、具体工作流运行或源码提交的密码学绑定。

PyPI 官方定义为：Trusted Publishing 使用 OpenID Connect 在受信任第三方服务与 PyPI 之间交换短时身份令牌，用于自动化上传认证并替代长期 API token。因此 `Trusted Publishing: Yes` 是**上传认证/发布通道层次的证据**：它表明 PyPI 记录了经配置可信发布者的上传，降低了匿名或静态令牌上传的歧义；但仅有该标记不能独立证明产物由哪个源码提交构建。PEP 740 provenance 则是随文件提供、可检索和验证的数字 attestation：它按产物 SHA-256 摘要、文件名等建立密码学来源声明，可在信任发布者与验证策略后绑定构建身份、来源主机或工作流。Trusted Publishing 可以参与产生 provenance，但两个标记在 PyPI 上是独立事实；未提供 attestation 时仍可显示前者为 Yes、后者为 Without provenance。

当前 `Without provenance`、Simple JSON `provenance` 为空及 integrity 端点 404 说明：没有可由 `pip` 标准 attestation 链验证的 PyPI 来源声明，GitHub Release 的 `.sigstore.json` bundle 是另一组材料且本轮未验证。这是**来源验证缺口，不是恶意软件证据**；不得把 Trusted Publishing 标记夸大为源码提交绑定、完整构建来源或具体 OIDC 身份已由 PyPI 证明。

### 固定版本和哈希的作用与限制

固定 `rfc8785==0.1.4` 和 wheel SHA-256 `520d690b448ecf0703691c76e1a34a24ddcd4fc5bc41d589cb7c58ec651bcd48` 可以约束安装解析、拒绝下载到不同 wheel（在使用 `--require-hashes` 或等价机制时）并支持离线复现和 SBOM 取证。

它不能证明库规范正确，不能发现首次信任前的恶意 release，不能自动修复漏洞，不能约束 Python 解释器、pip、构建工具、操作系统或未来手选的新版本；也不能替代回归测试、许可证归属、security 监控和升级审批。哈希值本身必须来自可信的 PyPI/发布证据并在锁文件中维护。

哈希锁定与 provenance 解决不同问题：前者把已下载内容绑定到锁文件记录的预期摘要，保护传输/镜像替换检测和可复现安装；后者是由构建平台签发的可验证声明，在信任所验证身份及策略时把产物摘要与发布工作流、仓库/提交或 OIDC 身份关联。哈希不会自动验证发布者身份，provenance 也不会证明代码无漏洞或适合 PAI。当前既没有 PyPI provenance，就不能用 `pip` 的标准 attestation 验证链；只能接受明确的锁文件信任根，或另行为 GitHub Release Sigstore bundle 建立并测试一套独立验证与审批策略。即使采用后者，也不能改写为“PyPI 已提供 provenance”。同样，`Trusted Publishing: Yes` 只证明上传经过可信发布通道，不能替代哈希锁定或 PEP 740 provenance，也不能把两者合并成“PyPI 已验证构建来源”。

维护责任方面，Issue #64 的捐赠意向与持续维护声明尚在 `question` 提案阶段。若未来 TSC 正式接受并转移仓库，发布主体、安全响应责任、工作流与支持承诺可能改变；2027-01-02 审计点上只能记录为待决治理事项，不能提前记入外部维护方的承诺。

## 5. 所有者决策表

以下均为待决事项，当前没有默认答案。

| 编号/事项 | 可选方案 | 已有证据 | 主要风险/缺口 | 补充验证 | 是否阻断当前生产采用 |
| --- | --- | --- | --- | --- | --- |
| D38-01 保留还是替换 | 保留 A；正式采用 B；批准 C 的进一步内建原型；暂缓 | A 性能较稳但递归/资源边界；B 集成完整、深链/长键内存优；C 尚未实现迭代规范化核心 | 替换带来依赖与性能取舍；保留/自研继续维护复杂度 | 所有者明确目标、风险偏好；生产形状基准 | 是，方向本身必须先批准 |
| D38-02 引入 `rfc8785` 依赖 | 批准固定 0.1.4；拒绝；暂缓 | Apache-2.0、无运行时依赖、受测一致；但 Issue #64 捐赠提案仍 open；0.1.4 为 Trusted Publishing: Yes 但 Without provenance | Beta、外部递归、维护责任待 TSC 治理、缺少 PyPI 构建溯源、升级/安全监控责任、离线供应 | 许可证归档；确认 TSC 结果与维护责任；建立锁哈希及 GitHub Release Sigstore bundle 的独立验证或明确信任根；目标平台 wheel/离线安装；依赖责任人 | 对 B 是；A/C 不要求 |
| D38-03 采用 PAI-37 C | 接受布局方向；继续优化；选择其他校验器 | 活动路径循环正确；深链/长键显著省内存；宽对象常量栈 | 当前异常码/布局是 PoC；复杂度和长路径错误成本 | 生产接口评审；并发和跨平台；模糊/性质回归 | 对采用 B 的实现是；其他方向可另选 |
| D38-04 正式深度上限 | 定值；暂不定值但先冻结计量口径；不设显式限制 | 实测 cap 矩阵正确；外部库本机约 993 层边界；真实样本 0 | 太小拒绝未来合法结构；太大失去外部递归余量；数值随环境 | 未来 Plan Content 最大合法深度；目标运行时余量矩阵 | 是，尤其 B 的稳定失败边界 |
| D38-05 节点/字节预算 | 节点数、输入字节、输出字节分别启用或不启用；明确计量层 | 宽度/长字符串可绕开深度限制；`files[]` 无数量/长度上限 | 无真实分布会误限合法馆藏；预算不足可耗尽内存 | 真实或所有者认可的代表负载；威胁模型与资源目标 | 是，至少在正式容量承诺前 |
| D38-06 错误接口与异常映射 | 接受 PAI-33/38 PoC 类型；改用其他结构；兼容包装 | 三类失败和 cause 已实测；depth 字段为 PoC 增补 | 错误码一旦生产化难改；调用方兼容和诊断信息泄漏 | API 评审；稳定错误码；路径长度/脱敏政策 | 是，不能把 PoC 类名直接当正式合约 |
| D38-07 跨平台/Python 验证 | 批准矩阵并验证；限定单一已测环境 | 仅 Windows/CPython 3.15.2；库发布线声明与主分支计划不同 | 递归阈值、排序/编码、性能和安装差异 | Windows 目标版本、其他 Python；并发修改与压力测试 | 对一般生产兼容声明是；限定部署范围可缩小矩阵 |
| D38-08 升级与回归策略 | 永不自动升级；仅人工评审固定版本；未来迁移新版本 | 0.1.4 后无新 PyPI 发布；主分支已有未发布变化；Issue #64 治理未定；0.1.4 为 Trusted Publishing: Yes 但 Without provenance | API/维护责任稳定性未知；未来字节、支持矩阵或发布主体变化；GitHub bundle 需单独验证 | 锁/哈希、SBOM、确认 TSC 与仓库转移结果、公告监控、验证 Sigstore bundle/OIDC 身份、RFC 向量全量回归、回滚方案 | 采用任何外部依赖前必须确定 |

## 6. 下一步最小工作与可否并行

**当前建议：不进入生产替换实施。** 已有证据支持把 B 作为评审候选，同时保留 A 和 C；不应从“PoC 全通过”推导“采用 B”。当前缺少的是带所有者约束的生产合同，而不是更多同环境 happy-path 演示。

必须先由所有者批准：

1. D38-01 方向及是否允许正式依赖；
2. 若选 B/C，正式政策校验器、深度计量及节点/字节预算；
3. 稳定错误接口、Unicode/路径诊断和摘要结果 API；
4. 目标 Python/平台/并发环境与可接受性能基线；
5. 依赖升级、安全维护和最终责任人。

批准方向前后可并行准备的证据工作：

- 在不改生产代码的基准目录中，建立接近预期 Manifest 文件数/路径长度分布的代表负载；真实数据仍不可用时，由所有者先认可合成分布，不能冒充真实样本；
- 对 A/B/C 做同环境完整链 benchmark，分别记录规范化、摘要和峰值；同时记录 RSS/工作集作为 `tracemalloc` 补充；
- 准备 Apache-2.0 归属/SOURCE/NOTICE、wheel 哈希、离线安装和卸载/回滚检查；
- 设计目标 Windows/Python 矩阵、并发只读快照语义、超时/取消及资源上限故障注入；
- 为 B 设计升级回归门槛：固定版本变化必须通过全部 RFC/PAI 向量、错误边界、资源和兼容测试。

方向获批后的最小生产化顺序建议：冻结错误/预算合同与基准 → 实现并评审单文件适配层/回滚开关 → 目标矩阵与资源/并发测试 → 小范围、可回滚验证 → 再由所有者批准生产切换。该顺序不表示当前已批准任何一步。

## 7. 参考来源

- PAI-30：`docs/30-technical-reuse-audit.md`
- PAI-31：`docs/31-jcs-differential-poc.md`
- PAI-33：`docs/32-jcs-adapter-poc.md`
- PAI-34：`docs/33-jcs-container-boundaries.md`
- PAI-35：`docs/34-jcs-depth-requirements.md`
- PAI-36：`docs/35-jcs-framed-traversal-poc.md`
- PAI-37：`docs/36-jcs-frame-layout-optimization.md`
- PAI-38：`docs/37-jcs-integrated-adapter-poc.md`
- RFC 8785：<https://www.rfc-editor.org/rfc/rfc8785.html>
- rfc8785.py 官方仓库：<https://github.com/trailofbits/rfc8785.py>
- rfc8785.py API：<https://trailofbits.github.io/rfc8785.py/rfc8785.html>
- PyPI rfc8785 0.1.4：<https://pypi.org/project/rfc8785/0.1.4/>
- PyPI Trusted Publishing：<https://docs.pypi.org/trusted-publishers/>
- PyPI digital attestations：<https://docs.pypi.org/attestations/>
- PEP 740：<https://peps.python.org/pep-0740/>

本文没有批准生产技术采用、正式依赖、深度或预算值、错误接口或任何治理变化。
