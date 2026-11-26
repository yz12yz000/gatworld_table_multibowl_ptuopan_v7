"""Local RGB-D evidence for a single returned action; no ROS or detector dependency."""
import numpy as np
import cv2


def world_points(depth, metadata):
    k = np.asarray(metadata['camera_projection']['k']).reshape(3, 3)
    transform = np.asarray(metadata['camera_to_base_matrix'])
    y, x = np.indices(depth.shape)
    points = np.stack(((x-k[0, 2])*depth/k[0, 0],
                       (y-k[1, 2])*depth/k[1, 1], depth), axis=-1)
    points[~np.isfinite(depth) | (depth <= 0)] = np.nan
    return points @ transform[:3, :3].T + transform[:3, 3]


def reference(depth, metadata, decision):
    """Freeze the selected action, not a tentative Agent layout."""
    points = world_points(depth, metadata)
    regions = []
    for index, center in enumerate((decision['source']['center_xy'], decision['slot']['xy'])):
        radius = decision['source']['radius'] + (.015 if index == 0 else .05)
        distance = np.linalg.norm(points[:, :, :2]-center, axis=2)
        mask = distance < radius
        ring = (distance > radius) & (distance < radius+.04)
        # The destination floor can be above the table; sample its own empty
        # centre rather than a ring crossing the tray rim.
        sample = points[ring if index == 0 else distance < .035]
        if len(sample) < 40 or mask.sum() < 40:
            raise ValueError('region_reference_missing')
        # Low surface points exclude neighbouring objects, without a bowl fit.
        sample = sample[sample[:, 2] <= np.quantile(sample[:, 2], .6)]
        design = np.c_[sample[:, :2], np.ones(len(sample))]
        plane, _, rank, _ = np.linalg.lstsq(design, sample[:, 2], rcond=None)
        if rank != 3 or np.quantile(abs(design @ plane-sample[:, 2]), .9) > .006:
            raise ValueError('region_background_uncertain')
        regions.append(dict(center=np.asarray(center), radius=radius, mask=mask, plane=plane))
    return dict(depth=depth.copy(), metadata=metadata, regions=regions, tray=decision['tray'])


def compare_regions(before, depth, metadata):
    result = dict(verified=False, reason='region_unknown', method='region_change')
    old = before['metadata']
    if (metadata['source_stamp_ns'] <= old['source_stamp_ns'] or depth.shape != before['depth'].shape
            or not np.allclose(metadata['camera_projection']['k'], old['camera_projection']['k'])
            or not np.allclose(metadata['camera_to_base_matrix'], old['camera_to_base_matrix'], atol=.001)):
        return dict(result, reason='region_snapshot_mismatch')
    points = world_points(depth, metadata)
    prior = world_points(before['depth'], old)
    excluded = np.zeros(depth.shape, bool)
    for r in before['regions']:
        excluded |= r['mask']
    valid = np.isfinite(depth) & (depth > 0) & np.isfinite(before['depth']) & (before['depth'] > 0)
    background = valid & ~excluded
    if background.sum() < 100 or np.quantile(abs(depth[background]-before['depth'][background]), .9) > .012:
        return dict(result, reason='region_background_changed')
    occupied = []
    for r in before['regions']:
        mask = r['mask']
        if (valid & mask).sum() < .7*mask.sum():
            return dict(result, reason='region_depth_missing')
        def foreground(p):
            height = p[:, :, 2] - (p[:, :, 0]*r['plane'][0]+p[:, :, 1]*r['plane'][1]+r['plane'][2])
            return (np.linalg.norm(p[:, :, :2]-r['center'], axis=2) < r['radius']) & (height > .012)
        pre, post = foreground(prior), foreground(points)
        occupied.append((pre, post))
    pre_source, post_source = occupied[0]
    pre_target, post_target = occupied[1]
    if pre_source.sum() < 20:
        return dict(result, reason='region_source_reference_missing')
    if post_source.sum() > max(5, .05*pre_source.sum()):
        return dict(result, reason='source_region_occupied')
    # Old occupants and missing depth are not newly arrived foreground.
    new = post_target & ~pre_target & valid
    count, labels, stats, _ = cv2.connectedComponentsWithStats(new.astype('uint8'))
    if count < 2 or stats[1:, cv2.CC_STAT_AREA].max() < max(20, .1*pre_source.sum()):
        return dict(result, reason='target_region_unchanged')
    component = labels == (1+np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    center = np.median(points[component, :2], axis=0)
    tray = before['tray']; delta = center-tray['center_xy']
    c, s = np.cos(tray['yaw']), np.sin(tray['yaw'])
    uv = np.array([c*delta[0]+s*delta[1], -s*delta[0]+c*delta[1]])
    if np.any(abs(uv) > np.asarray(tray['size'])/2):
        return dict(result, reason='target_region_outside_tray')
    return dict(result, verified=True, reason='source_empty_target_added', observed_xy=center.tolist())
