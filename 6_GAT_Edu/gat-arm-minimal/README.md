# GAT-Arm Minimal

专用于机械臂和收桌面网关的最小 OpenCode 项目：`gat-arm` 处理单碗放置，`gat-table` 处理 `table_clean_ws` 的收桌面策略。两者共用 OpenCode 登录方式，但不共用任务文件、坐标、动作接口或部署入口。当前支持在 OpenCode 中登录 ChatGPT 账号后使用该账号可用的模型，本地 Qwen 暂时停用。

## 功能流程

```text
/arm 把碗放到右侧
  → gat-arm + OpenCode 当前选择的模型理解任务
  → 用 arm_task.py 从 arm_place_zones.yaml 查表或计算中点
  → 生成带 source hash、preflight 和 plan hash 的 task_plan.json
  → 本地语法检查，展示目标坐标和远程命令
  → question 获取本次实际执行确认
  → SSH 调用机械臂抓放脚本
  → 等待结束，将真实输出和退出码记录到 reports/arm_last_run.json 并校验结果归属
```

收桌面使用独立入口：

```text
/table 收拾桌面上的碗，上传到机器人并运行预览，不要运动
  → gat-table 生成并校验 generated/table/task_policy.json
  → 读取 table.yaml 和 table_task_plan.schema.json
  → 固定 runner 只做 preview/plan-only
  → 真实运动前重新生成 execute 策略并 question 确认
  → scp 到唯一 .agent_tasks/<plan_id>，ssh -tt 调用 run_clear_table.sh
  → 下载原始结果为 reports/table_last_result.json，并将摘要/退出码写入 reports/table_last_run.json
```


本地的 `arm_task.py` 是计划和协议校验辅助程序。它从本地坐标表解析语义目标，生成带 source hash、preflight 和 plan hash 的计划，只打印 JSON 计划和命令。它不运行 ROS2、不连接机器人，也不实现抓取算法；实际 SSH 调用由 Agent 在确认后执行。

这个最小库和 `table_clean_ws` 共用相同的安全原则：Agent 传语义目标，坐标由本地配置解析；计划必须带版本和 hash；table 原始结果绑定策略和 runner preflight；arm 报告核对本次命令、目标和可用的计划 ID；preview 和 execute 分开。其中 `/arm` 只支持单个碗放到预设位置；多个碗放进托盘时使用 `/table`，由远端 runner 识别、枚举候选并连续确认。两种模式均不向规划电脑传图片；当前不支持按颜色选择。

## 使用

需要已安装并加入 PATH 的 OpenCode、Python 3、Git 和系统 OpenSSH 客户端，以及可用的 ChatGPT 账号登录权限和网络连接。这个项目没有额外 Python 第三方依赖，不需要启动本地 Qwen 或填写 QWEN_API_KEY。启动脚本不会安装依赖、启动模型服务或执行机器人命令。

在 PowerShell 中运行：

```powershell
cd D:\Agent\6_GAT_Edu\gat-arm-minimal
.\start.ps1
```

首次进入 OpenCode 后：

1. 输入 `/connect`，选择 **OpenAI → ChatGPT Plus/Pro**，按浏览器提示登录。如果已经连接该账号，无需重复登录。
2. 输入 `/models`，选择该账号实际可用的 OpenAI 模型。不要选择“Manually enter API Key”，除非你打算采用单独的 API 接入方式。
3. 确认当前 Agent 为 `gat-arm`、模型为刚选择的 OpenAI 模型，再发送任务。仅登录账号不会自动改掉所有旧的模型选择。

建议首次先输入以下准备任务，检查计划后再决定是否执行：

```text
/arm 把碗放到右侧，只生成计划，不执行
```

默认 Agent 已设置为 `gat-arm`，也可以直接输入自然语言任务。收桌面时显式使用 `/table` 或切换到 `gat-table`；参数不明确时 Agent 会提问，准备好计划之后还需单独确认才会真实执行。

