"""Second YOLOE replay. Overlapping windows determined solely by table dimensions."""
import json
import numpy as np
import torch
from ultralytics import YOLOE
from ultralytics.models.yolo.yoloe.predict import YOLOEVPSegPredictor
from replay import ROI, REF_BOX, SAMPLES, MODEL, OUT, assess, iou, read

def main():
    torch.set_num_threads(4)
    # Fixed 192-pixel square, roughly three mug widths at this camera distance.
    size = 192
    full = read(SAMPLES[0][1])
    offset = np.array(ROI[:2]*2)
    box = np.array(REF_BOX) - offset
    origin = ((box[:2]+box[2:])//2-size//2).clip(0,np.array(full.shape[1::-1])-size)
    x, y = origin
    ref = np.ascontiguousarray(full[y:y+size,x:x+size])
    model = YOLOE(str(MODEL),task='segment')
    options = dict(imgsz=640, rect=False, device='cpu', retina_masks=True, save=False, verbose=False)
    model.predict(source=ref,refer_image=ref,predictor=YOLOEVPSegPredictor,conf=.25,
                  visual_prompts=dict(bboxes=(box-np.tile(origin,2))[None].astype(np.float32),
                                      cls=np.array([0],np.int64)),**options)
    model.model.set_classes(['cup_handle'], model.model.pe.detach().clone())
    model.predictor = None
    records = []
    extra_paths = json.loads((OUT/'additional_scenes.json').read_text())
    additional = [(f'control_{i+1:02d}',path,[]) for i,path in enumerate(extra_paths)]
    for name,path,truth in SAMPLES + additional:
        im = read(path)
        candidates = []
        for y in np.linspace(0,im.shape[0]-size,2).astype(int):
            for x in np.linspace(0,im.shape[1]-size,4).astype(int):
                result = model.predict(source=np.ascontiguousarray(im[y:y+size,x:x+size]),conf=.05,**options)[0]
                for b,s in zip(result.boxes.xyxy.cpu().numpy(),result.boxes.conf.cpu().numpy()):
                    candidates.append(dict(box=(b+offset+np.tile([x,y],2)).tolist(),score=float(s)))
        keep = []
        for p in sorted(candidates,key=lambda p:-p['score']):
            if all(iou(p['box'],q['box'])<.40 for q in keep):
                keep.append(p)
        records.append(dict(name=name, path=path, proposals=keep, eval=assess(keep,truth,.25),
                            diagnostic_low_threshold=assess(keep,truth,.10)))
        print(name,records[-1]['eval'],flush=True)
    (OUT/'tile_results.json').write_text(json.dumps(records,indent=2)+'\n')

if __name__ == '__main__':
    main()
