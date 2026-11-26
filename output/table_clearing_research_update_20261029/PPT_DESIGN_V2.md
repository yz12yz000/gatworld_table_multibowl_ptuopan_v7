# PPT 重新设计 V2：方法分工、视觉提示库与实验验证

设计日期：2026-10-29。

范围：本会话中 2026-10-18 至 2026-10-28 的实现与实验。此文件为重新组织后的推荐版本；上一份 10 页稿保留供参考。本阶段完成设计，未制作 PPTX。

## 汇报定位

**8 页，约 10–12 分钟，英文页面，逐页中文口述备注。**

英文总标题：**Table Clearing with Grounded Planning and Visual Prompts**

副标题：**Implementation Updates and Experimental Evidence**

核心论点：把高层任务意图约束到当前观测产生的真实候选，将动作结果与后续视觉状态核对；同时用可追溯的 YOLOE 视觉提示版本适配现场物体，让感知结果能够进入同一套几何与执行流程。

结构围绕两项方法改造、三组证据展开：

- 方法一：Agent、symbolic 层和执行器的职责与接口；候选如何产生、检查、执行并更新状态。
- 方法二：参考照片和标注如何生成固定视觉提示模型；统一检测如何对接 RGB-D 与现有操作方法。
- 证据一：灰托盘的历史图像配置对比。
- 证据二：现场多物体检测及耗时。
- 证据三：两物体实机任务中的确认放置和规划停止。

### 本版的取舍

1. 合并规划、候选补偿和闭环执行讲解；把它们作为一套方法解释。
2. 视觉提示库占一个完整方法页，紧接两页视觉结果，成为汇报中心。
3. 不单独安排报错清单、通信迁移、参数修改或测试数量页面。
4. 靠边放置与余量调整保留在补充证据说明中，可用于回答问题，不占主汇报页。
5. 日期只用于实验页脚和结果来源；页序按论证关系组织。
6. 每个方法说明“增加了什么能力”，每个实验说明“实际支持到什么程度”。

## 1. Table Clearing with Grounded Planning and Visual Prompts

**任务：** 用真实场景交代问题和两项改造，封面即进入研究内容。

**英文页面文字**

Title: **Table Clearing with Grounded Planning and Visual Prompts**

Subtitle: Implementation Updates and Experimental Evidence

Question: **How do we connect task intent to executable actions in a changing tabletop scene?**

Two focus labels:
- Grounded task–execution interfaces
- Scene-specific visual prompt adaptation

Footer: Research update · 18–28 October 2026

**视觉设计：** 一张现场机器人与桌面照片占约三分之二页面。标题留白，直接在照片旁放两个简短研究重点，不做技术目录或版本时间轴。

**中文备注——只放以下口述内容**

> 这次我主要改了两部分。第一部分是任务规划和机器人执行之间的接口，让每个选择都能对应当前场景里的真实物体和可行位置。第二部分是视觉提示库，让现场更换托盘和容器以后，感知还能接入同一套抓放流程。

**真实素材：** `debug_output/live_five_visual_prompts_20261022/capture/frame_001.png`，或 18:19 任务的全景原始观察。

## 2. Ground Task Intent Through Explicit Responsibilities

**任务：** 回答最初 implement 的关键问题：Agent、symbolic task planning 和执行分别做什么。

**英文页面文字**

Title: **Ground Task Intent Through Explicit Responsibilities**

| Component | Responsibility | Output |
|---|---|---|
| Agent | Goal, priority, and bounded choices | Task policy / valid references |
| Symbolic layer | Measured state and admissible actions | Object–grasp–slot candidates |
| Executor | Full-path planning and monitored motion | Execution and return-home status |

Takeaway: **Resolve semantic choices against the current observation before execution.**

Small status note: Policy interface implemented; per-round VLM choice remains proposed in this session.

**视觉设计：** 一张场景式科学插画，把同一张桌子表达为任务语义、物体与可用位置、机器人操作三个视角。三个视角有具体物体和机器人，不画通用模块框图。表格只承担精确说明职责的作用。

**需要插画时：** 预留用户指定的 GPT-image-2 生成路线；制作时确认可用模型并如实记录，不在设计阶段声称已生成。图内只保留少量编辑标签，并标为 `Conceptual illustration`。

**中文备注——只放以下口述内容**

> Agent 负责表达目标和选择优先级，symbolic 层把这些意图落到当前可操作的物体、抓法和空位上，执行器再检查路径并完成动作。这样高层决策可以扩展，同时几何和运动检查仍由本地程序负责。第一版已经接通策略接口，逐轮看图选择是后续设计。

**对应实现：** `inplement_table.md`、`inplement_edu.md`、`tools/table_agent_protocol.py`、`tools/place_rounds.py`。

