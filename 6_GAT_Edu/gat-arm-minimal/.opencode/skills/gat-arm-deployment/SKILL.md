---
name: gat-arm-deployment
description: 专用机械臂的碗放置位置解析、任务准备、确认与 SSH 执行规则。
---

# GAT-Arm 部署规则

本规则只适用于 `config/robots/arm.yaml` 登记的 `rob@192.168.0.13`。固定入口：

```text
/home/rob/table_clean_ws/run_pipeline_place_execute.sh
```

## 放置位置解析

每次先读取 `config/robots/arm_place_zones.yaml`。它是坐标的唯一来源，不在本规则中重复维护数值。坐标系为 `base`，目标类型为 `release_position_base_tool0`，即base/tool0 最终释放点。

1. 使用 `zones` 的名称与 `aliases` 做明确匹配：左上、左下、中间、右上、右下和蓝色区域。
2. `derived_midpoints` 定义左侧、右侧、上侧、下侧，分别按其 `from` 中两个端点逐坐标取平均值 `(A+B)/2`。
3. 用户明确给出两个已知端点、起点终点顺序及比例时，按 `P(t)=(1-t)A+tB` 计算；范围为 `0 <= t <= 1`。数值必须有限，不接受 NaN、Infinity 或超出范围的比例。
4. “靠左一点”等词语不能擅自转成比例。没有唯一匹配、比例或方向不明确时，用 `question` 提问，在参数明确前不生成任务。
5. 当前 YAML 没有 `relative_direction_rule`。对“蓝色区域右侧 25 cm”等相对位移，说明缺少已确认的相对坐标规则，先提问，不沿用历史示例或推断新方向。
6. 命令坐标保留 YAML 指定的六位小数。先以未舍入数值完成计算，最后格式化；不得把命令释放点解释成已经验证的碗落点。

调整参考点、增加名称或别名时，只修改本项目的坐标 YAML；后续任务重新读取并生成计划。未知机械臂接口、其他物体或额外姿态需求先提问。

## 任务产物与严格协议

每次任务更新 `generated/arm/task_plan.json`。Agent 只提交语义目标，不能自行填写坐标；`arm_task.py` 从当前坐标表解析并写入派生坐标。计划使用 `arm-runner-v1` 协议，必须包括：

- `raw_user_request`、任务类型和机械臂标识。
- 配置来源、位置解析方法、插值端点与比例（适用时）。
- `coordinate_frame`、`target_kind`、目标 `x/y/z`。
- 物体选择假设，特别是当前接口不能按任意描述选择多个碗中的一个。
- `safety.require_user_confirmation_before_live_run: true`。
- `execution_status: awaiting_confirmation`。
- 参数化脚本、参数列表和完整 SSH 命令。

此外必须包括新的 UUID、`target` 语义对象、`source` 文件 hash、`preflight`、`model.plan_hash`、`mode` 和 `limits`。`model.plan_hash` 是去掉自身 hash 后完整计划的 canonical SHA-256；坐标表或机械臂配置变化后，旧计划自动失效。不要把任意坐标、shell、ROS topic 或用户原文拼进计划。

使用以下纯 Python 命令创建和校验计划；输出文件必须是新文件，不能覆盖旧执行证据：

```text
python generated/arm/arm_task.py --create --target 右侧 --output generated/arm/task_plan.json --provider openai --model <selected-model>
python generated/arm/arm_task.py --plan generated/arm/task_plan.json --validate --hash
```

`generated/arm/arm_task.py` 只解析本地坐标表、校验来源和打印命令，异常和信号路径只报告本地状态。生成后用 `python -m py_compile generated/arm/*.py` 检查语法，并静态核对 JSON、坐标和 hash。本地不运行 ROS2，不自动安装依赖，不发明真实停止接口。

## 确认与执行

展示当前语义目标、由本地坐标表解析出的坐标和完整命令，然后通过 `question` 取得一次明确确认。示例中的命令或历史确认不授予执行权限。若计划发生变化，原确认不再适用于新计划。创建真实执行计划时添加 `--mode execute`，重新计算新 UUID/hash，然后展示并确认；执行前用 `--validate --hash --expected-mode execute` 校验。`mode=preview` 不得启动真实动作。

```text
ssh -tt rob@192.168.0.13 "bash -lic 'bash /home/rob/table_clean_ws/run_pipeline_place_execute.sh --x <x> --y <y> --z <z>'"
```

只将验证过的有限数字格式化到固定参数，不把用户原始文本拼接进 shell。调用的是机器人已有的固定参数化脚本，本地辅助文件无需上传。使用用户配置好的 SSH 登录，不在文件中保存 SSH 密码，不使用 Paramiko。

确认后只启动一次。使用可持续等待的执行会话，给远端任务至少 24 小时的总体等待窗口；短时间工具返回不等于任务退出，需继续等待同一会话，不重新发起任务。不设置会强行中断正常运动的短超时。任意真实 SSH 或脚本失败都停止后续操作、报告真实输出，不自动重试。

不要运行 `ros2 --version`、`ros2 topic list`、demo 或强制 source 固定路径。登录 shell 的机器人环境由用户预先准备。

## 结果记录与 preflight

远端真正结束后写入 `reports/arm_last_run.json`：本次任务及坐标、实际 SSH 命令、用户确认情况、完整远端输出、实际退出码、以及远端实际提供的结果字段。收到结果后使用：

```text
python generated/arm/arm_task.py --plan generated/arm/task_plan.json --validate --result reports/arm_last_run.json
```

如果先有 preview 结果，执行结果还要增加 `--baseline-result <preview-result.json>`，核对本次命令一致。单碗脚本当前不接收 arm 策略和远端 preflight，不能声称已验证远端配置/模型版本；需要完整远端 preflight 和连续放置确认时使用 `/table`。校验通过只表示结果属于本计划和当前 preflight，不表示机械臂完成了物理动作。

程序退出 0 只说明流程完成。只有真实反馈证明抓取或放置，才标为已验证；如果反馈缺失则记为未知，远端返回 false 时如实保留。中断或通信异常时不能宣称机械臂已停止，当前项目尚未定义真实停止接口。

`examples/previous_arm_run.json` 是原项目的历史样本，不能改写成当前执行结果，也不能用作新的执行确认。
