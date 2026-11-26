"""Summarize the replay and compare detector candidates with the visible aperture."""
import json
from pathlib import Path
from replay import assess, iou

OUT = Path(__file__).resolve().parent

def load(name):
    return json.loads((OUT/name).read_text())

def main():
    baseline = load('results.json')['frames']
    extra = load('extra_results.json')['controls']
    records = baseline + extra
    tiles = load('tile_results.json')
    assert [r['path'] for r in records] == [t['path'] for t in tiles]
    stats = {}
    by_frame = []
    for r,t in zip(records,tiles):
        # A lower network threshold was examined after observing the positive scene.
        # A second cue is useful for rejecting visually similar objects.
        fused = [p for p in t['proposals'] if p['score']>=.10 and
                 any(iou(p['box'],a['box'])>=.5 for a in r['aperture'])]
        tests = dict(aperture=assess(r['aperture'],r['truth'],0),tiles_025=t['eval'],
                     tiles_010=t['diagnostic_low_threshold'],both_010=assess(fused,r['truth'],0))
        if 'yoloe_eval' in r:
            tests.update(whole_roi_025=r['yoloe_eval'], edge_template=r['edge_eval'])
        group = 'reference' if r is records[0] else 'other_positive' if r['truth'] else 'negative'
        for method, counts in tests.items():
            summary = stats.setdefault(method,{}).setdefault(group,dict(frames=0,tp=0,fp=0,fn=0))
            summary['frames'] += 1
            for key in ('tp','fp','fn'):
                summary[key] += counts[key]
        by_frame.append(dict(path=r['path'],group=group,tests=tests))
    (OUT/'summary.json').write_text(json.dumps(dict(
        evaluation='Exploratory historical replay; geometry rules and low threshold informed by positive scenes.',
        box_match_iou=.5, reference_count=1, hardware_motion=False,
        groups=stats, by_frame=by_frame),indent=2)+'\n')
    print(json.dumps(stats,indent=2))

if __name__ == '__main__':
    main()
