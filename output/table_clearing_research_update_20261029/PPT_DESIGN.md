# Presentation design — Grounded Table Clearing

设计日期：2026-10-29。范围：本次会话可追溯的 2026-10-18 至 2026-10-28 修改与实验；不混入其他会话后续版本的结果。

交付阶段：逐页设计稿，尚未生成 PPTX 或原理插画。

## Overall direction

- Audience: a robotics PhD supervisor.
- Format: 10 slides, 16:9, approximately 12–15 minutes.
- Language: English slide text; Chinese presenter notes.
- Title: **Grounded Table Clearing**
- Subtitle: **Visual Prompts, Symbolic Planning, and Execution Checks**
- Narrative: responsibility decomposition → grounded symbolic decisions → execution and observation → visual prompt library → perception evidence → placement replay → hardware evidence → supported gains and next experiment.
- Emphasis: methods and evidence, rather than a chronological changelog or a list of software files.
- Main claim: the updates establish a more explicit interface between semantic intent, measured scene geometry, and execution evidence; visual prompts allow scene-specific perception adaptation without task-specific gradient training.

### Visual and editorial rules

- White or very light background, dark text; use blue for task decisions, teal for geometry/observations, amber for unresolved evidence.
- Use real camera images and recorded segmentation overlays for experiments. Preserve aspect ratio. Comparable images use the same display crop; retain the full originals alongside the presentation assets.
- Each slide makes one claim and uses approximately 25–55 English words, excluding labels and small experimental-condition footnotes. A single main visual occupies most of the slide.
- Method illustrations may use the requested GPT-image-2 route during production, subject to availability of that specific model. At most two conceptual illustrations: slide 2 and slide 5. Do not claim a specific generator was used unless it actually was.
- Conceptual artwork should depict objects, camera, robot, reference exemplars and visual features. Avoid generic boxes connected by arrows. Keep slide text editable in PowerPoint rather than baking lengthy labels into generated images.
- Generated illustrations must be labeled **Conceptual illustration**. Never generate or retouch purported experimental evidence, masks, trajectories, counts, or successful placements.
- Quantitative replay graphics, if needed, must be rendered from logged geometry using plotting tools and labeled **Offline replay**. They are data figures, not generated concept art.
- Chinese notes contain only words to speak: no layout directions, file paths, or instructions such as “explain this slide.”
- Use **Implemented**, **Hardware observation**, **Offline replay**, and **Proposed** labels only where needed to distinguish evidence levels.

## Slide 1 — Grounded Table Clearing

**Purpose:** introduce the task and the research question immediately; avoid a separate agenda slide.

**English on slide**

Title: Grounded Table Clearing

Subtitle: Visual Prompts, Symbolic Planning, and Execution Checks

Question: **How can semantic task decisions remain grounded in a changing tabletop scene?**

Footer: Implementation and experiments · 18–28 October 2026

**Visual:** a large, real camera view of the robot, tabletop and tray. A small secondary crop shows a bowl placed in the tray. Do not imply the entire table-clearing task succeeded.

**Chinese speaker notes**

> 我这次研究的是，怎样把收桌面的语义任务落实到机器人可以检查和执行的动作上。重点有两个：一是明确 Agent、symbolic 层和执行器的分工；二是通过视觉提示适配现场物体，再用观察结果判断每次抓放是否完成。

**Assets:** `debug_output/place_execution/20261022_181955/round_0001/detection_overlay.png`; optional matching after-view from `round_0005/detection_overlay.png`.

## Slide 2 — Separate Task Intent, Geometric Decisions, and Execution

**Purpose:** explain what the original implementation proposal changed about responsibilities.

**English on slide**

- **Agent:** task goal, priority, and bounded choices.
- **Symbolic layer:** measured state, admissible objects, grasps, and placement slots.
- **Executor:** full-path planning, motion feedback, and return-home checks.

Takeaway: **Semantic choices are resolved and checked against the current observation.**

Small status note: Policy interface implemented; per-round VLM selection proposed.

