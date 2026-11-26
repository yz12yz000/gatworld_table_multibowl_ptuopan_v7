# ROS2 小车运动代码生成规则

本目录用于沉淀已经验证成功的 ROS2 小车运动任务实现模式，供后续 agent 生成 `generated/robot_task.py` 时优先参考。

## 固定接口

- 控制 topic：`/cmd_vel`
- 消息类型：`geometry_msgs/msg/Twist`
- ROS2 Python：`rclpy`

## 必须遵守的生成规则

1. 所有动作必须串行执行。
2. 所有速度控制都必须在**整个动作持续时间内按固定频率持续发布**，推荐 `10 Hz`。
3. **严禁**使用“只 publish 一次速度指令，然后 `sleep(duration)` 等待动作结束”的模式。
4. 每个动作开始前必须先发布 zero-Twist。
5. 每个动作结束后必须至少发布一次 zero-Twist，推荐连续发布多次作为安全停车。
6. 程序在正常退出、异常退出、`SIGINT`、`SIGTERM` 路径都必须执行统一的安全停车逻辑。
7. 生成程序只能向 `/cmd_vel` 发布 `geometry_msgs/msg/Twist`，不能发布到其他 topic。
8. 不得使用 `os.system`、`eval` 或任何用户输入拼接 shell 命令。

## 正确动作执行模式

核心模式必须是：

```python
end_time = time.monotonic() + duration
while rclpy.ok() and time.monotonic() < end_time:
    publish_twist(linear_x, angular_z)
    rclpy.spin_once(self, timeout_sec=0.0)
    time.sleep(self.publish_period)
```

而不是：

```python
publish_twist(linear_x, angular_z)
time.sleep(duration)
```

## 动作规划规则

### 1. 原地转一圈

- 默认角速度：`1.0 rad/s`
- 角度：`2π rad`
- 时长：`2π / abs(angular_speed) + 4.0`
- 其中 `4.0 s` 是固定开环补偿时间

### 2. 直线前进 / 后退

- 默认线速度：`0.20 m/s`
- 直线移动开环补偿：`2.0 s`
- 时长：`abs(distance) / abs(linear_speed) + 2.0`
- 任务计划必须记录 `compensation_s: 2.0`
- 前进：`linear.x > 0`
- 后退：`linear.x < 0`

### 3. 特定角度原地转向

- 默认角速度：`1.0 rad/s`
- 恰好转 `180°`（`π rad`）时，开环补偿为 `2.0 s`。
- 其他非整圈角度（例如 `45°`、`90°`）开环补偿为 `1.1 s`。
- 时长：`abs(angle) / abs(angular_speed) + compensation`
- 完整一圈仍使用上一规则的 `2π / abs(angular_speed) + 4.0 s`，不适用 180° 规则。
- 任务计划必须记录补偿秒数及开环控制精度限制。

## 精度说明

这些任务都是**基于时间的开环控制**，没有里程计或闭环反馈。程序执行结束只代表动作流程结束，不代表实际位移或转角精确达到目标值。

## 推荐参考文件

- `reference/robot_task_template.py`
- `reference/success_case_turn_circle.json`
- `reference/success_case_turn_forward_back.json`
