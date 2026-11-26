# 收桌程序可靠性修改方案

日期：2026-10-30（北京时间）  
状态：待实施设计；本文不表示下述代码已修改或实机验收已通过。  
目标：在当前白碗、绿碗和托盘场景下，一个任务完成预览、两次抓放、返位和最终确认，正常感知波动由程序自行处理。

依据：[历史问题与时间](docs/table_clear_issue_history_20261030.md)、[成功率分析](docs/table_clear_reliability_review_20261030.md)、[原 Agent 方案](implement1029.md)，并重新核对了当前源码与测试。本方案细化前两份文档；发现与现有实现不完全一致的地方，在下文明确说明。

## 1. 先改哪些：建议分三批实施

**第一批先做 A、B、C、D；第二批接入 E、F、G；第三批再做 H。** A、B 共同解决完成判定与确认稳定性；C、D 改善动作前的决策。F 的日志诊断可与第一批一起完成。

| 顺序 | 修改项 | 对应分析 | 为什么优先 | 交付结果 |
| --- | --- | --- | --- | --- |
| A / P0 | 统一完成条件、放置确认一对一关联 | R01、R05 的进一步核查 | 当前存在估计未确认仍可 complete，以及一个检测重复确认两次释放的逻辑路径 | 任务成功、放置确认数量和物理证据一致 |
| B / P0 | 分开确认等待与失败重试，使用有界观测窗口 | R01 | 最新双碗动作都完成，仍因好坏帧交替无法结束 | 短暂坏帧可以恢复，持续异常有明确退出原因 |
| C / P1 | 失败候选按物理容差、失败阶段缓存 | R03 | 小数抖动会让同一失败候选重新进入；换落点可能重复尝试不可达的源抓取 | 不重复消耗预算，真正改变姿态后允许再试 |
| D / P1 | 优先选择余量大的双碗布局，统一半径计算 | R02 | 当前排序倾向贴边，单改本地排序又不能约束 Agent 最终选择 | Agent 的候选菜单包含可共同放下且余量较大的组合 |
| E / P1 | 第一件运动前检查全部源目标抓取路径 | R03 | 现有预览只完整规划第一件，第二件可能到中途才发现不可达 | 首次动作前识别第二只源抓取不可达；第二次动作仍重新规划 |
| F / P1 | 视野投影诊断与配置一致性 | R06 | ROI 930→950 解决当前现场，投影波动原因仍需可测量 | 保存实际 ROI、投影与边界距离，准确区分出界和抖动 |
| G / P1 | 夹爪事务反馈与故障分类 | R04 | 100 ms 间隔仅有少量后续成功样本 | 命令和反馈有时间关联，明确失败阶段 |
| H / P2 | 物体记忆抗误检、视觉样本扩充、分阶段恢复 | R05、R06、R07 | 需要前面正确的确认和日志作基础 | 适应位置变化、漏检与异常中断，减少人工恢复 |

P0 是核心正确性修改，不能通过调大容差替代。P1 是当前双碗一次完成的主要稳定性工作。P2 中的通用恢复和外部驱动改造可以独立交付，不必让第一批等待整个架构升级。

## 2. 实施边界与结果定义

继续采用“初始位新观察→Agent 提交本轮布局→本地检查→只执行一件→返位新观察”的循环。保留当前抓法、释放高度、工具变换、单件完整路径校验和用户给定顺序。本次不扩展新物体类别，也不新增三维场景系统、长期跟踪服务或模型 HTTP 客户端。

一次完整成功定义为：**同一个 execute UUID 中，两只碗都完成抓放并获得独立视觉确认，盘外目标清空，机械臂返回初始位；过程中没有人工移动物体或重启任务。** 有限重观察允许存在，另外统计零重试成功率。

当前已经验证的是：`897fe062` 同一 runner 完成两次抓放；后续 ROI 修改后的 `9fd45b64` 独立复核通过。不能用后者把前者改写为完整通过。本方案的实机验收需要新版本的新任务。

所有参数调整集中在实际加载的配置文件中，并进入有效配置快照。旧任务、旧图片和旧结果保留原样。

## 3. A：完成条件与一对一放置确认

### 3.1 代码复核得到的两个问题

**问题一：现有 complete 的语义比完整成功宽。**

[place_rounds.py](tools/place_rounds.py) 中，`observe()` 可以把已释放但尚未看到的物体转入 `estimated_placements`，从 `remaining` 中移除。后续只要盘外为空并满足 `empty_confirmations` 就可能返回 `complete`；runner 的 `table_complete` 分支又设置 `passed=true`，即使 `placement_verified=false`。

[test_table_memory.py](tools/test_table_memory.py) 的 `test_final_missing_occupant_is_reported_as_estimated_not_verified` 明确测试了这种行为。因此这里是**调整现有完成语义**，需同步更新该测试，不能仅把它当成漏写测试的偶发错误。

**问题二：多个估计释放可能重复使用同一个盘内检测。**

`_reconcile_estimates()` 逐个遍历释放记录，各自查找附近检测，没有跨释放记录的检测占用集合。两个落点的匹配区域重叠时，一个检测可能分别满足两条记录，导致确认数重复增加。它还需要与放置前已有盘内物体的关联统一处理。

### 3.2 修改位置与接口

主要修改 `tools/place_rounds.py`：