**Visual:** one scientific conceptual illustration of the same tabletop viewed at three levels: a human task instruction, measured object/slot evidence, and the robot performing one action. Use a coherent scene rather than three generic flowchart boxes. Up to three short editable labels.

**Chinese speaker notes**

> 我把系统分成三个职责。Agent 表达任务意图和优先级；symbolic 层根据当前测量生成可以选择的物体、抓法和空位；执行器负责完整路径和运动反馈。第一版先实现策略接口，逐轮让 VLM 看图选物体是后续设计，机器人坐标始终由本地计算。

**Implementation anchors:** `inplement_table.md`; `inplement_edu.md`; `tools/table_agent_protocol.py`; `tools/place_rounds.py`; `src/grasp_executor/grasp_executor/candidates.py`.

## Slide 3 — Ground Task Choices in Measured Geometry

**Purpose:** make “symbolic planning” concrete for a robotics expert.

**English on slide**

- State: object geometry, tray occupancy, grasp candidates, and scene identity.
- Selection: a valid object–grasp–slot combination.
- Checks: boundary clearance, occupancy, reachability, and collision constraints.
- Update: record rejected combinations; confirm effects from a new observation.

Takeaway: **A feasible choice must satisfy both task state and motion constraints.**

**Visual:** crop the real selected-grasp overlay around the bowl, retaining its contact point and tool-axis evidence; pair it with a small aligned state/action example. Use `debug_output/place_execution/20261022_181955/round_0001/grasp_pose_overlay.png`. Describe it as a selected target, not a photograph proving contact. Do not show an arbitrary slot as computed evidence.

**Chinese speaker notes**

> 这里的 symbolic 层具体保存物体位置、托盘占用、抓取候选和当前观察的身份。一次选择必须对应真实存在的物体、抓法和空位，再经过几何与运动检查。失败组合会被记录，换抓法时也会重新计算放置补偿，避免重复尝试同一无效方案。

**Terminology boundary:** this implementation uses explicit state, procedural candidate enumeration, constraint checks and an execution state machine. Do not present it as an implemented general-purpose PDDL planner, optimal task-and-motion search, or a formal safety proof.

**Version distinction:** implemented v1 decisions can name `object_id/candidate_id/slot_id`; the 27 October v2 proposal simplifies the Agent decision to `object_id/slot_id`, keeping grasp fallback local. Do not describe v2 as completed in this session.

## Slide 4 — Confirm Physical Effects Before Updating the Task

**Purpose:** explain how planning connects to reliable execution and why a motion return code is insufficient.

**English on slide**

- Check the complete pick–place–return path before motion.
- Recompute release compensation for each grasp candidate.
- Return home and acquire a fresh observation.
- Confirm source removal, new tray occupancy, and existing occupancy preservation.

Takeaway: **Motion completed ≠ placement confirmed.**

**Visual:** a real post-placement tabletop crop with concise labels at the previous source location, occupied tray region and remaining cup; accompany it with three short observation conditions. Reserve the full before/after pair and numerical task outcome for slide 9. Do not fabricate intermediate action frames or robot trajectories.

**Chinese speaker notes**

> 我没有把动作返回成功直接当成任务成功。每次抓放前要检查完整路径，执行后回到初始位置，再观察源物体是否离开、目标位置是否增加了物体，以及原有物体是否还在。只有连续观察确认这些条件，才更新完成数量和下一轮占用。

**Evidence:** 22 October 18:19 task has one verified placement and then a cup planning rejection. Its final `result.json` distinguishes `motion_completed_count`, `verified_placed_count`, and `returned_home`.

## Slide 5 — Build a Reusable Visual Prompt Library

**Purpose:** the main perception-method slide; allow approximately 1.5–2 minutes.

**English on slide**

- Annotate reference objects with stable class IDs.
- Extract YOLOE visual features and save a frozen prompt checkpoint.
- Deploy one checkpoint for joint tabletop segmentation.
- Version the reference, annotation, configuration, and model together.

Takeaway: **Adapt perception through explicit examples, with no task-specific gradient training.**

