"""Editable research slides; original photos remain unchanged in the package."""
import json
import math
import shutil
import hashlib
from pathlib import Path

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.oxml.xmlchemy import OxmlElement
from pptx.oxml.ns import qn
from PIL import Image

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
DATA = ROOT/'debug_output/implement1029_validation'
ASSETS = OUT/'assets'
FONT = 'Lato'
WHITE, INK, MUTED, LINE = 'FFFFFF', '182D3E', '62717C', 'DDE4E8'
SYM, AGENT, GREEN, CREAM = '526B8A', '007F86', '71813B', 'B68635'
PALE = 'F0F7F7'
W, H = 13.333333, 7.5
DECK = OUT/'Symbolic_vs_Agent_Tabletop_Planning_EN_CN.pptx'
comparison = json.loads((DATA/'symbolic_agent_comparison.json').read_text())
scene0 = json.loads((DATA/'gpt_replay_two_bowls/scene.json').read_text())
scene1 = json.loads((DATA/'gpt_replay_after_green/scene.json').read_text())
request0 = json.loads((DATA/'gpt_replay_two_bowls/agent_request.json').read_text())
copy_sources = {
    'initial_scene.jpg': DATA/'gpt_replay_two_bowls/camera_rgb.jpg',
    'occupied_tray.jpg': DATA/'gpt_replay_after_green/camera_rgb.jpg',
    'initial_agent_overlay.jpg': DATA/'gpt_replay_two_bowls/agent_overlay.jpg',
    'occupied_agent_overlay.jpg': DATA/'gpt_replay_after_green/agent_overlay.jpg',
}
for name, source in copy_sources.items():
    shutil.copyfile(source, ASSETS/name)

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(W), Inches(H)
prs.core_properties.title = 'Tabletop Clearing: Symbolic Planning vs. Agent-Guided Planning'
prs.core_properties.subject = 'Method comparison and recorded-scene results; Chinese speaker notes'
prs.core_properties.author = 'Tabletop Robotics Research'
prs.core_properties.keywords = 'robotics, symbolic planning, agent, tabletop clearing, layout planning'
notes = []
markers = []


def rgb(value):
    return RGBColor.from_string(value)


def text(slide, value, x, y, w, h, size=20, color=INK, bold=False, align=None):
    shape = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = shape.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = 0
    tf.margin_top = tf.margin_bottom = 0
    for i, value_line in enumerate(value.split('\n')):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = value_line
        p.font.name = FONT
        p.font.size = Pt(size)
        p.font.bold = bold
        p.font.color.rgb = rgb(color)
        p.space_after = Pt(3)
        p.line_spacing = 1.04
        if align is not None:
            p.alignment = align
    return shape


def rect(slide, x, y, w, h, color):
    sh = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    sh.fill.solid()
    sh.fill.fore_color.rgb = rgb(color)
    sh.line.fill.background()
    return sh


def line(slide, x1, y1, x2, y2, color=LINE, width=1, dashed=False):
    sh = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    sh.line.color.rgb = rgb(color)
    sh.line.width = Pt(width)
    if dashed:
        sh.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    return sh


def slide_base(number, section, title, subtitle=None):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = rgb(WHITE)
    text(s, section.upper(), .58, .30, 10.8, .22, 10.5, AGENT, True)
    text(s, title, .58, .73, 12.15, .60, 31, INK, True)
    if subtitle:
        text(s, subtitle, .60, 1.43, 12.0, .48, 17, MUTED)
    line(s, .58, 7.10, 12.75, 7.10)
    text(s, 'TABLETOP CLEARING  /  METHOD COMPARISON', .60, 7.21, 8, .15, 8.5, MUTED)
    text(s, f'{number:02d} / 07', 11.8, 7.19, .95, .20, 10, MUTED, align=PP_ALIGN.RIGHT)
    return s


