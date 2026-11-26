"""1029 acceptance: tentative geometry, bounded corrections and fresh occupancy."""
from copy import deepcopy
import json
from pathlib import Path

import pytest

from clear_table_offline import SyntheticTable, synthetic_config
from place_rounds import ClearTableSession
from table_round_protocol import IDENTITY, decision_filename, validate_decision
from table_round_io import atomic_json


def scene():
    config = synthetic_config()
    table = SyntheticTable(config, 'normal')
    session = ClearTableSession(config, agent_mode=True)
    vision, batch = table.observation(1, 'test')
    session.observe(vision, batch)
    return table, session


def layout_for(session):
    from itertools import product
    options = session.list_options()
    ids = list(dict.fromkeys(o['object_id'] for o in options))
    menus = [[dict(object_id=oid, slot_id=sid) for sid in dict.fromkeys(
        o['slot_id'] for o in options if o['object_id'] == oid)] for oid in ids]
    for candidate in product(*menus):
        layout = list(candidate)
        try:
            session.check_layout(layout, layout[0])
            return layout
        except ValueError:
            pass
    raise AssertionError('test scene must admit a feasible layout')


def test_tentative_layout_only_executes_first_and_preserves_contacts():
    table, session = scene()
    layout = list(reversed(layout_for(session)))  # Agent overrides local ordering.
    before = deepcopy(session.summary())
    result = session.apply_layout(layout, layout[0], 'Reserve separate locations for remaining bowls')
    assert session.known_inside == before['known_inside']
    assert session.used_positions == set() and session.last_placement is None
    assert len(result['selected']['objects']) == 1
    assert result['source']['object_id'] == layout[0]['object_id']
    assert result['provisional_layout']['layout'] == layout
    session.record_motion(result)
    assert session.used_positions == {layout[0]['slot_id']}
    assert session.motion_completed_count == 1 and session.verified_placed_count == 0
    with pytest.raises(ValueError):
        session.apply_layout(layout, layout[0])
    with pytest.raises(ValueError):
        session.record_motion(result)


def test_overlap_rejected_without_changing_occupancy_then_corrected():
    _, session = scene()
    valid = layout_for(session)
    invalid = deepcopy(valid)
    invalid[1]['slot_id'] = invalid[0]['slot_id']
    before = session.summary()
    with pytest.raises(ValueError, match=r'layout_overlap:.*#100.*#101'):
        session.apply_layout(invalid, invalid[0])
    assert session.summary() == before
    assert session.apply_layout(valid, valid[0])['source']['object_id'] == valid[0]['object_id']


@pytest.mark.parametrize('error', ['missing', 'duplicate', 'different_first', 'stale_id', 'wrong_slot'])
def test_invalid_whole_layout_never_binds(error):
    _, session = scene()
    layout = layout_for(session)
    selection = deepcopy(layout[0])
    if error == 'missing': layout.pop()
    if error == 'duplicate': layout.append(deepcopy(layout[0]))
    if error == 'different_first': selection = layout[-1]
    if error == 'stale_id': layout[1]['object_id'] += 1000
    if error == 'wrong_slot': layout[1]['slot_id'] = 'nonexistent'
    with pytest.raises(ValueError): session.apply_layout(layout, selection)
    assert session._selection_applied_revision is None


def test_actual_offset_and_new_ids_replace_old_tentative_positions():
    table, session = scene()
    session.config['placement_confirmations'] = 2
    session.config['placement_match_tolerance'] = .05
    layout = layout_for(session)
    decision = session.apply_layout(layout, layout[0])
    old_count = len(session.known_inside)
    session.record_motion(decision)
    assert len(session.known_inside) == old_count + 1
    assert session.known_inside[-1]['estimated'] is True
    table.simulate_placement(decision)
    vision, batch = table.observation(2, 'test')
    vision['objects'][-1]['center_xy'][0] += .015
    assert session.observe(vision, batch)['reason'] == 'confirming_placement'
    vision, batch = table.observation(3, 'test')
    vision['objects'][-1]['center_xy'][0] += .015
    actual_uv = session._local(vision['objects'][-1]['center_xy'], vision['tray'])
    assert session.observe(vision, batch)['kind'] == 'ready'
    assert session.verified_placed_count == 1
    assert len(session.known_inside) == old_count + 1
    assert any(r['uv'] == pytest.approx(actual_uv) for r in session.known_inside)
    assert all(o['object_id'] >= 300 for o in session.list_options())
    with pytest.raises(ValueError): session.apply_layout(layout, layout[0])
    new_layout = layout_for(session)
    assert len(new_layout) == len(layout) - 1
    assert session.apply_layout(new_layout, new_layout[0])['kind'] == 'ready'


