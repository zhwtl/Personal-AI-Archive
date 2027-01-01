# 存储规划

> 治理依据：[GOV-D1-D12-v1.0](14-governance-policy-proposal.md)，批准日期 2027-01-02（UTC+08:00）。本文区分已批准政策、技术设计和尚待实施事项；政策批准不表示目录、备份或自动流程已启用。

## 1. 容量口径与软预算（D1、D3）

字节是底层计量单位。**约 2 TB 是软预算参考**，不是硬性上限，不写成严格 `2,000,000,000,000 B` 硬阈值；不为达到预算而强行收藏。

主预算统计 **E 盘上受项目管理的馆藏物理占用**。以下口径分别统计，不混为一个数：

1. 唯一逻辑内容字节：所有收藏清单内容的去重并集。
2. E 盘受管馆藏物理字节：主预算口径，按实际占用测量。
3. 其他介质副本占用：G、未来 NAS/离线介质等分别记录；未验证云端上传不能算有效副本或可靠备份。
4. 暂存/恢复空间：`staging`、解包、物化、恢复演练等瞬时峰值单列，并计入真实可用空间安全判断。

超过软预算可申请人工审批，不自动删除；只有档案所有者能批准并决定额度。当前无生产预算台账或审批工作流启用。

## 2. 已批准存储定位（D2、D10、D11）

| 介质/服务 | 正式政策定位与边界 |
| --- | --- |
| E 盘 | **唯一正式主对象库**。首个正式路径 `E:\PersonalAIArchive\store-v1\pai-store`；由项目独占管理，工具仅可在明确授权的项目目录内创建、修改、删除，绝不触碰 E 盘其他个人文件。当前未创建目录、未写模型。未来迁移只更新位置记录，不改变 Resource/Manifest 身份。 |
| C 盘 | 当前控制仓库/工具所在处；不能称为 E 的独立故障域备份。GitHub 仓库政策为 Private，个人档案默认私有；敏感凭据不得进 Git。 |
| G 盘 | **辅助存储试点**；未经恢复验证不算可靠备份。当前未向其写入或验证。 |
| F 盘 | 环境勘察记录其存在和 exFAT 特征仅为历史事实；正式 D11 未把 F 列为归档定位，旧候选建议不再生效。 |
| 迅雷云盘 | 人工冷存候选，**不自动同步**；在具体接口/验证能力审查前不能凭删除/上传回执宣称可靠备份或已验证删除。所有上传事先按 D8 批准。 |
| NAS / 独立硬盘 | 未来优先考虑的真正独立第二故障域；不预设品牌/设备，未采购/配置。 |

控制仓库暂不配置额外备份、不买设备/付费云。**当前元数据没有可靠的独立故障域备份，必须如实标记。** 不强制整个项目/仓库加密；未来远端服务、备份和设备均单独批准，未来备份需完整性验证、实际恢复测试并记录位置、更新时间、验证及恢复状态。

## 3. 收藏等级与保护目标（D4）

收藏价值独立于模型能力、无审查程度和本机性能。正式采用以下四级及长期目标：

| 正式等级 | 代码枚举 | 长期副本目标 |
| --- | --- | --- |
| Core | `core` | 至少两个独立故障域，其中条件允许时一份离线或冷存 |
| Important | `important` | 两个独立故障域 |
| Representative | `representative` | 一份有效副本 |
| Reference only | `reference_only` | 不要求完整权重副本 |

有效副本是已知存储实例上完整存在并按清单完成 SHA-256/结构验证的受管副本。盘符数不等于故障域数；同盘不同目录/分区、同云账号相关故障不能冒充独立域。

保护目标未达成时如实标记保护不足：不自动降级、不自动删除、不虚报备份达标。**当前没有已验证的可靠独立第二故障域，不能宣称任何实际馆藏已达标。**

**完整性巡检暂不启用，是未来扩展。** 未批准任何周期巡检、自动调度或恢复演练频率；旧提案中的频率/份数扩充建议不再生效。待有备份条件后再讨论。当前副本状态/历史记录与目标声明是两回事，不能因政策批准就启动巡检调度。

