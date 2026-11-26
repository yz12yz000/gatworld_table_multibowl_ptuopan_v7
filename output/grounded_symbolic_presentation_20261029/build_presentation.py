"""Eight editable research slides, source-traceable assets and Chinese notes."""
from pathlib import Path
import json, shutil, hashlib, re
from PIL import Image
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[1]
A=OUT/'assets'; A.mkdir(exist_ok=True)
D=ROOT/'debug_output/implement1029_validation'
source_map={
 'initial.jpg':D/'gpt_replay_two_bowls/camera_rgb.jpg',
 'occupied.jpg':D/'gpt_replay_after_green/camera_rgb.jpg',
 'initial_overlay.jpg':D/'gpt_replay_two_bowls/agent_overlay.jpg',
 'occupied_overlay.jpg':D/'gpt_replay_after_green/agent_overlay.jpg',
 'storyboard.png':ROOT/'output/symbolic_agent_presentation_20261029/assets/agent_method_storyboard.png',
 'reference.jpg':ROOT/'src/yolo_vision/models/visual_prompt_releases/live_five_v001/reference_overlay.jpg',
 'multi.png':ROOT/'debug_output/live_five_visual_prompts_20261022/results/image_001/table_2x.png',
 'pattern.png':ROOT/'debug_output/yoloe_joint_validation_20261022/pattern/image_001/table_2x.png',
 'gray.png':ROOT/'debug_output/yoloe_joint_validation_20261022/gray/image_002/table_2x.png',
 'replay.png':D/'yolo_historical_replay/image_002/table_2x.png',
}
for name,src in source_map.items(): shutil.copyfile(src,A/name)
prs=Presentation(); prs.slide_width=Inches(13.333333); prs.slide_height=Inches(7.5)
prs.core_properties.title='A Grounded Symbolic Model for Robotic Table Clearing'
prs.core_properties.subject='Visual prompting, constrained layout planning, and closed-loop execution'
prs.core_properties.author='Tabletop Robotics Research'
C={'ink':'172E40','muted':'617381','teal':'087F86','blue':'526B8A','line':'DCE6E9','pale':'EFF6F6','amber':'B47C29','white':'FFFFFF'}
NOTES=[]; sources=[]
def text(s,v,x,y,w,h,size=20,color='ink',bold=False):
 sh=s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)); tf=sh.text_frame; tf.word_wrap=True
 tf.margin_left=tf.margin_right=tf.margin_top=tf.margin_bottom=0
 for i,ln in enumerate(v.split('\n')):
  p=tf.paragraphs[0] if i==0 else tf.add_paragraph(); p.text=ln; p.font.name='Lato'; p.font.size=Pt(size); p.font.bold=bold; p.font.color.rgb=RGBColor.from_string(C.get(color,color)); p.space_after=Pt(2); p.line_spacing=1.08
 return sh
def rect(s,x,y,w,h,c):
 sh=s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h)); sh.fill.solid(); sh.fill.fore_color.rgb=RGBColor.from_string(C.get(c,c)); sh.line.fill.background(); return sh
def base(section,title,subtitle):
 n=len(prs.slides)+1; s=prs.slides.add_slide(prs.slide_layouts[6]); s.background.fill.solid(); s.background.fill.fore_color.rgb=RGBColor(255,255,255)
 text(s,section.upper(),.58,.29,12,.23,10.5,'teal',True)
 text(s,title,.58,.76,12.2,.64,30,'ink',True)
 text(s,subtitle,.60,1.48,12.05,.51,16.5,'muted')
 rect(s,.60,7.09,12.14,.012,'line'); text(s,'GROUNDED SYMBOLIC MODEL  /  RESEARCH UPDATE  /  29 OCT 2026',.60,7.22,10,.16,8.4,'muted'); text(s,f'{n:02d} / 08',12.12,7.19,.65,.22,10,'muted')
 return s
