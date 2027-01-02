# PAI-38：JCS 分帧适配器端到端集成 PoC

> **STATUS: INTEGRATED ADAPTER POC — NO PRODUCTION ADOPTION APPROVED**
>
> 基线：`main` / `origin/main` 的 `b3b885fa5f6f5633f65e50598bbafbdca4204b22`。实验日期：2027-01-02（UTC）。本报告只验证隔离组件组合，不批准生产实现、正式深度、节点/字节预算或生产技术采用。

## 1. 结论

**完整链路可以可靠组合，值得进入下一阶段评审；当前不能据此决定替换生产规范化核心。**

- 151 个分组用例全部通过：PAI-33 允许 62/62、拒绝 18/18；PAI-37 场景 31/31；深度边界 24/24；外部失败边界 2/2；故障注入 5/5；资源对比 9/9。各组合有重叠，数量不是独立覆盖率声明。
- 只有 PAI-37 C 前置校验成功后才调用 `rfc8785==0.1.4`；政策拒绝时外部调用和摘要计算均为 0。
- 外部输出必须先是 `bytes`，再严格 UTF-8 解码成功，随后才允许计算 SHA-256；校验、外部调用或输出契约任一步失败都没有摘要或结果对象。
- PAI-33 的三类异常边界得到保留。PAI-37 的政策异常被薄映射为 PAI-33 输入政策异常子类；外部异常和输出契约异常直接复用 PAI-33 类型并保留原始 cause。
- 未设置上限的 1500 层输入通过 PAI-37 迭代校验后，由外部库自身抛出 `RecursionError`；集成层将其归入 `external_rfc8785/JCS_EXTERNAL_UNEXPECTED_FAILURE`，没有伪装成 PAI 深度超限。
- 性能结论有取舍：C 在深链和长键上有明显内存优势，并能处理生产旧实现 512 层时的递归失败；但当前生产内建实现在多数可成功完成的场景中完整链更快，5 万宽 dict/list 上 C 的完整链还受外部库成本主导。因此集成可靠性已得到验证，生产替换仍需所有者结合安全收益、依赖和性能做决定。

## 2. 组件复用与差异

| 层次 | 复用来源 | 本实验处理 |
| --- | --- | --- |
| PAI 输入政策、类型、Unicode、循环、深度 | PAI-37 `validate_compact_lazy()` | 直接调用，不复制第三套遍历逻辑 |
| 输入政策异常概念 | PAI-33 `PaiInputPolicyError` | 子类 `IntegratedInputPolicyError` 保留 stage/code/path/reason/original，并增加 `max_depth/observed_depth` |
| 外部规范化失败 | PAI-33 `ExternalNormalizerError` | 直接复用，保存原始异常并 `raise ... from exc` |
| 输出契约失败 | PAI-33 `AdapterContractError` | 直接复用 bytes 与严格 UTF-8 检查 |
| RFC 8785 实现 | 固定 `rfc8785==0.1.4` | 仅在校验成功后调用 |
| 摘要 | Python 标准库 `hashlib.sha256` | 只对已检查的实际规范化 UTF-8 bytes 计算 |

与 PAI-33 原型的 PoC 差异：

1. PAI-33 使用自己的递归政策校验并返回 `str`；本集成使用 PAI-37 C 的紧凑分帧、延迟路径校验。
2. PAI-37 直接抛出的 `BoundaryPolicyError` 使用 `pai_container_policy` 阶段；集成适配器将它映射为 PAI-33 风格的 `pai_input_policy` 阶段，错误码、路径、原因不变。这是薄映射，不是第二套验证。
3. 集成政策异常新增深度字段，使 cap、观测深度可机器检查；这是 PoC 诊断调整，不是生产接口批准。
4. 集成适配器返回冻结的 `CanonicalizationResult(canonical_utf8: bytes, sha256: str)`；PAI-33 原型只返回规范化字符串，没有内建摘要。

## 3. 完整调用链

`IntegratedJcsAdapter.canonicalize(value)` 的顺序固定为：

1. 调用 PAI-37 `validate_compact_lazy(value, max_depth=cap)`。失败则映射政策异常并立即结束。
2. 增加外部调用计数并调用 normalizer；默认是 `rfc8785.dumps`。
3. 预期外的任何外部异常均建立 `ExternalNormalizerError` 并以原异常为 cause；已知 `CanonicalizationError` 使用单独错误码。
4. 检查返回对象是 `bytes`，否则建立 `JCS_ADAPTER_OUTPUT_NOT_BYTES`。
5. 对 bytes 做严格 UTF-8 解码检查，否则建立 `JCS_ADAPTER_OUTPUT_INVALID_UTF8`，解码异常为 cause。
6. 仅在上述全部成功后增加摘要计数并计算 SHA-256，返回包含原始 bytes 和摘要的冻结对象。

