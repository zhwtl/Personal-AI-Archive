# 存储规划

## 1. 容量口径与软预算

字节数是唯一原始单位；界面可同时显示 GB（10^9）与 GiB（2^30）。E 盘当前可用 5,561.13 GiB，约 5.97 TB 或 5.43 TiB。第一阶段约 2 TB 是软预算，允许经说明后超出，不是配额上限，也不应为了接近上限而收藏。

需要同时列三种账，不能混用：

1. **唯一逻辑内容字节**：所有被收藏清单的并集，同一字节只算一次。
2. **物理馆藏字节**：各有效/暂存副本实际占用之和；去重、硬链接、文件系统压缩会改变它，须实测。
3. **瞬时操作字节**：`staging`、临时解包、物化视图、恢复演练的额外占用；恢复时可能同时需要源副本与目标副本的空间。

建议预算默认约束“档案独占管理的 E 盘物理馆藏字节”，同时独立报告逻辑规模、其他介质字节与暂存峰值。是否把迅雷等外部副本计入总额要由用户决定；无论怎样记账，一个上传未验证的文件都不能算有效冗余。E 盘上其他个人数据不纳入收藏预算，但始终计入真实可用空间。

## 2. 主存储与隔离边界

- **E 盘**：主要存储候选，固定 NTFS，容量条件合适；所有项目写入限于用户批准的独立专用根目录。现有个人文件不移动、不清理、不借空间给未知自动同步。
- **C 盘**：当前仅放小型 Git 档案与工具。若元数据只留在此处，它仍需另外备份；不能因为控制仓库在这里就把大权重写进用户目录或 Git。
- **F 盘**：116.49 GiB、可用 92.33 GiB 的 exFAT 可移动盘。exFAT 跨平台方便，但权限、日志/原子性、长文件名和物理健康需另行评估；目前未获分配，不自动作为校验可靠副本。
- **D/G/H**：没有分配。D 余量低；G 是否与 E 同一物理盘未知；H 很小且为 EFI/FAT。盘符和标签不足以证明互为独立故障域。
- **迅雷云盘**：可有约 15 TB 的候选冷存价值，但容量、可用性、客户端行为、服务条款、加密、下载限速与自动化均为用户信息或未知，不是已验证备份。未经明确同意，不把项目根目录放入其同步范围或触发上传。
- **未来 NAS、其他硬盘/云**：通过新增位置与存储实例接入，不改变资源 ID、清单或目录核心语义。

## 3. 收藏等级与保管强度

建议把“能力”“收藏价值”“实际保管强度”分开。收藏等级由稀缺性、历史意义、替代难度、未来研究价值、获取风险和独特生态位论证，不由参数、热度、是否无审查或当前电脑能否运行决定。

| 建议等级 | 典型含义 | 默认保管范围（建议，待批准） |
| --- | --- | --- |
| 核心珍藏 `core` | 极高历史/研究/稀缺价值，一旦丢失难以恢复 | 原始权重优先；代表性衍生品单独论证；最高完整副本与恢复要求 |
| 重点收藏 `important` | 能力、代表性或研究价值高，有明确生态位 | 原始权重及必要组成；按政策做独立副本 |
| 代表性收藏 `representative` | 在类别、规模、语言或方法上有一席之地 | 精选原版或代表性量化，不追求每个格式 |
| 仅档案 `reference_only` | 有记录价值但暂不保存大权重，或只值得保存说明 | 元数据、来源、证据、许可证；不列入权重冗余承诺 |
| 待定 `unassessed` | 尚未完成收藏评估 | 不声称已收藏权重；可先有元数据 |

量化版本仅在原版权重不可得/不可用、代表性方法有研究价值、实际部署价值独特或某格式有稀缺性时收藏。不能因为转换工具免费就默认把每个模型的所有量化尺寸都存一遍。

## 4. 数据集与报告的温度分区

权重是主要馆藏，数据集与论文按“控制面优先，小体量例外”管理：

- 数据集默认只保存名称、来源、用途、许可证、规模/版本证据、获取地址和可得性风险；大型数据不因链接可下载就进入权重对象库。
- 小型、稀缺或特别重要而完整收藏的数据集属于例外，必须有具体用途、大小、许可证结论和用户批准，并单列内容类别与上限。
- 普通论文仅元数据/来源链接；重要模型的官方技术报告、架构与训练方法报告可保存 PDF 等小文件，同样按报告字节记账。
- 获取前做预算预测，按权重、基础设施/源码、报告、完整数据集等类别记账；软预算接近或超额、某类占比异常时，提醒与审批规则先检查权重保留空间，不能静默挤占。具体类别上限/预留比例待用户决定。

## 5. 副本与可靠备份

一个“有效副本”至少要求：对象在某个已知存储实例上完整存在、已按清单完成 SHA-256/结构验证、清单与必要读取工具可用。向云盘显示上传成功、复制任务返回成功、同盘另一个目录各有一份、迅雷客户端显示已完成，都不足以独立证明。

