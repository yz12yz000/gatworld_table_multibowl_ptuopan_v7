"""Variable-size visual geometry and bounded free-space search, no hardware."""
from pathlib import Path
import numpy as np
import pytest
from yolo_vision.tray_utils import (load_tray_config,validate_tray_config,estimate_object_position,
                                  choose_slot,classify_object,slot_xy,tray_polygon)


def config():
    return load_tray_config(Path(__file__).parents[1]/'config/clear_table_live.json')


def tray(c,yaw=0.,center=(.5,.2)):
    return dict(status='ok',frame_id='base',identity='yolo:tray',size=c['tray_size'],yaw=yaw,
                center_xy=list(center),observed_polygon_xy=tray_polygon(center,yaw,c['tray_size']))


def cloud(radius,coverage=270):
    rng=np.random.default_rng(18)
    theta=np.linspace(0,np.deg2rad(coverage),500)
    points=np.concatenate([np.c_[.5+(radius+rng.normal(0,.0005,len(theta)))*np.cos(theta),
                                 .2+(radius+rng.normal(0,.0005,len(theta)))*np.sin(theta),
                                 np.full(len(theta),z)] for z in [.83,.84,.85]])
    return points


@pytest.mark.parametrize('radius',[.045,.060,.065,.0925,.12])
def test_unlisted_radii_measured_from_points(radius):
    c=config();r=estimate_object_position(cloud(radius),np.eye(4),c)
    assert r['position_valid'],r
    assert r['position_reason']=='visual_rim_circle'
    assert r['center_xy']==pytest.approx([.5,.2],abs=.002)
    assert radius <= r['estimated_radius'] < radius+.009
    assert r['radius']==pytest.approx(r['estimated_radius']+r['size_uncertainty'])
    assert not c['known_bowl_radii']


def test_short_arc_has_no_known_size_fallback():
    r=estimate_object_position(cloud(.065,35),np.eye(4),config())
    assert not r['position_valid'] and r['position_reason']=='visual_rim_no_supported_circle'


@pytest.mark.parametrize('yaw',[0.,.7,-1.4])
def test_grid_fits_rotated_tray_and_leaves_other_end_for_next_bowl(yaw):
    c=config();c['position_tolerance']=.015;t=tray(c,yaw)
    first=choose_slot(t,[],set(),c,incoming_radius=.069,remaining_radii=[.064])
    assert first is not None
    assert abs(first['uv'][0])>.055
    occupant=dict(object_id=1,frame_id='base',position_valid=True,center_xy=first['xy'],radius=.069)
    second=choose_slot(t,[occupant],{first['id']},c,incoming_radius=.064)
    assert second is not None
    assert np.linalg.norm(np.array(first['xy'])-second['xy'])>.069+.064+c['position_tolerance']+c['clearance']
    for s in [first,second]:
        assert s['xy']==pytest.approx(slot_xy(t,s,c))
        obj=dict(object_id=2,frame_id='base',position_valid=True,center_xy=s['xy'],radius=s['reserved_radius'])
        assert classify_object(obj,t,c)=='inside'
    moved=tray(c,yaw+.03,(.53,.18))
    assert slot_xy(moved,first,c)!=pytest.approx(first['xy'])


def test_grid_rejects_oversized_bowl_and_observed_tray_cutout():
    c=config();t=tray(c)
    assert choose_slot(t,[],set(),c,incoming_radius=min(t['size'])/2) is None
    t['observed_polygon_xy']=[[.49,.19],[.51,.19],[.51,.21],[.49,.21]]
    assert choose_slot(t,[],set(),c,incoming_radius=.065) is None


@pytest.mark.parametrize('change',[{'grid_step':0.},{'placement_confirmations':0},
 {'placement_confirmations':True},{'known_bowl_radii':[.065]},{'rim_outer_margin':.1},
 {'placement_match_tolerance':float('nan')},{'object_geometry':'guess'}])
def test_invalid_visual_configuration(change):
    c=config();c.update(change)
    with pytest.raises(ValueError,match='invalid_tray'):
        validate_tray_config(c)


