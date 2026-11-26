"""Build the approved eight-slide research update from recorded evidence.

Only display crops/resizing are applied to experimental images. Notes contain
the Chinese spoken scripts only. Evidence and generation provenance stay in
separate manifests. No ROS, models, or robot processes are invoked.
"""
from pathlib import Path
import json
import re
import hashlib
from PIL import Image
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml.xmlchemy import OxmlElement
from pptx.oxml.ns import qn

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
ASSETS = OUT / 'assets'
ASSETS.mkdir(exist_ok=True)
WHITE, INK, TEAL, GRAY = 'FFFFFF', '18323F', '087F8C', '627583'
PALE, LINE, AMBER, BLUE = 'F2F6F7', 'DCE6E9', 'A76A16', '326C9D'
FONT = 'Arial'
prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333333), Inches(7.5)
prs.core_properties.title = 'Table Clearing with Grounded Planning and Visual Prompts'
prs.core_properties.subject = 'Implementation updates and experimental evidence, 18–28 October 2026'
prs.core_properties.author = 'Robotics Research'
prs.core_properties.keywords = 'YOLOE, visual prompts, symbolic planning, table clearing, Chinese speaker notes'
manifest = {'scope': 'This session: 2026-10-18 through 2026-10-28', 'assets': [], 'slides': []}
text_checks = []

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def crop(name, source, box=None, conceptual=False):
    src = Path(source)
    if not src.is_absolute(): src = ROOT / src
    im = Image.open(src).convert('RGB')
    if box: im = im.crop(box)
    dst = ASSETS / name
    im.save(dst)
    manifest['assets'].append({'file': str(dst.relative_to(OUT)), 'source': str(src),
        'source_sha256': sha(src), 'display_crop_xyxy': box, 'conceptual': conceptual,
        'processing': 'Display crop only; no semantic changes', 'sha256': sha(dst)})
    return dst

hero = crop('hero.png', 'debug_output/live_five_visual_prompts_20261022/capture/frame_001.png', (0,240,1010,800))
roles = crop('roles_display.png', ASSETS/'concept_responsibilities.png', (0,130,1672,790), True)
role_agent = crop('role_agent.png', ASSETS/'concept_responsibilities.png', (0,310,550,790), True)
role_symbolic = crop('role_symbolic.png', ASSETS/'concept_responsibilities.png', (560,330,1110,790), True)
role_executor = crop('role_executor.png', ASSETS/'concept_responsibilities.png', (1120,140,1672,790), True)
features = crop('features_display.png', ASSETS/'concept_visual_prompts.png', (430,175,925,815), True)
reference = crop('reference_scene.png', 'visual_prompt_library/images/live_table_20261022.png', (330,375,930,595))
live = crop('live_joint.png', 'debug_output/live_five_visual_prompts_20261022/results/image_001/table_2x.png')
before = crop('comparison_before.png', 'debug_output/bowl_tray_comparison_20261019/image_1/roi/current_pair/full_overlay.png', (340,380,930,610))
after = crop('comparison_after.png', 'debug_output/yoloe_joint_validation_20261022/gray/image_001/overlay.png', (340,380,930,610))
grasp = crop('grasp_detail.png', 'debug_output/place_execution/20261022_181955/round_0001/grasp_pose_overlay.png', (545,430,710,575))
placed = crop('placed_detail.png', 'debug_output/place_execution/20261022_181955/round_0005/detection_overlay.png', (340,375,600,580))
trial_before = crop('trial_before.png', 'debug_output/place_execution/20261022_181955/round_0001/detection_overlay.png', (330,370,930,610))
trial_after = crop('trial_after.png', 'debug_output/place_execution/20261022_181955/round_0005/detection_overlay.png', (330,370,930,610))

design = (OUT/'PPT_DESIGN_V2.md').read_text()
sections = re.split(r'^## [1-8]\. ', design, flags=re.M)[1:]
scripts = [re.search(r'^> (.+)$', s, re.M).group(1) for s in sections]
assert len(scripts) == 8

def rgb(c): return RGBColor.from_string(c)