def pic(s,name,x,y,w,h,crop=None):
 path=A/name; iw,ih=Image.open(path).size
 if crop:
  l,t,r,b=crop; aspect=(r-l)/(b-t)
 else: l,t,r,b=0,0,iw,ih; aspect=iw/ih
 # Fit viewport to source region; preserve aspect ratio.
 if w/h>aspect: nw=h*aspect; x+=(w-nw)/2; w=nw
 else: nh=w/aspect; y+=(h-nh)/2; h=nh
 sh=s.shapes.add_picture(str(path),Inches(x),Inches(y),width=Inches(w),height=Inches(h))
 sh.crop_left=l/iw; sh.crop_top=t/ih; sh.crop_right=1-r/iw; sh.crop_bottom=1-b/ih
 sh._element.nvPicPr.cNvPr.set('descr',f'{name}; original pixels preserved; viewport crop only. See asset_sources.json.')
 return sh
def note(s,v):
 s.notes_slide.notes_text_frame.text=v; NOTES.append(v)
 for p in s.notes_slide.notes_text_frame.paragraphs: p.font.name='Noto Sans CJK SC'; p.font.size=Pt(14)
def takeaway(s,v):
 rect(s,.60,6.48,12.14,.45,'pale'); text(s,v,.78,6.58,11.75,.28,15.3,'teal',True)
def label(s,v,x,y,w=6,c='teal'): return text(s,v,x,y,w,.3,12.3,c,True)
def source(s,v): text(s,v,.62,6.99,11.9,.12,6.4,'muted'); sources.append(v)
def item(s,num,title,body,x,y,w=4.6):
 text(s,num,x,y,.42,.3,12,'teal',True); text(s,title,x+.48,y-.02,w-.48,.39,19,'ink',True); text(s,body,x+.48,y+.42,w-.48,.71,16,'muted')

# 1
s=base('Research question','A Grounded Symbolic Model','Robotic table clearing through visual prompting, constrained planning, and verified execution')
pic(s,'initial.jpg',5.12,2.03,7.62,4.19,(210,300,1010,740))
text(s,'From observed objects\nto verified task progress',.62,2.13,4.35,.96,25,'ink',True)
item(s,'01','Ground the scene','Objects, tray geometry,\nand current occupancy.',.64,3.28,4.2)
item(s,'02','Constrain the choices','Feasible placements and\nlocally generated grasps.',.64,4.43,4.2)
item(s,'03','Verify the outcome','Update state only after\nfresh visual confirmation.',.64,5.58,4.2)
text(s,'Recorded scene • single camera • observation at the home pose',5.14,6.27,7.6,.24,11,'muted')
source(s,'Scope: current bowl-handling pipeline; no stacking or global packing optimality claim. Method: implement1029.md; tools/place_rounds.py.')
note(s,'这项工作的核心是建立一个由真实观测驱动的 Symbolic Model。它描述当前场景、生成可行选择，并根据动作后的观察更新任务状态。在这个基础上，我们引入视觉提示库和 Agent 布局规划，提高现场适配和任务安排的灵活性。这里的符号模型是明确状态、几何规则和执行检查的组合。')

# 2
s=base('Method 01 / State grounding','Ground the Symbolic State in Visual Evidence','The prompt library adapts perception; RGB-D measurements ground the task state.')
cols=[(.62,'01  VISUAL REFERENCES','reference.jpg','Annotated scene profiles\nFrozen prompts; no fine-tuning'),(4.77,'02  METRIC OBSERVATION','replay.png','Original-image masks + depth\nCalibration, centers, sizes, tray pose'),(8.91,'03  TASK STATE','occupied_overlay.jpg','Remaining targets + occupancy\nUncertain and pending states retained')]
for x,title,img,body in cols:
 label(s,title,x,2.14,3.8)
 pic(s,img,x,2.65,3.80,2.10,(330,375,930,595) if img=='occupied_overlay.jpg' else None)
 text(s,body,x,5.03,3.8,.90,16.5)