def note(slide, body):
    tf = slide.notes_slide.notes_text_frame
    tf.text = body
    for p in tf.paragraphs:
        p.font.name = 'Noto Sans CJK SC'
        p.font.size = Pt(14)
    notes.append(body)


def photo(slide, filename, x, y, w, h, crop=None):
    path = ASSETS/filename
    iw, ih = Image.open(path).size
    pic = slide.shapes.add_picture(str(path), Inches(x), Inches(y), width=Inches(w), height=Inches(h))
    if crop:
        x0, y0, x1, y1 = crop
        assert abs((x1-x0)/(y1-y0) - w/h) < .015
        pic.crop_left, pic.crop_top = x0/iw, y0/ih
        pic.crop_right, pic.crop_bottom = 1-x1/iw, 1-y1/ih
    pic._element.nvPicPr.cNvPr.set('descr', f'Source asset: {filename}; source image unmodified; PowerPoint viewport crop only.')
    return pic


def project(scene, xy):
    m = scene['tray']['base_xy_to_pixel']
    uv = [sum(row[j]*[xy[0], xy[1], 1.][j] for j in range(3)) for row in m]
    return uv[0]/uv[2], uv[1]/uv[2]


def marker(slide, scene, xy, crop, viewport, label, color, provisional=False):
    u, v = project(scene, xy)
    x0, y0, x1, y1 = crop
    x, y, w, h = viewport
    px, py = x+(u-x0)/(x1-x0)*w, y+(v-y0)/(y1-y0)*h
    assert x < px < x+w and y < py < y+h
    r = .14
    sh = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(px-r), Inches(py-r), Inches(2*r), Inches(2*r))
    sh.fill.solid()
    sh.fill.fore_color.rgb = rgb(WHITE if provisional else color)
    sh.line.color.rgb = rgb(color)
    sh.line.width = Pt(2)
    if provisional:
        sh.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    tf = sh.text_frame
    tf.clear()
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.text = label
    p.alignment = PP_ALIGN.CENTER
    p.font.name = FONT
    p.font.size = Pt(11)
    p.font.bold = True
    p.font.color.rgb = rgb(color if provisional else WHITE)
    markers.append(dict(slide=len(prs.slides), label=label, world_xy=xy, source_pixel=[u,v], slide_xy=[px,py]))
    return px, py


def small_label(slide, value, x, y, color=AGENT, w=6):
    text(slide, value, x, y, w, .30, 13, color, True)


# 1 — task and comparison, no separate title-only slide.
s = slide_base(1, 'Research update · 29 October 2026', 'Tabletop clearing',
               'Symbolic planning vs. Agent-guided planning')
photo(s, 'initial_scene.jpg', 5.15, 2.05, 7.60, 4.66, crop=(220, 300, 980, 766))
text(s, 'Transfer the bowls\nfrom the table into the tray.', .62, 2.20, 4.18, .95, 23, INK, True)
small_label(s, 'SYMBOLIC PLANNER', .62, 3.65, SYM, 4)
text(s, 'Select the next object and\nplacement using fixed rules.', .62, 4.06, 4.12, .80, 20)
small_label(s, 'AGENT-GUIDED PLANNER', .62, 5.20, AGENT, 4)
text(s, 'Arrange the remaining objects\nand execute the first.', .62, 5.61, 4.12, .80, 20)
text(s, 'Single camera · Static tabletop · Observation at home', 5.15, 6.79, 7.5, .20, 11, MUTED)
note(s, '我们研究的是桌面物体向托盘的逐件收纳。原系统通过预设规则选择物体和位置，现在引入 Agent，让它根据场景安排剩余物体的布局与顺序。下面比较这两种方法如何决策，以及在相同场景下产生什么结果。')

# 2 — original autonomous symbolic planner with real one-step lookahead.
s = slide_base(2, 'Method 01 · Symbolic planning', 'Rule-based sequential placement',
               'Choose the next action using geometry and a predefined ranking.')
