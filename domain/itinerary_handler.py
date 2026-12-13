"""限时路线。业务写入与关联状态变更共享一个事务。"""
import math
from domain.walks import WalksRecord as Model
from runtime.validation import require, shape, check

TABLE = 'walks'
COMMAND = 'itinerary'
TITLE = '限时路线'
INPUTS = {
    'walk': 'str',
    'person': 'str',
    'start_min': 'int',
    'finish_min': 'int',
}
OUTPUTS = ['stops', 'payoff', 'revisions']


def apply(_u, body):
    shape(body, INPUTS)
    walk = check('walk', body['walk'], str)
    person = check('person', body['person'], str)
    start_min = check('start_min', body['start_min'], int)
    finish_min = check('finish_min', body['finish_min'], int)
    one = _u.one
    rows = _u.rows
    old = _u.one(TABLE, walk)
    f = one('candidates', person)
    require(f and 0 <= start_min < finish_min, 'time_window')
    require(not old, 'route_frozen')
    visited = [v for v in rows('arrivals') if v['person'] == person]
    require(not visited or max((v['depart'] for v in visited)) <= start_min, 'busy')
    origin = one('booths', max(visited, key=lambda v: v['depart'])['stall']) if visited else {'xpos': 0, 'ypos': 0}
    options = []
    revisions = {}
    for b in rows('booths'):
        code = b['stall']
        q = one('queues', code)
        fit = len(set(f['skills']).intersection(b['abilities']))
        if not q or not q['vacancies'] or (not fit) or (b['track'] not in f['tracks']) or any((v['stall'] == code for v in visited)) or (not 0 <= start_min - q['stamp'] <= 30):
            continue
        score = 10 * fit + len(f['tracks']) - f['tracks'].index(b['track'])
        options.append((b, q, score))
        revisions[code] = [b['rev'], q['rev'], f['rev']]
    require(len(options) <= 12, 'narrow_tracks')
    frontier = {(0, -1): (start_min, [], 0)}
    stops = []
    payoff = 0
    best_time = finish_min
    for depth in range(len(options)):
        nxt = {}
        for (mask, last), (t, path, points) in frontier.items():
            pos = origin if last < 0 else options[last][0]
            for i, (b, q, gain) in enumerate(options):
                distance = abs(b['xpos'] - pos['xpos']) + abs(b['ypos'] - pos['ypos'])
                end = t + math.ceil(distance / f['pace']) + q['delay'] + b['duration']
                if mask & 1 << i or end > min(finish_min, b['closes']):
                    continue
                idx = (mask | 1 << i, i)
                route = path + [b['stall']]
                if idx not in nxt or end < nxt[idx][0]:
                    nxt[idx] = (end, route, points + gain)
                if (points + gain, -end) > (payoff, -best_time):
                    best_time, stops, payoff = (end, route, points + gain)
        frontier = nxt
    return _u.save(TABLE, {
        'walk': walk,
        'person': person,
        'start_min': start_min,
        'finish_min': finish_min,
        'stops': stops,
        'payoff': payoff,
        'revisions': revisions,
    })
