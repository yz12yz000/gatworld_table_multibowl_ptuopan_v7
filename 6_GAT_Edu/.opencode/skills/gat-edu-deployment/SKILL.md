---
name: gat-edu-deployment
description: Use for every physical ROS2 movement task in this project; enforces generating, syntax-checking, scp uploading, and launching robot_task.py with the fixed SSH command.
---

# GAT-Edu 固定部署流程

## 固定运动约定

- 控制 topic 固定为 `/cmd_vel`。
- 消息类型固定为 `geometry_msgs/msg/Twist`。
- 默认线速度 `0.20 m/s`。
- 默认角速度 `1.0 rad/s`。
- 前进或后退的直线移动统一增加 `2.0 s` 开环补偿，时长为 `duration = abs(distance) / abs(linear_speed) + 2.0`；任务计划必须记录 `compensation_s: 2.0`。
- 距离和角度控制都是**无里程计反馈的开环时间近似**，必须在任务计划和对用户的说明中明确这一点，不能声称精确到达。
- `robot_task.py` 中的每一段运动都不能只发布一次速度后直接 `sleep(duration)`；必须在**规划好的整段持续时间内**按固定频率持续发布速度指令。
- 该要求必须**泛化到所有速度控制任务**：前进、后退、原地旋转、组合动作都一样，不只是“转一圈”。
- 推荐固定发布频率 `10 Hz`；若实现使用其他固定频率，也必须在整个动作持续时间内稳定重复发布对应的 `Twist`。
- 例如某段动作规划为 `duration = 8.28 s`、`linear.x = 0.0`、`angular.z = 1.0`，则必须在整个 `8.28 s` 内持续循环发布该速度，而不是只发一次后等待结束。
- 每个动作开始前、每个动作结束后、异常退出、正常退出和 `SIGINT` 路径都必须发布 zero-Twist 安全停车。
- 动作顺序必须串行执行；不能发布到其他 topic。

## ROS2 运动程序实现要求

- 生成的 ROS2 节点应有统一的“发布单条 Twist”和“安全停车”辅助函数，避免重复逻辑。
- 每个动作执行时，应根据规划得到的 `linear.x`、`angular.z` 和 `duration`，在 `duration` 时间窗内循环发布该 `Twist`。
- 循环内应使用固定周期，例如 `0.1 s`（10 Hz），直到达到动作结束时间。
- 动作开始前应先发布至少一次 zero-Twist，必要时可短暂等待，以提高下游底盘订阅端接收稳定性。
- 动作结束后应至少发布一次 zero-Twist；更稳妥的实现是连续发布多次 zero-Twist 做安全停车。
- `SIGINT`、异常和正常退出路径都必须复用同一个安全停车逻辑。
- 不得为了图省事而用“单次 publish + 长时间 sleep”替代整段循环发布。

## 转圈任务专项约定

- 当用户要求“转一圈”“转一周”“旋转一整圈”时，默认解释为原地旋转 `2π rad`。
- 若未指定角速度，使用默认角速度 `1.0 rad/s`。
- 该类任务的持续时间必须按 `duration = 2π / abs(angular_speed) + 4.0` 计算。
- 其中额外的 `4.0 s` 是固定开环补偿时间，用于减小摩擦、起停延迟等导致的转角不足。
- 例如：当 `angular_speed = 1.0 rad/s` 时，持续时间应约为 `10.28 s`，而不是 `6.28 s`。
- 生成 `task_plan.json` 和向用户汇报动作计划时，应明确写出这个补偿逻辑。

## 非整圈角度转向约定

- 当任务是特定角度转向，例如右转 `45` 度、左转 `90` 度、右转 `30` 度时，持续时间必须按 `duration = abs(angle) / abs(angular_speed) + 1.1` 计算。
- 这类**非整圈**角度转向使用固定 `1.1 s` 开环补偿；不要把它写成 `4.0 s`。
- 例如：右转 `45` 度且 `angular_speed = 1.0 rad/s` 时，持续时间应约为 `π/4 + 1.1 ≈ 1.885 s`。
- 只有“转一圈 / 转一周 / 旋转一整圈”这类完整旋转任务，才允许附加 `4.0 s` 补偿。

对本项目的每个运动任务，严格按以下顺序执行：

1. 生成 `generated/robot_task.py` 与 `generated/task_plan.json`。
2. 执行 `python -m py_compile generated/robot_task.py`，不能在本机运行 ROS2 节点。
3. 实际控制前用 `question` 请求一次明确确认。

```text
scp generated/robot_task.py rob@192.168.0.12:/home/rob/gat_edu/robot_task.py
scp generated/task_plan.json rob@192.168.0.12:/home/rob/gat_edu/task_plan.json
```

4. 确认后先上传本次新文件：

```text
scp generated/robot_task.py rob@192.168.0.12:/home/rob/gat_edu/robot_task.py
scp generated/task_plan.json rob@192.168.0.12:/home/rob/gat_edu/task_plan.json
```

5. 只有两个 `scp` 都成功后，执行并等待以下命令结束：

```text
ssh -tt rob@192.168.0.12 "bash -lic 'cd /home/rob/gat_edu && python3 robot_task.py'"
```

禁止调用 `scripts/deploy_and_run.py`、Paramiko、旧远程文件或本地 ROS2 节点。不要检查 `ros2 --version` 或 `ros2 topic list`，不要自动安装依赖或强制 source ROS 路径。报告 SSH 的真实输出和退出码；失败时停止，不重复启动。
