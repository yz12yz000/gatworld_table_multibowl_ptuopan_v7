# 2026-10-30 在线收桌调试记录

最终现场执行成功：两只碗均在托盘内，机械臂返回初始位；最后一次任务
`passed=true`、`outcome=completed`、`placement_verified=true`，连续两帧确认托盘外目标清空。

## 定位和修改

1. 原任务 `b591d53b-2859-48e0-bc0f-e00ff280ecbb` 在预览阶段报
   `home_feedback_stale`，未尝试运动。生成编号图、摘要及写盘期间，单线程 ROS
   回调未更新缓存关节状态。`tools/test_live_place_pipeline.py` 现在在图像请求
   生成后重新接收并校验关节反馈，再公布 `waiting_agent`；没有延长反馈时限。
2. 第一轮执行遇到 `controller_preparation_failed`，具体为 External Control
   未运行。用户在示教器启动后，只读检查通过；无需修改控制器检查。
3. 绿碗完成抓放后，浅色碗深度反光导致上部两个高度带只支持短圆弧。
   `visual_rim.py` 在原高度带均失败时搜索一个相邻、重叠的高度带，且限制高度差；
   原圆弧覆盖率、拟合误差、尺寸和支撑点检查保持不变。
4. 托盘颜色细化漏掉绿碗旁的深色盘沿。`tray_utils.py` 只在角部证据不足时，
   从原始同帧 YOLO 掩膜中恢复具有实测托盘平面深度、投影一致性且位于已测矩形内的点。
   不使用旧帧、不补画矩形，保留外形尺寸、角部和轮廓面积检查。

新增回归覆盖慢速图片生成、反馈真正中断、现场反光碗点云、现场托盘角部，以及
缺失深度、错误平面、缺失 YOLO 支持时的拒绝行为。现场数据裁剪及来源保存在
`src/yolo_vision/test/data/*20261030*`。本机启动步骤已补入 `docs/startup.md`。

## 现场运行证据

| 阶段 | UUID | 结果 |
| --- | --- | --- |
| 反馈修复后预览 | `9770ba73-f790-4996-a496-7e665ed478f1` | 成功，7 段路径 |
| 第一次执行 | `e40588e6-6091-4b74-93fa-3fc306973aad` | External Control 未运行，未运动 |
| 启动 External Control 后预览 | `76fadfbd-f509-4b6d-8c04-69edc7e8042b` | 成功 |
| 绿碗执行 | `7579946d-f28a-49f2-9bd7-eae8689ff1f9` | 动作及返程完成，视觉确认失败后停止 |
| 视觉修复后预览 | `dcc912c4-41a4-4498-81d2-1adb49f192a9` | 成功，识别绿碗已有占用，仅规划浅色碗 |
| 剩余浅色碗执行 | `80d8f547-4abf-4dc3-a5ca-8eede997ef77` | 成功，放置确认、返程和最终清空复核通过 |

最后一次任务只处理剩余浅色碗，所以 `verified_placed_count=1`、`motion_completed_count=1`；
绿碗在启动该任务时已作为实际盘内占用登记。不能把前一次失败任务的确认数量改为成功。
最终 `returned_home=true`、`placement_verified=true`、`remaining_sources=[]`、
`empty_confirmations=2`；原始 `grasp_verified=false` 保持不变。
最终运行中一次 `tray_inconsistent_depth` 按原有有限重观察流程恢复，未增加重试预算。

原始结果在 `.agent_tasks/<UUID>/output/result.json`，Agent 副本在
`gat_local_new/reports/table/<UUID>/result.json`。

- [最终现场图片](../debug_output/live_debug_20261030/final_scene.jpg)
- [机器可读验证记录](../debug_output/live_debug_20261030/validation.json)
- [构建日志](../debug_output/live_debug_20261030/build.log)：三个包构建成功。
- [192 项流程回归](../debug_output/live_debug_20261030/regression.log)
- [627 项视觉、几何及流程回归](../debug_output/live_debug_20261030/vision_full_regression.log)
- [完整离线入口日志](../debug_output/live_debug_20261030/full_offline_suite.log)：退出码 0；主测试 1095 通过、7 跳过（对应独立 ROS 测试另行运行），Agent 测试 26 通过、独立 ROS 测试 7 通过、MoveIt 集成检查 16 通过；传输、启动契约和信号清理检查均通过。

本次在线任务通过项目的
[gat-table-deployment](../gat_local_new/.opencode/skills/gat-table-deployment/SKILL.md)
流程，使用已登录 OpenCode 的图像读取、逐轮布局提交及本机 runner 完成。

## 连续收桌补充修复

后续按用户要求增加任务内占用记忆：完成释放、返程后立即为实际执行的目标
保留预计落点，半径包含落点误差。盘内暂时漏检或深度不确定时仍保留该障碍；
只有真实新观察连续确认后才计入 `verified_placed_count`，估计单列为
`estimated_placed_count`。未执行的暂定布局不登记占用。盘外目标必须有当前
位置；已搬运目标又出现在原位置时停止，避免重复抓取。