- `ClearTableSession.__init__()`：增加任务内递增的 `release_id`、已确认释放 ID 集合、确认窗口容器。它是本任务动作记录编号，不是跨任务物体 ID。
- `record_motion()`：每次真实释放并返位后只建立一次释放记录；保存源中心/半径、目标 UV、动作前盘内占用、源观察时间、动作结束时间。
- `_reconcile_estimates()` 与 `observe()` 的 `last_placement` 分支：共用一套当前帧的一对一关联结果，不能各自重新匹配。
- 新增 `completion_state()`：集中计算是否具备结束条件和未满足项。
- `summary()`：输出 `pending_release_count`、待确认 ID、确认依据及窗口进度；保留现有动作数和确认数。

建议把纯关联与窗口逻辑放入新文件 `tools/table_verification.py`，保持不依赖 ROS；`ClearTableSession` 负责状态更新。若实现规模很小，也可保留为 `place_rounds.py` 私有帮助函数，但不能在 runner、离线演示各复制一份规则。

### 3.3 一对一关联规则

1. 输入仅使用同一当前观察中有实测位置的盘内对象。`position_estimated=true` 的对象只能提供占用，不能投确认票。
2. 先关联动作前已有、已经观测确认的盘内对象；这部分检测不能再次证明一个新释放。
3. 再为所有待确认释放共同建立候选关联：托盘坐标距离、尺寸差均满足当前门限。
4. 每个检测最多对应一个记录，每个记录最多接收一个检测；一个检测同时适合多个释放且不能可靠区分时，记为 `ambiguous`，继续观察。
5. 只有唯一、稳定且源位置已清空的关联才能增加确认进度。已确认的 `release_id` 永不重复计数。
6. 估计占用的占位记录与它的实测替代记录共用关联标识，避免同一只碗变成两个障碍。

“旧占用”必须按释放记录建立前的快照或已经 verified 的释放来判定。当前释放第一次取得实测位置后，即使已更新 `known_inside`，在确认窗口达标前仍属于该待确认释放，不能下一帧被当作旧碗优先占走检测，否则它永远收不满确认票。

当前只有少量物体，使用显式候选集合和唯一性判断即可，不需要引入新的跟踪库。歧义不靠最近距离强行消解。

### 3.4 统一完成条件

对 clear-table execute，以下条件全部成立才允许 `complete`：

```python
complete = (
    current_scene_valid
    and source_empty_confirmed
    and not remaining_sources
    and not unresolved_target_observations
    and last_placement is None
    and not estimated_placements
    and verified_placed_count == motion_completed_count
    and last_motion_returned_home
)
```

上式中的 `unresolved_target_observations` 指任务目标内的数量、位置或身份未决状态，不将普通非目标障碍都变成待搬对象。首次观察已经没有待搬目标时，走独立 `no_targets` 条件：有效视野、盘外清空确认、没有未决目标，动作数和确认数均为 0；不要求存在“上一次动作”。

估计占用仍可支持后续另一只碗的避让与抓放；最后没有其他可抓目标时进入最终确认，不能直接成功。超时返回 `partial / final_verification_timeout`，保留真实动作数。

`tools/test_live_place_pipeline.py` 的 `table_complete` 分支必须再检查同一完成状态。Agent 的 `finish` 只完成图片复核，不能覆盖本地未完成状态。`tools/clear_table_offline.py` 同步使用相同规则。

### 3.5 必须通过的用例

- 释放成功、最终一直漏检：动作数增加，确认数不增加，结果不能 passed。
- 第一只暂时漏检、第二只可执行：保留占用并继续；后续两只都有独立实测确认才结束。
- 两个匹配区域重叠、只有一个盘内检测：最多确认一条，无唯一解时两条均等待。
- 放置前托盘已有一只碗：不能把旧碗当成新释放证据。
- 已确认记录再次看到：计数保持不变。
- 未搬目标漏检：仍是未决目标，不因空帧完成。

测试位置：`tools/test_table_memory.py`、`tools/test_clear_table_runner.py`、`tools/test_clear_table_cli.py`；新增窗口/关联单测放 `tools/test_table_verification.py`。

## 4. B：确认等待与重观察预算分开

### 4.1 修改位置

- `tools/place_rounds.py`：`_decision_result()`、`observe()`、`_reconcile_estimates()`；移除“凡是某类 observe_again 就统一清空所有确认”的隐式行为。
- `tools/test_live_place_pipeline.py`：主循环 `kind == retry` 分支及 `RoundBudget` 的使用；区分观察失败与完成确认等待。
- `src/yolo_vision/yolo_vision/tray_utils.py::validate_tray_config()`：校验新确认策略。
- `src/yolo_vision/config/clear_table_live.json`：启用现场窗口配置。
- `tools/clear_table_offline.py`：同样接受时钟和策略，保证离线与在线语义一致。

### 4.2 每帧证据分类

| 类别 | 例子 | 窗口处理 | 任务处理 |
| --- | --- | --- | --- |
| positive | 当前实测盘内唯一对应、源位置无该目标、托盘与视野有效 | 加一票，记录时间与 UV | 可以形成确认 |
| invalid | 深度暂缺、局部检测不充分、当前源区投影越界 | 占窗口位置但不加票 | 有界重观察，不使用这帧做完成判断 |
| contradiction | 已搬目标再次明确出现在原取物位置；物体归属与历史冲突 | 撤销相关窗口证据 | 原目标重现停止并报告；其他歧义重观察，不能直接重抓 |
| fatal | 夹爪/运动失败、TF 或协议错误、托盘身份改变 | 不进入投票恢复 | 现有停止流程 |

