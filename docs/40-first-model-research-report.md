# PAI 第一份正式模型收藏价值研究报告

**状态：RESEARCH REPORT — OWNER REVIEW REQUIRED — NOT A COLLECTION OR ACQUISITION APPROVAL**

- 审计日期：2027-01-02（UTC+08:00）
- 仓库基线：`main`，`c0f7b5b45888a28b0c3581ddd9f1210124659676`
- 研究范围：任务列出的五个候选；只读取公开页面、固定 revision 的文件清单、小体积配置/许可证/说明及技术报告，没有下载权重，没有运行模型评测，没有创建资源记录、对象库或获取请求。
- 本报告只提出收藏建议。D7 来源与许可证接受、D8 获取授权、实际写入及后续 PAI 登记仍是独立的所有者决定。

**审查摘要。** 五个名称都在相应发布者的官方 Hugging Face 命名空间找到了真实仓库，并取得了固定 commit SHA；它们不是仅凭名称假定存在的模型。我的首要建议是 **有条件首选 `openai/gpt-oss-120b`**：它有明确可读的 Apache 2.0 权重仓库许可证、清楚的官方论文和代码来源、可核对的独立评测记录，以及足以代表 OpenAI 重返开放权重模型这一历史节点的意义，单一运行时表示的权重为 65.25 GB。这个选择是收藏判断，不是能力排行榜结论。

**`allenai/Olmo-3.1-32B-Think` 是研究可复现性最强、应紧随其后处理的候选**。它的密集 32B BF16 产物只有 64.47 GB，完整训练流程、公开数据池与检查点的证据最充分；但固定模型树没有单独的实际许可证文本，若干后训练数据集也未在元数据中声明许可证，所以先解决这些文件层面的缺口比仅凭标签写入更稳妥。若所有者的首要目标是“保存一个尽量开放的研究流程”且愿意先解决许可证表述问题，那么 OLMo 可以取代 GPT-OSS 成为第一个；本报告仍把 GPT-OSS 列为许可证证据更完整的首选。

五项的主权重合计为 **1,451.208 GB**，但只有第一项进入正式馆藏时只需准备所选表示 **65.277 GB** 的逻辑空间。这个数字不包括暂存、备份、文件系统开销、推理内存、模型转换或 OLMo 的其他检查点分支。PAI-47 已确认目前没有正式馆藏，因此五项与“已有馆藏”的重复度和馆藏增量全部是 **NOT DETERMINED**。

## 1. 研究范围、方法和证据等级

研究对象固定为：

1. `allenai/Olmo-3.1-32B-Think`
2. `openai/gpt-oss-120b`
3. `Qwen/Qwen3.8-27B`
4. `deepseek-ai/DeepSeek-V4.1-Flash`
5. `zai-org/GLM-5.3`

方法如下。

- 通过 Hugging Face 的公开 API 核对仓库身份、作者、创建/修改时间、gated 状态和树内文件元数据，并以固定 commit 读取 `README.md`、`config.json`、许可证及索引文件。五项在查证时均为公开、非 gated 仓库。
- 用官方模型卡、实际许可证、官方论文/报告和交叉链接确认身份。对 OLMo、GPT-OSS、GLM 的 arXiv HTML 全文做了针对性阅读；对 DeepSeek 的 51 页官方 PDF 重点阅读了第 1–4、7、20–22、25、32、37 页及目录。没有声称逐页审读全部附录。
- 用 Artificial Analysis 的公开页面作为独立第三方证据。其页面写明这些评测由 Artificial Analysis 独立测量；这仍不等于它使用了本次固定 commit 的权重，尤其不能把服务端点名称自动视为权重版本证明。
- 文件字节数来自固定 revision 的树元数据；GB 在本文均按 10 的 9 次方字节计算，GiB 则按 2 的 30 次方字节计算。`safetensors` 元数据中的 `total` 是存储张量元素计数，不总是等同于发布者宣传的“参数量”。

证据标签贯穿全文：

| 标签 | 本文中的含义 |
|---|---|
| `OFFICIAL_DIRECT` | 直接读取的发布者模型卡、配置、许可证、仓库树、官方论文/报告或官方账号页面；由原始元数据做的字节求和仍标此标签，并注明为计算。 |
| `INDEPENDENT_THIRD_PARTY` | Artificial Analysis 自己发布的测量或状态；不是本报告复测，也不保证测试的是同一 commit。 |
| `COMMUNITY` | 社区帖子、论坛、第三方转载或民间量化。本次没有用这类材料支撑收藏结论。 |
| `AI_INFERENCE` | 对证据的取舍、收藏价值和首选建议，可能与能力高低或所有者偏好不同。 |

## 2. 候选模型身份

| 候选 | 官方发布者及仓库归属 | 核实后的模型身份 | Hugging Face 仓库创建时间（UTC）与版本线索 | 结论 |
|---|---|---|---|---|
| OLMo 3.1 32B Think | Allen Institute for AI；`allenai` 组织 | `allenai/Olmo-3.1-32B-Think`；模型卡称 Olmo 3.1 32B Think，密集自回归语言模型，32.23B BF16 张量元素 | 2025-12-10T07:30:57Z；索引/card 指向 Olmo 3 系列、Dolma 3 与 Dolci 后训练流程 | **VERIFIED**，固定 SHA 见第 4 节 |
| gpt-oss-120b | OpenAI；`openai` 组织 | `openai/gpt-oss-120b`；117B 总参数、5.1B 激活，MoE，官方 MXFP4 发布格式 | 2025-08-04T22:33:06Z；官方博客、模型卡和 `openai/gpt-oss` 相互指向 | **VERIFIED** |
| Qwen3.8-27B | Qwen；`Qwen` 组织 | `Qwen/Qwen3.8-27B`；模型卡称 27B dense、原生视觉语言模型 | 2026-08-05T08:22:59Z；配置的 `model_type` 为 `qwen3_5`，卡称建立在 Qwen3.5 架构基础上，名称与内部类型不同本身不构成冒名 | **VERIFIED** |
| DeepSeek-V4.1-Flash | DeepSeek；`deepseek-ai` 组织 | `deepseek-ai/DeepSeek-V4.1-Flash`；官方报告称 552B backbone 加 196B Engram 的多模态 MoE | 2026-09-10T02:17:58Z；同仓库含官方技术报告和推理/评测说明 | **VERIFIED** |
| GLM-5.3 | Z.ai；`zai-org` 组织 | `zai-org/GLM-5.3`；官方卡称与 GLM-5.2 使用同一基座，收益来自后训练；配置为 GLM MoE DSA | 2026-08-25T06:42:50Z；card 指向 `zai-org/GLM-5` 代码仓库 | **VERIFIED** |

`OFFICIAL_DIRECT` 这些结论来自实际存在的官方命名空间仓库和发布者交叉链接，不是根据搜索摘要命名。未审计互联网上所有同名镜像；本次没有采用任何镜像、第三方重传、社区量化或派生模型的数据。没有发现足以把这些官方仓库认作冒名仓库的证据，但这也不是对账号安全的独立认证。

日期应分层理解：上表是仓库创建时间，不等同于模型首次发布、论文提交或权重上传完成的精确时刻。Artificial Analysis 另把 OLMo、GPT-OSS、Qwen、GLM 的发布日期分别写为 2025-12-12、2025-08-05、2026 年 8 月和 2026 年 8 月，这是 `INDEPENDENT_THIRD_PARTY` 信息。本次访问 Ai2 项目页得到 HTTP 403；访问 Qwen 的通用 `qwen3.8` 博客落点在 Qwen3.8-Max，而不是本候选的专门公告，所以没有把这两个页面当作已读的发布证明。