## 3. Generate, Check, Execute, and Confirm One Action

**任务：** 具体讲 symbolic task planning 与后端执行如何衔接，以及本次 update 的意义。

**英文页面文字**

Title: **Generate, Check, Execute, and Confirm One Action**

- Ground state in object geometry, tray occupancy, and the current observation.
- Enumerate grasps and slots; check placement geometry and the complete motion path.
- Recompute release compensation for each candidate; record rejected combinations.
- Return home, reobserve, and confirm the state change before continuing.

Takeaway: **Task progress follows observed effects, not only command completion.**

**视觉设计：** 左侧为真实抓取点和工具轴的放大图；右侧为真实放后局部图。图片下分别使用 `Grounded action` 和 `Observed effect`。旁边只保留四行简述，不画箭头流程图。两图是计划证据和结果证据，不伪装成连续视频。

**中文备注——只放以下口述内容**

> 本地先根据物体几何和托盘占用生成候选，再检查完整抓放路径。更换抓法时，放置补偿也跟着重新计算，失败组合会被记录。动作之后回到初始位置重新观察，确认源物体离开、目标位置新增占用，才更新状态并处理下一只。

**真实素材：**
- `debug_output/place_execution/20261022_181955/round_0001/grasp_pose_overlay.png`
- `debug_output/place_execution/20261022_181955/round_0005/detection_overlay.png`，只取托盘局部。

**术语与版本边界：**
- 此处 symbolic 是显式状态、候选枚举、约束检查与状态机，不宣称实现了通用 PDDL 求解器、最优 TAMP 或形式化安全证明。
- 已实现的 v1 可选择物体、抓取候选和空位；后续极简 v2 设计只让 Agent 选物体与空位，把多个抓取候选留给本地尝试。若提及 v2，明确标为 `Proposed`。
- 候选回退仅适用于运动开始前的规划拒绝；实际运动后状态不确定时停止。
- 位于相机图中的 `grasp target` 表示计算目标，不作为夹爪确实接触或抓住物体的证据。

## 4. Adapt Perception with a Versioned Visual Prompt Library

**任务：** 核心视觉方法页，约 1.5–2 分钟。解释方法、部署方式和扩展价值。

**英文页面文字**

Title: **Adapt Perception with a Versioned Visual Prompt Library**

- Annotate reference objects with stable class identities.
- Extract YOLOE visual features and freeze them in a checkpoint.
- Segment bowls, trays, and other tableware in one tabletop view.
- Keep references, annotations, and model versions traceable.

Takeaway: **Adapt to the scene without task-specific gradient training.**

Small method note: One reference scene per profile; reference features are prepared offline.

**视觉设计：** 页面中部是一张贯穿式的“参考样例到场景识别”科学插画。左端嵌入真实托盘、碗、杯子的参考裁图；中间用简洁的视觉特征意象解释离线提取；右端嵌入真实联合分割结果。避免文件树截图、代码截图和方框流程图。生成部分只负责解释概念，真实照片和分割结果保持原始证据。

**中文备注——只放以下口述内容**

> 原来的托盘提示和花纹外观绑定，更换托盘以后识别就不稳定。我把参考照片、标注和类别统一管理，用 YOLOE 提取视觉特征并保存成固定模型。运行时一次识别桌面物体，再把掩膜还原到原图接入深度。新增物体可以按同样方式生成新版本，也方便比较和回退。

**讲方法时必须准确的细节：**
- `classes.json` 保存稳定类别定义，参考原图和标注进入 profile，生成 `model.pt` 与来源/验证记录。
- 当前简单实现每个 profile 一张参考场景，其中可以有多个物体标注；没有实现任意多图检索或自定义特征平均。
- 视觉特征已保存在模型中，运行时不必每帧重新编码参考图。
- 掩膜恢复到原图坐标后，与同轮深度、内参和 TF 对齐。
- 一次联合分割减少多模型接口和坐标处理的分支，但不能据此直接宣称已经测得加速。
- 视觉提示适配不等于对任意新物体或严重遮挡都能泛化。

**代码及材料：** `tools/build_table_visual_prompt.py`、`visual_prompt_library/`、`src/yolo_vision/models/visual_prompt_releases/*/manifest.json`。

## 5. A Scene-Specific Configuration Recovers Gray-Tray Detection

**任务：** 第一组实验，回答视觉改造有没有带来可见改善。

**英文页面文字**

Title: **A Scene-Specific Configuration Recovers Gray-Tray Detection**

Left label: Earlier configuration

Left count: **3 bowl labels · 0 trays**

Right label: Adapted visual-prompt configuration

Right count: **4 bowl labels · 1 tray**

Takeaway: **The gray tray is detected in the recorded views; small and nested objects remain challenging.**