photo(s, 'symbolic_method_illustration.png', 5.95, 2.00, 6.80, 4.533333)
items = [
    ('Estimate the scene', 'Object sizes, tray geometry, and occupancy.'),
    ('Prioritize the largest bowl', 'Select the next object using a fixed rule.'),
    ('Rank feasible placements', 'Leave space for the next bowl; prefer edges.'),
    ('Execute and observe again', 'Repeat the same rule on the updated scene.'),
]
for i, (heading, body) in enumerate(items):
    y = 2.16+i*1.03
    text(s, f'{i+1:02d}', .62, y+.03, .37, .30, 13, SYM, True)
    text(s, heading, 1.10, y, 4.7, .38, 20, INK, True)
    text(s, body, 1.10, y+.44, 4.55, .51, 16.5, MUTED)
text(s, 'One-step lookahead preserves feasible positions for the next-largest bowl.', .62, 6.62, 11.8, .33, 16, SYM)
text(s, 'Method illustration', 10.90, 6.40, 1.85, .20, 10, MUTED, align=PP_ALIGN.RIGHT)
note(s, '原方法先建立物体尺寸和托盘占用，再按大碗优先选择目标。放置位置通过几何筛选和固定评分确定，其中已经包含给下一只大碗留空间的考虑。每次确定当前一件的动作，执行后重新观察，再应用同一套规则。')

# 3 — agent method, scene storyboard instead of a software flowchart.
s = slide_base(3, 'Method 02 · Agent-guided planning', 'Arrange the remaining objects',
               'Input: RGB images + object geometry + tray occupancy + feasible placement candidates')
photo(s, 'agent_method_storyboard.png', .60, 1.92, 12.15, 4.05)
cols = [(.62, '1  Propose an ordered layout', 'Assign positions and order\nfor all remaining actionable objects.'),
        (4.76, '2  Validate and execute one', 'Validate the full layout locally;\nexecute only the first object.'),
        (8.88, '3  Observe and replan', 'Return home, update occupancy,\nand arrange the remaining objects.')]
for x, heading, body in cols:
    text(s, heading, x, 5.99, 3.85, .35, 17.5, AGENT, True)
    text(s, body, x, 6.43, 3.85, .56, 15, INK)
text(s, 'Method illustration · translucent bowls indicate proposed destinations', .65, 5.73, 7.5, .18, 9, MUTED)
note(s, 'Agent 接收图像，以及本地模型计算出的物体尺寸、已有占用和合法候选位置。它为所有剩余物体同时安排位置和顺序，形成一份暂定布局。本地检查整份布局后，只对第一件物体规划具体抓取和运动。机械臂返回初始位后重新观察，把实际落点更新为占用，再安排下一轮。')

# 4 — shared initial scene, identical first action, different decision scope.
s = slide_base(4, 'Comparison 01 · Recorded-scene replay', 'Same first action, different planning scope',
               'Both methods receive the same two-bowl scene and geometric configuration.')
crop = (335, 365, 925, 600)
view_left, view_right = (.62, 2.47, 5.90, 2.35), (6.83, 2.47, 5.90, 2.35)
small_label(s, 'SYMBOLIC PLANNER', .62, 2.04, SYM)
small_label(s, 'AGENT-GUIDED PLANNER', 6.83, 2.04, AGENT)
photo(s, 'initial_scene.jpg', *view_left, crop=crop)
photo(s, 'initial_scene.jpg', *view_right, crop=crop)
marker(s, scene0, comparison[0]['symbolic']['xy'], crop, view_left, '1', SYM)
marker(s, scene0, comparison[0]['agent']['xy'], crop, view_right, '1', AGENT)
second = comparison[0]['agent']['layout'][1]
second_slot = next(slot for c in request0['choices'] if c['object_id']==second['object_id']
                   for slot in c['slots'] if slot['slot_id']==second['slot_id'])
