"""Find table-colored openings in compact side protrusions. No whole-cup detector."""
import cv2 as cv
import numpy as np

LEVELS = [6, 8, 10, 12, 14]


def openings(distance, level):
    mask = np.uint8(distance > level)
    contours, hierarchy = cv.findContours(mask, cv.RETR_CCOMP, cv.CHAIN_APPROX_SIMPLE)
    found = []
    for i, contour in enumerate(contours):
        parent = hierarchy[0, i, 3]
        if parent < 0:
            continue
        x, y, w, h = cv.boundingRect(contour)
        if min(w, h) < 8 or max(w, h) > 35 or cv.contourArea(contour) < .45*w*h:
            continue
        px, py, pw, ph = cv.boundingRect(contours[parent])
        if min(pw, ph) < 32 or max(pw, ph) > 115 or not .65 <= pw/ph <= 1.7:
            continue
        cx, cy = x+w/2, y+h/2
        if abs((cx-px)/pw - .5) < .23 or not .20 < (cy-py)/ph < .86:
            continue
        # An enclosed patch beside the main body should leave a thin outside wall.
        outer = (x-px) if cx < px+pw/2 else px+pw-(x+w)
        if not 0 <= outer <= .55*w:
            continue
        found.append(dict(hole=np.array([x,y,x+w,y+h]), level=level))
    return found


def locate(frame, origin):
    lab = cv.cvtColor(frame, cv.COLOR_BGR2LAB).astype(np.float32)
    difference = lab - np.median(lab.reshape(-1, 3), axis=0)
    difference[:, :, 0] *= .25
    distance = np.linalg.norm(difference, axis=2)
    clusters = []
    for level in LEVELS:
        for obs in openings(distance, level):
            centre = (obs['hole'][:2]+obs['hole'][2:])/2
            for cluster in clusters:
                if np.linalg.norm(centre-cluster['centre']) < 4:
                    cluster['observations'].append(obs)
                    break
            else:
                clusters.append(dict(centre=centre, observations=[obs]))
    found = []
    for cluster in clusters:
        obs = cluster['observations']
        levels = sorted(set(o['level'] for o in obs))
        if not any(b-a == 2 for a,b in zip(levels,levels[1:])):
            continue
        hole = np.median([o['hole'] for o in obs], axis=0) + np.tile(origin, 2)
        # Approximate outer handle rectangle, not a segmented contact surface.
        w,h = hole[2:] - hole[:2]
        pad = np.array([.23*w, .38*h])
        box = np.r_[hole[:2]-pad, hole[2:]+pad]
        found.append(dict(box=box.tolist(), hole=hole.tolist(), levels=levels,
                          score=len(levels)/len(LEVELS)))
    return sorted(found,key=lambda item:-item['score'])
