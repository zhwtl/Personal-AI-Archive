# PAI-31：RFC 8785 JCS 差分验证 PoC

> **STATUS: POC REPORT — NO PRODUCTION ADOPTION APPROVED**
>
> 审计基线：`main` / `origin/main` 的 `d1badcc50d6a488c96b0bf3e6a8eff5997b69c0a`。实验日期：2027-01-02（UTC）。本文记录隔离实验及其建议，不批准替换生产实现，不改变 Manifest 规则、OD 状态、docs/26 或 docs/29 已批准范围。

## 1. 结论

推荐 **B：适合复用，但必须保留 PAI 独立输入校验层**。

`rfc8785==0.1.4` 通过本 PoC 采用的 6/6 个公开参考向量和 26/26 个 RFC 8785 Appendix B 数值示例。对 PAI 当前允许的输入，双方在 62 个设计用例、2000 个确定性生成用例、4 个适用的公开参考向量以及代表性 Manifest 上均产生完全相同的规范化文本、UTF-8 字节和 SHA-256；没有发现允许范围内的语义差异。

但外部库按 RFC 8785 处理有限 Python `float`，而 PAI 当前 profile 递归禁止所有 `float`。例如外部库把 `1.0` 规范化为 `1`、把 `-0.0` 规范化为 `0`，PAI 均明确拒绝。因此，若未来复用，调用方必须在进入外部库前保留 PAI 的递归类型、安全整数和其他边界检查，并把库的多种异常归一为 PAI 错误模型。直接替换 `jcs_canonicalize()` 会扩宽输入范围。

该结论仅覆盖本次列出的输入和向量，不是对库所有可能的输入、未来版本或 RFC 一致性的无条件证明，也不是生产修改授权。

## 2. 范围与保持不变的边界

实验只读导入 `tools/archive_rules.py` 的现有函数，不修改生产代码。以下既有语义在实验中作为约束验证，未重新定义：

- PAI Manifest JCS 输入限定为对象、数组、字符串、布尔值、`null` 和安全整数；
- Python `float` 一律拒绝，包括可有限表示的 `1.0`、`-0.0` 和科学计数值；
- 整数的绝对值不得超过 `9007199254740991`；
- Manifest 摘要继续排除顶层 `canonical_digest`；
- SHA-256 仍由 Python 标准库 `hashlib.sha256` 计算；
- 外部的 RFC 8785 实现对数字的接受能力不改变上述 PAI 输入政策；
- 本次不决定 AcquisitionPlan Snapshot Digest 的完整 profile、域分离或正式实现。

## 3. 候选库与来源核实

审计日通过 PyPI JSON、GitHub 官方仓库/API 和安装后的 distribution metadata 核实：

| 项目 | 核实结果 |
| --- | --- |
| Python distribution | `rfc8785`，PyPI 最新观察版本 `0.1.4` |
| 官方来源 | <https://github.com/trailofbits/rfc8785.py>，Trail of Bits 组织的仓库 |
| 对应源码标签 | `v0.1.4`，提交 `4d9b161f6054301d98d0566e813d020fb019ee10` |
| 项目状态观察 | GitHub 未归档；API 返回的近期推送时间为 2026-12-27；PyPI classifier 为 `Development Status :: 4 - Beta` |
| 许可证 | 官方 GitHub SPDX `Apache-2.0`，PyPI classifier 为 Apache Software License，wheel 内含 `LICENSE`；上游全文已随夹具保留 |
| Python 支持 | metadata `Requires-Python >=3.8`；本实验在 CPython 3.15.2 上运行 |
| wheel | `rfc8785-0.1.4-py3-none-any.whl`，SHA-256 `520d690b448ecf0703691c76e1a34a24ddcd4fc5bc41d589cb7c58ec651bcd48` |
| 运行时依赖 | wheel metadata 未声明非 extra 运行时依赖；隔离环境中第三方包只有 `rfc8785==0.1.4` |
| 公开接口 | `dumps(obj) -> bytes`；`dump(obj, binary_sink) -> None`。本实验使用 `dumps()` |
| 异常层次 | `IntegerDomainError`、`FloatDomainError` 继承 `CanonicalizationError`；后者继承 `ValueError` |
| 运行时联网需求 | 包为纯 Python；安装需要包源或预下载 wheel，安装后本实验不联网 |