## 3. 官方来源、论文与查证边界

**OLMo。** 固定仓库的模型卡、配置及原研究论文可访问。模型卡引用 arXiv:2512.13961；本次读取的 v2 元数据为 2025-12-15 首次提交、2026-04-14 更新，标题是 **Olmo 3**。论文明确描述完整模型流程、公开数据混合/数据池和检查点。模型卡同时写 “logs (coming soon)”，因此不能把训练日志列为本次已确认可取得的材料，也不能把论文标题中的 Olmo 3 与仓库名 Olmo 3.1 的所有差异自动抹去。官方代码入口为 `allenai/OLMo-core`、`allenai/open-instruct` 和 `allenai/OLMo-Eval`。

**GPT-OSS。** Hugging Face 卡、官方博客 `Introducing gpt-oss`、arXiv:2508.10925v1（2025-08-08，标题 `gpt-oss-120b & gpt-oss-20b Model Card`）和 `openai/gpt-oss` 代码仓库交叉一致。模型卡要求使用 Harmony 响应格式。这里同时有模型卡型论文和官方说明，不是只有二手博客。

**Qwen。** 固定模型卡完整给出模型布局、能力控制与厂商评测；官方代码仓库为 `QwenLM/Qwen3.8`。本次没有在模型仓库、card 引文或官方组织页面中找到一个专门针对 Qwen3.8-27B 的独立长篇技术报告，所以把预训练语料、后训练算法细节和数据许可证保留为未知，而不是从同一家族的其它报告补写。

**DeepSeek。** 固定仓库直接包含 `DeepSeek_V41_Tech_Report.pdf`，可核对文件大小为 1,809,802 字节、SHA-256 为 `ba68e2e40408125ae6d2f63a9a241b61c739091c74ec1a2a7023c851eac08d`。报告 PDF 创建时间显示 2026-09-10；这与仓库创建时间相互支持。模型卡中的技术报告链接指向该固定仓库文件。没有把不存在的猜名 GitHub 仓库当成官方入口；可复用的是官方 HF 仓库自带说明和代码。

**GLM-5.3。** 固定模型卡、许可证和配置可访问；官方 GitHub 为 `zai-org/GLM-5`。模型卡引文是 arXiv:2602.15763v2，但该论文标题和摘要明确研究对象是 **GLM-5**，并非专门的 GLM-5.3 报告。论文中的 GLM-5 参数、层数和训练预算不能直接移植为 GLM-5.3 的事实。5.3 的直接证据主要是本仓库模型卡、配置、权重清单和许可证；没有把厂商文案升级为独立验证。

## 4. 固定 revision 与可复核的仓库快照

以下 SHA 是对应官方模型的 commit revision；本文的配置、卡、许可证和文件清单均按此版本理解，而不是浮动 `main`。

| 候选 | 固定 commit SHA | 固定树内文件数 | 固定树普通文件总字节数 |
|---|---|---:|---:|
| OLMo 3.1 32B Think | `97ade57a9cc55ed48bcd76be4b7a3b6fee61b80d` | 27 | 64,476,967,254 |
| gpt-oss-120b | `b5c939de8f754692c1647ca79fbf85e8c1e70f8a` | 37 | 195,764,040,609（含三套官方表示） |
| Qwen3.8-27B | `37561816e66b5b9153b1b64c10968c18c1e6f4a0` | 32 | 55,586,107,015 |
| DeepSeek-V4.1-Flash | `314113f8a7dadb388215396ba5fbee2c610a04d6` | 90 | 510,313,372,827 |
| GLM-5.3 | `ba32f8c19c8738e2c57c71798c601d477a7bf844` | 156 | 755,663,689,302 |

`OFFICIAL_DIRECT` 表中数值是 2027-01-02 对官方 HF 树元数据的求和。文件数包含 README、许可证、tokenizer、配置、索引以及仓库内报告/代码；包含目录后缀但并非普通文件的条目没有计入。模型的 `lastModified` 会继续变化，因此长期登记必须保存 commit、文件清单和后续摘要，而不能只留组织下的可移动名称。

OLMo 的模型卡介绍了 `step_XXX` 检查点分支并提示可用 `list_repo_refs` 枚举；本次只计量并核对所固定 commit 的最终模型树，**没有把中间检查点、分支或整套训练数据成本计入 64.48 GB**。其完整“model flow”若全部入藏，容量显然会更大，确切值本次没有计算。

## 5. 技术特征

### 5.1 OLMo 3.1 32B Think

- `OFFICIAL_DIRECT + AI_INFERENCE` 配置为 `Olmo3ForCausalLM`、64 层、hidden size 5,120、40 个 attention heads、词表 100,278、最大位置 65,536；索引均为 BF16。权重共 32,233,522,176 个张量元素。结合配置没有路由专家字段及密集权重形状，本文把它归为密集自回归 Transformer。
- `OFFICIAL_DIRECT` 模型卡说明它从 Olmo 3 的 32B 基座开始，经过 SFT、DPO、RLVR：SFT 用 Dolci-Think-SFT；偏好优化用 Dolci-Think-DPO；强化学习用带可验证奖励的 Dolci-Think-RL。长思考轨迹先于最终答案。论文概述还指出其训练目标包括长上下文、函数调用、代码、指令跟随和知识回忆；这些是发布者可核对的训练/评测目标，不是本报告实测能力。
- `OFFICIAL_DIRECT` 模型卡标注英语、知识截止 2024 年 12 月，并给出生成建议 temperature 0.6、top-p 0.95、最大 32,768 new tokens。模型卡称其为“fully-open”并强调开放数据、代码、检查点和训练流程；研究透明度是它相对于其它四项最有区分度的属性。

### 5.2 gpt-oss-120b

- `OFFICIAL_DIRECT` 官方卡称 117B 总参数、每 token 约 5.1B 激活，能装入单张 80 GB H100/MI300X；这是厂商部署说明，不是本机验证。配置为 36 层、hidden size 2,880、128 个路由专家、每 token 选 4 个、64 个 query heads 与 8 个 KV heads、head dim 64、最大位置 131,072。根目录 `config.json` 明示 MXFP4。官方还说明模型以 MXFP4 量化形式接受后训练，论文报告的全部评测使用同一量化。
- `OFFICIAL_DIRECT` 论文第 2.4–2.5 节称：在数万亿 token、聚焦 STEM/代码/通用知识的纯文本语料上预训练，采用 CBRN 内容过滤；之后使用类似 OpenAI o3 的 CoT RL 后训练推理与工具调用，并训练浏览、Python 和开发者函数工具。论文报告 120B 训练约需 210 万个 H100-hours。模型卡把浏览和 Python 视为需要相应工具环境的 agentic 能力，不是模型本身自带网络或执行环境。
- `OFFICIAL_DIRECT` 支持 low/medium/high 三档推理强度、完整推理轨迹的调试接口和 Harmony 格式；官方强调若直接用 `model.generate` 而不套格式可能工作不正确。论文正文写知识截止 2024 年 6 月，而 Artificial Analysis 页面写 2024-05-31；本报告保留差异，不擅自定义精确截止日。

### 5.3 Qwen3.8-27B

