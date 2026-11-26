#!/usr/bin/env python3
"""Replay saved RGB/YOLO/rim data through the current layout and grasp modules.

No ROS, camera, hardware or model client. OpenCode reads the prepared bundle
and writes a v3 decision; --decision checks it and plans through simulated IO.
Replay artifacts are explicitly simulated and cannot be live preview baselines.
"""
import argparse
from copy import deepcopy
from dataclasses import asdict, replace
import json
from pathlib import Path
import shutil
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
for package in ('grasp_executor', 'rim_locator', 'yolo_vision'):
    sys.path.insert(0, str(ROOT/'src'/package))

from clear_table_offline import SimulatedInterfaces
from grasp_executor.candidates import run_candidate_group_task
from grasp_executor.config import load_config
from place_rounds import ClearTableSession, load_place_zone, visual_tray_grasp_config, tray_release_config
from table_round_io import atomic_json, publish_request
from table_round_protocol import validate_bundle, validate_decision


def read(path):
    return json.loads(Path(path).read_text())


def load_saved(source, config, identity=None):
    saved = read(source/'scene.json')
    vision = deepcopy(read(source/'result.json')['statuses']['yolo_vision'])
    batch = deepcopy(saved['grasp_options'])
    if identity:
        for data in (vision, batch):
            data.update(task_id=identity['task_id'], observation_id=identity['observation_id'])
    session = ClearTableSession(config, agent_mode=True)
    decision = session.observe(vision, batch)
    if decision['kind'] != 'ready':
        raise ValueError('replay_not_actionable:' + decision.get('reason', ''))
    return session, vision, batch, decision


def prepare(source, output, config_path):
    config = read(config_path)
    plan_id = str(uuid.uuid4())
    identity = dict(plan_id=plan_id, task_id=plan_id, observation_id=plan_id+'/round_0001')
    session, vision, batch, default = load_saved(source, config, identity)
    output.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(source/'camera_rgb.jpg', output/'camera_rgb.jpg')
    scene = dict(**identity, replay=True, simulated=True, source_round=str(source),
        source_stamp_ns=vision['source_stamp_ns'], rgbd_pair=vision['rgbd_pair'],
        objects=vision['objects'], rejected=vision.get('rejected', []),
        obstacles=vision.get('obstacles', []), tray=vision['tray'], grasp_options=batch,
        placement_options=session.list_options(), known_inside=session.known_inside,
        unhandled=session.unhandled, selection=None,
        default_selection_reference=dict(object_id=default['source']['object_id'], slot_id=default['slot']['id']),
        placement_constraints={k: config[k] for k in ('placement_mode', 'bowl_radius',
            'position_tolerance', 'edge_margin', 'clearance') if k in config})
    atomic_json(output/'scene.json', scene)
    atomic_json(output/'replay_context.json', dict(source=str(source), config=config, **identity,
        simulated=True, hardware_connected=False, home_confirmation='recorded_fixture_only'))
    request = publish_request(output, vision, scene, session.list_options(), {}, True)
    return dict(request=str(output/'agent_request.json'), choices=len(request['choices']),
                simulated=True, hardware_connected=False)


def check(output, decision_path):
    context = read(output/'replay_context.json')
    config = context['config']
    session, vision, _, _ = load_saved(Path(context['source']), config, context)
    request = read(output/'agent_request.json')
    validate_bundle(output, request)
    value = validate_decision(read(decision_path), request)
    if value['action'] != 'select':
        raise ValueError('replay_requires_layout_selection')
    selected = session.apply_layout(value['layout'], value['selection'], value['reason'])
    grasp = load_place_zone(ROOT/'src/grasp_executor/config/place_zones.json', 'blue',
                            load_config(ROOT/'src/grasp_executor/config/place_config.json'))
    if config.get('object_geometry') == 'visual_rim' and config.get('compensate_bowl_xy'):
        grasp = visual_tray_grasp_config(selected, grasp, config)
    else:
        grasp = tray_release_config(selected['slot'], config, grasp)
    grasp = replace(grasp, plan_only=True)
    interfaces = SimulatedInterfaces()
    execution = run_candidate_group_task(selected['selected'],
        lambda: vision['source_stamp_ns'] + 1_000_000, interfaces, grasp,
        expected_task_id=vision['task_id'], expected_observation_id=vision['observation_id'])
    result = dict(passed=execution.status == 'planned', simulated=True, hardware_connected=False,
        mode='recorded_replay', execution=asdict(execution), layout=value['layout'],
        selected_object_id=selected['source']['object_id'], candidate_count=len(selected['selected']['objects'][0]['candidates']),
        simulated_events=interfaces.events, motion_count=interfaces.motion_count,
        gripper_count=interfaces.gripper_count, verified_placed_count=session.verified_placed_count,
        note='Geometry and grasp state-machine replay; simulated planning is not a MoveIt or live preview result.')
    atomic_json(output/'replay_result.json', result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-round', type=Path)
    parser.add_argument('--output-dir', type=Path, required=True)
    parser.add_argument('--tray-config', type=Path, default=ROOT/'src/yolo_vision/config/clear_table_live.json')
    parser.add_argument('--decision', type=Path)
    args = parser.parse_args()
    if args.decision:
        result = check(args.output_dir.resolve(), args.decision)
    else:
        if args.source_round is None:
            parser.error('--source-round is required to prepare a replay')
        result = prepare(args.source_round.resolve(), args.output_dir.resolve(), args.tray_config.resolve())
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get('passed', True) else 1


if __name__ == '__main__':
    raise SystemExit(main())
