# PAI-33：JCS 外部库适配层隔离 PoC

> **POC REPORT — NO PRODUCTION ADOPTION APPROVED**
>
> 基线：`main` / `origin/main` 的 `ac15fa6c6a32e9224c3e29663eb0aa6874f9b4fe`。实验日期：2027-01-02（UTC）。本文只报告隔离原型的实验证据，不批准修改 `tools/archive_rules.py`、正式依赖、Schema、D1–D12、OD 或已批准设计决定。

## 1. 结论

**适配层在本次受测的 PAI JSON 输入域内可行。**

原型在调用 `rfc8785==0.1.4` 之前遍历完整输入树，执行 PAI 当前的类型、float、安全整数、字符串键和 Unicode 标量值检查。它保留了 PAI-31 全部 62 个允许输入的规范化文本、UTF-8 字节和 SHA-256；PAI-31 全部 18 个拒绝输入以及新增嵌套和代理用例均在外部库被调用前由 PAI 政策层拒绝。

原型还验证了三种可区分的失败来源：PAI 输入政策拒绝、通过前置校验后的外部规范化失败，以及适配层输出契约失败。错误不会被替换为默认值、空字符串或成功结果，原始异常类型和消息在结构化错误中保留。

该结论不包含生产采用决定。循环引用和超过 Python 当前递归能力的深层容器仍会触发原始 `RecursionError`，永久异常接口、深度策略和循环容器政策也尚未批准。

## 2. 范围、基线与输入

- 只读导入 `tools/archive_rules.py` 的现有 `jcs_canonicalize()`、`ArchiveRuleError` 和 `MAX_SAFE_INTEGER`；
- 只读导入 PAI-31 `experiments/jcs-poc/run_poc.py` 的允许/拒绝用例生成器；
- 新适配器、测试 harness 和结果全部位于 `experiments/jcs-adapter-poc/`；
- 第三方库只安装在仓库外的新临时虚拟环境，环境中第三方 distribution 只有 `rfc8785==0.1.4`；
- 不修改生产代码、Manifest、SHA-256 计算、`canonical_digest` 排除规则、正式依赖或治理文件。

实际环境：Windows 10 AMD64、CPython 3.15.2、`pip==26.2.2`、`rfc8785==0.1.4`。固定 wheel 的 SHA-256 为 `520d690b448ecf0703691c76e1a34a24ddcd4fc5bc41d589cb7c58ec651bcd48`。该候选的来源、Apache-2.0 许可和维护观察沿用 PAI-31 报告，本次没有改变依赖批准状态。

## 3. 适配层原型

入口形状为 `JcsAdapter.canonicalize(value) -> str`，与现有函数返回字符串的形式一致。处理顺序固定为：

1. **完整 PAI 前置校验。** 从根递归遍历所有对象成员、数组/元组元素和字典键；任何非法节点都会在外部调用前拒绝。
2. **外部规范化。** 只有完整树通过后才调用 `rfc8785.dumps(value)`；外部库返回 `bytes`。
3. **适配层输出检查。** 要求返回类型恰为 `bytes`，并以严格 UTF-8 解码为 `str`。类型或 UTF-8 不合约就抛出适配层契约错误。

前置校验保留的 PAI 规则：

- 接受 `None`、布尔值、字符串、对象、数组以及现有 Python 实现接受的元组；
- 接受绝对值不超过 `9007199254740991` 的整数；
- 递归禁止所有 `float`，包括有限值、负零、NaN 和无穷；
- 对象键必须全部是字符串；
- 字符串值和字符串键都必须是可严格编码为 UTF-8 的 Unicode 标量值，孤立高/低代理字符在调用外部库前拒绝；
- 其他类型继续拒绝，不通过强制转换把它们变成 JSON 值。

前置校验在外部调用之外执行，策略异常不会被错误地归入“外部库拒绝”。适配器也不把外部库的宽输入能力当作 PAI 政策。

## 4. 异常模型与原因保留

| 阶段 | 原型异常 | 触发条件 | 原异常/原因处理 |
| --- | --- | --- | --- |
| PAI 输入政策拒绝 | `PaiInputPolicyError`，继承既有 `ArchiveRuleError` | 完整树中的类型、范围、键或 Unicode 不合 PAI 政策；外部库尚未调用 | 保存稳定 `code`、`path`、`reason`；代理错误还保存原始 `UnicodeEncodeError` 类型和消息并保留异常链 |
| 外部规范化库失败 | `ExternalNormalizerError`，继承 `ValueError` | PAI 校验已通过，但外部调用抛出 `CanonicalizationError` 或其他异常 | `code` 区分预期的外部拒绝与意外失败；保存原始异常类型和完整消息并保留异常链 |
| 适配层自身错误 | `AdapterContractError`，继承 `ValueError` | 外部调用返回后，结果不是 `bytes` 或不是合法 UTF-8 | 使用独立 `adapter_output_contract` 阶段；同样保留可用的原始解码异常，不返回占位字符串 |

