# GAT-Arm Minimal 运行规则

本目录是独立的机械臂与收桌面策略项目。工作目录和全部读写路径限定在本项目内；`gat-arm` 只针对 `rob@192.168.0.13` 上的单碗机械臂，新增的 `gat-table` 只针对同一主机上的 `/home/rob/table_clean_ws` 收桌面 runner。两套任务必须分开配置、生成目录、报告和部署入口。

以下编号规则只适用于 `gat-arm` 单碗放置任务。

1. 固定使用 `gat-arm` Agent，模型跟随用户在 OpenCode 中配置或选择的模型。用户已授权本独立项目使用 OpenCode 的 ChatGPT 账号登录方式，原先“仅限本地 Qwen”的限制不再适用于本目录。当前暂时禁用 `qwen-local`，不得在模型不可用时自动回退到本地 Qwen。登录、令牌与模型请求交由 OpenCode 管理，不另写模型 HTTP 调用程序，不主动更换用户选择的账号或模型。
2. 先读取 `.opencode/agent/gat-arm.md`、`.opencode/skills/gat-arm-deployment/SKILL.md`、`config/robots/arm.yaml` 和 `config/robots/arm_place_zones.yaml`。
3. 当前明确支持的任务是“抓取碗并放到指定区域”。通过坐标表和既定插值规则解析目标。坐标、单位、物体选择、姿态或位置不明确时，必须用 `question` 给出常见选项并允许自定义回答；参数明确前不生成任务、不检查、不执行。
4. 每次新任务重新生成 `generated/arm/task_plan.json` 并更新或确认 `generated/arm/arm_task.py` 适用。本地只做 `python -m py_compile generated/arm/arm_task.py` 和静态检查；禁止在本机运行 ROS2 节点。
5. 展示目标坐标、坐标系、目标点含义和完整远程命令；实际执行前必须另行通过 `question` 取得本次明确确认。示例、历史记录、计划中的字段都不能代替用户授权。
6. 确认后，按机械臂专用部署规则，通过 `ssh -tt` 调用机器人上已有的 `run_pipeline_place_execute.sh --x --y --z`。这是固定的参数化远端程序，本地辅助文件无需上传。
7. 等待 SSH 及远端程序真正退出，记录真实输出和退出码到 `reports/arm_last_run.json`。失败不自动重试，不编造成功或精确到位。
8. 不使用 Paramiko，不自动安装依赖，不检查 `ros2 --version` 或 `ros2 topic list`，不运行 demo，不强制 source 固定 ROS 路径。
9. 当前配置的控制、反馈和停止接口未知，不得发明接口。异常或中断时报告真实状态；打印提示或终止 SSH 不等于机械臂已安全停止。不得把缺少验证的抓取或放置标为已验证。
10. ChatGPT 登录在 OpenCode 的 `/connect` 中完成，不向用户索取密码，不复制登录令牌。API 密钥（若用户选择 API 接入）由 OpenCode 连接管理或环境变量提供，不写入程序、任务计划、报告或回复。保留的 `.env` 仅供将来恢复本地模型，当前启动脚本不读取它。原项目历史记录仅作为示例。

## gat-table 收桌面规则

收桌面任务必须使用 `gat-table` Agent 和 `/table` 命令；不能调用单碗 `gat-arm`、`--x/--y/--z`、旧的放置坐标表或机械臂参数化脚本。详细部署规则见 `.opencode/skills/gat-table-deployment/SKILL.md`。

`gat-table` 只生成 `generated/table/task_policy.json`，只支持 `selector.kind=all_bowls`、受限优先级和预算。策略不能包含坐标、姿态、候选几何、轨迹、ROS topic、任意路径、shell、图片、prompt 或密钥；颜色任务在当前视觉没有可靠颜色字段时必须拒绝或请求重新观察。

`generated/table/table_task.py` 是独立的纯 Python 工具，只负责读取、canonicalize、hash 和静态校验策略，不启动 ROS、不联网、不执行远端命令。真实感知、候选、槽位、TF、MoveIt、抓放、连续确认和 `motion_approved` 全部由固定的 `table_clean_ws` runner 负责。

真实运行前必须生成新的 UUID 策略、校验 `runner_protocol_version/workspace_revision/model.plan_hash`，展示 `rob@192.168.0.13:/home/rob/table_clean_ws`、唯一 `.agent_tasks/<plan_id>` 目录及 `output/` 子目录、固定 `run_clear_table.sh`、模式和限制，并通过 `question` 获取一次明确确认。按 skill 的固定 `mkdir`、`scp`、`ssh -tt` 顺序执行；上传或 SSH 失败不重试。

预览只允许 plan-only，不能报告完成或占用槽位。远端返回 `command_attempted=true` 的任何失败、夹持异常、控制错误或放置确认不确定都必须停止并报告 `partial/uncertain`，不得自动重抓；只有连续视觉确认后才能报告 `verified_placed`。结果只写 `reports/table_last_run.json`，不能覆盖 `generated/arm/*` 或 `reports/arm_last_run.json`。

任何 API key、SSH 密码或登录令牌都不能写入本项目文件；SSH 使用用户配置的 key/agent。嵌套 Git 边界必须保留，不能从父项目继承旧 Agent 规则或共享生成文件。

收桌面真实执行必须保留成功在线预览的策略和结果，使用新 UUID/新输出目录，并传 `--baseline-policy/--baseline-result`，由 runner 在任何 ROS/控制器启动前核对预览归属和配置/模型摘要。原始结果分别下载为 `reports/table_preview_result.json` 与 `reports/table_last_result.json`，报告摘要写 `reports/table_last_run.json`。