依赖只从 PyPI 安装到仓库外的临时虚拟环境。`experiments/jcs-poc/requirements.lock` 固定版本及 wheel 哈希，没有可选 `doc/lint/test` extras，也没有修改正式依赖清单。

## 4. 实际环境与可重复实验

| 项目 | 实际值 |
| --- | --- |
| 操作系统 | Windows 10，AMD64 |
| Python | CPython 3.15.2 |
| 隔离环境中的 distribution | `pip==26.2.2`、`rfc8785==0.1.4` |
| 项目基线 | `d1badcc50d6a488c96b0bf3e6a8eff5997b69c0a` |
| 实验入口 | 临时环境中的 `python experiments/jcs-poc/run_poc.py --output experiments/jcs-poc/results.json` |
| 结果 | 退出码 `0`；完整逐例数据在 `experiments/jcs-poc/results.json` |

`run_poc.py` 只使用标准库、只读导入现有 `archive_rules.py` 和实验环境中的 `rfc8785`。运行说明、锁文件和第三方材料说明均在 `experiments/jcs-poc/`。

## 5. 官方示例与公开参考向量

RFC 8785 正文没有定义单一的强制 conformance 测试套件。本次采用两类可追溯材料：

1. **公开参考向量**：`rfc8785.py` 官方仓库 `v0.1.4` 的 `test/assets` 中 6 组 input/output/outhex 三形式夹具。上游说明其预计算输入和已知答案取自 Apache-2.0 的 `cyberphone/json-canonicalization` 参考实现。文本夹具仅为仓库行尾检查改为 LF，规范输出文件保持上游原始字节，并附 Apache-2.0 许可；来源见 `experiments/jcs-poc/THIRD_PARTY_NOTICES.md`。
2. **RFC 数值示例**：RFC 8785 Appendix B 的 IEEE-754 位模式及 JSON 表示，同 `rfc8785.py` 上游数值测试交叉核对。

### 5.1 六组公开参考向量

| 向量 | `rfc8785.dumps()` 对比 input/output/outhex | PAI 当前实现 |
| --- | --- | --- |
| `arrays` | 通过 | 接受；规范化字节一致 |
| `french` | 通过 | 接受；locale-independent 排序一致 |
| `structures` | 通过 | 因输入含 `56.0` 这个 float，按现有 PAI 规则拒绝 |
| `unicode` | 通过 | 接受；不执行 NFC/NFD 规范化，字节一致 |
| `values` | 通过 | 因输入含 float，按现有 PAI 规则拒绝 |
| `weird` | 通过 | 接受；控制字符和 UTF-16 code unit 键序一致 |

计数：外部实现 **6 通过、0 失败、0 未覆盖**，每次输出同时等于 JSON output 与 outhex 字节。PAI 输入范围内为 4/4 字节一致；另外 2 项是既有 float 限制导致的预期拒绝，不计为差分失败。

### 5.2 RFC Appendix B 数值示例

外部实现共 **26 通过、0 失败、0 未覆盖**：24 个有限值得到 Appendix B 的精确字符串，NaN 和正无穷得到预期的 `FloatDomainError`。这些用例验证了 `-0` 输出 `0`、极值、指数阈值和 round-to-even 等外部 RFC/JCS 数字行为。

PAI 对这些 Python `float` 输入全部按当前 profile 拒绝，故此组不用于要求 PAI 与外部保持一致。这里也体现两层规则的区别：RFC/JCS 描述 IEEE-754 数值的序列化；PAI 当前 Manifest 输入政策额外禁止 float，并限制 Python `int` 的安全范围。

上游测试还提及可选的 `es6testfile100m.txt.gz` 大型数值语料；该文件未随 `v0.1.4` 标签的仓库提供，本次依范围限制未下载，逐项数量无法从现有材料确定，不能计入“未覆盖向量数”。因此，26 个 Appendix B 示例支持但不等同于对完整数值空间的穷尽验证。

## 6. PAI 允许输入的差分结果

每组同时比较规范化字符串、UTF-8 字节及其 SHA-256；要求三者在双方接受时完全一致。

