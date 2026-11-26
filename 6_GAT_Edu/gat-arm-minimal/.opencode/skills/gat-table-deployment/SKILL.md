---
name: gat-table-deployment
description: Deploy a validated high-level table-cleaning policy to the fixed table_clean_ws runner.
---

# GAT-Table 固定部署规则

远端参数只读 `config/robots/table.yaml`。当前固定目标为 `rob@192.168.0.13:/home/rob/table_clean_ws`，真实入口为 `./run_clear_table.sh`。只生成声明式策略；坐标、TF、抓取候选、槽位、MoveIt、动作和连续确认由 runner 负责。

## 生成与本地校验

先读取 schema 和配置。只支持 `all_bowls`，优先级为 `largest_first` 或 `distance_first`，`regions=[]`。不支持颜色选择。不确定的需求用 `question` 澄清。

生成新 UUID 的 `generated/table/task_policy.json`。不得包含坐标、姿态、shell、ROS topic、用户路径、图片、prompt 或密钥。`model` 记录实际选择的 provider/model；`model.plan_hash` 是去掉自身字段后的 canonical SHA-256，可用本地工具的 `policy_hash()` 计算。更改模式、UUID、预算或其他内容后必须重算 hash。Windows 上使用 Python 以 UTF-8 无 BOM 写 JSON，不用 PowerShell 默认 UTF-16 编码。

```text
python generated/table/table_task.py --task-policy generated/table/task_policy.json --validate --hash --require-deployment-metadata
```

“只生成策略/不连接机器人”只写本地文件；“上传并运行预览”调用远端 plan-only。用户要求真实执行时先做一次实际在线预览，预览通过后才准备 execute 策略。规划电脑不运行 ROS、不安装依赖。

## 在线预览

每次新建唯一任务目录，输出使用其 `output/` 子目录。runner 不覆盖已有输出，禁止把预览和执行写到同一个目录。下列 `<plan_id>` 必须来自已校验策略 UUID，不允许拼接用户原文。

```text
ssh -tt rob@192.168.0.13 "bash -lic 'mkdir -p -- /home/rob/table_clean_ws/.agent_tasks/<plan_id>'"
scp generated/table/task_policy.json rob@192.168.0.13:/home/rob/table_clean_ws/.agent_tasks/<plan_id>/task_policy.json
ssh -tt rob@192.168.0.13 "bash -lic 'cd /home/rob/table_clean_ws && ./run_clear_table.sh --task-policy /home/rob/table_clean_ws/.agent_tasks/<plan_id>/task_policy.json --output-dir /home/rob/table_clean_ws/.agent_tasks/<plan_id>/output'"
scp rob@192.168.0.13:/home/rob/table_clean_ws/.agent_tasks/<plan_id>/output/result.json reports/table_preview_result.json
```

以本地文件复制操作将本次预览策略保存在 `generated/table/preview_policy.json`，再校验预览结果：

```text
python generated/table/table_task.py --task-policy generated/table/preview_policy.json --result reports/table_preview_result.json --require-deployment-metadata
```

必须有 `passed=true`、`outcome=planned`、`mode=plan_only`、`hardware_motion_requested=false`、`selection=clear_table`，且不是 simulated。预览不计完成、不占槽、不切换真实控制器。无目标或预览失败时如实报告，不进入执行。

## 真实执行

保留预览策略和结果。生成新 UUID 的 `mode=execute` 策略，目标、优先级、预算、协议和工作区版本必须与预览相同。用新策略和预览证据在本地核对：

```text
python generated/table/table_task.py --task-policy generated/table/task_policy.json --expected-mode execute --baseline-policy generated/table/preview_policy.json --baseline-result reports/table_preview_result.json --require-deployment-metadata
```

展示新 UUID、策略 hash、任务、远端主机/目录、固定命令、预算、预览版本和摘要，然后通过 `question` 获取一次明确确认。若确认后策略变化，必须重新确认。机器人端需已准备相机、夹爪、TF、MoveIt、External Control，且现场负责人已完成标定验收并设置 `motion_approved=true`。Agent 不得自行修改或绕过运动开关。

确认后只上传这次新策略及其预览证据，使用新 UUID 目录：

```text
ssh -tt rob@192.168.0.13 "bash -lic 'mkdir -p -- /home/rob/table_clean_ws/.agent_tasks/<plan_id>'"
scp generated/table/task_policy.json rob@192.168.0.13:/home/rob/table_clean_ws/.agent_tasks/<plan_id>/task_policy.json
scp generated/table/preview_policy.json rob@192.168.0.13:/home/rob/table_clean_ws/.agent_tasks/<plan_id>/preview_policy.json
scp reports/table_preview_result.json rob@192.168.0.13:/home/rob/table_clean_ws/.agent_tasks/<plan_id>/preview_result.json
ssh -tt rob@192.168.0.13 "bash -lic 'cd /home/rob/table_clean_ws && ./run_clear_table.sh --task-policy /home/rob/table_clean_ws/.agent_tasks/<plan_id>/task_policy.json --output-dir /home/rob/table_clean_ws/.agent_tasks/<plan_id>/output --baseline-policy /home/rob/table_clean_ws/.agent_tasks/<plan_id>/preview_policy.json --baseline-result /home/rob/table_clean_ws/.agent_tasks/<plan_id>/preview_result.json --execute'"
scp rob@192.168.0.13:/home/rob/table_clean_ws/.agent_tasks/<plan_id>/output/result.json reports/table_last_result.json
```

runner 在 ROS、控制器和运动启动之前重新核对预览策略、结果归属、版本、配置和模型摘要；任何漂移都拒绝执行，需重新预览。运行结束后在本地复核：

```text
python generated/table/table_task.py --task-policy generated/table/task_policy.json --result reports/table_last_result.json --baseline-policy generated/table/preview_policy.json --baseline-result reports/table_preview_result.json --require-deployment-metadata
```

## 等待与结果

只启动一次并持续等待同一 SSH 会话结束，短时工具返回不等于任务结束。上传或网络失败不自动重启。保存真实 stdout/stderr、退出码、策略 hash、原始结果和 preflight 到 `reports/table_last_run.json`；原始 runner 结果保持为 `reports/table_last_result.json`，不能用摘要替代。失败结果也须如实保存。

校验通过只表示协议和配置一致，成功还需看 runner 的 `passed/outcome/status/command_attempted` 和视觉确认。`verification_failed` 且 `command_attempted=false` 的有限重规划由 runner 负责；stale scene、满盘、未知目标或感知不确定时停止或重新观察。动作发出后的失败、控制错误、夹持异常、停止失败或确认不确定必须报告 `partial/uncertain`，不得自动重抓。只有源碗消失、目标槽出现相符新占用、旧占用保留并达到连续确认帧数，才报告 `verified_placed`。

不得使用 Paramiko、旧部署脚本、`--x/--y/--z`、`/cmd_vel`、任意 shell/ROS 命令、密码参数或机器人端 GPT API；不能覆盖 `generated/arm/*` 或其他 Agent 报告。
