# 1029 布局实施与验证记录

日期：2026-10-29（Asia/Shanghai）。依据：[implement1029.md](../implement1029.md)。

已完成 `table_clean_ws` 与 `gat_local_new` 的代码修改、离线回归、历史 RGB/YOLO/点云回放、当前 OpenCode/GPT 联调和最终构建。本次没有连接相机或执行实机运动；回放与模拟结果不能作为在线执行的预览基线。

## 当前行为

固定初始位静止观察 → Agent 提交剩余物体的有序 `layout` 和第一件 `selection` → 本地检查所有引用、覆盖情况、物体间距及实际占用 → 通过后只规划或执行第一件 → 原程序返程、连续观察确认 → 根据新观察重新提交布局。

布局冲突时保持同一物理观察，返回具体物体编号、距离和所需间距，递增 `exchange_id` 后等待修正。沿用任务的 `max_replans` 和原有 120 秒决策等待上限；往返不会增加物理观察计数或重启视觉节点。预算耗尽、超时或取消时停止，不自动切回本地抓取。

后续条目只做几何检查，不预先执行、不写入实际占用，也不声称已经通过运动规划。下一轮依据新检测编号、实际落点及已有占用重新产生候选。初始托盘内物体只登记占用，不增加本任务完成数。

## 修改位置

| 位置 | 修改内容 |
|---|---|
| `tools/table_round_protocol.py` 及 Agent 侧同名副本 | v3 请求/答复、完整布局引用检查、首项一致、往返序号、严格字段校验；两份内容完全一致 |
| `tools/place_rounds.py` | 整体布局几何检查，只绑定第一件，沿用全部可用抓取候选；记录拒绝原因、真实占用和未处理原因 |
| `src/yolo_vision/yolo_vision/placement_grid.py` | 增加分散候选采样，保留原首选，Agent 每件最多提供 6 个合法位置；原自动排序和几何计算保留 |
| `tools/table_round_io.py` | 图片标注对应本轮编号，候选附尺寸/位置，发布 `previous_error` 与 `exchange_id` |
| `tools/test_live_place_pipeline.py` | 同一个 runner 内纠错与执行循环；默认位置标为参考，Agent 回答前不记为正式选择 |
| `gat_local_new/tools/table_session.py` | poll/submit 与分轮报告适配，原子复制、重复答复幂等处理，不覆盖旧往返记录 |
| Agent 规则、部署 skill、README、schema、`config/robots/table.yaml` | 整体安排、新观察重排、严格字段示例及候选数量同步 |
| 两侧任务校验器 | runner revision 升至 `table-clean-runner-v3`，任务策略仍为 v1，旧预览基线拒绝用于新版执行 |
| `tools/replay_table_layout.py` | 使用历史图像、YOLO 场景和抓取候选生成新请求，校验 OpenCode 决策，并接入原抓取模块的模拟预览 |
| `tools/test_table_round_v3.py`、`tools/test_table_layout.py`、离线测试入口 | 协议、同轮重答、跨轮编号、放偏确认、重复提交、旧入口等验收 |

原单物体抓放、无 Agent 自动收桌面、示教初始位、blue 释放姿态、运动参数和现场视觉阈值保持原流程。本次未修改账号、模型配置、`6_GAT_Edu` 历史副本或底层抓放算法。

## 协议与记录

请求格式为 `table-round-v3`；select 答复只有以下字段：

```json
{
  "schema_version": 3,
  "plan_id": "当前请求值",
  "task_id": "当前请求值",
  "observation_id": "当前请求值",
  "scene_revision": "当前请求值",
  "exchange_id": 1,
  "action": "select",
  "layout": [
    {"object_id": 0, "slot_id": "物体0本轮候选"},
    {"object_id": 1, "slot_id": "物体1本轮候选"}
  ],
  "selection": {"object_id": 0, "slot_id": "物体0本轮候选"},
  "reason": "分开放置，为后一只碗留出空间"
}
```

`layout` 必须完整覆盖本轮 `choices` 中所有可处理目标，无重复；没有候选的目标由本地 `unhandled` 说明。没有可行候选组合时可以 stop，不能据此断言托盘物理容量绝对不足。非 select 动作不带 layout/selection。

原图与场景来自同一观察。每次往返保存在 `round_NNNN/exchange_NNNN/`，包含 request、decision 和 layout_result；提交文件为 `round_NNNN_exchange_NNNN.json`。同一答复重传只返回幂等确认，不能重复触发执行；旧序号无法作为新请求答复。旧布局保存在现有任务报告中，仅供下一轮参考。

## 验证结果

