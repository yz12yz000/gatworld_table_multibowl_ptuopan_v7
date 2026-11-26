"""Task-local occupancy survives occlusion without inventing grasp targets."""
from copy import deepcopy
import math
import pytest
from place_rounds import ClearTableSession
from test_visual_clear_table import scene, visual_observation
from yolo_vision.tray_utils import tray_polygon


def setup():
    c,t=scene();t.sources=t.sources[:2];t.config=c
    s=ClearTableSession(c,agent_mode=True)
    d=s.observe(*visual_observation(t,1));assert d['kind']=='ready'
    s.record_motion(d);t.simulate_placement(d)
    return c,t,s,d


def drop_occupant(v,b):
    oid=v['objects'][-1]['object_id']
    v['objects']=[o for o in v['objects'] if o['object_id']!=oid]
    v['detected_count']-=1;v['object_count']-=1
    b['objects']=[o for o in b['objects'] if o['object_id']!=oid]


def pixels(v):
    tray=v['tray'];tray['base_xy_to_pixel']=[[500.,0.,0.],[0.,500.,0.],[0.,0.,1.]]
    tray['tray_polygon_px']=[[x*500,y*500] for x,y in tray_polygon(tray['center_xy'],tray['yaw'],tray['size'])]
    for o in v['objects']:
        x,y=o['center_xy'];o['pixel_bbox']=[x*500-12,y*500-12,x*500+12,y*500+12]


def test_missing_new_occupant_reserves_space_and_allows_next_pick():
    c,t,s,d=setup();v,b=visual_observation(t,2);drop_occupant(v,b)
    next_action=s.observe(v,b)
    assert next_action['kind']=='ready',next_action
    assert s.verified_placed_count==0 and len(s.estimated_placements)==1
    assert s.last_placement is None
    assert s.known_inside[0]['estimated']
    assert s.known_inside[0]['radius']==pytest.approx(d['source']['radius']+c['placement_match_tolerance'])
    assert next_action['source']['center_xy']!=d['source']['center_xy']
    assert math.dist(next_action['slot']['uv'],d['slot']['uv']) >= s.known_inside[0]['radius']+next_action['source']['radius']+c['clearance']


def test_uncertain_depth_inside_uses_memory_only_for_occupancy():
    c,t,s,d=setup();v,b=visual_observation(t,2);pixels(v)
    v['objects'][-1].update(position_valid=False,center_xy=None,radius=None)
    result=s.observe(v,b)
    assert result['kind']=='ready',result
    effective=s.effective_observation['objects'][-1]
    assert effective['position_estimated']
    assert effective['position_reason']=='tracked_tray_occupancy'
    assert result['source']['object_id']!=effective['object_id']
    assert s.verified_placed_count==0


def test_uncertain_outside_target_still_requires_new_measurement():
    _,t,s,_=setup();v,b=visual_observation(t,2);pixels(v)
    v['objects'][0].update(position_valid=False,center_xy=None,radius=None)
    assert s.observe(v,b)['reason']=='object_position_uncertain'


def test_later_actual_measurement_verifies_estimate_without_duplicate_occupancy():
    _,t,s,_=setup();v,b=visual_observation(t,2);drop_occupant(v,b)
    assert s.observe(v,b)['kind']=='ready'
    assert s.observe(*visual_observation(t,3))['kind']=='ready'
    assert s.verified_placed_count==0
    assert s.observe(*visual_observation(t,4))['kind']=='ready'
    assert s.verified_placed_count==1 and not s.estimated_placements
    assert len(s.known_inside)==1 and not s.known_inside[0]['estimated']
    s.observe(*visual_observation(t,5));assert s.verified_placed_count==1


def test_estimated_source_reappearing_stops_instead_of_regrasping():
    _,t,s,d=setup();v,b=visual_observation(t,2);drop_occupant(v,b);s.observe(v,b)
    v,b=visual_observation(t,3)
    v['objects'][-1]['center_xy']=d['source']['center_xy']
    result=s.observe(v,b)
    assert result['kind']=='stop' and result['reason']=='placed_source_reappeared'


def partial(v):
    measured=deepcopy(v['tray']);measured.update(visible_corner_count=3,outline_complete=False)
    measured['observed_polygon_xy']=tray_polygon(measured['center_xy'],measured['yaw'],measured['size'])
    v['tray']=dict(status='invalid',frame_id='base',reason='tray_outline_incomplete',partial_pose=measured)


@pytest.mark.parametrize('condition',['anchored','no_reference','moved','insufficient_corners'])
def test_partial_tray_requires_current_supported_pose_and_task_anchor(condition):
    c,t,s,_=setup();t.motion_rounds=0;v,b=visual_observation(t,2);partial(v)
    if condition=='no_reference':s=ClearTableSession(c,agent_mode=True)
    if condition=='moved':
        p=v['tray']['partial_pose'];p['center_xy'][0]+=.10;p.pop('polygon_xy',None)
    if condition=='insufficient_corners':v['tray']['partial_pose']['visible_corner_count']=1
    result=s.observe(v,b)
    if condition=='anchored':
        assert result['reason']=='confirming_placement',result
        assert s.effective_observation['tray']['pose_evidence']=='current_partial_outline_with_task_reference'
        assert s.effective_observation['tray']['observed_polygon_xy']==v['tray']['partial_pose']['observed_polygon_xy']
    else:assert result['reason']=='tray_outline_incomplete'


def test_fully_missing_tray_is_not_replaced_by_old_pose():
    _,t,s,_=setup();v,b=visual_observation(t,2)
    v['tray']=dict(status='not_found',frame_id='base',reason='tray_missing')
    assert s.observe(v,b)['reason']=='tray_missing'


def test_two_picks_continue_through_first_occupant_miss_then_verify_both():
    _,t,s,_=setup()
    v,b=visual_observation(t,2);drop_occupant(v,b)
    second=s.observe(v,b);assert second['kind']=='ready'
    s.record_motion(second);t.simulate_placement(second)
    assert s.motion_completed_count==2 and s.verified_placed_count==0
    assert s.observe(*visual_observation(t,3))['reason']=='confirming_placement'
    assert s.observe(*visual_observation(t,4))['reason']=='confirming_source_empty'
    assert s.observe(*visual_observation(t,5))['kind']=='complete'
    assert s.verified_placed_count==2 and not s.estimated_placements
    assert len(s.known_inside)==2 and not s.remaining


def test_missing_unmoved_source_does_not_count_as_completion():
    _,t,s,_=setup()
    t.sources=[]  # The other source was not moved: must not claim completion.
    v,b=visual_observation(t,2);drop_occupant(v,b)
    result=s.observe(v,b)
    assert result['kind']=='observe_again' and result['reason']=='observation_objects_missing'
    assert s.verified_placed_count==0


def test_final_missing_occupant_is_reported_as_estimated_not_verified():
    _,t,s,_=setup()
    assert s.observe(*visual_observation(t,2))['reason']=='confirming_placement'
    second=s.observe(*visual_observation(t,3));assert second['kind']=='ready'
    s.record_motion(second);t.simulate_placement(second)
    for n in (4,5):
        v,b=visual_observation(t,n);drop_occupant(v,b)
        result=s.observe(v,b)
    assert result['kind']=='observe_again' and result['reason']=='placement_unverified',result
    summary=s.summary()
    assert summary['motion_completed_count']==2
    assert summary['verified_placed_count']==1
    assert summary['estimated_placed_count']==1
    assert len(summary['known_inside'])==2