def test_full_occupancy_radius_is_kept_for_layout_check():
    _, session = scene()
    layout = layout_for(session)
    slot = next(o['slot'] for o in session.list_options() if o['slot_id'] == layout[0]['slot_id'])
    # Verify the checker uses a full radius, not merely centre membership.
    session._last_scene['obstacles'].append(dict(object_id=999,
        center_xy=[slot['xy'][0] + .12, slot['xy'][1]], radius=.10))
    with pytest.raises(ValueError, match='layout_occupied'):
        session.check_layout(layout, layout[0])


def test_slot_sampling_keeps_preference_and_covers_corners():
    from yolo_vision.placement_grid import distributed_slots
    slots = [dict(id=str(i), uv=[x, y]) for i, (x, y) in enumerate(
        [(0, 0), (.001, .001), (.002, .002), (-1, -1), (-1, 1), (1, -1), (1, 1)])]
    chosen = distributed_slots(slots, 5)
    assert chosen[0] == slots[0]
    assert {s['id'] for s in chosen[1:]} == {'3', '4', '5', '6'}


def test_runner_conflict_replies_same_observation_and_only_dispatches_once(monkeypatch, tmp_path):
    import test_live_place_pipeline as runner
    from test_place_runner import run_fake
    from test_clear_table_runner import successful_scenes
    from test_table_round_v3 import live_policy
    config = synthetic_config()
    original = runner.publish_request
    requests = []
    def reply(directory, *args, **kwargs):
        r = original(directory, *args, **kwargs)
        requests.append(r)
        slots = ['B', 'B', 'B'] if r['exchange_id'] == 1 else ['B', 'C', 'D']
        layout = [dict(object_id=c['object_id'], slot_id=s) for c, s in zip(r['choices'], slots)]
        d = dict(schema_version=3, **{k:r[k] for k in IDENTITY}, action='select',
                 layout=layout, selection=layout[0], reason='Give each bowl a separate destination')
        atomic_json(directory.parents[2]/'decisions'/decision_filename(r['observation_id'], r['exchange_id']), d)
        return r
    monkeypatch.setattr(runner, 'publish_request', reply)
    code, result, commands, selected = run_fake(monkeypatch, tmp_path, successful_scenes(config),
        clear_table=config, v2_images=True, extra=['--task-policy', str(live_policy(tmp_path)),
        '--agent-decision-dir', str(tmp_path/'decisions'), '--agent-round-protocol', 'v3'])
    assert code == 0, result
    assert len(requests) == 2 and len(selected) == result['observation_count'] == 1
    assert requests[0]['observation_id'] == requests[1]['observation_id']
    assert requests[0]['files'] == requests[1]['files']
    assert requests[1]['previous_error']['code'] == 'layout_overlap'
    assert result['replans_used'] == 1 and result['motion_completed_count'] == 0
    assert (tmp_path/'output/round_0001/exchange_0001/layout_result.json').exists()
    assert (tmp_path/'output/round_0001/exchange_0002/layout_result.json').exists()
    assert len([c for c in commands if any('yolo_vision' in arg for arg in c)]) == 1
    old = json.loads((tmp_path/'output/round_0001/exchange_0001/agent_decision.json').read_text())
    with pytest.raises(ValueError): validate_decision(old, requests[1])


def test_schema_matches_python_and_deployment(tmp_path):
    from test_table_round_v3 import bundle, ROOT
    from table_round_protocol import MAX_SLOTS_PER_OBJECT
    r, d = bundle(tmp_path)
    schema = json.loads((ROOT/'gat_local_new/reference/table_round.schema.json').read_text())
    assert set(schema['$defs']['request']['required']) <= r.keys()
    assert set(schema['$defs']['decision']['required']) <= d.keys()
    assert schema['$defs']['decision']['properties']['schema_version']['const'] == d['schema_version']
    assert schema['$defs']['request']['properties']['round_protocol_version']['const'] == r['round_protocol_version']
    assert f'max_slots_per_object: {MAX_SLOTS_PER_OBJECT}' in (ROOT/'gat_local_new/config/robots/table.yaml').read_text()
    d.pop('layout')
    assert 'layout' in schema['$defs']['decision']['allOf'][0]['then']['required']
    with pytest.raises(ValueError): validate_decision(d, r)