PAI 政策错误码使用 `JCS_FLOAT_FORBIDDEN`、`JCS_INTEGER_OUT_OF_RANGE`、`JCS_OBJECT_KEY_NOT_STRING`、`JCS_STRING_INVALID_UNICODE` 和 `JCS_UNSUPPORTED_TYPE`。外部阶段使用 `JCS_EXTERNAL_CANONICALIZATION_REJECTED` 与 `JCS_EXTERNAL_UNEXPECTED_FAILURE`；适配层阶段使用 `JCS_ADAPTER_OUTPUT_NOT_BYTES` 与 `JCS_ADAPTER_OUTPUT_INVALID_UTF8`。这些名称是 PoC 诊断设计，尚未成为批准的生产错误码。

`PaiInputPolicyError` 仍可被现有 `except ArchiveRuleError` 捕获，便于评估兼容性；外部和适配层故障保持为不同异常类，避免丢失发生阶段。异常对象和 `results.json` 均保留原因，不用宽泛捕获把失败伪装成空值。

## 5. 差分结果

每组都在仓库外临时环境中实际运行；完整逐例证据位于 `experiments/jcs-adapter-poc/results.json`。

| 测试组 | 通过/总数 | 实际结果 |
| --- | ---: | --- |
| PAI-31 全部允许输入 | 62/62 | 现有实现与适配层都接受；规范化文本、UTF-8 字节和 SHA-256 全部一致；每个用例外部规范化器恰调用 1 次 |
| 兼容性补充：元组 | 3/3 | 空元组、混合元组和嵌套元组继续与现有实现一致；总计 65 个允许差分全部一致 |
| PAI-31 全部拒绝输入 | 18/18 | 现有实现和适配层都拒绝；适配层全部为 `PaiInputPolicyError`，外部调用次数均为 0 |
| 嵌套非法值 | 7/7 | 嵌套 float、超范围整数、非字符串键、set、Decimal、代理字符值和键全部在前置阶段拒绝，外部调用次数均为 0 |
| 孤立代理位置矩阵 | 6/6 | 高/低代理分别作为根值、根键、元组内值和嵌套字典键时全部得到同一 PAI policy `code`，外部调用次数均为 0 |
| 故障注入 | 5/5 | 3 个外部阶段错误与 2 个适配层输出契约错误全部准确分类，原始原因保留，外部桩均被调用 1 次 |

PAI-31 拒绝组中的 6 个有限 float 是重点：`rfc8785` 本身会接受它们，但适配层对 6 项都在调用前拒绝，因此没有因为外部库更宽而放行。NaN、无穷、超范围整数、非字符串键、set、Decimal 同样没有进入外部库。

### 5.1 嵌套路径与原因

新增嵌套用例把有效字段或元素放在非法值之前，以验证校验遍历完整树而不是只检查首项。例如：

- `{"outer": [0, {"bad": 1.5}]}` 报 `JCS_FLOAT_FORBIDDEN`，路径 `$["outer"][1]["bad"]`；
- 嵌套 `2^53` 报 `JCS_INTEGER_OUT_OF_RANGE`，路径 `$["outer"][1]`；
- 嵌套 set、Decimal 报 `JCS_UNSUPPORTED_TYPE`，保留具体类型名；
- 嵌套非字符串键在包含该键的对象处报 `JCS_OBJECT_KEY_NOT_STRING`；
- 嵌套孤立代理值和键报 `JCS_STRING_INVALID_UNICODE`，并可定位到对应成员路径。

这些错误均是 `ArchiveRuleError` 子类，原有人类可读原因仍保留在 `reason` 中，同时增加机器可定位的 `code` 与 `path`。

### 5.2 孤立代理字符

PAI-31 已证明现有实现可能让原始 `UnicodeEncodeError` 逸出，而外部库对代理值包装为 `CanonicalizationError`、对代理键则同样泄漏原始编码异常。PAI-33 的适配层在进入外部库前检查全部字符串值和键，因此高代理、低代理以及嵌套位置均统一成为 `PaiInputPolicyError`：

- 阶段固定为 `pai_input_policy`；
- 错误码固定为 `JCS_STRING_INVALID_UNICODE`；
- 原始异常类型记录为 `UnicodeEncodeError`，原始消息保留；
- 根值与根键不再具有不同的公开异常类型；
- 外部调用计数为 0，原始编码异常不会直接穿透公共入口。

