"""求职意向的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class CandidatesRecord:
    person: str
    skills: list
    tracks: list
    pace: int
    rev: int

    identity = 'person'
    schema = """
CREATE TABLE IF NOT EXISTS "candidates" (
    "person" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("person")) > 0),
    "skills" TEXT NOT NULL CHECK(json_valid("skills") AND json_type("skills") = 'array'),
    "tracks" TEXT NOT NULL CHECK(json_valid("tracks") AND json_type("tracks") = 'array'),
    "pace" INTEGER NOT NULL,
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);

"""

    def __post_init__(self):
        self.person = check('person', self.person, str)
        self.skills = check('skills', self.skills, list)
        self.tracks = check('tracks', self.tracks, list)
        self.pace = check('pace', self.pace, int)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.person, 'different_record')
            require(previous['rev'] + 1 == self.rev, 'revision_gap')
        else:
            require(self.rev == 1, 'no_predecessor')
        before = previous or {}
        changes = {}
        for field, value in self.as_record().items():
            if field in ('rev', self.identity):
                continue
            if field not in before or before[field] != value:
                changes[field] = {'from': before.get(field), 'to': value}
        return changes

    def write(self, db):
        parameters = (
            self.person,
            encode(self.skills),
            encode(self.tracks),
            self.pace,
            self.rev,
        )
        db.execute('''
            INSERT INTO "candidates" ("person", "skills", "tracks", "pace", "rev")
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT("person") DO UPDATE SET
                "skills" = excluded."skills",
                "tracks" = excluded."tracks",
                "pace" = excluded."pace",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            person=row['person'],
            skills=decode(row['skills']),
            tracks=decode(row['tracks']),
            pace=row['pace'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "candidates" WHERE "person" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "candidates" ORDER BY "person"')
        return [cls.unpack(item) for item in cursor]

    @classmethod
    def select(cls, db, criteria, limit, offset):
        kinds = {column.name: column.type for column in fields(cls)}
        clauses = []
        parameters = []
        require(type(criteria) is dict, 'invalid_filter')
        for name, raw in criteria.items():
            require(name in kinds, 'unknown_filter', name)
            kind = kinds[name]
            value = check(name, raw, kind)
            if kind in (dict, list):
                value = encode(value)
            clauses.append(f'"{name}" = ?')
            parameters.append(value)
        condition = ' AND '.join(clauses) or '1'
        source = ' FROM "candidates" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "person" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