takeaway(s,'Reference image → visual evidence → measured geometry → explicit task state')
source(s,'Sources: tools/build_table_visual_prompt.py; clear_table_vision.json; recorded RGB-D replay, 29 Oct 2026. Reference example is not an independent test.')
note(s,'Symbolic Model 的状态来自视觉和深度测量。我们用参考图、标注和场景配置构建视觉提示库，提取并固定 YOLOE 的视觉提示，同时保存来源和版本。分割结果恢复到原图坐标后，再结合深度和标定，转换成物体位置、尺寸和托盘占用。位置不确定和等待确认的状态会保留，不会把漏检直接解释成任务完成。')

# 3
s=base('Method 02 / Feasible choices','Construct Actions with Geometric Constraints','Continuous measurements become finite, object-specific choices for task planning.')
pic(s,'geometry.png',.62,2.02,6.55,4.37)
label(s,'CONCEPTUAL ILLUSTRATION • NOT TO SCALE',.80,6.21,6.2,c='muted')
item(s,'01','Generate placement slots','Tray-local grid; observed boundaries;\nobject size and existing occupancy.',7.52,2.19,5.0)
item(s,'02','Check separation','‖pᵢ − pⱼ‖ > ρᵢ + ρⱼ + c\nρ: reserved / occupied radius; c: clearance.',7.52,3.51,5.0)
item(s,'03','Bind grasp geometry','Rim grasps are generated locally.\nRecompute release XY for each grasp.',7.52,4.84,5.0)
takeaway(s,'A feasible slot is a geometric option; the selected grasp still requires full-path planning.')
source(s,'Implementation: placement_grid.py; ClearTableSession.check_layout(); candidate-specific compensation described in implement_new2.md.')
note(s,'本地模型先根据物体尺寸、托盘边界和已有占用生成候选位置，再筛除不满足间距的位置。图中的圆盘表示用于检查的占用范围，实际约束由测量和配置共同决定。抓取候选同样由本地几何模块产生。由于夹持点位于碗沿，每次更换抓法时，都需要重新计算释放补偿，随后再检查完整运动路径。')

# 4
s=base('Method 03 / Planning update','From Fixed Rules to Explicit Remaining Layouts','The Agent proposes an arrangement within the choices supplied by the Symbolic Model.')
xs=[.68,3.05,7.95]; ws=[2.17,4.55,4.62]
rect(s,.60,2.13,12.14,.57,'pale')
for x,w,v in zip(xs,ws,['DECISION','LOCAL SYMBOLIC POLICY','AGENT-ASSISTED PLANNING']): text(s,v,x,2.30,w,.25,12.4,'teal',True)
rows=[('Object order','Largest first; distance tie-break','Proposed order of actionable objects'),('Placement','Geometric filtering + fixed ranking','Select from local placement candidates'),('Look-ahead','Preserve options for the next-largest bowl','Explicit layout for all actionable objects'),('Execution','One object, then observe again','One object, then observe again')]
for i,row in enumerate(rows):
 y=2.92+i*.70
 for j,v in enumerate(row): text(s,v,xs[j],y,ws[j],.53,16.1,'ink',j==0)
 rect(s,.67,y+.56,12.0,.009,'line')
text(s,'Shared foundation',.69,5.98,2.1,.28,15,'teal',True)
text(s,'Same perception, geometry, grasp candidates, and motion checks.',3.05,5.98,9.4,.32,17)
takeaway(s,'Validate the full tentative layout; plan and execute only its first object.')
source(s,'Current v3: Agent chooses object_id + slot_id; local execution retains available grasps. Sources: implement1029.md; tools/place_rounds.py.')
note(s,'原来的 Symbolic Model 已经有大碗优先和保留后续空间的规则，并不是只看当前一个空位。此次更新让 Agent 显式安排所有剩余物体的位置与顺序。它仍然从本地候选中选择，整份布局通过几何检查后，只对第一件规划和执行。具体抓法继续由本地模块处理，后续布局在新观察下重新评估。')