## 4. 类别软预算与例外（D3）

| 类别 | 已批准软管理参考 |
| --- | ---: |
| 模型权重及必要配套 | 至少 90% |
| 完整数据集 | 最多 3% |
| 官方报告 PDF | 最多 2% |
| 基础设施、源码等 | 约 5% |

它们是软参考，不是硬上限，也不是必须花满的额度。可按独立价值、稀缺性、历史意义、技术代表性等理由申请突破类别比例。突破类别与突破总预算为两项独立审批。

总预算超额申请须说明资源及独特价值、预计占用空间、当前空间情况、不收藏影响；只有档案所有者可批准并决定额度。空间不足以安全完成时暂停并申请扩容/调整，不冒险写入、不自动删文件。

数据集默认只做元数据，小型/稀缺/特别重要完整收藏属例外并须单独批准；普通论文仅元数据，官方重要报告 PDF 可保存但计入报告类别。权重及必要配套优先，基础设施/源码仍属收藏范围。具体获取还须满足 D7/D8。

## 5. 副本可靠性、证据与回收（D4、D6、D8）

复制成功不等于第二副本有效；上传成功、云同步显示完成、文件大小相同、同盘硬链接都不能独立证明可靠副本。正式 D4 要求目标未达时如实显示，D6 要求只有受控本地工具执行删除并核验后才可记 `removed_verified`；云端能力未经审查只能 `removal_unverified`，人工确认/截图/普通提示仅辅助。结束正式收藏与物理删除分离，无法确认的残留继续保留状态记录，不自动扩大删除范围。

### 5.1 物理副本状态设计

`Replica` 是只追加 `replica-event` 历史的当前投影，`state_event_id` 指向最后事件。以下为已建立的验证设计，不表示真实删除/迁移/巡检功能已启用：

| 动作 | 允许转换 | 所需操作证据 |
| --- | --- | --- |
| `activate_verified` | `not_recorded → active` | `integrity_check(passed)` |
| `mark_damaged` | `active`/`removal_pending` → `damaged` | `integrity_check(failed)` |
| `lose_access` | `active`/`damaged`/`removal_pending` → `inaccessible` | `access_observation(inaccessible)` |
| `restore_as_active` | `damaged → active` | `restore_check(passed)` + `integrity_check(passed)` |
| `reaccess_verified` | `inaccessible → active` | `access_observation(accessible)` + `integrity_check(passed)` |
| `reaccess_damaged` | `inaccessible → damaged` | `access_observation(accessible)` + `integrity_check(failed)` |
| `begin_removal` | `active`/`damaged` → `removal_pending` | 人工 `removal_authorization(approved)` |
| `cancel_removal_reverified` | `removal_pending → active` | `removal_cancelled(cancelled)` + `integrity_check(passed)` |
| `confirm_removal` | `removal_pending → removed_verified` | 本轮 pending 后新的 `removal_confirmation(verified_absent)` |
| `mark_removal_unverified` | `removal_pending → removal_unverified` | `removal_attempt(unverified)` |
| `verify_prior_removal` | `removal_unverified → removed_verified` | 恢复访问 + 新移除确认；正式政策仍限受控本地核验 |
| `reopen_reachable_residual` | `removal_unverified → removal_pending` | `access_observation(accessible)` + `residual_presence(present)` |
| `reopen_residual_copy` | `removed_verified → removal_pending` | `residual_presence(present)` |

独立故障域须有证据；不把候选介质计为达标。物理移除必须针对确切受管位置/副本范围，无法确认不标已核验，不自动删除共享对象或范围外内容。

### 5.2 容量增长与后续动作

- 获取前估计实际字节/暂存峰值与空间，任务空间不足即暂停；D8 下所有资源文件下载/上传仍须事先批准。
- 预删除中的字节仍算占用，只有核验移除后才释放；超软预算或类别比例不触发删除。
- 当前不做跨介质自动迁移。未来迁移须先建成并验证新副本，再经批准解除旧副本；G/迅雷/NAS 的实际使用和恢复验证后续单独批准，不自动迁移、不自动同步、不购买设备。