marker(s, scene0, second_slot['xy'], crop, view_right, '2', AGENT, provisional=True)
text(s, '1  Green bowl: next action', .62, 5.11, 5.90, .39, 21, SYM, True)
text(s, 'Future space is evaluated by the ranking score.', .62, 5.65, 5.90, .63, 17.5, MUTED)
text(s, '1  Green bowl     2  Light bowl', 6.83, 5.11, 5.90, .39, 21, AGENT, True)
text(s, 'The second destination is explicitly proposed.\nOnly the first object is passed to the executor.', 6.83, 5.65, 5.90, .66, 17.5, MUTED)
rect(s, .62, 6.56, 12.11, .40, PALE)
text(s, 'Identical first placement; the Agent also specifies the remaining arrangement.', .83, 6.62, 11.8, .28, 17, AGENT, True)
note(s, '在这个初始场景中，两种方法第一步的选择一致，都是先处理绿碗，位置也相同。区别在于原方法通过评分考虑后续空间，而 Agent 明确给出了两只碗的位置关系和顺序。右图的第二个位置仍然是暂定安排，本轮只把绿碗交给执行程序。')

# 5 — same occupied scene, exact projected selected locations.
s = slide_base(5, 'Comparison 02 · Recorded-scene replay', 'Different placements in an occupied tray',
               'The green bowl is already in the tray; both methods select the remaining light bowl.')
small_label(s, 'SYMBOLIC PLANNER', .62, 2.04, SYM)
small_label(s, 'AGENT-GUIDED PLANNER', 6.83, 2.04, AGENT)
photo(s, 'occupied_tray.jpg', *view_left, crop=crop)
photo(s, 'occupied_tray.jpg', *view_right, crop=crop)
marker(s, scene1, comparison[1]['symbolic']['xy'], crop, view_left, 'S', SYM)
marker(s, scene1, comparison[1]['agent']['xy'], crop, view_right, 'A', AGENT)
old_distance = comparison[1]['symbolic']['distance_to_occupied_bowl_mm']
new_distance = comparison[1]['agent']['distance_to_occupied_bowl_mm']
for x, val, color in [(.62, old_distance, SYM), (6.83, new_distance, AGENT)]:
    text(s, f'{val:.1f} mm', x, 5.08, 5.8, .60, 35, color, True)
    text(s, 'Planned bowl-center separation', x, 5.79, 5.8, .34, 15.5, MUTED)
text(s, f'Required minimum: {comparison[1]["required_distance_mm"]:.1f} mm', .62, 6.43, 4.1, .30, 15, MUTED)
text(s, f'+{new_distance-old_distance:.1f} mm separation with the Agent-selected placement', 4.65, 6.41, 8.08, .36, 18, AGENT, True, PP_ALIGN.RIGHT)
note(s, '绿碗入盘后，两种方法都继续处理浅色碗，但选中了不同的位置。原方法按照固定排序选择，Agent 根据当前画面和已有占用选择了另一处候选。在这组场景中，Agent 的选择与绿碗之间留出了更大的间距，由二百二十四点二毫米增加到二百五十七点八毫米。')

# 6 — method comparison tied to the two observed cases.
s = slide_base(6, 'Comparison · Decision logic and results', 'How the two planning methods differ',
               'The decision layer changes; the perception and motion pipeline is shared.')
xs = [.62, 3.48, 8.05]
widths = [2.60, 4.22, 4.68]
text(s, 'DIMENSION', xs[0], 2.05, widths[0], .30, 12, MUTED, True)
text(s, 'SYMBOLIC PLANNER', xs[1], 2.05, widths[1], .30, 13, SYM, True)
text(s, 'AGENT-GUIDED PLANNER', xs[2], 2.05, widths[2], .30, 13, AGENT, True)
line(s, .62, 2.45, 12.73, 2.45, width=1.4)
rows = [
    ('Object order', 'Predefined priority', 'Agent-selected order'),
    ('Future arrangement', 'One-step spatial lookahead', 'Explicit remaining-object layout'),
    ('Placement choice', 'Fixed candidate ranking', 'Scene-conditioned selection'),
    ('New observation', 'Reapply ranking rules', 'Regenerate the remaining layout'),
    ('Initial scene', 'Green bowl at the selected corner', 'Same action + second destination'),
    ('Occupied tray', '224.2 mm center separation', '257.8 mm center separation'),
]
for i, row in enumerate(rows):
    y = 2.62 + i*.60
    for j, value in enumerate(row):
        text(s, value, xs[j], y, widths[j], .41, 17.2 if j else 17.5,
             AGENT if j==2 else INK, bold=(j==0))
    line(s, .62, y+.46, 12.73, y+.46, width=.6)
