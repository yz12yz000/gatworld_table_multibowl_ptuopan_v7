"""Retain all old class prompts except bowl, using the existing per-class method."""
from pathlib import Path
import hashlib,json,torch
from ultralytics import YOLO
root=Path('/home/rob/table_clean_ws/src/yolo_vision/models/visual_prompt_releases')
oldpath=root/'live_five_v001'; newpath=root/'live_five_white_bowl_v001'
old=YOLO(str(oldpath/'model.pt')); new=YOLO(str(newpath/'model.pt'))
a=json.loads((oldpath/'manifest.json').read_text()); b=json.loads((newpath/'manifest.json').read_text())
assert a['base_model_sha256']==b['base_model_sha256']
names=['bowl','tray','cup','plate','spoon']
assert list(old.names.values())==list(new.names.values())==names
pe=old.model.pe.detach().float().clone(); pe[:,0:1]=new.model.pe[:,0:1].detach().float()
old.model.set_classes(names,pe); old.predictor=None
out=root/'live_five_white_bowl_v002'; out.mkdir(exist_ok=False)
old.save(str(out/'model.pt'))
restored=YOLO(str(out/'model.pt'))
original=YOLO(str(oldpath/'model.pt'))
assert torch.equal(restored.model.pe[:,1:],original.model.pe[:,1:])
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
m=dict(schema_version=1,method='visual_prompts_per_class_no_training_no_averaging',classes=names,
base_model_sha256=a['base_model_sha256'],class_sources={n:dict(model=str((newpath if n=='bowl' else oldpath)/'model.pt'),sha256=sha((newpath if n=='bowl' else oldpath)/'model.pt')) for n in names},
model_sha256=sha(out/'model.pt'),non_bowl_prompts_bitwise_unchanged=True,validation_status='candidate_visual_only',hardware_motion=False)
(out/'manifest.json').write_text(json.dumps(m,indent=2)+'\n')
print(out)
