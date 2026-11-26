# GAT-Edu

GAT-Edu is an OpenCode primary agent for converting Chinese motion tasks into ROS2 programs for one fixed robot. It uses an OpenAI-compatible local Qwen3-VL server and controls the robot through `geometry_msgs/msg/Twist` on `/cmd_vel`.

## Setup

1. Copy `.env.example` to `.env` and set the local Qwen server variables. The project registers `qwen-local/Qwen3-VL-32B-Instruct` in `opencode.json` for the mobile agents. The sample URL is `http://127.0.0.1:8000/v1`; the example key is a placeholder.
2. Export those variables in the shell that starts OpenCode. OpenCode does not automatically load `.env` files.
3. Start OpenCode in this directory. The default primary agent is `gat-edu`.

## Usage

Use either a normal prompt or:

```text
/edu 让机器人向前走3米又后退2米
```

The agent generates and syntax-checks the ROS2 program first. It asks for explicit confirmation before SSH deployment and real robot motion.

For table cleaning use `/table ...`. The `gat-table` agent creates and validates `generated/table/task_policy.json` and uses only the fixed runner described in `.opencode/skills/gat-table-deployment/SKILL.md`. Its local helper is ROS-free and validates both policy data and an optional runner `result.json` preflight envelope. Live motion requires a successful online preview, a new plan UUID and output directory, `--baseline-policy` plus `--baseline-result`, matching runner/config/model metadata checked before ROS startup, and an explicit confirmation.

## Fixed robot contract

- SSH: `rob@192.168.0.12`
- SSH authentication: the operator's configured key/agent
- ROS2 topic: `/cmd_vel`
- Message: `geometry_msgs/msg/Twist`

Distance is open-loop time-based control unless the robot exposes a feedback interface. The generated program always publishes a zero velocity when each action finishes and when it exits.
