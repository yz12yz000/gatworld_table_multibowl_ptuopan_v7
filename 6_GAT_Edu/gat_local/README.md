# GAT Local

运行在机器人电脑上的OpenCode Agent。由gat-arm-minimal复制后，仅将SSH/SCP通信改为本机复制文件与执行固定脚本，保留单碗与收桌面能力及原来的校验。原gat-arm-minimal项目不修改。

## 启动

```bash
cd /home/rob/table_clean_ws/6_GAT_Edu/gat_local
./start.sh
```

start.sh只启动OpenCode，不启动设备或机械臂。Windows start.ps1保留为客户端兼容入口，机器人本地执行使用Linux。

使用OpenCode已登录账号和当前默认/选择的模型；项目不固定模型、不另接API、不读取.env。如果账号已登录直接使用；需要登录或换模型时，在OpenCode中使用它提供的连接与模型选择界面。本项目不会读取登录令牌，也不会修改全局账号配置。

OpenCode中：

```text
/arm 把碗放到右侧，先预览
/table 收拾桌面上的碗，先运行预览，不要运动
```

默认Agent仍是gat-arm，收桌面明确使用/table。需要看图时，所选模型必须支持图片；本次仅更换通信方式，没有实现修改方法.md中设计的逐轮VLM决策。

## 本机调用方式

- arm坐标仍来自config/robots/arm_place_zones.yaml。
- 单碗预览使用/home/rob/table_clean_ws/run_pipeline_place_test.sh。
- 单碗执行使用/home/rob/table_clean_ws/run_pipeline_place_execute.sh。
- 收桌面使用/home/rob/table_clean_ws/run_clear_table.sh。
- tools/local_runner.py创建唯一.agent_tasks/<UUID>，本机复制本次策略和预览证据，以参数数组运行固定wrapper，等待真实退出，保存日志和原始result.json。
- 生成和校验工具仍为纯Python，不自行运行ROS。实际ROS环境由已有wrapper加载。
- ROS_DOMAIN_ID和DDS配置继承当前终端，必须与设备会话一致，不在Agent中擅自设置。

先打印经过校验的本机命令（默认不会运行）：

```bash
python3 tools/local_runner.py arm --plan generated/arm/task_plan.json
python3 tools/local_runner.py table --plan generated/table/task_policy.json
```

运行preview策略：

```bash
python3 tools/local_runner.py table --plan generated/table/task_policy.json --run
```

真实收桌面必须先得到非模拟在线preview结果，保留策略为generated/table/preview_policy.json，再生成新UUID的execute策略。已有明确授权后：

```bash
python3 tools/local_runner.py table --plan generated/table/task_policy.json \
  --baseline-policy generated/table/preview_policy.json \
  --baseline-result reports/table_preview_result.json --run --confirmed
```

--confirmed只记录用户已经给出的授权，不代替授权。预览/执行预算、身份、模型/配置摘要和motion_approved检查沿用原程序。失败不自动重试，不能把退出0直接解释为物体已经夹牢。

## 结果与调试

本地摘要：reports/arm_last_run.json、reports/table_last_run.json。原始结果：reports/arm_preview_result.json、reports/arm_last_result.json、reports/table_preview_result.json、reports/table_last_result.json。全部过程日志及原始文件保留在机器人工作区.agent_tasks/<UUID>。

```bash
/usr/bin/python3 -m unittest discover -s tests -v
```

测试只校验计划或mock本机子进程，不发送机器人动作。运行前先按机器人工作区docs/startup.md准备相机、夹爪、TF、MoveIt和External Control；已有驱动会话不要重复启动。中断客户端不等于已确认机械臂停止，使用现场停止流程。

examples/和修改方法.md是复制过来的历史记录/未来设计，不是本地部署操作依据；当前操作以本README、AGENTS及.opencode规则为准。