def test_large_release_allowance_can_correctly_exhaust_small_tray():
    c=config();c['position_tolerance']=.025;t=tray(c)
    first=choose_slot(t,[],set(),c,incoming_radius=.085)
    assert first is not None
    occupant=dict(object_id=1,frame_id='base',position_valid=True,center_xy=first['xy'],radius=.085)
    assert choose_slot(t,[occupant],{first['id']},c,incoming_radius=.085) is None


@pytest.mark.parametrize('yaw',[0.,.7,-1.4])
def test_empty_tray_prefers_supported_corner_with_five_mm_allowance(yaw):
    c=config();t=tray(c,yaw)
    c['position_tolerance']=.005
    radius=.06
    chosen=choose_slot(t,[],set(),c,incoming_radius=radius)
    limits=np.asarray(t['size'])/2-radius-c['position_tolerance']-c['edge_margin']
    assert np.abs(chosen['uv'])==pytest.approx(limits)
    assert chosen['boundary_clearance']==pytest.approx(c['edge_margin'])
    assert chosen['reserved_radius']==pytest.approx(.065)
    assert classify_object(dict(object_id=0,frame_id='base',position_valid=True,
                               center_xy=chosen['xy'],radius=chosen['reserved_radius']),t,c)=='inside'


def test_edge_preference_respects_observed_cutout_and_existing_bowl():
    from yolo_vision.tray_utils import _disk_inside_polygon
    c=config();t=tray(c)
    t['observed_polygon_xy']=[[.30,.06],[.60,.06],[.70,.16],[.70,.34],[.30,.34]]
    occupied=dict(object_id=1,frame_id='base',position_valid=True,
                  center_xy=[.36,.12],radius=.04)
    chosen=choose_slot(t,[occupied],set(),c,incoming_radius=.04)
    assert chosen is not None
    assert _disk_inside_polygon(chosen['xy'],chosen['reserved_radius']+c['edge_margin'],
                                t['observed_polygon_xy'])
    assert np.linalg.norm(np.asarray(chosen['xy'])-occupied['center_xy'])>chosen['reserved_radius']+.04+c['clearance']


def test_corner_projection_uncertainty_does_not_expand_observed_disk_support(monkeypatch):
    from test_tray_utils import synthetic_tray
    import yolo_vision.tray_utils as module
    c=config();c.update(tray_outer_size=[.20,.14],tray_size=[.18,.12],
                        refine_boundary=False,source_polygon=None)
    image,xyz,_,transform,detections=synthetic_tray(c)
    yy,xx=np.indices(image.shape[:2]);rows,cols=np.nonzero(detections[0].mask)
    detections[0].mask &= (xx-cols.min())+(yy-rows.min())>=8
    exact=module.detect_tray(image,xyz,c,camera_to_base=transform,detections=detections)
    assert exact['reason']=='tray_outline_incomplete'
    original=module._mask_plane
    def measured_error(*args,**kwargs):
        mapping,count,_=original(*args,**kwargs);return mapping,count,.006
    monkeypatch.setattr(module,'_mask_plane',measured_error)
    noisy=module.detect_tray(image,xyz,c,camera_to_base=transform,detections=detections)
    assert noisy['status']=='ok',noisy
    detections[0].mask &= (xx-cols.min())+(yy-rows.min())>=24
    assert module.detect_tray(image,xyz,c,camera_to_base=transform,detections=detections)['status']=='invalid'


@pytest.mark.parametrize('frame', [2, 3])
def test_reflective_body_sections_recover_current_occupancy(frame):
    from yolo_vision.visual_rim import estimate_visual_rim
    points=np.load(Path(__file__).parent/'data/reflective_body_sections_20261030.npz')[f'points_{frame}']
    result=estimate_visual_rim(points,config())
    assert result['footprint_method']=='concentric_body_sections_and_observed_upper_extent'
    assert result['body_section_count']>=2
    assert result['center_xy']==pytest.approx([-.674,-.053],abs=.004)
    assert .065 < result['radius'] < .085
    assert .050 < result['observed_rim_radius'] < .065
    # A short arc alone still cannot establish occupancy: remove the measured
    # body sections that provided the independent centre constraint.
    with pytest.raises(ValueError):
        estimate_visual_rim(points[points[:,2]>-.030],config())


