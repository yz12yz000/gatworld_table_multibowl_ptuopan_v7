"""ROS-free table-round-v3: one provisional layout per observation/exchange."""
import hashlib
import json
import re
from copy import deepcopy

FILES = ('camera_rgb.jpg', 'agent_overlay.jpg', 'scene.json')
IDENTITY = ('plan_id', 'task_id', 'observation_id', 'scene_revision', 'exchange_id')
MAX_SLOTS_PER_OBJECT = 6


def exchange_name(exchange_id):
    if type(exchange_id) is not int or not 1 <= exchange_id <= 10000:
        raise ValueError('exchange_id')
    return f'exchange_{exchange_id:04d}'


def decision_filename(observation_id, exchange_id):
    if not isinstance(observation_id, str) or not re.fullmatch(r'[^/]+/round_[0-9]{4,}', observation_id):
        raise ValueError('observation_id')
    return observation_id.rsplit('/', 1)[1] + '_' + exchange_name(exchange_id) + '.json'


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                    separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def request_revision(request):
    return digest({k: v for k, v in request.items() if k != 'scene_revision'})


def validate_request(r):
    if not isinstance(r, dict) or r.get('round_protocol_version') != 'table-round-v3':
        raise ValueError('round_protocol_version')
    exchange_name(r.get('exchange_id'))
    for key in IDENTITY[:-1]:
        if not isinstance(r.get(key), str) or not r[key] or len(r[key]) > 256:
            raise ValueError('request_identity:' + key)
    if not re.fullmatch(re.escape(r['task_id']) + r'/round_[0-9]{4,}', r['observation_id']):
        raise ValueError('observation_id')
    if r.get('phase') not in ('select', 'completion_review') or r.get('home_confirmed') is not True:
        raise ValueError('request_phase_or_home')
    files = r.get('files', [])
    if not isinstance(files, list) or len(files) != 3 or any(not isinstance(f, dict) for f in files) or {f.get('file') for f in files} != set(FILES):
        raise ValueError('request_files')
    if any(set(f) != {'file', 'sha256'} or not isinstance(f['sha256'], str) or not re.fullmatch('[0-9a-f]{64}', f['sha256']) for f in files):
        raise ValueError('request_file_digest')
    if r.get('images') != [f for f in files if f['file'] != 'scene.json'] or r.get('scene_sha256') != next(f['sha256'] for f in files if f['file'] == 'scene.json'):
        raise ValueError('request_image_scene_digests')
    choices = r.get('choices')
    if not isinstance(choices, list) or len(choices) > 256:
        raise ValueError('choices')
    ids = set()
    for c in choices:
        if not isinstance(c, dict) or type(c.get('object_id')) is not int or c['object_id'] < 0 or c['object_id'] in ids:
            raise ValueError('object_id')
        ids.add(c['object_id'])
        if c.get('grasp_method') != 'rim_pinch' or type(c.get('candidate_count')) is not int or c['candidate_count'] < 1:
            raise ValueError('grasp_method_or_candidates')
        slots = c.get('slots', [])
        if (not isinstance(slots, list) or not 1 <= len(slots) <= MAX_SLOTS_PER_OBJECT
                or any(not isinstance(s, dict) or not isinstance(s.get('slot_id'), str) for s in slots)
                or len({s['slot_id'] for s in slots}) != len(slots)):
            raise ValueError('slots')
        for s in slots:
            if not isinstance(s['slot_id'], str) or not s['slot_id'] or s.get('planning_status') != 'geometry_only':
                raise ValueError('slot')
    if bool(choices) != (r['phase'] == 'select'):
        raise ValueError('phase_choices')
    if r['scene_revision'] != request_revision(r):
        raise ValueError('request_revision')
    return deepcopy(r)


def validate_decision(d, request):
    r = validate_request(request)
    required = {'schema_version', *IDENTITY, 'action'}
    if not isinstance(d, dict) or not required <= set(d) or set(d) - required - {'reason', 'selection', 'layout'}:
        raise ValueError('decision_fields')
    if type(d['schema_version']) is not int or d['schema_version'] != 3:
        raise ValueError('decision_version')
    exchange_name(d['exchange_id'])
    for key in IDENTITY:
        if d[key] != r[key]:
            raise ValueError('decision_identity:' + key)
    if not isinstance(d.get('reason', ''), str) or len(d.get('reason', '')) > 256:
        raise ValueError('decision_reason')
    allowed = {'select', 'reobserve', 'stop'} if r['phase'] == 'select' else {'finish', 'reobserve', 'stop'}
    if d['action'] not in allowed:
        raise ValueError('decision_action')
    if d['action'] == 'select':
        validate_layout_references(d.get('layout'), d.get('selection'), r['choices'])
    elif 'selection' in d or 'layout' in d:
        raise ValueError('unexpected_selection_or_layout')
    if d['action'] in ('select', 'stop', 'reobserve') and not d.get('reason', '').strip():
        raise ValueError('decision_reason_required')
    return deepcopy(d)


def validate_layout_references(layout, selection, choices):
    """Every currently actionable object appears once; first entry is this action."""
    if not isinstance(layout, list) or not 1 <= len(layout) <= 256:
        raise ValueError('layout_required')
    seen = set()
    for entry in [selection] + layout:
        if (not isinstance(entry, dict) or set(entry) != {'object_id', 'slot_id'}
                or type(entry['object_id']) is not int or not isinstance(entry['slot_id'], str)):
            raise ValueError('selection_fields')
        if not any(c['object_id'] == entry['object_id'] and
                   any(s['slot_id'] == entry['slot_id'] for s in c['slots']) for c in choices):
            raise ValueError('selection_not_available:' + str(entry['object_id']))
    for entry in layout:
        if entry['object_id'] in seen:
            raise ValueError('layout_duplicate_object:' + str(entry['object_id']))
        seen.add(entry['object_id'])
    missing = {c['object_id'] for c in choices} - seen
    if missing:
        raise ValueError('layout_missing_objects:' + ','.join(map(str, sorted(missing))))
    if selection != layout[0]:
        raise ValueError('layout_first_selection_mismatch')


def validate_bundle(directory, request):
    validate_request(request)
    for f in request['files']:
        path = directory / f['file']
        if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != f['sha256']:
            raise ValueError('bundle_digest:' + f['file'])
    scene = json.loads((directory / 'scene.json').read_text())
    for key in ('plan_id', 'task_id', 'observation_id'):
        if scene.get(key) != request[key]:
            raise ValueError('bundle_identity:' + key)
    return request
