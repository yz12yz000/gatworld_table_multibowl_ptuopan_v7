# Table Clearing — Research Update

完成日期：2026-10-29。汇报范围为本次会话中 2026-10-18 至 2026-10-28 的修改与实验。

## 交付文件

- [英文 PPTX，含逐页中文备注](Table_Clearing_Research_Update_EN_CN.pptx)
- [PDF 预览](Table_Clearing_Research_Update_EN_CN.pdf)
- [8 页总览](Slide_Overview.png)
- [中文讲稿](speaker_notes_zh.md)

共 8 页，按约 10–12 分钟汇报设计。PowerPoint 中打开“备注”或“演示者视图”即可查看中文讲稿。备注只保留口述内容；证据来源和制作说明保存在独立文件中。

## 内容与证据

1. 真实收桌面场景与两项方法改造。
2. Agent、symbolic 层和执行器的职责。
3. 候选生成、路径检查、逐候选补偿与放后确认。
4. 版本化 YOLOE 视觉提示库。
5. 相同保存图像上的旧配置与灰托盘适配配置对比。
6. 现场多物体检测及三帧预测耗时。
7. 18:19 实机任务：确认一只碗放置，杯子因接近姿态 IK 失败停止。
8. 已支持的收益和本地逐轮 VLM 的下一步验证。

实验图片仅裁剪和等比例缩放，没有生成或修改实验结果。所有图片来源、裁剪范围、来源 SHA-256 与各页依据保存在 [evidence_manifest.json](evidence_manifest.json)。

第 5 页前后配置的模型、ROI 和分辨率存在差异，因此页面明确标为配置比较，不作独立的提示方法消融结论。检测输出数不作为准确率。第 6 页首帧包含初始化，耗时是含预处理、预测、后处理及掩膜映射的预测耗时。第 7 页为部分完成案例，不代表完整清桌或成功率统计。逐轮 VLM 选择在本次会话中仍是后续设计。

## 原理插画

第 2 页和第 4 页使用内置 `image_gen.imagegen` 工具生成的概念插画。用户要求的型号为 GPT-image-2；该工具响应没有暴露具体底层型号，因此本交付不声称已确认特定型号。原始输出已复制到本项目 `assets/`。

完整提示词、工具信息和原始保存路径见 [image_generation.json](image_generation.json)。幻灯片中生成式部分均标为 `Conceptual illustration`，与真实实验图明确区分。

## 检查与复现

已检查 8 页结构、8 段中文备注、备注与设计稿一致性、英文页面内容、证据文件存在性、页面边界及 PDF 导出的文字完整性。检查结果见 [validation.json](validation.json)。逐页渲染位于 `preview/`，并完成总览与重点页面视觉检查。

制作脚本：`build_presentation.py`；结构及导出检查：`validate_presentation.py`。使用 Python 的 python-pptx / Pillow 组装，LibreOffice 导出 PDF，Poppler 渲染预览。

字体为 Arial（本机渲染使用可用替代字体），中文备注指定 Noto Sans CJK SC。跨平台字体替换可能造成轻微排版变化，PDF 保留已检查的版式。

本次制作未启动视觉模型、ROS 或机器人动作。