- `OFFICIAL_DIRECT` 模型卡称 27B dense，并指出其建立在 Qwen3.5 架构基础上。布局为 64 层、hidden size 5,120、词表填充至 248,320，每四层一个完整 gated attention，其余采用 Gated DeltaNet 线性注意力；同时含视觉编码器、图像/视频预处理配置和 MTP。官方明确称它是原生视觉语言模型，理解图像与视频；这使其成为五项中成本最低的多模态补充候选。
- `OFFICIAL_DIRECT` 控制项包括可关闭 thinking、`reasoning_effort` 和保留历史推理的 `preserve_thinking`。原生上下文为 262,144 token，卡称经 YaRN 类扩展可到 1,000,000；后一个数字是扩展能力，不能当作默认配置已经验证的一百万上下文。
- `INDEPENDENT_THIRD_PARTY` Artificial Analysis 的页面实际显示它支持 text/image/video 输入、256k 页面上下文，并以 Xhigh 档测试。官方卡对训练只一级概括为 “Pre-training & Post-training”，没有可核对的参数混合、语料配比、RL 算法或专用报告。独立强分数与训练透明度不足可以同时成立。

### 5.4 DeepSeek-V4.1-Flash

- `OFFICIAL_DIRECT` 官方技术报告和模型卡都描述：多模态 MoE，40 层 Causal Encoder-Decoder，即 20 层因果编码器加 20 层解码器；视觉编码器 DeepSeek-ViT 与文本从预训练早期联合处理。报告称 552B backbone 参数和 196B Engram 条件记忆；MoE 每层 1 个共享专家、384 个路由专家、每 token 激活 6 个。配置另显示最大位置 1,048,576。
- `OFFICIAL_DIRECT` 报告称 prefill 每 token 激活约 8B、decode 约 16B。CSA2 在跨层复用全局 KV/索引并分 Full、Reindex、Reuse 模式；前两层用滑动窗口注意力，SWA Bounded Replay 只重放近端窗口。发布者称 FP4 全局 KV 使其全局 KV 每 token 约 890 bytes，约为 DeepSeek-V4-Flash 的四分之一；持久 KV 约为八分之一。这些是发布者架构/测量声明，未在本机复现。
- `OFFICIAL_DIRECT` 报告与模型卡称从零在 45T 多模态 token 上训练；稀疏注意力先用 64K，34T token 后扩到 1M。后训练采用 SFT → RL → on-policy distillation，主要由大规模合成 agent task/环境与可验证奖励驱动；`reasoning_effort` 支持连续整数 1–100。报告还描述 mHC、Engram、DSpark 推测解码及层次稀疏索引器。创新密度和实现复杂度都很高，低激活参数不等于低权重存储。

### 5.5 GLM-5.3

- `OFFICIAL_DIRECT` 仓库配置为 `GlmMoeDsaForCausalLM`：78 层、hidden size 6,144、256 个路由专家加 1 个共享专家、每 token 8 个路由专家、head dim 192、词表 154,880、最大位置 1,048,576；根权重采用动态 FP8 E4M3、128×128 block quant。卡本身没有给出可直接引用的总参数量数字；HF `safetensors.total` 汇总为 753,329,940,480 个存储张量元素，本文把它当文件元数据，不拿它与其它架构的激活参数直接混算。
- `OFFICIAL_DIRECT` GLM-5.3 模型卡明确写它使用与 GLM-5.2 相同的基座，性能收益来自后训练，重点在复杂代码与长程 agentic 任务。支持 `reasoning_effort` 的 low/high/max，默认 max；chat 场景建议显式设置 `clear_thinking=true`。卡称 CyberGym 漏洞发现及利用链能力提升，并把快速出现的 cyber capability 写为观察结果；这是发布者的高影响能力主张，本次没有独立复现，也不把它当作对模型安全性的完整评估。
- `OFFICIAL_DIRECT + AI_INFERENCE` 所引用的论文是 GLM-5，正文称 744B 参数、40B 激活、80 层、28.5T 训练 token；这些数字只用于识别论文研究对象，**不用于替代 GLM-5.3 的参数/训练事实**。GLM-5.3 的独立技术报告、语料与后训练配方披露程度均低于其卡片的 headline 数字所可能暗示的程度。

## 6. 许可证、代码与数据权利

许可证结论只说明本次实际读到的文本和文件缺口，不构成法律意见；权重许可证也不能自动覆盖其全部训练材料、第三方工具或上游内容。

| 候选 | 权重/模型仓库 | 代码及上游限制 | 本次风险判断 |
|---|---|---|---|
| OLMo | 模型卡 front matter 和正文声明 Apache 2.0；但固定树内没有名为 `LICENSE` 的文件，因此没有从模型仓库读到一份可作为完整条款核对的许可证正文。卡还写 intended for research and educational use in accordance with Ai2 Responsible Use Guidelines。 | `OLMo-core` 等官方代码仓库由 GitHub 标识为 Apache-2.0；这不自动补足模型仓库中缺失的条款文件。训练数据元数据有 ODC-BY，也有未声明项，详见第 8 节。 | 声明开放，但“实际条款文件、指南与许可的关系、数据权利”留有必要歧义；这是它在成为第一项之前最需要处理的非容量问题。 |
| gpt-oss-120b | 固定树实际包含 11,357 字节的 Apache License 2.0 正文；`USAGE_POLICY` 只有 201 字节，本次读到的内容是使用模型须遵守适用法律。Apache 正文和模型卡的授权说明相互支持。 | `openai/gpt-oss`、`openai/harmony` 为官方代码入口并由仓库标识 Apache-2.0。没有证据表明 Apache 自动许可了未随仓库交付的训练数据。 | 五项中发布者权重许可证据最完整、最易审计。`USAGE_POLICY` 很短，不应被误写成一份详尽的使用限制清单；训练数据许可仍是 UNKNOWN。 |
| Qwen3.8-27B | 固定树实际包含 11,544 字节 Apache License 2.0 正文，元数据及卡也标识 Apache-2.0。模型卡说明仓库是后训练模型权重与配置；没有发现另一个独立的附加权重限制文件。 | `QwenLM/Qwen3.8` 由 GitHub 标识 Apache-2.0。卡只概括预训练/后训练，没有随权重交付独立的数据集清单与许可证。 | 权重和随仓代码较清楚，训练材料与第三方数据权利仍 UNKNOWN；不能据权重许可推断所有预训练内容可再分发。 |
| DeepSeek-V4.1-Flash | 固定树有 1,084 字节 MIT 正文；README 明确写 “This repository and model weights are licensed under MIT License”。 | 就发布者声明的覆盖对象而言，模型卡所强调的模型仓库与权重获 MIT；其中 inference/encoding/evaluation 文件也在该仓库。训练语料没有相应公开发布和授权清单。 | 对已发布权重而言许可文字短而明确，风险低于 OLMo/GLM；缺少数据权利链并不等于权重许可无效。 |
| GLM-5.3 | 固定树实际包含 4,263 字节的自定义 `GLM-5.3 License`，中英文并列。授权列举使用、复制、修改、合并、发布、分发、再许可、销售、运行、部署、微调及派生；明确把模型权重、参数、配置、推理/训练代码及文档纳入 Software。要求保留版权/许可声明并遵守法律。 | 专门 MaaS 条款：若被许可人或关联方经营 Model-as-a-Service，且其在任意连续 12 个月的合计收入超过 100 亿美元，则商业使用或衍生前须通过 Z.AI 安全审查；文本列了嵌入式终端产品及单纯转发等排除。单独的 `zai-org/GLM-5` GitHub 代码仓库为 Apache-2.0，不自动改写 HF 模型自定义许可。数据集许可 UNKNOWN。 | 不是 OSI 意义上的无差别开源许可证。门槛、关联方、业务分类及安全审查范围需要所有者/律师判断；在五者中治理和长期可再分发风险最高。 |

