"""求职意向。业务写入与关联状态变更共享一个事务。"""

from domain.candidates import CandidatesRecord as Model
from runtime.validation import require, shape, check

TABLE = 'candidates'
COMMAND = 'register'
TITLE = '求职意向'
INPUTS = {
    'person': 'str',
    'skills': 'list',
    'tracks': 'list',
    'pace': 'int',
}
OUTPUTS = []


def apply(_u, body):
    shape(body, INPUTS)
    person = check('person', body['person'], str)
    skills = check('skills', body['skills'], list)
    tracks = check('tracks', body['tracks'], list)
    pace = check('pace', body['pace'], int)


    require(1 <= pace <= 150 and skills and tracks, 'profile_incomplete')
    require(len(tracks) == len(set(tracks)), 'duplicate_track')
    require(len(skills) == len(set(skills)), 'duplicate_skill')
    return _u.save(TABLE, {
        'person': person,
        'skills': skills,
        'tracks': tracks,
        'pace': pace,
    })