Footnote: Same stored image · 19/22 Oct 2026 · resolution and ROI also changed (512 → 960) · configuration comparison, not an isolated prompt ablation.

**视觉设计：** 同一张历史图像的两幅大图并排，统一展示区域、尺寸和缩放，突出托盘和新增输出的深色小碗。不使用原来包含四格的 comparison 图，避免导师先花时间理解四种条件。页面只比较两个明确配置。

**中文备注——只放以下口述内容**

> 这两幅结果来自同一张保存图像。旧配置没有检出灰托盘，适配后的配置检出了托盘，并多输出了一个碗。这个结果支持新的现场配置有效，但分辨率和裁剪也发生了变化，所以目前属于配置级比较；套叠物体和小物体仍需要进一步验证。

**真实素材：**
- 旧：`debug_output/bowl_tray_comparison_20261019/image_1/roi/current_pair/full_overlay.png`
- 新：`debug_output/yoloe_joint_validation_20261022/gray/image_001/overlay.png`
- 新输出：对应 `scene.json`。

**制作约束：**
- 显示裁剪一致不代表模型输入裁剪一致，必须保留页脚条件。
- 新模型使用 image 2 作为参考，因此主对比选 image 1。image 1 仍属于同一小组场景，不称为独立数据集。
- 检测输出数量不是准确率。无人工真值掩膜，不给出 mAP、召回率或百分比提升。
- 原图的人物标注属于输入内容；展示裁剪尽量聚焦桌面，避免误认为本次模型输出人物。

## 6. Extend the Same Perception Interface to Tableware

**任务：** 第二组实验，说明视觉提示库的扩展性如何接入实际操作类别。

**英文页面文字**

Title: **Extend the Same Perception Interface to Tableware**

- Three recorded frames: **4 bowl labels, 1 tray, 1 cup, 1 spoon** per frame.
- Plate–bowl ambiguity remains; manipulation classes can share a rim-grasp routine.
- Prediction time on CPU: **3.16 / 1.50 / 1.53 s**.

Takeaway: **A shared perception interface supports extension; geometry determines graspability.**

Footnote: 22 Oct 2026 · live_five_v001 · input 960 · confidence 0.25 · first call includes predictor initialization. Nearby frames, not an independent benchmark.

**视觉设计：** 一幅现场联合分割图占约三分之二页面；侧边列出实际物体类别和三个耗时数字。用短注释指出盘子输出为 bowl，不把类别合并解释成识别准确率提高。

**中文备注——只放以下口述内容**

> 同一套提示方法后来扩展到杯子、盘子和勺子。现场结果中盘子仍被识别成碗，因此任务层把相应容器接入共同的碗沿抓取流程，再由几何检查决定是否可执行。后两帧预测约一秒半。勺子目前只用于识别和避让，还没有对应的抓取方法。

**真实素材与数值：**
- `debug_output/live_five_visual_prompts_20261022/results/image_001/table_2x.png`
- `debug_output/live_five_visual_prompts_20261022/summary.csv`
- 三帧分别为 3.161955、1.501222、1.533719 s。

**范围说明：**
- 时间包含预处理、预测、后处理与掩膜映射，不包括图片保存；不用“纯网络推理耗时”作为标签。
- 三帧人工观察内容为 3 碗、1 盘、1 托盘、1 杯、1 勺；4 个 bowl 输出包含误分类盘子。
- 后来执行配置的 tray 阈值为 0.5，但本图实验为 0.25，不能混写。
- cup/plate 到 bowl 的操作类别映射不改变模型原始视觉能力，也不意味着所有杯盘都能抓。

## 7. Hardware Evidence: One Confirmed Placement, Then a Planning Stop

**任务：** 第三组实验，展示任务分工和状态更新在实机中的实际表现。

**英文页面文字**

Title: **Hardware Evidence: One Confirmed Placement, Then a Planning Stop**

- Bowl: placed in the tray, visually confirmed, and robot returned home.
- Cup: approach IK failed for the remaining candidate; no cup motion was issued.
- Recorded task outcome: **partial**.

Takeaway: **The system separates verified progress from unresolved execution stages.**

Footer: Hardware trial · 22 Oct 2026, 18:19 · one verified placement, not a full-table success.

**视觉设计：** 同一任务的开始与结束场景并排，清楚标出进入托盘的绿色碗和仍留在桌面的杯子。图下只给两个状态：`Bowl: placement confirmed`、`Cup: planning rejected`。不展开异常栈或错误代码。

**中文备注——只放以下口述内容**

> 这次实机先把绿色碗放进托盘，观察确认后才处理杯子。杯子虽然有三维抓取候选，但接近姿态没有求出 IK，因此没有发出这一次抓取动作，整项任务记为部分完成。这个案例说明系统能够保留已经确认的进展，同时把剩余问题定位到运动规划阶段。