| 用例组 | 数量 | 结果 | 覆盖重点 |
| --- | ---: | ---: | --- |
| 基本结构 | 10 | 10/10 | 空对象/数组、嵌套、所有标量、混合类型、不同插入顺序 |
| Unicode 与字符串 | 9 | 9/9 | ASCII、中文、多语言、补充平面、组合与预组合、引号/反斜杠/斜线、U+2028/U+2029、DEL |
| 对象键排序 | 5 | 5/5 | ASCII、BMP、补充平面，以及 U+10000 在 UTF-16 序中先于 U+E000 的关键组合 |
| 安全整数 | 6 | 6/6 | 0、正负一、`±(2^53-1)` 及混合结构 |
| 控制字符 | 32 | 32/32 | `U+0000..U+001F` 逐项检查短转义与 `\u00xx` 形式 |
| **设计用例合计** | **62** | **62/62** | 0 差异 |
| 确定性生成差分 | 2000 | 2000/2000 | seed `310001`、最大深度 4；随机混合上述字符、键、结构和安全整数 |

生成差分的 2000 个规范化字节流按顺序计算的汇总 SHA-256 为 `168d5557602489228bbf6b0127b9a91c7bec485b7cfbab15fde3088f90a82031`。该摘要只用于记录本次确定性运行，不是新的 PAI Digest profile。

观察到的关键语义一致：

- 对象键按原始字符串的 UTF-16 code unit 排序；补充平面代理对按 UTF-16，而不是按 Unicode code point 排序；
- 控制字符按 RFC 规则转义，普通非 ASCII 字符、U+2028、U+2029 和 DEL 直接以 UTF-8 表达；
- 组合字符和预组合字符保持原样，两者都不隐式执行 Unicode NFC/NFD；
- 安全整数的十进制表达没有差异，`bool` 在双方均先于整数分支处理。

### 6.1 Manifest 摘要保持性

Harness 用现行 `seal_manifest()` 处理一个合成的合法 Manifest，再用 `manifest_digest_input()` 排除顶层 `canonical_digest`。结果是：

- 封存结果通过现有 `validate_manifest()`；
- 排除集合未变，`canonical_digest` 不进入自身摘要输入；
- PAI 与 `rfc8785.dumps()` 对摘要输入的规范化字节一致；
- 用外部字节计算的 SHA-256 等于现有封存值和 `compute_manifest_digest()` 的结果：`32fbe36e0ff9b55e49c3b6be2dbc846fd82ee0967f4b8dd06b0fe119727fb1a0`。

这仅证明该代表性 Manifest 上的函数输出一致；本次没有改动任何现有 Manifest。

## 7. PAI 拒绝输入的差分结果

18/18 个拒绝边界都按 PAI 既有政策被拒绝；外部库接受其中 6 个，拒绝 12 个：

| 输入类别 | PAI 实际行为 | `rfc8785==0.1.4` 实际行为 | 结论 |
| --- | --- | --- | --- |
| `2^53`、`-(2^53)`、`±2^54` | `ArchiveRuleError`，超出安全整数 | `IntegerDomainError`，共 4 项拒绝 | 边界一致，异常类型不同 |
| 有限 float `1.0`、`-0.0`、`1.5`、`1e30`、`2e-3`、`1e-27` | 全部 `ArchiveRuleError` | 全部接受并产生 RFC/JCS 数字字符串，共 6 项 | **必须保留 PAI 前置类型校验** |
| NaN、正/负无穷 | float 一律拒绝 | `FloatDomainError`，共 3 项拒绝 | 都拒绝，原因层次不同 |
| 孤立高代理作为值、孤立低代理作为键 | 原始 `UnicodeEncodeError` | 值得到 `CanonicalizationError`；键泄漏原始 `UnicodeEncodeError` | 都拒绝；异常契约不稳定 |
| 非字符串键、`set`、`Decimal` | `ArchiveRuleError` 不支持类型 | `CanonicalizationError`，共 4 项拒绝 | 都拒绝；非 JSON 类型不属于 PAI 允许范围 |

因此，复用不能只把 `jcs_canonicalize()` 的实现体换成 `rfc8785.dumps()`。入口仍须先递归验证 PAI 允许的类型和整数范围，再调用外部库；输出或异常还要映射为 PAI 的稳定结果模型。