**Visual:** a large reference-image strip showing a tray, bowl and cup; a conceptual feature-extraction illustration; a real resulting segmentation crop. If generated, the conceptual center is visibly separated from the real images. The real reference image and its annotations must match the manifest.

**Method details reserved for explanation or notes in the design, not crowded onto the slide:**

- The simple implemented builder uses **one reference scene per profile**, with multiple object annotations possible within it.
- `classes.json` stabilizes identities; `images/`, `annotations/`, and `profiles/` define the source; each release saves `model.pt`, `manifest.json`, and `validation.json`.
- YOLOE extracts the visual prompt features; the frozen features are saved with the checkpoint. The runtime does not reload the reference image or compute prompt features every frame.
- Boxes or polygons can define references; supported exclusions avoid including a spoon in the bowl reference region.
- This is not a runtime nearest-neighbor image library, arbitrary multi-image feature averaging, or a newly trained detector.
- Adding examples produces a new version to validate; it does not guarantee generalization to all shapes, occlusions, or novel instances.

**Chinese speaker notes**

> 原来的托盘识别依赖花纹托盘的参考，换成灰托盘后就不稳定。我把参考照片、标注和类别统一管理，用 YOLOE 提取视觉特征并保存到模型里。运行时只加载这个模型，不用每帧重新提供参考图。这样现场适配更直接，来源可追溯，也方便比较和回退版本。

**Implementation anchors:** `tools/build_table_visual_prompt.py`; `visual_prompt_library/classes.json`; `visual_prompt_library/profiles/`; release manifests in `src/yolo_vision/models/visual_prompt_releases/`.

## Slide 6 — Joint Segmentation Restores Tray Detection in the Tested Scene

**Purpose:** link the visual redesign to visible evidence, including what it does not establish.

**English on slide**

Left caption: Earlier configuration · 3 bowls / 0 trays

Right caption: Scene-specific visual prompts · 4 bowls / 1 tray

- Joint bowl/tray inference on a tabletop crop.
- Masks restored to original image coordinates for RGB-D grounding.

Takeaway: **The adapted configuration detects the gray tray in the recorded views.**

Footnote: Same stored image; input size and ROI also changed (512 → 960). Configuration comparison, not an isolated prompt ablation. Counts are detector outputs.

**Visual:** side-by-side results for stored **image 1**, cropped for display to the same original-image rectangle. Reference image 2 must not be presented as a held-out test. Retain the difficult nested-container image as a small inset only if legible; otherwise discuss it orally.

**Chinese speaker notes**

> 在同一张保存图像上，旧配置没有检出灰托盘，新配置检出了托盘，也增加了一个碗的输出。这里说明现场视觉提示加上新的检测配置能够恢复感知，但分辨率和裁剪范围也变了，不能把全部提升归因于提示。套叠物体仍然存在漏检和实例合并。

**Before:** `debug_output/bowl_tray_comparison_20261019/image_1/roi/current_pair/full_overlay.png` and `table_2x.png`.

**After:** `debug_output/yoloe_joint_validation_20261022/gray/image_001/overlay.png` and `scene.json`.

**Supporting observations:** the gray-prompt run outputs 4 bowls and 1 tray on each of the three stored images. Image 2 was the prompt reference. No manually annotated mask dataset or mAP result exists for this comparison.

## Slide 7 — Live Perception: Useful Coverage, Remaining Ambiguity

**Purpose:** demonstrate extension beyond the tray and report actual latency without overstating accuracy.

**English on slide**

- Three frames: 4 bowl labels, 1 tray, 1 cup, 1 spoon per frame.
- One plate is labeled as a bowl.
- CPU prediction time: **3.16 / 1.50 / 1.53 s**.

Takeaway: **Shared manipulation classes simplify task integration; geometry still determines graspability.**

Footnote: 22 Oct 2026 · live_five_v001 · ROI [330,375,930,595] · input 960 · confidence 0.25. First frame includes predictor initialization; timings include preprocessing, prediction, postprocessing and mask mapping, but exclude saving. Three nearby frames are not an independent benchmark.

