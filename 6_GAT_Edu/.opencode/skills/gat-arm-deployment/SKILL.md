---
name: gat-arm-deployment
description: Use for parameterized bowl-placement tasks on the registered robot arm at 192.168.0.13.
---

# GAT-Arm 部署规则

本 skill 只适用于机械臂 `rob@192.168.0.13`，不适用于移动机器人。

## 参数化碗放置

Use this workflow when the user asks to put a bowl at a table position such as
左上角、右上角、中间、左侧、右侧、上侧、下侧 or blue/蓝色区域. The user-provided
parameterized program is:

```text
/home/rob/robot_grasp_0929demo/run_pipeline_place_execute.sh
```

The coordinates in `config/robots/arm_place_zones.yaml` are the source of
truth for natural-language position mapping. They are confirmed `base` frame
downward-preparation points. Do not replace them with the separate
`place_reference_position` values from the JSON attachment, and do not infer a
new coordinate frame.

| position | x | y | z |
| --- | ---: | ---: | ---: |
| 左上 | -0.312090 | -0.673504 | 0.206274 |
| 左下 | -0.178210 | -0.380847 | 0.204843 |
| 中间 | -0.577712 | -0.304318 | 0.202506 |
| 右上 | -0.829509 | 0.055705 | 0.204841 |
| 右下 | -0.738513 | 0.251396 | 0.192543 |
| blue | -0.237731 | -0.402782 | 0.201664 |

### Semantic mapping

- `左上`, `左上角`: use `左上` directly.
- `左下`, `左下角`: use `左下` directly.
- `右上`, `右上角`: use `右上` directly.
- `右下`, `右下角`: use `右下` directly.
- `中间`, `中心`, `桌子中间`: use `中间` directly.
- `blue`, `蓝色区域`, `蓝色`, `blue区域`: use `blue` directly.
- `左侧`, `桌子左侧`: linearly interpolate the midpoint of `左上` and `左下`.
- `右侧`, `桌子右侧`: linearly interpolate the midpoint of `右上` and `右下`.
- `上侧`, `桌子上侧`: linearly interpolate the midpoint of `左上` and `右上`.
- `下侧`, `桌子下侧`: linearly interpolate the midpoint of `左下` and `右下`.

For two endpoints `A` and `B`, calculate each coordinate independently as
`(A + B) / 2`. Therefore the default edge midpoint results are:

```text
左侧: x=-0.245150, y=-0.527176, z=0.205559
右侧: x=-0.784011, y=0.153551, z=0.198692
上侧: x=-0.570799, y=-0.308900, z=0.205557
下侧: x=-0.458362, y=-0.064725, z=0.198693
```

If the user explicitly supplies a fractional location along one of these
edges, use `P(t) = (1-t)A + tB`, with `0 <= t <= 1`, and show the calculated
values before asking for execution confirmation. Do not invent `t` from vague
words such as “靠左一点”. If a phrase identifies no unique listed position,
ask a `question` with the available standard positions and allow a custom
answer.

### Relative directions around a named zone

If the user says a named zone such as `blue` / `蓝色区域` / `蓝色框`, plus a
relative direction such as `右侧`, `左侧`, `上侧`, or `下侧`, use the persisted
rule from `config/robots/arm_place_zones.yaml` rather than guessing a new
coordinate frame.

- First resolve the named reference zone from `zones` and aliases.
- Then resolve the semantic direction using the table-wide axes:
  - `右侧`: use the normalized XY direction from midpoint `左侧` to midpoint `右侧`.
  - `左侧`: use the opposite of that direction.
  - `上侧`: use the normalized XY direction from midpoint `下侧` to midpoint `上侧`.
  - `下侧`: use the opposite of that direction.
- Apply the user's explicit distance only in the `xy` plane.
- Keep `z` equal to the reference zone's `z` unless the config is changed.

Formula summary:

```text
right: target_xy = reference_xy + distance_m * normalize(midpoint(右侧) - midpoint(左侧))
left:  target_xy = reference_xy - distance_m * normalize(midpoint(右侧) - midpoint(左侧))
up:    target_xy = reference_xy + distance_m * normalize(midpoint(上侧) - midpoint(下侧))
down:  target_xy = reference_xy - distance_m * normalize(midpoint(上侧) - midpoint(下侧))
target_z = reference_z
```

For example, `blue 右侧 25cm` resolves to:

```text
x=-0.392898, y=-0.206764, z=0.201664
```

If the phrase supplies a named zone plus a relative direction but no explicit
distance, ask a `question` for the distance instead of guessing.

### Command and safety gate

After mapping, show the exact command in this form, with six decimal places:

```text
/home/rob/robot_grasp_0929demo/run_pipeline_place_execute.sh --x <x> --y <y> --z <z>
```

Before any live run, explain that the command will move the real arm and use
`question` to obtain one explicit confirmation. Only after confirmation run it
through an interactive SSH shell on the registered arm:

```text
ssh -tt rob@192.168.0.13 "bash -lic 'bash /home/rob/robot_grasp_0929demo/run_pipeline_place_execute.sh --x <x> --y <y> --z <z>'"
```

Use a wait limit of at least 24 hours. Wait until SSH and the remote script
actually exit, then report the exact command, remote stdout/stderr, and exit
code. Do not run the local script, use Paramiko, use `192.168.0.12`, or retry
after a real SSH/script failure. The coordinates are commanded targets; unless
the remote program exposes and uses feedback, do not claim that the arm
reached them precisely.

### Fast coordinate maintenance

If the user later wants to adjust xyz values or add a new named region, edit
only this file first:

```text
config/robots/arm_place_zones.yaml
```

- To change a reference point: update that zone's `x/y/z`.
- To add a new direct position: add a new item under `zones` and optional
  `aliases`.
- To add a new midpoint-style semantic position: add an item under
  `derived_midpoints` with its two endpoint names.
- To support phrases like `blue 右侧 25cm`: update `relative_direction_rule`
  instead of inventing a fresh rule in chat.

After editing the coordinate file, keep this skill's examples and alias rules
consistent, then restart OpenCode so the updated config and skill text are used
in later sessions.

## 后续机械臂程序

若任务需要生成代码，必须使用机械臂专用目录和计划文件，不能写入移动机器人
`generated/robot_task.py` 或复用 `/cmd_vel`。在真实执行前完成静态检查并用 `question`
明确确认。程序必须包含安全停止、异常和 SIGINT 处理；不得声称没有反馈时的动作是精确的。