收桌面真实执行先要求成功在线预览，保存预览策略/结果，再以新 UUID 上传 execute 策略和 `--baseline-policy/--baseline-result`。两次输出使用各自任务目录的 `output/`，版本或配置/模型摘要漂移时在动作前拒绝。机器人端需要相机、夹爪、TF、MoveIt 和 External Control 已就绪，并由现场验收后开启 `motion_approved`。命令见 `docs/REAL_EXECUTION.md`。

收桌面首版只支持 `all_bowls`。当前视觉没有可靠的同轮颜色字段，因此不能根据图片猜测绿色/粉色对象；策略也不能包含 XYZ、四元数、候选姿态、MoveIt 轨迹、ROS topic、shell 或远程路径。`generated/table/table_task.py` 只读、打印、规范化和校验策略，不启动 ROS、不联网、不执行动作。

## 模型设置在哪里

- **登录与凭据**：在 OpenCode 中通过 `/connect` 管理，项目不保存 ChatGPT 密码或登录令牌。
- **当前任务模型**：在 OpenCode 中通过 `/models` 选择；Agent 不固定模型，由 OpenCode 使用当前选择；`gat-table` 的 temperature 为 0.2。
- **本项目配置**：`opencode.json` 保留默认 Agent 和工具权限，删除固定的 `model`、`small_model` 和 Qwen provider，使用 `disabled_providers: ["qwen-local"]` 暂时禁用原本地入口。
- **启动脚本**：`start.ps1` 只切换到本目录并启动 OpenCode，不读取 `.env`，不检查本地模型密钥。

全局 OpenCode 配置、启动参数或用户上次选择仍可能影响初始模型，因此首次使用必须检查 `/models`。如果全局仍指定了本地 Qwen，应在 OpenCode 的全局配置中移除该固定选择或改为账号实际可用的模型；本项目不会修改你的全局配置或自动猜一个 GPT 型号。

本目录已初始化独立的本地 Git 仓库，用于阻止 OpenCode 向上继承外层旧项目的模型和 Agent 配置；没有提交或关联远端仓库。只打开本目录，不要从外层项目启动。如果复制文件夹时没有携带隐藏的 `.git`，先在新目录执行 `git init`，再运行 `start.ps1`。

### 将来恢复本地 Qwen

原本地配置保留在 `config/model-profiles/opencode.qwen-local.json`，它不是自动加载的配置文件。被忽略的 `.env` 仅作为本地配置占位，当前不使用它；分享项目时排除 `.env`。

如需恢复，由用户明确选择后：备份当前 `opencode.json`，将上述 Qwen 配置复制为本项目的 `opencode.json`，通过启动 OpenCode 的进程环境提供 `QWEN_API_KEY`，准备好 `http://127.0.0.1:8000/v1` 服务并重启 OpenCode。当前 `start.ps1` 不会替你读取 `.env`。恢复后的配置将重新固定使用 Qwen，若再切回账号登录，应恢复本次不固定模型的配置。