`replica.schema.json` 将物理状态记录为 `active`、`damaged`、`removal_pending`、`removed_verified`、`removal_unverified` 或 `inaccessible`。只有最近完整校验通过的受管副本才是 `active` 并计入“有效副本”；`staging`/接收中属于操作过程，不计馆藏。恢复读过时间与最近完整性校验时间分开，不能互相代替。资源即使已是 `retention_ended`，副本仍可能 `active`；反过来正常收藏的副本也可能暂不可达或损坏，两者独立显示。

### 5.1 物理副本状态机

当前 `Replica` 是只追加 `replica-event` 历史的投影，`state_event_id` 必须指向最后事件。每次转换引用 `pai:proof` 操作证据；证据须属于同一 Replica、类型/结果匹配、在进入当前状态之后观察且不晚于转换事件。历史乱序、重复事件 ID/证据引用、缺失引用、陈旧证明或直接编辑 `state` 均无效。

| 动作 | 允许的状态转换 | 必须的操作证据（结果） |
| --- | --- | --- |
| `activate_verified` | `not_recorded → active` | `integrity_check(passed)` |
| `mark_damaged` | `active` 或 `removal_pending` → `damaged` | `integrity_check(failed)` |
| `lose_access` | `active`/`damaged`/`removal_pending` → `inaccessible` | `access_observation(inaccessible)` |
| `restore_as_active` | `damaged → active` | `restore_check(passed)` + `integrity_check(passed)` |
| `reaccess_verified` | `inaccessible → active` | `access_observation(accessible)` + `integrity_check(passed)` |
| `reaccess_damaged` | `inaccessible → damaged` | `access_observation(accessible)` + `integrity_check(failed)` |
| `begin_removal` | `active`/`damaged` → `removal_pending` | 人工 `removal_authorization(approved)`；事件执行者也须为人工 |
| `cancel_removal_reverified` | `removal_pending → active` | `removal_cancelled(cancelled)` + `integrity_check(passed)` |
| `confirm_removal` | `removal_pending → removed_verified` | `removal_confirmation(verified_absent)`，且必须是本轮 `removal_pending` 开始后的新证明 |
| `mark_removal_unverified` | `removal_pending → removal_unverified` | `removal_attempt(unverified)` |
| `verify_prior_removal` | `removal_unverified → removed_verified` | 恢复访问的 `access_observation(accessible)` + 新 `removal_confirmation(verified_absent)` |
| `reopen_reachable_residual` | `removal_unverified → removal_pending` | `access_observation(accessible)` + `residual_presence(present)` |
| `reopen_residual_copy` | `removed_verified → removal_pending` | `residual_presence(present)` |

不允许 `active → removed_verified`、`inaccessible → removed_verified`、`removal_unverified → active` 等捷径。已标记 `removed_verified` 后发现残余文件必须回到 `removal_pending`；旧的移除确认早于本轮 pending，不能重用，必须再次核验。重新联机只证明可访问，必须重新做完整性校验才能回 `active`；从损坏恢复还须 `restore_check`。`removal_attempt(unverified)` 永远不能作为已核验删除，人工云端无法取得可信删除回执时保持 `removal_unverified`。

独立故障域需证据，不能只数盘符或目录。同盘不同目录、同一物理盘不同分区、同一云账号误删或账号失效都是相关故障。建议的政策起点（待批准，不是已生效规则）是：

- 核心：至少两份经完整验证的独立介质副本，其中一份离线或独立冷存；条件允许时增加第三份异地/异云并定期从副本恢复。
- 重点：至少两份处于独立故障域的有效副本，或以可验证的再取得能力加一份离线副本达到同等风险目标。
- 代表性：至少一份有效主副本；其价值或再取得风险升高时升级。
- 仅档案：小型元数据随控制仓库备份，不承诺保存权重。

“再取得能力”须有稳定来源、可验证摘要与许可证依据，不能把“网上应该还有”当成副本。备份承诺要和实际已验证副本数分开显示；在第二介质未批准/未演练前，该系统只有主存储计划，没有可靠双副本事实。

## 6. 容量增长与回收

- 获取计划在写入前估计压缩/解包后的峰值、现有可用空间、留白和校验所需重复读取成本；空间不足只暂停计划或请求决策，不清理无关文件。
- 软预算跟踪已用、已承诺未完成、预计新增与回收候选；预删除中的字节仍算已占，只有核验移除后才释放。
- 达到政策阈值时停止自动提出新的大额获取，等待人工调整预算/扩容/淘汰；不会为了腾地方自动删除任何东西。
- 当前只需多位置记录、副本六状态与恢复验证，不做跨介质自动迁移。后续迁移本质是先建成并验证新副本，再由人工批准解除旧副本，期间两份并存；结束正式收藏不会自动启动这一步。