# 5
s=base('Method 04 / State transitions','Execute One Action, Verify Its Effect','A completed robot motion creates a pending result; fresh observations establish task progress.')
pic(s,'storyboard.png',.62,1.97,12.1,3.12)
for x,h,b in [(.70,'01  VALIDATE','Check the tentative layout;\nplan the selected object’s full path.'),(4.85,'02  EXECUTE ONE','Place one object and return home.\nDo not commit the remaining layout.'),(8.98,'03  CONFIRM','Source cleared; matching tray object;\nprior occupancy kept; two stable views.')]:
 label(s,h,x,5.48,3.72); text(s,b,x,5.91,3.72,.54,14.5)
text(s,'Conceptual illustration • translucent bowls indicate tentative destinations',.72,5.17,8,.18,9,'muted')
takeaway(s,'Repair invalid layouts before motion; stop on uncertain execution outcomes.')
source(s,'Sources: ClearTableSession.observe(), record_motion(); implement1029.md. Remaining layout entries have no precomputed motion guarantee.')
note(s,'这里把动作完成和任务完成分开。机械臂执行并返程后，系统检查源位置是否消失、托盘内是否出现对应物体，以及已有占用是否保留。连续观察确认后才增加完成数量，再按实际落点安排下一件。布局冲突可以在运动前修改，但已经发出运动后的异常不能靠自动换候选继续抓取。')

# 6
s=base('Experiment 01 / Visual prompting','Scene Adaptation with Visible Failure Cases','Recorded results • 22 October 2026 • model and data conditions shown for each example')
label(s,'PATTERN PROFILE / RECORDED IMAGE',.63,2.11,5.4)
pic(s,'pattern.png',.63,2.48,5.37,1.38)
label(s,'GRAY PROFILE / REFERENCE IMAGE',.63,4.11,5.4)
pic(s,'gray.png',.63,4.47,5.37,1.47)
label(s,'LIVE_FIVE_V001 / NEW CAMERA CAPTURE',6.37,2.11,6.35)
pic(s,'multi.png',6.37,2.61,6.35,2.33)
text(s,'Plate detected as “bowl”',6.39,5.14,6.30,.37,21,'amber',True)
text(s,'Task-class merging does not establish better classification\nor prove that the object is graspable.',6.39,5.64,6.30,.64,16,'muted')
takeaway(s,'Versioned references support reproducible adaptation; generalization remains to be measured.')
source(s,'Sources: yoloe_joint_validation_20261022; live_five_visual_prompts_20261022/README.md. Confidence values are not accuracy measurements.')
note(s,'这里展示不同托盘外观和多物体场景下的真实识别结果。灰托盘示例属于参考图，不能作为独立泛化验证。右侧新采集图片中，盘子区域被检测出来，但类别被识别成碗。后续类别合并统一了任务处理口径，不能解释为分类性能已经改善，也不能替代抓取几何验证。')

# 7
s=base('Experiment 02 / Recorded-scene replay','Layout, Repair, and Replanning','The same geometric constraints support local selection and Agent-proposed layouts.')
for x,name,lab in [(.64,'initial_overlay.jpg','INITIAL OBSERVATION'),(6.83,'occupied_overlay.jpg','NEW OCCUPANCY OBSERVATION')]:
 label(s,lab,x,2.12,5.85)
 pic(s,name,x,2.56,5.85,2.145,(330,375,930,595))
text(s,'Two-object layout',.65,4.96,5.85,.34,20,'ink',True)
text(s,'Same first choice as the local policy.\nOnly the first object is bound for execution.',.65,5.40,5.85,.66,16)
text(s,'Replan the remaining object',6.84,4.96,5.85,.34,20,'ink',True)
text(s,'Different valid placement after green-bowl occupancy.\nCenter separation: local 224.2 mm; Agent 257.8 mm.',6.84,5.40,5.85,.66,16)
takeaway(s,'Injected conflict: rejected locally → specific spacing feedback → valid revised layout.')
source(s,'29 Oct 2026: three GPT replay cases passed; zero motion/gripper commands. Sources: implement1029_validation/summary.json; symbolic_agent_comparison.json.')
note(s,'回放验证了整体安排、冲突修正和基于新占用重规划三个环节。初始场景中，两种方法的第一步选择一致。绿碗已经入盘的历史场景中，Agent 选择了另一处合法位置，与绿碗的中心间距更大，但单个案例不能证明总体更优。冲突案例由测试程序主动注入，Agent 根据具体间距反馈修正。此次回放没有发出机械臂或夹爪动作。')

