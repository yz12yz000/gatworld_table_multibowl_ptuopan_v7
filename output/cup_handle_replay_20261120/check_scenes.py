"""Evaluate the fixed opening rule on additional real frames and resolution changes."""
import json
from pathlib import Path
import cv2 as cv
from aperture import locate

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]

def main():
    experiment = json.loads((OUT/'results.json').read_text())
    x, y, right, bottom = experiment['roi']
    def read(path):
        image = cv.imread(str(ROOT/path))
        assert image.shape[:2] == (800,1280)
        return image[y:bottom,x:right]
    controls = []
    for path in json.loads((OUT/'additional_scenes.json').read_text()):
        controls.append(dict(path=path, truth=[], aperture=locate(read(path),[x,y])))
    resolution = []
    for f in experiment['frames']:
        if not f['truth']:
            continue
        original = read(f['path'])
        for scale in (1.,.75,.5):
            reduced = cv.resize(original,None,fx=scale,fy=scale,interpolation=cv.INTER_AREA)
            restored = cv.resize(reduced,original.shape[1::-1],interpolation=cv.INTER_LINEAR)
            resolution.append(dict(name=f['name'], scale=scale, aperture=locate(restored,[x,y])))
    (OUT/'extra_results.json').write_text(json.dumps(dict(controls=controls,resolution=resolution),indent=2)+'\n')

if __name__ == '__main__':
    main()