def rect(s, x,y,w,h, fill, stroke=None):
    r=s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x),Inches(y),Inches(w),Inches(h))
    r.fill.solid(); r.fill.fore_color.rgb=rgb(fill)
    if stroke: r.line.color.rgb=rgb(stroke); r.line.width=Pt(.6)
    else: r.line.fill.background()
    # Suppress theme shadow/effects.
    sp=r._element.spPr
    effect=OxmlElement('a:effectLst'); sp.append(effect)
    style=r._element.find(qn('p:style'))
    if style is not None:
        ref=style.find(qn('a:effectRef'))
        if ref is not None: ref.set('idx','0')
    return r

def txt(s, value,x,y,w,h,size=18,color=INK,bold=False,align=None):
    r=s.shapes.add_textbox(Inches(x),Inches(y),Inches(w),Inches(h))
    tf=r.text_frame; tf.clear(); tf.word_wrap=True
    tf.margin_left=tf.margin_right=0
    tf.margin_top=tf.margin_bottom=0
    tf.vertical_anchor=MSO_ANCHOR.TOP
    for i, line in enumerate(value.split('\n')):
        p=tf.paragraphs[0] if i==0 else tf.add_paragraph()
        p.text=line; p.font.name=FONT; p.font.size=Pt(size)
        p.font.color.rgb=rgb(color); p.font.bold=bold
        p.space_before=Pt(0); p.space_after=Pt(3); p.line_spacing=1.08
        if align is not None: p.alignment=align
    text_checks.append({'slide':len(prs.slides),'text':value,'box':[x,y,w,h],'font_size':size})
    return r

def pic(s,path,x,y,w,h,back=None):
    if back: rect(s,x,y,w,h,back)
    iw,ih=Image.open(path).size
    scale=min(w/iw,h/ih)
    return s.shapes.add_picture(str(path), Inches(x+(w-iw*scale)/2), Inches(y+(h-ih*scale)/2),
        width=Inches(iw*scale),height=Inches(ih*scale))

def tag(s,value,x,y,w,color=TEAL):
    txt(s,value.upper(),x,y,w,.22,10,color,True)

def base(title,section,small='Implementation & experiments · 18–28 Oct 2026', title_size=30):
    s=prs.slides.add_slide(prs.slide_layouts[6])
    s.background.fill.solid(); s.background.fill.fore_color.rgb=rgb(WHITE)
    rect(s,.55,.34,.08,.18,TEAL)
    tag(s,section,.75,.32,11.6)
    txt(s,title,.6,.78,12.15,.84,title_size,INK,True)
    rect(s,.6,7.10,12.12,.012,LINE)
    txt(s,small,.6,7.21,11.6,.17,8.5,GRAY)
    txt(s,f'{len(prs.slides):02d} / 08',12.07,7.19,.66,.2,9,GRAY,align=PP_ALIGN.RIGHT)
    return s

def takeaway(s,value,y=6.45):
    rect(s,.6,y,.045,.40,TEAL)
    txt(s,value,.78,y+.025,11.9,.43,16,INK,True)

def foot(s,value,y=6.86):
    txt(s,value,.6,y,12.1,.2,10.5,GRAY)

def note(s,title,sources):
    body=scripts[len(prs.slides)-1]
    tf=s.notes_slide.notes_text_frame
    tf.text=body
    for p in tf.paragraphs:
        p.font.name='Noto Sans CJK SC'; p.font.size=Pt(14)
    manifest['slides'].append({'slide':len(prs.slides),'title':title,'speaker_notes':body,
                               'evidence_sources':sources})

def short_item(s,label,body,x,y,w=4.8):
    txt(s,label,x,y,w,.30,18,TEAL,True)
    txt(s,body,x,y+.42,w,.70,17,INK)