# 8
s=base('Evidence and next steps','What Has Been Established','A grounded symbolic execution layer with visual adaptation and revisable task-level planning.')
rows=[('Visual adaptation','Versioned references and recorded-image outputs'),('Task reasoning','Explicit layouts, constraint rejection, and repair'),('State management','Observed occupancy and replayed replanning')]
for i,(h,b) in enumerate(rows):
 y=2.16+i*.66; text(s,h,.66,y,3.10,.34,18,'teal',True); text(s,b,3.84,y,8.82,.38,18); rect(s,.66,y+.47,12,.009,'line')
for x,num,lab in [(.70,'1,088','Workspace tests'),(3.80,'26','Agent tests'),(6.90,'7','Isolated ROS checks'),(10.0,'16','MoveIt checks')]:
 text(s,num,x,4.42,2.7,.55,33,'ink',True); text(s,lab,x,5.04,2.7,.32,13.5,'muted')
text(s,'No physical execution in the 29 Oct validation; no measured task success rate.',.69,5.66,12,.34,17,'amber',True)
takeaway(s,'Next: matched-scene comparisons and physical trials of completion, placement error, and task time.')
source(s,'Sources: docs/implement1029_validation.md; debug_output/implement1029_validation/summary.json. MoveIt tests use synthetic feedback/execution interfaces.')
note(s,'当前已经建立了从观测、候选生成、布局检查到执行确认的完整衔接，并完成了回放和软件联调。这里的测试数量反映软件验证范围，不是机器人任务成功率。下一步是在相同场景和约束下比较本地规则与 Agent 安排，再用实机测量任务完成率、放置误差和总耗时，判断这些更新带来的实际收益。')

DECK=OUT/'Grounded_Symbolic_Table_Clearing_EN_CN.pptx'; prs.save(DECK)
(OUT/'中文演讲备注.txt').write_text('\n\n'.join(f'第 {i+1} 页\n{v}' for i,v in enumerate(NOTES)))
manifest={k:{'source':str(v),'sha256':hashlib.sha256((A/k).read_bytes()).hexdigest()} for k,v in source_map.items()}
manifest['geometry.png']={'source':'built-in image_gen','prompt':'image_prompt.txt','model':'not exposed','sha256':hashlib.sha256((A/'geometry.png').read_bytes()).hexdigest()}
(OUT/'asset_sources.json').write_text(json.dumps({'assets':manifest,'slide_sources':sources,'generated_illustrations':['geometry.png','storyboard.png']},ensure_ascii=False,indent=2))
# Structural checks; rendered slides are inspected separately.
check=Presentation(DECK); assert len(check.slides)==8
issues=[]
for i,s in enumerate(check.slides):
 assert re.search('[\u4e00-\u9fff]',s.notes_slide.notes_text_frame.text)
 for sh in s.shapes:
  if sh.left<0 or sh.top<0 or sh.left+sh.width>check.slide_width+100 or sh.top+sh.height>check.slide_height+100: issues.append([i+1,'outside slide'])
  if sh.has_text_frame and re.search('[\u4e00-\u9fff]',sh.text): issues.append([i+1,'Chinese on slide'])
assert not issues,issues
(OUT/'validation.json').write_text(json.dumps({'slides':8,'chinese_notes':8,'english_slide_text':True,'bounds_check':'passed','sources_recorded':True,'render_inspection':'pending'},indent=2))
print(DECK)