错误分类依据实际状态与结构化原因，不按错误字符串的任意子串归类。特别是 `source_outside_detection_view` 仍代表当前无法证明源区清空，不能作为 positive。

### 4.3 初始参数与明确行为

建议新增 `verification_policy` 配置对象：

```json
{
  "verification_policy": {
    "mode": "window",
    "window_size": 5,
    "required_positive": 3,
    "max_evidence_age_s": 120.0,
    "wait_timeout_s": 120.0,
    "max_wait_observations": 6
  }
}
```

这些是实施初值，不是已经验证的最佳参数。有效配置要求：整数不得接受 bool；`2 <= required_positive <= window_size <= 7`；时间为有限正数；最大等待观察数至少等于窗口大小且不超过任务观察上限。

- 窗口采用最近 5 次不同时间戳的观察，至少 3 次 positive，**当前这帧也必须 positive**；相互矛盾或位置不一致的票不能相加。
- 当前帧 invalid 时，即使窗口之前已有足够票，也不触发新的完成确认。
- 重复时间戳不计新票；超过 120 s 的旧证据失效，但估计占用仍保留。
- 确认等待 episode 最多 120 s 或 6 次观察；好坏交替不重置 episode 的开始时间。
- 中间仍有合法的其他目标时，沿用“估计占用后可继续下一件”。不要从第一次释放时就启动不可暂停的最终确认倒计时，第二次运动不应耗尽第一只碗的全部等待时间。
- 当进入专门等待放置确认、或已无其他可抓目标时，建立对应等待 episode；完成该阶段才清除 episode。始终同时受现有任务总时限及总观察次数限制。
- 未配置新字段的旧配置继续使用现有连续确认数量；A 中的严格完成规则对 clear-table 统一生效，不提供“忽略未确认释放”的开关。

### 4.4 Runner 的具体改法

让 session 返回额外的本地诊断 `wait_phase`：`action_observation`、`placement_confirmation`、`final_confirmation`，以及 `evidence_class`、窗口票数、未决原因。这些先写入 scene/result，不增加 Agent 可以控制的动作字段。

准备动作前的几何失败继续使用原有限重观察预算。进入确认阶段后使用上述 episode 限制，不再累计到同一个 `reobservations_without_progress`。同一有效动作观测或已验证放置进展可结束前一阶段的失败计数；不能仅因为收到一张新图就算进展。

episode deadline 必须传入 `ObservationRound`，并用于该轮感知等待、子进程和 Agent 等待：`effective_deadline = min(task_deadline, episode_deadline)`。不能只在一轮返回后检查 120 s，否则阻塞中的一轮仍可超出确认预算。触发 deadline 后使用现有取消和子进程清理流程，写入确认阶段超时原因。

为测试注入 monotonic clock，避免测试里真实 sleep。原始 `placement_confirmations` 与新窗口进度必须分别标明，不能把“3/5”输出为“连续 3 帧”。

### 4.5 回归序列

`positive-invalid-positive-invalid-positive` 应在最后一帧确认；全 invalid 应有界退出；`positive-contradiction-positive` 不能使用矛盾前的票；窗口达标但末帧 invalid 不应通过。回放 `897fe062` 的确认阶段，检查失败预算不再因间歇坏帧错误耗尽，并保留真实视野不足时不能确认的行为。

## 5. C：按物理等价与失败阶段缓存候选

### 5.1 修改位置

[place_rounds.py](tools/place_rounds.py)：`option_fingerprint()`、`register_plan_failure()`、`option_blocked()`、`observe()` 中过滤候选的循环。必要时扩展 [candidates.py](src/grasp_executor/grasp_executor/candidates.py) 返回的失败原因类别，复用现有 `CandidatePlanRejected`。

### 5.2 不只换一个 hash 算法

当前指纹包含完整 `candidate_geometry` 和精确 `slot_id`，拟合残差或槽位字符串微小变化就可能绕开缓存。单纯把所有量 round 后再 hash 仍有量化边界问题。

失败记录数量很小，建议直接容差匹配。诊断中保留 fingerprint 便于追踪，但是否拦截由物理量比较决定：

| 量 | 初始比较值 | 说明 |
| --- | --- | --- |
| 源中心、半径 | 5 mm | 对应原有量化尺度，后续用抖动统计调整 |
| 接触点位置 | 2 mm | 只将近似同一接触视为同类；明确写入配置或命名常量 |
| 抓取方向 | 1° | 用旋转角距离；四元数 q 和 -q 等价 |
| 目标 UV | 5 mm | 只对依赖放置位置的失败比较 |
| 机器人起始关节 | 已有起始关节容差 | 真正改变起始状态后允许重新规划 |

拟合残差、点数、临时 object_id/candidate_id、槽位字符串不参与物理相等判断。ID 继续保留在日志中；不用每帧都改变的 `scene_revision` 作为缓存清空条件。

### 5.3 按阶段区分作用范围

