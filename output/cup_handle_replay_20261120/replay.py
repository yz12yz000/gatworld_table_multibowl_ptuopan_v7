"""Offline table-ROI replay. Run with the project's YOLO vision Python environment."""
from pathlib import Path
import hashlib
import json
import cv2 as cv
import numpy as np
import torch
from aperture import locate
from ultralytics import YOLOE, __version__
from ultralytics.models.yolo.yoloe.predict import YOLOEVPSegPredictor

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
MODEL = ROOT / 'debug_output/bowl_tray_comparison_20261019/models/yoloe-26s-seg.pt'
ROI = [410, 345, 910, 590]  # Historical table ROI, identical on every frame
REF_BOX = [672, 452, 695, 479]
# Approximate handle-only rectangles visually marked in full-frame coordinates.
# The first frame supplies the visual reference. All other boxes are scoring-only.
SAMPLES = [
    ('reference', 'debug_output/table_recognition/20260927_130234/rgb.jpg', [REF_BOX]),
    ('removed', 'debug_output/table_recognition/20260927_130349/rgb.jpg', []),
    ('two_mugs', 'debug_output/table_recognition/20260927_133137/rgb.jpg',
     [[779, 433, 803, 460], [723, 506, 746, 533]]),
    ('green_cup', 'debug_output/cup_radius_20261022/observation/rgb.png', []),
    ('cup_on_tray', 'debug_output/live_five_visual_prompts_20261022/validation_capture/frame_001.png', []),
    ('utensils', 'visual_prompt_library/images/live_table_20261022.png', []),
    ('bowls_on_tray', 'debug_output/white_bowl_20261030/reference/frame_001.png', []),
    ('bowl_and_arm', 'debug_output/two_bowls_live_20261028/during_green/frame_001.png', []),
    ('clutter', 'image/raw1.png', []),
]


def read(path):
    image = cv.imread(str(ROOT / path))
    assert image.shape[:2] == (800, 1280), path
    x, y, right, bottom = ROI
    return np.ascontiguousarray(image[y:bottom, x:right])


def iou(a, b):
    area = lambda box: max(0, box[2]-box[0])*max(0, box[3]-box[1])
    overlap = area([max(a[0],b[0]), max(a[1],b[1]), min(a[2],b[2]), min(a[3],b[3])])
    return overlap / (area(a)+area(b)-overlap)


def edge_features(img):
    # Doubled gradient angles identify the same edge at either contrast polarity.
    gray = cv.cvtColor(img, cv.COLOR_BGR2GRAY).astype(np.float32)
    gray = cv.GaussianBlur(gray, (3, 3), .7)
    dx = cv.Sobel(gray, cv.CV_32F, 1, 0)
    dy = cv.Sobel(gray, cv.CV_32F, 0, 1)
    mag = np.maximum(cv.magnitude(dx, dy), 1)
    return np.dstack(((dx*dx-dy*dy)/mag, 2*dx*dy/mag))


def template_predictions(frame, reference):
    search = edge_features(frame)
    boxes = []
    for scale in (.85, 1., 1.15):
        for flip in (False, True):
            patch = cv.resize(reference, None, fx=scale, fy=scale)
            if flip:
                patch = cv.flip(patch, 1)
            h, w = patch.shape[:2]
            scores = cv.matchTemplate(search, edge_features(patch), cv.TM_CCORR_NORMED)
            maxima = scores == cv.dilate(scores, np.ones((13,13), np.uint8))
            for y, x in zip(*np.nonzero(maxima & (scores >= .40))):
                x0, y0 = int(x) + ROI[0], int(y) + ROI[1]
                boxes.append(dict(box=[x0,y0,x0+w,y0+h], score=float(scores[y,x])))
    keep = []
    for item in sorted(boxes, key=lambda v: -v['score']):
        if all(iou(item['box'], other['box']) < .30 for other in keep):
            keep.append(item)
    return keep


def assess(predictions, truth, threshold):
    remaining = list(range(len(truth)))
    tp = fp = 0
    matches = []
    for p in sorted(predictions, key=lambda p:-p['score']):
        if p['score'] < threshold:
            continue
        idx = max(remaining, key=lambda i:iou(p['box'],truth[i]), default=None)
        overlap = iou(p['box'],truth[idx]) if idx is not None else 0.
        if overlap >= .50:
            remaining.remove(idx)
            tp += 1
            matches.append(dict(target=idx, box_iou=overlap, score=p['score'], box=p['box']))
        else:
            fp += 1
    return dict(tp=tp, fp=fp, fn=len(remaining), matches=matches)


def main():
    torch.set_num_threads(4)
    ref = read(SAMPLES[0][1])
    offset = np.array(ROI[:2]*2)
    box = np.array(REF_BOX) - offset
    x, y, right, bottom = box
    patch = ref[y:bottom,x:right]
    model = YOLOE(str(MODEL), task='segment')
    options = dict(imgsz=960, rect=False, device='cpu', retina_masks=True, verbose=False, save=False)
    model.predict(source=ref, refer_image=ref, visual_prompts=dict(bboxes=box[None].astype(np.float32),
                  cls=np.array([0],dtype=np.int64)), predictor=YOLOEVPSegPredictor, conf=.25, **options)
    model.model.set_classes(['cup_handle'], model.model.pe.detach().clone())
    model.predictor = None
    frames = []
    for name, path, truth in SAMPLES:
        frame = read(path)
        result = model.predict(source=frame, conf=.05, **options)[0]
        network = [dict(box=(b+offset).tolist(), score=float(s)) for b,s in
                   zip(result.boxes.xyxy.cpu().numpy(),result.boxes.conf.cpu().numpy())]
        edge = template_predictions(frame,patch)
        holes = locate(frame, ROI[:2])
        frames.append(dict(name=name, path=path, sha256=hashlib.sha256((ROOT/path).read_bytes()).hexdigest(),
                           truth=truth, yoloe=network, edge=edge, aperture=holes, aperture_eval=assess(holes,truth,0.),
                           yoloe_eval=assess(network,truth,.25), edge_eval=assess(edge,truth,.58)))
        print(name, frames[-1]['yoloe_eval'], frames[-1]['edge_eval'], flush=True)
    meta = dict(roi=ROI, model=str(MODEL.relative_to(ROOT)), model_sha256=hashlib.sha256(MODEL.read_bytes()).hexdigest(),
                ultralytics=__version__, yoloe_threshold=.25, edge_threshold=.58, match_iou=.50, frames=frames)
    (OUT/'results.json').write_text(json.dumps(meta,indent=2)+'\n')


if __name__ == '__main__':
    main()
