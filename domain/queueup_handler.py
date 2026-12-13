"""现场排队。业务写入与关联状态变更共享一个事务。"""

from domain.queues import QueuesRecord as Model
from runtime.validation import require, shape, check

TABLE = 'queues'
COMMAND = 'queueup'
TITLE = '现场排队'
INPUTS = {
    'stall': 'str',
    'waiting': 'int',
    'vacancies': 'int',
    'stamp': 'int',
}
OUTPUTS = ['delay']


def apply(_u, body):
    shape(body, INPUTS)
    stall = check('stall', body['stall'], str)
    waiting = check('waiting', body['waiting'], int)
    vacancies = check('vacancies', body['vacancies'], int)
    stamp = check('stamp', body['stamp'], int)
    one = _u.one
    old = _u.one(TABLE, stall)
    b = one('booths', stall)
    require(b and 0 <= stamp < b['closes'], 'not_open')
    require(min(waiting, vacancies) >= 0, 'bad_count')
    require(not old or stamp > old['stamp'], 'stale_count')
    delay = waiting * b['duration']
    return _u.save(TABLE, {
        'stall': stall,
        'waiting': waiting,
        'vacancies': vacancies,
        'stamp': stamp,
        'delay': delay,
    })
