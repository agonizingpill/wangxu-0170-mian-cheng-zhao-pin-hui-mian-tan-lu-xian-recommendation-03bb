"""面谈签到。业务写入与关联状态变更共享一个事务。"""
import math
from domain.arrivals import ArrivalsRecord as Model
from runtime.validation import require, shape, check

TABLE = 'arrivals'
COMMAND = 'checkin'
TITLE = '面谈签到'
INPUTS = {
    'slip': 'str',
    'walk': 'str',
    'stall': 'str',
    'minute': 'int',
}
OUTPUTS = ['person', 'depart']


def apply(_u, body):
    shape(body, INPUTS)
    slip = check('slip', body['slip'], str)
    walk = check('walk', body['walk'], str)
    stall = check('stall', body['stall'], str)
    minute = check('minute', body['minute'], int)
    one = _u.one
    rows = _u.rows
    save = _u.save
    old = _u.one(TABLE, slip)
    r = one('walks', walk)
    require(r and stall in r['stops'] and (not old), 'not_planned')
    person = r['person']
    f = one('candidates', person)
    b = one('booths', stall)
    q = one('queues', stall)
    require(r['revisions'][stall] == [b['rev'], q['rev'], f['rev']], 'reroute')
    require(0 <= minute - q['stamp'] <= 30, 'queue_expired')
    visits = [v for v in rows('arrivals') if v['person'] == person]
    require(not any((v['stall'] == stall for v in visits)), 'repeat_interview')
    require([v['stall'] for v in sorted(visits, key=lambda v: v['minute']) if v['walk'] == walk] == r['stops'][:r['stops'].index(stall)], 'stop_order')
    last = max(visits, key=lambda v: v['depart']) if visits else None
    pos = one('booths', last['stall']) if last else {'xpos': 0, 'ypos': 0}
    travel = math.ceil((abs(b['xpos'] - pos['xpos']) + abs(b['ypos'] - pos['ypos'])) / f['pace'])
    depart = minute + q['delay'] + b['duration']
    require(minute >= max(r['start_min'], last['depart'] if last else 0) + travel and depart <= min(r['finish_min'], b['closes']), 'missed_slot')
    q.update(vacancies=q['vacancies'] - 1, stamp=minute, waiting=q['waiting'] + 1, delay=q['delay'] + b['duration'])
    save('queues', q)
    return _u.save(TABLE, {
        'slip': slip,
        'walk': walk,
        'stall': stall,
        'minute': minute,
        'person': person,
        'depart': depart,
    })