正常成功路径保存同一份已检查 bytes，不重新编码字符串，也不在失败时暴露部分结果。

## 4. 异常分类与验证

| 失败来源 | 阶段/类型 | 错误码示例 | 调用/摘要计数 | 原因保留 |
| --- | --- | --- | --- | --- |
| PAI 政策 | `pai_input_policy` / `IntegratedInputPolicyError` | float、整数、Unicode、循环、深度 | 外部 0，摘要 0 | code/path/reason；Unicode 保留原编码异常信息 |
| 外部库已知拒绝 | `external_rfc8785` / `ExternalNormalizerError` | `JCS_EXTERNAL_CANONICALIZATION_REJECTED` | 外部 1，摘要 0 | `__cause__` 是注入的 `CanonicalizationError` |
| 外部库意外失败 | 同上 | `JCS_EXTERNAL_UNEXPECTED_FAILURE` | 外部 1，摘要 0 | RuntimeError/原始编码错误/RecursionError 类型和消息保留，cause 为原异常 |
| 输出不是 bytes | `adapter_output_contract` / `AdapterContractError` | `JCS_ADAPTER_OUTPUT_NOT_BYTES` | 外部 1，摘要 0 | 类型名称保留，无 cause |
| 输出非法 UTF-8 | 同上 | `JCS_ADAPTER_OUTPUT_INVALID_UTF8` | 外部 1，摘要 0 | cause 为 `UnicodeDecodeError` |

故障注入使用合法输入 `{"ok":[1,true,null]}` 和受控 normalizer，不修改真实库。三种外部异常及两种输出契约错误全部准确分类；三个外部注入异常核对 cause 对象身份，非法 UTF-8 输出核对生成的 `UnicodeDecodeError` cause 类型。所有五个失败场景摘要次数均为 0，外部调用各 1 次。

## 5. 正确性与深度边界

### 5.1 回归

- PAI-33 的 62 个允许输入全部成功，规范化 bytes 与固定 `rfc8785` 基准及 PAI-33 原型逐字节相同，SHA-256 正确，外部与摘要各调用 1 次。
- PAI-33 的 18 个拒绝输入全部保持 PAI 政策拒绝；与 PAI-33 原型比较，stage、code、path、reason 相同，外部和摘要各 0 次。
- PAI-37 的 31 个场景全部与预期一致；接受输出逐字节等于外部基准，拒绝错误与 PAI-37 原校验器的 path/reason/深度字段一致。
- 循环、合法共享、非字符串键、非法 Unicode、float、超安全整数、set、超深输入均在以上集合中覆盖；共享引用继续按出现位置遍历，没有缓存或去重。

### 5.2 候选深度上限矩阵

64、128、256、512 四个 cap 分别测试 list 与 dict/list 交替结构的 exact cap、cap+1 和 1500 层输入，共 24 项：

- exact cap 的合法 list 与交替结构均成功，输出与固定基准逐字节一致，外部和摘要各 1 次。
- cap+1 及 1500 层输入全部得到 `pai_input_policy/JCS_CONTAINER_DEPTH_EXCEEDED`；`max_depth=cap`、`observed_depth=cap+1`，外部与摘要计数均为 0。
- 迭代校验器在 cap+1 即停止，1500 层不会继续遍历到外部库。

这些 cap 是实验输入参数，没有任何值被批准为正式限制。递归限制开始和结束均为 1000。

### 5.3 外部库自身边界

在 `max_depth=None` 下，1500 层嵌套 list 和 1500 层 dict/list 交替结构均通过 PAI-37 C 的迭代政策校验，因此外部调用计数为 1。随后 `rfc8785.dumps()` 抛 `RecursionError`：

- 顶层为 `ExternalNormalizerError`；
- 阶段为 `external_rfc8785`，错误码为 `JCS_EXTERNAL_UNEXPECTED_FAILURE`；
- `original_type=cause_type=RecursionError`；
- 摘要计数为 0。

这证明集成层能区分“PAI 配置深度拒绝”与“外部库实现边界”；不会把外部 RecursionError 改写为 `JCS_CONTAINER_DEPTH_EXCEEDED`，也不会将摘要暴露为成功。

## 6. 三链资源对比

A 是当前生产 `jcs_canonicalize()` 加 UTF-8 编码和 SHA-256，只作为参考，未修改；它的解析/规范化与政策递归不可分离，所以校验耗时单独标为不可用。B 是 PAI-33 适配器规范化后，在实验包装器中补 UTF-8 编码与 SHA-256，以便公平比较规范化加摘要；其摘要调用次数未内建计数。C 是集成适配器完整链。

时间为毫秒；峰值为单次调用新增 Python 分配的 MiB。生产 A 与 PAI-33 B 是递归实现，没有显式迭代栈，故栈列为空；节点数是按逻辑出现次数统计的统一指标。输入构造不计入峰值。