# 1 — A real setup and the two contributions.
s=base('','Research update')
txt(s,'Table Clearing',.65,1.03,5.25,.58,38,INK,True)
txt(s,'with Grounded Planning\nand Visual Prompts',.65,1.80,5.20,1.20,29,INK,True)
txt(s,'Implementation Updates\nand Experimental Evidence',.65,3.25,4.8,.65,18,GRAY)
rect(s,.65,4.23,.52,.045,TEAL)
txt(s,'Grounded task–execution interfaces',.65,4.52,5.0,.45,17,TEAL,True)
txt(s,'Scene-specific visual prompt adaptation',.65,5.11,5.0,.65,17,TEAL,True)
pic(s,hero,5.98,1.28,6.75,4.85,PALE)
tag(s,'Recorded robot workspace',6.12,6.24,6.4,GRAY)
takeaway(s,'How do task choices remain grounded in a changing tabletop scene?',6.61)
note(s,'Table Clearing with Grounded Planning and Visual Prompts',[
 'inplement_table.md','inplement_edu.md','debug_output/live_five_visual_prompts_20261022/capture/frame_001.png'])

# 2 — Concept illustration plus precise responsibilities, no architecture boxes.
s=base('Ground task intent through explicit responsibilities','Method 01 · Division of responsibility')
pic(s,role_agent,.70,1.95,3.7,2.55)
pic(s,role_symbolic,4.85,1.95,3.7,2.55)
pic(s,role_executor,9.00,1.68,3.7,2.85)
tag(s,'Conceptual illustration',.66,1.62,3.0,GRAY)
cols=[(.7,'Agent','Goal, priority,\nbounded choices','Task policy / valid references'),
      (4.85,'Symbolic layer','Measured state,\nadmissible actions','Object–grasp–slot candidates'),
      (9.0,'Executor','Full-path planning,\nmonitored motion','Execution / return-home status')]
for x,label,body,output in cols:
    txt(s,label,x,4.67,3.7,.35,21,TEAL,True)
    txt(s,body,x,5.12,3.7,.67,18,INK)
    txt(s,output,x,5.95,3.7,.30,12,GRAY)
takeaway(s,'Resolve semantic choices against the current observation before execution.')
foot(s,'Implemented: task-policy interface. Proposed: per-round VLM choice. Illustration shows the intended responsibility split.')
note(s,'Ground Task Intent Through Explicit Responsibilities',[
 'inplement_table.md','tools/table_agent_protocol.py','tools/place_rounds.py',
 '6_GAT_Edu/gat-arm-minimal/修改方法.md'])

# 3 — Actual target and observed effect, with the implementation changes.
s=base('Generate, check, execute, and confirm one action','Method 01 · Planning and state updates')
pic(s,grasp,.65,2.08,3.02,2.67,PALE)
pic(s,placed,3.92,2.08,3.02,2.67,PALE)
tag(s,'Grounded action',.67,1.78,3.0)
tag(s,'Observed effect',3.94,1.78,3.0)
txt(s,'Measured rim contact\nand tool orientation',.67,4.98,3.0,.66,16,INK)
txt(s,'New tray occupancy\nafter returning home',3.94,4.98,3.0,.66,16,INK)
txt(s,'Real target overlay; not evidence\nof physical finger contact.',.67,5.81,6.2,.40,11,GRAY)
short_item(s,'Ground the state','Object geometry, occupancy,\nand observation identity.',7.45,1.86,5.1)
short_item(s,'Validate each candidate','Check the full path; recompute\nrelease compensation; record failures.',7.45,3.18,5.1)
short_item(s,'Confirm the effect','Reobserve source and destination;\nupdate state after confirmation.',7.45,4.66,5.1)
takeaway(s,'Task progress follows observed effects, not only command completion.')
foot(s,'Symbolic layer: explicit state, candidate constraints, and an execution state machine. Recorded images: 22 Oct 2026.')
note(s,'Generate, Check, Execute, and Confirm One Action',[
 'tools/place_rounds.py','src/grasp_executor/grasp_executor/candidates.py',
 'debug_output/place_execution/20261022_181955/result.json'])