官方说明：[OpenAI 连接方式](https://docs.opencode.ai/docs/providers/#openai)、[Agent 模型继承](https://opencode.ai/docs/agents/#model)、[配置作用域](https://docs.opencode.ai/docs/config/#per-project)。

## 支持的位置

坐标唯一来源是 `config/robots/arm_place_zones.yaml`，所有位置都表示 `base` 坐标系下的base/tool0 最终释放点。

- 直接查表：左上、左下、中间、右上、右下、blue/蓝色区域，以及配置中的别名。
- 边中点：左侧、右侧、上侧、下侧，由配置中的两个端点取中点。
- 明确的端点和比例：按 `P(t) = (1-t)A + tB` 计算，`0 <= t <= 1`，端点顺序必须明确。

例如当前坐标表计算出的“右侧”为 `(-0.785412, 0.121427, 0.176408)`。维护坐标时只修改 YAML，并重新生成任务计划，不能继续使用旧计划中的数值。

没有唯一含义的位置、多个碗的选择、其他物体、额外姿态参数，以及“蓝色区域右侧若干厘米”等尚无完整配置的相对位移，都先提问，不自动生成新的坐标规则。

## 目录

```text
gat-arm-minimal/
├── README.md
├── AGENTS.md                         # 本项目运行规则
├── opencode.json                     # gat-arm 配置，模型由 OpenCode 选择
├── start.ps1                         # 启动 OpenCode，不读取密钥
├── .env.example                      # 旧本地模型的可选配置示例
├── .env                              # 本地模型配置占位文件，不提交真实密钥
├── .git/                             # 独立项目边界，无远端仓库
├── .gitignore
├── .opencode/
│   ├── agent/gat-arm.md               # 单碗 Agent 职责
│   ├── agent/gat-table.md             # 收桌面 Agent 职责
│   ├── commands/arm.md                # /arm 入口
│   ├── commands/table.md              # /table 入口
│   ├── skills/gat-arm-deployment/
│   │   └── SKILL.md                   # 位置解析和远程执行规则
│   └── skills/gat-table-deployment/
│       └── SKILL.md                   # 收桌面策略和固定 runner 规则
├── config/
│   ├── model-profiles/
│   │   └── opencode.qwen-local.json   # 原 Qwen 配置备份，不自动加载
│   └── robots/
│       ├── arm.yaml                  # 机械臂访问配置
│       ├── arm_place_zones.yaml       # 放置坐标与插值规则
│       └── table.yaml                 # 收桌面 runner 主机、版本和安全门
├── reference/
│   └── table_task_plan.schema.json    # 收桌面策略 schema
├── generated/arm/
│   ├── arm_task.py                    # 生成/校验计划，不驱动机械臂
│   └── task_plan.json                 # 当前未确认的 preview 计划
├── generated/table/
│   ├── table_task.py                  # 只读/打印/校验策略
│   └── task_policy.json               # 预览策略示例
├── examples/
│   └── previous_arm_run.json          # 原项目历史记录，仅供参考
├── reports/
│   ├── .gitkeep
│   └── table_last_run.json            # 收桌面 runner 结果摘要
└── tests/
    └── test_table_task.py             # ROS-free 策略边界回归测试
```

## 机器人端依赖

SSH 目标为 `rob@192.168.0.13`，需要用户已配置的 SSH 登录。现有抓放入口为：

```text
/home/rob/table_clean_ws/run_pipeline_place_execute.sh --x <x> --y <y> --z <z>
```

这个入口和它依赖的机器人软件必须已经存在于机械臂计算机上。当前文件夹包含完整的本地 Agent 调用项目，没有包含机器人端算法源码、模型权重或模型服务器启动配置。table 结果中的 `model_digest` 来自机器人端实际模型文件；单碗 arm 计划只包含本地配置来源摘要，不代表已获取机器人端版本或物理成功证据。

原项目的历史记录显示远端包含 `yolo_vision`、`rim_locator`、`grasp_executor` 等识别、抓取位置计算和 MoveIt 执行阶段。这是历史日志提供的信息，本次抽取未连接机器人检查这些模块。

`examples/previous_arm_run.json` 来自原项目的一次“把碗放到右上角”任务，不对应当前“右侧”示例，也不构成本项目的新执行结果或执行授权。历史流程退出码为 0，但 `grasp_verified` 和 `placement_verified` 为 false。

## 本地检查

```powershell
python -m py_compile generated/arm/arm_task.py
python generated/arm/arm_task.py --plan generated/arm/task_plan.json --validate --hash
python -m unittest discover -s tests -v
python generated/table/table_task.py --task-policy generated/table/task_policy.json --validate --hash --require-deployment-metadata
```

这些命令不会操作机器人。检查语法通过不代表坐标适合当前场景；source hash 不一致时计划会被拒绝。实际执行前仍由 Agent 展示本次计划并获取确认。当前访问配置没有定义真实停止接口，辅助程序输出停止提示不等于机械臂已经停止。

## 抽取说明

本目录可整体复制到独立位置使用，内部文件不引用父项目。保留原项目最新坐标表与机械臂接口，移除规则中与 YAML 不一致的旧坐标示例。模型由 OpenCode 管理，自然语言理解和坐标规则应用仍由 Agent 完成，没有新增独立的位置解析服务。切换模型不需要改机械臂坐标或机器人端抓放脚本；实际运动仍需单独确认。
