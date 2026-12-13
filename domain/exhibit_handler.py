"""面谈展位。业务写入与关联状态变更共享一个事务。"""

from domain.booths import BoothsRecord as Model
from runtime.validation import require, shape, check

TABLE = 'booths'
COMMAND = 'exhibit'
TITLE = '面谈展位'
INPUTS = {
    'stall': 'str',
    'track': 'str',
    'abilities': 'list',
    'xpos': 'int',
    'ypos': 'int',
    'duration': 'int',
    'closes': 'int',
}
OUTPUTS = []


def apply(_u, body):
    shape(body, INPUTS)
    stall = check('stall', body['stall'], str)
    track = check('track', body['track'], str)
    abilities = check('abilities', body['abilities'], list)
    xpos = check('xpos', body['xpos'], int)
    ypos = check('ypos', body['ypos'], int)
    duration = check('duration', body['duration'], int)
    closes = check('closes', body['closes'], int)

    old = _u.one(TABLE, stall)
    require(min(xpos, ypos) >= 0 and duration > 0 and (closes >= duration), 'invalid_stall')
    require(abilities and len(set(abilities)) == len(abilities), 'bad_abilities')
    if old:
        require((xpos, ypos) == (old['xpos'], old['ypos']), 'stall_moved')
        require(old['track'] == track, 'track_changed')
    return _u.save(TABLE, {
        'stall': stall,
        'track': track,
        'abilities': abilities,
        'xpos': xpos,
        'ypos': ypos,
        'duration': duration,
        'closes': closes,
    })