def test_reflective_live_bowl_recovers_supported_overlapping_band():
    """Recorded failure: upper bands have short arcs, not missing depth."""
    from dataclasses import replace
    from rim_locator.config import RimConfig
    from rim_locator.rim_detection import locate_rim
    from rim_locator.circle_fit import fit_rim_circle
    points=np.load(Path(__file__).parent/'data/reflective_light_bowl_20261030.npz')['points']
    base=replace(RimConfig(),circle_min_inlier_ratio=.40)
    for percentile in (98.,95.):
        rim=locate_rim(points,replace(base,top_percentile=percentile))
        with pytest.raises(ValueError,match='circle_insufficient_coverage'):
            fit_rim_circle(rim.candidates,base)
    camera_points=points.copy();camera_points[:,2]+=1.
    transform=np.eye(4);transform[2,3]=-1.
    result=estimate_object_position(camera_points,transform,config())
    assert result['position_valid'],result
    assert result['center_xy']==pytest.approx([-.688,-.134],abs=.006)
    assert .05 < result['observed_rim_radius'] < .056
    assert result['rim_fit_coverage_deg'] >= 180
    assert result['rim_fit_inlier_ratio'] >= .55


@pytest.mark.parametrize('evidence', ['valid','no_depth','wrong_plane','no_yolo_support'])
def test_occupied_tray_requires_actual_depth_for_refined_away_corner(monkeypatch,evidence):
    import yolo_vision.tray_utils as module
    from rim_locator.rim_detection import transform_points
    from types import SimpleNamespace as NS
    d=np.load(Path(__file__).parent/'data/occupied_tray_depth_20261030.npz')
    bgr,xyz=d['bgr'],d['xyz'].copy()
    raw,bowl=d['tray_mask'].copy(),d['bowl_mask']
    refined=module._refine_boundary(bgr,raw)
    removed=raw & ~refined & ~bowl
    transform=np.eye(4)
    transform[:3,:3]=transform_points(np.eye(3),[0,0,0],d['quaternion']).T
    transform[:3,3]=d['translation']
    transform=np.diag([-1,-1,1,1])@transform
    c=config();c['source_polygon']=None
    if evidence=='no_depth':xyz[removed]=np.nan
    if evidence=='wrong_plane':xyz[removed] += transform[:3,:3].T @ np.array([0.,0.,.08])
    if evidence=='no_yolo_support':raw[removed]=False
    monkeypatch.setattr(module,'_refine_boundary',lambda *args:refined.copy())
    result=module.detect_tray(bgr,xyz,c,camera_to_base=transform,
        detections=[NS(mask=raw,class_name='tray',confidence=1.)],occluder_masks=[bowl])
    if evidence=='valid':
        assert result['status']=='ok',result
        assert result['outline_depth_supported_pixels'] >= 80
        assert result['observed_outer_size']==pytest.approx([.42,.30],abs=.015)
    else:
        assert result['status']=='invalid',result
        assert result['reason']=='tray_outline_incomplete'


@pytest.mark.parametrize('evidence', ['valid', 'interior_corrupted'])
def test_two_bowls_boundary_depth_does_not_bias_tray_plane(evidence):
    from types import SimpleNamespace as NS
    from yolo_vision.tray_utils import detect_tray, load_tray_config
    d=np.load(Path(__file__).parent/'data/two_bowls_tray_plane_20261030.npz')
    xyz=d['xyz'].copy()
    if evidence=='interior_corrupted':
        rng=np.random.default_rng(0)
        xyz += rng.normal(0,.025,xyz.shape)
    c=load_tray_config(Path(__file__).parents[1]/'config/clear_table_live.json')
    c['source_polygon']=None
    result=detect_tray(d['bgr'],xyz,c,camera_to_base=d['transform'],
        detections=[NS(mask=d['tray_mask'],class_name='tray',confidence=1.)],
        occluder_masks=[d['bowl_mask']])
    if evidence=='valid':
        assert result['status']=='ok',result
        assert result['depth_xy_residual_p95'] <= .005
    else:
        assert result['status']=='invalid',result