# 4 — Actual references and actual output, joined by conceptual features.
s=base('Adapt perception with a visual prompt library','Method 02 · Versioned scene adaptation')
tag(s,'01 / Reference scene',.67,1.77,3.6)
tag(s,'02 / Fixed visual features',4.65,1.77,3.8)
tag(s,'03 / Joint perception',8.98,1.77,3.8)
pic(s,reference,.65,2.38,3.75,2.30,PALE)
pic(s,features,4.79,2.10,3.36,2.90)
pic(s,live,8.85,2.38,3.85,2.30,PALE)
txt(s,'Real reference image',.67,4.86,3.6,.23,10,GRAY)
txt(s,'Conceptual illustration',4.83,5.04,3.3,.23,10,GRAY)
txt(s,'Real segmentation result',8.88,4.86,3.8,.23,10,GRAY)
txt(s,'Annotate objects with\nstable class identities.',.67,5.38,3.73,.66,18,INK)
txt(s,'Extract once; save\nfeatures in the checkpoint.',4.65,5.38,3.8,.66,18,INK)
txt(s,'Restore masks to the image\nand align with RGB-D.',8.88,5.38,3.85,.66,18,INK)
takeaway(s,'Traceable scene adaptation, without task-specific gradient training.')
foot(s,'One reference scene per profile. Versioned references, annotations and checkpoint. No reference-image encoding at runtime.')
note(s,'Adapt Perception with a Versioned Visual Prompt Library',[
 'tools/build_table_visual_prompt.py','visual_prompt_library/images/live_table_20261022.png',
 'src/yolo_vision/models/visual_prompt_releases/live_five_v001/manifest.json',
 'debug_output/live_five_visual_prompts_20261022/results/image_001/scene.json'])

# 5 — Matched display crops, transparent experimental condition differences.
s=base('A scene-specific configuration recovers gray-tray detection','Experiment 01 · Stored-image comparison',title_size=28)
tag(s,'Earlier configuration',.66,1.80,5.7,GRAY)
tag(s,'Adapted visual-prompt configuration',6.89,1.80,5.8)
pic(s,before,.65,2.17,5.85,2.46,PALE)
pic(s,after,6.83,2.17,5.85,2.46,PALE)
txt(s,'3 bowl labels',.66,4.93,3.1,.48,26,INK,True)
txt(s,'0 trays',4.11,4.93,2.2,.48,26,GRAY,True)
txt(s,'4 bowl labels',6.86,4.93,3.1,.48,26,INK,True)
txt(s,'1 tray',10.63,4.93,2.1,.48,26,TEAL,True)
txt(s,'Earlier two-model configuration\nInput 512',.68,5.59,5.72,.60,15,GRAY)
txt(s,'Gray-tray visual prompts\nInput 960',6.87,5.59,5.72,.60,15,GRAY)
takeaway(s,'The adapted configuration detects the gray tray; nested objects remain challenging.')
foot(s,'Same stored image; ROI and resolution also changed. Configuration comparison, not a prompt ablation. Counts are detector outputs.')
note(s,'A Scene-Specific Configuration Recovers Gray-Tray Detection',[
 'debug_output/bowl_tray_comparison_20261019/README.md',
 'debug_output/bowl_tray_comparison_20261019/image_1/roi/current_bowl/result.json',
 'debug_output/yoloe_joint_validation_20261022/gray/image_001/scene.json'])

# 6 — A genuine live result and individual prediction timings.
s=base('Extend the same perception interface to tableware','Experiment 02 · Live perception')
pic(s,live,.65,2.02,8.14,3.40,PALE)
txt(s,'Three frames: 4 bowl labels · 1 tray · 1 cup · 1 spoon',.67,5.65,8.1,.50,16,INK,True)
tag(s,'CPU prediction time',9.21,1.95,3.4)
for y,lab,value,color in [(2.41,'FRAME 1 · INITIALIZATION','3.16 s',GRAY),(3.39,'FRAME 2','1.50 s',TEAL),(4.37,'FRAME 3','1.53 s',TEAL)]:
    txt(s,lab,9.23,y,3.4,.23,10,GRAY,True)
    txt(s,value,9.2,y+.29,3.4,.56,31,color,True)