本次还暴露了一个现有实现的错误边界：PAI 对孤立代理通常没有统一封装为 `ArchiveRuleError`，而是让 `UnicodeEncodeError` 直接逸出；外部库在孤立代理键上也有原始 `UnicodeEncodeError` 泄漏。数据并未被错误接受，但若未来采用统一入口，应另行设计和测试错误规范化，不能把该观察静默写成行为一致。

## 8. 性能观察

同一进程对代表性允许输入做 warm-up 后，用 `timeit.repeat` 测量 7 组、每组 2000 次：

| 实现 | 每次中位耗时 | 相对结果 |
| --- | ---: | --- |
| PAI `jcs_canonicalize()` + UTF-8 编码 | 约 33.5 微秒 | 1.72 倍于外部库 |
| `rfc8785.dumps()` | 约 19.5 微秒 | 本轮样本较快 |

这是单个 Windows/CPython 3.15.2 环境、单个输入上的微基准，不包含生产集成、错误处理、前置 PAI 校验或大文档吞吐，不能单独作为选型依据。

## 9. 风险与维护考虑

- 新增第三方依赖会增加供应链、版本锁定、许可证归档和未来 Python 兼容性责任；该包的许可证清晰且无运行时传递依赖，是正面因素。
- PyPI classifier 仍为 Beta，版本号是 `0.1.x`；本次维护观察不构成长期维护承诺。
- RFC/JCS 允许有限浮点，PAI 明确禁止；任何封装都必须让 PAI 政策先于库的默认能力生效。
- 异常层次不完全相同，代理边界还可能逸出原始编码异常；PAI 需要统一错误码，不能把库异常直接暴露为公共契约。
- 本轮证据覆盖 RFC Appendix B 和官方仓库公开向量，没有穷尽所有 IEEE-754 位模式或所有未来 Unicode/Python 版本；实际替换前仍须固定版本并纳入 PAI 回归向量。
- 本实验不证明 Manifest 文件来源可信、路径安全、批准授权或任何 AcquisitionPlan 摘要 profile；标准规范化库只解决字节序列化问题。

## 10. 推荐及后续条件

选择 **B** 的理由是：现有证据足以支持外部实现作为未来规范化底层和差分 oracle，且在 PAI 允许输入上未发现差异；但有限 float 的接受范围明确宽于 PAI，错误契约也未完全一致，所以薄封装必须包含独立 PAI 输入校验和错误映射。没有足够证据选择“直接替换”的 A；其成熟度和差分结果也不支持以性能或需求为由判定当前实现应永久保留的 C。

若所有者未来另行批准生产改造，建议顺序为：固定依赖与许可证归档 → 定义并测试 PAI 递归输入 guard → 定义异常归一 → 运行现有完整回归和新增边界向量 → 才评审是否替换单一规范化函数。SHA-256、安全整数边界、Manifest 排除集合及现有公共 API 均不在本次授权内。

## 11. 实验文件与参考来源

新增实验材料：

- `experiments/jcs-poc/run_poc.py`：独立差分 harness；
- `experiments/jcs-poc/results.json`：本次完整结果，含逐例证据和失败列表（均为空）；
- `experiments/jcs-poc/requirements.lock`：固定 wheel 版本与哈希；
- `experiments/jcs-poc/README.md`：隔离复现说明；
- `experiments/jcs-poc/THIRD_PARTY_NOTICES.md`：夹具来源和许可说明；
- `experiments/jcs-poc/reference/`：6 组公开参考向量及上游 Apache-2.0 许可文本。

参考来源：

- RFC 8785，尤其是 §3.2.2.3、§3.2.3 和 Appendix B：<https://www.rfc-editor.org/rfc/rfc8785.html>
- `rfc8785.py` 官方仓库及 `v0.1.4` 标签：<https://github.com/trailofbits/rfc8785.py/tree/v0.1.4>
- 包文档：<https://trailofbits.github.io/rfc8785.py/>
- PyPI 项目：<https://pypi.org/project/rfc8785/0.1.4/>
- 上游注明的参考实现：<https://github.com/cyberphone/json-canonicalization>

本 PoC 没有修改 `tools/archive_rules.py`、生产 Schema、现有测试、正式依赖或已批准文档，没有配置数据库、下载模型/数据集或执行真实归档操作，也没有关闭或修改任何 OD。测试通过仅说明上述受测边界得到验证。