- `approach`、`descend`、`lift` 的确定性候选拒绝：键包含源/接触/起始状态/规划配置，不包含托盘槽位。
- `placement_geometry`、`placement_workspace`、`place_ready`、`place_drop`、`place_retreat`、`return_home`：增加目标位置、当前托盘和占用上下文。
- 实际运行中 `approach_ik` 可能被 `prepare_plans()` 归并为 `approach`，分类必须按最终返回状态测试，不能只匹配一个内部阶段名。
- 超时、服务不可用、取消、未知错误不永久标记为几何不可达。可确定的 IK/空间/完整路径拒绝才进入本任务缓存；随机规划失败仅做有限退避，消耗原预算。

源位置或方向显著改变时失效相关源缓存；占用或托盘改变时失效放置缓存。配置改变由现有输入一致性检查中止任务，不能在运行中悄悄更新缓存后继续。预览任务的失败缓存不直接跨 UUID 导入执行任务。

`replans_used` 每个新物理失败方案只计一次，重复抖动不能反复扣除；总规划时限和候选数量上限保留。

### 5.4 回归

覆盖残差变动 1e-8、槽位字符串微变、量化边界两侧、q/-q、换槽位但源接近相同、真正换接近方向、起始关节变化、服务超时后恢复。测试放在 `tools/test_table_agent_protocol.py`、`tools/test_clear_table_policy.py` 或新增 `tools/test_failed_options.py`，执行器阶段传播放 `src/grasp_executor/test/test_candidate_planning.py`。

## 6. D：统一半径与余量，让 Agent 真正选到更稳的布局

### 6.1 修改位置

- [placement_grid.py](src/yolo_vision/yolo_vision/placement_grid.py)：`enumerate_grid_slots()`、`distributed_slots()`。
- `tools/place_rounds.py`：候选菜单生成、`check_layout()`、`record_motion()` 的占用半径来源。
- [table_round_io.py](tools/table_round_io.py)：`render_overlay()` 输出候选质量说明。
- `src/yolo_vision/yolo_vision/tray_utils.py::validate_tray_config()` 及现场配置。

项目没有独立 `layout_validator.py`，布局检查实际在 `ClearTableSession.check_layout()`。修改须覆盖本地自动选择和 Agent 菜单两条路径，只反转一个排序项不能保证 Agent 避开贴边位置。

### 6.2 先统一四个半径含义

当前 `source.radius` 已包含观测不确定度，网格函数又加 `position_tolerance` 作为新放置余量；释放后的估计占用还会额外包含 `placement_match_tolerance`。这些用途不同，实施前必须用同一组几何样例核对。

建议明确以下值并集中计算：

```text
observed_radius = 当前物体已有的保守观测半径
planned_radius = observed_radius + landing_allowance
measured_occupancy_radius = 新观察得到的保守半径
estimated_occupancy_radius = 释放估计阶段的保守占位范围
```

新增 `landing_allowance` 时，缺省取当前 `position_tolerance`，现场初值仍为 0.005 m；网格、布局校验和占用写入使用同一帮助函数，不能多加一次。`placement_match_tolerance=0.05` 继续是关联门限，不直接改成已知真实放置误差。

估计占用初期保留现有保守范围，待误差数据充分后再独立校准。14–28 mm 是计划落点和视觉中心的差，混合了观测误差；不能据此直接写入 28 mm 机械臂补偿。

### 6.3 双碗布局的具体选点方法

1. 先按现有轮廓、边距和障碍检查生成合法网格；原几何检查完整保留。
2. 对两只剩余碗，计算合法位置对，要求两圆间距大于半径和加 `clearance`。
3. 对每对位置计算最小净余量：边界余量减 `edge_margin`、已有障碍间隙减 `clearance`、两只计划碗间隙减 `clearance`，取最小值。
4. 优先最大化该最小净余量，再用确定性位置排序打破并列；不再让“给下一只留下的网格点总数”长期压过合理边界余量。
5. 每只碗最多仍输出 6 个候选。菜单必须保留至少一组已经验证可共同放下的组合，再补不同区域的高质量候选，避免最远点采样把好组合丢掉。
6. 当前只有一只待放碗时，按边界与已有占用的最小净余量排序。多于两只时保留有界启发式，不在此批引入全局装箱求解器。

可分块向量化计算位置对，只保留最佳若干组合；保持现有网格上限，不能把整张笛卡尔积 Python 对象列表保存到任务记录。记录候选数与计算耗时。

新增 `placement_preference`：`legacy_edge` / `balanced_clearance`。旧配置缺省为 `legacy_edge`，现场配置启用 `balanced_clearance`。原配置说明记录了曾经偏边放置的要求，本次优化应追加说明选择策略变化，不抹掉历史标定来源，也不改变托盘内外尺寸。

### 6.4 Agent 与校验形成闭环

菜单增加只读数值 `boundary_clearance`、`obstacle_clearance`（无障碍用 null，不能用 JSON Infinity）、`layout_min_slack`；Agent 仍只提交本轮 object_id 和 slot_id。诊断值由本地计算，不接收 Agent 提交的坐标或评分。

`layout_min_slack` 是组合指标：每个 slot 上的值定义为“包含该 slot 的最佳可行组合的最小净余量”。同时在 scene 中给出至少一组本地参考组合（只含当前 object_id/slot_id，标明尚未执行），避免 Agent 把不同最佳组合中的单项拼成冲突布局；它仍需自行提交 layout，本地参考不自动成为执行选择。

