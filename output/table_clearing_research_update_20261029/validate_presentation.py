"""Validate the delivered slide/notes structure and PDF text preservation."""
from pathlib import Path
from collections import Counter
import hashlib
import json
import re
from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[1]
PPT=OUT/'Table_Clearing_Research_Update_EN_CN.pptx'
PDF=OUT/'Table_Clearing_Research_Update_EN_CN.pdf'
prs=Presentation(PPT)
pdf_pages=(OUT/'preview/slides.txt').read_text().split('\f')
pdf_pages=[p for p in pdf_pages if p.strip()]
sources=json.loads((OUT/'evidence_manifest.json').read_text())
report={'slide_count':len(prs.slides),'pdf_page_count':len(pdf_pages),'chinese_notes':[],
        'notes_match_approved_scripts':[], 'chinese_in_slide_text':[], 'off_canvas_shapes':[],
        'missing_pdf_words':[], 'missing_evidence_sources':[], 'rendered_pages':0}
def words(s): return Counter(re.findall(r'\w+',s.lower()))
for i,s in enumerate(prs.slides):
    note=s.notes_slide.notes_text_frame.text
    report['chinese_notes'].append(bool(re.search('[\u4e00-\u9fff]',note)))
    report['notes_match_approved_scripts'].append(note==sources['slides'][i]['speaker_notes'])
    all_text=[]
    for sh in s.shapes:
        if sh.has_text_frame:
            all_text.append(sh.text)
            if re.search('[\u4e00-\u9fff]',sh.text): report['chinese_in_slide_text'].append(i+1)
        if sh.left<0 or sh.top<0 or sh.left+sh.width>prs.slide_width+100 or sh.top+sh.height>prs.slide_height+100:
            report['off_canvas_shapes'].append([i+1,sh.name])
    missing=words('\n'.join(all_text))-words(pdf_pages[i])
    if missing: report['missing_pdf_words'].append({'slide':i+1,'words':dict(missing)})
for slide in sources['slides']:
    for path in slide['evidence_sources']:
        if not (ROOT/path).exists(): report['missing_evidence_sources'].append(path)
images=sorted((OUT/'preview').glob('slide-*.png'))
report['rendered_pages']=len(images)
font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',18)
sheet=Image.new('RGB',(1488,1780),'#e4e9ec')
for i,path in enumerate(images):
    im=Image.open(path).convert('RGB'); im.thumbnail((720,405))
    x,y=(i%2)*744,(i//2)*445
    sheet.paste(im,(x+(744-im.width)//2,y+28))
    ImageDraw.Draw(sheet).text((x+12,y+5),f'{i+1:02d}',fill='#18323f',font=font)
sheet.save(OUT/'Slide_Overview.png')
report['pptx_sha256']=hashlib.sha256(PPT.read_bytes()).hexdigest()
report['pdf_sha256']=hashlib.sha256(PDF.read_bytes()).hexdigest()
report['structural_checks_passed']=(report['slide_count']==report['pdf_page_count']==report['rendered_pages']==8
    and all(report['chinese_notes']) and all(report['notes_match_approved_scripts'])
    and not any(report[k] for k in ['chinese_in_slide_text','off_canvas_shapes','missing_pdf_words','missing_evidence_sources']))
(OUT/'validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
if not report['structural_checks_passed']: raise SystemExit(1)