托盘局部轮廓可结合本任务内先前的完整观测，验证同一托盘的当前姿态。
实际落点仍检查当前实测轮廓，已遮挡区域不会被补画成可放置空间。
完全缺失或位置明显变化的托盘仍重新观察。

现场追加发现并修复：

- 新增角点数量是 NumPy 整数，不能直接写入 ROS JSON；改成内置整数并加序列化回归。
- OpenCode 无人值守模式拦截父工作区证据读取；项目级配置按用户授权允许
  `/home/rob/table_clean_ws`，未修改全局账号配置。
- 反光白碗上沿三个高度带都只有短弧。补充两个以上不同高度的碗身圆截面，
  要求足够覆盖、点数和圆心一致性，再用实测上沿径向距离估计半径与保守占用。
  不使用固定碗尺寸，不生成抓取接触点；原接触点仍由 rim_locator 计算。
- 新几何方法最初未接入 `visual_tray_grasp_config`，在第二只碗执行前触发
  `visual_tray_requires_observed_geometry`。补齐实测上沿半径及方法绑定，并增加
  两种几何方法经过实际 runner 配置生成路径的参数化测试。
- 两碗入盘后，RGB-D 掩膜边界的混合深度使托盘平面 XY 投影误差达到
  5.25 mm，超过原 5 mm 阈值。平面拟合改用向内收缩 3 像素后的表面点，
  完整原轮廓仍用于边界和深度覆盖范围检查；同帧误差降至 4.41 mm。
  现场数据回归同时验证内部深度损坏仍被拒绝。

默认用户入口已简化为 `/table 收拾桌面`：按用户 2026-10-30 的授权自动在线预览，
通过后执行；明确说“只预览”则不执行。

### 中间一次连续实测：夹爪写入未生效

预览 `01dca33c-9df0-4547-a7e0-7d86e3bfbd82` 通过，执行
`b6723c22-6c14-4f10-b252-ad94ad0ca627` 在第一只碗闭合夹爪时停止：
`gripper_command_not_applied`，尚未抬升，`returned_home=false`，完成数为 0。
不能将此轮记为连续两碗成功。

驱动日志证明 Close 写入 13 字节，但随后 CRC 有效的 GPP 回包控制位一直为 Open，
编码器约 686–687。该次命令距离上一状态回包末段仅 0.86 ms；前四次成功记录
约为 1.4–2.5 ms。收发切换时序是待实机验证的原因，尚不能仅凭相关性确定。
已加入读后写前 100 ms 间隔，保留写后查询间隔和全部状态确认，不自动重复 Close。
夹爪模块 218 项回归通过、grasp_executor 构建通过；后续恢复与实测结果见下节。

### 后续恢复与白碗→绿碗实测

用户随后明确要求先返位，再先白碗后绿碗。恢复脚本绑定上次失败的实际抓取点，
检查当前位置与记录一致、确认夹爪张开，先沿竖直方向退出 10 cm，再规划返位。
恢复成功，返位末端误差约 0.092 mm，最大关节误差 0.000081 rad。

新预览 `cb8576a6-e0c5-47f4-85e4-bc74436c6760` 通过。执行
`897fe062-f98e-4018-96f9-413517367436` 在同一个 runner 内完成白碗（round_0001）、
绿碗（round_0003）两次抓放与返位。新增串口间隔后，本轮两次闭合均通过真实反馈确认。

该执行最终仍为 `partial`：确认阶段取物区右下角投影靠近检测 ROI 的 930 像素右边界，
偶发 `source_outside_detection_view`，打断连续确认。已把真正送入 YOLO 的 ROI
右边界扩大至 950（其余边界不变），没有跳过视野检查。

修复后的独立复核 `9fd45b64-b9f8-4a80-bde5-5cec342c86ae` 通过：
`passed=true`、`outcome=no_targets`、两次清空确认、两个盘内占用、无剩余目标，
Agent 读取最终原图和编号图后完成复核。该复核没有重新抓取。
原执行的 `verified_placed_count=1` 和失败状态保留，不能改写成单次完整验收通过。

- [最终照片](../debug_output/continuous_table_20261030/final_scene_white_then_green.jpg)
- [白碗入盘后的照片](../debug_output/continuous_table_20261030/white_placed_scene.jpg)
- [机器可读证据](../debug_output/continuous_table_20261030/white_first_validation.json)
- [最终完整离线入口日志](../debug_output/continuous_table_20261030/white_first_final_suite.log)

最终完整离线入口退出码 0：主测试 1114 通过、7 跳过（在独立 ROS 批次运行），
Agent 26 通过、独立 ROS 7 通过、MoveIt 16 项联调检查通过；三个包构建成功。