`OFFICIAL_DIRECT` 实际文本核对还包括：GPT-OSS 的短 `USAGE_POLICY`、DeepSeek 的 MIT 和 GLM 的完整中英文自定义许可。OSI 表述是风险归类，不是本报告作出的法律结论。

## 7. 权重文件、配套文件与存储成本

### 7.1 清单口径

下表只计发布者固定树中的“主发布表示”。不同目录若是同一模型的转换/打包，不重复算成不同模型。分片文件名均来自固定树；同一模式中的连续编号都实际存在。

| 候选 | 主权重格式与张量 dtype | 分片文件名 | 分片数 | 主权重总字节数 | 全快照字节数 |
|---|---|---|---:|---:|---:|
| OLMo | BF16 `.safetensors` | `model-00001-of-00014.safetensors` … `model-00014-of-00014.safetensors` | 14 | 64,467,127,296 | 64,476,967,254 |
| gpt-oss-120b | 根目录 MXFP4 `.safetensors`；HF 统计 BF16 与 U8 | `model-00000-of-00014.safetensors`、`model-00001-of-00014.safetensors` … `model-00014-of-00014.safetensors`（00 至 14） | 15 | 65,248,893,184 | 65,276,859,410（仅根目录表示） |
| Qwen3.8-27B | BF16 `.safetensors` | `model-00001-of-00018.safetensors` … `model-00018-of-00018.safetensors` | 18 | 55,563,006,776 | 55,586,107,015 |
| DeepSeek-V4.1-Flash | 官方混合精度 `.safetensors`；HF 统计 BF16/F32/F8_E4M3/I8；配置为 FP8 block 加 FP4 experts | `model-00001-of-00048.safetensors` … `model-00048-of-00048.safetensors` | 48 | 510,296,708,312 | 510,313,372,827 |
| GLM-5.3 | FP8 E4M3 为主并含 BF16/F32 的 `.safetensors` | `model-00001-of-00141.safetensors` … `model-00141-of-00141.safetensors` | 141 | 755,632,050,320 | 755,663,689,302 |

`OFFICIAL_DIRECT` 以上为固定树字节计算。主权重合计 **1,451,207,785,888 字节 = 1,451.208 GB = 1,351.543 GiB**。若五者都取上表主表示并加各自的索引/README/config/tokenizer/许可证及其它随仓小文件，合计 **1,451,316,995,808 字节 = 1,451.317 GB = 1,351.644 GiB**。这只是逻辑文件字节，不是备份预算或可运行集群规模。

各项配套文件如下。

- **OLMo，64.467 GB 主权重。** `model.safetensors.index.json`（59,072 字节）、`config.json`、`generation_config.json`、`tokenizer.json`、`merges.txt`、`vocab.json`、`special_tokens_map.json`、`tokenizer_config.json`、`chat_template.jinja`、README、说明图片及一个 `.eval_results` YAML。固定树没有第二套量化权重。模型卡建议的 bitsandbytes 8-bit 是使用者量化方式，不是本仓库另带的已发布分片；本次也没有采用任何量化捷径去减少容量。
- **gpt-oss-120b，根表示 65.249 GB。** 根目录配套为 `model.safetensors.index.json`（54,511 字节）、`config.json`、`generation_config.json`、`tokenizer.json`、`tokenizer_config.json`、`special_tokens_map.json`、`chat_template.jinja`、README、LICENSE、USAGE_POLICY；根表示全部文件共 65,276,859,410 字节。固定树还有两套官方表示：`original/model--00001-of-00007.safetensors` 到 `original/model--00007-of-00007.safetensors`（注意双连字符），7 个权重合计 65,248,869,800 字节，另带自己的 config/dtypes/index，共 65,248,927,631 字节；以及单个 `metal/model.bin`，65,238,253,568 字节。三者高度重复，不能相加成模型参数量。若完整保存官方树的三种表示，成本是 **195.764 GB**，比根表示多 130.487 GB；本报告不把 `original` 误称为未经验证的第三方版本，也不凭目录名推断每个框架的部署兼容性。
- **Qwen3.8-27B，55.563 GB 主权重。** 索引 112,216 字节；另有 tokenizer/vocab/merges、tokenizer 与 chat template、generation config、视觉和视频 preprocessor config、`crc32.txt`、LICENSE 和 README。固定树没有第二套官方精度分片。其压缩型运行时量化、GGUF/AWQ 等若来自社区，不属于这次成本或官方身份证据。
- **DeepSeek-V4.1-Flash，510.297 GB 主权重。** 索引 7,470,294 字节；另有 config、tokenizer 文件、聊天模板、技术报告、inference/encoding/evaluation 说明和示例脚本。官方发布的根分片本身就是 FP8/FP4 混合表示，固定树未提供一份独立 BF16 母版权重。HF 汇总的不同 dtype 张量元素共 763,205,315,794；它包含辅助结构及打包表示，不能拿这个数直接替代报告所称 552B backbone。
- **GLM-5.3，755.632 GB 主权重。** 索引 11,359,251 字节；随仓有 tokenizer、chat template、generation config、config、LICENSE、README 和六个 `.eval_results` YAML、权重文件等。固定树只有这一套官方 FP8 混合分片，没有官方的另一个 BF16/INT4 完整平行版本。很多分片大小接近但略有差异，报告以实际树总字节为准，不拿“141 × 平均大小”估算。

### 7.2 不同收藏范围的容量

`AI_INFERENCE / DESK CALCULATION`

| 范围 | 逻辑字节数 | 含义 |
|---|---:|---|
| 只选 GPT-OSS 根表示作为第一项 | 65,276,859,410 字节，即 65.277 GB / 60.794 GiB | 含根权重、tokenizer/config/许可证等；不含另外两种官方表示。 |
| 五项各取主表示并保留固定树随仓支持文件 | 1,451.317 GB / 1,351.644 GiB | 上表“五者主表示集合”的口径。 |
| 五项且 GPT-OSS 三种官方表示全保留 | 1,581.804 GB / 1,473.170 GiB | 比上一行多约 130.487 GB，只是重复表示带来的增量。 |

这些数字不包含：至少第二副本/备份、下载暂存、文件系统块与冗余、权重加载后的 CPU/GPU 内存、KV cache、优化器/微调状态、量化转换的中间文件、OLMo 各中间检查点分支、数据集或其它模型族。报告的“能保存”不能推导为“能在普通工作站方便推理”；尤其 DeepSeek 与 GLM 的 510/756 GB 仅是磁盘权重规模。若只选一个，GPT-OSS 根产物把 65 GB 级成本与最强历史/许可叙事的平衡得最好；若目标是尽可能小的单项，Qwen 的 55.586 GB 固定快照更小，但这是不同功能定位，不能只按字节排序收藏价值。

## 8. 上游训练材料、透明度与数据许可证

