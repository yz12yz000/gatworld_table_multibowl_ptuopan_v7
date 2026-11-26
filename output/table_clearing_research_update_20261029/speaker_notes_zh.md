# 中文讲稿

## 1. Table Clearing with Grounded Planning and Visual Prompts

这次我主要改了两部分。第一部分是任务规划和机器人执行之间的接口，让每个选择都能对应当前场景里的真实物体和可行位置。第二部分是视觉提示库，让现场更换托盘和容器以后，感知还能接入同一套抓放流程。

## 2. Ground Task Intent Through Explicit Responsibilities

Agent 负责表达目标和选择优先级，symbolic 层把这些意图落到当前可操作的物体、抓法和空位上，执行器再检查路径并完成动作。这样高层决策可以扩展，同时几何和运动检查仍由本地程序负责。第一版已经接通策略接口，逐轮看图选择是后续设计。

## 3. Generate, Check, Execute, and Confirm One Action

本地先根据物体几何和托盘占用生成候选，再检查完整抓放路径。更换抓法时，放置补偿也跟着重新计算，失败组合会被记录。动作之后回到初始位置重新观察，确认源物体离开、目标位置新增占用，才更新状态并处理下一只。

## 4. Adapt Perception with a Versioned Visual Prompt Library

原来的托盘提示和花纹外观绑定，更换托盘以后识别就不稳定。我把参考照片、标注和类别统一管理，用 YOLOE 提取视觉特征并保存成固定模型。运行时一次识别桌面物体，再把掩膜还原到原图接入深度。新增物体可以按同样方式生成新版本，也方便比较和回退。

## 5. A Scene-Specific Configuration Recovers Gray-Tray Detection

这两幅结果来自同一张保存图像。旧配置没有检出灰托盘，适配后的配置检出了托盘，并多输出了一个碗。这个结果支持新的现场配置有效，但分辨率和裁剪也发生了变化，所以目前属于配置级比较；套叠物体和小物体仍需要进一步验证。

## 6. Extend the Same Perception Interface to Tableware

同一套提示方法后来扩展到杯子、盘子和勺子。现场结果中盘子仍被识别成碗，因此任务层把相应容器接入共同的碗沿抓取流程，再由几何检查决定是否可执行。后两帧预测约一秒半。勺子目前只用于识别和避让，还没有对应的抓取方法。

## 7. Hardware Evidence: One Confirmed Placement, Then a Planning Stop

这次实机先把绿色碗放进托盘，观察确认后才处理杯子。杯子虽然有三维抓取候选，但接近姿态没有求出 IK，因此没有发出这一次抓取动作，整项任务记为部分完成。这个案例说明系统能够保留已经确认的进展，同时把剩余问题定位到运动规划阶段。

## 8. Implementation Gains and the Next Validation Step

这轮更新主要提高了三件事：任务到动作的对应更明确，现场视觉适配更容易复现，执行结果也能逐步核对。下一步先用已经改成本地调用的 Agent 接入逐轮选择，再在独立场景里测识别、落点和任务完成情况。目前已有局部成功的实机证据，整体稳定性还需要系统实验。