这一处理只拒绝无效 Unicode 数据，不把孤立代理替换、删除或映射为其他字符。

### 5.3 故障注入与三类错误的区分

为了覆盖正常输入不会触发的保护路径，harness 用内存中的替代 normalizer 注入受控故障，不修改真实库：

1. 抛出 `rfc8785.CanonicalizationError`：适配层报告 `external_rfc8785` / `JCS_EXTERNAL_CANONICALIZATION_REJECTED`，原异常为 `CanonicalizationError`；
2. 抛出原始 `UnicodeEncodeError` 或 `RuntimeError`：仍归入外部阶段，报告 `JCS_EXTERNAL_UNEXPECTED_FAILURE`，分别保留原类型和消息；
3. 返回字符串而非字节：归入 `adapter_output_contract` / `JCS_ADAPTER_OUTPUT_NOT_BYTES`；
4. 返回非法 UTF-8 `b"\xff"`：归入 `adapter_output_contract` / `JCS_ADAPTER_OUTPUT_INVALID_UTF8`，保留 `UnicodeDecodeError`。

五项均只产生异常，没有返回默认值或部分结果。正常真实库运行中，所有允许输入均成功；故障注入只验证适配层自身的错误边界。

## 6. 尚未解决的边界

PoC 没有把“所有 Python 可构造容器”都宣称为受支持 JSON 输入：

| 探针 | 现有实现 | 适配层原型 | 判断 |
| --- | --- | --- | --- |
| 自引用列表 | 原始 `RecursionError` | 前置校验中原始 `RecursionError`；外部调用 0 次 | 不是可由 JSON 表示的树；仍需决定正式政策是结构化拒绝循环，还是保留现有限制 |
| 1500 层嵌套列表 | 原始 `RecursionError` | 前置校验中原始 `RecursionError`；外部调用 0 次 | 依赖 Python 递归上限；正式生产适配层需要明确深度策略和稳定错误码 |

共享同一个子对象但不存在环的普通 Python DAG 在本次探针中可正常规范化为重复的 JSON 树；这是 Python 对象图特征，不表示 PAI 引入新的 JSON 类型。

因此，本次可行结论限定于无环、处于可处理深度的 JSON 输入树。永久实现还需所有者另行决定循环容器和最大深度政策，并决定采用显式遍历、受控递归深度还是其他实现。不能通过捕获 `RecursionError` 后返回空字符串来掩盖这一问题。

适配层的运行时输出契约只能确认返回类型为字节且可严格解码为 UTF-8，不能独立判断“合法 UTF-8 但规范化字节错误”的情况。后者依赖固定的外部库版本、PAI-31 向量和回归测试，不能由适配层自身证明。

其他未决事项包括：固定生产错误类/错误码和路径语法；决定是否保留 `ArchiveRuleError` 兼容层；补充极端 Python 子类、性能、内存和长期依赖维护评估。本次没有决定 AcquisitionPlan Snapshot Digest profile，也没有修改 Manifest 摘要语义。

## 7. 交付物与验证

新增文件：

- `experiments/jcs-adapter-poc/adapter.py`：前置校验、外部调用、输出检查及三层异常原型；
- `experiments/jcs-adapter-poc/run_adapter_poc.py`：差分、嵌套、代理、故障注入和未决边界探针；
- `experiments/jcs-adapter-poc/results.json`：逐例结构化结果；
- `experiments/jcs-adapter-poc/requirements.lock`：唯一第三方 wheel 及固定哈希；
- `experiments/jcs-adapter-poc/README.md`：仓库外隔离复现说明；
- `docs/32-jcs-adapter-poc.md`：本报告。

实际验证结果：

- 新适配层 PoC 退出码 `0`；六个计分测试组分别以 62/62、3/3、18/18、7/7、6/6、5/5 通过，无失败；
- 循环引用和深层嵌套探针按设计列入“尚未解决”，未计作通过或隐藏为成功；
- 项目既有完整回归实测 316/316 通过：Draft 2020-12 元 Schema 10/10、Schema 样本 155/155、独立规则测试 151/151，失败、错误和跳过均为 0；
- 新增报告通过 Markdown 标题、表格、引用和空白检查，Git 差异只包含本任务文件；
- 实验依赖只存在于仓库外临时环境，没有修改正式依赖清单。

本次结果证明适配层原型在受测 PAI 输入域内可行，但没有批准生产采用 `rfc8785`、确定永久异常契约或修改现有实现。