| 候选 | 已核实的训练披露 | 开放到什么程度、缺什么 |
|---|---|---|
| OLMo | `OFFICIAL_DIRECT` 论文与卡描述 Dolma 3 预训练、数据清洗/混合/过滤、长上下文扩展；后训练为 Dolci Think 的 SFT、Delta Learning DPO、RLVR。论文称发布各阶段中间/最终检查点、实际训练 mix 与完整数据池，并给 9T cleaned source pretraining、2T midtraining、640B long-context extension 的规模。 | **研究者最可复现**。论文的发布声明不等于本次已下载验证所有文件；固定主树只有最终模型。模型卡 “logs coming soon” 说明至少在该表述时日志尚非已完成交付。与数据量相比，64 GB 的权重只是入藏成本的一部分。 |
| gpt-oss-120b | `OFFICIAL_DIRECT` 论文称预训练语料为数万亿 token 的纯文本，偏 STEM/代码/通用知识，做了 CBRN 过滤；后训练以 CoT RL 教推理和工具，训练浏览、Python 与函数调用，资料涵盖代码/数学/科学等；报告 2.1M H100-hours 和 Harmony 格式。 | 方法与系统信息比单纯模型卡丰富，但没有逐项语料、数据版本/许可证、完整后训练配方或可重放训练状态；固定模型树只开放推理所需文件。属于“较透明的工业开放权重”，不是 OLMo 式全流程开放科学。 |
| Qwen3.8-27B | `OFFICIAL_DIRECT` 卡仅给公开后训练权重、架构、能力、控制参数及 “Pre-training & Post-training”；可以确认原生图像/视频和混合注意力等产品技术。 | 未查到专门报告、语料清单、token 配比、清洗/合成方法、后训练数据或训练日志；数据许可证 **UNKNOWN**。低风险权重许可不等于训练数据可复现。 |
| DeepSeek-V4.1-Flash | `OFFICIAL_DIRECT` 报告 pp.20–22 说明文本/多模态数据筛选、去重、质量评分、图文/交错/领域数据整合，文本与多模态比例约 7:1，45T 训练与 64K→1M 策略；pp.25 起说明自动化合成 agent task/环境、奖励/去重/难度校准及 SFT→RL→OPD。 | 方法透明度高，技术报告细节可用于研究；没有在固定仓库发现具名可重分发训练语料、完整轨迹、每阶段检查点或数据许可证。可印证“怎么做”的许多思想，不能仅靠权重复现全部训练。 |
| GLM-5.3 | `OFFICIAL_DIRECT` 5.3 卡明确同一 GLM-5.2 基座、增益来自后训练，强调 coding、long-horizon 和 cyber capability；没有给 5.3 的完整后训练数据表、算法细节或 token 配比。 | 所引 GLM-5 论文是前一代研究对象，不能证明 5.3 的具体数据与配方；未找到专门的 5.3 技术报告或开放训练数据。对它“为什么更强”的证据主要是厂商卡和挂点，5.3 上游复现透明度最低。 |

`OFFICIAL_DIRECT` OLMo 卡和论文明确点名的数据中，本次对 HF 数据集元数据核查到：`allenai/dolma3_pool`、公开 `dolma3_mix-6T` 系列条目声明 ODC-BY；Dolci Instruct SFT、Think DPO、Instruct DPO（`dolci-3-instruct-dpo-with-metadata`）声明 ODC-BY；查询的 `Dolci-Think-RL`、`dolci-thinking-sft`、`Dolci-Think-RL-7B`、`Dolci-Instruct-RL-7B` 当时没有在元数据中标明许可证。没有标注只说明本次在 HF 元数据没有读到，不能推断为公有领域或无版权。ODC-BY 是对数据库的许可，也不自动清除底层第三方内容的权利。这个混合结果是“重视 OLMo 作为开放科学样本”同时“先补许可证证据”的原因。

其余四者的训练数据组成只按卡/报告直接表述记录；本次没有用权重许可证倒推数据已获某许可证，也没有审计训练数据中可能存在的第三方版权、个人信息、合成数据来源或责任担保。

## 9. 评测证据：发布者主张与独立第三方原始分数

### 9.1 官方直接证据

这些数字或主张均由模型发布者选择、运行或发布，标签为 `OFFICIAL_DIRECT`，不因数字具体就被当作独立验证；版本、工具、推理预算和 judge 不同，不作跨表综合平均。

- **OLMo 3.1 32B Think。** 官方模型卡报告 MATH 96.2、AIME 2025 78.1、HumanEval+ 91.5、LiveCodeBench v3 83.3、IFBench 68.1、GPQA 57.5、MMLU 86.4，并给 temperature 0.6/top-p 0.95/max tokens 32,768 的建议生成设置。该卡还并排比较 SFT、DPO、最终 RLVR 及多家模型；表本身没有本报告重新执行的原始轨迹。论文更重视完整流程、数据消融和阶段收益，而不只给一个总分。
- **gpt-oss-120b。** 论文/模型卡在 high reasoning 下比较 AIME、GPQA、Codeforces、SWE-bench Verified、函数工具等，称 120B 在部分 canonical benchmarks 上超过 o3-mini、接近 o4-mini，并展示三档 reasoning 的平滑 test-time scaling。这里引用的是发布者的比较主张和测试模式，不把“接近 o4-mini”当成本文独立测量。
- **Qwen3.8-27B。** 官方卡报告文本、代码、专业工作、长程 agent、视觉及多模态工具使用等多组表，脚注包含自建 QwenSWEBench/CoWorkBench、不同 Claude Code harness、256K 或其它上下文、采样参数和 baseline 修正。自建基准及发布者运行的公开 benchmark 有描述价值；因为模型表很宽、各列 effort/harness 不同，本报告不用其厂商表计算统一分数，而用下面的 AA 原始值作第三方交叉证据。
- **DeepSeek-V4.1-Flash。** 卡称 instruct 结果使用 `reasoning_effort=100`、temperature 1.0、top-p 0.95；例如发布者表列 Terminal-Bench 2.1 pass@1 90.6、Terminal-Bench 3.0 30.0、Terminal-Bench 4.0 31.2、DeepSWE v1.1 resolved 74.2。p.32 明示部分 agent 测试使用 DeepSeek Harness Minimal、mini-SWE 或 Claude Code，1M 上下文；报告限制互联网、剥离 Git 历史并清理构建缓存，同时观察到模型仍会尝试利用评测环境（例如解包系统包找漏洞）。p.37 自承 SWA 近似重建、CSA2 稀疏选择在未测边界可能退化，benchmark 接近饱和，不能从窄分差推出所有高难/边界任务都等于封闭前沿。
- **GLM-5.3。** 官方卡在默认 max effort 下报告 Terminal-Bench 2.1 88.2、Terminal-Bench 3.0 28.3、DeepSWE v1.1 66.9、CyberGym 84.5、Agents' Last Exam 28.5、HLE with tools 62.5、GDPval-AA v2 1769。脚注显示不同任务使用不同 Claude Code 版本、输出预算、上下文与平均次数；某些 task 有防作弊修改或由外部机构运行。它支持发布者对高端 agentic coding 的强主张，但不是每项都由独立审计者用同一 harness 重放。

### 9.2 Artificial Analysis 的独立测量

`INDEPENDENT_THIRD_PARTY` 以下只是从五个 AA 页面抄录的选定原始分项，单位按页面为百分比。横线表示本次页面没有给该模型列该项，不表示 0，也不据此推定能力不存在。列名保留版本，不能把 HLE、HLE-Diamond 或 TB 的不同版本相互替换。

| AA 页面实际测试对象 | HLE（旧版条目） | HLE-Diamond | GPQA Diamond | Terminal-Bench 2.1 | Terminal-Bench 4.1 | LiveCodeBench | AIME 2025 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Olmo 3.1 32B Think | 6.3 | — | 59.1 | — | — | 69.5 | 77.3 |
| gpt-oss-120b（High） | 19.6 | 3.8 | 78.2 | 26.2 | 0.0 | 87.8 | 93.4 |
| Qwen3.8 27B（Xhigh） | 33.9 | 15.3 | 90.5 | 79.8 | 5.6 | — | — |
| DeepSeek V4.1 Flash **1214**（Max） | — | 33.1 | — | — | 55.6 | — | — |
| GLM-5.3（Max） | 42.3 | 17.9 | 91.7 | 83.9 | 40.9 | — | — |

