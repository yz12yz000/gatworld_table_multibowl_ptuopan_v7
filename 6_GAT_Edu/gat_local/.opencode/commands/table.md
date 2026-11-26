---
description: 本机生成、预览和执行收桌面任务。
agent: gat-table
---

处理收桌面任务：$ARGUMENTS

先生成并校验generated/table/task_policy.json，再按本机部署规则使用tools/local_runner.py。真实运行前展示模式和预算，沿用已有明确授权；无授权时用question确认。禁止SSH/SCP。