text(s, 'Shared: perception · geometry · grasp generation · motion execution', .62, 6.57, 12.1, .33, 16.5, MUTED)
note(s, '两种方法都使用相同的感知、几何和抓放能力，变化主要发生在任务决策层。原方法把优先级和位置选择写在规则里，Agent 则结合当前场景生成剩余布局。实验中既出现了相同的第一步，也出现了已有占用下不同的位置选择。')

# 7 — integrate the roles, with one scene vignette rather than boxes.
s = slide_base(7, 'Conclusion · A combined planning approach', 'Agent reasoning with symbolic execution',
               'Whole-layout reasoning with observation-driven, one-object execution.')
img_w, img_h = Image.open(ASSETS/'agent_method_storyboard.png').size
third_x = img_w*2/3
pic_ratio = (img_w-third_x)/img_h
photo(s, 'agent_method_storyboard.png', 8.10, 2.06, 4.65*pic_ratio, 4.65,
      crop=(third_x, 0, img_w, img_h))
conclusion = [
    ('Agent', 'Determines the arrangement\nand execution order.', AGENT),
    ('Symbolic model', 'Supplies geometry, feasible placements,\nand grasp candidates.', SYM),
    ('Robot', 'Executes one object, then returns\nfor the next observation.', INK),
]
for i, (heading, body, color) in enumerate(conclusion):
    y = 2.23+i*1.35
    text(s, heading, .65, y, 6.9, .38, 22, color, True)
    text(s, body, .65, y+.48, 6.9, .72, 22, INK)
text(s, 'Plan the arrangement. Execute one. Update from observation.', .65, 6.60, 12.1, .34, 19, AGENT, True)
note(s, '现在的方案把 Agent 的场景理解和整体安排，与原有 Symbolic Model 的几何和动作能力结合起来。每轮考虑全部剩余物体，每次执行一件，并根据实际观察继续安排。这就是此次方法变化的核心。')

# Editable source text and images are preserved in the pptx; notes contain speech only.
for slide in prs.slides:
    for shape in slide.shapes:
        sp_pr = shape._element.find(qn('p:spPr'))
        if sp_pr is not None and sp_pr.find(qn('a:effectLst')) is None:
            sp_pr.append(OxmlElement('a:effectLst'))
prs.save(DECK)
(OUT/'中文演讲备注.txt').write_text('\n\n'.join(f'第 {i+1} 页\n{n}' for i,n in enumerate(notes))+'\n', encoding='utf-8')
shutil.copyfile(DATA/'symbolic_agent_comparison.json', OUT/'comparison_data.json')
manifest = dict(
    slide_count=len(prs.slides), slide_language='English', speaker_notes_language='Chinese',
    image_generation=dict(mode='built-in image_gen', prompts='image_prompts.json',
                          assets=['assets/agent_method_storyboard.png','assets/symbolic_method_illustration.png']),
    evidence_images={name:dict(source=str(src), sha256=hashlib.sha256(src.read_bytes()).hexdigest())
                     for name,src in copy_sources.items()},
    annotations=markers,
    comparison_source=str(DATA/'symbolic_agent_comparison.json'),
    pptx=str(DECK),
)
(OUT/'asset_sources.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+'\n')
print(DECK)
print('7 English slides; 7 Chinese speaker notes; exact source-coordinate annotations.')