| 检查 | 结果与证据 |
|---|---|
| 最终主工作区回归 | **1088 passed**；7 项隔离 ROS 检查默认跳过，见 [日志](../debug_output/implement1029_validation/final_regression.log) |
| `gat_local_new` 回归 | **26 passed**，见 [日志](../debug_output/implement1029_validation/final_gat_tests.log) |
| 独立隔离 ROS 检查 | 上述 7 项均通过；观察传输、启动契约、信号清理也通过，见 [完整离线日志](../debug_output/implement1029_validation/build_and_offline.log) |
| 隔离 MoveIt | **16 项通过**，含完整七段规划、固定关节返程、候选回退及碰撞拒绝；仅合成反馈/执行接口 |
| 最终 colcon 构建 | `yolo_vision`、`rim_locator`、`grasp_executor` 三包成功，见 [最终构建日志](../debug_output/implement1029_validation/final_build.log) |
| 历史 RGB 重新运行当前 YOLO | 放置前、绿色碗入盘后均检测到 2 bowl / 1 tray，见 [结果](../debug_output/implement1029_validation/yolo_historical_replay/results.json) |
| 历史点云重新定位 | 两份点云共 4 个物体全部生成合法径向抓取候选，见 [点云结果](../debug_output/implement1029_validation/pointcloud_replay/result.json) |
| 历史场景检查 | 14 个场景中 8 个可处理场景均存在候选组合；6 个定位/可视范围不满足的历史场景继续拒绝，未降低阈值，见 [逐场景结果](../debug_output/implement1029_validation/recorded_scenes.json) |

OpenCode 使用当前账户的 `openai/gpt-6-sol-fast`，未指定或切换模型。每次实际完成两次图片 read，原始事件已保存：

1. **两只碗整体安排**：识别绿色大碗和浅色小碗，给两件分配分离位置，只绑定绿色碗的 8 个抓取候选。见 [决策](../debug_output/implement1029_validation/gpt_replay_two_bowls/agent_decision.json) 和 [预览回放结果](../debug_output/implement1029_validation/gpt_replay_two_bowls/replay_result.json)。
2. **同观察纠错**：测试程序人为注入两个位置过近的布局；本地拒绝后，GPT 读取 `previous_error`，在 `exchange_id=2` 提交合法修正版。见 [注入记录](../debug_output/implement1029_validation/gpt_conflict_correction/injected_conflict.json) 和 [修正决策](../debug_output/implement1029_validation/gpt_conflict_correction/agent_decision.json)。
3. **实际落点后的重排**：读取历史中绿碗已经在托盘内的新图，只选择当前编号 1 的浅色碗，并按实际占用选择新的合法位置，保留其 5 个抓取候选。见 [决策](../debug_output/implement1029_validation/gpt_replay_after_green/agent_decision.json) 和 [预览回放结果](../debug_output/implement1029_validation/gpt_replay_after_green/replay_result.json)。

三次 GPT 回放均通过当前布局检查和原抓取状态机预览；运动与夹爪指令数均为 0。实际 MoveIt 能力由独立隔离联调验证，这些模拟预览不冒充实机在线预览。

## 调试处理

- GPT 首次答复多带 `round_protocol_version`，严格校验正确拒绝。已补充 Agent 的精确字段清单与示例，由 GPT 重新答复后通过；没有放宽校验。
- 当前工具环境的 Snap 包装启动报 DBus scope 错误，使用已安装的 `/snap/opencode/current/bin/opencode` 完成联调。长 CLI 请求的会话创建失败后，采用短指令加实际 read 文件/图片完成，无需修改账户或全局配置。
- 一次手工回归未继承项目入口的 `PYTHONNOUSERSITE=1`，用户目录 NumPy 与 ROS cv_bridge ABI 冲突。使用项目既有隔离环境重跑后全通过；正式入口本来就有该设置，未更改全局依赖。

## 使用与复现

正常使用仍从 `gat_local_new/start.sh` 启动 OpenCode，使用 `/table`，会话工具自动启用 v3。无 Agent 的 `./run_clear_table.sh` 与原单碗脚本保留原行为。

完整离线构建和验证：

```bash
cd /home/rob/table_clean_ws
./run_pipeline_place_offline_test.sh
```

无相机的历史布局回放：

```bash
/usr/bin/python3 tools/replay_table_layout.py \
  --source-round <含scene.json、result.json、camera_rgb.jpg的历史round目录> \
  --output-dir <新的回放目录>
# OpenCode read该目录的请求、场景及两张图片，生成decision.json后：
/usr/bin/python3 tools/replay_table_layout.py \
  --output-dir <回放目录> --decision <decision.json>
```

全部摘要、源码 hash 与图片读取证据索引见 [summary.json](../debug_output/implement1029_validation/summary.json)，修改前相关文件保存在同目录 `before/`。恢复硬件后仍需取得当前版本的新在线 preview；真实抓牢、实际落座及现场精度没有在本次无设备测试中验证。
