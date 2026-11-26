```powershell
# Windows 规划电脑；先将更新后的整个最小库复制到此目录
cd D:\Agent\6_GAT_Edu\gat-arm-minimal
.\start.ps1
```

```text
# OpenCode 中确认登录和当前模型；已配置时跳过
/connect
/models

# 上传策略并远程运行真实相机预览；机械臂不运动
/table 收拾桌面上的所有碗，上传到机器人并运行预览，不要运动

# 预览通过后准备新 execute 策略，保留预览策略和结果
/table 按刚才的任务准备真实执行，核对预览证据和配置摘要，等待我的确认

# 仅在 question 展示的任务、UUID、hash、主机和命令均正确后选择确认
确认执行本次收桌面任务
```

```powershell
# 查看执行报告；上传、SSH、原始结果下载和校验由 gat-table 完成
Get-Content reports\table_last_run.json
Get-Content reports\table_last_result.json

# 复核策略与结果；两个阶段使用不同 UUID、不同远端 output 目录
python generated/table/table_task.py --task-policy generated/table/task_policy.json --result reports/table_last_result.json --baseline-policy generated/table/preview_policy.json --baseline-result reports/table_preview_result.json --require-deployment-metadata
```