| 场景 | 节点 | B/C 校验 ms | 完整 ms A / B / C | 完整峰值 MiB A / B / C | C 栈 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 深层 list 256 | 257 | 0.121 / 0.199 | 0.121 / 0.223 / 0.304 | 0.135 / 0.150 / 0.064 | 256 |
| 深层 list 512 | 513 | 0.270 / 0.394 | A 失败 / 0.484 / 0.630 | A 失败 / 0.487 / 0.126 | 512 |
| 交替结构 256 层 | 257 | 0.296 / 0.325 | 0.394 / 0.681 / 0.702 | 0.162 / 0.222 / 0.097 | 256 |
| 宽 dict 50000 | 50001 | 30.543 / 16.932 | 59.288 / 121.376 / 109.290 | 4.123 / 7.795 / 7.795 | 1 |
| 宽 list 50000 | 50001 | 7.027 / 6.484 | 6.930 / 18.856 / 18.175 | 2.882 / 0.681 / 0.681 | 1 |
| 深度 64 × 宽度 16 | 1025 | 0.781 / 0.489 | 1.395 / 2.698 / 2.409 | 0.054 / 0.116 / 0.116 | 64 |
| 64 层长键成功 | 65 | 0.167 / 0.120 | 0.604 / 0.407 / 0.363 | 0.056 / 0.274 / 0.042 | 64 |
| 8191 节点二叉树 | 8191 | 1.715 / 3.746 | 2.256 / 4.045 / 6.001 | 0.032 / 0.038 / 0.037 | 12 |
| 共享 dict 引用 1000 次 | 9001 | 6.577 / 4.610 | 10.958 / 21.704 / 19.969 | 0.234 / 0.194 / 0.193 | 2 |

结果说明：

- C 在宽 dict、宽 list、混合、长键和共享输入上的政策校验比 PAI-33 递归校验快；在深 list 和二叉树这种标量多/深递归结构上，递归校验有时更快。
- C 完整链通常比 B 更省峰值，但完整链同时受 `rfc8785.dumps()` 的时间/内存影响。5 万宽 dict/list 中外部库决定完整峰值，C 的校验器本身仅约 2.4/1.8 KB。
- 当前生产内建实现 A 在除深层 512 失败及长键外，多数完成场景的完整耗时低于 B/C；宽 dict 约 59.3 ms，对比 C 的 109.3 ms。不能把组件安全/边界改进表述为普遍速度提升。
- A 在 512 层失败，C 完成且输出逐字节正确；PAI-33 B 也完成，但完整峰值约 0.487 MiB，是 C 0.126 MiB 的近四倍。C 对深度和长键的显式栈/延迟路径收益成立。
- B/C 在成功场景均输出与 A 相同的 bytes 和 SHA-256；C 的实际 bytes 也用于摘要，不是重新从字符串编码得到另一份数据。

以上是单机隔离测量，不是生产吞吐或容量承诺。

## 7. 未覆盖事项、推荐与交付

未覆盖：并发和验证期间输入被其他线程修改、跨 Python/平台矩阵、长期吞吐、极端故障下的资源上限、输出契约 bytes 子类行为、normalizer 返回“合法 UTF-8 但内容错误”字节时的语义检测，以及正式节点/字节预算。`tracemalloc` 不统计输入常驻、解释器、原生扩展或系统映射。故障注入只验证适配器保护路径，不代表真实库会在这些合法输入上产生同样故障。

建议进入下一阶段设计评审，因为完整链的输入政策、循环/深度边界、外部失败、输出契约和摘要门控已经可以可靠组合。下一阶段应比较生产替换的安全收益、外部库维护/许可、递归余量、宽对象成本和上述性能回退，并由所有者决定正式深度、预算、错误接口及是否采用依赖。本 PoC 不作该采用决定。

新增文件：

- `experiments/jcs-integrated-adapter-poc/integrated_adapter.py`：薄集成适配器、结果和映射异常；
- `experiments/jcs-integrated-adapter-poc/run_integrated_poc.py`：回归、深度、外部边界、故障和资源测试；
- `experiments/jcs-integrated-adapter-poc/results.json`：逐例结果与资源数据；
- `experiments/jcs-integrated-adapter-poc/requirements.lock`：固定外部 wheel 与哈希；
- `experiments/jcs-integrated-adapter-poc/README.md`：仓库外复现说明；
- `docs/37-jcs-integrated-adapter-poc.md`：本报告。

实际验证：集成 harness 退出码 `0`，全部 151 个分组用例通过；递归限制前后均为 1000；项目完整回归另行实测 316/316 通过，失败、错误和跳过均为 0；报告 Markdown、表格、行尾和 Git 范围检查完成后只提交本任务新增文件。

本结果证明隔离集成方案可行，不等于生产实现完成、正式依赖获批或任何深度/预算政策生效。