txt(s,'Plate labeled as bowl.\nSpoon: perception / avoidance only.',9.21,5.53,3.48,.69,13,GRAY)
takeaway(s,'Shared manipulation classes simplify integration; geometry determines graspability.')
foot(s,'22 Oct · live_five_v001 · input 960 · conf. 0.25. Time includes pre/postprocessing and mask mapping; excludes saving. Three nearby frames.')
note(s,'Extend the Same Perception Interface to Tableware',[
 'debug_output/live_five_visual_prompts_20261022/summary.csv',
 'debug_output/live_five_visual_prompts_20261022/README.md',
 'debug_output/live_containers_20261022/README.md','docs/杯口尺寸范围与恢复.md'])

# 7 — A real partial task: confirmed progress and a no-motion planning stop.
s=base('One confirmed placement, then a planning stop','Experiment 03 · Hardware evidence')
tag(s,'Before the first grasp',.67,1.80,5.8,GRAY)
tag(s,'After placement and reobservation',6.90,1.80,5.8)
pic(s,trial_before,.65,2.15,5.86,2.46,PALE)
pic(s,trial_after,6.83,2.15,5.86,2.46,PALE)
txt(s,'Bowl / confirmed',.67,4.96,5.8,.44,23,TEAL,True)
txt(s,'Cup / planning rejected',6.88,4.96,5.8,.44,23,AMBER,True)
txt(s,'Placed in the tray; visually confirmed.\nRobot returned home.',.68,5.51,5.7,.66,17,INK)
txt(s,'Approach IK failed for the remaining candidate.\nNo cup-grasp motion was issued.',6.89,5.51,5.77,.66,17,INK)
takeaway(s,'Recorded outcome: PARTIAL — verified progress is retained, unresolved action is stopped.')
foot(s,'22 Oct 2026, 18:19 · 1 verified placement. Diagnostic trial, not a full-table success or a success-rate estimate.')
note(s,'Hardware Evidence: One Confirmed Placement, Then a Planning Stop',[
 'debug_output/place_execution/20261022_181955/result.json',
 'debug_output/place_execution/20261022_181955/round_0001/detection_overlay.png',
 'debug_output/place_execution/20261022_181955/round_0005/detection_overlay.png'])

# 8 — Method changes mapped to supported gains, and one next experiment.
s=base('Implementation gains and the next validation step','Research status · Supported gains')
tag(s,'Implementation update',.75,1.90,5.2,GRAY)
tag(s,'Supported gain',6.43,1.90,5.8,GRAY)
rows=[('Grounded task interfaces','Explicit, checkable task-to-action choices'),
      ('Versioned visual prompts','Traceable adaptation to the tested scene'),
      ('Observation-based updates','Distinct motion and placement outcomes')]
for i,(a,b) in enumerate(rows):
    y=2.43+i*.92
    txt(s,a,.75,y,5.5,.44,21,INK,True)
    txt(s,b,6.43,y,5.9,.55,19,INK)
    rect(s,.75,y+.66,11.83,.012,LINE)
tag(s,'Next validation',.75,5.43,3)
txt(s,'Integrate local, per-round VLM object/slot selection;\nevaluate held-out perception and physical task completion.',.75,5.86,11.80,.79,22,TEAL,True)
foot(s,'Local transport tested. Per-round VLM loop remains proposed in this session; end-to-end model/robot validation is outstanding.')
note(s,'Implementation Gains and the Next Validation Step',[
 '6_GAT_Edu/gat_local/docs/LOCAL_DEBUG.md',
 '6_GAT_Edu/gat-arm-minimal/修改方法.md'])

destination=OUT/'Table_Clearing_Research_Update_EN_CN.pptx'
prs.save(destination)
(OUT/'evidence_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
(OUT/'layout_text_boxes.json').write_text(json.dumps(text_checks,ensure_ascii=False,indent=2)+'\n')
(OUT/'speaker_notes_zh.md').write_text('# 中文讲稿\n\n'+'\n\n'.join(
    f"## {x['slide']}. {x['title']}\n\n{x['speaker_notes']}" for x in manifest['slides'])+'\n')
print(destination)
print('Slides:',len(prs.slides),'Notes:',len(manifest['slides']))