**Visual:** one large real annotated tabletop crop, a compact three-value latency strip, and a small note identifying the plate-to-bowl confusion. Avoid an accuracy bar chart.

**Chinese speaker notes**

> 现场五类模型能同时输出碗、托盘、杯子和勺子，但盘子被识别成了碗。按照当前任务，我把碗盘以及后来接入的杯子统一到容器的操作流程，具体能否抓取仍由几何判断。后两帧预测约一秒半，适合当前停稳后观察的节奏；勺子目前只参与识别和避让。

**Assets:** `debug_output/live_five_visual_prompts_20261022/results/image_001/table_2x.png`; `summary.csv`; `README.md`.

**Version note:** the displayed experiment used confidence 0.25 for all classes. The later execution configuration sets tray confidence to 0.5. Do not relabel the experimental image as a 0.5-threshold run. Cup/plate aliases change manipulation labels; they do not demonstrate improved raw class recognition or universal cup graspability.

## Slide 8 — Placement Planning Balances Capacity and Uncertainty

**Purpose:** explain the placement update and its actual evidence.

**English on slide**

- Reserve object footprint plus placement uncertainty.
- Preserve options for the next object, then prefer boundary-adjacent slots.
- Position allowance: **25 mm → 5 mm**.
- Historical replay: **no feasible slot → a feasible slot**.

Takeaway: **Reduced conservatism increases computed capacity; physical accuracy must be measured separately.**

Footnote: Offline replay, 27 Oct 2026; no hardware validation of the new slot. Historical landing deviations exceeded 5 mm. Clearance and edge margins remain active.

**Visual:** an accurately scaled before/after placement figure derived from the same saved tray geometry and objects, with the changed reserved footprints. Use standard plotting from logged values, not AI-generated geometry. If the before geometry cannot be reproduced exactly, use the real scene and a small numeric old/new comparison rather than fabricate a plot.

**Chinese speaker notes**

> 之前部分托盘满，是保守余量使剩余空间无法满足计算约束。我按要求把放置余量从二十五毫米改为五毫米，并让排序优先保留后续空间，再靠边放。在同一个历史场景回放中找到了新空位，但这只是规划容量变大，并不代表实际落点精度也提高了。

**Evidence:** `debug_output/edge_placement_20261027/history_replay.json` and `README.md`; source task `debug_output/place_execution/20261022_174408/result.json`.

**Attribution:** both allowance and ordering changed; no factorial ablation isolates each effect. Do not say all objects now fit, or that the heuristic is an optimal packing solver.

## Slide 9 — Hardware Trials Separate Placement Success from Planning Failure

**Purpose:** show a genuine completed placement and use the next failure to explain the value and limits of the architecture.

**English on slide**

Main case — 22 Oct, 18:19

- Bowl: **1 placement visually confirmed; robot returned home.**
- Cup: one supported candidate; approach IK rejected before motion.
- Task outcome: **partial**, not complete.

Small secondary observation: At 18:30, the motion sequence completed but placement remained unverified.

Takeaway: **Stage-specific evidence identifies where recovery is needed.**

**Visual:** the real before/after pair from the 18:19 task. Use readable labels to identify the bowl in the tray and the cup remaining on the table. A small text strip records the second object's no-motion rejection. No invented grasp video frames.

**Chinese speaker notes**

> 这次实机先把碗放入托盘，并通过观察确认。随后杯子已经生成了三维抓取候选，但唯一候选的接近姿态没有求出 IK，所以杯子这一轮没有运动，任务记录为部分完成。另一次动作虽然走完，放后确认仍失败。这说明定位、可达和实际放置需要分别验证。

**Evidence:** `debug_output/place_execution/20261022_181955/result.json`, `round_0001/detection_overlay.png`, `round_0005/detection_overlay.png`; secondary case `debug_output/place_execution/20261022_183006/result.json`.