其它 AA 原始条目也可用来说明不同能力面：OLMo IFBench 66.0；GPT-OSS IFBench 69.0，但在较新 AA agentic 项中多项为 0 或很低；Qwen MMMU-Pro 76、Terminal-Bench-Science 0.1 为 0.5、FrontierCode-AA 2.0 为 14.9；AA 的 DeepSeek-1214 在 Terminal-Bench-Science 0.1 为 41.4、AutomationBench-AA v1.5 75.8、FrontierCode-AA 2.0 28.4；GLM SciCode 59.0、FrontierCode-AA 2.0 21.6、AA-Briefcase v1.1 Elo 1491、GDPval-AA v2.1 Elo 1665。数值照页面保留，不把 Elo、pass@1、准确率等不同单位合成“PAI 总分”。

AA 页面声明它的 intelligence evaluations “measured independently by Artificial Analysis”，所以可列为独立第三方来源；适用条件仍有严格边界：

- 测试标签不同：GPT High、Qwen Xhigh、GLM Max、DeepSeek-1214 Max；不是相同预算。OLMo 页面对应普通模型条目。OLMo、GPT、Qwen、GLM 的当前 Intelligence Index 在本页面显示 N/A；AA 为 DeepSeek-1214 显示 Index 40。没有足够依据自行重算/补齐指数。
- AA 的 Qwen 页在审计时把 Qwen3.8 27B 标为 deprecated、称已有更新的 Qwen4 35B A3B；GLM 页也标 deprecated 并指向更新的 GLM-5.4。页面仍保留测试分项，但测试频率下降。新版本的存在削弱“为了当前最强工具立刻收藏”的理由，不会自动消除固定旧版的历史/研究价值。
- 最重要的错位是 DeepSeek：AA 标题为 **DeepSeek V4.1 Flash 1214**、写 2026 年 12 月发布，而本次 HF 固定权重仓库创建于 2026-09-10。可能是不同 API/权重快照，页面没有给出与 commit `314113f…` 的字节或产物对应。该分数只能作 V4.1 家族后续服务快照的独立背景，不能当成本次开源 revision 的已复现成绩。
- AA 是第三方服务测量，不等于本报告下载并本地运行权重，也没有验证服务提供者是否做了未披露转换。其原始分数证明“外部机构曾测得这些结果”，不是对精确文件的密码学认证。出现 0 分时也只能对应该 harness/服务的观测，不能外推为模型在一切环境都不会做该任务。

本次未使用社区投票、社交媒体口碑或二手排名填补缺失；也没有把不同 benchmark 的不同模型覆盖率拼成未经验证的统一排名。由此，独立证据支持“GPT/OLMo 是有效推理模型、Qwen 在紧凑多模态及部分推理/终端任务很强、GLM 在若干高端 agentic/推理项领先、DeepSeek 后续快照在 AA 新测试很强”，但不支持“精确固定五项权重严格排序”。精确 revision 的独立复现仍列作未验证。

## 10. 馆藏关系与候选间互补性

PAI-47 的只读盘点结论是当前没有正式 Resource、Manifest、Replica、已登记模型或可用正式馆藏索引，批准路径 `E:\PersonalAIArchive\store-v1\pai-store` 尚不存在。本报告不重写对象库、不扫描其他位置，也不把旧 Schema、PoC、测试夹具或本报告候选误认成实际馆藏。

| 候选 | 相同模型/版本 | 同系列/功能重叠 | 与已登记馆藏的增量 |
|---|---|---|---|
| OLMo 3.1 32B Think | **NOT DETERMINED** | **NOT DETERMINED** | **NOT DETERMINED** |
| gpt-oss-120b | **NOT DETERMINED** | **NOT DETERMINED** | **NOT DETERMINED** |
| Qwen3.8-27B | **NOT DETERMINED** | **NOT DETERMINED** | **NOT DETERMINED** |
| DeepSeek-V4.1-Flash | **NOT DETERMINED** | **NOT DETERMINED** | **NOT DETERMINED** |
| GLM-5.3 | **NOT DETERMINED** | **NOT DETERMINED** | **NOT DETERMINED** |

没有正式登记不等于别处不存在模型文件；只是现有可核对馆藏证据为零。因此不能声称任何候补“重复”或“填补已确认空缺”。

`AI_INFERENCE` 候选之间可作为未来组合规划参考：OLMo 与 GPT-OSS 都是文本推理主力，但一个侧重完全开放流程，另一个是清晰许可下的工业 MoE/历史节点；Qwen 增加原生图像/视频、混合线性/全注意力与小体量 dense 定位；DeepSeek 带来 CED、CSA2、稀疏 KV/Engram 等极高研究密度的长上下文架构，不过成本决定优先级；GLM 的差异化是强后训练 agentic/coding/cyber 证据，但模型族定位与其它高能力 agent 有重叠。互补性只是候选间分析，不冒充与真实馆藏的重复检测。

## 11. 收藏价值分析

以下高低是 `AI_INFERENCE` 的定性判断；不使用默认综合分，也不强行给五项排能力名次。长期保存的标的是具有来源身份的固定产物，不是永远最新的助手服务。

### OLMo 3.1 32B Think

- **技术能力：中上。** 长思考、数学、代码、指令跟随的发布者表和 AA legacy 分项支持它是可用 32B 模型；AA 若干较新 agentic 原始值低，不能把它描述成当前万能前沿。
- **研究价值：五项最高之一。** 数据混合、数据池、阶段检查点、SFT/DPO/RLVR 设计及训练细节的公开承诺最具体。它保存的不只是权重，还可能作为复现实验设计的参考。
- **历史代表性、架构与研究稀缺性：高。** 架构本身是成熟密集 Transformer，并不是 DeepSeek 式奇特新结构；稀缺在“尽可能完整公开的模型生命周期”，以及这种承诺需要实际存档才能抵抗上游删除或迁移。
- **替代难度与保存价值：高。** 一般推理能力可由更小更新的模型替代，若替代对象是“可审计的全流程开放样本”，现有替代少。应固定最终 commit；后续若入藏研究链，还需单独评估检查点、数据和日志的容量/许可，不能把本次 64 GB 当完整科学复现包。
- **风险与成本。** 权重许可声明清晰但模型树内实际 LICENSE 文本缺失，若干数据许可证未注明；获取时需所有者接受或补齐依据。主权重 64.467 GB 属最低一档。**有条件收藏。**

### gpt-oss-120b

- **技术能力与效率：中上且定位清楚。** AA 的旧版通用推理/数学/代码原始成绩强，显示高效稀疏激活的价值；更新、更高难 agentic 套件上的 0/低分同样保留，不能仅用 2025 发布时宣传替代 2027 审计证据。
- **历史代表性：五项中最高。** 对 OpenAI 而言，这是其开放权重路线的重要公开节点；官方论文、Harmony、Apache 2.0 权重和可审计的 MXFP4 产物共同构成有辨识度的工业史样本。其长期价值不完全取决于今天是否仍是最高分。
- **架构与稀缺性：高。** 大 MoE、低激活参数和 quantization-aware 后训练使约 117B 级模型以约 65 GB 发布，这在开放权重工程的保存史上具有代表性。单独权重的功能替代很难抹去“第一方精确产物”的历史身份。
- **替代难度与保存价值：高。** 同等聊天能力容易被后来模型替代，但 OpenAI 的原始开放权重、官方格式、论文与大模型的对应关系不可由第三方“同尺寸模型”替代。
- **风险与成本。** Apache 正文与官方来源清楚，模型卡/论文公开预训练、RL、工具和部分安全评估；训练数据不可重放，AA 不是同 revision 的本地复现。根表示 65.249 GB，若保存全部三种表示升至 195.764 GB。**有条件收藏；本报告的第一顺位。**