`check_layout()` 重算实际余量。若存在可行高余量组合，而提交布局明显劣于菜单内最佳组合，则返回 `layout_low_clearance`，让 Agent 在同一观察内重答；不能暗中更换它选的位置。建议初值为与菜单最佳最小净余量相差不超过 5 mm，后续用双碗回放调整。

新增字段若进入协议，需同步 `tools/table_round_protocol.py`、`gat_local_new/generated/table/table_round_protocol.py` 和 `gat_local_new/reference/table_round.schema.json`；保留 v3 的 selection/layout 语义。Agent 规则只说明优先较大余量与用户顺序，不改变账号或模型设置。

### 6.5 误差诊断与测试

记录源中心、实际选中接触点、补偿后的释放目标、计划落点和后续观测落点，并明确 base/base_link/tool0/grasp_center 坐标系。在 `tray_placement.py` 和 `visual_tray_grasp_config()` 的接口测试中检查每个候选独立补偿及 XY 符号，不先更改释放高度或固定偏置。

测试：`src/yolo_vision/test/test_tray_utils.py`、`tools/test_table_layout.py`、`tools/test_visual_clear_table.py`、`src/grasp_executor/test/test_tray_placement.py`。必须覆盖“两碗能放下但居中贪心会阻塞第二只”“菜单截断仍保留有效组合”“第一只实际落偏后第二只重新选点”“旧 edge 模式兼容”。

## 7. E：全部源目标预检，避免第一只完成后才发现第二只不可达

### 7.1 预检范围

第一件动作前，对本轮每个待处理源目标检查：初始位→接近→下降到抓取点→抬升的完整路径。它证明源抓取路径在当前状态下可行，不证明两次放置的完整路径都已验证。

当前选中第一件仍执行原来的完整抓放返程规划；第二件要等第一件放下、返位和新观察后，使用实际占用重新生成完整路径。不得直接复用预检轨迹执行，也不假设第一只必定落在暂定位置。

### 7.2 最小实现

- `src/grasp_executor/grasp_executor/candidates.py`：新增只规划的源候选检查函数，复用现有候选遍历和接近位姿生成。
- `src/grasp_executor/grasp_executor/moveit_ros.py::prepare_plans()` 已支持不传 place 参数时仅规划 approach/descend/lift；新增明确的 source-preflight 包装，复用此能力。
- `src/grasp_executor/grasp_executor/interfaces.py::HardwareInterfaces`：暴露只规划包装接口。
- `src/grasp_executor/grasp_executor/main.py` 与配置解析：新增明确的 `--source-preflight-only` 内部模式，强制 plan_only，拒绝与 execute 同时启用。
- `tools/test_live_place_pipeline.py::ObservationRound.run_clear_table()`：在第一次真正动作前调用预检，保存 `source_preflight.json`；预览入口同样运行源预检，再检查第一件完整路径。

每个目标都从同一份实测静止 home 状态开始，不把前一个目标预检末端的 `preview_state` 当成下一个目标起点。每次退出清除已准备轨迹；检查期间没有夹爪命令、执行轨迹 action 或动作 journal claim。

现有 `tray_placement` 配置绑定单个 object_id 与时间戳，不能把多个对象直接塞入现有放置执行入口。源预检应使用独立、无放置目标的配置路径，逐目标检查。

至少一个抓取候选通过才算该源目标预检通过。若另一目标不可达，首次运动前返回具体目标和失败阶段，不能默认先搬剩下能搬的那只。用户要求白→绿时，预检不改变执行顺序。

预检有单独 deadline（初值 60 s，受全局时限约束）；不得为完成预检放大已有观测新鲜度限制。预检耗时使当前观察过期时重新观察和绑定，不能带过期接触点进入真实执行。

实际预检 deadline 取任务剩余时间、该预检 episode 剩余时间及当前观察剩余有效期的最小值，并为下一步规划保留时间。当前 `GraspConfig.max_target_age` 默认是 600 s，60 s 预检并不意味着一定过期，运行时以有效配置为准。因新鲜度失败重采必须消耗原有观察预算，且不重置同一预检 episode 的 60 s 截止时刻；持续失败时返回 `source_preflight_timeout` 或 `source_preflight_observation_expired`，不能无限重采重检。

### 7.3 预览与执行衔接

预览和执行使用不同 UUID，源预检结果可以作诊断参考，执行前仍以当前新观察核验。不要把旧预检 success 直接当作当前对象可达保证。preview 结果增加 `source_preflight_passed`、每目标结果及 `full_path_preview_object_id`，准确说明覆盖范围。

测试：`src/grasp_executor/test/test_candidate_planning.py`、`src/grasp_executor/test/test_ik_selection.py`、`tools/test_clear_table_runner.py`、`tools/test_moveit_grasp.py`。必须断言第二只不可达时运动次数为 0，各目标初态一致，以及预检模式从未调用执行接口。

## 8. F：视野诊断与配置传播

当前真实检测 ROI 在 [clear_table_vision.json](src/yolo_vision/config/clear_table_vision.json)，为 `[330,375,950,595]`；source_polygon 和托盘参数在 `clear_table_live.json`。视野检查位于 `tray_utils.py::_project_region()` 与 `detect_tray()`。

runner 的 `source_guard` 检查的是输入配置、策略及基线文件的 SHA256，**不是相机视野保护**，不要改错位置。

第一步修改：