**Scope:** these are selected diagnostic cases, not a success-rate estimate. The task with `outcome=completed` at 17:47 still had an undetected small object in the image; do not use it to claim an entirely cleared table. The records do not establish independent grasp verification.

## Slide 10 — What the Updates Establish—and What Comes Next

**Purpose:** conclude with specific implementation gains and the next testable step, not an unsupported reliability claim.

**English on slide**

Established

- Grounded task interfaces and traceable execution outcomes.
- Versioned visual-prompt adaptation and joint scene perception.
- State updates tied to post-placement observations.

Next

- Validate per-round VLM object/slot selection using the local Agent.
- Measure held-out perception, placement error, and task completion.

Small status note: Local transport implemented and tested; per-round VLM loop remains proposed in this session.

**Visual:** a compact three-row table mapping each update to its supported benefit and remaining validation. Use actual assets as small thumbnails if useful; avoid a second overall block diagram.

**Chinese speaker notes**

> 这轮改造把任务接口、视觉适配和执行结果接了起来，也让失败能定位到具体环节。下一步先在本机接入逐轮看图选择，保留本地几何和路径检查，再用独立场景统计识别、落点误差和任务完成情况。目前已有局部成功和可复查的失败证据，还不能声称整套系统已经稳定清空所有物体。

**Evidence:** `6_GAT_Edu/gat_local/docs/LOCAL_DEBUG.md`; `6_GAT_Edu/gat-arm-minimal/修改方法.md`.

## Claim-to-evidence checklist for production

| Claim | Evidence | Correct interpretation |
|---|---|---|
| Agent boundary and candidate compensation implemented | `inplement_table.md`, protocol/candidate code, recorded tests | Software capability; not proof of arbitrary real-world reliability |
| Frozen visual prompt extraction | `tools/build_table_visual_prompt.py`, release manifests | No task-specific gradient training; one reference scene per profile |
| Gray tray detection restored | Same-image earlier/new overlays and JSON | Configuration-level comparison; ROI/model/input size changed |
| Live multi-class coverage | Three frame outputs and manual image review | Plate confusion remains; nearby frames, limited evidence |
| Around 1.5 s after first prediction | `summary.csv` | Two warm observations on CPU; not a latency distribution or a matched speed comparison |
| More feasible placement space | Saved-scene replay | No claim of better physical accuracy or complete packing |
| Bowl successfully placed | 18:19 JSON plus before/after images | One confirmed placement; entire task was partial |
| Motion success can differ from placement success | 18:30 JSON and images | Physical grasp/placement remains a key limitation |
| Local Agent transport works in tests | 28 Oct LOCAL_DEBUG, 26 tests | OpenCode executable unavailable in that terminal at the time; full model/robot session unverified |
| Per-round VLM selects objects/slots | 27 Oct design document | Proposed, not implemented by the local communication migration |

## Questions the final deck should answer orally

1. What is symbolic here? Explicit measured state, typed candidate references, constraints, and a state machine; not an implemented general-purpose PDDL solver.
2. Why keep measured tray dimensions after segmentation? Pixel masks identify appearance; dimensions and depth support physical scale and consistency checks.
3. What changes when the prompt library changes? Reference selection, annotations and frozen prompt features change; the geometric and execution checks retain their roles.
4. Why does an empty detection list not prove completion? Unknown or missed objects require additional observation/completion review; VLM review is a proposed aid, not a guarantee.
5. Is the capacity change a precision improvement? No. It changes the accepted uncertainty budget; placement error needs independent measurement.
6. What experiment is missing? A fixed held-out image set with matched resolution/ROI, repeated supervised object-placement trials, and task-level completion measured against manually verified scene contents.

## Suggested production deliverables after this design stage

- A 10-slide English `.pptx` with the Chinese scripts embedded in each slide's Notes pane.
- A PDF preview of the slides.
- A contact sheet for quick visual review.
- An asset manifest tying every experimental image and number to its local source.
- At most two generated conceptual illustrations, with generator identity recorded accurately.

本阶段仅完成设计，不启动机械臂、不重新跑模型、不生成替代实验图片。