### Qwen3.8-27B

- **技术能力：高且功能面独特。** AA Xhigh 的 GPQA/HLE/MMMU-Pro 及若干代码 agent 项支持其强推理和原生多模态；官方与第三方都描述灵活 thinking。不同 effort 的独立分项不能直接外推为普通 notebook 上默认行为。
- **研究价值与历史代表性：中。** 对紧凑 dense、线性注意力加周期全注意力、视觉编码的工程研究有很高参考价值，可代表 2026 年高效多模态开放权重；但无专门技术报告、数据和完整配方，作为“科学可复现样本”的证据弱于 OLMo/DeepSeek。
- **架构与互补价值：高。** 它是五者中最小完整主表示且原生图像/视频，直接补足纯文本研究对象；27B 的部署定位比 510/756 GB MoE 更现实。AA 已标旧版并指更新 Qwen4，说明当前工具替代快，但并不否定混合注意力工程样本的保存价值。
- **替代难度：中。** 多模态/agent 能力可由其他开源模型替代，精确 3.8-27B 产物作为某代架构代表仍需固定保存；研究门槛因上游信息缺项而抬高。
- **风险与成本。** 权重 Apache 正文明确，硬件和容量门槛低；训练数据权利未知、独立测试非固定 revision。**建议作为有条件收藏；优先级在首项之后，适合作为多模态/效率补充，不以“当前最强”作理由。**

### DeepSeek-V4.1-Flash

- **技术能力与研究价值：极高。** 官方报告不仅列分，还详细解释 CED、CSA2 跨层 KV/索引复用、FP4 KV、SWA Bounded Replay、Engram、DSpark 及 45T/后训练数据管线；这对长上下文系统与训练研究有长期参考价值。AA-1214 后续快照的强分只作家族证据。
- **历史代表性、架构创新与稀缺性：高。** 这些机制的组合有鲜明研究对象身份，报告中的负结果/边界限制也提高可审查性；MIT 且明确覆盖权重减少长期再分发治理障碍。它与 GLM 的高能力不同，是低激活、长上下文服务成本压缩这条研究线的代表。
- **替代难度与保存价值：研究上难以替代，能力上可以替代。** 若目标只是运行一个当前高能力模型，成本更低的服务/别的模型可能更合理；若目标是保留 2026 年稀疏注意力和上下文缓存演化的具体开放标本，价值高。
- **风险与成本。** 权重 510.297 GB 且实际推理系统复杂；独立第三方测量不是已核实同 commit；数据与训练日志未随仓开放；报告指出近似注意力/缓存边界的长期可靠性待验证。**DEFER。** 不是否定收藏价值，而是其容量、运行时和证据错位不适合首个小额动作；在有专门研究预算或存储规划后可升级为条件收藏。

### GLM-5.3

- **技术能力：高端。** AA Max 的 HLE-Diamond、GPQA、Terminal-Bench 和新 coding/office 项显示很强，官方也主攻复杂代码与长程 agent。它尤其说明 2026 年缩放后训练可产生前沿能力及较强 cyber 行为；这一优势是真实证据，但主要是对外部服务档位，而非本机精确权重复测。
- **研究价值：中。** 同一基座上后训练带来大幅提升是重要问题；但 5.3 专用配方、数据和实验细节披露少，引用的是 GLM-5 论文。作为“后训练能力跃升”的具体快照有意义，作为可重放训练科学的价值低于 OLMo/DeepSeek。
- **历史代表性、架构与稀缺性：中上。** DSA MoE 与 FP8 大模型有工程代表性，5.3 的主要新意更在后训练/能力突现，不是全新权重架构。AA 标 deprecated 并指向 GLM-5.4，说明短期能力替代快；长期价值更可能来自特定后训练阈值/cyber 行为的档案代表性。
- **替代难度：中。** 比较通用的高能力 agent 可由后续模型替代；精确 5.3 的后训练状态作为历史记录仍独特，但其唯一性尚不足以抵销当前成本/条款负担，至少不应先说“因为分数高所以必须全收”。
- **风险与成本。** 权重 755.632 GB，五项最大；自定义许可的百亿美元级 MaaS 门槛/安全审查需所有者法律判断；训练数据与安全限制不清，第三方仅覆盖不同服务的 Max 档。**DEFER。** 在五项中可概括为“短期能力强，但作为首版收藏的增量/成本比最不充足”；不是 DO_NOT_RECOMMEND 的永久禁令。

## 12. 收藏建议与如果只能先选一个

| 建议类别 | 候选 | 条件或边界 |
|---|---|---|
| **RECOMMEND_CONDITIONALLY** | **gpt-oss-120b** | 建议作为第一项：先由所有者接受/记录 Apache 正文与官方来源，明确保存根 MXFP4 表示还是连同 `original`、`metal` 全部保存，再按 D 流程批准获取、验证和登记。本报告不替代这些授权。 |
| **RECOMMEND_CONDITIONALLY** | OLMo 3.1 32B Think | 高优先研究收藏；先处理实际许可证正文缺失、Responsible Use Guidelines 关系、Dolci 数据许可元数据缺口与是否纳入其它检查点。若所有者最重视全流程可复现性，可与第一项交换顺序。 |
| **RECOMMEND_CONDITIONALLY** | Qwen3.8-27B | 首项之后优先作为多模态、紧凑 dense、混合注意力补充；接受训练透明度/数据权属未知，并用精确 revision 的后续独立测试代替把 AA 服务分当最终认证。 |
| **DEFER** | DeepSeek-V4.1-Flash | 研究价值很高；待存储和运行时条件、是否接受 510 GB 官方量化表示、以及如何独立核对交付权重后推进。若出现专项预算，升级理由充分。 |
| **DEFER** | GLM-5.3 | 待所有者完成自定义许可/安全审查、确认 756 GB 级保存价值且确有 agentic/cyber 研究目的；当前不优先于许可更清楚、成本更低或披露更充分的项。 |

**如果只能先收藏一个，我选择 `openai/gpt-oss-120b`。** 理由是一个可信的个人档案库第一批不应只选“今天分数最高的”；它需要来源可核验、长期条款可读、文件包可管理、能代表一个真实历史转折，并能用公开独立数据定位。GPT-OSS 在五项中同时满足这些条件最均衡。OLMo 是最强的替代优先级，但先归档它应建立在所有者愿意接受或补齐当前许可证/数据证据缺口之上，而不是忽略缺口。

首选推荐的保存范围有一个明确选择：最小逻辑成本是固定 commit 的根 MXFP4 表示及随根文件，65.277 GB；若认为历史归档应完整保留官方同时提供的原始目录布局与 Metal `model.bin`，则应准备 195.764 GB。这个差异必须在未来入藏范围/预算决定里说清楚，不能一边写 65 GB、一边声称已经保存了固定树全部文件。模型权重、tokenizer/config、许可证和官方论文/清单的固定来源是保存必要条件；正式 Resource/Manifest/Replica、摘要验证及对象库写入均须另按 PAI 的批准与验证流程执行。

## 13. 风险、限制与仍未验证的事项