- `_project_region()` 保留投影顶点、到 ROI 四边的有符号距离、最小边界距离、实际图像尺寸和 inference ROI。失败结果也保存这些数据。
- 将当前 2 px 检查余量命名为 `detection_view_margin_px`，缺省保持 2，不先改变物理取物范围。
- `detect_tray()` 输出平面拟合误差和映射诊断，便于区分深度波动导致的投影漂移与真实视野不足。
- runner 的 scene、原图标注和有效配置快照使用同一 ROI；不裁剪 source_polygon 来让检查通过。
- `run_clear_table.sh --help` 仍有旧 ROI/model 描述，更新为当前值或引用有效配置，避免帮助文案再次漂移。

第二步才评估短时间多帧平面稳定化，或使用相机内参、TF 与稳定桌面平面投影。托盘移动后必须重新验证，不能永久沿用旧映射。

测试放在 `src/yolo_vision/test/test_tray_utils.py`、`test_tray_observation.py`、`tools/test_visual_clear_table.py`、`tools/test_clear_table_cli.py`，覆盖正常边界距离、真实越界、非有限/反向投影、ROI 配置传播和失败诊断留存。

## 9. G：夹爪反馈分两步改造

### 9.1 当前工作区先做的部分

修改 [gripper_command.py](src/grasp_executor/grasp_executor/gripper_command.py) 的 `decode_state()`、`Completion`、`DriverClient.read()/run()`，以及 [interfaces.py](src/grasp_executor/grasp_executor/interfaces.py) 的 `ShellGripper._checked_command()`。

新增统一样本记录：设备 ID、enabled/control/position、接收单调时钟、样本序号、反馈来源。仅已通过协议与 CRC 校验的完整状态包才能产生有效样本。

每条指令记录本机 `command_id`、发送时刻、首个命令后有效状态、达到目标时刻、稳定确认时刻和结束原因。禁止使用发送前的缓存状态证明这次命令完成；重复/过期样本不能累计稳定时间。

保留当前读后写 100 ms、写后查 200 ms，以及一次控制写入加有限状态查询。区分命令未应用、位置未达到、未稳定、反馈超时；helper 的结构化结果进入任务诊断，不能只打印后丢失。

当前 helper 的 flock 不能阻止其他节点直接向驱动命令 topic 发布，因此不能把它当成整个驱动的事务锁。检测到状态与当前命令矛盾时报告，而不是继续拼出一个成功结果。闭合到位继续不等同于 `grasp_verified=true`。

回归位置：`src/grasp_executor/test/test_gripper_feedback.py`。覆盖分片、CRC、延迟、旧状态、无命令后新反馈、乱序、另一命令打断和故障分类；继续验证不会自动重复 Close。

### 9.2 外部驱动改造：独立实施项

涉及当前工作区之外的 `/home/rob/handControl2_ws/src/`：

- `src/protocol.cpp`、`include/hand_control/protocol.hpp`；
- `src/gripper_driver.cpp`、`include/hand_control/gripper_driver.hpp`；
- 新增 `msg/HandControlState.msg`，同步 `CMakeLists.txt`、`package.xml`。

先核对并修正当前设备的回包解释，再发布结构化状态。现有驱动把 byte8 当作 error、byte9 后当作 parameters；本项目已使用的 74 字节 FC/GPP 解码把 byte8:10 解释为两字节寄存器地址，后面才是寄存器数据。不能直接把旧日志的 present_position 数值包装成消息。

驱动维护单一待完成事务、超时和忙碌拒绝，独占串口；本项目只订阅状态和发送命令，不重复打开串口。设备协议没有事务 ID 时，本机 command_id 只能标识发送顺序，关联还必须依靠设备地址、寄存器地址、CRC、接收时刻及目标状态，不能声称设备回传了 command_id。

先完成当前工作区的接口与 mock 测试，再接外部状态 topic，最后切换消费者。外部驱动需要单独构建 `hand_control`；主工作区三个包构建不会覆盖它。实施时应明确将这个外部目录加入开发范围，第一批主流程修复不依赖它。

## 10. H：第二阶段的记忆、感知与恢复

### 10.1 记忆抗单帧异常

修改 `place_rounds.py` 中 `minimum_object_count`、`remaining` 和 `known_inside` 更新。保留任务内短期记录，不创建长期跟踪系统。

- 新检测先作为 pending；短时间至少两次有效匹配再提高稳定目标数。pending 存在期间不能判定清空。
- 对单帧假目标，需要连续高质量覆盖其原区域、且没有对应检测的反证才能撤销 pending；已经稳定确认的盘外目标不能仅靠漏检删除。
- 位置关联联合中心、尺寸和同一成像条件下的 bbox；一对一关联不确定时保留未决状态，不能直接追加重复物体。
- 半径保留近期有效样本和不确定度。孤立大值先作为临时保守占用，经过多次一致小尺寸实测才能缩小，不能单帧立即缩小，也不永久取历史最大值。
- 任务重启后的状态恢复先保存为可审查 checkpoint；重新观察并匹配托盘和物体后才能使用，不能仅根据旧 UUID 继续运动。

### 10.2 感知样本与分阶段统计

先复用 `src/yolo_vision/test/data/*20261030*`，继续收集白碗反光、首碗遮挡盘沿、两碗入盘后的平面、不同源位置四类样本。分别统计检测、几何定位、接触点生成及完整抓放结果。`live_five_white_bowl_v002` 的检测置信度改善不作为动作成功率。

### 10.3 运行时长与恢复

