---
name: gat-table-deployment
description: 本机复制已校验收桌面策略，调用固定table_clean_ws入口并记录结果。
---

# 本机收桌面执行

只读取config/robots/table.yaml。本机固定工作区/home/rob/table_clean_ws，wrapper为run_clear_table.sh；不使用SSH/SCP，不增加模型API。模型与登录交给OpenCode当前选择。

## 生成与预览

原schema v1及all_bowls目标保持。只生成语义策略、预算、新UUID、协议/工作区版本和canonical plan_hash，不含坐标、轨迹或shell。实际provider/model记录真实选择，不编造。

```bash
python3 generated/table/table_task.py --task-policy generated/table/task_policy.json --validate --hash --require-deployment-metadata
python3 tools/local_runner.py table --plan generated/table/task_policy.json
python3 tools/local_runner.py table --plan generated/table/task_policy.json --run
```

第一条校验，第二条只展示命令，第三条运行策略对应模式。preview不运动。执行后保留本次策略副本为generated/table/preview_policy.json，原始结果已由工具保存到reports/table_preview_result.json。

## 真实执行

预览必须为在线非模拟passed=true、outcome=planned。生成新的execute UUID，目标、预算与预览保持匹配。先校验与展示：

```bash
python3 tools/local_runner.py table --plan generated/table/task_policy.json --baseline-policy generated/table/preview_policy.json --baseline-result reports/table_preview_result.json
```

用户已明确授权则沿用，否则用question请求本次执行授权。然后：

```bash
python3 tools/local_runner.py table --plan generated/table/task_policy.json --baseline-policy generated/table/preview_policy.json --baseline-result reports/table_preview_result.json --run --confirmed
```

local_runner在本机创建唯一.agent_tasks/<UUID>，复制本次策略和基线，保留output目录，使用参数数组调用wrapper。机器人runner仍在ROS/控制器初始化前再次核对模型与配置摘要、motion_approved。Agent不得通过更改参数绕过检查。

等待同一本机进程退出；短时工具返回不等于执行完成。输出实时显示并写process.log，真实退出码和原始结果进入reports。原始preview/execute结果分别为reports/table_preview_result.json和reports/table_last_result.json，摘要为reports/table_last_run.json。

```bash
python3 generated/table/table_task.py --task-policy generated/table/task_policy.json --result reports/table_last_result.json --baseline-policy generated/table/preview_policy.json --baseline-result reports/table_preview_result.json --require-deployment-metadata
```

失败不自动重试。动作后不确定失败或控制问题停止并报告partial/uncertain；只有源目标消失、托盘新增匹配占用、旧占用保留且连续确认通过，才报告verified_placed。实际结果无文件或摘要校验失败不能声称成功。

任务报告和生成物与arm分开。不调用Paramiko、远程脚本、任意ROS命令，不复制账号令牌，不改变用户OpenCode全局设置。