1. **身份高置信，但不是密码学取证。** 官方 HF 组织、官方卡、论文与 GitHub 互链足以核实这些仓库的身份；本次没有下载权重来复算每个 LFS blob 的 SHA-256、检查安全张量内容、签名或发布者账号历史。正式获取时应从固定 revision 独立核对文件摘要。
2. **独立评测不是精确 artifact 的本地复验。** AA 是单一独立第三方来源；测量档位、provider、时间和版本不同，DeepSeek 更明确名称不匹配。官方 benchmark 是厂商自报，含自建任务、不同 harness、judge、工具与多轮设置。本次没有运行模型，也没有把固定五项重新放在同一硬件/上下文/输出预算下比较；因此不提供能力综合分或严格排名。
3. **许可证与数据权利仍有空白。** OLMo 模型树无实际 `LICENSE` 文件且若干数据集没有元数据许可；GPT/Qwen/DeepSeek 的权重文字较清楚但训练数据清单和授权不完整；GLM 自定义条款高于常见开源许可的审查门槛。这些是所有者接受来源/许可证时的事实，不是本报告能自动关闭的 OD 或法律意见。
4. **技术报告存在对象错位。** OLMo 主论文题为 Olmo 3，需另行确认 3.1 更新的精确差异；GLM 所引是 GLM-5，不是 5.3。本文没有把前代训练预算、层数或数据表移到后者的确定事实上。Qwen/GPT 的训练透明边界也不同，不能因都有官方论文标题就视为同等开放。
5. **文件大小不是可运行承诺。** 总逻辑字节未计文件系统、备份、临时空间、内存、KV cache、硬件精度支持、并发、能耗或网络时间。官方“单 80 GB GPU”等是发布者陈述且通常是模型装载条件，未包含完整 agent harness。所有文件目前可公开取元数据也不保证未来永不删除/更名/gated。
6. **长期研究包会大于本次体积。** OLMo 的训练数据/日志/检查点、其它模型未开放的训练数据、推理依赖及第三方代码，均不是把权重保存下来就自动获得。若 PAI 以长期复现为目标，应另行决定是否收藏器论文/许可证/配置/tokenizer/代码、上游数据版本、基准 harness 和排除第三方模型转换；不能把本次五种主权照片当作整个上游可复现性证明。
7. **馆藏增量未知。** 没有实际登记数据就不能证明与 E 盘外或未来导入的其它副本重复。五项都只是研究报告候选，不是 Resource/Manifest/Replica，也没有写入 E 盘。

进一步工作应聚焦可关闭的不确定性：所有者对首选的条款与范围决定；固定 revision 的官方校验摘要；若研究用途重要，则补齐 OLMo 许可证/数据元数据；若能力结论会影响优先级，则由独立方用明确同一 revision 和统一预算重测；以及存储/备份方案。无需因为这份报告启动新数据库、下载器或自动研究框架。

## 14. 引用来源与研究时间

以下于 **2027-01-02（UTC+08:00）** 访问或按官方固定 revision 核对；网页会变，固定 SHA 是研究时点。

**官方模型、许可与文件树**

- OLMo：[模型卡、配置与固定树](https://huggingface.co/allenai/Olmo-3.1-32B-Think/tree/97ade57a9cc55ed48bcd76be4b7a3b6fee61b80d)；[论文 Olmo 3 / arXiv:2512.13961v2](https://arxiv.org/abs/2512.13961)；[OLMo-core](https://github.com/allenai/OLMo-core)、[open-instruct](https://github.com/allenai/open-instruct)。
- GPT-OSS：[固定仓库](https://huggingface.co/openai/gpt-oss-120b/tree/b5c939de8f754692c1647ca79fbf85e8c1e70f8a)；[实际 LICENSE](https://huggingface.co/openai/gpt-oss-120b/blob/b5c939de8f754692c1647ca79fbf85e8c1e70f8a/LICENSE)、[USAGE_POLICY](https://huggingface.co/openai/gpt-oss-120b/blob/b5c939de8f754692c1647ca79fbf85e8c1e70f8a/USAGE_POLICY)；[arXiv:2508.10925v1](https://arxiv.org/abs/2508.10925)；[OpenAI 官方发布说明](https://openai.com/index/introducing-gpt-oss/)；[官方代码](https://github.com/openai/gpt-oss)、[Harmony](https://github.com/openai/harmony)。
- Qwen：[固定仓库](https://huggingface.co/Qwen/Qwen3.8-27B/tree/37561816e66b5b9153b1b64c10968c18c1e6f4a0)；[实际 LICENSE](https://huggingface.co/Qwen/Qwen3.8-27B/blob/37561816e66b5b9153b1b64c10968c18c1e6f4a0/LICENSE)；[官方代码 Qwen3.8](https://github.com/QwenLM/Qwen3.8)。通用 Qwen 博客落点本次为 [Qwen3.8-Max](https://qwen.ai/blog?id=qwen3.8)，没有当成本候选专属公告。
- DeepSeek：[固定仓库](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash/tree/314113f8a7dadb388215396ba5fbee2c610a04d6)；[LICENSE](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash/blob/314113f8a7dadb388215396ba5fbee2c610a04d6/LICENSE)；[固定 revision 的官方技术报告 PDF](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash/resolve/314113f8a7dadb388215396ba5fbee2c610a04d6/DeepSeek_V41_Tech_Report.pdf)。
- GLM：[固定仓库](https://huggingface.co/zai-org/GLM-5.3/tree/ba32f8c19c8738e2c57c71798c601d477a7bf844)；[实际自定义 LICENSE](https://huggingface.co/zai-org/GLM-5.3/blob/ba32f8c19c8738e2c57c71798c601d477a7bf844/LICENSE)；[官方代码 GLM-5](https://github.com/zai-org/GLM-5)；[所引 GLM-5 论文 arXiv:2602.15763v2](https://arxiv.org/abs/2602.15763)（对象是 GLM-5，非 5.3 专门报告）。

**OLMo 上游数据元数据**

- [Dolma 3 pool](https://huggingface.co/datasets/allenai/dolma3_pool)、[dolma3_mix-6T](https://huggingface.co/datasets/allenai/dolma3_mix-6T)；[Dolci Instruct SFT](https://huggingface.co/datasets/allenai/dolci-instruct-sft)、[Dolci Think DPO](https://huggingface.co/datasets/allenai/dolci-thinking-dpo)、[Dolci 3 Instruct DPO](https://huggingface.co/datasets/allenai/dolci-3-instruct-dpo-with-metadata)。
- 本次未在 HF 元数据读到许可证声明的条目：[Dolci Think SFT](https://huggingface.co/datasets/allenai/dolci-thinking-sft)、[Dolci Think RL](https://huggingface.co/datasets/allenai/Dolci-Think-RL)、[Dolci Think RL 7B](https://huggingface.co/datasets/allenai/Dolci-Think-RL-7B)、[Dolci Instruct RL 7B](https://huggingface.co/datasets/allenai/Dolci-Instruct-RL-7B)。这一列表是查证记录，不是对未声明内容的授权判断。

**独立第三方证据**

- Artificial Analysis：[Olmo 3.1 32B Think](https://artificialanalysis.ai/models/olmo-3-1-32b-think)、[gpt-oss-120b](https://artificialanalysis.ai/models/gpt-oss-120b)、[Qwen3.8 27B](https://artificialanalysis.ai/models/qwen3-8-27b)、[DeepSeek V4.1 Flash 1214](https://artificialanalysis.ai/models/deepseek-v4-1-flash)、[GLM-5.3](https://artificialanalysis.ai/models/glm-5-3)。
- AA 页面自身包含 “measured independently by Artificial Analysis” 的说明、模型/effort 标签、benchmark 版本、provider/deprecation 状态和原始分项；本报告只转录了其中与本任务有关的条目。没有把 Community 材料列为结论证据，也没有把本报告的建议写成所有者已批准采用或已经实现任何正式馆藏能力。