runner 记录感知、等待 Agent、规划、动作、确认各阶段耗时。先根据数据找慢项，不直接把所有 120 s/900 s 约束放大。

输出只读 `recovery_summary`：最后阶段、是否已释放、是否返位、反馈是否新鲜、失败任务与接触点来源。通用恢复按未接触、已接触、可能持物、已释放分别设计；现有一次性竖直退出脚本不能作为所有失败的统一回初始位动作。

## 11. 配置、协议与版本同步清单

| 对象 | 必须同步的内容 |
| --- | --- |
| `clear_table_live.json` | verification_policy、placement_preference、明确的 landing_allowance、视野余量配置与说明 |
| `clear_table_tray.json` / 离线 fixture | 旧字段缺省兼容；明确哪些测试使用连续模式、哪些使用新窗口 |
| `clear_table_vision.json` | 实际模型、ROI；不把 tray 配置当成 detector ROI 来源 |
| `tray_utils.validate_tray_config()` | 新字段类型、范围、缺省值和跨字段约束 |
| scene/result | 完成条件、待确认释放、窗口证据、候选余量、预检和夹爪事务诊断 |
| `table_round_io.py` / 两侧 v3 协议及 schema | 若增加 Agent 可见字段，双方校验和 hash 同步；动作字段不扩权 |
| `tools/table_agent_protocol.py` / `gat_local_new/generated/table/table_task.py` | 同步 runner revision；不能让旧预览基线通过新执行版本检查 |
| `tools/table_runtime_metadata.py` 及部署配置 | 新配置进入 config_digest；核对 workspace revision 消费方 |
| Agent 规则、`run_clear_table.sh`、`docs/startup.md` | 更新确认语义、预览覆盖范围、实际配置来源 |

`build_preflight()` 当前主要汇总有效配置/model digest 和版本常量，并非自动对所有源码做哈希。新增帮助模块不会自动改变版本常量，实施时必须显式同步版本和基线兼容测试。v3 消息语义兼容时无需为了诊断字段另起一套协议。

`gat_local_new` 有独立 Git 边界，遵循其 AGENTS.md；不修改 `6_GAT_Edu` 旧副本，也不动全局账号与模型登录配置。

## 12. 可执行工作包与验收命令

### 12.1 按这个顺序提交代码

| 工作包 | 内容 | 完成条件 |
| --- | --- | --- |
| 01 | A：一对一关联、严格 complete、同步旧测试期望 | 估计未确认和重复匹配两类反例均不能误报 |
| 02 | B：确认窗口、episode、预算分类 | 好坏交替可恢复，持续异常有界退出，旧模式兼容 |
| 03 | C：失败缓存与阶段分类 | 抖动不重复尝试，真实场景改变可再规划 |
| 04 | D：半径统一、双碗余量、菜单/布局检查 | 有效双碗组合保留，Agent 与本地判据一致 |
| 05 | E + F：全部源预检、ROI 诊断、帮助同步 | 第二只不可达能在第一只动作前发现，视野错误可定位 |
| 06 | G 第一阶段：夹爪事务与反馈保存 | 旧状态不能证明新命令，原因可区分 |
| 07 | 冻结版本，完整离线构建与双碗实机批次 | 同一版本、同任务从头到尾完成 |
| 后续 | H 与外部驱动结构化反馈 | 单独回归、独立记录版本和实机结果 |

每包先复现对应反例，再改实现和运行针对性测试。工作区已有大量历史修改，实施前保存现状 diff/配置快照；不要使用 reset/clean 抹掉它们，也不要混改未涉及的抓取策略。

### 12.2 纯逻辑针对性测试

以下命令不启动硬件，使用实际已有测试文件；新增单测创建后加入相应命令及全套入口。

```bash
cd /home/rob/table_clean_ws
export PYTHONNOUSERSITE=1
export PYTHONPATH="$PWD/src/grasp_executor:$PWD/src/rim_locator:$PWD/src/yolo_vision:$PWD/tools${PYTHONPATH:+:$PYTHONPATH}"

/usr/bin/python3 -B -m pytest -q \
  tools/test_table_memory.py \
  tools/test_clear_table_runner.py \
  tools/test_clear_table_policy.py \
  tools/test_place_rounds.py \
  tools/test_table_agent_protocol.py \
  tools/test_table_layout.py \
  tools/test_table_round_v3.py \
  tools/test_visual_clear_table.py \
  tools/test_clear_table_cli.py
```

```bash
/usr/bin/python3 -B -m pytest -q \
  src/grasp_executor/test/test_candidate_planning.py \
  src/grasp_executor/test/test_ik_selection.py \
  src/grasp_executor/test/test_tray_placement.py \
  src/grasp_executor/test/test_gripper_feedback.py \
  src/yolo_vision/test/test_tray_utils.py \
  src/yolo_vision/test/test_visual_tray.py \
  src/yolo_vision/test/test_tray_observation.py
```

如果新增 `tools/test_table_verification.py`、`tools/test_failed_options.py`，在文件建立后单独运行并将它们加入 `run_pipeline_place_offline_test.sh` 的显式列表。不能因为文件名以 test 开头，就认为全套入口会自动收集 tools 下所有新文件。

### 12.3 历史故障回放

为以下原始任务提取最小输入 fixture，保留任务 UUID、轮次和原始数据 hash；新输出放新目录：