def test_poll_and_submit_archive_distinct_exchanges_and_reject_stale_reply(monkeypatch, tmp_path):
    import os
    import shutil
    import table_session
    from test_table_round_v3 import bundle
    from table_round_protocol import request_revision
    first = tmp_path/'first'
    first.mkdir()
    r, d = bundle(first)
    monkeypatch.setattr(table_session, 'ROOT', tmp_path/'client')
    monkeypatch.setattr(table_session, 'WORKSPACE', tmp_path/'robot')
    directory = table_session.directory(r['plan_id'])
    source = directory/'output/round_0001/exchange_0001'
    shutil.copytree(first, source)
    table_session.atomic(directory/'worker.json', dict(pid=os.getpid(), start_ticks=table_session.process_ticks(os.getpid())))
    status = dict(state='waiting_agent', round='round_0001', **{k:r[k] for k in IDENTITY})
    table_session.atomic(directory/'agent_status.json', status)
    polled = table_session.poll(r['plan_id'])
    assert 'exchange_0001' in polled['request']
    decision = tmp_path/'decision.json'
    decision.write_text(json.dumps(d))
    assert table_session.submit(r['plan_id'], decision)['state'] == 'submitted'
    r2 = deepcopy(r)
    r2.update(exchange_id=2, previous_error=dict(code='layout_overlap', reason='two bowls overlap'))
    r2['scene_revision'] = request_revision(r2)
    second = directory/'output/round_0001/exchange_0002'
    second.mkdir()
    for f in ('camera_rgb.jpg', 'agent_overlay.jpg', 'scene.json'):
        shutil.copyfile(first/f, second/f)
    atomic_json(second/'agent_request.json', r2)
    table_session.atomic(directory/'agent_status.json', dict(status, **{k:r2[k] for k in IDENTITY}), replace=True)
    polled = table_session.poll(r['plan_id'])
    assert 'exchange_0002' in polled['request']
    assert polled['previous_error']['code'] == 'layout_overlap'
    # Old published reply is an idempotent acknowledgement, never a new write.
    assert table_session.submit(r['plan_id'], decision)['duplicate']
    new = dict(d, **{k:r2[k] for k in IDENTITY})
    decision.write_text(json.dumps(new))
    assert table_session.submit(r['plan_id'], decision)['state'] == 'submitted'
    assert len(list((directory/'decisions').glob('*.json'))) == 2
    with pytest.raises(ValueError): validate_decision(d, r2)


def test_layout_retry_budget_stops_without_observation_or_motion(monkeypatch, tmp_path):
    import test_live_place_pipeline as runner
    from test_place_runner import run_fake
    from test_clear_table_runner import successful_scenes
    from test_table_round_v3 import live_policy
    from table_agent_protocol import policy_hash
    policy_path = live_policy(tmp_path)
    policy = json.loads(policy_path.read_text())
    policy['limits']['max_replans'] = 1
    policy['model']['plan_hash'] = policy_hash(policy)
    policy_path.write_text(json.dumps(policy))
    original = runner.publish_request
    def reply(directory, *args, **kwargs):
        r = original(directory, *args, **kwargs)
        layout = [dict(object_id=c['object_id'], slot_id='B') for c in r['choices']]
        d = dict(schema_version=3, **{k:r[k] for k in IDENTITY}, action='select',
                 layout=layout, selection=layout[0], reason='Deliberate conflicting test layout')
        atomic_json(directory.parents[2]/'decisions'/decision_filename(r['observation_id'], r['exchange_id']), d)
        return r
    monkeypatch.setattr(runner, 'publish_request', reply)
    config = synthetic_config()
    code, result, _, selected = run_fake(monkeypatch, tmp_path, successful_scenes(config),
        clear_table=config, v2_images=True, extra=['--task-policy', str(policy_path),
        '--agent-decision-dir', str(tmp_path/'decisions'), '--agent-round-protocol', 'v3'])
    assert code == 1 and not selected
    assert result['error'].startswith('layout_retry_budget_exhausted:layout_overlap:')
    assert result['observation_count'] == 1 and len(result['layout_rejections']) == 2
