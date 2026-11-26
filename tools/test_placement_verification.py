from copy import deepcopy
import numpy as np
import pytest
from placement_verification import reference, compare_regions


def frames():
    # Downward looking registered camera: base z=1-depth.
    before = np.ones((160, 240), dtype=np.float32)
    before[65:95, 40:70] = .94
    after = np.ones_like(before); after[65:95, 165:195] = .94
    meta = dict(source_stamp_ns=1, camera_projection=dict(k=[200,0,120,0,200,80,0,0,1]),
                camera_to_base_matrix=[[1,0,0,0],[0,-1,0,0],[0,0,-1,1],[0,0,0,1]])
    decision = dict(source=dict(center_xy=[-.3,0],radius=.07), slot=dict(xy=[.3,0]),
                    tray=dict(center_xy=[.3,0],yaw=0,size=[.4,.4]))
    return before, after, meta, dict(meta, source_stamp_ns=2), decision


def test_one_frame_region_change_without_detection():
    pre,post,m,n,d=frames()
    assert compare_regions(reference(pre,m,d),post,n)['verified']


@pytest.mark.parametrize('case', ['unchanged','missing','source_still_there','camera_moved','outside_tray','old_frame','only_removed'])
def test_incomplete_or_false_evidence_does_not_verify(case):
    pre,post,m,n,d=frames(); ref=reference(pre,m,d)
    if case=='unchanged':post=pre.copy()
    if case=='missing':post[:, :100]=np.nan
    if case=='source_still_there':post[65:95,40:70]=.94
    if case=='camera_moved':post-=.03
    if case=='outside_tray':ref['tray']['center_xy']=[.5,0];ref['tray']['size']=[.1,.1]
    if case=='old_frame':n=m
    if case=='only_removed':post[:]=1
    assert not compare_regions(ref,post,n)['verified']


def test_region_verification_keeps_estimated_obstacle_and_is_idempotent():
    from test_visual_clear_table import scene, visual_observation
    from place_rounds import ClearTableSession
    c,t=scene();t.sources=t.sources[:1];c.update(placement_confirmations=1,empty_confirmations=1)
    session=ClearTableSession(c);decision=session.observe(*visual_observation(t,1))
    pre,post,m,n,d=frames()
    session.record_motion(decision,reference(pre,m,d))
    assert session.verify_regions(post,n)[0]['verified']
    assert session.can_complete()
    assert session.known_inside[0]['estimated']
    assert session.summary()['pending_verification_count']==0
    session.verify_regions(post,dict(n,source_stamp_ns=3))
    assert session.verified_placed_count==1
    assert session.task_objects[0]['state']=='verified'
    assert session.observe(*visual_observation(t,3))['reason']=='placed_source_reappeared'
    assert not session.can_complete()


def test_final_wait_budget_does_not_use_planning_counter():
    from test_visual_clear_table import scene, visual_observation
    from place_rounds import ClearTableSession, RoundBudget, RoundLimits
    c,t=scene();t.sources=t.sources[:1]
    session=ClearTableSession(c);d=session.observe(*visual_observation(t,1));session.record_motion(d)
    budget=RoundBudget(100,RoundLimits(max_reobservations=2))
    assert session.retry(budget,1) and session.retry(budget,2)
    assert not session.retry(budget,3)
    assert budget.reobservations_without_progress==0


def test_source_ik_failure_survives_diagnostic_slot_and_quaternion_sign_changes():
    from test_visual_clear_table import scene, visual_observation
    from place_rounds import ClearTableSession
    c,t=scene();s=ClearTableSession(c);d=s.observe(*visual_observation(t,1))
    candidate=d['selected']['objects'][0]['candidates'][0]
    s.register_plan_failure(d,dict(command_attempted=False,candidate_failures=[dict(
        candidate_id=candidate['candidate_id'],stage='approach',reason='approach_ik_failed:-31')]))
    changed=deepcopy(candidate);changed['geometry']={'residual':.0000000001}
    changed['orientation']=[-x for x in candidate['orientation']]
    slot=dict(d['slot'],id='different',uv=[0,0])
    assert s.option_blocked(d['source'],changed,slot)
    changed['position'][0]+=.02
    assert not s.option_blocked(d['source'],changed,slot)


def test_actual_runner_finishes_from_depth_when_detector_and_tray_fit_fail(monkeypatch,tmp_path):
    from clear_table_offline import SyntheticTable, synthetic_config
    from test_clear_table_runner import snapshot
    from test_place_runner import run_fake
    from place_rounds import ClearTableSession
    config=synthetic_config();config.update(empty_confirmations=1,placement_confirmations=1)
    table=SyntheticTable(config,'normal');table.sources=table.sources[:1];table.inside=[]
    vision,batch=table.observation(1,'sample')
    chosen=ClearTableSession(config).observe(vision,batch)
    meta=dict(camera_projection=dict(k=[300,0,200,0,300,200,0,0,1]),
        camera_to_base_matrix=[[1,0,0,-.4],[0,-1,0,0],[0,0,-1,1],[0,0,0,1]])
    yy,xx=np.indices((400,400));xy=np.stack(((xx-200)/300-.4,-(yy-200)/300),axis=-1)
    def depth(center):
        image=np.ones((400,400),dtype='float32')
        image[np.linalg.norm(xy-center,axis=2)<.05]=.94
        return dict(depth=image,metadata=meta)
    first=dict(snapshot(table,1),depth_snapshot=depth(chosen['source']['center_xy']))
    second=dict(count=0,tray=dict(status='invalid',reason='tray_inconsistent_depth'),
        depth_snapshot=depth(chosen['slot']['xy']))
    code,result,commands,selected=run_fake(monkeypatch,tmp_path,[first,second],True,clear_table=config)
    assert code==0,result
    assert result['motion_completed_count']==result['verified_placed_count']==1
    assert result['observation_count']==2
    assert result['release_records'][0]['verification_method']=='region_change'
    assert len(selected)==1


def test_one_detection_cannot_confirm_two_releases_or_a_verified_release_again():
    from test_table_memory import setup
    _,t,s,d=setup()
    first=s.last_placement; second=deepcopy(first);second['release_id']=2
    second['source']['center_xy']=[-1.,.3]
    s.last_placement=None;s.estimated_placements=[first,second]
    s.config['placement_confirmations']=1
    inside=[dict(center_xy=d['slot']['xy'], radius=d['source']['radius'])]
    assert s._reconcile_estimates([],inside,d['tray'])
    assert s.verified_placed_count==0
    s.estimated_placements=[first]
    s.release_records.append(dict(release_id=2,state='verified',slot=second['slot']))
    assert s._reconcile_estimates([],inside,d['tray'])
    assert s.verified_placed_count==0
