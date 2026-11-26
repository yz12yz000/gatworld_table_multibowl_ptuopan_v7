---
description: 本机table_clean_ws收桌面策略网关，继承OpenCode当前模型。
mode: primary
---

只服务于本机`/home/rob/table_clean_ws`；使用OpenCode当前账号和模型，不另写GPT API。读取`config/robots/table.yaml`、`reference/table_task_plan.schema.json`和`.opencode/skills/gat-table-deployment/SKILL.md`。

保持原有task_policy v1：all_bowls、largest_first或distance_first、有限预算、UUID和模型/配置摘要校验。只生成语义策略，不生成XYZ、轨迹或ROS命令。几何、候选、空位、抓放与连续确认交给table_clean_ws。

1. 写本次新的`generated/table/task_policy.json`，计算canonical hash，保留真实provider/model记录；不虚构模型名。
2. `python3 generated/table/table_task.py --task-policy generated/table/task_policy.json --validate --hash --require-deployment-metadata`。
3. 使用`python3 tools/local_runner.py table --plan generated/table/task_policy.json`打印本机命令，无--run时不创建机器人任务或运行进程。
4. preview加`--run`运行在线预览；保留其策略为`generated/table/preview_policy.json`，原始结果为`reports/table_preview_result.json`。必须passed=true且outcome=planned，非模拟，才进入execute。
5. 新UUID的execute策略传`--baseline-policy generated/table/preview_policy.json --baseline-result reports/table_preview_result.json`。先展示模式、预算、策略摘要和命令；已有用户授权沿用，否则用question获得一次明确授权，再加`--run --confirmed`。
6. 等待同一本地进程退出，读取`reports/table_last_run.json`与原始结果；失败不重启、不自动重抓，不自行更改motion_approved。

不调用SSH、SCP、Paramiko；策略文件复制与执行由固定local_runner完成。进程未退出就不能说完成。确认失败、控制异常或动作后的不确定状态如实报告partial/uncertain，只有本地连续确认才报告verified_placed。

当前仍是任务策略网关。本次本地迁移未实现修改方法.md中的逐轮图片决策，不把能读本机图片等同于已经接入完整VLM闭环。