| 原始任务 | 回放目的 |
| --- | --- |
| `897fe062-f98e-4018-96f9-413517367436` | 白→绿动作后的第 4–9 轮确认、ROI 交替异常 |
| `4f54516f-3fba-4151-b43d-8d92fd3ed597` | 源接近不可达、缓存与预检 |
| `2ea35053-7c21-409a-baa1-4d4a22919ddb` | 反光白碗几何失败 |
| `d64cc54f-6fe6-4fe4-9dd2-16397fe9cb1f` | 两碗入盘后的托盘深度 |
| `b6723c22-6c14-4f10-b252-ad94ad0ca627` | 控制命令未应用、GPP 状态和时序 |

新增 `tools/test_table_reliability_replay.py`，以 fixture 构造状态输入并检查预期结果，不播放真实动作、不改写历史 result。感知算法回放继续使用已有 NPZ；日志缺失某种原始数据时补合成用例，并标明它是合成反例。

```bash
# 上述新回放测试建立后执行
/usr/bin/python3 -B -m pytest -q tools/test_table_reliability_replay.py
```

### 12.4 完整构建与隔离联调

```bash
cd /home/rob/table_clean_ws
./run_pipeline_place_offline_test.sh
```

该入口已包含三个包构建、主测试、Agent 测试、隔离 ROS 检查和 MoveIt 模拟联调，不启动相机、UR 或夹爪驱动。完整入口通过后不必再重复同一构建。

只需要单独构建时：

```bash
cd /home/rob/table_clean_ws
source tools/robot_startup_common.sh
load_robot_environment
colcon build --symlink-install --packages-select yolo_vision rim_locator grasp_executor
source_setup "$PWD/install/setup.bash"
```

合成视觉演示另行检查：

```bash
cd /home/rob/table_clean_ws
reliability_demo_dir="$(mktemp -d /tmp/table-clear-reliability.XXXXXX)"
./run_clear_table.sh --offline-demo --scenario visual \
  --output-dir "$reliability_demo_dir/run"
```

这是软件演示，不能替代历史真实感知回放或实机验收。

## 13. 实机验收：同一版本、一个任务完整完成

实现完成并通过离线检查后，沿用 [启动说明](docs/startup.md) 的相机和机械臂准备流程。Agent 入口保持：

```bash
cd /home/rob/table_clean_ws/gat_local_new
./start.sh
```

在 OpenCode 中提交：

```text
/table 将托盘外的两只碗收进托盘，先白碗，再绿碗。预览通过后执行，逐件处理直到完成。
```

默认预览→执行的既有授权与入口保持；用户明确只预览时仍只预览。实施后的预览应包含全部源抓取预检和第一件完整路径检查，报告两者的不同覆盖范围。

先做 2 次完整冒烟测试（白→绿、绿→白），再冻结代码和配置，完成 20 次正常场景完整任务：

| 组别 | 次数 | 条件 |
| --- | --- | --- |
| 标准位置 | 8 | 两种顺序各 4 次 |
| 可达范围内改变源位置与间距 | 8 | 两种顺序各 4 次 |
| 常用光照变化、正常首碗入盘遮挡 | 4 | 两种顺序各 2 次 |

每次开始前人工复位两只碗和空托盘属于实验准备；开始任务后人工移动物体、重启任务或另开复核，都不能计为该次完整成功。

正常场景验收目标为 20/20 完整通过、0 次错误完成判断；记录实际比例，不把一次偶然成功作为验收。若修改版本修复失败，重新注明版本并建立新的统计批次，不能从多个版本挑成功片段凑满 20 次。

不可达目标、真实视野出界、反馈中断等作为单独负向测试，预期是正确拒绝或有界退出，不混进正常场景成功率分母。

每次保存以下字段：UUID、版本/config/model digest、顺序、初始与最终图片、动作数、确认数、待确认数、返位、重观察次数与原因、缓存命中数、预检结果、各阶段耗时和人工介入情况。两碗完整任务至少满足：

```text
passed = true
outcome = completed
motion_completed_count = 2
verified_placed_count = 2
pending_release_count = 0
estimated_placed_count = 0
remaining_sources = []
returned_home = true
placement_verified = true
```

这些字段一致后，还要核对最终图片中的实际物体与托盘位置。20 次是当前场景的工程验收批次，不扩展为所有碗、所有摆放和光照下的成功率承诺。

## 14. 最终交付清单

- [ ] A、B：严格完成、一对一确认、窗口和预算回归通过。
- [ ] C、D：失败缓存有效，半径无重复叠加，Agent 菜单保留高余量有效组合。
- [ ] E、F：全部源预检、最新 ROI 诊断和帮助说明一致。
- [ ] G 第一阶段：夹爪命令后反馈与事务日志可追踪，故障分类通过回归。
- [ ] 所有新增测试进入完整入口；三个包构建与隔离 MoveIt 检查通过。
- [ ] 预览与执行版本一致，旧预览基线不能被新执行错误接受。
- [ ] 同一最终版本完成双碗实机批次，逐次保存完整结果和图片。
- [ ] 外部夹爪驱动和 H 的后续工作单独记录已完成/未完成范围。

首批代码应从 A 开始：先保证“完成”确实代表全部释放已确认，再通过 B 提高对短暂坏帧的容忍度，然后改善候选和布局。这样后续每次测试的成功与失败都有一致、可核对的含义。
