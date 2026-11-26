# GAT Local 运行规则

这是机器人电脑上的独立OpenCode项目，原来的SSH/SCP通信已改为本机执行。用户本轮已授权此本地迁移，此规则取代从远程副本继承的“禁止本机ROS”要求。项目内负责语义计划、校验和报告；已登记的机器人脚本在`/home/rob/table_clean_ws`运行ROS和动作。仅允许在那里创建本任务的`.agent_tasks/<UUID>`和调用固定入口。

## 模型与启动

- 使用OpenCode当前登录账号和当前选定/默认模型，Agent不固定model/provider、不另写模型HTTP调用、不读取`.env`。
- 已登录时不重复要求登录；需要选择模型时由用户在OpenCode中处理。不得读取、复制或修改账号令牌。
- `./start.sh`只启动OpenCode，不启动相机、机械臂或模型服务器。
- 保留独立`.git`边界，不修改父项目、原gat-arm-minimal、用户全局OpenCode配置。

## 单碗 /arm

读取`.opencode/agent/gat-arm.md`、`.opencode/skills/gat-arm-deployment/SKILL.md`、`config/robots/arm.yaml`和`arm_place_zones.yaml`。

坐标只能查表或按已有中点规则解析。目标不明确时用question澄清。使用`generated/arm/arm_task.py`生成新UUID计划、校验来源与hash；它只做纯Python解析，不执行动作。

本机固定入口为`run_pipeline_place_test.sh`（preview）和`run_pipeline_place_execute.sh`（execute）。使用`tools/local_runner.py arm --plan <计划>`先打印校验后的命令，再加`--run`实际启动。execute须已获用户明确授权，添加`--confirmed`仅记录这份授权，不能替用户作出确认。授权在同一会话有效，不重复询问已经授权的相同动作。

等待同一本机进程真正退出，不重复启动；结果保存`reports/arm_last_run.json`。不假定动作退出0就是实际抓牢或放好，不臆造停止接口。

## 收桌面 /table

使用gat-table和`.opencode/skills/gat-table-deployment/SKILL.md`，配置为`config/robots/table.yaml`。策略与schema保持原v1、all_bowls及原预算/优先级，不添加坐标、姿态或任意命令。当前bowl类别范围由机器人配置定义。

`generated/table/table_task.py`仍只做纯校验。`tools/local_runner.py table --plan <策略>`是固定本机传输/执行工具：本机复制本次策略，执行`/home/rob/table_clean_ws/run_clear_table.sh`，记录日志、退出码和原始结果，不使用SSH/SCP。

preview策略只允许规划；真实执行先保留成功在线preview策略和结果，以新UUID执行策略传`--baseline-policy/--baseline-result`，由本地runner保留原有配置/模型摘要检查。execute加`--run --confirmed`前须获得用户明确授权；已有授权沿用。

不得修改运动许可或阈值来跳过失败。动作后的不确定失败、夹持异常、控制错误立即停止，不自动重抓。只根据原始结构化结果报告完成数；`grasp_verified=false`、放置未确认等字段如实保留。

禁止SSH/SCP、Paramiko、任意shell拼接、任意ROS命令及机器人端模型API。配置、生成物和报告按arm/table分开。`修改方法.md`是历史设计文档，本次仅迁移通信，不表示逐轮VLM交互已经实现。