**真实素材：**
- `debug_output/place_execution/20261022_181955/round_0001/detection_overlay.png`
- `debug_output/place_execution/20261022_181955/round_0005/detection_overlay.png`
- `debug_output/place_execution/20261022_181955/result.json`

**结果依据：** `motion_completed_count=1`、`verified_placed_count=1`、`returned_home=true`、`outcome=partial`；杯子规划拒绝记录为 `approach_ik_failed:-31` 且 `command_attempted=false`。

**问答储备：** 18:30 任务出现动作完成但放置未确认；因此仍需独立抓持证据和落点误差评估。17:47 的程序 completed 结果存在小物体漏检，不能拿来宣称清空所有物体。当前案例不是成功率统计。

## 8. Implementation Gains and the Next Validation Step

**任务：** 用三条“改动—收益”结束，回答本轮工作到底提高了什么。

**英文页面文字**

Title: **Implementation Gains and the Next Validation Step**

| Update | Supported gain |
|---|---|
| Grounded task interfaces | Explicit, checkable task-to-action choices |
| Versioned visual prompts | Traceable adaptation to the tested scene |
| Observation-based state updates | Distinguishable motion and placement outcomes |

Next: **Integrate per-round VLM object/slot selection locally, then evaluate perception and physical task completion on held-out trials.**

Small status note: Local transport tested; per-round VLM loop proposed in this session.

**视觉设计：** 简洁三行对照，配小幅真实图片缩略图呼应前文。下一步只留一句，不堆长期路线图。

**中文备注——只放以下口述内容**

> 这轮更新主要提高了三件事：任务到动作的对应更明确，现场视觉适配更容易复现，执行结果也能逐步核对。下一步先用已经改成本地调用的 Agent 接入逐轮选择，再在独立场景里测识别、落点和任务完成情况。目前已有局部成功的实机证据，整体稳定性还需要系统实验。

**依据：** `6_GAT_Edu/gat_local/docs/LOCAL_DEBUG.md`、`6_GAT_Edu/gat-arm-minimal/修改方法.md`。

## 插画、实验图片和版式要求

- 16:9；浅背景、深色正文；方法页与实验页使用同一组类别颜色。
- 主标题约 28–34 pt，正文约 20–24 pt；实验条件页脚尽量保持 11–13 pt，避免长段密集脚注。
- 每页尽量只保留一个主要结论。文字用于指出看图的重点，不复述所有调试过程。
- 最多两张生成式原理插画：第 2 页职责、第 4 页视觉提示。按照用户指定的 GPT-image-2 需求准备，实际生成时记录真实工具/model；不可把不可用的型号写成已使用。
- 插画采用科学说明风格，有机器人、相机、参考样例等具体对象，不用卡通装饰或大量矩形模块。
- 所有实验图片来自保存记录；不生成实验掩膜、不补画成功动作、不改变检测结果。正常裁剪、缩放与标签排版可用于展示，保留原始图用于溯源。
- 中文备注只包含上文各页的口述段落，放入 PowerPoint Notes，不放在幻灯片正文。制作说明和证据路径不进入 Notes。
- 主 PPT 固定 8 页，无单独目录、致谢或大段 appendix。完整来源和补充数据放在独立说明文件。

## 不占主页面的补充证据

1. **候选补偿**：换候选后重新计算释放位置，支持运动前的其他可行抓法尝试；不等价于实测抓取成功率提高。
2. **托盘容量**：10 月 27 日把位置余量由 25 mm 调到 5 mm，并调整空位排序；同一历史场景由 `tray_full` 变为找到合法位置。该结果属于离线回放，不能宣称落点更准或所有物体都能装入。
3. **小杯范围**：10 月 22 日将最小圆拟合半径由 4 cm 降到 3 cm，保留其他几何检查；支持范围扩大不等于任意小杯都可达、可夹持。
4. **软件验证**：视觉改造记录包含离线及模拟 ROS/MoveIt 检查；本地通信迁移记录包含 26 项检查。测试数只作为工程验证证据，不作为机器人成功率。
5. **本地化**：SSH/SCP 改为本地调用是部署改动。10 月 28 日环境没有可用 OpenCode 命令，因此当时没有完成真实 OpenCode 会话与机器人联合验证。
6. **下一轮正式实验**：在固定 ROI、分辨率、阈值与后端条件下比较视觉提示；参考图与测试图分开；实机分别统计定位有效、规划通过、实际抓持、放置确认和全任务完成，并测量物体中心落点误差。

## 制作时的交付内容

1. 8 页英文 PPTX，含 8 段中文演讲备注。
2. PDF 预览与整套缩略图。
3. 实验图、数值和来源对应清单。
4. 原理插画及生成记录（如果使用）。
