# GAT-Edu 项目持久化运行规则

本项目包含互相隔离的 `gat-edu`（移动小车）、`gat-mm`（移动操作机器人）、`gat-arm`（单碗机械臂）和 `gat-table`（收桌面策略网关）。它们不得混用配置、接口、生成文件或报告。

`gat-edu` 与 `gat-mm` 继续使用项目配置的本地 `qwen-local/Qwen3-VL-32B-Instruct` 规则；`gat-arm` 保留单碗契约。`gat-table` 由规划电脑上用户选择的 GPT/OpenCode provider 工作，但只生成声明式策略，机器人端不调用模型。顶层配置不能提供会覆盖各 Agent 的默认 cloud model。

## gat-edu / gat-mm 既有规则

以下规则只适用于移动机器人 Agent，不适用于 `gat-table` 或 `gat-arm`。

1. 生成 `generated/robot_task.py` 和 `generated/task_plan.json`。
2. 执行 `python -m py_compile generated/robot_task.py`；禁止在本机运行 ROS2 节点。
3. 实际控制前必须通过 question 获得一次明确确认。
4. 确认后，先上传本次新生成的文件，不得运行机器人端旧文件：
   - `scp generated/robot_task.py rob@192.168.0.12:/home/rob/gat_edu/robot_task.py`
   - `scp generated/task_plan.json rob@192.168.0.12:/home/rob/gat_edu/task_plan.json`
5. 上传成功后，必须用下列命令在机器人端启动：
   - `ssh -tt rob@192.168.0.12 "bash -lic 'cd /home/rob/gat_edu && python3 robot_task.py'"`
6. 必须等待 SSH 命令结束，报告真实输出和退出码。不要调用 `scripts/deploy_and_run.py`，不要使用 Paramiko，不要只执行 SSH 而跳过 scp。
7. 不检查 `ros2 --version`、`ros2 topic list`，不运行 demo 节点，不自动安装依赖，不强制 source `/opt/ros/humble/setup.bash`；登录 shell 已由用户验证可加载 ROS2 环境。

## 运动参数不明确时的提问

- 如果运动任务中的方向、角度、距离或单位不明确，不要猜测，也不要只用普通聊天文字追问；必须调用 `question` 工具展示交互式选择窗口，并提供合理的常见选项以及允许用户自行输入的选项（利用 question 工具自带的自定义回答入口）。
- 例如用户说“右转，然后前进一米”但未说明转角，应通过 `question` 询问转角，选项可包含 45°、90°、180°，并允许自定义输入。
- 在关键信息明确前，不生成动作程序、不进行语法检查，也不部署或运行机器人。
- 仅在动作参数足以规划后才继续标准生成、检查和确认流程；实际启动仍需另行通过 `question` 获得明确运行确认。

固定接口：`/cmd_vel`，`geometry_msgs/msg/Twist`；默认线速度 `0.20 m/s`，默认角速度 `1.0 rad/s`。前进或后退这类直线移动额外增加 `2.0 s` 开环补偿时间，即 `duration = abs(distance) / abs(linear_speed) + 2.0 s`，并在任务计划中记录该补偿；对于“转一圈/一周”任务，额外增加约 `4.0 s` 开环补偿时间，以降低摩擦等因素造成转角不足的影响；对于“转 45 度 / 90 度 / 任意非整圈角度”这类原地转向任务，额外增加 `1.1 s` 开环补偿时间，即 `duration = abs(angle) / abs(angular_speed) + 1.1 s`；距离和角度控制是无里程计反馈的开环时间近似。程序必须在每个动作前后、异常、退出和 SIGINT 路径发布 zero-Twist。

如果本文件与旧的部署脚本、旧 session 记录或旧提示冲突，以本文件为准。

## 收桌面配置边界

收桌面只使用 `gat-table`、`.opencode/skills/gat-table-deployment/SKILL.md`、`config/robots/table.yaml`、`reference/table_task_plan.schema.json` 和 `generated/table/*`。真实感知、候选、槽位、TF、MoveIt、抓放和连续确认全部由远端 `/home/rob/table_clean_ws` 的 `run_clear_table.sh` 负责。

`task_policy.json` 只能描述 `all_bowls`、优先级和预算。禁止加入坐标、姿态、ROS topic、轨迹、命令、任意路径或用户 shell。`generated/table/table_task.py` 只能读取、canonicalize、hash 和静态校验策略或 runner `result.json` 的 preflight 封套，不启动 ROS、不联网、不执行策略。

预览不会代表完成或启动真实控制器。真实运动前必须展示 `rob@192.168.0.13:/home/rob/table_clean_ws`、本次 plan UUID、固定 wrapper、`--execute`、预算和远端 preflight 摘要，并通过 `question` 获取一次明确确认；只上传本次新策略到唯一 `.agent_tasks/<plan_id>` 目录及 `output/` 子目录。远端结果中 `command_attempted=true` 的失败一律停止并报告 `partial/uncertain`，不得自动重抓。

## 机械臂配置边界

机械臂固定访问配置位于 `config/robots/arm.yaml`，坐标表位于 `config/robots/arm_place_zones.yaml`，专用 agent 为 `.opencode/agent/gat-arm.md`，专用部署规则为 `.opencode/skills/gat-arm-deployment/SKILL.md`。机械臂参数化放置程序为 `/home/rob/robot_grasp_0929demo/run_pipeline_place_execute.sh`，通过 `rob@192.168.0.13` 访问。机械臂不使用移动机器人的 `/cmd_vel`、收桌面 runner 或 `192.168.0.12` 部署流程；真实执行前必须单独取得用户明确确认。

任何 API key、SSH 密码或登录令牌都不能写入配置、`.env.example`、任务计划、报告或生成文件。SSH 统一使用已配置的 key/agent。`scripts/deploy_and_run.py` 是历史 Paramiko 部署脚本，禁止用于任何新任务；新 Agent 只允许按各自 skill 的固定 `scp` + `ssh -tt` 流程工作。

收桌面真实执行必须保留成功在线预览的策略和结果，使用新 UUID/新输出目录，并传 `--baseline-policy/--baseline-result`，由 runner 在任何 ROS/控制器启动前核对预览归属和配置/模型摘要。原始结果分别下载为 `reports/table_preview_result.json` 与 `reports/table_last_result.json`，报告摘要写 `reports/table_last_run.json`。
